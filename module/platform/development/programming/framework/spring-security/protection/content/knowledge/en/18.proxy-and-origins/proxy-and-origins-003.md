# Trust boundary when accepting forwarded headers

> **Chapter:** Proxy and origins  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defenses with Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions, on both Servlet and Reactive.  
> **Focus:** Establishing and verifying the **trust boundary** for `Forwarded`, `X-Forwarded-*` as requests traverse CDNs, load balancers, ingress, and reverse proxies. Knowing how to use metadata to restore public URLs/IPs while **never granting untrusted clients the ability to declare identity, host, or HTTPS**.

## 1. Learning outcomes

After this lesson, learners can:

1. Distinguish **closest HTTP peer** from **actual client**, **public URL** from **backend URL**, and **forwarding metadata** from **verified facts**.
2. Explain spoofing mechanisms for `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, and `X-Forwarded-Prefix`.
3. Design an edge trust boundary: verify host, strip/overwrite client-sent headers, allow only trusted proxies to connect to the backend, and designate authoritative sources per attribute.
4. Explain how to select the client IP across multiple proxies, why you must not "take the first IP", and why private/loopback addresses in headers are not inherently trustworthy.
5. Use `ForwardedHeaderFilter`/native container handling on Servlet and `ForwardedHeaderTransformer` on WebFlux without confusing request transformation with trust validation.
6. Identify security consequences for redirects/login, OAuth2/OIDC, host-based routing, IP allowlists, CORS, CSRF, security headers, HSTS, HTTP firewall, and sessions.
7. Build positive tests verifying accurate public URLs and negative tests proving forged client values never reach components trusting forwarded metadata.
8. Incorporate trust-chain checks into reviews when adding a CDN, changing ingress, enabling proxy protocol, changing hostnames, or altering routing.

**Foundational principle:** Forwarded headers are not "true" merely because they are named `Forwarded`. They may only be trusted **within a controlled proxy chain**, backed by network-layer controls and per-hop header policies.

## 2. Why is a trust boundary needed?

An application running behind proxies often does not observe the same HTTP details seen by the browser.

```mermaid
flowchart LR
    U["Internet client\nuntrusted"] -->|Public HTTPS| E["Edge/CDN\ntrust boundary"]
    E -->|Internal HTTPS or HTTP| L["Load balancer / ingress"]
    L -->|HTTP :8080| A["Spring Security\nServlet or WebFlux"]
    U -. "Disallow direct origin calls" .-> A
```

For example, the browser calls:

```text
https://portal.example.test/app/profile
```

Yet the backend may receive internal HTTP:

```http
GET /profile HTTP/1.1
Host: app-service:8080
Forwarded: for=198.51.100.25;proto=https;host=portal.example.test
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Prefix: /app
```

A **trusted proxy** can produce this metadata after observing real public HTTPS and the real public host. However, those exact strings can also be **sent by a client itself** if the backend is exposed directly or the edge forwards unsanitized headers.

### 2.1. Four entities to separate

| Entity | What can it know? | How far should it be trusted? |
|---|---|---|
| Browser/client | Host, path, any self-declared headers it can send | **Do not trust** for IP identity, valid host, or upstream TLS |
| CDN/edge | Client connection to edge, TLS, vhost, and connecting IP at edge | Can be the **point establishing truth**, if configured/operated properly |
| Internal LB/ingress | Previous hop, routing path, metadata left by upstream | Trust only **specific upstreams** in the trusted chain |
| Spring backend | Remote socket peer, HTTP request, and forwarding metadata | Accept only metadata that passed through a trusted boundary |

**Being inside the internal network does not make something trusted.** A compromised internal service or another pod can send HTTP requests with forged forwarding headers. Connection rights to the backend must be restricted via service identity, firewall/network policies, or appropriate mTLS/allowlists.

### 2.2. Three independent categories of "truth"

- **Connection truth:** TCP peer IP received by the backend, TLS state on the current hop, verified transport.
- **Public URL truth:** Scheme/host/port/prefix determined by the edge from a controlled request; the address visible to the browser.
- **User truth:** Identity/session/JWT/mTLS and authorization enforced by the authentication system. **Never infer an authenticated user merely from IP, Host, or forwarded headers**.

Trusting forwarding restores **request metadata**, not authentication or authorization.

## 3. Which headers fall within this boundary?

### 3.1. Standard `Forwarded`

The RFC 7239 `Forwarded` header uses parameters such as `for`, `by`, `proto`, and `host`:

```http
Forwarded: for=198.51.100.25;proto=https;host=portal.example.test
```

It may contain multiple elements:

```http
Forwarded: for=198.51.100.25;proto=https;host=portal.example.test,
           for=10.3.0.7;proto=http;host=app-service
```

Having multiple elements merely reflects **assertions along a proxy chain**. Which value represents the public request depends on the trusted proxy chain and how each hop writes or normalizes metadata. Never treat the first or latest element as safe by default.

Key traits to remember:

- `host` can contain a port; IPv6 literals require proper bracket/quoting syntax.
- `for` can be an IPv4 address, IPv6 address, or an obfuscated token per standard; **it does not always parse into a plain IP**.
- Values can be quoted or appear multiple times; never write a naive custom parser and use it for security policy.
- The `Forwarded` header has no built-in cryptographic signature or proof of origin.

### 3.2. Common `X-Forwarded-*`

```http
X-Forwarded-For: 198.51.100.25, 10.3.0.7
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 443
X-Forwarded-Prefix: /app
```

| Header | Purpose | If spoofed |
|---|---|---|
| `X-Forwarded-For` | List of hop IPs per infrastructure policy | Bypasses rate limits/IP allowlists; corrupts audit and abuse detection |
| `X-Real-IP` | Single IP determined by proxy convention | Impersonates clients, bypasses IP-trusting logic |
| `X-Forwarded-Proto` | Public scheme, typically `http`/`https` | Generates wrong URLs, deceives HTTPS detection/redirects/HSTS |
| `X-Forwarded-Host` | Public host/authority | Host poisoning, poisoned password reset links, wrong callbacks/tenants |
| `X-Forwarded-Port` | Public port | Wrong origin, redirect URI, or non-default port |
| `X-Forwarded-Prefix` | Public path prefix during proxy rewrite | Wrong paths, duplicated prefixes, wrong route/URL selection |
| `Forwarded` | Standard `for/by/proto/host` parameters | Corresponding impacts, plus multi-hop parsing issues |

`X-Forwarded-Prefix` is not part of RFC 7239; it is a widespread convention. Never assume every proxy/framework prioritizes these headers in the same order.

### 3.3. `Origin` and `Host` are not equivalent to forwarded metadata

For example, an SPA from `https://app.example.test` sends a request to `https://api.example.test`:

