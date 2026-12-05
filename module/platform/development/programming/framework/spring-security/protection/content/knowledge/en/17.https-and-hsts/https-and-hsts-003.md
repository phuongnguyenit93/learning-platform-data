# redirectToHttps and Corresponding APIs Across Version Lines

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. This lesson focuses on **HTTP-to-HTTPS redirect APIs across Spring Security versions**, contrasting **Servlet (Spring MVC)** with **Reactive WebFlux**, migrating between DSLs, reverse proxy configuration, and safe testing.

## 1. Why Can One API Name Cause Security Bugs During an Upgrade?

A development team maintains three services:

- `billing-mvc` runs Spring Security **5.8** and uses `HttpSecurity.requiresChannel(...)`.
- `orders-mvc` was upgraded to **6.5** and is being advised to switch to `HttpSecurity.redirectToHttps(...)`.
- `event-webflux` uses Spring Security **7.x**, still calls `ServerHttpSecurity.redirectToHttps(...)`, but no longer has the no-arg chaining style of older code.

If someone just searches for "enable HTTPS in Spring Security" and copies a random DSL snippet, the team can run into three distinct outcomes:

1. **Fails to compile:** Servlet's `redirectToHttps(Customizer)` method does not exist in older versions.
2. **Produces deprecation warnings or removed APIs:** old `requiresChannel` or parameterless `redirectToHttps()` code no longer fits the migration path.
3. **Compiles and runs, yet behaves wrongly in deployment:** a backend behind a TLS proxy treats every request as HTTP and causes a redirect loop, or redirects to the wrong port/host.

The core issue is that **API + version + stack + topology** must all be determined together.

### Learning Objectives

After this lesson, learners will be able to:

- Pick the right `requiresChannel` or `redirectToHttps` across **Servlet 5.x/6.0–6.4/6.5+/7.x** and the right `redirectToHttps` overload for **WebFlux**.
- Understand why identically named APIs on `HttpSecurity` and `ServerHttpSecurity` do not share the same configurers, matchers, or filters.
- Distinguish **source-code configuration changes** from **runtime behavior changes** when traversing TLS termination, forwarded headers, and multiple security chains.
- Migrate legacy Java DSL to modern tested configurations; recognize legacy XML and redirect URI changes that must not be confused with HTTPS upgrades.
- Test HTTP/HTTPS requests, non-standard ports, unsafe methods, HSTS, CORS, CSRF, session cookies, and edge-generated responses.
- Write an upgrade plan with clear acceptance criteria, avoiding "fixing" redirect loops by disabling protection system-wide.

## 2. Setting the Exact Boundary: Spring Security Redirects, It Does Not Create TLS

An HTTP→HTTPS redirect is an **HTTP response** instructing the client to send a **new request** to an HTTPS URL. Example:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/orders/42
```

This mechanism is distinct from:

- **TLS handshake:** performed by the HTTP server/container, reactive runtime, or reverse proxy and the client.
- **HTTPS listener:** ports and certificates must be configured on the server or edge.
- **HSTS:** a response policy telling the browser to remember and prefer HTTPS on future visits.
- **Authentication/authorization:** Spring Security decides whether a principal may access functionality and resources.
- **CSRF:** Spring Security validates state-changing requests relying on cookies/sessions.
- **CORS/CSP:** policies enforced by the browser across origins or when rendering HTML.

A single line `redirectToHttps(withDefaults())` does not provision TLS certificates, open port 443, retroactively make an already-sent HTTP request carrying a password safe, or protect the proxy→backend connection.

### 2.1. Sequence of a Redirected Request

```mermaid
sequenceDiagram
    participant C as Browser/Client
    participant H as HTTP endpoint :80
    participant T as HTTPS endpoint :443
    participant S as Spring Security
    C->>H: GET http://app.example.com/orders/42
    H-->>C: 3xx + Location: https://app.example.com/orders/42
    C->>T: TLS handshake; verify certificate
    C->>T: GET /orders/42 over HTTPS
    T->>S: Received request
    S-->>C: Authentication/authorization and response
```

In practice, the HTTP endpoint may sit at the edge or on Spring Boot; the TLS endpoint may also be the edge. **Each hop has a different owner**, even when the Spring Security code running on the backend stays identical.

## 3. Version-Line API Matrix — The First Table to Check

This **matrix is derived from Spring Security Javadoc and migration guides**, not guessed from a Spring Boot starter version. Always consult the Javadoc for your pinned version.

| Spring Security Line | Servlet: `HttpSecurity` | Reactive: `ServerHttpSecurity` | Migration Notes |
| --- | --- | --- | --- |
| **5.x**, e.g. 5.8 | Uses `requiresChannel(channel -> channel.anyRequest().requiresSecure())`; new Servlet `redirectToHttps(Customizer)` does not exist yet | Has legacy-style `redirectToHttps()`; late 5.x releases also have `redirectToHttps(Customizer)` | Do not copy Servlet 6.5+ config into Servlet 5.x |
| **6.0–6.4** | Still uses `requiresChannel(Customizer)`; the new Servlet `redirectToHttps` API **is not yet present** in 6.4 | `redirectToHttps(Customizer)` available; no-arg `redirectToHttps()` deprecated since 6.1 | Prefer lambda/`Customizer` over `.and()` chaining |
| **6.5** | **Adds** `redirectToHttps(Customizer<HttpsRedirectConfigurer>)`, backed by `HttpsRedirectFilter`; `requiresChannel(Customizer)` deprecated in favor of the new API | `redirectToHttps(Customizer<ServerHttpSecurity.HttpsRedirectSpec>)`; no-arg overload remains deprecated | Prepare migration before 7.x; do not confuse Servlet and Reactive configurers |
| **7.x** | `redirectToHttps(Customizer)` is the choice for new code; `requiresChannel(Customizer)` may still exist in some 7.x releases as deprecated — check specific release Javadoc | Use `redirectToHttps(Customizer)`; do not rely on the no-arg `redirectToHttps()` scheduled for removal | Also review request matcher and other redirect URI changes |
| **Future versions** | **Do not guess** signatures, defaults, or returned status codes | **Do not guess** signatures, defaults, or returned status codes | Read Javadoc for the running artifact and test real HTTP responses |

**Two milestones worth remembering:**

- Servlet's `HttpsRedirectConfigurer` states `Since: 6.5`. Thus a Servlet 6.4 project cannot call this API just because it is in `HttpSecurity`.
- WebFlux's `ServerHttpSecurity.HttpsRedirectSpec` states `Since: 5.1`. Having `redirectToHttps` earlier in WebFlux **does not mean** Servlet had it in 5.x.

### 3.1. Do Not Claim "Spring Security 7 Removed Every requiresChannel"

Spring Security 7.x Javadoc may still show `requiresChannel(Customizer)` as deprecated, pointing users to `redirectToHttps(Customizer)`. The accurate statement is that **new configurations should not depend on deprecated APIs**, rather than assuming every 7.x release immediately deleted the method.

Removal timelines also differ between **no-arg overloads** and **`Customizer` overloads**. Learners should check exact **signatures** and **annotations** instead of relying on a single keyword in a blog post.

### 3.2. A Boot Version Line Is Not Enough to Pick a Snippet

Spring Boot manages a common dependency set, yet an application can override the Spring Security version or run multiple runtimes/deployments. Before changing APIs, verify the **actual resolved versions of `spring-security-config` and `spring-security-web`** in that service along with its Servlet/WebFlux stack.

Never substitute "Boot version X means API Y definitely exists" for verifying dependency resolution. Only run compile tests when assigned implementation inside a project; this lesson focuses on guidance and makes no claim of having built a specific project.

## 4. API Selection Decision Tree

```mermaid
flowchart TD
    A["Which stack handles HTTP in this service?"] --> B{"Servlet / Spring MVC?"}
    B -- Yes --> V{"Spring Security Servlet >= 6.5?"}
    V -- No --> OLD["HttpSecurity.requiresChannel(...)\n(Legacy DSL, verify version)"]
    V -- Yes --> NEW["HttpSecurity.redirectToHttps(Customizer)\n(Servlet HttpsRedirectConfigurer)"]
    B -- No --> R{"Reactive WebFlux?"}
    R -- Yes --> REACTIVE["ServerHttpSecurity.redirectToHttps(Customizer)\n(Reactive HttpsRedirectSpec)"]
    R -- No --> OTHER["Identify actual runtime/gateway,\ndo not force a Spring Security API"]
    OLD --> P["Finalize redirect owner and topology"]
    NEW --> P
    REACTIVE --> P
    P --> Q["Verify HTTPS listener/cert and proxy trust"]
    Q --> T["Test HTTP/HTTPS, Location, HSTS,\nCSRF, CORS, cookies, no loop"]
