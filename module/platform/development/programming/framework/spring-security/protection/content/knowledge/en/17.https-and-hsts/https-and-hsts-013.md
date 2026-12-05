# Testing HTTP, HTTPS Access, and Protocol Detection Behind Proxies

## 1. Context: the browser uses HTTPS while Spring sees HTTP

A Spring Security application runs behind a reverse proxy or load balancer. A user opens `https://app.example.test/api/profile`; the proxy accepts the TLS connection, decrypts it, and forwards the request to the application via `http://10.0.1.25:8080`. Thus there are **two distinct connections**:

- **Client → edge:** HTTPS with a valid public certificate.
- **Edge → origin:** internal HTTP, or HTTPS/mTLS depending on architecture.

If the application relies solely on the origin's network socket, it may assume the incoming request was HTTP. Common consequences:

1. Spring Security creates an HTTP → HTTPS redirect loop even though the browser is already on HTTPS.
2. The `Strict-Transport-Security` (HSTS) header is not emitted in the right place.
3. Redirect `Location` headers point to `http://10.0.1.25:8080`, using the wrong port or hostname.
4. Cookies lack `Secure` when the app mistakenly assumes the request is insecure.
5. OAuth2/login redirects use an `http` callback scheme and get rejected by the identity provider.
6. An Internet client sends `X-Forwarded-Proto: https` trying to trick the app into thinking the external connection used TLS.

This lesson answers: **How do you test HTTP, HTTPS, and the protocol scheme Spring Security detects when requests pass through one or more proxies, without turning forwarded headers into a spoofable trust source?**

This material belongs to the **HTTPS and HSTS** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module covers HTTP and browser defenses in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection; learners must configure both **Servlet and Reactive**, test against web attacks, and diagnose deployment security conflicts. This lesson focuses on **verifying transport paths and real protocol detection** rather than merely enabling an annotation or seeing a header.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish the scheme from the **client**, the scheme on the **upstream socket**, and the **effective** scheme Spring uses after processing forwarded headers.
2. Design tests for HTTP → HTTPS redirects, direct HTTPS, TLS termination at a proxy, and internal HTTP backend paths.
3. Verify HSTS per RFC 6797: valid only over trusted HTTPS, `max-age`, `includeSubDomains`, and `preload` risks.
4. Configure and test `server.forward-headers-strategy` with Spring Boot 3.5, distinguishing Servlet `ForwardedHeaderFilter` from Reactive `ForwardedHeaderTransformer`.
5. Run `curl` and `WebTestClient` tests inspecting `Location`, status codes, HSTS, cookies, `Host`, port, and HTTPS certificates.
6. Identify redirect loops, open redirects via `Host`/forwarded headers, missing or duplicate HSTS headers, and origin HTTP confusion.
7. Explain trust boundaries across multiple proxies, CDNs, or Ingresses, never accepting forwarded headers asserted by Internet clients.
8. Build an end-to-end test matrix, acceptance criteria, and troubleshooting workflow across proxy/Spring Security upgrades.

## 2. Three views of the protocol that must be recorded separately

Consider the topology:

```mermaid
flowchart LR
  B["Browser<br/>https://app.example.test"] -- "TLS 443" --> E["Edge proxy<br/>TLS termination"]
  E -- "Internal HTTP 8080" --> A["Spring Boot<br/>WebFlux or Servlet"]
  E -. "Verified origin metadata<br/>X-Forwarded-Proto: https" .-> A
```

At least three values are easily confused:

| Property | Example | Who has authority to assert it? |
| --- | --- | --- |
| **External scheme** | `https` | Real TLS connection between browser and edge |
| **Internal transport** | HTTP from edge to origin | Backend socket and network infrastructure |
| **Effective request scheme** | Spring sees `https` after processing proxy metadata | Web server/Framework applying trusted forwarded header rules |
| **External authority** | `app.example.test:443` | Host/SNI/route validated by the edge |
| **Internal authority** | `10.0.1.25:8080` | Internal upstream configuration |

**Backend HTTP does not prove the client used HTTP.** Conversely, an `X-Forwarded-Proto: https` header alone does not prove the client used TLS.

### 2.1. Two common models

**Model A — TLS at the application:**

```text
Browser -- HTTPS --> Spring Boot (TLS listener)
```

The app sees HTTPS directly. Certificate validity, HSTS, and redirects can be exercised on the same HTTPS endpoint, though the HTTP server may also run a separate listener for redirects.

**Model B — TLS terminated at the proxy:**

```text
Browser -- HTTPS --> Edge -- HTTP/HTTPS --> Spring Boot
                       |
                       +-- trusted scheme/host metadata
```

The app may need forwarded header processing to observe effective `https`. However, the proxy must be a **trusted boundary** controlling all header sources, and the Internet must not reach the origin directly bypassing equivalent rules.

### 2.2. Separate scheme from authentication

A request carrying `Authorization: Bearer ...` can still traverse unencrypted HTTP if the edge fails to enforce HTTPS. Passing authentication does not guarantee transport encryption.

Conversely, HTTPS and HSTS do not grant authorization to read documents. After transport verification, Spring Security still requires CSRF/CORS/session policies, authentication, and per-user/tenant authorization.

## 3. Invariants to verify

| ID | Invariant | Expectation |
| --- | --- | --- |
| T01 | Public HTTP is safely handled | HTTP → HTTPS redirect or explicit rejection; never serve private data over cleartext |
| T02 | Valid-cert HTTPS serves content | No infinite HTTPS redirect loop |
| T03 | `Location` uses an authorized authority | Scheme `https` with proper host/port/path; no internal host/IP |
| T04 | Browser learns HSTS only from trusted HTTPS | Never treat HSTS over HTTP as proof of protection |
| T05 | HSTS has a single policy owner | No duplicate or conflicting headers between app and edge |
| T06 | Proxy reports external scheme accurately | Spring sees HTTPS when TLS terminates at a trusted proxy |
| T07 | Forged forwarded headers cannot alter security decisions | Clients cannot force fake scheme/host onto origin |
| T08 | Authentication cookies set `Secure` properly | No session token leakage over HTTP |
| T09 | OAuth2 callbacks and absolute URLs are accurate | No `http` redirects or wrong ports |
| T10 | CSP/mixed content and CORS do not fail from wrong scheme | HTTPS pages never call HTTP APIs |
| T11 | Backend origin is unreachable from Internet bypassing policy | Redirects, WAF, and trust boundaries cannot be bypassed |
| T12 | Behavior stays stable after proxy/framework updates | Regression coverage for both HTTP/HTTPS and both sides of the proxy |

Crucially: **do not verify HSTS merely by grepping for a header string**. Verify the real transport path, certificate, browser-accepted response, and whether the HSTS policy fits the entire domain.

## 4. Comparing HTTPS redirects and HSTS

