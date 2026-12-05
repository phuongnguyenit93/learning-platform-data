# Meaning of no-store, no-cache, and Revalidation Policies

## Context and Goals

In a Spring Security application, an HTTP response can travel through the browser, reverse proxy, CDN, and application before reaching the user. Some of these components can **store responses and reuse them**. For public CSS, this is a useful performance optimization; for account profiles, invoices, or session-bound data, an incorrect caching rule can expose stale data or another account's information to the user.

This lesson belongs to the **Caching and MIME** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The primary focus is understanding `no-store`, `no-cache`, and HTTP **revalidation** (verifying a cached entry with the origin server); then applying them in Spring Security systems on **Servlet** and **Reactive**, testing browser security scenarios, and diagnosing conflicts between the application and intermediary layers. CORS, CSRF, CSP, HSTS, MIME protection, and HTTP firewalls protect other aspects; they do not replace a caching policy.

After this lesson, learners will be able to:

- Explain why **`no-cache` does not mean "do not store"** and why `no-store` is more appropriate for sensitive data.
- Distinguish between **storing**, **reusing while fresh**, and **revalidating** an HTTP response.
- Correctly read `If-None-Match`, `If-Modified-Since`, `ETag`, `Last-Modified`, and `304 Not Modified` responses.
- Choose policies based on data risk, login session, user scope, and HTTP cache type.
- Apply `CacheControl` in Spring MVC/WebFlux and verify actual HTTP behavior.

## 1. Three Distinct Operations: Store, Reuse, and Revalidate

An HTTP cache is a component that can retain responses to serve subsequent requests. A **private cache** typically serves only one user (such as a browser cache); a **shared cache** serves multiple users (such as a CDN or reverse proxy). These are HTTP caching concepts: application-managed caches like Redis, Spring Cache, `localStorage`, or `CacheStorage` are separate mechanisms.

Distinguish the three stages:

1. **Store:** receive an HTTP response and retain its content/metadata if rules permit.
2. **Reuse:** use the stored copy to fulfill a new request; in some cases, the cache does not need to send a request to the origin.
3. **Revalidate:** send a request to the origin to ask whether the stored copy is still usable. If valid, the origin may return `304`; if the content changed, the origin returns a full response, typically `200`.

For example, two `GET /api/preferences` calls can use the same URL yet represent two different accounts. The server must always verify the caller and determine the permitted representation; **ETag or status code `304` is not an authorization mechanism**.

| Response header | Can a cache store it? | Can it reuse without asking origin? | Typical use case |
| --- | --- | --- | --- |
| `Cache-Control: no-store` | **No**, for compliant HTTP caches | No, because that response is not stored | Confidential, private data, or data at risk after logout |
| `Cache-Control: no-cache` | **Yes** | **No**, must revalidate successfully | Want to keep a copy but always verify before using |
| `Cache-Control: private, no-cache` | Browser/private cache may; shared cache **no** | Must revalidate | Low-sensitivity personalization; device storage acceptable |
| `Cache-Control: private, max-age=60` | Private cache may | **Yes**, while fresh | Low-sensitivity personalization, tolerating up to ~60s staleness |
| `Cache-Control: public, max-age=3600` | Private and shared caches may | **Yes**, while fresh | Public content |
| `Cache-Control: max-age=0, must-revalidate` | **Yes** | Usually must revalidate because the copy becomes stale immediately | Conditional reuse policy, **does not prohibit storing** |

The columns reflect compliant RFC 9111 HTTP cache behavior, while other general conditions such as status, method, `Vary`, and `Authorization` still apply. Being cacheable does not mean every cache will choose to store it.

## 2. `no-store`: Instructing Caches Not to Store the Response