```

**Safety checkpoint:** the right API with the **wrong redirect owner** can still cause a redirect loop. Start with topology, not copy/paste configuration.

## 5. 5.x and Servlet 6.0–6.4: requiresChannel

In most Spring Security Servlet 5.x and 6.0–6.4 documentation, the standard way to require HTTPS is **channel security**:

```java
@Configuration
@EnableWebSecurity
class LegacyServletHttpsConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .requiresChannel(channel -> channel
                .anyRequest().requiresSecure()
            )
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

This is a **Servlet** configuration using `HttpSecurity`. Assembled snippets need proper Java imports and user store/identity configuration. In older Spring Security 5.x code, `WebSecurityConfigurerAdapter` and `.and()` chaining were common; there is no reason to preserve that style when supported `SecurityFilterChain` beans are available.

### 5.1. What Does requiresChannel Control?

`requiresChannel` relates to `ChannelSecurityConfigurer` and the secure-channel requirement mechanism. For requests within policy scope, those considered insecure HTTP can be redirected to the corresponding HTTPS address.

```java
.requiresChannel(channel -> channel
    .anyRequest().requiresSecure()
)
```

This **does not** provision an HTTPS connector or certificate on its own.

### 5.2. Be Careful When Requiring HTTPS Only on Selected URLs

Some legacy codebases protect `/login/**` while allowing other paths over HTTP. With session cookies, private data, JS assets, or secondary routes, that pattern easily leaks sessions and data.

The default mindset for modern applications is that **all HTTP-facing content should be served over HTTPS**. If local development uses HTTP, isolate policy by environment/ingress with explicit conditions rather than accidentally leaving part of a production site open over HTTP.

### 5.3. Which APIs Are Deprecated?

In **6.1+**, many **no-argument** DSL configuration methods were deprecated in favor of `Customizer` forms. Separately, `requiresChannel(Customizer)` was also deprecated in **6.5** because `redirectToHttps(Customizer)` supersedes it.

Thus, **the two recommendations do not conflict**:

- For Servlet 6.4 and earlier: `requiresChannel(Customizer)` is the available API if the project needs self-managed redirects.
- For Servlet 6.5 and later: prefer the new `redirectToHttps(Customizer)` API if configuring redirects in Spring Security.

## 6. Servlet 6.5+: HttpsRedirectConfigurer and HttpsRedirectFilter

Starting in Spring Security **6.5**, Servlet introduces `HttpsRedirectConfigurer` and `HttpsRedirectFilter`. By default when this configurer is added, it redirects HTTP requests in the security chain to HTTPS under its configured conditions.

```java
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebSecurity
class ModernServletHttpsConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .redirectToHttps(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .formLogin(withDefaults())
            .build();
    }
}
```

This pattern fits Servlet Spring Security 6.5 and 7.x lines with the corresponding API. **It will not compile on Servlet 6.4** because `HttpSecurity.redirectToHttps(...)` did not exist in that line.

### 6.1. Signature and Configuration Classes

Conceptually, the signature is:

```java
HttpSecurity redirectToHttps(
    Customizer<HttpsRedirectConfigurer<HttpSecurity>> customizer
)
```

**Servlet** implementation classes:

- `org.springframework.security.config.annotation.web.builders.HttpSecurity`
- `org.springframework.security.config.annotation.web.configurers.HttpsRedirectConfigurer`
- `org.springframework.security.web.transport.HttpsRedirectFilter` (verify the package in your active artifact)

Never use these classes directly in WebFlux: WebFlux configures `ServerHttpSecurity.HttpsRedirectSpec`.

### 6.2. requestMatchers on the Redirect Configurer

Suppose a specialized environment only wants HTTPS redirect applied to `/secure/**`. The Javadoc provides `HttpsRedirectConfigurer.requestMatchers(RequestMatcher...)`. Example using a Servlet matcher suitable for 6.5+/7.x:

```java
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    RequestMatcher secureArea =
        PathPatternRequestMatcher.withDefaults()
            .matcher("/secure/**");

    return http
        .redirectToHttps(https -> https
            .requestMatchers(secureArea)
        )
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/secure/**").authenticated()
            .anyRequest().permitAll()
        )
        .build();
}
```

**This illustrates route scoping for redirects, not a recommendation to run part of a production site over HTTP.** In cookie/session systems, leaving HTTP routes open can undermine session security and subresources.

Also, in Spring Security 7, how `RequestMatcher` is constructed and path matching rules apply have changed; use `PathPatternRequestMatcher` per Javadoc/migration notes, and verify context paths and proxy-rewritten paths.

### 6.3. When to Use withDefaults vs. a Customizer?

- `redirectToHttps(withDefaults())`: redirect HTTP across the **entire security chain** using default behavior.
- `redirectToHttps(https -> https.requestMatchers(...))`: supply a custom request matcher to scope redirects per verified requirements.
- Do not manually declare an extra `HttpsRedirectFilter` bean when the configurer already registers the filter for the chain; avoid duplicate filters and unpredictable behavior.

## 7. Three Easily Confused Matcher Levels in HttpSecurity

Many security bugs happen because a developer sees `requestMatchers` three times and assumes they all do the same thing.

| Configuration Level | Example | Effect |
| --- | --- | --- |
| **Select security chain** | `http.securityMatcher("/api/**")` | Chooses which requests this chain handles |
| **Select requests to redirect** | `http.redirectToHttps(https -> https.requestMatchers(secureArea))` | Within the chain, chooses which HTTP requests must redirect to HTTPS |
| **Route authorization** | `http.authorizeHttpRequests(auth -> auth.requestMatchers("/api/**").authenticated())` | Chooses authentication/authority requirements once a request enters the chain |

### 7.1. permitAll Does Not Disable Redirects

`permitAll()` in authorization does not mean other filters are bypassed. If a public endpoint `GET /health` belongs to a chain with `redirectToHttps(withDefaults())`, it can still be redirected from HTTP to HTTPS.

Similarly, with cookie sessions, a `permitAll` `POST` route can still be blocked by CSRF protection if it lacks a valid token.

### 7.2. Missing a Security Chain Is a Distinct Risk

```mermaid
flowchart TD
    R["Request"] --> M{"Matches priority chain 1?"}
    M -- Yes --> C1["Chain 1: its redirect + authn/CSRF"]
    M -- No --> N{"Matches priority chain 2?"}
    N -- Yes --> C2["Chain 2: its redirect + authn/CSRF"]
    N -- No --> GAP["No matching Spring Security chain"]
```

If an important route matches no security chain, `redirectToHttps` in another chain **does not protect it**. A fallback chain that denies unclassified routes or protects all requests per policy helps eliminate gaps.

### 7.3. Choosing Order Properly with API and Browser Chains

An application has:

- `/api/**`: bearer tokens, resource server.
- Remaining pages: form login/session cookies.
- `/health`: public health probe.

Clearly define `@Order` and matchers for each `SecurityFilterChain` or `SecurityWebFilterChain`. HTTPS redirect in one chain does not automatically apply to another, whereas an edge redirect can cover **the whole hostname** before requests reach any chain.

## 8. PortMapper: Why Testing 8080→8443 Differs from Production 80→443

When Spring Security Servlet constructs an HTTPS redirect URL, it can use a `PortMapper` to map HTTP ports to HTTPS ports. Defaults noted in `HttpSecurity` Javadoc include:

- HTTP `80` → HTTPS `443`.
- HTTP `8080` → HTTPS `8443`.

