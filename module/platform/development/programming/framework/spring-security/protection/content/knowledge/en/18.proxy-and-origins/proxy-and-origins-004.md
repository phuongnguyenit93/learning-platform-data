# Stripping spoofed headers before forwarding into the application

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — protecting HTTP and browsers with Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions, for both Servlet and Reactive.  
> **Focus:** With reverse proxies, CDNs, load balancers, or ingress, you must **strip or overwrite headers self-declared by untrusted clients** before Spring Boot consumes `Forwarded`, `X-Forwarded-*`, `Host`, and routing metadata. Never use Spring's forwarded-header filters as a substitute for an infrastructure trust boundary.

## 1. Learning outcomes

After this lesson, learners can:

1. Show why any client can spoof `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, and `X-Forwarded-Prefix`.
2. Distinguish accurately among **strip**, **overwrite**, and **append**; know which operation belongs at the Internet edge and which should only happen between trusted proxies.
3. Design a sanitization contract across browser → CDN → LB → ingress → Spring, specifying **who may set which metadata**, multi-hop handling, and blocking edge-bypass connections.
4. Write illustrative reverse-proxy configs for public HTTP/HTTPS, host allowlisting, canonical forwarded scheme/host/port/prefix, and controlled client IP.
5. Understand that `ForwardedHeaderFilter` (Servlet), `ForwardedHeaderTransformer` (WebFlux), and native forwarding are **data processors**, not mechanisms that verify sender authenticity.
6. Analyze how spoofed headers impact password-reset links, OAuth callbacks, HTTPS redirects, HSTS, cookies/sessions, CORS, CSRF, HTTP firewalls, IP-based authorization, and logging.
7. Test both **valid paths** and **spoofing attack paths** through a real proxy, distinguishing edge tests from MockMvc/WebTestClient tests.
8. Build checklists and safe change processes when upgrading proxies, adding CDNs, or altering deployment architecture.

**Principle:** Metadata from `Forwarded`/`X-Forwarded-*` must be the **verified output of a trusted proxy**, not a copy of headers sent by Internet clients.

## 2. An attack begins with a very ordinary HTTP header

Suppose the app is at `http://spring.internal:8080` and clients access `https://portal.example.test`. The edge knows the public hostname and HTTPS, and forwards to the backend:

```http
GET /account HTTP/1.1
Host: spring.internal:8080
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 443
X-Forwarded-For: 198.51.100.24
```

When the edge itself creates these values from a controlled connection, Spring can use them to build public URLs, redirects, or request-source logs.

Yet any HTTP client can also try sending:

```http
GET /forgot-password HTTP/1.1
Host: portal.example.test
Forwarded: proto=https;host=attacker.example
X-Forwarded-Host: attacker.example
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
```

If the edge merely **forwards** these headers, the backend cannot tell which part the edge verified and which part the client injected. Consequences can include:

- Password reset links generated pointing to an attacker-controlled host.
- Internet requests logged as `127.0.0.1`, affecting IP allowlists or rate limiting.
- The application treating the request as HTTPS even though TLS was never verified at a trusted point.
- Misbehaving redirects, OAuth2/OIDC callbacks, cookies, HSTS, or origin checks.
- Security matchers mis-scoping when prefix/path rewrites differ from expectations.

**Having a header present is not a vulnerability by itself.** A vulnerability occurs when a privileged component **trusts or reflects** an unsanitized value.

### 2.1. Right and wrong paths

```mermaid
flowchart TD
    U["Internet client (untrusted)\nForwarded: host=attacker.example"] --> E["Trusted edge"]
    E --> Q{"Does edge sanitize headers?"}
    Q -- "Yes" --> S["Strip incoming forwarding metadata"]
    S --> N["Set authoritative values\nhost=portal.example.test; proto=https"]
    N --> B["Backend accepts requests only from trusted proxies"]
    B --> F["Spring consumes normalized metadata"]
    Q -- "No" --> R["Keep client-declared values"]
    R --> X["Spring risks trusting spoofed headers"]
    U -. "Direct bypass must be blocked" .-> B
```

The goal is not to block every request containing `X-Forwarded-*`, but to ensure **headers reaching the app contain only what the architecture permits trusting**.

## 3. Define the trust boundary first

### 3.1. What do the client, proxy, and app trust?

| Point on the path | Can prove | Must not assume |
|---|---|---|
| Internet client | Sends HTTP request; chooses arbitrary headers | Cannot self-certify internal IP, HTTPS, or valid hostname |
| Internet edge | Peer IP to edge, TLS connection, SNI/vhost, and applied ingress rules | Must not automatically trust client-sent forwarding headers |
| Intermediate CDN/LB | Peer matches trusted upstream IP/identity, metadata per previous-hop contract | Do not trust every request solely for coming from a private network |
| Ingress near Spring | Permitted proxy address/identity, ingress routes and rewrites | Do not treat every XFF/Forwarded as truth if paths exist outside the trusted chain |
| Spring backend | Socket peer, headers passing through layers, and request attributes post-transformer | Does not verify header authenticity from header names alone |

The trusted proxy set must be configured using **controlled network addresses/service identities**. `10.0.0.0/8` or `127.0.0.1` inside a header does not prove the request is trustworthy. In Kubernetes, another pod on the internal network can also send forged HTTP requests.

### 3.2. Three mandatory defense layers

1. **Edge ingress layer:** Validate host/SNI/listener, strip Internet-declared forwarding data, attach verified public metadata.
2. **Backend connection layer:** Allow connections only from authorized proxies (firewalls, security groups, NetworkPolicies, service identity/mTLS, or equivalent policies).
3. **Spring processing layer:** Pick exactly one strategy to read trusted metadata; never use raw headers for authentication/authorization, and keep CSRF/CORS/security headers active.

Missing any layer breaks the contract. A perfect edge helps nothing if the backend is directly exposed; conversely, blocking direct backend access still leaves risk if the edge forwards client-declared headers verbatim.