`no-store` on a **response** instructs compliant HTTP caches **not to store any part of that response** for reuse. The policy applies to both private and shared caches:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountId":"a-17","balance":125000}
```

A subsequent load cannot be served from *this response copy* in a compliant HTTP cache. It is the right choice for:

- Identity details, accounts, payments, personal profiles, and search results containing private data.
- HTML screens after login, especially on shared devices.
- Responses containing tokens, temporary credentials, or data that must reflect revoked access immediately.
- Endpoints where bandwidth savings are not worth the risk of data persisting in the browser cache.

**Limitations to understand clearly:**

- `no-store` on a response **does not delete** copies that were already stored before the policy took effect. Addressing old entries requires reviewing delivery configuration and cache invalidation across relevant layers.
- It **does not guarantee removing all traces from memory or the device**: JavaScript state, self-caching service workers, `localStorage`, downloaded files, screenshots, or navigation history lie outside the scope of normal HTTP response caches.
- Back/Forward behavior, page memory, and back/forward cache (bfcache) depend on browser, version, and specific policies. You must test and clear sensitive state on logout; `no-store` does not replace ending the session.
- HTTP caches are not malicious adversaries: buggy, misconfigured, or non-compliant caches can still expose content. Therefore, `no-store` must go hand in hand with HTTPS, authorization, and CDN/gateway configuration.

### Request `no-store` vs. Response `no-store`

A client can also send:

```http
GET /api/account HTTP/1.1
Cache-Control: no-store
```

According to RFC 9111, a request `no-store` asks caches **not to store any part of that request or its corresponding response**. This is a directive for the current request; **it does not replace** the server emitting `Cache-Control: no-store` on the response to enforce a consistent policy across all clients.

## 3. `no-cache`: May Be Stored, Must Revalidate Before Use

The name `no-cache` is easily misunderstood. For a **response**, this directive **does not prohibit storing**; it specifies that a cache must not use a stored copy for a subsequent request **until it has successfully revalidated with the origin server**. This rule applies even if the cache considers the response fresh.

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "prefs-rev-12"

{"theme":"dark","language":"vi"}
```

Here:

- `private` prevents shared caches from storing the response; browser/private caches may still store it.
- `no-cache` requires private caches to contact the origin before using the response.
- `ETag` is the validator allowing the origin to check whether the stored copy is still valid; `"prefs-rev-12"` is illustrative, and in a real system must accurately correspond to that representation's content and access rights.

**Do not use `no-cache` for highly sensitive responses** on the assumption that "having to ask the server makes it safe." The body can still be stored on the device, and a misimplemented revalidation mechanism can allow old content to be reused. When you want to prevent HTTP caches from retaining the body, choose `no-store`.

### `no-cache` in a Request

```http
GET /api/preferences HTTP/1.1
Cache-Control: no-cache
```

When the **client** sends `no-cache`, it asks caches not to satisfy this request from a stored copy without successful revalidation. This is how a client requests fresh validation, but **it does not itself forbid** a cache from storing the response. Always distinguish request directives from response directives when reading logs.

## 4. How Revalidation Works via `ETag` and `304`

`no-cache` can improve data reliability while avoiding re-downloading the entire body. To do so, the origin provides a **validator**:

- `ETag`: identifier for a version of the representation, e.g. `ETag: "pref-r3"`. There are strong ETags (`"..."`) and weak ETags (`W/"..."`); weak validators indicate semantic equivalence and are not suitable for operations requiring byte-for-byte matching.
- `Last-Modified`: timestamp when the representation was last modified; clients may send `If-Modified-Since`. Time precision is generally coarser than ETag.
- `If-None-Match` / `If-Modified-Since`: conditional request headers. If both appear, HTTP rules prioritize `If-None-Match` according to the corresponding semantics.

### 4.1. Flow When Data Has Not Changed

First request:

```http
GET /api/preferences HTTP/1.1
Cookie: JSESSIONID=<session-A>
```

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "opaque-rev-12"
Content-Type: application/json

{"theme":"dark"}
```

Subsequent request (browser **already stored** the body but must revalidate):

```http
GET /api/preferences HTTP/1.1
Cookie: JSESSIONID=<session-A>
If-None-Match: "opaque-rev-12"
```

The origin checks the session/permission to view the resource, sees that the current representation matches the validator, and returns:

```http
HTTP/1.1 304 Not Modified
Cache-Control: private, no-cache
ETag: "opaque-rev-12"
```

`304` **contains no body**. The cache updates the metadata of the stored entry from the `304` response and uses the stored body **only when** HTTP caching conditions are met, including successful revalidation and matching the proper variant. The browser can render the UI identically to receiving `200`, even though the Network panel shows `304`.

### 4.2. Flow When Data Has Changed

```http
GET /api/preferences HTTP/1.1
Cookie: JSESSIONID=<session-A>
If-None-Match: "opaque-rev-12"
```

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "opaque-rev-13"
Content-Type: application/json

{"theme":"light"}
```

The origin returns the new representation with a new validator. The cache can replace the old entry under current storage rules; the next request must still revalidate because of `no-cache`.

### 4.3. Flow When Access Is No Longer Permitted

