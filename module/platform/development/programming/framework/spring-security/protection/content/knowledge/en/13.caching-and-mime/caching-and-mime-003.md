# Pragma, Expires, and Legacy Compatibility

## Context: Why Does One Response Have Three Types of Anti-Cache Headers?

In a system with authentication, an HTTP response containing an account balance or customer profile can travel through the browser, corporate proxy, and CDN before reaching the user. Not every component supports the same protocol generation or the same cache directives. Consequently, a response protected by Spring Security often contains all three simultaneously:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

These lines have **related but not identical** purposes. `Cache-Control` is the primary cache control mechanism in modern HTTP; `Pragma` originates from HTTP/1.0 backward compatibility; `Expires` provides a calendar-based expiration timestamp. Treating them as three ways of writing the same "do not store" command easily leads to misconfigurations, especially when enabling caching for static resources or passing through a gateway/CDN.

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The goal is to properly use HTTP headers within Spring Security's defense layers, apply them to both **Servlet** and **Reactive**, test for data leakage risks, and diagnose conflicts between the application, browser, and intermediaries. This covers cache protection: CSRF, CORS, CSP, HSTS, HTTP firewall, and MIME checks still serve their own distinct purposes.

After this lesson, you will be able to:

- Explain the origin and limitations of `Pragma: no-cache`, especially the difference between **request** and **response**.
- Read `Expires` as an HTTP-date, determine whether a response is fresh or stale, and explain `Expires: 0`.
- Determine precedence rules when `Cache-Control`, `Expires`, and `Pragma` appear together.
- Understand why Spring Security still sends legacy-compatible anti-cache headers.
- Deliberately set headers for sensitive endpoints and static resources in Spring MVC/WebFlux, then verify along the actual delivery path.

## 1. A Brief History of HTTP Caching

In older HTTP versions, caching relied primarily on headers like `Date`, `Expires`, and `Last-Modified`. When HTTP/1.1 added `Cache-Control`, applications could express much more precisely **whether a response may be stored**, **which caches may store it**, **how long it remains fresh**, and **when it must be revalidated with the server**.

In practice, an older proxy might understand `Expires` while ignoring newer `Cache-Control` directives. An application protecting sensitive data may therefore emit both modern headers and compatibility headers. However, **compatibility headers do not make obsolete components completely safe**: if a proxy ignores all required policies, you must fix the network configuration or keep that proxy from caching the content.

| Header | Where does it appear? | Core meaning | Compatibility notes |
| --- | --- | --- | --- |
| `Cache-Control` | Request and response | Controls storage, reuse, freshness, revalidation; directives have direction-specific semantics | Preferred mechanism in modern HTTP |
| `Pragma: no-cache` | **Request** has standard semantics; response is only historical practice | In a request, requires caches to revalidate before using a stored entry | Exists for HTTP/1.0 caches; **not** a standard response directive to forbid storing |
| `Expires` | Response | Absolute timestamp when the response is considered no longer fresh | Useful for legacy caches; **does not** forbid storing the body |
| `Date` | Response | Timestamp when the origin generated the message | Helps calculate freshness alongside `Expires` and `Age` |
| `Age` | Response sent by a cache (when applicable) | Estimated time the response has existed since generation or validation at origin | Helps assess age of a stored copy at proxy/CDN |

The concepts **fresh** (the stored copy still has valid lifetime), **stale** (freshness has expired), and **revalidation** (asking the origin whether the stored copy is still valid) must be distinguished from **user authentication**. A cache may hold a valid copy with respect to content while the current user has already lost permission to view it.

## 2. `Pragma: no-cache`: Its Standard Role Is in Requests

### 2.1. How Request Pragma Works

HTTP/1.0 lacked `Cache-Control` as found in HTTP/1.1. For a client to interact with legacy proxy caches, HTTP defined:

```http
GET /reports/summary HTTP/1.0
Pragma: no-cache
```

According to RFC 9111, a request `Pragma: no-cache` is treated identically to `Cache-Control: no-cache` **when the request has no `Cache-Control`**. This means the cache **must not use a stored entry to satisfy that request before successfully revalidating** with the origin. It **does not mean the cache cannot store** the request or response.

Modern clients typically send:

```http
GET /reports/summary HTTP/1.1
Cache-Control: no-cache
```

