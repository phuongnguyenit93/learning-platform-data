# HTTPS at the Application or TLS Termination at the Proxy

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defenses in Spring Security: HTTPS/HSTS, CSRF, CORS, security headers, CSP, HTTP firewall, and session on both Servlet and Reactive WebFlux.  
> **Focus:** deciding whether **TLS terminates directly at Spring Boot** or **TLS is terminated at a CDN, load balancer, ingress/reverse proxy**; trust boundaries between the browser, proxy, and application; impact on HSTS, HTTPS redirects, cookies, forwarded headers, mTLS, and deployment testing.

## 1. Scenario: the same HTTPS URL, two completely different architectures

A user visits:

```text
https://accounts.example.com/login
```

They see the padlock icon and a valid certificate. However, the actual connection can be one of two types:

**Model A — the application directly serves HTTPS:**

```text
Browser --TLS--> Spring Boot (Tomcat/Jetty/Netty HTTPS listener)
```

**Model B — a reverse proxy terminates TLS:**

```text
Browser --TLS--> CDN/Ingress --HTTP private network--> Spring Boot
```

Both can return the same HTML, both use Spring Security, and both display HTTPS in the address bar. However, **where TLS is verified, who holds the private key, who knows the external scheme, and which hops are encrypted** are different.

In Model B, Spring Boot may see `request.getScheme() = "http"` and `request.isSecure() = false` even though the browser uses `https://`. In that case, the application may:

- Omit `Strict-Transport-Security` because `HstsHeaderWriter` thinks the request is not secure.
- Generate `Location: http://internal:8080/login` or redirect to the wrong port.
- Enable `redirectToHttps(...)` and then create an HTTPS → internal HTTP → public HTTPS URL loop.
- Generate absolute links or callback URLs with the wrong scheme, host, or prefix.
- Forget to attach the `Secure` attribute to cookies if relying on automatic scheme detection.
- Mistakenly trust `X-Forwarded-Proto: https` sent directly by a client and make incorrect security decisions.

**This lesson does not ask "Is HTTPS good or not?";** the answer is definitely that TLS is necessary for HTTP traffic. The right question is: **where does TLS terminate, who owns the HTTPS/HSTS policy, and how are hops controlled?**

### 1.1. Learning objectives

After completing this lesson, you will be able to:

1. Draw and mark the trust boundaries of **direct-at-app TLS**, **TLS offload at a proxy**, **TLS bridging/re-encryption**, and **end-to-end mTLS**.
2. Distinguish between the **public HTTPS URL** and the **backend transport scheme**, as well as **Servlet `isSecure()` / Reactive request URI scheme**.
3. Choose the right place to manage certificates, SNI, HTTPS redirects, the STS header, secure cookies, and mTLS identity.
4. Configure an embedded Spring Boot HTTPS listener using a keystore/SSL bundle without committing private keys.
5. Configure edge Nginx HTTPS→HTTP and HTTPS→HTTPS re-encryption at an illustrative level, without trusting raw forwarded headers.
6. Use Spring Security `HttpSecurity` and `ServerHttpSecurity` for HSTS/redirects appropriately for Servlet and WebFlux.
7. Explain `Forwarded` (RFC 7239) and `X-Forwarded-*`, Spring Boot 3.x/4.x strategies, filter/transformer ordering, and why only trusted proxies should be trusted.
8. Avoid redirect loops, open redirects/Host spoofing, missing `Secure` cookies, broken CORS/CSRF, and incorrect external OIDC callback URLs.
9. Test across three levels: framework unit/integration tests, network/TLS checks at the public edge, and browser/HSTS state behavior.
10. Make architectural decisions based on compliance, latency, certificate lifecycle, zero-trust, availability, and observability.

## 2. What does HTTPS include and how far does Spring Security's responsibility extend?

HTTPS is HTTP over an authenticated TLS connection. The client typically verifies the hostname against the certificate SAN, the trust chain, the validity period, and related TLS policies.

**TLS provides:**

- Confidentiality: data transmitted over **that TLS hop** is encrypted.
- Integrity: tampering with data on that hop is detected.
- Server authentication: the client verifies the endpoint based on certificate/hostname/trust.
- Optional **client authentication** (mTLS), if deployed.

**TLS does not provide:**

- Authorization for a user to access an invoice or tenant.
- CSRF protection for requests using ambient session cookies.
- XSS protection in HTML returned by the legitimate server.
- CORS allowlisting between two different origins.
- HTTP path normalization/firewalling and object-level authorization.
- Encryption for **subsequent hops after** a TLS termination point.

Spring Security operates at the **application layer** after the HTTP request has been decrypted by the server/container or forwarded to the app. It can configure HTTPS redirects, HSTS response headers, authentication/authorization, CSRF, sessions, and security headers, but it **does not act as a TLS listener or CA itself**. The TLS listener is controlled by Spring Boot/the server or a proxy/ingress. <https://docs.spring.io/spring-security/reference/6.5/features/exploits/http.html>

### 2.1. Evaluate each hop instead of just looking at the padlock icon

A real-world path might consist of:

```text
Browser --TLS #1--> CDN --TLS #2--> Gateway --HTTP #3--> Pod
```

Here TLS #1 and TLS #2 are **two separate TLS sessions**. The CDN/gateway can inspect plaintext after decrypting at each session endpoint. Hop #3 transmits HTTP inside the cluster, which can be observed or modified if the network boundary is compromised.

The accurate description is **"TLS from browser to CDN, re-encryption from CDN to gateway, plaintext HTTP from gateway to pod"**. Do not call the entire path "end-to-end TLS" merely because the browser shows HTTPS.

### 2.2. HSTS and HTTP redirects do not automatically enable TLS

`Strict-Transport-Security` tells the browser that future HTTP URLs for that hostname should be upgraded to HTTPS according to the learned policy. `redirectToHttps(...)` sends an HTTP 3xx response when the app sees a non-secure request. Both **require an actual HTTPS endpoint** to work.

If you only configure a certificate/`server.ssl` on port 8443, the application **does not automatically create a second HTTP listener** on port 8080 to redirect; there must be a second server connector or an edge listener.

## 3. Diagrams of four typical architectures

### 3.1. Model A: TLS directly at the application

```mermaid
flowchart LR
    B["Browser\nhttps://app.example.com"] -->|"TLS :443/8443\ncert used by app server"| A["Spring Boot\nTomcat/Jetty/Netty\nTLS terminated here"]
    A --> F["Spring Security\nheaders, CSRF, authz, session"]
    F --> S["Business service / database"]
```

**Characteristics:** the embedded server container sees genuinely secure requests, private keys/certificates must be managed on app nodes, and the network path to the app must expose the TLS port.

### 3.2. Model B: proxy offloads TLS and forwards HTTP

```mermaid
flowchart LR
    B["Browser"] -->|"TLS #1 :443"| E["CDN / Nginx / Ingress\nTLS terminated"]
    E -->|"HTTP :8080\ntrusted private network"| A["Spring Boot\nrequest may be seen as HTTP"]
    A --> F["Spring Security"]
```

**Characteristics:** the edge holds the public cert/private key; the backend may not need public TLS configuration; the proxy→backend hop is **not TLS-encrypted** and must have network isolation or other controls according to the threat model.

### 3.3. Model C: terminate then re-encrypt to the app

```mermaid
flowchart LR
    B["Browser"] -->|"TLS #1\nPublic hostname"| E["Proxy/Ingress\nTerminate TLS #1"]
    E -->|"TLS #2\nBackend identity"| A["Spring Boot\nTerminate TLS #2"]
    A --> F["Spring Security"]
```

**Characteristics:** both browser→edge and edge→app are TLS-protected, but it is **not a single continuous TLS session**. The proxy can still read or transform HTTP at the intermediate point. TLS #2 must **verify the backend certificate/hostname**, not merely open a TCP connection to port 8443.

### 3.4. Model D: TLS passthrough

```text
Browser --TLS session passing through L4 proxy--> Spring Boot TLS listener
                       |
              L4 proxy mainly routes TCP/SNI
```

An L4 proxy does not decrypt HTTP if it is true passthrough; the app terminates TLS. Unlike L7 offload, an L4 proxy does not inject `X-Forwarded-Proto` as an HTTP header if it does no HTTP parsing. PROXY protocol or other connection metadata may be used **when both ends support it and only trusted sources are accepted**; this is not the HTTP `Forwarded` header.

### 3.5. Quick comparison table

| Criterion | App TLS | Proxy TLS → HTTP | Proxy TLS → TLS | L4 passthrough |
| --- | --- | --- | --- | --- |
| Where browser TLS terminates | App | Proxy | Proxy | App |
| HTTP scheme seen by backend | HTTPS | Usually HTTP | HTTPS from hop #2 | HTTPS |
| Where public private key resides | App/secret system | Edge | Edge and app have separate certs | App |
| Can proxy read HTTP body? | No if pure L4 | Yes | Yes after TLS #1 | No if true passthrough |
| Is proxy→app hop TLS-protected? | No mandatory L7 proxy | No | Yes | TLS session passes through |
| Needs trusted forwarded metadata? | Rarely unless L7 rewrite | Usually yes | Often still needed for host/scheme/prefix | Depends on PROXY protocol/client IP |
| Easy edge WAF/L7 routing? | Limited | Yes | Yes | Limited |
| App `isSecure()` | Usually true | Usually false unless scheme is restored | True for hop #2 | True |
| HSTS owner | App or outer edge | Edge or app after trust | Edge or app consistently | App or another component |
| Risk if proxy→app is eavesdropped | No separate HTTP hop | Yes | Reduced if TLS #2 verifies properly | Reduced by end-to-end TLS |
| `mTLS` scope | Browser↔app if used | Must be handled at edge | Possible edge↔app | Browser↔app if passthrough |

Choosing between them involves trade-offs; **no single model automatically guarantees every security layer**.

## 4. When should TLS be placed at the application?

Direct TLS at Spring Boot is suitable when:

- The application directly serves HTTPS on a clear hostname and port.
- There is no need to terminate HTTP at a CDN or L7 ingress in front of the app.
- Certificates and private keys can be securely managed on each node.
- Direct client certificate inspection is required at the app (mTLS to the app), rather than receiving an identity assertion from the edge.
- You want to avoid a plaintext hop between ingress and app, or network policy restricts L7 proxies.
- Small integration/test environments with simple network boundaries and no multiple public hostnames.

### 4.1. Advantages

- `HttpServletRequest.isSecure()` and the request scheme naturally reflect real TLS at the container.
- Less reliance on forwarded headers to determine public HTTPS if hostname/port are not rewritten.
- The default HSTS writer can emit the header on HTTPS requests.
- mTLS client authentication can be enforced directly at the app.
- TLS protocols and certificates follow the service's own lifecycle.

### 4.2. Costs and risks

- Distributing and rotating private keys and certificates across many app instances.
- Managing hostname checks, SANs, renewals, truststores, and keystores per instance.
- TLS/HTTP server configuration varies by container and version.
- Multiple hosts or multi-tenancy may require complex SNI certificate routing.
- If public port 443 forwards to app port 8443 through an L4 proxy, the app may see local port 8443 while the external URL is 443; absolute redirects still need attention.
- Direct TLS termination does not automatically stop CSRF, CORS issues, or XSS.

### 4.3. Do not store private keys in Git

