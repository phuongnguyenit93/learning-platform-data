# Forwarded Headers, Public Origin, and Trusted Proxy Boundaries

## 1. The Problem: Backend Sees HTTP While Users Access HTTPS

An Orders REST API is deployed behind a reverse proxy:

~~~text
Browser                       Reverse proxy                 Spring Boot
https://api.example.com       TLS :443                      HTTP :8080 (private)
          |---------------------->|------------------------------>|
          |  POST /api/orders     |   POST /api/orders             |
          |                       |   Host: api.example.com        |
          |                       |   X-Forwarded-Proto: https    |
          |<----------------------|<------------------------------|
~~~

If Spring looks only at the internal socket, it may assume the scheme is **http**, the port is **8080**, and the host is an internal address, producing:

~~~http
HTTP/1.1 201 Created
Location: http://orders-service:8080/api/orders/42
~~~

This link is broken for external clients. A naive fix is to always trust any **X-Forwarded-Host** or **Forwarded** header on the request. However, an attacker can send:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
X-Forwarded-Host: attacker.example.net
X-Forwarded-Proto: https
~~~

If that header passes unchecked through the proxy to the backend, the server may generate a **Location** pointing to the attacker's domain, build malicious account recovery links, mischeck **Origin** during CSRF validation, misclassify client IPs, or corrupt OAuth/OIDC redirects. This is **host/forwarded-header spoofing**; it is not merely a URL formatting glitch.

This lesson belongs to the **Deployment and Operations** chapter of the **INTEGRATION_API_REST** module: REST design around HTTP resources/URIs/methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, authN/authZ, error handling, and testing in Java/Spring. The focus is **delivering public origin information safely into the backend through genuinely trusted proxies**, rather than trusting every header simply because the app sits behind a gateway.

**Objectives:** distinguish Host, Forwarded, and X-Forwarded-*; define trust boundaries; configure ingress and Spring Boot consistently; generate URLs/redirects/cookies with the correct public origin; handle multiple proxies; and test header spoofing, HTTPS, tenant/security controls, and misconfiguration operations.

## 2. Distinguishing Network Address, Authority, and Public Origin

A request passing through a proxy involves at least four concepts:

| Property | Example | Meaning |
| --- | --- | --- |
| **Public origin** | https://api.example.com | Scheme + host + port used by external clients; required for absolute links, redirects, and certain security checks. |
| **HTTP Host / :authority** | api.example.com | Authority sent by the client in HTTP/1.1 or HTTP/2; **not automatically trustworthy**. |
| **Remote peer address** | Ingress/sidecar IP | Direct TCP peer IP seen by the backend, not necessarily the client IP. |
| **Internal upstream** | http://orders-service:8080 | Internal backend network address; must not leak into public URLs. |

**Forwarded headers are proxy-supplied metadata**; they do not prove user identity. AuthN/AuthZ must rely on verified credentials, scopes, and per-order permissions—never solely on client IP or caller-asserted host values.

### 2.1. Two Request Directions

- **Inbound**: external caller hits a public URI → proxy routes to the service, possibly altering scheme/host/prefix.
- **Outbound response**: the service must generate **Location**, links, callback URLs, or cookies with a **verified** public context. Where absolute URLs are unnecessary, prefer **relative references** per contract to reduce infrastructure coupling.

If the proxy rewrites paths—e.g., external **/shop/api/orders** while the backend sees only **/api/orders**—you also need to manage the **external path prefix**; fixing scheme/host alone does not guarantee the path is right. Prefer uniform routing, or configure the exact path prefix at trusted ingress and test URI construction.

## 3. Standard Forwarded Header vs. X-Forwarded-* Headers

### 3.1. Forwarded per RFC 7239

The **Forwarded** header carries standard parameters:

~~~http
Forwarded: for=203.0.113.10;by=192.0.2.7;proto=https;host=api.example.com
~~~

- **for**: address or identifier of the node sending before the proxy.
- **by**: identifier of the proxy interface receiving the request.
- **proto**: external scheme known to the proxy, e.g., https.
- **host**: authority observed by the proxy, e.g., api.example.com:443.

A request crossing multiple proxies can hold a **comma-separated** list of elements:

~~~http
Forwarded: for=203.0.113.10;proto=https;host=api.example.com,
           for=192.0.2.7;proto=http;host=orders-gateway.internal
~~~

This is a logical two-hop example and does not assert that **every proxy populates every field**. Parameters may be quoted, IPv6 uses quotes and brackets, and elements may carry obfuscated/unknown identifiers. **Never naively split by commas/semicolons and take the first value**: quoted-string syntax needs a compliant parser, and **a syntactically valid header can still be spoofed**.

### 3.2. Common X-Forwarded-* Family

| Header | Example | Purpose / Warning |
| --- | --- | --- |
| **X-Forwarded-For** | 203.0.113.10, 192.0.2.7 | List of IPs along proxies; leftmost is not necessarily trustworthy. |
| **X-Forwarded-Proto** | https | Externally observed scheme, crucial when TLS terminates at proxy. |
| **X-Forwarded-Host** | api.example.com | Original host; enables host poisoning if client-controlled. |
| **X-Forwarded-Port** | 443 | Public port; prevents :8080 from appearing in URLs. |
| **X-Forwarded-Prefix** | /shop | External URI prefix if proxy rewrites path; non-standard, framework/proxy-dependent. |
| **X-Real-IP** | 203.0.113.10 | Convention of some proxies for client IP, untrusted unless written by a trusted hop. |

