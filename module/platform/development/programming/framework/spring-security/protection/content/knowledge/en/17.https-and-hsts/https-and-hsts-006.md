# HstsHeaderWriter and the Requirement for Requests to Be Considered Secure

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defenses in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and sessions. This lesson analyzes **`HstsHeaderWriter` in Servlet**, the **`ServletRequest.isSecure()` condition**, the counterpart mechanism in **Reactive WebFlux**, and trust boundaries when HTTPS terminates at a reverse proxy.

## 1. Opening Scenario: HTTPS in the Browser, Yet No HSTS

An e-commerce app runs at `https://store.example.com`. Browsers show a valid TLS connection, users log in, and pages load. Operations runs:

```bash
curl -sS -D - -o /dev/null https://store.example.com/
```

The response has no `Strict-Transport-Security` header even though Spring Security security headers are enabled. Meanwhile, the app running at `http://localhost:8080` returns headers like `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY`, yet still emits no HSTS.

This is **not necessarily a bug in the header writer**. HSTS is designed to be announced only over HTTPS; Spring Security **Servlet's** `HstsHeaderWriter` by default writes the header only when:

```java
request.isSecure() == true
```

On local HTTP, `isSecure()` is normally `false`. In production, HTTPS may terminate at the ingress, causing the backend to receive **internal HTTP** and still see `isSecure() == false`. Users see HTTPS, yet the request object seen by the Servlet filter does not necessarily reflect that public scheme.

**Central question of this lesson:** "The request is considered `secure`" is the conclusion of **which layer, using which information, and can it be trusted?**

### Learning Outcomes

After this lesson, learners will be able to:

1. Describe the trigger point of `HstsHeaderWriter.writeHeaders(...)` and the default `request.isSecure()` condition.
2. Distinguish the Servlet **request secure flag** from the **browser's actual TLS**, certificates, and hops behind a reverse proxy.
3. Configure `HttpSecurity.headers(...).httpStrictTransportSecurity(...)` to tune `max-age`, `includeSubDomains`, `preload`, and `requestMatcher` when genuinely needed.
4. Use `StrictTransportSecurityServerHttpHeadersWriter` and `ServerHttpSecurity.headers(...).hsts(...)` properly in WebFlux without copying Servlet APIs into Reactive.
5. Choose where HSTS is owned: Spring Security, edge/CDN, or one unified infrastructure tier, without duplicate or conflicting emission.
6. Test at three levels: **writer directly**, **security chain**, and **public HTTPS response + browser state**.
7. Trace missing HSTS behind TLS termination or caused by `web.ignoring`/multi-chain/disabled headers.
8. Diagnose and fix issues without trusting client-supplied `X-Forwarded-Proto` and without forcing the writer to emit HSTS on public HTTP.
9. Preserve the correctness of CSRF, CORS, CSP, HTTP firewall, sessions, and object-level authorization while tuning HSTS.

## 2. HSTS Is a Browser Transport Policy, Not a TLS Connector

`Strict-Transport-Security`, abbreviated HSTS, is an **HTTP response header** that a hostname announces over valid HTTPS:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

An HSTS-capable browser can remember that future visits to that hostname must use HTTPS, **upgrading HTTP URLs to HTTPS before sending the request**. The policy is scoped by hostname and can cover subdomains; it does not bind to a single endpoint like `/login`.

Separate four layers:

| Layer | Responsibility | Limitation |
| --- | --- | --- |
| HTTP server/proxy TLS | Supplies certificate, TLS handshake, decrypts HTTP on HTTPS hop | Does not verify CSRF tokens or business permissions |
| Spring Security header writer | Emits `Strict-Transport-Security` when write conditions match | Does not create TLS listeners or certificates |
| Browser HSTS store | Learns policy over valid HTTPS, stores by hostname, upgrades future HTTP URLs | Does not run for all non-browser clients; cannot protect first visit before learning policy |
| Spring Security + service | Authentication, CSRF, route authorization, sessions, object permissions | Does not encrypt transport if plaintext HTTP is allowed |

Merely **having an HSTS header** does not prove browsers accept it. Browsers require valid HTTPS with a matching trust chain, certificate, and hostname. Headers received over plaintext HTTP are ignored per RFC 6797.

### 2.1. Diagram: Same Browser HTTPS, Two Different Views of Secure

```mermaid
flowchart LR
    B["Browser\nURL https://store.example.com\nTLS validated"] -->|"TLS #1"| E["Ingress/CDN\nTerminate TLS"]
    E -->|"Internal HTTP :8080"| A["Servlet container\nisSecure() = false without trusted forwarding"]
    A --> W["HstsHeaderWriter\nDefault RequestMatcher"]
    W -->|"Does not match"| N["STS omitted"]
    E -. "Can own HSTS at edge" .-> B
```

Key check: `isSecure()` is the state exposed by the **Servlet request** when the filter reads it, not a measurement of the browser's TLS certificate. Never assume every proxy adjusts that flag automatically.

### 2.2. HSTS, Redirects, and Secure Cookies Are Distinct

- **HTTPS redirect:** HTTP server/Spring Security/edge returns `3xx Location: https://...` after receiving a request.
- **HSTS:** a browser knowing the policy upgrades requests before sending, avoiding server 3xx on repeat visits.
- **`Secure` cookie:** browser restricts sending the cookie to qualifying HTTPS connections.
- **`HttpOnly` cookie:** prevents standard JavaScript from reading the cookie directly, yet does not make XSS harmless.
- **`SameSite` cookie:** governs cookie transmission in site contexts; does not replace CSRF.

Never use HSTS to replace `Secure` cookies or to excuse a form submitting passwords over HTTP before redirecting.

## 3. Which Exact Class Is HstsHeaderWriter?

In **Servlet**, Spring Security provides:

```java
org.springframework.security.web.header.writers.HstsHeaderWriter
```

This class implements:

```java
org.springframework.security.web.header.HeaderWriter
```

Its header-writing method signature is:

```java
void writeHeaders(
    HttpServletRequest request,
    HttpServletResponse response
)
```

Spring Security typically instantiates and invokes the writer through **headers configuration** inside `SecurityFilterChain`; applications do not call `writeHeaders` directly inside controllers. It inspects `HttpServletRequest` and mutates `HttpServletResponse` when orchestrated by the security header infrastructure.

### 3.1. Default Condition

The `HstsHeaderWriter` Javadoc states clearly: **`Strict-Transport-Security` is written only when `ServletRequest.isSecure()` returns `true`** under the default matcher. This follows RFC 6797's requirement that HSTS hosts must not include STS headers in **unprotected HTTP responses**.

Logical condition:

```text
Request entered the right Servlet security chain
  AND Servlet header infrastructure is active
  AND HstsHeaderWriter is enabled
  AND writer's RequestMatcher matches (default: isSecure)
=> Writer may write Strict-Transport-Security to the response

Otherwise:
  isSecure == false, default matcher
=> Writer DOES NOT add STS
```

Here, "may" reminds us it also depends on whether the response is actually processed/committed by the filter and whether an edge tier modifies the response. Verify the final outcome over the network.

### 3.2. Default Values from Writer Javadoc

| Property | Default in `HstsHeaderWriter` | Meaning |
| --- | --- | --- |
| `maxAgeInSeconds` | One year: `31536000` seconds | How long browsers retain the dynamic HSTS policy |
| `includeSubDomains` | `true` | Policy also applies to subdomains |
| `preload` | `false` | Does not automatically emit the `preload` directive |
| `requestMatcher` | Secure requests, based on `isSecure()` | Skips requests considered HTTP |
| Writer implementation | Servlet `HeaderWriter` | Not used in Reactive WebFlux |

**Accuracy note:** Some overview articles illustrate HSTS configs with `preload`, which does not change the **class defaults**. For a specific version's exact values, check the `HstsHeaderWriter`/configurer Javadoc and headers observed on real responses.

### 3.3. HstsHeaderWriter Does Not Decide TLS Security

The writer does not:

- Perform TLS handshakes or validate certificates.
- Read certificate chains from browsers.
- Open HTTPS ports or configure keystores.
- Authenticate the origin of `X-Forwarded-Proto`.
- Guarantee CDN/WAF-generated responses carry HSTS.
- Mark session cookies `Secure`.
- Enforce CSRF, CORS, CSP, or tenant permissions.
- Enroll hostnames into browser preload lists.

**It is strictly a conditional HTTP header writer.** All remaining boundaries must be designed separately.

## 4. Decision Model Around `isSecure()`

Assume a Servlet app has the default writer enabled and requests enter a security chain.

| Browser → HTTP Endpoint | What Backend Actually Sees | Typical `isSecure()` Value | Does Default Writer Add HSTS? |
| --- | --- | --- | --- |
| Browser HTTP directly to HTTP backend | HTTP | `false` | No |
| Browser HTTPS directly to embedded Tomcat TLS | HTTPS | `true` | Yes |
| Browser HTTPS to edge, edge→backend HTTP, no trusted forwarding | HTTP | `false` | No |
| Browser HTTPS to edge, edge→backend HTTP, trusted forwarding restores scheme | External HTTPS via wrapper/container | `true` when integration sets flag properly | Yes |
| Browser HTTPS to edge, edge emits HSTS itself | Backend may see HTTP | Irrelevant for edge HSTS | Evaluate **final response at edge**, do not expect app to emit |
| Browser HTTPS URL, CDN returns `502` before backend | Spring Security never sees request | N/A | App writer **never runs** |

The `isSecure()` column describes typical outcomes and depends on HTTP server/framework integration. Never infer backend behavior from the padlock icon in the address bar.

### 4.1. An HTTPS Request Can Lack the Header and Still Be Encrypted

