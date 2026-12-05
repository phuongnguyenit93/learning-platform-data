# Cache-Control for User-Specific Data

In an application with login, two `GET /api/me` requests can share the same URL yet must return two different payloads for two different accounts. If a browser, proxy, or CDN mistakenly stores and replays a response, User A's data can appear in User B's session. This is why **HTTP caching policies must be designed according to data sensitivity and the scope of who is allowed to view the data**, while coordinating with Spring Security's authentication, authorization, and session management.

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The focus is on protecting personalized content with `Cache-Control` in both Spring MVC (Servlet) and Spring WebFlux (Reactive), identifying misconfigurations in the application or CDN, and verifying them with HTTP requests and Spring testing tools. MIME and `X-Content-Type-Options: nosniff` address a different class of risk: they do not replace a caching policy.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish a browser's private cache from a shared cache at a proxy/CDN and explain the risk of data leakage when responses depend on the user.
- Choose correctly among `no-store`, `private`, `no-cache`, `max-age`, and related directives; understand why `no-cache` **does not mean** do not store.
- Understand Spring Security's default anti-cache headers and proactively set policies for sensitive endpoints in Servlet/WebFlux.
- Test login, account switching, logout, and conditional `304 Not Modified` responses without relying on a single header as the sole security measure.
- Troubleshoot causes when application, browser, and CDN caches exhibit different behavior.

## 2. Which Caches Does Personalized Data Pass Through?