Example for a test environment with custom ports `9090` → `9443`:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .redirectToHttps(Customizer.withDefaults())
        .portMapper(ports -> ports
            .http(9090).mapsTo(9443)
        )
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .build();
}
```

Key points:

1. `portMapper(...)` only configures **port mapping when constructing redirect URLs**; it does not open the server port.
2. If a backend behind a proxy receives `8080` while browsers hit the public host on `443`, never let `Location` emit `https://app.example.com:8443` just because of the internal port.
3. Canonical host/scheme/port in proxied environments should come from **trusted forwarding or edge redirects**.
4. Test suites must cover both non-standard localhost ports and real public hostnames; testing only one port does not prove production works.

### 8.1. PortMapper in Legacy Lines

In Servlet 5.x/6.4 using `requiresChannel(...)`, `portMapper(...)` is likewise related configuration. When upgrading to 6.5, do not blindly delete port mappings; decide whether the new HTTPS redirect still needs that mapping in your topology.

### 8.2. Do Not Configure PortMapper "Just Because"

If an organization runs ingress on 80/443 without exposing internal ports, `portMapper(9090→9443)` in the backend can hurt if Spring Security accidentally generates wrong public URLs. Only configure it when a corresponding HTTP listener and HTTPS listener exist at addresses **clients can actually reach**.

## 9. XML Namespace: Migration Path in Long-Lived Projects

Some Spring Security projects configure via XML namespaces:

```xml
<http>
    <intercept-url
        pattern="/**"
        access="ROLE_USER"
        requires-channel="https"/>
</http>
```

This illustrates the traditional **channel requirement** mechanism; authorization expressions and attributes vary by namespace schema/version.

The Spring Security pre-7.x migration guide shows expressing redirect conditions via `redirect-to-https-request-matcher-ref` when needed:

```xml
<!-- Illustrates the idea; requires exact matcher bean and namespace. -->
<http redirect-to-https-request-matcher-ref="secureMatcher">
    <intercept-url pattern="/secure/**" access="authenticated"/>
</http>
```

In a real implementation, `secureMatcher` must be a declared `RequestMatcher` bean matching your version; the snippet above is not a standalone XML file.

**Do not just find-and-replace `requires-channel` with another attribute.** Review the migration guide, matcher types, security chain boundaries, path patterns, and proxy/public URL tests.

## 10. WebFlux: redirectToHttps Existed Before the New Servlet API

This is the easiest point of confusion in this topic.

### 10.1. Reactive API and Classes

- `ServerHttpSecurity` is the Reactive builder.
- `SecurityWebFilterChain` is the security chain.
- `ServerHttpSecurity.HttpsRedirectSpec` is Reactive's HTTPS redirect configuration, available since **5.1**.
- Requests are represented by `ServerWebExchange`, not `HttpServletRequest`.
- Custom conditions can be set via `httpsRedirectWhen(...)` on `HttpsRedirectSpec`.

### 10.2. Legacy WebFlux 5.x/6.x Style

Historical code often looks like:

```java
@Bean
SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
    http
        .redirectToHttps()
        .and()
        .authorizeExchange()
            .anyExchange().authenticated();
    return http.build();
}
```

This is **legacy code to recognize during migration**, not recommended for new code. In 6.x releases, the **no-arg** `redirectToHttps()` was deprecated as of 6.1 and slated for removal in 7.x. `.and()` builder chaining is also legacy style.

### 10.3. Modern WebFlux Style — Customizer

```java
import static org.springframework.security.config.Customizer.withDefaults;

@Bean
SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
    return http
        .redirectToHttps(withDefaults())
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated()
        )
        .httpBasic(withDefaults())
        .build();
}
```

This is the appropriate pattern on Reactive versions supporting the `redirectToHttps(Customizer)` overload, including late 5.x, 6.x, and 7.x. **Unlike Servlet:** having this overload in WebFlux **does not prove** Servlet in the same version has `HttpSecurity.redirectToHttps`.

### 10.4. Reactive Signature

Conceptually, the signature is:

```java
ServerHttpSecurity redirectToHttps(
    Customizer<ServerHttpSecurity.HttpsRedirectSpec> customizer
)
```

Never import Servlet's `HttpsRedirectConfigurer` to configure WebFlux. Reactive customizers operate on `ServerWebExchange` and the Reactor context, not the Servlet Filter API.

## 11. WebFlux: httpsRedirectWhen and Trust Boundaries

Reactive `HttpsRedirectSpec` supports `httpsRedirectWhen(...)` to specify when a redirect must happen. Here is an example condition **based on application environment**, not client-supplied headers:

```java
@Bean
SecurityWebFilterChain securityWebFilterChain(
        ServerHttpSecurity http,
        Environment environment) {

    boolean requireHttps =
        environment.acceptsProfiles(Profiles.of("production"));

    return http
        .redirectToHttps(redirect -> redirect
            .httpsRedirectWhen(exchange -> {
                String scheme =
                    exchange.getRequest().getURI().getScheme();
                return requireHttps && !"https".equalsIgnoreCase(scheme);
            })
        )
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated()
        )
        .build();
}
```

**Assumption:** `ServerWebExchange` here already receives its URL/scheme from trusted metadata after proxy transformation. This demonstrates choosing a condition, not a replacement for proxy trust.

### 11.1. Header-Based Conditions Require Extreme Caution

Reactive documentation includes examples checking `X-Forwarded-Proto` presence to trigger redirects in certain topologies. Never copy such snippets as a **security trust rule** if Internet clients can send the header themselves.

Flawed logic:

```java
// DO NOT use as a criterion to verify a trusted proxy:
.httpsRedirectWhen(exchange ->
    exchange.getRequest().getHeaders()
        .containsKey("X-Forwarded-Proto"))
```

This condition only proves the header exists; it **does not** prove a trusted proxy set the value, nor does it directly tell whether the external request was HTTP or HTTPS.

Better practice:

1. Have the edge strip and recreate `Forwarded`/`X-Forwarded-*` from real connection facts.
2. Ensure the backend accepts requests only from trusted proxies.
3. Let the Reactive runtime/`ForwardedHeaderTransformer` resolve the real external scheme.
4. Base redirect decisions on the verified scheme, or move all public redirects to the edge.
5. Test both requests where clients spoof headers and real HTTPS requests through the proxy.

### 11.2. Customizer vs. No-Arg Differences in 7.x

Common migration error:

```java
// Legacy: do not rely on this when upgrading to 7.x
http.redirectToHttps().httpsRedirectWhen(myCondition);
```

Modern approach:

```java
http.redirectToHttps(redirect -> redirect
    .httpsRedirectWhen(myCondition)
);
```

`myCondition` must match the functional/matcher signature supported by your version's `HttpsRedirectSpec`. Never pass `javax.servlet` or `jakarta.servlet` matchers into a WebFlux callback.

## 12. Comparing APIs by Type, Not Just by Name

| Aspect | Servlet 6.5+/7.x | WebFlux 5.x–7.x (modern overload) |
| --- | --- | --- |
| Builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Main API | `redirectToHttps(Customizer<...>)` | `redirectToHttps(Customizer<...>)` |
| Configurer | `HttpsRedirectConfigurer<HttpSecurity>` | `ServerHttpSecurity.HttpsRedirectSpec` |
| Custom condition | `requestMatchers(RequestMatcher...)` | `httpsRedirectWhen(...)` |
| Request abstraction | `HttpServletRequest`, `RequestMatcher` | `ServerWebExchange`, Reactive matcher/function |
| Filter layer | Servlet `HttpsRedirectFilter` | Reactive WebFilter for HTTPS redirect |
| Port handling | DSL-integrated `PortMapper` | `HttpsRedirectSpec.portMapper(...)` where supported |
| TLS response | Servlet connector or edge | Reactive HTTP server or edge |
| Testing | `MockMvc`/Servlet integration | `WebTestClient`/Reactive integration |

**Similar-looking signatures do not make two classes equivalent or interchangeable.** Code reviews must check package imports, generic types, the HTTP runtime, and the actual security chain traversed by requests.