This directly expresses the intent to revalidate. When traversing legacy systems, some clients also send both lines together:

```http
Cache-Control: no-cache
Pragma: no-cache
```

Do not assume that merely adding `Pragma` will always force a legacy proxy or CDN to bypass its cache. Any non-HTTP-compliant component must be verified on the actual network path.

### 2.2. `Pragma` in Responses: Common in Practice, Not Standardized

For example, Spring Security commonly returns:

```http
HTTP/1.1 200 OK
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

`Pragma: no-cache` on a **response** is a widely deployed compatibility convention. However, RFC 9111 defines standard semantics for `Pragma` **only in requests**; response `Pragma: no-cache` **is not defined to replace response `Cache-Control`**.

Therefore:

- **Do not use `Pragma: no-cache` alone** to protect personal or confidential data.
- If the goal is to stop HTTP caches from storing the response, the primary header must be `Cache-Control: no-store`.
- If the goal is to allow storage while always checking the origin before reuse, use `Cache-Control: no-cache`; for user-specific data, add `private` to forbid shared caches from storing it.
- Do not infer that a browser "did not store it" solely because the response contains `Pragma`.

Also do not confuse `Pragma: no-cache` with `Clear-Site-Data` or application storage cleanup: it **does not purge data already present on the device**.

## 3. `Expires`: Calendar-Based Freshness Expiration

`Expires` is a response header holding an **absolute timestamp** in HTTP-date format. Example response:

```http
HTTP/1.1 200 OK
Date: Thu, 26 Nov 2026 04:00:00 GMT
Expires: Thu, 26 Nov 2026 04:05:00 GMT
Content-Type: text/css
```

When no higher-precedence freshness directive is present, a cache can derive a nominal freshness lifetime of about **5 minutes** from the time the response was generated. When a response traverses proxies, factors such as `Age` and transmission delay affect remaining freshness; you cannot simply subtract `Expires` from the user's local clock.

This is a performance caching tool: **a future `Expires` allows retaining the response**, so it is unsuitable to use carelessly for account content.

### 3.1. Valid Date Format

Example date in IMF-fixdate format, using `GMT`:

```http
Expires: Thu, 26 Nov 2026 04:05:00 GMT
```

Avoid sending localized strings like `26/11/2026 11:05` or integer Unix timestamps as `Expires`: they are not valid HTTP-dates.

### 3.2. What Does `Expires: 0` Mean?

Spring Security commonly emits:

```http
Expires: 0
```

`0` **is not a valid HTTP-date**. Under HTTP caching rules, a cache must treat an invalid date value (notably `0`) as **a time in the past**, meaning the response is already stale.

Two important consequences:

1. `Expires: 0` **does not forbid storing the response**; it only contributes to making caches treat the response as already expired.
2. If the goal is **not to store** a sensitive body, `Cache-Control: no-store` is the directive you need.

Some applications use a valid past date instead of `0`:

```http
Expires: Wed, 21 Oct 2015 07:28:00 GMT
```

It likewise represents a time in the past. Still, in modern HTTP, **`Cache-Control` should be used to express the primary policy**, rather than relying solely on `Expires`.

### 3.3. How Do `Date` and `Age` Affect It?

Suppose a response from the origin has:

```http
Date: Thu, 26 Nov 2026 04:00:00 GMT
Expires: Thu, 26 Nov 2026 04:10:00 GMT
```

The original copy had a freshness lifetime of about 10 minutes. If a CDN returns it with `Age: 360`, that indicates the response's estimated age has reached roughly 6 minutes. Thus, the **remaining** freshness time may be only about 4 minutes, not 10 minutes from when the browser received it.

In practice, algorithms computing response age/freshness also account for network latency, `Date`, corrected age, and other cache directives. Do not use simple subtraction as a substitute for RFC 9111 evaluation.

## 4. Precedence Rules When Multiple Headers Appear Together

HTTP caching does not work on a "last header wins" basis. Compliant caches interpret each directive according to the RFC.

| Sample response | How modern caches interpret it |
| --- | --- |
| `Cache-Control: no-store` + future `Expires` | `no-store` forbids HTTP caches from storing; a future date does not re-enable storage. |
| `Cache-Control: no-cache` + future `Expires` | May be stored, but every reuse must revalidate successfully; "still fresh" cannot skip revalidation. |
| `Cache-Control: max-age=60` + much farther future `Expires` | For HTTP/1.1+-aware caches, `max-age` determines freshness and **takes precedence** over `Expires`. |
| `Cache-Control: s-maxage=30` + future `Expires` | For shared caches, `s-maxage` takes corresponding precedence when computing freshness. |
| Only future `Expires` | Cache may use that date as freshness expiration if the response is otherwise storable. |
| Only `Expires: 0` | Treated as already stale; does not mean do not store. |
| Only `Pragma: no-cache` in response | No standard response semantics sufficient to guarantee no-store or mandatory revalidation. |

**Specific precedence:** When a response includes `Cache-Control` with an applicable `max-age` or `s-maxage` directive, RFC 9111 requires caches to ignore `Expires` when determining freshness lifetime. With `no-store` and `no-cache`, the constraints **do not store** or **must revalidate before reuse** continue to govern behavior regardless of what time `Expires` indicates.

Do not emit conflicting headers hoping the cache will "pick the safer one." For example:

```http
Cache-Control: public, max-age=3600
Cache-Control: no-store
```

Proxies or libraries may fold fields, interpret, or override them differently; these two policies should not be configured together. Let **one layer own the final policy** for each group of responses, then inspect headers at origin and edge. With two `Cache-Control` fields carrying different values for the same freshness directive, certain combinations become invalid and caches must handle them per spec rather than arbitrarily picking the largest age.

## 5. Spring Security's Default Header Set

When **default security headers** are enabled in a Servlet or Reactive application, Spring Security supplies anti-cache headers:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

Meaning of each part:

| Part | Why is it included? |
| --- | --- |
| `no-store` | Prevents compliant HTTP caches from storing sensitive responses. |
| `no-cache` | If an entry were stored under other conditions, requires revalidation before reuse; paired here with `no-store` for defense-in-depth/compatibility. |
| `max-age=0` | Grants zero positive freshness interval. |
| `must-revalidate` | For stale entries, enforces successful revalidation before use; does not replace `no-store`. |
| `Pragma: no-cache` | Supports compatibility with legacy cache/browser implementations. |
| `Expires: 0` | Signals the response is already expired, assisting legacy caches that inspect `Expires`. |

Spring Security does not automatically overwrite a cache policy explicitly set by the application. Thus, a controller returning `Cache-Control: public` or a gateway adding cache headers can change the final result. When order of application is unclear, **measure the final response** rather than looking only at filter chain configuration.

Crucially: **having all three headers does not guarantee protection against every misconfigured cache**. Cookies, bearer tokens, `Vary`, CORS, and HTTP security headers do not replace disabling shared caching for personalized endpoints.

### Should You Disable Default Cache Headers?

Normally, **keep the defaults** and set specific policies for public resources if needed. APIs to disable only the cache header writer exist in both DSLs:

```java
// Servlet: HttpSecurity configuration
http.headers(headers -> headers
    .cacheControl(cache -> cache.disable())
);