```http
POST /api/web/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: SESSION=<session>
X-CSRF-TOKEN: <token>
```

- `Origin` represents the **web source** of the request under the browser model; useful for CORS and supplementary defenses, not authentication proof.
- `Host`/`:authority` is the **HTTP target** the request is directed to.
- `Forwarded: host` or `X-Forwarded-Host` describes the **external target host reported by the proxy**.
- `X-Forwarded-For` describes IP information ahead of the proxy, not the origin URL.

Never use `X-Forwarded-Host` instead of `Origin` in a CORS allowlist; nor treat `Origin` as an authenticated source for client IP.

## 4. Four classic trust boundary bypasses

### 4.1. Client spoofs `X-Forwarded-For` to appear internal

Client sends to the edge:

```http
GET /admin HTTP/1.1
Host: portal.example.test
X-Forwarded-For: 127.0.0.1
```

An insecurely configured proxy **appends** the real IP:

```http
X-Forwarded-For: 127.0.0.1, 198.51.100.25
```

If the backend grabs the first element as the client IP, the request may be misclassified as loopback. This is a classic flaw when using the header to drive IP allowlists, rate limits, or audit records.

**No "take the first element" policy is valid across all proxy chains.** You need a trusted chain and a clear hop-resolution algorithm; if the direct edge is the first trusted source, it can **replace** any client-supplied XFF value instead of preserving it.

### 4.2. Client spoofs host to poison redirects/reset links

```http
GET /forgot-password HTTP/1.1
Host: portal.example.test
Forwarded: proto=https;host=evil.example
X-Forwarded-Host: evil.example
```

If `ForwardedHeaderFilter` or a URL-building handler reads headers that slipped past the edge, the application may use `https://evil.example` to generate absolute redirects, activation emails, password reset links, or callbacks.

The impact can be far worse than a bad redirect if sensitive tokens are embedded in the link. Enforce a host allowlist/canonical base URL and edge header sanitization.

### 4.3. Client spoofs `proto=https` to make the backend "believe it is HTTPS"

```http
GET /profile HTTP/1.1
Host: portal.example.test
X-Forwarded-Proto: https
```

If a request reaches the backend over an untrusted path and the framework treats it as public HTTPS, `request.isSecure()` can be misled, and redirects plus HSTS/cookie processing can depend on a forged value.

**Never use `X-Forwarded-Proto=https` as proof that TLS was safely established**, nor treat it as an authentication factor. TLS must be verified at an edge-controlled hop, with backend policy trusting metadata only from that hop.

### 4.4. Client spoofs prefix/port to manipulate paths and URLs

```http
X-Forwarded-Port: 8443
X-Forwarded-Prefix: /admin
```

If the backend trusts these values, it may build redirects or links with the wrong origin/path. In apps with multiple context paths or reverse-proxy rewrites, wrong prefixes can also confuse path matchers and complicate CSRF/security chain diagnosis.

However, do not claim that `X-Forwarded-Prefix` **always** changes `securityMatcher`: behavior depends on the framework/container, the path type used by the matcher, and how the proxy rewrites requests. Always verify the actual post-transformation path.

## 5. Designing the trust boundary at the edge

### 5.1. Recommended model

```mermaid
flowchart TD
    C["External Internet client"] --> V["Edge: verify Host/SNI/TLS/route"]
    V --> X["Strip or overwrite client-declared Forwarded/X-Forwarded-*"]
    X --> M["Attach authoritative metadata for scheme, host, port, prefix, client IP"]
    M --> T["Connect to backend over restricted network / mTLS"]
    T --> S["Spring consumes metadata per policy"]
    S --> A["Security filters: authentication, CSRF, authorization, headers"]
    C -. "Direct to backend: block" .-> S
```

Declaration authority table:

| Attribute | Who may determine it? | Who must **not** decide it? |
|---|---|---|
| Public scheme | TLS edge/CDN that verified public HTTPS state | Client-sent HTTP headers |
| Public host | Edge vhost/host allowlist, verified tenant mapping | Arbitrary `Host` or `X-Forwarded-Host` from the Internet |
| Public port | Edge public listener/virtual host | Untrusted `X-Forwarded-Port` |
| Public prefix | Approved ingress rule/rewrite | Client-declared `X-Forwarded-Prefix` |
| Effective client IP | Trusted proxy policy, connection info, and valid chain | Arbitrary client-inserted XFF elements |
| Principal and permissions | Spring Security authentication/authorization or verified IAM system | Forwarded headers, internal IP, domain, or CORS Origin |

The edge should overwrite the fields Spring will consume. To support a `Forwarded` chain across multiple trusted hops, specify clearly **which hop may add, modify, or preserve which elements**, rather than configuring a blanket "preserve original headers".

### 5.2. "Strip" and "overwrite" are two different operations

- **Strip:** Prevent the backend from seeing client-supplied values.
- **Overwrite:** Emit a new value verified by the proxy.
- **Append:** Keep existing elements and add the new hop — **safe only** when it is clearly defined which portion may come from untrusted clients, or the first edge already normalized the source and downstream processes only a valid trusted chain.

An implementation can standardize on **a single header family** (e.g., `X-Forwarded-*`) or emit both `Forwarded` and `X-Forwarded-*` while keeping them strictly consistent. Conflicting values create a "parser differential" risk: gateway sees host A while application sees host B.

### 5.3. Controlling backend access paths is mandatory

If backend port 8080 remains public, clients can bypass the edge and send forwarded headers directly. Therefore:

