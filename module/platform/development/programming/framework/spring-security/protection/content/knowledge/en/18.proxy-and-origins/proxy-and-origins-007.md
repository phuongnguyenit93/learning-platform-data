# Choosing a forwarded-header strategy by Spring Boot version

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection for Servlet and Reactive in Spring Security.  
> **Scope:** Comparing how to select a forwarded-header strategy across **Spring Boot 2.x, 3.x, and 4.x**, especially changes in **Spring Boot 4.2** versus 4.1 and earlier releases. Focuses on deployment configuration, safe migration, and testing behind reverse proxies.

## 1. Why check the Spring Boot version before choosing configuration?

A Spring Boot application running on an internal host may observe requests as:

```text
http://orders.internal:8080/api/orders
```

While the browser accesses:

```text
https://shop.example.test:8443/app/api/orders
```

The reverse proxy may have terminated TLS, mapped the port, and stripped the `/app` prefix. If the application uses the internal URL to build redirects, OAuth2/OIDC callbacks, password reset links, or cookies, HTTP flows break.

Infrastructure can report the public address via:

```http
Host: orders.internal:8080
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.test
X-Forwarded-Port: 8443
X-Forwarded-Prefix: /app
X-Forwarded-For: 198.51.100.24
```

The catch is that **Spring Boot does not use the same property names and rules across all versions**:

- In older lines, `server.forward-headers-strategy` took values `native`, `framework`, `none`.
- Starting in **Spring Boot 4.2**, the new namespace is `server.request.header.forwarded.strategy`; the server-native value was renamed to `web-server`.
- Starting in **Spring Boot 4.2**, choosing between standard `Forwarded` and the `X-Forwarded-*` family must be explicit; `X-Forwarded-Prefix` support **is no longer enabled by default**.
- Native mechanisms depend on Tomcat, Jetty, Reactor Netty, and the limits published by Boot for that version.

If you copy a 3.x snippet into 4.2 without checking, the config can become deprecated, lose expected behavior, or **prevent the application from starting** when duplicate properties exist.

**Goal:** Instead of memorizing a single YAML line, build a **decision workflow by version × web stack × proxy topology × security requirements**.

## 2. Learning outcomes

After this lesson, learners can:

1. Build a compatibility matrix of property names and forwarded-header strategy values by Spring Boot version.
2. Distinguish `native` in Boot 2.2–4.1 from `web-server` in Boot 4.2, alongside `framework` and `none`.
3. Configure `server.request.header.forwarded.naming` and `server.request.header.forwarded.use-prefix` on Spring Boot 4.2.
4. Recognize native limitations for RFC 7239 and prefix handling in Tomcat/Jetty in Boot 4.2, selecting `framework` when needed.
5. Explain differences between Servlet `ForwardedHeaderFilter`/Tomcat `RemoteIpValve` and Reactive `ForwardedHeaderTransformer`/server-native handling.
6. Evaluate `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, `X-Forwarded-Prefix`, and `X-Forwarded-For` across a trust boundary.
7. Write regression tests covering public URLs, redirects/OAuth, HSTS, cookies, CORS, CSRF, security chains, and header spoofing.
8. Plan upgrades from Boot 3.x/4.1 → 4.2 without weakening Spring Security.

## 3. The most important compatibility table

At the time of writing (**26/11/2026**), Spring Boot 4.2.0 documentation confirms forwarded-header configuration changes under the new namespace. When using patch releases or future versions, continue verifying the corresponding documentation and configuration metadata.

| Spring Boot line | Strategy property | Server-level value | Spring Framework value | Disabled forwarding value |
|---|---|---|---|---|
| 2.1 and earlier (legacy, varies by minor) | Commonly `server.use-forward-headers` | Boolean config per version | May require manual filter declaration | Per legacy config |
| **2.2–2.7** | `server.forward-headers-strategy` | `native` | `framework` | `none` |
| **3.0–3.5** | `server.forward-headers-strategy` | `native` | `framework` | `none` |
| **4.0–4.1** | `server.forward-headers-strategy` | `native` | `framework` | `none` |
| **4.2** | **`server.request.header.forwarded.strategy`** | **`web-server`** | `framework` | `none` |

**Do not rename `native` to `web-server` in Boot 3.x/4.1**: that is not a documented strategy name for those versions.

**Do not keep both old and new properties in Boot 4.2**: per release notes, configuring both `server.forward-headers-strategy` and `server.request.header.forwarded.strategy` causes **startup failure**. The old property is deprecated in 4.2 and must be migrated to the new namespace.

### 3.1. What changed specifically in Spring Boot 4.2?

| Aspect | 4.1 and earlier (old strategy lines) | Boot 4.2 |
|---|---|---|
| Property name | `server.forward-headers-strategy` | `server.request.header.forwarded.strategy` |
| Web-server handling | `native` | `web-server` |
| Framework-level | `framework` | `framework` |
| Disable handling | `none` | `none` |
| Header naming | Dependent on mechanism/framework/parser; no equivalent 4.2 property set | `server.request.header.forwarded.naming`; defaults to `X-Forwarded-*`, can select `rfc-7239` |
| `X-Forwarded-Prefix` header | Dependent on framework/container and runtime config | **Ignored by default**; to enable, set `server.request.header.forwarded.use-prefix=true` |
| Setting both old and new properties | Not applicable as a 4.2 migration issue | **Startup fails** |
| Full RFC/prefix native support? | Dependent on server/version; verify by test | Boot **validates capabilities and may fail startup** if an unsupported combination is chosen |
| Tomcat context-root redirect | `server.tomcat.redirect-context-root` in 4.1 docs | Moved to `server.tomcat.servlet.redirect-context-root` |

What changed in 4.2 is not just **renaming one property**. If an app previously relied on `X-Forwarded-Prefix` to generate redirects containing `/app`, upgrading without enabling `use-prefix` can strip the prefix from URLs; a small URL-builder shift can break login/cookies/CSRF in browsers.

### 3.2. Note on legacy Boot 2.1 or older applications

Very old projects may use `server.use-forward-headers`, yet that boolean property **is not equivalent** to modern options and cannot be blindly mapped to `framework`. When upgrading:

1. Identify the exact version from **the project's** dependency/build metadata.
2. Read the docs for that version rather than copying Boot 4.2 configs.
3. Locate manual filter/valve declarations and old settings.
4. Migrate cleanly once to the namespace supported by the target version.
5. Compare actual behavior behind a proxy in integration tests.

This lesson **does not ask you to edit build files**: the steps above describe a real-project migration workflow, not edits to the course content repository.

## 4. Distinguish the three strategies before reading YAML

### 4.1. Web-server/native strategy

Choosing `native` (Boot 2.2–4.1) or `web-server` (Boot 4.2) makes the **web server** responsible for interpreting forwarded metadata within its supported capabilities.

Examples:

- Servlet Tomcat has mechanisms like `RemoteIpValve` for remote IP and protocol, with `internalProxies`/`trustedProxies`.
- Jetty has Jetty's own forwarding mechanism.
- WebFlux on Reactor Netty has its own server-native handling, **different from Tomcat**.

**Pros:** Server-layer integration, suited when only common server-supported headers are needed, able to process request metadata before Servlet/WebFlux application code.

**Limits:** Does not automatically support all headers, especially RFC `Forwarded`, prefixes, IPv6, multi-hop chains, or identical remote IP rules across every server. Native does not remove the obligation to configure trusted proxies.

### 4.2. Framework strategy

Choosing `framework`:

- **Servlet:** Spring Framework uses `ForwardedHeaderFilter`.
- **Reactive/WebFlux:** Spring Framework uses `ForwardedHeaderTransformer`.

This helps when the web server lacks support for the header family or prefix used by the proxy.

**Security note:** Spring Framework components do not verify on their own that data came from a trusted proxy IP. They **transform requests from headers**, so direct backend access must be blocked and forwarded headers stripped/overwritten at the edge.

### 4.3. None strategy

`none` means Boot does not enable forwarded-header processing via this strategy. The backend then typically observes the internal hop's address.

Choose `none` when:

- The app does not need request-derived public URLs.
- Proxies are untrusted or the backend may receive requests from uncontrolled sources.
- The app uses an explicitly managed canonical public base URL for critical links.

**Do not mistake `none` for blocking all spoofed headers.** A custom container, custom WebFilter/Servlet Filter, or gateway could still read `X-Forwarded-Host` directly. If data is untrusted, prevent every consumer from using it.

### 4.4. Comparison by deployment goal

| Goal | Priority option | What must be proven |
|---|---|---|
| Only HTTPS proto/remote IP via trusted LB | Web server/native | Server supports required headers and trusted peers |
| Need RFC 7239 `Forwarded: proto/host` | 4.2: `naming=rfc-7239` with supporting server, or `framework` | Config starts cleanly; URIs are accurate |
| Need `X-Forwarded-Prefix` for public URLs | 4.2: `use-prefix=true` with compatible strategy | Redirects, context path, and matchers align |
| Tomcat + `use-prefix=true` in Boot 4.2 | **Framework**, do not pick web-server | Tomcat native lacks `use-prefix` support per release notes |
| Tomcat + `naming=rfc-7239` in Boot 4.2 | **Framework**, do not pick web-server | Tomcat native lacks that RFC naming support per release notes |
| Jetty + `use-prefix=true` in Boot 4.2 | **Framework** | Jetty native lacks prefix support per release notes |
| No trust boundary | `none` and/or canonical URL | No consumer trusts forged client headers |
| App receives session cookies through proxy | Any strategy fitting the trust boundary | **CSRF, authentication, authorization remain separate** |

## 5. Before Boot 4.2: standard configs per strategy

The snippets below apply to **Boot 2.2–2.7, 3.x, and 4.0–4.1**, based on the `server.forward-headers-strategy` contract. Do not use them verbatim as preferred configs for 4.2.

### 5.1. Using Spring Framework

```yaml
# Spring Boot 2.2–4.1
server:
  forward-headers-strategy: framework