**Forwarded and X-Forwarded-* can coexist.** If they conflict, never guess from the request which one is "more right". Pick **one canonical contract between ingress and app**, strip unused variants, or normalize both from the same verified source before the backend sees them. Frameworks may prioritize one header family differently than expected; make this a test case.

### 3.3. Example: Internal HTTP Preserving HTTPS Context for Backend

~~~http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Port: 443
X-Forwarded-For: 203.0.113.10
~~~

If the app **accepts traffic only from controlled ingress** and ingress just rebuilt these headers from trusted data, Spring can use them to determine the public origin. If the backend is still directly reachable from the Internet, this request **cannot be trusted**, even if the values look plausible.

## 4. Trust Boundary Lives at the Proxy, Not in Header Names

~~~mermaid
flowchart LR
    U["Internet / untrusted client"] --> E["Edge proxy: verify Host, TLS"]
    E -->|"Overwrite forwarding metadata"| I["Internal ingress: trusted hop"]
    I -->|"Private network / mTLS"| S["Spring Orders API"]
    X["Attacker"] -.->|"Blocked from direct :8080 access"| S
~~~

**Design principle:** only proxies on a trusted list, over protected networks/connections, may attach metadata that the app trusts. **Before trusting, the proxy must strip or overwrite any headers clients could spoof.** Simply configuring Spring to read headers does not create this boundary.

### 4.1. Steps to Lock Down the Trust Boundary

1. **Block direct paths** from the Internet to the backend (firewall, security group, Kubernetes NetworkPolicy/Service exposure, mTLS, or equivalent network controls). Prevent requests from bypassing controlled ingress.
2. Edge validates **TLS/SNI and Host/:authority** against a domain/route allowlist; mismatched domains are rejected, never reflected into absolute links.
3. At the **first trusted hop**, strip client-received Forwarded/X-Forwarded-* headers, then **overwrite** them with proxy-verified data; multiple internal hops must share consistent append/normalization rules.
4. Only backends within the protected zone read the normalized headers; the app should also maintain an allowlist of public origins/redirect destinations for sensitive operations.
5. Test sending spoofed headers from outside the edge; verify the proxy prevents spoofed values from reaching the backend or altering behavior.

**A proxy cannot be deemed trusted merely because a request carries a Forwarded header.** Remote peer IP can help verify within a protected network, but you must also verify network boundaries, actual LB/sidecar settings, and unusual routing paths.

### 4.2. Multi-Proxy Chains and X-Forwarded-For

Suppose client **203.0.113.10** sends a spoofed **X-Forwarded-For: 198.51.100.66**, the edge proxy appends the IP it actually sees, and ingress appends further:

~~~text
Attacker sends:        198.51.100.66
Edge may append:       198.51.100.66, 203.0.113.10
Ingress appends:       198.51.100.66, 203.0.113.10, 192.0.2.7
App sees TCP peer:     192.0.2.8
~~~

If the app trusts the **leftmost IP**, it trusts the spoofed **198.51.100.66**. One analysis pattern for systems with an accurate trust list starts at the **direct TCP peer**, walks backward past confirmed trusted proxies, and takes the **nearest untrusted address** on the left. Chain length, IPv6/port syntax, and CIDR lists must match the implementation. **Simpler and safer**: the first edge strips client-supplied headers and rebuilds the chain, while subsequent hops only append from trusted peers.

**Client IP is not identity:** NAT, VPNs, CGNAT, mobile carriers, and load balancers make many users share one IP. Rate limiting can combine verified user/API keys with network signals; never use raw X-Forwarded-For as the sole key for authorization, auditing, or MFA bypass.

### 4.3. Difference Between "Proxy-Aware" and "Trusting Every Proxy"

| Configuration | Risk |
| --- | --- |
| Public backend with ForwardedHeaderFilter enabled | Clients dictate scheme/host/prefix when the server builds URLs. |
| Ingress appends to client's X-Forwarded-For | Leftmost IP can be arbitrarily forged by attackers. |
| X-Forwarded-Host copies arbitrary Host | Easy to generate Location/callback URLs pointing to foreign domains. |
| Trust only **direct proxy** IPs, checking prior hop CIDRs | Can derive accurate client IP if chain and parser are consistently configured. |
| Edge strip/overwrite + network deny direct backend + app canonical host | Minimizes surface area with clear trusted data sources. |

If TLS terminates at a **CDN** while the next NGINX receives HTTP, using NGINX's **$scheme** for X-Forwarded-Proto produces **http** even though the public site is HTTPS. Validate the CDN source and preserve/replace the scheme from that verified source; **never blindly accept an https header sent by arbitrary clients**. The same applies to port, prefix, IP, and Host.

## 5. Reverse Proxy Configuration: Overwrite from a Verified Source

### 5.1. Example: NGINX as the Sole TLS Edge

