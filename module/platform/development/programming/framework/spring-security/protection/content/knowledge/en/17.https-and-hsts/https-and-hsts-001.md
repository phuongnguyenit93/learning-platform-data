# Transport Encryption and the Configuration Boundary of Spring Security

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — implements HTTP and browser defense layers in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session. This lesson dives into **transport encryption**, **TLS termination points**, **Spring Security's capabilities and boundaries**, and contrasts **Servlet** with **Reactive WebFlux**, testing through browsers and reverse proxies.

## 1. Opening Scenario: If Spring Security Is Enabled, Is the Connection Already Encrypted?

A banking application has the configuration:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

A developer accesses `http://localhost:8080`, logs in successfully, and sees the page requiring authentication. **That does not prove the connection is encrypted.** Spring Security can authenticate users and check permissions directly over an HTTP request unprotected by TLS, if the application or infrastructure allows HTTP.

Similarly, adding the `Strict-Transport-Security` header to a response **does not automatically generate a TLS certificate**, does not switch the backend port to HTTPS, and does not protect the internal hop between the reverse proxy and the application.

Three responsibilities must be distinguished:

1. **Establishing HTTPS:** The HTTP server, servlet container, reactive runtime, or proxy performs the TLS handshake using a valid certificate and private key.
2. **Applying policies at the HTTP layer:** Spring Security can require a secure connection, redirect insecure requests, and add response headers such as HSTS depending on the version and configuration.
3. **Protecting functionality after the connection is established:** Spring Security performs authentication, authorization, CSRF checks, and context/session management; the service enforces actual permissions on resources.

**These three responsibilities must not be conflated.** This is the starting point for learning HTTPS/HSTS properly.

### Learning Objectives

After this lesson, learners will be able to:

- Explain accurately what TLS protects, what it does not protect, and why every **network hop** must be examined.
- Draw TLS boundaries in architectures where Spring Boot serves HTTPS directly, performs edge TLS termination, or uses internal re-encryption/mTLS.
- Distinguish TLS configuration in Spring Boot/HTTP servers/proxies from Spring Security's **channel security, HSTS header writer, and authentication/authorization**.
- Explain the conditions under which browsers accept and enforce HSTS, the "first visit" limitation, `includeSubDomains`, `preload`, and the rollback procedure.
- Write illustrative configurations for Servlet and WebFlux that account for reverse proxies and **trusted forwarded headers**.
- Test HTTPS, certificates, HSTS, redirects, `Secure` cookies, mixed content, and sessions along the real traffic path.
- Diagnose cases where localhost works but production lacks HSTS, enters redirect loops, gets the wrong scheme, or exposes insecure cookies/URLs.

## 2. Threat Model: Where Is the Attacker Positioned?

Consider a user who logs in at `https://portal.example.com` and sends a request to update personal information to `https://api.example.com`.

An attacker may control public Wi-Fi, an intermediary network device, or an untrusted proxy. If HTTP is sent **without TLS**, the attacker can observe or modify requests and responses in transit, including form contents, API payloads, session cookies, and other sensitive data.

With HTTPS properly deployed and verified, TLS helps ensure:

- **Confidentiality in transit:** eavesdroppers on the wire cannot read HTTP payloads in plaintext.
- **Integrity in transit:** unauthorized modifications to protected data are detected during TLS processing.
- **Endpoint authentication:** the browser verifies that the server certificate matches the hostname and trust chain, reducing the risk of server impersonation.

However, TLS **does not** guarantee that the software at either end of the connection is secure. A malware-infected browser, XSS running in the origin, a compromised server, credentials leaked in logs, or an API lacking authorization can still cause harm.

| Threat | How Does HTTPS/TLS Help? | Complementary Mechanisms Needed |
| --- | --- | --- |
| Eavesdropping on forms/passwords/cookies in transit | Encrypts data on hops with TLS | Do not send secrets in URLs/logs; secure cookies and sessions |
| Attacker alters HTML or redirects over HTTP | TLS protects response integrity on an authenticated connection | HSTS, HTTPS redirects, CSP, XSS prevention |
| Malicious page triggers a POST using the user's cookies | TLS **does not** verify request intent | CSRF protection, `SameSite`, and authorization |
| User A accesses user B's resource | TLS **does not** know ownership | Object-level authorization, tenant/ACL |
| XSS script runs on an HTTPS page | TLS can still be completely valid | Output encoding/sanitization, CSP |
| CDN mistakenly returns another account's data | TLS only encrypts **the data the CDN chose to return** | Cache-Control, cache partitioning, and A/B user testing |
| HTTP backend behind a TLS proxy is sniffed on the internal network | TLS between browser and edge **does not** encrypt the internal hop | TLS/mTLS or explicitly evaluated network trust |
| Spoofing `X-Forwarded-Proto` at a reverse proxy | TLS does not automatically verify this header's content | Trusted proxy, header overwriting, network isolation |
| Strange request path bypasses a matcher | TLS does not address parsing/normalization | HTTP firewall, consistent URL handling, and object authorization |

**Invariant to verify:** no credentials or sensitive data traverse a hop that fails to meet the designed protection level, and every request remains subject to appropriate authentication/authorization even when sent over HTTPS.

## 3. Where Does TLS Operate in an HTTP Architecture?

### 3.1. HTTP and HTTPS

HTTP is an application protocol. HTTPS is HTTP transmitted over TLS. For a typical HTTPS connection:

1. The client connects to the hostname/port of the TLS endpoint.
2. Both sides negotiate the TLS version and establish session keys according to supported protocols.
3. The server presents certificate information; the client checks the hostname, validity, and trust chain per its policy.
4. Once the handshake succeeds, HTTP requests and responses are transmitted inside the TLS channel.
5. The TLS endpoint decrypts HTTP before the web server or reverse proxy processes it.

TLS is a **connection boundary**, not an "encrypted flag" attached to a request across the entire system. When a proxy decrypts traffic and opens a new connection to the backend, you must determine whether that new connection is HTTP or HTTPS.

### 3.2. An HTTPS URL Does Not Reveal the Entire Internal Path

A browser may display the secure connection icon for `https://api.example.com` even when a reverse proxy forwards plain HTTP to `http://api-service:8080`.

```mermaid
flowchart LR
    B["Browser"] -->|"HTTPS / TLS #1"| E["Edge TLS terminator"]
    E -->|"Internal HTTP (plaintext)"| S["Spring Boot"]
    S --> D[("Database")]
    E -. "Can re-encrypt via TLS #2" .-> S
```

In the diagram, the dashed line is an **alternative** to the internal HTTP hop, not something that automatically runs in parallel by default.

### 3.3. TLS Does Not Replace Business Authorization

An endpoint `GET /api/accounts/42` with valid TLS still has to determine:

- Who is the caller?
- Is the session/JWT still valid?
- Does the caller have authority to read accounts?
- Does account 42 belong to the caller/tenant?
- Can the response be cached or replayed to someone else?

HTTPS only protects the **transport connection** carrying that request/response. This is why the `SPRING_SECURITY_HTTP_PROTECTION` module must combine HTTPS with CSRF, security headers, HTTP firewall, session management, and authorization.

## 4. Three Common TLS Topologies

### 4.1. Model A — TLS Terminates Directly at Spring Boot