## 4. Inventory of headers to control

It is not just `X-Forwarded-For`. When auditing, inspect **every header actually consumed by proxies, containers, frameworks, or custom filters**.

| Header/source | Common role | Risk when echoed verbatim |
|---|---|---|
| `Forwarded` | `for`, `by`, `proto`, `host` per RFC 7239 | Spoofed host/proto/IP; conflicting multi-element chains |
| `X-Forwarded-For` | IP chain across proxies | Spoofed loopback/internal IP, rate-limit or audit bypass |
| `X-Real-IP` | Client IP per specific proxy | IP spoofing if edge trusts incoming header |
| `X-Forwarded-Proto` | Public `http`/`https` | Broken HTTPS detection, HSTS, and redirects |
| `X-Forwarded-Host` | External host or authority | Host poisoning, poisoned reset links/callbacks |
| `X-Forwarded-Port` | Public port | Wrong origin or redirect to unauthorized port |
| `X-Forwarded-Prefix` | URL prefix stripped by reverse proxy | Wrong redirects/paths, hitting wrong matchers |
| `X-Forwarded-Ssl`, `Front-End-Https`, `X-Url-Scheme` | Vendor/custom scheme variants | Custom filters may trust an off-policy signal path |
| `X-Forwarded-Server` | Proxy server information | Server identity leakage/confusion when misused |
| `Host`, HTTP/2 `:authority` | HTTP request target | Header/authority poisoning if vhost does not validate |
| `X-Original-URL`, `X-Rewrite-URL` | Routing headers used by some proxies/frameworks | Dangerous path override if app/infra honors them |
| PROXY protocol (L4, if used) | Peer IP/port signaled by L4 proxy | Dangerous if listener accepts PROXY protocol from untrusted clients |

**Not all headers above are handled by Spring Boot/Spring Security by default.** Vendor-specific headers are listed to prompt auditing your **actual stack**, especially custom code. Never "enable support" for an unused header just for integration convenience.

### 4.1. `Host` differs from forwarding headers

`Host` or HTTP/2 `:authority` is **request target** metadata sent by the client to the edge. It cannot simply be stripped entirely because HTTP routing relies on it; instead:

1. Edge validates Host/SNI/port against vhosts or an approved domain list.
2. Unlisted hosts are rejected or routed to a default deny route.
3. Proxy sets `Host` and `X-Forwarded-Host` **from the verified vhost**, not from another untrusted header.
4. Backend uses a canonical base URL or verified tenant-host mapping for sensitive URLs.

A Host header can route validly yet remain malicious if the app builds absolute URLs from arbitrary hosts. Therefore, **domain validation + canonical URLs** are complementary defenses.

### 4.2. `Origin` has a different responsibility

`Origin` describes the web source initiating the request under the browser model, whereas `Forwarded: host`/`X-Forwarded-Host` describes the target host reported by the proxy. CORS relies on **caller origin**, not using the target host as a dynamic allowlist.

Never strip `Origin` as a "spoofed forwarded header" if the application needs CORS/Origin validation. Browsers set `Origin` per browser rules, though non-browser clients can set it arbitrarily; `Origin` is not an authentication factor. CSRF protection for cookie-authenticated requests remains required per threat model.

## 5. Strip, overwrite, and append: fundamentally different

### 5.1. Strip — remove untrusted input values

Example received by edge:

```http
Forwarded: proto=https;host=attacker.example
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: http
X-Forwarded-Host: attacker.example
```

After stripping, these values are **no longer passed as-is** upstream. The edge can drop `Forwarded` completely and emit a fresh `X-Forwarded-*` set, or build a fresh `Forwarded` per policy.

Stripping is especially critical at the **first trusted point** receiving Internet connections. If you do not trust the client, do not preserve client-supplied XFF prefixes hoping downstream knows which part is forged.

### 5.2. Overwrite — replace with edge-verified facts

Example for a direct TLS edge serving `portal.example.test` on port 443:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 443
X-Forwarded-For: 198.51.100.24
```

The values come from the **verified TLS listener/vhost and remote socket peer**, not from `$http_x_forwarded_proto` or `$http_x_forwarded_host`.

For `X-Forwarded-Prefix`, the edge must derive it from defined routing/mapping rules, such as `/app`, not from a client-chosen header.

### 5.3. Append — use only with a clear trusted chain

Some proxies append IPs to `X-Forwarded-For`. That can be valid **after the first point sanitized input** and each subsequent hop accepts traffic only from trusted proxies.

Controlled example:

```text
Browser 198.51.100.24
  -> Edge sets XFF: 198.51.100.24
  -> Trusted ingress appends: 198.51.100.24, 10.0.1.4
  -> Spring receives connection from ingress 10.0.2.9
