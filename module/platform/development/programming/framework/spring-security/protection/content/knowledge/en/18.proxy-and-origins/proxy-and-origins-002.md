# Forwarded, X-Forwarded-Proto, Host, and external ports

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — protecting HTTP and browsers with Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions on both Servlet and Reactive.  
> **Focus:** Accurately restoring the **client-visible scheme + host + port** when the application sits behind a reverse proxy/load balancer, while refusing to trust forwarding headers self-declared by untrusted clients.

## 1. Learning outcomes

Upon completing this lesson, learners can:

1. Distinguish `Host`, `Forwarded: proto/host`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, and the backend address.
2. Compute the correct **external origin** and **external base URL**, including non-default HTTPS ports (`8443`) or reverse-proxy path prefixes.
3. Explain why `Forwarded` and `X-Forwarded-*` are **spoofable metadata**, not verified truth merely because of their header names.
4. Configure Spring Boot, Spring MVC/Servlet, and WebFlux/Reactive to process forwarded metadata within a trusted proxy boundary.
5. Analyze impacts on redirects, OAuth2/OIDC callbacks, HSTS, `Secure` cookies, CORS, CSRF, CSP, and paths matched by Spring Security matchers.
6. Design tests proving that **correct URL restoration** and **edge blocking of Host/forwarded-header spoofing** are two independent requirements.
7. Diagnose failures involving redirects to internal HTTP/hosts, wrong ports, duplicated ports, HTTP↔HTTPS loops, and OAuth redirect URI mismatches.

**Key point:** Spring can read headers sent by a proxy to describe the external URL, but **only trusted infrastructure may decide those values**. Never enable forwarded-header processing if the backend can still receive direct requests from arbitrary unprotected sources.

## 2. Two URLs for the same request

Suppose a customer opens:

```text
https://shop.example.test:8443/portal/checkout
```

Port `8443` is specified because it is not the default HTTPS port. The system is deployed as:

```mermaid
flowchart LR
    B["Browser\nhttps://shop.example.test:8443/portal/checkout"] -->|TLS :8443| E["Edge proxy\nTLS termination"]
    E -->|HTTP :8080\nHost: app.internal:8080| A["Spring Boot\n/checkout or /portal/checkout"]
```

In the browser, the external origin is:

```text
https://shop.example.test:8443
```

Meanwhile, the backend may observe:

```text
scheme     = http
serverName = app.internal
serverPort = 8080
isSecure   = false
```

There is nothing unusual about terminating TLS at the proxy and communicating over HTTP on the internal network. Problems arise when the backend must generate a `Location` redirect, an absolute link, or an OAuth2 redirect URI while knowing only the internal address.

The proxy can supply metadata:

```http
Host: app.internal:8080
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.test
X-Forwarded-Port: 8443
```

When forwarding is **properly configured and trusted**, the application can treat the external scheme/host/port as `https`, `shop.example.test`, and `8443` for operations requiring the public URL.

### 2.1. Distinguishing socket, authority, origin, and base URL

| Term | Example | Purpose |
|---|---|---|
| Backend socket | `app.internal:8080` | Where the proxy connects to Spring Boot |
| External scheme | `https` | Describes the protocol the browser uses |
| External host | `shop.example.test` | Public hostname after validation/control |
| External port | `8443` | Port the browser must use |
| External authority | `shop.example.test:8443` | Host + optional port |
| External origin | `https://shop.example.test:8443` | Scheme + host + port, basis for origin comparison |
| External base URL | `https://shop.example.test:8443/portal` | Public root that may include a deployment prefix |
| Internal request path | `/checkout` | Path seen by handlers if the proxy strips `/portal` |

**Origin does not include the path**. `https://shop.example.test:8443/portal` and `https://shop.example.test:8443/admin` share the same origin. `https://shop.example.test` (port 443) and `https://shop.example.test:8443` have different origins because their ports differ.

### 2.2. Default ports and non-default ports

| URL | Scheme | Host | Effective port | Origin comparison |
|---|---|---|---|---|
| `https://shop.example.test` | HTTPS | `shop.example.test` | 443 | `https://shop.example.test` |
| `https://shop.example.test:443` | HTTPS | `shop.example.test` | 443 | Same origin as the row above |
| `https://shop.example.test:8443` | HTTPS | `shop.example.test` | 8443 | **Different** origin from port 443 |
| `http://shop.example.test` | HTTP | `shop.example.test` | 80 | Different from HTTPS |
| `http://shop.example.test:8080` | HTTP | `shop.example.test` | 8080 | Different from the rows above |

Default ports may be omitted when representing URLs, but **custom ports must never be omitted**. A `Location: https://shop.example.test/login` is wrong if users only access the service on `:8443`.

## 3. The `Host` header: necessary but not inherently trustworthy

In HTTP/1.1, `Host` represents the hostname of the **request target** and may contain a port:

```http
GET /portal/checkout HTTP/1.1
Host: shop.example.test:8443
```

In HTTP/2 and HTTP/3, the `:authority` pseudo-header plays the corresponding role in the request protocol. Proxies typically translate these representations when speaking HTTP/1.1 to backends.

There are two common proxy configurations:

1. The proxy **preserves the public Host** when forwarding, so the backend receives `Host: shop.example.test:8443`.
2. The proxy sets `Host` to the internal upstream, such as `app.internal:8080`, and supplies the public host via `Forwarded` or `X-Forwarded-Host`.

Both can be valid if the entire pipeline is consistent. Never design an application assuming the backend will always receive the public Host or always receive the internal Host.

### 3.1. Host-header poisoning

`Host` is client-declared data in the initial HTTP request. If the edge accepts any host and forwards it or builds `X-Forwarded-Host` from it, an attacker can manipulate absolute URLs generated by the backend:

```http
GET /forgot-password HTTP/1.1
Host: evil.example
X-Forwarded-Host: evil.example
```

If the application uses unvalidated values to construct password reset emails, activation links, or OAuth callbacks, those URLs may point to an attacker-controlled domain.

**Defense:** The edge must route/allow only an approved set of public hosts, reject invalid Hosts, and the backend should use a canonical public base URL or host allowlist when generating sensitive links. Neither `Host` nor `X-Forwarded-Host` is a domain ownership verification mechanism.

## 4. Standard `Forwarded` header (RFC 7239)

`Forwarded` can express all of this information in a single header:

```http
Forwarded: for=198.51.100.24;proto=https;host="shop.example.test:8443"
```

Key parameters:

- `proto=https`: protocol described by a proxy on the client side corresponding to that hop.
- `host="shop.example.test:8443"`: external authority recorded by the proxy, including host and port.
- `for=198.51.100.24`: source address reported by the proxy hop; not verified by default.
- `by=...`: proxy component that received the request; optional depending on configuration.

These values are **declarations from a proxy**. If a client sends `Forwarded` directly to the backend or a proxy forwards spoofed headers unchanged, the metadata remains untrusted.

### 4.1. Host and port in `Forwarded`

Several representations:

```http
Forwarded: proto=https;host=shop.example.test
Forwarded: proto=https;host="shop.example.test:8443"
Forwarded: proto=https;host="[2001:db8::10]:8443"
```

- Omitting a port with `proto=https` typically denotes HTTPS on the default port in context.
- With public `:8443`, the port must be preserved explicitly in the external authority.
- For an IPv6 literal with a port, bracket notation and proper quoting syntax are required.
- Do not naively split the host on the first colon: IPv6 contains multiple `:` characters.
- `host` in `Forwarded` is the target authority reported by the hop, **not the `Origin` of the page that initiated the request**.

### 4.2. Multiple proxies and multiple elements

An example chain:

```http
Forwarded: for=198.51.100.24;proto=https;host=shop.example.test,
           for=10.0.0.8;proto=http;host=app.internal
```

This represents two forwarding elements. In a given architecture, the first proxy might accept public HTTPS while a subsequent hop communicates over internal HTTP.

**There is no universal safe rule that the first element is always right**, nor that the last element is the external origin to use. It depends on which hop is trusted, who generated the headers, where the chain was sanitized, and how the parser/container resolves them.

The design should have **one authoritative source** for external host/proto/port. If multiple hops can modify these values, define clear precedence and deploy consistently, rather than feeding a conflicting list into Spring and hoping the framework guesses infrastructure intent.

## 5. Corresponding `X-Forwarded-*` headers

This header family is very common, though not every header belongs to a single standard with unified syntax like RFC 7239.

```http
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.test
X-Forwarded-Port: 8443
X-Forwarded-For: 198.51.100.24
X-Forwarded-Prefix: /portal
```

| Header | Typical value | Interpretation |
|---|---|---|
| `X-Forwarded-Proto` | `https` | Scheme from the public client side |
| `X-Forwarded-Host` | `shop.example.test` or `shop.example.test:8443` | Public host/authority per proxy |
| `X-Forwarded-Port` | `8443` | Separate public port |
| `X-Forwarded-For` | Comma-separated IP chain | Hop IP data, requires trusted-proxy policy |
| `X-Forwarded-Prefix` | `/portal` | External path prefix possibly stripped by proxy |
| `X-Real-IP` | A single IP address | Proxy-specific convention, not trusted by default |

`X-Forwarded-Port` supplies the external port in stacks that honor it. However, some frameworks treat a port embedded in `X-Forwarded-Host` as authoritative, while others apply different precedence. **Never supply conflicting values simultaneously.**

### 5.1. Four port-related cases

| Sent host/forwarding | Expectation if external URL is accurate | Pitfall |
|---|---|---|
| `X-Forwarded-Proto: https`, `X-Forwarded-Host: shop.example.test`, no port | Public HTTPS defaults to 443 if infra actually uses 443 | Port is lost if service truly runs on 8443 |
| `X-Forwarded-Proto: https`, `X-Forwarded-Host: shop.example.test`, `X-Forwarded-Port: 8443` | `https://shop.example.test:8443` | Port header is ignored or parsed wrongly |
| `X-Forwarded-Proto: https`, `X-Forwarded-Host: shop.example.test:8443` | Authority includes non-default port | Manual code appends port again producing `:8443:8443` |
| `X-Forwarded-Proto: http`, `X-Forwarded-Host: shop.example.test`, `X-Forwarded-Port: 443` | **Conflicting** header set if user actually uses HTTPS | Redirect and secure-cookie logic easily breaks |

