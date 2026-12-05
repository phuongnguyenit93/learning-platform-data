# Comparing Proxy-Handling APIs of Spring Boot and Spring Framework

## 1. Why Is Forwarded-Header Handling a Security Change During Upgrades?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners apply HTTP and browser defenses with Spring Security: **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection**, across both **Servlet/Spring MVC** and **Reactive/WebFlux**. The lesson **“Comparing Proxy-Handling APIs of Spring Boot and Spring Framework”** in the **Upgrades and Compatibility** chapter focuses on recovering **scheme, host, port, prefix, and client address** after requests pass through a reverse proxy, ingress, or load balancer.

For example, a learning platform is published at:

```text
Browser: https://learn.example.com/academy/account/profile
             │ HTTPS :443
             ▼
Ingress/TLS terminator
             │ HTTP :8080, internal
             ▼
Spring Boot app: http://10.0.0.12:8080/account/profile
```

The application must distinguish:

- **Client → proxy channel:** actually uses HTTPS, public hostname `learn.example.com`, and public prefix `/academy`.
- **Proxy → backend channel:** may use internal HTTP, a private hostname, and a stripped path.
- **Forwarded metadata:** added by a trusted proxy so the backend generates URLs, redirects, and evaluates scheme/host using public metadata.
- **Trust boundary:** internet clients can spoof `Forwarded` or `X-Forwarded-*`, so the proxy must **strip or overwrite untrusted headers** before emitting trusted ones.

If a migration chooses the wrong API/strategy:
- `Location` redirects may become `http://10.0.0.12:8080/login` or `https://attacker.example/login`.
- OAuth2 Login callbacks may become `http://internal:8080/login/oauth2/code/...`, failing to match registered redirect URIs.
- HSTS or `requiresChannel`/HTTPS redirects may fail to apply or enter redirect loops.
- `Secure`/`SameSite` cookies, absolute URLs, CORS origin validation, or CSRF bootstrapping may diverge from the public model.
- The `/academy` prefix may be **dropped or duplicated** in redirects, static assets, and callbacks.
- `securityMatcher`/`pathMatchers` may be written against the public URL rather than the path the router actually receives.

**Key takeaway:** forwarded headers describe a request from the outside perspective. They are **not trustworthy simply because their names start with `X-Forwarded-`**, do not authenticate users, do not replace CSRF/CORS, and do not replace object/tenant authorization.

### Learning Outcomes

After this lesson, you will be able to:
1. Read and distinguish RFC 7239 `Forwarded` and `X-Forwarded-*` headers.
2. Choose the right Spring Boot configuration for **3.x/4.0–4.1** versus **4.2+**, including renamed properties and header naming options.
3. Distinguish **container-native** (Tomcat/Jetty/Reactor Netty) from **Spring Framework-level** forwarded-header processing.
4. Configure `ForwardedHeaderFilter` for Servlet and `ForwardedHeaderTransformer` for WebFlux per version.
5. Explain Spring Framework **7.1** changes, boolean constructors selecting a header family, and explicit opt-in for `X-Forwarded-Prefix`.
6. Establish trust boundaries and write tests preventing **Host/proto/prefix spoofing**, redirect poisoning, and spoofed client IPs.
7. Verify impacts on Spring Security **HSTS, HTTPS redirects, OAuth2 callbacks, sessions/cookies, CSRF, CORS, CSP, HTTP firewall**, and multiple security chains.
8. Build a pre- and post-upgrade regression matrix using MockMvc, WebTestClient, and HTTP through real ingress.

## 2. What Do Forwarded Headers Describe?

A real HTTPS request from the browser:

```http
GET /academy/account/profile HTTP/1.1
Host: learn.example.com
```

may be forwarded by the proxy to the backend as:

```http
GET /account/profile HTTP/1.1
Host: 10.0.0.12:8080
X-Forwarded-Proto: https
X-Forwarded-Host: learn.example.com
X-Forwarded-Port: 443
X-Forwarded-Prefix: /academy
X-Forwarded-For: 203.0.113.10
```

Addresses and hostnames in this example are **illustrative**. `203.0.113.10` belongs to the documentation IP range and does not identify a real user.

Common fields:

| Field | Intended meaning | Pitfalls to avoid |
| --- | --- | --- |
| `Host` | Current HTTP request host, possibly the upstream host. | Do not assume it is the public host. |
| `Forwarded` | RFC 7239 standard header combining `for`, `proto`, `host`, and potentially multiple hops. | Can be spoofed by clients if the proxy fails to sanitize. |
| `X-Forwarded-For` | Client/hop info supplied by proxies. | Never unconditionally trust the first or last element. |
| `X-Forwarded-Proto` | Client-to-proxy scheme, usually `https`/`http`. | A spoofed `https` can trick the app into treating requests as secure. |
| `X-Forwarded-Host` | Original public host. | A spoofed host can cause absolute redirect poisoning. |
| `X-Forwarded-Port` | Public port, e.g., 443. | Port mismatching host/scheme corrupts redirects. |
| `X-Forwarded-Prefix` | Public prefix stripped before reaching the backend. | Can be duplicated, break context paths, or be spoofed. |
| `X-Forwarded-Ssl` | Legacy convention, e.g., `on`. | Not interpreted identically by all servers/strategies. |

### RFC 7239 vs. `X-Forwarded-*`

RFC 7239 standard format:

```http
Forwarded: for=203.0.113.10;proto=https;host=learn.example.com
```

Common de-facto format:

```http
X-Forwarded-For: 203.0.113.10
X-Forwarded-Proto: https
X-Forwarded-Host: learn.example.com
X-Forwarded-Port: 443
```

Deployments may emit one format or inadvertently emit **both**. In newer versions, selecting which family is consumed is an **explicit configuration choice** rather than letting the framework guess when two sources conflict.

**RFC 7239 defines no dedicated standard parameter for `X-Forwarded-Prefix`.** Prefix handling is an extension via a separate header and normally requires explicit opt-in if truly needed.

## 3. Trust Boundary: Prerequisite Before Enabling Any Forwarded-Header Strategy

A direct HTTP sender can supply:

```http
GET /login HTTP/1.1
Host: learn.example.com
Forwarded: proto=https;host=attacker.example
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
X-Forwarded-Prefix: /malicious
```

If the backend blindly trusts these headers, it may:
- Emit `Location: https://attacker.example/...` on redirects.
- Build password-reset/login links or OAuth `redirect_uri` values using the attacker's host.
- Misread `isSecure()`/scheme in security decisions.
- Corrupt client-facing prefixes unintentionally.
- Record fake client IPs, breaking rate limiting or auditing.

### Mandatory Rule

**The proxy at the trust boundary must strip or overwrite both `Forwarded` and `X-Forwarded-*` coming from clients before adding trusted metadata.** Clearing only one family while leaving the other intact still permits spoofing.

```mermaid
flowchart TD
    A["Internet client, untrusted headers"] --> B["Trusted edge proxy"]
    B --> C["Strip/overwrite client Forwarded and X-Forwarded-*"]
    C --> D["Emit one approved public metadata contract"]
    D --> E["Backend accepts traffic only from trusted network/proxy"]
    E --> F{"Choose one forwarding strategy"}
    F -- "Web server" --> G["Native container processing"]
    F -- "Framework" --> H["ForwardedHeaderFilter/Transformer"]
    F -- "None" --> I["Do not consume forwarded metadata"]
    G --> J["Spring Security + application"]
    H --> J
    I --> J
```

**The framework cannot tell on its own whether a header came from a trusted proxy or a malicious client.** Enabling `framework` or `native` only controls **how headers are consumed**—it never proves the source is trustworthy.

### Ingress/Network Checklist

- Backend is not exposed directly to the public internet without an equivalent protection boundary.
- Edge resets both header families rather than appending to attacker-supplied values.
- Trusted proxy/hop lists are locked down for native containers and ingress systems.
- `Host` allowlists, `Forwarded`/`X-Forwarded-Host` normalization, and registered redirect URIs are enforced.
- With multiple proxies, document **which hop writes the source of truth, chain order, and precedence**.
- Never log tokens, sessions, cookies, or OAuth codes from URLs/headers during debugging.
- Test spoofed headers through **public ingress** and any controlled **direct backend path**.

## 4. Spring Boot and Spring Framework Operate at Two Different Layers

Spring Boot provides configuration to **select a strategy** based on container, auto-configuration, and environment; Spring Framework provides the **concrete HTTP request-processing components**.

| Question | Spring Boot | Spring Framework |
| --- | --- | --- |
| Enable forwarded-header handling in a Boot app | `server.forward-headers-strategy` on older lines or `server.request.header.forwarded.strategy` in 4.2. | Framework itself does not apply Boot properties. |
| Select container-native | `native` (older), `web-server` (4.2+). | Handled by Tomcat/Jetty/Reactor Netty, not `ForwardedHeaderFilter`. |
| Select Framework-level | `framework`. | `ForwardedHeaderFilter` (Servlet) / `ForwardedHeaderTransformer` (Reactive). |
| Ignore forwarded metadata | `none` or an explicitly designed remove-only policy. | `setRemoveOnly(true)` strips headers without applying them. |
| Select new header family | 4.2 `server.request.header.forwarded.naming`. | Framework 7.1 `ForwardedHeaderFilter(boolean)`, `ForwardedHeaderTransformer(boolean)`. |
| Select new `X-Forwarded-Prefix` | 4.2 `server.request.header.forwarded.use-prefix`. | Framework 7.1 `setUseForwardedPrefix(boolean)`. |
| Enforce trust boundary | Cannot replace ingress sanitization. | Cannot replace ingress sanitization. |

