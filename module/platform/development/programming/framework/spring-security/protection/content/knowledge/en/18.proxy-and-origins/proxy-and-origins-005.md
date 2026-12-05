# ForwardedHeaderFilter or container configuration in Servlet

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection in Spring Security, with Servlet and Reactive perspectives.  
> **Lesson focus:** Choosing and configuring **one trusted forwarded-header handling approach for Spring MVC/Servlet**: using Spring Framework's `ForwardedHeaderFilter` or the servlet container's native mechanism, typically Tomcat's `RemoteIpValve`. Assessing consequences for public URLs, redirects, login, OAuth2, HSTS, cookies, CSRF, and security chain selection.

## 1. Learning outcomes

After this lesson, learners can:

1. Explain why backend `HttpServletRequest` commonly sees `http://app.internal:8080` while the browser accesses `https://portal.example.test`.
2. Distinguish the effects of **`ForwardedHeaderFilter`**, **`RemoteIpValve`/native container mechanisms**, and **Spring Security filters**.
3. Choose `server.forward-headers-strategy: framework`, `native`, or `none` based on topology and trust boundary setup.
4. Know when `ForwardedHeaderFilter#setRemoveOnly(true)` is needed, configure filter ordering, and avoid transforming metadata twice.
5. Evaluate `Forwarded` RFC 7239, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, `X-Forwarded-Prefix`, and `X-Forwarded-For` by support level across strategies.
6. Configure trusted proxies/container settings rather than reading IPs from self-declared headers to grant privileges.
7. Write Servlet tests checking scheme, host, port, `isSecure()`, and redirects, while understanding why those tests **do not replace** anti-header-spoofing tests through the edge.
8. Diagnose HSTS, CSRF, login redirect, OAuth2 redirect URI, cookie, CORS, or security matcher failures behind a reverse proxy.

**Security prerequisite:** Regardless of choosing framework or native, **only trusted proxies may supply forwarding metadata to the application**. `ForwardedHeaderFilter` and `RemoteIpValve` do not replace host validation, network boundaries, or user authentication.

## 2. Problem: real requests differ from what the backend sees

Suppose a user opens:

```text
https://portal.example.test/app/orders/42
```

Deployment diagram:

```mermaid
flowchart LR
    B["Browser\nhttps://portal.example.test/app/orders/42"] -->|"HTTPS :443"| P["Reverse proxy / Load balancer\nTLS termination"]
    P -->|"HTTP :8080\n/app/orders/42 -> /orders/42"| S["Spring Boot MVC\nServlet container"]
    S --> F{"Forwarded header strategy"}
    F -->|"framework"| H["ForwardedHeaderFilter"]
    F -->|"native"| V["Container RemoteIpValve / equivalent"]
    F -->|"none"| N["Keep backend metadata"]
```

On the backend socket, a request may look like:

```http
GET /orders/42 HTTP/1.1
Host: app.internal:8080
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 443
X-Forwarded-Prefix: /app
X-Forwarded-For: 198.51.100.25
```

Without forwarding metadata handling, Servlet methods may return:

```text
request.getScheme()     = "http"
request.isSecure()      = false
request.getServerName() = "app.internal"
request.getServerPort() = 8080
request.getRemoteAddr() = address of the last proxy
```

What the user actually sees:

```text
scheme      = https
public host = portal.example.test
public port = 443
base path   = /app
```

Public details must be restored for the **right purposes**, such as generating `Location`, OAuth callbacks, or emitting HSTS. Simultaneously, **never trust headers that Internet clients can inject themselves**.

### 2.1. Concepts easily confused

| Concept | Example | Note |
|---|---|---|
| Public origin | `https://portal.example.test` | Scheme + hostname + port; **excludes path** |
| Public base URL | `https://portal.example.test/app` | May include deployment prefix |
| Backend origin | `http://app.internal:8080` | Must not leak into redirects/emails/callbacks |
| Remote TCP peer | Proxy IP connecting to backend | Not automatically the end-user IP |
| `X-Forwarded-For` | `198.51.100.25` or multi-hop chain | Trusted only through a trusted-proxy policy |
| `Host` | Host/authority sent to current hop | Must be validated by edge and mapped to vhost |
| `Origin` | Web source initiating the request | Used for CORS/origin checks, **differs from target host** |

Origin `https://portal.example.test` differs from `http://portal.example.test`. `https://portal.example.test:8443` also differs from the port 443 origin; cookies are not scoped by TCP port, yet redirects, CORS, and OAuth callbacks can depend on port.

## 3. Two main paths in Servlet

### 3.1. Spring Framework's `ForwardedHeaderFilter`

`ForwardedHeaderFilter` is a **Servlet Filter** wrapping the request/response so downstream components see scheme, host, port, security state, and handle certain redirects per forwarded metadata.

Characteristics:

- Runs inside the **Servlet filter chain**, so placing the filter ahead of scheme/host-dependent components matters.
- Supports standard `Forwarded` and `X-Forwarded-*` headers per Spring Framework; `X-Forwarded-Prefix` behavior should be tested against actual mappings.
- Does not independently recognize which IPs/proxies are trusted; processes only data **already gated by controlled infrastructure**.
- Supports **remove-only** mode to strip headers from the downstream pipeline without applying values.
- Does not replace `SecurityFilterChain`, `CsrfFilter`, authorization, or authentication.

