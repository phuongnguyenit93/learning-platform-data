# Redirect URLs, context paths, and proxy-added prefixes

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection in Spring Security for both Servlet and Reactive.  
> **Focus:** Restoring and generating accurate public URLs when a reverse proxy adds or strips path prefixes, distinguishing **public URL**, **Servlet context path**, **WebFlux base path**, **forwarded prefix**, and redirect types; avoiding broken routes, OAuth2 callbacks, cookie Paths, and CSRF protection scopes.

## 1. Learning outcomes

After this lesson, learners can:

1. Distinguish `scheme://host:port` (origin), `context path`, `servlet path`, handler path, public URL, and backend URI.
2. Explain the differences between a proxy **preserving the prefix**, a proxy **stripping the prefix**, and an application **owning the prefix** via context/base path config.
3. Predict the impact of a trailing `/` on `proxy_pass` inside an Nginx `location` block with a prefix.
4. Configure `X-Forwarded-Prefix` properly when a reverse proxy strips a path segment; understand why not to send it arbitrarily and never trust it from clients.
5. Use `ForwardedHeaderFilter`/Servlet containers or `ForwardedHeaderTransformer`/WebFlux according to Spring Boot version capabilities.
6. Distinguish relative redirects, root-relative redirects, absolute redirects, `Location` responses, and context-relative paths.
7. Recognize errors like missing `/portal`, duplicated `/portal/portal`, wrong HTTPS/host/port, OAuth2 redirect URI mismatches, and redirect loops.
8. Verify `SecurityFilterChain`/`SecurityWebFilterChain`, CSRF, CORS, HSTS, and cookie `Path`/`Secure`/`SameSite` across public URLs behind a proxy.
9. Write regression tests for Servlet, Reactive, real proxies, and anti-spoofing of forwarding headers.
10. Establish a **URL contract between edge and application** to avoid ad-hoc patches across individual controllers.

**Key point:** Never let the proxy, Spring Boot, controllers, and Spring Security **all prepend a prefix independently**. Pick one clear URL model and test from browser to handler as well as back from `Location`/`Set-Cookie` to the browser.

## 2. One public URL can become several internal paths

Suppose a user opens:

```text
https://portal.example.test:8443/academy/courses/42
```

The parts include:

| Component | Value | Meaning |
|---|---|---|
| Public scheme | `https` | Protocol used by the browser |
| Public host | `portal.example.test` | Host permitted by the edge |
| Public port | `8443` | External port, **not 443** |
| Public origin | `https://portal.example.test:8443` | Scheme + host + port |
| Public prefix | `/academy` | URL prefix visible to the browser |
| Public resource path | `/courses/42` | Path to the resource inside the app |
| Public URL | `https://portal.example.test:8443/academy/courses/42` | Actual address accessed by the user |
| Backend socket | `app.internal:8080` | Where the proxy connects |
| Backend path (if prefix stripped) | `/courses/42` | URI received by Spring over the network |
| Backend path (if prefix preserved) | `/academy/courses/42` | URI received by Spring if proxy does not strip |

`https://portal.example.test` and `https://portal.example.test:8443` are **two distinct origins**. By contrast, `/academy` is not part of the origin; it belongs to the **base URL/path**.

A proxy may preserve or strip `/academy`:

```mermaid
flowchart LR
    B["Browser\n/academy/courses/42"] --> P{"Reverse proxy"}
    P -->|"Preserve"| A["Backend\n/academy/courses/42"]
    P -->|"Strip"| C["Backend\n/courses/42"]
    A --> D["App maps under /academy"]
    C --> E["App maps under /"]
```

Both designs can be valid. Failures happen when the proxy picks one design while Spring/controllers/security matchers assume the other.

### 2.1. Four things to distinguish immediately

- **Public prefix:** The URL segment the user types, e.g., `/academy`.
- **Backend request path:** The HTTP path after proxy rewriting, e.g., `/courses/42`.
- **Application context path or base path:** Framework/container routing config on the backend; does not have to match the public prefix.
- **Forwarded prefix:** Metadata asserted by a trusted proxy, typically `X-Forwarded-Prefix: /academy`, so the framework can reconstruct external URLs where supported.

**You cannot deduce the Servlet context path merely by looking at the browser URL.** A Spring MVC app can deploy at context root `/` in Tomcat while still appearing in browsers under `/academy` because the proxy strips the prefix.

## 3. Three URL architecture models to choose from

### 3.1. Model A — Proxy preserves the public prefix

```text
Browser:  GET https://portal.example.test:8443/academy/courses/42
Proxy:    forwards GET /academy/courses/42
Backend:  GET /academy/courses/42
```

In this model, the **application/container** must recognize `/academy` as part of routes or context path. Example in Servlet Boot:

```yaml
server:
  servlet:
    context-path: /academy
```

With this configuration, controller handlers can map `/courses/{id}`; the container mounts context path `/academy`.

**Note:** `server.servlet.context-path` configures a **Servlet web application**. Do not copy that property into WebFlux/Reactor Netty expecting identical behavior.

Pros: public URL closely matches upstream URL, minimal custom prefix metadata. Cons: changing the public prefix may require updating deployment/config or how the app serves its context.

### 3.2. Model B — Proxy strips public prefix and asserts `X-Forwarded-Prefix`

```text
Browser:  GET https://portal.example.test:8443/academy/courses/42
Proxy:    forwards GET /courses/42
Backend:  GET /courses/42
Header:   X-Forwarded-Prefix: /academy
```

The app maps at the backend root (Servlet context `""` or WebFlux root base path). The proxy owns rewrite rules and reports the public prefix to the framework for building URLs/redirects.

Pros: one root backend app can be published under different prefix routes, provided tenant/routing and security policies are designed properly. Cons: requires trusted forwarding **and** explicit framework/server prefix support.

Important:

- `X-Forwarded-Prefix` is a convention, **not a `host/proto` parameter of RFC 7239**.
- It **has no effect** if the stack does not apply forwarded prefixes.
- It can influence URIs/context paths used by the framework; do not assume every security matcher adapts identically.
- Never allow clients to choose `X-Forwarded-Prefix`.
- Do not simultaneously set `server.servlet.context-path=/academy` when the proxy already strips `/academy`, unless intentionally designed and tested.

### 3.3. Model C — Application owns its base path; proxy does not strip

Similar to A on the wire, yet notice how each stack configures it:

- Servlet: `server.servlet.context-path=/academy` is a container-managed context root.
- WebFlux: `spring.webflux.base-path=/academy` configures the WebFlux base path in supporting Spring Boot versions.
- Spring MVC can also place prefixes on controller annotations/mappings or route groups, which **differs** from a Servlet context path.

Do not treat these three as identical. For example, context path affects `request.getContextPath()` and cookie/context-root URLs; controller mapping affects only handler routes without changing the Servlet context path.

### 3.4. Design matrix to avoid double-prefixing

| Proxy | Backend mapping | Forwarded prefix | Expected outcome |
|---|---|---|---|
| Preserves `/academy` | Context/base path `/academy` | Do not add duplicate prefix unnecessarily | Public URL has one `/academy` |
| Strips `/academy` | Backend root `/` | `/academy` when framework needs it | Public redirects have one `/academy` |
| Preserves `/academy` | Backend root maps `/academy/**` directly | Unneeded if app builds public URLs accurately | Test URI builders and routes |
| Strips `/academy` | Context path still `/academy` | `/academy` | **Likely 404/broken redirects/double prefix** |
| Preserves `/academy` | Context `/academy` | Adds `/academy` again | **Likely `/academy/academy` duplication** |
| Strips `/academy` | Root `/` | Missing/disabled forwarded prefix | Handler may run yet redirects **drop `/academy`** |