**Never accidentally run two forwarded-header parsing layers.** For instance, enabling native container handling *and* manually registering `ForwardedHeaderFilter` for the same headers makes host/proto/prefix and redirects unpredictable. Pick **one owner** and test over real HTTP.

## 5. Spring Boot 3.x and 4.0–4.1: Legacy Properties

These lines use the property:

```properties
server.forward-headers-strategy=native
```

Key values:

| Value | Meaning |
| --- | --- |
| `none` | Do not trust or consume forwarded headers via this strategy. |
| `native` | Delegate handling to the container/web server. |
| `framework` | Use the Spring Framework filter/transformer. |

Boot 3.5 example for Servlet or WebFlux:

```yaml
# Spring Boot 3.x/4.0–4.1
server:
  forward-headers-strategy: framework
```

When container-native handling is needed and the proxy supplies the right headers:

```yaml
# Spring Boot 3.x/4.0–4.1
server:
  forward-headers-strategy: native
```

**Do not assume the default is identical across all deployments:** Spring Boot documentation notes that on certain supported cloud platforms, the strategy may default to `native`, while other environments default to `none`. Always capture the **effective configuration** during migration, not just YAML files.

### Container-Specific Notes

- **Tomcat:** native via `RemoteIpValve`, trusting configured proxies/IPs and header names.
- **Jetty:** native via `ForwardedRequestCustomizer` and matching Jetty config.
- **Reactor Netty:** supports forwarded metadata per server capabilities and Boot integration.
- **Not every container handles `X-Forwarded-Prefix` alike**, especially on older versions.

### Tomcat TLS Termination and Context-Root Redirects in Older Boot

With Tomcat receiving internal HTTP from a TLS proxy, Spring Boot 3.x docs recommend considering:

```properties
# Spring Boot 3.x / 4.0–4.1:
server.tomcat.redirect-context-root=false
```

This lets `X-Forwarded-Proto` take effect before context-root redirects fire, avoiding wrong HTTP redirects. In Boot **4.2**, this Servlet-specific property moved namespaces; see the next section.

### Scope Limit

`server.forward-headers-strategy` is a **Boot property**, not a Spring Security `HttpSecurity` or `ServerHttpSecurity` API. It does not allow CORS origins, authorize APIs, or toggle CSRF.

## 6. Spring Boot 4.2: New Properties and a Real Migration Milestone

According to the **Spring Boot 4.2 Release Notes (2026-11-20)**, forwarded-header properties were consolidated under:

```text
server.request.header.forwarded.*
```

Key changes:

| Before Boot 4.2 | Boot 4.2+ | Notes |
| --- | --- | --- |
| `server.forward-headers-strategy` | `server.request.header.forwarded.strategy` | Old property **deprecated since 4.2**; do not declare both simultaneously. |
| `native` | `web-server` | Renamed container-native value. |
| `framework` | `framework` | Retains using Spring Framework components. |
| `none` | `none` | Does not apply forwarded metadata via strategy. |
| No unified `naming` setting | `server.request.header.forwarded.naming` | Selects `x-forwarded` (default) or `rfc-7239`. |
| Legacy stack-dependent prefix behavior | `server.request.header.forwarded.use-prefix` | Defaults to `false`: **ignores `X-Forwarded-Prefix`** unless explicitly enabled. |
| `server.tomcat.redirect-context-root` | `server.tomcat.servlet.redirect-context-root` | Old property deprecated; Boot 4.2 moved Servlet-specific keys. |
| `server.tomcat.use-relative-redirects` | `server.tomcat.servlet.use-relative-redirects` | Moved in the same Tomcat property migration. |

**Important warning:** Spring Boot 4.2 docs note that **if both old and new properties are configured together, startup may fail**. Never leave legacy environment variables active in deployment manifests after updating YAML to the new keys.

### 6.1. Container-Native Configuration in Boot 4.2

```yaml
server:
  request:
    header:
      forwarded:
        strategy: web-server
        naming: x-forwarded
        use-prefix: false
```

Meaning: the web server handles `X-Forwarded-*` and ignores `X-Forwarded-Prefix`. Ensure the native server supports this choice and the trust boundary is enforced.

### 6.2. Framework-Level Configuration in Boot 4.2

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        naming: x-forwarded
        use-prefix: true
```

This **illustrative setup** applies when a trusted proxy sends `X-Forwarded-*` and strips a public prefix. If the proxy does not strip the prefix, `use-prefix: true` can double the prefix in URLs; if no prefix exists, keep it `false`.

### 6.3. Selecting RFC 7239 Standard Headers

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        naming: rfc-7239
        use-prefix: false
```

With `naming: rfc-7239`, the framework prioritizes the **chosen header family** instead of consulting both simultaneously. Do not assume native RFC 7239 support on every web server: Boot 4.2 docs state **Tomcat does not support `rfc-7239` in the `web-server` strategy**, requiring `framework`. If a proxy still sends `X-Forwarded-Prefix` alongside `Forwarded`, review host/prefix limits and enable `use-prefix` only on supporting strategies/frameworks.

### 6.4. Constraints When Selecting `web-server` Strategy

Boot 4.2 Release Notes document these constraints:
- Native Tomcat **does not support** `rfc-7239` or `use-prefix` under this configuration.
- Native Jetty **does not support** `use-prefix`.
- If the web server cannot satisfy a setting, **startup may fail**; choose `framework` when those features are needed.
- `web-server` is generally recommended when feature-complete because it outperforms a generic Framework-level filter.

**Do not switch `web-server` to `framework` merely because you heard “Framework is more secure”.** Both require trusted proxies and testing. Pick based on feature support and operational contracts.

## 7. Spring Framework 7.1: Enforcing an Explicit Header Family

A notable change in Spring Framework **7.1**: `ForwardedHeaderFilter` (Servlet) and `ForwardedHeaderTransformer` (Reactive) recommend a **boolean constructor** to select **one** header family:

```text
useStandardHeader = true  → use RFC 7239 Forwarded
useStandardHeader = false → use X-Forwarded-*
```

Javadoc notes:
- `new ForwardedHeaderFilter()` and `new ForwardedHeaderTransformer()` are **deprecated as of 7.1**; use the `(boolean)` constructor.
- The `(boolean)` constructors carry Javadoc **Since 6.1.29** in Spring Framework, though you **cannot** assume this API exists in 6.1.x patches before that point.
- The legacy `()` constructor retains old behavior: checking both `Forwarded` and `X-Forwarded-*` (preferring `Forwarded`), with prefix previously enabled by default.
- The new `(boolean)` constructor **disables `X-Forwarded-Prefix` by default**; call `setUseForwardedPrefix(true)` explicitly if needed.
- `setRemoveOnly(true)` **strips headers without applying them**.

### 7.1. Why Was the Old Behavior Riskier?

Suppose a gateway sanitizes only `X-Forwarded-*` yet lets a client send `Forwarded: host=attacker.example`. A legacy handler reading both and preferring `Forwarded` could adopt the spoofed host. Requiring a single family makes **proxy contracts clearer**, yet **does not replace edge sanitization**: strip both families before requests enter the system even if the app consumes only one.

### 7.2. Migration Compatibility

| Spring Framework | How to configure |
| --- | --- |
| 6.0 and releases prior to the boolean constructor | Use the patch-accurate API, e.g., `ForwardedHeaderFilter()`/`ForwardedHeaderTransformer()` if present; **proxies must sanitize both header families**. |
| 6.1.29+ and 7.0 depending on patch | `(boolean)` constructor / `setUseForwardedPrefix` may exist; verify Javadoc/classpath. |
| **7.1** | Prefer `(true)` or `(false)`; `()` is deprecated, and prefix must be enabled explicitly with the new constructor. |

Do not assume Framework 7.1 implies Boot 4.2 in every deployment if dependency management is overridden. **Lock both versions** before choosing code.

## 8. Choosing a Strategy via Decision Flow

```mermaid
flowchart TD
  A["Lock exact Boot/Framework/HTTP server versions"] --> B{"Trusted proxy resets both header families?"}
  B -- "No" --> C["Do not enable trust; fix ingress first"]
  B -- "Yes" --> D{"Does the app use Boot?"}
  D -- "No" --> E["Manual Framework filter/transformer or server-native config"]
  D -- "Yes" --> F{"Boot 4.2+?"}
  F -- "No" --> G["server.forward-headers-strategy"]
  F -- "Yes" --> H["server.request.header.forwarded.strategy"]
  G --> I{"Does native server have needed features?"}
  H --> I
  I -- "Yes" --> J["native / web-server"]
  I -- "No" --> K["framework"]
  J --> L["Pick naming and prefix per version"]
  K --> L
  E --> L
  L --> M["Test scheme/host/port/prefix + spoofing + Security"]
```

Four separate decisions:

1. **Where do trusted headers come from?** Edge/ingress enforcement.
2. **Who parses them?** Native web server or Spring Framework.
3. **Which header format?** RFC 7239 or `X-Forwarded-*`.
4. **Is a public prefix needed?** Whether public paths are stripped/rewritten at ingress or kept intact by the backend.

Never “turn everything on just in case”. Extra settings increase cross-environment drift, especially as Boot 4.2 shifts defaults.

## 9. Container-Native: Tomcat `RemoteIpValve`

Tomcat provides `RemoteIpValve` to consume proxy metadata under conditions for trusted/internal proxies and forwarded headers. In Boot 3.x, common properties are:

```properties
server.forward-headers-strategy=native
server.tomcat.remoteip.remote-ip-header=x-forwarded-for
server.tomcat.remoteip.protocol-header=x-forwarded-proto
# Caution: internal-proxies affects the trust boundary.
```

**Never set `server.tomcat.remoteip.internal-proxies` to empty in production just to trust every proxy.** Boot docs warn this can cause the app to trust headers from untrusted sources.

