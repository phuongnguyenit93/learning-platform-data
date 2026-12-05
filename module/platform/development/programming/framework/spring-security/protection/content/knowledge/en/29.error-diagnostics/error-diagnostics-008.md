# Duplicate CORS Headers or Mismatched Origin Configuration

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. The Problem: HTTP 200 Yet JavaScript Still Reports a CORS Error

Suppose the frontend runs at `https://app.example.com` and calls a Spring Boot API at `https://api.example.com`. Network shows:

~~~http
GET /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
~~~

The server actually succeeds and returns:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Origin: *
Content-Type: application/json

{"displayName":"Alice"}
~~~

Yet the browser forbids JavaScript from reading the response. Many tools display the two header lines merged as:

~~~http
Access-Control-Allow-Origin: https://app.example.com, *
~~~

This is **not** a valid way to allow two origins. `Access-Control-Allow-Origin` (*ACAO*) must represent **a single** permitted origin or the value `*` where appropriate, never a list of multiple origins. When both a Spring `CorsFilter` and a gateway inject ACAO, they can produce a response with **multiple values** even though each layer individually appears configured properly.

Another scenario:

~~~http
GET /api/profile
Origin: https://staging.app.example.com

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
~~~

This time ACAO is not duplicated, yet it **does not match the calling page's Origin**. The browser also refuses to let JavaScript read the response. The backend returning 200 does not alter the browser's CORS outcome.

### Learning Outcomes

After this lesson, you will be able to:

1. Read `Origin` and `Access-Control-Allow-*` headers accurately in both **preflight** and **actual responses**.
2. Distinguish duplicate ACAO, comma-joined ACAO lists, mismatched Origin, wildcard with credentials, and missing CORS headers.
3. Pinpoint which layer emitted duplicate headers: CDN/WAF, reverse proxy, API gateway, Spring MVC/WebFlux, `CorsFilter`/`CorsWebFilter`, or a custom filter.
4. Establish **one explicit CORS policy owner**, while preserving authentication, CSRF, and session protections.
5. Configure, test, and diagnose on both **Servlet** and **Reactive/WebFlux**, from HTTP clients to the browser.

## 2. The Right Mental Model: CORS Checks the Response, Not Just the Status

The browser performs its own check after receiving a cross-origin response. The server may have already processed the request before the browser decides whether JavaScript may read the response.

~~~mermaid
flowchart TD
    A[Page at Origin A calls API at Origin B] --> B{Does request need preflight?}
    B -- Yes --> C[OPTIONS with Origin and Access-Control-Request-*]
    C --> D{Preflight approved?}
    D -- No --> E[Browser never sends actual request]
    D -- Yes --> F[Browser sends actual request]
    B -- No --> F
    F --> G[API processes and returns HTTP response]
    G --> H{Does actual response satisfy CORS?}
    H -- No --> I[JavaScript cannot read response]
    H -- Yes --> J[JavaScript receives status/body per Fetch API]
~~~

**Two takeaways to remember:**

- A passing OPTIONS request is only permission to send; **the actual response also needs matching CORS headers**.
- An actual request may **have already modified data on the server** before the browser blocks reading the response. Never auto-retry a POST merely because `fetch` throws `TypeError` or the console reports CORS: you risk executing the action twice.

CORS errors are not solved by converting all POSTs to GET, disabling CSRF, or skipping authentication. CORS, authentication, CSRF, and authorization govern distinct security goals.

## 3. An Exact Origin Consists of Scheme, Host, and Port

Browsers send `Origin` on requests as **scheme + hostname + port**. When comparing against policy, do not match only hostname or subdomain.

| Frontend URL | Browser-Sent Origin (Illustrative) | Equals `https://app.example.com`? |
|---|---|---|
| `https://app.example.com/dashboard` | `https://app.example.com` | Yes |
| `http://app.example.com/dashboard` | `http://app.example.com` | No, different scheme |
| `https://app.example.com:8443/dashboard` | `https://app.example.com:8443` | No, different port |
| `https://staging.app.example.com` | `https://staging.app.example.com` | No, different host |
| `https://api.example.com` | `https://api.example.com` | No, different host |
| `https://app.example.com:443/dashboard` | Usually `https://app.example.com` | Default HTTPS port normalized |

An origin **has no trailing slash**:

~~~text
Valid origin form:
https://app.example.com

Not an origin:
https://app.example.com/
https://app.example.com/dashboard
https://app.example.com?mode=dev
~~~

Spring's `setAllowedOrigins(...)` policy should declare exact origins, never URLs with paths or trailing slashes expecting them to match equivalently.

### Same-Origin Differs from Same-Site

`https://app.example.com` and `https://api.example.com` are **cross-origin**, even though they are usually same-site under cookie rules when sharing scheme and registrable domain. A `SameSite=Lax` cookie may allow a same-site request, yet **CORS is still enforced** because the origins differ.

`SameSite` governs cookie transmission by site context; CORS governs JavaScript access to responses by origin. Never treat one policy as a substitute for the other.

## 4. Access-Control-Allow-Origin Rules: One Clear Value

Main forms:

| ACAO Response | Meaning/Assessment |
|---|---|
| `Access-Control-Allow-Origin: https://app.example.com` | Permits that exact origin if it matches the request |
| `Access-Control-Allow-Origin: *` | Permits reads on certain uncredentialed requests; invalid for credentialed CORS |
| Missing ACAO | Browser forbids JS from reading cross-origin responses where CORS applies |
| `Access-Control-Allow-Origin: https://app.example.com, https://admin.example.com` | **Invalid:** not a valid list header |
| Two identical or different ACAO lines | **Invalid:** multiple ACAO values do not become valid by being identical |
| `Access-Control-Allow-Origin: null` | Special value for serialized `null` origin; dangerous if allowed indiscriminately |

Do not use naive string checks like `origin.endsWith("example.com")` to permit domains. That can accidentally trust `attackerexample.com` or hosts outside your trust boundary. For named permitted origins, use an exact allowlist and framework matching.

### Duplicate ACAO Differs from List-Valued Headers

Headers such as `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` **can contain lists**:

~~~http
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: content-type,x-csrf-token
~~~

Never apply that list rule to ACAO. If you observe:

~~~http
Access-Control-Allow-Origin: https://app.example.com, *
~~~

do not try to split on commas in the frontend and pick one value. The browser enforces Fetch/CORS; fix **the source of the response headers**, not JavaScript parsing.

## 5. Credentials Make Wildcards Invalid as a Solution

Suppose an SPA uses session cookies:

~~~javascript
await fetch("https://api.example.com/api/profile", {
  credentials: "include"
});
~~~

Response:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

is not a valid credentialed CORS response. For credentialed requests, the server must allow a **specific origin** and, when allowing frontend reads, emit `Access-Control-Allow-Credentials: true`.

A better example:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Do not read "credentials" as meaning only session cookies.** In Fetch/CORS, credentials mode also encompasses HTTP authentication and client credentials per browser semantics. Having the frontend explicitly set an `Authorization` header can also trigger preflight; CORS policy and authentication must still be evaluated on the actual request.

### Wildcards in Other Headers

With credentials, wildcard values in other CORS headers (such as `Access-Control-Allow-Headers` or `Access-Control-Allow-Methods`) also follow specific Fetch rules and browser support nuances. **Prefer declaring exact methods/headers** rather than using `*` to loosen the whole policy. Do not assume ACAO wildcard rules apply identically to every header.

## 6. Why Would a Response Have Two ACAOs?

In real Spring Boot deployments, multiple layers may touch CORS simultaneously:

~~~mermaid
flowchart LR
    B[Browser] --> E[CDN / edge proxy]
    E --> G[Gateway / ingress]
    G --> S[Spring Security CORS]
    S --> M[Spring MVC or WebFlux]
    M --> C[Controller/custom filter]
    C --> G
    G --> E
    E --> B
~~~

Each layer can:

- **Overwrite** an existing header.
- **Append a value** to an existing header.
- **Forward** the backend's header and inject another one of its own.
- Handle only preflight without handling the actual response, or vice versa.

For example, Spring returns:

~~~http
Access-Control-Allow-Origin: https://app.example.com
~~~

After the gateway:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Origin: *
~~~

This indicates **overlapping CORS ownership**, not a need to give the endpoint `permitAll()` in Spring Security.

### Common Sources of Duplication

1. `http.cors(...)` alongside a separately registered servlet `CorsFilter` emitting headers without coordination.
2. Spring Security CORS plus Spring MVC `@CrossOrigin` or `WebMvcConfigurer#addCorsMappings`, plus a custom filter writing ACAO manually.
3. Spring Cloud Gateway or an nginx/Traefik/Envoy ingress injecting ACAO while Spring Boot also emits it.
4. A CDN rule or reverse-proxy `add_header` applying to every response, including responses already carrying ACAO from origin.
5. A global error handler injecting ACAO again on 401/403/500 responses.
6. One service proxying to another, preserving upstream ACAO and adding its own ACAO.