Consider an account management endpoint:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=...
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"user":"alice","email":"alice@example.com"}
```

If a shared cache stores the response by URL without isolating by user, a request to the same path from Bob risks receiving Alice's data. The access checks that the application performed when generating the response are not automatically re-executed when a cache replays a stored entry.

| Cache type | Where it operates | What to watch out for |
| --- | --- | --- |
| **Private cache** | Browser or a cache serving only a single user | Data may remain in the same browser after logout/account switching. |
| **Shared cache** | Reverse proxy, gateway, CDN, or shared proxy | Can serve a single stored copy to multiple users if caching rules are wrong. |
| **Application cache** | Spring Cache, Redis, in-memory cache | `Cache-Control` does not control these caches; cache keys and authorization checks must be designed separately. |

With HTTP caching, the lookup key typically includes the method, URI, and optionally the headers listed in `Vary`. However, a URL carrying session-based data **cannot be treated as a public resource just because the method is GET**.

```mermaid
sequenceDiagram
    participant A as Alice
    participant C as Shared CDN
    participant S as Spring API
    participant B as Bob
    A->>C: GET /api/me (Alice's session)
    C->>S: Cache miss
    S-->>C: 200, Alice's data
    C-->>A: Alice's data
    Note over C: Misconfiguration: stores and reuses by URL
    B->>C: GET /api/me (Bob's session)
    C-->>B: Alice's data (leak)
```

The error in the diagram is a **scenario to prevent**, not the default behavior of an HTTP-compliant CDN. A secure system requires both server-side policies and corresponding configuration at every intermediary layer.

## 3. Understanding Cache-Control Directives Accurately

`Cache-Control` is the HTTP header used to govern how responses are stored and reused. The table below describes **response directives**; do not confuse them with `Cache-Control` sent by the client in a request.

| Response directive | Key meaning | Suitable for user data? |
| --- | --- | --- |
| `no-store` | Compliant caches must not store the response content; applies to both private and shared caches. | **Preferred** for sensitive data or data at risk of exposure after logout. |
| `private` | Shared caches must not store; private caches may still store. | Can be used for low-sensitivity personalized data when local device storage is acceptable. |
| `no-cache` | May be stored, but **must revalidate with the origin** before reuse. | Can be combined with `private` when storage with revalidation is needed; **does not replace** `no-store`. |
| `max-age=N` | Indicates the response remains fresh for N seconds. | Only consider alongside `private` for low-risk personalized content. |
| `public` | Allows shared caches to store if other conditions are met. | **Do not** use for responses containing personal or session information. |
| `s-maxage=N` | Specifies freshness lifetime in shared caches. | Avoid using for user-specific content. |
| `must-revalidate` | Once stale, a cache must not reuse the response before successful revalidation. | Does not prohibit caching by itself; do not treat it as a barrier protecting personal data. |

Three easily confused policies:

```http
Cache-Control: no-store
```

Do not store the new response in compliant HTTP caches; appropriate for balances, profiles, invoices, tokens, medical data, and private API results.

```http
Cache-Control: private, no-cache
```

The browser may store it, but must revalidate before using it; proxies/CDNs must not store it. Choose this only when keeping data in the browser cache has been considered and the revalidation mechanism properly checks current authorization.

```http
Cache-Control: private, max-age=60
```

The browser can reuse it for up to 60 seconds without calling the server. This can be useful for certain low-sensitivity UI preferences, but it is **not suitable** for data where account changes, permission revocation, or logout must take effect immediately in the UI.

**Two safety caveats:** `no-store` does not purge copies that were already stored earlier, nor does it protect data saved in `localStorage`, JavaScript memory, screenshots, or a service worker's self-managed cache. Browser Back/Forward behavior and page cache (bfcache) also depend on implementation; always re-verify permissions and clear client-side data on logout. Conversely, sending only `max-age=0` or `no-cache` is not enough to guarantee a response was never stored.

## 4. Choosing a Policy per Endpoint

| Endpoint / resource | Recommended policy | Rationale |
| --- | --- | --- |
| `/api/me`, `/api/account/balance`, `/api/invoices/{id}` | `Cache-Control: no-store` | User-specific content; restrict storage in browsers and intermediaries. |
| Account HTML pages, internal search results with private data | `no-store` | Data could remain on shared devices after logout. |
| **Low-sensitivity** personalized data allowing revalidation | `private, no-cache` | Browser may store, shared caches may not; reuse requires revalidation. |
| Private UI preferences, non-sensitive and tolerating staleness | `private, max-age=60` *(example)* | Performance trade-off; the 60-second value is purely a product decision. |
| Static CSS/JS/images with content-hashed filenames | `public, max-age=31536000, immutable` | Safe to share when the filename changes whenever content changes. |
| Public documentation that changes frequently | `public, max-age=300` *(example)* | Shareable with an explicit freshness lifetime. |

In practice, an endpoint whose response depends on `Cookie` is usually riskier than a resource depending only on public content. Do not assume that having `Set-Cookie`, `Vary: Cookie`, or CORS automatically forbids shared caching. `Vary` only assists variant selection based on request headers; it **does not replace** `private`/`no-store`, does not replace authorization, and easily becomes hard to control when multiple cookies exist. For requests with `Authorization`, RFC 9111 restricts shared caching by default, but response directives such as `public`, `s-maxage`, and `must-revalidate` open exceptions; do not rely solely on the presence of a bearer token to protect caching.

## 5. What Does Spring Security Do by Default?

When default security headers are enabled, Spring Security provides:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

`Cache-Control` is the primary policy for modern HTTP; `Pragma` and `Expires` provide compatibility with legacy components. This default configuration aims to prevent caching authenticated pages after a user logs out. **If the application sets its own `Cache-Control` header on a response, Spring Security yields to that policy**. Therefore, a controller or static resource configuration can alter the safe default.

With Spring MVC and WebFlux, you typically **keep the default security headers** and then set explicit policies for special endpoints; there is no need to disable all security headers just to cache CSS/JS.

If there is a requirement to manage all cache policies yourself, APIs to disable only the cache writer are provided below. These two snippets are **configuration option examples** and should not be applied just to solve a single personalized endpoint:

```java
// Servlet: inside HttpSecurity configuration
http.headers(headers -> headers
    .cacheControl(cache -> cache.disable())
);
```

```java
// Reactive: inside ServerHttpSecurity configuration
http.headers(headers -> headers
    .cache(cache -> cache.disable())
);
```

When disabling the cache writer itself, the application must ensure safe headers for **every** response that needs protection, including errors, redirects, HTML, and content generated by other handling paths. The two DSLs have different names: Servlet uses `cacheControl`, while Reactive uses `cache`.

## 6. Implementing with Spring MVC (Servlet)

Suppose `/api/me` is restricted to authenticated users. The security filter chain enforces access control, while the controller sets the cache policy directly on the response containing account data:

```java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Configuration
class ServletSecurityConfig {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/me").authenticated()
            .anyRequest().permitAll());
        // Keep default security headers, CSRF, and session as needed by the application.
        return http.build();
    }
}