### 9.1. Boot 4.2 Tomcat

```properties
server.request.header.forwarded.strategy=web-server
server.request.header.forwarded.naming=x-forwarded
server.tomcat.servlet.redirect-context-root=false
```

Boot 4.2's native Tomcat integration **does not support** `naming=rfc-7239` or `use-prefix=true` per release notes; when either is required, use `framework`.

### 9.2. Why `redirect-context-root` Matters

If a browser requests `https://learn.example.com/academy` while the backend receives `http://10.0.0.12:8080/academy`, the container may issue a trailing-slash/context-root redirect before the `https` scheme from forwarded headers is applied, producing `http` and an internal host/port. Setting `redirect-context-root=false` allows forwarded scheme processing to run before redirecting per Boot docs.

**Do not assume this single setting fixes every redirect.** Inspect final `Location` headers through the proxy, login/callbacks, queries/paths, and browsers.

## 10. Container-Native: Jetty and Reactor Netty

### Jetty

Jetty provides `ForwardedRequestCustomizer`; support for host/proto/client info depends on version and Boot integration. On Boot 4.2, use:

```properties
server.request.header.forwarded.strategy=web-server
server.request.header.forwarded.naming=x-forwarded
```

If `X-Forwarded-Prefix` is needed and native Jetty does not support it, Boot 4.2 recommends selecting `framework` instead of setting `use-prefix=true` and hoping it gets ignored.

### Reactor Netty

WebFlux typically runs on Reactor Netty. Boot can enable native HTTP server forwarded-header support; however, path prefixes, RFC 7239, and trust boundaries must be verified for your exact Reactor Netty/Boot version.

```properties
# Boot 3.5:
server.forward-headers-strategy=native

# Boot 4.2 equivalent:
# server.request.header.forwarded.strategy=web-server
```

Never configure a `ForwardedHeaderTransformer` bean alongside native processing expecting both to run harmlessly. Test actual values with `ServerHttpRequest.getURI()`, `getPath()`, and response `Location`.

### Do Not Confuse Native Handling with TLS Termination

Running internal HTTP on the backend is fine when TLS termination and network trust are designed properly. The danger lies in **trusting spoofed headers**, making redirect/cookie/authorization decisions from a false scheme, or accepting traffic that bypassed the trusted edge.

## 11. Servlet Framework-Level: `ForwardedHeaderFilter`

In Spring MVC/Servlet, `ForwardedHeaderFilter` is a `jakarta.servlet.Filter` wrapper; it uses forwarded metadata so downstream requests/responses reflect the client-facing scheme/host/port/prefix and strips the processed headers.

**Preferred approach in Spring Boot:** set only `server.forward-headers-strategy=framework` on older lines or `server.request.header.forwarded.strategy=framework` in Boot 4.2—**do not register a second manual filter** when Boot already auto-configures one.

### 11.1. Manual Bean in Spring Framework 7.1 Without Overlapping Boot Auto-Registration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.filter.ForwardedHeaderFilter;

@Configuration
public class ForwardedFilterConfig {

    @Bean
    ForwardedHeaderFilter forwardedHeaderFilter() {
        // false: consume X-Forwarded-* emitted by trusted proxy.
        ForwardedHeaderFilter filter =
            new ForwardedHeaderFilter(false);
        filter.setUseForwardedPrefix(true); // Only when proxy strips prefix.
        return filter;
    }
}
```

This is a **manual setup** when the application manages filter registration itself and the framework version supports this constructor. Do not use it **alongside** Boot's `framework` strategy if auto-config already creates an equivalent filter. Duplicate registration or wrong ordering causes inconsistent behavior.

### 11.2. If the Proxy Uses RFC 7239

```java
ForwardedHeaderFilter filter =
    new ForwardedHeaderFilter(true);  // true: RFC 7239 Forwarded
filter.setUseForwardedPrefix(false);  // No prefix needed
```

This is a **snippet**; never use it together with `new ForwardedHeaderFilter(false)` on the same request path. If `Forwarded` is used while prefixes still arrive in `X-Forwarded-Prefix`, enable `setUseForwardedPrefix(true)` only after verifying the trust boundary and URL contract.

### 11.3. `removeOnly`

```java
ForwardedHeaderFilter filter =
    new ForwardedHeaderFilter(false);
filter.setRemoveOnly(true);
```

`removeOnly` **strips headers from downstream requests without applying** their scheme/host/port metadata. Useful when the app is **not behind a trusted proxy** and must prevent filters/controllers from reading spoofed headers. However, **if container-native processing already ran before the filter**, Framework-level `removeOnly` cannot undo an already-altered scheme/host. To remove trust completely, configure the container and edge properly too.

### 11.4. Ordering and Dispatch Types

`ForwardedHeaderFilter` must run early enough so requests and redirects share the same metadata. Spring Framework recommends placing it before filters like `RequestContextFilter`; with manual registration, verify `REQUEST`/`ASYNC`/`ERROR` dispatch types, especially with async or error pages. Verify ordering relative to Spring Security's filter chain so `isSecure()`, hosts, and redirects reflect the intended forwarded context.

**Never guess a numeric filter order and assume it is safe.** With Boot, prefer version-aware auto-configuration over manual ordering whenever possible.

## 12. WebFlux Framework-Level: `ForwardedHeaderTransformer`

WebFlux has no Servlet `ForwardedHeaderFilter`. It uses `ForwardedHeaderTransformer` (Spring Framework) to transform `ServerHttpRequest` before WebFlux handlers run.

### 12.1. Manual Bean in Framework 7.1

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Configuration
public class ForwardedTransformerConfig {

    @Bean("forwardedHeaderTransformer")
    ForwardedHeaderTransformer forwardedHeaderTransformer() {
        ForwardedHeaderTransformer transformer =
            new ForwardedHeaderTransformer(false);
        transformer.setUseForwardedPrefix(true); // Only when needed.
        return transformer;
    }
}
```

The bean name `forwardedHeaderTransformer` is recognized by `WebHttpHandlerBuilder` per Spring Framework's contract. This is a **manual approach**—do not add it to a Boot app that already creates one via `strategy=framework`.

### 12.2. Choosing RFC 7239 or Stripping Trust

```java
// RFC 7239:
ForwardedHeaderTransformer rfc =
    new ForwardedHeaderTransformer(true);

// Strip forwarded headers only, without applying values:
ForwardedHeaderTransformer strip =
    new ForwardedHeaderTransformer(false);
strip.setRemoveOnly(true);
```

These are **snippets** showing alternative options—never register two transformer beans to run back-to-back.

### 12.3. Significant Differences from Servlet

| Servlet | Reactive |
| --- | --- |
| `ForwardedHeaderFilter` implements Servlet `Filter`. | `ForwardedHeaderTransformer` transforms `ServerHttpRequest`. |
| Uses `HttpServletRequest.getScheme()`/`isSecure()`. | Uses `ServerHttpRequest.getURI()` and `getPath()`. |
| Wraps `HttpServletResponse.sendRedirect`. | Redirects/absolute URLs derive from transformed `ServerWebExchange`/request URI. |
| Servlet filter registration and dispatcher types matter. | `WebHttpHandlerBuilder` and reactive lifecycle/handler order matter. |
| Test with `MockMvc`, Servlet integration, and real HTTP. | Test with `WebTestClient`, WebFlux integration, and real HTTP. |

**Never put `ForwardedHeaderFilter` in a WebFlux-only application and assume it protects WebFlux requests.** Dependencies may include Servlet classes on the classpath, yet the request pipeline is completely different.

## 13. `X-Forwarded-Prefix`: Right Public URLs Without Blindly Changing Security Matchers

Ingress example:

```text
Public:  /academy/account/profile
Backend: /account/profile
Header:  X-Forwarded-Prefix: /academy
```

Goal: when Spring generates browser links, it knows the public prefix `/academy`. In Boot 4.2 and Framework 7.1's new config, prefixes are **ignored by default** unless `use-prefix`/`setUseForwardedPrefix(true)` is enabled.

### Three Prefix Cases to Distinguish

| Case | Public URL | Backend URL | Handling |
| --- | --- | --- | --- |
| Ingress strips prefix | `/academy/account` | `/account` | May need forwarded prefix to build absolute links/redirects. |
| Ingress preserves prefix | `/academy/account` | `/academy/account` | **Never** apply prefix a second time. |
| Backend mounts context path | `/academy/account` | App context `/academy` | Avoid applying `X-Forwarded-Prefix` when already matched to public path. |
| App uses WebFlux base path | `/academy/account` | `spring.webflux.base-path=/academy` | Verify handler mappings and transformer independently. |

**Forwarded prefix does not automatically rewrite security matcher definitions or route authorization.** Even when the request URI is transformed for client-facing links, the path evaluated by `securityMatcher`/`requestMatchers`/`pathMatchers` must be **tested on your real version and stack**. Never guess from the browser address bar.

### Prefix Duplication Scenario

```text
Wrong:
Location: https://learn.example.com/academy/academy/login

Right for a prefix-stripping setup:
Location: https://learn.example.com/academy/login
```

Fix it by picking **one owner for the public prefix** (ingress rewrite, app context/base path, or forwarded metadata)—never slap on ad-hoc rewrite filters.

### Slashes and Path Normalization

`/academy`, `/academy/`, `/academy//account`, percent-encoded slashes, and semicolons may be handled differently by proxies, frameworks, and parsers. Never disable `StrictHttpFirewall`/Reactive firewall to “fix” a prefix mismatch; canonicalize routes and include negative URL tests.

## 14. HTTPS Termination, Request Scheme, and HSTS in Spring Security

A common deployment:

```text
Client  -- HTTPS -->  Ingress  -- HTTP -->  Spring app
```

The backend receives internal HTTP even though the browser used HTTPS. Spring needs an **accurate request scheme** when building URLs, redirects, and when security components check whether a request is secure.

For example, if a trusted proxy sends:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: learn.example.com
X-Forwarded-Port: 443
```

and the strategy is configured properly, the request wrapper/transformer reports `https`, the public host, and the public port.

**Risks when the strategy is off:**
- Backend-generated URLs may read `http://10.0.0.12:8080/...`.
- HTTPS redirects may loop through ingress.
- HSTS writers may skip requests seen as insecure depending on config.
- OAuth2 redirect URIs get the wrong scheme/host.
- Absolute links in API emails or callbacks break.

### 14.1. HSTS Is Enforced by the Browser

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Browsers accept HSTS only over valid HTTPS connections. Spring Security supports HSTS in both Servlet and Reactive and typically emits it on requests recognized as secure. However:
- HSTS emitted by the backend over internal HTTP **does not guarantee** the browser received valid HTTPS at the public edge.
- You may let the edge CDN/ingress own HSTS instead of Spring, provided there is **one clear owner**.
- `includeSubDomains`/preload requires auditing all subdomains—never copy unconditionally.
- Never use spoofed `X-Forwarded-Proto: https` from a client to “make HSTS appear”.

### 14.2. Why Can a Forwarded Scheme Cause a Redirect Loop?

If the app requires HTTPS yet sees only upstream HTTP, it redirects to HTTPS; ingress receives HTTPS from the browser and forwards HTTP again; the app redirects again.

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as TLS proxy
    participant S as Spring Security
    B->>P: HTTPS GET /account
    P->>S: HTTP GET /account
    S-->>P: 302 https://learn.example.com/account
    P-->>B: 302
    B->>P: HTTPS GET /account
    P->>S: HTTP GET /account
    Note over S: Loop if app does not consume trusted forwarded scheme
```

When the proxy sanitizes headers and the strategy processes them correctly, the app observes the **client-originated scheme** and does not redirect requests that are already HTTPS.

**Only fix the scheme alongside a verified trust boundary**—never add redirect hacks bypassing security filters.

## 15. Spring Security HTTPS Redirects in Servlet and Reactive

Spring Security provides HTTPS enforcement APIs by version and stack. Depending on release, a modern Servlet pattern may look like:

```java
// Part of HttpSecurity builder; use when supported by target:
http.redirectToHttps(https -> https
    .requestMatchers(request -> true));
```

On other versions, HTTPS redirects use the corresponding `requiresChannel`/Lambda DSL. **Never copy a method verbatim if your target's Javadoc lacks it.** For WebFlux, use the version-appropriate `ServerHttpSecurity` API—never Servlet `HttpServletRequest` in Reactive.

### Why Must Proxy Config Be Verified Before Redirect Policies?

- Redirect policies need the scheme/host/port the **browser actually accessed**.
- If the app trusts spoofed headers, attackers can make HTTP requests appear to be HTTPS.
- If the backend ignores valid ingress headers, redirect loops or internal `Location` headers occur.
- If the reverse proxy already enforces HTTPS at the edge, avoid conflicting double-redirect layers.
- If HSTS is emitted, ensure host and TLS policies align and are never emitted on unintended origins.

### Required Tests

| Scenario | Expectation |
| --- | --- |
| Public HTTPS → backend HTTP with trusted metadata | No redirect loop; final URL uses public HTTPS host. |
| Public HTTP (if still open) → HTTPS | Controlled redirect preserving query/path. |
| Direct client spoofing `X-Forwarded-Proto: https` | Cannot bypass HTTPS enforcement via spoofed header. |
| Backend outside trusted proxy network | Clients must never control the scheme. |
| OAuth callback over HTTPS | `redirect_uri` matches exact provider registration. |
| HSTS over public HTTPS | Header matches approved policy with no duplicates/conflicts. |

**HTTP redirects differ from CSP `upgrade-insecure-requests`**: browser directives do not replace backend scheme validation.

## 16. OAuth2 Login, OIDC Redirect URIs, and Popups

In an SPA/BFF using OAuth2 Login, Spring Security builds the redirect URI from the request's **base URL**. If the forwarded host/proto/prefix is wrong, the identity provider may reject `redirect_uri` or redirect to the wrong host.

Sample configuration with a common callback template:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          sso:
            client-id: "DEMO_CLIENT_ID"
            client-secret: "LOAD_FROM_SECRET_STORE"
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
```

This is an **illustrative placeholder**—never hard-code production secrets. When the app is published at `https://learn.example.com/academy`, the expected callback is typically:

```text
https://learn.example.com/academy/login/oauth2/code/sso
```

However, actual callbacks depend on `baseUrl`/path/servlet mapping/ingress rewrites and provider registration. Capture the **exact `redirect_uri` sent** on staging instead of guessing.

### Common Pitfalls

| Symptom | Suspected cause | How to verify |
| --- | --- | --- |
| Identity provider reports `redirect_uri` mismatch | App sent `http` or internal host/port. | Redacted network traces/IdP logs, forwarded strategy. |
| Callback missing `/academy` | Prefix ignored after Boot 4.2/Framework 7.1. | `use-prefix` and ingress rewrite contract. |
| Callback has `/academy/academy` | Prefix applied twice. | App context/base path and headers. |
| Callback contains attacker host | Host spoofing via untrusted headers. | Edge sanitization, host allowlist, direct backend test. |
| Login succeeds yet session drops | Cookie `Secure`/`SameSite`/`Path`, session persistence. | Browser cookie jar, Session/Context repository. |
| OAuth popup loses `window.opener` | Incompatible COOP policy on opener/popup. | Opener/popup COOP responses, browser E2E. |
| `state` mismatch | Session/cookie/state stored improperly or flow changed. | Debug OAuth state validation directly; never disable it. |

**Forwarded headers do not replace OAuth `state`, PKCE, OIDC `nonce`, token validation, or authorization.** They only inform the app of the client-originated URL for links/callbacks when coming from a trusted proxy.

### Never Register Wildcard Redirect URIs to Mask Proxy Bugs

If the provider rejects a callback, fix `server.request.header.forwarded.*`, ingress, or the exact registration. Never register broad wildcard redirect URIs or disable `state` checks just to “make login work”.

## 17. Session Cookies, `Secure`, `SameSite`, `Domain`, and `Path`

When the real browser connection is HTTPS while the backend sees HTTP, the `Secure` cookie flag can be wrong **if the app derives the flag from request security status**. Spring Boot/containers also offer independent cookie settings; identify which layer actually controls the flags.

| Cookie attribute | Impact and checks |
| --- | --- |
| `Secure` | Sent only over HTTPS; verify browser-facing TLS, proxies, and container config. |
| `HttpOnly` | Session cookies should block JavaScript reads; not directly a forwarded-header concern. |
| `SameSite` | Governs cross-site delivery; impacts OAuth callbacks and cross-origin SPAs. |
| `Domain` | Host-only vs. shared subdomain; avoid overly broad sharing. |
| `Path` | Can be affected by public prefixes/context paths; verify in browser. |
| `Expires`/`Max-Age` | Logout/expiry behavior; does not depend solely on forwarded scheme. |

### Sample Boot 3.x/4.x Session Cookie Properties (Verify by Version)

```properties
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
```

This is a **Servlet** example, appropriate only when HTTPS is used and `Lax` fits login/cross-site flows. WebFlux has separate `WebSession` cookie properties—never copy `server.servlet.session.*` wholesale into a WebFlux app.

### Why Can Prefixes Make Cookies “Disappear”?

Suppose the backend serves `/account` while the browser sees `/academy/account`. If the cookie `Path` is set to `/account`, the browser **omits the cookie** on `/academy/account`, losing the session after login even when URLs and callbacks look right. Conversely, setting `Path=/` should not be the default when multiple sensitive apps share one host.

When changing Boot 4.2 `use-prefix`, verify:
- Real `Set-Cookie` headers on public responses through the proxy.
- Cookie `Path`/`Domain` in DevTools.
- `GET /account` after login using the same cookie jar.
- Logout clears the exact cookie name/path/domain.
- Session fixation protection and the HTTP firewall remain active.

## 18. CSRF Cookies/SPAs and CORS Do Not Depend Solely on Forwarded Host

Spring Security CSRF protects mutations using ambient credentials such as session cookies. An SPA may bootstrap tokens via `GET /csrf` or read the raw `XSRF-TOKEN` cookie and send `X-XSRF-TOKEN` per application protocol.

If the backend receives a wrong forwarded host/proto:
- Cookie `Domain`/`Path` or token-initialization redirects may mismatch the public URL.
- The SPA receives login redirects to internal HTTP, breaking token or cookie lifecycles.
- Cross-origin CORS API calls may drop credentials due to URL mismatches.
- Authorization errors can be misread as CSRF `403`s.

**Never call `csrf.disable()` just to “fix” a callback/prefix error.** Trace which chain handles the request, whether cookies are sent, and whether raw/masked tokens follow the contract.

### CORS Inspects `Origin`, Never Using `X-Forwarded-Host` as an ACL

Preflight request:

```http
OPTIONS /account/email HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-xsrf-token
```

CORS `Origin` is browser-supplied metadata governing whether JS may read responses. Forwarded host/proto describes the backend's public URL. Their **responsibilities differ**:
- Never substitute `X-Forwarded-Host` for `Origin` in allowlist decisions.
- Never return wildcard `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`.
- Never use CORS as server authentication or authorization.
- CORS does not stop all CSRF side effects when cookies are auto-sent.

### When the SPA Lives on Another Origin