| Mechanism | Where is it triggered? | Effect | Limitation |
| --- | --- | --- | --- |
| HTTP → HTTPS redirect | Edge or Spring Security | Upgrades an active HTTP request to HTTPS | First HTTP request may already be intercepted or altered |
| HSTS | Browser-accepted HTTPS header or preload | Browser proactively uses HTTPS for known hosts | Does not provide TLS/certs; does not apply to all HTTP clients |
| TLS termination | Edge or origin | Encrypts and authenticates the connection | Subsequent backend hops must be protected separately |
| `X-Forwarded-Proto`/`Forwarded` | Authenticated proxy | Conveys external scheme to the backend | Spoofable if clients can supply them |
| Cookie `Secure` | Cookie/session policy | Browser only transmits cookie over qualifying secure transport | Does not replace full TLS or HSTS |
| HTTPS-only client policy | Browser/app settings | Attempts HTTPS first or blocks HTTP | Does not replace server configuration |

### 4.1. Why are both redirects and HSTS needed?

For a user who has never learned the domain's HSTS policy and enters `http://app.example.test`, an unprotected HTTP redirect can be tampered with by an on-path attacker. Once the browser receives valid HSTS over HTTPS, subsequent navigations upgrade proactively to HTTPS before sending any HTTP request.

Preloading is a separate mechanism distributing a curated HSTS list in browsers—**it does not happen automatically just because the origin includes the `preload` token**.

### 4.2. Do not confuse an HTTPS redirect with HTTPS throughout the entire journey

If `http://app.example.test/api/me` returns an HTTPS redirect, the client may already have transmitted the URL, non-`Secure` cookies, or request metadata in that first HTTP request. Tests checking redirects should send **credential-free GET requests**. Never send real passwords, bearer tokens, or live session cookies over HTTP just to test whether a redirect occurs.

## 5. HSTS under RFC 6797: mandatory fundamentals

An HTTPS response can send:

```http
Strict-Transport-Security: max-age=300
```

After rollout and careful review, the policy can be lengthened:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Directives:

| Directive | Meaning | Deployment risk |
| --- | --- | --- |
| `max-age=300` | Browser caches policy for 300 seconds | Useful during staging trials |
| `max-age=31536000` | 1-year policy retention | Hard to roll back if HTTPS is not sustained |
| `includeSubDomains` | Applies to subdomains | Can break legacy HTTP-only subdomains |
| `preload` | Signals intent for preload list enrollment | Does not auto-enroll; carries strict eligibility rules |
| `max-age=0` | Requests clearing learned policy for that host | Does not clear static preload entries or parent policies |

**Standard note:** RFC 6797-compliant browsers must **ignore** `Strict-Transport-Security` headers received over insecure HTTP, or over TLS with errors/untrusted certificates. Browsers also do not store HSTS policies for IP literals under RFC 6797; behavior on `localhost` varies by browser policy. Always test against a **staging hostname with trusted TLS** rather than concluding full HSTS behavior from `https://127.0.0.1`.

### 5.1. Prerequisites before enabling `includeSubDomains`/`preload`

- The apex domain and **all related subdomains** must support HTTPS, including admin hosts, legacy services, dependent DNS names, and callbacks.
- Operational plans exist for certificates, renewals, redirects, subdomain ownership, and domain migrations.
- Services on HTTP-only ports/hostnames are migrated or isolated into an appropriate domain boundary.
- Incident procedures cover certificate failures: on HSTS hosts, browsers block users from clicking past warnings.
- Never raise `max-age` to a large value or enable `preload` before subdomain inventory is complete.

### 5.2. Evaluating HSTS responses along the path

| Response | Does the browser learn HSTS? | Notes |
| --- | --- | --- |
| Trusted HTTPS, valid header | Yes, per browser policy | Duration governed by `max-age` |
| HTTP carrying HSTS header | **No** | Browser must ignore |
| HTTPS with invalid certificate | **Untrusted** | Never disable verification to test |
| HTTPS via CDN where edge strips HSTS | Policy missing | Inspect final public response |
| HTTPS from internal origin while client spoke HTTP | No | Backend transport does not grant browser trust |
| HTTPS page omits HSTS after domain learned it | Old policy may still apply | Do not assume policy was cleared |
| `max-age=0` over trusted HTTPS | Requests clearing host's dynamic policy | Preload/parent policies may still enforce HTTPS |

### 5.3. `curl` is not a browser HSTS-state test

`curl -I https://...` verifies **received headers and the TLS handshake**, but it does not prove a browser stored, retained, and upgraded `http://...` on the next visit. Some curl builds support explicit HSTS options; do not equate default curl behavior with a stateful browser HSTS store.

To verify browser upgrades, use an isolated profile, DevTools, and recorded domain state, distinguishing HSTS from the browser's built-in HTTPS-Only/HTTPS-First features.

## 6. Assigning responsibility: should Spring Security or the edge own redirects/HSTS?

Both architectures are valid, provided **one clear owner controls scheme enforcement and HSTS**.

### 6.1. Edge as owner

```text
HTTP client → Edge HTTP listener → HTTPS redirect
HTTPS client → Edge HTTPS listener → HTTP/HTTPS upstream → Spring
                          |
                          +-- HSTS header at edge
```

Advantages: public scheme and TLS certificates are clear at the edge, and HTTPS redirects happen **before** requests hit the app. The backend does not need to repeat HTTP→HTTPS redirects once the edge enforces them completely.

Requirements: Spring still needs accurate external scheme awareness for absolute URLs, login redirects, and cookie/CSRF origins; and the origin must block direct Internet access bypassing the edge.

### 6.2. Application as owner

```text
HTTP client → Edge → Spring sees effective http → Spring redirects to https
HTTPS client → Edge → Spring sees effective https → Spring responds + HSTS
```

Requirements: scheme conveyed across trusted proxies must be accurate; no loops; 4xx/5xx responses and routes outside the security chain must be evaluated separately.

### 6.3. Prevent two layers from emitting conflicting policies

A CDN emitting HSTS `max-age=300` while Spring emits `max-age=31536000; includeSubDomains` produces **multiple headers with the same name**. RFC 6797 directs user agents to process only the first HSTS header field, making hop ordering produce unpredictable behavior.

In production, designate **one HSTS emitter** for public HTTPS responses; if the edge manages it, strip or overwrite any upstream HSTS header cleanly. Assert both header count and final value—not merely that at least one header exists.

## 7. Spring Boot 3.5: configuring forwarded header detection

Behind a proxy, typical headers include:

```http
Forwarded: for=192.0.2.10;proto=https;host=app.example.test
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.test
X-Forwarded-Port: 443
X-Forwarded-Prefix: /portal
```

**These values are meaningful only when emitted by a trusted proxy after inspecting the client connection.** Any Internet client can forge them; if the edge fails to strip or overwrite them, the backend cannot reliably tell the source apart.