If a browser completes TLS successfully, the response is encrypted **even without HSTS**. Missing HSTS is a missing **transport upgrade policy for future visits**, not proof that current TLS is off.

Conversely, an internal HTTP response carrying the `Strict-Transport-Security` string does not prove the browser connection uses TLS. Check both the **real channel** and **response policies**.

### 4.2. A Header on an HTTP Response Will Not Make Browsers Learn HSTS

If a careless custom matcher forces the writer to add STS to **public HTTP responses**, compliant browsers ignore it. That causes false positives in simple security scanners without improving client protection.

Never set `requestMatcher(request -> true)` just so local HTTP test results show STS.

## 5. HstsHeaderWriter Methods You Need to Understand

The Javadoc highlights these constructors and setters:

```java
HstsHeaderWriter writer = new HstsHeaderWriter();

writer.setMaxAgeInSeconds(86400);       // one day
writer.setIncludeSubDomains(false);     // do not apply to subdomains
writer.setPreload(false);               // do not add preload
writer.setRequestMatcher(request -> request.isSecure());
```

Setters:

| API | Responsibility | Common Mistake |
| --- | --- | --- |
| `setMaxAgeInSeconds(long)` | Sets `max-age` value | Passing negative values, confusing milliseconds with seconds |
| `setIncludeSubDomains(boolean)` | Toggles `includeSubDomains` | Enabling on parent while HTTP-only subdomains exist |
| `setPreload(boolean)` | Toggles `preload` directive | Assuming `true` means browsers already preloaded it |
| `setRequestMatcher(RequestMatcher)` | Condition for writing STS | Replacing secure check with raw untrusted proxy header |
| `writeHeaders(request, response)` | Writes header when matched | Calling inside controller and bypassing header infrastructure |

`setRequestMatcher(null)` is invalid. Never use an arbitrary custom matcher to "bypass" the secure check without proving public clients receive the response over HTTPS.

### 5.1. Do Not Configure `HstsHeaderWriter` via `HttpSecurity.redirectToHttps`

`HttpSecurity.redirectToHttps(...)` (Servlet 6.5+; older lines use `requiresChannel(...)`) configures **HTTP→HTTPS redirects**, not `HstsHeaderWriter`.

Four distinct pieces:

```text
server.ssl.* (Spring Boot) / Ingress TLS
    => HTTPS listener, certificate, TLS handshake

HttpSecurity.redirectToHttps(...) / Edge redirect
    => returns 3xx when request needs HTTPS upgrade

HttpSecurity.headers(...).httpStrictTransportSecurity(...)
    => writer puts STS on HTTPS responses

Browser
    => learns HSTS policy and enforces it on future visits
```

Changing just one piece will not magically produce the behavior of all four.

## 6. Recommended Servlet Configuration: Using the HttpSecurity DSL

In most applications, **you do not instantiate the writer class manually**. Spring Security configures it via `HttpSecurity.headers`:

```java
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebSecurity
class BrowserSecurity {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        return http
            .headers(headers -> headers
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(86400)
                    .includeSubDomains(false)
                    .preload(false)
                )
            )
            .csrf(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(withDefaults())
            .build();
    }
}
```

This example intentionally selects a **short duration** and **disables subdomains/preload** for a verification phase. For production, values must follow the approved hostname policy rather than copying the snippet blindly.

### 6.1. Preserve Remaining Security Headers

Configuring `headers(headers -> headers.httpStrictTransportSecurity(...))` keeps other default header writers enabled unless disabled. Contrast that with:

```java
.headers(headers -> headers.disable())
```

Calling `disable()` on all headers drops cache control, `nosniff`, frame protections, and more—**never the right way** to tweak HSTS alone.

When the edge owns HSTS and you genuinely want to prevent duplicate emission from the app, disable **only the HSTS writer**:

```java
.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts.disable())
)
```

**Condition:** the edge must actually supply accurate HSTS on final HTTPS responses, including edge-owned error pages. Never disable HSTS in the app assuming "the CDN probably adds it."

### 6.2. `permitAll()` Does Not Bypass Headers

A `GET /login` or `GET /assets/app.js` with `permitAll()` still traverses the security chain and receives security headers. By contrast, `web.ignoring()` or a `securityMatcher` that excludes a route from all chains can prevent **`HeaderWriterFilter` from running**.

Problem example:

```java
// Caution: ignoring routes bypasses Spring Security filters altogether.
web.ignoring().requestMatchers("/public/**");
```

An "ignored" static path can lose app-emitted HSTS even while main pages keep it. If policy requires HSTS across the hostname, verify edge ownership or route the path through a security chain as appropriate; never confuse `permitAll` with `ignoring`.

### 6.3. Version-Appropriate Configuration

`HstsHeaderWriter` has existed in Spring Security for many versions; `HttpSecurity` DSLs, XML namespaces, deprecations, and path matchers evolve across versions. The examples above target bean-based `SecurityFilterChain`/`Customizer` Servlet configs; check your pinned version and exact imports.

Never put Reactive's `ServerHttpSecurity.HeaderSpec.HstsSpec` API inside `HttpSecurity`; they have **incompatible types**.

## 7. When Is a Custom RequestMatcher Genuinely Needed?

Servlet's `HeadersConfigurer.HstsConfig` exposes:

```java
requestMatcher(RequestMatcher matcher)
```

Internally, the configurer calls `HstsHeaderWriter.setRequestMatcher(...)` to replace the header-writing condition.

One scenario is a shared security chain serving multiple virtual hosts where the organization approved dynamic HSTS for only one hostname. **The secure request check must remain intact.**

The following illustration **is appropriate only after ingress host allowlisting and with trusted request metadata**:

```java
@Bean
SecurityFilterChain selectiveHsts(HttpSecurity http) throws Exception {
    return http
        .headers(headers -> headers
            .httpStrictTransportSecurity(hsts -> hsts
                .requestMatcher(request ->
                    request.isSecure()
                    && "accounts.example.com".equalsIgnoreCase(
                        request.getServerName()))
                .maxAgeInSeconds(86400)
                .includeSubDomains(false)
                .preload(false)
            )
        )
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .build();
}
```

### 7.1. Why Must You Never Match Raw Host Unconditionally?

`Host` in an HTTP request can be set by clients. Without an allowlist or trusted proxy, callers can supply alternative `Host` headers to manipulate policies or absolute URLs. For HSTS, browsers bind the policy to **the hostname they connected to**, not whatever value an app extracts from untrusted headers.

Before relying on hostname in a matcher:

1. Public ingress validates the host and serves its matching TLS certificate.
2. Edge blocks direct backend access.
3. Forwarded host/scheme are stripped/overwritten at the trust boundary.
4. Test forged `Host`, `X-Forwarded-Host`, and `X-Forwarded-Proto`.
5. Ensure the matcher does not accidentally drop HSTS on other hosts requiring it.

When multiple virtual hosts share an edge, **emitting HSTS per virtual host at the edge** is usually easier to govern than having every app infer hosts from headers.

### 7.2. Never Use a Matcher to Patch Missing Proxy Trust

Flawed thinking:

```java
// DO NOT use headers controllable by public clients.
.requestMatcher(request ->
    "https".equalsIgnoreCase(
        request.getHeader("X-Forwarded-Proto")))
```

If an attacker can send that header, the backend misjudges public request security. Even though browsers ignore HSTS on public HTTP, broken proxy trust also causes redirect, cookie, and URL bugs.

**Preferred options:** (a) edge owns HSTS, or (b) proper trusted forwarding makes `request.isSecure()` reflect external HTTPS while keeping the default matcher.

### 7.3. RequestMatcher Does Not Scope Browser HSTS by Path

Even if the writer emits HSTS only on `/login`, a browser receiving one HTTPS response on that hostname learns the policy for **the entire hostname** (and subdomains if enabled). Writer matchers control **where the header is emitted**, not which paths the browser enforces HSTS on.

## 8. When to Register HstsHeaderWriter Directly in a Chain?

Some environments use custom `HeaderWriter` implementations alongside complex policies. You can instantiate:

```java
HstsHeaderWriter writer = new HstsHeaderWriter();
writer.setMaxAgeInSeconds(86400);
writer.setIncludeSubDomains(false);
writer.setPreload(false);
// Keep the default secure condition; never set matcher to 'true'.
```

Then register it via `HeaderWriterFilter` or `HttpSecurity.headers(...).addHeaderWriter(writer)` per version.

**Important:** if the default HSTS configurer remains active and you **add** another `HstsHeaderWriter`, responses can end up with multiple writers/policies or unpredictable behavior. **Replace/unify the owner** rather than stacking writers hoping browsers pick the right one.

Pattern for registering a custom writer while disabling the built-in default in the same Servlet chain:

```java
@Bean
SecurityFilterChain customHstsWriter(HttpSecurity http)
        throws Exception {
    HstsHeaderWriter writer = new HstsHeaderWriter();
    writer.setMaxAgeInSeconds(86400);
    writer.setIncludeSubDomains(false);
    writer.setPreload(false);

    return http
        .headers(headers -> headers
            .httpStrictTransportSecurity(hsts -> hsts.disable())
            .addHeaderWriter(writer)
        )
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .build();
}
```

This is an **alternative pattern**, unnecessary when the DSL already meets your needs. Verify behavior against your pinned version and avoid registering a standalone filter bean outside Spring Security that runs twice.

## 9. Direct TLS at Tomcat/Servlet Container: The Simplest Path

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Servlet container TLS
    participant F as HeaderWriterFilter
    participant W as HstsHeaderWriter
    B->>C: HTTPS + TLS handshake
    Note over B,C: TLS/certificate verified
    B->>C: GET /account over HTTPS
    C->>F: HttpServletRequest.isSecure() = true
    F->>W: writeHeaders(request,response)
    W-->>F: STS when secure matcher is true
    F-->>B: HTTPS response + Strict-Transport-Security