`https://app.example.com` calling `https://api.example.com` is cross-origin, even if same-site. Cookie `SameSite` and `fetch` credentials must both align. `Forwarded` headers only tell the backend its public host/scheme—they **never let browsers read host-only cookies from another origin**.

## 19. HTTP Firewall, Path Matching, and Proxy Rewrites

Proxies often transform paths before Spring:

```text
Public URL:   /academy/admin/users
Upstream URL: /admin/users
```

If a developer writes `requestMatchers("/academy/admin/**")` while the matcher receives `/admin/users`, the ADMIN rule can miss. An app with an `authenticated()` fallback might let regular users access it unless object authorization blocks them.

### Two Matchers to Distinguish

1. `securityMatcher` selects the **security chain** (Servlet `SecurityFilterChain` or Reactive `SecurityWebFilterChain`).
2. `requestMatchers` / `pathMatchers` selects rules **inside the chain**.

Forwarded-prefix processing affects request attributes and URL generation, yet **never assume** it alters matcher semantics uniformly across all framework versions and servlet mappings. Test the path that security and MVC/WebFlux handlers **actually** see.

```text
/academy/admin
/academy/admin/
/academy/admin/users
/admin/users
/academy//admin/users
/academy/admin/%2Fusers
/academy/../admin/users
```

Not every URL must return the same status code; the goal is **unauthorized users receive no admin data and trigger no mutations**.

**Never disable the HTTP firewall because of wrong redirects.** `StrictHttpFirewall` (Servlet) and `StrictServerWebExchangeFirewall` (Reactive, version-dependent) exist to reject non-normalized URLs. A wrong prefix is no reason to allow encoded slashes, semicolons, backslashes, or `INSECURE_NOOP`. Fix the gateway and route contract first.

## 20. Host Validation and Client IP: Preventing Spoofing via `Forwarded`/`X-Forwarded-For`

An `X-Forwarded-For` header can list multiple hops:

```http
X-Forwarded-For: 203.0.113.10, 198.51.100.24
```

**You cannot treat “the first element is always the real client IP” if the edge fails to sanitize.** An attacker can send `X-Forwarded-For: 127.0.0.1` and have the proxy append an IP; trusting unverified elements breaks rate limiters and IP allowlists.

### Host Spoofing Is Worse Than Cosmetic Redirect Bugs

If an app uses forwarded metadata to generate password-reset email links, absolute `Location` redirects, OAuth `redirect_uri`, HATEOAS links, cookie domains, or CORS logic, a spoofed host enables **open redirects, callback mismatches, or security-link poisoning**.

Defense in depth:

1. Edge proxy strips/resets both forwarded families; restrict backend ingress to trusted networks only.
2. Enforce host/domain allowlists at the gateway/app where appropriate.
3. Never treat raw user-supplied `X-Forwarded-For` as identity or IP trust proof.
4. Configure native trusted proxies accurately; Tomcat `RemoteIpValve` has `internalProxies`/`trustedProxies`.
5. Rate limiting must use client identity derived from a verified trust chain.
6. Test spoofed `Forwarded`/`X-Forwarded-Host` through ingress; responses must never echo attacker origins.

## 21. Responsibility Map Across Layers

| Layer | What it knows / owns | What it must never do |
| --- | --- | --- |
| Browser | Public URL, cookies, CSP/CORS/SOP, HSTS. | Trust server-only headers as proof of user permission. |
| Edge ingress | TLS termination, header sanitization, host allowlists, public path rewrites. | Let clients inject unchecked forwarded metadata. |
| Native HTTP server | Recover scheme/host/port per proxy contract. | Trust all proxies or run two strategies simultaneously. |
| Spring Framework filter/transformer | Expose client-originated metadata to MVC/WebFlux. | Be treated as a proxy-source authenticator. |
| Spring Security | Authn/authz, CSRF, CORS integration, headers, firewall, sessions. | Treat `Forwarded` as an authorization token. |
| Service layer | Owner/tenant/object permissions and validation. | Rely solely on URL matchers as data ACLs. |
| CDN/response proxy | Caching/security headers for responses it serves. | Cache `Set-Cookie` or private data publicly. |

```mermaid
flowchart TD
    A["HTTPS Browser"] --> B["Trusted Edge: TLS, Host checks, strip/replace headers"]
    B --> C["HTTP upstream request"]
    C --> D{"Boot strategy"}
    D -- "web-server/native" --> E["Native HTTP container"]
    D -- "framework" --> F["Filter / Transformer"]
    D -- "none" --> G["Do not consume forwarded metadata"]
    E --> H["Spring Security chain / CSRF / authorization"]
    F --> H
    G --> H
    H --> I["Controller/service permissions"]
    I --> J["Final response via ingress/CDN"]
    J --> K["Browser enforces HSTS/CORS/CSP/COOP"]
```

## 22. Edge Proxy Example: Illustrating Trust Boundaries, Not Production Copy-Paste

Nginx or another ingress can **completely overwrite** forwarded headers received from the internet before forwarding upstream. Logical pattern:

```nginx
# PSEUDOCONFIG — adapt to your actual ingress and hops.
location /academy/ {
    proxy_pass http://spring_upstream/;

    # Never pass through raw client RFC Forwarded headers.
    proxy_set_header Forwarded "";

    # X-Forwarded-* family emitted by trusted proxy.
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Port $server_port;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Prefix /academy;
}
```

**This is pseudoconfig, not a complete production setup.** It omits `server_name`/host allowlists, TLS, upstream restrictions, multi-hop chains, timeouts, rate limiting, IPv6, and cookies. `$scheme`/`$server_port` are only accurate if Nginx sits at the **public TLS edge**; behind another TLS terminator, they may reflect HTTP/internal ports and require a multi-hop trust design. `proxy_pass` must also genuinely strip the prefix as assumed, or `X-Forwarded-Prefix` will duplicate paths.

With multiple proxies, define **which hop writes the source of truth**—do not overwrite with `$remote_addr` in a way that loses valid client info, yet never preserve attacker-injected `X-Forwarded-For`.

## 23. When Both `Forwarded` and `X-Forwarded-*` Exist: Conflict Testing

An intentionally conflicting request:

```http
GET /account HTTP/1.1
Host: learn.example.com
Forwarded: proto=http;host=attacker.example
X-Forwarded-Proto: https
X-Forwarded-Host: learn.example.com
```

In legacy Framework filters, both families could be inspected with precedence for one. With Framework 7.1's new constructor or Boot 4.2 `naming`, the app selects **one family**. Yet if the edge sanitizes only `X-Forwarded-*` and passes `Forwarded` untouched, risk remains if another component or future code reads the ignored source.

| Test | Desired contract |
| --- | --- |
| Client sends `Forwarded: host=attacker.example` | Backend never generates attacker-host `Location`. |
| Client sends `X-Forwarded-Host: attacker.example` | Spoofed host never enters links/resets/OAuth. |
| Client sends both conflicting | Proxy resets both; backend sees only the trusted contract. |
| Direct backend request with spoofed headers | Blocked, or runs `none`/`removeOnly` per trust policy. |
| Two proxy hops | Client IP and public scheme follow the verified proxy chain. |
| `X-Forwarded-Prefix: /evil` | Spoofed prefix never alters links/callbacks. |
| Malformed or multi-value headers | Rejected/normalized consistently by parser; never guessed. |

**Do not claim spoof resistance just because `new ForwardedHeaderFilter(false)` ignores `Forwarded`.** The edge must reset both families to protect current and future components.

## 24. Case Study: Upgrading Spring Boot 3.5 to 4.2 Behind a Reverse Proxy

Suppose a Spring Boot 3.5 Servlet app is published at:

```text
https://learn.example.com/academy
```

Ingress strips `/academy` and forwards HTTP to Tomcat; the proxy sends:
- `X-Forwarded-Proto: https`.
- `X-Forwarded-Host: learn.example.com`.
- `X-Forwarded-Port: 443`.
- `X-Forwarded-Prefix: /academy`.

Old config:

```yaml
# Boot 3.5 example:
server:
  forward-headers-strategy: framework
```

When upgrading to Boot 4.2, **do not merely rename the property**; explicitly decide prefix and header naming:

```yaml
# Boot 4.2, when proxy sends X-Forwarded-* and strips prefix:
server:
  request:
    header:
      forwarded:
        strategy: framework
        naming: x-forwarded
        use-prefix: true
```

### 24.1. Expected Change Matrix

| Item | Before upgrade | Must prove after upgrade |
| --- | --- | --- |
| Public scheme | `https` | `https` in final URLs/redirects. |
| Public host | `learn.example.com` | No internal host leaked; no attacker host used. |
| Port | 443 | No `:8080` in `Location`. |
| Prefix | `/academy` | Neither dropped nor duplicated. |
| Login callback | `https://learn.example.com/academy/login/oauth2/code/sso` | Matches provider registration. |
| Session cookie | Right domain/path and HTTPS | Browser continues sending it after login. |
| CSRF POST | Unsafe methods blocked without token | No unauthorized side effects. |
| CORS | Valid origins evaluated separately | Forwarded host never replaces CORS `Origin`. |
| HSTS | Header over public HTTPS | Policy preserved; never emitted on unintended hosts. |
| HTTP→HTTPS redirect | Single hop or per policy | No infinite loop. |

### 24.2. Startup Pitfall

If the config file uses the new keys while Docker/Kubernetes still injects:

```text
SERVER_FORWARD_HEADERS_STRATEGY=FRAMEWORK
```

then both old and new keys exist in the effective environment. Boot 4.2 release notes warn of **startup failure when both keys are set simultaneously**. Audit all config sources and deployment manifests rather than editing just one YAML file.