In **Spring Boot 3.5.x**, the typical property is:

```properties
# Choose ONE of NONE / NATIVE / FRAMEWORK.
server.forward-headers-strategy=framework
```

| Value | Meaning | When appropriate |
| --- | --- | --- |
| `NONE` | Do not automatically apply forwarded scheme/host | Direct origin or trust boundary not yet established |
| `NATIVE` | Embedded HTTP server/container handles natively | When adapter supports required headers and trust rules |
| `FRAMEWORK` | Spring Framework handles forwarded support | When native lacks needed support; Filter for Servlet, Transformer for Reactive |

Spring Boot 3.5 documentation notes that certain cloud environments default to `NATIVE`, while others default to `NONE`. **Never assume forwarded headers are automatically enabled.**

**Version difference:** Spring Boot 4.x documentation introduces `server.request.header.forwarded.strategy` in newer docs. Do not copy 4.x property names into Boot 3.5 expecting them to work. Pin your version and check the exact documentation branch.

### 7.1. Servlet and WebFlux use different components

| Stack | Spring Framework forwarded handler | Purpose |
| --- | --- | --- |
| Servlet / Spring MVC | `ForwardedHeaderFilter` | Wraps Servlet request/response with external scheme, host, port |
| Reactive / WebFlux | `ForwardedHeaderTransformer` | Transforms `ServerHttpRequest` before WebFlux handlers run |
| Native HTTP adapter | Container-dependent | Updates scheme/remote metadata using native capabilities |

In WebFlux, a bean named `forwardedHeaderTransformer` can be detected by the Framework; however, when Spring Boot already configures it via `server.forward-headers-strategy=framework`, **do not register a duplicate transformer bean**. If `removeOnly` is needed to drop untrusted headers, configure it carefully per Spring Framework docs instead of blindly processing and stripping inconsistently.

### 7.2. Do not pick `FRAMEWORK` as a shortcut to trust every Internet client

Enabling `FRAMEWORK` **does not define a list of trusted proxy IPs**. Enable it only after:

1. Network policy ensures the origin accepts traffic solely from trusted proxies/mesh.
2. The entry proxy strips client-sent `Forwarded` and all `X-Forwarded-*` headers or rebuilds controlled headers.
3. The proxy records accurate external `proto`, `host`, `port`, and multi-hop rules.
4. Header-spoofing tests run against both the **edge** and **direct origin connectivity** in an authorized environment.
5. TLS redirects, cookies, OAuth callbacks, and HSTS are tested on the public hostname.

## 8. Trust boundaries across multiple proxies

A topology may look like:

```mermaid
flowchart LR
  C["Browser HTTPS"] --> D["CDN TLS"]
  D --> I["Ingress TLS/HTTP"]
  I --> S["Spring Boot HTTP"]
  D -. "Strips client-sent headers" .-> I
  I -. "Normalized forwarded metadata" .-> S
```

The danger is not only missing headers, but **conflicting** headers:

```http
Forwarded: proto=http;host=attacker.invalid
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.test
```

If layers prioritize headers differently, Spring can redirect to the wrong host or scheme. There is no universal "trust the first header" rule safe across all topologies.

### 8.1. Edge handling principles

- Strip or overwrite **all** unverified client-supplied forwarded metadata.
- Avoid sending conflicting `Forwarded` and `X-Forwarded-*` headers; pick what your server/framework supports and test precedence.
- Accept connections only from verified proxies/mesh via network policy and trust configuration.
- If TLS terminates at a CDN before an HTTP Ingress, Ingress cannot just report `$scheme` of CDN→Ingress as external scheme; it must rely on metadata **authenticated by the CDN**.
- On unknown public `Host` values, return 400/421/404 per edge policy instead of echoing arbitrary `Host` into `Location`.
- Never use client-supplied forwarded hosts for tenant authorization or authn/authz bypasses.

### 8.2. What security flaws can a forged `X-Forwarded-Proto` cause?

Suppose a client connects over HTTP to the edge while sending:

```http
X-Forwarded-Proto: https
```

If the edge forwards that header untouched and Spring concludes the request is already secure, app-level HTTP→HTTPS redirects can be skipped, fake absolute HTTPS URLs emitted, or cookie/CSRF policies misled—while the external connection **remains HTTP**.

Testing must verify the edge **refuses to trust** forged values, not merely that Spring parses header syntax.

## 9. Illustrative NGINX configuration: edge TLS redirect and controlled forwarded metadata

A **staging** example for hostname `app.example.test`:

```nginx
# Approach: edge owns redirects and HSTS.
# Certificate paths are placeholders, not files to create verbatim.
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /path/to/staging-fullchain.pem;
    ssl_certificate_key /path/to/staging-private-key.pem;

    # Use a short max-age while testing HSTS policy.
    # Do not enable includeSubDomains/preload in this test.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;

        # Verified canonical public authority.
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Do not forward client-supplied Forwarded header.
        proxy_set_header Forwarded "";

        # When edge is the sole HSTS emitter:
        proxy_hide_header Strict-Transport-Security;
    }
}
```

**Do not deploy this snippet as production-ready configuration.** It omits default-server rejection of unknown Hosts, TLS protocols/ciphers, upstream health checks, timeouts, IP allowlists, network segmentation, rate limiting, monitoring, and certificate lifecycle automation.

Key notes:

- `308` preserves method and body per HTTP semantics, yet **the initial HTTP request remains unencrypted**. Verify 308 compatibility with older clients and never test redirects using POSTs carrying real credentials.
- `$request_uri` can contain sensitive query strings. Here it builds the redirect target; **never** log raw `$request_uri` in production just for debugging.
- Hardcoding `X-Forwarded-Proto https` is safe **only inside the TLS server block actually receiving client HTTPS**. If NGINX sits behind a CDN receiving HTTP, use a different chain of trust.
- `proxy_hide_header Strict-Transport-Security` prevents the origin's HSTS from colliding with edge-managed HSTS. Omit it if the app is the primary HSTS owner.
- Block direct access to `127.0.0.1:8080` from the Internet rather than merely placing a reverse proxy in front of an open origin.
- `server_name` alone is not enough for unknown hosts; add an appropriate default virtual host rejection policy.

### 9.1. When HTTPS terminates at the proxy while the origin speaks HTTP

A request to `https://app.example.test/public/ping` may reach Spring over an HTTP socket. If Boot applies forwarded metadata from the trusted proxy, Spring sees effective scheme `https`, so a Spring Security redirect-to-HTTPS rule **will not** trigger another redirect.

If Boot ignores those headers, Spring only sees `http` and redirects to `https://...` in an endless loop:

```mermaid
sequenceDiagram
  participant B as Browser
  participant P as HTTPS Proxy
  participant A as Spring Boot
  B->>P: GET https://app.example.test/api/me
  P->>A: GET http://internal:8080/api/me
  A-->>P: 302/redirect https://app.example.test/api/me
  P-->>B: Location https://app.example.test/api/me
  B->>P: GET https://app.example.test/api/me
  Note over B,A: Loops while app keeps seeing http
```

Tests must catch **redirect loops**, not stop after seeing a single redirect that looks valid.

## 10. Spring Security 6.5: enabling HTTPS redirects when the app owns the policy

In Spring Security **6.5**, both Servlet and Reactive documentation provide `redirectToHttps`.

### 10.1. Servlet / Spring MVC

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletHttpsConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http
            .redirectToHttps(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated());

        return http.build();
    }
}
```

Older branches used `requiresChannel(channel -> channel.anyRequest().requiresSecure())`. Never mix snippets across branches without checking method signatures and deprecations. The snippet above **lacks an authentication mechanism**; it illustrates redirects and authorization only.

### 10.2. Reactive / Spring WebFlux

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveHttpsConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .redirectToHttps(Customizer.withDefaults())
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated())
            .build();
    }
}
```

Reactive uses `ServerHttpSecurity` and `SecurityWebFilterChain`—**never** Servlet `HttpSecurity`/`SecurityFilterChain`.

### 10.3. Note for topologies already redirecting at the edge

When NGINX or a CDN handles all HTTP→HTTPS redirects, Spring does not necessarily need to redirect again. If enabled for defense in depth, the app must see the accurate effective scheme or it will loop.

**Never treat `httpsRedirectWhen(exchange -> headers.containsKey("X-Forwarded-Proto"))` as a safe HTTPS check.** Reference docs show header-presence examples for specific topologies, yet **header presence neither proves the value is `https` nor proves it came from a trusted proxy**. Before adopting such logic, enforce a network trust boundary, write spoofing tests, and verify exact API version semantics.

## 11. HSTS in Spring Security: verify the right scheme and emitter layer

Spring Security supports HSTS response headers and enables them by default in modern security header configurations. However, **the exact default header and whether it appears on every response depend on version, filter chain, scheme, and edge behavior**. Never infer `max-age` or `preload` merely from enabling Spring Security.

### 11.1. Customizing HSTS on Reactive for pilot testing

When the **application** emits HSTS and receives trusted external scheme metadata:

```java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveHstsPilot {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .headers(headers -> headers
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofMinutes(5))
                    .includeSubdomains(false)
                    .preload(false)))
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated())
            .build();
    }
}
```

This is an **alternative configuration**—do not register it alongside `ReactiveHttpsConfiguration` from Section 10 if both define catch-all `SecurityWebFilterChain` beans. Combine redirect and HSTS cleanly into one reviewed chain when needed.

### 11.2. HSTS in Servlet

In Spring Security Servlet, the corresponding API is `headers(headers -> headers.httpStrictTransportSecurity(...))` per your version's Javadoc/reference. The two stacks **do not share the same HSTS DSL**, even though the emitted HTTP header format is identical.

If the CDN/NGINX emits HSTS, do not also keep a separate HSTS writer active in Spring just to emit duplicate headers; pick one owner and verify the final public response.

### 11.3. The header does not prove TLS terminates at the app

Behind a TLS proxy, Spring can emit HSTS based on the effective scheme from forwarded headers even when the upstream socket is HTTP. The browser only trusts HSTS received over the **real HTTPS connection to the edge**. This is spec-compliant when trust boundaries hold, yet encryption/anti-sniffing on the edge→origin hop must still be verified if required by infrastructure policy.

## 12. Topology-based test matrix

| ID | Client → edge | Edge → origin | Scheme Spring should see | Expectation |
| --- | --- | --- | --- | --- |
| P01 | HTTP into edge | Not forwarded | No request reaches Spring | Redirect HTTPS or reject |
| P02 | Valid HTTPS | Internal HTTP | `https` after metadata processing | No redirect loop; accurate final HSTS |
| P03 | Valid HTTPS | HTTPS/mTLS | `https` | Valid response; certificates verified on both hops |
| P04 | Direct HTTP to test origin | HTTP | `http` | Per test policy; verify no public exposure |
| P05 | Direct HTTPS to app TLS listener | HTTPS | `https` | No redirect; HSTS if app owns it |
| P06 | External HTTP + forged XFP=https | Edge sees HTTP | Forged value ignored | Still redirects/rejects HTTP |
| P07 | External HTTPS + client-sent XFP=http | Internal HTTP | `https` enforced by edge | No loop or downgrade |
| P08 | HTTPS + unknown Host | Per edge policy | Unknown authority rejected | No redirect to attacker host |
| P09 | HTTPS + conflicting forwarded headers | Multiple proxies | Canonical scheme/host controlled | No wrong-host/wrong-protocol redirect |
| P10 | HTTPS through CDN and NGINX | Internal HTTP | Original scheme across trusted chain | No TLS metadata lost at intermediate hop |
| P11 | HTTPS + cookie session | Internal HTTP | `https` | Valid `Secure` cookie, redirect, and CSRF |
| P12 | HTTPS + OAuth2 login | Internal HTTP | `https` | Callback URI uses public host |
| P13 | HTTPS + HTTP/2 client | HTTP/1.1 upstream | External HTTPS | Redirect/HSTS behavior unchanged |
| P14 | HTTPS, invalid cert | Any | — | Browser/curl fails closed; never bypass cert check |
| P15 | HTTPS, duplicate HSTS from two hops | Internal HTTP | — | Detected and consolidated to one owner |
| P16 | HTTPS, 404/500 responses | Any | — | Security headers match owner policy; no internal host leak |

This is a **topology expectation table**, not automatic out-of-the-box behavior for every Spring Boot app. Verify in your test suite where redirects and HSTS are enabled and which chains match each route.

## 13. Using `curl` to test HTTP redirects without sending sensitive data

In an authorized staging environment, use the hostname and certificate provisioned for testing.

### 13.1. Checking the initial HTTP hit

```bash
# Never include bearer tokens or real cookies.
curl --http1.1 --silent --show-error \
  --dump-header - --output /dev/null \
  'http://app.example.test/public/ping'
```

Inspect:

- Redirect status (such as 301/302/307/308) or explicit rejection per policy.
- `Location` starts with `https://app.example.test/...` with the expected path/query.
- No `Location: http://...` or `Location: https://10.0.1.25:8080/...`.
- If HSTS appears on the HTTP response, **browsers ignore it** and it does not count as an HTTPS policy.

Omit `--location` in this step so automatic following does not obscure the initial HTTP hop.

### 13.2. Checking the HTTPS destination

```bash
curl --http1.1 --silent --show-error \
  --dump-header - --output /dev/null \
  'https://app.example.test/public/ping'
```

Verify:

- TLS certificate validates hostname and chain—never use `-k`/`--insecure`.
- Real application status (200, 401/403 per test route) rather than a redirect loop.
- `Strict-Transport-Security` header matches owner policy over HTTPS.
- `Content-Type`/`X-Content-Type-Options`, cache headers, and cookies as appropriate.
- Zero internal IPs, internal hostnames, or `http` schemes in absolute links/redirects.

### 13.3. Checking bounded redirect chains

```bash
curl --http1.1 --silent --show-error \
  --location --max-redirs 5 \
  --dump-header - --output /dev/null \
  'http://app.example.test/public/ping'
```

Use a **public GET path** so no credentials traverse HTTP. If `curl` hits the redirect limit or `Location` loops, fix effective scheme and forwarded headers before weakening security policies.

**Never** treat a single successful `curl -L` run as proof that the whole policy is sound: inspect each hop, initial status, and certificate validation.

## 14. Testing HTTPS against a specific IP: `--resolve`

Passing `-H 'Host: ...'` against an `https://IP` URL fails to test TLS SNI and hostname verification properly. Use instead:

```bash
curl --http1.1 --silent --show-error \
  --resolve 'app.example.test:443:192.0.2.20' \
  --dump-header - --output /dev/null \
  'https://app.example.test/public/ping'
```

`192.0.2.20` is a documentation IP; substitute your authorized staging IP. `--resolve` keeps **the hostname in the URL** to exercise SNI and matching certificates while pinning TCP connections to a specific IP. Never pass `--insecure` to hide certificate errors.

### 14.1. Testing HTTP/2 and HTTP/1.1

When production supports HTTP/2:

```bash
curl --http2 --silent --show-error \
  --dump-header - --output /dev/null \
  'https://app.example.test/public/ping'

curl --http1.1 --silent --show-error \
  --dump-header - --output /dev/null \
  'https://app.example.test/public/ping'
```

A `curl` binary built without HTTP/2 support will reject `--http2`; do not assume that means the server lacks HTTP/2. With HTTP/2, `:scheme`/`:authority` are derived by the edge from connection/request metadata, and proxies may downgrade to HTTP/1.1 upstream. Confirm scheme and authority stay accurate across hops.

## 15. Browser testing: how is HSTS actually persisted?

`curl` tests response headers and TLS, not stateful browser HSTS persistence.

### 15.1. Testing sequence

1. Pick a staging hostname with a trusted certificate that is not accidentally preloaded.
2. Start a clean browser profile (or isolated test environment) with no existing HSTS state.
3. Visit `https://app.example.test` and observe the `Strict-Transport-Security` header.
4. Once the browser accepts the policy, enter `http://app.example.test/...` in the same profile.
5. Verify the browser enforces HTTPS **before sending an HTTP request onto the wire** if HSTS is active, rather than merely following an HTTP redirect.
6. Use DevTools Network and server logs to distinguish HSTS upgrade, HTTP redirect, HTTPS-First, and preload behavior.
7. Use another clean profile or expiry cycle to verify rollback; never tamper with HSTS stores in end-user production browsers.

### 15.2. Common conclusion traps

- The browser may try HTTPS first via HTTPS-First/HTTPS-Only mode, **not HSTS**.
- The domain may already be in the preload list, upgrading even a clean profile.
- Under RFC 6797, browsers do not store HSTS host entries for IP literals.
- HSTS sent over HTTP proves nothing; browsers ignore it.
- On invalid TLS certificates, HSTS hosts block bypassing browser warnings.
- HSTS scopes to the **hostname**, not individual URL paths—there is no `/legacy` path exemption on the same host.

## 16. Testing the real app with Spring Boot `RANDOM_PORT`

Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` to start a real HTTP server instead of mocks alone. The example below targets **Spring Boot 3.5.x** and Spring Security 6.5.x with `redirectToHttps` active in the test profile.

### 16.1. An HTTP GET must produce a redirect

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.main.web-application-type=reactive")
class HttpToHttpsRedirectTest {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://127.0.0.1:" + port)
            .build();
    }

    @Test
    void httpGetRedirectsToHttps() {
        client.get()
            .uri("/public/ping")
            .exchange()
            .expectStatus().is3xxRedirection()
            .expectHeader()
            .valueMatches("Location", "^https://.*");
    }
}
```

**Conditions:** The context loads `ReactiveHttpsConfiguration` from Section 10, no test profile disables redirects, and no upstream parser rejects the request before Spring. This test verifies **the HTTP listener's response**; it does not test HTTPS endpoints because `RANDOM_PORT` here only listens on HTTP.

Do not blindly follow the redirect to `https://127.0.0.1:443` and treat certificate errors as firewall issues—that is simply an **unconfigured TLS test endpoint**. Testing real HTTPS requires starting the server with a valid test SSL certificate for the hostname or testing against a TLS-enabled staging reverse proxy.

### 16.2. Mocked `WebTestClient` does not prove TLS

`WebTestClient.bindToApplicationContext(context)` invokes WebFilters inside a mock HTTP exchange; `MockServerHttpRequest` can specify an `https://` URI, yet no TLS handshake, SNI, or certificate check occurs.

Evidence classification table:

| Test | Checks TLS handshake? | Checks Spring Security chain? |
| --- | --- | --- |
| `MockServerHttpRequest("https://...")` | No | Only if chain is attached properly |
| `WebTestClient.bindToApplicationContext` | No | Yes, if security is wired into context |
| `WebTestClient.bindToServer("http://...")` | No | Yes, through HTTP server |
| `WebTestClient.bindToServer("https://...")` | Yes | Yes, if reaching Spring over TLS |
| `curl` HTTPS through edge | Yes | Yes, when edge forwards to reachable origin |
| Browser HSTS-state test | Yes + browser policy | Possible depending on response path |

**Never label a mock request carrying an `https` URI as "HTTPS tested."** It only exercises scheme-reading logic against simulated metadata.

## 17. Test-only diagnostic endpoint to observe effective scheme/host

When debugging a redirect loop, the fastest approach is observing the scheme **WebFlux actually sees** after forwarded processing. Expose a diagnostic endpoint restricted to test/staging profiles—never on production Internet traffic:

```java
import java.util.Map;

import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
@Profile("scheme-diagnostics")
class SchemeDiagnosticsController {

    @GetMapping("/__test/scheme")
    Map<String, Object> scheme(ServerWebExchange exchange) {
        var request = exchange.getRequest();
        var uri = request.getURI();

        return Map.of(
            "scheme", String.valueOf(uri.getScheme()),
            "host", String.valueOf(uri.getHost()),
            "port", uri.getPort()
        );
    }
}
```

This snippet **never returns** raw `Forwarded`, `X-Forwarded-*`, bearer tokens, cookies, query strings, or user identities. Since even host and port can reveal deployment metadata, restrict it to access-controlled staging. If the app redirects HTTP to HTTPS before handlers run, HTTP requests won't reach the probe; use a **scoped** test diagnostic profile to observe behavior without lowering production defenses.