When sending both `Forwarded` and `X-Forwarded-*`, synchronize scheme/host/port completely; a simpler approach is configuring a single unified metadata source and testing the stack in use.

### 5.2. `X-Forwarded-Proto` can have multiple values

For example:

```http
X-Forwarded-Proto: https, http
```

Never grab `https` using `split(",")[0]` and treat the request as HTTPS. The header may have been appended by multiple hops or injected beforehand by a client. The edge/ingress must know which hop is responsible for confirming the public scheme and output a normalized value to the backend.

This is especially dangerous when an application uses `X-Forwarded-Proto: https` to:
- treat a request as "secure" when the client actually sent plain HTTP;
- emit or withhold HSTS;
- construct callback URLs;
- decide HTTPS redirect policies;
- distinguish internal from public environments.

These decisions require an enforced trust boundary, not merely a header string containing `https`.

## 6. Trust rules: who is allowed to set the external origin?

`Forwarded` and `X-Forwarded-*` **carry no cryptographic origin signature by default**. A direct request can set arbitrary headers. Therefore, both **network path control** and **edge header control** are required.

```mermaid
flowchart TD
    A["Internet client\nClient-declared Host/Forwarded"] --> B["Trusted edge"]
    B --> C["Validate public Host / SNI / route"]
    C --> D["Strip or overwrite incoming Forwarded/X-Forwarded-*"]
    D --> E["Set authoritative proto, host, port, prefix"]
    E --> F["Backend accepts connections only from trusted proxies"]
    F --> G["Spring processes forwarded metadata"]
    A -. "Direct to backend: must block" .-> G
```

Four principles must form a deployment contract:

1. **Block direct paths to the backend:** security groups, firewalls, Kubernetes network policies, mTLS, or port restrictions allowing only proxies. If Internet requests can reach the backend and the app trusts forwarding headers, spoofing can occur.
2. **Strip or overwrite client-supplied metadata:** including standard `Forwarded` and any `X-Forwarded-*` handled by the framework/container.
3. **Public host is controlled:** the edge must know the allowed `shop.example.test` set and ports, never blindly echoing `$http_host` or client `X-Forwarded-Host`.
4. **Multi-proxy trust chain is documented:** CDN, load balancer, ingress, and Spring must agree on which hop is authoritative for scheme/host/port; trusted proxy CIDRs are required when resolving client IPs.

**Enabling `ForwardedHeaderFilter` does not create a trust boundary.** It is a component that reads/mutates requests, not proof that headers originated from a trusted proxy.

### 6.1. Example of header injection to block

```http
GET /forgot-password HTTP/1.1
Host: shop.example.test:8443
Forwarded: proto=https;host=evil.example
X-Forwarded-Host: evil.example
X-Forwarded-Port: 443
```

If the proxy forwards `Forwarded` or `X-Forwarded-Host` verbatim, the backend may generate a reset link/redirect pointing to `evil.example`. The fact that the browser initially sent the request to a valid host **does not make the forged headers trustworthy**.

### 6.2. Host allowlist and canonical URL

For password resets, activations, OAuth2/OIDC callbacks, or links sent outside a request, an explicit canonical base URL can be used:

```yaml
# Illustrative application config, managed as an ops-owned value.
app:
  public-base-url: "https://shop.example.test:8443/portal"
```

Use the verified configuration value to generate sensitive links rather than always relying on the request host. In multi-tenant systems with multiple public domains, validate the host ↔ tenant mapping rather than treating the raw Host string as a tenant ID.

Canonical URLs should not become an excuse to skip edge controls: both are needed when the application still generates request-based redirects.

## 7. What changes in Spring MVC/Servlet?

Without forwarded metadata handling, Servlet code may observe:

```java
request.getScheme();     // "http"
request.isSecure();      // false
request.getServerName(); // "app.internal"
request.getServerPort(); // 8080
request.getRequestURL(); // internal, depending on actual host/path
```

Once metadata from a **trusted proxy** is processed properly, these APIs can reflect the public scheme/host/port.

### 7.1. Spring Boot: choosing how to process headers

In Spring Boot, common configuration is:

```yaml
server:
  forward-headers-strategy: framework
```

General meaning of the options:

| Strategy | Concept | When to use |
|---|---|---|
| `none` | Do not re-derive request attributes from forwarding headers via this mechanism | No trusted proxy or intentionally distrusting metadata |
| `framework` | Spring framework processes `Forwarded`/`X-Forwarded-*` | Edge sanitizes headers and you want Spring to manage them |
| `native` | Web container/server handles them using its native capabilities | Requires native trust settings, e.g., Tomcat/Jetty per config |

How Boot auto-configures, which headers take precedence, and the scope of handling vary by version/container. If using `native`, you must accurately configure the **trusted/internal proxies** accepted by the container. Never enable both framework handling and a native valve transforming the same metadata without explicit design and testing.

### 7.2. `ForwardedHeaderFilter` in Servlet

When not letting Boot auto-register and the application manages filters directly, you can use:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.filter.ForwardedHeaderFilter;