If Alice has logged out, her session has expired, or her permissions were revoked, the origin **must evaluate authentication/authorization for the current request** before deciding to return `304`. For instance, the right response could be `401 Unauthorized` for an unauthenticated session or `403 Forbidden` for an authenticated user who no longer has view permission.

**Critical mistake:** middleware merely compares `If-None-Match` against an ETag and returns `304` before checking identity. The browser could reuse the old body even though the current user no longer has access. A validator is metadata for HTTP conditionals, not an access ticket.

```mermaid
sequenceDiagram
    participant B as Browser cache
    participant S as Spring Security + API
    B->>S: GET /api/preferences (session A)
    S->>S: Authenticate & authorize
    S-->>B: 200 + private, no-cache + ETag r12 + body
    Note over B: Keep body in private cache
    B->>S: GET + If-None-Match r12 (session A)
    S->>S: Check permissions, compute current validator
    alt Content unchanged, still authorized
      S-->>B: 304 + ETag r12 + Cache-Control
      Note over B: Use stored body
    else Content changed, still authorized
      S-->>B: 200 + ETag r13 + new body
    else Session expired or unauthorized
      S-->>B: 401 or 403
      Note over B: Must not use old body
    end
```

### 4.4. Important Conditions When Generating `304`

- `304 Not Modified` is meaningful only for conditional `GET`/`HEAD` requests; do not emit `304` for mutating `PUT`/`POST` updates. For preconditions on state-changing operations, `412 Precondition Failed` applies under the corresponding HTTP semantics.
- Per RFC 9110, a `304` response must include headers such as `Cache-Control`, `Content-Location`, `Date`, `ETag`, `Expires`, and `Vary` **if they would have been sent in the corresponding `200` response**; do not send a body.
- The ETag must describe **the authorized representation**. If the body varies by user/permission, the version used for validation must be tied to that exact representation. Avoid generating a shared validator for distinct bodies.
- `Vary` helps caches distinguish response variants by request header; it is not access control. `Vary: Cookie` or `Vary: Authorization` **does not replace** `private`/`no-store` and authorization checks.
- Use opaque validators, and do not embed emails, tokens, account numbers, or sensitive data in an ETag. Persistent per-user ETags can also introduce tracking risks if carelessly designed.
- If the cache has no valid stored copy or the server has no validator, the client must receive the appropriate payload (usually `200` with body), and one cannot assume `304` means "a safe response."

## 5. How `must-revalidate`, `max-age=0`, and `private` Differ from `no-cache`

These directives often appear alongside `no-cache`, yet they carry different meanings.

| Directive | Actual effect | What **must not** be inferred |
| --- | --- | --- |
| `must-revalidate` | **Once the stored copy is stale**, the cache must revalidate successfully before using it; if the origin is unreachable, it must not serve stale content against the directive. | Does not mean the cache must ask the origin while still fresh; does not prohibit storing. |
| `max-age=0` | Freshness lifetime is 0 seconds; the stored entry quickly becomes stale and needs a valid basis to be reused. | Does not mean do not store; not synonymous with `no-store`. |
| `private` | Prevents **shared caches** from storing the response; private caches may still store it. | Does not guarantee the browser will purge the response on logout. |
| `public` | Allows shared caches to store under appropriate HTTP conditions. | Inappropriate for user-specific data. |
| `s-maxage=N` | Sets freshness lifetime for **shared caches**, with additional RFC-defined effects. | Not to be used as account access control. |
| `no-cache` | Requires revalidation **before every reuse** of a stored copy. | Does not prohibit storing, even when paired with `max-age=0`. |
| `no-store` | Instructs HTTP caches **not to store** the response. | Does not wipe all state/copies outside HTTP caches. |

Two easily confused examples:

```http
Cache-Control: private, max-age=300, must-revalidate
```

The browser may reuse the content while fresh (about 5 minutes, accounting for full response age); **only once stale** is revalidation forced. If access is revoked during that window, this policy can leave the UI displaying stale content. Use only when that behavior is acceptable.

```http
Cache-Control: private, no-cache, must-revalidate
```

Private caches may store it; because of `no-cache`, every reuse attempt must revalidate successfully. `must-revalidate` does not turn this policy into `no-store` and generally does not change the revalidation requirement that `no-cache` already enforces.

**Lesser-known security note:** According to RFC 9111, `must-revalidate` is one of the directives that can allow a **shared cache** to store/reuse a response to a request containing `Authorization` under standard conditions, similar to certain uses of `public` or `s-maxage`. Therefore, do not assume "having a bearer token" or "having `must-revalidate`" automatically blocks shared caching. Account-bound data needs appropriate `private` or `no-store` directives, plus verification of CDN rules.