Never commit `.p12`/`.jks` files containing private keys, PEM private keys, or keystore passwords to a repository. Secrets must be supplied via a secret store, environment injection, volume mounts with proper ACLs, or the platform's TLS identity mechanism. Restrict access permissions and configure rotation/rollover.

## 5. Configuring HTTPS on a Spring Boot embedded server

A Spring Boot example using a PKCS12 keystore:

```yaml
# Illustrative configuration on Spring Boot supporting server.ssl.*.
# The file/secret must be provided at runtime; never commit private keys.
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/tls/https-server.p12
    key-store-type: PKCS12
    key-store-password: "<injected-secret>"
```

Do not use the literal string `<injected-secret>` as a production password. Replace it with platform-appropriate secret injection (real operational documentation should specify how secrets are safely provisioned). The certificate in the keystore must match the hostname clients connect to.

### 5.1. Verifying after configuration

```bash
curl -v https://app.example.com:8443/health
```

TLS verification must succeed; the server must have matching DNS, port, and certificate for `app.example.com`. Never use `-k`/`--insecure` when concluding that TLS is valid.

### 5.2. Spring Boot SSL bundles

Spring Boot also supports `spring.ssl.bundle.*` to describe keystore/trust material and attach it to a web server. A conceptual example:

```yaml
spring:
  ssl:
    bundle:
      jks:
        application:
          keystore:
            location: file:/run/secrets/tls/app.p12
            password: "<injected-secret>"
            type: PKCS12
server:
  port: 8443
  ssl:
    bundle: application
```

SSL bundles help manage trust material more consistently; **verify the properties against your Boot version**, secret/key alias format, and runtime reload/rotation support. The keystore location is illustrative, not a file expected to exist on disk.

### 5.3. Configuring an HTTPS connector does not automatically create an HTTP connector

If the app only listens on 8443/TLS, `http://app.example.com:8080` may fail with connection refused. Spring Security's `redirectToHttps` does not automatically open HTTP port 8080 to receive requests.

To support HTTP→HTTPS:

- Use an edge proxy with listeners on 80 and 443; **or**
- Configure a second HTTP connector on the embedded server using the mechanism appropriate for your Tomcat/Jetty/Netty version; **or**
- Have clients send HTTPS directly and do not accept HTTP if compatibility allows.

Do not deploy multiple listeners simultaneously without clear routing and authorization policies. When a server receives an HTTP POST containing credentials, a redirect **does not undo the exposure of the plaintext payload already sent**.

### 5.4. Boot SSL is distinct from Spring Security sending HSTS

Enabling `server.ssl.enabled=true` makes the embedded web server serve TLS; `HttpSecurity.headers().httpStrictTransportSecurity(...)` controls the STS header. Having a TLS listener does not mean browsers have already learned HSTS, and sending an STS header does not establish a TLS listener.

## 6. When should TLS be terminated at a proxy/ingress?

TLS termination at a proxy is usually appropriate when:

- Multiple Spring services share public port 443.
- A CDN, WAF, load balancer, Kubernetes ingress/Gateway, or service mesh is in place.
- Certificate lifecycle and public DNS are centrally managed.
- L7 routing by `Host`, path, or headers is needed, along with rate limiting or edge authentication.
- Edge gzip, caching, static content delivery, CDN, and edge error handling are required.
- Backends are not directly exposed to the Internet.
- Infrastructure enforces clear controls for the proxy→backend hop.

### 6.1. Advantages

- Certificate renewal/rotation and TLS settings are centralized at the edge.
- Apps can run simple internal HTTP or still use TLS bridging.
- A single layer owns public HTTPS redirects, canonical hostnames, and HSTS.
- Uniform policies can be applied to static assets, 301/302/307/308 responses, and edge-generated errors.
- Easier routing across replicas/services, WAF integration, and observability.

### 6.2. Risks that must be managed

- Client↔proxy HTTPS **does not prove** proxy↔backend encryption.
- The proxy can read plaintext requests/responses after termination, including tokens, sessions, and PII sent by the app.
- The backend may perceive scheme/host/port as internal rather than external.
- Incorrectly trusting `Forwarded`/`X-Forwarded-*` creates host spoofing, redirect injection, cookie issues, or access-control bypasses if code relies on scheme or IP.
- Backend HSTS may be absent from edge-generated responses.
- Multiple gateway/CDN layers can emit conflicting headers.
- If backend HTTP is exposed to the Internet, an attacker can bypass WAF/edge controls.

**Never say "it is inside a VPC/cluster so HTTP is inherently safe".** You must evaluate who can access the network/pods, isolation controls, auditing, compliance, and the impact of a compromised workload.

## 7. Reverse proxy TLS termination is not end-to-end encryption

Suppose a browser visits `https://billing.example.com`, Nginx terminates TLS, and forwards to `http://127.0.0.1:8080`:

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as Nginx/Ingress
    participant A as Spring Boot
    B->>E: TLS handshake / HTTPS GET
    Note over B,E: Leg B-E is TLS-protected
    E->>E: Decrypts HTTP
    E->>A: HTTP GET over loopback/private link
    Note over E,A: Leg E-A is not TLS-encrypted
    A-->>E: HTTP response
    E-->>B: HTTPS response re-encrypted over TLS B-E
```

If the proxy and backend run on the same machine, loopback can reduce the attack surface. In a cluster, HTTP traveling over an overlay/VPC does not inherently prevent sniffing or lateral movement. You must evaluate:

- NetworkPolicy/security groups/ACLs blocking direct access bypassing the proxy.
- Privileges of other pods/VMs on the same subnet.
- Workload-to-workload endpoint authentication.
- Sidecar/service mesh encryption or re-encryption.
- Whether secrets/logs could leak at the proxy or tracing layer.
- Which hops compliance policies require to be encrypted in transit.

### 7.1. "Client → CDN HTTPS" does not prove "CDN → origin HTTPS"

A CDN can use HTTP or HTTPS origin mode depending on configuration. Some products label modes "Flexible"/"Full"/"Strict"; marketing names are not universal standards. You must verify the **actual origin protocol and certificate verification**.

### 7.2. When can an internal HTTP hop be acceptable?

It may fit a specific trust boundary (loopback or a strictly isolated private network) if the organization has assessed the risk and compliance permits it. However, explicitly document that this hop is HTTP—never describe the entire route as end-to-end encrypted.

If policy requires encryption on every hop, use TLS/mTLS between the proxy and backend with hostname/SAN/trust verification.

## 8. Re-encryption from proxy to Spring Boot: two TLS sessions

TLS bridging:

```text
Browser -- TLS #1 (public.example.com cert) --> Ingress
Ingress -- TLS #2 (app.service.internal cert) --> Spring Boot
```

Two TLS sessions have **two identities and two sets of trust rules**:

| Property | TLS #1 (public) | TLS #2 (internal) |
| --- | --- | --- |
| Client | Browser/HTTP client | Ingress/CDN/gateway |
| Server | Public edge | Backend Spring Boot/sidecar |
| Certificate SAN | `billing.example.com` | `app.service.internal` or designated backend name |
| Trust | Public CA or enterprise CA depending on clients | Private CA/service mesh trust anchors |
| Verification | Browser verifies public host | Proxy must verify backend identity |
| Private key | Edge | App/service endpoint |
| mTLS option | Browser↔edge if used | Proxy↔backend if used |
| HTTP channel decrypted at proxy? | Yes at TLS termination | Proxy can read it before sending TLS #2 |

### 8.1. Enabling TLS while disabling verification is a major flaw

A proxy configured to connect to the backend over HTTPS while **disabling certificate verification** fails to verify backend identity against an attacker on the internal hop. You need:

- Proper trust store/CA for the internal server cert.
- Appropriate `SNI` if the backend serves multiple virtual hosts.
- Certificate hostname matching against the name the proxy expects.
- Failure policy when the cert expires or mismatches (typically fail closed).
- Rotation and telemetry for handshake errors.

### 8.2. TLS #2 does not guarantee the app knows the external host/scheme

An app receiving HTTPS on `app.service.internal:8443` will have `isSecure=true`, yet see `getServerName()="app.service.internal"` and `getServerPort()=8443`. When generating links or callbacks for `billing.example.com:443`, you still need trusted external host/port/prefix metadata or canonical public URL configuration.

A server having `secure=true` alone is not enough to guarantee that **redirect `Location` headers use the right external hostname**.

## 9. Where should HTTPS redirects happen: edge or Spring Security?

An HTTP URL from a client that has not learned HSTS must be redirected or rejected according to policy. There are two common owners:

| Owner | Advantages | Pitfalls |
| --- | --- | --- |
| CDN / Ingress / Nginx | Handled immediately on public port 80; backend does not need to receive HTTP; consistent across multiple services | Does not stop AitM on the initial HTTP hop; easy to get `Host`/canonical location wrong |
| Spring Security application | Close to backend policy; testable with `MockMvc`/`WebTestClient` | Only runs if HTTP requests reach the app; can loop behind a TLS proxy |
| Both uncoordinated | No clear benefit | Redirect loops, inconsistent status/method/prefix behavior, hard to debug |

### 9.1. HTTP 3xx is no substitute for clients starting with HTTPS

A fresh browser given an HTTP URL can send a plaintext request before receiving a 301/308. An on-path attacker can tamper with the first response if the client does not yet have HSTS, preload, or HTTPS-first enabled. It is better to distribute HTTPS URLs from the start in emails, QR codes, OAuth callbacks, SPA API base URLs, and SDKs.

### 9.2. Principle for unsafe requests

If a client sends `POST /login` with a password over HTTP, a 307/308 may preserve method and body on redirect follow, yet it does not protect the payload of the initial request. For credential-bearing or side-effecting operations, **clients must use HTTPS directly**; HTTP endpoints should reject or redirect according to a policy that causes no side effects, avoiding treating 3xx following as a security control.

### 9.3. Canonical hostname must be fixed or allowlisted

Do not generate:

```text
Location: https://<client-supplied Host>/login
```

from an unvalidated `Host`/`X-Forwarded-Host`, as this can enable open redirects or password reset link poisoning. For a single hostname, configure a fixed canonical host at the edge. For multi-tenancy, validate tenant hostnames against a registry/allowlist.

## 10. HSTS owner: who emits the header on the final valid HTTPS response

`Strict-Transport-Security` must be received by the browser on a **valid HTTPS response**. Spring Security Servlet and WebFlux include default HSTS support, but after TLS offload the app may see the request as HTTP, causing the writer not to emit it.

### 10.1. When the edge owns HSTS

Preferred when the edge owns public TLS and multiple apps/paths:

- The edge emits **one** HSTS policy on the public HTTPS host.
- Can emit on 200, 3xx, 4xx, 5xx, and edge-generated errors depending on policy.
- The backend does not emit a second HSTS header that causes duplicates or conflicts.
- `max-age` and `includeSubDomains` follow the owner of the **hostname**, not individual Java services.
- HSTS on HTTP port 80 is ignored by browsers, so do not use an HTTP response as evidence.

### 10.2. When the application owns HSTS

Appropriate when the app directly terminates TLS or trusted forwarding is configured properly:

- Servlet `HstsHeaderWriter` emits when the request is considered secure.
- Reactive `StrictTransportSecurityServerHttpHeadersWriter` emits based on a secure exchange.
- No `web.ignoring` or security chain gaps leave some HTTPS responses without the header required by policy.
- The edge does not strip the header or add a conflicting policy against the app.
- Edge-generated errors and static resources must be handled separately if requests never reach the app.

### 10.3. Default HSTS policy awareness

Spring Security documentation lists HSTS as a default security header on HTTPS responses, typically:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Including `includeSubDomains` affects the entire hostname tree **once the browser learns the policy**; do not enable it at the apex if legacy, internal, or tenant subdomains are not ready for HTTPS. The `preload` directive does not automatically mean the domain has been added to browser preload lists.

## 11. Request secure state: Servlet `isSecure()` and WebFlux scheme

A request arriving at the app has at least two contexts:

1. **External client view:** the browser is at `https://billing.example.com`.
2. **Internal server view:** the app may receive `http://billing-backend:8080`.

