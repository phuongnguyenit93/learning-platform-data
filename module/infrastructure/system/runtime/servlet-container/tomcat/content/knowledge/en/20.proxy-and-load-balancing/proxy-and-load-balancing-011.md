# Application Paths, Rewrites, and Context Path Handling

When a Java application runs as a WAR on Apache Tomcat, the path a user sees in their browser may differ from the path Tomcat receives. For example, the browser visits `https://shop.example.test/store/cart`, the reverse proxy forwards to `http://tomcat.internal:8080/shop/cart`, and the WAR is deployed at Context `/shop`. Unless handled consistently, the landing page may load fine while redirects, cookies, CSS, JavaScript, OAuth callbacks, and WebSockets break.

The issue goes beyond a single `proxy_pass` line. A reverse proxy can alter `Host`, terminate TLS, rewrite paths, or route traffic across Tomcat nodes. Frameworks generate URLs via the Servlet API, while browsers know only the public URL. Whenever the public prefix differs from the internal Context path, you must coordinate **both inbound requests and outbound responses**.

This lesson belongs to the **Proxy and Load Balancing** chapter of the Apache Tomcat operations module. Its goal is to clarify every path layer, compare Nginx and Apache HTTP Server rewrite semantics, align scheme/host/port with proxy-aware configs, protect sessions/cookies, test prefix migrations, and build a pre-production runbook.

> **Principle:** Prefer matching the public path prefix **directly to Tomcat's Context path**. If they must differ, configure the application/framework to know its external base URL and thoroughly test redirects, cookie `Path`, links, assets, callbacks, and WebSockets. `X-Forwarded-Prefix` alone does not change Tomcat's `request.getContextPath()`.

## 1. Types of paths in a request

Topology example:

~~~text
Browser
  https://shop.example.test/shop/products/12?currency=VND
       |
       v
Nginx TLS endpoint :443
       |
       v
Tomcat HTTP Connector :8080
  http://127.0.0.1:8080/shop/products/12?currency=VND
       |
       v
shop.war -> Context path /shop
       |
       v
