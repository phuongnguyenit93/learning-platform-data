# CacheControlHeadersWriter and Application-Set Headers

## Context: Does Spring Security Override Application Cache Policies?

An API in Spring Security may return a personal profile via `GET /api/me`. Meanwhile, the same application serves `/assets/app.1a2b.js`, which can be cached long-term because the filename includes a content fingerprint. Applying a single HTTP cache policy to every URL, or letting multiple layers modify headers independently, can both hurt performance and create the risk of storing and replaying sensitive data.

By default, Spring Security adds a set of anti-cache headers to protect user content. However, **the application is allowed to proactively set its own cache policy**. In Servlet, the component enforcing this rule is `CacheControlHeadersWriter`; in Reactive, the corresponding component is `CacheControlServerHttpHeadersWriter`.

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, where learners configure HTTP and browser defenses for both Servlet/WebFlux, test access paths, and diagnose deployment conflicts. The focus here is **precedence between Spring Security's default headers and existing response headers**, not replacing CSRF, CORS, CSP, HSTS, firewall, session, or MIME protection layers.

After this lesson, you will be able to:

- Explain the role of `CacheControlHeadersWriter` and the header set Spring Security supplies by default.
- Determine exactly when the **Servlet writer adds headers** and when it **skips the entire cache header set**.
- Understand the consequences when an application sets only `Cache-Control`, `Pragma`, or `Expires`.
- Choose appropriate policies for sensitive responses, personalized content, and public resources; avoid confusing cache policy with authorization.
- Configure Servlet/WebFlux, test with MockMvc/WebTestClient, and re-measure headers through CDN/gateway.

## 1. Spring Security's Default Header Set

When default HTTP security headers are enabled and the response has no application-set cache policy yet, Spring Security provides:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

| Header/directive | Primary meaning | Limitations |
| --- | --- | --- |
| `Cache-Control: no-store` | Compliant HTTP caches must not store the response. | Does not automatically clear JavaScript state, `localStorage`, PWA `CacheStorage`, or any prior copies. |
| `Cache-Control: no-cache` | If allowed to be stored, must revalidate before reusing a stored copy. | **Not synonymous** with do not store. |
| `max-age=0` | Grants no positive freshness interval. | Response can still be stored unless forbidden by `no-store`. |
| `must-revalidate` | Once stale, must successfully revalidate before reuse. | Does not replace `no-store`. |
| `Pragma: no-cache` | Compatibility with legacy cache behavior. | Standard semantics in RFC 9111 apply primarily to **requests**; response `Pragma` is not a primary anti-storage mechanism. |
| `Expires: 0` | Invalid date value is treated as a time in the past, marking the entry stale. | Does not itself forbid storing the body. |

The goal is to prevent a sensitive response from remaining in the browser cache and appearing when someone else uses the machine after the first user logs out. These headers do not eliminate the need for authentication, authorization, session invalidation, and client-side state cleanup.

**Note:** Other protective headers (`X-Content-Type-Options`, HSTS, `X-Frame-Options`, etc.) are separate writers. Customizing the **cache writer** does not disable all HTTP security headers.

## 2. Where Does `CacheControlHeadersWriter` Sit in Servlet?

Full class name:

```java
org.springframework.security.web.header.writers.CacheControlHeadersWriter
```

It implements the `HeaderWriter` interface and is configured within `HttpSecurity`'s security headers mechanism, typically via `HeadersWriterFilter`. By design, a servlet/controller can set headers on the response first; Spring Security inspects the response when the header writer runs and adds the default set only if there is no sign that the application is managing caching itself.

```mermaid
flowchart TD
    A["Request enters SecurityFilterChain"] --> B["Authenticate / authorize and process request"]
    B --> C["Application builds response and headers"]
    C --> D{"Status 304?"}
    D -- "Yes" --> E["Skip default cache headers set"]
    D -- "No" --> F{"Already has Cache-Control, Expires, or Pragma?"}
    F -- "Yes" --> E
    F -- "No" --> G["Add default Cache-Control, Pragma, Expires"]
    E --> H["Response sent to client"]
    G --> H
```