1. Allow backend listeners to accept connections only from the proxy's security group/network identity.
2. In Kubernetes, review ingress, Service type, NetworkPolicy, and direct Pod/Service reachability from other workloads.
3. In multi-zone networks, consider mTLS/service identity between proxies and backends instead of relying solely on IP.
4. Do not expose high-privilege debug endpoints or management ports on unintended public paths.
5. Test both **direct-origin bypass** and edge-routed requests; a well-configured edge cannot protect requests that go around it.

**Note:** TLS verification between client and edge differs from TLS between edge and backend. You may terminate TLS at the edge and use network-protected internal HTTP, but evaluate the threat model; never infer internal traffic is safe solely because IPs are in private ranges.

## 6. Multiple hops: CDN → load balancer → ingress → Spring

A real-world chain:

```text
Browser
  -> CDN (external TLS)
  -> Cloud load balancer (TLS/mTLS/HTTP)
  -> Kubernetes ingress
  -> Spring Boot (Servlet/WebFlux)
```

Each hop may receive metadata created by the previous hop, or receive requests from sources it does **not** control. Document explicitly:

| Hop | Direct peer | What to trust? | Recommended action |
|---|---|---|---|
| Public CDN | Browser/Internet | Only the connection and host/TLS verified by the CDN | Strip forged client headers, set authoritative source |
| LB | Allowed CDN IP/identity | Only CDN metadata per contract | Preserve or normalize per policy; reject non-CDN sources |
| Ingress | Verified LB | Only normalized public metadata | Forward consistently; never flip `https` to `http` just because the internal hop is HTTP |
| Spring backend | Ingress/service identity | Metadata sanitized across trusted hops | Framework/native processes and app consumes within scope |

If the LB also receives direct Internet requests bypassing the CDN, you cannot assume every `Forwarded` arriving at the LB came from the trusted CDN. Design two separate listeners/routes or an appropriate handling policy.

### 6.1. Avoiding overwriting and losing public HTTPS

Suppose the CDN receives HTTPS, while the LB calls ingress over HTTP. If ingress sets:

```http
X-Forwarded-Proto: http
```

merely because the LB→ingress socket uses HTTP, the backend may issue `http://...` redirects and omit HSTS as expected. Designate **which hop reflects the public client protocol**, and preserve that value only when the request genuinely traversed trusted upstreams.

### 6.2. Avoiding trusting stale headers when changing CDN/LB

When switching CDN providers or adding a proxy, issues can arise:

- `X-Forwarded-For` gains another appended hop, breaking positional IP extraction code.
- `Forwarded` is added alongside `X-Forwarded-*` with conflicting values.
- `X-Forwarded-Host` omits port 8443 while `Forwarded` includes the port.
- The edge stops stripping client-sent headers.
- `X-Forwarded-Prefix` changes after a path rewrite.
- Trusted proxy IP ranges change while `RemoteIpValve` or firewalls remain un-updated.

Therefore, **changing proxy infrastructure is a security change** requiring a full regression test pass, even if controllers and security configs did not change.

## 7. Resolving client IP from a proxy chain in a controlled way

### 7.1. Three distinct addresses

- `remote socket IP` at Spring: IP of the **closest proxy**.
- `reported client IP` in `Forwarded: for` or `X-Forwarded-For`: value claimed by the header.
- `effective client IP`: result determined by the trust layer via **trusted proxies policy** and verified peer.

Never merge all three into a single `clientIp` variable for every purpose. For auditing, record the source/trust level of the IP (subject to data protection policy), especially behind CDNs/VPNs/NATs.

### 7.2. Walking backward from the trusted peer

A common approach for an XFF chain:

1. Read the **direct connection peer IP** reaching the layer resolving the IP.
2. Inspect XFF only if that peer belongs to the configured list of trusted proxies.
3. Walk hops from **backend-facing toward client-facing** according to header structure and real proxy policies.
4. Skip hops **verified** as trusted; the **closest untrusted element** can serve as the effective client IP for that infrastructure purpose.
5. If the chain is missing, malformed, or mismatches topology, **fail closed** for IP-based access decisions; the request may still proceed under independent authentication.
6. Never turn "private/loopback IP" into "trusted proxy" simply for falling in RFC1918/loopback ranges; each hop requires an explicit allowlist/identity.

This is a **mental model**, not advice to write a custom Java parser for `Forwarded`/XFF. Using an evaluated proxy or container real-ip/trusted-proxies configuration is far safer.

### 7.3. Example of why the first element can be fake

Suppose:

- The real client IP is `203.0.113.44`.
- The client deliberately sends `X-Forwarded-For: 127.0.0.1`.
- An edge hop fails to sanitize and appends the real client IP.
- Intermediate proxies/trusted hops continue appending per policy.

The backend may observe:

```http
X-Forwarded-For: 127.0.0.1, 203.0.113.44, 10.2.0.8
```

The direct connection to the backend comes from ingress `10.2.0.9`. If only `10.2.0.9` and `10.2.0.8` are confirmed trusted proxies, walking from the backend side finds `203.0.113.44` as the first untrusted address; **`127.0.0.1` is not treated as the real IP merely because it comes first**.

Better yet, if the edge is the first trusted point and knows the client IP from TCP/TLS, it should **clear any forged XFF chain** before writing new values, reducing downstream parsing errors.

### 7.4. Never use XFF as an internal access credential

The following logic violates the security boundary:

```java
// ANTI-PATTERN: never build an IP allowlist from raw client-supplied data.
String ip = request.getHeader("X-Forwarded-For");
if (ip != null && ip.startsWith("127.0.0.1")) {
    allowAdminAction();
}
```

Even `getRemoteAddr()` after container forwarded-IP handling depends on knowing the trust configuration. **Protect admin endpoints with authentication/authorization or mTLS**, not XFF strings. An IP allowlist should only be a supplemental layer using an IP resolved by a trusted network/proxy.

### 7.5. `Forwarded: for` is not a simple IP CSV

RFC `Forwarded` may use quoted-strings, IPv6, obfuscated tokens, or values not directly representing an IP. Commas separate proxy elements; semicolons separate parameters. Therefore:

- Never split by comma and pick a fixed index without handling quoting/syntax.
- Never split IPv6 literals on colons.
- Never treat `for=unknown`, obfuscated values, or invalid IPs as trusted.
- On parser errors or missing hops, never elevate privileges based on IP.