## 6. Choosing Policies in a Spring Security System

| Response type | Preferred policy | Behavior when permissions or data change |
| --- | --- | --- |
| `/api/me`, balances, invoices, identity details, sensitive internal pages | `no-store` | Always call the server when loading data; keep no body in HTTP caches. |
| User UI settings, **low-sensitivity**, local storage acceptable | `private, no-cache` | Must revalidate on every reuse and **check permissions before `304`**. |
| Low-sensitivity personal preferences tolerating delayed updates | `private, max-age=60` *(example)* | Allows fresh reuse for 60 seconds; requires an explicit product decision. |
| Login/logout HTML, responses with tokens or one-time codes | `no-store` | Avoid keeping sensitive content and state on the device. |
| Content-hashed public JS/CSS | `public, max-age=31536000, immutable` | Filename changes when content changes; contains no user-specific data. |
| Public catalog data updated periodically | `public, max-age=300` *(example)*, optionally with validators | Can use shared caches and revalidate per freshness policy. |

There is no single `Cache-Control` value suitable for every endpoint. Start by asking: *what information does the response contain, where may it be stored, who is allowed to view it, and how long can stale data be tolerated?*

### Same URL Does Not Mean Same User

For `GET /api/me`, Alice's and Bob's paths are identical, but their representations are not. If a reverse proxy is configured to cache by URL while ignoring policy, Bob risks receiving Alice's response **without the request ever reaching the origin's security filters**. Do not rely on `Cookie` or `Vary` as your sole line of defense. For personalized responses, proxy/CDN rules must preserve or enforce policies that prevent shared storage.

### Revalidation Is Not User Authentication

"Revalidation" in this lesson refers to **HTTP cache revalidation**, not logging in again or re-authenticating identity. Both processes can occur within a single request:

1. Spring Security identifies the caller and checks permissions.
2. The application determines the current representation that user is allowed to view.
3. If a valid validator exists and the request satisfies the condition, the application returns `304`; otherwise it returns `200` with a body or an appropriate error status.

Never invert this order just to save an authorization query. `304` carries no body, yet **it authorizes the cache to keep using the old body**, so returning `304` improperly has real security consequences.

## 7. Spring Security Defaults on Servlet and Reactive

When default HTTP security headers are enabled, Spring Security sends anti-HTTP-caching headers:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
```

Within this group, **`no-store` is the directive that forbids storing**. `no-cache` requires revalidation, `max-age=0` makes the response immediately stale, and `must-revalidate` restricts reusing stale entries. `Pragma: no-cache` and `Expires: 0` are retained to support legacy components.

By default, Spring Security protects content when users leave a session; however, **if the application explicitly provides its own `Cache-Control` header, Spring Security does not overwrite it**. This enables caching static assets, while also meaning any `ResponseEntity`, interceptor, filter, or reverse proxy modifying headers must be reviewed.

You do not need to disable all security headers to cache a public endpoint. If you strictly must disable **only the cache header writer**, the two corresponding DSLs are:

```java
// Servlet - HttpSecurity
http.headers(headers -> headers.cacheControl(cache -> cache.disable()));

// Reactive - ServerHttpSecurity
http.headers(headers -> headers.cache(cache -> cache.disable()));
```

This is only a mechanism to recognize when reading configurations; **it is not a recommended setup for the hands-on exercise**. When disabled, the application becomes responsible for issuing appropriate headers for successful responses, redirects, errors, and all other response-producing paths.

## 8. Applying in Spring MVC (Servlet)

In Servlet, to avoid storing account responses, use `ResponseEntity` with `CacheControl.noStore()`. Minimal controller example:

```java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {

    @GetMapping("/api/account")
    ResponseEntity<Map<String, String>> account(Authentication auth) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", auth.getName()));
    }
}
```

The security filter chain must protect the URL before the controller accesses `Authentication`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class AppSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .build();
    }
}
```

This snippet keeps default security headers. Actual session, CSRF, method security, or bearer token configuration depends on the application and is designed separately.

If a low-sensitivity endpoint **is permitted** to be stored in a private cache but must be rechecked, Spring MVC can use:

```java
// Inside a handler that has already authenticated and authorized:
return ResponseEntity.ok()
    .cacheControl(CacheControl.noCache().cachePrivate())
    .eTag(opaqueRevisionForThisAuthorizedRepresentation)
    .body(preferences);
```