```

- Servlet: `ForwardedHeaderFilter` processes metadata.
- WebFlux: `ForwardedHeaderTransformer` processes metadata.
- Test how the active stack resolves `Forwarded` vs. `X-Forwarded-*` per policy.
- If the app already registers a manual filter/transformer, avoid duplicate handling.
- The trust boundary must be established **before** the application.

### 5.2. Using native server

```yaml
# Spring Boot 2.2–4.1
server:
  forward-headers-strategy: native
```

This is a familiar choice when the edge emits `X-Forwarded-For` and `X-Forwarded-Proto` supported by the web server.

**Do not assume native means complete:** Test `X-Forwarded-Host`, port 8443, and prefixes if used by the app. Those cases may be unsupported or follow unexpected precedence.

### 5.3. Disabling forwarded strategy

```yaml
# Spring Boot 2.2–4.1
server:
  forward-headers-strategy: none
```

When building password reset links or callbacks from a fixed URL, use a custom application property, e.g.:

```yaml
app:
  public-base-url: "https://portal.example.test:8443/app"
```

`app.public-base-url` is an **illustrative application-defined property**, not a built-in Spring Boot property. Using it requires code reading the config and a proper URI builder; it does not automatically adjust Spring Security redirects.

### 5.4. Tomcat + TLS termination: context-root redirects

Boot 2.x–4.1 docs note:

```properties
server.tomcat.redirect-context-root=false
```

When Tomcat redirects the context root at container level **before** `X-Forwarded-Proto` is applied, a redirect may use internal HTTP. Depending on container/relative-redirect setup, this property lets the proxy scheme apply properly.

**Do not blindly copy to Boot 4.2:** The corresponding property moved to `server.tomcat.servlet.redirect-context-root`. Moreover, changing context-root redirects **does not replace** a trust boundary or fix all callbacks.

## 6. Spring Boot 4.2: version-accurate new configuration

Per Spring Boot **4.2.0** release notes, forwarded-header settings live under:

```text
server.request.header.forwarded
```

### 6.1. Choosing native web-server handling

```yaml
# Spring Boot 4.2+
server:
  request:
    header:
      forwarded:
        strategy: web-server
```

Or:

```properties
server.request.header.forwarded.strategy=web-server
```

`web-server` is the new name replacing `native` in this contract. Try it first when the web server fully supports the headers sent by your proxy; Boot 4.2 itself recommends preferring server-level support where possible.

### 6.2. Choosing Spring Framework handling

```yaml
# Spring Boot 4.2+
server:
  request:
    header:
      forwarded:
        strategy: framework
```

Or:

```properties
server.request.header.forwarded.strategy=framework
```

Servlet uses `ForwardedHeaderFilter`; Reactive uses `ForwardedHeaderTransformer` as managed by Boot. Choose this when the server lacks required naming/prefix support or when verified framework-level behavior is needed.

### 6.3. Disabling forwarded metadata transformation

```yaml
# Spring Boot 4.2+
server:
  request:
    header:
      forwarded:
        strategy: none
```

Even with `none`, audit custom filters reading headers directly, proxy routes, and canonical link builders. Never use `none` to sidestep a CSRF issue still present in browser-session flows.

### 6.4. Choosing the header family: default X-Forwarded or RFC 7239?

In Spring Framework 7.1 and Boot 4.2, forwarded-header handling **distinguishes header families**. Boot 4.2 defaults to the common `X-Forwarded-*` family.

If your proxy emits only standard RFC 7239 headers:

```http
Forwarded: for=198.51.100.24;proto=https;host="portal.example.test:8443"
```

configure:

```yaml
# Boot 4.2: select RFC 7239 naming
server:
  request:
    header:
      forwarded:
        strategy: framework
        naming: rfc-7239