## 8. `Host` and `proto`: validating the public URL before Spring uses it

An application has external URL:

```text
https://portal.example.test:8443/app/orders
```

The backend may receive:

```http
Forwarded: proto=https;host="portal.example.test:8443"
```

or:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.test
X-Forwarded-Port: 8443
X-Forwarded-Prefix: /app
```

These values must match the **listener, vhost, and rewrite rules confirmed by the proxy**.

### 8.1. Allowed public host set

At the edge, you may have vhosts `portal.example.test` and `api.example.test`. Only those hosts should route to the corresponding backends; requests carrying `Host: evil.example` must be rejected or routed to a default deny vhost, never echoed as a forwarded host.

In multi-tenant/multi-domain systems:

- Host may participate in tenant routing, but requires a **registered/verified hostname mapping**.
- Never take `X-Forwarded-Host` from an untrusted external request as tenant identity.
- Password reset/invite/activation URLs should use a verified tenant canonical domain or application config.
- Avoid confusing SNI/TLS certificate routing with HTTP Host allowlisting: validate that their combination matches the edge design.

### 8.2. External port and origin

`https://portal.example.test` (port 443) and `https://portal.example.test:8443` are **two distinct origins**. If `X-Forwarded-Port` is spoofed or lost:

- Redirects may point to the wrong port.
- OAuth2/OIDC redirect URIs may fail to match the IdP allowlist.
- Origin-sensitive flows and CORS may fail.
- Cookies may not be sent for the expected scheme/host/path (cookies are not port-scoped, yet wrong-port URLs/redirects push the flow onto the wrong origin).

Never append ports via string concatenation like `host + ":" + port` when `host` already contains `:8443`; use URI APIs and verify the output.

### 8.3. Conflicts between `Forwarded` and `X-Forwarded-*`

Example that must not reach the backend:

```http
Forwarded: proto=https;host=portal.example.test
X-Forwarded-Proto: http
X-Forwarded-Host: evil.example
```

Proxy/framework layers may prioritize headers differently. One layer validating host A while a URL builder picks host B creates a parser differential vulnerability.

The right policy is to **normalize/strip and emit uniform metadata at the trust boundary**, rather than asking each controller to guess which header to trust.

## 9. Example Nginx configuration as a direct trusted edge

Assumptions:

- Nginx is the **direct TLS edge** receiving browser/Internet requests.
- Single public hostname: `portal.example.test`, public HTTPS port 443.
- Backend `spring.internal:8080` is reachable only from this network/proxy.
- The proxy rewrites `/app/orders` to backend `/orders`.
- Infrastructure already provides certificates/TLS policy and a default vhost rejecting invalid hosts.

```nginx
server {
    listen 443 ssl;
    server_name portal.example.test;

    # SSL, default-server reject, and network policies
    # are defined separately in infrastructure configuration.

    location /app/ {
        # With trailing / in proxy_pass, Nginx replaces the matched /app/ prefix.
        proxy_pass http://spring.internal:8080/;

        # Public authority decided by the trusted vhost.
        proxy_set_header Host portal.example.test;

        # Do not pass forged client standard Forwarded headers.
        proxy_set_header Forwarded "";

        # Overwrite X-Forwarded-* instead of keeping client-provided data.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-Prefix /app;

        # Direct single-edge model: TCP peer is the client.
        # DO NOT use $proxy_add_x_forwarded_for without a trust policy
        # for incoming XFF.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

Effects:

1. The proxy does not use `$http_x_forwarded_host` or `$http_x_forwarded_proto` which clients can forge.
2. `Forwarded` is set to empty so client headers are not passed upstream (per Nginx empty-value behavior).
3. `X-Forwarded-Proto/Host/Port/Prefix` come from **vhost config** rather than the client.
4. `X-Forwarded-For` is the IP of the connection to Nginx in the **direct edge model**; if Nginx sits behind a CDN/LB, `$remote_addr` may only be the previous proxy's IP.
5. Trailing `/` on `proxy_pass` replaces the `/app/` prefix per URI mapping rules; changing this changes the path Spring sees.
6. HSTS/cookie flags, CORS, CSRF, and the Spring Security chain must still be configured independently.
7. Default vhost handling for unknown hosts, blocking direct-origin access, and TLS hardening **must not be assumed complete from this snippet alone**.

### 9.1. Common anti-patterns

```nginx
# DO NOT use at a public edge if input is unverified:
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

`$http_x_forwarded_host` and `$http_x_forwarded_proto` echo client-sent headers; they can carry arbitrary data. `$proxy_add_x_forwarded_for` appends the remote IP onto incoming XFF, potentially preserving a forged prefix.

**Appending is not always wrong:** In multi-proxy networks with a trusted-hop policy, appending can be valid; the flaw is **appending onto untrusted data and reading it as real identity**. At a direct public edge, start from verified values.

### 9.2. When Nginx sits behind a CDN or load balancer

If Nginx accepts traffic only from trusted CDN IPs, define the corresponding real-IP/trusted-proxy policy and resolve client IP from the exact source emitted by the CDN/LB provider. Never accept arbitrary client-declared IP lists.

Likewise, the first edge terminating TLS holds the proof of the public scheme. An internal ingress receiving HTTP must not overwrite `X-Forwarded-Proto=http` if the trusted chain confirmed the browser used HTTPS. Metadata preservation rules must be documented as a contract between hops.

## 10. Servlet: how does Spring consume forwarded headers?

Spring MVC/Servlet can process forwarded metadata via `ForwardedHeaderFilter` or a native mechanism provided by the servlet container.

### 10.1. Spring Boot `server.forward-headers-strategy`

Common configuration:

```yaml
# Enable only when a trusted edge sanitizes metadata and the backend
# cannot receive direct requests from untrusted sources.
server:
  forward-headers-strategy: framework
```

| Strategy | Meaning | Notes |
|---|---|---|
| `none` | Do not transform forwarded metadata via this strategy | Use when there is no trusted proxy or headers are untrusted |
| `framework` | Use Spring Framework's forwarded metadata handling | **Does not verify proxy IPs itself**; edge must enforce trust boundary |
| `native` | Container/server handles via native mechanism | Check container trusted-proxy/internal-proxy settings |