### 3.2. Native container mechanisms, e.g., Tomcat `RemoteIpValve`

`RemoteIpValve` is a **Tomcat Valve** operating in the container pipeline, before or outside many Servlet Filters. It can:

- Use `X-Forwarded-For` to adjust the remote address according to trusted/internal proxy policies.
- Use a protocol header to reflect public HTTPS/HTTP per container configuration.
- Depending on version and config, handle related host/port forwarding.
- Integrate well with container-level remote IP logging or handling requirements.

**Never assume "native" supports every header identically to framework.** Tomcat has its own header/trusted-proxy configuration; RFC 7239 `Forwarded`, `X-Forwarded-Prefix`, and host/port handling can differ. Verify with tests instead of merely reading property names.

### 3.3. Comparison table for decision-making

| Criterion | Spring `ForwardedHeaderFilter` | Native container / Tomcat `RemoteIpValve` |
|---|---|---|
| Execution layer | Servlet Filter | Container pipeline / Valve |
| Spring Boot integration | `forward-headers-strategy: framework` | `forward-headers-strategy: native` |
| Metadata sources | `Forwarded`, various `X-Forwarded-*` | Headers per container config |
| Built-in proxy IP trust | **Not a trusted-CIDR validator** | Can configure internal/trusted proxy patterns |
| Effective client IP resolution | Do not use filter as a trusted-client-IP resolver | Core feature of Tomcat RemoteIpValve |
| Public path prefix | Framework support with matching conventions | Not supported like Spring by default |
| Application ordering | Must run early before Spring Security/URL-building handlers | Container processes before Servlet filters |
| Remove-only | Has `setRemoveOnly(true)` | No identical API; handled by container/proxy |
| Redirect behavior | Wrapper adjusts certain redirects | Relies on container values and response logic |
| Major risk | Trusts spoofed headers if edge fails to sanitize; misordered filter | Wrong trusted-proxy config; container/header support differs from assumptions |
| Best fit when | Spring controls URLs/public prefixes and infra sanitizes headers | Native remote IP handling and clear container trust setup are desired |

**Safe choice:** Pick **one** strategy responsible for transforming request metadata, align it with the edge, and verify in a real environment. Never enable both filter and valve for the same metadata thinking it "increases security".

## 4. The trust boundary comes before choosing a strategy

An external HTTP client can easily try:

```http
GET /reset HTTP/1.1
Host: portal.example.test
Forwarded: for=127.0.0.1;proto=https;host=evil.example
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: evil.example
```

If the proxy forwards headers verbatim or the backend permits direct calls, any forwarding component may accept **unverified** information.

### 4.1. Correct processing flow

```mermaid
flowchart TD
    U["Untrusted Internet client"] --> E["Trusted edge\nverifies Host/TLS/route"]
    E --> A["Strip/overwrite incoming Forwarded and X-Forwarded-*"]
    A --> P["Attach public host/proto/port/prefix and client IP per policy"]
    P --> N["Allow only trusted proxies to connect to backend"]
    N --> C{"Servlet strategy"}
    C --> F["ForwardedHeaderFilter"]
    C --> V["Native container valve"]
    F --> S["Spring Security + MVC"]
    V --> S
    U -. "Direct-origin bypass blocked" .-> N
```

Four verification conditions:

1. **Edge controls public Host** via vhost/allowlist and SNI per design; never echo arbitrary `Host` or `X-Forwarded-Host` from the Internet.
2. **Edge strips or overwrites** every forwarding metadata header consumed by the backend, including standard `Forwarded`, `X-Forwarded-*`, and actual vendor/custom variants.
3. **Backend blocks direct-origin access** via firewall/security group, Kubernetes NetworkPolicy, service identity, or mTLS if needed.
4. **Multi-hop proxies share an explicit contract** stating which hop is authoritative for external scheme/host/port/client IP and how each hop adds/modifies/preserves values.

A request-transforming filter alone **does not guarantee** these four conditions.

### 4.2. Multiple proxies: never blindly "take the first XFF"

```text
Browser -> CDN -> LB -> ingress -> Tomcat
```

`X-Forwarded-For` can hold multiple elements. If a client prepends `X-Forwarded-For: 127.0.0.1` and the edge appends instead of stripping, Tomcat may see a chain containing a forged IP.

When resolving client IP, start from the **trusted remote TCP peer**, inspect hops per trusted/internal proxy policy and confirmed header source. In Tomcat's mechanism, internal and trusted proxy rules are configured via regex/IPs, never replaced by searching for `127.0.0.1`/`10.` in the string to grant admin access.

**Even a trusted effective client IP is not a user identity.** Authentication/authorization must rely on an appropriate principal and permissions; IP restrictions are only supplemental.

## 5. Spring Boot configuration: `framework`, `native`, `none`

Spring Boot provides the property:

```yaml
server:
  forward-headers-strategy: framework
```

In Spring Boot 3.x, common values are:

| Value | When to consider | Must verify |
|---|---|---|
| `none` | No trusted forwarded metadata or canonical URLs managed explicitly | App does not accidentally trust headers elsewhere |
| `framework` | Proxy sanitizes headers; Spring Framework restores scheme/host/port/prefix | Filter/Transformer registered properly; forwarded semantics & redirects |
| `native` | Container offers trusted handling and native remote IP/protocol handling is needed | Container config, trusted-proxy policy, header/port/host support |