**Do not assume every combination of `@CrossOrigin` + `http.cors(...)` creates duplicate headers.** In standard integrated Spring MVC configs, Spring Security can consume MVC's own CORS metadata, producing a single valid ACAO. Duplication arises when **independent** layers/filters write headers without a shared contract.

## 7. Distinguishing Duplicate Headers from Mismatched Origin Using HTTP Evidence

| Network/Console Symptom | Strong Hypothesis | What to Verify |
|---|---|---|
| ACAO has two lines | Multiple layers writing the header | Compare Spring origin vs. public gateway |
| ACAO shows string `origin, *` | Values merged into an invalid list | Raw response headers at each hop |
| Single ACAO differs from request `Origin` | Wrong allowlist or wrong frontend hostname | Actual page URL and `Origin` header |
| ACAO is `*` while frontend uses `credentials: "include"` | Wildcard invalid for credentialed CORS | Fetch credentials + cookie/authorization context |
| Valid Origin, yet ACAO missing on 401/403 | Error response bypassed CORS or gateway stripped header | Error response source, filter order |
| OPTIONS passes, GET/POST hits CORS error | Actual response missing/wrong ACAO or ACAC | Inspect both responses separately |
| OPTIONS 403 `Invalid CORS request` | CORS processor ran and rejected | Allowed origins/methods/headers |
| OPTIONS 401/302 login | Auth ran before CORS or wrong chain | Selected security chain / filter order |
| Fails only in production | CDN/proxy/infrastructure CORS | Compare direct origin vs. public URL |
| Fails in only one browser or tab | Preflight cache, redirect, policy/extension | Fresh browser context, request ID |

Never diagnose from a single console error string alone. Browsers phrase messages differently for the same response, and JavaScript often generalizes network/TLS/CSP errors into `TypeError: Failed to fetch`.

## 8. Vary: Origin and Caching Do Not Turn ACAO into a List

When a CORS processor returns a different ACAO per request `Origin`, HTTP caches must know the response varies by `Origin`:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
~~~

For preflights, responses may also vary by:

~~~http
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
~~~

Or a single `Vary` line listing multiple field names. **Multiple or legitimately merged `Vary` values are completely different from duplicate ACAO headers.**

### Cache Hit Serving the Wrong Origin

~~~text
Request 1:
  Origin: https://app.example.com
  CDN caches response:
    ACAO: https://app.example.com

Request 2:
  Origin: https://admin.example.com
  CDN serves Request 1's cached response
    ACAO: https://app.example.com
~~~

Request 2 receives a **mismatched** ACAO. The Spring allowlist may not be wrong at all: the origin produced the right header, while the CDN cached the wrong variant.

**Solution:** review cache keys/`Vary`/cache bypass rules by data sensitivity and HTTP method; never add a second ACAO at the CDN to "patch" cached headers. For personalized APIs, also ensure responses containing user data are never shared-cached.

## 9. Preflight and Actual Response: Two Layers to Inspect Independently

Request with custom header:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

A valid response might be:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Then the actual POST:

~~~http
POST /api/profile HTTP/1.1
Origin: https://app.example.com
Cookie: SESSION=...
Content-Type: application/json
X-CSRF-TOKEN: ...
~~~

The POST response must still carry valid CORS headers:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

OPTIONS returning valid headers while POST gets a second ACAO from a gateway is a **bug strictly on the actual response path**. Conversely, duplicate ACAO on preflight stops the browser from **sending POST at all**, leaving no POST CSRF to diagnose.

### Requests Requiring No Preflight

A cross-origin GET without custom headers can be sent immediately by the browser, checking CORS only on the response. Hence **not seeing OPTIONS does not mean CORS issues cannot happen**.

## 10. Right Architecture: Designate One CORS Policy Owner

Before fixing, document **which layer decides allowed Origins and which layers only forward**:

| Approach | Owner | What Must Be Guaranteed |
|---|---|---|
| Spring Boot handles CORS itself | Spring Security CORS integration with MVC/Reactive source | Gateway/CDN does not independently append ACAO |
| Gateway handles preflight and actual responses | Gateway with a reviewed allowlist | Spring emits no conflicting ACAO; gateway covers both success and error responses |
| BFF/same-origin proxy | Frontend and API share one public origin | No browser CORS between frontend and BFF, though auth/CSRF/headers remain required |
| Multi-origin API partitioning | Per-route/service policies with clear ownership | No global catch-all filter injecting headers onto all responses |

### No Single Answer Fits Every System

For instance, a public API may want ACAO `*` for **uncredentialed** requests while an account API allows only one specific frontend. If a gateway forces one global ACAO across both, conflicts easily appear.

**Operational recommendation:** designate one policy owner per hostname/path, document the contract, and test via **public URLs**. Layers that do not own CORS must **never add or duplicate `Access-Control-Allow-*` headers**.

### Distinguish Two Different Cases

- **One config source, multiple framework entry points reading it:** can be valid integration (e.g. Spring Security reading CORS metadata from Spring MVC).
- **Two independent writers emitting response headers:** produces duplicate ACAO even if both specify the exact same allowed origin.

The goal is eliminating **two independent header writers**, not blindly deleting every annotation/filter without understanding the flow.

## 11. Spring Security Servlet: Configuring One Explicit CorsConfigurationSource

Example Spring Boot Servlet app using session cookies between frontend `https://app.example.com` and API `https://api.example.com`:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ServletCorsSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://staging.app.example.com"
        ));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.cors(Customizer.withDefaults());
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().authenticated()
        );
        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This illustrates Spring Security Servlet with a single `CorsConfigurationSource` bean. If the API uses Bearer instead of form login, swap the authentication setup per design; **do not disable CSRF by default** across all APIs if cookies/sessions or ambient browser credentials remain in use.

### Why Do Two Origins in allowedOrigins Not Produce a List-Shaped ACAO?

`setAllowedOrigins(List.of(A, B))` is a **server-side allowlist to match against**, not an instruction to emit two ACAOs. For a request carrying:

~~~http
Origin: https://staging.app.example.com
~~~

the CORS processor selects **the single matching Origin** and returns:

~~~http
Access-Control-Allow-Origin: https://staging.app.example.com
~~~

It does not return `https://app.example.com, https://staging.app.example.com`.

### Conditions Still Requiring Verification

- The frontend Origin is actually in the allowlist and formatted as an origin (no path/trailing slash).
- `/api/**` matches the actual path Spring receives after reverse proxy/context path.
- The security chain selects the right `CorsConfigurationSource`; multi-chain apps may need explicit sources per chain.
- Gateway/proxy does not inject a second ACAO.
- Error responses from authentication/CSRF/authorization also carry valid CORS headers so the frontend can distinguish HTTP statuses without unintended access expansion.

**Never treat missing ACAO on 401/403 as a reason to mark an endpoint `permitAll()`.** Fix CORS ordering and ensure error responses traverse the filter chain properly.

## 12. Servlet: Do @CrossOrigin, WebMvcConfigurer, and http.cors Necessarily Conflict?

Spring MVC can declare CORS on controllers:

~~~java
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
class PublicCatalogController {

    @CrossOrigin(origins = "https://app.example.com")
    @GetMapping("/api/public/catalog")
    Map<String, String> catalog() {
        return Map.of("status", "ready");
    }
}
~~~

Or globally via MVC:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class MvcCorsConfig implements WebMvcConfigurer {

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.com")
            .allowedMethods("GET", "POST")
            .allowedHeaders("Content-Type", "X-CSRF-TOKEN")
            .allowCredentials(true);
    }
}
~~~

**These two examples show alternative options, not a requirement to copy both together.** When MVC defines CORS metadata, Spring Security can integrate it via `http.cors(...)` depending on bean setup, version, and Spring MVC usage. Do not automatically blame `@CrossOrigin` + `http.cors(...)` as a "duplicate bug" — look for **multiple independent layers writing ACAO**.

### Case Prone to Causing Duplicates

A developer adds a custom servlet filter:

~~~java
import jakarta.servlet.*;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class UnreviewedCorsHeaderFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        HttpServletResponse http = (HttpServletResponse) response;

        // ANTI-PATTERN: can produce duplicate ACAO.
        http.addHeader("Access-Control-Allow-Origin", "*");
        chain.doFilter(request, response);
    }
}
~~~

In the Servlet API, `addHeader` **appends** a value alongside existing values. If Spring's `CorsFilter` emits `Access-Control-Allow-Origin: https://app.example.com`, the custom filter causes the browser to see duplicate ACAOs. **Never use such a filter in production.**

Replacing `addHeader` with `setHeader` does not make the policy right either: it only prevents duplication within **one response owned by the filter**, while potentially overwriting the valid Origin computed by the security processor with a wrong value. The right fix is **removing the duplicate header writer**, clarifying CORS ownership, and testing the policy.