Spring Security relies on the request provided by the framework/container. It cannot discover external client TLS simply by inspecting the internal network socket if TLS was terminated externally.

### 11.1. Servlet values that are easy to misinterpret

```java
request.isSecure();     // true/false according to request wrapper/container
request.getScheme();    // "http" or "https"
request.getServerName();
request.getServerPort();
request.getRemoteAddr();
```

When TLS is offloaded without trusted forwarded processing:

```text
External: https://billing.example.com/invoices
Internal: http://billing-backend:8080/invoices

isSecure()      -> false
getScheme()     -> "http"
getServerName() -> "billing-backend" or internal host
getServerPort() -> 8080
```

Consequences include missing STS headers, wrong redirects, and wrong absolute links/cookies if logic depends on the scheme.

### 11.2. Reactive uses ServerWebExchange

In WebFlux, requests and responses are `ServerWebExchange`, `ServerHttpRequest`, and Reactor types. Do not use Servlet `HttpServletRequest`/`HstsHeaderWriter` on a Reactive chain.

Reactive forwarding is handled via `ForwardedHeaderTransformer`/web server integration; Spring Security reads the scheme and host from the request transformed by the framework accordingly.

### 11.3. Secure flag does not mean all hops are encrypted

Even when trusted forwarded processing makes Servlet `isSecure() == true` because **external browser→proxy is HTTPS**, the proxy→backend hop can still be HTTP. This flag helps the app generate headers and URLs matching the **public request**—it does not certify internal encryption.

## 12. What do RFC 7239 Forwarded and X-Forwarded-* do?

Reverse proxies can send:

```http
Forwarded: for=198.51.100.35;proto=https;host=billing.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: billing.example.com
X-Forwarded-Port: 443
X-Forwarded-For: 198.51.100.35
X-Forwarded-Prefix: /billing
```

**These are just HTTP header values**, not cryptographic proof that the client used TLS or holds the claimed IP/host.

| Header | Conveys | Common mistake |
| --- | --- | --- |
| `Forwarded` | Scheme, host, client address per RFC 7239 | Trusting values sent directly by Internet clients |
| `X-Forwarded-Proto` | External scheme HTTP/HTTPS | Treating `https` alone as granting trust |
| `X-Forwarded-Host` | Public host | Using it in absolute redirects without validation |
| `X-Forwarded-Port` | External port | Inconsistency with `Host`/`Proto` |
| `X-Forwarded-For` | Client/proxy hop addresses | Trusting client-prepended entries to bypass an IP allowlist |
| `X-Forwarded-Prefix` | External path prefix | Ignoring path rewrites/ACLs at the gateway |
| `X-Forwarded-Ssl` | Legacy scheme signal depending on stack | Trusting multiple conflicting headers at once |

### 12.1. The most important rule: strip then reset at the edge trust boundary

A proxy at the trust boundary must **strip/overwrite both the `Forwarded` and `X-Forwarded-*` families sent by untrusted clients**, even if the system only uses one family. Never let an attacker attach `X-Forwarded-Proto: https` and reach the backend directly.

The backend must only accept traffic from trusted proxies via appropriate security groups, NetworkPolicy, private routing, mTLS, or service mesh identity. Otherwise, an attacker can bypass all edge controls.

### 12.2. Multi-hop forwarding

In a CDN→load balancer→ingress→Spring topology, each hop may append an address or modify host/scheme. You need a clear contract:

- Which point strips client-supplied data?
- Which point sets the canonical external scheme/host/port?
- Which hops are permitted to append to `X-Forwarded-For`?
- Which header does the app read when both `Forwarded` and `X-Forwarded-*` exist?
- How are conflicting values handled?
- Who validates public/allowed tenant hostnames?
- Who is responsible for CSP/CSRF/redirect/cookie behavior after rewrites?

**Do not** rely on heuristics like "pick the first or last header by luck" as a trust policy. Base decisions on proxy chain configuration and each hop's implementation documentation.

## 13. Configuring forwarded headers across Spring Boot versions

A version upgrade can silently break proxy tests if the team is unaware of property changes.

### 13.1. Spring Boot 3.5

Boot 3.5 documentation uses:

```yaml
# Spring Boot 3.5
server:
  forward-headers-strategy: framework
```

Supported values include:

- `none`: do not automatically apply forwarded metadata handling by strategy.
- `native`: let the embedded web server handle it per its implementation (e.g., Tomcat `RemoteIpValve`).
- `framework`: use `ForwardedHeaderFilter` (Servlet) or `ForwardedHeaderTransformer` (Reactive).

If Tomcat redirects the context root behind TLS offload, Boot 3.5 notes `server.tomcat.redirect-context-root=false` so external `X-Forwarded-Proto` is evaluated before the redirect.

### 13.2. Latest Spring Boot documentation: new property name

The embedded web server documentation **in the latest Spring Boot docs** shows a different property structure. However, **not every 4.x release uses the new name**: Spring Boot **4.0** documentation still instructs configuring `server.forward-headers-strategy` with `NATIVE`/`FRAMEWORK`. Check the exact version rather than assuming by major version:

```yaml
# Use only on versions that define this property; check runtime metadata.
server:
  request:
    header:
      forwarded:
        strategy: framework
```

The latest documentation describes `none`, `web-server`, and `framework` for this setting, whereas Boot 4.0 docs and earlier API metadata still use `NATIVE`/`FRAMEWORK` and the older property. Always verify **the exact minor/patch version documentation and dependency configuration metadata**, rather than copying any property name just because a project is called Boot 4.x. Check startup logs for deprecated/unknown property warnings and test actual external scheme handling.

### 13.3. A strategy does not create a trust boundary

Whether you choose `native`, `web-server`, or `framework`, if the backend can receive arbitrary forwarded headers from the Internet, the framework configuration will trust forged data. Enable it only after **network isolation and edge header sanitization** are in place.

### 13.4. Avoid parsing forwarded metadata twice

If a container native valve already normalizes the request and a Spring Framework filter parses the headers again, the app may produce incorrect URLs or remote addresses. Pick a single strategy and test:

- Scheme, public host, port, and prefix.
- `request.isSecure()` or Reactive URI.
- Redirect `Location`.
- Cookie `Secure` attribute.
- HSTS presence.
- IP allowlist/rate-limiting logic.
- Negative host-spoof/forwarded-spoof tests.

## 14. Servlet ForwardedHeaderFilter and Tomcat RemoteIpValve

In the Servlet stack, Spring Framework provides `ForwardedHeaderFilter` to wrap the request, restore scheme/host/port from trusted headers, and remove them from downstream visibility. Tomcat provides `RemoteIpValve`; Jetty and other containers have their own integrations.

### 14.1. Filter order matters

If `ForwardedHeaderFilter` is used, it must run **before** Spring Security and any filters/handlers that need external scheme information. If it runs afterward, the HSTS writer or redirect logic may still view the request as HTTP.

In Spring Boot, using the Boot-managed strategy is generally cleaner than registering multiple Filter beans manually; avoid duplicate filters/valves unless explicitly verified.

### 14.2. removeOnly mode

`ForwardedHeaderFilter` has `setRemoveOnly(true)`. This mode **only strips forwarded headers** without using them to alter the request. It is useful if the app should not trust that metadata, or an earlier layer already handled everything needed.

However, `removeOnly` does **not** restore the external HTTPS scheme for the HSTS writer. If the edge owns HSTS and redirects, the app may not need scheme rewriting for that purpose, yet URL, cookie, and callback handling must still be verified.

### 14.3. Tomcat internal-proxies

When using native processing, Tomcat has `RemoteIpValve` with trust rules for proxy addresses. **Do not** expand trusted proxies to arbitrary addresses. Settings such as `internal-proxies` must match the real topology and be reviewed; the default regex is only a starting point.

## 15. Reactive ForwardedHeaderTransformer

WebFlux does not use Servlet Filters. Spring Framework provides `ForwardedHeaderTransformer` to transform `ServerHttpRequest` from forwarded metadata and strip headers to prevent duplicate downstream processing. In appropriate setups, the framework/runtime detects the transformer or Boot integrates it via the forwarded strategy.

### 15.1. Three states to verify

1. Browser HTTPS → HTTP proxy → Reactive app **without transformer**: the app may see `http`.
2. Browser HTTPS → HTTP proxy → Reactive app **with trusted transform**: the external request URI is `https://public-host`.
3. Direct client spoofing `X-Forwarded-Proto: https` at an untrusted entry: the proxy must strip it so it cannot make the app believe a fake HTTPS request.

### 15.2. removeOnly mode

Reactive `ForwardedHeaderTransformer` also has `setRemoveOnly(true)` to remove headers without applying metadata. Choose the mode based on your trust boundary—do not enable it blindly and assume the HSTS writer will see `https`.

### 15.3. When HSTS can be owned at the edge

If the CDN/ingress emits STS on public HTTPS responses and the app does not need to generate public absolute links, keeping the app receiving internal HTTP can be acceptable in a protected architecture. You must still ensure:

- `Secure` cookies are set properly.
- Redirect/callback URLs do not leak internal hosts or HTTP schemes.
- CSRF/CORS origin policies inspect the right external origin.
- The backend does not skip authorization simply because the proxy authenticated the client.
- The internal hop has security controls matching the threat model.

## 16. HTTPS redirect and HSTS in Spring Security Servlet

The following pattern is **only appropriate when the app serves HTTPS directly or already receives a trusted forwarded scheme**, and when you actually want the app to own redirects/HSTS. Do not deploy it alongside an edge that already owns both policies without coordination.

```java
package example.security;

import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletTransportSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .redirectToHttps(withDefaults())
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(86400)
                    .includeSubDomains(false)
                    .preload(false)
                )
            )
            .csrf(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(withDefaults())
            .build();
    }
}
```

### 16.1. Version compatibility in Spring Security

`HttpSecurity.redirectToHttps(withDefaults())` is documented in modern Spring Security Servlet releases. Older versions used `requiresChannel(...requiresSecure())`. Check your pinned version and ensure an actual HTTPS listener/port mapping exists before deploying.

### 16.2. What happens on an HTTPS request?

On a request the container treats as secure:

```http
Strict-Transport-Security: max-age=86400
```

can appear. If the app does not see a secure scheme because TLS offload is unconfigured, the writer will not emit STS under the default matcher.

### 16.3. Why you must not force the writer to emit on HTTP

Example **not to use**:

```java
// Do not mask a TLS/Forwarded issue by forcing HSTS on every HTTP request.
hsts.requestMatcher(req -> true);
```

Browsers ignore STS received over HTTP. A unit test showing the header on HTTP proves nothing about transport security and can hide broken forwarded scheme handling behind a false positive.

### 16.4. `permitAll` vs. `web.ignoring`

`permitAll()` allows unauthenticated access while **still running through the filter chain**, so security headers can be added. `web.ignoring()` or routes outside any security chain can bypass the HSTS writer. If the app owns HSTS across the entire public hostname, verify that routes, static assets, and error responses behave consistently.