## 13. Migrating Servlet 6.4 → 6.5: Minimal Verified Change

### 13.1. Before Upgrade (6.4)

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .requiresChannel(channel -> channel
            .anyRequest().requiresSecure()
        )
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .build();
}
```

### 13.2. After Upgrade (6.5+)

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .redirectToHttps(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .build();
}
```

**Security intent remains unchanged:** HTTP requests to routes protected by this chain must reach HTTPS before executing business logic.

**Do not assume every implementation detail stays identical:** filter types, matchers, status codes, URL construction, filter ordering, or non-standard port behavior can differ. Measure and compare the **actual HTTP contract**.

### 13.3. Upgrading Does Not Mean Dropping Old Tests

Preserve these invariants:

- HTTP GET redirects/rejects per policy.
- HTTPS GET does not redirect loop.
- HTTPS POST missing CSRF is rejected when using cookies/sessions.
- HTTP POST executes no business logic.
- `Secure` cookies are never sent in plaintext.
- External host/port in `Location` are accurate.
- HSTS appears on HTTPS responses for the right host.
- Redirects never lead to an attacker's hostname.

If legacy config used `requiresInsecure()` on certain routes, **re-examine every assumption**: modern design favors HTTPS everywhere; do not port HTTP downgrade exceptions into new configs in a way that preserves weaknesses.

## 14. Migrating WebFlux 6.x → 7.x: Swap Overload and Preserve Logic

### 14.1. Old Form Spotted in Code

```java
http.redirectToHttps()
    .httpsRedirectWhen(exchange ->
        !"https".equalsIgnoreCase(
            exchange.getRequest().getURI().getScheme()));
```

### 14.2. Customizer Form

```java
http.redirectToHttps(redirect -> redirect
    .httpsRedirectWhen(exchange ->
        !"https".equalsIgnoreCase(
            exchange.getRequest().getURI().getScheme()))
);
```

**Primary difference is the DSL signature:** new code avoids the old parameterless chaining style. Tests must still verify that `scheme` is read from a `ServerWebExchange` **that has undergone proper proxy transformation**.

### 14.3. Should You Keep a Custom Condition?

If every HTTP request must use HTTPS, `redirectToHttps(Customizer.withDefaults())` can be simpler and less error-prone than a custom condition. Keep a custom predicate only for clear reasons—such as dev/test profiles or path specifics—and prove with tests that it opens no overly broad exceptions.

Never ship a `containsKey("X-Forwarded-Proto")` check to production just to silence an error without understanding the trust boundary.

## 15. Spring Security 7 and PathPatternRequestMatcher: Impact on Redirect Scope

The Spring Security 7 migration guide highlights moving Servlet URL matchers to `PathPatternRequestMatcher`. This can affect:

- **HTTPS redirect** matchers when only a subset of paths redirects.
- **Security chain** selection matchers.
- **Authorization** matchers.
- Paths after proxy rewrites, servlet context paths, and application base paths.

### 15.1. Watch Out for Paths After Proxy Rewrites

Suppose a browser requests:

```text
https://app.example.com/store/secure/order/42
```

while ingress forwards to:

```text
http://backend:8080/secure/order/42
```

If a matcher specifies `/store/secure/**` while Spring Security only sees `/secure/**`, requests may fall outside the intended redirect scope. The same applies to authorization and CSRF chain selection.

**Test requests along the public path**, inspect actual post-rewrite paths, and align backend matchers accordingly.

### 15.2. Avoid Confusing Login Redirect URI Changes with HTTPS Redirects

Spring Security 7 migration docs also describe preferring **relative URIs** for **login redirects**. That is a different path from HTTP→HTTPS upgrades:

```http
HTTP/1.1 302 Found
Location: /login
```

Unlike:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/orders/42
```

A test asserting **every** `Location` header must be an absolute HTTPS URL will falsely fail on valid login redirects. Classify redirects by request, authentication state, and actual `Location`.

## 16. HTTPS Port Mapping and Spring Boot TLS Config Are Separate

Adding `redirectToHttps(...)` in Spring Security does not make the server create an HTTPS listener. A Spring Boot app terminating TLS directly might have:

```yaml
# Example TLS server configuration for a test environment only.
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:tls/dev-server.p12
    key-store-type: PKCS12
    key-store-password: "__LOAD_FROM_SECRET_STORE__"
```

Spring Boot/the HTTP runtime manages TLS, certificates, and ports. Spring Security manages HTTP policies on requests reaching the chain.

### 16.1. Having Only an HTTPS Port Cannot Redirect HTTP

If the backend listens only on 8443, requests to port 8080 never reach this server. No `3xx` can come from the application without an **HTTP listener** or edge accepting that request.

Choose one topology:

1. **Edge HTTP:80 + HTTPS:443:** edge redirects/rejects HTTP and forwards HTTPS traffic to the backend.
2. **App runs both HTTP and HTTPS connectors:** server accepts HTTP and Spring Security/handlers redirect per policy.
3. **HTTPS-only endpoint:** clients trying HTTP get connection refused; no redirect exists, and valid clients must use the HTTPS URL directly.

### 16.2. TLS Does Not Automatically Protect the Whole System

When the edge terminates TLS and proxies internal HTTP, the edge→backend connection has no TLS even though the browser displays the HTTPS padlock. If data/infrastructure policies require protecting internal hops, add TLS/mTLS or equivalent controls matching your threat model.

Never use Spring Security redirects to "encrypt internal hops"—redirects only steer **HTTP clients**, they do not create TLS between services.

## 17. Reverse Proxies and Forwarded Headers: Root Cause of Redirect Loops

Suppose a browser connects via HTTPS, yet the app only sees HTTP:

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as TLS proxy
    participant A as Spring Security backend
    B->>E: GET https://app.example.com/profile
    E->>A: GET http://backend:8080/profile
    Note over A: Unaware that external scheme=https
    A-->>E: 3xx Location: https://app.example.com/profile
    E-->>B: 3xx Location: https://app.example.com/profile
    B->>E: GET https://app.example.com/profile
    E->>A: GET http://backend:8080/profile
    Note over B,A: Loops unless scheme/redirect owner is fixed
```

### 17.1. Two Valid Architectural Approaches

**A. Edge owns redirects.** Public HTTP requests reaching the edge are redirected to HTTPS. The backend does not self-redirect public HTTP and only accepts traffic from the edge. The edge can own HSTS for the entire hostname.

**B. Backend owns redirects.** The edge passes **trusted** external scheme/host/port metadata, and Spring Framework/the container transforms the request before Spring Security evaluates redirects. Both HTTP and HTTPS must be tested through the real edge.

Never enable both independently if doing so causes the backend to keep demanding redirects on requests that already arrived over HTTPS.

### 17.2. Forwarded/X-Forwarded-* Are Not Trusted by Default

A proxy may emit:

```http
Forwarded: for=198.51.100.30;proto=https;host=app.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.com
X-Forwarded-Port: 443
```

`198.51.100.30` is an example address. If Internet clients can send these headers and the proxy passes them untouched, the backend can be tricked into redirecting to the wrong host or treating an HTTP request as secure.

**Minimum requirements:**

- Edge **strips/overwrites** unverified client-supplied forwarded metadata.
- Backend accepts requests only from trusted proxies via network policy, mTLS, or equivalent.
- Public hostnames are allowlisted/canonicalized rather than building `Location` from client-controlled hosts.
- Proxy hop counts and forwarding-list precedence are handled consistently.
- Test spoofed `X-Forwarded-Proto` and `X-Forwarded-Host` at the ingress.

### 17.3. Spring Framework Uses Stack-Specific Abstractions

| Servlet | Reactive |
| --- | --- |
| `ForwardedHeaderFilter` | `ForwardedHeaderTransformer` |
| Servlet container native mechanism | Reactive runtime equivalent mechanism |
| Uses `HttpServletRequest` after forwarding handling | Uses `ServerWebExchange`/request URI after transformation |

Example Spring Boot config in a topology with a trusted proxy:

```yaml
server:
  forward-headers-strategy: framework
```