### 24.3. If Using Native Tomcat Previously

If Boot 3.5 used `native` while needing `X-Forwarded-Prefix`, switching to `web-server` with `use-prefix: true` in Boot 4.2 **is unsupported by native Tomcat** per release notes. Choose one path:
- Switch to `framework`, which supports prefixes once the trust boundary is verified.
- Keep the prefix in routes/context if architecture permits, avoiding the header.
- Change the ingress rewrite strategy after evaluating security matcher impact.

**Never cobble together a custom filter without verifying path parsers and authorization.**

## 25. Case Study: Upgrading Framework 7.0 to 7.1 with an Explicit Header Family

If the application registers a Framework-level filter/transformer manually:

```java
// Legacy constructor on older releases; deprecated in Framework 7.1:
new ForwardedHeaderFilter();
new ForwardedHeaderTransformer();
```

In 7.1, explicitly select one header family:

```java
// Servlet: consume X-Forwarded-* only.
ForwardedHeaderFilter servletFilter =
    new ForwardedHeaderFilter(false);
servletFilter.setUseForwardedPrefix(true);

// Reactive: consume RFC 7239 Forwarded only.
ForwardedHeaderTransformer reactiveTransformer =
    new ForwardedHeaderTransformer(true);
reactiveTransformer.setUseForwardedPrefix(false);
```

These are **independent snippets** illustrating the API; never register both in the same app just because Spring Security is used.

### Semantic Comparison

| Construction | Primary header | Prefix |
| --- | --- | --- |
| Legacy `new ForwardedHeaderFilter()` | Historically may inspect both `Forwarded` and `X-Forwarded-*`. | Legacy behavior; check version. |
| `new ForwardedHeaderFilter(false)` | `X-Forwarded-*`. | Ignored by default; opt in explicitly if needed. |
| `new ForwardedHeaderFilter(true)` | RFC 7239 `Forwarded`. | Separate prefix header can be enabled per contract. |
| Legacy `new ForwardedHeaderTransformer()` | Historically inspects both families. | Legacy behavior; measure before migration. |
| `new ForwardedHeaderTransformer(false)` | `X-Forwarded-*`. | Ignored by default; opt in explicitly if needed. |
| `new ForwardedHeaderTransformer(true)` | RFC 7239. | Ignored by default. |

Explicit header selection **cannot rescue an edge proxy lacking sanitization**. Confirm the ignored family is never accidentally consumed by another component or module.

## 26. Test-Only Servlet Diagnostics: Observing the Request Spring Actually Sees

To avoid guessing scheme/host/prefix, you can build a **test-profile-only endpoint never deployed to production** that returns framework-processed attributes.

```java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;

import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("proxy-test")
@RestController
public class ServletRequestProbe {

    @GetMapping("/_test/request-context")
    Map<String, Object> requestContext(HttpServletRequest request) {
        return Map.of(
            "scheme", request.getScheme(),
            "secure", request.isSecure(),
            "host", request.getServerName(),
            "port", request.getServerPort(),
            "contextPath", request.getContextPath(),
            "requestUri", request.getRequestURI());
    }
}
```

**Risk:** never enable `proxy-test` in production; a diagnostic endpoint exposes network topology, paths, and host info. If a real operational endpoint is needed, strictly lock down permissions, data, network, and retention—never deploy this test probe as-is.

### What This Endpoint Can and Cannot Prove

- Shows `getScheme()`, `isSecure()`, `getServerName()`, `getServerPort()`, and `getContextPath()` after wrappers seen by the controller.
- Does not prove the proxy sanitized headers: sending spoofed `X-Forwarded-Host` directly to the backend can “succeed” if the app trusts it.
- Does not prove final OAuth callbacks, cookies, or HSTS are right; inspect real responses and browsers.
- Does not reveal raw URIs at every hop, as proxies/containers may have normalized them.

### Companion Redirect Test

In test environments, build a `GET /_test/redirect` controller using a fixed path or `HttpServletResponse.sendRedirect`, then assert `Location`. Never create an open-redirect endpoint accepting an arbitrary `url` query parameter from clients; use a fixed path.

## 27. MockMvc: Testing Framework-Level Forwarding in Servlet

With Spring MVC and Spring Security test, a test requires:
- `ForwardedHeaderFilter` actually wired into the MockMvc filter chain.
- The test-profile `/_test/request-context` controller enabled.
- Requests carrying X headers **intentionally treated by the test as trusted-proxy metadata**.

```java
mockMvc.perform(get("/_test/request-context")
        .with(user("learner"))
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "learn.example.test")
        .header("X-Forwarded-Port", "443"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.scheme").value("https"))
    .andExpect(jsonPath("$.secure").value(true))
    .andExpect(jsonPath("$.host").value("learn.example.test"))
    .andExpect(jsonPath("$.port").value(443));
```

**This is an illustrative test body, not a standalone Java test class.** It needs `MockMvc`, `spring-security-test`, `jsonPath`/`get`/`user` imports, and complete test config. When using `native`/`web-server`, MockMvc does not execute Tomcat's `RemoteIpValve` like a real HTTP server; test against an **embedded server on a real port** or staging ingress.

### Testing `removeOnly`

When using `ForwardedHeaderFilter.setRemoveOnly(true)` instead of applying forwarded metadata, a mock request with `X-Forwarded-Host: attacker.example` **must not make the controller read the attacker host**. However, if the test skips the filter or native container handling ran earlier, the result does not prove the trust boundary; ensure test config is accurate.

### Negative Authorization Test

```java
mockMvc.perform(get("/admin/users")
        .with(user("learner"))
        .header("X-Forwarded-Prefix", "/public"))
    .andExpect(status().isForbidden());
```

This test is meaningful only when `/admin/users` and the authorization rule are configured; a `404` for a missing handler does not prove ADMIN policy. Include both positive ADMIN cases and negative regular-user cases.

## 28. WebFlux Diagnostics and `WebTestClient`

WebFlux receives `ServerHttpRequest`; `ForwardedHeaderTransformer` adjusts the request per contract before controllers run.

### Reactive Test-Only Controller

```java
import java.util.Map;

import org.springframework.context.annotation.Profile;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@Profile("proxy-test")
@RestController
public class ReactiveRequestProbe {

    @GetMapping("/_test/request-context")
    Mono<Map<String, Object>> requestContext(ServerHttpRequest request) {
        return Mono.just(Map.of(
            "scheme", request.getURI().getScheme(),
            "host", request.getURI().getHost(),
            "port", request.getURI().getPort(),
            "path", request.getPath().value()));
    }
}
```

**Note:** `getPort()` may return `-1` when the URI has no explicit port. When testing default public HTTPS, do not force `443` if the URI uses an implicit port; assert the real contract. `Map.of` rejects `null`, so test fixtures must supply URIs with scheme and host. Never expose this endpoint publicly in production.

### `WebTestClient` Verifying Transformed Requests

```java
webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/_test/request-context")
    .header("X-Forwarded-Proto", "https")
    .header("X-Forwarded-Host", "learn.example.test")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.scheme").isEqualTo("https")
    .jsonPath("$.host").isEqualTo("learn.example.test");
```

This is a test body; it requires Reactor/WebFlux test dependencies, handlers, and the transformer wired into `WebHttpHandlerBuilder`. `WebTestClient.bindToApplicationContext` does not simulate native Reactor Netty forwarding like a real server; to test `web-server`, run HTTP integration tests against a real port.

### Negative Case

Send `X-Forwarded-Host: attacker.example` through the **public gateway**; the diagnostic response (if enabled strictly in controlled staging) must report the trusted ingress host, never echoing the attacker. Test real tokens/hosts in a dedicated test environment without writing secrets or internal hosts to shared logs.

## 29. HTTP End-to-End: Measuring Final Responses Through the Proxy

Several aspects cannot be fully simulated in MockMvc/`WebTestClient`:
- Nginx/Ingress path rewrites.
- TLS termination and browser-facing HTTPS.
- Tomcat/Jetty/Netty native forwarding.
- Browser cookie `Secure`/`Path`/`Domain` handling.
- OAuth2 Login redirect URIs and sessions.
- HSTS/CSP/COEP/CORP at the CDN/proxy.

### Example `curl` Checks on Authorized Staging

```bash
# Check Location, HSTS, and public HTTPS.
curl -I 'https://staging.example.test/academy/login'

# Check redirect chains with a cap to avoid loops.
curl -IL --max-redirs 8 \
  'https://staging.example.test/academy/account'

# Attempt X-Forwarded-Host spoofing at the public edge.
curl -i \
  -H 'X-Forwarded-Host: attacker.example' \
  'https://staging.example.test/academy/login'

# Attempt RFC 7239 spoofing (must not override trusted edge).
curl -i \
  -H 'Forwarded: proto=http;host=attacker.example' \
  'https://staging.example.test/academy/login'

# Attempt spoofed prefix.
curl -i \
  -H 'X-Forwarded-Prefix: /evil' \
  'https://staging.example.test/academy/login'
```

Test only systems you own or have permission to test. An HTTP `200` on the login page does not prove safety; inspect `Location`, absolute links, tokens/cookies, redirect history, and ensure no data leaks.

### Host Spoofing Checks Require a Host Allowlist

Sending `Host: attacker.example` directly may be routed differently by edge virtual hosting/SNI before reaching Spring. Never conclude Spring host filtering works just because Nginx returned `404`. Record **which layer produced the result**.

### Testing HSTS/Cookies and Ensuring No Token Leaks

- Check `Strict-Transport-Security` on final HTTPS responses per approved policy.
- Check `Set-Cookie` for proper `Secure`/`HttpOnly`/`SameSite`/`Path` on every cookie.
- Never print raw session/CSRF cookies into CI logs.
- Check OAuth callbacks via `Location` before provider redirects, **stripping `state`, `code`, and `nonce`** from traces.
- Verify static resources served by a CDN still carry `nosniff` and appropriate CSP/CORP from the right response owner.