## 17. HTTPS redirect and HSTS in Spring Security Reactive

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`:

```java
package example.security;

import java.time.Duration;
import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveTransportSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {
        return http
            .redirectToHttps(withDefaults())
            .headers(headers -> headers
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofDays(1))
                    .includeSubdomains(false)
                    .preload(false)
                )
            )
            .authorizeExchange(auth -> auth
                .pathMatchers("/health").permitAll()
                .anyExchange().authenticated()
            )
            .build();
    }
}
```

### 17.1. Differences from the Servlet API

| Requirement | Servlet | WebFlux |
| --- | --- | --- |
| Builder | `HttpSecurity` | `ServerHttpSecurity` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| HSTS writer | `HstsHeaderWriter` | `StrictTransportSecurityServerHttpHeadersWriter` |
| Duration | `maxAgeInSeconds(86400)` | `maxAge(Duration.ofDays(1))` |
| Subdomain flag | `includeSubDomains(false)` | `includeSubdomains(false)` |
| Redirect | `redirectToHttps(...)` or legacy `requiresChannel` | `redirectToHttps(...)` |
| Request | `HttpServletRequest` | `ServerWebExchange` |
| Typical tests | `MockMvc` | `WebTestClient` |

### 17.2. Configuration is only part of the security policy

This snippet covers only redirects, HSTS, and basic authorization; it is not a complete policy for WebFlux APIs using bearer tokens, session CSRF/CORS, SSE/WebSockets, or multi-tenant ACLs. Other protection layers must be evaluated independently.

### 17.3. Redirect loop after TLS termination

If a Reactive app sees internal HTTP for every public HTTPS request, `redirectToHttps` can repeatedly send the browser back to the exact same HTTPS URL. Fix this with trusted external scheme restoration or by delegating redirects to the edge; never disable CSRF, authorization, or certificate validation to "fix" a loop.

## 18. Secure cookies, SameSite, sessions, and TLS termination decisions

Cookies from a public HTTPS endpoint are critical assets. After TLS offload, the app may construct cookies based on the internal HTTP scheme; if code or runtime is unaware of the external scheme, the `Secure` attribute may be missing or callback flows may break.

An ideal context-appropriate session cookie:

```http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`Secure` restricts sending cookies over HTTP, `HttpOnly` restricts direct JS access, and `SameSite` controls browser cross-site sending. These are not HSTS attributes.

### 18.1. Servlet session cookies must be checked on the public response

Spring Boot supports cookie configuration with `server.servlet.session.cookie.secure` (depending on Boot version), for example:

```yaml
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
```

These properties apply to servlet session cookies managed by the container/session mechanism. Cookies **created manually in controllers/responses** need their attributes set explicitly; Spring Session or custom session stacks may have different properties. In WebFlux, session cookie writer/`WebSession` settings do not automatically read every servlet property.

### 18.2. Do not use Secure cookies to mask prior HTTP document loads

`Secure` cookies reduce the risk of exposing session IDs over HTTP, yet an HTML login page bootstrapped over plaintext HTTP can still be replaced with a spoofed page. Distribute HTTPS URLs directly and pair them with HSTS (after initial learning) or appropriate preload/HTTPS-first protections.

### 18.3. SameSite and OAuth/OIDC callbacks

OIDC uses cross-site redirects via the browser. A `SameSite=Strict` cookie can drop session state/correlation during the callback in certain flows; `Lax` or `None; Secure` should be evaluated per flow. This is a separate pitfall—do not "fix" it by turning off HSTS or opening CORS indiscriminately.

### 18.4. Cookie Domain should not default to the apex

A proxy serving multiple subdomains does not mean session cookies should set `Domain=example.com`. Host-only cookies generally narrow exposure across sibling or tenant-controlled subdomains. HSTS `includeSubDomains` and cookie `Domain` have different scopes and semantics.

## 19. Sample Nginx: public TLS at the edge, isolated HTTP backend

An illustrative configuration for `billing.example.com`. It is **not** a complete TLS/cipher/performance hardening guide and is only appropriate if `127.0.0.1:8080` is on the same trusted host/network namespace, or replaced with an isolated private upstream.

```nginx
# Public HTTP: redirect only, do not process login/credentials.
server {
    listen 80;
    server_name billing.example.com;
    return 308 https://billing.example.com$request_uri;
}

# Public HTTPS: certificate is managed at Nginx.
server {
    listen 443 ssl;
    server_name billing.example.com;

    ssl_certificate     /run/secrets/tls/billing-fullchain.pem;
    ssl_certificate_key /run/secrets/tls/billing-privatekey.pem;

    # Short dynamic policy for rollout phase; do not preload lightly.
    add_header Strict-Transport-Security "max-age=86400" always;

    location / {
        proxy_pass http://127.0.0.1:8080;

        # Nginx owns public HSTS; hide any corresponding header from the app.
        proxy_hide_header Strict-Transport-Security;

        # Public host pinned to vhost; do not reflect raw Host.
        proxy_set_header Host billing.example.com;
        proxy_set_header X-Forwarded-Host billing.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Do not forward Forwarded from untrusted clients.
        proxy_set_header Forwarded "";
    }
}
```

### 19.1. Role of each directive

- `listen 80`: HTTP requests from clients without HSTS are redirected; the HTTP 308 response **is not used by browsers as STS**.
- `listen 443 ssl`: Nginx terminates public TLS and holds the public private key.
- `proxy_pass http://...`: the Nginx→Spring Boot hop has no TLS; a trust/network boundary must exist.
- `add_header Strict-Transport-Security ... always`: Nginx emits HSTS on **HTTPS responses** for the virtual host; check inheritance and actual edge-generated errors.
- `proxy_hide_header`: prevents two layers from emitting conflicting STS headers for the same hostname.
- `X-Forwarded-*`: should only be trusted by the app because the proxy resets them and the backend cannot be reached directly around it.
- `Host billing.example.com`: example for a single public host; multi-tenant setups must validate/canonicalize against a registry.
- `X-Forwarded-For $remote_addr`: simple example storing Nginx's peer IP; if a CDN sits in front of Nginx, this may be the **CDN IP**, requiring a dedicated trusted proxy/real-ip chain to obtain the true client IP.

### 19.2. Do not copy templates verbatim into production without verification

Verify Nginx version, `add_header` inheritance (nested `location` blocks adding other headers can alter behavior), upstream CDN/WAF policies, health checks, TLS protocols, and certificate/renewal setup.

If the backend is not on the same host, replace `127.0.0.1` with the service hostname/address while evaluating network policies, identity, and TLS bridging. Never use `proxy_pass http://0.0.0.0:8080` or expose the backend port to the Internet assuming all clients go through Nginx.

### 19.3. What if the edge owns HTTPS redirects while the app still serves TLS?

Nginx can accept public `:443` and proxy to backend HTTPS `:8443`. In that setup, client→edge and edge→app are two separate TLS sessions. Do not treat `proxy_pass https://` alone as proof that certificate verification is enabled; explicitly configure upstream validation.

### 19.4. Why one Nginx block does not cover every HSTS route

An upstream CDN may generate 502s itself or serve cached assets without hitting Nginx. If the CDN is the public TLS endpoint, browsers only see **headers from the CDN**. Identify the policy owner at the client's final public TLS endpoint rather than checking only a local `add_header` line.

## 20. Sample Nginx: TLS re-encryption to Spring Boot

When your organization requires encryption in transit between ingress and backend, use an HTTPS upstream with **certificate verification**:

```nginx
server {
    listen 443 ssl;
    server_name billing.example.com;

    ssl_certificate     /run/secrets/tls/billing-fullchain.pem;
    ssl_certificate_key /run/secrets/tls/billing-privatekey.pem;

    add_header Strict-Transport-Security "max-age=86400" always;

    location / {
        # Backend serves TLS on port 8443.
        proxy_pass https://spring.internal.example:8443;

        # Do not skip upstream TLS verification.
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /run/secrets/tls/internal-ca.pem;
        proxy_ssl_verify_depth 3;
        proxy_ssl_server_name on;
        proxy_ssl_name spring.internal.example;

        proxy_hide_header Strict-Transport-Security;

        proxy_set_header Host billing.example.com;
        proxy_set_header X-Forwarded-Host billing.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
    }
}
```

### 20.1. Having two different hostnames is normal