```

`server.request.header.forwarded.naming=rfc-7239` is a 4.2 property. **Do not add this property to Boot 3.x expecting it to work.**

When choosing `rfc-7239`, verify by testing that:

- The real edge emits syntactically valid `Forwarded` with needed public host/port.
- Clients cannot inject the header themselves and have the backend trust it.
- No conflicting `X-*` headers are read as authoritative by another component.
- The filter/transformer actually consumes the chosen family.
- Naming configuration is supported by the web server or framework strategy.

**Boot 4.2 limitation:** Per release notes, Tomcat native does **not** support `rfc-7239` under this option; with Tomcat, switch to `framework` when RFC naming is required. Boot may **fail startup** if an unsupported server combination is selected.

### 6.5. Enabling `X-Forwarded-Prefix` intentionally

This is an easy migration change to miss. In Boot 4.2, **`X-Forwarded-Prefix` is ignored by default**, regardless of strategy.

If the public path is:

```text
https://portal.example.test/app/api/orders
```

while ingress rewrites it to:

```text
http://app.internal:8080/api/orders
```

and emits:

```http
X-Forwarded-Prefix: /app
```

and you want the application to process the prefix via the corresponding forwarding mechanism, configure:

```yaml
# Spring Boot 4.2: framework prefix support
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true
```

Or when server-native **genuinely supports** prefixes:

```yaml
# Use only when the web server is confirmed to support it.
server:
  request:
    header:
      forwarded:
        strategy: web-server
        use-prefix: true
```

**Capability warning:** Boot 4.2 states that **Tomcat and Jetty do not support `use-prefix` in `web-server` mode**. Startup can fail on unsupported combinations; the solution is choosing `framework` or revising the proxy prefix contract. Never "drop `use-prefix`" solely to make the server boot if the app needs it for redirects/cookie paths.

### 6.6. Combining prefix with RFC naming

A Boot 4.2 app configuration may specify:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        naming: rfc-7239
        use-prefix: true
```

However, understand the two inputs: standard `Forwarded` carries `for/proto/host` parameters—**there is no `X-Forwarded-Prefix` inside RFC 7239**. Therefore, **do not assume** setting RFC naming and `use-prefix=true` makes every independent prefix work identically across all setups. Verify the exact prefix header emitted by the proxy, the actual framework contract, and test URIs/context paths/redirects. If needed, pick a proxy + framework convention that is truly supported together.

### 6.7. Can the old property name still be used?

In Boot 4.2, `server.forward-headers-strategy` **is deprecated** in favor of `server.request.header.forwarded.strategy`. Do not rely long-term on backward compatibility.

Dangerous case:

```yaml
# ANTI-PATTERN on Spring Boot 4.2: duplicate strategy properties.
server:
  forward-headers-strategy: native
  request:
    header:
      forwarded:
        strategy: web-server
```

Per 4.2 release notes, **configuring both property names causes startup failure**, even when their values look equivalent. Remove the old property from every config source before rollout.

**Search all sources:** `application.yml`, profile-specific configs, environment variables, Helm values, ConfigMaps, deployment descriptors, config servers, command-line arguments, and secret/config mounts. A property can live outside source code.

## 7. Decision tree for picking a version-accurate strategy

```mermaid
flowchart TD
    A["Identify Spring Boot patch version + web stack"] --> B{"Boot >= 4.2?"}
    B -- "No" --> C["Use server.forward-headers-strategy"]
    B -- "Yes" --> D["Use server.request.header.forwarded.strategy"]
    C --> E{"Trusted proxy + non-public backend?"}
    D --> E
    E -- "No" --> F["Do not blindly trust forwarded headers\nnone/canonical URL, fix infra"]
    E -- "Yes" --> G["Identify header family, prefix, port, multi-hop"]
    G --> H{"Server-native supports full contract?"}
    H -- "Yes" --> I["native (older) / web-server (4.2)"]
    H -- "No" --> J["framework\nServlet Filter / WebFlux Transformer"]
    I --> K["Integration + edge spoofing tests"]
    J --> K
```

### Step 1 — Verify the exact running version

Never guess from a README or stale artifact cache. Check:

- The Spring Boot version resolved in the actual build.
- The matching Spring Framework version; Boot 4.2 ships with Framework 7.1 forwarding changes.
- Web stack: **Spring MVC/Servlet** or **WebFlux/Reactive**.
- Actual embedded server: Tomcat, Jetty, Reactor Netty, or an alternative server.
- Whether staging/production runs the exact artifact just built.

**Do not expose Actuator `/env` publicly** to inspect properties; use build metadata, test runtimes, or configuration checks in an internal managed environment.

### Step 2 — Define the external request contract

Record explicitly:

```text
Public URL:       https://portal.example.test:8443/app/orders
Backend URL:      http://orders.internal:8080/orders
Trusted edge:     ingress-a (mTLS or trusted network)
Forwarding family: X-Forwarded-*
Public prefix:    /app (stripped by edge before upstream)
Client IP policy: trusted ingress + CDN chain if present
```

If the proxy emits RFC `Forwarded` while the app expects the X-family, enabling a strategy may not restore the desired scheme/host. If using port 8443 and the proxy omits port info, redirects may default to 443.

### Step 3 — Establish the trust boundary

Prerequisites:

1. Edge verifies public `Host`/`:authority` and TLS listener.
2. Edge **strips or overwrites** all `Forwarded`/`X-Forwarded-*` sent by Internet clients.
3. Backend accepts connections only from trusted proxies or with equivalent service-identity authentication.
4. CDN/LB/ingress hops clearly state who may create and who may append metadata.
5. Never use raw `X-Forwarded-For` as authentication or authorization.
6. Never grant admin privileges based on unverified `Host`/`X-Forwarded-Host`.

Without a trust boundary, **do not enable framework/native hoping the library stops spoofing**.

### Step 4 — Pick the strategy matching your needs

- **No request-derived public URL needed:** `none` and an appropriate canonical URL.
- **Need scheme/host/port from trusted proxy, supported by server:** `native` (pre-4.2) or `web-server` (4.2).
- **Need prefix/RFC naming unsupported by server:** `framework`.
- **Unsure of support:** test on the exact version rather than guessing from another servlet/reactive stack.

### Step 5 — Test the full contract, not just startup

Clean startup is necessary but **insufficient**. The app can still emit HTTP redirects, drop prefixes, set wrong cookie Paths, or misroute CSRF matchers. Run the tests designed in sections 12–15.

## 8. Servlet: configuring by version and server

### 8.1. Framework configuration

Boot 3.x/4.1:

```yaml
server:
  forward-headers-strategy: framework
```