The diagram depicts the **decision conditions** of `CacheControlHeadersWriter` (Servlet), and does not imply every filter or handler always executes in a strictly linear order. In reality, a servlet response can be committed at multiple points, so filter ordering and header write timing must still be considered.

### 2.1. An Easily Missed Detail: Having **Just One** of the Three Headers

In current Spring Security's `CacheControlHeadersWriter` source code, the writer **skips** inserting the entire default header set if **any** of the following conditions hold:

- The response already has `Cache-Control`.
- The response already has `Expires`.
- The response already has `Pragma`.
- The response status is `304 Not Modified`.

This is a check for **header presence**, not a check for whether that header is **safe** or **complete**. The writer does not treat `Cache-Control: public` as "dangerous" and replace it with `no-store`; whatever policy the application sets, the application must take responsibility for it.

You can picture the Servlet logic in standalone pseudocode:

```java
// Decision illustration, not code copied from the library:
if (status == 304 || has("Cache-Control")
        || has("Expires") || has("Pragma")) {
    return; // Do not add the default set
}
writeDefaultCacheControlPragmaExpires();
```

Outcomes in typical cases:

| Response **before** the cache writer runs | What does the Servlet cache writer do? | What to watch out for |
| --- | --- | --- |
| `200`, no `Cache-Control`/`Expires`/`Pragma` | Adds all **three default headers**. | Data is protected with `no-store` unless a later layer overrides it. |
| `200`, already has `Cache-Control: no-store` | Does not add `Pragma` or `Expires`. | `no-store` suffices for modern HTTP caches; for legacy compatibility, explicitly set the full header set. |
| `200`, already has `Cache-Control: public, max-age=3600` | Does not add anti-cache headers. | Appropriate only for public content, never for account-specific data. |
| `200`, only `Pragma: no-cache` | Does not add `Cache-Control` or `Expires`. | **Risk of under-configuration:** response `Pragma` has no standard no-store semantics. |
| `200`, only `Expires: 0` | Does not add `Cache-Control` or `Pragma`. | Cached entry may be stale yet still stored. |
| `200`, only `ETag` or `Last-Modified` | May add the default cache set. | A validator alone does **not** signal that the application set a cache policy. |
| `304 Not Modified`, none of the three headers | Does not add the default set. | Verify the policy of the stored entry and headers on the corresponding `200`/`304` flows. |
| `200`, only `Content-Type`, `CSP`, or HSTS | Adds the default cache set. | Other headers do not affect this condition. |

A common misconception is "if Spring Security sees `Expires: 0`, it will just fill in the missing `Cache-Control`." With the Servlet writer above, **it skips the entire set** because it assumes the application is already managing caching on that response. Therefore, testing only for the presence of `Pragma` or `Expires` is insufficient.

### 2.2. `304` Is a Special Case

For a `304 Not Modified` response, Servlet's `CacheControlHeadersWriter` does not automatically insert the default anti-cache headers. This aligns with allowing properly designed **conditional GET** flows to work.

However, **skipping the header writer does not remove existing headers**: if the application already set `Cache-Control`, that policy must still be evaluated. `304` carries no body; a cache may reuse **a previously stored body** after successful revalidation. For user-specific content, the origin must **authenticate and authorize the current caller before returning `304`**, while maintaining valid cache metadata for the corresponding representation.

Example valid flow for low-sensitivity UI preferences:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "prefs-17"
Content-Type: application/json