Assume NGINX **directly receives public TLS** for the single domain **api.example.com**, proxying to Spring at **orders-service:8080** over a private network with no CDN in front. Illustrative configuration:

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.com;
    ssl_certificate     /etc/nginx/tls/api.crt;
    ssl_certificate_key /etc/nginx/tls/api.key;

    location / {
        proxy_pass http://orders-service:8080;
        proxy_http_version 1.1;

        # Discard client-supplied Forwarded values.
        proxy_set_header Forwarded "";
        proxy_set_header Host api.example.com;
        proxy_set_header X-Forwarded-Host api.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Valid only when NGINX is the first edge and TCP peer is the client.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Prefix "";
    }
}
~~~

**Must be added in real infrastructure:** certificate/TLS policy, a default virtual host **rejecting unknown Host/SNI**, safe HTTP-to-HTTPS redirects on allowed hosts, request size/timeout limits, upstream health checks, and network deny rules blocking direct backend access. **server_name** in a single server block does not replace default host validation. NGINX omits headers set to empty strings when proxying upstream; setting **Forwarded ""** and **X-Forwarded-Prefix ""** removes client-provided headers.

At this single edge, **$remote_addr** is the external peer NGINX directly sees. If a CDN/LB sits in front, that value is typically the **CDN/LB IP**, not the user's IP. Never fix that by blindly trusting the caller's X-Forwarded-For; configure trusted upstream IP ranges, parse a verified chain, or configure the CDN to **overwrite** headers and pass normalized metadata onward.

### 5.2. CDN → Load Balancer → Ingress → App Topology

Before enabling forwarded-header handling in Spring, answer:

| Deployment question | What to verify |
| --- | --- |
| Who is the **public TLS terminator**? | At CDN, LB, or ingress; which trusted hop supplies **public scheme**? |
| Which hop may write **Host/Forwarded/X-Forwarded-***? | Are client-supplied headers stripped at the first trust boundary? |
| Can the backend be called directly? | VPC firewall, NetworkPolicy, security group, mTLS, or mesh policy. |
| Who manages **trusted proxy IP ranges**? | Update process when autoscale/CDN changes ranges, cross-checked against real addresses. |
| Is **prefix** or port rewritten? | Public path/port mapping to internal path/port and restoration method. |
| Are there multiple **public hosts**/tenants? | Trusted domain allowlist/mapping, never reflecting arbitrary request hosts. |

**X-Forwarded-Proto=https** must reflect the scheme the browser used on the public endpoint, **not** merely the LB→NGINX hop scheme. TLS between internal hops should still be enabled when required by network security and organizational policy; "TLS at the edge" does not automatically protect traffic inside the VPC.

### 5.3. Avoid Mixing Forwarded and X-Forwarded-*

Ingress sometimes emits both:

~~~http
Forwarded: proto=http;host=attacker.example.net
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
~~~

If a filter prefers **Forwarded** while dashboards/operators inspect **X-Forwarded-***, behavior diverges from expectations. Either **strip unused Forwarded** or normalize both families from the same verified source. Test conflicting header families; a green happy-path response does not prove a solid trust boundary.

## 6. Spring Boot: NATIVE, FRAMEWORK, and NONE

Spring Boot provides the **server.forward-headers-strategy** property. On compatible stacks and containers, the three choices work as follows:

| Value | Approach | Notes |
| --- | --- | --- |
| **none** | Does not reconstruct public origin from forwarded headers. | Sensible when the app terminates TLS directly or refuses to trust these headers. |
| **native** | Uses servlet container/server capabilities (e.g., Tomcat RemoteIpValve). | **trusted/internal proxy and protocol header** options are container-specific and must be tested. |
| **framework** | Uses Spring Framework components such as **ForwardedHeaderFilter** (Servlet) or equivalent transformer (reactive). | Does not verify trusted proxies over the network; **must sanitize at ingress**. |

Spring Boot 3 / Spring MVC example behind the ingress configured in Section 5:

~~~yaml
server:
  port: 8080
  forward-headers-strategy: framework

app:
  public-base-url: https://api.example.com/
~~~

**framework does not mean "Spring authenticated every proxy's IP."** It translates already-trusted headers into **request scheme, server name/port, request.isSecure, and link builders**. Enabling this when clients can still reach the backend directly and inject headers is a security risk. App containers should only expose internal ports.

With **native**, consult your server's documentation and configure explicit trust lists rather than assuming all private-network proxies are trustworthy. With **none**, raw request headers remain visible, though Spring will not use them automatically to build origins; custom code manually reading headers can still introduce bugs if it skips source validation.

### 6.1. ForwardedHeaderFilter on Servlet: Ordering Matters

If the application registers the filter manually instead of using Boot auto-configuration, Spring MVC provides **ForwardedHeaderFilter**:

~~~java
import org.springframework.web.filter.ForwardedHeaderFilter;

ForwardedHeaderFilter filter = new ForwardedHeaderFilter();
// Once registered in the pipeline, the filter wraps request/response
// based on Forwarded / X-Forwarded-*.
~~~