Boot 4.2:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true  # Enable only when proxy sends a valid /app prefix
```

Spring MVC uses `ForwardedHeaderFilter` so the app observes scheme/host/port and supports framework prefix/redirect handling.

**Do not manually register another `ForwardedHeaderFilter`** when Boot already configures it via property. Avoid running both a container-native valve and framework filter on the same metadata, causing inconsistent host/port/prefix behavior.

### 8.2. Native Tomcat

Boot 3.x/4.1:

```yaml
server:
  forward-headers-strategy: native
  tomcat:
    remoteip:
      remote-ip-header: x-forwarded-for
      protocol-header: x-forwarded-proto
```

Boot 4.2 with `web-server`:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: web-server
  tomcat:
    remoteip:
      remote-ip-header: x-forwarded-for
      protocol-header: x-forwarded-proto
```

Depending on container setup, Tomcat `RemoteIpValve` resolves client IP/protocol using `internalProxies` and `trustedProxies`. **Never set an overly broad trust regex just to treat every request as proxied**, especially if a non-ingress pod/container can connect within a private range.

**Boot 4.2 limitation:** With Tomcat, if `naming=rfc-7239` or `use-prefix=true` is needed, release notes instruct using `framework` because those native combinations are unsupported.

### 8.3. Tomcat context-root redirect by version

| Version | Property to check behind TLS-terminating proxy |
|---|---|
| Boot 2.2–4.1 | `server.tomcat.redirect-context-root=false` |
| Boot 4.2 | `server.tomcat.servlet.redirect-context-root=false` |

Version 4.2 notes explain that when `use-relative-redirects` is false and Tomcat generates an absolute context-root redirect, this setting allows protocol forwarding to take effect before the redirect. If the app already uses relative redirects, behavior may differ.

Never toggle this property as a "fix-all for proxy bugs"; test actual `Location` headers.

### 8.4. Tomcat-processed headers do not equal authorization

`RemoteIpValve` can update remote IP/proto details on the Servlet request. Yet:

- Authentication/authorization remains handled by Spring Security or a proper IAM layer.
- `CsrfFilter` must still validate tokens on unsafe browser-cookie routes.
- CORS needs caller `Origin` allowlists.
- HSTS/CSP/security headers need dedicated policies and tests.
- Servlet `StrictHttpFirewall` does not validate forwarded hosts.

An IP address that "looks internal" must never bypass `authenticated()` or `hasAuthority(...)`.

## 9. WebFlux Reactive: framework vs. web-server strategy

WebFlux uses `ServerHttpRequest`, `ServerWebExchange`, and `SecurityWebFilterChain`, not `HttpServletRequest`.

### 9.1. Framework-level WebFlux

Boot 4.2:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true
```

With Spring Framework support, WebFlux uses `ForwardedHeaderTransformer` to process forwarded metadata **before WebFilters** consume the request in the standard pipeline. If the app avoids Boot auto-config, declare it manually in the right context:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    return new ForwardedHeaderTransformer();
}
```

**Important in Boot 4.2:** When configuring manually with Spring Framework 7.1, verify the family/naming configuration API in the exact version. Never treat a no-arg sample bean as proof that RFC and X-family headers are handled simultaneously under identical rules. When using Boot properties, let auto-configuration own the contract and test behavior.

### 9.2. Native Reactive server

In WebFlux, Boot 4.2's `web-server` relies on the server runtime (commonly Reactor Netty, though WebFlux can run on other containers). Do not copy `server.tomcat.remoteip.*` properties to Reactor Netty expecting them to work.

Check:

- Does the Reactor Netty/Jetty version read `Forwarded`, `X-Forwarded-Host`, and external ports under the chosen naming?
- Does the native server support `X-Forwarded-Prefix` per Boot 4.2?
- Which peer IPs are trusted for forwarded client IP processing?
- On conflicting headers, does the server reject or follow specific precedence?
- When a proxy bridges TLS termination and internal HTTP, do URIs/redirects reflect the external scheme?

Answer with **version-specific documentation + integration tests**, never with a hand-wave like "WebFlux is stateless".

### 9.3. Remove-only mode in the framework

`ForwardedHeaderFilter` (Servlet) and `ForwardedHeaderTransformer` (Reactive) provide remove-only mode in their respective APIs:

```java
ForwardedHeaderTransformer transformer =
    new ForwardedHeaderTransformer();
transformer.setRemoveOnly(true);
```

Its purpose is to **strip forwarded headers recognized by the implementation** without using them to transform the URI. Do not expect public host/proto restoration when using remove-only alone.

Remove-only also cannot "undo" a container/server-native step that already consumed spoofed headers earlier. Effective defense must happen at the trusted edge.

## 10. Unified Nginx edge sample for both Boot generations

Suppose the public URL is `https://portal.example.test:8443/app/...` and upstream is `http://app.internal:8080/...`. Nginx is the direct TLS edge, the backend is closed to the Internet, and ingress strips `/app` before proxying.

```nginx
server {
    listen 8443 ssl;
    server_name portal.example.test;

    # Certificate/TLS, default deny vhost, access control, and network
    # policies must exist in full production configuration.

    location /app/ {
        proxy_pass http://app.internal:8080/;

        # Public target host controlled by the vhost.
        proxy_set_header Host portal.example.test:8443;

        # Do not forward client-declared RFC Forwarded verbatim.
        proxy_set_header Forwarded "";

        # Authoritative metadata, not read from $http_x_forwarded_*.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 8443;
        proxy_set_header X-Forwarded-Prefix /app;

        # Direct edge: overwrite XFF with observed TCP peer.
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

**Example limit:** This snippet illustrates an ingress with a fixed public host, not a complete production Nginx file. Never use raw `$remote_addr` as client IP when Nginx sits behind a CDN/LB lacking trusted real-IP config.

**Specifically for Boot 4.2:** If Spring needs `/app` to build public URLs, the app must enable `use-prefix=true` and choose a supporting strategy. Earlier versions/frameworks may have handled prefixes differently; do not assume upgrades preserve implicit behavior.

### 10.1. When the proxy uses RFC `Forwarded` instead of the X-family

A trusted edge may emit:

```http
Forwarded: for=198.51.100.24;proto=https;host="portal.example.test:8443"
```

Boot 4.2:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        naming: rfc-7239
```

Do not mix the X-family Nginx config above with conflicting RFC headers. Establish **one authoritative source** for scheme/host/port. If the proxy also sends `X-Forwarded-Prefix`, explicitly test naming/prefix rules in your Boot 4.2 config.

## 11. The trust boundary is independent of Spring Boot version

Boot 2.x, 3.x, and 4.x all face the same risk: **HTTP headers are client-injectable data**.

### 11.1. Host/proto/IP forwarding attacks