## 13. Multiple CorsConfigurationSource Beans and Multiple SecurityFilterChains

In Servlet, an application may define:

~~~text
SecurityFilterChain 1: /api/** -> SPA API CORS
SecurityFilterChain 2: /admin/** -> separate admin CORS or same-origin
SecurityFilterChain 3: web form fallback
~~~

Points to investigate:

1. Are `@Order` and `securityMatcher` on each chain designed for **both OPTIONS and actual methods**?
2. Which CORS source does each chain use? Do multiple beans of the same type make auto-detection ambiguous?
3. Does a catch-all security chain match first across all routes with a different policy?
4. Does an MVC controller/source inject a policy that differs from the selected security chain?
5. Does a gateway route `/api/**` and `/admin/**` with a global policy different from the backend?

### Explicitly Wiring Sources When Multiple Policies Exist

In modern Servlet configs, you can inject explicitly:

~~~java
@Bean
SecurityFilterChain apiChain(HttpSecurity http,
                             CorsConfigurationSource apiCors)
        throws Exception {
    http.securityMatcher("/api/**");
    http.cors(cors -> cors.configurationSource(apiCors));
    http.authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated()
    );
    return http.build();
}
~~~

This illustrates **injecting the exact source for a chain**; when multiple beans of the same type exist, use `@Qualifier` or explicit bean names to avoid ambiguity. Verify the bean sets proper `allowedOrigins`/methods/headers and that auth/CSRF/session filters align with your threat model.

**Using the wrong CORS source does not always produce duplicate ACAO** — it can also produce a single ACAO that mismatches the Origin or a 403 preflight. Classify the exact symptom.

## 14. Spring Reactive/WebFlux: Sources and Placement of CORS Processing

Reactive uses different classes from Servlet:

| Servlet | Reactive/WebFlux |
|---|---|
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity` | `ServerHttpSecurity` |
| `CorsFilter` | `CorsWebFilter` or reactive security CORS integration |
| `org.springframework.web.cors.UrlBasedCorsConfigurationSource` | `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource` |
| `HttpServletRequest` | `ServerWebExchange` |
| `MockMvc` | `WebTestClient` |

Suppose a WebFlux endpoint under `/api/**` has a CORS source:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class ReactiveCorsConfig {

    @Bean
    CorsConfigurationSource reactiveCorsConfigurationSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.com",
            "https://staging.app.example.com"
        ));
        policy.setAllowedMethods(List.of("GET", "POST", "PUT"));
        policy.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
        ));
        policy.setAllowCredentials(true);
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
~~~

### Attaching the CORS Source to a Reactive Security Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http,
            CorsConfigurationSource reactiveCorsConfigurationSource) {
        http.cors(cors -> cors
            .configurationSource(reactiveCorsConfigurationSource));
        http.authorizeExchange(auth -> auth
            .pathMatchers("/api/public/**").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll()
        );
        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

These Java APIs illustrate configuration for compatible Spring Security WebFlux versions. With Spring Session Reactive or Reactive gateways, verify which beans and CORS sources are actually active. **Do not accidentally import the Servlet source** into reactive security configuration.

## 15. Global CorsWebFilter + ServerHttpSecurity.cors: Avoid Emitting Headers Twice

WebFlux also allows registering a `CorsWebFilter`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.CorsWebFilter;

@Bean
CorsWebFilter corsWebFilter(CorsConfigurationSource source) {
    return new CorsWebFilter(source);
}
~~~

**Do not automatically add this filter to an app that already integrates CORS in the security chain**, assuming browsers will accept extra ACAOs. When global `CorsWebFilter`, Security CORS integration, WebFlux handler mapping CORS, and gateway CORS coexist, inspect order, policies, and **who actually writes the header**.

Having two CORS mechanisms does not always guarantee duplicate headers: one processor may short-circuit preflight early, or another may detect an existing header or not run. **The ultimate test is inspecting actual headers on both preflight and actual responses.**

### Custom WebFilter Can Overwrite Incorrectly

Code like:

~~~java
exchange.getResponse().getHeaders()
    .add("Access-Control-Allow-Origin", "*");
~~~

in a custom `WebFilter` or error handler can append an ACAO value onto a response already populated by the CORS processor. Do not "fix" this by sprinkling `.set(...)` in multiple places. Remove header writers that do not belong to the CORS owner.

## 16. Origin Patterns, Wildcard Subdomains, and null Origin

In Spring, `CorsConfiguration` can support `allowedOriginPatterns` for flexible patterns instead of an exact `allowedOrigins` list.

~~~java
CorsConfiguration cors = new CorsConfiguration();
cors.setAllowedOriginPatterns(List.of(
    "https://*.example.com"
));
cors.setAllowCredentials(true);
~~~

This is an **example of configuration capability, not a default recommendation**. With credentials, such a broad pattern can admit untrusted subdomains (preview sites, user-content hosts, subdomain takeovers). Spring can emit the **specific matched origin** rather than the literal pattern in ACAO, yet a technical pattern match does not guarantee every matched origin is safe.

### Prefer an Explicit Origin List

~~~java
cors.setAllowedOrigins(List.of(
    "https://app.example.com",
    "https://admin.example.com"
));
~~~

If review/deploy environments spin up dynamic subdomains, design a managed, revocable origin allowlist. Never use `setAllowedOriginPatterns(List.of("*"))` on endpoints with session credentials just to "stop CORS".

### Origin: null Is a Special Case

Browsers may serialize `Origin` as `null` in opaque origin contexts such as sandboxed iframes or file URLs:

~~~http
Origin: null
~~~

**Do not allow `Access-Control-Allow-Origin: null` by default on sensitive APIs.** Many untrusted sources can produce an opaque origin, so "allowing null" does not mean trusting only a specific local file.

### Custom String Expressions Do Not Replace Origin Parsers

If you hand-write CORS checks:

~~~java
if (origin.endsWith("example.com")) {
    // Anti-pattern: suffix string matching is unsafe.
}
~~~

a hostname outside your trust boundary can pass under certain conditions. Use the framework's built-in CORS mechanism, exact origins, or tightly constrained, reviewed patterns.

## 17. Access-Control-Allow-Credentials Header and Error Response Variants

In credentialed responses, the header:

~~~http
Access-Control-Allow-Credentials: true
~~~

must have the exact expected syntax; never treat forms like:

~~~http
Access-Control-Allow-Credentials: True
Access-Control-Allow-Credentials: true, true
~~~

as equivalent. When multiple layers inject `Access-Control-Allow-Credentials`, duplicated or merged values can also cause browser rejection.

### 401/403/500 Responses Are Still CORS Responses

If an actual API request carries a valid Origin yet an authentication filter returns 401 before custom CORS middleware runs, the browser may surface a **CORS error** instead of letting JavaScript read HTTP 401. That leaves the frontend unable to tell whether to prompt for login or report a network failure.

A proper configuration should:

- Process CORS at the right position before authentication/authorization.
- Allow valid Origins to read error responses with matching CORS headers, **without exposing more sensitive details than necessary**.
- Preserve real 401/403 statuses from authentication/authorization rather than converting them to 200 to hide errors.
- Ensure gateway/CDN error responses do not append ACAO `*` alongside an already computed ACAO.

### Do Not Sprinkle ACAO into Every Exception Handler

A `@ControllerAdvice` or `ErrorWebExceptionHandler` injecting ACAO to "fix CORS on 500 errors" can conflict with the security filter's policy. Let the **CORS owner** handle headers cleanly across all response paths, and test both successes and failures.

## 18. DevTools: Inspect Both Origin and ACAO on Each Request

In browser DevTools → Network, start with a reproducible failing request. Enable Preserve log across redirects so preflight or login responses aren't lost. Record:

| Location | Fields to Inspect | Meaning |
|---|---|---|
| Active document | Real URL, scheme/host/port | What is JavaScript's Origin? |
| OPTIONS request (if any) | `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers` | What is the browser asking permission for? |
| OPTIONS response | Status, ACAO, Allow-Methods, Allow-Headers, ACAC | Did the browser approve preflight? |
| Actual request | `Origin`, method, URL, Cookie/Authorization presence | Was the real request sent? |
| Actual response | ACAO, ACAC, status, `Vary` | Why couldn't JS read the response? |
| Redirect/error response | `Location`, ACAO, response source | Are headers wrong only on error/redirect branches? |

### Do Not Look Only at Headers Merged by DevTools

Tools may render duplicate ACAO lines as one comma-separated line. Some browsers report messages like "multiple values" or "not equal to the supplied origin". When investigating:

1. Record the exact `Origin` of **the failing request**.
2. Record the count and exact format of ACAO in **its corresponding response**, never taking ACAO from another request.
3. Compare `https://app.example.com` against `http://app.example.com`, `https://staging.app.example.com`, and the actual port.
4. Verify `Access-Control-Allow-Credentials` is accurate for credentialed flows.
5. If GET succeeds while POST fails, inspect **OPTIONS, POST, and POST's response** step by step.

**If OPTIONS is absent**, the request may not require preflight, the browser may have cached preflight, or CSP/mixed content/network blocked it before sending. Do not treat "no OPTIONS" as proof that the CORS policy wasn't used.

### Never Share Raw Secrets

In Network screenshots or technical logs, redact `Cookie`, `Authorization`, CSRF header values, and personal data. Diagnosing CORS requires only **header names, Origin, status, ACAO/ACAC, path, and request ID**. Never capture Bearer tokens or session IDs.

## 19. Curl: Reproducing Preflight with Exact Headers

In an authorized lab, simulate the preflight a browser sends:

~~~bash
curl -i -X OPTIONS 'https://api.example.com/api/profile' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
~~~

When the response is:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Origin: *
Access-Control-Allow-Methods: GET,POST,PUT
~~~

the duplicate ACAO bug is already visible on preflight. Locate the owner at the response layer.

### Mismatched Origin Control Check

~~~bash
curl -i -X OPTIONS 'https://api.example.com/api/profile' \
  -H 'Origin: https://staging.app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
~~~

If the staging origin is not allowlisted, the framework may return `403 Invalid CORS request` or a response the browser rejects; **this may be the right security decision**, not something you always want to turn into 200.

### Do Not Inject Credentials into Preflight

Browser CORS preflights do not carry actual-request Cookies or Bearer credentials:

~~~http
Origin: https://app.example.com
Access-Control-Request-Headers: authorization,x-csrf-token
~~~

Here the browser is only asking whether it may later send the **header names** `Authorization` and `X-CSRF-TOKEN`; preflight sends no secret values.

### Curl Does Not Enforce CORS Like a Browser

`curl` getting 200 and printing JSON is an HTTP client result; it **does not prove a browser permits cross-origin JavaScript to read it**. To conclude, combine curl response headers with DevTools/Playwright.

Avoid `-L` when checking for 301/302 preflight redirects because it hides the initial response. Never add `-k` to skip TLS checks as a "CORS fix"; diagnose and fix certificate/TLS errors separately.

## 20. Comparing Spring Origin Against Public Path to Find the Header-Adding Layer

This is the single most important check for **infrastructure-caused duplicate ACAO**.

~~~text
Browser
  -> https://api.example.com  (public CDN/gateway)
  -> http://spring-service:8080  (internal origin)
~~~

In an authorized test environment, send the **exact same method, path, Origin, and ACR headers** to both endpoints:

| Observation | Interpretation |
|---|---|
| Origin returns 1 ACAO, public returns 2 ACAOs | An upstream edge/gateway layer appended a header |
| Origin already returns 2 ACAOs | Investigate Spring/custom filters/handlers or an inner proxy near origin |
| Origin returns right ACAO, public returns wrong ACAO | Gateway rewrite/override or caching |
| Origin OPTIONS returns 200, public returns 401/403/405 | Edge/proxy likely blocks preflight before CORS |
| Both origin and public are clean, browser still fails | Check real URL/Origin, credentials, CSP, redirects, and browser behavior |

**Never use a "direct origin URL" arbitrarily in production** if it bypasses authentication or network boundaries. Test only in staging or authorized admin paths using proper DNS/routing. If direct origin access is unavailable, compare controlled access logs and header snapshots at the proxy.

### Match Host and Path Accurately

When a proxy alters host or path, a request sent directly to origin via an internal URL may hit a different virtual host or security chain than public traffic. To keep the comparison valid:

1. Record the public URL and upstream route.
2. Ensure the final path received by Spring is equivalent.
3. If needed, supply forwarded/Host headers **only in authorized test environments** within trust boundaries.
4. Compare the same Origin and CORS policy version.
5. Match responses by request ID rather than comparing two requests that hit different routes.

## 21. Duplication Only Appears on 401/403/500 or Redirects

A system might behave like this:

~~~text
GET /api/public/ping -> 200 + valid ACAO (Spring)
GET /api/profile     -> 401 + duplicate ACAO (Gateway error handler)
POST /api/profile    -> 403 + missing ACAO (Security entry point before CORS)
~~~

Testing only the 200 happy path will miss bugs on error responses.

### Test Matrix to Build

| Response Branch | Verification Goal |
|---|---|
| Public GET success | Single valid ACAO |
| Authenticated GET missing session | Real 401/302, valid ACAO if origin is allowed |
| POST with session but missing CSRF | Real CSRF 403, no second ACAO added |
| User missing permissions | Real authorization 403, browser reads status per CORS contract |
| Controller validation 400 | ACAO preserved when error handler returns body |
| Internal error 500 | Does not reflect arbitrary Origins or leak exceptions |
| Redirect 301/302/307/308 | Sensible `Location`/canonical URL, preflight does not rely on redirects |

Note: an HTTP error response carrying valid CORS headers **does not mean** the browser or frontend gained business access; it merely allows the frontend to read the error status/body safely per policy.

### Safety Rule

Never add:

~~~http
Access-Control-Allow-Origin: *
~~~

to every proxy error response to mask failures. If the response already carries a valid ACAO, a gateway appending wildcard can **make the error worse**; with credentials, wildcard is flatly invalid.

## 22. MockMvc: Asserting ACAO Has Exactly One Value

Assume the Servlet app has `CorsConfigurationSource` and `SecurityFilterChain` from section 11. When testing, **do not assert only `getHeader()` returning the expected origin**, because that can miss multiple values.

~~~java
import java.util.Collection;
import org.springframework.test.web.servlet.MvcResult;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

MvcResult result = mockMvc.perform(options("/api/profile")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
            "content-type,x-csrf-token"))
    .andExpect(status().isOk())
    .andReturn();

Collection<String> acao = result.getResponse()
    .getHeaders("Access-Control-Allow-Origin");

assertEquals(1, acao.size(), "ACAO must be single-valued");
assertEquals("https://app.example.com",
    acao.iterator().next(), "ACAO must match request Origin");
~~~

This example expects Spring's default `CorsFilter` to return HTTP 200 on preflight; if a custom CORS handler returns 204, adjust the status assertion to match your contract. Check both `Collection.size() == 1` and **exact value**: if a proxy merged two ACAOs into one comma-containing string, checking size alone is insufficient.

### Testing Another Allowed Origin and a Disallowed Origin

~~~java
// Permitted in the example configuration.
MvcResult staging = mockMvc.perform(options("/api/profile")
        .header("Origin", "https://staging.app.example.com")
        .header("Access-Control-Request-Method", "POST"))
    .andExpect(status().isOk())
    .andReturn();

assertEquals("https://staging.app.example.com",
    staging.getResponse().getHeader("Access-Control-Allow-Origin"));

// Not in allowlist.
mockMvc.perform(options("/api/profile")
        .header("Origin", "https://untrusted.example.net")
        .header("Access-Control-Request-Method", "POST"))
    .andExpect(status().isForbidden());
~~~

The final test assumes standard Spring `CorsFilter` returning 403 for an invalid Origin. If a custom processor/gateway returns another status, verify the real policy **denies browser approval** rather than forcing identical error codes everywhere.

### Testing Different Scheme/Port Origins

~~~java
mockMvc.perform(options("/api/profile")
        .header("Origin", "http://app.example.com")
        .header("Access-Control-Request-Method", "POST"))
    .andExpect(status().isForbidden());

mockMvc.perform(options("/api/profile")
        .header("Origin", "https://app.example.com:8443")
        .header("Access-Control-Request-Method", "POST"))
    .andExpect(status().isForbidden());
~~~

These two negative cases catch bugs that hostname-only checks miss. Never use `allowedOriginPatterns("*")` to make them pass implicitly.

## 23. MockMvc: Testing Actual Responses and CSRF Failures Independently

Assume demo controller `POST /api/profile` returns 204 when permitted:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

MvcResult ok = mockMvc.perform(post("/api/profile")
        .header("Origin", "https://app.example.com")
        .with(user("alice").roles("USER"))
        .with(csrf())
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent())
    .andReturn();

assertEquals(1, ok.getResponse()
    .getHeaders("Access-Control-Allow-Origin").size());
assertEquals("https://app.example.com", ok.getResponse()
    .getHeader("Access-Control-Allow-Origin"));

MvcResult csrfDenied = mockMvc.perform(post("/api/profile")
        .header("Origin", "https://app.example.com")
        .with(user("alice").roles("USER"))
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden())
    .andReturn();

assertEquals("https://app.example.com", csrfDenied.getResponse()
    .getHeader("Access-Control-Allow-Origin"));
~~~

**Conditions:** the project includes `spring-security-test`, MockMvc wires Spring Security filters, the endpoint exists, auth/authorization permits the demo user, and the controller returns 204. This snippet goes inside an existing test method, not as a standalone compiling class.

If ACAO is missing on a custom 403, inspect CORS filter order or whichever handler wrote the response; **do not fix by disabling CSRF**. Also note `with(csrf())` does not prove a real browser can fetch CSRF tokens; prove that with `GET token → POST` sharing cookies/session.

## 24. Single ACAO with Wrong Origin Due to Caching or Multiple Environments

An easily misunderstood bug:

~~~http
Origin: https://preview-123.app.example.com

Access-Control-Allow-Origin: https://app.example.com
~~~

There is no duplicate ACAO. Possibilities:

- Frontend preview origin is not yet allowlisted.
- Spring/gateway environment variables contain only the production origin.
- A proxy served a cached response built for the production Origin.
- A canonical redirect shifted the request to another host/port.
- An error handler hard-codes a default origin, ignoring the request's valid Origin.

**Verification test:** call OPTIONS and actual GET from each allowed origin; compare ACAO at Spring origin vs. public CDN; inspect `Vary: Origin`, cache status, and config version. Add preview origins only via a reviewed process rather than opening all of `https://*.example.com` if untrusted subdomains exist.

## 25. WebTestClient: Testing ACAO in Reactive/WebFlux

With the Reactive setup from section 14, a preflight needs no mock authentication:

~~~java
import java.util.List;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import static org.junit.jupiter.api.Assertions.assertEquals;

EntityExchangeResult<byte[]> preflight = webTestClient.options()
    .uri("/api/profile")
    .header("Origin", "https://app.example.com")
    .header("Access-Control-Request-Method", "POST")
    .header("Access-Control-Request-Headers",
        "content-type,x-csrf-token")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .returnResult();

List<String> allowOrigin = preflight.getResponseHeaders()
    .getOrEmpty("Access-Control-Allow-Origin");
assertEquals(List.of("https://app.example.com"), allowOrigin);

// Origin not on the approved list.
webTestClient.options()
    .uri("/api/profile")
    .header("Origin", "https://untrusted.example.net")
    .header("Access-Control-Request-Method", "POST")
    .exchange()
    .expectStatus().isForbidden();
~~~

As in Servlet, this assumes Spring's default CORS processor returns 200 for valid preflight and 403 for invalid Origin. If the stack customizes CORS handler statuses, adapt the HTTP status assertion while still verifying **the browser is denied for wrong Origins**.

### Read the Full Header List, Not Just the First Value

`getResponseHeaders().getOrEmpty("Access-Control-Allow-Origin")` returns all values WebTestClient sees. Comparing against `List.of(expectedOrigin)` catches all three issues:

- Two separate header values.
- One value merged into `expectedOrigin, *`.
- A single ACAO that mismatches the origin.

Tests observing only the mock/reactive response **cannot catch ACAOs appended by a gateway after Spring**. For production issues, add tests over the public HTTP URL.

## 26. WebTestClient: Actual Responses, CSRF, and Errors Not Masked by CORS

Assume WebFlux has `POST /api/profile` returning 204 when the user is authorized with a valid CSRF token:

~~~java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

EntityExchangeResult<byte[]> ok = webTestClient
    .mutateWith(mockUser("alice").roles("USER"))
    .mutateWith(csrf())
    .post()
    .uri("/api/profile")
    .header("Origin", "https://app.example.com")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isNoContent()
    .expectBody()
    .returnResult();

assertEquals(List.of("https://app.example.com"),
    ok.getResponseHeaders()
        .getOrEmpty("Access-Control-Allow-Origin"));

EntityExchangeResult<byte[]> denied = webTestClient
    .mutateWith(mockUser("alice").roles("USER"))
    .post()
    .uri("/api/profile")
    .header("Origin", "https://app.example.com")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isForbidden()
    .expectBody()
    .returnResult();

assertEquals(List.of("https://app.example.com"),
    denied.getResponseHeaders()
        .getOrEmpty("Access-Control-Allow-Origin"));
~~~

Assumes the route has a controller accepting JSON and returning 204 after authorization and CSRF validation, with `spring-security-test` configured. For stateless Bearer-only APIs or custom denial handlers, adjust tests to match the auth contract. **Valid CORS does not mean POST without CSRF should succeed.**

### Minimal Lab Controller Fixture

~~~java
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiLabController {
    @GetMapping("/api/public/ping")
    Map<String, String> ping() {
        return Map.of("status", "ok");
    }

    @PostMapping("/api/profile")
    ResponseEntity<Void> update(@RequestBody Map<String, String> body) {
        // Test environment only; performs no real data writes.
        return ResponseEntity.noContent().build();
    }
}
~~~

Never copy this demo controller to production without validation and resource-level authorization. CSRF protects against browser-credentialed cross-site attacks, not missing resource-ownership checks.

## 27. Playwright: Verifying Whether the Browser Actually Reads the Response

An HTTP client can receive 200 even when CORS headers are invalid. For browser E2E, place frontend and API on **two real origins** over HTTPS with valid test certificates. Example:

~~~text
Frontend: https://app.example.test/test-page
API:      https://api.example.test/api/public/ping

Spring/Gateway lab CORS allowlist:
  https://app.example.test
~~~

These hostnames are lab examples configured by the QA team; they do not exist automatically. If reusing configs from earlier sections, update the allowlist **in the lab environment** to match.

### Testing a Valid Origin

~~~javascript
import { test, expect } from "@playwright/test";

test("valid frontend origin can read API", async ({ page }) => {
  await page.goto("https://app.example.test/test-page");

  const result = await page.evaluate(async () => {
    const response = await fetch(
      "https://api.example.test/api/public/ping",
      {
        method: "GET",
        // Custom header solely to trigger preflight in the lab:
        headers: { "X-CSRF-TOKEN": "lab-placeholder" }
      }
    );
    return {
      status: response.status,
      body: await response.json()
    };
  });

  expect(result.status).toBe(200);
  expect(result.body.status).toBe("ok");
});
~~~

This test assumes `/test-page` is not blocked by CSP `connect-src` from calling the API and the policy allows `X-CSRF-TOKEN`; the ping API does not treat the placeholder token as CSRF proof. It purely measures the **browser's ability to send and read a cross-origin GET** after preflight.

### Testing a Disallowed Origin

~~~javascript
import { test, expect } from "@playwright/test";

test("invalid origin cannot read response", async ({ page }) => {
  await page.goto("https://untrusted.example.test/test-page");

  const blocked = await page.evaluate(async () => {
    try {
      await fetch("https://api.example.test/api/public/ping", {
        headers: { "X-CSRF-TOKEN": "lab-placeholder" }
      });
      return false;
    } catch {
      return true;
    }
  });

  expect(blocked).toBe(true);
});
~~~

A rejected `fetch` **can also stem from DNS, TLS, CSP, or networking**, not just CORS. For negative tests, correlate browser Console/Network and API/gateway access logs to prove the cause. Never conclude the CORS policy is right solely from seeing `blocked === true`.

### Testing Duplicate Headers Through a Gateway

In a **lab environment where a gateway intentionally appends a duplicate ACAO**, the exact same valid-Origin test must fail in the browser; once the duplicate header writer is removed from the gateway, the test passes. Never test with browser web security disabled or CORS-bypass extensions: doing so defeats the very mechanism under test.

**Limitation of Playwright request events:** preflights are cached and surfaced differently across browser engines; avoid assertions strictly requiring Playwright to intercept OPTIONS as a regular request event. Use browser `fetch` to verify behavior and proxy logs/curl to verify preflight headers.

## 28. Infrastructure CORS Bugs Invisible to MockMvc

A production topology:

~~~text
Browser
  -> CDN cache
  -> WAF
  -> API gateway
  -> Spring Boot API
~~~

Characteristic incidents:

1. CDN or ingress appends ACAO onto a response that already carries ACAO.
2. Gateway handles OPTIONS itself, while upstream Spring emits a different ACAO on the actual response.
3. WAF generates a 403 response with ACAO `*` instead of the allowed origin.
4. HTTP/2 or a reverse proxy folds multiple header lines into one comma-separated string.
5. CDN caches one ACAO variant and serves it to a different Origin.
6. A post-login redirect causes the frontend to call the API at a different hostname/port absent from the allowlist.
7. A rule applies only to `/api/v1/**`, while the new release uses `/api/v2/**`.
8. Gateway strips `Vary: Origin` or CORS headers on error branches.

### Investigation Principles

- **Compare original Spring and public responses** using identical request metadata.
- Record the CORS config version at each layer.
- Determine whether the gateway *adds*, *sets*, *appends*, *preserves*, or *strips* headers.
- Test both **OPTIONS and actual responses** through the public path.
- After removing a duplicate header writer, confirm disallowed origins remain rejected.
- Avoid business side effects during POST tests when unnecessary; start with GET ping or safe fixtures.

A Spring code change cannot fix an ACAO added by a CDN **after Spring already returned its response**. Fix only the layer proven to be the fault source.

## 29. CSP, HTTPS, and Proxy Redirects Can Also Surface as CORS Errors

A frontend with CSP:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self'
~~~

calling `https://api.example.com` from `https://app.example.com` can be blocked by the browser before sending because `connect-src` disallows the API origin. In that case, **there is no HTTP ACAO response to analyze**.

Other scenarios:

- An HTTP API called from an HTTPS document is blocked by mixed-content policy or upgraded by the browser.
- Preflight receives a redirect from HTTP to HTTPS or `/api/profile` to `/api/profile/`.
- Certificate/TLS handshake fails.
- A service worker returns a response differing from the real network API.
- A browser extension or enterprise policy blocks the request.

**Separate via evidence:** check whether a real Network request appears, whether Console cites CSP/mixed content/TLS vs. ACAO mismatch, the redirect chain, and the public origin. Do not relax CORS when the failure occurs before the CORS layer.

### CORS Does Not Replace CSP

`connect-src` controls where a document may connect, while CORS controls cross-origin response reading. A request must satisfy **both** where applicable. Never add `'unsafe-inline'` CSP or disable HSTS to fix duplicate ACAO.

## 30. Cookies/Sessions and CSRF: Why Valid ACAO Is Still Not Enough

A credentialed SPA:

~~~javascript
const response = await fetch("https://api.example.com/api/profile", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({displayName: "Alice"})
});
~~~

Once CORS is fixed:

| Situation | Possible Outcome | What to Fix |
|---|---|---|
| Session cookie omitted due to `Domain`/`Path`/`SameSite`/`Secure` | 401/302 login or CSRF 403 | Cookie/session/credentials; do not loosen CORS |
| JS fails to send a valid CSRF header | 403 from CSRF filter | Bootstrap token in the right context |
| Stale token after login/logout | 403 CSRF | Fetch fresh token while keeping the right session |
| User lacks permissions | 403 authorization | Role/scope/ownership; do not disable CSRF |
| HTTP firewall rejects URL | 400 or custom rejection | Fix canonical URL/request |
| Everything valid, controller runs | 2xx/3xx/4xx per business logic | Test response/side effects |

**Be careful:** when CORS fails, the actual POST may **have already executed** while the browser merely blocked reading the response. Never auto-retry payment/order POSTs to "fix" a CORS error; verify business state and use idempotency controls where appropriate.

### Fetch Credentials Do Not Bypass Cookie Policy

`credentials: "include"` allows the browser to send credentials cross-origin when cookies qualify, yet it **never bypasses** `Secure`/`SameSite`/`Domain`/`Path`, third-party cookie restrictions, or CORS.

Never use wildcard ACAO to "make cookies travel". ACAO controls response readability; cookie policy belongs to a different layer.

## 31. Scenario A — Spring Emits One ACAO, Nginx/Gateway Appends a Second ACAO

**Symptom:** local Spring Boot and MockMvc tests pass; staging behind a reverse proxy triggers browser errors about multiple ACAO values.

~~~text
Spring origin:
  HTTP 200
  Access-Control-Allow-Origin: https://app.example.com

Public HTTPS gateway:
  HTTP 200
  Access-Control-Allow-Origin: https://app.example.com
  Access-Control-Allow-Origin: *
~~~

**Evidence to collect:** same GET/OPTIONS request with identical Origin/path; compare response headers at Spring origin vs. public URL. In gateway config, locate global ACAO-adding rules, especially rules applying to every status code or inside error handlers.

**Proper fix:** designate either Spring **or** the gateway as the route's CORS owner and remove the duplicate header writer. If the gateway merely forwards, preserve Spring's ACAO without appending. If the gateway handles CORS, enforce its policy consistently across preflight, actual, and error responses while stopping Spring from emitting conflicting headers.

**Regression tests:**

1. OPTIONS for a valid Origin returns **exactly one** ACAO.
2. Public GET returns exactly one ACAO.
3. 401/403/500 responses do not add wildcards or second values.
4. Disallowed Origins are rejected by the browser.
5. Playwright from the real frontend origin can read the response when allowed.

**Do not fix** by switching Spring's ACAO to `*`: the gateway still appends another value and credentialed policy breaks further.

## 32. Scenario B — Staging Frontend Has a Different Origin from Production; Policy Allows Only Production

**Symptom:** production frontend works; staging/preview hits CORS errors even though the API returns 200.

~~~text
Browser:
  Origin: https://staging.app.example.com

API response:
  Access-Control-Allow-Origin: https://app.example.com
~~~

**Analysis:** ACAO has a single value, yet it **does not match**. Possible causes:

- `allowedOrigins` omits the staging origin.
- Deployment environment variables were not updated.
- Preview frontend uses a different port or scheme from the policy.
- Proxy served a cached response created for the production Origin.
- A fallback/error handler hard-codes the production Origin.

**Workflow:** confirm Origin in Network, check configuration in the active backend/gateway version, compare uncached vs. cached responses, inspect `Vary: Origin`, and add the exact origin **only if genuinely permitted**.

**Do not use `https://*.example.com` reflexively** if untrusted subdomains or user-generated content share that domain. Preview environments need a reviewed origin issuance and revocation process.

## 33. Scenario C — ACAO "*" Combined with Credentials True

**Symptom:**

~~~javascript
fetch("https://api.example.com/api/account", {
  credentials: "include"
});
~~~

Response:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

The browser blocks JavaScript from reading the credentialed response even though the HTTP status succeeded.

**Cause:** wildcard ACAO is incompatible with credentialed mode.

**Proper fix:** configure an explicit origin allowlist on the server, emit an ACAO **matching the request Origin**, and include `Access-Control-Allow-Credentials: true` when the flow genuinely uses credentials. Verify cookie policy, CSRF, and authentication once the browser can read responses.

**Control check:** test a disallowed origin; never blindly reflect arbitrary request Origins.

### Uncredentialed APIs

For a genuinely public API using no credentialed CORS, ACAO `*` may be appropriate. Never copy that public endpoint's policy onto account/session endpoints; **the data and credential model dictates the policy**.

## 34. Scenario D — OPTIONS Returns Right Headers, Actual POST Gets Extra ACAO from Gateway

**Symptom:**

~~~text
OPTIONS /api/profile:
  200 + ACAO https://app.example.com (single value)

POST /api/profile:
  204 + ACAO https://app.example.com
      + ACAO * (added by gateway error/response filter)
~~~

The browser sends POST and the backend updates data, yet the frontend receives a CORS error.

**Diagnosis:** check Network to see whether POST ran and whether POST's response carries duplicate ACAOs. Compare origin vs. public responses; locate gateway rules executing only on actual methods, specific routes, or non-OPTIONS statuses.

**Fix direction:** remove the duplicate header writer on the actual response path; test OPTIONS as well as POST/GET/401/403. Never assume a passing OPTIONS means CORS is fully working.

**Especially for non-idempotent POSTs:** never auto-resubmit on a browser CORS error; the API may have already mutated state. Check status via safe reads or idempotency mechanisms per design.

## 35. Scenario E — Duplicate Headers Appear Only When Authentication or CSRF Rejects

**Symptom:**

~~~text
GET /api/public/ping -> 200, valid ACAO
GET /api/profile -> 401, missing ACAO
POST /api/profile without CSRF -> 403, duplicate ACAO
~~~

**Possibilities:**

- Authentication entry point commits a response before the CORS processor applies.
- Custom `AccessDeniedHandler` appends ACAO even though `CorsFilter` already emitted it.
- Gateway injects ACAO specifically on 4xx responses.
- Spring Boot error dispatch or exception handler has its own CORS writer.

**Controlled experiment:** with the same Origin and path, test valid/invalid auth and valid/invalid CSRF tokens. Record which chain/handler generated the response and headers at origin vs. public.

**How to fix:** ensure the CORS owner applies its policy cleanly to error responses for permitted origins; remove duplicate custom header writers, and never change HTTP 401/403 into 200.

**Key takeaway:** a 403 response with valid CORS headers **is still 403**. The goal is letting the frontend read the legitimate status, not removing authentication, CSRF, or authorization.

## 36. Scenario F — One Domain-Wide CORS Policy Breaks API Trust Boundaries

**Context:** on the same hostname:

~~~text
/api/public/**   -> public data requiring no cookies
/api/account/**  -> personal data using sessions
/api/admin/**    -> admin permissions and dedicated admin origin
~~~

The gateway injects:

~~~http
Access-Control-Allow-Origin: *
~~~

on all routes. Spring Security emits specific ACAOs for account/admin, causing duplicates; if the gateway overwrites rather than appends, it can dangerously widen the policy.

**Scoped fix:** define policies per route and trust boundary. Options include:

- Letting Spring Security own CORS for account/admin while the gateway adds no ACAO.
- Splitting gateway routes with per-allowlist CORS policies while preventing Spring origin from emitting duplicate headers.
- Using a same-origin BFF for session-backed endpoints if architecture fits.

**Negative tests are mandatory for admin origins**: public frontends must never read admin APIs merely because they share a public domain, even when the user holds cookies.

## 37. Scenario G — Cache/CDN Serves Another User/Origin's ACAO

**Symptom:** refreshing repeatedly alternates between PASS and FAIL; all Spring instances run identical code.

~~~text
Request A:
  Origin: https://app.example.com
  Cached response: ACAO https://app.example.com

Request B:
  Origin: https://staging.app.example.com
  Cache HIT:
    ACAO https://app.example.com
~~~

Failing responses occur because the CDN does not include `Origin` in the cache variant, whereas direct requests to Spring origin with the staging Origin return the right ACAO.

**Evidence:**

1. Record cache status, age, and `Vary` headers on the public path.
2. Compare cache-hit vs. cache-miss requests for the same Origin.
3. Compare directly against origin or origin logs if authorized.
4. Check whether the CDN strips or ignores `Vary: Origin`.
5. For preflights, check `Access-Control-Request-Method` and `Access-Control-Request-Headers` in cache variation as well.

**Proper fix:** update cache policy/keys for Origin-varying responses, or disable caching on sensitive responses; never inject a second ACAO at the edge. For authenticated data, also verify that cached response bodies cannot leak user data.

## 38. Symptom-Based Summary Diagnostic Table

| Signal | Likely Source | Priority Check | Remediation Direction |
|---|---|---|---|
| `Access-Control-Allow-Origin: A, *` | Header appended by multiple layers | Raw origin/public headers | One CORS owner; remove extra appender |
| Two ACAO lines both equal to A | Multiple writers | Full HTTP header list at each hop | Remove duplicate writer; do not check only first value |
| ACAO = A, request Origin = B | Wrong allowlist/config/cache | Real Origin, config version, `Vary` | Add B only if approved; fix cache |
| ACAO `*` + `credentials: "include"` | Wildcard invalid for credentialed CORS | Fetch mode, ACAC, Cookies | Explicit allowed origin |
| Preflight 403 Invalid CORS request | Policy rejected method/headers/Origin | ACR-Method/Headers and allowlist | Keep rejecting when invalid |
| Preflight 401/302 | Auth/chain ran before CORS | Filter ordering/chain matcher | Integrate CORS early |
| OPTIONS passes, actual 200 CORS fails | Wrong actual-response headers | Headers on real GET/POST | Fix actual CORS owner |
| Only 4xx/5xx CORS fails | Different error handler/gateway policy | Test failure cases | Apply valid CORS to errors; preserve status |
| Only staging/preview fails | Origin differs in scheme/host/port | Network Origin vs. `allowedOrigins` | Exact allowlist per environment |
| Fails only behind CDN | Edge append/rewrite/cache | Origin vs. public diff | Fix edge headers/cache |
| Browser errors, no request in Network | CSP/mixed content/TLS | Console, network trace | Fix the pre-CORS layer |
| OPTIONS 200, POST 403 CSRF | Actual request lacks token | CSRF exception and request headers | Keep CSRF; bootstrap token |
| OPTIONS 200, POST 401 | Missing/wrong cookie/auth | Request Cookies/Authorization | Fix authentication/cookies |
| CORS passes, JS lacks response headers/body | Exposed headers/binary/file policy or JS logic | Browser response, `Expose-Headers` | Expose only needed headers |
| `Origin: null` allowed | Opaque origins trusted too broadly | Policy for sandbox/file contexts | Do not allow `null` by default |
| Multiple `Vary` entries | Can be valid HTTP | Specific fields and semantics | Do not delete `Vary` mistaking it for ACAO |

**No single browser message confirms the entire cause.** An identical ACAO mismatch can stem from a wrong allowlist or a bad cache; duplicates can arise in Spring, a gateway, or a proxy after Spring. Use **single-variable comparison tests** to isolate the source.

## 39. Runbook: Finding and Fixing Duplicate or Mismatched ACAO

~~~mermaid
flowchart TD
    A[Browser reports CORS error] --> B{Did a real HTTP request go out?}
    B -- No --> C[CSP, mixed content, DNS/TLS, disallowed preflight]
    B -- Yes --> D{Is this OPTIONS or actual request?}
    D --> E[Read Origin and response ACAO/ACAC]
    E --> F{Is ACAO a single value matching Origin?}
    F -- Yes --> G[Check credentials, Allow-Methods/Headers, actual response]
    F -- No --> H{Is ACAO duplicated or comma-joined?}
    H -- Yes --> I[Compare Spring origin vs. public gateway/CDN]
    H -- No --> J[Compare exact scheme-host-port, allowlist, and cache]
    I --> K[Choose one CORS owner; remove duplicate writer]
    J --> L[Fix allowlist/Origin or cache variant per policy]
    K --> M[Test OPTIONS + actual GET/POST/error responses]
    L --> M
    G --> M
    M --> N[Positive + negative browser E2E + security regressions]
~~~

### Step 1 — Select the Exact Failing Request

Record frontend document URL, Origin, public API URL, method, credentials mode, request header names, and error code. Do not mix console errors from one request with ACAO from another. If no request appears, check CSP/TLS/mixed content and preflight cache first.

### Step 2 — Separate OPTIONS from GET/POST

If a preflight ran, inspect status and `Allow-Origin`/`Methods`/`Headers` on **OPTIONS**. If OPTIONS succeeded yet POST/GET fails CORS, focus on the **actual response** instead of tweaking preflight.

### Step 3 — Count ACAO Values

Inspect raw headers:

~~~text
Expected:
  Access-Control-Allow-Origin: https://app.example.com

Invalid: two values
  Access-Control-Allow-Origin: https://app.example.com
  Access-Control-Allow-Origin: *

Invalid: one string merged from two values
  Access-Control-Allow-Origin: https://app.example.com, *
~~~

Count header occurrences **and** check the value; do not rely on a `getHeader()` helper that returns only the first element.

### Step 4 — If Not Duplicated, Compare Exact Origin

Compare scheme, hostname, and port, accounting for staging/preview environments, custom ports, and redirects. Confirm Origins contain no paths, and verify whether the frontend actually runs at a registered origin.

### Step 5 — Separate Responsibilities Across Layers

Send the same request to Spring origin and via the public hostname through an authorized test path. Compare gateway/ingress/CDN config, Spring Security chain, Spring MVC/WebFlux CORS source, custom filters, and exception handlers.

### Step 6 — Check Caching and Error Responses

If ACAO varies across Origins or statuses, check `Vary`/cache keys, HTTP 401/403/500 responses, redirects, route rewrites, and WAF rules. Specifically inspect gateway-generated error responses, not just controller responses.

### Step 7 — Fix the Right Layer

Remove the duplicate header writer, or fix exact `allowedOrigins`/pattern policies **after security review**. Never use a global wildcard to mask a mismatch. For cache bugs, fix cache variants or bypass caching on sensitive responses.

### Step 8 — Regression Testing

Test:

1. Valid Origin receives a single exact matching ACAO.
2. Disallowed Origin is blocked by the browser.
3. OPTIONS with allowed method/header is approved; disallowed method/header is rejected.
4. Successful actual response carries valid ACAO/ACAC.
5. 401/403/500 and redirect branches neither duplicate nor arbitrarily drop headers.
6. Auth, authorization, and CSRF still reject invalid requests.
7. Browser E2E runs through the **public hostname**, not solely a mock application context.

## 40. Enabling Logs to Locate Policy Without Exposing Secrets

In dev/staging when needed:

~~~properties
logging.level.org.springframework.web.cors=DEBUG
logging.level.org.springframework.security=DEBUG

# Only while investigating selected Servlet chain.
logging.level.org.springframework.security.web.FilterChainProxy=TRACE

# If using Reactive security, enable trace temporarily.
logging.level.org.springframework.security.web.server.WebFilterChainProxy=TRACE
~~~

Exact loggers and log details depend on framework version. Absence of logs from a specific logger **does not prove** `CorsFilter` didn't run if logging configuration differs. Combine application logs, proxy access logs, and response headers.

### Safe Evidence Table

| Field | Example |
|---|---|
| Request ID | `req-12345` |
| Path/Method | `OPTIONS /api/profile` |
| Browser Origin | `https://app.example.com` |
| ACR-Method, ACR-Headers | `POST`, `content-type,x-csrf-token` |
| Intended CORS owner | Spring Security Servlet API chain |
| Origin ACAO header | 1 value: frontend Origin |
| Public ACAO header | 2 values: frontend Origin and wildcard |
| Gateway policy/version | Secret-free configuration ID |
| Browser CORS outcome | rejected: multiple ACAO values |
| Actual request sent | yes/no |

**Never log:** CSRF tokens, `Cookie`, session IDs, JWT/Bearer tokens, `Authorization` values, passwords, or response bodies containing user data. CORS diagnosis typically needs only **header names**, Origin, and policy decisions—never header secrets.

## 41. Wrong Fixes That Weaken CORS or Mask Bugs

| Anti-Pattern | Problem | Replace With |
|---|---|---|
| Adding ACAO `*` in gateway while Spring already emits ACAO | Duplication and credentials incompatibility | One owner; remove extra append |
| Joining multiple origins with commas in one ACAO | Invalid under CORS | Server selects one matching origin per request |
| `allowedOrigins("*")` on cookie-authenticated API | Wildcard invalid with credentials and widens policy | Exact origin allowlist |
| `allowedOriginPatterns("*")` with credentials | Admits overly broad data-reading sources | Tightly managed origins; review trust boundary |
| Reflecting any request Origin | Removes origin control | Validate Origin against server allowlist |
| Changing `credentials: "include"` to `omit` to stop errors | Drops authentication and masks root cause | Fix ACAO/ACAC when cookies are needed |
| Removing `Vary: Origin` to reduce header differences | Cache may serve ACAO to wrong origin | Keep proper `Vary`/cache keys |
| Fixing only the OPTIONS response | Actual response may still fail | Test OPTIONS + GET/POST/4xx |
| Adding ACAO in every `@ControllerAdvice` | Easily emits duplicate/overwriting headers | Let CORS owner handle response paths |
| Disabling Spring Security/CSRF so POST returns 200 | Removes HTTP security barriers | Keep auth/CSRF; fix CORS separately |
| Enabling wildcard CORS on all routes/admin | Opens unnecessary trust boundaries | Per-route/frontend-role policies |
| Treating ACAO as a list and parsing it in frontend | Browser still enforces CORS independently | Fix server response |
| Testing in a browser with web security disabled | Tests no longer reflect real users | Default browser, HTTPS, valid certificates |
| Using `curl -k` and concluding CORS is fine | Skips TLS validation and doesn't test browser | Fix TLS; run browser E2E |
| Immediately retrying POST on CORS errors | POST may have already succeeded server-side | Check state; use idempotency |
| Saving cookies/tokens into debug logs | Leaks credentials | Flags, request IDs, header names |

**Defense reminder:** CORS is one layer among many. CORS does not replace CSRF, authentication, authorization, HSTS, CSP, security headers, or the HTTP firewall. Allowing an origin to read responses does not mean users at that origin are permitted to perform every action.

## 42. Comprehensive Practice Lab: Fixing Duplicate ACAO in a Spring App

**Context:** A simulated Spring Boot app has:

~~~text
Frontend 1: https://app.example.test
Frontend 2: https://staging.app.example.test
Bad frontend: https://untrusted.example.test
API: https://api.example.test
Gateway: injects/overwrites CORS headers per test rules
~~~

The app has `GET /api/public/ping` (public JSON) and `POST /api/profile` (authenticated user, CSRF-protected). Hostnames/HTTPS certs must be provisioned in a team-managed environment; examples do not rely on real external services.

### Ordered Tasks

1. Create a public ping and lab profile endpoint that mutates no real data. Configure Servlet `CorsConfigurationSource` for **the two approved Origins**, excluding the third.
2. Use curl to test preflight from `app.example.test` with full Origin/ACR-Method/ACR-Headers. Record the ACAO count and exact value.
3. Write a MockMvc test asserting ACAO has exactly one value equal to the request Origin; add negative cases for different scheme/port and disallowed Origin.
4. Test the actual public GET in the browser: status/body are readable when Origin is valid.
5. **Intentionally add in the lab** a gateway rule appending ACAO `*` on responses. Compare origin response (one ACAO) vs. public response (two ACAOs); observe browser failure.
6. Remove the duplicate gateway rule, keeping Spring as CORS owner; re-run the same tests.
7. Switch frontend to the staging origin while keeping a production-only policy in a lab variant. Observe ACAO mismatch/403; update the staging allowlist **after verifying the origin is legitimate**.
8. Test the untrusted frontend; confirm the browser still cannot read responses after the fix.
9. Create a credentialed-fetch variant and test wildcard ACAO + `Access-Control-Allow-Credentials: true` to observe the error; fix to exact origin while keeping cookies/CSRF per design.
10. Test a case where OPTIONS succeeds yet the actual response gets a duplicate ACAO from a gateway response filter running only on POST. Confirm POST executed and do not auto-retry.
11. Trigger 401 (missing auth) and 403 (missing CSRF); verify error responses carry valid CORS headers while keeping security status codes.
12. Repeat the exercise on **Reactive/WebFlux** with a reactive CORS source, WebTestClient tests, and `CorsWebFilter`/`SecurityWebFilterChain` verification.
13. Test caching a response for Origin A and requesting from Origin B; verify `Vary`/cache keys and ensure no data leaks.
14. Compile a Spring-origin vs. public comparison table: Origin, ACAO values, ACAC, `Vary`, status, CORS owner, actual request sent?, browser outcome, root cause, and fix.

### Expected Results

| Case | Server Headers Valid? | Expected Browser Outcome |
|---|---|---|
| Valid frontend, single matching ACAO | Yes | JS reads response if other checks pass |
| Valid frontend, two ACAOs | No | CORS rejected |
| Valid frontend, ACAO = different origin | No | CORS rejected |
| Credentialed fetch, ACAO `*` | No | CORS rejected |
| Disallowed Origin rejected by CORS processor | Valid policy | JS cannot read response |
| Valid OPTIONS, actual POST lacks CSRF | CORS can be valid | POST 403 from CSRF; JS reads status if CORS response is valid |
| Valid OPTIONS, actual response has duplicate ACAO | Broken on actual path | Browser may block reading response even though POST ran |
| Valid ACAO, yet CSP `connect-src` blocks | Failure is before CORS | Browser may not send request at all |

### Self-Assessment Questions

1. Why do two identical ACAO headers still fail to count as a single valid ACAO value?
2. How does a comma-containing ACAO differ from `Access-Control-Allow-Methods` containing multiple methods?
3. Which components must match when comparing Origins?
4. Why is `https://app.example.com/` not a valid origin string for `allowedOrigins`?
5. Why can a browser report a CORS error even though the API returned HTTP 200?
6. Why cannot CORS prevent side-effecting POST requests in every scenario?
7. How does `credentials: "include"` change ACAO validity requirements?
8. Why is wildcard ACAO unsuitable for session-backed credentialed APIs?
9. Can the server configure multiple `allowedOrigins` while still emitting only one ACAO? Why?
10. When do `@CrossOrigin` and `http.cors(...)` cooperate cleanly, and when should you suspect duplication?
11. What are common sources of duplicate ACAOs in gateways, CDNs, and Spring?
12. Why is testing OPTIONS preflight alone insufficient to prove the full CORS flow?
13. If OPTIONS passes while POST reports CORS, which request must you inspect?
14. If Spring origin returns one ACAO while public returns two, which layer needs fixing?
15. What caching issue does `Vary: Origin` help solve?
16. Why can multiple `Vary` values be valid while multiple ACAO values are invalid?
17. What risks does `allowedOriginPatterns` carry when applied broadly across subdomains?
18. Why should `Origin: null` not be allowed by default?
19. Why can a 401 lacking ACAO mislead the frontend into treating an auth error as a network failure?
20. How can MockMvc/WebTestClient check for duplicate ACAOs instead of calling only `getHeader()`?
21. Why is Playwright still needed even when MockMvc and WebTestClient pass?
22. How does CORS differ from CSRF and `SameSite` cookies?
23. If an actual POST executed yet the browser blocked reading the response, should you retry immediately?
24. Besides the valid Origin being allowed, what else is required before declaring a CORS fix complete?

## 43. Key Takeaways

**Duplicate CORS headers and mismatched origin configurations are two distinct errors.** For cross-origin requests, `Access-Control-Allow-Origin` must be **a single valid value** matching the browser's `Origin`, not a comma-separated list of origins; with credentials, never use wildcard ACAO. `Vary` values or lists inside `Access-Control-Allow-Methods`/`Access-Control-Allow-Headers` have different semantics and cannot justify duplicate ACAO headers.

In **Servlet**, inspect `CorsConfigurationSource`, `HttpSecurity.cors(...)`, `CorsFilter`, `SecurityFilterChain`, and MVC metadata. In **Reactive/WebFlux**, use reactive `CorsConfigurationSource`, `ServerHttpSecurity.cors(...)`, `CorsWebFilter`, and `SecurityWebFilterChain`. Most importantly, **compare headers at Spring origin vs. the public gateway/CDN**, designate one CORS owner, and test OPTIONS, actual responses, 401/403/500 responses, and disallowed Origins.

Preserve CSRF, authentication, authorization, cookie protections, CSP, HSTS, security headers, and the HTTP firewall while fixing CORS. Within `SPRING_SECURITY_HTTP_PROTECTION`, a solid fix lets **legitimate Origins read responses cleanly** while ensuring **disallowed Origins stay rejected** and no second header writer accidentally widens access.