Default behavior and supported headers can vary by Boot and container version. Never enable both native and framework transformations on the same metadata without planning and integration tests to prevent double transformation.

### 10.2. `ForwardedHeaderFilter`

If the project does not let Boot auto-register the filter and manages it directly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.filter.ForwardedHeaderFilter;

@Bean
ForwardedHeaderFilter forwardedHeaderFilter() {
    return new ForwardedHeaderFilter();
}
```

The filter adjusts how Servlet requests/responses observe scheme, host, port, and redirects based on forwarded headers. However, it **cannot verify from header names alone that the request came through an authorized proxy**.

If Boot with `framework` already registered the filter, do not add a second bean "to be extra secure". What matters is that the **trust boundary sits before Spring**, not the number of filters.

### 10.3. Remove-only mode

When you do not want to consume forwarding metadata yet want to stop those headers from affecting downstream code, use:

```java
ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
filter.setRemoveOnly(true);
```

This mode only strips the headers handled by the filter and does not restore public scheme/host. When absolute URLs are needed, use an explicitly configured canonical base URL instead of trusting request headers.

Ensure no container/native component **reads those headers before the remove-only filter runs**; otherwise, spoofed metadata may already have been applied to request attributes. Pick a single processing architecture.

### 10.4. Tomcat `RemoteIpValve` and trusted proxies

On Servlet with Tomcat, native mechanisms like `RemoteIpValve` process remote IP and protocol according to proxy chain/configuration. If choosing `server.forward-headers-strategy=native`, inspect the internal/trusted proxy settings matching the concrete topology.

**Do not assume "native" is automatically safe.** If trusted-proxy ranges are overly broad, untrusted sources can still manipulate scheme or client IP. Conversely, failing to list all trusted hops can prevent Tomcat from accepting valid forwarded metadata, breaking redirects or leaving logs with only the ingress IP.

### 10.5. Never use raw forwarded headers for authorization

```java
// ANTI-PATTERN: never use raw headers as an authorization condition:
boolean internal = request
    .getHeader("X-Forwarded-For")
    .startsWith("10.");
```

Beyond spoofing risk, this code can throw a `NullPointerException` when the header is absent. Even after fixing the null check, authorizing via raw XFF violates the trust model. Enforce `authenticated()`, `hasAuthority(...)`, resource/tenant checks, and/or mTLS; if IP restrictions are needed, apply them at a network/edge layer that verified the client IP.

## 11. WebFlux Reactive: `ForwardedHeaderTransformer`

With Spring WebFlux/Reactive, `ForwardedHeaderTransformer` handles forwarded information on `ServerHttpRequest`.

Spring Boot can use:

```yaml
server:
  forward-headers-strategy: framework
```

Without suitable auto-configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    return new ForwardedHeaderTransformer();
}
```

This mechanism can change the URI returned by `ServerWebExchange.getRequest().getURI()`. **The transformer does not verify whether headers came from a trusted proxy CIDR/service identity**; it simply processes present metadata.

To strip headers without trusting their values:

```java
ForwardedHeaderTransformer transformer =
    new ForwardedHeaderTransformer();
transformer.setRemoveOnly(true);
```

Just like Servlet, avoid enabling Boot's `framework` strategy while registering a redundant transformer without testing. WebFlux uses a reactive model, yet **nothing changes regarding the trust boundary**: forged client HTTP headers remain untrusted data.

### 11.1. Reading the URI after the transformer

```java
import java.net.URI;
import org.springframework.web.server.ServerWebExchange;

static String diagnosticAddress(ServerWebExchange exchange) {
    URI uri = exchange.getRequest().getURI();
    return uri.getScheme() + "://" + uri.getRawAuthority();
}
```

The snippet above is appropriate only for test/diagnostics fixtures; never treat the URI string as proof that the client connected over HTTPS or belongs to a trusted domain if the upstream trust boundary has not been verified.