```http
GET /forgot-password HTTP/1.1
Host: portal.example.test
Forwarded: proto=https;host=attacker.example;for=127.0.0.1
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: http
X-Forwarded-For: 127.0.0.1
```

If the backend is directly reachable or the edge fails to strip/overwrite, URIs can turn into forged hosts, redirects/links break, and IP audit logs are poisoned.

### 11.2. Normalization workflow at the trusted edge

```mermaid
flowchart TD
    U["Internet / untrusted client"] --> E["Edge: verify TLS, Host, vhost"]
    E --> S["Strip incoming Forwarded and X-Forwarded-*"]
    S --> O["Overwrite with public proto/host/port/prefix"]
    O --> N["Backend accepts connections only from trusted proxies"]
    N --> A["Spring Boot framework / server-native"]
    A --> B["Spring Security: auth, CSRF, CORS, headers"]
    U -. "Direct backend access must be blocked" .-> N
```

- **Strip:** discard client-declared forwarded data.
- **Overwrite:** write facts verified by the TLS edge/vhost/remote peer.
- **Append:** use only when the preceding chain is already governed by a trusted-hop policy; never preserve a forged XFF prefix and read the first element as real IP.
- **Host allowlist:** restrict permitted domains, especially where password-reset URLs, callbacks, or tenant routing are generated.
- **Network policy:** block edge-bypassing backend access.
- **mTLS/service identity:** consider when multiple internal workloads can reach the backend port.

`ForwardedHeaderFilter`, `ForwardedHeaderTransformer`, or server-native support **do not replace** these steps.

### 11.3. Multi-hop and proxy CIDRs

With `Browser → CDN → LB → ingress → Spring`, you cannot trust every header reaching ingress solely because the request arrived from a private range. Ingress must know which upstreams are allowed, who emits canonical `proto/host/port`, and how `X-Forwarded-For` is preserved/appended.

An internal workload can still send `X-Forwarded-For: 127.0.0.1`. Never grant admin privileges from that data. With Tomcat native, `internalProxies`/`trustedProxies` must match topology rather than trusting the whole Internet via regex.

## 12. Step-by-step Boot 4.1 → 4.2 migration

### 12.1. Before migration: example service using a prefix

```yaml
# Boot 4.1
server:
  forward-headers-strategy: framework
```

The app serves browsers at:

```text
https://portal.example.test:8443/app/login
```

The proxy strips `/app` and sends `X-Forwarded-Prefix: /app`. Where 4.1 handled prefixes, Spring redirects could include `/app/login`.

### 12.2. After migration: explicit naming and prefix config

```yaml
# Boot 4.2
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true
```

If the edge uses RFC `Forwarded` instead of X-family, add `naming=rfc-7239` and test that prefix handling works as expected.

Do not leave:

```yaml
server:
  forward-headers-strategy: framework
```

in another profile/env, because Boot 4.2 forbids configuring **both** old and new names simultaneously.

### 12.3. Migrating `native` → `web-server`

Old config:

```properties
server.forward-headers-strategy=native
```

Replace with:

```properties
server.request.header.forwarded.strategy=web-server
```

However, if the app needs `X-Forwarded-Prefix` and runs Tomcat/Jetty under Boot 4.2 limits, **do not** blindly keep `web-server` and enable `use-prefix=true`. Switch to `framework` or redesign the public prefix contract around server capabilities.

### 12.4. Audit all config sources, not just `application.yml`

A property can originate from:

| Source | Example risk |
|---|---|
| `application.yml` | New config added while old property remains |
| `application-prod.yml` | Legacy strategy left active in production profile |
| Env var | `SERVER_FORWARD_HEADERS_STRATEGY=native` still in deployment |
| Helm chart/ConfigMap | Stale values rendered again |
| Startup args | Command-line flags override naming/strategy |
| Config server | Legacy global property from shared environment |
| Unit/integration tests | Tests still running with obsolete properties |
| Manual bean/valve | Framework/native processing registered redundantly |

Boot 4.2 provides deprecated-property checks; never treat a migration helper as a **substitute** for removing old properties and writing regression tests.

### 12.5. Pre/post-upgrade checklist

| Item | Before | After |
|---|---|---|
| App startup | Boot 4.1 with old name | Boot 4.2 using new name only |
| Naming | Header family per old behavior | Explicit default `x-forwarded` or `rfc-7239` |
| Prefix | App used `X-Forwarded-Prefix` | `use-prefix=true` if needed |
| Server capability | Native handled select headers | No unsupported native combinations chosen |
| URI | `https://portal.example.test:8443/app/...` | Preserves accurate external URL |
| Login/OAuth | Callbacks match scheme/port/prefix | Callbacks unchanged unintentionally |
| Cookie/CSRF | Browser session works | Sessions/CSRF remain functional |
| Security chain | Web/m2m APIs enter right chains | No routes slip into wrong CSRF-off chain |
| Spoofing | Edge blocks forged headers | Edge still blocks after ingress/config changes |
| Rollback | Old-version config preserved | Never roll back 4.2 config into 4.1 |

**Rollback must revert the config to match the target version.** Never roll back only the JAR while keeping the new `server.request.header.forwarded.strategy` in Boot 4.1, where the property will not work as expected.

## 13. Impact on Spring Security HTTP Protection

A misconfigured forwarding strategy causes failures beyond URL generation. Evaluate it alongside the module's protective layers.

### 13.1. HTTPS redirects and HSTS

If TLS terminates at the proxy while the backend sees HTTP, `isSecure()` (Servlet) or URI scheme (WebFlux) can trigger:

- Redirects to `http://app.internal:8080`.
- HTTPS → HTTP → HTTPS loops when both edge and Spring enforce HTTPS.
- `Strict-Transport-Security` missing from Spring Security if requests are not considered HTTPS.

Place HSTS at the **TLS edge** or in Spring Security per explicit policy; inspect browser-facing responses. Never disable HSTS/HTTPS enforcement to work around broken forwarded metadata.

### 13.2. Session cookies and SameSite

Auth cookies must be verified against the **public URL**:

- `Secure` aligns with external HTTPS.
- `HttpOnly` limits JS cookie reads but does not stop browser submission.
- `SameSite` mitigates certain cross-site contexts; does not replace CSRF.
- `Domain`/`Path` must match public hostname and prefix.
- Login/logout, session fixation, and CSRF token lifecycle must operate across the proxy.

Ignoring `X-Forwarded-Prefix` after upgrading to Boot 4.2 can break Paths/redirects; browsers fail to send session cookies or CSRF tokens, yielding 401/302/403.

### 13.3. CORS: caller origin is not forwarded host

`Origin: https://app.example.test` describes the **web source** of the request. `X-Forwarded-Host: api.example.test` describes the **public target** per proxy. CORS allowlists must rely on approved frontend origins, never using forwarded hosts as dynamic allowed origins.