`framework`/`native` depends on the runtime and is not "enable to trust." If the backend remains directly reachable and accepts client headers, adding this setting can make things worse.

## 18. Choosing the Redirect Owner: Not Every Project Needs the Spring Security DSL

A production design with a CDN/ingress often assigns HTTP→HTTPS handling to the edge:

```mermaid
flowchart LR
    C["HTTP Client :80"] --> E["Edge HTTP listener"]
    E -->|"3xx Location HTTPS"| C
    C -->|"HTTPS :443"| T["Edge TLS / cert"]
    T --> A["Backend Servlet/WebFlux"]
    A --> D[("Domain / DB")]
```

Benefits:

- Redirects happen right at ingress before hitting the app.
- Covers edge-generated error responses, including HSTS policies.
- Backend does not need to guess public ports/hosts from internal ports.
- Services share one canonical host rule.

However, edge redirects **do not protect APIs by themselves**; Spring Security must still enforce CSRF/CORS/authorization and session policies inside the backend, and services must still enforce object-level permissions.

### 18.1. When to Use the Redirect DSL in the Application

Appropriate when:

- Spring Boot directly receives HTTP and HTTPS on configured listeners.
- Dev/test environments need to model the policy inside the application.
- A reverse proxy supplies trusted metadata and the app owns per-route redirect decisions.
- There is no unified public edge.

Constraints: requests must pass through **the right security chain**, method/signature must match your version, redirect URLs must match the public origin, and no redirect loops may occur.

### 18.2. You Cannot Protect the First HTTP Request Retroactively

Even if Spring Security returns `301`/`302`/`307`/`308`, a POST containing a password sent over HTTP happened before the redirect. Clients, browsers, and forms must use HTTPS **from the start**. Cached or preloaded HSTS can upgrade HTTP URLs before sending, but must never excuse frontends intentionally submitting to HTTP.

## 19. Distinguishing Redirect Codes and Avoiding Brittle Assertions

| Status | Meaning | Method When Client Follows |
| --- | --- | --- |
| `301` | Permanent Redirect | Some user agents may change POST→GET |
| `302` | Temporary Redirect | Some user agents may change POST→GET |
| `303` | See Other | Usually switches to GET per 303 semantics |
| `307` | Temporary Redirect | Must not change method on automatic follow |
| `308` | Permanent Redirect | Must not change method on automatic follow |

**Do not assert that every Spring Security version uses the exact same status code.** Design tests around your **application contract**, then verify the actual status returned by your filter/edge/version. If a migration changes filter implementation, status codes or `Location` formatting may shift, while the core invariant remains **no sensitive content or unauthorized side effects over HTTP**.

### 19.1. HTTP Unsafe Methods

For POST/PUT/PATCH/DELETE:

- Never send sensitive data over HTTP relying on 307/308.
- Depending on your threat model, consider **rejecting HTTP unsafe requests at the edge** instead of redirecting to avoid unexpected replays/retries.
- Never allow an HTTP request to mutate the database before redirecting.
- After moving to HTTPS, keep CSRF checks for cookie-backed browser requests and object permissions in services.

## 20. HSTS Is a Separate Layer, Not an Overload of redirectToHttps

HSTS is typically supported in Spring Security's security headers and enabled in common configurations when a request is considered **secure**. HSTS takes effect in browsers only after receiving the header on a **valid HTTPS response**.

```http
Strict-Transport-Security: max-age=31536000
```

- `redirectToHttps(...)`: the server redirects an HTTP request that already arrived.
- `Strict-Transport-Security`: the browser remembers the policy and can upgrade HTTP requests to HTTPS **before sending** on future visits.
- `includeSubDomains`: can enforce HTTPS across subdomains of the domain that issued the policy.
- `preload`: preload submission has separate criteria; adding the keyword to the header does not put the host in browser preload lists.
- `max-age=0`: helps clear a host's own cached policy over HTTPS, though it does not always override parent-domain policies or preload entries.

Do not inflate `max-age` or enable `includeSubDomains` just to "make redirectToHttps stronger" before inventorying the full domain. Long-lived HSTS is a separate operational commitment.

### 20.1. When the Edge Owns HSTS

If a backend sees only HTTP behind TLS termination, Spring Security may not emit HSTS. Putting HSTS at the edge for public hostnames can be clearer, especially for edge-generated 4xx/5xx responses.

**Inspect the final browser-visible response**, not only simulated responses in `MockMvc`/`WebTestClient`.

## 21. CSRF, CORS, CSP, and Sessions Remain Independent of HTTPS Redirects

| Mechanism | Purpose | Failure If Mistakenly Replaced by Redirect |
| --- | --- | --- |
| CSRF | Blocks forged requests when browsers send ambient credentials | HTTPS POSTs can still be CSRF |
| CORS | Controls cross-origin JS response reading | Browsers may reject preflights even when target URL is HTTPS |
| CSP | Restricts scripts/resources/frames in HTML | TLS does not block XSS from bad app rendering |
| `Secure` session cookie | Prevents sending cookie over insecure HTTP | Redirects do not automatically add `Secure` |
| `HttpOnly` | Restricts direct JS cookie access | XSS can still issue same-origin requests |
| `SameSite` | Controls cookie sending across site contexts | CORS/cookie rules cannot be inferred from scheme redirects |
| HTTP firewall | Rejects ambiguous request paths/methods | TLS does not unify URL normalization |
| Object authorization | Tenant/owner/ACL permissions | Authenticated HTTPS users can still exceed permissions |

### 21.1. CORS Preflight Must Not Depend on HTTP Redirects

An HTTPS SPA should call the **HTTPS API origin directly**. If the frontend calls `http://api.example.com`, the browser can block mixed content before redirecting; preflight flows also face restrictions around redirects and credentials.

Preflight `OPTIONS` requests usually carry no session cookies. Wire CORS in the proper chain (Servlet/Reactive) so preflights are handled before authentication rejects unauthenticated requests, with tight origin/method/header/credentials allowlists.

### 21.2. CSP Belongs on HTML, Not Only JSON APIs

If SPA HTML is served by a CDN at `https://portal.example.com`, the CSP protecting that HTML must sit on responses from **portal**; a CSP emitted by Spring Security on a JSON API at `https://api.example.com` does not protect a different origin's HTML document.

### 21.3. Session Lifecycle Across Redirects

Login/logout can rotate session IDs or invalidate old CSRF tokens. An HTTP→HTTPS redirect does not manage token lifecycles:

- Form submissions and tokens must be fetched and submitted over HTTPS.
- Cookies need appropriate `Secure`/`HttpOnly`/`SameSite` flags.
- Logout must invalidate the server session, not merely redirect to `/login`.
- Test replaying old cookies after logout and across multiple nodes/session stores where applicable.

## 22. Testing Servlet: MockMvc with the Right Version/Configurer

This lesson does not run tests against a specific project. The snippets below are **patterns to integrate** into an application equipped with `MockMvc` and `spring-security-test`, real security config, a `GET /health` controller, and an appropriate listener/port scheme.

### 22.1. Testing HTTP Redirect

```java
@Test
void httpGetShouldRedirectToHttps() throws Exception {
    mvc.perform(get("/health")
            .secure(false)
            .with(request -> {
                request.setScheme("http");
                request.setServerName("app.example.com");
                request.setServerPort(80);
                return request;
            }))
        .andExpect(status().is3xxRedirection())
        .andExpect(header().string(
            "Location", startsWith("https://app.example.com/")));
}
```

`startsWith` here is a Hamcrest matcher and needs to be imported. If your version returns `https://app.example.com:443/...` or uses another hostname mapping, adjust the expected URL to match real policy. **Never treat a `MockMvc` redirect test as a TLS handshake test.**

### 22.2. Testing That HTTPS Does Not Loop

```java
@Test
void secureRequestMustProceedToHandler() throws Exception {
    mvc.perform(get("/health")
            .secure(true)
            .with(request -> {
                request.setScheme("https");
                request.setServerName("app.example.com");
                request.setServerPort(443);
                return request;
            }))
        .andExpect(status().isOk());
}
```