Servlet mapped /products/*
~~~

| Term | Example | Meaning |
|---|---|---|
| Public origin | `https://shop.example.test` | Scheme, host, and port the browser connects to |
| Public prefix | `/shop` | Browser-facing URL path prefix |
| Backend origin | `http://127.0.0.1:8080` | Address the proxy uses to reach Tomcat |
| Tomcat Context path | `/shop` | Application path inside the Tomcat Host |
| Servlet mapping | `/products/*` | Pattern selecting a Servlet |
| Servlet path | `/products` | Portion matching the Servlet mapping |
| Path info | `/12` | Remainder after Servlet path under prefix mappings |
| Query string | `currency=VND` | Request parameters, outside Context path |
| Root Context | `/` in browser | `getContextPath()` returns the empty string `""` |

Public origin and Context path are independent concepts. Changing `http` to `https` is separate from changing `/shop` to `/store`. Each change must be handled at the appropriate layer.

### 1.1. Why does this distinction matter?

With `shop.war`, apps commonly construct links via `request.getContextPath() + "/cart"` to emit `/shop/cart`. If the proxy exposes `/store` publicly while Tomcat stays at Context `/shop`, app-generated links still point to `/shop/cart`—no longer matching the public route.

This is the classic cause of "initial GET loads 200, but clicking any link or logging in gives 404."

## 2. How Tomcat maps Context paths to WARs

Under standard Host deployment:

| Artifact / descriptor name | Typical Context path |
|---|---|
| `shop.war` | `/shop` |
| `ROOT.war` | Root application `/` |
| `reports.war` | `/reports` |
| `shop##002.war` | `/shop`, version `002` for parallel deployment |
| `shop.xml` in Host Context config dir | `/shop` |

Artifact/directory naming conventions and Context descriptors determine paths in auto-deployment. Avoid changing `path` inside `META-INF/context.xml` expecting it to override every deployment mode.

External descriptor example:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/shop.xml
~~~

Illustrative content:

~~~xml
<Context docBase="/opt/releases/shop-2.4.0.war" />
~~~

This snippet is partial. Verify `appBase`, `autoDeploy`, and `deployOnStartup`, and make sure the same WAR is not deployed twice by both sitting in `appBase` and being referenced by a separate descriptor.

### 2.1. `ROOT.war` has an empty Context path

For `ROOT.war`, browsers visit `/`, while:

~~~java
String path = request.getContextPath();
// ROOT.war: ""
// shop.war: "/shop"
~~~

Therefore:

~~~java
String loginUrl = request.getContextPath() + "/login";
~~~

works cleanly for both root and `/shop`. Avoid writing `"/" + getContextPath()` carelessly, as it produces double slashes.

### 2.2. Parallel deployment does not change external paths

`shop##002.war` is a versioned deployment—browsers do not visit `/shop##002`. The proxy still routes `/shop/...`. When rolling out parallel versions on one Context, inspect session strategies, affinity, and cleanup per Tomcat docs rather than putting versions into URLs.

## 3. Which paths does the Servlet API see?

For the request:

~~~http
GET /shop/products/detail/12?currency=VND HTTP/1.1
Host: shop.example.test
~~~

and a Servlet mapped to `/products/*`:

~~~java
String uri = request.getRequestURI();       // "/shop/products/detail/12"
String ctx = request.getContextPath();      // "/shop"
String servlet = request.getServletPath();  // "/products"
String info = request.getPathInfo();        // "/detail/12"
String query = request.getQueryString();    // "currency=VND"
~~~

`getServletPath()` and `getPathInfo()` vary by mapping; `getPathInfo()` can be `null`.

Common pitfalls:

- `getRequestURI()` is the request path in the Servlet API, not a full URL with scheme and host.
- `getRequestURL()` reconstructs a URL from Tomcat's view; without proxy configuration, it may contain `http`/`8080`.
- `getContextPath()` is the internal Context path; it does not read `X-Forwarded-Prefix` automatically.
- `getServerName()`/`getServerPort()` and `getScheme()` need proper configuration when TLS terminates at the proxy.
- `getPathInfo()` is untrusted user input—never assume it is safe for filesystem reads or already authorized.

### 3.1. Building Context-aware links and redirects

A Servlet may run:

~~~java
String destination = request.getContextPath() + "/login";
response.sendRedirect(destination);
~~~

This works cleanly when the public path matches the Context path. Never hardcode:

~~~java
// WRONG if app is deployed under /shop:
response.sendRedirect("/login");

// WRONG if leaking internal origin:
response.sendRedirect("http://tomcat.internal:8080/shop/login");
~~~

If public prefixes differ from the Context, configure a trusted public base URL or framework prefix rather than patching strings in one Servlet.

### 3.2. JSPs and templates

HTML hardcoding root breaks once deployed under a Context:

~~~html
<a href="/cart">Shopping Cart</a>
<script src="/assets/app.js"></script>
~~~

With JSP expressions when public prefix matches Context:

~~~jsp
<a href="${pageContext.request.contextPath}/cart">Shopping Cart</a>
<script src="${pageContext.request.contextPath}/assets/app.js"></script>
~~~

Escape untrusted data properly when rendering HTML. In template engines/frameworks, prefer context-aware URL helpers over manual HTML string concatenation.

## 4. Preserving paths vs. changing prefixes

Two models:

~~~mermaid
flowchart LR
    A["Browser /shop/cart"] --> B["Proxy preserves /shop/cart"]
    B --> C["Tomcat Context /shop"]
    D["Browser /store/cart"] --> E["Proxy rewrites to /shop/cart"]
    E --> C
    C --> F["Servlet getContextPath() = /shop"]
    F --> G["Links/redirects can break if public is /store"]
~~~

**Preserve the prefix:** easiest to keep accurate across Servlets, cookies, SPAs, and OAuth.

**Change the prefix:** requires managing both inbound routing and outbound URLs. Getting the inbound request to Tomcat is only half the work—it does not teach the app its public base URL.

## 5. Nginx `proxy_pass`: trailing slashes matter critically

Nginx follows different rules depending on whether `proxy_pass` includes a URI component.

### 5.1. No URI after the upstream

~~~nginx
location /shop/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

With a normal prefix location, `/shop/cart` passes through to the upstream as `/shop/cart`.

### 5.2. With a URI after the upstream

~~~nginx
location /store/ {
    proxy_pass http://127.0.0.1:8080/shop/;
}
~~~

With a normal prefix location, the matched `/store/` prefix is replaced by `/shop/`:

~~~text
Browser: /store/products/12
Tomcat:  /shop/products/12
~~~

### 5.3. One stray slash can strip the Context

~~~nginx
# No URI: preserves /shop/...
location /shop/ {
    proxy_pass http://127.0.0.1:8080;
}

# URI "/" present: replaces /shop/ with /.
location /shop/ {
    proxy_pass http://127.0.0.1:8080/;
}
~~~

The second snippet turns `/shop/cart` into `/cart`. If `shop.war` lives at `/shop`, Tomcat misses the Context. The second form fits only when the backend runs as `ROOT` or another explicitly designed routing scheme.

### 5.4. Comparison table

Assume the browser requests `/store/a?id=1`:

| Nginx `location` | `proxy_pass` | Typical upstream URI |
|---|---|---|
| `/store/` | `http://tomcat:8080` | `/store/a?id=1` |
| `/store/` | `http://tomcat:8080/` | `/a?id=1` |
| `/store/` | `http://tomcat:8080/shop/` | `/shop/a?id=1` |
| `/store/` | `http://tomcat:8080/store/` | `/store/a?id=1` |

These apply to standard prefix locations without rewrites, regex/named locations, or internal redirects. Always inspect the exact URI arriving at Tomcat.

## 6. Nginx example: public `/shop` matching backend `/shop`

Example with `shop.war` at `/shop`, public origin `https://shop.example.test`, Nginx and Tomcat co-located:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/tls/shop.crt;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location = /shop {
        return 308 /shop/;
    }

    location /shop/ {
        proxy_pass http://127.0.0.1:8080;

        proxy_http_version 1.1;
        proxy_set_header Host shop.example.test;
        proxy_set_header X-Forwarded-Host shop.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Nginx is the direct edge; do not trust client-supplied XFF.
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
~~~

Combine this fragment with production TLS, timeouts, logging, and firewall rules.

Key details:

- `proxy_pass` has no URI, keeping `/shop/...`.
- `Host` is fixed in this single-vhost example; multi-domain setups require a proper allowlist.
- Proxy overwrites forwarded metadata from untrusted clients.
- `X-Forwarded-For $remote_addr` suits a direct edge; multi-tier proxy chains require their own trust design.
- `/shop` canonicalizes to `/shop/`; test `308` behavior if clients ever `POST`/`PUT` to `/shop`.
- Connector 8080 must stay restricted to loopback/private network, never exposed to the Internet.

### 6.1. Minimum route matrix

~~~text
Public /shop/              -> Tomcat /shop/
Public /shop/login         -> Tomcat /shop/login
Public /shop/cart          -> Tomcat /shop/cart
Public /shop/assets/app.js -> Tomcat /shop/assets/app.js
Public /shop/api/orders    -> Tomcat /shop/api/orders
Public /other-app/         -> Must not route unless permitted
~~~

Never conclude the entire application works just because `GET /shop/` returns `200`.

## 7. Nginx example: public `/store` while Tomcat remains `/shop`

When changing the prefix is unavoidable:

~~~nginx
location = /store {
    return 308 /store/;
}

location /store/ {
    proxy_pass http://127.0.0.1:8080/shop/;

    proxy_set_header Host shop.example.test;
    proxy_set_header X-Forwarded-Host shop.example.test;
    proxy_set_header X-Forwarded-Proto https;
}
~~~

Inbound requests land in the right place, yet Servlets still see:

~~~text
request.getContextPath() => /shop
~~~

Any code building links from `getContextPath()` emits `/shop/checkout`, which fails on `/store/checkout`.

### 7.1. Response pieces that must also adapt

| Component | Risk when public is `/store`, backend is `/shop` |
|---|---|
| `Location` | Redirects to `/shop/login` or internal host |
| `Set-Cookie Path` | Browsers omit cookies scoped to `/shop` on `/store` requests |
| HTML `href`/`src`/`action` | Links, forms, and assets emit wrong prefix |
| SPA API URLs | JavaScript calls `/shop/api/...` |
| OAuth/OIDC redirect URI | IdP sees callback URI mismatch |
| WebSocket URL | Browser connects to `/shop/ws` instead of `/store/ws` |
| Cache/CDN | Cached responses retain invalid URLs |
| Cookie scope | Co-hosted apps on same origin may collide after rewrites |

### 7.2. `proxy_redirect` and `proxy_cookie_path` are partial measures

~~~nginx
location /store/ {
    proxy_pass http://127.0.0.1:8080/shop/;

    # Example if backend returns absolute Location from internal origin.
    proxy_redirect http://127.0.0.1:8080/shop/ /store/;

    # Rewrites cookie Path; does not rewrite URLs inside HTML/JSON.
    proxy_cookie_path /shop /store;
}
~~~

Limitations:

- `proxy_redirect` rewrites only select redirect response headers—not HTML or JavaScript.
- That rule matches only one `Location` form; if the backend emits `https://shop.example.test/shop/login`, test and adjust accordingly.
- `proxy_cookie_path` alters `Set-Cookie Path` only—not links or cookie names.
- Relative redirects like `Location: /shop/login` may need explicit handling.
- Broad body-rewrite regexes risk corrupting JS, signatures, caches, or business payloads.

**Whenever you have the choice, deploying the app under Context `/store` is simpler and more durable.**

## 8. Apache httpd: `ProxyPass` and `ProxyPassReverse`

Apache HTTP Server uses `mod_proxy`/`mod_proxy_http` for reverse proxying. Example with matching public and backend prefixes:

~~~apache
<VirtualHost *:443>
    ServerName shop.example.test

    SSLEngine on
    SSLCertificateFile    /etc/httpd/tls/shop.crt
    SSLCertificateKeyFile /etc/httpd/tls/shop.key

    ProxyPreserveHost On

    ProxyPass        "/shop/" "http://127.0.0.1:8080/shop/"
    ProxyPassReverse "/shop/" "http://127.0.0.1:8080/shop/"

    RequestHeader set X-Forwarded-Proto "https"
    RequestHeader set X-Forwarded-Port "443"
</VirtualHost>
~~~

Ensure required modules are enabled, configure a default vhost, TLS, and validate client `Host` headers.

### 8.1. Two directives with distinct jobs

- `ProxyPass` defines inbound request mapping.
- `ProxyPassReverse` rewrites redirect response headers (`Location`, `Content-Location`, `URI`) so browsers do not get redirected to the upstream.
- `ProxyPassReverse` never alters URLs inside HTML bodies, CSS, JSON, or JS.
- `ProxyPassReverseCookiePath` and `ProxyPassReverseCookieDomain` rewrite cookie path/domain when needed.

Example mapping public `/store` to backend `/shop`:

~~~apache
ProxyPass        "/store/" "http://127.0.0.1:8080/shop/"
ProxyPassReverse "/store/" "http://127.0.0.1:8080/shop/"
ProxyPassReverseCookiePath "/shop" "/store"
~~~

Never assume `ProxyPassReverse` makes everything work automatically. Test HTML links, SPAs, SSO, sessions, and live redirects.

### 8.2. Safety condition on `ProxyPreserveHost`

`ProxyPreserveHost On` passes the client's `Host` to Tomcat. This helps when the app needs the public host, yet if the proxy accepts arbitrary `Host` values, the app can generate password-reset links or redirects pointing to an attacker domain. Enforce vhost/`Host` allowlists at the edge.

## 9. TLS termination affects scheme, host, and port

Common layout:

~~~text
Browser --HTTPS:443--> Reverse proxy --HTTP:8080--> Tomcat
~~~

If Tomcat is not proxy-aware, the app sees:

~~~text
getScheme()      = http
isSecure()       = false
getServerName()  = tomcat.internal
getServerPort()  = 8080
~~~

Consequences:

- Redirects to `http://tomcat.internal:8080`.
- Broken OAuth callback URIs.
- `Secure` cookies not issued properly under certain frameworks/configs.
- Absolute links exposing internal hosts.
- WebSocket URLs using `ws://` instead of `wss://`.

`proxy_pass` alone does not fix Servlet API values. Configure proxy awareness in Tomcat or the framework.

## 10. `RemoteIpValve` and forwarding headers

Tomcat 10.1 includes `org.apache.catalina.valves.RemoteIpValve` to interpret metadata set by trusted reverse proxies.

Illustrative fragment:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           protocolHeaderHttpsValue="https"
           httpsServerPort="443"
           portHeader="x-forwarded-port" />
</Host>
~~~

This is not a full `server.xml`. Depending on architecture, place the Valve on `Engine`, `Host`, or `Context` with appropriate scope.

### 10.1. Trust only verified proxies

Internet clients can send forged headers themselves:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.example.test
~~~

Therefore:

1. Block clients from reaching internal Connectors directly.
2. Edge overwrites client-sent forwarded headers rather than forwarding them verbatim.
3. Configure `internalProxies`/`trustedProxies` to match real proxy IPs/subnets and topology.
4. Never set `internalProxies=".*"` to trust every source.
5. Test multi-proxy chains, IPv4/IPv6, and spoofed headers.
6. Never rely on unverified forwarded client IPs alone for admin authorization.

### 10.2. `X-Forwarded-Prefix` does not change Tomcat's Context path

`RemoteIpValve` does not turn `request.getContextPath()` from `/shop` into `/store` based on `X-Forwarded-Prefix`. Some frameworks offer external-prefix support, but it is framework-specific and must be tested.

If the proxy shifts the prefix:

~~~text
X-Forwarded-Prefix: /store
Tomcat Context:     /shop
~~~

having the header present does not guarantee JSPs, Servlets, or frameworks will emit `/store` links.

### 10.3. `hostHeader` and `portHeader`

`RemoteIpValve` can read forwarded host/port per contract. When enabling `hostHeader="x-forwarded-host"`, ensure the proxy restricts allowed host values. Never generate sensitive URLs from un-allowlisted hosts.

## 11. Connector `proxyName`, `proxyPort`, `scheme`, and `secure`

When an app serves **one fixed public origin**, you can set proxy attributes directly on the HTTP Connector:

~~~xml
<Connector address="127.0.0.1"
           port="8080"
           protocol="HTTP/1.1"
           proxyName="shop.example.test"
           proxyPort="443"
           scheme="https"
           secure="true" />
~~~

| Attribute | Function |
|---|---|
| `address` | Interface the Connector binds to |
| `proxyName` | Public host exposed on requests |
| `proxyPort` | Public port |
| `scheme` | Scheme reported by Servlet API |
| `secure` | Secure flag reported by Servlet API |

If Tomcat runs on a different machine from Nginx, `address="127.0.0.1"` will not work; bind a private IP with firewalling. Across multiple public origins/schemes on one Connector, static settings become wrong; design dynamic forwarded metadata with proper trust boundaries.

Never set `secure=true` to "encrypt" plaintext public HTTP. These attributes only change request representation; real transport protection comes from TLS and network security.

## 12. Redirects and `Location` across multi-tier systems

Redirects can be emitted by:

- Nginx or Apache HTTP Server.
- Tomcat Mapper appending a trailing slash.
- Servlet `sendRedirect()`.
- Security frameworks redirecting to login.
- OIDC/OAuth2 clients.
- Frontend/router URL canonicalization.

### 12.1. Inspecting redirects step by step

~~~bash
# Inspect response headers only.
curl --head --silent --show-error \
  https://shop.example.test/shop/

# Trace redirect chain.
curl --location --verbose \
  https://shop.example.test/shop/
~~~

`Location` values to distinguish:

~~~text
Location: /shop/login
Location: https://shop.example.test/shop/login

# Signs of misconfiguration:
Location: http://tomcat.internal:8080/shop/login
Location: /shop/login  (wrong if public route allows only /store)
~~~

If the proxy redirects `/shop` → `/shop/` while the app redirects the reverse direction, a loop results.

### 12.2. Picking a public base URL for sensitive links

Password-reset links, SSO callbacks, and email confirmations should rely on a configured canonical public origin/path or a validated allowlist. Never trust `request.getServerName()` blindly if the proxy lets clients supply arbitrary `Host` headers.

## 13. Session cookies and `Path` when rewriting prefixes

`JSESSIONID` carries a `Path` telling browsers which URLs should include the cookie:

~~~http
Set-Cookie: JSESSIONID=REDACTED; Path=/shop; Secure; HttpOnly
~~~

If public URLs start with `/store`, a `Path=/shop` cookie **will not** be sent on `/store/cart` requests. Symptoms include repeated login prompts, lost sessions, or a brand-new session cookie on every request.

### 13.1. Choosing the right fix

- Best option: align Context path with public path so cookie `Path` matches naturally.
- If prefixes must differ: configure the app's cookie path to match the public prefix or rewrite `Set-Cookie Path` at the proxy per policy.
- Verify `Domain`, `Secure`, `HttpOnly`, and `SameSite`.
- Avoid widening every cookie's `Path` to `/` unnecessarily, which leaks cookies into sibling Contexts.
- If multiple apps on one origin share the name `JSESSIONID`, watch for cookie `Path`/name collisions.

**Never enable `;jsessionid=...` URL session rewriting to compensate for a broken cookie `Path`.** Putting session IDs in URLs risks leakage via logs, browser history, `Referer`, and bookmarks.

### 13.2. Sticky sessions differ from path rewriting

Load balancers use sticky sessions to pin clients to one Tomcat node—they do not rewrite cookie `Path` or URLs. `jvmRoute` and session ID route suffixes support affinity in compatible setups, not public URL prefixes.

## 14. Static assets and SPA base paths

An index page may render `200` while everything else returns `404`:

~~~text
GET /store/             -> 200
GET /shop/assets.js     -> 404
GET /assets/site.css    -> 404
GET /shop/api/orders    -> 404
GET /shop/ws            -> 404
~~~

### 14.1. Relative URLs and trailing slashes

In HTML:

~~~html
<script src="assets/app.js"></script>
~~~

Browsers resolve relative references differently depending on the trailing slash:

- Page `/shop/` → `/shop/assets/app.js`.
- Page `/shop` → `/assets/app.js`, treating `shop` as a leaf resource name.

Maintain an explicit canonical redirect policy for `/shop` vs. `/shop/`. Test `301`/`302`/`307`/`308` behavior, especially with `POST`/`PUT` and caching.

### 14.2. SPAs with configurable base paths

React/Vue/Angular apps and bundlers have router basenames, asset public paths, API base URLs, and service-worker scopes. Changing a proxy prefix without updating those breaks lazy-loaded chunks, deep links, or login pages.

For SPA deep links like `/shop/orders/12`, browser reloads send HTTP requests to the backend. Without a configured fallback, client routes return `404`. Configure history fallbacks carefully so they never swallow APIs or static files and never bypass authorization.

## 15. OAuth/OIDC, SSO, and callback URLs

OAuth/OIDC/SAML providers enforce exact registered callback URLs. Example:

~~~text
Registered:
https://shop.example.test/shop/login/oauth2/code/idp

Generated wrongly by app:
http://tomcat.internal:8080/shop/login/oauth2/code/idp

Or after public prefix change:
https://shop.example.test/shop/login/oauth2/code/idp
(when public route actually expects /store/...)
~~~

Checklist of places to review:

- Login redirect URI.
- Logout / post-logout URLs.
- OAuth/OIDC/SAML callbacks.
- Password-reset and email links.
- Cookie `SameSite` settings for cross-site auth flows.
- CSRF state/session cookies.
- Webhook callback URLs.
- Framework application base URI.

Never build sensitive links from unverified `X-Forwarded-Host` or `X-Forwarded-Prefix` headers.

## 16. Load balancing across multiple Tomcat nodes

A load balancer may distribute traffic as:

~~~mermaid
flowchart LR
    C["Browser /shop/*"] --> L["Load balancer"]
    L --> A["Tomcat A: /shop"]
    L --> B["Tomcat B: /shop"]
    A --> S["Session store/replication if needed"]
    B --> S
~~~

All nodes must stay identical across:

- Context path.
- WAR version / feature compatibility.
- Health endpoints and readiness semantics.
- Cookie/session settings.
- Proxy-aware scheme/host/port.
- Session affinity or session replication/shared store.
- Redirects, static assets, and API bases.

If node A serves `/shop` while node B serves `/store`, intermittent `404`s appear depending on LB routing.

### 16.1. Draining during deploys

1. Remove one node from the load balancer.
2. Let in-flight requests finish within a bounded window.
3. Deploy the WAR to the exact Context, wait for startup, and verify readiness.
4. Test redirects, login/cookies, assets, and callbacks.
5. Return the node to the pool once checks PASS.
6. Repeat for remaining nodes while monitoring session behavior and latency.

A `200` from the Tomcat Connector alone does not prove the app is ready.

## 17. WebSockets through proxies and prefixes

Tomcat can serve WebSocket endpoints such as `/shop/ws`. When browsers use HTTPS, frontend WebSocket connections normally use `wss://`.

Nginx handles HTTP/1.1 upgrades with the right headers:

~~~nginx
# map belongs in http scope, not inside location.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/tls/shop.crt;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location /shop/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host shop.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 3600s;
    }
}
~~~

Set timeouts around actual heartbeat/lifecycle behavior rather than arbitrarily. If the public URL uses `/store/ws` while the backend uses `/shop/ws`, align both path and scheme across proxy and frontend. Do not rely on HTTP redirects to repair WebSocket handshakes reliably.

## 18. Tomcat `RewriteValve` vs. reverse proxy rewrites

Tomcat provides `org.apache.catalina.valves.rewrite.RewriteValve` for container-level rewrites/redirects. Do not confuse it with:

- `ProxyPass` or Nginx `proxy_pass`: rewriting at the reverse proxy.
- Framework routers: internal application routing.
- Servlet URL encoding: embedding session IDs in URLs when tracking modes permit.

If the proxy already rewrites `/store` → `/shop`, adding a `RewriteValve` rewriting `/shop` → `/store` can create loops or break Context mapping.

Before using `RewriteValve`:

1. Decide whether the Valve belongs on `Host` or `Context`.
2. Verify what path format rules receive at that scope.
3. Verify conditions, ordering, query strings, and redirect semantics.
4. Test login/security constraints and static assets.
5. Never copy Apache `mod_rewrite` syntax blindly without checking Tomcat docs.
6. Write regression tests covering both proxy and container together.

Prefer one canonical mapping owner rather than stacking unowned rewrite rules.

## 19. Security risks when proxy and Tomcat normalize URLs differently

Dot segments (`..`), percent-encoding, and path parameters can be parsed differently across hops:

| Lab probe URI | Risk |
|---|---|
| `/shop/../admin` | Dot-segment normalization |
| `/shop/%2e%2e/admin` | Encoded dots |
| `/shop/a%2fb` | Encoded slash shifting segment boundaries |
| `/shop/a%5cb` | Backslash ambiguity |
| `/shop//admin` | Double slashes |
| `/shop/..;v=1/admin` | Semicolon path-parameter mismatch |
| `/shop/%252e%252e%252fadmin` | Double decoding |
| `/SHOP/admin` | Case-sensitive vs. case-insensitive matching |
| `/shop;jsessionid=.../admin` | Path session token vs. route matching |

Run such probes strictly in authorized labs or test environments. Align Tomcat HTTP Connector options like `allowBackslash`, `encodedSolidusHandling`, and `encodedReverseSolidusHandling` with your proxy's policy. If the proxy enforces route rules on unnormalized paths while Tomcat resolves a different resource, authorization bypasses can occur.

**Never rely on proxy path rules as your sole authorization control.** Sensitive resources must enforce role/ACL checks inside the container or application, and Manager/Host Manager must sit behind dedicated network controls.

## 20. Header forwarding in multi-proxy topologies

Topologies may look like:

~~~text
Browser -> CDN -> WAF -> Ingress -> Nginx -> Tomcat
~~~

Common headers:

| Header | Purpose | Key reminder |
|---|---|---|
| `X-Forwarded-For` | Client/proxy IP chain | Trust only verified hops |
| `X-Forwarded-Proto` | Client scheme | Edge must overwrite from verified connection |
| `X-Forwarded-Host` | Public host | Enforce host allowlists; prevent header injection |
| `X-Forwarded-Port` | Public port | Stay aligned with scheme and origin |
| `X-Forwarded-Prefix` | Public prefix for select frameworks | Tomcat does not turn it into Context path |
| `Forwarded` | RFC 7239 standard | Support depends on proxy/framework/config |

If Nginx receives `X-Forwarded-Proto` from a TLS-terminating CDN and overwrites it using its internal HTTP `$scheme`, it mistakenly sends `http`. Conversely, blindly trusting Internet-facing headers enables spoofing. Define a clear trusted-hop model, overwrite untrusted headers at the boundary, and test hop by hop.

## 21. Troubleshooting: locating which layer changed the path

When hitting `404`s, login drops, or redirect loops, inspect layer by layer:

| Layer | Data to collect |
|---|---|
| Browser | Address bar URL, `Location`, `Set-Cookie`, network waterfall, WS handshake |
| CDN/WAF | Public URI, edge redirects/cache hits, status |
| Proxy | Inbound URI, upstream URI, upstream status, target node |
| Tomcat | Context path, request scheme/name/port, Context startup logs |
| App | Servlet mapping, base URL, routes, release ID |
| Session | Cookie name/path/domain, sticky routing/replication |
| IdP | Registered redirect URI vs. live callback |
| Deploy | WAR name, Context descriptor, version/digest |

### 21.1. Common failure table

| Symptom | Likely cause | Fix |
|---|---|---|
| `/shop/` returns 404 via proxy, 200 directly | Proxy strips prefix, turning `/shop/x` into `/x` | Fix URI on `proxy_pass` |
| `/shop` and `/shop/` behave differently | Trailing slash and relative asset URLs | Controlled canonical redirect |
| HTML returns 200, JS/CSS return 404 | Hardcoded root asset paths or wrong SPA base | Use public base / context-aware paths |
| Login loops | Cookie `Path`/`Domain`/`Secure`/`SameSite` mismatch | Inspect `Set-Cookie` and `Cookie` |
| Redirect to `http://...:8080` | Tomcat not proxy-aware | `RemoteIpValve`/Connector and trusted headers |
| Redirect to `/shop` when public is `/store` | Internal Context differs from prefix | Align Context or configure external base URL |
| OAuth callback mismatch | Wrong public scheme/host/path | Align callback/SSO base URL |
| WebSocket 400/404 | Wrong path or missing `Upgrade` headers | Check `wss`/route/`Upgrade` |
| Intermittent failures | Nodes have divergent Context paths/versions | Compare all nodes and check affinity |
| Multiple `JSESSIONID`s on same host | Cookie `Path`/name collision | Isolate paths and clean up cookies |
| Redirect loops | Proxy and app fight over slash, scheme, or prefix | Trace every `Location` header |
| Admin route bypassed | URL normalization mismatch | Enforce final authorization in app; align proxy/Tomcat configs |

Never include raw cookies, `Authorization`, session IDs, or tokenized queries in diagnostic reports.

### 21.2. Inspecting redirects with `curl`

~~~bash
# Do not skip TLS verification.
curl --head --silent --show-error \
  https://shop.example.test/shop/

curl --location --verbose \
  https://shop.example.test/shop/

# URI normalization test: authorized labs only.
curl --path-as-is --include \
  https://shop.example.test/shop/../admin
~~~

Never use `curl -k`/`--insecure` to excuse invalid certificates in production.

## 22. Rolling out a public prefix change

Suppose requirements change the public prefix from `/shop` to `/store`.

### 22.1. Three strategies

**A. Change Context to match public.** Deploy the WAR/descriptor at `/store` and have the proxy pass prefixes unchanged. Simplest long-term operations, though legacy client URLs must be accounted for.

**B. Keep Context and configure external prefix.** Proxy maps `/store` → `/shop`, while app/framework builds all links, redirects, and cookies under `/store`. More complex, especially across JSPs, SPAs, and SSO.

**C. Add compatibility redirects.** Gradually steer old URLs to the new public path. Watch out for permanent `301`/`308` caching, `POST`/`PUT`/webhooks that ignore redirects, and active sessions.

### 22.2. Safe rollout sequence

1. Inventory every public route, callback, asset, and client integration.
2. Decide canonical origin/prefix and mapping ownership.
3. Prepare coordinated proxy/app/IdP/cookie updates.
4. Deploy to production-like staging with real TLS and proxy chains.
5. Verify redirects, sessions, deep links, APIs, WebSockets, and security.
6. Use canary/rolling rollout keeping nodes consistent on Context/version.
7. Retain rollback artifacts/proxy configs and plan session transition.
8. Monitor 3xx/4xx/5xx, login errors, callbacks, and asset loads.
9. Verify legacy aliases/redirects before retiring them.
10. Update operations runbooks and route matrices.

## 23. Lab: observing Context paths behind a proxy

Use Tomcat 10.1, Java 17/21, and Nginx in a lab. Deploy `shop.war` exposing:

- `/shop/`: HTML page containing a `cart` link and static assets.
- `/shop/login`: test redirect and session cookie endpoint.
- `/shop/assets/app.js`: static asset.
- `/shop/health/ready`: readiness endpoint.
- `/shop/debug-path`: prints only scheme/name/port/Context path—never tokens.

### Step 1: Safe lab observation Servlet

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/debug-path")
public class PathDebugServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("scheme=" + request.getScheme());
        response.getWriter().println("secure=" + request.isSecure());
        response.getWriter().println("host=" + request.getServerName());
        response.getWriter().println("port=" + request.getServerPort());
        response.getWriter().println("context=" + request.getContextPath());
        response.getWriter().println("servlet=" + request.getServletPath());
    }
}
~~~

This is a lab-only diagnostic endpoint. Never expose it in production.

### Step 2: Keep matching prefix

~~~nginx
location /shop/ {
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header Host shop.example.test;
    proxy_set_header X-Forwarded-Proto https;
}
~~~

With proxy-aware Tomcat, expected output:

~~~text
scheme=https
secure=true
host=shop.example.test
port=443
context=/shop
servlet=/debug-path
~~~

If `http`/`8080` appears, inspect forwarded metadata and Connector config. If deployed as `ROOT.war`, `context` is empty string.

### Step 3: Introduce a mismatched prefix

~~~nginx
location /store/ {
    proxy_pass http://127.0.0.1:8080/shop/;
}
~~~

Visit `/store/debug-path`. Tomcat still returns `context=/shop`. Inspect HTML links, cookie `Path`, and redirects; note every place still leaking `/shop`.

### Step 4: Fix cleanly

Redeploy the WAR at Context `/store` and align the proxy:

~~~nginx
location /store/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

If keeping backend `/shop`, configure and test your framework's external-base-URL support across all responses rather than merely sending `X-Forwarded-Prefix`.

### Step 5: Verify responses, sessions, and security

~~~bash
curl --include --silent --show-error \
  https://shop.example.test/store/

curl --location --verbose \
  https://shop.example.test/store/login

# Probe only in authorized labs.
curl --path-as-is --include \
  https://shop.example.test/store/../admin
~~~

Use browser DevTools to verify `Location`, `Set-Cookie`, `Cookie`, assets, WebSockets, and OAuth callbacks. Redact session IDs before saving outputs.

### Step 6: Acceptance matrix

| Scenario | Expected |
|---|---|
| `/store` and `/store/` | Valid canonical URL, no loops |
| Deep links | No lost Context/public prefix |
| Redirects | `Location` uses public origin/path |
| HTML links and forms | Never point to backend prefix |
| CSS/JS/chunks | `200` with right Content-Type |
| Login/logout | Accurate cookie `Path`/`Domain`/`Secure` |
| SSO | Accurate redirect/callback URI |
| WebSocket | Accurate `wss://` and path |
| Multiple Tomcat nodes | Identical Context path and release ID |
| Encoded URLs/traversal | No route or authorization bypass |
| Readiness/rollback | Plan exists and tests PASS |

## 24. Production checklist

### URLs, proxy, and Tomcat

- [ ] Canonical public origin and prefix documented in release/config.
- [ ] Context path verified on every node, including `ROOT` if applicable.
- [ ] `proxy_pass`/`ProxyPass` checked carefully including trailing slashes.
- [ ] If public prefix differs from Context, app/framework builds response URLs for public paths.
- [ ] No double rewrites causing loops or broken Context mappings.
- [ ] Proxy does not expose Manager/Host Manager outside management networks.
- [ ] Encoded separators, semicolons, and path normalization tested.

### Scheme, host, and security

- [ ] Public origin uses HTTPS with valid certificates.
- [ ] `getScheme()`, `isSecure()`, `getServerName()`, `getServerPort()` match expected public values.
- [ ] Proxy overwrites forwarded headers from untrusted clients.
- [ ] `RemoteIpValve` / Connector proxy attributes fit topology.
- [ ] Host allowlist blocks host-header injection.
- [ ] `X-Forwarded-Prefix` is never assumed to change Context path automatically.
- [ ] Authorization enforced at application/container, not just proxy routes.

### Responses and sessions

- [ ] `Location` never leaks backend host/port/path.
- [ ] Cookie `Path`, `Domain`, `Secure`, `HttpOnly`, and `SameSite` are accurate.
- [ ] URL session rewriting is not used to mask broken cookie paths.
- [ ] HTML, forms, JS API bases, and SPA routers use the right public prefix.
- [ ] OAuth/SSO callbacks and logout URLs tested.
- [ ] WebSocket endpoints, `Upgrade` headers, and timeouts align.
- [ ] CDNs/caches never store internal paths or session tokens.

### Releases and operations

- [ ] Backend nodes run uniform Contexts and versions.
- [ ] Sticky sessions/replication designed independently from path rewrites.
- [ ] Canary, drain, health checks, smoke tests, and rollback in place.
- [ ] Logs and metrics capture public route, upstream, and target node without leaking tokens.
- [ ] URL/slash/prefix test matrix and runbook maintained across proxy/Tomcat upgrades.

## 25. Outcomes to achieve after this lesson

Learners should be able to:

1. Distinguish public origin, public prefix, Tomcat Context path, Servlet mapping, and path info.
2. Infer standard Contexts from WAR/descriptor names, understanding `ROOT` and parallel deployment.
3. Predict request URIs produced by Nginx `proxy_pass` with and without upstream URIs.
4. Configure Apache `ProxyPass`/`ProxyPassReverse` accurately and know their limits on response bodies.
5. Align scheme/host/port via `RemoteIpValve` or Connector proxy attributes.
6. Explain why `X-Forwarded-Prefix` does not alter `getContextPath()` by default.
7. Verify redirects, cookie `Path`, assets, SPAs, SSO callbacks, and WebSockets across prefix shifts.
8. Separate path rewriting from load balancing, sticky sessions, and session replication.
9. Recognize URL normalization mismatches and enforce authorization at the resource layer.
10. Build acceptance matrices, rollouts, and rollbacks when changing Context paths in production.

Key reminder: **Having the proxy route inbound requests to the right Servlet solves only half the problem.** The application must also emit every URL, redirect, and cookie for the public path browsers actually visit, backed by consistent access controls and network policies across all nodes.

## References

- [Apache Tomcat 10.1 — Proxy Support How-To](https://tomcat.apache.org/tomcat-10.1-doc/proxy-howto.html): `proxyName`, `proxyPort`, `scheme`/`secure`, and proxy integration.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): `appBase`, `autoDeploy`, and Host behavior.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context descriptors and session cookies.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): request parsing and proxy attributes.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): `RemoteIpValve` and trusted proxy handling.
- [Apache Tomcat 10.1 — Rewrite Valve](https://tomcat.apache.org/tomcat-10.1-doc/rewrite.html): container-level rewrite and redirect rules.
- [Apache Tomcat 10.1 — Cluster How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): node/session routing.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, `proxy_redirect`, `proxy_cookie_path`.
- [Apache HTTP Server 2.4 — mod_proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html): `ProxyPass`, `ProxyPassReverse`, cookie `Path` rewriting.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Context path, Servlet mapping, and redirect behavior.