If a redirect drops `:8443`, browsers may throw CORS errors from the unintended origin shift. Fix the port/redirect first; never relax `Access-Control-Allow-Origin: *` to salvage credentialed flows.

### 13.4. CSRF and chain scope

With cookie sessions or JWT cookies, state-changing methods require CSRF tokens per policy. `framework`/`web-server`/`native` do not replace `CsrfFilter` or `CsrfWebFilter`.

Dangerous scenario:

```text
Public /app/api/web/orders
   -> proxy rewrite
   -> backend /api/web/orders
   -> securityMatcher unexpectedly picks bearer-only CSRF-off chain
```

Never assume `X-Forwarded-Prefix` only affects redirects without interacting with how request paths/`contextPath` are observed. Test matchers on the real stack, especially after Boot 4.2 and `use-prefix`.

### 13.5. CSP, headers, and HTTP firewall

CSP can restrict `connect-src`/`form-action` to specific origins. Redirects to the wrong host/port can violate frontend CSP, yet CSP does not verify forwarded hosts.

Servlet `StrictHttpFirewall` can block unusual URL encodings/methods before CSRF runs; it does not check proxy trusted CIDRs by default. Never loosen HTTP firewall rules when path rewrites/forwarded prefixes are misconfigured.

Other security headers must be verified on **real post-edge responses**, since some are added by proxies and others by Spring Security chains.

## 14. Mandatory testing model across versions

Seeing the app start and GET `/health` return 200 is insufficient. Test all three layers:

| Layer | What to prove | Tools |
|---|---|---|
| Framework/server | Requests are interpreted properly per strategy/version | Spring Boot integration tests, MockMvc/WebTestClient, or real server |
| Spring Security | Filter chains, CSRF, authn/authz, CORS, HSTS, cookies operate | Security integration tests |
| Edge/network | Clients cannot spoof forwarded metadata; no direct-origin bypass | Staging Nginx/ingress/CDN tests, network validation |

### 14.1. Version and stack matrix

| Case | Boot 3.x/4.1 | Boot 4.2 |
|---|---|---|
| Framework config | Old property `framework` | New property `framework` |
| Server-native config | Old property `native` | New property `web-server` |
| None config | Old property `none` | New property `none` |
| RFC `Forwarded` | Per pre-upgrade stack/framework | `naming=rfc-7239` when needed |
| `X-Forwarded-Prefix` | Test legacy behavior | `use-prefix=true` if needed |
| Tomcat native + RFC | Per current version support | Unsupported combo → pick `framework` |
| Tomcat/Jetty native + prefix | Do not assume automatically | Unsupported in 4.2 → `framework` |
| Setting both old and new names | Unused | **Must fail startup** per release notes |
| Edge header spoof | Must block | Still must block |
| Security chain | Keep browser cookies out of CSRF-off | Keep browser cookies out of CSRF-off |

### 14.2. Outputs to verify

Public request:

```text
https://portal.example.test:8443/app/orders
```

Verify:

- `scheme=https`, `host=portal.example.test`, **port=8443**.
- External `/app` prefix appears accurately in URIs/redirects when required by contract.
- Requests reach handler `/orders` or matching route per proxy mapping.
- `Location` avoids `app.internal:8080`, missing `:8443`, or duplicated `/app/app`.
- Login and OAuth2/OIDC callbacks match the registered origin/port/prefix.
- `Set-Cookie` carries accurate Secure/HttpOnly/SameSite/Path.
- HSTS/CSP/CORS headers align with policy, never assumed present by default.
- Spring Security matchers pick the right chain; missing/invalid CSRF tokens are blocked.

### 14.3. Never treat a lone 403 status as sufficient proof

A POST returning 403 could stem from CSRF, authorization, CORS, or business logic. Require paired tests:

1. Browser with valid session cookie, POST without CSRF token → rejected.
2. Same principal/permissions and valid body, with valid CSRF token → reaches business logic.

Likewise, if a bearer-only API receives a valid session cookie without a bearer token, it must reject **authentication**; never prove this using an invalid dummy cookie.

## 15. Servlet testing examples

### 15.1. Test-only probe controller

```java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PublicUrlProbe {

    @GetMapping("/__test/public-url")
    Map<String, Object> address(HttpServletRequest request) {
        return Map.of(
            "scheme", request.getScheme(),
            "secure", request.isSecure(),
            "host", request.getServerName(),
            "port", request.getServerPort());
    }
}
```

Keep the controller strictly in test profiles or appropriately protected; never expose internal infrastructure info in production.

### 15.2. MockMvc with framework filter