// WebFlux: ServerHttpSecurity configuration
http.headers(headers -> headers
    .cache(cache -> cache.disable())
);
```

This example is for recognizing configurations, **not a recommendation to disable it**. When explicitly disabled, the application must manage appropriate headers for success responses, errors, redirects, HTML, and all other response paths; never assume every response passes through a controller before being returned.

## 6. Explicit Configuration in Spring MVC (Servlet)

Example of an account details API that needs to prevent storage in both modern caches and legacy systems that still read `Pragma`/`Expires`.

### 6.1. Protecting the Endpoint Before Generating the Response

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/account/**").authenticated()
            .anyRequest().permitAll());
        // Keep Spring Security's default security headers.
        return http.build();
    }
}
```

Authentication and authorization control **who may view the data**. Cache headers control **where the response may be kept and replayed**. Both protection layers complement each other.

### 6.2. Explicitly Emitting the Header Set for Sensitive Data

```java
import java.util.Map;

import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountServletController {

    @GetMapping("/api/account/me")
    ResponseEntity<Map<String, String>> me(Authentication authentication) {
        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL,
                "no-cache, no-store, max-age=0, must-revalidate")
            .header(HttpHeaders.PRAGMA, "no-cache")
            .header(HttpHeaders.EXPIRES, "0")
            .body(Map.of("user", authentication.getName()));
    }
}
```