{"theme":"dark"}
```

On the next request, if still authorized and data is unchanged:

```http
GET /api/preferences HTTP/1.1
If-None-Match: "prefs-17"
Cookie: JSESSIONID=<test-session>
```

```http
HTTP/1.1 304 Not Modified
Cache-Control: private, no-cache
ETag: "prefs-17"
```

In practice, `304` includes additional headers required by RFC 9110 where applicable. Never return `304` solely because the ETag matches if the session has expired, the account changed, or view permission was revoked. For confidential data using `no-store`, do not rely on ETag-based cache reuse.

## 3. Application-Set Headers: `setHeader`, `addHeader`, and `ResponseEntity`

### 3.1. Setting a Policy for a Response

In Servlet, the application can use:

```java
response.setHeader("Cache-Control", "no-store");
```

If this statement executes before the cache writer decides, the writer sees `Cache-Control` is already present and **does not add** the default set. Afterward, the response usually contains only `Cache-Control: no-store` among the three cache headers, unless another layer added the others.

Similarly, when a Spring MVC controller returns `ResponseEntity`:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;

// In a controller already protected by authentication/authorization:
return ResponseEntity.ok()
    .cacheControl(CacheControl.noStore())
    .body(accountDto);
```

`CacheControl.noStore()` emits `Cache-Control: no-store`. This is a clean way to set an explicit policy for sensitive responses without disabling the default security headers mechanism. For endpoints serving static files, `CacheControl.maxAge(...)` can specify time-bounded public caching.

### 3.2. Setting the Full Header Set When Legacy Compatibility Is Needed

When older proxies/clients must still be supported and you want to emit all three headers, the application can explicitly send:

```java
return ResponseEntity.ok()
    .header(HttpHeaders.CACHE_CONTROL,
            "no-cache, no-store, max-age=0, must-revalidate")
    .header(HttpHeaders.PRAGMA, "no-cache")
    .header(HttpHeaders.EXPIRES, "0")
    .body(accountDto);
```

`HttpHeaders` here is `org.springframework.http.HttpHeaders`. This style illustrates the full policy; if Spring Security already handles it properly and the application is not overriding it, there is no need to repeat it in every controller. Use a consistent, centralized policy to avoid two sources managing headers simultaneously.

### 3.3. Do Not Use `addHeader` to Stack Conflicting Policies

Two distinct servlet response methods:

```java
response.setHeader("Cache-Control", "no-store");
response.addHeader("Cache-Control", "public, max-age=600");
```

`setHeader` **replaces** previous values of the same header name; `addHeader` **appends** a value. The result can produce multiple conflicting `Cache-Control` values. Caches and proxies may combine or interpret values according to their own rules; never assume that having `no-store` in one value means the final configuration is guaranteed safe.

If you need to change a policy set by another filter, identify **which component owns the final header** and use a consistent replacement mechanism. Do not write a "patch" filter that appends `public` to a response already carrying `no-store`. Nor should you write a "patch" filter that adds `Pragma: no-cache` assuming the writer will fill in the rest.

### 3.4. Application Headers vs. Post-Reverse-Proxy Headers

A response at the origin may be:

```http
Cache-Control: no-store
```

yet at the CDN become:

```http
Cache-Control: public, max-age=600
```

Spring Security's header set cannot protect a response if a gateway/edge **rewrites** headers after the application responds, or forces caching of private data by URL. Always compare at the origin and over the external Internet/corporate network path, especially for `/api/me`, payroll tables, invoices, tokens, and login HTML pages.

## 4. How Should Header Ownership Rules Be Designed?

A sound policy starts from data sensitivity and authorized audience:

| Resource group | Recommended `Cache-Control` | Who should own the policy? |
| --- | --- | --- |
| Profiles, balances, invoices, account pages, responses with tokens | `no-store` | Controller or shared policy filter; keep Spring Security defaults when no exception is needed. |
| Low-sensitivity private UI preferences, browser storage permitted | `private, no-cache` | Explicit handler/service; revalidation must follow permission checks. |
| Low-sensitivity personal config tolerating short-term staleness | `private, max-age=60` *(example)* | API team accountable for staleness window after permission changes. |
| Content-hashed static CSS/JS/images | `public, max-age=31536000` | Static resource handler or gateway, never applied to authenticated HTML. |
| Public catalog APIs | `public, max-age=300` *(example)* | Public endpoint and CDN with matching rules. |
| `304` for cacheable resources | Matches corresponding `200` policy | Controller/conditional request handler, after authorization checks. |