- The browser verifies the `billing.example.com` cert at Nginx (TLS #1).
- Nginx verifies the `spring.internal.example` cert issued by the internal CA at Spring Boot (TLS #2).
- The HTTP `Host` header can remain `billing.example.com` for app routing, while TLS `SNI`/`proxy_ssl_name` matches the backend cert name. These are two separate identity checks that require a clear technical contract.
- If the backend requires mTLS, Nginx must also present a client certificate/key for TLS #2, and the app verifies Nginx's identity. The snippet above illustrates **upstream server TLS verification** only, not mTLS.

### 20.2. Never fix upstream cert errors by turning off verification

Setting `proxy_ssl_verify off` stops ingress from verifying upstream TLS identity; this is an anti-pattern when encrypted/authenticated internal traffic is expected. Instead of disabling verification, fix:

- The CA trust chain.
- The backend certificate SAN.
- `proxy_ssl_server_name`/`proxy_ssl_name` (SNI and hostname).
- Certificate validity/rotation.
- DNS routing/backend endpoint identity.
- Internal clock synchronization.

### 20.3. Upstream TLS to Spring Boot requires an actual HTTPS listener

The app must listen over HTTPS on `spring.internal.example:8443` with a certificate trusted by Nginx. If the backend only listens on HTTP 8080, `proxy_pass https://...:8443` will fail. There is no flag in Spring Security to "turn an HTTP server into a TLS server"; configure TLS on Spring Boot/the container.

## 21. TLS passthrough and PROXY protocol

In Kubernetes/Gateway setups, you can configure **TCP/SNI passthrough** so Spring Boot terminates TLS directly. An L4 layer does not parse HTTP, so it cannot inject an STS HTTP header or route by HTTP path if it truly does not terminate TLS.

### 21.1. Characteristics of passthrough

- The client's TLS session terminates at the app.
- The app holds the cert/private key or uses a TLS endpoint in the same pod.
- An L4 edge can inspect transport/SNI routing metadata where appropriate, but cannot read HTTP headers/bodies if true passthrough is used.
- If the source IP is needed when the proxy changes the TCP peer address, use a mechanism supported by both sides such as PROXY protocol over a **trusted connection**—do not confuse it with HTTP `Forwarded`.
- Client certificates in mTLS can be verified directly by the app.
- L7 WAF, URL rewriting, and edge HTTP 301 redirects are unavailable when the edge does not decrypt HTTP.

### 21.2. Kubernetes Ingress does not imply a single mode

One controller may terminate TLS and proxy HTTP; another may do TLS passthrough; a Gateway may terminate TLS and originate upstream TLS. Do not infer hop encryption solely from an `Ingress` resource name or common annotation—verify the controller, version, and actual data path.

## 22. mTLS: who authenticates whom at each hop?

mTLS (mutual TLS) is TLS in which the server also requests a **client certificate**. Two scenarios must be distinguished:

**A — Browser/client mTLS at the edge:**

```text
Client certificate --TLS #1--> Edge verifies client identity
Edge --HTTP/TLS #2--> Spring Boot
```

The app **does not automatically receive** the TLS client identity from TLS #1. If the edge forwards that identity to the app via headers such as `X-Client-Cert` or `X-Authenticated-User`, that header is only safe when:

- The edge strips any client-supplied values.
- The client cert is verified and mapped to an identity properly.
- The edge→app path is protected and the backend trusts only the edge source.
- Identity propagation is securely signed, encapsulated, or backed by proper mutual trust.
- Application authorization still decides permissions for the authenticated identity.

**B — Edge mTLS to the backend:**

```text
Edge certificate --TLS #2--> Spring Boot verifies edge workload identity
```

This proves the **proxy workload** is permitted to call the app on that hop—it **does not prove the end user is Alice**. These are two separate principals: the end-user principal and the proxy/workload principal.

### 22.1. Never trust an mTLS header from the Internet

A request reaching the backend with `X-SSL-Client-Cert: ...` does not prove a client certificate was verified during a TLS handshake. Only a trusted TLS endpoint may assert that identity according to the contract and network boundary.

### 22.2. Do not confuse "internal mTLS" with "public HTTPS"

A site could use public HTTP (undesirable) alongside internal mTLS, or public HTTPS with unencrypted internal hops. These are independent layers that must be checked separately.

## 23. Passing external scheme/host properly into login and OAuth/OIDC

An OIDC Authorization Code flow typically looks like:

```text
Browser -> https://accounts.example.com/login
App -> 302 Location: https://idp.example.net/authorize?...redirect_uri=...
IdP -> https://accounts.example.com/login/oauth2/code/idp
```

If the app behind a proxy thinks the public URL is `http://accounts-internal:8080`, it can generate:

```text
redirect_uri=http://accounts-internal:8080/login/oauth2/code/idp
```

Consequence: the IdP rejects the redirect URI, the browser cannot reach the internal host, or invalid HTTP links are exposed.

### 23.1. Correct fixes

1. Configure a canonical public base URL in components that support explicit configuration.
2. Set up trusted forwarded scheme/host/port/prefix when the app must derive external URLs.
3. Have the proxy validate `Host` and forbid `X-Forwarded-Host` spoofing.
4. Configure OIDC client registrations with an exact redirect URI allowlist.
5. Test the full login/callback/logout flow **through the public ingress**, not just against backend localhost.
6. Never disable CSRF/state validation to bypass a redirect URI error.

### 23.2. Path rewrites are also part of the external URL

For example, the browser navigates to:

```text
https://accounts.example.com/auth/login
```

while ingress rewrites `/auth/*` to `/*` at the app. `X-Forwarded-Prefix: /auth` can help some frameworks reconstruct links, but it must come from a **trusted proxy** and be tested against security matchers, CSRF cookie paths, and OAuth callbacks.

Never concatenate raw client-supplied `X-Forwarded-Prefix` values into absolute URLs or let them bypass authorization rules.

### 23.3. SameSite cookies and callbacks

OIDC redirects are often cross-site. `SameSite=Strict` or a mismatched cookie `Path`/`Domain` can drop `state` or the session on callback. Do not treat this as a TLS bug or weaken security controls to hide the symptom. Test the actual cookie attributes observed by the browser across cross-site flow steps.

## 24. CORS, CSRF, CSP, and HTTP firewall after TLS offload

HTTPS at the public edge secures the client→edge transport hop; it **does not** automatically make HTTP application security rules correct.

### 24.1. CORS: the public origin is what gets compared

`https://portal.example.com` calling `https://api.example.com` is cross-origin (different hostnames), even if both ultimately terminate at the same Nginx instance or pod. The CORS allowlist must list the exact allowed public origins.

A preflight request:

```http
OPTIONS /payments HTTP/1.1
Origin: https://portal.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

If the proxy rewrites the scheme while the app checks against `http://portal.example.com`, the policy may reject valid calls. Never fix this with `Access-Control-Allow-Origin: *` for credentialed browser requests; fix external origin interpretation and the CORS policy instead.

### 24.2. CSRF: cookie-session endpoints still need unsafe-request protection

Even though browser→edge uses HTTPS, another site can still attempt a POST carrying ambient session cookies. CSRF tokens, `SameSite`, and origin/request validation must be designed according to your threat model. HSTS does not prove user intent.

### 24.3. CSP: a security header bound to the document response

`Content-Security-Policy` applies to HTML/documents received by the browser to mitigate XSS and mixed content. If a CDN/edge serves HTML while the app only adds CSP on JSON APIs, the browser may lack the necessary CSP. Ownership of CSP **differs** from HSTS when multiple origins or paths exist.

### 24.4. HTTP firewall: the public path may differ from the internal path

A request to `/api/v1/orders/42` might be rewritten by ingress to `/v1/orders/42`. Servlet `StrictHttpFirewall` and security matchers must protect **the path the app actually receives**, while the gateway also performs canonical routing and validation. HSTS does not normalize encoded slashes, dot segments, matrix parameters, or prevent request smuggling.

### 24.5. Object authorization and caching remain independent

After TLS termination, the app must enforce principal/tenant/owner checks on every resource; CDNs must not cache private responses across users. Public HTTPS does not stop IDOR or cross-tenant cache leaks.

## 25. Specific issues for WebSockets, SSE, and gRPC

The same hostname can carry multiple transport/application protocols:

- Browser WebSockets typically use `wss://` when the page is HTTPS.
- Server-Sent Events (SSE) run over HTTP streaming and require HTTPS when public.
- gRPC may use HTTP/2 over TLS, internal h2c, or a protocol-translating gateway.
- HTTP/3/QUIC has distinct TLS semantics and edge handling.

### 25.1. Termination must support protocol upgrades and streaming

An Nginx proxy with valid TLS but missing WebSocket upgrade headers or timeouts can break WebSockets. A CDN serving public HTTP/2 while proxying HTTP/1.1 upstream needs proper translation. Do not conclude "HTTPS works" just because an HTML page returns 200; test streaming and upgraded protocols separately.

### 25.2. WSS and origin validation

A browser WebSocket connection can carry cookies; enforce proper authentication, authorization, and origin checks. `wss://` protects transport, but it does not decide which user may subscribe to another tenant's data.

### 25.3. mTLS/gRPC backends

If ingress terminates public TLS and the backend gRPC service has no TLS, evaluate hop traffic, service identity, and NetworkPolicy. If TLS is required on every hop, use HTTP/2 over TLS with cert verification or service mesh mTLS; do not confuse frontend client HTTPS with backend RPC encryption.

## 26. Common redirect loops and root-cause analysis

One of the most time-consuming bugs when moving TLS to a proxy:

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as TLS Proxy
    participant A as Spring Boot
    B->>E: HTTPS GET /login
    E->>A: HTTP GET /login
    Note over A: App thinks request is insecure
    A-->>E: 302 Location https://app.example.com/login
    E-->>B: HTTPS 302
    B->>E: HTTPS GET /login again
    E->>A: HTTP GET /login again
    Note over B,A: Loops until browser hits max redirects
```

### 26.1. It is not caused by HSTS being "too strict"

The browser already used HTTPS from the start, but the app evaluated the **internal scheme** instead of a trusted external scheme. Even if you disable HSTS while leaving `redirectToHttps` enabled, the loop can still happen.

### 26.2. How to fix it

- Decide who owns HTTPS redirects: the edge or the app.
- If the edge owns it, do not configure conflicting app redirects on internal HTTP.
- If the app owns it, restore the trusted external scheme **before** the security chain runs.
- Ensure `PortMapper` and canonical host/port settings are right.
- If an additional CDN sits in front, verify the edge→origin protocol at each hop.
- Retest full HTTP/HTTPS routes and login callbacks.
- Never disable TLS verification, CSRF, or CORS to hide a scheme mismatch.

### 26.3. A client-spoofed "Forwarded: proto=https" header is not a fix

If a backend reachable from the Internet accepts this header directly, the app may treat every HTTP request as HTTPS and skip redirecting. That leaves attackers on **plaintext** while security logic believes the connection is secure. Mandatory policy: sanitize headers at the trust edge and block direct backend access.

## 27. Missing HSTS even though public HTTPS works

Symptom:

```text
curl https://app.example.com/health
=> HTTPS 200
=> no Strict-Transport-Security
```

Possible causes:

1. TLS is offloaded at the proxy, so the app sees `isSecure=false` and the default writer omits STS.
2. The backend security chain is bypassed for `/health` or static paths.
3. The edge/CDN stripped `Strict-Transport-Security`.
4. Neither the app nor the edge took ownership.
5. HSTS was disabled in one security chain but not another.
6. The response was generated by the proxy/CDN without hitting the app.
7. An HTTPS redirect or 4xx error returned before the header-writing stage.
8. The proxy accepted HTTPS but routed to a different vhost/config based on hostname/SNI.

### 27.1. Where should you fix it?

- If the edge is the policy owner: emit STS on public HTTPS edge responses per policy; disable duplicate app HSTS.
- If the app is the policy owner: fix trusted forwarding or terminate HTTPS at the app and verify the chain executes.
- Test against the public hostname across multiple paths/status codes, and across multiple POPs if using a distributed edge.

### 27.2. HTTP STS does not help

An HTTP response carrying `Strict-Transport-Security` is ignored by browsers for HSTS learning per RFC 6797. Do not alter custom matchers to emit STS over HTTP just to "pass a scanner".

## 28. Servlet testing: secure requests, HSTS, and redirects

The examples below **simulate requests**; they do not perform a real TLS handshake. You need `spring-security-test`, a `GET /health` controller returning 200, and a `SecurityFilterChain` configured for HSTS/redirects as shown earlier.

### 28.1. Unit testing HstsHeaderWriter directly

```java
package example.security;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.writers.HstsHeaderWriter;

class ServletHstsWriterTest {

    @Test
    void writesHstsWhenRequestIsSecure() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        writer.setMaxAgeInSeconds(86400);
        writer.setIncludeSubDomains(false);
        writer.setPreload(false);

        var request = new MockHttpServletRequest("GET", "/health");
        request.setSecure(true);
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isEqualTo("max-age=86400");
    }

    @Test
    void skipsHstsOnPlainHttpByDefault() {
        HstsHeaderWriter writer = new HstsHeaderWriter();

        var request = new MockHttpServletRequest("GET", "/health");
        request.setSecure(false);
        var response = new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isNull();
    }
}
```

### 28.2. MockMvc integration test with SecurityFilterChain

```java
package example.security;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ServletHstsIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void secureHealthResponseCarriesSts() throws Exception {
        mvc.perform(get("/health").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security", "max-age=86400"));
    }

    @Test
    void insecureHealthRequestRedirectsIfAppOwnsRedirect()
            throws Exception {
        mvc.perform(get("/health").secure(false))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().exists("Location"));
    }
}
```

**Assumptions:** route `/health` exists and is permitted, and the app truly owns redirects. In `MockMvc`, `.secure(true)` simulates metadata; redirect cases require a proper port mapper/host fixture; if the edge owns redirects, HTTP tests against the app need not return 3xx.

### 28.3. Be careful when testing forwarded headers

Adding `X-Forwarded-Proto: https` to a MockMvc request and seeing `secure=true` does not prove your production proxy is trustworthy. Additional tests must verify that the edge **strips spoofed client headers** and blocks direct backend ports. MockMvc verifies app behavior **after trust has been established**, not the network trust boundary itself.

## 29. Reactive testing: WebTestClient and scheme

A `WebTestClient` bound to a WebFlux app with `SecurityWebFilterChain`:

```java
@Test
void reactiveSecureHealthHasSts() {
    webTestClient.get()
        .uri("https://api.example.com/health")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Strict-Transport-Security", "max-age=86400");
}
```

If the app owns HTTPS redirects:

```java
@Test
void reactiveHttpRequestRedirects() {
    webTestClient.get()
        .uri("http://api.example.com/health")
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().exists("Location");
}
```

### 29.1. What this test proves and does not prove

When bound to the application, `WebTestClient` can build an HTTPS URI as metadata **without performing a real TLS handshake**. The test confirms web filters/headers for the simulated scheme, **but does not prove**:

- Public TLS certificate validity.
- Encryption between ingress and app.
- That the real proxy sanitizes forwarded headers.
- That browsers have learned HSTS/preload.
- That security headers appear on CDN-generated 502s.

### 29.2. Reactive + session cookies require separate testing

If a WebFlux API uses browser cookie sessions, test cookie attributes and CSRF; bearer-token APIs have a different threat model. Never turn off CSRF just because a reverse proxy uses HTTPS.

### 29.3. Watch out for WebFlux TLS re-encryption

`ServerWebExchange` may see HTTPS because the **proxy→app hop** uses TLS, yet public hostname/scheme/port may still require trusted forwarded metadata to build links. When testing callback URLs, test through the real ingress.

## 30. Checking public HTTPS and upstream TLS with network tools

Only test hostnames/endpoints you are authorized to test, and only send benign GET/HEAD requests over HTTP. Never send credentials or session cookies to HTTP port 80.

### 30.1. Browser→public edge TLS

```bash
curl -v -D - -o /dev/null \
  https://billing.example.com/health