Precondition: `GET /health` exists, is permitted, and returns 200 in the test fixture. If your contract is 204 or another redirect, update the assertion; the point of the check is **not looping endlessly to the same HTTPS URL**.

### 22.3. Testing Matcher-Scoped Redirects

With `https.requestMatchers(secureArea)`, test at minimum:

- `GET /secure/order/42` over HTTP → redirects.
- `GET /secure/order/42` over HTTPS → no HTTPS redirect.
- Routes intentionally excluded from redirects hold no credentials or sensitive data.
- Requests hitting other chains are not left unprotected due to wrong matchers/ordering.

### 22.4. PortMapper Test

When mapping 9090→9443, the mock request must set server port 9090; the test expects `Location` to use 9443 **matching the test configuration**. Behind a public proxy, test external ports via E2E rather than only internal ports.

### 22.5. Testing POST Has No Side Effects

```java
@Test
void insecurePostMustNotApprove() throws Exception {
    mvc.perform(post("/api/orders/42/approve")
            .secure(false)
            .with(request -> {
                request.setScheme("http");
                request.setServerPort(80);
                request.setServerName("app.example.com");
                return request;
            }));

    assertThat(orderRepository.findById("42").orElseThrow()
            .getState())
        .isEqualTo(OrderState.PENDING);
}
```

This is only an **illustrative state assertion**; add status/`Location` assertions matching your policy and a fixture with valid authn/CSRF/authorization if you want to isolate **HTTPS redirect** as the reason execution stopped. Without tokens or permissions, unchanged state might be due to another filter blocking first rather than proving HTTPS enforcement.

## 23. Testing WebFlux: WebTestClient and ServerWebExchange

For WebFlux, use `WebTestClient` integrated with the Reactive security chain. Sample pattern:

```java
@Test
void reactiveInsecureRequestMustRedirect() {
    webTestClient.get()
        .uri("http://app.example.com/health")
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().exists("Location");
}
```

To verify the target URL, add an assertion:

```java
webTestClient.get()
    .uri("http://app.example.com/health")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Location", "^https://app\\.example\\.com(?::443)?/health$"
    );
```

Whether `WebTestClient` is bound-to-application or bound-to-server affects how URI scheme/host are interpreted. Verify the exchange truly carries the HTTP scheme and traverses the intended `SecurityWebFilterChain`.

### 23.1. Testing Custom httpsRedirectWhen Conditions

If a custom condition enables redirects only in production, you need:

- Tests with the profile/policy enabled: HTTP redirects, HTTPS does not loop.
- Tests when the condition is disabled: behavior matches dev expectations, **without assuming production HTTP is safe**.
- Tests with forged forwarded headers if the condition involves proxies.
- Tests across API routes with different HTTP methods and authentication states so no HTTPS-required route slips through.

### 23.2. WebTestClient Does Not Validate Certificates Unless Real TLS Is Used

A mock exchange URI `https://...` does not prove:

- A real HTTPS listener exists.
- The certificate matches SAN/hostname/chain.
- Public proxies use TLS properly.
- Browsers receive HSTS.
- Session cookies carry `Secure` and `SameSite` on final responses.

Those require testing against a live HTTPS endpoint or browser/E2E tests.

## 24. Mandatory Test Matrix When Upgrading Redirect APIs

| Test ID | Condition | Expected Evidence | Applies To |
| --- | --- | --- | --- |
| V-01 | Compile config on target version | Right overload/configurer exists, no non-existent API calls | Servlet + Reactive |
| V-02 | HTTP GET valid host/port | 3xx/reject per policy; `Location` uses right HTTPS | Servlet + Reactive + edge |
| V-03 | HTTPS GET same resource | Does not redirect back to itself | Servlet + Reactive + edge |
| V-04 | HTTP POST test without secrets | No business side effect before redirect/reject | End-to-end + DB |
| V-05 | HTTPS POST missing CSRF, cookie login | Blocked; state unchanged | Servlet/Reactive security |
| V-06 | Valid authorized HTTPS POST | Feature still works | Integration + DB |
| V-07 | Public URL :443, backend :8080 | Does not leak internal port in `Location` | Edge |
| V-08 | Servlet custom 9090→9443 | PortMapper works accurately | Servlet |
| V-09 | HTTPS through TLS termination | Backend does not enter redirect loop | Edge + Servlet/Reactive |
| V-10 | Spoofed `X-Forwarded-*` headers | Cannot control target URL or scheme | Edge/security |
| V-11 | Security chain matcher/order | No critical route left outside chains | Servlet + Reactive |
| V-12 | HTTP firewall encoded path | Cannot bypass matcher after redirect/rewrite | Edge + stack |
| V-13 | HSTS on final HTTPS response | Header policy matches host | Browser/edge |
| V-14 | Browser with cached HSTS | May upgrade URL pre-request; not misread as missing 3xx | Browser |
| V-15 | SPA CORS preflight | Over HTTPS, not wrongly blocked by auth | Browser/edge |
| V-16 | Login/logout cookies | `Secure`/`HttpOnly`/`SameSite` and old session replay rejected | Browser/integration |
| V-17 | Login redirect `/login` in 7.x | Relative login `Location` not confused with HTTPS redirect | Servlet |
| V-18 | SPA HTML CSP | HTML response on right origin carries policy | Browser |
| V-19 | Edge returns 4xx/5xx itself | Edge-owned security headers preserved | Edge |
| V-20 | Permanent redirect cache | Old clients not stuck on wrong host/port unexpectedly | Browser/E2E |

**Test conclusion standard:** a `302` is an observation, not sufficient proof of security by itself. Evidence for rejected requests should include data state, and evidence for TLS must include certificate verification on a real endpoint.

## 25. Testing Real HTTP Without Leaking Secrets

### 25.1. Do Not Follow Redirects on the First Probe

```bash
curl -sS -D - -o /dev/null http://app.example.com/health
```

Check status, `Location`, and hostname/port. Never send cookies, bearer tokens, or passwords over HTTP in this test.

### 25.2. Trace Redirect Chains with a Harmless GET

```bash
curl -sS -L --max-redirs 8 -D - -o /dev/null \
  http://app.example.com/health
```

Inspect every `Location` and hop count. Loops can occur across HTTP→HTTPS, canonical host rules, login entry points, and proxy rewrites—not only a single filter.

### 25.3. Check HTTPS and Certificates

```bash
curl -v -D - -o /dev/null https://app.example.com/health
```

The client must **verify the certificate and hostname**. Never pass `-k`/`--insecure` when proving valid TLS.

### 25.4. Test POST Only Against a Safe Test Endpoint

```bash
curl -i -X POST http://app.example.com/_redirect-test \
  -H 'Content-Type: text/plain' \
  --data 'test-only-no-secret'
```

Run only against a test endpoint **with no financial impact and no credentials**. Do not auto-follow unsafe-method redirects without controlling replays. Observe actual 301/302/307/308 status codes from a real client rather than guessing from the DSL.

### 25.5. HSTS in Browsers Can Mask HTTP Redirects

A browser with cached HSTS can rewrite an HTTP URL to HTTPS **before sending the request**, so the Network panel shows no HTTP 3xx. That does not mean the edge lacks a redirect. Use a non-HSTS HTTP client to test redirects, and a browser profile/state to test HSTS separately.

## 26. Diagnosing Bugs by Version and Topology