## 30. Regression Matrix When Changing Strategy or Version

Do not treat a single `302` with the right host as sufficient proof: verify **redirects, data, cookies, authorization, and final browser responses**. Each case should record raw public request, upstream path/headers after ingress, effective scheme/host/port/prefix, security chain, outcome, and side effects.

| ID | Scenario | Outcome to prove |
| --- | --- | --- |
| P-01 | HTTPS `/academy/login`, proxy strips prefix | `Location` uses public HTTPS and prefix exactly once. |
| P-02 | Public HTTP → HTTPS | No redirect loop; path and query preserved. |
| P-03 | Public HTTPS → trusted HTTP backend | App observes client-originated scheme when strategy applies. |
| P-04 | Public host differs from internal port | URL generators never expose internal `:8080`. |
| P-05 | Trusted RFC 7239 `Forwarded` | Consumed only with `naming: rfc-7239` / constructor `true`. |
| P-06 | Trusted `X-Forwarded-*` | Consumed only with `naming: x-forwarded` / constructor `false`. |
| P-07 | `X-Forwarded-Prefix` + ingress strips path | Public prefix appears exactly once. |
| P-08 | Ingress preserves path | `/academy` is never duplicated. |
| P-09 | OAuth2 Login start/callback | `redirect_uri` matches provider; state/PKCE still work. |
| P-10 | Session login → private GET → logout | Cookie `Path`/`Domain`/`Secure` and `SecurityContext` accurate. |
| P-11 | `POST /account/email` without CSRF | No side effects; rejected. |
| P-12 | `POST /account/email` with CSRF, wrong owner | Still rejected by object ACL. |
| P-13 | Valid CORS origin + credentials | Preflight and response policy accurate; no wildcard. |
| P-14 | Invalid CORS origin | Browser denied reading response; backend still enforces authz. |
| P-15 | Admin URL via public prefix | Regular user `403`; ADMIN allowed if handler exists. |
| P-16 | Encoded slash/dot/semicolon | No bypass across proxy/router/security matchers. |
| P-17 | Client spoofs `X-Forwarded-Host: attacker.example` | No attacker-host redirects or links. |
| P-18 | Client spoofs `Forwarded: host=attacker.example` | Never overrides trusted metadata. |
| P-19 | Two conflicting header families | Edge resets both; only approved contract applies. |
| P-20 | Spoofed `X-Forwarded-Proto: https` on public HTTP | Does not bypass HTTPS enforcement. |
| P-21 | Spoofed `X-Forwarded-Prefix: /evil` | Spoofed prefix never enters callbacks/links. |
| P-22 | Non-allowlisted Host or wrong SNI | Edge/app fails closed with no poisoning. |
| P-23 | GET static JS/CSS/CDN | MIME, `nosniff`, CSP/cache accurate on response. |
| P-24 | SPA `fetch` after migration | Separate CORS, CSP `connect-src`, and CSRF causes. |
| P-25 | HSTS over public HTTPS | Header satisfies policy; never dropped by wrong scheme. |
| P-26 | Boot 4.2 with both old and new keys | Fails startup per release notes; clean up config. |
| P-27 | Boot 4.2 native Tomcat + unsupported RFC/prefix | Switch to `framework` or redesign. |
| P-28 | Manual filter overlapping native/framework auto | Single owner; metadata never double-parsed. |
| P-29 | Servlet error/async dispatches | Scheme/host on errors/redirects remain accurate. |
| P-30 | Rate limiting using client IP | Never trusts client-spoofed `X-Forwarded-For`. |
| P-31 | Tenant A user reads `/tenants/B/reports/42` | Denied despite valid URL/scheme. |
| P-32 | OAuth popup / isolated page | COOP/COEP/CORP remain unchanged unintentionally. |

**Do not force every failure case to return the same HTTP status.** `400` may come from the HTTP firewall, `401` from authentication, `403` from CSRF/permissions, `302` from HTTPS/login, and `404` from routes or gateways. The security contract is **no data leaks, no unauthorized side effects, no trusting spoofed forwarded inputs, and no misdirected browser origins**.

## 31. Migration Error Diagnostic Table

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Boot 4.2 fails startup | Both `server.forward-headers-strategy` and new key set. | Inspect effective env/manifests; keep one key. |
| Boot 4.2 native Tomcat fails `use-prefix` | Native `web-server` lacks support. | Use `framework` or adjust route contract. |
| Boot 4.2 native Tomcat fails `rfc-7239` | Header naming unsupported. | Select `framework`. |
| Prefix missing | `use-prefix` defaults to `false`. | Enable only when proxy genuinely strips paths. |
| Prefix duplicated | App context/base path already includes prefix. | Pick one owner. |
| `Location: http://internal:8080/...` | Forwarded scheme/host unapplied or redirect fired too early. | Check strategy, Tomcat redirect timing, trusted headers. |
| `Location` contains attacker hostname | Host spoofing or missing edge sanitization. | Reset both families; restrict direct backend traffic. |
| HTTPS redirect loop | App sees upstream HTTP; channel redirects loop. | Check effective scheme and trusted `X-Forwarded-Proto`. |
| HSTS missing | App sees insecure request or edge omits header. | Inspect final HTTPS response and HSTS owner. |
| OAuth2 `redirect_uri` mismatch | Wrong scheme/host/port/prefix. | Compare exact URI with IdP registration. |
| Cookies dropped on redirect/login | Wrong `Secure`/`SameSite`/`Domain`/`Path`. | Inspect browser cookie jar, prefix, and host. |
| SPA POST returns 403 | Stale/raw-masked CSRF mismatch or business permission. | Check token repository, request handler, and authz. |
| CORS OPTIONS returns 302/401 | Wrong CORS processor/chain ordering. | Run CORS origin/method/headers before authentication. |
| JSON links show internal host | URL builder misses forwarded metadata. | Check native/framework strategy. |
| WebFlux transformer inactive | Wrong bean name, context, or auto-config conflict. | Verify `forwardedHeaderTransformer` and `WebHttpHandlerBuilder`. |
| Servlet filter runs twice | Manual + auto registration. | Keep one owner; check filter order. |
| MockMvc passes, deployed Tomcat fails | Mock skips `RemoteIpValve`. | Test embedded HTTP server/ingress. |
| `WebTestClient` passes, Netty fails | Mock skips native support. | Test real HTTP port + gateway. |
| Client IP rate limit wrong | Trusting `X-Forwarded-For` from wrong client/hop. | Lock down trusted proxy chain. |
| Regular user reads admin via public prefix | Security path matcher misaligned after rewrite. | Check selected chain and positive/negative tests. |
| Iframe/OAuth popup/CSP script errors | Browser policies differ from proxy forwarding. | Check DevTools Console/Network, COOP/CSP. |

### Root-Cause Triage Flow

```mermaid
flowchart TD
    A["Failure after proxy migration"] --> B{"Request reaches backend?"}
    B -- "No" --> C["Ingress/CDN/Host/TLS/rewrite"]
    B -- "Yes" --> D{"Startup failure?"}
    D -- "Yes" --> E["Property conflict or unsupported feature"]
    D -- "No" --> F{"Wrong Location/scheme/host/prefix?"}
    F -- "Yes" --> G["Boot strategy / Framework constructor / trusted headers"]
    F -- "No" --> H{"401/403/CORS/browser failure?"}
    H -- "Yes" --> I["Authn/authz, CSRF, cookies, CSP/COEP"]
    H -- "No" --> J["Controller, service, cache"]
    E --> K["Minimal fix; positive/negative tests; canary"]
    G --> K
    I --> K
    J --> K
```

## 32. Step-by-Step Migration Playbook

1. **Record the public contract:** scheme, hostname, port, prefix, OAuth callbacks, SPA API origins.
2. **Inventory proxy hops:** TLS terminator, WAF/CDN, ingress, mesh, upstream servers; who strips/rewrites paths?
3. **Establish trust boundaries:** edge resets both `Forwarded` and `X-Forwarded-*`; backend blocks unintended internet access.
4. **Lock exact versions:** Spring Boot/Framework/Security, Tomcat/Jetty/Reactor Netty, and Java.
5. **Inventory old configs:** Boot properties, native container options, manual filters/transformers, cloud defaults.
6. **Pick one processing owner:** `native/web-server`, `framework`, or `none`.
7. **Migrating Boot 4.2:** set `server.request.header.forwarded.strategy`, `naming`, `use-prefix`; remove old keys across all config sources.
8. **Migrating Framework 7.1:** choose `(true)`/`(false)` on manual filter/transformer, explicit prefix if needed.
9. **Check constraints:** Boot 4.2 native Tomcat lacks `rfc-7239`/`use-prefix`; native Jetty lacks `use-prefix`.
10. **Review path contracts:** ingress rewrites, servlet context paths, WebFlux base paths, chain matchers, and ACLs.
11. **Capture baseline:** `Location`, HSTS, `Set-Cookie`, OAuth redirect URIs, CORS, CSRF, security headers.
12. **Test Framework-level:** MockMvc/`WebTestClient` with matching filter/transformer.
13. **Test native/edge:** real HTTP server, TLS, URIs, Host/`Forwarded` spoofing, direct backend checks.
14. **Test security:** negative/positive CSRF, ADMIN role, tenant/owner checks, session login/logout, CORS origins.
15. **Browser E2E:** SPA `fetch`, cookies, iframes, OAuth popups, CSP/COOP/COEP/CORP.
16. **Canary:** monitor loops, callback mismatches, 401/403s, cookie drops, HSTS/CSP regressions.
17. **Narrow rollback:** restore proven config/ingress version without disabling CSRF, firewall, or authz.
18. **Clean up:** remove duplicate filters, deprecated configs, and test-only probes.