The headers above are written explicitly to illustrate maintaining compatibility, but **unless there is a specific requirement**, Spring Security's default security headers already satisfy this goal. There is no need to repeat them in every controller if the filter chain applies the right policy and no layer overrides it.

Across many endpoints, a safer approach is a consistent response-layer policy for sensitive content while also testing error responses. If using a custom filter, be careful with ordering relative to the security filter, whether the response is already committed, and duplicate headers.

### 6.3. Public Resources: Using `Cache-Control` and `Expires` Consistently

For example, CSS/JS with content-hashed filenames (like `main.f4c2d8.js`) can use long-term caching:

```http
HTTP/1.1 200 OK
Date: Thu, 26 Nov 2026 04:00:00 GMT
Cache-Control: public, max-age=31536000
Expires: Fri, 26 Nov 2027 04:00:00 GMT
Content-Type: application/javascript
```

This is a **one-year illustrative example**, not an auto-generated header. If emitting `Expires` for legacy cache compatibility, align its timestamp with `max-age` from the same baseline. Do not send `Pragma: no-cache` for assets intended to be cached long-term, as legacy systems may interpret it inconsistently.

With Spring MVC, resource handler caching can be configured as follows:

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class PublicAssetConfig implements WebMvcConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365)).cachePublic());
    }
}
```

`setCacheControl` establishes the modern HTTP policy. This snippet **does not automatically generate `Expires`**; if your architecture truly needs that header for legacy caches, configure it at the resource response layer or gateway consistently with the freshness duration. Only apply long-term caching to immutable assets updated via new paths or filenames.

## 7. Applying in Spring WebFlux (Reactive)

WebFlux uses the same HTTP headers. Example with `ServerHttpSecurity` and an annotated controller:

```java
import java.security.Principal;
import java.util.Map;