These are **mutually exclusive strategies**, not three layers to enable together. Depending on Spring Boot version, web server, cloud environment, and auto-configuration, defaults may differ; never assume "Boot always enables forwarding".

### 5.1. Configuration for a Servlet app using `ForwardedHeaderFilter`

```yaml
# application.yml - illustrative when edge already sanitizes headers.
server:
  forward-headers-strategy: framework
```

Spring Boot applies the matching framework mechanism for Servlet, typically `ForwardedHeaderFilter`. **Do not declare the same filter a second time** if auto-configuration already registers it.

Example headers supplied by proxy:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 443
X-Forwarded-Prefix: /app
```

Verify that:

- Servlet sees `getScheme() == "https"` and `isSecure() == true`.
- `getServerName()` is the public host verified by the proxy.
- `getServerPort()` receives the right public port, including 8443 if using a custom port.
- `Location` redirects do not leak `app.internal:8080` or duplicate `/app`.
- Security matchers and CSRF token flows are unaffected outside intended design.

### 5.2. Configuration for native Tomcat

Example using embedded Tomcat with Spring Boot:

```yaml
# application.yml - native container illustration.
server:
  forward-headers-strategy: native
  tomcat:
    remoteip:
      remote-ip-header: x-forwarded-for
      protocol-header: x-forwarded-proto
      protocol-header-https-value: https
```

This config **is not enough to prove production safety**. Inspect `internal-proxies`/`trusted-proxies` and network-source restrictions matching the actual topology. Other host/port/header properties depend on Boot and container versions; when using non-default public ports or prefix rewrites, verify final outputs rather than assuming config covers them.

Points to remember:

- `RemoteIpValve` handles remote address/protocol per configuration; it is not a `CsrfFilter`.
- Behavior can differ from `ForwardedHeaderFilter` for standard `Forwarded` or `X-Forwarded-Prefix`.
- An overly broad trusted-proxy regex can promote untrusted sources into proxies.
- On a CDN → LB → ingress path, cross-check the actual XFF chain and peer IP at each hop when writing trusted proxy rules.
- Never run `forward-headers-strategy: framework` alongside a redundant native valve without rationale and tests.

### 5.3. Native trusted proxy settings must match infrastructure

Tomcat `RemoteIpValve` provides attributes such as `internalProxies` and `trustedProxies`; these are **regular expressions matching trusted proxy addresses in Tomcat syntax**, not arbitrary CIDR lists. Setting them too broad accepts spoofed proxies; too narrow prevents valid forwarded headers from being processed.

Descriptive example (not a ready-to-use regex string):

```text
Trusted inbound source to Tomcat: ingress service identity or exact ingress IP set
Trusted upstream hops:         LB/CDN IP ranges verified by operations
Untrusted clients:             blocked from connecting directly to Tomcat
Incoming XFF:                 sanitized at the Internet edge
```

**Never copy a regex trusting all `10.*` or "every proxy" without verifying deployment.** Inside a cluster, a non-ingress internal workload may also sit inside RFC1918 ranges. For sensitive authorization decisions, network/service-identity protection is mandatory.

### 5.4. When choosing `none`

```yaml
server:
  forward-headers-strategy: none
```

No forwarded transformation occurs under this strategy, so the app may still see the internal host/port. If the application needs absolute URLs, configure an approved **canonical public base URL**, e.g.:

```yaml
app:
  public-base-url: "https://portal.example.test/app"
```

This is sensible for tasks like emails/callbacks, though it does not automatically fix all framework-generated redirects or components checking `isSecure()`. Also verify no other container/filter/custom code still trusts unsanitized headers.

## 6. Registering `ForwardedHeaderFilter` manually: avoiding ordering mistakes

In Spring Boot, **prefer the property** `server.forward-headers-strategy: framework` if it meets your needs. Register the filter manually only when the environment requires explicit creation and ordering control, and **no duplicate forwarding filter is already registered**.

### 6.1. Example for a Boot Servlet app managing the filter manually

```java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.core.Ordered;
import org.springframework.web.filter.ForwardedHeaderFilter;

@Bean
FilterRegistrationBean<ForwardedHeaderFilter>
    trustedForwardedHeaderFilter() {

    ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
    FilterRegistrationBean<ForwardedHeaderFilter> registration =
        new FilterRegistrationBean<>(filter);

    // Illustrative: run ahead of filters using scheme/host.
    registration.setOrder(Ordered.HIGHEST_PRECEDENCE);
    return registration;
}
```

**Conditions for this example:**

- Assumes this is the **sole forwarding registration** in the Servlet pipeline; do not combine with Boot `framework` auto-registration or an equivalent native valve.
- `Ordered.HIGHEST_PRECEDENCE` shows ordering intent; in production, verify filter registration, dispatcher types, and interaction with Spring Security filters.
- A manually registered filter **does not distinguish trusted proxy IPs**. The edge must still sanitize headers and the backend must block bypass requests.
- Do not register the filter at controller level; Servlet filters must run ahead of components using URL metadata.

### 6.2. An ordering failure scenario

If a filter/`DelegatingFilterProxy` reads `request.isSecure()` or `request.getServerName()` **before** `ForwardedHeaderFilter` wraps the request, that component can generate wrong redirects or HTTPS evaluations even though downstream handlers see the right host.

Inspect **actual runtime ordering**, not just `@Bean` declaration order. Specifically:

- Container-registered filters differ from Boot-registered filters.
- Spring Security uses `DelegatingFilterProxy` delegating to `FilterChainProxy`.
- Error/async dispatches may follow different execution paths.
- Native valves run at a different layer than Servlet filters.

### 6.3. When not to add the filter manually

If the application already sets:

```yaml
server:
  forward-headers-strategy: framework