| Symptom | Likely Cause | How to Distinguish |
| --- | --- | --- |
| `Cannot resolve method redirectToHttps` in Servlet | Running Spring Security Servlet ≤6.4 | Check Javadoc/`spring-security-config` version; use `requiresChannel` on older lines |
| WebFlux `redirectToHttps()` fails to compile on 7.x | No-arg overload deprecated and removed per roadmap | Switch to `redirectToHttps(Customizer.withDefaults())` |
| `requiresChannel` warns after upgrading to 6.5 | Servlet API has a newer replacement | Migrate to `redirectToHttps` and run regression suite |
| Redirect filter skipped on one route | Request missed chain or custom matcher failed | Inspect chain matcher/order and path rewrites |
| Browser HTTPS hits redirect loop | App sees HTTP behind TLS termination | Trusted forwarding or edge owns redirect |
| `Location` uses wrong port `8080` or `8443` | PortMapper/internal port/external scheme | Verify public 443 and forwarded host/port |
| Redirects to strange hostname | Host/X-Forwarded-Host spoofing | Edge allowlist and metadata overwrite |
| HTTPS request goes to login instead of redirecting | Expected authn entry point | Read `Location: /login`, do not confuse with HTTPS redirect |
| 301/302 turns POST into GET | HTTP client follows RFC behavior | Target HTTPS endpoint directly; never send credentials over HTTP |
| CORS preflight fails after redirect | SPA calls HTTP API or preflight/auth order wrong | Change API base URL to HTTPS, check CORS over HTTPS |
| HSTS missing though redirect runs | HSTS is not redirect; app sees internal HTTP | Check final HTTPS response, assign HSTS owner |
| HTTPS still vulnerable to CSRF | TLS channel does not prove POST intent | Keep CSRF for cookie sessions |
| Unusual path gets `400` | HTTP parser/firewall rejects legitimately or mismatches | Inspect every hop before relaxing firewall |
| Cookie not sent after login | `Secure`/SameSite/Domain/Path and credentials | Browser cookie diagnostics |
| 7.x code still uses `AntPathRequestMatcher` | Path matcher migration | Check `PathPatternRequestMatcher` and context path |
| MockMvc passes yet production loops | Tests omit proxy topology | Add public HTTPS E2E through edge |

### 26.1. First-15-Minutes Triage Checklist

Do not read every source file immediately. For an identified failure, check in order:

1. Actual Spring Security version/stack: Servlet or WebFlux?
2. Redirect owner: edge, server, or Spring Security?
3. Are HTTP/HTTPS listeners and certificates active on the public hostname?
4. Which **security chain** and matcher does the redirect filter belong to?
5. Are backend external scheme/host/port accurate after trusted forwarding?
6. Is each 3xx `Location` an HTTPS upgrade, login redirect, or canonical host redirect?
7. Did any HTTP POST leak data or cause side effects?
8. Are HSTS/cookies/CORS/CSP accurate on browser-visible responses?
9. Which hops differ between local tests and staging?
10. Is there a regression test proving the fix did not weaken other defenses?

## 27. Complete Upgrade Case Study

### 27.1. Context

The `accounts` service uses Spring MVC 6.4 with:

```java
http.requiresChannel(channel ->
    channel.anyRequest().requiresSecure());
```

It runs behind an ingress serving TLS on public 443 while calling HTTP 8080 upstream. The team plans to upgrade Spring Security Servlet to 7.x and switch to:

```java
http.redirectToHttps(Customizer.withDefaults());
```

Locally, `MockMvc` tests return 3xx. After staging deployment, users hit a loop; `Location` keeps repeating `https://accounts.example.com/login`.

### 27.2. Evidence-Based Analysis

**Step 1:** verify the browser's request was already HTTPS. If the ingress forwards internal HTTP 8080, the backend can see scheme HTTP.

**Step 2:** inspect forwarded metadata. If the edge does not strip/overwrite `X-Forwarded-Proto` or the backend does not restore the trusted scheme, the filter may endlessly redirect already-HTTPS external requests.

**Step 3:** distinguish `Location: /login` (authentication redirect) from `Location: https://accounts.example.com/login` (possible HTTPS upgrade or canonical redirect). Multiple layers can emit 3xx simultaneously.

**Step 4:** decide ownership. If ingress already handles 80→443, remove the redundant public redirect rule in the backend or configure trusted forwarding properly; never solve this by disabling the security chain.

**Step 5:** verify the TLS certificate, final HSTS response, and cookie attributes. These are separate from the API migration.

**Step 6:** keep missing-CSRF tests, account permission tests, and post-logout cookie replay tests; a redirect fix must never accidentally relax them.

### 27.3. Expected Outcomes, Not Executed Results

| Condition | Expected |
| --- | --- |
| Public HTTP GET `/login` | Edge redirects/rejects per policy |
| Public HTTPS GET `/login` | No loop, serves valid login page |
| Valid HTTPS POST login with token | Login succeeds, session cookie has right attributes |
| HTTPS POST login missing token when CSRF required | Rejected |
| HTTP POST carrying sensitive data | Client never sends it; edge executes no business logic |
| Anonymous GET private account | Rejected by authn |
| User B GET account A | Rejected by object authz |
| HTTPS response | Valid HSTS if required for host |
| Logout | Old cookie/session cannot keep accessing API |

**Do not self-declare PASS:** this table lists acceptance criteria; fill in observed evidence from a real environment before completing release.

## 28. Practice Exercises Across Versions

### Exercise A — Pick the Right DSL for Three Projects

Given three dependency sets:

- Project A: Spring Security Servlet 6.4.
- Project B: Spring Security Servlet 6.5.
- Project C: Spring Security Reactive 7.x.

Write the HTTPS-enforcement configuration for all three. Specify which method is absent in Project A, the matcher type in Project B, and the configurer in Project C.

**Core answer:** A uses `requiresChannel(Customizer)`; B uses `HttpSecurity.redirectToHttps(Customizer)`; C uses `ServerHttpSecurity.redirectToHttps(Customizer)`.

### Exercise B — Port Mapping

Test HTTP server runs on port 9090, test HTTPS server runs on 9443; both ports actually exist. Do the following:

1. Write Servlet config `portMapper(ports -> ports.http(9090).mapsTo(9443))`.
2. Build a `MockMvc` insecure request with server port 9090.
3. Verify `Location` has scheme HTTPS and port 9443 per policy.
4. Explain why the test does not prove TLS server 9443 has a valid certificate.

### Exercise C — Changing One DSL Line Causes Wrong Behavior

A WebFlux service behind ingress already terminates HTTPS yet still enters a redirect loop. Propose two different architectural fixes with pros and cons:

- Edge owns public redirects; app receives HTTPS requests or handles non-redirecting internal traffic after TLS termination.
- App owns redirects using trusted forwarding, and the backend trusts only the ingress.

Adding a condition that trusts client-sent `X-Forwarded-Proto` is not allowed.

### Exercise D — Checking Three Matcher Layers

Code contains:

```java
http.securityMatcher("/api/**")
    .redirectToHttps(https -> https
        .requestMatchers(secureArea))
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/api/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated());
```

Questions: at which layer do `securityMatcher`, `redirectToHttps.requestMatchers`, and `authorizeHttpRequests.requestMatchers` affect requests? What happens if `secureArea` does not match `/api/admin/**`? Is a fallback chain needed?

**Points to answer:** authorization rules do not decide redirects; redirect rules do not decide permissions; requests outside a security chain are not protected by that chain.

### Exercise E — XML Migration

A legacy XML app has `requires-channel="https"` for `/secure/**`. Do the following:

- Check the Spring Security 6.5→7 migration guide.
- Propose an appropriate `PathPatternRequestMatcher`.
- Verify other routes still require HTTPS rather than accidentally opening HTTP.
- Write one HTTP→HTTPS test and one test proving object authorization is not bypassed.

### Exercise F — Three Distinct Redirect Types

Classify:

1. `302 Location: /login`.
2. `308 Location: https://app.example.com/orders/42`.
3. `302 Location: https://idp.example.net/authorize?...`.

Explain why a test asserting "every 302 must be an HTTP→HTTPS redirect" is flawed. Each type has a different owner, user state, and protection requirement.

## 29. Safe Cross-Version Upgrade Checklist