The example below measures **`ForwardedHeaderFilter` behavior**, not edge sanitization:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ServletForwardedHeaderTest {

    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new PublicUrlProbe())
        .addFilters(new ForwardedHeaderFilter())
        .build();

    @Test
    void frameworkRestoresExternalAuthority() throws Exception {
        mvc.perform(get("/__test/public-url")
                .header("X-Forwarded-Proto", "https")
                .header("X-Forwarded-Host", "portal.example.test")
                .header("X-Forwarded-Port", "8443"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.scheme").value("https"))
            .andExpect(jsonPath("$.secure").value(true))
            .andExpect(jsonPath("$.host").value("portal.example.test"))
            .andExpect(jsonPath("$.port").value(8443));
    }
}
```

**Version caveat:** This example uses the X-family for illustration. With Spring Framework 7.1 and Boot 4.2, if registering the filter manually outside Boot, check the framework naming config API for that version; **do not conclude from this test that every header family is accepted automatically**.

`standaloneSetup` does not run Tomcat's native valve or the full Spring Security filter chain. To verify Boot auto-configuration, start a real context/server.

### 15.3. Testing native Tomcat and pre-Servlet-filter bugs

With `native`/`web-server`, use `@SpringBootTest(webEnvironment=RANDOM_PORT)` or a real container test with matching proxy settings. Never use standalone MockMvc to claim `RemoteIpValve` ran.

Required tests:

- Trusted upstream with valid protocol/remote-IP.
- Non-trusted peer sending spoofed headers → no trusted forwarding effect.
- XFF containing forged loopback entry → does not bypass IP allowlist.
- Context-root redirect preserves scheme if generated by container before filters.
- Boot 4.2 with `use-prefix=true` + Tomcat `web-server` strategy: verify startup **fails as expected** for unsupported combinations; switch to `framework`.

## 16. Reactive WebFlux testing examples

In a WebFlux app with `ForwardedHeaderTransformer` registered by Boot under the right strategy, a test controller can return URI details:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class ReactivePublicUrlProbe {

    @GetMapping("/__test/public-url")
    Map<String, Object> address(ServerWebExchange exchange) {
        var uri = exchange.getRequest().getURI();
        return Map.of(
            "scheme", uri.getScheme(),
            "host", uri.getHost(),
            "port", uri.getPort(),
            "contextPath", exchange.getRequest()
                .getPath().contextPath().value());
    }
}
```

In an integration test with the probe, test security routing, and `WebTestClient` properly wired:

```java
webTestClient.get()
    .uri("/__test/public-url")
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

**Fixture and limits:** The test must boot the right Boot version/strategy, ensure `/__test/public-url` is open only in tests, and confirm the transformer is active. It measures **WebFlux metadata interpretation**, not whether the proxy blocks client spoofing.

### 16.1. Boot 4.2-specific test for prefixes

When enabling:

```properties
server.request.header.forwarded.strategy=framework
server.request.header.forwarded.use-prefix=true
```

and sending `X-Forwarded-Prefix: /app` via the test fixture, check:

- URI/`contextPath`/`pathWithinApplication` per current framework contract.
- Redirects contain `/app` only once.
- Router/`SecurityWebFilterChain` observes the expected path.
- Browser session cookie Path and CSRF token work against the public path.
- Comparison test with `use-prefix=false` to highlight 4.2 differences.

**Never claim** the transformer alone automatically adapts every path matcher; behavior depends on the web framework, proxy rewrites, and how matchers consume request paths.

### 16.2. Reactive CSRF security test

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void webOrderWithoutCsrfIsRejected() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void webOrderWithCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

`mockUser` simulates authentication to isolate CSRF and authorization. It does not test cookie fallback or JWT decoders. To prove bearer-only routes reject cookie sessions, establish a **real valid browser session** and call the bearer endpoint without a bearer token.

## 17. Testing through the edge and real infrastructure

Run only on authorized staging/infrastructure.

### 17.1. Positive: public URL works

```bash
curl -i 'https://portal.example.test:8443/app/login'
```

Inspect `Location`, `Set-Cookie`, HSTS/CSP (if configured), port 8443, and prefix `/app`.

### 17.2. Negative: client sends spoofed metadata

```bash
curl -i \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=attacker.example' \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Port: 8080' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test:8443/app/login'
```

The proxy may **reject** the request or **overwrite** with authoritative metadata. Correct outcomes guarantee:

- Host `attacker.example` never appears in reset links/redirects.
- Public HTTPS is never downgraded to HTTP by forged client headers.
- Port 8443 is never replaced with 8080.
- Prefix `/admin` never enters public URLs or routing.
- IP `127.0.0.1` never grants internal privileges.

**Never treat Spring mock tests with fake headers as anti-spoofing proof**; the edge itself must be tested.

### 17.3. Direct-origin bypass

Even when the edge sanitizes cleanly, if the Internet can hit backend `:8080` directly with `Forwarded: host=attacker.example`, the app can still trust forged data. Attempt connections from an **unauthorized source** in a controlled test environment; the backend must be blocked by appropriate ACLs/security groups/NetworkPolicies/mTLS.

### 17.4. Testing Boot startup on invalid configs

In tests dedicated to Boot 4.2:

- Both old and new properties present ⇒ test expects **startup failure**, confirming duplicate config is caught.
- `web-server` + `naming=rfc-7239` on Tomcat ⇒ **unsupported** per release notes; pick `framework` before rollout.
- `web-server` + `use-prefix=true` on Tomcat/Jetty ⇒ **unsupported** per release notes; pick `framework`.
- Strategy mismatching actual web server ⇒ require behavior tests and block release.
- `server.tomcat.redirect-context-root` left over when migrating to 4.2 ⇒ update to new property and test behavior.

These are config compatibility checks, **not** HTTP CSRF tests.

## 18. Symptom-based troubleshooting

| Symptom | Most likely cause | How to verify |
|---|---|---|
| Boot 4.2 fails startup after migration | Both old and new properties present; or unsupported strategy/naming/prefix combo | Configuration binding logs and 4.2 release notes |
| Boot 4.2 boots but misses `/app` in redirects | `use-prefix` defaults to false | Check proxy headers and set `use-prefix=true` with supported strategy |
| `https` right but missing `:8443` | Port forwarding/builder issue | `Forwarded: host` or `X-Forwarded-Port`, actual Location |
| Redirect to `http://internal:8080` | Strategy not applied, wrong headers, or late filter | Logged URLs observed in tests, chain/bean registrations |
| OAuth redirect URI mismatch | Wrong scheme/host/port/prefix | Redirect URI at IdP and public traffic |
| Tomcat HTTP context-root redirect | Container redirected before protocol header | Version-appropriate property and redirect response |
| Login cookie loses session | Wrong Secure/Domain/Path/SameSite or wrong redirect | Browser Set-Cookie and subsequent request |
| HSTS absent on public HTTPS | App sees HTTP or edge owns the header | `isSecure`/header writer/edge policy |
| CORS preflight fails while curl POST succeeds | Origin allowlist, preflight, or redirect | OPTIONS/Origin/Access-Control-Request-* |
| CSRF 403 after upgrade | Prefix/path chain, session, token repository | Missing/invalid/valid CSRF token and selected chain |
| Wrong client IP | Trusting invalid XFF or changed proxy chain | TCP peer, trusted CIDRs, and sanitized XFF |
| Reset link points to unknown host | Host forwarding poisoning | Edge allowlist, negative spoofing test |
| Native and framework yield different results | Different header support/precedence | Compare behavior on exact server/version |
| Changing profile changes behavior | Property lives in another env/config server/chart | Runtime config sources and startup logs |

**Never "fix" a redirect/port error by disabling CSRF or opening wildcard CORS.** Fix the right layer: proxy trust, forwarded strategy, path/URI builder, or security chain.

## 19. Comprehensive exercise: upgrading Spring Boot 4.1 to 4.2

A platform runs:

```text
Browser -> https://portal.example.test:9443/platform/
        -> TLS edge / ingress
        -> http://spring.internal:8080/
```

Version **4.1** uses:

```yaml
server:
  forward-headers-strategy: framework
```

Ingress sends:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 9443
X-Forwarded-Prefix: /platform
```

After upgrading to **4.2**, the development team:

1. Keeps the old property inside a ConfigMap.
2. Adds `server.request.header.forwarded.strategy=web-server` in `application.yml`.
3. Switches backend from WebFlux/Reactor Netty to MVC/Tomcat.
4. Omits `use-prefix`, assuming defaults stayed unchanged.
5. Proposes `csrf.disable()` when SPA POSTs hit 403.

### 19.1. Questions

1. Why can the app fail startup immediately after upgrading?
2. Why might `web-server` not fit even though Boot 4.2 recommends it where possible?
3. Why do browser redirects miss `/platform` after migration?
4. What configuration fits if Tomcat needs public prefix and X-family support?
5. Which tests must run before release?
6. Should CSRF be disabled because of the 403?

### 19.2. Reference analysis

1. Boot 4.2 forbids setting both old and new properties simultaneously. Remove `server.forward-headers-strategy` from the ConfigMap and every other config source.
2. `web-server` depends on server capabilities. Tomcat in 4.2 per release notes **does not support `use-prefix` under `web-server`**. For prefix needs, choose `framework`.
3. Starting in 4.2, `X-Forwarded-Prefix` is **ignored by default**; enable `server.request.header.forwarded.use-prefix=true` and ensure the edge emits a trusted prefix.
4. Example:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true
```

5. Test startup config, public HTTPS:9443/platform URLs, Location/OAuth callbacks, cookie Path/flags, HSTS, CORS preflight, browser CSRF tokens missing/invalid/valid, bearer-only cookie fallback, edge header spoofing, and direct-origin bypass.
6. **No.** The 403 may stem from CSRF tokens failing to match the right route/session after proxy/path migration; keep CSRF for cookie-bearing routes and fix the root cause in frontend/proxy/strategy.

**Lesson:** Upgrading Spring Boot versions can change **property names, enum values, prefix behavior, and server capabilities**. It is a security-relevant change because it affects public URLs and how Spring Security receives requests.

## 20. Version-aware review checklist

- [ ] Exact **Spring Boot minor/patch version** of the real artifact is known, never guessed from another project.
- [ ] Known whether the app uses Servlet MVC or Reactive WebFlux and the exact embedded server type.
- [ ] For Boot 2.2–4.1, `server.forward-headers-strategy` is used.
- [ ] For Boot 4.2, `server.request.header.forwarded.strategy` is used.
- [ ] `native` is not used as a new Boot 4.2 strategy value; `web-server` is used instead.
- [ ] Old and new properties are never configured **simultaneously** in Boot 4.2.
- [ ] Aware Boot 4.2 defaults to `X-Forwarded-*`; `naming=rfc-7239` is selected if the proxy emits RFC headers and the strategy supports it.
- [ ] Aware `X-Forwarded-Prefix` is ignored by default in Boot 4.2; `use-prefix=true` is enabled when required by contract.
- [ ] Tomcat `web-server` strategy is not combined with unsupported `rfc-7239` or `use-prefix` in Boot 4.2.
- [ ] Jetty `web-server` strategy is not combined with unsupported `use-prefix` in Boot 4.2.
- [ ] Spring Framework handling uses `ForwardedHeaderFilter` for Servlet or `ForwardedHeaderTransformer` for WebFlux.
- [ ] Manual filters/transformers are not registered redundantly alongside Boot auto-configuration.
- [ ] If using native Tomcat, trusted/internal proxies and remote-IP/protocol header policies are checked.
- [ ] When switching Servlet ↔ Reactive, container properties belonging to the old stack are removed.
- [ ] If using Tomcat context-root redirects, `server.tomcat.servlet.redirect-context-root` is checked in 4.2.
- [ ] Edge accepts only valid public hosts/ports and strips/overwrites Internet forwarded metadata.
- [ ] Backend is not directly public; trusted proxies/CIDRs/service identities are controlled.
- [ ] Raw `X-Forwarded-For` or host forwarding is never used for authentication/authorization.
- [ ] `Forwarded` and `X-Forwarded-*` do not conflict outside policy.
- [ ] Public scheme/host/port/prefix are tested via actual Location responses and URIs.
- [ ] Both default port 443 and custom ports 8443/9443 are tested if used in deployment.
- [ ] `/app`/`/platform` is verified to appear once, neither missing nor duplicated in redirects.
- [ ] OAuth2/OIDC callbacks and reset links are verified not to leak internal hosts or forged domains.
- [ ] Secure/HttpOnly/SameSite/Domain/Path cookies and session/CSRF token lifecycles match public URLs.
- [ ] HSTS, CSP, and security headers are verified at their owning layer rather than assumed right post-upgrade.
- [ ] CORS policy evaluates frontend `Origin`, never using `X-Forwarded-Host` as a dynamic allowlist.
- [ ] CSRF stays enabled on unsafe browser-cookie endpoints; bearer-only APIs have no cookie fallback.
- [ ] Security chains/matchers are tested against post-rewrite paths and new prefix handling.
- [ ] MockMvc/WebTestClient test framework/server behavior and **do not replace** edge anti-spoofing tests.
- [ ] Negative tests cover forged `Forwarded`/XFF/host/proto/port/prefix, plus duplicate/multi-value headers where relevant.
- [ ] Tests verify blocking direct-origin bypasses and non-trusted CDN/LB sources.
- [ ] CI checks for deprecated or duplicate properties plus startup-failure cases before deployment.
- [ ] Version rollbacks revert **both code and config** to the matching namespace/behavior.
- [ ] Logs/diagnostics never expose cookies, raw JWTs, CSRF tokens, signed webhooks, or secrets.
- [ ] Re-review triggers exist for upgrading Boot/Framework/servers, changing proxy chains, TLS, host, port, prefix, or browser clients.

## 21. Version-accurate references

When changing properties, consult **version-matching documentation**, never configuring older artifacts from a "latest" docs page:

- [Spring Boot 2.7 — Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/docs/2.7.x/reference/html/howto.html#howto.webserver.use-behind-a-proxy-server) — `server.forward-headers-strategy` property and native Tomcat.
- [Spring Boot 3.5 — Embedded Web Servers](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html) — pre-4.2 `native/framework/none` family.
- [Spring Boot 4.1 — Embedded Web Servers](https://docs.spring.io/spring-boot/4.1/how-to/webserver.html) — old property remains documented configuration.
- [Spring Boot 4.2 — Embedded Web Servers](https://docs.spring.io/spring-boot/4.2/how-to/webserver.html) — new namespace, naming, and prefix.
- [Spring Boot 4.2.0 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes) — property changes, default prefix, Tomcat/Jetty limits, and startup failure on invalid combinations.
- [Spring Boot 4.2 — Deprecated Application Properties](https://docs.spring.io/spring-boot/4.2/appendix/deprecated-application-properties/index.html) — confirms replacement of `server.forward-headers-strategy`.

For any patch version, inspect the running artifact's configuration metadata as well; if any link redirects, open the nearest version-specific page and confirm actual property/mapping behavior via startup/integration tests.

**Remember:** **Choosing a forwarded-header strategy is a decision tied to your Spring Boot version and web server capabilities, not a single forever YAML snippet.** For Boot 2.2–4.1, recognize `server.forward-headers-strategy=native/framework/none`. For **Boot 4.2**, move to `server.request.header.forwarded.strategy=web-server/framework/none`; pick appropriate naming, enable `use-prefix=true` when needed, and avoid unsupported combinations. Across every version, trust metadata **only after verification by a trusted edge**, then test full URIs/redirects, CSRF, CORS, HSTS, cookies, authorization, and anti-header-spoofing before release.