```

and you also declare another `ForwardedHeaderFilter`, components may run twice or interact unpredictably. Pick **either the framework property or manual registration**, never both unless backed by a verified reason.

If using `native`, a downstream framework filter can reinterpret metadata and produce host/port/prefix mismatches against native output. Never "combine both for extra safety".

## 7. When to use `setRemoveOnly(true)`?

`ForwardedHeaderFilter` offers a mode that **strips forwarded headers only** without modifying scheme/host/port:

```java
ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
filter.setRemoveOnly(true);
```

Suitable scenarios:

- The application **intentionally distrusts** any forwarded metadata on these requests.
- Canonical public URLs/transport policies are already configured another way.
- You want to prevent downstream components from reading raw `Forwarded`/`X-*` after the filter.

However, `removeOnly` has serious limitations:

1. It **does not verify upstreams** and cannot block TCP direct-origin bypasses.
2. It **does not restore external URLs** if you still need request-derived absolute redirects.
3. If a **native valve or earlier filter already read metadata**, forged values may already have affected request attributes/redirects before removal.
4. It strips only header names recognized by its implementation; custom code reading another vendor-specific header must be audited separately.
5. If you chose native trusted proxies, never append a remove-only filter afterward assuming it fixes misconfigured native trusted ranges.

**Design recommendation:** Strip/overwrite at the trusted edge **ahead of every header consumer**. `removeOnly` is a deliberate application safeguard, not a substitute for an infrastructure boundary.

## 8. Nginx in practice: producing trusted metadata for Servlet

Assumptions:

- Browsers access `https://portal.example.test/app/**` over HTTPS 443.
- Nginx is the direct edge receiving Internet traffic, terminating TLS, and rewriting `/app/**` to `/**`.
- Tomcat/Spring Boot runs on `spring.internal:8080`, **not directly public**.
- Certificates, default-vhost deny for unknown hosts, firewalls/security groups, and rate limits are configured by operations.

```nginx
server {
    listen 443 ssl;
    server_name portal.example.test;

    # TLS config and default deny vhost must be configured separately.

    location /app/ {
        # /app/orders -> /orders when sent upstream.
        proxy_pass http://spring.internal:8080/;

        # Value from verified vhost, not from client header.
        proxy_set_header Host portal.example.test;

        # Strip standard Forwarded header when using authoritative X-*.
        proxy_set_header Forwarded "";

        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-Prefix /app;

        # Direct edge: replace client-sent XFF value.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

**Example scope:** This config only illustrates emitting metadata. `server_name` alone does not prove unknown hosts are rejected; a matching default server/vhost policy is required. Never copy verbatim when Nginx sits behind a CDN, where `$remote_addr` becomes the CDN IP.

### 8.1. When adding a CDN or LB in front of Nginx

```text
Browser -> CDN TLS -> Load balancer -> Nginx -> Tomcat
```

Required updates:

1. Verify CDN and intermediate hop IPs/identities; the LB must not trust arbitrary Internet requests.
2. Configure real-IP/trusted-proxy policy at the proper hop.
3. Preserve `X-Forwarded-Proto=https` **only from trusted upstreams**; never overwrite it to HTTP merely because an internal hop is unencrypted.
4. Never use `$proxy_add_x_forwarded_for` at the first edge when incoming XFF has not been cleaned.
5. Avoid keeping RFC `Forwarded` from one hop while emitting conflicting `X-*` headers.
6. Re-test filters/valves and security chains after infrastructure changes.

Any CDN/Ingress swap or TLS termination change can shift the **trusted source of metadata**. This is a security-relevant change, not purely DevOps.

### 8.2. External port 8443

If the public URL is `https://portal.example.test:8443/app`, emit the exact public port:

```nginx
# Config fragment inside the HTTPS :8443 vhost:
proxy_set_header Host portal.example.test:8443;
proxy_set_header X-Forwarded-Host portal.example.test;
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Port 8443;
```

Framework or container may prioritize port-in-host differently; never send conflicting headers. Test actual `Location` and OAuth2 redirect URIs. `https://portal.example.test:8443` is a **different origin** from HTTPS port 443.

## 9. When do standard `Forwarded` and `X-*` differ?

RFC 7239 `Forwarded` uses parameters like:

```http
Forwarded: for=198.51.100.25;proto=https;host="portal.example.test:8443"
```

Whereas the `X-*` family separates them:

```http
X-Forwarded-For: 198.51.100.25
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 8443
```

Key differences to watch:

| Attribute | Strategy note |
|---|---|
| RFC `Forwarded` uses semicolons and quoting | Standard parser differs from splitting X-* headers |
| `host` may include port | Never append ports twice manually |
| IPv6 literals | Host/for syntax can include brackets/quoted strings |
| Multiple proxies | Comma-separated elements may appear |
| `X-Forwarded-Prefix` | Convention header, not part of RFC 7239; native containers may treat it differently |
| `X-Forwarded-For` | Widely used in container-native remote-IP handling; needs trusted-proxy config |
| Conflicting headers | Components/frameworks may choose different precedence |