@Bean
ForwardedHeaderFilter forwardedHeaderFilter() {
    return new ForwardedHeaderFilter();
}
```

`ForwardedHeaderFilter` helps the application observe the public scheme/host/port and adjust certain redirects. It **does not verify the sender of those headers**. Use it only when the edge establishes the trust boundary.

If `server.forward-headers-strategy=framework` already auto-configures the filter for Servlet, do not register an extra identical filter "just to be safe". Duplicate configuration can cause unpredictable behavior, especially with path prefixes and filter ordering.

When you **do not want to apply** metadata yet need to strip forwarded headers from requests downstream, you can use remove-only mode:

```java
ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
filter.setRemoveOnly(true);
```

With remove-only, you cannot expect `getServerName()` to become the public host automatically; another canonical URL mechanism is required if the application must build absolute redirects.

### 7.3. External port in servlet requests

A scenario to test:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.test
X-Forwarded-Port: 8443
```

Expected values for APIs needing absolute URLs, **when the framework executes forwarding properly**:

```text
scheme     = https
serverName = shop.example.test
serverPort = 8443
secure     = true
baseUrl    = https://shop.example.test:8443
```

Do not check only `getScheme() == "https"`. If `getServerPort()` stays 8080 or drops 8443, login/OAuth callbacks can still break even though the scheme was fixed.

## 8. WebFlux: `ForwardedHeaderTransformer` and external URI

WebFlux/Reactive provides `ForwardedHeaderTransformer` to process `ServerHttpRequest` before application components consume the metadata.

With Spring Boot WebFlux, the framework configuration also applies:

```yaml
server:
  forward-headers-strategy: framework
```

When configuring manually outside Boot:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    return new ForwardedHeaderTransformer();
}
```

The transformer can update the URI reflected by `exchange.getRequest().getURI()` based on `Forwarded`/`X-Forwarded-*`. That mechanism **does not automatically verify** whether headers came from a trusted proxy. `setRemoveOnly(true)` is available if the goal is solely to strip headers without applying metadata in supported Spring Framework versions.

Example code reading metadata in WebFlux (use only in controlled tests/diagnostics):

```java
import java.net.URI;
import org.springframework.web.server.ServerWebExchange;