`preferences` is data belonging to the authorized caller; `opaqueRevisionForThisAuthorizedRepresentation` is a stable revision containing no secrets that changes whenever the representation changes. This example is a **handler excerpt**, requiring your application's service/DTO. For a `ResponseEntity` with an ETag, Spring MVC can handle conditional GETs and return `304` when the validator matches, after the controller/security resolves the authorized representation. Do not let an ETag filter or intermediary cache bypass authorization checks.

### Short Performance vs. Security Example

- The `/api/account` controller sets `no-store` so account data is never retained.
- The `/api/preferences` controller sets `private, no-cache` only if data sensitivity is low enough and device storage is permitted.
- `/assets/app.<hash>.js` can be configured with long-lived caching because its filename changes whenever content changes.
- Login pages and post-login pages must never share the same policy as static assets.

## 9. Applying in Spring WebFlux (Reactive)

In WebFlux, responses still follow the same HTTP standards. The difference lies in asynchronous handling and security configuration. Example protecting an endpoint and setting `no-store`:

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
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers("/api/**").authenticated()
                .anyExchange().permitAll())
            .build();
    }
}

@RestController
class ReactiveAccountController {

    @GetMapping("/api/account")
    Mono<ResponseEntity<Map<String, String>>> account(Mono<Principal> principal) {
        return principal.map(p -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("user", p.getName())));
    }
}
```

This configuration is an **alternative** to the Servlet example; do not run the same endpoint on both stacks within one application. For WebFlux responses, you can use `ResponseEntity` as shown above or set headers on `ServerHttpResponse` before the response is committed.

If choosing `private, no-cache` for low-sensitivity data, the syntax remains:

```java
CacheControl.noCache().cachePrivate()
```

How validators and `304` work does not change at the HTTP level; even with `Mono`/`Flux`, the application must still authorize before deciding to rely on a cached representation.

## 10. Testing Policies, Validators, and Authorization

### 10.1. Testing from an HTTP Client

Example request to a sensitive endpoint with a test session:

```bash
curl -i \
  -H 'Cookie: JSESSIONID=<session-test>' \
  'https://app.example.com/api/account'
```

Expectation: the appropriate response has a header containing `no-store`, and must not be unexpectedly rewritten by a CDN to `public, max-age=...`. Use **test environment** sessions/tokens, and never share real credentials.

For an endpoint using `private, no-cache`, run two rounds:

```bash
# First round: inspect ETag, Cache-Control, and body.
curl -i \
  -H 'Cookie: JSESSIONID=<session-test>' \
  'https://app.example.com/api/preferences'

# Second round: test revalidation with the ETag received in the first round.
curl -i \
  -H 'Cookie: JSESSIONID=<session-test>' \
  -H 'If-None-Match: "opaque-rev-12"' \
  'https://app.example.com/api/preferences'
```

If the version has not changed and access remains valid, `304` is valid; if changed, you should get `200` with the new body. After logout or permission revocation, the request must not return `304` merely because the ETag matches; current authentication/authorization policies must be enforced.

**Note:** `curl` itself does not simulate a browser cache. Adding `If-None-Match` only checks conditional responses from the server. A real browser or HTTP cache is required to observe full storage and reuse behavior.

### 10.2. Scenarios Worth Automating

| Scenario | Request sent | Result to verify |
| --- | --- | --- |
| Sensitive account | Alice calls `GET /api/account` | Response contains `no-store`; body belongs to Alice. |
| Personalization rule | Alice calls `GET /api/preferences` | Has `private, no-cache` if endpoint permits private storage. |
| Unchanged data | Alice sends `If-None-Match` with current ETag | `304` with no body; matching cache/validator headers. |
| Modified data | Alice sends old ETag | `200` with new body/version. |
| Logout/expired session | Sends old ETag while no longer authenticated | No valid `304`; appropriate auth status (e.g. `401` or redirect to login). |
| Account switch | Bob calls same URL, tries sending Alice's ETag | Must never serve Alice's body; resolves Bob's representation and appropriate status. |
| CDN/proxy | Repeat flows through real domain | No shared cache hit for sensitive personalized responses. |
| Origin unreachable | Cache holds stale `must-revalidate` entry | Does not serve stale entry against the directive. |

In MockMvc, you can verify the Servlet controller's policy:

```java
// MockMvc configured with Spring Security test filters.
mvc.perform(get("/api/account").with(user("alice")))
   .andExpect(status().isOk())
   .andExpect(header().string(
       HttpHeaders.CACHE_CONTROL, containsString("no-store")))
   .andExpect(jsonPath("$.user").value("alice"));