**Never let the edge pass both families with inconsistent contents.** Layer A might check Host via `Forwarded` while Layer B builds redirects from `X-Forwarded-Host`—a classic source of host poisoning or parser differentials.

### 9.1. A manual parsing bug

```java
// ANTI-PATTERN: never resolve trusted client IP this way.
String clientIp = request.getHeader("X-Forwarded-For")
    .split(",")[0].trim();
```

Wrong because the client can set the first element, and the code also throws when the header is absent. Use container/proxy trusted-proxy mechanisms with verified hops; never hand-parse RFC `Forwarded` or XFF as an authentication factor.

## 10. Impact on Spring Security

Forwarded handling sits at the **infrastructure boundary**, yet choosing framework vs. native affects downstream browser defenses.

### 10.1. Login redirects and OAuth2/OIDC callbacks

The browser opens `https://portal.example.test/app/private`. If Tomcat sees only `http://spring.internal:8080/private`, form-login entry points or OAuth2 redirect builders may emit:

```http
Location: http://spring.internal:8080/login
```

Expected is the valid public URL:

```http
Location: https://portal.example.test/app/login
```

With OAuth2/OIDC, redirect URIs are typically derived from base URLs, e.g.:

```text
{baseUrl}/login/oauth2/code/{registrationId}
```

Wrong scheme/host/port/prefix causes `redirect_uri mismatch` at the identity provider. **Never fix by opening wildcard redirect URIs**; establish the trusted external URL and register exact callbacks. For password reset/activation links, prefer an explicit canonical base URL to prevent Host poisoning.

### 10.2. HTTPS detection and HSTS

Spring Security can emit `Strict-Transport-Security` when requests are considered HTTPS per header config. If the backend sees HTTP due to missing proxy metadata, HSTS may be absent where expected. Conversely, trusting forged `X-Forwarded-Proto: https` misleads HTTPS checks.

HSTS can be owned by the **TLS edge** or by Spring Security on properly recognized HTTPS requests. Test public responses and define clear ownership. Never use HSTS instead of CSRF, and never disable HTTPS enforcement merely to break redirect loops.

### 10.3. Cookies/sessions after TLS termination

The browser sees only public HTTPS; the backend may run internal HTTP. Auth cookies require appropriate attributes:

- `Secure`: cookie is sent only over secure connections per browser policy.
- `HttpOnly`: reduces direct JavaScript cookie reads.
- `SameSite`: restricts certain cross-site requests; does not replace CSRF tokens.
- `Domain`/`Path`: governs browser cookie scope; public `/app` prefix may affect the required Path.
- Session fixation protection, logout, and CSRF token lifecycle still need testing.

Do not equate `isSecure()` with cookie flags across all frameworks: explicit Secure policies may exist. Inspect `Set-Cookie` **on the public response**, not merely request values inside controllers.

### 10.4. CSRF and browser cookies

**`ForwardedHeaderFilter` is not `CsrfFilter`.** Even when the public URL is HTTPS and `isSecure()` returns true, POST/PUT/PATCH/DELETE using session cookies or JWT cookies still require matching CSRF tokens.

Examples:

| Request | Does proper forwarding solve CSRF? |
|---|---|
| `POST /web/orders` with session cookie and missing CSRF token | **No**; CSRF must block |
| `POST /auth/logout` using browser session | **No**; enforce CSRF per configuration |
| `POST /api/m2m/orders` bearer-only, no cookie fallback | Can exempt CSRF in a dedicated chain, independent of forwarding |
| `POST /integrations/webhook` with HMAC signature | Narrow exemption when verifier runs, independent of forwarding |

A 403 CSRF error on web POSTs after a proxy change can stem from wrong cookie Path, dropped tokens, proxy rewrites routing into another chain, or token lifecycle shifts. Never disable CSRF to "fix" metadata.

### 10.5. CORS `Origin` is not forwarded host

SPA at `https://app.example.test` calling API `https://api.example.test`:

```http
Origin: https://app.example.test
Host: api.example.test
```

`Origin` is the **web source** for CORS; `Host`/`X-Forwarded-Host` is the **request target**. Never construct dynamic CORS allowlists from forwarded hosts. OPTIONS preflights often lack credentials; ensure proper CORS processing before authentication where needed.

CORS does not replace CSRF for session cookies: a page unable to read responses can still submit state-changing cross-site requests.

### 10.6. HTTP firewall and security matchers

Servlet `StrictHttpFirewall` can reject unusual paths/methods/encodings before downstream protections run. However, it **does not verify the source of forwarded headers**.

A path rewrite `/app/api/web/orders` → `/api/web/orders` can affect `SecurityFilterChain` matchers; `X-Forwarded-Prefix` can also be used by frameworks for URL generation. Verify the path seen by Spring Security matchers per servlet mapping/context path rather than inferring from public URLs or header names.

`SecurityFilterChain` selects the **first matching chain**, regardless of forwarding strategy. Never let cookie-based browser routes fall into a bearer-only chain with `csrf.disable()` via overly broad matchers.