```

Observe:

- TLS verification succeeds, with SAN matching the hostname.
- STS response header if required by the HSTS owner.
- No duplicate `Strict-Transport-Security` headers.
- Appropriate status code and `Location`.
- Valid public scheme/host/port with no internal backend URLs leaked.
- If the response is a CDN error, security headers match policy.

**Never use `curl -k`/`--insecure`** to declare a certificate valid.

### 30.2. HTTP redirect/reject

```bash
curl -sS -D - -o /dev/null \
  http://billing.example.com/health
```

Verify the public HTTP response matches policy. Receiving a 308 proves a server redirect — **not** that a fresh browser already knew HSTS before the request.

### 30.3. TLS certificate/SNI

```bash
openssl s_client \
  -connect billing.example.com:443 \
  -servername billing.example.com \
  -verify_return_error \
  -verify_hostname billing.example.com
```

Exact options and CA configuration vary by OpenSSL version. Seeing `CONNECTED` alone is insufficient; verify hostname, trust chain, and expiration.

### 30.4. Proxy→backend HTTPS (when TLS #2 is used)

From an environment where ingress is allowed to reach the backend:

```bash
curl -v \
  --cacert /run/secrets/tls/internal-ca.pem \
  https://spring.internal.example:8443/health
```

The command must verify the backend certificate for `spring.internal.example`; if the hostname only resolves on the internal network, run it from an environment with the proper DNS and trust store. Do not rely on public browser certificates as default backend trust.

### 30.5. Distinguishing cert errors from HTTP redirect errors

| Symptom | Faulty layer | Remediation direction |
| --- | --- | --- |
| Browser reports `ERR_CERT_*` before any HTTP request | Public TLS #1 | Edge certificate chain/SAN/SNI/DNS |
| Nginx 502 with upstream TLS handshake error | TLS #2 | Backend cert/trust/SNI/port |
| Repeated 308/302 to the same URL | Redirect/external scheme | Edge/app ownership and forwarding |
| HSTS absent from browser response | Header owner | Public HTTPS edge/app chain |
| API 403/CSRF | Application security | Token/session/authorization |
| CORS preflight blocked | Browser/API origin policy | CORS allowlist/routing |
| HTTP 200 from public internal port | Network bypass | Block direct backend access |
| Session cookie missing `Secure` | Cookie generation/external scheme | Fix cookie config/trust |
| Redirect `Location` contains internal hostname | Public URL reconstruction | Trusted forwarding/canonical host |

## 31. Testing spoofed forwarding and direct backend bypass

The goal is to prove the **trust boundary**, not just app headers. Use only authorized environments and harmless test routes.

### 31.1. Forged X-Forwarded-Proto from an HTTP client

A safe lab test:

```bash
curl -sS -D - -o /dev/null \
  -H "X-Forwarded-Proto: https" \
  http://billing.example.com/health
```

If the edge allows a client to pass `X-Forwarded-Proto` through to the app hop without overwriting it, the app may assume the request is secure even though the client used HTTP. Correct behavior: **the edge still redirects/rejects HTTP based on real transport**, ignoring forged client headers.

### 31.2. Forged X-Forwarded-Host

```bash
curl -sS -D - -o /dev/null \
  -H "X-Forwarded-Host: attacker.invalid" \
  https://billing.example.com/health
```

Expected: the application must not produce `Location: https://attacker.invalid` or absolute links/callbacks containing the spoofed host. It should reject, ignore, or canonicalize per policy. Always use a harmless test hostname and send no credentials.

### 31.3. Direct backend access

Test network controls from a source **that is not a trusted proxy**: verify whether backend ports 8080/8443 reject connections. Do not declare a NetworkPolicy PASS solely from reading `kubectl get` or manifests; verify actual connectivity under the approved network model.

### 31.4. Client IP allowlists must not trust arbitrary XFF

If an application restricts admin actions by IP, an attacker can inject `X-Forwarded-For: 127.0.0.1` into the HTTP header. Use a trusted proxy chain and reviewed parser/allowlist rather than taking the raw first IP from XFF supplied by an untrusted client.

## 32. Browser and HSTS test scenarios after TLS termination

### 32.1. Fresh browser (dynamic HSTS not yet learned)

1. Use a clean profile/test hostname with no prior HSTS and not on preload; note the HTTPS-first setting.
2. Open `http://billing-lab.example.net/health` with a harmless GET.
3. Observe HTTP port 80 logs and browser network trace: the browser may send HTTP and receive a redirect.
4. The TLS handshake to the HTTPS endpoint must validate cleanly.
5. The final HTTPS response includes STS per policy.
6. Scope your conclusion strictly to that browser/profile; do not equate a redirect with client-side upgrade.

### 32.2. Browser that has learned dynamic HSTS

1. Request the HTTPS lab hostname directly and receive STS `max-age=300`.
2. Open the HTTP URL for the same host in the same profile.
3. The browser should upgrade to HTTPS before hitting the network; HTTP port 80 receives no request for that navigation.
4. Distinguish browser HTTPS-first behavior from HSTS via appropriate browser state/introspection.
5. To reset dynamic state, do so only in the lab using `max-age=0` over HTTPS; do not alter production hostnames.

### 32.3. Parent includeSubDomains and preload

If a browser has learned parent HSTS with `includeSubDomains`, child subdomains are forced to HTTPS. If the browser has not visited the parent yet, the dynamic parent policy may not apply. With preload shipped in browser builds, child subdomains can be forced even on first visit. **Do not enable preload casually** when HTTP-only legacy/internal subdomains exist.

### 32.4. Proxy offload does not eliminate first-contact risk

Both direct-app TLS and proxy-terminated TLS require clients to use HTTPS URLs or HSTS/preload/HTTPS-first. An HTTP 301 at the edge provides no TLS integrity for the **initial request** when a fresh client has not upgraded before touching the network.

## 33. Layered, multi-hop, and stateful test matrix

The cases below are **test designs**, not executed test results. Record the environment, Boot/Security versions, topology, status codes, and evidence.

| Test ID | Type | Condition | Expected evidence |
| --- | --- | --- | --- |
| TLS-01 | Direct app | Boot HTTPS listener :8443 | Valid cert/SAN and app serves HTTPS |
| TLS-02 | Direct app | App only listens on 8443 | No assumed auto-created HTTP listener/redirect |
| TLS-03 | Direct app | Expired cert / wrong SAN | TLS client rejects connection |
| TLS-04 | Edge offload | Browser HTTPS→Nginx→HTTP app | Public TLS OK; internal HTTP hop documented |
| TLS-05 | Edge offload | Direct access to backend port | Rejected by network controls |
| TLS-06 | Edge offload | Internal request lacks forwarded data | App may see HTTP; STS/redirects wrong |
| TLS-07 | Trusted forwarding | Edge resets `Forwarded` and X-* | App reads external scheme/host/port correctly |
| TLS-08 | Forwarded spoof | Client spoofs `X-Forwarded-Proto=https` | Does not bypass HTTP redirect/security controls |
| TLS-09 | Host spoof | Client spoofs `X-Forwarded-Host` | No open redirect or callback URL poisoning |
| TLS-10 | XFF spoof | Client spoofs client IP | Does not bypass IP allowlist |
| TLS-11 | Header double parse | Native + framework both active | Detected and configured to a single strategy |
| TLS-12 | Boot 3.5 | `server.forward-headers-strategy` | Version-appropriate property used |
| TLS-13 | Latest Boot docs | `server.request.header.forwarded.strategy` | Used only when runtime supports it; Boot 4.0 may still use old name |
| TLS-14 | Servlet | Request secure(true) | HSTS writer emits STS |
| TLS-15 | Servlet | Request secure(false) | Default HSTS writer omits STS |
| TLS-16 | Servlet | `redirectToHttps` with HTTP request | App returns 3xx when owning redirects |
| TLS-17 | WebFlux | Mock HTTPS URI/exchange | Reactive HSTS writer matches policy |
| TLS-18 | WebFlux | Mock HTTP URI/exchange | Reactive redirect when app is owner |
| TLS-19 | Redirect loop | Public HTTPS, backend thinks HTTP | No repeated redirects to same URL |
| TLS-20 | Redirect Location | External 443, internal 8080 | Location does not leak internal host/port |
| TLS-21 | Context prefix | Public `/auth`→internal `/` | Callbacks, links, security matchers correct |
| TLS-22 | CDN error | Public HTTPS 502/503 | HSTS/headers comply with edge policy |
| TLS-23 | HSTS duplicate | Both app & edge emit | Single correct browser-visible STS |
| TLS-24 | HSTS first visit | Fresh browser, HTTP URL | Measure HTTP request/redirect; do not overclaim |
| TLS-25 | HSTS learned | Browser received HTTPS STS | HTTP URL upgraded before network |
| TLS-26 | HSTS scope | Parent `includeSubDomains` | Child HTTPS-only after parent learned |
| TLS-27 | HSTS preload | Host only sets preload token | Do not infer static browser preload list inclusion |
| TLS-28 | Custom port | HTTP URL :8080 with HSTS | Upgraded to HTTPS :8080, not rewritten to 8443 |
| TLS-29 | Nginx proxy pass HTTP | Isolated HTTP upstream | Document trust boundary and NetworkPolicy |
| TLS-30 | Nginx proxy TLS | `proxy_ssl_verify on` and CA | Backend cert verified by SNI/hostname |
| TLS-31 | Nginx proxy TLS | Wrong backend cert | Upstream fails closed; verify not disabled |
| TLS-32 | Proxy mTLS | Edge presents client cert to app | App verifies workload identity |
| TLS-33 | Client mTLS edge | Browser cert verified by edge | App receives identity over trusted channel, not raw header |
| TLS-34 | L4 passthrough | Proxy does not terminate TLS | App owns TLS; edge HTTP headers not expected |
| TLS-35 | Secure cookie | Public HTTPS login behind proxy | Session cookie `Secure`/`HttpOnly`/`SameSite` accurate |
| TLS-36 | Cookie domain | Sibling/tenant subdomains | Session cookies not unintentionally shared |
| TLS-37 | OIDC | Public callback via ingress | `redirect_uri` uses HTTPS and correct host/prefix |
| TLS-38 | OIDC | Host injection attempt | No callback URL pointing to attacker host |
| TLS-39 | CORS | Portal→API cross-origin | Allowed origins/credentials accurate |
| TLS-40 | CSRF | Unsafe cookie-session POST missing token | Blocked; DB unchanged |
| TLS-41 | Authz | User B reads user A's object | Denied across both HTTPS topologies |
| TLS-42 | CSP | HTML served by CDN | CSP present on HTML for right origin |
| TLS-43 | HTTP firewall | Encoded/path traversal variants | Cannot bypass filter chain |
| TLS-44 | CDN cache | Personalized responses for user A/B | No cross-user cache leak |
| TLS-45 | WebSocket | Browser `wss://` through proxy | Upgrade/timeouts/authn work properly |
| TLS-46 | SSE | HTTPS stream through edge | Not buffered/cut off against contract |
| TLS-47 | gRPC | Ingress HTTP/2/TLS & upstream | Protocol/certificate trust valid |
| TLS-48 | Cert renewal | Expiration / rotation window | No outage, SNI/cert valid |
| TLS-49 | Multi-POP | Multi-region CDN | Consistent STS, cert, redirects |
| TLS-50 | HTTP fallback | API client sends bearer over HTTP | Prevented via HTTPS base URL; no plaintext token sent |
| TLS-51 | DNS CNAME | Public hostname to CDN | Public TLS cert matches URL hostname |
| TLS-52 | Privacy | Proxy logs | No tokens/PII/private keys stored |
| TLS-53 | Observability | Request ID across proxy/app | Correlated without leaking secrets |
| TLS-54 | Incident | Public TLS OK, upstream 502 | Debug TLS #2/network separately from TLS #1 |
| TLS-55 | Rollback | Switch app TLS ↔ proxy offload | No regression in redirects/cookies/HSTS |
| TLS-56 | Compliance | All hops must encrypt | Evidence of TLS #1/#2/mTLS as required |