This table is a **predictive model**, not a substitute for testing: exact output depends on Spring/Boot version, URI builders, and server.

## 4. Nginx `proxy_pass`: a single slash can change the URI

With a typical prefix location:

### 4.1. No URI suffix: preserves request URI

```nginx
location /academy/ {
    proxy_pass http://app.internal:8080;
}
```

In a `proxy_pass` without a URI component, requests matching `/academy/courses/42` are forwarded with their matching URI intact upstream. Spring must handle `/academy/courses/42`.

### 4.2. With `/` URI suffix: replaces the location prefix

```nginx
location /academy/ {
    proxy_pass http://app.internal:8080/;
}
```

With a static prefix `location` as shown, the `/academy/` portion is replaced by `/`, so upstream receives:

```text
/courses/42
```

**Warning:** This rule illustrates static prefix `location` + explicit URI `proxy_pass`. Nginx has further nuances with regex locations, variables, `rewrite ... break`, encoded paths, and normalization; never blindly generalize "adding a slash always strips the prefix" across all configs.

### 4.3. Watch out for `/academy` without a trailing slash

Two URLs:

```text
/academy
/academy/
```

can be handled differently. Nginx has auto-trailing-slash redirect behavior in some `location /academy/` blocks with `proxy_pass`; however, do not rely on implicit behavior for login/POST or OAuth callbacks.

Decide explicitly:

- Should public `/academy` redirect to `/academy/` or serve a page?
- Which redirect status code is used?
- Is the `POST` method preserved?
- Do cookie Path and CSRF token flows survive the redirect?
- Does `Location` preserve `https://host:port` and the prefix?

If a redirect is needed, enforce the policy at **one layer**, avoiding ping-pong redirects between edge and Spring.

### 4.4. Trailing slashes are no substitute for security design

A user may call:

```text
/academy/api/web/orders
/academy/api/m2m/orders
/academy/integrations/webhook
```

When the proxy rewrites, Spring Security matchers must evaluate **the actual path observed by the framework**. Especially if a bearer-only API disables CSRF while web endpoints use session cookies, never let rewrites send requests into the wrong chain.

## 5. Servlet: `contextPath`, `servletPath`, and `requestURI` differ

In Servlet MVC, requests expose:

```java
request.getContextPath();
request.getServletPath();
request.getPathInfo();
request.getRequestURI();
request.getRequestURL();
request.getScheme();
request.getServerName();
request.getServerPort();
```

For a Servlet app deployed at context `/academy`, `DispatcherServlet` mapped at root, and route `/courses/42`:

```text
Public:               /academy/courses/42
Servlet context path:  /academy
Handler route:         /courses/42
Servlet path:          depends on DispatcherServlet mapping
PathInfo:              depends on servlet mapping; may be null
Request URI:           /academy/courses/42
```

**Never hardcode `getServletPath() == "/courses/42"` across all deployments.** That value depends on the servlet's URL pattern; with mappings other than `/`, `/*`, or custom servlet names, results change.

### 5.1. Test-only probe controller

```java
import java.util.LinkedHashMap;
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletPathProbe {

    @GetMapping("/__test/path")
    Map<String, Object> path(HttpServletRequest request) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("scheme", request.getScheme());
        result.put("host", request.getServerName());
        result.put("port", request.getServerPort());
        result.put("contextPath", request.getContextPath());
        result.put("servletPath", request.getServletPath());
        result.put("pathInfo", request.getPathInfo());
        result.put("requestURI", request.getRequestURI());
        return result;
    }
}
```

This example uses `LinkedHashMap` instead of `Map.of` because `getPathInfo()` can return `null`. This probe is strictly for internal testing/staging; never expose infrastructure metadata publicly in production.

When framework forwarding is enabled, values seen by the probe may come from a **wrapped request**, not the raw container request. Compare results against the running topology and version rather than treating the probe itself as proof of the trust boundary.

### 5.2. `server.servlet.context-path` is not `X-Forwarded-Prefix`

`server.servlet.context-path=/academy`:

- Defines the Servlet deployment context inside the container.
- Affects container-received URLs, context root, and application path calculations.
- Does not state whether a proxy stripped or preserved a prefix.

`X-Forwarded-Prefix: /academy`:

- Is per-request **metadata** from a reverse proxy.
- Matters only if an actual Spring/container component is configured to process it.
- Must come from a trusted proxy, never self-declared by HTTP clients.
- Is not a way to "declare a permanent context path" instead of configuring the app.

If the proxy preserves `/academy` and the Servlet context is also `/academy`, an identical forwarded prefix is usually unnecessary for building URIs. If the proxy strips the prefix and the app sits at root, the framework can use the forwarded prefix to reconstruct public URLs.

### 5.3. `ForwardedHeaderFilter` for Servlet

In Spring Boot lines using the legacy property:

```yaml
# Spring Boot 2.2–4.1 (per application version)
server:
  forward-headers-strategy: framework
```

When the framework strategy applies, Servlet typically uses `ForwardedHeaderFilter` to adjust request/redirect metadata from proxy-supplied headers.

Without auto-configuration, you can declare:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.filter.ForwardedHeaderFilter;

@Bean
ForwardedHeaderFilter forwardedHeaderFilter() {
    return new ForwardedHeaderFilter();
}
```

**Pick only one registration path.** If Boot already auto-registers the filter under `framework`, do not add a duplicate bean; nor overlap a container-native valve and framework filter without explicit design and integration tests.

The filter **does not authenticate** client `X-Forwarded-Prefix`/host/proto. The edge must strip/overwrite them before requests reach the filter.

## 6. WebFlux: `contextPath` and `pathWithinApplication`

In Reactive WebFlux, apps use `ServerHttpRequest`:

```java
exchange.getRequest().getURI();
exchange.getRequest().getPath().contextPath();
exchange.getRequest().getPath().pathWithinApplication();
```

This is not the Servlet API; never extrapolate pure WebFlux behavior from `HttpServletRequest.getContextPath()`.

### 6.1. Reactive probe controller

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class ReactivePathProbe {

    @GetMapping("/__test/path")
    Map<String, Object> path(ServerWebExchange exchange) {
        URI uri = exchange.getRequest().getURI();
        return Map.of(
            "scheme", uri.getScheme(),
            "host", uri.getHost(),
            "port", uri.getPort(),
            "contextPath",
                exchange.getRequest().getPath().contextPath().value(),
            "pathWithinApplication",
                exchange.getRequest().getPath()
                    .pathWithinApplication().value());
    }
}
```

In this example, `uri.getPort()` can be `-1` when no port is explicit in the URI; that means **no explicit port**, not an actual TCP port.

### 6.2. WebFlux base path if the app owns the prefix

For example, when the proxy **does not strip** `/academy` and you want WebFlux to serve under this base path:

```yaml
spring:
  webflux:
    base-path: /academy
```

Verify this property and how it interacts with functional endpoints/router mappings on your exact Spring Boot version. Never set base path `/academy` while having the proxy strip `/academy` and expecting handler routes to match.

### 6.3. `ForwardedHeaderTransformer` when the proxy strips

In WebFlux, Spring Framework provides `ForwardedHeaderTransformer`. When Boot uses the `framework` forwarding strategy, the framework can reconstruct URI/path from forwarded metadata **before `WebFilter`s consume the request**.