**Security principle:** `Cache-Control` controls HTTP response storage and reuse. It is **not** authorization. With shared caches, ensure proxies/CDNs never serve Person A's cached personalized copy to Person B. `Vary: Cookie` can distinguish variants but does not replace `no-store`, `private`, or authorization. `Pragma: no-cache` and `Expires: 0` likewise do not replace `no-store`.

## 5. Complete Example in Spring MVC (Servlet)

A simple application needs to block `/api/me` if unauthenticated; the controller sets `no-store`. Hashed static files are permitted long-term caching.

### 5.1. Keeping the Default Cache Writer

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/me").authenticated()
            .anyRequest().permitAll());

        // Do not disable cacheControl; keep default security headers.
        return http.build();
    }
}
```

This is a Spring Security configuration using the modern `SecurityFilterChain` DSL. In a real application, authentication, CSRF, session, CORS, and other policies must be configured as required. Securing the URL is mandatory before the controller accesses account details.

### 5.2. Writing `no-store` from the Controller

```java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountServletController {

    @GetMapping("/api/me")
    ResponseEntity<Map<String, String>> me(Authentication authentication) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", authentication.getName()));
    }
}
```

Successful responses carry `Cache-Control: no-store`. Since this value is set by the application, **do not assume** Spring Security also adds `Pragma`/`Expires`. If a controller does not set cache headers, Spring Security's default trio typically appears.

### 5.3. Intentional Caching for Static Resources

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.http.CacheControl;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class AssetsConfig implements WebMvcConfigurer {

    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365)).cachePublic());
    }
}
```

Use the long-lived rule only if **filenames change whenever content changes** (e.g. `app.82ad14.js`). Never allow files containing personal data to be served from this path. The code above sets `Cache-Control` for the resource handler; it **does not automatically guarantee** downstream gateways honor the policy, nor does it emit every legacy HTTP compatibility header.

### 5.4. When Should You Disable `CacheControlHeadersWriter`?

If a system actively manages **all** cache policies through a trusted filter or gateway, you can disable only Spring Security's cache writer:

```java
http.headers(headers -> headers
    .cacheControl(cache -> cache.disable()));
```

This is **different** from:

```java
http.headers(headers -> headers.disable());
```

The first snippet disables only the default cache writer. The second disables **all security headers configured via that block**, which can affect other defenses such as `nosniff` or HSTS. Never disable all security headers just to cache CSS/JS. When disabling only the cache writer, you must proactively cover success responses, errors, redirects, and routes bypassing normal controllers.

## 6. Corresponding Approach in Spring WebFlux (Reactive)

In Reactive, Spring Security uses the class:

```java
org.springframework.security.web.server.header.CacheControlServerHttpHeadersWriter
```

This class implements `ServerHttpHeadersWriter` and supplies the same **default anti-cache header set**. Spring Security documentation also notes that applications can attach headers to `ServerHttpResponse` to manage caching, such as for CSS/JS. Exact logic for detecting pre-existing headers and response commit timing should be verified against the **Spring Security version in use**. The `Pragma`/`Expires`/`304` condition table in Section 2 reflects verified details from **Servlet** `CacheControlHeadersWriter`, and should not be assumed verbatim across all WebFlux versions without verification.

### 6.1. Keeping Default Security Headers in WebFlux

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain filterChain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/api/me").authenticated()
                .anyExchange().permitAll())
            .build();
    }
}
```

### 6.2. Application Setting Cache-Control on a Reactive Response

```java
import java.security.Principal;
import java.util.Map;