### 17.1. Experiments to run

| Request to staging probe | Context | Expected scheme/host |
| --- | --- | --- |
| HTTPS through edge | Edge sets trusted XFP | `https` / public host |
| Direct internal HTTP to origin | No forwarded headers | `http` / internal test host |
| External HTTP + forged XFP=https | Edge sanitizes | Must stay HTTP / not become HTTPS |
| External HTTPS + forged XFP=http | Edge sanitizes | Remains HTTPS |
| HTTPS via CDN→Ingress | Valid trust chain | HTTPS without scheme loss at middle hop |
| HTTPS with conflicting forwarded headers | Edge normalizes | Canonical host/scheme per policy |

**Do not use `request.getSslInfo() != null` as the sole check for external HTTPS** behind an edge proxy: `SslInfo` reflects TLS **directly at the origin**, whereas effective request scheme comes from trusted proxy metadata.

## 18. Testing Servlet apps with MockMvc and limits of `.secure(true)`

In Spring MVC, channel security logic can be tested via mocks:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletHttpsPolicyTest {

    @Autowired
    MockMvc mvc;

    @Test
    void insecureMockRequestRedirects() throws Exception {
        mvc.perform(get("/public/ping")
                .secure(false))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void secureMockRequestIsNotRedirected() throws Exception {
        mvc.perform(get("/public/ping")
                .secure(true))
            .andExpect(status().isOk());
    }
}
```

Prerequisites: Spring Security is integrated into MockMvc, `ServletHttpsConfiguration` is active, and `/public/ping` returns 200. `.secure(true)` **does not establish a TLS session**—it only sets a mock flag. To test real backend TLS, use an actual HTTP/HTTPS server integration test.

### 18.1. Servlet `ForwardedHeaderFilter` and proxy scheme

With Boot 3.5 `server.forward-headers-strategy=framework`, Spring Framework uses `ForwardedHeaderFilter` on Servlet and `ForwardedHeaderTransformer` on Reactive. Tests must confirm the filter/transformer executes **before security channel logic inspects the scheme**. Never instantiate `ForwardedHeaderFilter` manually outside the container context and treat it as proving real Boot wiring.

## 19. Checking cookies/sessions and login redirects

Transport security directly affects cookies, sessions, and OAuth2:

| Component | Required verification |
| --- | --- |
| `Set-Cookie: ...; Secure` | Live session cookie includes `Secure` over HTTPS |
| `HttpOnly` and `SameSite` | Match policy; do not treat as CSRF replacement |
| Login redirect | `Location` uses HTTPS + public host, never internal IP |
| OAuth2 redirect URI | Provider receives exact `https://app.example.test/...` |
| Logout | Redirect does not downgrade to HTTP; session invalidated |
| CSRF token | Functions properly on cookie/session form POSTs |
| Session fixation | Cookie/session rotates per security policy |
| API bearer tokens | Never sent over HTTP to "test redirects" |
| Mixed content | HTTPS pages load no blocked `http://` APIs/JS/CSS |
| CORS | Allowed origin scheme matches real frontend; never convert `http` to `https` by trusting client headers |

When proxies fail to convey the external scheme, frameworks build absolute URLs with internal `http`, breaking OAuth2 callbacks against strict redirect URI allowlists. Never "fix" this by permitting wildcard callbacks or disabling CSRF.

### 19.1. Do not infer `Secure` cookies from HSTS alone

HSTS and cookie `Secure` are independent mechanisms. An HSTS-primed browser upgrades requests automatically, yet session policy must still set `Secure`, `HttpOnly`, and `SameSite`. Verify on the **final public response through the HTTPS edge**, not solely against an internal HTTP backend.

## 20. `Host`, `Location`, and open redirects under scheme spoofing

A dangerous scenario:

```http
GET /login HTTP/1.1
Host: attacker.invalid
X-Forwarded-Host: attacker.invalid
X-Forwarded-Proto: https
```

If the origin trusts arbitrary headers, redirects can point to:

```http
Location: https://attacker.invalid/login
```

Depending on flows, this causes open redirects, phishing, or token leakage if tokens ever appeared in query parameters (which must be avoided).

### 20.1. Negative tests

- External HTTP with an unauthorized `Host` must be rejected by the edge or canonicalized **per policy**, never echoed arbitrarily.
- External HTTP with `X-Forwarded-Proto: https` must not bypass redirect-to-HTTPS.
- External HTTPS with `X-Forwarded-Host: attacker.invalid` must not emit `Location` pointing to the attacker.
- Conflicting `Forwarded` and `X-Forwarded-*` headers must follow clear, tested precedence/sanitization rules.
- Unusual ports in `Host`, `X-Forwarded-Port: 12345`, and mixed-case `Host` values must obey predefined normalization rules.
- In hostname-based multi-tenant apps, validate the authenticated host's tenant against user/tenant authorization—**never trust `Host` alone**.

### 20.2. Why never test production with arbitrary forged forwarded headers?

Run negative tests strictly in authorized staging/test hosts using synthetic data. Never send real tokens or credentials, brute-force hosts, or modify production ingress/WAF just to test. The aim is proving the **trust layer blocks forged headers from affecting security decisions**.

## 21. How to diagnose HTTPS redirect loops

| Symptom | Hypothesis | Verification |
| --- | --- | --- |
| Browser reports too many redirects | App sees effective `http` despite external HTTPS | Staging scheme probe / traces |
| `Location` leaks internal IP or port 8080 | Origin unaware of public `Host`/port | Forwarded host/port, proxy config |
| HTTP returns 200 with private body | Edge/backend fails to enforce HTTPS or edge bypassed | Authorized public HTTP/direct-host test |
| HTTPS response lacks HSTS | Chain skipped, edge stripped, or wrong scheme | Per-hop HTTPS headers and policy owner |
| HSTS emitted on HTTP response | Header emitted on wrong path | Ignored by browsers; fix policy |
| Two different HSTS headers appear | Both app and CDN emit HSTS | Consolidate to single owner |
| HTTPS tests only pass with `-k` | Invalid certificate/TLS trust | Fix certificate/CA/SNI |
| OAuth2 callback uses `http` | Wrong effective scheme/host | Check redirect URI and forwarded handling |
| Browser reports mixed content | Absolute links/APIs still use `http` | URL generation and frontend config |
| `Secure` cookie missing behind offload | Wrong session config or scheme detection | Inspect `Set-Cookie` through edge |
| HTTP/2 fails via CDN while HTTP/1.1 passes | Edge protocol translation/header handling | Compare HTTP versions and hops |
| Spoofed `X-Forwarded-Proto` skips redirect | Proxy fails to sanitize | Fix trust boundary and firewall |
| HSTS `includeSubDomains` breaks legacy subdomain | Enabled before complete inventory | Restore service HTTPS; RFC-compliant rollback |
| `server.forward-headers-strategy` has no effect | Wrong Boot version, profile, adapter, or duplicate bean | Inspect runtime/version and test wiring |

### 21.1. Outside-in investigation sequence

1. Probe HTTP on the **public hostname** without following redirects; record status and `Location`.
2. Probe HTTPS on the **public hostname**; verify TLS and HSTS.
3. Compare HTTP/1.1 and HTTP/2 if supported.
4. Confirm where TLS actually terminates (CDN, Ingress, or origin).
5. Check whether the edge **strips/overwrites** client-supplied headers.
6. Confirm exact Boot version and `server.forward-headers-strategy` (or its version-specific equivalent).
7. In staging, inspect effective scheme/host via the test-only diagnostic probe.
8. Verify whether redirects are owned by the edge or Spring so they cannot fight and loop.
9. Verify auth, cookies, OAuth2, and security response headers.
10. Fix the responsible layer and re-run Host/XFP spoofing negative tests alongside positive HTTPS checks.

Never "solve" a redirect loop by turning off all HTTPS redirects and assuming you are safe; ensure a clear layer enforces HTTPS and the origin cannot be bypassed.

## 22. Comprehensive acceptance matrix

| ID | Input / topology | Expected outcome |
| --- | --- | --- |
| H01 | Public HTTP GET | Redirects to HTTPS or rejects intentionally |
| H02 | Public HTTPS GET, valid cert | 200/expected status, no loop |
| H03 | Unauthenticated private HTTP GET | Zero private data disclosed |
| H04 | Authenticated private HTTPS GET | Only authorized data returned |
| H05 | Regular user sends HTTPS GET to admin | Denied by authorization |
| H06 | HTTP → HTTPS redirect | `Location` has right scheme/host/path |
| H07 | HTTP → HTTPS via 308 | Client compatibility and method semantics accurate |
| H08 | HTTPS via TLS-offload → HTTP backend | Spring effective scheme accurate |
| H09 | Direct internal HTTP to origin | Not treated as HTTPS without trusted metadata |
| H10 | Direct HTTPS to origin TLS | Valid cert, SNI, and security headers |
| H11 | Forged `X-Forwarded-Proto: https` from HTTP client | Cannot bypass HTTPS enforcement |
| H12 | Forged `X-Forwarded-Host` from client | No open redirect or tenant bypass |
| H13 | Conflicting `Forwarded` and `X-Forwarded-*` | Sanitized; zero scheme ambiguity |
| H14 | Unknown `Host`/SNI | Rejected per edge policy |
| H15 | HSTS header over HTTPS | Matches policy with single emitter |
| H16 | HSTS header over HTTP | Never cited as browser HSTS proof |
| H17 | Staging `max-age=300` | Browser caches and upgrades when eligible |
| H18 | `includeSubDomains`/`preload` | Deployed only when every subdomain is ready |
| H19 | Invalid cert | Client fails closed; no `--insecure` |
| H20 | Login/session cookies | Proper `Secure`/`HttpOnly`/`SameSite` |
| H21 | OAuth2 login redirect | Valid public HTTPS callback URI |
| H22 | Logout | No scheme downgrade; session invalidated |
| H23 | Browser mixed content | Zero sensitive resources fetched over HTTP |
| H24 | CORS preflight from HTTPS frontend | Scheme/Origin matches CORS policy |
| H25 | CSP/HSTS/nosniff/error responses | Verified via public edge including 4xx |
| H26 | HTTP/2 frontend → HTTP/1.1 upstream | Host/proto preserved cleanly |
| H27 | CDN error caching | Private redirects/responses never cross-cached |
| H28 | Bypass edge via origin public IP | Blocked by network policy |
| H29 | Spring Boot/framework/proxy upgrade | Regression preserves all security invariants |
| H30 | Browser's stale HSTS state | Distinguished cleanly from live server response |

**Passing does not mean "every response returns 200 or 301."** Passing means transport is protected per policy, scheme/authority are detected accurately, zero data or tokens leak, and browsers receive accurate HSTS.

## 23. CI/CD and tiered testing plan

### 23.1. Unit and mock integration

- Test redirect logic in Servlet/Reactive security chains.
- Test mock requests with `http` and `https` schemes.
- Test context-derived absolute URL and callback builders.
- Test configured session cookie flags.
- Test app-level HSTS generation when the app owns HSTS.

These tests **do not prove a real TLS handshake**.

### 23.2. Embedded HTTP server and TLS tests

- Use `@SpringBootTest(RANDOM_PORT)` for HTTP redirect behavior.
- Start a test HTTPS server with a trusted test certificate when end-to-end TLS into the app is needed.
- Inspect HTTP status codes and `Location` without infinite following.
- Test the app both with and without forwarded processing per profile.
- Confirm `X-Forwarded-Proto` from untrusted clients is rejected if the origin has a public listener.

### 23.3. Proxy/Ingress staging tests

- Deploy a production-like topology (CDN/Ingress/NGINX/mesh).
- Test public HTTP, public HTTPS, TLS offload, and direct internal origin access.
- Compare status/`Location`/HSTS/Cookie/CSP/cache behavior at origin vs. edge.
- Run Internet-facing Host/XFP spoofing tests on staging.
- Test HTTP/2/3 → upstream protocol conversion.
- Test browser HSTS in isolated profiles.
- Run regressions on certificate rotations, proxy updates, Boot/Security upgrades, or domain changes.

### 23.4. Safe observability

Log: edge-controlled request ID, normalized hostname/route category, edge external protocol classification, origin effective scheme (no sensitive data), status, redirect count, and instance ID.

Never log: `Authorization`, `Cookie`, raw queries, OAuth2 `code`/`state`, session IDs, or full client-supplied forwarded headers. If a redirect URL ever carries a query token, **never** dump raw `Location` into shared logs.

## 24. Capstone exercise: HTTPS in front of WebFlux and MVC

A system runs two apps behind NGINX:

- `https://app.example.test` routes to a WebFlux API on internal HTTP `10.0.1.25:8080`.
- `https://admin.example.test` routes to Spring MVC on internal HTTP `10.0.1.26:8080`.
- NGINX listens on HTTP port 80 and HTTPS port 443.
- Both apps use Spring Boot 3.5.x.
- `/public/ping` is public, `/api/me` requires login, and `/admin/**` is ADMIN-only.
- OAuth2 callbacks and session cookies use public URLs.
- A CDN may add `Forwarded`, and Ingress appends `X-Forwarded-Proto`.
- The WebFlux app loops 302 redirects to the same HTTPS URL; the MVC app emits `Location` with port 8080; HTTPS responses carry two differing HSTS headers.
- A developer suggests trusting any client-sent `X-Forwarded-Proto: https` as a quick fix.

### Practice tasks

1. Diagram external TLS, internal transport, and effective request scheme.
2. Decide which layer enforces HTTP→HTTPS and emits HSTS.
3. Explain why `X-Forwarded-Proto` is trustworthy only after edge sanitization.
4. Pick `NONE`/`NATIVE`/`FRAMEWORK` for Boot 3.5 based on capabilities and topology, noting limitations.
5. Contrast `ForwardedHeaderFilter` and `ForwardedHeaderTransformer`.
6. Write an illustrative NGINX snippet redirecting HTTP to the canonical host with controlled forwarded metadata.
7. Write Spring Security `redirectToHttps` configurations for both Servlet and Reactive.
8. Explain how an HTTP-only app behind a TLS proxy still observes effective scheme `https`.
9. Use `curl` without following redirects on the initial HTTP check, then verify HTTPS/TLS/HSTS.
10. Use `curl --resolve` to check TLS SNI and certificates against a staging IP.
11. Write a `RANDOM_PORT` `WebTestClient` test for HTTP redirects, and state why it **does not** test real HTTPS.
12. Choose a staging scheme-measurement method that avoids exposing bearer tokens, raw queries, or cookies.
13. Test spoofed client forwarded headers and conflicting headers across CDN/Ingress.
14. Design a clean-profile browser HSTS test distinguishing HSTS from HTTPS-Only/HTTPS-First.
15. Plan a short `max-age` HSTS rollout evaluating all subdomains before expansion.
16. Test `Secure` cookies, OAuth2 redirect URIs, logout, CSRF, and mixed content.
17. Verify HSTS on public HTTPS 4xx/5xx responses, not solely on HTTP 200.
18. Define a rollback plan if `includeSubDomains` breaks a legacy subdomain.
19. Verify the origin cannot be called directly from the Internet bypassing the edge.
20. Build a regression matrix for upgrading Spring Boot 3.5 to a newer branch with updated forwarded property names.

### Solution guidance

- HTTPS in front of a proxy **does not make** the upstream socket HTTPS; forwarded metadata must convey the edge-verified external scheme.
- Apps loop redirects when seeing `http`, typically due to missing trust/forwarded config or misplaced redirect enforcement.
- Browsers accept HSTS **only over valid HTTPS**, never over HTTP; `includeSubDomains`/preload require long-term readiness.
- `ForwardedHeaderFilter` serves Servlet; `ForwardedHeaderTransformer` serves Reactive.
- Boot 3.5 uses `server.forward-headers-strategy`; verify property names when upgrading to Boot 4.
- Never allow clients to spoof `Forwarded`/`X-Forwarded-*`; the edge must strip/overwrite them.
- `curl` verifies responses and TLS, `WebTestClient` HTTP tests redirects, and real browsers verify HSTS state.
- Assign a single clear HSTS/redirect owner; if both edge and app participate, test explicitly against loops and duplicates.
- Authorization on `/api/**` and `/admin/**` must be verified independently of proper scheme detection.

## 25. Acceptance checklist

- [ ] Verified external TLS termination point and internal transport.
- [ ] Confirmed public HTTP discloses no private data before redirecting.
- [ ] Verified public HTTPS uses valid TLS/certificates without disabling verification.
- [ ] Confirmed zero redirect loops and zero wrong-host/port/scheme `Location` leaks.
- [ ] Established a single clear HSTS policy owner.
- [ ] Confirmed browsers learn HSTS solely over trusted HTTPS, never counting HTTP headers.
- [ ] Reviewed HSTS `max-age`/`includeSubDomains`/`preload` against domain inventory.
- [ ] Left `preload` off until all subdomains are HTTPS-ready.
- [ ] Matched Spring Boot version and forwarded-header property name accurately.
- [ ] Used the proper Filter (Servlet) or Transformer (Reactive).
- [ ] Ensured origin rejects `Forwarded`/`X-Forwarded-*` from untrusted clients.
- [ ] Configured the edge to strip/overwrite forwarded metadata at the trust boundary.
- [ ] Ran spoofing and conflict tests for `Host`, port, `Forwarded`, and `X-Forwarded-Proto`.
- [ ] Blocked direct Internet access to origin bypassing edge policy.
- [ ] Tested HTTP/1.1 and HTTP/2 across the deployment topology.
- [ ] Ran non-following HTTP `curl` checks before verified HTTPS `curl` checks.
- [ ] Executed browser HSTS-state tests using a clean profile and test hostname.
- [ ] Did not treat `WebTestClient`/`MockMvc` mock tests as real TLS tests.
- [ ] Ran real integration tests through the embedded server and edge.
- [ ] Verified login/OAuth2 redirect URIs target the public HTTPS host.
- [ ] Verified session cookies carry proper `Secure`/`HttpOnly`/`SameSite`.
- [ ] Confirmed CORS/CSRF, CSP, HSTS, and `no-store` continue protecting responses per policy.
- [ ] Confirmed zero logging of tokens, cookies, raw queries, or OAuth2 `state`/`code`.
- [ ] Scheduled regression runs when CDN, Ingress, NGINX, Boot, or Spring Security changes.
- [ ] Documented HSTS rollback procedures; never disabled TLS/HSTS arbitrarily to mask scheme bugs.

## References

- [Spring Security 6.5 — Servlet HTTP, redirect to HTTPS and proxy](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/http.html): `redirectToHttps` on Servlet.
- [Spring Security 6.5 — Reactive HTTP, redirect to HTTPS and proxy](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/http.html): `redirectToHttps` on WebFlux.
- [Spring Security 6.5 — Reactive HTTP Security Headers](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html): HSTS, cache, CSP, nosniff.
- [Spring Security — Servlet HTTP Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): `httpStrictTransportSecurity` and other headers.
- [Spring Security — HTTP Security Headers Features](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): HSTS fundamentals.
- [Spring Boot 3.5 — Embedded Servers / Running Behind a Front-end Proxy](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html): `server.forward-headers-strategy` and modes.
- [Spring Boot 4 — Running Behind a Front-end Proxy](https://docs.spring.io/spring-boot/how-to/webserver.html): newer forwarded property hierarchy; check version-specific docs.
- [Spring Framework — WebFlux Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html): `ForwardedHeaderTransformer` and trust boundaries.
- [Spring Framework — Servlet Filters / ForwardedHeaderFilter](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html): forwarded handling on MVC.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797.html): HSTS browser processing and transport rules.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded` header standard across proxy hops.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): redirect status codes and request semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): `Host`, request target, and message framing.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security): browser HSTS guide.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass` and `proxy_set_header`.
- [NGINX — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `add_header ... always` on HTTPS responses.
- [curl — Command line options](https://curl.se/docs/manpage.html): `--resolve`, `--http1.1`, `--http2`, redirects.
- [OWASP — HTTP Strict Transport Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html): HSTS deployment and testing.
- [OWASP — TLS Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS, certificates, and protocol policy.