- [ ] Verified the actual Spring Security version rather than inferring mechanically from the Spring Boot version.
- [ ] Confirmed whether the HTTP endpoint uses the Servlet/Spring MVC or Reactive/WebFlux stack.
- [ ] Servlet ≤6.4 does not call non-existent `HttpSecurity.redirectToHttps`.
- [ ] Servlet 6.5+/7.x prefers `HttpSecurity.redirectToHttps(Customizer)` over deprecated `requiresChannel`.
- [ ] WebFlux uses `ServerHttpSecurity.redirectToHttps(Customizer)` instead of legacy no-arg overloads.
- [ ] Servlet's `HttpsRedirectConfigurer` is never mixed with Reactive's `HttpsRedirectSpec`.
- [ ] Custom matchers use the right API/scope/type and are tested with proxy-rewritten paths.
- [ ] Security chain matchers and ordering are reviewed so critical routes are never left unprotected.
- [ ] `PortMapper` matches public/internal ports; never leaks `8080`/`8443` unintentionally.
- [ ] HTTPS listeners and certificates/TLS are verified separately over real connections.
- [ ] Only the intended redirect owner (edge or app per topology) is active.
- [ ] Forwarded headers are stripped/overwritten by proxies and the backend is not publicly exposed.
- [ ] HTTP requests carrying credentials/secrets never rely on redirects to become safe.
- [ ] HTTP unsafe methods cause no unauthorized side effects before redirecting/rejecting.
- [ ] HTTPS requests do not loop when TLS terminates at ingress.
- [ ] HTTPS redirects are not confused with login/OIDC/canonical host redirects.
- [ ] HSTS is verified on final HTTPS responses; lifetime/subdomains have explicit decisions.
- [ ] Cookies have proper `Secure`/`HttpOnly`/`SameSite`, and logout invalidation works.
- [ ] CSRF remains active on cookie-session browser unsafe requests.
- [ ] CORS preflight on the HTTPS origin is not wrongly blocked by auth/redirects.
- [ ] CSP appears on the HTML document from its serving host, not just the JSON API.
- [ ] HTTP firewall and object authorization cannot be bypassed via path rewrites.
- [ ] Both `MockMvc`/`WebTestClient` tests **and** browser/edge tests exist where appropriate.
- [ ] No unmeasured assumption about exact status codes across every Spring Security version.
- [ ] Test records never log real tokens, cookies, passwords, or PII.
- [ ] Regression tests and rollback plans account for caches, HSTS, and permanent redirects.

## 30. Self-Check Questions

**1. Can Spring Security Servlet 6.4 call `redirectToHttps(withDefaults())`?**  
No. Servlet's new `HttpsRedirectConfigurer` was introduced in 6.5. On 6.4, use the version-appropriate `requiresChannel(...)` channel security API.

**2. Does WebFlux 5.x have `redirectToHttps`?**  
Yes. `ServerHttpSecurity.HttpsRedirectSpec` has existed since 5.1; the `Customizer` form also exists in later 5.x versions. Do not assume Servlet had that method at the same time.

**3. Why might `requiresChannel(Customizer)` still compile on 7.x?**  
Some 7.x releases retain the overload in deprecated status. "Targeted for replacement" does not always mean "already removed in every 7.x release."

**4. When should `redirectToHttps(withDefaults())` be used instead of custom matchers?**  
When every HTTP request entering the chain must use HTTPS. Add custom matchers only when there is a verified requirement and clear test coverage.

**5. Does `securityMatcher("/api/**")` replace `redirectToHttps.requestMatchers`?**  
No. The first decides whether the chain processes the request; the second decides which requests inside the chain trigger redirects.

**6. Does `portMapper` open port 9443?**  
No. It helps construct HTTPS redirect URLs; HTTPS listeners and certificates are configured on the server or edge.

**7. Can WebFlux use Servlet's `HttpsRedirectConfigurer<HttpSecurity>`?**  
No. WebFlux uses `ServerHttpSecurity.HttpsRedirectSpec` and `ServerWebExchange`.

**8. Why can an app start looping on ingress after a DSL upgrade?**  
The backend may see browser HTTPS requests as internal HTTP; align redirect ownership and trusted forwarding.

**9. What does a `MockMvc` 302 test prove and fail to prove?**  
It proves an HTTP redirect decision inside a simulated security chain; it does not prove TLS handshakes/certificates, browser HSTS state, or production proxy behavior.

**10. Is HSTS just another `redirectToHttps` method?**  
No. HSTS is a browser policy learned over HTTPS; a redirect is a server response to an incoming HTTP request.

**11. Why is CSRF still required after switching HTTP to HTTPS?**  
TLS protects data in transit; it does not prove the user intentionally submitted a POST accompanied by browser cookies.

**12. When upgraded code fails to compile, what is the first step?**  
Identify the exact stack, artifacts, and versions, and check the Javadoc for the called overload. Never strip HTTPS redirects or disable CSRF just to get a green build.

## 31. Official Documentation by Version and API Layer

The references below are grouped by purpose to prevent copying snippets from the wrong major version or stack. Never rely on unversioned blog posts to determine API signatures.

### 31.1. Spring Security 5.x and 6.0–6.4

- [Spring Security 5.8.3 — HttpSecurity Javadoc](https://docs.spring.io/spring-security/site/docs/5.8.3/api/org/springframework/security/config/annotation/web/builders/HttpSecurity.html): Servlet `requiresChannel` and `portMapper`.
- [Spring Security 6.4.x — HttpSecurity Javadoc](https://docs.spring.io/spring-security/site/docs/6.4.x/api/org/springframework/security/config/annotation/web/builders/HttpSecurity.html): Servlet `requiresChannel`, before the new `redirectToHttps`.
- [Spring Security 5.8 milestone — ServerHttpSecurity Javadoc](https://docs.spring.io/spring-security/site/docs/5.8.0-M1/api/org/springframework/security/config/web/server/ServerHttpSecurity.html): WebFlux `redirectToHttps` overloads.
- [Spring Security 5.8 — HttpsRedirectSpec](https://docs.spring.io/spring-security/site/docs/5.8.0-RC1/api/org/springframework/security/config/web/server/ServerHttpSecurity.HttpsRedirectSpec.html): lists `Since: 5.1`.

### 31.2. Spring Security 6.5 and Migration to 7

- [Spring Security 6.5 — Servlet Redirect to HTTPS](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/http.html): configuring `redirectToHttps(withDefaults())`.
- [Spring Security 6.5 — HttpsRedirectConfigurer Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/config/annotation/web/configurers/HttpsRedirectConfigurer.html): lists `Since: 6.5`, `requestMatchers`, and `HttpsRedirectFilter`.
- [Spring Security 6.5 — HttpSecurity Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/config/annotation/web/builders/HttpSecurity.html): `requiresChannel`/`redirectToHttps` and `portMapper`.
- [Spring Security 6.5 — Reactive Redirect to HTTPS](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/http.html): `ServerHttpSecurity.redirectToHttps`.
- [Spring Security 6.5 — ServerHttpSecurity Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.html): deprecated no-arg overload and `Customizer` overload.
- [Spring Security 6.5 — Web Migrations for 7](https://docs.spring.io/spring-security/reference/6.5/migration-7/web.html): `redirectToHttps` replacing `requiresChannel`, PathPattern request matchers, login redirect URIs.

### 31.3. Spring Security 7.x and Related Topics

- [Spring Security 7.0 — Servlet Redirect to HTTPS](https://docs.spring.io/spring-security/reference/7.0/servlet/exploits/http.html).
- [Spring Security 7.1 — Reactive Redirect to HTTPS](https://docs.spring.io/spring-security/reference/7.1/reactive/exploits/http.html).
- [Spring Security — Current HttpSecurity API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/builders/HttpSecurity.html).
- [Spring Security — Current ServerHttpSecurity API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.html).
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html): configuring TLS listeners/certificates, **distinct from** Spring Security redirects.
- [Spring Framework — Forwarded Headers for Servlet](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Spring Framework — Forwarded Headers for WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers).
- [RFC 9110 — HTTP redirection semantics](https://www.rfc-editor.org/rfc/rfc9110.html#name-redirection-3xx).
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797).

**Conclusion:** For the same requirement—"every HTTP request must move to HTTPS"—**Servlet 6.4 uses `requiresChannel`, Servlet 6.5+ introduces the new `redirectToHttps`, and WebFlux had `redirectToHttps` early on while migrating from the parameterless overload to `Customizer`**. Choosing the right API for your version is only the first step. You must also verify **redirect ownership, TLS listeners, trusted schemes/hosts, matchers/chains, HSTS, cookies/sessions/CSRF, and the real HTTP contract** so a DSL change never turns into a redirect loop or a security vulnerability.