import reactor.core.publisher.Mono;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountReactiveController {

    @GetMapping("/api/me")
    Mono<ResponseEntity<Map<String, String>>> me(Mono<Principal> principal) {
        return principal.map(p -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", p.getName())));
    }
}
```

This example **replaces** the Servlet controller in Section 5; do not use both controllers for the same endpoint simultaneously. In WebFlux, you can also set headers on `ServerResponse` (functional endpoints) or `ServerHttpResponse`; this must happen before the response commits. Setting `CacheControl.noStore()` via `ResponseEntity` keeps syntax consistent across both stacks.

To disable **only** the Reactive cache writer when truly needed:

```java
http.headers(headers -> headers
    .cache(cache -> cache.disable()));
```

Do not confuse the DSLs: Servlet uses `cacheControl(...)`, Reactive uses `cache(...)`.

## 7. Testing `CacheControlHeadersWriter` Directly (Servlet)

A small test using `MockHttpServletResponse` verifies **the writer mechanism itself**, independent of controllers, CDNs, or Spring Boot configuration. The snippet below demonstrates JUnit 5 and Spring Test:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.writers.CacheControlHeadersWriter;

class CacheControlHeadersWriterTest {

    private final CacheControlHeadersWriter writer =
        new CacheControlHeadersWriter();

    private MockHttpServletResponse apply(MockHttpServletResponse response) {
        writer.writeHeaders(new MockHttpServletRequest(), response);
        return response;
    }

    @Test
    void addsDefaultsWhenNoCacheHeadersExist() {
        MockHttpServletResponse result =
            apply(new MockHttpServletResponse());

        assertTrue(result.getHeader(HttpHeaders.CACHE_CONTROL)
            .contains("no-store"));
        assertEquals("no-cache", result.getHeader(HttpHeaders.PRAGMA));
        assertEquals("0", result.getHeader(HttpHeaders.EXPIRES));
    }

    @Test
    void preservesApplicationCacheControlWithoutAddingLegacyHeaders() {
        MockHttpServletResponse response = new MockHttpServletResponse();
        response.setHeader(HttpHeaders.CACHE_CONTROL, "private, max-age=60");

        MockHttpServletResponse result = apply(response);

        assertEquals("private, max-age=60",
            result.getHeader(HttpHeaders.CACHE_CONTROL));
        assertNull(result.getHeader(HttpHeaders.PRAGMA));
        assertNull(result.getHeader(HttpHeaders.EXPIRES));
    }

    @Test
    void presenceOfPragmaAloneSuppressesDefaultTrio() {
        MockHttpServletResponse response = new MockHttpServletResponse();
        response.setHeader(HttpHeaders.PRAGMA, "no-cache");

        MockHttpServletResponse result = apply(response);

        assertNull(result.getHeader(HttpHeaders.CACHE_CONTROL));
        assertNull(result.getHeader(HttpHeaders.EXPIRES));
        assertEquals("no-cache", result.getHeader(HttpHeaders.PRAGMA));
    }

    @Test
    void presenceOfExpiresAloneSuppressesDefaultTrio() {
        MockHttpServletResponse response = new MockHttpServletResponse();
        response.setHeader(HttpHeaders.EXPIRES, "0");

        MockHttpServletResponse result = apply(response);

        assertNull(result.getHeader(HttpHeaders.CACHE_CONTROL));
        assertNull(result.getHeader(HttpHeaders.PRAGMA));
        assertEquals("0", result.getHeader(HttpHeaders.EXPIRES));
    }

    @Test
    void notModifiedDoesNotGainDefaultHeaders() {
        MockHttpServletResponse response = new MockHttpServletResponse();
        response.setStatus(304);

        MockHttpServletResponse result = apply(response);

        assertNull(result.getHeader(HttpHeaders.CACHE_CONTROL));
        assertNull(result.getHeader(HttpHeaders.PRAGMA));
        assertNull(result.getHeader(HttpHeaders.EXPIRES));
    }
}
```

This is a unit test for the documented `CacheControlHeadersWriter` behavior; when upgrading libraries, it can serve as a **regression test** for applications relying on skip conditions. The test does not verify whether browsers/CDNs store data and does not replace filter chain integration testing.

If using another version and a test no longer holds, check the documentation/source code of the **running version**, then adjust the application policy to match actual behavior; do not hastily disable all security headers just to make tests pass.

## 8. Servlet and Reactive Integration Testing

### 8.1. MockMvc: Verifying Final Endpoint Headers

Example snippet inside a test with `MockMvc` configured with Spring Security test support:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.springframework.http.HttpHeaders;

// Test /api/me authenticated with mock user.
mvc.perform(get("/api/me").with(user("alice")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        HttpHeaders.CACHE_CONTROL, containsString("no-store")))
    .andExpect(jsonPath("$.user").value("alice"));
```

In an application whose default endpoints **do not set cache headers themselves**, you can add tests expecting all three headers (`Cache-Control`, `Pragma`, `Expires`); if an endpoint **sets** its own `Cache-Control`, the test must reflect that policy instead of unconditionally expecting all three headers.

### 8.2. WebTestClient: Inspecting WebFlux Responses

With a test client bound to the application context and `springSecurity()` applied from `spring-security-test`:

```java
// mockUser imported from:
// SecurityMockServerConfigurers.mockUser

client.mutateWith(mockUser("alice"))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        "Cache-Control", ".*no-store.*")
    .expectBody().jsonPath("$.user").isEqualTo("alice");