This illustrates the API and **does not ask you to register a second bean** when Boot already auto-configures it. The filter must run early enough before components needing scheme/host, including redirect/URL building and request-context-dependent security decisions. **Do not arbitrarily enable both native and framework processing together**, which risks double processing or unpredictable header precedence.

If the app **does not trust forwarded headers**, the filter offers **removeOnly** to **strip headers** without using them to build URLs:

~~~java
ForwardedHeaderFilter removeUntrusted = new ForwardedHeaderFilter();
removeUntrusted.setRemoveOnly(true);
~~~

Remove-only mode helps when the app needs no public origin reconstruction from requests; **it does not replace ingress security**. Make an explicit choice: **trust/sanitize from proxy**, or **strip/ignore** and use configured canonical URLs. Using the framework filter alongside custom raw-header application code creates two diverging paths; audit both.

### 6.2. Spring WebFlux and Reactive Servers

In WebFlux, the counterpart is **ForwardedHeaderTransformer** at the server adapter. Boot's **framework** strategy configures stack-appropriate handling. Whether Servlet or WebFlux, the **security boundary remains ingress and network**, not the transformer class. If a gateway/sidecar rewrites paths, test routers/prefixes and generated URLs over the live transport rather than relying on single-class unit tests.

### 6.3. Do Not Infer Client IP from Servlet API Without Understanding Filters

**HttpServletRequest.getRemoteAddr()** initially returns the direct peer. After native or proxy-aware processing, containers may rewrite what that API returns; never mix it with manually reading **X-Forwarded-For**. Establish one **verified client IP** source at ingress and log/forward it in a controlled manner. When rate-limiting by IP, test spoofed XFF, IPv6, multiple hops, NAT, and proxy ranges.

## 7. Public URL: Canonical Config or Request-Derived URL?

### 7.1. Prefer Relative URIs When the Contract Permits

For **201 Created**, the **Location** header may be a relative reference:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"itemId":"sku-42"}

HTTP/1.1 201 Created
Location: /api/orders/42
Content-Type: application/json

{"id":"42","status":"CREATED"}
~~~

This shows **consecutive request and response messages** to depict the contract, not a single HTTP message. Clients resolve relative Locations against the request URI. This avoids leaking **http**, **:8080**, or internal hosts into responses, and avoids echoing caller-supplied Hosts. Verify that clients/SDKs/OpenAPI handle relative Locations and that public path prefixes remain intact. If the contract mandates absolute URIs, choose a public origin source with clear guarantees.

### 7.2. Java/Spring Creating Location Independently of Raw Headers

~~~java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record NewOrder(UUID id, String status) {}

interface OrderCreateService {
    NewOrder createAuthorized();
}

@RestController
@RequestMapping("/api/orders")
class OrderCreateController {
    private final OrderCreateService service;

    OrderCreateController(OrderCreateService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<NewOrder> create() {
        NewOrder order = service.createAuthorized();
        URI location = URI.create("/api/orders/" + order.id());
        return ResponseEntity.created(location).body(order);
    }
}
~~~

This snippet only illustrates Location; **createAuthorized** in production must enforce authentication, tenant/object authorization, input validation, and idempotency/transactions per contract. Some servlet layers, gateways, or proxies may rewrite Location; **verify the final response outside the edge**, not just in MockMvc.

### 7.3. Sensitive Absolute URLs Should Use Configured Public Base URL

**OAuth/OIDC redirect_uri**, payment callbacks, email verification links, password resets, and signed URLs normally require absolute URLs. **Never construct them from arbitrary request Host or X-Forwarded-Host values**. Spring Boot example:

~~~yaml
app:
  public-base-url: https://api.example.com/
~~~

~~~java
import java.net.URI;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
class PublicOrderLinks {
    private final URI publicBase;

    PublicOrderLinks(
            @Value("${app.public-base-url}") URI publicBase) {
        if (!"https".equalsIgnoreCase(publicBase.getScheme())
                || publicBase.getHost() == null
                || publicBase.getUserInfo() != null) {
            throw new IllegalArgumentException(
                    "Public base URL must be an approved HTTPS origin");
        }
        this.publicBase = publicBase;
    }