@RestController
class ServletMeController {
    @GetMapping("/api/me")
    ResponseEntity<Map<String, String>> me(Authentication authentication) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", authentication.getName()));
    }
}
```

The key point is `ResponseEntity.ok().cacheControl(CacheControl.noStore())`. Spring Framework emits `Cache-Control: no-store`, overriding Spring Security's own default headers. The `user` payload in the example is minimal; in a real system, the controller calls a service that returns only fields the currently logged-in user is permitted to view. `Authentication` must be guarded by the `.authenticated()` rule before use.

For static files with hashed names (for example, `app.a1b2c3.js`), MVC can configure long-term caching on a dedicated path:

```java
import java.time.Duration;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class StaticAssetMvcConfig implements WebMvcConfigurer {
    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(CacheControl.maxAge(Duration.ofDays(365)).cachePublic());
    }
}
```

The example above produces `public, max-age=31536000` (directive syntax/order may vary). Use this only for immutable assets published with a new filename when content updates; do not apply the same rule to authenticated HTML pages or private JSON. If you want `immutable`, configure that directive according to your existing infrastructure and only for genuinely content-addressed assets.

## 7. Implementing with Spring WebFlux (Reactive)

WebFlux also enables cache headers by default through Spring Security. You can set the response policy in a similar way, while retrieving `Principal` uses reactive streams:

```java
import java.security.Principal;
import java.util.Map;
import reactor.core.publisher.Mono;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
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
                .pathMatchers("/api/me").authenticated()
                .anyExchange().permitAll())
            .build();
    }
}

@RestController
class ReactiveMeController {
    @GetMapping("/api/me")
    Mono<ResponseEntity<Map<String, String>>> me(Mono<Principal> principal) {
        return principal.map(p -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", p.getName())));
    }
}
```

This is the **WebFlux alternative to the MVC approach**, not two controller classes registering the same endpoint together. If using functional endpoints, you can set headers on `ServerResponse` instead of `ResponseEntity`; if manipulating `ServerHttpResponse` directly, headers must be set before the response is committed. Choosing `Mono` or `Flux` does not change HTTP cache safety rules.

## 8. ETag, 304, and Easily Overlooked Edge Cases

When using `private, no-cache`, the browser may send `If-None-Match` or `If-Modified-Since` to revalidate a stored copy. The server can return `304 Not Modified` (with no body) if the representation is still valid. This saves bandwidth, **but 304 does not bypass authentication/authorization checks**.

```http
GET /api/preferences HTTP/1.1
Cookie: JSESSIONID=...
If-None-Match: "user-alice-rev-7"
```

```http
HTTP/1.1 304 Not Modified
Cache-Control: private, no-cache
ETag: "user-alice-rev-7"
```

The example is valid only after the server confirms the caller still has permission for that data and that the validator corresponds to **the exact representation they are allowed to view**. Do not generate the same ETag from shared content and skip authorization; do not let a global caching layer return 304 before the security filters run. For high-sensitivity data where `no-store` is chosen, there is usually no reason to build an ETag cache revalidation flow for that same response.

Other points to consider:

- **Login/logout and account switching:** invalidate the session or token on the server, clear sensitive state on the client, then test Back/Forward and switching accounts in the same browser. `Cache-Control` does not replace proper logout.
- **401, 403, and redirects:** inspect headers on both success and failure/redirect responses, especially when the body or URL reveals user information. Do not assume all branches pass through the same controller.
- **CDN/reverse proxy:** configure cache bypass for authenticated endpoints, check rules that force caching or ignore origin headers; do not trust that Spring configuration will win over every edge rule.
- **CORS, CSRF, MIME:** CORS governs browser access to responses; CSRF protects session-based actions; `nosniff` restricts MIME sniffing. None of these features by themselves prevent a shared cache from replaying another account's data.
- **Service workers and Cache API:** if a PWA application caches responses itself, it must have an explicit policy not to put sensitive data into `CacheStorage` or retain stale entries across login sessions.

## 9. Testing That User Data Is Not Stored or Replayed

### 9.1. Real HTTP Testing

Use an **actual GET request** to inspect the headers the client receives after passing through proxies/CDNs (checking `HEAD` does not always reflect the same GET path):

```bash
# Replace address and token with test environment details.
curl -sS -D - -o /dev/null \
  -H 'Authorization: Bearer <token-of-alice>' \
  'https://app.example.com/api/me'
```

On a private endpoint, expect `Cache-Control: no-store` (or Spring Security's default containing `no-store`), with no `public` directive or unintended shared cache lifetime. `Pragma`/`Expires` may also be present if the system uses Spring Security's default policy. With session cookies, replace the `Authorization` header with `Cookie` in a **test environment**, and never put real tokens/cookies into logs, documentation, or shared tools.

Test the same URL with Alice and Bob over **the exact network path production uses** (direct origin and CDN if present). Bob's body must contain only Bob's data and never Alice's information; no cache may serve another person's personalized response. Repeat after logout, account switching, page reload, navigating back, and permission changes. Observe `Age`, `Via`, `X-Cache`, or equivalent headers if provided by the proxy/CDN; these header names are provider-specific and do not substitute for inspecting the response body.

### 9.2. Integration Testing with Servlet

The example below uses `spring-security-test`, Spring Boot Test, and MockMvc. It builds MockMvc with the application's security filter chain to verify the policy on the endpoint from Section 6:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.context.WebApplicationContext;

@SpringBootTest
class ServletCacheHeadersTest {
    @Autowired WebApplicationContext context;
    MockMvc mvc;

    @BeforeEach
    void setup() {
        mvc = MockMvcBuilders.webAppContextSetup(context)
            .apply(springSecurity()).build();
    }

    @Test
    void personalResponseMustNotBeStored() throws Exception {
        mvc.perform(get("/api/me").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(header().string(HttpHeaders.CACHE_CONTROL, containsString("no-store")))
            .andExpect(jsonPath("$.user").value("alice"));
    }
}
```

The test confirms that the controller sets `no-store` and returns the mocked account. It **does not simulate a CDN**; real HTTP testing from Section 9.1 is still needed to catch misconfigurations along the network path.

### 9.3. Integration Testing with Reactive

For WebFlux applications with `WebTestClient` and `spring-security-test`, bind the test client to the application context so `mockUser` interacts properly with the security filters:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class ReactiveCacheHeadersTest {
    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient().build();
    }