### 33.1. You cannot PASS the full matrix with Spring tests alone

`MockMvc`/`WebTestClient` verify framework behavior against mocked/exchange requests. Public TLS certificates, CDN caching, proxy trust sanitization, and edge/app mTLS require network-level tests. Browser HSTS state requires browser E2E tests. Business-action enforcement requires service/DB assertions.

## 34. Symptom-based diagnosis

| Symptom | Likely cause | Evidence required |
| --- | --- | --- |
| Public HTTPS works, STS missing | App sees HTTP after offload; edge does not emit | Public STS, app `isSecure`, chain, CDN headers |
| Browser hits redirect loop | App redirects despite external HTTPS | `Location` hops, trusted forwarded scheme |
| `Location` points to internal:8080 | App unaware of external host/port | Forwarded strategy, canonical URL |
| `Location` points to attacker.invalid | App trusts raw `Host`/`X-Forwarded-Host` | Negative spoof test, host allowlist |
| Session cookie missing `Secure` | Incorrect app scheme/cookie config | Public `Set-Cookie` attributes |
| OAuth `redirect_uri` mismatch | Scheme/host/prefix rewritten | IdP registration and external URL |
| CORS preflight blocked | Scheme/origin mismatch | Browser `Origin`/API headers |
| CSRF 403 over HTTPS | CSRF token/session issue | CSRF tests; do not disable HSTS |
| Browser reports invalid cert | Public TLS #1 SNI/SAN/CA | TLS verification/cert chain |
| Nginx returns 502 with HTTPS upstream | Internal TLS #2 SNI/trust/port | Proxy logs, verified upstream TLS |
| Nginx proxies HTTPS yet vulnerable to internal MITM | Upstream verification disabled | `proxy_ssl_verify`/CA/SNI |
| App API port reachable from Internet | Misconfigured network isolation | Security group/NetworkPolicy connectivity |
| Request `secure=true` despite HTTP client | Forged forwarded header trusted | Edge header overwrite/proxy ACL |
| Some POPs lack HSTS | Staggered/inconsistent CDN config rollout | HTTPS responses across POPs |
| Backend login works, CDN login fails | Cookie/Host/Scheme/Path rewrite | E2E public browser flow |
| Edge mTLS OK, app sees no user | Client identity not securely propagated | Trust assertion contract |
| WebSocket `wss://` fails | Ingress upgrade/timeouts/protocol | WS handshake/edge config |
| Session lost after redirect | Cookie Domain/Path/SameSite or callback SameSite | Browser cookie behavior |
| Backend logs lack client IP | XFF chain stripped or unparsed | Proxy chain contract |
| User B views order A | Authorization or cache bug | ACL/service DB and CDN cache tests |

### 34.1. Reliable investigation sequence

1. Record the full **public URL**: scheme, hostname, port, path, and browser/client type.
2. Diagram **all hops**, noting precisely where TLS terminates and the client/server identities per hop.
3. Verify the public TLS certificate/hostname with a validating client.
4. Identify the redirect/HSTS owners: edge or app.
5. Check HTTP `:80` policy and the final public HTTPS response including errors/3xx.
6. Measure backend scheme/host/port **after** forwarded integration (without logging raw secrets).
7. Verify proxy header sanitization and confirm direct backend access is blocked.
8. Check upstream TLS handshake/trust if re-encryption is used.
9. Trace `Location`, `Set-Cookie`, CSP, and CORS response headers through the public host.
10. Verify login/OIDC/CSRF/session/authorization/caching/WS as applicable.
11. Compare fresh vs. primed HSTS browsers when needed; do not generalize from one profile.
12. Fix at the proper layer and run regression tests; record observed evidence, not just config diffs.

## 35. Case study: migrating Spring MVC from direct HTTPS to ingress TLS offload

### 35.1. State before the change

- `https://shop.example.com:8443` directly hits embedded Tomcat TLS.
- Session cookies have `Secure`; Spring Security `HstsHeaderWriter` emits STS.
- `HttpSecurity.redirectToHttps` handles the HTTP connector.
- OIDC callback registered as `https://shop.example.com/login/oauth2/code/partner`.
- CSP/CORS/CSRF already configured; some WebFlux apps serve streaming APIs.

### 35.2. Migration goal

- Public `https://shop.example.com:443` via ingress.
- Ingress terminates TLS; backend Tomcat listens on HTTP 8080.
- Edge owns port 80 redirects and the HSTS header.
- Only ingress can reach backend HTTP 8080.
- Preserve authentication, session, CSRF, object authorization, and OAuth callback contracts without regression.

### 35.3. Bugs encountered after deployment

1. Browser uses HTTPS at ingress, backend thinks it is `http` and redirects to the public HTTPS URL: **loop**.
2. App `HstsHeaderWriter` omits STS because `isSecure=false`, and ingress does not emit STS yet: browsers stop refreshing HSTS.
3. OIDC `redirect_uri` renders with the internal HTTP host and gets rejected by the IdP.
4. Some session cookies lack `Secure` because configuration relied on request scheme detection.
5. CDN 502 responses lack security headers; separate handling per response owner is needed.
6. CORS origin allowlist for `https://portal.example.com` was misconfigured around the internal scheme.
7. Security team verified the public cert was OK but missed that the backend port was directly reachable inside the cluster.

### 35.4. Remediation plan

1. Designate the **edge** as redirect/HSTS owner and confirm valid public HTTPS listener/cert.
2. Have the edge emit STS on HTTPS responses per domain policy; disable app HSTS **separately** to avoid duplicates.
3. Disable app HTTP redirects in the edge-owned setup, or configure trusted forwarding if the app still needs external scheme awareness; prevent loops.
4. Sanitize incoming forwarded headers at the trust boundary; permit only ingress to connect to the backend.
5. Configure the canonical public URL and trusted forwarding matching the exact Boot minor/patch version.
6. Ensure `Secure` cookies on public responses and correct HTTPS OIDC redirect URIs.
7. Run CSRF, session, callback, CORS, CSP, and authorization regression tests.
8. If compliance requires encrypted-in-transit on ingress→app, adopt verified TLS #2 or mesh mTLS; do not leave plaintext HTTP offload just for convenience.
9. Verify public HSTS across multiple responses/POPs, not just app headers.
10. Monitor certificate renewal and maintain a rollback plan if reverting to direct TLS.

### 35.5. Acceptance matrix

| Invariant | Verification method |
| --- | --- |
| Public URL HTTPS, valid cert | TLS client hostname verification |
| HTTP port 80 redirect/reject | Secret-free public HTTP GET |
| No HTTPS redirect loop | Full redirect trace/browser |
| Single HSTS header owner | Public HTTPS 200/3xx/4xx/5xx inspection |
| Backend unreachable from Internet | Network isolation test |
| Forwarded spoof stripped | Negative tests at edge |
| Secure/HttpOnly/SameSite cookie | Browser public login flow |
| OIDC callback uses external URL | End-to-end auth flow |
| CSRF missing token rejected | Integration test + state assertions |
| Tenant B cannot read A's resources | Object authorization test |
| CORS portal→API allowed | Browser preflight/credential test |
| CSP and cache do not leak | CDN HTML & multi-user tests |
| Upstream TLS #2 (if required) | Verified upstream TLS/mTLS |
| WebSocket/SSE/gRPC operational | Protocol E2E tests |

## 36. Architecture decision: where to terminate to meet your goals?

```mermaid
flowchart TD
    A["Need to serve public HTTPS"] --> B{"CDN / ingress / L7 gateway required?"}
    B -- No --> C["Direct app TLS may fit"]
    B -- Yes --> D{"Does proxy need HTTP inspection for routing/WAF?"}
    D -- No --> E["Evaluate L4 passthrough\nTLS to app"]
    D -- Yes --> F["Terminate TLS at edge"]
    F --> G{"Does compliance/threat model require TLS on edge→app?"}
    G -- Yes --> H["Re-encrypt TLS #2\ncert verification or mTLS"]
    G -- No --> I["Internal HTTP may be acceptable\nwith strict ACL/network policy"]
    C --> J["Choose one HTTPS redirect/HSTS owner"]
    E --> J
    H --> J
    I --> J
    J --> K["Verify external scheme/host,\nsecure cookies, CSRF/CORS/CSP, test public URL"]
```

### 36.1. Practical selection principles

- **Small systems where apps own TLS:** direct-app TLS keeps trust metadata simple, though certificate management becomes harder across many nodes.
- **Many services and CDN:** edge termination streamlines certificates, routing, and WAF, provided hop encryption and forwarded trust are handled.
- **High assurance/compliance:** terminate + re-encrypt with verified TLS or mTLS, or passthrough depending on edge access control needs.
- **Need unmediated client mTLS identity at the app:** consider passthrough or strongly verified identity propagation; never blindly trust arbitrary HTTP headers.
- **In all cases:** valid public TLS certs, HTTPS-first client URLs, a single header/redirect owner, and unweakened app-level security.

### 36.2. Do not use performance as a default excuse to weaken security

TLS overhead can be mitigated with connection reuse, HTTP/2, TLS session resumption, autoscaling, and hardware—measure in your real environment. Never claim "TLS bridging is always too slow" without benchmarks and a threat model, and never turn off upstream certificate verification for speed.