    URI order(UUID id) {
        return publicBase.resolve("api/orders/" + id);
    }
}
~~~

**In production**, `publicBase`'s host must be checked against a **trusted allowlist/registry**, not merely checked for HTTPS as in this minimal snippet; the URI needs a trailing **/** when calling **resolve** with relative paths. The snippet assumes the API lives at the root domain without a public prefix. For multi-tenancy, map tenant → allowed origin from a **verified registry**, never from arbitrary Host/query parameters. OAuth **redirect_uri must match the URI registered** at the Authorization Server; never dynamically construct callbacks from headers.

### 7.4. When Are Request-Derived URLs Appropriate?

Spring **ServletUriComponentsBuilder** and similar APIs can construct absolute URIs from requests processed by ForwardedHeaderFilter. Use them only if **the backend cannot be reached directly**, ingress sanitizes/overwrites headers, public hosts are allowlisted, and scheme/port/prefix are thoroughly tested. For sensitive links with a clear canonical domain, explicit configuration is safer, easier to audit, and less fragile across hops.

## 8. Security Surfaces Affected by Wrong Public Origin

| Component | When forwarded metadata is spoofed/wrong | Proper control |
| --- | --- | --- |
| **Location/Link** | Emits http/:8080 or attacker host. | Relative URI/canonical public base, Host allowlist. |
| **OAuth/OIDC callback** | Generates wrong host/port redirect_uri or routes to another domain. | Exact registered redirect URIs; never read raw Host. |
| **Password reset/email link** | Sensitive link points to attacker-chosen domain. | Canonical origin config, never reflect headers. |
| **Secure cookie** | Wrong request.isSecure may cause custom code to drop cookie flags. | Explicit Secure/HttpOnly/SameSite flags, accurate edge TLS. |
| **HSTS/redirect** | HTTPS redirect loops or URL downgrade. | TLS/redirect policy at trusted edge, HSTS on eligible domains. |
| **CSRF Origin checking** | Server compares Origin against base URL built from spoofed Host. | Allowlist registered external origins; proxy normalization. |
| **CORS** | CORS allowlist echoes Origin/Host, granting unintended access. | Explicit origin allowlist, no wildcard with credentials. |
| **IP rate limit/audit** | Attacker picks arbitrary IP via X-Forwarded-For. | Verified peer/client IP via trusted chain list. |
| **Tenant routing** | Arbitrary Host switches tenant/branding. | Domain → tenant registry, resource authorization checks. |
| **HTTP cache/CDN** | Cache poisoning via Host, wrong variant/scheme/prefix. | Cache key/Host allowlist/Vary/tenant scope; protect private data. |

### 8.1. OAuth Callbacks and Redirects Must Never Trust Request Host

Anti-pattern to avoid: client sends a spoofed Host, and the app constructs a password-reset link or **redirect_uri** by concatenating request.getScheme() and request.getServerName() before emailing the user. Even though a proxy can help reconstruct valid URLs, that path still requires **trusted ingress**. If the system has one public domain, using an approved **app.public-base-url** for these links sharply lowers host-header poisoning risk.

If a redirect endpoint accepts a **returnUrl/next** parameter, validate the redirect destination separately (allowlist, internal paths, no open redirects); valid forwarded metadata does not make a `next` parameter safe. For **301/302/307/308**, watch HTTP method semantics when clients follow redirects: redirecting a POST elsewhere can leak bodies/credentials or repeat side effects. Never use redirects to mask broken public origins and never forward Bearer tokens outside the trust boundary.

### 8.2. Cookies/Sessions, CSRF, and HTTPS Offload

The proxy may terminate HTTPS while the backend receives internal HTTP. To protect browser sessions, configure **Secure**, **HttpOnly**, and **SameSite** per flow and serve public origins strictly over HTTPS. Under TLS offload, **server.servlet.session.cookie.secure=true** may be needed so cookies do not rely on inferring request.isSecure from the internal socket:

~~~yaml
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
~~~

**SameSite does not replace CSRF tokens** when browsers automatically attach cookies. Cookie flags do not fix open redirects or host poisoning. If an app is a **Bearer-only** Spring Security resource server, do not inadvertently switch authentication to cookies just because a proxy adds X-Forwarded-Proto; both mechanisms carry distinct risks.

### 8.3. HTTP Caching, Canonical Origin, and Private Data

A wrong public origin can corrupt cache keys, Location/Link headers, or HATEOAS navigation; for multi-tenant APIs, sensitive data must never be shared in cache purely by path when permissions or hosts differ. HTTP **ETag/Cache-Control/Vary** and CDN rules must align with allowed hosts, Authorization, cookies, and tenant boundaries. Never treat Host as proof of tenant ownership without checking a registry; never return **304 Not Modified** for another tenant's representation.

### 8.4. Logging Properly Without Leaking Data

At the edge, log **request ID, verified virtual host, peer IP, policy-verified client IP, TLS protocol, upstream, duration, and status**. The application logs **route template**, status, trace ID, and latency; log client IP only when derived from a verified source and permitted by privacy policy. **Never log full Authorization headers, cookies, tokens, personal payloads, or raw untrusted Forwarded chains** into logs or metrics.

Headers can be long, contain unusual newlines/quotes, or span many hops; cap header sizes at ingress, use structured logging, and guard against log injection. For metrics, **never use URLs, raw Hosts, or IP addresses as high-cardinality labels**.

## 9. Testing Spring: Accepting Valid Metadata Without Confusing It for Trust

### 9.1. MockMvc Only Tests Parsers/Filters, Not Network Proxies

Unit/MockMvc tests aim to prove **ForwardedHeaderFilter** uses metadata to reconstruct public scheme/host/port per contract. Example test-only controller:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

@RestController
class PublicUrlProbeController {
    // Test-fixture only; never expose debug endpoints in production.
    @GetMapping("/_test/public-link")
    String publicLink(HttpServletRequest request) {
        return ServletUriComponentsBuilder
                .fromCurrentContextPath()
                .path("/api/orders/42")
                .build()
                .toUriString();
    }
}
~~~

With Spring MVC Test, register the filter **explicitly**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.filter.ForwardedHeaderFilter;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ForwardedHeaderFilterTest {
    private final PublicUrlProbeController controller =
            new PublicUrlProbeController();

    @Test
    void trustedFixtureReconstructsHttpsPublicOrigin() throws Exception {
        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(controller)
                .addFilters(new ForwardedHeaderFilter())
                .build();

        mvc.perform(get("/_test/public-link")
                .header("X-Forwarded-Proto", "https")
                .header("X-Forwarded-Host", "api.example.com")
                .header("X-Forwarded-Port", "443"))
            .andExpect(status().isOk())
            .andExpect(content().string(
                    "https://api.example.com/api/orders/42"));
    }

    @Test
    void withoutFilterDoesNotUseUntrustedHeaders() throws Exception {
        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(controller)
                .build();

        mvc.perform(get("/_test/public-link")
                .header("X-Forwarded-Proto", "https")
                .header("X-Forwarded-Host", "attacker.example.net"))
            .andExpect(status().isOk())
            .andExpect(content().string(
                    "http://localhost/api/orders/42"));
    }
}
~~~

This tests **header-processing functionality**, not spoofing defense. In the first test, if you call MockMvc directly passing an **attacker's host**, the filter will build the attacker URL—because the filter itself **cannot prove the sender is a trusted proxy**. Only tests **through the real edge/network** (Section 10) prove external requests cannot dictate values.

With **server.forward-headers-strategy=framework** in Boot integration tests, Boot may auto-register the filter, so **do not manually add a duplicate filter** causing double processing; verify the active config path and filter order with dedicated context tests. When using the **native** strategy, test against the real container/remote-IP configuration, as standalone MockMvc does not simulate Tomcat's RemoteIpValve.

### 9.2. Verifying Location Independence from Arbitrary Hosts

Using **OrderCreateController** from Section 7, mock a fixed order UUID and test two requests:

~~~text
POST /api/orders, Host: api.example.com
POST /api/orders, Host: attacker.example.net, X-Forwarded-Host: attacker.example.net

Expected from relative-Location controller:
  201 Created
  Location: /api/orders/<same-order-id>
~~~

Note that in Java **the service fixture must return the exact same ID** and tests must satisfy authentication/CSRF per the security chain when endpoints are protected. This proves the controller **does not depend on Host**, but **does not replace** testing that ingress rejects unknown Hosts. When Spring or a proxy rewrites Location to absolute, end-to-end edge tests must verify that output too.

## 10. Integration Testing Through Proxies: Real Spoofing Defense

### 10.1. HTTP Boundary Test Matrix

| ID | Request/protocol | Verifiable expectation |
| --- | --- | --- |
| P01 | Call valid public HTTPS host | No redirect to http, internal host, or port 8080. |
| P02 | Client sends **Forwarded: host=attacker.example.net;proto=http** | Ingress strips/overwrites; Location/callbacks/cookies follow policy. |
| P03 | Client sends arbitrary **X-Forwarded-Host/Proto/Port** | No attacker links produced; backend receives only verified ingress metadata. |
| P04 | Client spoofs **X-Forwarded-For: 127.0.0.1** | Not treated as localhost, does not bypass quotas/allowlists. |
| P05 | **Unknown Host/:authority** or TLS SNI mismatch | Rejected at edge or returns host error per policy (e.g., 400/421); no business execution. |
| P06 | Direct call to **orders-service:8080** from external network | Unreachable due to network boundary, not merely a controller 403. |
| P07 | Conflicting **Forwarded** and **X-Forwarded-*** | Only the chosen canonical source affects the app; zero ambiguity. |
| P08 | Multi-proxy chain, IPv4/IPv6, node/CDN range changes | Verified client IP skips spoofed entries, leaks no internal host/port. |
| P09 | External prefix **/shop** rewritten to internal path | Absolute Link/Location and routing preserve public prefix. |
| P10 | Edge TLS is HTTPS, app hop is HTTP | Secure cookies, HSTS/redirect policy, scheme, and public Location stay HTTPS. |
| P11 | OAuth/OIDC callback or password-reset link | Matches registered/canonical URI, never raw request Host. |
| P12 | Allowed vs. disallowed host/tenant | Only trusted mapped domains served; no tenant data leak. |
| P13 | 401/403/404/500 error handlers and CORS preflight | No wrong absolute Location/Link, CORS never relaxed by proxy headers. |

**Important:** never test only backend responses via localhost:8080. A system can be **right in MVC yet broken behind an LB or CDN**, and vice versa. Use the exact URL/port/TLS/path used by real clients, recording topology and post-ingress headers with restricted staging logging.

### 10.2. Example curl Sending Spoofed Headers to Authorized Staging

~~~bash
curl -i 'https://api.example.com/api/orders/42' \
  -H 'Forwarded: for=127.0.0.1;proto=http;host=attacker.example.net' \
  -H 'X-Forwarded-Host: attacker.example.net' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Port: 8080' \
  -H 'X-Forwarded-For: 127.0.0.1'
~~~

Depending on the endpoint, a request without a Bearer token may return **401** rather than 200. Check **HTTP headers, audit traces/verified host, and absence of side effects**. Never use curl -k to bypass TLS verification as a TLS check method. Never put production tokens in logs/terminal history; run tests only against authorized test environments and paths.

Another check is calling with an **unlisted domain** or unknown Host/:authority. Results depend on infrastructure and certificate/SNI setup; never mark a test "passed" just because the service returned 200 while Location contained an arbitrary host. **Edge Host controls** and **app origin controls** are complementary defenses.

### 10.3. Verifying Client IP Behavior Across Multiple Hops

In staging, send requests covering:

- No client X-Forwarded-For, passing normally through the edge.
- Spoofed client X-Forwarded-For through the edge; verified IP must stay unchanged.
- Through CDN/LB/ingress matching real topology; detected IP must sit at the right position in the trusted chain.
- Via an unauthorized route bypassing the CDN or hitting the service directly; must be blocked.

If load-testing tools open many connections from the same NAT, **do not infer user identity solely from IP**. Prefer rate limiting by verified principal/API key, treating normalized IP as a secondary policy signal.

## 11. Diagnosing Deployment Failures

| Symptom | Hypothesis to check | Verification step |
| --- | --- | --- |
| Redirect from HTTPS to HTTP | TLS offload, wrong X-Forwarded-Proto, or Boot not processing headers. | Trace edge → backend; compare public URL with request.getScheme. |
| HTTP ↔ HTTPS redirect loop | Edge and app both redirect because they disagree on scheme. | Inspect 301/302/307/308, forwarded strategy, HSTS, and hop TLS. |
| Location contains :8080 or internal host | Upstream host/port used instead of public authority. | Check header overwrites, Boot strategy, URI builder/absolute URLs. |
| OAuth login reports redirect_uri mismatch | Wrong public scheme/host/prefix or callback URI differs from AS config. | Compare exact transmitted callback with registered redirect URI. |
| Session cookie not sent after login | Secure/SameSite/Domain/Path, HTTPS, cross-site/third-party rules. | Browser DevTools + Set-Cookie (keep session secret); check Origin/CORS separately. |
| Unexpected CORS or CSRF errors after new proxy | Origin compared against wrongly rebuilt scheme/host, CORS allowlist mismatch. | Browser preflight + actual request, proxy trust/headers, cookie path. |
| All clients logged as gateway IP | Proxy not forwarding IP or app sees only immediate peer. | Check ingress logs, trusted proxy config, XFF normalization. |
| Clients treated as 127.0.0.1 | App trusts raw external XFF/Forwarded. | Attempt spoofing on staging and audit allowlists/remote-IP parsers. |
| Links missing /shop prefix | Proxy rewrites path, missing X-Forwarded-Prefix, or builder lacks external context. | Compare edge URL vs. internal route; never trust client-supplied prefix. |

### 11.1. Investigation Workflow Without Leaking Secrets

1. **Document topology** and explicitly identify TLS termination points, each hop's IP, and internal/external paths.
2. Compare **public request URL** with the URL actually received by the backend; use request ID/trace ID instead of printing full cookies/Authorization headers.
3. Inspect **proxy header policies**: strip/overwrite/append, Host allowlist, chain, and network exposure.
4. Check **Spring forwarding strategy**, container/filter versions, and how the application constructs absolute URIs.
5. Run **negative tests** with client-spoofed Forwarded/Host/XFF, not just positive public HTTPS tests.
6. Retest OAuth callbacks, Set-Cookie flags, CORS/CSRF, and Location after changes; watch for sudden 3xx/4xx spikes.

Never "fix a redirect loop" by disabling HTTPS/HSTS or trusting all Forwarded headers. That trades an operational bug for a security vulnerability. Keep a rollback path ready for ingress changes that impact multiple APIs simultaneously.

## 12. Public Server URL in OpenAPI and Rollout Workflow

The API contract must also publish the **public address**, not an internal upstream port:

~~~yaml
openapi: 3.1.0
info:
  title: Orders REST API
  version: 1.0.0
servers:
  - url: https://api.example.com
    description: Public production origin
paths:
  /api/orders:
    post:
      operationId: createOrder
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the newly created order
              schema:
                type: string
                format: uri-reference
        '400':
          description: Invalid request
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
~~~

This is an **illustrative contract fragment**; full production OpenAPI specs need schemas, security schemes, and requestBody definitions. **servers.url** should come from approved release configuration, never dynamically from arbitrary request Host/X-Forwarded-Host values. For staging, publish the staging URL separately. If mounted under an external prefix, OpenAPI servers/paths must align so SDKs neither double-prepend nor drop prefixes. **format: uri-reference** allows Location to be a relative reference rather than forcing every Location to be absolute.

### 12.1. Forwarding Rollouts Must Not Rely Only on Unit Tests

A safe rollout workflow:

1. **Inventory proxies**: edge/CDN/LB/ingress/mesh, TLS termination, how each hop processes Host, Forwarded, and XFF.
2. **Lock policies**: allowed public hosts/schemes/ports, canonical base URI, trusted proxy ranges, single header family passed to backend.
3. **Close bypass paths**: lock down direct backend ports; verify network policies by testing external access instead of just reading YAML.
4. **Deploy ingress sanitization first**: strip client-sent headers, normalize from verified inputs; do not enable app trust before the edge is ready.
5. **Enable Spring strategy** fitting the servlet/reactive runtime, preventing double processing; verify final edge responses.
6. **Canary/compare**: verify HTTPS/Location, OAuth callbacks, cookies/CORS/CSRF, 3xx redirects, 4xx/5xx error rates, and tracing; keep rollback ready.

If an internal service accepts traffic from **multiple** different ingresses, every ingress must follow the same policy. A single "temporary" ingress passing raw client headers reopens the vulnerability for the entire application even when main ingresses are hardened.

## 13. Exercise: CDN, NGINX, and Password-Reset Links with Wrong Domain

**Scenario:** Users call **https://api.example.com** via a CDN TLS edge, then internal HTTP to NGINX, then Spring Boot :8080. NGINX currently sets:

~~~nginx
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

Spring Boot enables **server.forward-headers-strategy=framework**. The web team notices redirect URIs contain **http://**, and a password-reset email once contained a link to a foreign domain. A rate-limit rule reads the **first element** of X-Forwarded-For as the client IP. An admin wants to open port 8080 directly "to simplify debugging".

**Tasks:** (1) Identify at least five bugs/risks. (2) Draw the trust boundary and state which hops may build forwarded metadata. (3) Explain how to determine public proto, host, and client IP with a CDN in front of NGINX. (4) Fix reset link and Location generation. (5) List four automated negative tests for staging. (6) Decide whether to open port 8080 to the Internet and why.

**Guidance:**

- **$scheme on NGINX** is http because it receives traffic internally from the CDN; it is **not the public scheme**. Obtain HTTPS from the trusted CDN under strict policy or enforce a guaranteed canonical scheme.
- **$http_x_forwarded_host** echoes whatever header reached NGINX, which clients can control if the CDN fails to sanitize. Accept only **allowlisted and normalized** hosts, preferring static api.example.com when serving a single domain.
- **$proxy_add_x_forwarded_for** appends to spoofed client XFF headers; taking the leftmost IP is spoofable. Anchor the trust boundary at the CDN, define how the CDN overwrites headers, have NGINX verify the CDN source, and pass clean metadata to the app.
- Reset emails must **never** construct links from raw Host/Forwarded: use a **canonical public-base-url** or trusted tenant-domain registry. For **201 Location**, use relative URIs where appropriate; for absolute Links, enforce HTTPS, port, and prefix.
- **Never** open port 8080 publicly: it bypasses edge Host/TLS/header sanitization and lets frameworks trust client-injected headers.
- Negative tests: spoof **Forwarded/XFH** to check Location/links; spoof **XFF=127.0.0.1** to check rate limits; send unknown Host/SNI; attempt direct backend bypass; test HTTPS callbacks end-to-end; test conflicting Forwarded vs. X-Forwarded-*.

**Bonus exercise:** suppose the public API is served at **https://api.example.com/shop** while Spring only sees **/api/orders**. Design the prefix mapping and tests for Location, OAuth callbacks, and OpenAPI servers/paths to avoid emitting **/shop/shop/api/orders** or dropping **/shop**. Never allow clients to define X-Forwarded-Prefix.

## 14. Release Checklist and Conclusion

- [ ] Accurately mapped **client → CDN/LB → ingress/mesh → Spring**, knowing where TLS terminates.
- [ ] **Backend unreachable directly** from untrusted zones; verified real firewall/NetworkPolicy/mTLS rules.
- [ ] Edge **strips or overwrites** Forwarded/X-Forwarded-*, never trusting raw client values as metadata.
- [ ] Clear allowlist/mapping policies for **Host/:authority, SNI, scheme, port, and prefix**.
- [ ] Multi-proxy setups define **trusted hop/CIDR policies**, never blindly trusting leftmost XFF or raw X-Real-IP.
- [ ] Spring Boot intentionally selects **none/native/framework**; filter order tested, no double processing.
- [ ] **201 Location, 3xx redirects, Link, OpenAPI servers** reflect public URLs without leaking http/:8080.
- [ ] OAuth/OIDC callbacks, reset links, and signed URLs derive from a trusted **canonical origin** with exact destination validation.
- [ ] Session cookies use **Secure/HttpOnly/SameSite**; CSRF/CORS never rely on spoofable Hosts.
- [ ] Rate limits/audits use **verified client IP and identity**, ignoring client-supplied XFF.
- [ ] Negative tests cover spoofed Forwarded/XFH/XFP/XFF, unknown Host/SNI, multi-hop, path rewriting, and backend bypass.
- [ ] Canary/rollback monitors redirect loops, 401/403, login errors, host poisoning, and cross-tenant data leaks.

**Conclusion:** Forwarded headers bridge the gap between **public URIs** and the **application's internal connections**, yet **headers do not carry built-in trust**. Safe boundaries start at an **edge that verifies Host/TLS and overwrites metadata**, continue with **network isolation**, and only then rely on **Spring forwarding** and app URI construction. For sensitive absolute links, configuring a trusted canonical origin is cleaner than inferring from requests. Always test **through real proxies with spoofed headers**, not merely by checking a happy-path HTTPS URL in a unit test.