```

The test reflects the policy ultimately returned by the controller/WebFlux security pipeline rather than assuming Servlet writer specifics. You must set up `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).configureClient().build()` or the equivalent for your stack.

### 8.3. Real HTTP Testing Through Proxy/CDN

Use test environment credentials and an actual GET request:

```bash
curl -sS -D - -o /dev/null \
  -H 'Authorization: Bearer <test-token>' \
  'https://app.example.com/api/me'
```

Inspect `Cache-Control`, `Pragma`, `Expires`, `Age`, and proxy/CDN headers such as `Via` or `X-Cache` if provided. Compare the **same request** at the origin and at the edge. `curl` alone does not fully simulate a browser cache.

Recommended checks include:

1. Alice calls `GET /api/me`, then Bob calls the **same URL** through the CDN: Alice's data must never appear in Bob's response.
2. Log out, switch accounts, test Back/Forward, open another tab, and retry on the same device.
3. Produce responses with **only `Pragma`** or **only `Expires`** in a test environment to detect whether the application accidentally drops safe `Cache-Control`.
4. Verify public-cacheable endpoints emit `Cache-Control: public, max-age=...` after security filters and gateway.
5. For endpoints using ETags, test `304` after access is revoked; the server must enforce authentication/authorization before permitting reuse of a stored copy.

Only by measuring along the real delivery path can you verify that edge configuration does not nullify origin policies.

## 9. Diagnosing Real-World Failures

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Only `Pragma: no-cache` appears, no `Cache-Control` | App or filter set `Pragma`, causing Servlet writer to skip the whole set. | Set `Cache-Control: no-store` on sensitive endpoints; fix whatever emits `Pragma` alone. |
| Only `Expires: 0` appears, no `no-store` | Pre-existing `Expires` caused Servlet writer to skip defaults. | Configure the proper header set from the policy-owning source. |
| `Cache-Control: public` appears on a private API | Controller, resource handler, or proxy emitted an inappropriate policy. | Switch private API to `no-store`; check edge bypass rules. |
| `Cache-Control: no-store` present, but `Pragma`/`Expires` missing | Application set a single header, so writer did not add the rest. | Not a bug for modern HTTP caches; add legacy headers only if truly needed with a clear policy. |
| Static resources are not cached despite MVC config | Resource handler is not actually handling the URL, filter/gateway overrides, or asset served via another branch. | Check handler mapping, origin/edge headers, and asset paths. |
| Response has multiple conflicting `Cache-Control` values | Multiple layers used `addHeader` or appended duplicate headers. | Establish one owner; replace the policy once rather than stacking values. |
| `304` lacks default anti-cache headers | Servlet writer intentionally skips status `304`. | Inspect both `200` and `304` flows for the resource; verify validators and authorization. |
| MockMvc test headers differ from browser | Security filters not attached in test, or reverse proxy rewrites headers in production. | Test with the Spring Security filter chain, then compare origin vs. edge. |
| Disabled only cache writer, yet `Cache-Control` still appears | Controller, resource handler, or proxy set it explicitly. | Find the remaining header source; disabling the writer does not delete existing headers. |
| Old data still visible via Back after logout | Old HTTP cache, bfcache, SPA state, service worker, or broken session invalidation. | Verify permissions, clear sensitive state, apply `no-store`, and test in real browsers. |

A practical investigation method is tracing one response from **controller → Spring Security writer → gateway → CDN → browser**. Record status, cache headers, test identity, and relevant response body. Where two hops diverge, trace back the filter, interceptor, or edge rule applied at that hop. Never record real tokens or cookies in investigation notes.

## 10. Hands-on Exercise

A Spring Security application exposes three endpoints:

- `GET /api/account/me` returns the per-user profile.
- `GET /api/preferences` returns UI preferences, non-sensitive, acceptable to store in private cache.
- `GET /assets/main.28af3d.js` returns public JS with a hashed filename.

A legacy filter wrote:

```java
response.setHeader("Pragma", "no-cache");
```

on every response. The development team assumes Spring Security will automatically fill in `Cache-Control: no-store` on the remaining responses.

**Tasks:**

1. Based on the Servlet `CacheControlHeadersWriter` conditions, explain whether this assumption is true or false and why.
2. Propose policies for all three endpoints, clarifying which need `no-store`, which can use `private, no-cache`, and which can use `public, max-age`.
3. Write or update a MockMvc test confirming that having **only `Pragma`** causes the writer to skip the entire default header set.
4. Verify that `/api/preferences` `304` responses use a representation-accurate validator and perform authorization checks before reusing stored content.
5. Execute GETs with two accounts through the CDN; compare headers/bodies against the origin and identify any override points.

**Solution guide:** The assumption is false because the presence of `Pragma` alone causes the Servlet writer to skip adding defaults. Profiles use `Cache-Control: no-store`; preferences can use `private, no-cache` if risk-appropriate and always revalidated before use; hashed JS uses `public` with a long cache lifetime. Remove the legacy filter or turn it into a complete policy emitter per resource type, while ensuring personalized endpoint headers are never overridden by gateway/CDN. Writer unit tests verify code behavior; end-to-end tests verify data is never replayed to another account.

## References

- [Spring Security — HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default cache header set and precedence of application-set headers.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): using `HttpServletResponse.setHeader` and customizing `cacheControl`.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): corresponding writer and `cache` configuration in `ServerHttpSecurity`.
- [Javadoc — CacheControlHeadersWriter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/header/writers/CacheControlHeadersWriter.html): class, `HeaderWriter` interface, added header set.
- [CacheControlHeadersWriter Source — Spring Security](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/header/writers/CacheControlHeadersWriter.java): check conditions for `Cache-Control`, `Expires`, `Pragma`, and `304` status (verify against your exact version).
- [Javadoc — CacheControlServerHttpHeadersWriter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/header/CacheControlServerHttpHeadersWriter.html): cache writer for Reactive.
- [Spring Framework — HTTP Caching in MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html): `CacheControl`, `ResponseEntity`, ETag, and static resources.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): store/reuse mechanics, `no-store`, `no-cache`, shared/private caches.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): `304 Not Modified` and validators.