```

This is a **conceptual flow**, not a guarantee of exact filter ordering across every version; it shows the HTTP connector marking the request secure, `HeaderWriterFilter` invoking the writer, and the browser receiving the header over TLS.

### 9.1. Spring Boot Runtime TLS Example

```yaml
# Test example only; never commit real keystore secrets to source control.
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:tls/dev-server.p12
    key-store-type: PKCS12
    key-store-password: "__INJECT_FROM_SECRET_STORE__"
```

These properties belong to the **Spring Boot HTTP server**, not `HstsHeaderWriter`. The HTTPS listener works only with a valid keystore/certificate whose hostname/SAN matches the client-requested address.

Opening HTTPS 8443 alone does not create an HTTP 8080 listener for redirects. Handling HTTP→HTTPS requires an HTTP listener/edge. HSTS does not open TLS ports by itself.

### 9.2. Tests Separating the Secure Flag from Real TLS

A unit test can call `request.setSecure(true)` to make the writer emit the header, yet runs **no** TLS handshake. Confirming production protection requires testing the public endpoint with certificate verification.

## 10. TLS Termination at a Proxy: Root of the Missing HSTS Bug

A realistic topology:

```mermaid
flowchart LR
    B["Browser\nhttps://api.example.com"] -->|"Public TLS"| E["Ingress / Load Balancer\nTLS termination"]
    E -->|"Internal HTTP"| S["Spring Boot Servlet"]
    S --> H["HstsHeaderWriter\nisSecure?"]
    H --> E
    E --> B
```

The backend cannot see public TLS. When the proxy forwards standard HTTP without integration restoring the external scheme, the Servlet request typically shows:

```text
request.getScheme() = "http"
request.isSecure()  = false
request.getServerPort() = 8080 (typically)
```

Hence the default `HstsHeaderWriter` omits HSTS. That prevents announcing HSTS on internal plaintext HTTP, while remaining unaware that **the browser used HTTPS on the previous hop**.

### 10.1. Two Sound Strategies, One Clear Boundary

**Option A — Edge owns HSTS:**

- Edge terminates HTTPS and emits HSTS on **final public HTTPS responses**.
- Spring Security can disable its HSTS writer to avoid duplicates while keeping other security headers.
- Edge covers redirects and edge-generated 4xx/5xx responses per policy.
- App does not need to pretend internal HTTP is HTTPS merely to write STS.

**Option B — App owns HSTS with trusted metadata:**

- Edge strips/overwrites `Forwarded`/`X-Forwarded-*` from untrusted clients.
- Backend accepts traffic only from trusted proxies.
- Spring Framework/container restores external scheme/host/port **before** Spring Security reads the request.
- Default writer sees `isSecure() == true` once integration sets it properly.
- Audit both app-generated responses and edge-generated error responses.

Decision table:

| Condition | Edge Owns HSTS | App Owns HSTS |
| --- | --- | --- |
| Multi-layer CDN/WAF present | Usually easier to manage host-wide policy | Must audit final headers and edge errors |
| Multiple apps under one public hostname | One shared policy | Risk of different apps emitting conflicting values |
| Spring Boot terminates TLS directly | Edge may not exist | Straightforward |
| No forwarded-header trust policy | Still works if edge actually speaks TLS | App may fail to see request as secure |
| Need HSTS on edge-generated 502 | Edge handles it naturally | App never sees those responses |
| Per-host duration control needed | Edge virtual host config | Chain/app host config behind trust boundary |
| Header duplication risk | Must keep single owner | Must ensure edge does not also emit |

### 10.2. Why Not "Force" the Header on Every Request?

Using:

```java
hsts.requestMatcher(request -> true)
```

can attach `Strict-Transport-Security` to public HTTP responses, violating the rule to announce HSTS only over HTTPS. Browsers ignore policies received over HTTP, and such a matcher hides the real **external scheme trust** defect.

When the browser is on public HTTPS and the backend sees HTTP, **fix the trust boundary or emit STS at the edge**—never disable the secure check globally.

## 11. Trusted Forwarding: Fixing isSecure Without Trusting Client Headers

The edge can pass original connection facts:

```http
Forwarded: for=198.51.100.20;proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Port: 443
```

`198.51.100.20` is an illustrative address. These headers are **HTTP data**, not cryptographic proof. If an attacker can send them directly to the backend or the proxy fails to sanitize client input, the app can be misled about the scheme.

### 11.1. Mandatory Trust Boundary

1. Internet-facing edge must **strip/overwrite** any `Forwarded` and `X-Forwarded-*` from untrusted clients.
2. Proxy emits fresh values from the real connection and validated hostname.
3. Backend accepts traffic only from trusted proxies via network policy, private ACLs, or mTLS per design.
4. Across multiple proxy hops, define which hop is authoritative for `proto` and `host` instead of picking client-injected entries.
5. Public hostnames are allowlisted at ingress; never build `Location` from arbitrary client `Host` headers.
6. Test public HTTP clients spoofing `X-Forwarded-Proto: https` and `X-Forwarded-Host: attacker.example.net`.
7. Avoid logging full forwarding chains with personal IPs unless backed by an approved security/ops purpose.

### 11.2. Spring Boot and Spring Framework

Spring Boot can be configured with:

```yaml
# Enable only after the edge establishes the trust boundary.
server:
  forward-headers-strategy: framework
```

In Servlet, options include `ForwardedHeaderFilter` or container-native handling such as Tomcat's `RemoteIpValve` depending on runtime. `framework` vs. `native` carry different semantics; pick one intentional path rather than stacking redundant filters/valves.

What to verify via integration tests:

```text
External HTTPS → trusted proxy → internal HTTP backend
  => app sees scheme/secure matching external HTTPS

External HTTP (if allowed to reach app) → trusted proxy
  => app does NOT mistake it for HTTPS

Client sends spoofed forwarded headers → edge
  => cannot trick app into treating public HTTP as HTTPS
```

**`server.forward-headers-strategy=framework` does not authenticate the sender.** An app with its backend port exposed to the Internet takes on greater risk if it blindly trusts forwarded headers.

## 12. Servlet: A Safe RequestMatcher Cannot Substitute for Proxy Trust

When a custom matcher is required, `HeadersConfigurer.HstsConfig.requestMatcher(...)` replaces the header-writing condition.

Example retaining the secure check while adding a hostname constraint after ingress host validation:

```java
RequestMatcher trustedSecureHost = request ->
    request.isSecure()
    && "api.example.com".equalsIgnoreCase(request.getServerName());