If manual registration is required inside the right Reactive context:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    return new ForwardedHeaderTransformer();
}
```

Do not declare another bean alongside an auto-configured transformer. With server-native forwarding, avoid processing metadata twice. `ForwardedHeaderTransformer` is not an authentication filter and does not verify proxy CIDRs.

### 6.4. Never claim path matchers "always see the prefix"

`SecurityWebFilterChain` may use `pathMatchers("/api/web/**")` or `securityMatcher(...)`. The path evaluated by matchers depends on the request path/context path **after configured steps** and matcher semantics.

Therefore, for a browser calling:

```text
https://portal.example.test:8443/academy/api/web/orders
```

the post-strip backend may route `/api/web/orders`. Test real matchers rather than assuming you must write `/academy/api/web/**` simply because the browser sees the prefix.

## 7. Spring Boot by version: forwarding scheme, host, port, prefix

### 7.1. Spring Boot 2.2–4.1

These versions typically use:

```yaml
server:
  forward-headers-strategy: framework
```

Other choices are `native` and `none` in lines supporting this property.

- Servlet: `framework` uses `ForwardedHeaderFilter`.
- Reactive: `framework` uses `ForwardedHeaderTransformer`.
- Server-native handling uses the container/server mechanism, with varying prefix support.

**Never assume `native` understands `X-Forwarded-Prefix` like `framework`.** Tomcat `RemoteIpValve` focuses on remote IP/protocol per config; public prefix handling must be verified separately.

### 7.2. Spring Boot 4.2: new namespace and opt-in prefix

In Boot **4.2**, settings are grouped under:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true
```

Key notes:

1. The new strategy property is `server.request.header.forwarded.strategy`, replacing `server.forward-headers-strategy`.
2. The new server-native value is `web-server` instead of `native`.
3. The framework strategy remains `framework`.
4. Boot 4.2 **ignores `X-Forwarded-Prefix` by default**; enable `use-prefix=true` when truly needed.
5. When RFC `Forwarded` headers are needed instead of X-family, configure `server.request.header.forwarded.naming=rfc-7239` where supported by the strategy.
6. Unsupported server-native combinations can be rejected at startup; Tomcat/Jetty native have limits regarding forwarded prefixes per release notes.
7. Never configure both old and new strategy properties simultaneously in Boot 4.2; migration must audit env vars/profiles/ConfigMaps too.

Boot 4.2 example when the proxy does **not** use a public prefix differing from the backend path:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: false
```

**Do not enable `use-prefix=true` blindly for every deployment.** If the edge preserves the prefix and the app also owns it, applying a forwarded prefix can break URLs. Decide from the actual contract and regression tests.

### 7.3. Choosing `none` with a canonical public base URL

If the app does not receive trusted forwarded metadata, choose `none` and construct critical absolute URLs from an ops-managed setting:

```yaml
app:
  public-base-url: "https://portal.example.test:8443/academy"
```

`app.public-base-url` is an **illustrative property**, not something Boot automatically uses to rewrite all redirects. Application code must apply it for intended use cases. For Spring Security-generated redirects, verify separately; canonical URLs do not automatically replace all request-dependent logic.

## 8. Redirects: there is more than one URL format

An HTTP response may contain:

```http
HTTP/1.1 302 Found
Location: /academy/login
```

or:

```http
Location: https://portal.example.test:8443/academy/login
```

or:

```http
Location: login
```

All three are **URI references with different semantics**. Never declare one right merely by looking at the prefix without knowing the browser's current URL and the app's proxy path.

### 8.1. Absolute redirect

```http
Location: https://portal.example.test:8443/academy/login
```

Pros: scheme, host, port, and path are explicit. However, deriving them from unverified `Host`/`X-Forwarded-Host` risks **open redirects/host poisoning**; this is especially sensitive for password resets and OAuth2 callbacks.

For sensitive links and canonical-domain flows, use a base URL from trusted config/tenant-domain mappings, or a URI builder backed by trusted forwarding.

### 8.2. Root-relative path redirect starting with `/`

```http
Location: /login
```

For a browser at `https://portal.example.test:8443/academy/courses`, this reference resolves to:

```text
https://portal.example.test:8443/login
```

It jumps to the **origin root**, **dropping `/academy`**. If the app is published solely under `/academy`, the redirect may 404 or hit a different application.

The needed Location is:

```http
Location: /academy/login
```

### 8.3. Relative redirect not starting with `/`

```http
Location: login
```

From `https://portal.example.test:8443/academy/courses/42`, browsers resolve relative to the current path (per URI resolution rules), easily producing an unintended path:

```text
https://portal.example.test:8443/academy/courses/login
```

Never use relative redirects as a shortcut to "preserve a prefix" unless every source path is controlled. A relative reference can be valid, yet must be tested from every source route.

### 8.4. Framework context-relative redirect paths

In Spring MVC, view name `redirect:/login` can be interpreted by `RedirectView`/view resolvers with context-relative semantics; in Servlet filters/containers, `sendRedirect`, `RedirectView`, and URL encoding also differ.

What matters is not memorizing "`redirect:/login` always works", but checking:

- **Which component** generated that redirect?
- Is the context path `""` or `/academy`?
- Does the proxy strip the prefix?
- Is the forwarded prefix applied to the request wrapper?
- What exact `Location` does the browser receive?
- Does the redirect preserve public scheme, host, and port?

**Never concatenate `request.getContextPath() + "/academy" + ...`** if the context path or forwarded prefix already contains `/academy`.

### 8.5. Servlet `sendRedirect` responses

```java
// Illustrative example - insufficient alone to guarantee public prefix:
response.sendRedirect("/login");
```

A servlet container may rewrite relative/absolute redirects per config, yet `/login` is a root-relative path that browsers resolve against the origin. For an app published under `/academy`, it can drop the prefix.

When generating explicit URLs, use a URI builder backed by a **trusted-forwarding-processed request** or an explicit canonical URL; test `Location` through the edge because servers handle relative redirects differently.

### 8.6. Redirect status codes affect the request method

| Status | Practical redirect semantics | Notes |
|---|---|---|
| `301 Moved Permanently` | Permanent redirect | Browsers/caches persist it; never use casually to patch temporary paths |
| `302 Found` | Common redirect | User agents historically convert POST to GET |
| `303 See Other` | After POST, directs client to GET another resource | Ideal for intentional Post/Redirect/Get |
| `307 Temporary Redirect` | Preserves method and body per HTTP semantics | Never redirect unsafe POSTs to untrusted origins |
| `308 Permanent Redirect` | Permanent and preserves method/body | Be careful with caching/credentials and migrations |

For login, OAuth callbacks, and API POSTs, **never** switch to 307/308 just to keep a URL without evaluating how browsers/clients resend bodies, tokens, cookies, and Authorization headers.

## 9. Spring Security redirects must be tested as part of the proxy contract

Several components can emit redirects automatically:

- Authentication entry points sending unauthenticated requests to `/login`.
- Form-login success/failure handlers and saved-request redirects.
- Logout success redirects.
- OAuth2/OIDC authorization requests to the IdP and callback redirect URIs.
- Exception handlers or access-denied flows.
- Controllers/view resolvers/functional endpoints setting custom `Location`.

Even when your own controllers return accurate redirects, **Spring Security can still emit a different Location** if origin/path metadata is wrong.

### 9.1. Form login and saved requests

Example browser access:

```text
GET https://portal.example.test:8443/academy/private/report
```

After authentication, the saved-request handler redirects back to the stored URL. If the backend only knew `http://app.internal:8080/private/report` when saving the request, post-login redirects risk leaking internal hostnames or dropping the prefix.

Test **both directions**: initial request → login → successful redirect, not merely `GET /login`.

### 9.2. OAuth2/OIDC `redirect_uri`

Spring Security OAuth2 Login can use a template like:

```text
{baseUrl}/login/oauth2/code/{registrationId}
```

The public callback may be:

```text
https://portal.example.test:8443/academy/login/oauth2/code/oidc
```

If `{baseUrl}` is calculated from backend `http://app.internal:8080` or the prefix is missing, the identity provider may reject it due to redirect URI mismatch.

**Never loosen wildcard redirect URIs at the IdP or drop `state`/`nonce` to mask proxy errors.** Verify public URLs, trusted scheme/host/port/prefix, registered callbacks, and session/correlation cookies.

### 9.3. Cross-domain redirects require dedicated policy

`Location: https://idp.example.test/...` can be a **valid cross-origin redirect** in OAuth/OIDC. Yet `Location: https://attacker.example/...` built from client-declared `X-Forwarded-Host` is dangerous.

Do not mechanically forbid all external redirects; use allowlists/canonical endpoints and verify URL sources. If redirects take `next` or `returnUrl` parameters, run dedicated open-redirect checks rather than letting untrusted external URLs bypass allowlists.

## 10. `Forwarded`, `X-Forwarded-Prefix`, and the trust boundary

The RFC 7239 header:

```http
Forwarded: for=198.51.100.24;proto=https;host="portal.example.test:8443"
```

has `proto`/`host`, yet **defines no standard `prefix` parameter equivalent to `X-Forwarded-Prefix`**.

A proxy may emit additionally:

```http
X-Forwarded-Prefix: /academy
```

### 10.1. Why must client `X-Forwarded-Prefix` never be trusted?

An Internet client can send:

```http
GET /courses/42 HTTP/1.1
Host: portal.example.test
X-Forwarded-Prefix: /admin
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: https
```

If the edge passes headers verbatim, a framework layer/URL builder may emit URLs with the wrong host/path, affecting redirects or cookie Paths. Path strings from clients must never become **ingress routing rules**.

**Defenses:**

1. Edge controls public Host/SNI/TLS listeners.
2. Edge strips/overwrites `Forwarded` and all client-declared `X-Forwarded-*`.
3. `X-Forwarded-Prefix` is generated solely from **configured ingress routes**.
4. Backend accepts traffic only from trusted proxies/identities; block direct-origin bypasses.
5. Clear rules cover CDN→LB→ingress so downstream hops never overwrite `proto=https` to `http` because of internal HTTP.
6. All generated URLs and chain matchers are tested post-normalization.

### 10.2. Never allow conflicting header families

```http
Forwarded: proto=https;host="portal.example.test:8443"
X-Forwarded-Proto: http
X-Forwarded-Host: attacker.example
X-Forwarded-Port: 80
X-Forwarded-Prefix: /admin
```

If a gateway checks hosts via `Forwarded` while another framework prioritizes `X-Forwarded-Host`, layers interpret the request differently.

The proper policy is to **strip/normalize from an authoritative source**. Never force individual controllers to guess which header is "more trustworthy".

### 10.3. RFC `Forwarded` does not mean client IP is trusted

`Forwarded: for` and `X-Forwarded-For` can carry forged values. Never use the first element of XFF or `for=127.0.0.1` to grant admin rights. Trusted proxy/client IP resolution is a separate layer that never replaces login, JWT, or authorization.

## 11. Nginx: Example A (preserve prefix) and B (strip prefix)

Suppose Nginx is the **direct Internet TLS edge** on `:8443`, allowing only public hostname `portal.example.test`, with backend `app.internal:8080` on a protected network.

The two configs below are **mutually exclusive choices**—never put both `location /academy/` blocks in the same vhost.

### 11.1. Pattern A — Preserve `/academy`, application owns the path

```nginx
server {
    listen 8443 ssl;
    server_name portal.example.test;

    # TLS/certificate config, default-vhost deny,
    # firewalls, and network access are managed separately.

    location /academy/ {
        # No URI suffix: upstream receives /academy/...
        proxy_pass http://app.internal:8080;

        proxy_set_header Host portal.example.test:8443;
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 8443;
        proxy_set_header X-Forwarded-For $remote_addr;

        # DO NOT add X-Forwarded-Prefix /academy in this pattern.
    }
}
```

The app must be configured to handle `/academy/**` (e.g., Servlet context path `/academy` or matching WebFlux base path). Because the prefix is **not stripped**, do not add an identical forwarded prefix "just to be safe".

### 11.2. Pattern B — Strip `/academy` and supply a trusted prefix

```nginx
server {
    listen 8443 ssl;
    server_name portal.example.test;

    # TLS/certificate config, default-vhost deny,
    # firewalls, and network access are managed separately.

    location /academy/ {
        # /academy/courses/42 -> /courses/42
        proxy_pass http://app.internal:8080/;

        # Public host set by verified vhost, not client input.
        proxy_set_header Host portal.example.test:8443;

        # Do not pass spoofed client RFC Forwarded headers.
        proxy_set_header Forwarded "";

        # Authoritative public metadata.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 8443;
        proxy_set_header X-Forwarded-Prefix /academy;

        # Direct edge: overwrite incoming XFF.
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

The backend maps `/courses/{id}` at root. To emit public redirects containing `/academy`, configure version-appropriate forwarded-prefix handling (Boot 4.2 requires opt-in as covered above).

**Limitations of both snippets:** `server_name` alone does not guarantee all unknown Hosts are blocked; configure a default vhost/host validation. Behind a CDN/LB, `$remote_addr` becomes the prior proxy IP; configure proper real-IP/trusted-proxy chains. Do not treat these demos as complete production templates.

### 11.3. Anti-patterns to avoid

```nginx
# ANTI-PATTERN at an Internet edge before header sanitization:
proxy_set_header X-Forwarded-Prefix $http_x_forwarded_prefix;
proxy_set_header X-Forwarded-Host   $http_x_forwarded_host;
proxy_set_header X-Forwarded-Proto  $http_x_forwarded_proto;
proxy_set_header X-Forwarded-For    $proxy_add_x_forwarded_for;
```

`$http_x_forwarded_*` variables can hold client-declared data. `$proxy_add_x_forwarded_for` appends onto incoming XFF, so if a client prepends `127.0.0.1`, it remains in the chain.

Appending can be valid **between trusted hops**; the danger is apps parsing unverified raw XFF or the first proxy failing to strip.

### 11.4. The `/academy` → `/academy/` redirect problem

When normalizing trailing slashes:

- Define the canonical public URL upfront.
- Avoid issuing redirects before knowing public HTTPS/port; otherwise `Location` can become `http://app.internal:8080/academy/`.
- Choose a status code suited to GET/POST without accidentally redirecting unsafe methods to another origin.
- Avoid infinite loops between Nginx adding a slash and Spring stripping it.
- Test `GET /academy`, `GET /academy/`, and relevant `POST`s in staging.

Some Nginx `location` blocks with `proxy_pass` handle slash redirects automatically; verify behavior on your **actual version/config** before adding manual rules.

## 12. Spring MVC: building redirects without hardcoded string dependencies

### 12.1. Controller with context-relative URL

Simple controller example:

```java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class LoginUiController {
    @GetMapping("/start")
    String start() {
        return "redirect:/login";
    }
}
```

**Do not guarantee from this code alone** that browsers will see `/academy/login` across every topology. In Spring MVC, `redirect:` URLs are processed by redirect views/resolvers; context relativity, Servlet mappings, filter wrappers, and proxy prefixes all affect the outcome.

Measure `Location` on actual responses after trusted forwarding. If redirects fail, fix the **public URL contract** or view/URI building centrally rather than concatenating `/academy` randomly across controllers.

### 12.2. URI builder based on a trusted-forwarding-processed request

In Spring MVC, helpers like `ServletUriComponentsBuilder` can derive the base URI from the request. Example:

```java
import java.net.URI;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

static URI loginUriFromTrustedRequest() {
    return ServletUriComponentsBuilder
        .fromCurrentContextPath()
        .path("/login")
        .build()
        .toUri();
}
```

**Prerequisite:** Requests must already be handled properly by `ForwardedHeaderFilter`/container and **forwarded metadata must be sanitized by the edge**. Otherwise, the builder can output internal URLs or suffer host poisoning.

Test `fromCurrentContextPath()` under setups A/B of `/academy`: observed context paths can vary due to forwarded wrappers and server mappings. Never prepend the prefix manually inside `path(...)` if the builder already includes it.

### 12.3. Canonical URL for critical links

For password resets, invitation emails, activation links, or fixed OAuth redirect URIs, use an ops-managed base URL:

```yaml
app:
  public-base-url: "https://portal.example.test:8443/academy"
```

Service builder example:

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

static URI invitationUri(String publicBaseUrl, String opaqueToken) {
    return UriComponentsBuilder.fromUriString(publicBaseUrl)
        .path("/invite/accept")
        .queryParam("token", opaqueToken)
        .build()
        .encode()
        .toUri();
}
```

**Limit:** Tokens in URLs can leak into browser history, referrers, or logs without mitigations; consider short-lived, one-time tokens, `Referrer-Policy`, and never logging secrets. Here the builder illustrates a **canonical base URL**, not a complete token-flow design guide.

`app.public-base-url` is an application-defined property, not a built-in Spring Boot setting.

## 13. WebFlux: returning redirects with the right public path

WebFlux can issue redirect responses via `ServerHttpResponse`:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveRedirectController {

    @GetMapping("/go-login")
    Mono<Void> goLogin(ServerWebExchange exchange) {
        exchange.getResponse().setStatusCode(HttpStatus.FOUND);
        exchange.getResponse().getHeaders()
            .setLocation(URI.create("/academy/login"));
        return exchange.getResponse().setComplete();
    }
}
```

This snippet **only illustrates** a root-relative `Location` under an assumed public URL. It **hardcodes `/academy`**, which is unsuitable as a general pattern across deployments. In production, use a centralized public-base-URL builder or Spring WebFlux redirect mechanisms verified with trusted forwarding.

Tests should compare:

- Redirects produced by WebFlux controllers.
- Redirects from Spring Security auth entry points/login.
- Redirects after successful form-login/logout.
- OAuth2/OIDC redirects and session state.
- Absolute vs. relative Locations through the edge.

### 13.1. Never assume the public prefix affects responses only

When the transformer processes `X-Forwarded-Prefix`, other layers may observe altered paths/contexts. If `/go-login` stops matching because of `spring.webflux.base-path` or ingress rewrites, the controller will not even run.

Inspect route mappings and `getPath().pathWithinApplication()` in tests, not just the `Location` response.

## 14. Cookie `Path` and sessions: how URL prefixes affect real browsers

A browser calls:

```text
https://portal.example.test:8443/academy/courses
```

Session cookie:

```http
Set-Cookie: SESSION=<opaque>; Path=/academy; Secure; HttpOnly; SameSite=Lax
```

The browser sends the cookie when the request path matches `/academy`. If the app instead issues:

```http
Set-Cookie: SESSION=<opaque>; Path=/internal
```

the browser withholds the cookie on `/academy/courses`, which is easily mistaken for "sessions randomly disappearing".

### 14.1. Cookie scope must match the public URL

| Cookie Path | Public request | Does browser typically send it? |
|---|---|---|
| `/academy` | `/academy/courses` | Yes |
| `/academy` | `/academy/login` | Yes |
| `/academy` | `/academyx` | No, due to path-match boundary |
| `/academy` | `/admin` | No |
| `/` | `/academy/courses` | Yes, broader scope |
| `/internal` | `/academy/courses` | No |

Cookie `Path` is **not an authorization boundary**. Apps sharing a hostname can share other attack surfaces; never use `Path` instead of identity/permission checks.

Cookies are not scoped by TCP port like origins, yet a redirect dropping `:8443` can still break login/CORS/OAuth.

### 14.2. Session cookie config for Servlet and Reactive

Servlet (when session cookies are managed by Boot/container):

```yaml
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /academy
```

Reactive WebFlux:

```yaml
server:
  reactive:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /academy
```

These two blocks apply to **their respective web stacks**; never copy both into one app expecting both to apply. When using Spring Session, custom `DefaultCookieSerializer` or `CookieWebSessionIdResolver` beans may own cookies; verify which configuration actually emits `Set-Cookie`.

**Important:** `X-Forwarded-Prefix` does not guarantee session cookie `Path` automatically becomes `/academy`. Verify every `Set-Cookie` received by browsers and returned post-login.

### 14.3. Session cookies differ from CSRF cookies

An SPA may need to read a **CSRF token cookie** to send the token in a header, so the token cookie may intentionally use `HttpOnly=false`; this never means session/auth cookies should be readable by JavaScript.

- Session cookies: typically `Secure`, `HttpOnly`, `SameSite`/`Path` per flow.
- CSRF cookies: per repository/frontend contract; evaluate `Secure`/Path/HttpOnly separately.
- `SameSite` is defense-in-depth; it does not replace CSRF tokens for unsafe browser requests.
- `__Host-...` cookies require `Path=/` and no `Domain`; you cannot validly set `Path=/academy` alongside `__Host-`.

## 15. Security matchers and CSRF must follow actual paths, not guesswork

A deployment serves two client classes:

- Browser SPA using cookies: public `/academy/api/web/**`.
- Machine-to-machine using Bearer headers: public `/academy/api/m2m/**`.

The proxy strips `/academy`, so the backend may see `/api/web/**` and `/api/m2m/**`.

**Never apply `csrf.disable()` broadly assuming all `/api/**` routes are bearer-only.** Separate security chains and test each path.

### 15.1. Servlet chain example

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain bearerMachineApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/m2m/**")
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain browserFallback(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults());
        // Keep CSRF enabled by default for unsafe browser requests.
    return http.build();
}
```

**Contract warning:** The bearer chain must be proven **free of cookie/session fallback**, even if a custom authentication filter exists. `STATELESS` alone does not prove custom filters ignore session cookies. Test a cookie-only request with a real valid session.

### 15.2. Reactive chain example

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain bearerMachineApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/m2m/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
        .authorizeExchange(auth -> auth.anyExchange().authenticated())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain browserFallback(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/login", "/assets/**").permitAll()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        // Keep CSRF enabled for the browser/session chain.
        .build();
}
```

**The main takeaway is not the exact matcher syntax**, but: after proxy rewrites and forwarded-prefix handling, which path does the first chain's `securityMatcher` observe?

### 15.3. Security path test matrix

| Public URL | Post-strip backend path | Auth contract | Expectation |
|---|---|---|---|
| `/academy/api/web/orders` | `/api/web/orders` | Session cookie + CSRF | Unsafe request missing token gets 403 CSRF |
| `/academy/api/m2m/orders` | `/api/m2m/orders` | Bearer-only | Rejects cookie-only requests |
| `/academy/login` | `/login` | Public login UI | Enters web chain, retains POST login CSRF |
| `/academy/logout` | `/logout` | Browser session | Logout CSRF per policy |
| `/academy/integrations/webhook` | `/integrations/webhook` | HMAC signature | Narrow CSRF exemption if needed, independent verifier |
| `/academy/assets/app.js` | `/assets/app.js` | Static resource | Headers/CSP/caching per policy |

A valid 302 redirect can mask a chain-selection bug: GET redirects cleanly while unsafe POST hits a different chain. Test all methods, credentials, and side effects.

## 16. CORS, HSTS, and HTTP firewall when prefix/redirect breaks

### 16.1. CORS: path differences do not change origin; scheme/host/port do

`https://portal.example.test:8443/academy` and `https://portal.example.test:8443/login` share an origin despite different paths. Yet redirecting from `:8443` to `https://portal.example.test/login` on port 443 **changes origin** for the browser.

CORS allowlists evaluate caller `Origin`, not prefixes or `X-Forwarded-Host` to infer allowed frontend origins.

Especially for `OPTIONS` preflight, an unexpected redirect from `/academy/api/web/orders` to `/login` triggers browser errors unlike normal GET/POST calls. Never paper over authentication redirects or broken proxy paths with wildcard CORS.

### 16.2. HSTS: public HTTPS must be detected properly

Spring Security emits `Strict-Transport-Security` only when requests are recognized as HTTPS; if the proxy terminates TLS and the backend sees HTTP, HSTS may disappear.

HSTS can be owned at the TLS edge or in Spring Security after trusted forwarding. Never emit conflicting policies. HSTS applies per hostname, **not** scoped inside `/academy`.

HSTS does not replace CSRF, fix cookie Path, or guarantee accurate callbacks/redirects.

### 16.3. CSP and root-relative assets

If HTML served at `/academy` generates:

```html
<script src="/assets/app.js"></script>
```

browsers request `https://portal.example.test:8443/assets/app.js`, **not** `/academy/assets/app.js`. This is the same URL-generation bug as broken redirects.

CSP `script-src`/`connect-src` can expose the issue without fixing the path itself. Configure public-base-path-aware frontend asset paths or explicit proxy routing.

### 16.4. HTTP firewall and encoded paths

Servlet `StrictHttpFirewall` can reject unusual URL encodings, semicolons, or double slashes before chains run. Proxies may normalize paths before the backend; if two layers interpret paths differently, matcher bypasses arise.

Never loosen the firewall merely to let `/academy//api/...` or encoded paths pass. Verify:

- Edge normalization rules.
- Path received at server/container.
- Security matcher paths.
- Final handler routes.
- Cases like `/academy/../admin`, encoded separators, and redirect canonicalization.

Never turn unsafe paths into broad CSRF exemptions simply because proxy rewrites differ.

## 17. Testing Servlet with `MockMvc` and real backend paths

### 17.1. Checking the observed path

The `ServletPathProbe` fixture in section 5 captures:

- Public `scheme`, `host`, `port` after forwarding.
- `contextPath` and `requestURI`.
- `servletPath` per servlet mapping.
- `pathInfo`, which may be null.

When tests use the framework filter, e.g.:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ServletPrefixSemanticsTest {

    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new ServletPathProbe())
        .addFilters(new ForwardedHeaderFilter())
        .build();

    @Test
    void trustedProxyMetadataRestoresPublicAddress() throws Exception {
        mvc.perform(get("/__test/path")
                .header("X-Forwarded-Proto", "https")
                .header("X-Forwarded-Host", "portal.example.test")
                .header("X-Forwarded-Port", "8443"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.scheme").value("https"))
            .andExpect(jsonPath("$.host").value("portal.example.test"))
            .andExpect(jsonPath("$.port").value(8443));
    }
}
```

**Limitation:** `standaloneSetup` measures only how the filter interprets metadata; it skips container native valves, omits the full Spring Security chain, and does not prove the proxy stripped forged headers.

### 17.2. Test prefixes explicitly without guessing values

To test `X-Forwarded-Prefix`, send `/academy` and assert `contextPath`/`requestURI`/generated Location in an **integration test matching the app's framework/Boot version**.

```java
// Illustrative test input; complete assertions
// per your app version's actual prefix contract.
mvc.perform(get("/__test/path")
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "portal.example.test")
        .header("X-Forwarded-Port", "8443")
        .header("X-Forwarded-Prefix", "/academy"))
    .andExpect(status().isOk());
```

**Do not assume** `servletPath` or `pathInfo` stay identical across all servlet mappings. Run full application-context tests when verifying request wrappers, redirect resolvers, and Spring Security filters.

### 17.3. Testing `RedirectView` and Spring Security redirects

Add tests for:

- Controllers returning `redirect:/login`.
- Form-login redirecting protected routes to login.
- Login success returning to saved requests.
- Logout redirects and cookie clearing.
- OAuth2 authorization redirects and callback URIs.
- Context-root `/academy`/`/academy/`.
- Public port 8443 and HTTPS scheme.
- 404/403 when handlers miss, without assuming 403 always means CSRF.

**Assert the final `Location` behind the edge**, not just strings inside controllers.

## 18. WebFlux `WebTestClient` testing URIs and paths

`ReactivePathProbe` can run inside a WebFlux test app:

```java
webTestClient.get()
    .uri("/__test/path")
    .header("X-Forwarded-Proto", "https")
    .header("X-Forwarded-Host", "portal.example.test")
    .header("X-Forwarded-Port", "8443")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.scheme").isEqualTo("https")
    .jsonPath("$.host").isEqualTo("portal.example.test")
    .jsonPath("$.port").isEqualTo(8443);
```

**Prerequisite:** `WebTestClient` runs against a test application with real `ForwardedHeaderTransformer`/Boot framework strategy and the probe endpoint allowed; standalone bind-to-controller tests do not verify auto-configuration.

### 18.1. Testing prefixes with WebFlux

If the proxy strips `/academy` and sends:

```http
X-Forwarded-Prefix: /academy
```

verify:

1. URI scheme/authority returned by the transformer.
2. Actual `contextPath()` and `pathWithinApplication()`.
3. Whether handler route `/__test/path` is invoked.
4. Controller/redirects include `/academy` once in Location.
5. `SecurityWebFilterChain` selects the right chain for `/api/web/**` and `/api/m2m/**`.
6. Cookie `Path` of WebSession/CSRF repositories matches the public URL.

**In Spring Boot 4.2**, test both `use-prefix=false` (default) and `true` to confirm desired behavior rather than assuming the property took effect.

### 18.2. Testing request body, CSRF, and cookies

When an SPA calls `POST /academy/api/web/orders`:

- Public proxy rewrites to the right backend route.
- Valid session cookie is sent by browsers per `Path`/`Secure`/`SameSite`.
- Missing/invalid CSRF token → rejected, no side effects.
- Valid CSRF token with authorization → reaches business logic.
- Bearer-only route receiving valid session cookie without bearer → authentication rejected.
- Frontend `Origin` header handled by CORS per allowlist, not inferred from forwarded host.

MockMvc/WebTestClient with `mockUser()` or `mockJwt()` is **insufficient to prove** no cookie fallback exists; use a real browser session in full integration tests.

## 19. Testing through a real proxy: the browser's path is the source of truth

This is a **staging/authorized-infrastructure check**, never run against third-party hosts.

### 19.1. GET requests to test

```bash
# Public endpoint with prefix.
curl -i 'https://portal.example.test:8443/academy/login'

# No trailing slash: does it redirect, and where does Location point?
curl -i 'https://portal.example.test:8443/academy'

# With trailing slash.
curl -i 'https://portal.example.test:8443/academy/'

# Protected route: trace redirect chain to login.
curl -i 'https://portal.example.test:8443/academy/private/report'
```

Verify:

- `Location` preserves HTTPS scheme, public host, port 8443.
- No `app.internal:8080`, `/academy/academy`, or missing `/academy`.
- Public routes actually serve without redirect loops.
- HSTS/CSP headers match the owning layer.
- Session cookie `Path` fits the public prefix and browsers send it back.

`curl -i` on a GET shows only the first response; inspect redirects deliberately or use `-L` cautiously after verifying destinations so credentials are never sent to unexpected origins.

### 19.2. Negative tests against prefix/host spoofing

```bash
curl -i \
  -H 'Forwarded: proto=http;host=attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 8080' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test:8443/academy/login'
```

The right policy either **rejects** the request or **overwrites** spoofed headers with trusted-edge values. Never allow client-declared `/admin`/`attacker.example` to dictate `Location`, cookie `Path`, or routing behavior.

Verify further:

- Does the edge reject Hosts outside the allowlist?
- Can the backend be called directly from the Internet?
- Does any CDN/LB hop preserve spoofed incoming XFF/Forwarded?
- Are conflicting `Forwarded` and `X-*` consumed differently across parsers?
- Can duplicate/mixed-case headers bypass normalization policies?

### 19.3. Negative test for backend path bypass

A clean public ingress is insufficient if backend `:8080` is directly reachable. Verify network boundaries/security groups/NetworkPolicies/mTLS from unauthorized sources **in an authorized staging environment**.

If a direct backend path remains open, clients can send `X-Forwarded-Prefix: /admin` or forged `X-Forwarded-Host` without sanitization. That is a trust boundary flaw, never solved by scattering validation across controllers.

## 20. Regression matrix for redirects, paths, and security

| Case | Public request / config | Outcome |
|---|---|---|
| Preserve prefix | Proxy forwards `/academy/hello` untouched | App owns `/academy` and handler matches |
| Strip prefix | Proxy forwards `/hello` + XFP `/academy` | Root handler matches, public redirects right |
| No trailing slash | `GET /academy` | Clear canonicalization, no loop |
| Trailing slash | `GET /academy/` | Routes/redirects do not duplicate prefix |
| Root-relative redirect | `Location: /login` | Caught as bug if public app lives solely under `/academy` |
| Context-aware redirect | Login redirect via trusted forwarding | `Location` accurately points to `/academy/login` |
| Relative redirect | `Location: login` from multiple source routes | Does not resolve into wrong nested paths |
| Absolute redirect | `Location: https://...:8443/academy/login` | Accurate scheme/host/port/prefix |
| 302/303 after POST | Browser POST business action | Post-redirect method matches contract |
| 307/308 after POST | Redirect preserves method/body | Never leaks credentials/bodies to untrusted origins |
| Servlet context path | `server.servlet.context-path=/academy` | Backend path follows preserve model |
| Reactive base path | `spring.webflux.base-path=/academy` | WebFlux routes match expected mapping |
| Boot 4.2 prefix | `use-prefix=true` when stripping | Public prefix honored per version |
| Boot 4.2 prefix off | `use-prefix=false` | Tests catch behavior shift |
| Port 8443 | Non-default public HTTPS | Never loses 8443 in Location/OAuth |
| OAuth callback | `{baseUrl}` and IdP | Redirect URI matches registered allowlist |
| Password reset link | Canonical domain | Immune to Host/XFP spoofing |
| Session cookie Path | `Path=/academy` | Browsers send cookie back on matching paths |
| Logout | Clear session cookie | Name/Path/Domain match original cookie |
| CORS preflight | OPTIONS from allowed origin | Does not mis-redirect to login, CORS policy right |
| CSRF negative | Cookie POST missing/invalid token | Rejected with no side effects |
| CSRF positive | Cookie POST valid token, authorized | Handler executes |
| Bearer-only negative | Valid cookie, no bearer | No cookie fallback |
| Webhook | Bad signature, path rewrite | No side effects despite CSRF-exempt route |
| HSTS/CSP | Public HTTPS response | Headers match owner/policy |
| HTTP firewall | Encoded/suspicious path | Does not bypass matchers or loosen firewall |
| Header spoof | Forged client XFP/Host/Proto | Stripped/overwritten/rejected at edge |
| Direct-origin bypass | Client hits app :8080 | Blocked |
| Ingress/Boot upgrade | Same public routes | No regressions in auth, paths, or redirects |

**Never treat status 200/302/403 as sole proof.** Assert `Location`, `Set-Cookie`, selected chain, token validation, CORS headers, final browser URL, and business side effects.

## 21. Quick symptom-based diagnosis

### 21.1. Redirect from `/academy/private` becomes `/login`

Likely causes: root app receives stripped path with no forwarded prefix, a manual root-relative redirect was returned, or Boot 4.2 lacks `use-prefix`.

Fix: identify Model A/B/C, inspect `X-Forwarded-Prefix` from trusted ingress, Boot strategy, and generated `Location`; never append `/academy` in individual controllers when the framework can handle it centrally.

### 21.2. Redirect becomes `/academy/academy/login`

The proxy may preserve the prefix while the app also applies a forwarded prefix, or both `server.servlet.context-path=/academy` and URI builder code append `/academy`. Pick one owner; inspect URI/`contextPath`/`requestURI`/Location.

### 21.3. Redirect to `http://app.internal:8080`

Wrong forwarded scheme/host/port or auth entry point runs before the forwarding component; backend sees internal HTTP. Check TLS edge, trusted headers, and framework/native registration order. Never disable HTTPS enforcement to dodge it.

### 21.4. OAuth2 callback has wrong port or path

Compare the IdP-registered URI with public `https://portal.example.test:8443/academy/login/oauth2/code/...`. Check `Forwarded: host` or `X-Forwarded-Port`, proxy prefix, and app base URL. Never widen wildcard redirect URIs to patch it.

### 21.5. Browser login succeeds then loses session

Cookie `Path` may be `/`, `/internal`, or `/academy/academy` depending on config. `Secure`/`SameSite`/`Domain` can also interfere. Inspect `Set-Cookie`, subsequent request cookies, logout cookie removal, and final redirects.

### 21.6. CORS errors appear only on the public path

OPTIONS preflight may be redirected by Spring Security or the proxy due to a missing trailing slash, or redirects change port/origin. Inspect CORS `Origin` allowlists, allowed headers/methods, and status+Location; never open wildcard origins as a fix.

### 21.7. CSRF 403 after changing prefix

Session cookies or CSRF tokens may not be sent due to Path, requests match a different chain, or repository/token headers misalign. Test with a real session and missing/invalid/valid CSRF tokens. Never disable CSRF globally.

### 21.8. HTML/JS assets or WebSocket URLs 404

Root-relative asset URLs `/assets/...` drop the prefix; WebSocket/SSE endpoint URLs may be built from the wrong root by clients, or proxy rewrites lack upgrade/streaming config. Check public URLs, reverse-proxy routing, security matchers, and CSP `connect-src` where applicable.

### 21.9. Tomcat context-root redirect is wrong

Containers may redirect the context root before a Servlet filter reads forwarded proto. In Boot/Tomcat, corresponding properties and redirect behavior vary by version; test on a real container, not just MockMvc. In Boot 4.2, Tomcat servlet-related property names also changed—consult version-specific docs.

### 21.10. Spoofed prefix alters Location or cookie Path

This indicates client-supplied `X-Forwarded-Prefix` is trusted somewhere. Inspect edge strip/overwrite, direct backend exposure, and custom header-reading code. Fix the trust boundary first rather than adding a controller regex.

## 22. Comprehensive practical scenario

An application serves both an SPA session and a bearer API:

```text
Public:    https://learning.example.test:9443/learn/
Proxy:     Nginx ingress (TLS :9443)
Backend:   Spring Boot WebFlux :8080
Routes:    /api/web/**, /api/m2m/**, /login
```

Ingress uses:

```nginx
location /learn/ {
    proxy_pass http://learning.internal:8080/;
    proxy_set_header X-Forwarded-Prefix /learn;
}
```

The development team later adds:

```yaml
spring:
  webflux:
    base-path: /learn
```

Meanwhile the app runs Boot 4.2 with forwarding strategy `framework` without enabling `use-prefix`. A controller returns `Location: /login` and session cookies carry `Path=/internal`.

Symptoms:

- `GET /learn/api/web/profile` intermittently 404s.
- `Location` drops `/learn` or duplicates `/learn/learn` after quick-fix attempts.
- SPA login succeeds yet subsequent requests lack a session.
- OAuth2 callback mismatches the IdP.
- Browser POSTs hit 403 CSRF.
- A developer proposes disabling CSRF and setting wildcard CORS.

### 22.1. Questions

1. Is the proxy **preserving** or **stripping** the prefix?
2. Should `spring.webflux.base-path=/learn` be set in the current setup?
3. What does Boot 4.2 need when the backend sits at root yet must process forwarded prefixes?
4. How is redirect `Location: /login` broken?
5. Why can cookie `Path=/internal` lose the session?
6. Should CSRF be disabled or CORS widened to resolve the errors?
7. What does the minimum test suite include?

### 22.2. Reference analysis

1. `proxy_pass http://learning.internal:8080/;` has a trailing `/` URI inside a prefix `location /learn/`, so upstream receives paths **with `/learn` stripped** per Nginx prefix rules.
2. Do not apply WebFlux base path `/learn` simultaneously when the backend receives `/api/web/profile` and handlers are mapped at root. Pick **Model B**: root app, stripping proxy, trusted forwarded prefix; or switch the proxy to preserve while the app owns the base path—never mix both.
3. Set `server.request.header.forwarded.strategy=framework` and `server.request.header.forwarded.use-prefix=true` when the proxy emits a trusted X-family prefix, and test on your exact WebFlux version.
4. `/login` is an origin-root path resolving to `https://learning.example.test:9443/login`, whereas public login is `/learn/login`. Build redirects relative to the public base URL.
5. Cookies with `Path=/internal` are withheld by browsers on `/learn/...`; CSRF/session failures follow. Set cookie Path matching the public prefix and verify in the browser.
6. No. CORS and CSRF solve different problems. Fix URL/Path/auth chains first; CSRF remains required for unsafe cookie-bearing requests.
7. Test scheme/host/9443/prefix URLs, public `/learn`/`/learn/`, login/saved-request redirects, OAuth callbacks, session `Set-Cookie`, CORS OPTIONS, missing/valid CSRF tokens, cookie-only on bearer routes, edge spoofing of `X-Forwarded-Prefix`, and direct-origin blocking.

**Key takeaway:** Broken redirects, 404s, lost sessions, and CSRF 403s can all trace back to **a public prefix with no clear owner**, yet they can never be fixed by disabling security filters.

## 23. Pre-deployment review checklist

- [ ] External origin, public prefix, backend socket, and backend path are explicitly documented.
- [ ] **One** prefix model (preserve / strip / application-owned) is chosen without arbitrary mixing.
- [ ] `proxy_pass` with or without URI suffix is verified for upstream path impact.
- [ ] Both `/academy` and `/academy/` are handled clearly without redirect loops.
- [ ] Servlet context path is not confused with handler mappings or forwarded prefixes.
- [ ] WebFlux `spring.webflux.base-path` is not confused with `X-Forwarded-Prefix`.
- [ ] `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port` originate from a trusted proxy.
- [ ] `X-Forwarded-Prefix` is emitted only by configured ingress routes, never accepted from clients.
- [ ] Internet-sent forwarding headers are stripped or overwritten before reaching the app.
- [ ] Backend allows no direct-origin access outside trusted proxies/service identities.
- [ ] Spring Boot forwarding strategy matches version without duplicate filters/transformers/native handling.
- [ ] On Boot 4.2, `use-prefix=true` is enabled when needed with a supporting strategy.
- [ ] Prefixes are never manually added to URI builders if context/forwarded prefix already includes them.
- [ ] Root-relative vs. path-relative vs. absolute URLs and browser resolution are verified.
- [ ] `Location` preserves HTTPS, public host, non-default ports, and accurate prefixes.
- [ ] Unsafe POSTs are never redirected to external origins or switched to 307/308 carelessly.
- [ ] Form login, saved requests, logout, and OAuth2/OIDC callbacks are tested from browser public URLs.
- [ ] Reset/invitation links use canonical domains or verified hosts, immune to Host poisoning.
- [ ] Session cookie `Path`/`Secure`/`HttpOnly`/`SameSite`/`Domain` align with public URLs.
- [ ] Logout clears cookies with matching name/path/domain so stale sessions cannot persist.
- [ ] CSRF cookies and session cookies are tested separately.
- [ ] Spring Security chains/matchers match actual post-rewrite paths; web cookies never enter bearer-only CSRF-off chains.
- [ ] Bearer-only APIs truly have no cookie/session fallback, backed by regression tests.
- [ ] Webhook CSRF exemptions remain narrow by path/method with independent signature verification.
- [ ] CORS preflight matches origin/method/headers without unintended redirects to login.
- [ ] HSTS/CSP/HTTP firewall stay intact after prefix changes without loosening firewall rules for broken rewrites.
- [ ] Servlet tests record `getContextPath()`/`getServletPath()`/`getRequestURI()` per real mappings.
- [ ] WebFlux tests record `contextPath()`/`pathWithinApplication()`/URI per version.
- [ ] Tests cover ports 443/8443/9443 whenever deployments use those ports.
- [ ] Negative tests cover Host/Forwarded/XFP spoofing through the edge and direct-origin bypass.
- [ ] 302/403 statuses are never treated as sufficient proof alone: Location, Set-Cookie, selected chain, and side effects are asserted.
- [ ] Logs/traces omit session IDs, access tokens, CSRF tokens, OAuth state, and secrets.
- [ ] Full tests re-run whenever CDN/ingress/TLS, Spring Boot version, context path, or frontend base URL changes.

## 24. References

Cross-reference against your exact deployed Spring Boot/Spring Framework/Nginx versions:

1. [Spring Framework — Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers): `ForwardedHeaderFilter`, trust boundaries, and metadata handling limits.
2. [Spring Framework — WebFlux HTTP Handlers](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html): `ForwardedHeaderTransformer` and request processing.
3. [Spring Boot — Embedded Web Servers](https://docs.spring.io/spring-boot/how-to/webserver.html): forwarded strategies, native/framework, proxy environments.
4. [Spring Boot 4.2.0 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes): forwarding namespace changes and `use-prefix`.
5. [Spring Security — Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html#_multiple_httpsecurity_instances): first-matching Servlet chains.
6. [Spring Security — Reactive Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and reactive request matchers.
7. [Nginx — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): URI suffix semantics and rewrite cases.
8. [MDN — Location](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Location): browser redirect resolution.
9. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): cookie Path, Secure, SameSite, Domain, and prefixes.
10. [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): host/proto/for parameters, no standard prefix.

**Remember:** **Public prefixes belong to the URL seen by browsers; Servlet context paths, WebFlux base paths, and `X-Forwarded-Prefix` are distinct concepts.** Decide whether the proxy preserves or strips the prefix, pick one public-URL restoration mechanism matching your Spring Boot version, and test **both request routing and `Location`/`Set-Cookie` responses**. Never patch missing-prefix redirects by appending `/academy` across multiple layers, never trust client-declared forwarded prefixes, and never disable CSRF to hide cookie/path bugs. Only when the contract from **edge → Spring Security → browser** holds will login, OAuth2, CORS, HSTS, and sessions operate consistently.