import reactor.core.publisher.Mono;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain reactiveFilterChain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/api/account/**").authenticated()
                .anyExchange().permitAll())
            .build();
    }
}

@RestController
class AccountReactiveController {

    @GetMapping("/api/account/me")
    Mono<ResponseEntity<Map<String, String>>> me(Mono<Principal> principal) {
        return principal.map(p -> ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL,
                "no-cache, no-store, max-age=0, must-revalidate")
            .header(HttpHeaders.PRAGMA, "no-cache")
            .header(HttpHeaders.EXPIRES, "0")
            .body(Map.of("user", p.getName())));
    }
}
```

This is an **alternative** to the Servlet example; do not register both controllers on the same route simultaneously. `Mono` does not alter the meaning of `Cache-Control`, `Pragma`, or `Expires`.

When using functional endpoints, headers can be set on `ServerResponse`. When writing directly to `ServerHttpResponse`, headers must be set **before the response is committed**. Regardless of approach, access control must run before generating sensitive responses.

## 8. Legacy Compatibility: Recognizing Exact Limits

### 8.1. Client/Cache Matrix

| Component | Primarily understands? | Implementation guidance |
| --- | --- | --- |
| Modern HTTP/1.1-capable browsers and proxies | `Cache-Control`; validators, freshness, and `Expires` when applicable | Use `Cache-Control` as primary policy; test in real browsers. |
| Legacy proxies/caches understanding only `Expires` | Freshness expiration timestamp | Emit past `Expires`/`0` to keep responses from appearing fresh, but **do not rely on it to forbid storing**. |
| HTTP/1.0 clients needing to request revalidation | `Pragma: no-cache` in **requests** | Send compatible request directives only when legacy support is truly needed. |
| Caches handling response `Pragma` historically | Potentially inconsistent behavior outside standard response semantics | Keep `Pragma` as auxiliary; base policy on `Cache-Control` and cache configuration. |
| CDNs/gateways with custom forced-cache rules | May override/strip headers or force-cache by URL | Configure bypass for sensitive endpoints; compare origin and edge responses. |
| Application internal caches, Redis, PWA `CacheStorage` | Application-written storage rules | Control separately with cache keys, data lifecycle, authorization, and logout cleanup. |

### 8.2. `Vary` and `Cookie` Are Not Substitute Protections

Suppose the same URL:

```http
GET /api/account/me HTTP/1.1
Cookie: SESSION=alice
```

and

```http
GET /api/account/me HTTP/1.1
Cookie: SESSION=bob
```

have two different bodies. Even if the application returns `Vary: Cookie`, that only instructs caches on variant selection by request header; **it does not guarantee every proxy obeys it, does not forbid browser storage, and does not enforce authorization**. For sensitive data, `Cache-Control: no-store` and CDN bypass rules remain the right choices.

Requests with `Authorization` follow specific shared-cache storage rules under RFC 9111. However, certain response directives like `public`, `s-maxage`, or `must-revalidate` can open exceptions for shared caches when corresponding conditions are met. Do not assume having a bearer token eliminates all cache risk; never emit public policies for account-specific responses.

### 8.3. Do Not Confuse Other Protection Layers

- **CORS** governs whether JavaScript on another origin can read the response; it does not stop a proxy from serving the wrong response between two users.
- **CSRF** protects actions relying on browser credentials; it is not a response storage policy.
- **CSP, HSTS, and `X-Content-Type-Options: nosniff`** mitigate script injection, insecure connections, or MIME sniffing; they do not replace `Cache-Control`.
- **Security headers** still need authentication, authorization, session invalidation, and reverse proxy/gateway protections.

## 9. Testing with HTTP and Spring Security

### 9.1. Observing Responses from Origin and CDN

Using **test environment** credentials, call the sensitive endpoint:

```bash
curl -sS -i \
  -H 'Authorization: Bearer <test-token>' \
  'https://app.example.com/api/account/me'
```

Verify that the expected policy headers are present; in this lesson, the example returns `Cache-Control`, `Pragma`, and `Expires` in full. Never use real tokens in public reports or logs.

Check how the server handles a **request** demanding revalidation:

```bash
curl -sS -i \
  -H 'Cache-Control: no-cache' \
  -H 'Pragma: no-cache' \
  'https://app.example.com/assets/catalog.json'
```

Here `curl` only sends the headers; it **does not simulate** a browser cache's algorithm. To inspect HTTP/1.0, `curl --http1.0` changes the request version, yet **cannot simulate an HTTP/1.0 proxy**. You must test against the actual intermediary systems your product supports.

### 9.2. Servlet Integration Testing with MockMvc

This example uses `spring-security-test` and MockMvc configured with Spring Security; it checks **headers at the application layer**:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

class AccountHeaderAssertions {
    MockMvc mvc; // Initialized with WebApplicationContext and springSecurity()

    @Test
    void personalResponseHasLegacyAndModernHeaders() throws Exception {
        mvc.perform(get("/api/account/me").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL, containsString("no-store")))
            .andExpect(header().string(HttpHeaders.PRAGMA, "no-cache"))
            .andExpect(header().string(HttpHeaders.EXPIRES, "0"));
    }
}
```

This is a **test snippet**: in a real project you must initialize `MockMvc` via `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity()).build()` or an equivalent test setup; this class cannot run as-is while `mvc` is uninitialized.

### 9.3. Reactive Testing with WebTestClient

A `WebTestClient` bound to the application context with Spring Security test support can verify the same thing:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

// client created from WebTestClient.bindToApplicationContext(context)
//          .apply(springSecurity()).configureClient().build()
client.mutateWith(mockUser("alice"))
    .get().uri("/api/account/me")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches("Cache-Control", ".*no-store.*")
    .expectHeader().valueEquals("Pragma", "no-cache")
    .expectHeader().valueEquals("Expires", "0");
```

This is also a **test snippet**. It requires `spring-test`, `spring-security-test`, and the corresponding WebFlux application setup. These tests do not prove that an external CDN honors the headers.

### 9.4. Testing Shared-Cache Leakage Scenarios

Design a test with two accounts that have distinct responses:

1. Alice logs in, calls `GET /api/account/me` through the CDN, and confirms the body contains Alice's data.
2. Bob logs in separately, calls the **same URL** through the same CDN; the body must contain only Bob's data.
3. Log Alice out, repeat the old request without credentials or with an invalidated session; the server must treat it as unauthenticated and never return the old body from cache.
4. Test Back/Forward navigation, refresh, another tab, and service worker (if present). Inspect client state as well; HTTP headers alone do not guarantee removing all old copies.
5. Compare `Cache-Control`, `Expires`, `Pragma`, `Age`, `Via`, or `X-Cache` (if provided by infrastructure) at both origin and edge.

If a personalized response is replayed across accounts, fix the cache key/bypass rules and purge affected entries; this is not merely a UI glitch.

## 10. Diagnosing Deployment Conflicts

| Symptom | Common cause | Investigation and resolution |
| --- | --- | --- |
| `Pragma: no-cache` present yet browser still stores response | Response `Pragma` does not mean "do not store" by spec | Add `Cache-Control: no-store` policy for sensitive data. |
| `Expires: 0` present yet response is still retained | `Expires: 0` marks stale, does not forbid store | Use `no-store`; verify proxy/CDN compliance. |
| `Expires` is in the future yet browser revalidates early | `Cache-Control: no-cache` or shorter `max-age` governs | Inspect the full response, including `Age` and `Cache-Control`. |
| `max-age` differs from `Expires` | Application and gateway set mismatched lifetimes | Align policies; for modern caches, `max-age` takes precedence for freshness. |
| Controller returns `no-store`, CDN returns `public, max-age=600` | Gateway/CDN overrides or force-caches | Fix edge rules, exclude personalized routes from cache, re-measure after fixing. |
| JS/CSS reloaded constantly after enabling Spring Security | Default anti-cache headers also affect static resources | Configure long-term caching specifically for hashed assets, keeping it off private HTML/APIs. |
| Logged-out page still appears on Back | Cached copy, bfcache, SPA state, or service worker | Ensure server logout, clear sensitive state, test across browsers. |
| Only HTTP/1.0 requests behave differently | Intermediary cache lacks support for newer directives, or request/response headers are transformed | Test along the real path; do not treat `curl --http1.0` as sufficient to reproduce a legacy proxy. |
| Response has multiple conflicting `Cache-Control` lines | Multiple filters or gateways independently assert policy | Remove duplication, establish one authoritative owner, and check the final response. |

**Isolation technique:** compare the response directly from origin with the response after proxy/CDN using the same request and test identity. Record status, `Date`, `Age`, `Cache-Control`, `Expires`, `Pragma`, `Vary`, `ETag`, and related headers. Then pinpoint which layer adds, drops, or overrides headers. Never include real tokens or cookies in investigation notes.

## 11. Hands-on Exercise: Distinguishing Backward Compatibility from Security

An admin system running Spring Security has three routes:

- `GET /api/payroll/me` contains the logged-in user's salary.
- `GET /api/settings/theme` contains personal UI preferences, allowed to be cached by the browser if always revalidated.
- `GET /assets/site.a18d3f.css` is public CSS with a content hash.

An older reverse proxy may only inspect `Expires`, while a newer CDN understands `Cache-Control`.

**Tasks:**

1. Define response policies for all three routes. Indicate when `Pragma`/`Expires` should also be emitted.
2. Explain why `Expires: 0` or `Pragma: no-cache` alone is insufficient to prevent storing salary data.
3. If `/api/settings/theme` returns `Cache-Control: private, no-cache` and an ETag, describe how the browser revalidates and under what conditions the origin returns `304`.
4. If the CDN forces `public, max-age=600` on all GETs, point out the potential impact on personal endpoints and how to verify the fix.
5. When an HTTP/1.0 proxy does not understand `Cache-Control`, explain why adding `Expires` alone cannot guarantee the whole environment is safe.

**Solution guide:** The payroll route uses `Cache-Control: no-store`, optionally paired with `Pragma: no-cache`/`Expires: 0` for legacy systems; the theme route can use `private, no-cache` if local storage is acceptable and permissions are always checked before returning `304`; hashed CSS uses `public` with a long `max-age`, optionally emitting a matching `Expires` when needed. The CDN must bypass personalized routes; test with two users on the same URL to ensure wrong bodies are never replayed. For obsolete proxies that ignore required policies, the remedy is reconfiguring/routing around them or keeping sensitive resources uncached, rather than trusting a legacy header to prevent every leak.

## References

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Pragma`, `Expires`, `Cache-Control`, freshness, and revalidation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP date formats, `Date`, validators, and `304` responses.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default protective header set.
- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): security header configuration for Servlet.
- [Spring Security — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): security header configuration for WebFlux.
- [Spring Framework — HTTP Caching](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html): configuring HTTP caching in MVC.