```

If requests arrive via a proxy that fails to restore the scheme, the matcher still returns false. That is a **signal to fix topology**, not a reason to drop `request.isSecure()`.

### 12.1. Matchers at Three Distinct Layers

| API / Concept | Scope | Effect |
| --- | --- | --- |
| `http.securityMatcher("/api/**")` | Selects Servlet security chain | Which routes enter this chain |
| `hsts.requestMatcher(...)` | Selects requests **for writing HSTS** inside the chain | Whether STS is written on the response |
| `auth.requestMatchers("/api/**").authenticated()` | Authorization | Required user permissions |
| `http.redirectToHttps(...)` or `requiresChannel` | HTTPS redirect policy | Whether HTTP requests redirect to HTTPS |

Never use an HSTS matcher to replace authorization or excuse missing TLS on excluded routes. Once learned, browser HSTS applies **across the entire hostname**, not only the route whose writer emitted it.

### 12.2. Multi-Chain: Which Routes Run the Writer?

Suppose:

- Chain 1 `@Order(1)` matches only `/api/**`.
- Chain 2 `@Order(2)` matches pages/sessions.
- Route `/files/**` matches no chain.

`/api/**` responses receive HSTS because Chain 1 runs the writer; `/files/**` may lack app-emitted headers. Even so, browsers that learned HSTS from `/api/**` still enforce HTTPS on `/files/**` on the same hostname.

**Never inspect one `/api/health` response carrying HSTS and assume every app/edge response carries it.** Audit chains, ignored paths, error routes, and final responses.

## 13. HeaderWriterFilter and Response-Writing Lifecycle

In Servlet, `HeaderWriterFilter` runs configured `HeaderWriter` instances and writes security headers to `HttpServletResponse` during response processing. Exact write/commit timing can depend on response wrappers, async/error dispatches, and version details.

The HSTS writer does not need to be invoked inside controllers. It can run even on error/redirect responses that **pass through the security chain**, though you must not assume every 4xx/5xx on the Internet actually reached the app.

```mermaid
flowchart TD
    R["Servlet request"] --> M{"Matches SecurityFilterChain?"}
    M -- No --> OUT["No HeaderWriterFilter from that chain"]
    M -- Yes --> H["HeaderWriterFilter with HstsHeaderWriter"]
    H --> S{"HSTS RequestMatcher matches?\nDefault: request.isSecure()"}
    S -- No --> NO["STS omitted"]
    S -- Yes --> YES["Write STS before response commits"]
    YES --> E["Edge/CDN may keep, add, or strip header"]
    NO --> E
    OUT --> E
    E --> B["Browser sees final HTTPS response"]
```

### 13.1. Losing HSTS Simply by Bypassing the Security Chain

Check these cases:

- `web.ignoring()` makes requests bypass Servlet security filters.
- Multiple `SecurityFilterChain` beans where one chain omits or disables headers.
- `http.securityMatcher(...)` excludes the inspected URL.
- Static assets or error pages served by the container/edge without entering Spring.
- Proxy returns a `502` error before calling the app.
- Another app/server sharing the hostname serves part of the path space.
- CDN/cache refreshes or strips response headers per its own rules.

`permitAll()` still passes through the chain and usually keeps header writers active. `web.ignoring()` is a fundamentally different bypass.

### 13.2. Writing the Header Multiple Times Does Not Increase Security

If Spring Security, a gateway, and a CDN all emit different values:

```http
Strict-Transport-Security: max-age=86400
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

browsers/parsers can interpret duplicates unexpectedly. **Never design policies by stacking two headers.** Pick one owner, check edge inheritance/override settings, and assert final responses carry one consistent policy.

## 14. Reactive Model: No Servlet HstsHeaderWriter

In **Spring WebFlux**, do not use Servlet's `HstsHeaderWriter`. The counterpart class is:

```java
org.springframework.security.web.server.header
    .StrictTransportSecurityServerHttpHeadersWriter
```

It implements `ServerHttpHeadersWriter` and provides:

```java
Mono<Void> writeHttpHeaders(ServerWebExchange exchange)
```

The Javadoc describes its role: **writes `Strict-Transport-Security` if the request is secure**. This writer operates on `ServerWebExchange`/`ServerHttpRequest`, never accessing `HttpServletRequest.isSecure()`.

### 14.1. Reactive APIs to Remember

| Servlet | Reactive WebFlux |
| --- | --- |
| `HstsHeaderWriter` | `StrictTransportSecurityServerHttpHeadersWriter` |
| `HeaderWriter` | `ServerHttpHeadersWriter` |
| `writeHeaders(HttpServletRequest, HttpServletResponse)` | `writeHttpHeaders(ServerWebExchange)` |
| `setMaxAgeInSeconds(long)` | `setMaxAge(Duration)` |
| `setIncludeSubDomains(boolean)` | `setIncludeSubDomains(boolean)` |
| `setPreload(boolean)` | `setPreload(boolean)` |
| `setRequestMatcher(RequestMatcher)` | Do not copy Servlet setter to Reactive; use Reactive APIs/policies |
| `HttpSecurity.headers(...)` | `ServerHttpSecurity.headers(...)` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `MockMvc` | `WebTestClient` |

Both share common defaults per writer Javadocs: **one-year max-age**, **`includeSubDomains` true**, **`preload` false**. Check your actual version/config if headers were customized.

### 14.2. How Are Secure Requests Interpreted in Reactive?

The Reactive security layer inspects the `ServerWebExchange` produced by WebFlux after any forwarding metadata handling. If the browser speaks HTTPS while edge→backend speaks HTTP without trusted forwarding, the exchange reflects an HTTP scheme and the Reactive writer omits STS per its secure condition.

For WebFlux, Spring Framework provides `ForwardedHeaderTransformer` and runtime equivalents to resolve the external scheme once the proxy enforces a trust boundary. Never use Servlet's `ForwardedHeaderFilter` in Reactive.

## 15. WebFlux: Configuring HSTS with ServerHttpSecurity

Java example for Spring Security WebFlux supporting the `headers().hsts(...)` DSL:

```java
import static org.springframework.security.config.Customizer.withDefaults;
import java.time.Duration;

@Configuration
@EnableWebFluxSecurity
class ReactiveBrowserSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .headers(headers -> headers
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofDays(1))
                    .includeSubdomains(false)
                    .preload(false)
                )
            )
            .csrf(withDefaults())
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(withDefaults())
            .build();
    }
}
```

**Capitalization difference:** the WebFlux DSL uses `includeSubdomains(...)` per Reactive Javadoc/docs, whereas Servlet uses `includeSubDomains(...)`. Never copy/paste without checking the exact class and configurer.

One day and no preload are **examples only**. Decide HSTS scope for public hostnames and verify the edge too.

### 15.1. Need Conditional HSTS in Reactive?

`ServerHttpSecurity.HeaderSpec.HstsSpec` exposes `maxAge`/`includeSubdomains`/`preload`. Do not assume it exposes Servlet's `requestMatcher(RequestMatcher)`.

If host/path-based conditions are needed:

1. Prefer **edge virtual host policies** or cleanly separated Reactive security chains.
2. When a custom Reactive header writer is genuinely needed, inspect `ServerWebExchangeDelegatingServerHttpHeadersWriter` with `ServerWebExchangeMatcher` per version; avoid emitting duplicate STS if the default writer stays on.
3. Never build a custom writer that always emits STS over public HTTP.
4. Ensure forwarded schemes are trustworthy and test against real public HTTPS responses.

### 15.2. HSTS Does Not Turn WebFlux into Servlet

Reactive `SecurityWebFilterChain`/`WebSession`/`ReactiveSecurityContextHolder` and `CsrfWebFilter` differ from Servlet `SecurityFilterChain`/`HttpSession`/`SecurityContextHolder`/`CsrfFilter`. Browsers apply the same HSTS policy to a hostname regardless of backend stack, yet **configuration APIs and test tools differ**.

## 16. Why `isSecure` Can Be Wrong in Both Directions

It is not only **false negatives** (public HTTPS seen as backend HTTP). Guard against **false positives** (public HTTP treated as backend HTTPS) as well.

| Outcome | Scenario | Impact |
| --- | --- | --- |
| False negative | TLS-terminating proxy → HTTP backend; no external scheme forwarding/parsing | HSTS writer skips header; HTTPS redirects may loop |
| False positive | Public client sends `X-Forwarded-Proto: https`; backend trusts blindly | App may skip redirects or build wrong absolute URLs/cookies |
| False positive | App/custom matcher `request -> true` on HTTP | HSTS added to HTTP responses yet ignored by browsers |
| Wrong host | Client-controlled `X-Forwarded-Host` | Redirect/host policies exposed to phishing/open redirect |
| Wrong port | Backend port 8080 used as public HTTPS target | `Location` points unexpectedly to `:8443` or `:8080` |
| Secure flag right, header missing | Request bypassed chain or writer disabled | No app HSTS despite right scheme |
| Header present, browser ignores | Header only on HTTP or invalid TLS cert | HTTP scanner reports false PASS while clients lack protection |

**What to measure:** public scheme/host/port, backend scheme/secure flag after trusted forwarding, security chain, final response, and browser state—never a single boolean.

## 17. Which Responses Carry HSTS?

HSTS differs from headers tied solely to HTML documents. Any HTTPS response—JSON, HTML, 3xx, 401, or 403—can teach browsers HSTS if the header is present, TLS is valid, and the browser supports it.

Yet not every status is handled by the application:

| Response | Passes Through Spring Security Writer? | Testing |
| --- | --- | --- |
| `200 GET /account` from app | Yes, if handled by chain | `MockMvc`/`WebTestClient` + public HTTPS |
| `302 Location: /login` from app | Possible, if handled by chain | Identify redirect owner, inspect final response |
| `401/403` generated by app/security chain | Possible | Inspect actual headers and filter chain |
| `404` from handler/container | Depends on dispatch and chain | Probe specific error route; do not assume all 404s behave identically |
| `502` generated by ingress | Does not reach app | Check edge owner |
| `301/308` on HTTP port 80 from edge | Browsers will not learn HSTS over HTTP | Evaluate only redirect here |
| Static resource from CDN | Often bypasses backend | HSTS policy of CDN hostname |
| CDN HTTPS error page | Does not reach app by default | Inspect CDN response header config |

Therefore, when the app owns HSTS, plan how **off-app responses** get the header per operational requirements, or assign ownership to the edge.

## 18. `max-age`, `includeSubDomains`, and `preload` in the Writer

`HstsHeaderWriter` builds headers such as:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

A policy without subdomains:

```http
Strict-Transport-Security: max-age=86400
```

A policy with the `preload` directive after approval:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

These numbers are **illustrative**, not an instruction to enable preload by default. Preload submission also has separate eligibility criteria and enrollment via `hstspreload.org`.

### 18.1. max-age Is Browser Retention Lifetime

- Value is in **seconds**, not milliseconds.
- Browsers can refresh the duration on each valid HTTPS response carrying the policy.
- `max-age=0` instructs clearing the hostname's own dynamic HSTS policy over valid HTTPS.
- Parent `includeSubDomains` can still govern a child hostname after the child sends `max-age=0`.
- Preload list entries do not vanish immediately just because the app switches to `max-age=0`.

### 18.2. includeSubDomains Binds Services Outside Spring Security Too

If `example.com` emits HSTS with `includeSubDomains`, browsers can enforce HTTPS for `api.example.com`, `legacy.example.com`, and `deep.api.example.com` even if operated by different teams.

Because the default writer sets `includeSubDomains = true`, **evaluate this even if you never called the setter**. Assuming "defaults are always safe" can trigger outages if HTTP-only subdomains still exist.

### 18.3. preload Is False by Default

`HstsHeaderWriter.setPreload(false)` omits the `preload` directive. Setting `preload(true)` only prints the word `preload` in the header; by itself it **does not enroll** the domain in browser preload lists.

## 19. Proper Testing Separates Three Facts

"HSTS works" actually consists of three independent layers:

1. **Writer is configured properly:** secure request → class emits STS; insecure request → omitted.
2. **Application/edge delivers the header:** browser receives STS on final HTTPS responses without proxies stripping/overwriting it.
3. **Browser accepts and enforces HSTS:** once learned, HTTP URLs upgrade to HTTPS before hitting the wire.

```mermaid
flowchart LR
    U["Unit: HstsHeaderWriter"] --> I["Integration: SecurityFilterChain/Exchange"]
    I --> E["E2E: Public HTTPS / cert / headers"]
    E --> B["Browser: HSTS store + upgrade"]
```

`MockMvc` proves (1)/(2) **inside the app**, not real TLS. `curl` with TLS validation proves headers on the public HTTPS endpoint, not browser state caching. Only browser tests prove HSTS behavior for that browser/profile.

## 20. Hands-On Unit Testing HstsHeaderWriter Directly

This small test isolates `isSecure()` from routing, proxies, and authentication. With Spring MVC testing utilities, use `MockHttpServletRequest` and `MockHttpServletResponse`.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.writers.HstsHeaderWriter;

class HstsHeaderWriterTest {

    @Test
    void secureRequestGetsHsts() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        writer.setMaxAgeInSeconds(86400);
        writer.setIncludeSubDomains(false);
        writer.setPreload(false);

        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/health");
        request.setSecure(true);

        MockHttpServletResponse response =
            new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .contains("max-age=86400")
            .doesNotContain("includeSubDomains")
            .doesNotContain("preload");
    }

    @Test
    void insecureRequestDoesNotGetHstsByDefault() {
        HstsHeaderWriter writer = new HstsHeaderWriter();
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/health");
        request.setSecure(false);
        MockHttpServletResponse response =
            new MockHttpServletResponse();

        writer.writeHeaders(request, response);

        assertThat(response.getHeader("Strict-Transport-Security"))
            .isNull();
    }
}
```

### 20.1. What Does This Test Prove?

- The writer's default matcher uses the secure flag to decide emission.
- Configured duration/subdomains/preload appear accurately in the header.
- No TLS listener is needed to unit-test the Java class alone.

### 20.2. What Does This Test **Not** Prove?

- Whether browsers establish real HTTPS connections.
- Whether the public certificate is trusted and matches SAN/hostname.
- Whether ingress applies forwarded metadata properly.
- Whether edge-generated 502 responses include HSTS.
- Whether browsers cached HSTS or upgraded HTTP URLs.
- Whether a page enforces CSRF or object authorization properly.

**Caution:** `MockHttpServletRequest.setSecure(true)` is a **simulation**, not evidence of real TLS.

## 21. MockMvc: Testing HSTS Inside the Servlet Security Chain

After unit-testing the writer class, verify the writer is registered properly in `SecurityFilterChain`. Examples assume `MockMvc` wired with Spring Security and a `GET /health` route.

### 21.1. HTTPS Mock Requests Must Include the Header

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;

@Test
void secureHealthResponseContainsHsts() throws Exception {
    mvc.perform(get("/health")
            .secure(true)
            .with(user("alice")))
        .andExpect(header().string(
            "Strict-Transport-Security",
            containsString("max-age=")));
}
```

Wrapped import lines in the snippet **must be joined** onto single-line qualified imports in real projects; the test requires `spring-security-test` and a configured `MockMvc`. If `GET /health` is public, `with(user(...))` can be omitted.

**Evidence:** the test's Spring Security chain writes HSTS when Servlet marks the request secure. It is not yet public TLS evidence.

### 21.2. HTTP Mock Requests Omit HSTS by Default

```java
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;

@Test
void insecureHealthResponseDoesNotContainHsts() throws Exception {
    mvc.perform(get("/health").secure(false))
        .andExpect(header().doesNotExist(
            "Strict-Transport-Security"));
}
```

This test assumes **HTTPS redirect is not enabled in the same chain** or that the request reaches the header writer as tested. When the app uses `redirectToHttps(...)` or rejects HTTP, assert status/`Location` per design and never treat HSTS on HTTP as valid compliance.

Never use `header().exists(...)` on an HTTP test and declare HSTS working; RFC rules forbid browsers from learning HSTS over public HTTP.

### 21.3. Never Use `isSecure()` Alone to Conclude TLS Traversed the Wire

If a test writes:

```java
mvc.perform(get("/health").secure(true))
   .andExpect(header().exists("Strict-Transport-Security"));
```

`secure(true)` **only alters a mocked request property**. A public deployment with a TLS proxy and misconfigured forwarded headers can still omit HSTS. Add tests hitting **the exact public ingress** users traverse.

### 21.4. Testing a Custom HSTS RequestMatcher

For matcher `request.isSecure() && hostname == accounts.example.com`:

| Simulated Request | Expected |
| --- | --- |
| Secure and hostname `accounts.example.com` | STS added |
| Insecure and hostname `accounts.example.com` | No STS |
| Secure and another controlled hostname | No STS from this policy |
| Secure yet client-spoofed `Host` | Edge must reject/normalize upfront; MockMvc does not prove edge trust |
| Request outside chain | App writer not invoked; policy needs another owner or fallback |

**Bottom line:** testing the app matcher and **testing hostname validation at the edge** are two separate tasks.

## 22. WebFlux Unit Test: StrictTransportSecurityServerHttpHeadersWriter

To isolate the Reactive writer, use a mock `ServerWebExchange` and inspect written headers. Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.header
    .StrictTransportSecurityServerHttpHeadersWriter;
import reactor.test.StepVerifier;

class ReactiveHstsWriterTest {

    @Test
    void httpsExchangeGetsHsts() {
        var writer = new StrictTransportSecurityServerHttpHeadersWriter();
        writer.setMaxAge(Duration.ofDays(1));
        writer.setIncludeSubDomains(false);
        writer.setPreload(false);

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("https://api.example.com/health"));

        StepVerifier.create(writer.writeHttpHeaders(exchange))
            .verifyComplete();

        assertThat(exchange.getResponse().getHeaders().getFirst(
            "Strict-Transport-Security"))
            .contains("max-age=86400")
            .doesNotContain("includeSubDomains");
    }

    @Test
    void httpExchangeDoesNotGetHsts() {
        var writer = new StrictTransportSecurityServerHttpHeadersWriter();
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("http://api.example.com/health"));

        StepVerifier.create(writer.writeHttpHeaders(exchange))
            .verifyComplete();

        assertThat(exchange.getResponse().getHeaders().getFirst(
            "Strict-Transport-Security"))
            .isNull();
    }
}
```

As in Servlet, wrapped package imports in the snippet must be **joined onto valid single lines** before compiling; `reactor-test` provides `StepVerifier`. Confirm `ServerHttpHeadersWriter` API and commit behavior against your exact WebFlux test utilities and dependencies.

### 22.1. What Does `Mono<Void>` Mean on the Writer?

In WebFlux, header writing may be scheduled via `beforeCommit` and Reactive steps. `writeHttpHeaders(exchange)` returns `Mono<Void>` to coordinate header emission. Never invoke a Reactive writer in a test while ignoring the publisher and expecting guaranteed execution.

### 22.2. Do Not Abuse `block()` in Pipelines

A unit test can await publisher completion cleanly with `StepVerifier`. Inside Reactive runtime code, never call `block()` arbitrarily on event-loop threads, risking throughput collapse or deadlocks.

### 22.3. Same Browser Result, Different Test APIs

Servlet uses `MockHttpServletRequest.setSecure(true)`; WebFlux uses `MockServerHttpRequest` with an HTTPS URI/scheme. Never copy request mutators or package imports between the two test stacks.

## 23. WebTestClient: Testing HSTS in a WebFlux Chain

With `WebTestClient` wired to the right `ApplicationContext` and `SecurityWebFilterChain`, verify the header on an HTTPS exchange:

```java
@Test
void reactiveSecureEndpointHasHsts() {
    webTestClient.get()
        .uri("https://api.example.com/health")
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
        .exists("Strict-Transport-Security");
}
```

Assumes `GET /health` exists, returns `200`, and no base URL/URI resolver alters the scheme. With `bindToApplicationContext`, the HTTPS scheme may be simulated metadata; with `bindToServer`, it can execute real TLS if the server has HTTPS enabled.

### 23.1. Additional Branches to Cover

- HTTP exchange per active setup: writer omits HSTS if request is non-secure.
- HTTPS exchange matching the right Reactive chain: STS present when app owns policy.
- Exchange matching no security chain: verify fallback or edge ownership.
- HTTPS exchange on 401/403 error responses: inspect headers per filter/handler lifecycle.
- HSTS on **public HTTPS responses via gateway**: never inferred from `WebTestClient` bound-to-app.

### 23.2. Reactive Request Scheme Behind Proxies

When testing external schemes, simulate **real trusted proxy integration** rather than attaching raw `X-Forwarded-Proto` without the filter/transformer. Better yet, run E2E tests proving public attackers cannot spoof forwarding headers.

## 24. Public HTTPS Tests: Measuring Final Responses with curl

The commands below use example hostnames and should run only against authorized test systems. Never pass real passwords, session cookies, or bearer tokens over HTTP.

### 24.1. Check HSTS Over HTTPS

```bash
curl -v -D - -o /dev/null https://api.example.com/health
```

Verify all of the following:

1. **TLS handshake** completes and certificate verification passes.
2. Hostname in the URL matches the certificate/SAN per client validation.
3. Final HTTP response includes `Strict-Transport-Security`.
4. `max-age`/`includeSubDomains`/`preload` values match policy.
5. Response does not contain two conflicting STS headers.
6. Other headers (CSP on HTML, cookies, caching) match the response type.

Never pass `curl -k`/`--insecure` to claim valid TLS. In test environments using a private CA, configure the proper trust root rather than disabling hostname verification.

### 24.2. Check HTTP Redirects and HSTS Limits

```bash
curl -sS -D - -o /dev/null http://api.example.com/health
```

If the public HTTP listener redirects, inspect `3xx Location: https://...`; if it rejects, verify the rejection response/policy. **Never treat HSTS learned from an HTTP response as valid.**

### 24.3. Avoid HEAD-Only False Negatives

`curl -I` sends HEAD, which some endpoints/edges handle differently from GET. When verifying critical paths, use the exact method real users send, such as GET discarding the body to `/dev/null` as shown above.

### 24.4. TLS Client and Certificates

```bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_return_error \
  -verify_hostname api.example.com
```

Flags vary by OpenSSL version and trust store; if unsupported, use a TLS client with full hostname verification. Seeing `CONNECTED` alone does not prove valid chains or hostnames. This tool verifies TLS, not Spring Security's HSTS writer.

### 24.5. Hops to Distinguish

| Measurement | Target Called | Meaning |
| --- | --- | --- |
| HTTP GET to edge :80 | Public HTTP | Redirect/reject policy |
| HTTPS GET to edge :443 | Public HTTPS | TLS + client-visible headers |
| HTTP GET direct to backend :8080 in test network | Internal app | App may see `isSecure=false`; inspect chain |
| HTTPS/mTLS edge→backend if used | Internal TLS | Internal hop protection |
| Public HTTPS in browser | Browser | HSTS acceptance/caching/upgrade |
| HTTP client spoofing forwarding headers | Public edge test | Verifies proxy trust boundary |

If direct backend access is unauthorized, **never expose production ports to the Internet** just to debug; collect metrics/tests inside a controlled internal environment.

## 25. Browser E2E: Verifying HSTS Policy Is Actually Learned

The writer only emits the header; **the browser** stores the policy and upgrades future HTTP URLs. An E2E test requires two states:

- **Fresh profile:** browser holds no dynamic HSTS for the test host and no preload/parent policy applies.
- **Primed profile:** browser has already loaded a valid HTTPS response carrying HSTS.

### 25.1. Prepare a Dedicated Test Hostname

Use e.g. `hsts-lab.example.net` controlled by the team, with a valid HTTPS certificate and a public HTTP listener logging requests. Never test `includeSubDomains`/preload on the production root domain.

Pick a small `max-age` on the test hostname so the policy does not linger long. Ensure the test browser/profile has no prior preload or parent HSTS entry.

### 25.2. Test Sequence

```mermaid
sequenceDiagram
    participant B as Browser test profile
    participant H as HTTP endpoint
    participant T as HTTPS endpoint
    B->>H: GET http://hsts-lab.example.net/health
    H-->>B: 3xx/reject per policy (before HSTS learned)
    B->>T: HTTPS GET /health + validate cert
    T-->>B: STS max-age=300
    Note over B: Browser caches HSTS by hostname
    B->>B: User reopens http URL
    B->>B: Upgrades to https URL before network
    B->>T: HTTPS GET /health
    Note over B,H: No public HTTP request occurs while policy is active
```

Distinguish browser internal upgrades from **server 3xx responses**. Some browser DevTools display "307 Internal Redirect," which does not mean the edge returned an HTTP `307`.

### 25.3. What Must Tests Never Do?

- Never test by submitting real credentials over HTTP before HSTS is learned.
- Never disable certificate verification to make browsers "accept" a site.
- Never use a browser with the test host preloaded to claim a dynamic HSTS writer works.
- Never manually edit browser HSTS state inside a test and report it as server-driven behavior.
- Never treat logout or clearing session cookies as clearing HSTS; they are separate state stores.

## 26. Common Failures Related to HSTS Writers

| Symptom | Possible Cause | Exact Diagnosis | Fix Direction |
| --- | --- | --- | --- |
| Local HTTP lacks HSTS | `request.isSecure=false` | Mock writer/HTTP connection | **Expected default**; test over HTTPS instead of forcing STS onto HTTP |
| Public HTTPS lacks HSTS | TLS termination, backend HTTP | Compare public TLS and backend scheme | Edge owner or trusted forwarding |
| HSTS on API yet missing on static page | Static bypasses security chain / CDN | Compare responses by path and owner | Unify policy per hostname |
| HSTS missing on 502 | CDN/WAF creates response without app | Headers at edge | Configure edge to emit HSTS on errors |
| HTTPS redirect loop | App sees only internal HTTP | Trace `Location` and forwarded scheme | Pick redirect owner / trusted forwarding |
| HSTS appears on HTTP too | Matcher forced always-true or edge adds header | Inspect writer source / ingress | Remove RFC-violating config; browsers ignore HSTS on HTTP |
| Two HSTS values present | Both app and gateway write it | Inspect raw response headers | Single owner / unified policy |
| Writer skips `/health` | Route in another chain / `web.ignoring` | Test chain matching | Align routes/fallback/edge |
| `permitAll` route lacks HSTS | Likely scheme/matcher, not permitAll | Check `isSecure` and chain | Fix the right layer |
| HSTS present on only one node | Config/runtime/proxy drift across replicas | Probe nodes in appropriate test | Sync configs/rollout |
| HTTPS lacks HSTS even with `isSecure=true` | Headers disabled or response bypass | Trace chain/filters | Restore HSTS writer or edge owner |
| Header seen by HTTP scanner yet browser forgets | Browser ignores HSTS on HTTP | Use HTTPS with TLS validation | Emit over HTTPS |
| HSTS right yet browser still sends HTTP | Profile unprimed/expired/different host | Check browser state/hostname | Isolate policy/URL; do not infer from curl |
| Enabling HSTS triggers subdomain cert errors | Parent `includeSubDomains` hits child | Inspect parent policy and child TLS | Restore TLS, deliberate rollout/rollback |
| App generates HTTP absolute links | Wrong forwarded scheme | Trace URLs and request metadata | Trusted forwarding / canonical origin |
| Spoofed `X-Forwarded-Proto` changes outcome | Proxy fails to reset headers | Public spoofing test + backend ACL | Edge overwrite, backend ACL |
| HSTS does not stop CSRF | Different mechanisms | Tokenless POST and side-effect test | Keep CSRF |
| SPA CORS fails despite HSTS | Separate CORS/preflight/credentials policies | Browser Network tab | Fix allowlist / HTTPS API URL |
| CSP still allows XSS despite HSTS | HSTS does not control scripts | HTML + CSP/encoding test | Fix XSS / CSP |
| Data still readable after logout | Session invalidation/caching bug | Replay old session cookie | Fix session/store/cache |
| Encoded path bypasses permissions | Firewall/authorization gap | Test URL and owner/tenant | Fix firewall/matcher/service policy |

### 26.1. Shortest Investigation Path for Missing HSTS

1. Is the public browser **actually connecting over valid HTTPS TLS**?
2. Does the public response include STS? Are there duplicates?
3. Did the request enter a Spring Security chain containing the writer?
4. What is `HttpServletRequest.isSecure()` or the Reactive exchange scheme **after trusted forwarding**?
5. Was the writer disabled, overridden, or given a broken custom matcher?
6. Does the edge or app own HSTS; did a CDN/WAF alter headers?
7. Is the observed response app-emitted or an edge-generated error?
8. Does the browser match the hostname/profile and accept the policy?
9. After fixing, retest HTTP/HTTPS and session/CSRF/authz to prevent regressions.

## 27. End-to-End Test Matrix and Security Invariants

Named invariants:

- **INV-H1:** Browsers learn HSTS only from valid HTTPS.
- **INV-H2:** The STS header is emitted per policy for the public hostname by the right response owner.
- **INV-H3:** Once cached by the browser, HTTP URLs for that hostname upgrade to HTTPS before hitting the network.
- **INV-H4:** Public clients cannot spoof trusted external schemes or hosts.
- **INV-H5:** HSTS never breaks child services or login/session flows unexpectedly.
- **INV-H6:** Authentication, CSRF, CORS, CSP, and object permissions continue operating independently.

| Test ID | Layer | Input | Expected Evidence |
| --- | --- | --- | --- |
| HSTS-W01 | Unit Servlet | `setSecure(true)` | Writer adds STS with expected duration |
| HSTS-W02 | Unit Servlet | `setSecure(false)` | Default writer omits STS |
| HSTS-W03 | Unit Servlet | Custom matcher right host, secure | Matches properly, omits STS for HTTP |
| HSTS-W04 | Unit Servlet | maxAge/includeSubDomains/preload | Header reflects config, not confused with defaults |
| HSTS-W05 | Unit Reactive | Mock HTTPS exchange | Reactive writer adds STS |
| HSTS-W06 | Unit Reactive | Mock HTTP exchange | Reactive writer omits STS |
| HSTS-I01 | Servlet integration | HTTPS GET via chain with writer | HSTS present |
| HSTS-I02 | Servlet integration | `permitAll` route | Header still present when secure + in chain |
| HSTS-I03 | Servlet integration | `web.ignoring` route | Not covered by writer by default |
| HSTS-I04 | Reactive integration | HTTPS exchange via chain | STS matches Reactive config |
| HSTS-P01 | Public HTTPS | GET `/health` with valid TLS certificate | Final response carries HSTS |
| HSTS-P02 | Public HTTP | GET `/health` with no secrets | Redirects/rejects per policy; HTTP header not treated as HSTS |
| HSTS-P03 | Trusted proxy | External HTTPS → internal HTTP | HSTS preserved, no redirect loop |
| HSTS-P04 | Proxy spoof | Public HTTP with forged `X-Forwarded-Proto` | App/edge does not treat it as HTTPS |
| HSTS-P05 | Host spoof | Forged `X-Forwarded-Host` | No open redirect or foreign-host policy |
| HSTS-P06 | Edge-generated 502 | HTTPS error response | Valid HSTS when edge is owner |
| HSTS-P07 | Multiple chains/replicas | HTML/API/static/errors | Header consistent with public hostname |
| HSTS-P08 | Header duplication | Edge + app config | No conflicting multiple policies |
| HSTS-B01 | Fresh browser | HTTPS response teaches HSTS | Browser accepts and caches it |
| HSTS-B02 | Primed browser | HTTP URL re-entered | Upgraded to HTTPS before network |
| HSTS-B03 | Browser with parent `includeSubDomains` | Child host | HTTPS enforced across intended scope |
| HSTS-B04 | Browser `max-age=0` | HTTPS policy update | Host dynamic policy cleared absent parent/preload |
| HSTS-B05 | Browser loads HTTPS HTML | Scripts/assets/APIs | No HTTP mixed active content |
| HSTS-A01 | Cookie POST missing CSRF | HTTPS API | 403/rejected, data unchanged |
| HSTS-A02 | Cross-tenant user | HTTPS GET resource A | Unauthorized object read blocked |
| HSTS-A03 | Logout | Replay old cookie | Cannot access invalidated session |
| HSTS-A04 | Cross-origin browser SPA | CORS preflight | Accurate allowlist/credentials on HTTPS API |
| HSTS-A05 | HTML document | CSP policy | Untrusted XSS/scripts blocked |
| HSTS-A06 | Weird encoded URL | HTTP firewall | Authz cannot be bypassed even over HTTPS |

Every PASS entry requires **observed evidence**. Rows represent a **test plan**, not an already-executed report.

## 28. HSTS and Authentication/Session/CSRF: Separating Failures That All Return 403

A cookie-session app may show:

- HTTP GET redirects to HTTPS properly.
- HTTPS GET receives HSTS properly.
- Login/approve POST still returns `403`.
- After logout, UI navigates to login yet old cookies remain.

The HSTS writer does not govern those behaviors.

### 28.1. CSRF

Cookie-session unsafe requests normally require CSRF tokens. Both Servlet `CsrfFilter` and Reactive `CsrfWebFilter` validate tokens independently. Having HSTS on responses never proves a POST was intentionally triggered by the user.

To prove CSRF protection: pick a user **who holds business permissions**, send a POST **missing or with an invalid token**, and assert rejection **plus unchanged database state**. Sending a valid token without permissions must still be rejected by authorization.

### 28.2. Session Cookies

```http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is an illustrative cookie. Verify `Secure`/`HttpOnly`/`SameSite` at the cookie-issuing component, Domain/Path, lifetime, and logout invalidation. HSTS stays in the browser **after logout** because it is a hostname policy, not a session cookie.

### 28.3. Authorization

A GET over HTTPS with HSTS still requires checking `ROLE_USER`, tenant/owner/ACL in the service. HTTP firewalls block certain unusual URL encodings, yet know nothing about which order a user owns. Never relax object checks because transport is secure.

## 29. HSTS, CORS, CSP, and Caching Behind a CDN

With a SPA:

- HTML from `https://portal.example.com`.
- JSON API from `https://api.example.com`.
- CDN serves HTML/static assets.
- Spring Security Servlet/WebFlux protects the API.

**The API's HSTS does not automatically become portal's policy** unless a parent policy with `includeSubDomains` spans both hosts. Conversely, CSP on a JSON API does not automatically protect SPA HTML served by a CDN.

| Policy | Where Set and Who Enforces? |
| --- | --- |
| HSTS | Hostname's HTTPS response from edge/app; browser caches by host |
| CSP | HTML document response and relevant contexts; browser restricts scripts/frames |
| CORS | API/edge returns origin/method/header allowlists; browser gates JS response reads |
| CSRF | Spring Security/app validates unsafe requests carrying ambient credentials |
| `Cache-Control` | App/edge/CDN controls response storage and reuse, especially for personal data |
| `X-Content-Type-Options` | Response header and browser MIME handling |
| `Secure` cookie | Component emitting `Set-Cookie`; enforced by browser |
| Object authorization | Service decides based on principal, tenant, ACL |

### 29.1. Do Not "Fix CORS" by Disabling HSTS

A CORS preflight is a browser `OPTIONS` request with `Origin` and `Access-Control-Request-*`, normally carrying no cookies. If the frontend calls an HTTP API from HTTPS HTML, the browser can block mixed content/preflights before seeing a redirect. Fix it by using the **direct HTTPS API base URL**, configuring CORS on the right origin, and preserving CSRF.

### 29.2. CDN Caching Can Leak Data Despite Great TLS/HSTS

TLS and HSTS cannot prevent a CDN from serving Alice's private JSON to Bob if cache keys or cache policies are wrong. For sensitive resources, set `Cache-Control` strictly and verify with two distinct accounts behind the CDN.

## 30. Case Study: One System, Two Kinds of "HSTS Not Working"

### 30.1. Architecture

- `https://shop.example.com`: SPA HTML served by a CDN.
- `https://api.example.com`: Spring Security Servlet API.
- `https://events.example.com`: WebFlux/SSE API.
- Ingress terminates TLS; upstream speaks internal HTTP.
- Spring Security apps use default headers on both services.
- A few static files and 502 error pages are served directly by the CDN.

### 30.2. Symptoms

1. `curl https://api.example.com/health` shows no HSTS.
2. `events.example.com` JSON HTTPS responses do include HSTS.
3. Local HTTP `localhost:8080` shows no STS.
4. A browser that knows HSTS for `shop.example.com` opens HTTP URLs as HTTPS automatically.
5. A 502 response on `api.example.com` lacks HSTS.
6. A public request sending `X-Forwarded-Proto: https` alters the scheme recorded by an app.
7. Static assets from the CDN lack HSTS even though the API has it.
8. Team assumes CSRF can be disabled because the API uses HTTPS.
9. After logout, the browser still "forces HTTPS," which the team mistakes for "session not cleared."
10. Host `legacy.example.com` gets forced onto HTTPS because the parent domain sets `includeSubDomains`.

### 30.3. Decoding Each Signal

| Symptom | Right-Layer Hypothesis | Distinguishing Test |
| --- | --- | --- |
| Servlet API missing STS | Backend `isSecure=false`, writer disabled, or chain mismatch | App secure flag/chain + public response |
| WebFlux API has STS | Reactive scheme accurate or edge adds header | Compare internal/public responses, owner |
| Local HTTP lacks STS | Expected writer default | Unit secure/insecure tests |
| Browser auto-upgrades URL | Browser cached HSTS or preloaded | Browser state vs. edge HTTP request logs |
| 502 missing STS | Response generated by edge | HTTPS 502 response test at edge |
| Forwarded header alters scheme | Edge failed to strip / broken trust | Public spoofing test + backend ACL |
| Static path lacks STS | CDN-served or bypassed chain | CDN config, not controller |
| Still vulnerable to CSRF over HTTPS | TLS does not verify POST intent | Token/tokenless + DB assertions |
| Logout keeps forcing HTTPS | HSTS store is not a session | Cookie replay vs. browser HSTS state |
| Legacy forced onto HTTPS | Parent `includeSubDomains` | Audit parent policy and child TLS |

### 30.4. Ownership-Based Remediation Plan

**Step 1 — Pick the HSTS owner per hostname:** when a CDN/ingress owns public TLS and multiple routes/error pages, the edge is usually the most consistent owner. Spring Security APIs can disable HSTS individually once the edge emits the policy cleanly.

**Step 2 — Restore the trust boundary:** edge overwrites forwarded scheme/host, backend accepts only trusted traffic; never set custom `requestMatcher(request -> true)`.

**Step 3 — Audit Servlet/Reactive security chains:** `permitAll` differs from `web.ignoring`; Reactive HSTS writers differ from Servlet. Keep all critical routes wired into stack-appropriate authn/authorization/CSRF.

**Step 4 — Fix parent HSTS rollout:** never enable `includeSubDomains` while child hosts lack valid TLS. If browsers already learned it, restore TLS and evaluate policy lifetime/rollback rather than merely changing one header.

**Step 5 — Run the regression suite:** public HTTPS headers/TLS, HTTP redirect/reject, browser HSTS store, cookies, CSRF, CORS, CSP, object authorization, and caching.

## 31. Hands-On Exercises

### Exercise 1 — Predict Writer Behavior

A default `HstsHeaderWriter` receives two requests:

- Request A: `request.isSecure() = true`.
- Request B: `request.isSecure() = false`.

Predict whether `Strict-Transport-Security` is emitted and state default values for duration, subdomains, and preload.

**Hint:** A can receive STS; B cannot, assuming both pass through the chain/writer. Defaults are one year, `includeSubDomains` true, and `preload` false per Javadoc.

### Exercise 2 — Reverse Proxy TLS Termination

Browser `https://api.example.com` → HTTPS ingress → HTTP 8080 backend. App emits no HSTS. Propose two architectural fixes, pointing out where to verify trust and error pages.

**Hint:** Edge owns HSTS, or backend receives a trusted external scheme; never set `requestMatcher` always true.

### Exercise 3 — Write a RequestMatcher Without Dropping the Secure Check

An app serving multiple virtual hosts must emit HSTS only for `accounts.example.com`. Write an `HstsConfig.requestMatcher` ensuring the request is secure **and** the hostname is allowlisted after ingress validates `Host`/forwarded metadata. Test secure/insecure, matching/non-matching hostnames, and spoofing.

### Exercise 4 — Distinguish Three Matchers

Explain the differences among:

```java
http.securityMatcher("/api/**");

hsts.requestMatcher(request -> request.isSecure());

auth.requestMatchers("/api/private/**").authenticated();
```

Which selects the chain, which gates header emission, and which enforces authorization? What happens to routes matching no chain?

### Exercise 5 — HTTP Headers on 403

An HTTPS POST missing CSRF returns 403. Should HSTS appear on this response? If desired, which conditions must hold?

**Hint:** Browsers can learn HSTS from HTTPS error responses, provided the response actually traverses the writer/owner. CSRF rejection is the **right security outcome** and does not block STS if infrastructure emits the header.

### Exercise 6 — Test Lacking Evidence

A team reports "HSTS PASS" solely from:

```java
mvc.perform(get("/health").secure(true))
   .andExpect(header().exists("Strict-Transport-Security"));
```

List at least five things left unproven.

**Suggested answer:** TLS certificates, public HTTPS endpoint, proxy forwarding, CDN error pages, browser HSTS state, subdomain scope, HSTS preload, and sessions/CSRF.

### Exercise 7 — Reactive vs. Servlet

Name the writer class and configuration method for:

1. Servlet Spring Security 6.5.
2. Modern Reactive WebFlux Spring Security.

Explain why `HstsHeaderWriter` cannot be used inside `SecurityWebFilterChain`, nor `ServletRequest.isSecure()` inside a Reactor pipeline.

### Exercise 8 — Parent HSTS and Rollback

`example.com` sets one-year `includeSubDomains`; `legacy.example.com` only supports HTTP. Why is sending `max-age=0` on `legacy` alone insufficient? What must be done first?

**Answer hint:** browsers remain bound by the parent policy. Restore HTTPS/certificates on `legacy`, review parent policy/preload and hostname rollback plans—never ask users to bypass TLS validation.

## 32. Pre-Deployment Review Checklist

- [ ] One clear HSTS owner per public hostname.
- [ ] Identified who terminates TLS on every hop.
- [ ] HTTPS listeners/certificates pass TLS validation for public hostnames.
- [ ] `HstsHeaderWriter` is never treated as a replacement for HTTPS listeners or redirects.
- [ ] Understand Servlet `HstsHeaderWriter` relies on `request.isSecure()` by default.
- [ ] Never force HSTS onto public HTTP via `requestMatcher(request -> true)`.
- [ ] Understood defaults (one year max-age, includeSubDomains true, preload false) per writer Javadoc.
- [ ] `max-age`, subdomain scope, and preload have hostname-level approval.
- [ ] Inventoried child hosts before enabling `includeSubDomains` on a parent.
- [ ] Never treat adding the `preload` directive as being enrolled on preload lists.
- [ ] Rollback plan accounts for browser caching, parent policies, preload, and certificate renewal.
- [ ] Servlet uses `HttpSecurity.headers().httpStrictTransportSecurity(...)` or a suitable writer.
- [ ] WebFlux uses `ServerHttpSecurity.headers().hsts(...)`/Reactive writer, never Servlet classes.
- [ ] Security chains have accurate matchers/headers; distinguished `permitAll` from `web.ignoring`.
- [ ] Any custom `RequestMatcher` retains the secure check and trusted hostname constraints.
- [ ] Edge strips/overwrites client forwarded headers; backend is not exposed publicly out of policy.
- [ ] External scheme/host/port are restored cleanly across TLS termination if the app owns HSTS.
- [ ] No HTTPS redirect loops or wrong port/hostname in `Location` behind proxies.
- [ ] App and edge do not emit conflicting STS policies simultaneously.
- [ ] Final public HTTPS responses carry STS, including error pages per policy owner.
- [ ] HTTP responses are never treated as sources for browsers to learn HSTS.
- [ ] Browser tests include both policy-naive and policy-primed profiles.
- [ ] Unit tests cover Servlet secure true/false and Reactive HTTPS/HTTP exchanges.
- [ ] Integration tests in `MockMvc`/`WebTestClient` assert headers on real chains.
- [ ] Internal network data/sessions protected per threat model without assuming end-to-end TLS.
- [ ] `Secure`/`HttpOnly`/`SameSite` cookies and logout invalidation are tested.
- [ ] CSRF is never disabled to fix HSTS/redirects; rejected POSTs verify no side effects.
- [ ] CORS, CSP, caching, HTTP firewall, and object authorization have dedicated negative tests.
- [ ] Debug logs never expose session IDs, access tokens, CSRF tokens, passwords, or private keys.
- [ ] Reports separate **configuration**, **observed headers**, **TLS validation**, and **browser behavior**, never marking PASS without running tests.

## 33. Self-Assessment Questions

**1. Does `HstsHeaderWriter` initiate an HTTPS handshake itself?**  
No. It is a Servlet HTTP response header writer, not a TLS engine.

**2. What is the default condition for the Servlet writer to emit HSTS?**  
`ServletRequest.isSecure() == true`, provided the response passes through the chain/writer.

**3. Why might a backend see `isSecure() == false` when the browser already uses HTTPS?**  
TLS terminates at the reverse proxy, the backend receives internal HTTP, and the external scheme has not been restored via trusted forwarding.

**4. Does enabling `server.forward-headers-strategy=framework` automatically make headers trustworthy?**  
No. The edge must sanitize/overwrite forwarded metadata, and the backend must accept connections only from trusted proxies.

**5. Should you use `requestMatcher(request -> true)` to force HSTS?**  
No. It can emit STS onto public HTTP responses, violating HSTS rules and skewing test results.

**6. What is the default `preload` value on `HstsHeaderWriter`?**  
`false` per class Javadoc; the preload directive is an explicit decision and preload enrollment requires a separate submission process.

**7. What impact does the default `includeSubDomains` have?**  
It can enforce HTTPS across subdomains once browsers learn the parent policy; inventory child hosts before rollout.

**8. Why do `permitAll` and `web.ignoring` behave differently with HSTS?**  
`permitAll` lets requests traverse the chain without requiring auth, whereas `ignoring` bypasses Spring Security filters altogether and can lose app-emitted headers.

**9. Does WebFlux use `HstsHeaderWriter`?**  
No. Reactive uses `StrictTransportSecurityServerHttpHeadersWriter` and `ServerHttpSecurity.headers(...).hsts(...)`.

**10. Can `MockMvc` with `secure(true)` prove the public certificate is valid?**  
No. The mock secure flag performs no TLS or hostname verification.

**11. Is a `502` lacking HSTS a bug in the Spring Security writer?**  
Not necessarily. If the edge generated the 502 directly, the app writer never ran. Check HSTS ownership at the edge.

**12. Can browsers learn HSTS from an HTTP 301 response?**  
No. Browsers accept STS only over valid HTTPS.

**13. Once a browser knows HSTS, why might no HTTP 3xx appear?**  
The browser upgrades the URL before hitting the network; internal upgrades differ from server redirects.

**14. Do `Secure` cookies and HSTS replace one another?**  
No. `Secure` restricts cookie transmission; HSTS governs hostname transport policy for navigations/requests.

**15. With HSTS active, can an HTTPS POST missing a CSRF token be accepted?**  
Not because of HSTS. CSRF tokens and authorization must still be checked per threat model.

**16. Why can HSTS on a single URL affect the whole hostname?**  
Browsers store the policy by hostname, not by the path where the writer emitted the header.

**17. Is it safe to use `X-Forwarded-Proto: https` from a client-created request instead of `isSecure()`?**  
No. You must verify the proxy trust boundary and rely on schemes set by trusted infrastructure.

**18. In what order should HSTS be verified?**  
Valid public TLS → request metadata/chain → header on final response → browser acceptance and upgrade; while maintaining CSRF/CORS/CSP/session/authz tests.

## 34. Version-Indexed References and Lookup

The official sources below help verify Java API signatures and real secure conditions. Examples in this lesson are educational and have not been compiled against a specific project; verify dependencies and integration tests before applying.

### 34.1. Spring Security Servlet

- [HstsHeaderWriter Javadoc — Spring Security](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/header/writers/HstsHeaderWriter.html) — `isSecure()` default matcher, max-age, includeSubDomains, preload, `setRequestMatcher`.
- [HeadersConfigurer.HstsConfig Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/HeadersConfigurer.HstsConfig.html) — `requestMatcher`, `maxAgeInSeconds`, `includeSubDomains`, `preload`, and `disable`.
- [Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html) — HSTS alongside other security headers.
- [Servlet SecurityFilterChain architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html) — `HeaderWriterFilter`/chain matching.
- [Servlet HTTPS redirect](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html) — redirects vs. HSTS.
- [Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
- [Servlet HTTP firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html).
- [Servlet MockMvc testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html).

### 34.2. Spring Security Reactive

- [StrictTransportSecurityServerHttpHeadersWriter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/StrictTransportSecurityServerHttpHeadersWriter.html) — Reactive writer emitting only when secure.
- [WebFlux HeaderSpec.HstsSpec Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.HeaderSpec.HstsSpec.html).
- [Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — `hsts(...maxAge(Duration)...)`.
- [Reactive architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html).
- [Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html).
- [Reactive HTTP firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html).
- [Reactive WebTestClient testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html).

### 34.3. RFCs, Browsers, and Proxies

- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797) — per-hostname HSTS policy, HTTPS requirement, and directives.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security) — browser HSTS storage/upgrade.
- [HSTS Preload List Submission](https://hstspreload.org/) — preload/rollback requirements.
- [Spring Framework — Servlet Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Spring Framework — Reactive Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers).
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html).
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie).
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy).

**Conclusion:** `HstsHeaderWriter` is a **conditional Servlet header writer** that by default adds `Strict-Transport-Security` only when **`request.isSecure()` returns `true`**; in **WebFlux**, `StrictTransportSecurityServerHttpHeadersWriter` fills the same role on **secure `ServerWebExchange` instances**. The real production question is not merely "is the HSTS bean enabled?", but **who owns TLS, whether the app sees the trusted external scheme accurately, whether requests traverse the chain/header writer, whether the edge preserves the header on final HTTPS responses, and whether browsers actually cache the policy**. Answering all of those with unit, integration, and browser/E2E tests delivers an evidence-backed HSTS layer while preserving CSRF, CORS, CSP, firewalls, sessions, and object authorization.