## 11. Servlet testing: test both filter behavior and edge

Separate three test layers:

1. **Framework test:** Given metadata, does `ForwardedHeaderFilter` restore the right public scheme/host/port?
2. **Container integration:** Does embedded/external Tomcat `RemoteIpValve` handle remote address/protocol and trusted proxies properly?
3. **Edge/network:** Are Internet-client forged forwarding headers stripped/overwritten/rejected, and is direct backend access blocked?

**A MockMvc test supplying its own headers does not prove the proxy sanitized headers.** It proves the framework will trust headers when supplied.

### 11.1. Request-observing probe controller (test-only)

```java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletRequestProbe {

    @GetMapping("/__test/public-address")
    Map<String, Object> address(HttpServletRequest request) {
        return Map.of(
            "scheme", request.getScheme(),
            "secure", request.isSecure(),
            "host", request.getServerName(),
            "port", request.getServerPort(),
            "remoteAddr", request.getRemoteAddr());
    }
}
```

**Never expose probes publicly in production.** Remote IPs and internal topology can be sensitive; run fixtures only in test environments or behind proper authorization.

### 11.2. Testing `ForwardedHeaderFilter` with MockMvc

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ForwardedHeaderFilterTest {
    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new ServletRequestProbe())
        .addFilters(new ForwardedHeaderFilter())
        .build();

    @Test
    void frameworkRestoresPublicSchemeHostAndPort() throws Exception {
        mvc.perform(get("/__test/public-address")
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

Expected results illustrate filter behavior in compatible versions. This test uses `standaloneSetup` with a **manually attached filter**; it does not verify Boot auto-configuration, does not execute full Spring Security filters, and does not simulate a real trusted proxy.

### 11.3. Testing remove-only

In a dedicated test where the goal is **not trusting** forwarded headers:

```java
ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
filter.setRemoveOnly(true);
```

Send `X-Forwarded-Proto: https` on an HTTP request and verify downstream is not switched to secure solely because of the header. Also verify forwarded headers are stripped from downstream requests per implementation.

If a native valve already processed headers before the filter, remove-only **cannot undo** already-applied metadata. Thus MockMvc remove-only tests do not replace full-pipeline checks.

### 11.4. Testing native Tomcat with a real embedded server

Standalone `MockMvc` does not run Tomcat's `RemoteIpValve`. With `server.forward-headers-strategy=native`, write an integration test starting a real web server:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "server.forward-headers-strategy=native",
        "server.tomcat.remoteip.remote-ip-header=x-forwarded-for",
        "server.tomcat.remoteip.protocol-header=x-forwarded-proto"
    })
class TomcatNativeForwardingIT {

    @LocalServerPort
    int port;

    @Test
    void proxyForwardingIsValidatedThroughActualTomcat() {
        // Use a test HTTP client to send requests to 'port';
        // verify ServletRequestProbe receives scheme/isSecure/remoteAddr
        // per actual remote IP and trusted/internal proxy config.
        // Also test: forged headers from untrusted sources have no effect.
    }
}
```

This is an **integration test skeleton**, omitting the actual HTTP client and network fixture. You cannot prove trusted ranges merely by sending requests from loopback, because Tomcat may treat loopback as an internal proxy. Test with sources/topologies representing staging or real container proxies.

Minimum assertions:

- Trusted proxy sends `proto=https` and valid external port → request metadata interpreted as designed.
- Non-trusted peer sends forged headers → not trusted as a proxy.
- `X-Forwarded-For` containing forged `127.0.0.1` → effective client IP is not pulled to loopback.
- RFC 7239 `Forwarded` or `X-Forwarded-Prefix` expected only if the native stack actually supports them.
- Behavior stays consistent across Tomcat/Boot version bumps.

### 11.5. Security chain and CSRF tests are separate tests

Example browser POST using a session cookie:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void browserPostWithoutCsrfMustBeRejected() throws Exception {
    securityMockMvc.perform(post("/web/orders")
            .with(user("alice").roles("USER"))
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void browserPostWithValidCsrfCanProceed() throws Exception {
    securityMockMvc.perform(post("/web/orders")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

`securityMockMvc` here is assumed to include Spring Security filters and the matching business handler; status 201 is an assumed handler contract. `with(user())` tests CSRF/authorization, **not absence of cookie fallback on bearer-only APIs**. To test fallback, establish a real valid session and call the bearer route with cookie only, without security test helpers injecting principals directly.

## 12. Testing through a real proxy: proving the trust boundary

Example strictly for authorized staging/managed infrastructure:

```bash
# Positive: check public URL, Location, Set-Cookie, HSTS.
curl -i 'https://portal.example.test/app/login'

# Negative: client attempts to spoof source and public scheme/host.
curl -i \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=evil.example' \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: evil.example' \
  -H 'X-Forwarded-Port: 8080' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test/app/login'