    @Test
    void personalResponseMustNotBeStored() {
        client.mutateWith(mockUser("alice"))
            .get().uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(HttpHeaders.CACHE_CONTROL, ".*no-store.*")
            .expectBody().jsonPath("$.user").isEqualTo("alice");
    }
}
```

Testing payloads between two identities should add separate checks with two distinct security contexts. The test here verifies **the intended header**, and should not be treated as sufficient proof that real-world CDNs or browsers will not cache it.

## 10. Diagnosing Conflicting Configurations

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| `/api/me` returns `public, max-age=...` | `ResponseEntity`, a filter, gateway, or CDN set or overrode the header. | Set private endpoints back to `no-store`, and inspect headers after each intermediary layer. |
| Logged out, yet the Back button still shows old content | Cached HTML, back/forward page cache, SPA state, or service worker. | Re-verify authorization, clear sensitive state, use `no-store` for appropriate responses, and test per-browser behavior. |
| CDN serves Alice's data to Bob | Edge cache stores by URL without a bypass/isolation policy. | Stop caching personalized content, purge affected cached entries, and retest with two accounts. |
| Set `Cache-Control` in controller, but final response differs | A filter, reverse proxy, or CDN configuration altered header order/values. | Compare headers at origin and edge; find which configuration overrides or merges directives. |
| JS/CSS assets are downloaded repeatedly | Default `no-store` applied to static resources. | Choose a public cache policy for hashed assets while keeping personalized endpoints private. |
| `304` returned even though account permissions changed | Validators processed before authorization checks, or validator not tied to the permitted representation. | Run authorization before conditional handling and scope ETag/Last-Modified to the exact resource/user. |

An effective investigation workflow is to take a sample request, record the **URL, test identity, status, `Cache-Control`, `Vary`, `ETag`, `Age`, and the path origin → gateway → CDN → browser**, then compare at each hop. `Cache-Control` is a policy for compliant HTTP caches; real-world protection also depends on configuring intermediaries properly and preventing sensitive data exposure at the application layer.

## 11. Hands-on Exercise

A customer management system has three resources: `GET /api/customer/me` returns a private profile, `GET /api/ui/theme` returns low-sensitivity UI preferences, and `GET /assets/app.9c21a.js` is a JS file with a content hash. Previously, the entire system used `public, max-age=600` to reduce CDN load.

1. Propose updated `Cache-Control` policies for each endpoint and explain the risk of stale data appearing after switching accounts.
2. Add `.cacheControl(CacheControl.noStore())` to the `/api/customer/me` response in Servlet or Reactive. Keep the default security headers.
3. Create two test accounts; access the same URL through the CDN before/after switching accounts, and observe headers and bodies.
4. If the application uses an ETag for `/api/ui/theme`, verify current permissions **before** returning `304`.

**Solution guide:** Use `no-store` for the profile; theme can use `private, no-cache` if storing privately in the browser with mandatory revalidation is acceptable, or `no-store` if nothing should stay on the device; hashed JS uses `public` with a long cache lifetime. CDN rules must exclude `/api/customer/me` from shared caching. Endpoint tests confirm only one layer; the exercise is complete when the same URL cannot replay another account's content across every intermediary layer used in practice.

## References

- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): cache defaults and the principle of not overriding application-specific headers.
- [Spring Security — Servlet Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): customizing cache headers in Servlet.
- [Spring Security — Reactive Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): customizing cache headers in WebFlux.
- [Spring Framework — HTTP Caching (Spring MVC)](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html): `CacheControl`, `ResponseEntity`, ETag, and static resources.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): standard definitions of shared/private caches, `no-store`, `no-cache`, `private`, and validated responses.