## 37. Implementation and migration checklist

- [ ] Mapped every hop browser→CDN→gateway→ingress→app and each TLS termination point.
- [ ] Assigned clear ownership for public DNS, TLS certificates, key rotation, and incident response.
- [ ] Never referred to a path containing an internal HTTP hop as "end-to-end TLS".
- [ ] Verified public certificate SAN/SNI/expiration/chain.
- [ ] Provisioned direct-app TLS listeners and secrets/keystores/SSL bundles securely.
- [ ] Confirmed that a `server.ssl` listener does not automatically create an HTTP redirect listener.
- [ ] Isolated backend HTTP ports from the Internet and untrusted clients when offloading TLS.
- [ ] Implemented verified TLS #2 or mTLS if compliance requires internal TLS; never disabled verification.
- [ ] Configured appropriate hostname, trust anchors, and certs per app/proxy hop.
- [ ] Distinguished L4 passthrough from L7 TLS termination/re-encryption.
- [ ] Did not confuse PROXY protocol with HTTP `Forwarded`.
- [ ] Verified actual CDN→origin protocol and certificate validation.
- [ ] Designated exactly one owner for public HTTPS redirects.
- [ ] Designated exactly one owner for the HSTS header per public hostname.
- [ ] Verified HSTS is emitted on valid HTTPS responses, not only HTTP 301/308.
- [ ] Enabled `includeSubDomains` only when all descendants are HTTPS-ready.
- [ ] Did not enable `preload` by default merely to raise scanner scores.
- [ ] Tested both fresh and primed HSTS browser profiles when checking first visits.
- [ ] Ensured the backend sees accurate external scheme/host/port/prefix when constructing URLs.
- [ ] Selected Spring Boot forwarded properties for the **exact minor/patch version**, rather than assuming all 4.x releases use the new name.
- [ ] Verified container-native and framework forwarded processing do not double-parse.
- [ ] Configured the edge to strip/overwrite both `Forwarded` and `X-Forwarded-*` from untrusted clients.
- [ ] Restricted backend access to trusted proxy connections only (ACL/NetworkPolicy/mTLS).
- [ ] Validated public hostnames to prevent open redirects and Host header injection.
- [ ] Prevented IP allowlists/rate limiters from trusting raw `X-Forwarded-For`.
- [ ] Eliminated HTTPS redirect loops and internal host/port leaks in `Location` headers.
- [ ] Verified OAuth/OIDC login/logout callbacks use public HTTPS URLs.
- [ ] Verified `X-Forwarded-Prefix` (if used) works with app path matchers.
- [ ] Verified session cookie `Secure`/`HttpOnly`/`SameSite` attributes on public responses.
- [ ] Verified cookie `Domain`/`Path` scope does not unintentionally share tenant sessions.
- [ ] Tested CORS allowlists and credentials against exact public origins.
- [ ] Ensured CSRF continues to protect unsafe cookie-session operations.
- [ ] Verified CSP and output encoding still protect HTML documents.
- [ ] Tested HTTP firewall behavior against path rewrites and encoded variants.
- [ ] Tested object/tenant authorization across both topologies.
- [ ] Verified CDN caching does not leak private data across users or tenants.
- [ ] Ensured edge 4xx/5xx/502/503 responses carry policy-compliant security headers.
- [ ] Verified WebSocket `wss://`/SSE/gRPC E2E without regression.
- [ ] Ensured client certificate identity is never trusted from arbitrary request headers.
- [ ] Set up certificate renewal/expiration telemetry for both TLS #1 and TLS #2.
- [ ] Confirmed proxy logs/traces never store session IDs, bearer tokens, private keys, or PII.
- [ ] Tested public URLs and verified upstream TLS separately from `MockMvc`/`WebTestClient`.
- [ ] Included positive/negative authn/authz/CSRF/CORS cases in the regression suite.
- [ ] Ensured rollback preserves valid HTTPS/certificates and avoids trapping clients with HSTS.

## 38. Self-assessment questions

**1. Does a browser padlock guarantee that the ingress→Spring Boot hop is encrypted?**  
No. Public TLS only protects browser→ingress; upstream may be HTTP if configured that way.

**2. When can `request.isSecure()` be false even though the user is on HTTPS?**  
Behind TLS offload, when the backend receives internal HTTP without trusted forwarded processing.

**3. Does Spring Security create a TLS listener on its own?**  
No. TLS is managed by Spring Boot/the web server or the edge; Spring Security handles HTTPS redirects, HSTS, and HTTP security layers.

**4. Does terminating TLS at a proxy automatically tell the app its external hostname?**  
No. The app may only see internal scheme/host/port; canonical configuration or trusted forwarded metadata is needed.

**5. Why must raw client-supplied `X-Forwarded-Proto` never be trusted?**  
Because it is a spoofable HTTP header, not proof of TLS.

**6. Do all Spring Boot versions share the same forwarded strategy property?**  
Never assume so. Boot 3.5 and Boot 4.0 docs use `server.forward-headers-strategy`, whereas the latest Boot docs introduce `server.request.header.forwarded.strategy`. Check your actual dependency/version and configuration metadata before applying.

**7. Why does a backend serving HTTPS behind ingress still need forwarded metadata?**  
It sees TLS #2 with its internal host rather than the public host/port/path the browser requested.

**8. Does TLS bridging mean a single TLS session passes straight through the proxy?**  
No. The proxy terminates TLS #1 and opens a new TLS #2 session, allowing it to read HTTP in between.

**9. How does TLS passthrough differ from TLS offload?**  
L4 passthrough does not decrypt HTTP at the proxy; the app terminates TLS. Offload means the proxy terminates TLS and forwards HTTP or re-encrypts.

**10. Is `proxy_pass https://` enough to verify backend identity?**  
No. Upstream certificate/hostname/trust verification must be configured; some proxies require explicit enablement.

**11. Why might the HSTS writer stay silent on public HTTPS?**  
The app may see internal HTTP, the filter chain may be bypassed, or the edge may strip the header; check the public response, scheme, and owner.

**12. Does an HTTP→HTTPS 308 at Nginx protect a first-visit HTTP request from AitM?**  
No. The initial HTTP hop remains plaintext if the browser did not upgrade before touching the network.

**13. Are Secure cookies guaranteed if the app sees HTTP behind a proxy?**  
Never infer this from the browser URL. Explicitly configure and inspect public `Set-Cookie` headers; force `Secure` explicitly for session cookies where appropriate.

**14. Does CORS treat two HTTPS subdomains as the same origin?**  
No. Origins include scheme, host, and port; configure explicit CORS policies.

**15. Does HTTPS/mTLS replace CSRF protection or object authorization?**  
No. CSRF and authorization evaluate request intent and user permissions at the application layer, independently of transport.

**16. If the edge verifies an mTLS client cert, does the app automatically know the user identity?**  
No. The edge must pass an assertion over a trusted channel, and the app still verifies trust and authorization.

**17. Does Servlet `web.ignoring` affect the HSTS writer?**  
Yes—it can bypass the security chain so the app skips adding headers on that route; `permitAll` still executes the chain.

**18. Why might redirect `Location` headers contain `http://internal:8080`?**  
The app built absolute URLs using internal scheme/host due to missing trusted forwarded or canonical public config.

**19. On a 502 from Nginx with an HTTPS upstream, which leg should you check first?**  
TLS #2, backend listener, SNI/cert trust/port, and proxy logs; public TLS #1 may still be healthy.

**20. What criteria determine whether to use direct-app TLS or proxy TLS?**  
Needs for L7 routing/WAF/CDN, certificate lifecycle, trust boundaries, mTLS identity, all-hop encryption compliance, measured performance, operational controls, and team ownership.

## 39. Official references and version notes

Examples are provided to illustrate architecture and **are not claimed to have been compiled or run on a specific application**. Always check API and property names against your project's dependencies and versions, especially Spring Boot 3.x vs. 4.x. Unexecuted test cases must never be reported as PASS.

### 39.1. Spring Security HTTPS/HSTS

- [Spring Security — HTTP security concepts (6.5)](https://docs.spring.io/spring-security/reference/6.5/features/exploits/http.html): Spring Security helps configure HTTPS behavior without directly implementing the TLS connection.
- [Spring Security — Servlet HTTPS redirect and proxy](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html): `HttpSecurity.redirectToHttps`, HSTS, and proxy awareness.
- [Spring Security — Reactive HTTPS redirect and proxy](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html): `ServerHttpSecurity.redirectToHttps`, HSTS.
- [Spring Security — Servlet response security headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): HSTS and other security headers.
- [Spring Security — Reactive response security headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): Reactive HSTS.
- [Spring Security — HstsHeaderWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/header/writers/HstsHeaderWriter.html).
- [Spring Security — Reactive StrictTransportSecurityServerHttpHeadersWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/StrictTransportSecurityServerHttpHeadersWriter.html).
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html).
- [Spring Security — Servlet firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html).
- [Spring Security — Reactive firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html).

### 39.2. Spring Boot and Spring Framework forwarded metadata

- [Spring Boot 3.5 — Running Behind a Front-end Proxy](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server): `server.forward-headers-strategy`, `NATIVE`/`FRAMEWORK`, Tomcat context-root redirect.
- [Spring Boot — Embedded Web Servers (latest docs)](https://docs.spring.io/spring-boot/how-to/webserver.html): `server.request.header.forwarded.strategy` on versions documented on that page.
- [Spring Boot 4.0 — Embedded Web Servers](https://docs.spring.io/spring-boot/4.0/how-to/webserver.html): continues describing `server.forward-headers-strategy`; check metadata before upgrading.
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html): SSL bundles, keystores, trust material.
- [Spring Framework — Servlet Forwarded Header Filter](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers): RFC 7239, X-Forwarded headers, trust edge, and `removeOnly`.
- [Spring Framework — WebFlux Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers): `ForwardedHeaderTransformer`/`removeOnly`.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): syntax of `Forwarded`.

### 39.3. Transport security, HSTS, and operational guidance

- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): browser HSTS semantics.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): STS only over HTTPS, max-age, and subdomains.
- [HSTS Preload List Submission](https://hstspreload.org/): preload eligibility, `includeSubDomains` risks, and rollback.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Secure/HttpOnly/SameSite cookies.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy).
- [Nginx — Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, `proxy_set_header`, `proxy_hide_header`, and `proxy_ssl_*`.
- [Nginx — Headers Module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `add_header`/`always` and inheritance.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html).
- [OWASP — HTTP Strict Transport Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html).

**Conclusion:** Choosing between **HTTPS directly at the application** and **TLS termination at a proxy** is a decision about **trust boundaries, certificates, and per-hop protection**, not merely toggling a Spring Security property. With direct TLS, the embedded server owns TLS and private keys; with TLS offload, public HTTPS only protects client→edge while the backend may receive HTTP. If edge→app encryption is required, add TLS #2 **with proper certificate/hostname verification** or mTLS—never just set `proxy_pass https://` and skip verification. Spring Security Servlet/WebFlux handle redirects, HSTS, cookies/sessions, and HTTP protections, yet they must receive accurate **external scheme/host/port** via a trusted proxy or delegate header/redirect ownership to the edge. Safe operation requires **header sanitization and network isolation**, browser-visible HSTS, HTTPS-first links, E2E TLS tests, and never relaxing CSRF, CORS, CSP, HTTP firewall, or object authorization merely because the address bar displays HTTPS.