```

`get`, `user`, `status`, `header`, `jsonPath`, and `containsString` are static imports from `spring-test`, `spring-security-test`, and Hamcrest; this is a **test snippet**, requiring proper `MockMvc` setup, security filters, and test dependencies.

With WebFlux, you can test similarly using `WebTestClient` wired with Spring Security test support:

```java
client.mutateWith(mockUser("alice"))
    .get().uri("/api/account")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        HttpHeaders.CACHE_CONTROL, ".*no-store.*")
    .expectBody().jsonPath("$.user").isEqualTo("alice");
```

This only confirms that HTTP headers/bodies at the **application layer** are correct. Testing through the reverse proxy/CDN and browser is necessary to verify the entire path.

### 10.3. Browser-Specific Testing

Use Developer Tools > Network to inspect request/response headers, statuses, `200`/`304` exchanges, and cache status; avoid enabling **Disable cache** when studying how the browser cache normally behaves. Test logging out, clicking Back/Forward, reloading, switching accounts, changing permissions, and using another tab. If the app is an SPA/PWA, also check data in in-memory state, service workers, and `CacheStorage`.

## 11. Diagnosing Commonly Misunderstood Behaviors

| Symptom | Analysis | Remediation |
| --- | --- | --- |
| Header has `no-cache`, yet DevTools shows a cached copy | Matches semantics: allows storing, requires revalidation. | Switch to `no-store` if the goal is not to store data. |
| Got `304` and browser still renders body | `304` instructs using the valid stored body. | Check validators, authorization, and per-user storage policy. |
| After logout, Back still shows old page | Could be SPA state, bfcache, service worker, or an older stored copy. | Handle session + client state, set appropriate `no-store`, and test in browsers. |
| Origin returns `private, no-cache`, yet CDN still caches | Edge rules override, ignore, or fail to honor headers. | Check bypass configuration, cache keys, and headers at both origin and edge. |
| Sent `must-revalidate`, yet still cached while fresh | Matches semantics: forces revalidation only when stale. | Use `no-cache` or `no-store` depending on goal. |
| Sent `max-age=0`, yet cache still retains response | `max-age=0` marks stale, does not forbid storage. | Choose `no-store` to prevent storage. |
| ETag unchanged, yet user lost access and received `304` | Revalidation ordered wrongly or skipped identity check. | Move authorization before conditionals and scope ETag generation per representation. |
| Enabling Security makes CSS/JS reload too often | Default anti-cache headers also affect static resources. | Configure controlled caching for public content-hashed assets. |

When investigating, collect request path, status, **test** identity, `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `Age`, and proxy cache headers at **both origin and edge**. Never include real cookies, bearer tokens, or customer data in reports.

## 12. Scenario Exercise

An application has three endpoints:

- `GET /api/billing/summary`: returns billing details per account.
- `GET /api/preferences`: returns the user's theme and language, acceptable to store in a private cache.
- `GET /assets/main.84adf.js`: public JS file with a content hash.

**Requirements:**

1. Assign `Cache-Control` for all three endpoints and explain your choices.
2. Describe two request rounds to `/api/preferences` when data has not changed, including `ETag`, `If-None-Match`, `200`, and `304`.
3. Explain what must happen if Alice's session is invalidated while the client still sends the old `If-None-Match`.
4. Describe how to test when a CDN accidentally caches all `GET` paths by URL.

**Solution hints:** `billing/summary` uses `no-store`; `preferences` can use `private, no-cache` with a validator bound to the authorized representation; hashed assets use `public` with a long `max-age` and rename on updates. Round 1 receives `200` + body + ETag; round 2 may return `304` if data is unchanged **and** permissions remain valid. When the session is invalidated, the server returns an appropriate authentication status rather than `304` based solely on ETag. At the CDN, never cache and replay sensitive responses across accounts; test the same URL with two users and compare bodies/headers at both origin and edge.

## References

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): definitions of `no-store`, `no-cache`, `private`, `must-revalidate`, revalidation, and shared caches.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): conditional requests, `304 Not Modified`, and validators.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): Spring Security's default cache headers.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): how to customize caching in Servlet.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): how to customize caching in WebFlux.
- [Spring Framework — HTTP Caching, Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html): `CacheControl`, `ResponseEntity`, and ETag/`304` handling.