```mermaid
flowchart LR
    U["Browser / Client"] -->|"HTTPS"| A["Spring Boot: TLS connector"]
    A --> Q["Spring Security"]
    Q --> H["Controller / WebFlux handler"]
```

In this model, the HTTP runtime inside Spring Boot (Tomcat/Jetty/Undertow or Reactor Netty depending on stack/runtime) handles TLS. When a request reaches the security layer, the application usually has sufficient information to recognize that the request arrived over HTTPS.

Advantages: clear TLS boundary, easy to test in a single-service environment, minimal reliance on forwarded headers. Limitations: certificates/private keys and TLS configuration must be managed on every application; load balancing and certificate rotation require appropriate operational tooling.

### 4.2. Model B — TLS Termination at a Reverse Proxy

```mermaid
flowchart LR
    U["Browser"] -->|"HTTPS"| E["Ingress / Load Balancer\nTLS termination"]
    E -->|"Internal HTTP"| A["Spring Boot :8080"]
    A --> Q["Spring Security"]
```

The proxy manages certificates and decrypts requests. The backend may only see HTTP. This architecture can be reasonable if the internal hop is isolated, but the specific risks must be evaluated: a private network does not automatically provide the same confidentiality and integrity as an authenticated TLS connection.

**Typical integration errors:** the application generates `http://...` redirects, omits HSTS because it sees requests as HTTP, or falls into an HTTPS redirect loop when it does not understand the external scheme.

### 4.3. Model C — TLS at the Edge and TLS/mTLS to the Backend

```mermaid
flowchart LR
    U["Browser"] -->|"HTTPS / TLS #1"| E["Edge / Gateway"]
    E -->|"HTTPS or mTLS / TLS #2"| A["Spring Boot"]
    A --> Q["Spring Security"]
```

Two **independent** TLS connections protect the two hops. mTLS between the edge and backend can authenticate both the client service and server service depending on policy. This is commonly used when strong internal network security, zero-trust/service mesh, or data-flow auditing is required.

Distinguish between:

- The certificate the browser validates for the public host.
- The certificate/identity of the backend validated by the edge/service mesh on the internal hop.
- The identity of the **application user** authenticated by Spring Security/IdP.

mTLS authenticating a proxy or workload **does not automatically turn workload identity into end-user business permissions**.

## 5. What Exactly Can Spring Security Configure?

| Task | Primary Actor | What Spring Security Supports |
| --- | --- | --- |
| Generating private keys and certificates | PKI/CA, platform, operations | Does not issue production certificates itself |
| TLS negotiation, byte-stream encryption | Browser/client and TLS endpoint | Does not perform TLS handshakes in the filter chain |
| Configuring HTTPS port and keystore | Spring Boot HTTP server or reverse proxy | Does not replace `server.ssl` or TLS server config |
| Redirecting HTTP to HTTPS | Proxy or server; can also be via security config | Supports channel security/redirect depending on stack and version |
| Emitting HSTS | Edge or HTTP response writer | Supports HSTS security header |
| Browser upgrading HTTP requests to HTTPS via HSTS | Browser | Does not control the browser beyond response policies |
| Marking session cookies `Secure` | Container, Spring Session, WebSession/cookie resolver, or edge | Integrates with sessions but does not manage every cookie attribute by itself |
| Authentication, authorization, CSRF, HTTP firewall | Spring Security and service | Core mechanisms |
| Verifying host/scheme from reverse proxy | Edge and HTTP framework/container | Depends on trusted forwarded headers before the chain |
| Protecting browser against XSS/frame injection | Application and browser | Writes CSP/frame headers; encoding/sanitization still needed |
| Protecting data after TLS termination | Proxy, internal network, TLS/mTLS, or service mesh | Does not automatically re-encrypt every hop |

**Interim conclusion:** Spring Security *can require a secure channel and publish an HSTS policy*, but **it is not a TLS termination engine**. Seeing an `https://` URL does not imply that every hop, every cookie, and every API is already protected.

## 6. Proper TLS Starts with the Right Certificate and Hostname

When a client visits `https://api.example.com`, the connection is meaningful only if the client verifies the server it intends to reach. Common requirements include:

- The certificate must be valid under the client's policy, unexpired, and backed by an appropriate trust chain.
- The requested domain name must match an identifier on the certificate (typically in the Subject Alternative Name — SAN).
- The server must serve the right certificate for the hostname, even when multiple hosts share an IP address (SNI).
- Private keys must be protected and kept out of source control or logs.
- Protocol/cipher policies and update processes must align with the organization's security standards.
- Certificates must be renewed/rotated before expiration, with monitoring and post-rollout verification tests.
- For internal mTLS, both sides must verify identities and trust roots as designed, rather than accepting any certificate just to bypass test errors.

### 6.1. Do Not Bypass Certificate Errors with Client Insecure Mode

In learning environments, self-signed certificates are common. Using options that skip certificate verification (such as `curl -k` or a trust-all TLS client) may make a test "succeed" but **does not prove the endpoint has been authenticated**.

The right approach:

1. Use an appropriate test CA and add the trust root to the **test environment**.
2. Use a hostname matching the certificate's SAN rather than hitting an IP absent from the SAN.
3. Test the actual connection path that real users traverse.
4. Never leave a trust-all verifier in production.

### 6.2. HTTPS Protects the Hostname, Not Application-Side Decisions

If an attacker gains control over a valid origin or an application script, HTTPS can stay "green" while user data is leaked via XSS. You must combine CSP, cookie policies, and object authorization.

## 7. When Spring Boot Owns TLS Directly

Spring Boot provides configuration properties for TLS on the HTTP server. Here is an example using PKCS#12 in a **testing environment**:

```yaml
# Illustrative application.yml for a backend receiving HTTPS directly.
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:tls/dev-server.p12
    key-store-type: PKCS12
    key-store-password: "__SET_VIA_SECURE_CONFIGURATION__"
```

Explanation:

- TLS is enabled on the **embedded HTTP server**, not in `HttpSecurity` or `ServerHttpSecurity`.
- `dev-server.p12` is only an illustrative filename; this lesson does not provide or generate keys/certificates.
- In real projects, **never commit keystore passwords** to source control. Use a secret manager, deployment environment configuration, or the TLS bundle mechanism supported by your Spring Boot version.
- The certificate must match the hostname the client connects to. A file issued for `localhost` is not automatically valid for `api.example.com`.
- Spring Boot TLS bundles and other detailed configuration properties depend on the version; consult the documentation for the Boot version you use.

**Testing required:** make a real HTTPS connection to the configured port with a trusted certificate, checking Host/SAN, responses, and redirects. Seeing the server start on port 8443 alone does not prove a browser will validate the certificate successfully.

### 7.1. Do You Need to Open an Additional HTTP Port for Redirects?

An HTTPS port does not automatically provide a separate HTTP listener. If users typing `http://api.example.com` should be redirected to `https://api.example.com`, there must be an HTTP endpoint responsible for redirecting at the edge/server, or you must rely on HSTS already cached/preloaded by the browser.

In production behind an ingress, placing the redirect at the edge usually avoids running an extra HTTP listener in every backend. However, redirect rules must be checked for **all public hosts** and relevant paths.

## 8. Servlet: Channel Security and Its Boundaries

In some versions of Spring Security Servlet, there is a DSL to require requests to use HTTPS, for example with `HttpSecurity`:

```java
@Bean
SecurityFilterChain servletSecurity(HttpSecurity http)
        throws Exception {
    return http
        // Example syntax for Spring Security 6.x;
        // check the corresponding API for the version you are using.
        .requiresChannel(channel -> channel
            .anyRequest().requiresSecure())
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

**Important:**

1. Depending on the version, the `requiresChannel` API may differ or be superseded by newer HTTPS redirect mechanisms; check the documentation of your pinned dependency.
2. Spring Security processes the request **after the HTTP connector/proxy has received** it. The rule above does not configure TLS certificates or open an HTTPS port.
3. When the application runs behind TLS termination and only receives internal HTTP, the security layer may treat every request as insecure and enter a redirect loop if trusted forwarding is missing or redirect ownership is unaligned.
4. Do not enable HTTP→HTTPS redirects at multiple layers simultaneously without understanding the actual `Host`, port, and `X-Forwarded-Proto`.
5. If the edge already redirects and the backend is only reachable via the edge, you can keep redirects at the edge and let the security chain focus on authentication/authorization, CSRF, and headers.

### 8.1. Distinguish "Blocking HTTP" from "Redirecting HTTP"

A product may want to redirect HTTP GET requests to HTTPS, but you should not assume an HTTP request carrying a **password or sensitive cookie** was protected just because the response returned `301/302`. The data may already have been transmitted **before the redirect** if the client connected over HTTP.

- Do not send requests containing secrets over HTTP from the frontend in the first place.
- Session cookies should have `Secure`.
- Login/POST flows must not rely on submitting credentials over HTTP and then redirecting.
- HSTS helps browsers prevent subsequent HTTP requests after receiving a valid policy; for the first visit, TLS-first/redirects and considering preload are still required.

## 9. Reactive WebFlux: Where Is HTTPS Required?

WebFlux uses `ServerHttpSecurity`, not Servlet's `HttpSecurity`. In supported versions of Spring Security Reactive, an example DSL for HTTPS redirect is:

```java
@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    return http
        .redirectToHttps(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

This is a **WebFlux DSL pattern to verify against your version**, not a way to spin up a TLS listener. Reactor Netty/the HTTP runtime or proxy remains responsible for TLS, certificates, and ports.

In WebFlux, the request scheme and external host can be derived from the `ServerWebExchange` after forwarded metadata processing. If you use a redirect at the Spring Security layer while `ServerWebExchange` does not reflect the client's HTTPS connection behind TLS termination, redirect loops or incorrect URLs can still occur.

### 9.1. Same Threat Model as Servlet, Different Implementation APIs

| Aspect | Servlet | Reactive WebFlux |
| --- | --- | --- |
| Spring Security config | `HttpSecurity` | `ServerHttpSecurity` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Requiring HTTPS on URLs | Channel security / HTTPS redirect depending on version | `redirectToHttps` and equivalent mechanism depending on version |
| Secure request info | Servlet request/container + forwarded integration | `ServerWebExchange` + forwarded integration |
| Security context | `SecurityContextHolder` and request/thread mechanism | `ReactiveSecurityContextHolder` in Reactor context |
| Session | `HttpSession` | `WebSession` |
| HTTP testing | `MockMvc` | `WebTestClient` |
| TLS termination | Container or edge | Reactive server or edge |

You **cannot** drop `HttpServletRequest.isSecure()` into a Reactive handler and expect it to behave like Servlet. However, the requirements for verifying browser HTTPS and forwarded headers **are identical**.

## 10. Trusted Forwarded Headers: Crucial When TLS Terminates at a Proxy

An initial request:

```http
GET /api/me HTTP/1.1
Host: api.example.com
```

travels over HTTPS from the browser to the edge, while the edge calls `http://backend:8080/api/me`. For the backend to construct redirects, absolute URLs, cookies, and HSTS matching the **external scheme**, the edge can forward metadata:

```http
Forwarded: for=198.51.100.20;proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
```

The values above are **examples only**. `198.51.100.20` belongs to the address range reserved for documentation examples.

### 10.1. Self-Declared Headers Are Not Proof of Trust

If the backend accepts requests directly from the Internet or the proxy preserves an `X-Forwarded-Proto` sent by an attacker, the application can be tricked about the scheme or host.

Consequences depend on how metadata is used:

- Redirects to an attacker-chosen scheme or hostname.
- Issuing incorrect absolute links or callback URLs.
- Making wrong decisions about secure requests and HSTS headers.
- Setting cookies or URLs based on a spoofed `Host`/scheme.

Defenses:

1. Allow only trusted proxies to connect to the backend (network ACL, private network, mTLS, or a combination).
2. **Have the proxy strip/overwrite** any forwarded headers sent by clients across untrusted boundaries, then generate accurate values from the actual connection.
3. Determine the hop count and how forwarded header chains are parsed; avoid picking client-injected entries.
4. Restrict valid hostnames at the ingress and application per architecture to prevent Host-header poisoning.
5. Test spoofing `X-Forwarded-Proto`/`X-Forwarded-Host` at the edge and also check any direct backend path if one still exists.

### 10.2. Spring Boot Integration with Forwarding

Spring Boot provides strategies for handling forwarded headers, for example:

```yaml
# Only enable once the trust boundary is properly established.
server:
  forward-headers-strategy: framework
```

Depending on the environment, `framework` or the container/runtime's `native` strategy may be more appropriate. **No strategy automatically makes forwarded headers from the Internet trustworthy**: filtering/setting metadata and locking down direct backend access are infrastructure responsibilities.

Corresponding classes in Spring Framework include:

- **Servlet:** `ForwardedHeaderFilter` and container integration mechanisms.
- **Reactive:** `ForwardedHeaderTransformer` and runtime integration mechanisms.

Do not treat any of these classes as TLS encryption measures. They only affect how the framework **interprets the request URL/scheme/host**.

## 11. What Is HSTS and Why Is It Not the Same as an HTTPS Redirect?

**HTTP Strict Transport Security (HSTS)** is a response policy that a hostname can announce **over valid HTTPS**, instructing the browser to remember that future connections to that hostname must use HTTPS.

Example:

```http
Strict-Transport-Security: max-age=31536000
```

- `Strict-Transport-Security` is the header name.
- `max-age` is the duration in seconds for which the browser remembers the policy from the most recent receipt.
- The browser can upgrade HTTP URLs to HTTPS **before sending the request** to a known HSTS hostname.
- An HSTS header received over HTTP is not trusted by browsers to establish HSTS.
- Non-browser clients may not support or cache HSTS.

### 11.1. First-Visit vs. Subsequent-Visit Sequence

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as Public Host
    Note over B,E: First visit: no HSTS cached yet
    B->>E: HTTP request if user/client tries HTTP
    E-->>B: Redirect to HTTPS (requires edge/server support)
    B->>E: HTTPS / TLS handshake and request
    E-->>B: Response + Strict-Transport-Security
    Note over B: Browser caches policy for the host
    Note over B,E: Subsequent visits while policy is active
    B->>B: Upgrades http URL to https before sending
    B->>E: HTTPS / TLS handshake and request
    E-->>B: HTTPS response
```

Note:

- The initial HTTP request **before HSTS is known** still leaves a window for an attacker to interfere with the redirect, barring pre-existing mechanisms like a preload list or appropriate browser HTTPS-first behavior.
- Never use HSTS as an excuse to let clients send login/passwords over HTTP first.
- Browsers with cached HSTS typically **do not allow users to click through certificate errors** the way they might for some non-HSTS hosts; do not expect HSTS to mask certificate issues.
- HSTS depends on the browser and an active policy; it does not replace TLS verification in API clients.

### 11.2. Redirects and HSTS Address Two Different Moments

| Characteristic | HTTP → HTTPS redirect | HSTS |
| --- | --- | --- |
| Who decides? | Edge or server upon receiving an HTTP request | Browser based on a known policy |
| Takes effect before sending HTTP request? | No, redirect is a response to an HTTP request | Yes, once the browser knows HSTS |
| Requires working HTTPS/TLS? | Yes, so the redirect target is actually secure | Yes, to establish the policy and connect |
| Solves first visit without cached policy? | Only redirects after the initial request | No, unless preloaded / in known state |
| Requires client enforcement? | HTTP client follows redirect | Browser/client supporting HSTS |
| Affects subdomains? | Per host/redirect rule | Possible, with `includeSubDomains` |
| Who supplies header/rule? | Proxy/HTTP server/security config | Proxy or security header writer |

## 12. HSTS max-age, includeSubDomains, and preload: Choices with Operational Risk

HSTS looks simple because it is just a single header, yet policy changes can affect many hostnames and persist even after a deployment is rolled back.

### 12.1. max-age

`max-age=31536000` is a duration of roughly one year. For a hostname already stored in the browser's HSTS cache, each valid policy received can refresh the cache duration.

To instruct browsers to clear HSTS for **the hostname sending the header**, you can send:

```http
Strict-Transport-Security: max-age=0
```

However:

- The policy-clearing header still needs to be received over valid HTTPS.
- If the browser cannot connect over HTTPS because the certificate is broken, sending `max-age=0` may never reach the client.
- A child hostname may still be forced onto HTTPS by an `includeSubDomains` policy from a **parent domain**, even if the child hostname's own policy expires.
- If the hostname is in browsers' **preload list**, removal requires a separate process and depends on browser release cycles; merely sending `max-age=0` will not immediately drop preload in every browser.

### 12.2. includeSubDomains

Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

When this policy is set for `example.com`, browsers can enforce HTTPS across subdomains of that domain, including services that do not participate in Spring Security configuration.

**Concrete risk:** `legacy.example.com` or `dev.example.com` still uses HTTP; users who received the policy from the parent domain may no longer be able to access them over HTTP as before.

Before enabling:

1. Inventory all subdomains that could be affected, including services outside Spring Boot.
2. Verify certificates/TLS/redirects for each host.
3. Identify who has authority to approve domain-level policy changes.
4. Prepare a recovery plan and rollout schedule.
5. Test on real hostnames in a browser that has cached the HSTS policy.

### 12.3. preload

`preload` is commonly referenced among the criteria for submitting to the HSTS preload list, allowing some browsers to know the policy before the first visit. However:

- Putting `preload` in the header **does not mean** the hostname is already on the preload list.
- Submission has specific HTTPS, redirect, max-age, and includeSubDomains criteria; always verify current requirements from the preload program.
- Removal from preload can be slow and does not take effect instantaneously across all browsers.
- Do not use preload on a root domain until the organization is ready to maintain HTTPS across the entire required scope.

### 12.4. HSTS and Staging Environments

Do not accidentally enable `includeSubDomains`/preload on a parent domain shared across multiple environments, impacting staging or legacy hosts. If testing HSTS, prefer a dedicated hostname within your control that has a valid certificate.

## 13. How Does Spring Security Emit HSTS?

Spring Security includes a **security headers** mechanism. In standard web configurations, HSTS is typically applied conditionally when **the request is recognized as HTTPS/secure**, depending on version and configuration. This is an *HTTP header emission* mechanism, not a way to deploy TLS.

Keep in mind:

- When the application receives TLS directly, requests are usually marked secure properly.
- When TLS terminates at a proxy, the backend receives HTTP, and if trusted forwarding is absent, Spring Security may omit HSTS.
- If the edge is assigned ownership of HSTS, the backend does not need to emit a conflicting copy of the same header.
- Responses generated directly by a WAF, CDN, or gateway might bypass the backend's security header writers.
- Do not disable all headers just to change HSTS on one path; review the remaining default headers still in use.
- CSP, frame options, cache control, and cookie attributes **serve different purposes than HSTS**.

### 13.1. Example HSTS Configuration in Servlet

Illustrative syntax for Spring Security Servlet 6.x:

```java
@Bean
SecurityFilterChain servletHeaders(HttpSecurity http)
        throws Exception {
    return http
        .headers(headers -> headers
            .httpStrictTransportSecurity(hsts -> hsts
                .includeSubDomains(false)
                .maxAgeInSeconds(31536000)
            )
        )
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

Explanation:

- `includeSubDomains(false)` is chosen **deliberately** to avoid applying the policy to uninventoried subdomains.
- `maxAgeInSeconds(31536000)` illustrates a long duration; an initial testing phase may call for a shorter duration and a staged rollout plan.
- Example code demonstrates APIs that must be checked against your pinned Spring Security version, especially given DSL changes across major versions.
- **HSTS only matters when a browser receives the header on a valid HTTPS response.** Tests that only assert the header on a mock request cannot replace real TLS testing.
- Do not assume responses from every proxy or error page will carry the same headers as application responses.

### 13.2. WebFlux: Confirming HSTS Belongs to Reactive Headers

WebFlux uses `ServerHttpSecurity.headers(...)`, not Servlet's `HttpSecurity`. In supported versions, you can retain Reactive security headers configuration and observe HSTS on responses deemed secure:

```java
@Bean
SecurityWebFilterChain reactiveHeaders(ServerHttpSecurity http) {
    return http
        .headers(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

This example intentionally avoids hardcoding Reactive HSTS tuning methods that may vary across versions. If you need to customize `max-age`, subdomains, or preload, look up the `ServerHttpSecurity.HeaderSpec`/HSTS spec API for your version or explicitly assign **edge ownership of HSTS**.

**What must be tested identically on both stacks:** a client connecting to the public hostname over valid HTTPS receives the exact `Strict-Transport-Security` header matching the chosen policy. Do not judge solely by whether the bean was created.

## 14. HSTS Cannot Replace Other HTTP Security Headers

A system using HTTPS and HSTS can still suffer from XSS, clickjacking, CSRF, caching of sensitive data, or missing object authorization.

| Header/Mechanism | Primary Protection | Why HTTPS/HSTS Is Not Enough |
| --- | --- | --- |
| `Content-Security-Policy` | Restricts scripts/resources/frames per browser policy | TLS does not inspect code executing inside the document |
| `X-Frame-Options`/`frame-ancestors` | Mitigates clickjacking | An HTTPS page can still be framed if policy permits |
| `X-Content-Type-Options: nosniff` | Restricts MIME sniffing | TLS does not dictate content types |
| `Cache-Control` | Controls storage and reuse of responses | A CDN can use TLS encryption and still return the wrong user's data |
| `Referrer-Policy` | Reduces information leakage via referrer | HTTPS does not automatically strip sensitive data from URLs |
| `Secure` cookie | Restricts sending cookies over HTTP | HSTS may not protect the initial request; cookies still need a policy |
| `SameSite` cookie + CSRF | Mitigates forged requests using cookies | TLS protects the connection but does not verify user intent |
| HTTP firewall | Blocks ambiguous paths/methods | TLS does not normalize URLs or validate matchers |
| Authorization | Determines whether the principal has access to the resource | TLS does not know owners or tenants |

This explains why `SPRING_SECURITY_HTTP_PROTECTION` encompasses multiple defense layers rather than stopping at enabling HTTPS.

## 15. Session Cookies Must Be Designed Alongside TLS

A Servlet application typically uses a `JSESSIONID` cookie; WebFlux may use `SESSION` or another name depending on configuration. A cookie is the mechanism by which the browser stores and sends a value associated with a session, not the server-side session state itself.

Example:

```http
Set-Cookie: SESSION=<opaque-session-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is an **illustrative cookie**, and does not mean Spring Security automatically adds all attributes on every runtime.

### 15.1. Secure

`Secure` instructs the browser to send the cookie only over qualifying HTTPS connections (browsers apply some special rules for localhost). Do not rely on localhost exceptions when designing for production.

Cookies without `Secure` can be transmitted over HTTP under other conditions, especially in contexts before the browser knows HSTS. Therefore, HTTPS redirects and HSTS do not replace secure session cookie configuration.

### 15.2. HttpOnly

`HttpOnly` restricts JavaScript from reading the cookie directly, but **does not prevent XSS JavaScript running on a legitimate origin from sending requests carrying the cookie**. Fixing XSS at the source and enforcing CSP remain necessary.

### 15.3. SameSite

`SameSite` governs when browsers send cookies in same-site vs. cross-site contexts. `https://portal.example.com` and `https://api.example.com` are **cross-origin**, yet may be **same-site**. CORS and SameSite are not the same policy.

`SameSite=None` generally requires `Secure` in modern browsers; third-party cookie policies may impose further limits. `SameSite` helps reduce CSRF risk but does not replace CSRF tokens in cookie-session applications.

### 15.4. Session Lifecycle

Beyond TLS, verify:

- Session fixation protection after login.
- Rotation or changing the session ID when needed.
- Server-side invalidation on logout.
- Timeouts/expiration and concurrent sessions per threat model.
- Cookie clearing with the matching Domain/Path.
- Whether replaying an old cookie after logout still grants access.

In WebFlux, abstractions like `WebSession` and `ServerSecurityContextRepository` differ from `HttpSession`/Servlet context; do not copy session management APIs between the two stacks indiscriminately.

## 16. Mixed Content: HTTPS HTML Loading HTTP Subresources

A page loaded at `https://portal.example.com` might contain:

```html
<!-- Illustrative configuration example that should not be used in production. -->
<script src="http://cdn.example.net/app.js"></script>
<img src="http://images.example.net/logo.png" alt="Logo">
```

Modern browsers enforce mixed content rules: many insecure active resources are blocked, while some types may be automatically upgraded or blocked depending on resource type and browser.

**The issue:** an HTTPS main document does not guarantee that every subresource or WebSocket is loaded over a secure channel.

Checks:

1. Scripts, CSS, images, fonts, iframes, and API connections are referenced via HTTPS.
2. WebSockets use `wss://` instead of `ws://` when the document requires secure connections.
3. Asset redirects do not bounce back to HTTP.
4. CSP can add `upgrade-insecure-requests` or appropriate directives, but does not replace fixing source URLs and enabling HTTPS at the target.
5. Service workers, frontend build outputs, and CDN-served assets must all be tested in a browser.

**TLS does not sanitize applications from XSS.** Valid JavaScript loaded over HTTPS that contains vulnerabilities or comes from a compromised publisher remains dangerous.

## 17. CORS and CSRF Are Still Required Even When APIs Use HTTPS

A SPA at `https://portal.example.com` calls an API at `https://api.example.com`. Because they are two different origins, the browser enforces CORS even though both use HTTPS.

### 17.1. CORS: Permission to Read Responses in the Browser

The browser may send a preflight request:

```http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://portal.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
```

The API or edge owning CORS must return an exact allowlist for origins, methods, headers, and credentials. Preflight requests usually carry no session cookies, so they must be handled **before authentication steps that might reject them for lacking cookies**.

Do not assume HTTPS automatically permits cross-origin fetches. CORS does not authenticate users and cannot replace authorization.

### 17.2. CSRF: Server Verifies State-Changing Requests Using Cookies

If a browser automatically attaches session cookies, another website can attempt to initiate a POST per browser/cookie rules. HTTPS protects the transport channel but does not verify that the user intentionally initiated that POST.

- Servlet: `CsrfFilter` with configured repository/handler.
- Reactive: `CsrfWebFilter` and Reactive repository.
- Frontend: send the CSRF token properly whenever requests fall within protected scope.
- Service: check that the user has permission on the target object and state.

Do not disable CSRF because "the API uses HTTPS." For bearer-only APIs with different CSRF risk profiles, evaluate the specific credentials and filter chain.

## 18. HTTP Firewall and Proxies: Safe URLs Remain an Independent Requirement

A request over HTTPS may contain a non-standard path:

```http
GET /api/resources/a%2Fb HTTP/1.1
Host: api.example.com
```

In a multi-hop system, the edge, container, Spring Security matchers, and handlers may interpret `%2F`, `;`, `//`, backslashes, or special encodings differently. An HTTP firewall rejects request forms prone to parsing inconsistencies.

| Stack | Mechanism |
| --- | --- |
| Servlet | `HttpFirewall` / `StrictHttpFirewall` |
| WebFlux | `ServerWebExchangeFirewall` / `StrictServerWebExchangeFirewall` |

**Only relax firewall rules when you have evidence** that a legitimate path is blocked and that parsing and authorization across layers remain consistent. TLS does not replace path validation or object authorization. Test unusual requests through **the same gateway** as production, not only directly against the backend.

## 19. Who Owns Policies When Edge/CDN/WAF Are Involved?

A system may have multiple components trying to add HSTS, CORS, CSP, or redirects. Without clear ownership, issues arise:

- The edge emits HSTS with `includeSubDomains`, while the backend emits a different policy.
- The CDN overwrites CSP on HTML responses.
- The API adds CORS headers and the gateway also adds `Access-Control-Allow-Origin`, causing the browser to fail.
- The edge redirects to HTTPS, while the backend also redirects because it misreads the forwarded scheme.
- A `403/502` error page generated by a WAF lacks the headers present on application responses.
- The CDN caches a JSON profile after TLS termination and serves it to another user.

A sample ownership assignment:

| Decision | Suggested Owning Layer | How to Verify |
| --- | --- | --- |
| Public certificates, TLS protocols | Edge / platform | TLS handshake from browser |
| Public HTTP → HTTPS redirect | Edge | HTTP request, follow redirect to HTTPS |
| HSTS on public hostnames | Edge or app, one clear owner | Final HTTPS response, including errors/redirects |
| Trusted forwarding | Edge + backend | Scheme/host cannot be spoofed by client |
| Authentication/authorization/CSRF | Spring Security + service | Integration tests and state assertions |
| CSP for SPA HTML | Host actually serving HTML | Browser receives CSP on the document |
| Cookie attributes | Component issuing `Set-Cookie` | Inspect login/logout responses |
| Personal data caching | API + CDN | User A/B tests through CDN |
| HTTP firewall/path normalization | Gateway + Spring Security stack | Encoded path tests along the full route |

This table is a **reference assignment**. A specific architecture may allocate responsibilities differently, provided every policy has an owner, a test method, and a plan for responses that bypass the backend.

## 20. Testing Matrix: From Unit Tests to Real Browsers

**Testing must be separated into three levels:**

- **Security chain tests:** verify filters/headers applied by the framework for simulated requests.
- **TLS/edge integration tests:** verify ports, certificates, redirects, forwarded metadata, and HSTS on the real path.
- **Browser end-to-end tests:** verify HSTS/CORS/CSP/cookies/mixed content are enforced by the browser in user journeys.

| Test ID | Scenario | Expectation | Where Measured |
| --- | --- | --- | --- |
| TLS-01 | HTTPS to public hostname | Trusted certificate, matching hostname, TLS handshake succeeds | Browser/CLI TLS client |
| TLS-02 | HTTP to public hostname | Redirects to the right HTTPS host if that is the policy | Edge/server |
| TLS-03 | Client attempts to spoof `X-Forwarded-Proto` | Does not alter scheme/redirect per attacker input | Edge + app |
| TLS-04 | Edge→backend hop | TLS/mTLS or network protection matching design | Platform/infrastructure |
| HSTS-01 | HTTPS response from public host | HSTS policy matches max-age/subdomain config | Final response |
| HSTS-02 | HTTP response emitting HSTS | Browser does not accept HSTS policy over HTTP | Browser |
| HSTS-03 | Browser has cached HSTS | Browser upgrades HTTP requests to HTTPS before sending | Browser state/network |
| HSTS-04 | Subdomain not ready for HTTPS | Not unexpectedly impacted by parent policy | Browser/test hostname |
| COOKIE-01 | Login over HTTPS | `Secure`/`HttpOnly`/`SameSite` per policy | Browser response |
| COOKIE-02 | Logout then replay old session | Cannot read/write data requiring authn | API + session store |
| HTML-01 | HTML page with HTTP script | Browser blocks/upgrades per policy; does not load plaintext script | Browser Console/Network |
| CORS-01 | Valid frontend origin | Preflight/actual responses behave properly | Browser |
| CSRF-01 | Cookie POST missing token | Rejected, business state unchanged | MockMvc/WebTestClient + DB |
| FW-01 | Unusual URL path | Does not bypass authz; consistent behavior via proxy | Integration/E2E |
| CACHE-01 | User A and B call same private URL | Do not receive each other's responses | CDN + browser |

Tests requiring a browser **cannot be replaced by** simply inspecting headers with `curl`. Tests requiring a TLS certificate **cannot be replaced by** calling `MockMvc` with a mocked request.

## 21. Servlet: Testing Headers When Requests Are Considered Secure

With `spring-security-test` and `MockMvc` wired to the security filter chain, you can simulate a request marked secure:

```java
@Test
void servletSecureRequestHasHstsHeader() throws Exception {
    mvc.perform(get("/login").secure(true))
        .andExpect(header().exists("Strict-Transport-Security"));
}
```

Condition: the chain handling `/login` has the HSTS header writer enabled, and the test request is treated as secure. Results may differ if default configuration or header writers change.

**Important limitations:**

- `secure(true)` only simulates the secure flag on a Servlet request; it **does not perform a TLS handshake**.
- This test does not prove certificates, signatures, SNI, public ports, proxies, or browser HSTS state are correct.
- If the edge owns HSTS instead of the application, a `MockMvc` test **does not need** to require the app to emit HSTS; test it at the edge instead.
- In systems with multiple `SecurityFilterChain` beans, the tested route must match the chain carrying the expected header writer.

### 21.1. Testing Requests Treated as HTTP

```java
@Test
void servletHttpRequestDoesNotByItselfProveTlsSafety()
        throws Exception {
    mvc.perform(get("/login").secure(false));
    // Do not treat this mock result as TLS testing.
    // If channel redirect is configured, assert the redirect according to policy.
}
```

This snippet illustrates request setup, **not a test with sufficient assertions**. A real test must know the HTTP policy—redirect, reject, or edge-handled—and assert accordingly.

## 22. WebFlux: Testing Headers and Redirects Within Reactive Boundaries

With `WebTestClient` integrated with Spring Security, you can supply an HTTPS request URI for integration/tests depending on your test setup. Example test pattern:

```java
// Illustrates when the test client actually handles a secure URI
// and the application is configured to emit HSTS for secure requests.
webTestClient.get()
    .uri("https://api.example.com/health")
    .exchange()
    .expectHeader()
    .exists("Strict-Transport-Security");
```

**Note:** how `WebTestClient` binds to the application, base URL, host/scheme, and security chain can affect whether the exchange is recognized as secure. On a bind-to-server test client, an HTTPS URI must also have actual TLS; on bind-to-application, an HTTPS URI may just be simulated metadata. Therefore:

1. Verify in tests that `ServerWebExchange` has the expected scheme.
2. If using `redirectToHttps(...)`, check that HTTP requests redirect per policy through the right chain.
3. For edge-owned HSTS, test with a client connecting to the edge over real HTTPS.
4. Do not extrapolate a MockWebFlux test as proof that browsers have cached HSTS.

`WebTestClient` is the right tool for Reactive HTTP security tests; `MockMvc` is for Servlet. Public hostname TLS testing still requires a testing layer outside the application.

## 23. Checking the HTTPS Path with HTTP and TLS Tools

The following commands are for **observation**, not attacking; run them only against hostnames and environments you are authorized to test.

### 23.1. Inspecting Response Headers over HTTPS

```bash
curl -v -I https://api.example.com/
```

Check:

- TLS handshake and certificate verification succeed.
- Response status/redirect if any.
- `Strict-Transport-Security` is present on the right hostname.
- `Set-Cookie` appears only when the endpoint actually issues cookies.
- `Content-Security-Policy` if this is an HTML response requiring a policy.
- `Cache-Control` appropriate to data sensitivity.

**Note:** HEAD `-I` may be handled differently from GET by some servers or unsupported on certain endpoints. When verifying actual responses, use GET, for example:

```bash
curl -sS -D - -o /dev/null https://api.example.com/
```

Do not use `-k`/`--insecure` in checks intended to confirm a valid certificate.

### 23.2. Checking HTTP Redirects

```bash
curl -I http://api.example.com/
```

State expectations clearly:

- If policy allows HTTP access in order to redirect, status/`Location` must point to the appropriate HTTPS host.
- If HTTP is blocked altogether, that may be an intentional design; the test does not fail by default.
- No redirect loops between edge and backend.
- Never send real passwords or cookies during HTTP tests.

### 23.3. Checking the Certificate at the TLS Endpoint

```bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_return_error
```

This tool lets you inspect the handshake and certificate chain against OpenSSL's configured trust store. Hostname validation may require additional flags depending on the OpenSSL version; do not assume a successful handshake automatically confirms SAN matching. A browser or an HTTP client with proper **hostname verification** remains essential corroborating evidence.

### 23.4. Inspecting Headers Hop by Hop

If authorized to test both the backend and edge in a safe environment:

- Call the public edge over HTTPS and record headers (redacting token/cookie values).
- Call the internal backend over an authorized connection and compare responses.
- Identify which layer added or stripped HSTS, CSP, cache, CORS, and redirect headers.
- Avoid exposing production backends directly to the Internet or opening firewall ports solely for debugging.

**Do not equate `curl` with a browser:** `curl` does not enforce all HSTS/CSP/CORS/cookie rules like a browser by default; some `curl` builds support HSTS when explicitly enabled, which is not a default basis for inferring browser state.

## 24. Diagnosing Common Failures

| Symptom | Possible Cause | Verification Path | Intentional Fix |
| --- | --- | --- | --- |
| Browser uses HTTPS but Spring Security omits HSTS | TLS stops at proxy, backend sees HTTP | Compare external scheme and backend request | Have edge emit HSTS or configure trusted forwarding properly |
| Infinite HTTPS redirect loop | Edge redirects, app also redirects due to wrong scheme | Trace `Location` across each hop | Align redirect ownership and trusted scheme |
| Post-login URL becomes `http://...` | Backend does not know external host/scheme | Inspect callbacks/`Forwarded` | Have proxy overwrite and app accept trusted headers |
| Browser reports invalid certificate | Wrong SAN/hostname/chain/expiry | Browser certificate details | Reissue/replace with a valid certificate |
| HSTS appears on HTTP but browser forgets it | HSTS over HTTP is ignored | Inspect HTTPS responses | Emit HSTS over valid HTTPS |
| Subdomain becomes unreachable after enabling HSTS | `includeSubDomains` too broad | Audit parent domain policy and child hostnames | Rollout/rollback per domain; enable TLS on subdomain |
| Cannot disable HSTS immediately | Browser cache or preload list | Check `max-age`, parent policy, preload | Plan rollback, account for preload propagation delay |
| Cookie loses `Secure` upon deployment | Cookie writer/container sees HTTP request or separate config | Inspect `Set-Cookie` behind edge | Configure cookie at issuing layer and trusted scheme |
| HTTPS API still vulnerable to CSRF | TLS does not validate POST intent | Test POST without token and check permissions | Keep CSRF for cookie-based unsafe methods |
| Browser CORS error despite valid HTTPS | Different origin, misconfigured preflight/CORS | Browser Network tab, `Origin`, allowlist | Fix CORS; do not open to all origins |
| HTTPS page reports mixed content | Script/asset/WebSocket uses HTTP URL | Browser Console/Network | Switch to HTTPS/WSS endpoints, CSP as needed |
| Proxy/cache leaks another user's data | Incorrect CDN cache key/policy | A/B user test through CDN | Prevent shared caching or partition cache with verification |
| Backend sends HSTS but it is missing on `502` | Edge generates response itself, bypassing backend | Inspect `502` response from gateway | Apply HSTS at edge for edge-generated responses |
| Unusual path returns `400` | Parser/WAF/HTTP firewall rejects it | Compare request at each hop | Relax rules only with safe test coverage |
| Old cookie still works after logout | Improper session invalidation or caching | Replay cookie across nodes | Fix session store/logout and caching |

### 24.1. Debugging in Order: "Channel → Headers → Application"

1. **Channel:** is the browser actually connecting over HTTPS to the right hostname with a valid certificate?
2. **Hops:** where does TLS terminate, and from there to the backend is it HTTP, HTTPS, or mTLS?
3. **Scheme:** does the backend receive a trustworthy host and scheme?
4. **Headers:** does the final response include the expected HSTS, cookie, CSP, and cache policies?
5. **Security chain:** which Servlet/Reactive chain processes the request; what redirects, CSRF, authentication, and authorization run?
6. **Data:** does the service enforce object-level authorization; do rejected requests leave state unchanged?
7. **Browser:** how does the browser enforce CORS, CSP, HSTS, mixed content, and session cookies?
8. **Regression:** after fixing, keep tests covering both valid and invalid requests.

Never use a `200` status code or the browser padlock icon as sole proof for the entire application.

## 25. Practice Scenario: SPA + Spring Boot + TLS Termination

### Environment

- SPA HTML: `https://portal.example.com`, served by a CDN.
- API: `https://api.example.com`, routed by an edge proxy to Spring Boot.
- Authentication: cookie-session.
- API exposes `GET /api/profile` and `POST /api/profile/email`.
- The service enforces authorization so users can only view/edit their own profiles.
- Spring Boot may be **Servlet or WebFlux**.

### Task A — Who Is Responsible for HTTPS/HSTS?

Learners should choose one of two designs:

**Design 1: Edge owns public TLS, HTTP redirects, and HSTS.**

- Edge supplies valid certificates and HTTPS.
- Edge redirects HTTP per policy for public hostnames.
- Edge emits `Strict-Transport-Security` on HTTPS responses.
- Backend handles authentication/authorization/CSRF and emits appropriate application headers.
- The HSTS policy must be preserved on edge-generated error responses.

**Design 2: Edge owns TLS, Spring Security owns HSTS.**

- Edge supplies certificates/TLS and trusted forwarding.
- Backend reliably recognizes public requests as HTTPS.
- Spring Security emits HSTS per configuration.
- Edge-generated errors/redirects must be verified so policy requirements are not lost.
- No other source emits conflicting HSTS headers.

Neither design removes the responsibility to protect the edge→backend hop.

### Task B — When Requests from the SPA Fail, Pinpoint the Real Cause

`GET /api/profile` can fail because:

- The browser did not send the cookie (`SameSite`, `Secure`, Domain/Path, `fetch credentials`).
- The session expired or was not restored behind the proxy.
- CORS blocked JavaScript from reading the response.
- Authorization rejected the request because the principal lacks permission.

`POST /api/profile/email` also requires a valid CSRF token; disabling CSRF just to clear a `403` may disable the exact defense layer that was working properly.

### Task C — Build the Test Matrix

| Test ID | Action | Expectation |
| --- | --- | --- |
| A-01 | Open SPA over HTTPS | Valid certificate, HTML carries appropriate CSP |
| A-02 | Call API over HTTPS | Certificate verification passes, expected response |
| A-03 | Check HSTS on API/SPA | Correct header per host according to policy |
| A-04 | Call HTTP on public host | Redirects/rejects per policy, no loop |
| A-05 | Spoof `X-Forwarded-Proto` at public edge | Cannot control backend scheme |
| A-06 | Successful login | Cookie has right attributes and session exists |
| A-07 | Cross-origin GET with credentials | CORS succeeds and profile ownership is still enforced |
| A-08 | Cross-origin POST missing CSRF | Blocked, email unchanged |
| A-09 | POST with token editing another user's profile | Rejected by object authorization |
| A-10 | Logout then replay old cookie | Cannot access profile |
| A-11 | Unusual path through edge | Does not bypass firewall/authorization |
| A-12 | Browser loads HTTP script from HTTPS HTML | Blocked/safely upgraded per policy, no plaintext script runs |
| A-13 | Edge generates `502` | Required security headers remain intact |
| A-14 | Two accounts access same URL via CDN | Never receive each other's data |

**Passing criteria:** clearly state whether evidence comes from the browser, TLS client, edge, application, or database. A single Spring Security unit test cannot replace full E2E testing of TLS/HSTS.

## 26. Reinforcement Exercises

### Exercise 1 — Classify Boundaries

Given the path:

```text
Browser --HTTPS--> CDN --HTTPS--> Gateway --HTTP--> Spring Boot
```

Answer:

1. How many independent TLS connections exist?
2. Which hop is still plaintext HTTP?
3. Can the CDN/gateway be declared "untrusted" simply because it terminates TLS?
4. If the final hop is secured with mTLS, who owns the service certificate/identity?
5. Where must Spring Security authenticate users and check permissions?

**Hint:** The first two hops have separate TLS connections; the last hop is HTTP. Trusting the CDN/gateway depends on design, operational contracts, and protection levels; mTLS does not replace user authorization.

### Exercise 2 — HSTS on a Parent Domain

The domain `example.com` emits:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

However, `printer.example.com` only supports HTTP. How will a browser that received the parent policy handle HTTP requests to the child host? Is setting `max-age=0` on the child host alone enough to remove the parent domain's policy?

**Hint:** The browser enforces the parent domain's HTTPS rule. A child host cannot clear a parent domain's policy with its own HSTS header.

### Exercise 3 — App Receives HTTP Behind a Proxy with a Security Chain Requiring HTTPS

When visiting `https://api.example.com`, the client hits an infinite redirect loop. Propose a troubleshooting workflow:

1. Inspect `Location` across each redirect.
2. Check the HTTP scheme seen inside the backend.
3. Verify whether the proxy strips client-supplied forwarded headers.
4. Decide on a single owner for redirects.
5. Retest HTTPS GET and HTTP redirects per policy.

### Exercise 4 — Headers Exist Yet the Browser Remains Unsafe

The JSON API has HSTS and CSP, but the SPA HTML served by the CDN has no CSP. A user opens `https://portal.example.com` and triggers XSS on a comments screen. Distinguish:

- What do HTTPS/HSTS protect?
- On which response must CSP appear?
- Where must the XSS rendering bug be fixed?
- Why does an `HttpOnly` session cookie not render XSS harmless?

### Exercise 5 — Critique a False Test

A team reports "TLS PASS" solely because:

```java
mvc.perform(get("/health").secure(true))
    .andExpect(status().isOk());
```

Explain at least **five things** this test has not proven.

**Hint:** certificates, TLS handshake, hostname, public ports, proxy termination, HSTS in the browser, redirects, cookies, and internal mTLS.

## 27. Pre-Release Checklist for HTTPS/HSTS

- [ ] All critical public hostnames have TLS and valid certificates matching SAN/hostname.
- [ ] Certificate renewal is monitored; private keys are not stored in source control.
- [ ] TLS versions/cipher policies comply with current operational standards.
- [ ] Every TLS/HTTP hop is clearly mapped, including CDN, gateway, ingress, service mesh, and backend.
- [ ] Internal connections have protection commensurate with data sensitivity; consider TLS/mTLS per threat model.
- [ ] There is only one intentional HTTP→HTTPS redirect policy per hostname/route.
- [ ] HSTS is emitted on **actual HTTPS responses**, not just mock request tests.
- [ ] `max-age`, `includeSubDomains`, and `preload` have an owner and approval matching the hostname scope.
- [ ] Subdomains/legacy/staging hosts have been inventoried before applying `includeSubDomains`.
- [ ] An HSTS rollback plan exists, accounting for `max-age=0` and preload removal constraints.
- [ ] The edge strips/overwrites client-supplied forwarded headers; the backend trusts only trusted proxies.
- [ ] Redirects, OAuth2 callbacks, absolute URLs, and `Secure` cookies work accurately behind TLS termination.
- [ ] Session cookies carry appropriate `Secure`/`HttpOnly`/`SameSite` attributes, and old sessions fail after logout.
- [ ] The SPA loads no active resources over HTTP; WebSockets use `wss://` where required.
- [ ] CORS, CSRF, CSP, caching, and authorization retain dedicated tests; HTTPS is not treated as a substitute.
- [ ] Servlet and WebFlux use their respective security chains/configurers and scheme-reading mechanisms.
- [ ] HTTP firewall/path normalization is tested through the gateway, not only against the backend.
- [ ] Error/redirect responses generated by WAF/CDN are also checked for required security headers.
- [ ] TLS/edge, browser, and Spring Security chain tests cover both negative and positive scenarios.
- [ ] No trust-all TLS verifier or certificate skipping is used in production tests/reports.
- [ ] Real passwords, private keys, session cookies, bearer tokens, and CSRF tokens are never logged or attached.

## 28. Self-Check Questions

**1. Does Spring Security encrypt the HTTP stream or generate TLS certificates itself?**  
No. The TLS handshake and encryption are performed by the HTTP server/TLS runtime or proxy. Spring Security handles HTTP/request policies and can redirect or emit HSTS per configuration.

**2. What is the key difference between HSTS and an HTTP→HTTPS redirect?**  
A redirect is returned by the server after the client has already sent an HTTP request; a browser with HSTS can upgrade the request to HTTPS before sending it.

**3. Does HSTS take effect on the very first visit when a browser has never seen the site?**  
Not through standard policy caching; HSTS preload or browser-specific HTTPS-first features may apply, but not automatically for every host.

**4. Why is HSTS on an HTTP response insufficient?**  
Browsers do not trust HSTS announced over unprotected HTTP; it must be received over valid HTTPS.

**5. Why does HTTPS to a load balancer not prove the backend is secure?**  
Because the load balancer→backend hop may be plaintext HTTP. Every hop must be evaluated and protected appropriately.

**6. Why must `X-Forwarded-Proto` from a client never be trusted?**  
Because it is an HTTP header that can be spoofed. Only trust metadata generated by a trusted proxy after stripping client-supplied input.

**7. Are `Secure` cookies still needed when HSTS is enabled?**  
Yes. `Secure` directly constrains how browsers send cookies; HSTS has first-visit, client-support, and policy-lifetime limitations.

**8. Can HSTS replace CSP?**  
No. HSTS enforces HTTPS; CSP controls scripts, resources, and iframes inside HTML documents.

**9. Does MockMvc `secure(true)` verify the TLS handshake?**  
No. It simulates a secure request state within a Servlet test.

**10. Why must `includeSubDomains` be evaluated at the organizational level?**  
Because a parent domain's policy can enforce HTTPS on child hosts operated by other teams, including legacy and staging environments.

## 29. References for Verifying Versions and Policies

The Java/YAML examples in this lesson are for educational purposes. When implementing, verify your specific Spring Security, Spring Boot, HTTP server versions, and browser policies:

- [Spring Security — Servlet HTTP Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Reactive HTTP Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — Servlet HTTPS Redirect](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html)
- [Spring Security — Reactive HTTPS Redirect](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html)
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html)
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Servlet Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html)
- [Spring Boot — Embedded Web Servers](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring Framework — Forwarded Headers (MVC)](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
- [Spring Framework — Forwarded Headers (WebFlux)](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers)
- [MDN — HTTPS](https://developer.mozilla.org/en-US/docs/Glossary/HTTPS)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)
- [MDN — Mixed content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797)

**Conclusion:** TLS protects data **per connection**; Spring Security enforces **policies on HTTP requests and responses**; browsers enforce **HSTS and browser-side rules**. To build a truly secure application, establish clearly where TLS terminates, who controls hostnames and schemes, which responses carry HSTS, how cookies and sessions are protected, and what evidence proves all of this across **Servlet, WebFlux, and the browser–proxy–backend path**.