### 11.2. WebFlux security chain still decides access

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain browserSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/login", "/assets/**").permitAll()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        // Keep CSRF for the browser/session chain.
        .build();
}
```

`ForwardedHeaderTransformer` **does not** grant access, verify bearer tokens, enable CORS, or replace `CsrfWebFilter`. When multiple `SecurityWebFilterChain` beans exist, requests must still match the right chain via declared matchers.

## 12. Security impacts when the trust boundary is wrong

### 12.1. OAuth2/OIDC callbacks and password-reset links

An application constructs redirect URIs from the public base URL or emails reset links. If an attacker controls `Forwarded: host`/`X-Forwarded-Host`, links can point to a malicious domain.

Defenses:

- Only approved hosts pass through the edge.
- Redirect URIs at the IdP are registered precisely; never open wildcards to hide mismatches.
- For sensitive links, prefer a canonical public base URL from config or a verified tenant-domain mapping.
- Inspect `Location` and link bodies in integration tests; do not check only status 302.
- Never log reset tokens or callback secrets in diagnostics.

### 12.2. HTTPS redirects, HSTS, and `Secure` cookies

If Spring trusts a forged `X-Forwarded-Proto: https`, code relying on `request.isSecure()` can misbehave. If Spring **distrusts** a real proxy when TLS terminates at the edge, it may treat public HTTPS as HTTP, causing broken redirects or omitted HSTS.

- HSTS can be configured at the TLS edge or in Spring Security after the request is properly interpreted as HTTPS; know which layer emits it.
- `Secure` cookies must match the scheme the browser actually uses, not just the internal HTTP hop.
- `HttpOnly` does not stop CSRF; `SameSite` complements but does not replace CSRF tokens.
- Never disable HTTPS enforcement/HSTS/CSRF just to mask metadata/proxy issues.

### 12.3. CORS `Origin` is a separate concern

`Origin: https://app.example.test` describes the browser's source origin; `X-Forwarded-Host: api.example.test` describes the proxy-reported target host. A same-site domain with a different origin still needs a CORS policy if the app allows cross-origin JavaScript to read responses.

CORS policy must be an allowlist of **permitted client origins**, not a list derived from `X-Forwarded-Host` or client-supplied headers. CORS `OPTIONS` preflight does not replace authentication and CSRF; cross-site HTML forms can trigger requests without reading responses.

### 12.4. CSRF and security chains under path rewrites

Suppose public `/app/api/web/orders` is rewritten by ingress to backend `/api/web/orders`. If the app splits chains by path, test what matchers see **after all proxy/container/framework processing**.

Risks:

- A cookie-authenticated browser route accidentally falls into a bearer-only `csrf.disable()` chain due to an overly broad matcher.
- A webhook exception `POST /integrations/payment-events` is configured for an internal path that the proxy alters.
- A new endpoint matches no fallback chain and bypasses Spring Security filters.
- Untrusted `X-Forwarded-Prefix` alters URL generation or framework path interpretation.

**Never use forwarded metadata to decide CSRF exemptions.** Separate chains by trusted credential contracts, enforce CSRF tokens on cookie/browser routes, and exempt only signature-verified webhooks or bearer-only APIs with no cookie fallback.

### 12.5. HTTP firewall does not replace header verification

`StrictHttpFirewall` in Servlet can reject malformed methods/paths/encodings before security filters run. However, a syntactically valid request carrying a spoofed `X-Forwarded-Host` **is not detected as forged by the firewall**.

Never loosen the firewall to "fix" post-proxy routing without understanding rewrites and the trust boundary. Similarly, CSP helps mitigate certain XSS vectors, not validate public hosts or client IPs.

### 12.6. Logging, auditing, and privacy

Separate diagnostic fields clearly:

```text
tcp_peer_ip:       10.2.0.9
trusted_proxy:     ingress-a
effective_client:  203.0.113.44
public_scheme:     https
public_host:       portal.example.test
public_port:       443
policy_source:     trusted-edge-v2
```

This illustrates a data model, not literal values to copy into production logs. Never log raw `Authorization`, cookies, bearer tokens, webhook secrets, CSRF tokens, or sensitive headers. IPs may constitute personal data under applicable policy; limit purpose and retention.

## 13. Testing: separating "Spring reads accurately" from "client cannot spoof"

A common mistake is writing a test:

```text
MockMvc + X-Forwarded-Proto=https
=> request.isSecure() == true
=> Conclude the system is secure.
```

In reality, that test only proves Spring **trusts the value provided** in the test. It does not prove Internet headers are sanitized at the edge.

Two distinct categories of evidence:

| Test type | Must prove | Does not prove |
|---|---|---|
| Framework-level test | When receiving trusted edge metadata, Servlet/WebFlux sees the right public URL | Edge blocks spoofing |
| Edge/integration test | Client-spoofed forwarding metadata is stripped/overwritten/rejected | CSRF/authentication works automatically |
| Spring Security integration test | Routes traverse security chains, CSRF, authentication, authorization as designed | Every proxy hop is safe |
| E2E browser test | Login, redirects, cookies, CORS, CSRF truly work against the public origin | Does not replace direct-origin bypass checks |
| Network validation | Backend accepts connections only from permitted proxies/services | Business authorization rules are right |

Mark the trust boundary complete only when you have **at least edge and network boundary verification**, alongside appropriate framework tests.

### 13.1. Positive/negative test matrix

| Test case | Input | Expected result |
|---|---|---|
| Normal public URL | HTTPS `portal.example.test` via edge | Spring/redirects know public scheme/host/port |
| Public port 8443 | Permitted HTTPS `:8443` listener | Redirect preserves `:8443` |
| Prefix change | `/app/orders` → internal `/orders` | Handler, security matcher, and redirects align |
| Forged loopback XFF | Client sends `X-Forwarded-For: 127.0.0.1` | Not treated as admin/internal |
| Forged Forwarded host | `Forwarded: host=evil.example` from client | Edge strips/overwrites or rejects |
| Forged X-Forwarded-Host | `X-Forwarded-Host: evil.example` | Absent from reset links/Location |
| Forged proto | Client sends `X-Forwarded-Proto: https` on invalid request | Does not control HTTPS/security decisions |
| Forged port | Client sends `X-Forwarded-Port: 8443` | Backend still receives authoritative port |
| Forged prefix | Client sends `X-Forwarded-Prefix: /admin` | Does not hijack URL/routing |
| Conflicting standard and X-* | `Forwarded=host A`; `X-Forwarded-Host=B` | Edge normalizes or rejects without ambiguity |
| Multiple XFF hops | Trusted/untrusted hops matching topology | Effective IP not drawn from forged prefix |
| Direct backend from Internet | Connection to origin IP:8080 | Blocked by network boundary |
| Cookie browser POST missing CSRF | Valid session, state-changing POST | Rejected by CSRF |
| Cookie browser POST with CSRF | Valid session + token + permission | Reaches business handler |
| Bearer-only API with cookie-only | Valid session cookie, no bearer | Authentication rejected |
| Webhook bad signature | POST callback without CSRF, fake signature | Rejected by verifier, no side effects |
| Non-allowlisted CORS origin | Browser preflight from unknown origin | No CORS permission granted |
| OAuth2 redirect URI | Login via public URL | URI matches registered host/scheme/port/prefix |
| Security headers | Public HTTPS through right chain | HSTS/CSP/headers match ownership policy |
| Unusual URL encoding | Path with invalid encoding | Firewall/routing responds per policy |

**A 403 result alone does not prove CSRF** (it may be authorization), and a 200 response does not prove headers were sanitized. Inspect **root causes and side effects**.

## 14. Servlet: testing forwarded header processing

A test-only controller, never exposed publicly in production:

```java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class RequestAddressProbe {

    @GetMapping("/__test/request-address")
    Map<String, Object> address(HttpServletRequest request) {
        return Map.of(
            "scheme", request.getScheme(),
            "secure", request.isSecure(),
            "host", request.getServerName(),
            "port", request.getServerPort());
    }
}
```

Framework-level test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ForwardedHeaderSemanticsTest {

    private final MockMvc mvc = MockMvcBuilders
        .standaloneSetup(new RequestAddressProbe())
        .addFilters(new ForwardedHeaderFilter())
        .build();

    @Test
    void trustedProxyMetadataRestoresExternalAddress() throws Exception {
        mvc.perform(get("/__test/request-address")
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

**Limitation note:** `MockMvc` allows sending arbitrary headers in tests, so this test is **not an anti-spoofing test**. `standaloneSetup` also omits the full Spring Security chain. To test CSRF/authorization, run integration tests with real security filters; to test the boundary, send requests **through the public edge** with forged headers.

### 14.1. Testing remove-only

In a configuration intentionally distrusting forwarding metadata, test `ForwardedHeaderFilter` with `setRemoveOnly(true)`: a client-set `X-Forwarded-Proto: https` header must not flip `request.isSecure()` from false to true in a remove-only pipeline.

If the container already processed headers earlier, remove-only tests **must run in the real pipeline** to detect metadata applied before the Spring filter. Never treat an isolated unit test result as sufficient proof of safety.

## 15. Reactive: testing transformer and security filter chain

WebFlux can use a probe controller:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class ReactiveAddressProbe {

    @GetMapping("/__test/request-address")
    Map<String, Object> address(ServerWebExchange exchange) {
        var uri = exchange.getRequest().getURI();
        return Map.of(
            "scheme", uri.getScheme(),
            "host", uri.getHost(),
            "port", uri.getPort());
    }
}
```

With `ForwardedHeaderTransformer` registered in the test application:

```java
webTestClient.get()
    .uri("/__test/request-address")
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

This test demonstrates **URI transformation**, not proxy sanitization. And to test CSRF in WebFlux, run through `SecurityWebFilterChain`/`CsrfWebFilter` with a valid session cookie and missing/invalid/valid tokens.

### 15.1. Reactive bearer-only with no cookie fallback

A WebFlux API using `Authorization: Bearer` can disable CSRF in a dedicated chain when the server accepts **only** bearer headers. Test:

1. Valid/sufficient-scope JWT with no CSRF token → reaches business logic.
2. Missing/invalid JWT → authentication rejected.
3. **Valid** browser session cookie, no bearer → rejected.
4. Invalid JWT combined with valid session cookie → still rejected, no fallback.
5. Browser POST using cookie to web chain without CSRF → rejected.

Never use `mockUser()` to conclude there is no cookie fallback: it mocks the security context. Test with real session/browser credentials and the actual filter chain.

## 16. Testing directly through the edge: anti-spoofing evidence

Run tests only in staging/infrastructure you are authorized to test.

### 16.1. Curl examples against a public endpoint

```bash
# Positive: access the valid hostname owned by infrastructure.
curl -I 'https://portal.example.test/app/login'

# Negative: spoof RFC Forwarded / X-* from the Internet side.
curl -I \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=evil.example' \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: evil.example' \
  -H 'X-Forwarded-Port: 8080' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test/app/login'
```

What to verify:

- Response `Location`/absolute URLs contain no client-supplied `evil.example`, `:8080`, or `/admin`.
- IP allowlist rules do not treat the request as loopback.
- `Strict-Transport-Security`/`Set-Cookie` headers match public HTTPS policy (where those layers are configured to emit them).
- Diagnostic logs do not record `127.0.0.1` as a verified client IP.
- If the proxy rejects requests with conflicting headers, that can also be valid behavior per published policy.

`curl -I` uses HEAD, which may route differently from GET/POST. For state-changing actions, send the appropriate method and payload with test data; never test against systems outside your authority.

### 16.2. Testing direct-origin bypass

In a test environment where you control networking, attempt connecting to the **internal backend address from an unauthorized network**. Expect the connection to be blocked or gated by proper service identity/mTLS.

Knowing a public origin IP is not required; the goal is proving firewall/security group/NetworkPolicy controls work. If the backend remains directly reachable from the Internet, consider the trust boundary incomplete even if edge spoofing tests pass.

### 16.3. Multi-hop and infrastructure change tests

When CDN → LB → ingress exists:

- Send valid requests through the standard route and verify external host/proto/port.
- Try sending to the LB from a source outside the CDN IP/identity list; that path must not enjoy the same trust for forwarded metadata.
- Test requests with multi-element XFF including a forged leading loopback entry; effective IP must not come from untrusted segments.
- Compare forwarded metadata at each hop in controlled logs/tests (without logging secrets).
- Repeat tests after changing CDN ranges, ingress versions, or path rewriting.
- Whenever framework/native header handling changes after upgrades, re-verify URL and remote IP interpretation.

## 17. Diagnostic workflow for incidents

### 17.1. Redirect to `http://internal:8080`

`X-Forwarded-Proto`/`Host` may not be passed properly, Boot forwarding strategy may not be enabled, or requests may not traverse the expected proxy. Check public URL, trusted headers at ingress, request observed by Servlet/WebFlux, and whatever builds `Location`. Never fix by disabling CSRF or opening wildcard CORS.

### 17.2. Redirect to unknown domain or reset email host altered

Suspect host poisoning: inspect default vhost/host allowlist, whether spoofed client `Forwarded`/`X-Forwarded-Host` slipped through, and whether the backend has direct exposure. For sensitive links, use a controlled canonical base URL and evaluate security impact if bad links were already issued.

### 17.3. HSTS missing on public HTTPS

The backend may see HTTP due to unrestored public scheme, or HSTS may be owned at the edge rather than the Spring Security chain. Distinguish backend responses from browser-received responses, check `isSecure` and header writers. Never treat missing HSTS as proof that CSRF is disabled.

### 17.4. Logged IP is always ingress or suddenly `127.0.0.1`

If only the ingress IP appears, trusted-proxy real-IP config may be missing. If loopback appears from the Internet, suspect code reading unverified `X-Forwarded-For` or overly wide trusted ranges. Inspect remote socket, trust list, and XFF chain; do not replace with taking the first element.

### 17.5. CORS preflight 403 while curl POST works

`Origin` is the caller source, not `X-Forwarded-Host`. CORS preflight typically sends OPTIONS without bearer/session credentials. Inspect CORS allowlist, methods/headers, credential policy, and CORS ordering relative to security filters; never treat CORS as a substitute for CSRF.

### 17.6. Browser POST returns 403 CSRF after ingress change

Check path rewrite, cookie `Domain/Path/SameSite/Secure`, CSRF token repository, `X-Forwarded-Prefix`, and security chain matchers. The POST may be hitting another chain or the proxy may be dropping cookies/tokens; never apply `csrf.disable()` globally to work around it.

### 17.7. Unusual URL blocked by `StrictHttpFirewall`

The HTTP firewall may reject paths/encodings before CSRF matchers run. Never loosen the firewall just to let requests pass; inspect the raw URL, proxy rewrite, normalization, and actual filter logs. The firewall does not validate client IP or forwarded host even when the path is valid.

### 17.8. MockMvc test passes yet production still suffers header spoofing

There is no contradiction. MockMvc only tests how the framework **consumes** metadata; it does not run CDN/LB/ingress. Add negative tests through the edge, block direct backend access, and verify trusted proxy settings in production.

## 18. Case study: new CDN and broken trust chain

Initial system:

```text
Internet -> Nginx edge TLS -> Spring Boot :8080
```

Nginx sets a fixed `X-Forwarded-Host` and `X-Forwarded-Proto=https`, while the backend is internal only. Later, infrastructure adds a CDN:

```text
Internet -> CDN TLS -> Nginx ingress -> Spring Boot :8080
```

Operations switches to:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
```

and opens the origin IP so both the CDN and the Internet can connect directly.

After deployment:

- An Internet request spoofing `X-Forwarded-For: 127.0.0.1` passes an IP allowlist.
- Password reset links can point to `evil.example`.
- Login redirects occasionally return HTTP instead of HTTPS.
- Browser clients hit CORS errors, and POSTs sometimes enter the wrong security chain after rewrites.

### Questions

1. At which points was the trust boundary broken?
2. How should scheme/host/IP determination be divided between CDN and Nginx?
3. Can enabling `server.forward-headers-strategy=framework` alone fix this?
4. Which tests must run before considering the new configuration safe?
5. Are CSRF and CORS the same issue as header spoofing?

### Answer analysis

1. The origin is directly exposed, Nginx uses client-declared headers for forwarded host/proto, and XFF is appended unchecked. The application consumes untrusted metadata as verified truth.
2. The authoritative CDN or edge must verify public TLS/host and IP source, stripping Internet headers; Nginx should accept traffic only from the trusted CDN, apply real-IP/trusted-upstream policy, and emit consistent metadata to Spring.
3. No. `framework` helps Spring read metadata; it **does not validate its authenticity**. With forged headers, that setting makes it even easier for the backend to consume malicious data.
4. Negative tests for loopback XFF, spoofed forwarded host/proto/port/prefix, and direct-origin bypass; positive tests for HTTPS redirects/OAuth callbacks, cookies/HSTS, path rewrite/security chains, cookie session POST CSRF missing/invalid/valid tokens, and origin-based CORS preflight.
5. No. Header spoofing is a trust boundary flaw; CORS governs cross-origin browser read/request permissions; CSRF verifies request intent when ambient credentials exist. The three layers interact but never replace each other.

**Case takeaway:** Expanding proxy topology is a security change. Do not touch only application config; restore the trust chain at the edge and network boundary, then retest all downstream effects in Spring Security.

## 19. Checklist for code review / CI

- [ ] Diagram covers all hops: Internet → CDN/LB → ingress → backend, showing TCP source and TLS at each hop.
- [ ] One authoritative hop is defined for public scheme/host/port/prefix.
- [ ] `Host`/`:authority`, caller `Origin`, and `Forwarded`/`X-Forwarded-*` metadata are distinguished.
- [ ] Edge validates host/vhost and never reflects arbitrary hosts into absolute links.
- [ ] Edge strips/overwrites untrusted client-sent forwarding metadata.
- [ ] `Forwarded` and `X-Forwarded-*` do not conflict; precedence is tested on the stack.
- [ ] `$http_x_forwarded_*` is never used as authoritative data without a trusted source.
- [ ] Spoofed client XFF is never appended onto and read via the first element as client IP.
- [ ] Trusted proxies/CIDRs/service identities are configured per real topology, never relying solely on private IPs.
- [ ] Backend cannot be reached directly from the Internet or has equivalent infrastructure auth.
- [ ] Effective client IP and remote socket IP are verified as separate fields.
- [ ] Raw XFF/Forwarded headers are never used as authentication or admin authorization conditions.
- [ ] Public HTTPS/host/port/prefix are applied properly to redirects and OAuth2/OIDC callbacks.
- [ ] Negative tests cover Host poisoning, forwarded host/proto/port/prefix, and XFF spoofing via the edge.
- [ ] Negative tests cover direct-origin bypass using authorized network controls.
- [ ] Multi-hop/real-IP tests run whenever adding or changing a CDN/load balancer.
- [ ] Spring Boot `framework`/`native`/`none` is chosen intentionally with no double metadata transformation.
- [ ] Servlet `ForwardedHeaderFilter` or native container handling is properly tested.
- [ ] WebFlux `ForwardedHeaderTransformer` is properly tested.
- [ ] Remove-only is not placed after a native component that already processed forged metadata.
- [ ] Public URLs on both default and custom ports are tested if used.
- [ ] `Secure/HttpOnly/SameSite/Domain/Path` cookies match browser URLs and session policy.
- [ ] CSRF remains mandatory for unsafe browser requests using session/JWT cookies.
- [ ] CORS allowlist relies on valid caller `Origin`, not inferred from `X-Forwarded-Host`.
- [ ] HSTS/CSP/security headers are verified at their owning layer without assuming they replace the trust boundary.
- [ ] HTTP firewall/path rewrites/security matchers are tested against real request URIs.
- [ ] MockMvc/WebTestClient framework tests are **never** presented as proof of edge anti-spoofing.
- [ ] Diagnostic logs include IP source/trust level and omit tokens, cookies, and secrets.
- [ ] Review triggers exist whenever host, certificates, CDN, LB, ingress, service mesh, proxy trust ranges, or Spring versions change.

**Remember:** **Forwarded headers are proxy-forwarded data, not security proof in themselves.** Verify that requests traversed the right trusted edge, strip/overwrite untrusted values, shield the backend from direct access, and establish clear per-hop rules. Only then should Servlet `ForwardedHeaderFilter` or WebFlux `ForwardedHeaderTransformer` consume metadata to restore public URLs and client IPs. Testing **both accurate parsing and anti-spoofing** is mandatory before trusting downstream Spring Security decisions.