```

Conversely, if an Internet edge appends onto a client value:

```http
X-Forwarded-For: 127.0.0.1, 198.51.100.24
```

then `127.0.0.1` can still fool code taking the "first IP".

**Do not conclude every append is wrong.** What is wrong is appending **without an initial boundary** or reading XFF **without evaluating trusted hops**.

### 5.4. Per-hop decision table

| Case | Action |
|---|---|
| Internet → edge | Strip untrusted forwarding headers, emit authoritative values |
| Client sends unknown `Host` | Reject/route to deny vhost; never echo unknown host |
| Edge → trusted ingress | Pass verified metadata, append only if multi-hop contract requires |
| Non-trusted-CDN source hits LB | Grant no trust to forwarded metadata; preferably reject that path |
| Ingress receives conflicting `Forwarded` and `X-*` | Normalize/reject per policy; never leave Spring to parser guesswork |
| Backend receives direct Internet request | Blocked at network layer or service-identity auth before metadata handling |
| App needs no forwarded metadata | Do not apply; strip/remove-only in appropriate pipeline |

## 6. A classic X-Forwarded-For spoofing case

Suppose the backend has flawed admin access control logic:

```java
// ANTI-PATTERN: never use raw header data to grant privileges.
String claimed = request.getHeader("X-Forwarded-For");
boolean local = claimed != null && claimed.startsWith("127.0.0.1");
if (local) {
    runAdministrativeAction();
}
```

A client can send:

```http
POST /admin/rebuild HTTP/1.1
Host: portal.example.test
X-Forwarded-For: 127.0.0.1
```

If the edge does not strip XFF, the request may be classified as local. The flaw is not merely a wrong IP value; the system handed **business privileges** to an untrusted HTTP header string.

The fix has two levels:

- **Data source:** Let the proxy/container resolve the effective IP via trusted-proxy policy; never parse XFF ad hoc in controllers.
- **Business authorization:** Use Spring Security authentication, `hasAuthority(...)`/`hasRole(...)`, mTLS, or proper authorization; IP allowlists are only supplemental after IP verification.

Even a real IP can represent NAT/VPN or shared users. Never treat an IP as a principal.

### 6.1. Trusted-hop client IP resolution model

A standard mental model:

1. Start from the TCP peer IP **actually connected** to the IP-resolving layer.
2. If the peer is not in the trusted proxy set, **distrust** its XFF chain.
3. If the peer is trusted, inspect reported addresses per syntax and infrastructure hop rules.
4. Walk from backend-adjacent hops toward the client, skipping hops **verified** as trusted.
5. The nearest untrusted address can serve as the reported source for audit/rate limiting, yet never as user identity.
6. If data is missing, malformed, or mismatches topology, never elevate privileges based on IP.

This is **not an invitation to write a custom Java parser**. Use edge or servlet container trusted-proxy/real-IP configuration suited to your version/deployment. With RFC `Forwarded`, quoted-strings, IPv6, and obfuscated tokens make homegrown parsers even more error-prone.

## 7. Conflicts that regex cannot solve

### 7.1. Two conflicting header families

```http
Forwarded: proto=https;host=portal.example.test
X-Forwarded-Proto: http
X-Forwarded-Host: attacker.example
```

If the gateway honors `Forwarded` while Spring/container prioritizes `X-Forwarded-Host`, two layers interpret the request differently. This is a **parser differential** risk.

The solution is designing **one authoritative source at the proxy**, removing unused fields or normalizing them into agreement. Never leave each controller choosing whichever header it "prefers".

### 7.2. Duplicate, mixed-case, and multi-value headers

HTTP header names are case-insensitive. A client may try:

```http
X-Forwarded-Host: portal.example.test
x-forwarded-host: attacker.example
X-Forwarded-Proto: https, http
```

Components may fold or process duplicates differently. Sanitization must rely on **HTTP parsers and proxy configuration**, not regex matching exact `X-Forwarded-Host` casing in a log string.

Write negative tests for duplicate/multi-value headers if infrastructure allows such requests. The safe default is **stripping or normalizing at the edge** before passing to the application.

### 7.3. IPv6, ports, and syntactically valid hosts

`Forwarded` may contain an IPv6 literal host:

```http
Forwarded: proto=https;host="[2001:db8::20]:8443"
```

Never split strings on `:` to extract ports; IPv6 addresses contain multiple colons. For multi-tenant public hosts, validate **approved hostnames/authorities against an allowlist**, rather than accepting any syntactically valid URI string.

### 7.4. Invalid or unusual values

When headers contain odd delimiters, `for=unknown`, obfuscated tokens, invalid ports, empty hostnames, or unexpected multi-hop chains, do not try to "clean" them and treat the result as trusted. Per policy, **reject the request at the edge** or drop the header and fall back to verified canonical data.

HTTP libraries/parsers typically block raw CR/LF in headers; nevertheless, test front-door configs against request smuggling/parser normalization mismatches across proxies when multiple HTTP parsers exist. That is an additional risk class, **not synonymous** with CSRF or Host poisoning.

## 8. Illustrative Nginx config: direct HTTPS edge

Explicit assumptions:

- Nginx is the **final edge directly receiving Internet connections**, not behind a CDN/LB.
- Single public hostname `portal.example.test` on HTTPS port 443.
- Backend `spring.internal:8080` is reachable only from Nginx/trusted network.
- Public `/app/**` is rewritten to backend `/**`.
- TLS certificates, unknown-Host rejection, timeouts, origin protection, and rate limiting are managed in infra; this snippet focuses on sanitizing forwarding metadata.

```nginx
server {
    listen 443 ssl;
    server_name portal.example.test;

    # TLS certificates and a default vhost rejecting unknown Hosts
    # must be configured separately in production infrastructure.

    location /app/ {
        # /app/orders -> /orders upstream.
        proxy_pass http://spring.internal:8080/;

        # Public host decided by the controlled vhost.
        proxy_set_header Host portal.example.test;

        # Do not forward forged client RFC Forwarded headers.
        # Nginx omits the upstream header when set to an empty string.
        proxy_set_header Forwarded "";

        # Authoritative public metadata generated fresh.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-Prefix /app;

        # Direct edge: TCP peer is the client.
        # OVERWRITE incoming XFF; do not append forged prefixes.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;

        # Strip variants only after confirming the stack
        # does not need them and downstream could read them.
        proxy_set_header X-Forwarded-Ssl "";
        proxy_set_header X-Url-Scheme "";
        proxy_set_header Front-End-Https "";
        proxy_set_header X-Forwarded-Server "";
    }
}
```

### 8.1. What does this configuration protect?

- `X-Forwarded-Host`/`Proto`/`Port`/`Prefix` do not read `$http_x_forwarded_*` values that clients can forge.
- `X-Forwarded-For`/`X-Real-IP` ignore client-declared values; they use the peer IP seen by Nginx in the **direct-edge model**.
- Client-sent `Forwarded` is stripped before Spring interprets it.
- `Host` sent to the backend comes from the controlled public vhost.
- Unneeded header variants are cleared, reducing the chance of custom libraries following an alternate signal path.

**Limitation:** This is not a complete production Nginx configuration. A single `server_name` alone does not guarantee unknown Hosts are always blocked: a default server/vhost deny policy is required, including for HTTP/2 `:authority`. Network policies blocking direct-origin access are also outside this snippet.

### 8.2. Why `proxy_set_header Forwarded "";` needs an inventory alongside it

Nginx forwards request headers **not explicitly overwritten** by default. Stripping `Forwarded` is necessary if Spring/container prioritizes the RFC header. Yet if a library also reads `X-Original-URL` or `X-Forwarded-Ssl`, stripping only common headers is still insufficient.

Audit both application and infrastructure:

- Does a front proxy emit vendor-specific headers?
- Which header names does the container/native valve read?
- Do custom authentication/authorization filters read any headers directly?
- Does an API gateway use `X-Original-URL` or path overrides?
- Is TCP-layer PROXY protocol enabled, and can untrusted networks reach that listener?

Never strip `Origin`/`Authorization` or business headers indiscriminately under the banner of "sanitizing forwarding"; target **the exact metadata headers that could be mistakenly trusted**.

### 8.3. Two dangerous anti-patterns

```nginx
# ANTI-PATTERN 1: echoing client-declared values.
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;

# ANTI-PATTERN 2: at an Internet edge without cleaning XFF first.
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

`$proxy_add_x_forwarded_for` is not always dangerous: it can be right at a **trusted internal hop** after incoming XFF was canonicalized. The problem in the example is a direct edge leaving client-written entries at the start of the chain for the backend to misuse.

### 8.4. When public HTTPS runs on a custom port

If the public URL is `https://portal.example.test:8443/app`, adjust consistently:

```nginx
listen 8443 ssl;
proxy_set_header Host portal.example.test:8443;
proxy_set_header X-Forwarded-Host portal.example.test;
proxy_set_header X-Forwarded-Port 8443;
proxy_set_header X-Forwarded-Proto https;
```

This is an **illustrative config fragment** that belongs inside the proper `server` vhost. Never let `Forwarded: host` and `X-Forwarded-Port` conflict; never manually append ports onto a host that already includes one. Test absolute `Location`, OAuth2 redirect URIs, and origins with port 8443.

## 9. CDN → LB → ingress: never sanitize at the wrong layer

In a multi-hop chain:

```text
Browser
  -> CDN HTTPS edge
  -> Cloud load balancer
  -> Ingress
  -> Spring Boot
```

There are two separate decisions:

1. **Who verifies the public request?** Usually the CDN/first edge facing the Internet, holding real TLS, host, and peer IP.
2. **Who is allowed to forward that metadata to Spring?** Only downstream hops connected from trusted upstreams under a preservation/normalization contract.

### 9.1. Sample contract between hops

| Hop | Allowed sources | Metadata handling |
|---|---|---|
| CDN edge | Internet | Strip all untrusted incoming forwarding metadata; set verified public proto/host/port/client IP |
| LB | Permitted CDN ranges or service identities only | Trust CDN metadata per contract; reject sources outside trusted upstreams |
| Ingress | Verified LB only | Preserve or normalize authoritative metadata; never overwrite public HTTPS to HTTP due to internal hop |
| Spring | Ingress/service identity only | Use one framework/native strategy to interpret; never read raw headers for privilege grants |

**Never** configure a load balancer to accept both CDN traffic **and** direct Internet traffic while trusting the same forwarded headers from both. If multiple entry paths exist, enforce distinct source classification and trust levels.

### 9.2. The `X-Forwarded-Proto` overwrite trap

Browser → CDN uses HTTPS; CDN → LB and LB → ingress use internal HTTP. Ingress must not automatically treat "HTTP on the last hop" as public scheme `http` when trusted-edge metadata confirmed `https`.

Yet if a request does **not** come from a trusted upstream, ingress must also refuse a caller-supplied `X-Forwarded-Proto=https`. Hence there is no one-size-fits-all rule like "always keep old header" or "always overwrite with last-hop scheme". Behavior must bind to **trusted connection source**.

### 9.3. The IP trap when adding a CDN

In a direct-edge Nginx setup, `$remote_addr` is the client peer. When a CDN is added, `$remote_addr` becomes the CDN IP. Recovering the user IP requires configuring the CDN's specific real-IP/trusted-proxy mechanism using up-to-date IP ranges and a CDN-guaranteed header.

If the CDN uses a proprietary client-IP header, **never accept that value if requests can bypass the CDN**. Infrastructure must block direct access and explicitly designate the authoritative header for the new topology.

### 9.4. Changing topology is a security change

Adding Cloudflare/CDN, swapping ingress controllers, switching L4 → L7 load balancers, enabling a service mesh, or moving TLS termination can all alter:

- The meaning and length of `X-Forwarded-For`.
- The authoritative source for `proto/host/port`.
- Standard `Forwarded` vs. `X-Forwarded-*` behavior.
- Path rewrites/`X-Forwarded-Prefix` and what Spring Security matchers see.
- Source IPs/identities permitted to reach the backend.

Therefore, **re-run trust boundary regression tests** whenever infrastructure changes, even if Java controllers are untouched.

## 10. Spring MVC/Servlet: read forwarded headers only after sanitization

Spring Boot can use:

```yaml
# Enable only when infrastructure blocks direct-origin access
# and trusted proxies sanitize incoming headers.
server:
  forward-headers-strategy: framework
```

Strategies supported by Spring Boot typically include `none`, `framework`, and `native`; exact behavior depends on Boot/container versions and deployment configuration.

### 10.1. `ForwardedHeaderFilter`

If the application manages the Servlet filter manually instead of letting Boot register it:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.filter.ForwardedHeaderFilter;

@Bean
ForwardedHeaderFilter forwardedHeaderFilter() {
    return new ForwardedHeaderFilter();
}
```

The filter exposes forwarded scheme/host/port to Servlet APIs and adjusts certain redirect behaviors. **It does not verify proxy IP trustworthiness.** If clients can send spoofed metadata to the filter, the filter will still interpret it.

If Boot already registered `ForwardedHeaderFilter` via `framework`, do not add a second redundant filter. Likewise, do not layer native rewriting and framework rewriting together without explicit planning and testing.

### 10.2. Remove-only mode

If the intent is **not to trust forwarded headers** inside the application, a defense-in-depth option is:

```java
ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
filter.setRemoveOnly(true);
```

In this mode, the filter strips forwarded headers per its behavior without using them to alter scheme/host/port. Do **not** expect `request.getServerName()` to become the public hostname in remove-only mode. The application can use a fixed canonical base URL when generating public links.

**Ordering limitation:** If Tomcat/native valves or an earlier proxy already turned spoofed headers into request attributes, placing `removeOnly` afterward cannot "turn back time" to re-verify the source. **Earliest protection belongs at the edge**, ahead of any trusted consumer.

### 10.3. Native containers and trusted proxy lists

Tomcat offers mechanisms like `RemoteIpValve` to interpret forwarded client IP/protocol. When using `server.forward-headers-strategy=native`, inspect exactly which proxies/hops the container trusts. Never assume "native = safe" if proxy CIDRs are too broad or Internet requests hit the backend directly.

Native configurations must be tested against the real topology: single proxy, multi-hop, changing CDN IPs, unusual request paths, and spoofed headers from untrusted sources.

### 10.4. Do not patch the trust boundary with a late custom servlet filter

A homegrown filter:

```java
// ANTI-PATTERN thinking: stripping X-Forwarded-For in a controller/filter
// after the container already parsed and trusted remoteIp.
String rawXff = request.getHeader("X-Forwarded-For");
```

solves nothing if an earlier component already used XFF to populate `getRemoteAddr()` or redirects. Moreover, in Java Servlet, `HttpServletRequest` lacks a universal "delete arbitrary headers" API without proper wrappers/filters.

Processing order and scope must be defined by architecture; **never build security around expecting every controller to remember to strip a few headers**.

## 11. WebFlux/Reactive: `ForwardedHeaderTransformer` is not a trusted-proxy validator

Spring WebFlux provides `ForwardedHeaderTransformer`. When Boot configures `server.forward-headers-strategy=framework`, the corresponding stack registers this forwarding handler.

When creating the bean manually without auto-configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    return new ForwardedHeaderTransformer();
}
```

The transformer can change the URI returned by `ServerHttpRequest.getURI()` based on forwarding metadata. However, it **does not ask whether the request arrived from an approved CDN CIDR** before trusting the information.

To strip headers only:

```java
ForwardedHeaderTransformer transformer =
    new ForwardedHeaderTransformer();
transformer.setRemoveOnly(true);
```

Same semantics as Servlet: strips metadata before downstream code uses it, **does not restore the external URL**. To achieve both accurate public URLs and anti-spoofing, sanitize at the trusted edge and let the transformer read **authoritative values**.

### 11.1. Distinguishing request URI from authentication

A WebFlux handler can read:

```java
import java.net.URI;
import org.springframework.web.server.ServerWebExchange;

static URI requestUri(ServerWebExchange exchange) {
    return exchange.getRequest().getURI();
}
```

This URI reflects pipeline transformations, not proof that the user is authenticated or truly connected over TLS if upstream metadata before the transformer is untrusted.

Spring Security's `SecurityWebFilterChain` still enforces authentication/authorization. Browsers using cookies still require `CsrfWebFilter`; bearer-only APIs can disable CSRF in a dedicated chain if there is **no** cookie fallback.

### 11.2. Protecting body/path/headers in Reactive

WebFlux does not use the Servlet API, yet proxy sanitization rules remain identical. Never feed raw forwarding headers directly into reactive `SecurityWebFilterChain` matchers to grant privileges; if routing by host/tenant, validate hosts at the edge and verify mappings inside the application.

When a reverse proxy rewrites `/app/**` to `/**`, test the exact path observed by matchers and canonicalized `X-Forwarded-Prefix`; never assume the transformer alters authorization matchers identically across versions/frameworks.

## 12. When a spoofed header causes real security impact

### 12.1. Password reset/activation links

Applications build absolute URLs from `getServerName()` or forwarded host. If an attacker forces the host to become `attacker.example`, emails sent to users may contain links pointing to the wrong domain, leaking reset tokens when tokens are embedded in URLs.

**Defense:** Edge Host allowlisting, strip/overwrite forwarded host, prefer explicit canonical base URLs or verified tenant domain mappings. Negative tests must assert **the generated URL**, not just 200/302 statuses.

### 12.2. OAuth2/OIDC redirect URI

Login flows often construct `{baseUrl}` from scheme/host/port/prefix. A spoofed `X-Forwarded-Proto` or wrong host causes redirect URIs to mismatch the IdP or point to an unintended origin.

Never widen redirect URI allowlists arbitrarily to "rescue" broken proxy configs. Preserve `state`/`nonce` and OAuth2/OIDC redirect policies alongside fixing the forwarding trust boundary.

### 12.3. HTTP vs. HTTPS, HSTS, and redirect loops

If public HTTPS terminates at the LB while Spring sees internal HTTP, HTTP redirects or missing Spring Security HSTS can result. Conversely, trusting client-injected `X-Forwarded-Proto=https` tricks the application into treating plain requests as HTTPS.

The fix is **not** disabling HTTPS enforcement or HSTS. Ensure the edge verifies public TLS, emits authoritative `proto`, the backend trusts only edge traffic, and public responses are tested.

### 12.4. Cookies/sessions and `Secure`/`SameSite`

Login cookies with `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` must align with the public URL and browser semantics. Wrong scheme/prefix can stop cookies from being sent, cause "lost" sessions, or trigger erratic login/logout behavior.

`HttpOnly` and `SameSite` **do not replace CSRF tokens** when servers accept ambient credentials. Cookies are not TCP-port-scoped like origins, yet redirecting to a different port can still break application flows, CORS, or origin-sensitive logic.

### 12.5. IP allowlists, rate limits, and audits

If spoofed `X-Forwarded-For` is treated as real IP:

- Outsiders can bypass IP restrictions.
- Rate limits track forged IPs, enabling abuse while impacting other users.
- Audit trails lose integrity.
- Detection tools misclassify attack sources.

The fix is trusting IPs from a trusted proxy chain and never relying on IP alone for business privileges. Logs should separate `tcp_peer_ip`, `effective_client_ip`, and policy source (where needed and permitted by data policy), without storing secrets.

### 12.6. CORS and CSRF are separate mechanisms

CORS inspects caller `Origin`, not inferring allowlists from `X-Forwarded-Host`. CORS for scripts does not prevent cross-site form POSTs, because browsers can submit requests without JavaScript reading responses.

With browser sessions or JWT cookies, unsafe methods still require CSRF per policy. Changing reverse proxies or stripping spoofed forwarded headers does not magically enable CSRF; maintain proper `SecurityFilterChain`/`SecurityWebFilterChain` and CSRF matchers.

### 12.7. HTTP firewall does not do the edge's job

`StrictHttpFirewall` on Servlet can reject malformed paths/methods/encodings. It does not validate `X-Forwarded-Host` values or proxy CIDR sets. A syntactically valid URL carrying a malicious forwarded host still requires edge sanitization.

Conversely, the firewall may block URLs mangled by an unusual proxy rewrite; diagnose the cause of 400/403 rather than loosening the firewall past unsafe paths.

## 13. Testing model: separating three layers of evidence

A proper test suite must prove:

| Layer | Question | Tools/tests |
|---|---|---|
| **A. Edge sanitization** | Are client-spoofed headers blocked/overwritten before upstream? | HTTP requests through staging Nginx/CDN/LB, safely inspecting forwarded metadata |
| **B. Network boundary** | Can clients bypass the edge and talk directly to Spring? | Network policy/security group validation, direct-origin negative test |
| **C. Spring behavior** | Given trusted metadata, do Servlet/WebFlux resolve public URLs and run security chains? | MockMvc/WebTestClient and integration tests with filters |

**Mistake to avoid:** A `MockMvc` test setting `X-Forwarded-Host: attacker.example` and seeing Spring transform the host **does not prove the proxy is safe**. It only proves Spring will trust the header if it reaches Spring—which is exactly why layers A and B are critical.

### 13.1. Positive/negative test matrix

| Request/condition | Expectation |
|---|---|
| Public HTTPS via edge, no forged headers | Redirects/URIs use public scheme/host/port |
| Public host not in allowlist | Edge rejects / deny vhost |
| Client spoofs `X-Forwarded-Host: attacker.example` | Backend/Location/links never contain forged host |
| Client spoofs `Forwarded: host=attacker.example` | RFC header stripped or replaced with authoritative metadata |
| Client spoofs `X-Forwarded-Proto: http` via HTTPS edge | Spring still sees public HTTPS |
| Client spoofs `X-Forwarded-Port: 8080` | Redirects still use real public port |
| Client spoofs `X-Forwarded-Prefix: /admin` | URL/routing ignores forged prefix |
| Client spoofs `X-Forwarded-For: 127.0.0.1` | Not treated as loopback/admin IP |
| Client spoofs `X-Real-IP: 10.0.0.1` | Does not replace verified IP |
| Client sends conflicting `Forwarded` and `X-*` | Edge drops/normalizes/rejects per policy |
| Duplicate/mixed-case/multi-value headers | Creates no alternate bypass path |
| Direct request to origin from external network | Blocked by network controls |
| Valid multi-hop CDN/LB | IP/proto/host/port resolved per trust contract |
| Non-CDN source calling LB | Denied same forwarding-metadata trust |
| Browser cookie POST without CSRF token | Rejected by Spring Security, no data mutation |
| Browser POST with valid token and permissions | Handler executes business logic |
| Bearer-only API with valid session cookie only | Rejected; no cookie fallback authentication |
| Webhook bad signature with valid session cookie | Rejected by verifier, no side effects |
| CORS preflight non-allowlisted origin | No CORS permission granted outside policy |
| OAuth callback/reset links over HTTPS | Exact canonical external origin, no internal host leak |
| HSTS/CSP/security headers | Matches policy, unaffected by forged forwarded values |

A lone 200, 302, 400, or 403 status is insufficient: inspect **Location, Set-Cookie, origin, post-proxy metadata, rejecting filter, and side effects**.

## 14. Testing directly through the staging proxy

The commands below are strictly for **infrastructure owned and authorized for testing by your project**.

### 14.1. Positive test: normal public URL

```bash
curl -i 'https://portal.example.test/app/login'
```

Inspect `Location` on redirects, HSTS values, and cookies per policy, verifying no backend hostname leaks.

### 14.2. Negative test: spoofing forwarding headers from the client side

```bash
curl -i \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=attacker.example' \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Real-IP: 127.0.0.1' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 8080' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test/app/login'
```

If policy is **overwrite**, the backend must still receive the valid public scheme/host/port/prefix; if policy is **reject suspicious requests**, a rejection response is also valid. Never allow attacker values to govern redirects, IP allowlists, or privilege bypasses.

Additional checks:

```bash
# Conflicting standard and X-* headers.
curl -i \
  -H 'Forwarded: proto=https;host=attacker.example' \
  -H 'X-Forwarded-Host: portal.example.test' \
  'https://portal.example.test/app/login'

# Multi-value XFF with leading loopback element.
curl -i \
  -H 'X-Forwarded-For: 127.0.0.1, 192.0.2.55' \
  'https://portal.example.test/app/login'
```

When testing invalid Hosts, use an authorized staging environment/test hostname and verify the edge rejects unknown vhosts; never target systems outside test scope.

### 14.3. Verifying direct-origin bypass

This is an **infrastructure** test, not a GET endpoint test:

- From an unauthorized source, verify connections to application/container ports are blocked.
- From trusted ingress, confirm connections still succeed.
- If the backend requires mTLS/service identity, verify clients lacking valid identity are rejected.
- In Kubernetes, verify public ingress, Service exposure, and NetworkPolicy against the real topology.

Never leak internal IPs to public logs or temporarily open the backend to test. Test in an authorized staging environment.

### 14.4. Remember negative tests for multi-hop setups

A valid test through the CDN does not prove the LB rejects CDN-bypassing traffic. If infrastructure includes multiple ingresses, health checks, admin ports, or an internal service mesh, classify metadata trust for every entry path.

## 15. Servlet testing with MockMvc: verifying interpretation, not the edge

A **test-only** controller:

```java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AddressDiagnosticController {

    @GetMapping("/__test/observed-address")
    Map<String, Object> address(HttpServletRequest request) {
        return Map.of(
            "scheme", request.getScheme(),
            "secure", request.isSecure(),
            "host", request.getServerName(),
            "port", request.getServerPort());
    }
}
```

Testing `ForwardedHeaderFilter` (when Boot has not already registered it in the test):

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ForwardedMetadataSemanticsTest {

    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new AddressDiagnosticController())
        .addFilters(new ForwardedHeaderFilter())
        .build();

    @Test
    void frameworkUsesCanonicalForwardedMetadata() throws Exception {
        mvc.perform(get("/__test/observed-address")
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

**Limitation:** Because the test supplies headers itself, it proves **Spring understands the values when given**. It does not prove requests traversed a proxy, does not prove spoofed `Forwarded` is stripped at the edge, and `standaloneSetup` omits the full Spring Security chain.

### 15.1. Testing remove-only when the app distrusts forwarding metadata

```java
ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
filter.setRemoveOnly(true);
```

In a fixture with this filter, a test request carrying `X-Forwarded-Proto=https` over an HTTP test socket will **not** be flipped to secure by the header. Still, verify the real pipeline in case a native container already read headers **before** the filter.

### 15.2. CSRF integration tests are a separate suite

A cookie-session `POST /api/web/orders` needs tests for missing/invalid/valid CSRF tokens through all security filters; header forwarding does not defend against CSRF. For bearer-only `POST /api/m2m/orders`, a valid-cookie-only test must fail; never use `with(user())` to prove no fallback because that helper injects authentication directly into the test context.

## 16. WebFlux testing with WebTestClient

In WebFlux, `ForwardedHeaderTransformer` affects the URI observed by controllers.

Test fixture:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class ReactiveAddressDiagnostic {

    @GetMapping("/__test/observed-address")
    Map<String, Object> address(ServerWebExchange exchange) {
        var uri = exchange.getRequest().getURI();
        return Map.of(
            "scheme", uri.getScheme(),
            "host", uri.getHost(),
            "port", uri.getPort());
    }
}
```

In a test application with `ForwardedHeaderTransformer` registered:

```java
webTestClient.get()
    .uri("/__test/observed-address")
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

Integration tests traversing `SecurityWebFilterChain`/`CsrfWebFilter` are still required to evaluate CSRF/authorization. A URI test with `WebTestClient` bypasses real CDN, Nginx, or ingress and cannot replace edge anti-spoofing negative tests.

## 17. Acceptance criteria for every infrastructure change

To avoid "set and forget", establish explicit criteria for Pull Requests or infrastructure changes:

### 17.1. Configuration evidence

- Traffic path diagram and list of permitted hops.
- Public vhost/hostname/port and TLS termination points.
- List of forwarding headers **stripped** and **regenerated** at the edge.
- Upstream/downstream IP/identity trust policy, plus direct-origin blocking controls.
- Spring Boot `none/framework/native` setting and rationale.
- Route rewrite config, `X-Forwarded-Prefix`, and impact on Spring Security matchers.
- Inventory of vendor-specific headers read by custom filters or gateways.
- Owner and review triggers when infrastructure changes.

### 17.2. Test evidence

- Positive tests via public URL: correct scheme/host/port/prefix/redirects/cookies.
- Negative tests against spoofed, multi-value, and conflicting `Forwarded` and `X-Forwarded-*`.
- Negative tests for direct-origin bypass and non-trusted-CDN sources.
- Security tests: CSRF on session routes, bearer-only without cookie fallback, webhook signatures.
- Policy-aligned HSTS/CSP/CORS tests, never relying on a single 403 status to prove everything.
- Traces/logs free of secrets or raw sessions/JWTs, distinguishing peer IP from verified client IP.

### 17.3. Rule when tests fail

If spoofed headers reach Spring, prioritize **fixing the edge/network boundary**. Never "fix" it with a controller regex or `csrf.disable()`. If the proxy sanitizes properly yet URLs remain wrong, fix framework/native/canonical URL config. If CSRF or authorization fails, fix security chains and token flows—those are separate layers.

A valid patch must include tests proving the **root cause is eliminated** without weakening other security layers.

## 18. Practical scenario: enabling a CDN then leaking reset links

Initial service architecture:

```text
Browser -> Nginx HTTPS edge -> Spring Boot:8080
```

Nginx sets `X-Forwarded-Host=portal.example.test` and `X-Forwarded-Proto=https`. The backend is private; reset links use the canonical public origin.

After scaling, infrastructure adds a CDN:

```text
Browser -> CDN -> LB -> Nginx ingress -> Spring Boot
```

Someone changes the config to:

```nginx
# ANTI-PATTERN: copying incoming headers without verification.
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

At the same time, the LB allows both CDN traffic **and** direct Internet traffic, and the application uses `X-Forwarded-Host` in email links.

### 18.1. Symptoms

- Clients sending `X-Forwarded-Host: attacker.example` cause reset links to point to an external domain.
- IPs in logs can be forged as `127.0.0.1`.
- Some redirects revert to HTTP when ingress receives an internal HTTP hop.
- Browser POSTs hit 403 due to cookie/token path mismatch after rewrites, while operators blame "a Spring Security bug".

### 18.2. Root cause analysis

1. **Broken edge authority:** Host/proto come from client requests rather than controlled vhosts/TLS.
2. **Broken network boundary:** LB allows bypassing the CDN while still trusting forwarding metadata as CDN traffic.
3. **Unsafe XFF append:** Client incoming XFF is not stripped; downstream parsers may extract forged IPs.
4. **Inconsistent headers and URLs:** Internal HTTP hop may overwrite public HTTPS `proto`.
5. **Conflated security layers:** Post-rewrite cookie/CSRF errors require fixing path/session policy, not disabling CSRF.

### 18.3. Remediation

- The first CDN/edge verifies host/TLS and strips client-declared forwarding headers.
- The LB accepts only approved CDN sources; if a direct path is still required, separate routes and trust models.
- Ingress trusts only LB/CDN metadata per contract; outputs consistent host/proto/port/prefix to Spring.
- Backend accepts connections only from ingress; uses canonical public base URL/host allowlist for reset links.
- Remove raw XFF authorization logic; enforce JWT/session/mTLS and business permissions.
- Run negative spoofing, direct-origin, and origin/redirect tests; add CSRF/token/cookie tests against public URLs.

### 18.4. Exercise for learners

Describe the requests and expected outcomes for:

1. `Forwarded: host=attacker.example` sent from a browser outside the edge.
2. `X-Forwarded-For: 127.0.0.1` sent from a browser outside the edge.
3. Direct request to the backend IP bypassing ingress.
4. Valid request through the CDN on public port 8443.
5. `POST /api/web/orders` using a session cookie without a CSRF token.
6. `POST /api/m2m/orders` with a valid browser cookie but no bearer token.
7. Request across two hops carrying inconsistent `Forwarded` and `X-*`.

**Expected answers:** (1)(2) stripped/overwritten or rejected at the edge, (3) blocked by network boundary, (4) URI/redirect accurately uses HTTPS:8443, (5) blocked by CSRF, (6) rejected by bearer-only authentication, (7) policy normalizes or rejects before Spring—never leaving each parser to pick its own answer.

## 19. Deployment and review checklist

- [ ] Diagram covers Internet → CDN/LB → ingress/reverse proxy → Spring and TLS termination points.
- [ ] Designated which edge asserts public scheme/host/port and client peer IP.
- [ ] `Host`/`:authority` is allowlisted at vhost/edge; unknown hosts are never proxied as valid.
- [ ] Edge strips untrusted client-sent `Forwarded` before generating fresh metadata.
- [ ] Edge overwrites `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-Port` with authoritative data.
- [ ] Edge sets `X-Forwarded-Prefix` from routing rules, never trusting arbitrary client prefixes.
- [ ] `X-Forwarded-For`/`X-Real-IP` come from verified IP sources; forged XFF prefixes are distrusted.
- [ ] Variant headers like `Front-End-Https`/`X-Forwarded-Ssl` and URL override headers are audited per stack.
- [ ] Conflicting `Forwarded` and `X-*` are never forwarded simultaneously into Spring.
- [ ] Duplicate/mixed-case/multi-value forwarding headers are normalized or rejected per policy.
- [ ] Never hand-parse RFC `Forwarded` by naive comma/colon splitting ignoring quoted strings/IPv6.
- [ ] XFF append occurs only where every hop follows a trusted-chain policy; never trust an unverified "first IP".
- [ ] Trusted proxy CIDR/service identity lists are updated whenever CDN/LB changes.
- [ ] Backend, admin ports, and direct-origin paths are protected by network controls.
- [ ] Raw forwarded headers are never used for authentication or admin privileges.
- [ ] Spring Boot `none/framework/native` is chosen intentionally without multi-layer metadata mutation.
- [ ] Servlet `ForwardedHeaderFilter`/Tomcat native handling is verified for source and order.
- [ ] WebFlux `ForwardedHeaderTransformer` is verified; remove-only is not misinterpreted.
- [ ] Host/proto/port/prefix are accurately restored for HTTPS and non-default ports.
- [ ] Password reset, activation, redirect, and OAuth2/OIDC callback URLs never rely on unverified hosts.
- [ ] Cookie `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` match public URLs and session flows.
- [ ] HSTS/CSP/security headers are configured at their owning layer and tested on browser-facing responses.
- [ ] CORS uses caller `Origin` allowlists, never inferred from `X-Forwarded-Host`.
- [ ] CSRF remains enforced on unsafe browser requests using sessions/cookies; never disabled for proxy bugs.
- [ ] Bearer-only chains have no cookie/session fallback and have corresponding regression tests.
- [ ] Post-proxy-rewrite routes match the right Spring Security chain/matcher without slipping into broad exceptions.
- [ ] MockMvc/WebTestClient test the framework only and are **never** treated as edge anti-spoofing tests.
- [ ] Negative integration tests through the edge cover `Forwarded`, XFF, Host, proto, port, prefix, and conflicting headers.
- [ ] Direct-origin bypass and non-trusted-CDN source tests run when deployments have multiple entry paths.
- [ ] Audit/observability clearly logs peer IP and effective client IP per policy without logging secrets.
- [ ] Review/CI triggers exist for changes to CDN, LB, ingress, TLS termination, host/port, proxy ranges, or Spring versions.

**Remember:** **Spoofed headers must be eliminated at the trust boundary before any application component relies on them.** The edge must verify Host/TLS/peer IP and strip or overwrite `Forwarded` and `X-Forwarded-*` per contract; the backend must block direct access and consume only infrastructure-verified metadata. `ForwardedHeaderFilter` and `ForwardedHeaderTransformer` can restore public URLs, yet cannot tell real headers from client-forged ones on their own. Testing at the **edge, network, and Spring Security** provides three complementary proofs that cannot substitute for one another.