### Sample Change Record

```text
Old Spring Boot version: <resolved>
Target Spring Boot version: <resolved>
Spring Framework/Security versions: <resolved>
Stack: Servlet/Tomcat | Servlet/Jetty | Reactive/Netty
Public scheme/host/port/prefix: <contract>
Proxy hops and trusted edge: <owners>
Header family: rfc-7239 | x-forwarded
Strategy: none | native/web-server | framework
Prefix mode: disabled | enabled
Boot effective keys: <properties>
Framework constructor/beans: <if manual>
Security matcher routes: <reviewed>
OAuth callback and login/logout: <expected>
Session/CSRF/CORS/HSTS/CSP owners: <reviewed>
Tests and evidence: <IDs>
Canary/rollback: <owners>
```

Never store session cookies, CSRF tokens, OAuth authorization codes, bearer tokens, or personal data in the record.

## 33. Case-Study Exercises

**A — Boot 3.5 to 4.2.** What key/value replaces `server.forward-headers-strategy=native`? Why must old and new keys never coexist in the same deployment?

**B — Header family.** Ingress emits only `X-Forwarded-*`, while a client sends `Forwarded: host=attacker.example`. Which Framework 7.1 constructor do you pick, and how must the edge be fixed?

**C — Prefix.** Public `/academy/account`, backend `/account`. Redirects miss `/academy` after upgrading. Which property must be reviewed, and what tests are needed?

**D — Native Tomcat.** Boot 4.2 `web-server` with `naming=rfc-7239` and `use-prefix=true` fails to start. Analyze the constraints and how to use `framework`.

**E — Redirect loop.** HTTPS browsers keep redirecting to the same URL. Compare the schemes seen by browser, proxy, and app to diagnose.

**F — HSTS.** MockMvc `secure(true)` passes while staging HTTPS lacks HSTS. Which layers and responses do you inspect?

**G — OAuth2 redirect.** The provider rejects callbacks after a public prefix change. List scheme, host, port, path, cookie, and state/PKCE checks.

**H — Session cookies.** `Path=/account` while the browser calls only `/academy/account`. Why does the cookie vanish, and how do you fix it without widening `Domain`/`Path` excessively?

**I — `X-Forwarded-For`.** A rate limiter trusts the first element of an unsanitized list. Explain the IP-spoofing risk.

**J — BFF/SPA.** Why is `X-Forwarded-Host` not a CORS `Origin`, and why does same-site not imply same-origin?

**K — Mock vs. native.** Why does MockMvc passing `X-Forwarded-Proto` fail to prove Tomcat `RemoteIpValve` works in deployment?

**L — WebFlux.** If `ForwardedHeaderTransformer` has no effect, how do you inspect bean names, context, and strategy ownership?

**M — Spoofing.** Write spoofed `Forwarded`, `X-Forwarded-Host`, and `X-Forwarded-Prefix` requests and state the expected safe outcome.

**N — Matchers.** The proxy strips `/academy`. A regular user hits `/academy/admin/users`; how do you test chains and internal authorization routes?

**O — Host poisoning.** Password-reset links contain an attacker host. Fix the trust boundary and URL generation without reading arbitrary client headers.

**P — OAuth popup.** Popups lose `window.opener` after release even though the redirect URI is right. How do you distinguish COOP/CSP from forwarding?

### Solution Hints

- **A:** new key `server.request.header.forwarded.strategy=web-server`; never set alongside the old key.
- **B:** `new ForwardedHeaderFilter(false)` or Transformer `(false)` and sanitize **both** header families at the edge.
- **C:** `server.request.header.forwarded.use-prefix=true` when paths are stripped; test redirects/links/login/cookies.
- **D:** native Tomcat lacks those features per Boot 4.2 notes; use `framework` when needed.
- **E:** trusted `X-Forwarded-Proto`/`isSecure()`, HTTPS redirect owner, and upstream inspection.
- **F:** public HTTPS response and final scheme, not just mocks.
- **G:** compare exact `redirect_uri`, IdP registration, session/state, and cookie flags.
- **H:** cookie `Path` mismatches public URL; align with application boundary.
- **I:** attackers prepend IPs; use only trusted hops.
- **J:** CORS `Origin` differs from forwarded host; SOP and CSRF are independent.
- **K:** MockMvc does not run Tomcat's native valve; run real server/ingress tests.
- **L:** `forwardedHeaderTransformer`, `WebHttpHandlerBuilder`, and manual vs. Boot native conflicts.
- **M:** edge strips/overwrites both families; responses never contain attacker hosts/prefixes.
- **N:** test matchers against the real path seen by the app with positive/negative ACL tests.
- **O:** Host allowlist, trusted proxy sanitization, never build links from untrusted hosts.
- **P:** inspect COOP on opener/popup and browser Console/Network.

## 34. Acceptance Checklist

| Area | Pass Criteria |
| --- | --- |
| **Version** | Exact Boot/Framework/Security/container versions confirmed. |
| **Boot 4.2** | New keys, `web-server/framework/none`; no coexisting legacy keys. |
| **Header naming** | RFC 7239 or `X-Forwarded-*` matches trusted proxy contract. |
| **Framework 7.1** | Boolean constructor, explicit prefix opt-in; deprecated legacy constructors reviewed. |
| **Native support** | Tomcat/Jetty constraints and startup behavior verified. |
| **Trusted edge** | Resets both header families; backend isolated by network policy. |
| **Host/IP** | Host allowlists and client IPs come from trusted hops, unspoofable. |
| **Single owner** | No double-parsing between native and framework. |
| **Scheme/port** | Public HTTPS, accurate `Location` host/port, no internal URL leaks. |
| **Prefix** | Neither dropped nor duplicated; matchers align with internal routes. |
| **OAuth2** | Redirect URI/state/PKCE, callbacks, popups, and cookies verified. |
| **CSRF** | Tokenless unsafe requests rejected with no side effects. |
| **CORS** | Origin/preflight/credentials accurate; no dangerous wildcards. |
| **Sessions** | `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain`, stable login/logout. |
| **Headers** | HSTS, `nosniff`, XFO/CSP, and COOP/COEP/CORP on the right responses. |
| **Firewall** | Encoded/normalized paths cannot bypass rules. |
| **Authorization** | Full admin/owner/tenant negative tests. |
| **Integration** | MockMvc/`WebTestClient` and real HTTP ingress/browsers all tested. |
| **Operations** | Redacted logs, canary, owner, and rollback ready. |

## 35. Conclusion

**Comparing proxy APIs across Spring Boot and Spring Framework is a security-contract migration, not just a property rename.** Spring Boot chooses `none`, `native/web-server`, or `framework`; Spring Framework supplies `ForwardedHeaderFilter` for Servlet and `ForwardedHeaderTransformer` for Reactive.

Two key milestones:

- **Spring Boot 4.2:** uses `server.request.header.forwarded.strategy`, `naming`, and `use-prefix`. `native` became `web-server`, legacy keys are deprecated, and old and new keys must not be configured together.
- **Spring Framework 7.1:** `ForwardedHeaderFilter(boolean)`/`ForwardedHeaderTransformer(boolean)` select either RFC 7239 `Forwarded` or `X-Forwarded-*`; the no-arg constructors are deprecated, and `X-Forwarded-Prefix` is off by default with the new constructors.

Every configuration is safe only when a **trusted proxy strips/replaces both client-supplied header families**, the backend enforces proper network boundaries, and tests rule out Host/proto/prefix spoofing. In **SPRING_SECURITY_HTTP_PROTECTION**, scheme/host/prefix directly affect **HTTPS redirects, HSTS, OAuth2 callbacks, session cookies, CSRF/CORS, security matchers, and browser headers**.

A durable workflow: **document the public URL contract → lock exact versions → pick one header family and single owner → harden the trusted edge → test scheme/redirects/cookies/security → canary roll out with narrow rollback**. Never disable CSRF, the firewall, authorization, or headers to hide forwarded-header misconfigurations.

### Version-Specific Reference Documentation

- [Spring Boot 4.2 — Embedded Web Servers](https://docs.spring.io/spring-boot/how-to/webserver.html): new forwarded strategy, naming/prefix, container-native vs. Framework.
- [Spring Boot 4.2 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes): property deprecations, `native`→`web-server`, Tomcat/Jetty constraints.
- [Spring Boot 3.5 — Embedded Web Servers](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html): `server.forward-headers-strategy` and Tomcat `RemoteIpValve`.
- [Spring Framework 7.1 — Servlet Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html): filter, trust boundaries, dispatch types.
- [Spring Framework 7.1 — ForwardedHeaderFilter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html): constructors, `removeOnly`, prefix.
- [Spring Framework 7.1 — ForwardedHeaderTransformer Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/adapter/ForwardedHeaderTransformer.html): WebFlux API and bean name.
- [Spring Framework — Reactive Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html): `WebHttpHandlerBuilder`/transformer.
- [Spring Security — HTTP proxy configuration](https://docs.spring.io/spring-security/reference/features/exploits/http.html): forwarded header trust, HTTPS, and security.
- [Spring Security — Servlet HTTP Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HSTS, CSP, XFO.
- [Spring Security — Reactive HTTP Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): WebFlux response headers.
- [Spring Security — Servlet Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `SecurityFilterChain`.
- [Spring Security — Reactive WebFlux Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain`.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): RFC specification.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): browser HSTS.
- [OWASP — Unvalidated Redirects Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html): open redirects.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF independent of proxy/CORS.