```

A proxy may **reject** requests with suspicious forwarding headers or **overwrite** them with authoritative data; both can be valid per policy. Never allow:

- `Location` or reset links pointing to `evil.example`.
- Spring interpreting public scheme as `http` solely due to client-sent fake proto.
- Rate limiters/IP allowlists treating the request as `127.0.0.1`.
- Spoofed prefixes altering URLs or routing requests into the wrong security chain.
- Public port overwritten to client-declared `8080`.
- Requests bypassing the edge and hitting Tomcat directly from the Internet.

### 12.1. Testing real IP sources matters more than clean-looking XFF values

To test native trust policies, use an observable topology:

```text
Trusted ingress IP -> Tomcat
Untrusted test source -> Tomcat (strictly inside a controlled test network)
```

When the trusted source sends valid metadata, the container may honor it. When the untrusted source sends the same metadata, the container must not promote it into a trusted proxy. Never claim two requests from the same loopback IP prove source differentiation.

### 12.2. Regression matrix

| Scenario | Expected result |
|---|---|
| Framework filter + trusted headers | Accurate public scheme/host/port |
| Native Tomcat + trusted proxy | Protocol/remote IP match policy |
| Conflicting `Forwarded` and `X-*` | Edge normalizes/rejects, no parser differential |
| Client spoofs `X-Forwarded-Host` | No redirects/reset links generated to spoofed host |
| Client spoofs `X-Forwarded-Proto` | No impact on HTTPS/security decisions |
| Client spoofs `X-Forwarded-For` | Does not bypass allowlist/rate-limit |
| Direct access to backend | Blocked by network controls |
| OAuth2 callback through proxy | Redirect URI matches public host, port, prefix |
| Browser `Secure` cookie via TLS edge | Accurate `Set-Cookie`, session works |
| HSTS on public HTTPS | Header emitted at designed layer |
| Browser POST missing CSRF token | Blocked by CSRF, no data mutation |
| Browser POST with valid token | Passes CSRF, reaches business logic if authorized |
| Bearer-only API with valid session cookie only | No cookie authentication fallback |
| OPTIONS CORS preflight | Matches origin/method/header allowlist |
| Request with unusual URL encoding | HTTP firewall/routing blocks or handles per policy |
| Path rewrite `/app/**` | Authorization and CSRF matchers see expected path |
| Boot/Tomcat/Ingress version bump | All tests above continue passing |

## 13. Common diagnostic failures

### 13.1. Still redirecting to HTTP despite enabling `framework`

Check:

1. Is the app truly Servlet or running on the Reactive stack?
2. Is the property loaded under the active profile/environment?
3. Did auto-config register the filter cleanly, or are there duplicate filters?
4. Is the edge sending consistent `Forwarded: proto` or `X-Forwarded-Proto`?
5. Did the request pass through the trusted edge or hit the backend directly?
6. Does the redirect-producing filter run before `ForwardedHeaderFilter`?

Never enable `csrf.disable()` or relax HTTPS enforcement to fix wrong schemes.

### 13.2. Native Tomcat resolves the wrong client IP

Inspect `RemoteIpValve`, `remoteIpHeader`, `internalProxies`/`trustedProxies`, TCP source, and XFF after edge sanitization. If all requests log as the ingress IP, trust may be missing; if Internet requests log as loopback, trust ranges may be too broad or parsing may be flawed.

Never use `X-Forwarded-For.split(",")[0]` inside controllers to "compensate" for native setup.

### 13.3. `ForwardedHeaderFilter` and `RemoteIpValve` run together

Symptoms include double-applied scheme/port, inconsistent host/URI, or partially transformed metadata. Check Boot properties, bean/filter registrations, container valves, and custom configs; assign intentional metadata ownership to one path.

### 13.4. OAuth redirect URI missing `:8443` or `/app`

Framework/native may not support or receive the right port/prefix, or proxy rewrites may misalign. Check `Forwarded: host="portal.example.test:8443"`/`X-Forwarded-Port`, `X-Forwarded-Prefix`, URI builders, and callbacks registered at the IdP.

Never manually append `:8443`/`/app` to strings that already have them; that produces `:8443:8443` or `/app/app`.

### 13.5. Login succeeds but session cookie is not sent back

Check browser public request URL, `Set-Cookie` response, `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path`, context path, TLS termination, and login/logout/CSRF token lifecycle. A working `ForwardedHeaderFilter` does not guarantee every cookie flag is right; cookie policy requires dedicated configuration and testing.

### 13.6. HSTS absent even though browser sees HTTPS

HSTS may be configured only at the edge, or Spring Security may not see `isSecure()==true`, or the header writer may not run in the selected chain. Inspect public responses and the HSTS-owning layer, not just headers returned from the internal port.

### 13.7. Browser gets CORS errors when changing reverse proxies

The frontend origin may have changed scheme/port after a redirect, or preflight may be blocked. CORS allowlists need the actual caller `Origin`; `X-Forwarded-Host` is not Origin. CORS and CSRF are distinct issues even when occurring together.

### 13.8. CSRF 403 appears only through the public path

Browser cookies may be withheld due to path/scheme, CSRF headers may be stripped by the proxy, or path rewrites may switch the security matcher/chain. Identify the rejecting filter, token repository, and Servlet request path; never disable CSRF across a chain to dodge proxy bugs.

## 14. Case study

A Spring Boot Servlet project runs Tomcat behind Nginx:

```text
Browser -> HTTPS Nginx -> HTTP Tomcat :8080
```

Team A configures:

```yaml
server:
  forward-headers-strategy: native
```

Team B also adds:

```java
@Bean
ForwardedHeaderFilter forwardedHeaderFilter() {
    return new ForwardedHeaderFilter();
}
```

Meanwhile Nginx uses:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
```

Tomcat has a direct port reachable from the Internet. Symptoms:

- OAuth2 redirect URIs sometimes use HTTP and sometimes HTTPS.
- Password reset emails can point to unauthorized hosts.
- IP allowlists can be bypassed with `X-Forwarded-For: 127.0.0.1`.
- Users are occasionally logged out due to wrong cookie paths/redirects.

### 14.1. Questions

1. How many layers are interpreting forwarding metadata, and why is that risky?
2. Where is the Nginx configuration wrong?
3. Does `native` automatically guarantee forwarded headers came from a trusted proxy?
4. How should OAuth, host poisoning, IP, and cookie issues be tested?
5. Which single strategy should be chosen, and what prerequisites must hold before deployment?

### 14.2. Reference analysis

1. Both native container and `ForwardedHeaderFilter` can interpret forwarding metadata. Never overlap their roles without explicit design and testing.
2. Nginx echoes client-declared `$http_x_forwarded_host`/`$http_x_forwarded_proto` and appends onto unsanitized incoming XFF. Strip/overwrite at the edge.
3. `native` is a container-processing choice, not a complete network trust boundary. Trusted/internal proxies must be configured accurately and the backend must not be directly public.
4. Negative tests via edge for Host/XFF/proto spoofing; positive tests for public redirects/OAuth URIs, `Secure/Path` cookies, HSTS, effective IP per trusted chain, and browser cookie POST CSRF missing/invalid/valid tokens. Test direct-origin bypass at the network layer.
5. Choose **framework** if Spring needs to handle `Forwarded`/prefixes and the edge sanitizes; or **native** if Tomcat remote-IP/trusted-proxy handling fits better. No one-size-fits-all choice exists across deployments. Either way, block direct access and test public scheme/host/port/path in production-like tests.

**Lesson:** "Having a filter" does not mean "headers are verified". Trust rules live in the **traffic path and metadata authority**, not in whether one Java class reads headers earlier or later.

## 15. Pre-merge and pre-deployment checklist

- [ ] Public URL and backend URL, TLS termination, and proxy path rewrites are documented.
- [ ] `Host`/`Origin`/`Forwarded`/`X-Forwarded-*`, remote IP, and principal are distinguished.
- [ ] Edge validates Host/vhost and strips/overwrites untrusted client forwarding metadata.
- [ ] Backend accepts no unauthorized direct-origin connections; proper firewall/NetworkPolicy/service identity is enforced.
- [ ] Trusted proxy chain is clear across multi-hop CDN/LB/ingress topologies.
- [ ] First IP in `X-Forwarded-For` is never used for authentication/authorization.
- [ ] Exactly one `server.forward-headers-strategy` (`none`, `framework`, or `native`) is chosen per deployment.
- [ ] `ForwardedHeaderFilter` is not registered twice alongside Boot auto-config or a native valve.
- [ ] If registering the Servlet filter manually, ordering relative to Spring Security and redirect-generating filters is verified.
- [ ] If using `setRemoveOnly(true)`, it is understood the filter **does not restore external URLs** and cannot undo metadata already read by native components.
- [ ] If using native Tomcat, `internalProxies`/`trustedProxies` and remote-IP/protocol headers are configured and tested for the topology.
- [ ] Support for `Forwarded` and `X-Forwarded-Host`/`Port`/`Prefix` is verified on the actual strategy/container.
- [ ] Standard and X-* headers do not conflict; never hand-parse IPv6/quoted strings with naive splits.
- [ ] External HTTPS and ports 443/8443 are recognized properly; redirects omit internal hosts/ports.
- [ ] Public `/app` prefix is neither lost nor duplicated; security matchers see the expected path.
- [ ] Login redirects, OAuth2/OIDC callbacks, and absolute reset links use controlled public hosts.
- [ ] HSTS and security headers are verified at their owning layer rather than assumed present.
- [ ] Session cookies carry `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` per policy and are sent cleanly by browsers.
- [ ] Cookie-using browsers retain CSRF for unsafe requests; `permitAll` never exempts tokens automatically.
- [ ] CORS preflight handles caller `Origin` and allowlists rather than relying on forwarded hosts.
- [ ] HTTP firewall/path rewrites/chain selection are tested with real requests.
- [ ] MockMvc verifies framework filter semantics; **real Tomcat integration tests** verify native valves.
- [ ] Negative tests through the edge cover spoofing `Forwarded`, host/proto/port/prefix/XFF.
- [ ] Negative tests verify blocking direct backend access and untrusted sources.
- [ ] Single 200/302/403 status codes are never treated as sufficient proof; Location, Set-Cookie, rejecting filter, and side effects are checked.
- [ ] Logs/traces omit cookies, raw access tokens, CSRF tokens, and secrets.
- [ ] Review triggers are defined when upgrading Boot/Tomcat/Spring Framework, adding CDNs, or changing ingress/TLS.

**Remember:** Both `ForwardedHeaderFilter` and container-native `RemoteIpValve` help Servlet applications understand **proxied** requests, yet they operate at different layers with different limits. **Never run both redundantly, never trust Internet headers, and never skip trusted-proxy configuration.** Pick one strategy, guard the network boundary, normalize metadata at the edge, and test public URLs, login/OAuth, cookies, HSTS, CORS, CSRF, and authorization on the real path.