static String describeAddress(ServerWebExchange exchange) {
    URI uri = exchange.getRequest().getURI();
    return uri.getScheme() + "://"
        + uri.getRawAuthority()
        + exchange.getRequest().getPath().value();
}
```

Notes:

- `uri.getPort()` can be `-1` if the URL has no explicit port; this does not mean the effective port is `-1`.
- When the public port is 8443, the restored URI or authority must preserve 8443.
- WebFlux paths/matchers and security chains are separate mechanisms; forwarded host/proto do not automatically alter `securityMatcher` or `authorizeExchange`.
- Do not copy `HttpServletRequest` into WebFlux. In WebFlux, use `ServerWebExchange`/`ServerHttpRequest` and the corresponding Reactive filters.

## 9. Nginx reverse proxy: consistent external port 8443 example

Suppose Nginx is the **direct TLS edge**, accepting only hostname `shop.example.test` on HTTPS port 8443, with backend `app.internal:8080` residing solely on a private network.

```nginx
server {
    listen 8443 ssl;
    server_name shop.example.test;

    # Certificates, keys, TLS policy, and a default vhost rejecting unknown hosts
    # must be fully configured by infrastructure outside this example.

    location /portal/ {
        # No trailing slash, keeping the /portal/... path intact internally.
        proxy_pass http://app.internal:8080;

        # Do not use an arbitrary client Host value as the upstream authority.
        proxy_set_header Host shop.example.test:8443;

        # Strip client-declared RFC Forwarded (avoid two conflicting header sets).
        proxy_set_header Forwarded "";

        # Authoritative values for the public URL.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host shop.example.test;
        proxy_set_header X-Forwarded-Port 8443;

        # Direct edge example: do not trust XFF chains arriving from the client.
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

This config illustrates the **trust boundary**, not a complete production Nginx configuration. A default vhost and host/SNI policies are omitted from the snippet; a vhost rejecting invalid hosts is required. Backend ports must be restricted at the network layer.

In this example, Nginx **does not strip `/portal`**. If changed to `proxy_pass http://app.internal:8080/;` (with a trailing `/`), Nginx URI rules may alter the upstream path. You must then update routes/context paths and test, rather than merely changing `X-Forwarded-Prefix` and hoping security matchers adapt on their own.

### 9.1. Why not blindly use `$http_x_forwarded_proto` or `$http_host`?

Variables derived from client HTTP headers are client-supplied data. For example:

```nginx
# ANTI-PATTERN: risky if the edge has not verified/canonicalized the source.
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-Host  $http_host;
```

If clients send forged headers, the backend can receive attacker-controlled metadata. Safe Nginx variables may be used after proper vhost/host validation policies, but this example uses **fixed public values** to clearly demonstrate the trust boundary.

### 9.2. What if the edge sits behind a CDN/load balancer?

`$remote_addr` may be the CDN/LB IP rather than the real client. In that case, configure a trusted proxy chain/real-ip module using actual CIDRs and establish which hop emits canonical proto/host/port. Never blindly append to client-supplied `X-Forwarded-For` and trust the first element.

In a `Browser → CDN → LB → Ingress → Spring` chain, deciding the external scheme/authority may belong to the CDN or the first edge terminating TLS. The final ingress should not set `X-Forwarded-Proto=http` merely because its internal connection is HTTP if the real browser used HTTPS.

## 10. Common errors when authority/port mismatches

### 10.1. Redirect to internal host

Symptom:

```http
HTTP/1.1 302 Found
Location: http://app.internal:8080/login
```

Likely cause: the framework is not processing forwarding or the proxy is not providing external metadata. Inspect `request.getScheme()`, `getServerName()`, `getServerPort()`, the filter/transformer, and the source generating `Location`. A controller may also be hardcoding the wrong URL even when forwarding works.

### 10.2. Correct HTTPS but missing port 8443

Symptom:

```http
HTTP/1.1 302 Found
Location: https://shop.example.test/login
```

The browser will connect to 443 instead of the required port 8443. Check `Forwarded: host="shop.example.test:8443"` or `X-Forwarded-Port: 8443`, precedence, URI builders, and canonical base URLs. Never assume forwarding is configured properly just because the redirect starts with `https://`.

### 10.3. Duplicate or conflicting ports

```text
https://shop.example.test:8443:8443/login  (wrong)
https://shop.example.test:8080/login      (wrong)
```

This error can stem from application code manually appending the port, or the proxy sending a Host containing `:8443` while another layer appends the port again. Use URI builders/HTTP framework APIs instead of string concatenation; verify the effective authority after normalization.

### 10.4. HTTP↔HTTPS redirect loop

If Spring Security requires HTTPS while the backend sees `http` despite the browser connecting over `https`, requests can enter an infinite redirect loop. Check `X-Forwarded-Proto`/`Forwarded: proto` and HTTPS policies at edge + backend; avoid "fixing" it by disabling `requiresSecure` or HSTS.

### 10.5. OAuth2/OIDC redirect URI mismatch

Spring Security OAuth2 Login can build the redirect URI from the public base URL, such as:

```text
{baseUrl}/login/oauth2/code/{registrationId}
```

If the public proxy runs on `:8443` while the framework generates `https://shop.example.test/login/oauth2/code/oidc`, the IdP may reject it due to redirect URI mismatch. Check scheme, host, **port**, prefix, the URI registered at the IdP, and how `{baseUrl}` is constructed. Do not widen the redirect URI allowlist indiscriminately.

### 10.6. HSTS missing when backend uses HTTP

HSTS is a browser HTTPS policy. Spring Security can write `Strict-Transport-Security` when a request is considered HTTPS per configuration; a backend seeing only HTTP may omit it unexpectedly. You can emit HSTS at the TLS edge or in Spring Security after trusted forwarding, but define ownership clearly and test public responses. Never assume HSTS solves CSRF.

### 10.7. Cookies/sessions lost after redirect

Cookie `Secure`, `Domain`, `Path`, and `SameSite` must match the **public URL and how the browser issues requests**, not just internal URLs. If the backend issues a cookie with the wrong Path when the proxy rewrites `/portal`, the browser may withhold the cookie on subsequent requests. This is easily mistaken for a CSRF or login error.

`HttpOnly` prevents JS from reading cookies directly; it does not stop the browser from sending credentials automatically and does not replace CSRF tokens.

## 11. `Origin`, `Host`, and `Forwarded` do not play the same role

Suppose an SPA at:

```text
https://app.example.test
```

sends a POST to the public API:

```text
https://shop.example.test:8443/api/web/orders
```

The request through the edge may carry:

```http
POST /api/web/orders HTTP/1.1
Host: shop.example.test:8443
Origin: https://app.example.test
Cookie: SESSION=<session-value>
X-CSRF-TOKEN: <csrf-value>
```

| Value | Description |
|---|---|
| `Origin: https://app.example.test` | Web source that initiated the request |
| `Host: shop.example.test:8443` | Request target |
| `X-Forwarded-Host` | Public target host reported by trusted proxy |
| `X-Forwarded-Proto` | Public target scheme reported by proxy |
| `X-Forwarded-Port` | Public target port reported by proxy |
| Backend `request.getServerName()` | Value Spring observes after container/framework forwarding |

The CORS allowlist evaluates the **caller origin**, not the internal host or `X-Forwarded-Host`. For example, CORS for an SPA on `app.example.test` must allow that origin if business logic permits; never use an arbitrary target host as `Access-Control-Allow-Origin`.

**Do not equate "same-site" with "same-origin"**: two subdomains can be same-site yet different origins; SameSite cookies do not replace CORS or CSRF. A browser origin is also not an authenticated identity—scripts or non-browser clients can set similar headers outside browser-enforced contexts.

### 11.1. CORS cannot fix forwarding

If the browser reports CORS errors, inspect the OPTIONS preflight, `Access-Control-Allow-Origin`, allowed headers, and credential policy. Redirect errors to the wrong host/port **can trigger CORS symptoms**, but you should never "fix" them with wildcard origins.

If a redirect sends the client from `https://shop.example.test:8443` to `https://shop.example.test`, that is an **origin change**, not just a display URL difference. Fix the root port mismatch first.

### 11.2. CSRF does not depend on an "HTTPS via proxy" label

For browsers using session/JWT cookies, unsafe methods must be CSRF-protected per contract. TLS, HSTS, CORS, and host validation reduce other risk classes but do not prove user intent for the request.

For bearer-only APIs with no cookie fallback, CSRF can be disabled in a dedicated chain after verifying that contract. Never use `X-Forwarded-Proto=https` or `Origin` as a reason to exempt CSRF tokens before authentication and chain selection are guaranteed.

### 11.3. CSP, HTTP firewall, and session

- **CSP:** protects certain script execution/loading paths and requires active configuration; a redirect to another host/port can also violate configured `connect-src` or `form-action` directives.
- **HTTP firewall:** `StrictHttpFirewall` on Servlet can block unusual paths/methods/encodings before CSRF matchers; never relax the firewall to "fix" broken forwarding headers.
- **Session:** path/scheme/host mismatches can prevent cookies from being sent properly; the CSRF token repository and session lifecycle must be tested via public URLs.
- **Security headers:** they remain configured by the chain or edge independently of forwarding. Never treat the presence of a proxy-added header as proof that the security chain ran.

## 12. Servlet testing: proving the framework sees the right public port

Testing has **two layers** that should not be conflated:

1. **Framework test**: Given metadata, does `ForwardedHeaderFilter` transform the request into the right external URL?
2. **Edge/integration test**: If a client sends spoofed metadata, does the proxy strip/overwrite or block it before Spring receives it?

Only the second layer proves the anti-header-spoofing boundary. The first layer remains very useful for catching URLs generated without the port.

### 12.1. Controller observing scheme/host/port (test-only)

```java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AddressProbeController {

    @GetMapping("/__test/address")
    Map<String, Object> address(HttpServletRequest request) {
        return Map.of(
            "scheme", request.getScheme(),
            "secure", request.isSecure(),
            "host", request.getServerName(),
            "port", request.getServerPort());
    }
}
```

This controller is solely for authorized testing/diagnostics; never expose network configuration probes publicly in production.

### 12.2. MockMvc with `ForwardedHeaderFilter`

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class PublicAddressTest {

    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new AddressProbeController())
        .addFilters(new ForwardedHeaderFilter())
        .build();

    @Test
    void forwardedHeadersRestoreHttpsAndExternalPort() throws Exception {
        mvc.perform(get("/__test/address")
                .header("X-Forwarded-Proto", "https")
                .header("X-Forwarded-Host", "shop.example.test")
                .header("X-Forwarded-Port", "8443"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.scheme").value("https"))
            .andExpect(jsonPath("$.secure").value(true))
            .andExpect(jsonPath("$.host").value("shop.example.test"))
            .andExpect(jsonPath("$.port").value(8443));
    }
}
```

**Critical limitation:** The test injects forwarding headers directly into the HTTP request for the filter to read. It proves **interpretation capability**, **not** that Internet clients cannot do the same in production. It also skips the full Spring Security filter chain because it uses `standaloneSetup`. CSRF/authorization tests must exercise the full chain in a separate step.

### 12.3. Testing standard `Forwarded`

Depending on stack/version, add a request with:

```http
Forwarded: proto=https;host="shop.example.test:8443"
```

Verify scheme = HTTPS, host = `shop.example.test`, and port = 8443 after filter processing. For IPv6 hosts, test proper quoting syntax so parsers do not split prematurely. Never treat conflicting `Forwarded` and `X-Forwarded-*` as "valid" test inputs; write negative tests for conflicts and define fail-safe policies at the edge.

## 13. WebFlux testing: `ServerHttpRequest` URI

WebFlux receives the public URI after `ForwardedHeaderTransformer`. A test handler inside a test application:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class ReactiveAddressProbe {

    @GetMapping("/__test/address")
    Map<String, Object> address(ServerWebExchange exchange) {
        var uri = exchange.getRequest().getURI();
        return Map.of(
            "scheme", uri.getScheme(),
            "host", uri.getHost(),
            "port", uri.getPort());
    }
}
```

A test with the actual transformer attached:

```java
webTestClient.get()
    .uri("/__test/address")
    .header("X-Forwarded-Proto", "https")
    .header("X-Forwarded-Host", "shop.example.test")
    .header("X-Forwarded-Port", "8443")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.scheme").isEqualTo("https")
    .jsonPath("$.host").isEqualTo("shop.example.test")
    .jsonPath("$.port").isEqualTo(8443);
```

This illustrative snippet assumes `WebTestClient` runs in an application test with `ForwardedHeaderTransformer` registered. Check results against the actual server type and Boot/Spring Framework versions. When testing security, run through `SecurityWebFilterChain`/`CsrfWebFilter`, not just direct handler calls.

### 13.1. Testing the difference between ports 443 and 8443

Include comparison tests:

- `X-Forwarded-Proto=https`, public host, port 443 ⇒ effective default HTTPS origin.
- Same config with port 8443 ⇒ absolute redirect/URI contains **:8443**.
- Host including `:8443` plus `X-Forwarded-Port=8443` ⇒ port is not duplicated.
- Different ports between `Forwarded` and `X-Forwarded-*` ⇒ edge must normalize or reject; do not leave meaning up to parser quirks.

When building absolute URLs in production, use `UriComponentsBuilder`/URI APIs or equivalent rather than concatenating strings from headers.

## 14. Security testing through a real proxy: anti-spoofing

The most important tests cannot be replaced by a unit test invoking a filter. Run them in staging with an **edge configuration equivalent to production**.

### 14.1. Test matrix

| Scenario | Expectation |
|---|---|
| Browser calls `https://shop.example.test:8443` properly | URI and redirects preserve HTTPS + 8443 |
| External Host not in allowlist | Edge rejects or handles via intentional deny vhost |
| Client sends `X-Forwarded-Host: evil.example` | Header overwritten/stripped by edge; no links generated to evil.example |
| Client sends `Forwarded: proto=http;host=evil.example` | Stripped/overwritten, does not affect backend URLs |
| Client sends `X-Forwarded-Proto: https` on untrusted path | Cannot spoof verified HTTPS status |
| Client sends `X-Forwarded-Port: 443` while public port is 8443 | Spring still receives authoritative 8443 |
| Host has port 8443 while forwarded port says 443 | Edge normalizes/rejects conflicting configuration |
| Direct request to `app.internal:8080` from Internet | Blocked by network boundary |
| `Forwarded` header with multiple unclear hop elements | No arbitrary element selection; policy/normalization enforced |
| Login redirect / OAuth2 callback | `Location` contains canonical external host/port/prefix |
| Set-Cookie after login | Flags and scope match external HTTPS/browser path |
| HSTS on HTTPS | Emitted at configured layer, not controlled by forged client headers |
| CORS preflight from allowed origin | Origin/method/header/credentials policy matches |
| CORS preflight from unknown origin | No erroneous CORS permission granted |
| Browser cookie POST missing CSRF token | Blocked in browser security chain |
| Browser cookie POST + valid CSRF token | Proceeds if authorization/business rules permit |
| Bearer-only API through proxy | No cookie fallback; JWT/scopes verified |
| Path after rewrite | Enters correct Spring Security chain, does not slip into CSRF exemptions |
| IPv6 literal host/port | Parser/URI builder does not truncate authority improperly |

Separate **functional correctness** and **security boundary** into distinct test results. A 302 response may be valid yet point to the wrong domain/port; a 403 status could be authorization or CSRF; an HSTS header might come from the proxy rather than Spring Security.

### 14.2. Manual verification commands in staging

Example to run only against endpoints/staging you are authorized to test:

```bash
# Check whether Location preserves the public scheme/host/port.
curl -k -I 'https://shop.example.test:8443/portal/login'

# Spoof forwarding headers from the CLIENT SIDE outside the edge:
# the response must never redirect to evil.example.
curl -k -I \
  -H 'X-Forwarded-Host: evil.example' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Port: 443' \
  -H 'Forwarded: proto=http;host=evil.example' \
  'https://shop.example.test:8443/portal/login'
```

In staging, prefer valid TLS certificates instead of `-k`; `-k` here only represents test environments lacking a trusted CA, not advice to skip certificate verification in operations. `curl -I` sends HEAD, and routes may respond differently to GET; test real GET/POST requests with appropriate bodies/credentials to evaluate redirects and security filters thoroughly.

**Never run header-spoofing tests against systems you do not own or manage.** These tests are meant to verify proxies operated by your own project.

## 15. Symptom-based diagnosis

| Symptom | Priority hypothesis | Evidence to inspect |
|---|---|---|
| Redirect to `http://app.internal:8080` | Public metadata not applied | Filter/transformer + trusted edge headers |
| Redirect `https://shop.example.test` instead of `:8443` | External port lost | `Forwarded: host` / `X-Forwarded-Port` / URI builder |
| Redirect contains port twice | Manual authority string concatenation or conflicting config | Host vs Forwarded Host/Port |
| HTTP↔HTTPS redirect loop | Backend misunderstands scheme or proxy/requireHttps loops | `proto`, `isSecure`, Location chain |
| OAuth redirect URI mismatch | Scheme/host/port/prefix mismatches IdP | Actual redirect and IdP allowlist |
| Login cookie fails to hold session | Wrong `Secure`/`Path`/`Domain`/`SameSite` | Browser devtools + public Set-Cookie |
| HSTS absent | HTTPS detection or different header owner | HSTS at edge/backend and `isSecure` |
| Unexpected HSTS on HTTP | Header injection/wrong proxy HSTS/env mix-up | TLS entry, proxy route, security config |
| CSP blocks requests after redirect | Redirect changed origin or CSP `connect-src` | Console/CSP reports and Location |
| CORS error despite "right" domain | Different port = different origin, or missing allowlist | `Origin`, preflight, allowed headers |
| Request returns 403 CSRF through proxy | Cookie/token/path/security chain mismatch | Token repository, proxy path, matcher |
| Password reset link points to unknown host | Host/forwarded-host poisoning | Edge sanitize + canonical host |
| Client IP/allowlist wrong | Arbitrary trust of `X-Forwarded-For` | Trusted proxy chain; raw socket IP |
| Unusual path returns 400/403 from firewall | URL encoding after proxy rewrite | `StrictHttpFirewall` logs, request URI |

Short diagnostic workflow:

1. **Record the public URL** the user opens, including scheme, host, port, and path.
2. **Record the TCP source and backend URL** at the final hop; distinguish them from the public URL.
3. **Confirm edge sanitization** and canonical `proto/host/port` injection; never log tokens/cookies.
4. **Inspect how the framework observes** the request in Servlet/WebFlux after forwarding.
5. **Cross-check the response**: Location, Set-Cookie, HSTS, CORS, CSP.
6. **Inspect the security chain** if 401/403/CSRF or route-matching differences appear.
7. **Run negative tests** for host/port spoofing, not just positive tests with valid URLs.

## 16. Comprehensive exercise

A service has public entry:

```text
https://identity.example.test:9443/auth/
```

Nginx at the edge forwards HTTP to `identity-svc:8080`, while the backend produces `Location: https://identity.example.test/login`. The OAuth2 provider rejects the callback and the frontend team reports CORS errors. A developer proposes:

```text
(1) csrf.disable() application-wide
(2) allowedOrigins("*")
(3) read client-sent X-Forwarded-Host and manually append ":9443"
```

### Questions

1. Why is redirecting to `https://identity.example.test/login` still wrong?
2. Which scheme/host/port metadata must be supplied to Spring?
3. Can `Host` directly from the client be used to build the callback?
4. Where are proposals (1), (2), and (3) flawed?
5. What minimum test suite is required before deployment?

### Answer analysis

1. The public URL uses **port 9443** and prefix `/auth`; the redirect drops both the port and potentially the prefix. Having the right `https` scheme is not enough.
2. The trusted proxy must supply the corresponding external origin: `proto=https`, `host=identity.example.test`, and `port=9443` (or `Forwarded: proto=https;host="identity.example.test:9443"`). The prefix must be handled consistently if the proxy strips `/auth`.
3. No. Client Host/Forwarded headers can be spoofed; the edge must allowlist hosts and sanitize metadata before Spring uses it. For OAuth callbacks, an explicit canonical base URL can be used.
4. `csrf.disable()` does not fix redirects and lowers browser session protection. `allowedOrigins("*")` does not fix the port and is incompatible with credentialed requests without proper policy. Manually appending `:9443` easily duplicates ports and still trusts spoofable input.
5. Tests for public scheme/host/port/prefix, 302 Location, callback URI with IdP, `Secure`/`SameSite`/`Path` cookies, CORS preflight from the exact origin/port, cookie CSRF POST with missing/valid tokens, and negative Host/Forwarded/X-Forwarded-Host/Port spoofing through the edge.

**Lesson learned:** External URL errors and CSRF/CORS errors can appear together behind a proxy, but **never fix an origin mismatch by disabling another security layer**.

## 17. Review checklist

- [ ] External scheme, host, **port**, prefix, and backend socket are documented separately.
- [ ] Origin (`scheme+host+port`) is distinguished from base URLs containing a path prefix.
- [ ] Custom HTTPS ports `8443`/`9443` are not lost in redirects or OAuth callbacks.
- [ ] Ports are never manually concatenated onto a Host already containing a port; URI builders/framework APIs handle authority.
- [ ] `Host`/`:authority` is understood as the request target, not the caller Origin.
- [ ] Standard `Forwarded` is distinguished from `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-Port`.
- [ ] Standard and X-* headers are not emitted with conflicting scheme/host/port information.
- [ ] An authoritative hop is defined when multiple proxies and multiple forwarded elements exist.
- [ ] The edge allowlists public hosts and strips/overwrites spoofed Host/Forwarded from clients.
- [ ] The backend is not exposed directly to untrusted Internet sources.
- [ ] Unverified `X-Forwarded-For` or `X-Real-IP` is never used as authorization proof.
- [ ] Spring Boot intentionally chooses `none`/`framework`/`native`; duplicate transformers are avoided.
- [ ] Servlet `ForwardedHeaderFilter` or native container handling is tested with the public port.
- [ ] WebFlux `ForwardedHeaderTransformer` is tested with external URI and port.
- [ ] `Forwarded: host` with port, IPv6, and conflicting host/port are tested where applicable.
- [ ] Login redirects, logout, OAuth2/OIDC callbacks, and absolute links do not leak internal hostnames/ports.
- [ ] Session cookies carry `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` matching public policy.
- [ ] HSTS and CSP are verified on public responses per the designed layer of ownership.
- [ ] CORS allowlist relies on **caller Origin**, including port; external Host is never used as a dynamic allowlist.
- [ ] CSRF continues protecting unsafe browser requests using ambient cookie credentials.
- [ ] Security chains/matchers are tested against actual paths after proxy rewrite and prefix handling.
- [ ] Integration tests **through a real proxy** prove header spoofing is blocked, not just MockMvc/WebTestClient.
- [ ] Tests cover both default and non-default ports, plus path prefixes when used by infrastructure.
- [ ] Troubleshooting logs omit secrets, access tokens, and session cookies.
- [ ] Redirect/CORS errors are never resolved by disabling CSRF, firewalls, or HTTPS enforcement.

**Remember:** **`Host` describes the HTTP request target, `Forwarded` and `X-Forwarded-*` can restore the public scheme/host/port, while `Origin` describes the web source sending the request.** The external origin must be established from a **proxy verified by an infrastructure boundary**, not from arbitrary client headers. Never overlook **external ports**: a single redirect missing `:8443` can break login, OAuth2, cookies, or CORS. Test both Servlet and Reactive in both directions: restoring valid URLs and rejecting spoofed metadata.
