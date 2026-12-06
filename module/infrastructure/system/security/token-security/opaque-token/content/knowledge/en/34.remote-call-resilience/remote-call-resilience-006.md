# Bulkhead

> **Chapter:** Remote call resilience  
> **Lesson:** Bulkhead  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Understand the **Bulkhead** pattern to isolate and limit resources consumed by **Resource Server → Authorization Server (AS) Token Introspection** calls. Distinguish **semaphore bulkheads** from **thread-pool bulkheads**, choose grounded concurrency and queue limits, coordinate timeouts, circuit breakers, retries, caching, rate limiting, and load shedding; implement a controlled **`OpaqueTokenIntrospector` decorator**; and test overload, AS outages, revocation, multi-issuer setups, and **fail-closed** behavior so an AS failure never becomes a full-API outage or authentication vulnerability.

## 1. Problem: A Single Remote Authentication Call Can Stall the Entire API

In OAuth 2.0, an **opaque access token** is a token string whose signature/claims a Resource Server (RS) typically cannot validate locally the way it self-verifies a JWT. To decide whether the token is active and inspect its metadata, the RS calls the AS's **OAuth 2.0 Token Introspection Endpoint** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

Example:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

A Spring Security Resource Server may execute:

~~~text
Client -> orders-api
       -> BearerTokenAuthenticationFilter
       -> OpaqueTokenIntrospector
       -> HTTPS POST /oauth2/introspect đến AS
       -> AS trả active/scope/aud/exp
       -> tạo principal
       -> authorize request
~~~

When the AS is healthy, each introspection finishes quickly. But if the AS suddenly slows down due to database, DNS, network, connection pool, or overload issues, every request hitting the RS can hold a **Servlet request thread**, HTTP connection, memory, and queue slot for the entire wait duration.

### 1.1. Capacity-exhaustion scenario

Suppose an `orders-api` instance has:

- 200 worker threads serving HTTP requests.
- 100 requests/s needing opaque token checks via introspection.
- Normally the AS replies in 50 ms.
- During an incident, the AS replies after 5 seconds or times out.

Under normal conditions, average concurrency due to introspection is around:

~~~text
100 requests/s x 0,05 s = 5 calls đồng thời
~~~

When the AS slows to 5 seconds at the same load:

~~~text
100 requests/s x 5 s = 500 calls có thể đang chờ
~~~

The figure 500 is the **theoretical unbounded concurrency demand**, exceeding the 200 worker threads available. Once the application saturates, requests not even needing introspection (such as health endpoints, internal flows, or other APIs) can suffer too.

**A bulkhead limits how many introspection tasks may occupy resources concurrently**, preventing a degraded dependency from taking down the entire RS's serving capacity.

### 1.2. What a bulkhead does not solve

A bulkhead **does not make the AS faster**, does not validate tokens in place of the AS, does not self-heal the AS database, does not guarantee every Client is served, and **does not allow skipping token checks** when capacity runs out.

It controls **blast radius** and applies early rejection/bounded waiting rather than accepting infinite queued work.

## 2. Defining Bulkheads and the "Watertight Compartment" Intuition

A **Bulkhead** is a resilience pattern that partitions processing capacity into bounded compartments. When one workload fails or consumes excessive resources, it cannot exhaust the capacity of the entire application.

Just like a ship with watertight bulkheads: one flooded compartment does not immediately flood every other compartment.

~~~mermaid
flowchart LR
    A["Requests tới Resource Server"] --> B{"Loại công việc"}
    B --> C["API không phụ thuộc introspection"]
    B --> D["Opaque token introspection"]
    D --> E["Bulkhead: 32 concurrent slots"]
    E --> F["AS HTTP connection pool"]
    F --> G["Authorization Server"]
    E -->|"Hết slot"| H["Reject validation attempt / load shed"]
    C --> I["Các tài nguyên được dự trữ"]
    H --> J["Không tạo authenticated principal"]
~~~

**Critical invariant:** when the bulkhead is full, a request with an **unverified** token must never proceed as authenticated.

### 2.1. What gets isolated?

A bulkhead can isolate:

1. The number of **concurrent introspection calls**.
2. The number of **request threads** held by blocking calls.
3. The number of connections used to call the AS.
4. The queue admitting requests to the dependency.
5. Capacity per issuer, endpoint, tenant, or workload class.
6. Capacity of a dedicated HTTP client library or executor.

Not every system needs all six layers. Pick the **resource at risk of exhaustion** and place the limit at the proper boundary.

### 2.2. The right goal

A sound goal:

> When AS introspection is slow or returning errors, `orders-api` allows at most N validation calls active concurrently, rejects excess quickly, preserves resources for other critical work, and never grants access to unverified tokens.

### 2.3. A bulkhead is not an authorization policy

A "32 calls" limit says nothing about whether a token is valid or invalid. It only states whether capacity exists to check the token. **Having a permit to check and being authenticated are two distinct states.**

## 3. Where Bulkheads Sit in an Opaque-Token Resource Server

A Spring Security Servlet system typically follows this flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant B as Bulkhead decorator
    participant I as Standard OpaqueTokenIntrospector
    participant A as Authorization Server
    participant S as SecurityContext

    C->>R: Authorization: Bearer opaque-token
    R->>B: introspect(rawToken)
    B->>B: Acquire bounded permit
    alt Có permit
        B->>I: delegate.introspect(rawToken)
        I->>A: HTTPS POST introspection
        A-->>I: active, scope, aud, exp
        I-->>B: Verified principal / exception
        B->>B: Release permit
        B-->>R: Principal / propagated exception
        R->>S: Set Authentication if verified
    else Không có permit
        B-->>R: Capacity unavailable error
        Note over R,S: Không tạo principal
    end
    R-->>C: HTTP outcome theo policy
~~~

### 3.1. Bulkheads typically wrap the introspector

In Spring Security, a natural approach is the **Decorator Pattern**:

~~~java
public final class BulkheadOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Acquire resource capacity.
        // Call trusted delegate.
        // Release capacity on all paths.
        // Return only a verified principal.
    }
}
~~~

This is the conceptual skeleton; real implementations follow in later sections.

### 3.2. Why wrap the standard delegate instead of rewriting the AS client?

**`SpringOpaqueTokenIntrospector`** (or an equivalent trusted introspection implementation for your version) handles HTTP introspection and claim mapping. The bulkhead decorator only decides **whether the call is permitted to start**.

This shrinks security-sensitive code and makes unit tests deterministic: when a permit is available, the delegate runs; when permits are exhausted, the delegate is not called; every acquired permit must be released.

### 3.3. Never create a fallback principal

A severe bug:

~~~java
if (bulkheadIsFull()) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback-user",
        Map.of("sub", "fallback-user"),
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
    );
}
~~~

If the AS slows down or an attacker saturates the bulkhead, any bogus token would gain access. That is an **authentication bypass**, not resilience.

## 4. Two Common Bulkhead Types

Two common options are **semaphore bulkheads** and **thread-pool bulkheads**.

| Criterion | Semaphore bulkhead | Thread-pool bulkhead |
|---|---|---|
| Primary limited resource | Number of concurrent executions | Threads, queue, and in-flight tasks on an executor |
| Mechanism | Permit check before call | Dispatch task to a dedicated executor |
| Caller thread | Usually remains blocked if delegate blocks | May avoid blocking caller if truly async API |
| Queuing | None or very short wait | Can have a bounded queue |
| Complexity | Low, fits synchronous decorators | Higher, requires defining timeouts/cancellation |
| With synchronous Servlet/`OpaqueTokenIntrospector` | Usually straightforward to implement | Does not become async end-to-end merely via a wrapper |
| With WebFlux/reactive | Needs compatible reactive operator/adapter | Uses reactive concurrency/scheduler design |
| Risk | Permit leaks, caller thread still blocks | Queue growth, thread exhaustion, context propagation |
| Failure mode when full | Reject/fail fast | Reject when queue/executor hits limit |

### 4.1. Semaphore bulkhead

A **`Semaphore(N)`** permits at most N concurrent executions within the guarded section:

~~~text
Introspection slots: N=3

request A -> permit -> call AS
request B -> permit -> call AS
request C -> permit -> call AS
request D -> no permit -> reject quickly
~~~

When A finishes, the permit returns; a new request can proceed.

### 4.2. Thread-pool bulkhead

A dedicated pool—e.g., 8 worker threads + bounded queue of 16—can isolate blocking tasks from other executors, **provided** the entire call flow is designed accordingly.

~~~text
Calls arriving
  -> dedicated executor (8 workers)
  -> bounded queue (16)
  -> overflow -> reject
~~~

If a Servlet handler **still calls `Future.get()` to wait synchronously**, the request thread remains held; moving work onto another executor does not automatically free Servlet threads.

### 4.3. Choice for synchronous `OpaqueTokenIntrospector`

For a Spring MVC Resource Server using synchronous **`OpaqueTokenIntrospector.introspect(String)`**, a **semaphore bulkhead + HTTP connect/read timeouts + bounded connection pool** is a clear, testable starting point.

To achieve genuine asynchronous execution, you must evaluate the entire request/security chain and supported reactive/async libraries rather than simply wrapping a thread pool and blocking on it.

## 5. Little's Law: Understanding Concurrency Before Picking Limits

A useful estimate is:

\[
L \approx \lambda \times W
\]

where:

- **L**: average number of introspection requests in flight.
- **λ**: rate of introspection requests **admitted into the system** (calls/s), not necessarily total API RPS.
- **W**: time spent per call at the dependency (seconds).

### 5.1. Load calculation example

Suppose an `orders-api` instance receives:

~~~text
API requests/sec:                      300
Tỉ lệ requests thật sự cần AS lookup:  40%
Introspection calls/sec:               120
Average AS latency:                    80 ms = 0,08 s
~~~

In steady state:

~~~text
Expected average concurrent calls:
120 x 0,08 = 9,6 calls
~~~

If the AS slows to 0.8 seconds:

~~~text
120 x 0,8 = 96 concurrent calls (nếu không có giới hạn)
~~~

A bulkhead with **`maxConcurrentCalls=24`** caps running calls, preventing 96 concurrent calls from flooding the pool.

### 5.2. Caveats to keep in mind

Little's Law applies to steady-state averages; it **does not directly predict tail latency, bursts, or queue effects**. Under bounded overload, excess arrivals must wait or be rejected rather than all becoming in-flight calls.

When choosing N, measure:

- p50/p95/p99 introspection latency.
- Peak calls/s per **single RS replica**.
- Token cache hit/miss ratio.
- Concurrency budget granted by the AS per client/RS.
- HTTP client connection pool size.
- Servlet threads/CPU/memory.
- Retries that could amplify load.

### 5.3. Sizing is an architectural decision, not a "standard" constant

**N=24** is only an example. For a different RS, different AS capacity, or different replica count, 24 may be too small or too large. Load test and manage the cluster-wide concurrency budget.

## 6. How Bulkheads Relate to Other Resilience Mechanisms

| Mechanism | Question answered | What it does not replace |
|---|---|---|
| **Bulkhead** | How many concurrent calls are permitted? | Does not make network calls faster |
| **Timeout** | How long at most to wait before failing a call? | Does not cap the number of new calls |
| **Circuit Breaker** | Should we stop calling a temporarily failing dependency? | Does not isolate resources by concurrency on its own |
| **Retry** | On transient errors, should we call again? | Does not increase AS capacity; easily causes storms |
| **Rate Limiter** | How many calls may start per unit time? | Does not cap concurrent calls when latency climbs |
| **Cache** | Can an unexpired verified result be reused? | Does not guarantee instant revocation |
| **Load shedding** | Under overload, which requests must fail early? | Does not verify tokens |
| **Connection pool** | How many HTTP connections exist? | Does not replace authentication policy |

### 6.1. Timeouts and bulkheads must go together

With N permits, if the HTTP client hangs forever, all N permits can stay pinned indefinitely. Therefore configure appropriate **connect timeouts, response/read timeouts, and overall deadlines**.

A bulkhead does not kill hung calls. A timeout does not guarantee the thread was canceled or socket released; HTTP client implementations must be tested.

### 6.2. Circuit breakers do not replace bulkheads

A breaker can open when the AS repeatedly errors and block new calls for a period. Yet during the slow-AS window **before the breaker opens**, dozens or hundreds of requests can still pile in. A bulkhead caps concurrent work immediately.

### 6.3. Retries can break a bulkhead if misplaced

If each token validation retries 3 times, calls/s to the AS can surge while the AS is already slow. Only retry conditionally on transient errors with low attempt counts, deadlines, and backoff/jitter; **never retry `active=false` or invalid tokens**.

A request rejected by a bulkhead normally should not immediately loop retries within the same request, as that easily amplifies overload.

### 6.4. Caching lowers demand but increases revocation lag

A short positive cache reduces calls to the AS and thus eases bulkhead pressure. Yet cache entries must come from **verified tokens + policy-valid metadata**, with TTL not exceeding `exp`/revocation budgets and never auto-extended during an AS outage.

## 7. Bulkheads Must Never Alter Authentication Rules

Three outcomes must remain separate:

1. **Invalid token:** AS confirms inactive/expired, or RS policy deems token invalid.
2. **Valid token:** delegate/AS verified and RS policy accepts.
3. **Validation unavailable:** No capacity, AS timeout, network/TLS failure, or introspection caller unauthorized.

**Bulkhead full belongs to Group 3**, never Group 1 and never Group 2.

### 7.1. What does fail closed mean?

When an access token has not been verified and the bulkhead has no slot:

- Never create `OAuth2AuthenticatedPrincipal`.
- Never create an `Authentication` with `isAuthenticated=true`.
- Never populate identity/authorities from HTTP headers.
- Never skip scope/audience checks.
- Never run business logic as an authenticated request.
- Return an infrastructure error per policy and emit safe metrics.

### 7.2. 401, 403, and unavailable

| Cause | Meaning | Behavior |
|---|---|---|
| Missing Bearer token on protected route | Unauthenticated | Typical 401 challenge |
| AS `active=false` | Invalid token | Typical 401 `invalid_token` |
| Valid token missing scope | Insufficient permission | 403 `insufficient_scope` |
| Valid token wrong tenant | Domain denial | 403 or policy denial |
| Bulkhead full | RS cannot verify new token | Fail closed; capacity/availability error |
| AS timeout/5xx | Dependency unavailable | Fail closed, infrastructure error |
| AS rejects RS caller | Misconfiguration/identity failure | No principal created |

**HTTP 503** may suit service unavailable, yet do not claim every Spring Security exception turns into 503 by default. Design and integration-test the corresponding **`AuthenticationEntryPoint`/exception handler**. Never return a successful `Authentication` just to force a status code.

### 7.3. Do not catch the error and treat it as an expired token

If the AS is healthy while the Bulkhead is full, a user may hold a completely valid token. Record **`bulkhead_rejected`** or **`validation_capacity_exhausted`** separately from **`inactive_token`** so Clients and operations are not misled.

## 8. Where to Place the Bulkhead Relative to Caching and Validation Policy?

An opaque Resource Server typically has a **standard introspector**, a **policy decorator** (`aud`, `exp`, token class), and a **cache**.

### 8.1. Limiting only actual network calls

~~~text
AudiencePolicy(
    Cache(
        Bulkhead(
            StandardIntrospector
        )
    )
)
~~~

Interpretation:

1. On a cache hit of unexpired verified metadata, skip calling the AS and do not consume a remote-call permit.
2. On a cache miss, acquire a Bulkhead permit before calling the standard introspector.
3. The outermost policy still runs after cache hits, ensuring updated audience/`exp` rules apply to older entries.

This is an **architectural model**, not a built-in Spring or Resilience4j API. Caches must bind properly to issuer/resource/AS caller and never hold expired results.

### 8.2. Bulkhead outside cache

~~~text
Bulkhead(
    Cache(
        StandardIntrospector
    )
)
~~~

This bounds **all introspector calls**, including cache hits. It can help protect CPU/cache infrastructure if those themselves are the bottleneck, but it **consumes permits for requests not calling the AS**, potentially cutting throughput needlessly.

### 8.3. When retries exist

Example:

~~~text
Retry(
    Bulkhead(
        StandardIntrospector
    )
)
~~~

Each attempt must acquire a permit, yet one request can stack extra attempts when the AS is already congested. Bound retry attempts/total deadline with strict conditions; consider **zero retries** on the authentication path in most APIs when time and capacity budgets are tight.

### 8.4. Outermost cache can keep stale policies alive

~~~text
Cache(
    Policy(
        Bulkhead(
            StandardIntrospector
        )
    )
)
~~~

If the cache stores principals that passed policy v1, deploying policy v2 might still serve v1 principals until invalidation. Namespace caches by policy version or flush upon rule changes.

## 9. Which Dimensions Should Be Isolated?

One global semaphore for **all AS calls** protects the JVM, yet still permits **noisy-neighbor** contention across issuers or workloads.

### 9.1. Per-AS / per-issuer bulkhead

If the RS trusts **AS-A** and **AS-B**:

~~~text
AS-A: 12 concurrent permits
AS-B: 12 concurrent permits
Reserved shared capacity: theo thiết kế
~~~

AS-A timing out will not exhaust AS-B's permits. Still calculate the **aggregate total** so the JVM/HTTP client does not run out of resources.

### 9.2. Per-tenant/per-client fairness

One tenant issuing thousands of fresh tokens can starve other tenants of slots. Partition by tenant or trusted client class, combining:

- Global concurrency cap.
- Per-class/per-tenant cap or weighted fair queuing.
- Ingress rate limiting.
- Bounded queue, never unbounded waiting.
- Admission control based on **trusted identity/context**.

**Never create an unbounded semaphore per Client-supplied `tenant_id`**. An attacker could fabricate millions of fake tenants to fill memory or exhaust limiters.

### 9.3. Per-endpoint isolation

An AS may expose introspection, userinfo, discovery, and token endpoints. Do not let an introspection overload exhaust a shared HTTP client pool needed for critical recovery/health tasks.

### 9.4. Per-RS replica vs. cluster-wide budget

A local bulkhead with N=24 across 10 replicas can generate up to **240 concurrent calls** to the AS. If the AS only handles 100, scaling replicas out can crash the AS faster.

Monitor both **per-instance and cluster-wide** limits, using AS-side admission control and rate limits rather than relying solely on per-JVM configs.

## 10. Queuing: Should Requests Wait for a Permit?

A **Semaphore bulkhead** can:

- **Fail fast:** `tryAcquire()` without waiting.
- **Bounded wait:** wait at most a few milliseconds.
- **Unbounded wait:** wait until a permit frees — **not recommended** on overloaded auth paths.

### 10.1. Why queues must be bounded

Every waiting request still consumes resources: Servlet thread, memory, TCP socket, time budget, and possibly an upstream proxy slot.

A deep queue worsens p99 latency even after the AS recovers; older requests may already be canceled by the Client or past their deadline.

### 10.2. Deadline rule

~~~text
total_authentication_budget
  >= permit_wait_budget
   + HTTP_connect_budget
   + AS_response_budget
   + framework_overhead
~~~

Never configure stages whose sum **exceeds the client/proxy deadline** without a cancellation policy.

### 10.3. When to use bounded wait?

For very brief traffic bursts with a healthy AS, waiting 1–10 ms can reduce rejections. Measure tail latency rather than treating 10 ms as a universal default. For latency-sensitive requests or overloaded systems, **fail fast** is often better.

### 10.4. Queues do not increase AS capacity

A large queue only **defers failure** and accumulates backlog. If arrival rate persistently exceeds service rate, no finite queue size solves sustained overload.

## 11. Java Code: Semaphore Bulkhead Wrapping `OpaqueTokenIntrospector`

The most direct illustration for a Spring Security **Servlet Resource Server** is a decorator using **`java.util.concurrent.Semaphore`**. It bounds concurrent **`delegate.introspect(token)`** calls within **a single JVM instance**.

### 11.1. Fail-fast implementation

~~~java
package example.security;

import java.util.Objects;
import java.util.concurrent.Semaphore;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SemaphoreBulkheadOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Semaphore permits;

    public SemaphoreBulkheadOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate, int maxConcurrentCalls) {
        if (maxConcurrentCalls <= 0) {
            throw new IllegalArgumentException(
                    "maxConcurrentCalls must be positive");
        }
        this.delegate = Objects.requireNonNull(delegate);
        this.permits = new Semaphore(maxConcurrentCalls, true);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (!permits.tryAcquire()) {
            // Khong phai invalid token: RS khong du capacity.
            throw new OAuth2IntrospectionException(
                    "Token introspection capacity unavailable");
        }

        try {
            // Quan trong: delegate xac minh token qua AS.
            return delegate.introspect(token);
        } finally {
            // Du delegate tra principal hay throw, permit deu duoc tra.
            permits.release();
        }
    }

    public int availablePermits() {
        return permits.availablePermits();
    }
}
~~~

### 11.2. Why use `try/finally`?

When the AS returns `active=false`, the delegate may throw **`BadOpaqueTokenException`**. When the AS times out, the delegate may throw an introspection/network exception. Both paths require **releasing the permit**.

Wrong:

~~~java
permits.acquire();
OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
permits.release(); // khong bao gio chay neu delegate throw
return p;
~~~

Permit leaks gradually drain `availablePermits` to 0; eventually all new requests are blocked even when the AS is healthy.

### 11.3. Why create the Semaphore once in the constructor?

An ineffective mistake:

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    Semaphore newSemaphore = new Semaphore(32);
    // Moi request co 32 permits rieng -> khong co global limit.
}
~~~

The Semaphore must be **shared across requests within the isolation boundary**. Use a singleton Spring bean (or a per-issuer bulkhead registry) instead of instantiating a new one per request.

### 11.4. Why pass `fair=true`?

**`Semaphore(maxConcurrentCalls, true)`** applies fairness when threads wait. However, with **non-blocking `tryAcquire()`**, fairness does not strictly order arrivals. This example merely illustrates concurrency management; if per-tenant/per-client fairness is needed, design dedicated admission scheduling.

### 11.5. What does this exception mean?

**`OAuth2IntrospectionException("... capacity unavailable")`** expresses that fresh verification could not run due to local capacity. It **does not** claim the AS returned `active:false`. Classify errors in observability/error mapping, especially since Spring's authentication provider may wrap exceptions into another type.

**Do not assume this exception automatically yields HTTP 503.** Check actual behavior in your Spring Security version and design an appropriate `AuthenticationEntryPoint`/handler. Regardless of status code, never create a new trusted principal.

### 11.6. An important drawback

The delegate call remains **blocking** on the request thread. The Semaphore only ensures no more than N threads *concurrently call the AS*; it does not prevent remaining requests from occupying Servlet threads while waiting. That is why the example uses **fail fast**, with no unbounded permit queue.

## 12. Should Requests Wait Briefly for a Permit?

With bursty traffic, a tiny bounded wait can help. Understand the difference between **waiting to enter the Bulkhead** and **HTTP timeouts**.

### 12.1. Bounded-wait variant

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public OAuth2AuthenticatedPrincipal introspect(String token) {
    boolean acquired;

    try {
        acquired = permits.tryAcquire(
            5, TimeUnit.MILLISECONDS);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new OAuth2IntrospectionException(
                "Introspection admission interrupted");
    }

    if (!acquired) {
        throw new OAuth2IntrospectionException(
                "Introspection concurrency limit reached");
    }

    try {
        return delegate.introspect(token);
    } finally {
        permits.release();
    }
}
~~~

This is an **alternative variant of the method** in Section 11's class; do not paste it into the same class alongside the old method. The **5 ms** wait is only an illustration of the `tryAcquire(timeout)` API; production must base it on p99 and deadlines.

### 12.2. Why restore the interrupt flag?

An interrupted request thread may be aborting due to shutdown/cancellation. Catching `InterruptedException` without calling `Thread.currentThread().interrupt()` hides the interrupt from higher layers.

### 12.3. Should you use unbounded `acquire()`?

No. Unbounded **`acquire()`** can park hundreds of Servlet threads waiting on permits while the AS is slow. It caps calls to the AS while still failing to isolate request threads.

### 12.4. Defining the total deadline

A request needs an overall time budget:

~~~text
Client/ingress deadline
    > admit wait + connect timeout + response timeout + overhead
~~~

If retrying, fit all attempts inside the same deadline. An ingress timeout does not automatically cancel every blocking RS thread, so verify cancellation/HTTP client behavior.

## 13. Configuring Spring Security with the Bulkhead Decorator

A Resource Server can use the standard HTTP introspector as its delegate.

### 13.1. `application.yml` configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_RUNTIME_SECRET

security:
  introspection:
    max-concurrent-calls: 24
    required-audience: orders-api
~~~

**`security.introspection`** is an **application-defined namespace**, not an automatic Spring Security property. Bind it with `@ConfigurationProperties` or another config mechanism. Never commit real secrets.

### 13.2. Bean creating delegate and decorator

~~~java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueTokenValidationConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings) {

        OpaqueTokenIntrospector standard =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new SemaphoreBulkheadOpaqueTokenIntrospector(
                standard, settings.maxConcurrentCalls());
    }
}
~~~

The example assumes an application-defined **`IntrospectionSettings`**:

~~~java
record IntrospectionSettings(
    String uri,
    String clientId,
    String clientSecret,
    int maxConcurrentCalls) {}
~~~

This is not a built-in Spring class. Production requires proper binding/validation and secret injection. The `SpringOpaqueTokenIntrospector` builder is available in modern Spring Security versions; for other versions, check the Javadoc/BOM.

### 13.3. `SecurityFilterChain` for opaque Bearer

~~~java
@Bean
SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
~~~

This snippet uses the corresponding Spring Security/`HttpMethod` imports. **Health endpoints** should restrict exposed details; separate readiness/liveness per infrastructure without accidentally exposing other management endpoints.

### 13.4. Avoid exporting multiple beans of the same type

If you export both **standard** and **bulkheadWrapper** beans of type `OpaqueTokenIntrospector`, Spring may hit ambiguity or a chain may pick the wrong bean. Export **a single final bean** or wire explicitly and test it.

### 13.5. `aud`/`exp` policies are still required

A semaphore bulkhead **only limits concurrent calls**. It does not check token audience, expiration, tenant, or sender proof. Production systems typically combine an additional policy decorator or AS contract enforcing these rules.

Example composition:

~~~text
AudienceExpiryPolicy(
    SemaphoreBulkhead(
        SpringOpaqueTokenIntrospector
    )
)
~~~

This is a conceptual model, not a Spring API. Caching, if present, should sit sensibly and preserve policy freshness.

## 14. Resilience4j Bulkhead for Introspection

Beyond Java `Semaphore`, the Java ecosystem offers **Resilience4j**, supporting Bulkheads with metrics, registries, and configuration.

### 14.1. Semaphore Bulkhead API

An example in Resilience4j 2.x-style API:

~~~java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class Resilience4jBulkheadIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Bulkhead bulkhead;

    public Resilience4jBulkheadIntrospector(
            OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;

        BulkheadConfig config = BulkheadConfig.custom()
            .maxConcurrentCalls(24)
            .maxWaitDuration(Duration.ZERO)
            .build();

        this.bulkhead = Bulkhead.of("oauth-introspection", config);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Supplier<OAuth2AuthenticatedPrincipal> guarded =
            Bulkhead.decorateSupplier(
                bulkhead,
                () -> delegate.introspect(token));

        try {
            return guarded.get();
        } catch (BulkheadFullException capacity) {
            // Do not wrap as BadOpaqueTokenException.
            throw new OAuth2IntrospectionException(
                "Introspection capacity unavailable");
        }
    }
}
~~~

### 14.2. How Resilience4j works

- **`maxConcurrentCalls`**: maximum concurrent calls inside the Bulkhead instance.
- **`maxWaitDuration`**: max wait for a permit; `ZERO` means reject immediately.
- **`BulkheadFullException`**: rejected due to lack of capacity.
- **`decorateSupplier`**: wraps synchronous execution and releases permits upon completion.

### 14.3. Scope of application

The sample creates one Bulkhead in a singleton bean constructor, so requests sharing the instance share capacity. Creating a Resilience4j Bulkhead **inside `introspect()` on every call** fails to cap the overall workload.

### 14.4. Dependency

Use **`resilience4j-bulkhead`** or the Resilience4j Spring Boot integration matching your Spring Boot/Java version; never pick versions from an example that mismatches your BOM. To use **Actuator/Micrometer/Resilience4j metrics**, integrate and configure per the library docs.

### 14.5. Declarative annotations do not work automatically in every case

Some projects use **`@Bulkhead`** with Spring AOP. However, self-invocation, proxying, decorator ordering, and how the **`OpaqueTokenIntrospector` bean** is called can prevent the annotation from running as expected.

On security-critical authentication paths, **test actual overload behavior**, rather than just checking for the annotation on the class.

### 14.6. When to use Resilience4j's `ThreadPoolBulkhead`?

`ThreadPoolBulkhead` suits genuinely asynchronous tasks (`CompletionStage` or async APIs) with dedicated queues and executors. **A synchronous `OpaqueTokenIntrospector` does not become non-blocking** just by submitting it to an executor and blocking the caller on `get()`. For WebFlux, use reactive-specific integration and verify backpressure/thread scheduling.

## 15. Resilience4j Configuration and Metrics Scope

If using the Resilience4j Spring Boot integration supporting bulkhead configuration, an example config:

~~~yaml
resilience4j:
  bulkhead:
    instances:
      oauthIntrospection:
        maxConcurrentCalls: 24
        maxWaitDuration: 0ms
~~~

**Crucial point:** This YAML snippet only takes effect when the application actually creates or injects the **Bulkhead named `oauthIntrospection`** from the registry/auto-configuration and uses that instance to decorate introspection calls. If Section 14's code calls **`Bulkhead.of(...)`** directly with a hardcoded config, this YAML **does not alter that instance**.

### 15.1. Using a registry to share configuration

A manageable approach:

~~~java
BulkheadConfig config = BulkheadConfig.custom()
    .maxConcurrentCalls(24)
    .maxWaitDuration(Duration.ZERO)
    .build();

BulkheadRegistry registry = BulkheadRegistry.of(config);
Bulkhead introspectionBulkhead =
        registry.bulkhead("oauthIntrospection");
~~~

Import **`io.github.resilience4j.bulkhead.BulkheadRegistry`** and keep a single shared registry/instance. When Spring Boot config binds into the real registry, verify bean wiring and effective values via tests/metrics.

### 15.2. Do not confuse per-instance config with per-cluster capacity

A Resilience4j Bulkhead inside each JVM does not know how many replicas exist in the cluster. 20 replicas × 24 slots can generate 480 concurrent calls. The AS needs its own quota/rate/concurrency controls or cluster budgeting.

### 15.3. Bulkhead events

You can track permitted/rejected/finished calls and current available permits. Exact metric names depend on the Resilience4j/Micrometer integration; avoid assuming one metric name is identical across all versions.

### 15.4. Never put tokens into bulkhead names

Wrong:

~~~text
bulkhead-name = "introspection-" + rawAccessToken
~~~

Creates unbounded cardinality and leaks credentials. Use static names based on **trusted AS/issuer/service class**, never raw tokens.

### 15.5. Controlling exception mapping

When `BulkheadFullException` is caught and converted to `OAuth2IntrospectionException`, the "capacity exhausted" context may be wrapped further by the framework. Never rely solely on exception classes at the controller layer to return 503; configure and test the entire HTTP authentication flow.

## 16. Timeouts, HTTP Connection Pools, and Thread Pools

A Bulkhead alone cannot protect every resource if the underlying limits are misaligned.

### 16.1. Connect timeout and response timeout

- **Connect timeout:** bounds time spent establishing the connection.
- **Read/response timeout:** bounds time spent waiting for data from the AS.
- **Total deadline:** maximum time for the entire validation, including permit wait, DNS/TLS, network, and retries.

Never use "infinite" timeouts to avoid false rejections.

### 16.2. HTTP connection pool

If the Bulkhead allows 24 concurrent calls while the HTTP client only has 4 connections, 20 calls will wait inside the pool, continuing to hold permits and Servlet threads.

Conversely, if the pool has 200 connections while the Bulkhead allows only 24 calls, the pool will not be exhausted—which may be desirable to reserve connections for other workloads.

### 16.3. Resource alignment table

| Resource | Example | What to check? |
|---|---|---|
| Servlet worker threads | 200 | Threads waiting on validation |
| Bulkhead permits | 24 | Capped concurrent calls |
| HTTP pool per AS | 32 | Avoid large hidden queues |
| Permit wait | 0 ms | Reject quickly on overload |
| Connect timeout | 200 ms | Per measured network p99 |
| Read timeout | 800 ms | Per AS SLO/deadline |
| Overall auth budget | 1.2 s | Must align with Gateway/Client |
| Retries | 0 or tiny cap | Avoid amplifying outages |

**Numbers only illustrate design**, not defaults or universal recommendations for every system.

### 16.4. HTTP timeouts do not guarantee task cancellation

When a thread is interrupted/timed out at a higher layer, the HTTP client may still perform I/O if it does not properly support cancellation. The permit is only returned when the delegate returns or throws. Test behavior against your actual client implementation.

### 16.5. Distinguish throughput from latency

A Bulkhead with N slots, each call averaging W seconds, yields an ideal throughput around **N/W calls/s** when the AS is steady and overhead is low. Yet this is only an approximation; AS capacity, tail latency, and connection pools can yield lower throughput.

## 17. Sizing Plan for Production

Never choose limits by intuition. Follow a structured sequence:

1. Measure **introspection calls/s per RS replica**, not just API RPS.
2. Measure AS p50/p95/p99 latency when healthy and during peak hours.
3. Use **L≈λW** to estimate normal in-flight count.
4. Identify the AS per-client concurrency quota and total capacity.
5. Reserve capacity for other tasks on the RS.
6. Choose bulkhead N sufficient for normal load with headroom, while capping blast radius when the AS slows down.
7. Keep permit wait near 0 or very short.
8. Configure HTTP timeouts and bounded pools.
9. Load-test bursts, slow AS, error spikes, cache misses, and retries.
10. Monitor rejection rates, p99 API latency, AS saturation, and revocation lag.
11. Tune together with the AS team; never simply raise N to mask bottlenecks.
12. Test when scaling replicas to verify cluster aggregates.

### 17.1. Example with hypothetical data

~~~text
Introspection rate mỗi replica: 80 calls/s
Average healthy latency: 0,1 s
Average concurrency: 8

Peak p95 latency: 0,25 s
Peak estimated in-flight: ~20

Candidate semaphore cap: 32
AS concurrency quota for this RS: 160
Max RS replicas: 5
Cluster max = 5 x 32 = 160
~~~

Candidate cap 32 is a load-testing starting point, not an automatic derivation from p95; tail/burst testing and exact measurements of network/client overhead are needed.

### 17.2. Scaling out can break quotas

If autoscaling grows from 5 to 10 replicas, the same cap of 32 allows up to 320 concurrent calls. You must update quotas/caps or apply centralized admission control matching AS capacity.

### 17.3. Never "optimize" by skipping authentication

If cache miss rates climb or the Bulkhead rejects requests, remedies must be AS/caching tuning, load distribution, reducing retries, controlled capacity scaling, or reducing request demand. **Never use permissive fallbacks**.

## 18. Backpressure and Load Shedding at Ingress

A Bulkhead rejects excess attempts under overload. It is better to block spam/overload early before reaching Servlet threads or the AS.

### 18.1. Rate limiting differs from Bulkheads

A rate limiter allowing 100 calls/s does not guarantee only 10 in-flight calls: if the AS stalls for 5 seconds, 500 calls can sit open. Bulkheads solve concurrency; rate limiters solve arrival rate.

### 18.2. Rate-limiting fake tokens

Attackers can send thousands of random opaque strings, each causing a cache miss and introspection call. Combine:

- IP/Client/account rate limits at trusted boundaries.
- Header size limits.
- Token format/syntax validation without leaking secrets.
- Per-class admission budgets.
- AS-side caller quotas.
- Safe negative-cache policy against memory amplification.

### 18.3. Never rely on untrusted Client IDs

Before verifying the access token, an `X-Client-ID` field from the HTTP request can be spoofed. Never create unlimited per-client buckets/bulkheads from that field so an attacker can expand their quota.

### 18.4. Healthy requests not needing introspection

If public/health routes exist, they should not require AS calls. Ensure route matching and filter chains do not make them unnecessarily depend on the Bulkhead, yet **never make protected data public just to raise availability**.

### 18.5. Overload responses

The RS may choose an infrastructure response such as 503 (or 429 for true rate limiting); design consistent HTTP semantics and test them. If Clients interpret 401 `invalid_token` and repeatedly refresh tokens during capacity faults, they can add load to the AS token endpoint.

## 19. Resilience Stack: Combining Without Amplifying Incidents

A typically sound architecture:

~~~mermaid
flowchart TD
    A["Bearer token request"] --> B["Token/policy context"]
    B --> C{"Verified cache entry còn hạn?"}
    C -->|"Có"| D["Re-check RS policy: aud/exp"]
    C -->|"Không"| E["Bulkhead admission"]
    E -->|"Đầy"| F["Validation unavailable; fail closed"]
    E -->|"Có slot"| G["Bounded HTTP client + timeout"]
    G --> H["AS introspection"]
    H -->|"active=true"| I["Store bounded verified metadata"]
    H -->|"inactive/error"| J["Reject / classify failure"]
    I --> D
    D --> K["Scope + tenant + ownership authorization"]
~~~

### 19.1. Circuit Breaker and Bulkhead

- When the AS fails repeatedly, a **circuit breaker** can temporarily halt calls to the AS.
- When the AS slows down or requests surge suddenly, a **bulkhead** bounds in-flight calls.
- When the breaker opens, **there is no verified new token state**; never fabricate a principal just to preserve availability.

### 19.2. Wrapper ordering is not just a performance issue

~~~text
Policy(
  Cache(
    CircuitBreaker(
      Bulkhead(
        StandardIntrospector
      )
    )
  )
)
~~~

This is **one candidate diagram**, not a universal formula. Depending on how Retry/CB/Cache and exception predicates are arranged, AS timeouts, full bulkheads, and inactive tokens can affect the breaker differently.

### 19.3. Never count invalid tokens as AS failures

If the AS returns **HTTP 200 `active=false`**, that is usually a valid reply that the token is inactive, not an AS outage. The circuit breaker must not open simply because attackers sent many fake tokens. Configure predicates separating invalid credentials from transport/AS availability errors.

### 19.4. Retry only transient errors within budget

Never retry **`BadOpaqueTokenException`**, wrong audience, or insufficient scope errors. On AS timeouts, retries occasionally help if idempotent and sufficient time/capacity remain, yet the authentication path is sensitive to tail latency; be very cautious.

### 19.5. Retry storms and bulkhead saturation

If every RS request retries 3 times, 10 replicas can together fire thousands of attempts into a dying AS. A Bulkhead limits per-instance concurrency yet **does not stop total retry amplification** if attempt counts and queues are loosely bounded.

## 20. Caching and Revocation: Security Still Outweighs Availability

### 20.1. Positive cache entries must be verified

Only cache results after:

- The AS/standard introspector confirmed active.
- Token class is valid.
- Audience matches.
- `exp`/`nbf` policies pass.
- Scopes/principal metadata match permitted schema.
- Sender constraints are handled per profile where needed.

Never cache a request rejected by the Bulkhead as **`active=true`**.

### 20.2. Reusing during AS outages

**Unexpired verified positive cache entries** may be reused if the risk model permits. Once an entry expires, never blindly extend it because the AS is failing.

### 20.3. Revocation lag

~~~text
t0: AS active=true; RS cache.
t1: AS revoke token.
t2: RS còn cache trong TTL -> có thể vẫn chấp nhận.
t3: TTL hết -> AS trả active=false -> reject.
~~~

The interval t1→t3 is the revocation-lag window. For sensitive APIs, shorten TTL or add invalidation/rechecks before critical transactions.

### 20.4. Negative caching and attack traffic

Short-lived caching of inactive tokens can reduce AS load, yet attackers can generate endless fake strings causing caches to bloat. Enforce capacity limits and token HMAC fingerprint/context keys; **never negative-cache AS timeouts as inactive tokens**, since there is no proof the token is invalid.

### 20.5. Policy versions and caching

When audience, role mapping, or scope policies change, cached principals may carry stale permissions. Namespace caches by policy version or invalidate them; place policy wrappers outside caches to re-evaluate current rules.

### 20.6. Safe cache keys with HMAC-SHA256

Never use raw Bearer tokens as Redis keys, metric labels, or log correlation IDs. An illustrative cache key structure:

~~~text
token_fingerprint = HMAC-SHA256(cache_secret, raw_access_token)
cache_key = encode_unambiguously(
    trusted_issuer_id,
    resource_audience,
    introspection_caller_identity,
    policy_version,
    token_fingerprint
)
~~~

**`encode_unambiguously`** is a conceptual function, not a built-in Java/Spring API. The secret used for HMAC must be independent and securely managed; cache keys must prevent confusion across issuer, audience, policy, and introspection caller. Never let raw tokens or HMAC secrets appear in cache diagnostics. Cache entries must have bounded capacity/TTL to resist attackers sending countless random tokens.

## 21. Multi-Issuer, Multi-Tenant, and Noisy Neighbors

A Resource Server may call multiple Authorization Servers (AS) or serve multiple Client/tenant types. **One global bulkhead** protects shared resources, yet does not automatically ensure fairness across groups.

### 21.1. Two Authorization Servers scenario

~~~text
orders-api
  AS-enterprise: internal employees
  AS-partner: partner integrations
~~~

If AS-partner slows to 5 seconds, a shared 32-permit bulkhead can be monopolized by partner requests. Enterprise requests get rejected even though AS-enterprise is completely healthy.

### 21.2. Partitioning by trusted AS

~~~mermaid
flowchart LR
    A["Incoming token validation requests"] --> B["Trusted issuer routing"]
    B --> C["AS enterprise bulkhead 16"]
    B --> D["AS partner bulkhead 8"]
    C --> E["Enterprise AS"]
    D --> F["Partner AS"]
    C --> G["Global JVM resource cap"]
    D --> G
~~~

You need both **per-AS bulkheads** to isolate a slow AS and a **global cap/connection budget** so total work does not exceed JVM capacity.

### 21.3. Never trust Client-supplied issuers

Opaque tokens may lack self-readable claims for the RS. Never pick the introspection URI from:

~~~text
X-Issuer: https://attacker.example
?introspection_url=...
~~~

In multi-AS setups, design routing via a registry/namespace or an AS-agreed scheme through trusted config. Never use arbitrary URLs, preventing SSRF and metadata from fake ASes.

### 21.4. Per-tenant buckets must be bounded

A `Map<String, Semaphore>` keyed by unverified tenant IDs can grow unbounded if an attacker sends millions of distinct fake tenants. Enforce a **global limit**, registry eviction/size limits, and admission policies keyed to trusted identities.

### 21.5. Health/recovery capacity

Reserve capacity for liveness, diagnostics, and control-plane tasks even during an AS incident. However, never exempt protected business endpoints from authentication to "improve availability".

### 21.6. Semaphores do not enforce per-tenant fairness automatically

Semaphores bound concurrency; per-tenant/per-Client fairness requires dedicated scheduling/quotas. Claims used for lane routing must be trusted, and partitioning schemes must never introduce unbounded memory cardinality.

## 22. Bulkhead Full: Classification and Response

Bulkhead rejection means **the RS lacks capacity to verify new tokens**, not that the AS confirmed `active=false`.

### 22.1. Decision flow

~~~mermaid
flowchart TD
    A["Bearer token request"] --> B{"Verified cache entry còn hạn?"}
    B -->|"Có"| C["Re-check RS policy"]
    B -->|"Không"| D{"Bulkhead có permit?"}
    D -->|"Không"| E["Validation unavailable; fail closed"]
    D -->|"Có"| F["Bounded HTTPS introspection"]
    F --> G{"AS result"}
    G -->|"active=true"| H["Validate aud, exp, token class"]
    G -->|"active=false"| I["Invalid token"]
    G -->|"timeout/error"| E
    H -->|"Pass"| C
    H -->|"Fail"| I
    C --> J{"Scope and domain authz"}
    J -->|"Pass"| K["Allow"]
    J -->|"Fail"| L["Deny"]
~~~

### 22.2. Never arbitrarily return 401 `invalid_token`

If a real token is active while the RS is saturated, Clients may interpret 401 `invalid_token` as needing to refresh/re-login. Many Clients continuously minting new tokens will overload the AS further.

An API can design **503 Service Unavailable** for validation capacity exhausted. However, Spring Security authentication exception handling must be configured and tested explicitly; never claim throwing `OAuth2IntrospectionException` automatically yields 503.

### 22.3. `Retry-After`

On temporary 503s, **`Retry-After`** can help if the RS can estimate recovery; Clients need backoff/jitter and total retry budgets. Never emit arbitrary `Retry-After` values or trigger retry storms.

### 22.4. Never return 403 for unauthenticated tokens

403 typically relates to authorization of an already-verified principal; Bulkhead full means the token was never verified. Do not conflate capacity failures with missing scope or wrong tenant.

### 22.5. Proper Client behavior

- Never assume 503 means the token expired.
- Never repeatedly request new tokens just because AS introspection is slow.
- Retry the full request within limits when business operations and idempotency allow.
- Never disable authorization checks to push through a timing-out task.

## 23. Observability: Measuring Saturation Without Logging Tokens

A Bulkhead's purpose is limiting dependency impact, so you must see saturation levels **before resources run out**.

### 23.1. Key metrics

| Signal | Interpretation |
|---|---|
| In-flight introspection calls | How many calls are holding permits? |
| Available permits | How much capacity remains? |
| Bulkhead rejection rate | How many attempts were rejected due to saturation? |
| Permit wait latency | How long did requests wait before entering the bulkhead? |
| AS p50/p95/p99 latency | Is the AS slowing down? |
| HTTP pool utilization | Is the pool hiding a large queue? |
| Active Servlet threads | Are worker threads saturating? |
| AS 5xx, 429, timeout, TLS errors | What errors is the dependency experiencing? |
| Verified cache hits/misses | How many requests require network introspection? |
| Circuit-breaker state | Are calls to a failing AS currently halted? |
| Invalid-token vs. unavailable | Is the error taxonomy accurate? |
| Revocation lag | Is caching exceeding freshness budgets? |

### 23.2. Safe structured log

~~~json
{
  "event": "introspection_bulkhead_rejected",
  "service": "orders-api",
  "trusted_as_id": "primary-as",
  "bulkhead": "orders-primary-as",
  "request_id": "req-42ff",
  "capacity": 24,
  "available_permits": 0,
  "auth_outcome": "validation_unavailable"
}
~~~

**Never log** raw Bearer tokens, Client secrets, Authorization headers, DPoP proofs, full introspection requests/responses, or token suffixes/prefixes.

### 23.3. Avoid high-cardinality metrics

Bulkhead names, AS IDs, route templates, and error categories should come from small enums/sets. Never use tokens, subjects, Client-supplied full introspection URIs, or arbitrary tenant IDs as labels.

### 23.4. Correlation aids diagnosis

~~~text
Bulkhead rejects tăng + AS p99 tăng:
  Nghi AS slow hoặc network bottleneck.

Bulkhead rejects tăng + AS p99 bình thường + cache miss tăng:
  Nghi burst traffic, attack hoặc cache regression.
~~~

These are hypotheses, not conclusions. You must still check pool queues, retries, and scaling.

### 23.5. Health checks must not add an introspection storm

Never run liveness every second sending dummy tokens to the AS. Separate lightweight liveness from deep dependency readiness; deep checks must have bounded frequency and timeouts so they do not add pressure during an AS outage.

## 24. Unit Tests: Proving Real Concurrency Limits

Unit tests should verify **only N delegates run concurrently**, the next request rejects immediately, and permits are released on both success and error paths.

### 24.1. JUnit 5 with `CountDownLatch`

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class SemaphoreBulkheadOpaqueTokenIntrospectorTest {

    private static OAuth2AuthenticatedPrincipal testPrincipal() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "test-actor", Map.of("sub", "test-actor"), List.of());
    }

    @Test
    void capsInFlightCallsAtTwo() throws Exception {
        CountDownLatch started = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger inFlight = new AtomicInteger();
        AtomicInteger maximum = new AtomicInteger();

        OpaqueTokenIntrospector slowDelegate = token -> {
            int current = inFlight.incrementAndGet();
            maximum.accumulateAndGet(current, Math::max);
            started.countDown();
            try {
                if (!release.await(3, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Test timeout");
                }
                return testPrincipal();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", e);
            } finally {
                inFlight.decrementAndGet();
            }
        };

        var guarded = new SemaphoreBulkheadOpaqueTokenIntrospector(
            slowDelegate, 2);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<?> a = executor.submit(
                () -> guarded.introspect("TEST_A"));
            Future<?> b = executor.submit(
                () -> guarded.introspect("TEST_B"));

            assertTrue(started.await(2, TimeUnit.SECONDS));

            assertThrows(OAuth2IntrospectionException.class,
                () -> guarded.introspect("TEST_C"));

            assertEquals(2, maximum.get());

            release.countDown();
            a.get(2, TimeUnit.SECONDS);
            b.get(2, TimeUnit.SECONDS);

            assertEquals(2, guarded.availablePermits());
        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

**This test only guarantees decorator concurrency within one JVM.** It does not verify real AS HTTP calls, Gateways, cluster-level capacity, or token policies.

### 24.2. Permit is released when delegate fails

~~~java
@Test
void releasesPermitAfterFailure() {
    OpaqueTokenIntrospector failingDelegate = token -> {
        throw new OAuth2IntrospectionException("AS unavailable");
    };

    var guarded = new SemaphoreBulkheadOpaqueTokenIntrospector(
        failingDelegate, 1);

    assertThrows(OAuth2IntrospectionException.class,
        () -> guarded.introspect("TEST_ONLY"));

    assertEquals(1, guarded.availablePermits());
}
~~~

### 24.3. Inactive token is not turned into a capacity error

~~~java
@Test
void propagatesInactiveTokenExceptionAndReleases() {
    OpaqueTokenIntrospector invalidDelegate = token -> {
        throw new BadOpaqueTokenException("inactive");
    };

    var guarded = new SemaphoreBulkheadOpaqueTokenIntrospector(
        invalidDelegate, 1);

    assertThrows(BadOpaqueTokenException.class,
        () -> guarded.introspect("TEST_UNKNOWN"));

    assertEquals(1, guarded.availablePermits());
}
~~~

Add the **`BadOpaqueTokenException`** import from the introspection package. This fake delegate only tests error propagation; an AS stub is required to test how Spring converts real **`active=false`** responses.

### 24.4. When out of permits, do not call delegate

Use a latch to hold permits in one thread and increment a counter inside the delegate; invoke a second request and assert the counter does not increment when rejected. Never rely on unsynchronized `Thread.sleep` as it introduces test flakiness.

### 24.5. Validate configuration

~~~java
assertThrows(IllegalArgumentException.class,
    () -> new SemaphoreBulkheadOpaqueTokenIntrospector(
        token -> testPrincipal(), 0));
~~~

If `maxConcurrentCalls` is 0 or negative, fail at startup rather than deploying an RS that can never verify any token.

## 25. Spring Integration: Must Traverse the Real HTTP Filter Chain

### 25.1. The `opaqueToken()` test helper does not test Bulkheads

~~~java
mvc.perform(get("/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

The Spring Security Test helper **`opaqueToken()`** builds a mock `Authentication`/principal; it does not call `OpaqueTokenIntrospector` and does not verify semaphore behavior.

### 25.2. Send a raw `Authorization` header to test the real pipeline

~~~java
mvc.perform(get("/test/me")
    .header(HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_OPAQUE_TOKEN"));
~~~

Use the real Spring Security `FilterChain` in the test context along with an appropriate test wrapper/delegate bean to prove:

- The resolver parses the Bearer token properly.
- The filter invokes the bulkhead-wrapped introspector.
- When permits exist, the delegate is called.
- When permits are exhausted, no new delegate calls occur.
- No authenticated principal is created when verification fails.
- HTTP output/status matches the actual Spring version mapping.

### 25.3. Do not test errors only via `ControllerAdvice`

Exceptions from **`BearerTokenAuthenticationFilter`** may be handled by `AuthenticationEntryPoint` or the provider before reaching any controller. **`@ControllerAdvice`** alone is insufficient to prove capacity rejections become 503; assert end-to-end responses.

### 25.4. AS stub tests

An HTTP AS stub should sequentially return `active=true`, `active=false`, timeouts, HTTP 401/403 caller credential errors, and 5xx. Simultaneously assert **permits are released** and no principal is created when the AS is inaccessible.

### 25.5. Test health routes and authorization

When the AS is slow, routes not needing introspection should continue serving within reserved capacity; protected routes must never bypass authorization. Never make business routes public just to keep them "alive" during an incident.

## 26. Load Testing and Chaos Engineering

Bulkheads must be tested when the dependency is **slow**, not just when the AS fails immediately. Many bugs only surface in p99 latency, connection pools, and concurrency spikes.

### 26.1. Very slow AS scenario

Assume:

~~~text
AS healthy p50 latency:      50 ms
Chaos AS response latency:   2 s
RS semaphore cap:           24 calls / instance
Incoming cache misses:      200 calls/s / instance
~~~

Expectations:

- Concurrent delegate calls never exceed **24** on that instance.
- Requests beyond capacity reject or wait finitely per configuration.
- No unbounded permit queue forms.
- No principal is created when the Bulkhead is full.
- Reject rates and in-flight metrics are accurate.
- RS thread/connection budgets stay within designed thresholds.
- Endpoints not needing introspection keep operating within reserved capacity.

### 26.2. Testing when the AS fails to respond

Simulate these cases:

1. TCP connection timeout.
2. TLS handshake or certificate validation error.
3. HTTP 500.
4. HTTP 429 from the AS.
5. Connection reset mid-flight.
6. Read timeout.
7. AS returns malformed JSON.
8. AS rejects the RS introspection caller's credentials (401/403).

Across every branch, permits must be released when the delegate finishes/throws; no fake principal is created, and expired caches are never auto-extended.

### 26.3. Burst cache misses

Send many distinct tokens to the RS so the verified cache misses every time. Measure:

- AS calls/s and active calls.
- Ingress RPS and rejected attempts.
- CPU, heap, and active Servlet threads.
- HTTP pool queue wait.
- Tail latency of protected and non-introspection routes.
- Recovery time after the burst.

### 26.4. Fake-token attack traffic

An attacker can send thousands of random opaque strings, forcing the RS to call the AS. A Bulkhead caps concurrent calls, yet **does not limit overall request rate**, so rate limiting, header size limits, and caller quotas are needed.

### 26.5. Retry storms

Configure a small number of retries on AS timeouts and measure total attempts hitting the AS. If retries keep the AS overloaded, reduce or disable retries on the authentication path. Never retry `active=false`, wrong audience, `exp`, or insufficient scope.

### 26.6. Verify recovery capability

After removing fault injection, verify available permits climb back and AS request latency returns to baseline. If available permits remain 0 despite zero workload, suspect a **permit leak** or unbounded blocking I/O missing timeouts.

### 26.7. Test under autoscaling

Increase RS replica counts in stress tests. If each instance caps at 24 yet 20 replicas call the AS together, the AS can see up to 480 concurrent calls. Verify **cluster aggregates** and AS-side limits.

## 27. Case Study 1: One Authorization Server Slow, One AS Healthy

### 27.1. Architecture

~~~text
Resource Server: orders-api

Enterprise users -> AS-enterprise
Partners          -> AS-partner
~~~

AS-partner hits a DB fault and introspection latency spikes to 5 seconds. AS-enterprise keeps responding in 80 ms.

### 27.2. With a single global bulkhead

A single global semaphore with 32 permits can be saturated by AS-partner requests. Enterprise requests get starved of permits and rejected even though their dependency is completely healthy.

### 27.3. With sensible partitioning

Design example:

~~~text
Global JVM cap:       32 concurrent calls
Enterprise AS cap:    20 concurrent calls
Partner AS cap:        8 concurrent calls
Remaining global headroom: 4 permits
~~~

This illustrates budget allocation—**not** just creating three independent semaphores and adding the numbers. An AS call may need to acquire both the **global** and **per-AS** permits. If acquiring the per-AS permit fails after taking the global permit, you must release the global permit; all error/cancellation paths must release properly.

### 27.4. Benefits

Slow AS-partner only saturates the partner partition. Enterprise requests continue using their reserved capacity; total RS resources stay bounded.

### 27.5. Risks to verify

- Trusted issuer routing must never be chosen arbitrarily by the Client.
- Cap the number of partitions in the registry.
- HTTP connection pools must not let partner traffic consume all slots.
- AS caller credentials remain isolated.
- Caches are namespaced per AS/audience.
- Roles/scopes from AS-partner do not carry the same authority as AS-enterprise.

## 28. Case Study 2: Valid Token When Bulkhead Is Full

### 28.1. Context

The AS is under heavy load; `user-42` holds an active access token, yet all `orders-api` permits are currently held.

~~~text
Client -> orders-api -> Bulkhead saturated -> No AS call
~~~

### 28.2. What cannot be concluded

- You cannot say the token expired.
- You cannot say the AS revoked the token.
- You cannot grant access to this fresh token.
- You cannot call this insufficient scope.
- You cannot assume the Client should refresh the token.

### 28.3. Right handling path

If **no unexpired verified cache entry exists**, the RS must fail closed and respond per the validation unavailable/capacity exhausted contract. In Spring Security, test exception-to-HTTP mapping so it does not accidentally return **`invalid_token`** when the real cause was simply missing permits.

### 28.4. If an unexpired verified cache entry exists

A design placing the cache **outside the bulkhead** and policy **outside the cache** can serve valid entries without calling the AS. Still verify audience/`exp`/scope/domain permissions and DPoP/mTLS proofs when required.

### 28.5. Once the AS recovers

When permits free up, the RS re-introspects. If the token was revoked during the outage, the AS will report `active=false`; never extend stale cached positive results just to keep sessions alive.

## 29. Case Study 3: Queuing Collapses Request Threads

### 29.1. Problem

A developer adds **`Semaphore(20)`** using blocking **`acquire()`** with no timeout. When 20 calls stall on the AS for 10 seconds, hundreds of incoming requests pile up waiting for permits, tying up Servlet worker threads.

Outcome: AS calls are capped at 20, yet the entire API still freezes because request threads are exhausted in the wait queue.

### 29.2. Right fix

- Use fail-fast `tryAcquire()` or a tiny bounded wait.
- Configure HTTP connect/read/total deadlines.
- Avoid unbounded executor queues.
- Separate public/health/control-plane capacity appropriately.
- Apply early admission/rate limiting at the Gateway.
- On async/reactive stacks, use proper reactive backpressure rather than blocking the event loop.

### 29.3. Lesson

**Capping AS call counts is insufficient if the permit wait queue is unbounded.** Bulkheads must bound both admitted work and **resources held while waiting**.

## 30. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Letting all requests hit AS unbounded | AS outage exhausts RS threads | Concurrent-call bulkhead |
| Creating a new Semaphore per request | No shared limit | Shared singleton/registry |
| Using unbounded `acquire()` | Servlet threads stall | Fail fast/bounded wait |
| Omitting release in `finally` | Permit leak | Always release after acquire |
| No HTTP timeouts configured | Permits pinned indefinitely | Connect/read/total deadlines |
| Small connection pool with big internal queue | Hidden queuing holding permits | Align pool with budget |
| `ThreadPoolBulkhead` while caller calls `Future.get` | Request thread still blocks | True async design if needed |
| `BulkheadFullException` mapped to `BadOpaqueTokenException` | Client thinks token expired | Classify as unavailable |
| Returning fallback principal when bulkhead is full | Authentication bypass | Fail closed |
| AS timeout defaults to `active=true` | Accepts bogus tokens | No positive inference |
| Retrying every `BadOpaqueTokenException` | Pointless extra load | Never retry invalid tokens |
| Retrying without a total budget | Retry storm | Bounded attempts/deadlines |
| Using only Circuit Breaker | Unbounded concurrency before breaker opens | Pair with Bulkhead |
| Using only Rate Limiter | Higher latency breeds high in-flight counts | Concurrency cap |
| Caching positive results forever | Revoked/expired tokens stay usable | TTL and invalidation |
| Serving stale cache forever during AS outage | Fail-open via cache | Never extend past TTL |
| Caching by subject instead of token | Borrows another token's rights | HMAC token key + context |
| Caching before policy without rechecking | Stale audience/roles post-deploy | Versioned policy/invalidation |
| Per-tenant semaphore from untrusted header | Registry DoS | Trusted bounded registry |
| Multi-AS sharing one pool without reservation | Cross-AS noisy-neighbor | Partitioning, global cap |
| Local N ignoring replica counts | AS overload on autoscale | Cluster AS quota/budget |
| Counting `active=false` as AS failure | Fake tokens trip Circuit Breaker | Classify credential errors |
| DPoP token skipping proof on cache hit | Sender constraint bypass | Per-request proof |
| Logging raw tokens to debug rejections | Credential leakage | Safe metrics/logs |
| Testing only YAML config | Fails to prove runtime limits | Concurrency tests |
| Using only MockMvc `opaqueToken()` | Never calls real introspector | Raw Authorization integration |
| Assuming exceptions automatically yield HTTP 503 | Broken contract and client behavior | HTTP filter-chain tests |
| Increasing N whenever AS slows down | Worsens AS overload | Capacity planning + backpressure |

## 31. Test Matrix for Bulkheads and Token Security

| Scenario | Expected outcome |
|---|---|
| Below N concurrent calls | Delegate executes normally |
| Exactly N in-flight calls | Concurrency cap not exceeded |
| N+1 request | Rejected or bounded-wait per policy |
| Permit released after success | Available permits increase |
| Permit released after invalid token | No leak |
| Permit released after AS timeout | No leak |
| Permit released after runtime exception | No leak |
| `maxConcurrentCalls=0` | Configuration rejected |
| New semaphore per request | Test catches missing global cap |
| Unbounded wait queue | Load test flags warning |
| AS latency increases 10x | In-flight calls remain ≤ cap |
| AS completely unresponsive | Timeout/deadline and fail closed |
| HTTP connection pool exhausted | No unbounded queuing |
| Bulkhead full, no cache | No principal created |
| Bulkhead full, valid cached entry | Used only within TTL/policy |
| Cache expired, AS unavailable | Not extended |
| AS `active=false` | Invalid token, no principal created |
| AS returns 401 for introspection caller | Alert RS credential/config issue |
| AS returns 429/500 | Infrastructure failure, never `active=true` |
| AS TLS certificate error | Do not trust introspection |
| Client floods bogus tokens | AS calls bounded |
| Oversized Authorization header | Edge reject/size policy |
| Retry `active=false` | No retry |
| Retry AS timeout | Bounded attempts/deadline |
| Circuit breaker open | Never bypasses authentication |
| Wrong-audience token | Rejected even if AS says active |
| Token missing scope | 403/denied per policy |
| Refresh/ID class token | Never accepted as access token |
| Missing/bad DPoP proof | Reject |
| DPoP `jti` replay | Reject |
| mTLS cert mismatches `cnf` | Reject |
| Positive cache after revocation | Stale window stays within budget |
| Cache key differs in audience/issuer | Never reused across contexts |
| Policy version changes | Cache invalidation/recheck |
| AS-A slows down | AS-B partition retains capacity |
| Sum of per-AS caps exceeds JVM cap | Global cap blocks overflow |
| Million fake tenant IDs | Registry does not grow unbounded |
| RS replicas scale up | Aggregate AS quota remains enforced |
| Health route during AS outage | Continues working per security design |
| Protected route without token | Never reuses another caller's cached principal |
| Spring introspector bean is not wrapped | Integration test catches it |
| MockMvc `opaqueToken()` helper | Never treated as a bulkhead test |
| MockMvc raw Authorization | Filter invokes right decorator |
| Log when bulkhead is full | Contains no raw tokens |
| Bulkhead metric name | Contains no tokens/subjects |
| AS recovers | Available permits and throughput recover |

### 31.1. Three testing levels

~~~text
Unit:
  Semaphore/Reilience4j concurrency, permit release,
  no delegate call on rejection, error propagation.

Spring integration:
  Raw Authorization, correct SecurityFilterChain,
  wrapped OpaqueTokenIntrospector bean, actual HTTP status.

AS/infrastructure:
  Slow AS, timeout, TLS/caller failures, multi-AS partition,
  cache/revocation, retries, rate limits, replica scaling.
~~~

The name **Resilience4j** above refers to the library; runtime behavior must be verified. Never use real tokens or production Client secrets as test fixtures.

## 32. Design and Implementation Checklist

### 32.1. Authentication boundaries

- [ ] Separate token extraction, token validation, authorization, and domain permissions.
- [ ] Delegate `OpaqueTokenIntrospector` genuinely verifies against a trusted AS.
- [ ] Return principals only when the token has been verified.
- [ ] Bulkhead full must never fabricate a principal.
- [ ] Separate invalid tokens from validation unavailable.
- [ ] `aud`/`exp`/token class/scope checked per contract.
- [ ] DPoP/mTLS sender proofs still checked when tokens are bound.

### 32.2. Concurrency and resources

- [ ] Bulkhead instance shared at the right scope, never instantiated per request.
- [ ] `maxConcurrentCalls` positive and grounded in load measurements.
- [ ] Queues never unbounded; permit wait bounded.
- [ ] Permits released in `finally` on every error path.
- [ ] HTTP connect/read/total deadlines configured.
- [ ] HTTP connection pool aligned with concurrency budget.
- [ ] Servlet worker threads never exhausted by permit waits.
- [ ] Thread-pool/Reactive model never blocks callers needlessly.
- [ ] Per-AS/tenant partitions have global caps and bounded registries.
- [ ] Aggregate limit across all RS replicas fits AS capacity.

### 32.3. Coordinated resilience

- [ ] Circuit breaker does not count invalid tokens as AS failures.
- [ ] Retries apply only to approved transient errors within a total deadline.
- [ ] Rate limiters defend against cache-miss/random-token flooding.
- [ ] Caches store only verified results with TTL below `exp` and revocation budget.
- [ ] Never extend caches when AS is unavailable.
- [ ] Cache keys exclude raw tokens and include issuer/audience/policy context.
- [ ] Policy changes trigger invalidation/versioning.
- [ ] Token revocation lag measured and approved.

### 32.4. Testing and operations

- [ ] Unit test N and N+1 concurrent requests.
- [ ] Unit test permit release after success/invalid/timeout.
- [ ] Test that the wrapper bean is actually invoked by Spring Security.
- [ ] Test raw `Authorization` headers instead of only using the `opaqueToken()` helper.
- [ ] Test HTTP status mapping for overload on your exact Spring version.
- [ ] Chaos test slow AS/timeout/500/429/TLS errors.
- [ ] Load test cache miss bursts, random tokens, retries, and autoscaling.
- [ ] Test multi-AS isolation and global caps.
- [ ] Alert on reject rates, AS latency, and thread/pool saturation.
- [ ] Never write raw Bearer tokens, Client secrets, or DPoP proofs into logs.
- [ ] Maintain runbooks for tuning quotas and responding to AS outage incidents.
- [ ] Verify Spring/Resilience4j APIs against active BOM versions.

## 33. Review Questions and Exercises

1. What problem does a Bulkhead solve when opaque introspection is a remote call?
2. If the AS slows down 10x, how can concurrent calls increase?
3. What is Little's Law's formula and what are the limitations of the estimate?
4. How does a Semaphore bulkhead differ from a `ThreadPoolBulkhead`?
5. Why does creating a new semaphore per request fail to create a system-wide limit?
6. Why must permits be released inside `finally`?
7. How does `tryAcquire()` differ from `acquire()`?
8. Why can an unbounded permit queue exhaust Servlet worker threads?
9. Can Timeouts replace Bulkheads?
10. Can Circuit Breakers replace Bulkheads?
11. Does a Rate Limiter cap concurrent calls when the AS is slow?
12. What consequences can retrying when the AS is already overloaded cause?
13. Should `active=false` count as an AS outage to trip the Circuit Breaker?
14. Does a full Bulkhead prove the user's token expired?
15. Why must you never return a default `OAuth2AuthenticatedPrincipal` when out of permits?
16. At which layer in Spring Security must 503 error mapping be tested?
17. Should a cache hit consume a permit to call the AS?
18. How does outermost caching differ from caching inside policy?
19. Why must caches never extend past `exp` when the AS is down?
20. Why might the RS not reject immediately after the AS revokes a token?
21. What benefit does multi-AS partitioning bring when `AS-partner` slows down?
22. Why is a global cap needed alongside per-AS semaphores?
23. Why never partition by an arbitrary `X-Tenant-ID`?
24. When scaling replicas from 5 to 10, how does the AS concurrency quota change?
25. What happens when the HTTP connection pool is smaller than the Bulkhead cap?
26. Why can `ThreadPoolBulkhead` with `Future.get` still block callers?
27. Can a DPoP-bound token skip its proof when cached as active?
28. What does a unit test with `CountDownLatch` prove?
29. Does MockMvc `opaqueToken()` test a real Bulkhead decorator?
30. Which negative cases must an AS HTTP stub include?
31. How do you avoid logging raw tokens into metrics when `BulkheadFullException` occurs?
32. When the AS recovers yet available permits stay flat, what bug do you suspect?
33. When rejections climb while AS latency remains normal, which causes must you check?
34. Under which conditions may a verified cache entry be used when the AS is unavailable?
35. Which chaos scenarios must run before production deployment?

### 33.1. Sizing exercise

Suppose each RS replica handles **120 introspection calls/s**, healthy average latency is **0.075 seconds**, p95 rises to **0.4 seconds** under high load, and the AS grants at most **240 concurrent calls** across a cluster of **6 RS replicas**.

Tasks:

1. Compute **L≈λW** when healthy.
2. Estimate concurrency at 0.4 seconds, explaining why using p95 as an average is illustrative only.
3. Propose a per-instance cap so 6 replicas never exceed the aggregate AS budget even if all saturate.
4. Choose a grounded permit wait and HTTP timeout policy.
5. Design load tests verifying p99 latency and reject rates.

**Hint:** Healthy L≈9 calls/replica. A cap of 32 across 6 replicas yields 192 concurrent calls, under 240, yet does not prove AS/RS meet SLOs without testing real latency distributions.

### 33.2. Bug-hunting exercise

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    if (bulkheadIsFull()) {
        return getCachedPrincipalBySubject("last-user");
    }
    return delegate.introspect(token);
}
~~~

Identify the bugs: no proof binding the new token to the cached principal, caching by subject without verifying the token, and skipping audience/expiration/scope/sender checks. **This is an authentication bypass**. The fix is failing closed or using only **an unexpired verified cache entry for that exact token and context**.

### 33.3. Pattern-composition exercise

Draw a pipeline combining **verified cache, audience policy, bulkhead, timeout, and circuit breaker**. Explain where you would place the cache and why, whether invalid tokens should trip the breaker, and the impact if audience policies change while cache entries remain valid.

**Key takeaway:** **A bulkhead is a resource limit, not an authentication mechanism.** In a Spring Security Resource Server using opaque access tokens, a Bulkhead caps active **RS → AS introspection** calls, preventing a slow AS from exhausting the API's threads and connections. Wrap the **standard `OpaqueTokenIntrospector`** with a shared semaphore or Resilience4j Bulkhead, pick N and queues/deadlines from measured load, always release permits on both success and failure, and coordinate timeouts, caches, retries, and Circuit Breakers carefully. **Without capacity or a valid verified cache entry, fail closed — never fabricate principals or assume tokens are active.** Caches must still honor audience, expiration, revocation, and sender proofs; multi-AS setups need both isolation and global budgets; testing must cover concurrency, AS outages, and real `FilterChain` execution rather than merely mocking authenticated principals.

## References and Standards

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token flow, Spring introspection, and principals.
- [Spring Security — `OpaqueTokenIntrospector` Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): `introspect(String token)` contract.
- [Spring Security — `SpringOpaqueTokenIntrospector` Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP introspection implementation.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead): Semaphore Bulkhead, ThreadPoolBulkhead, and configuration.
- [Resilience4j — Getting Started](https://resilience4j.readme.io/docs/getting-started): dependency and integration model.
- [Martin Fowler — Bulkhead](https://martinfowler.com/bliki/Bulkhead.html): resource isolation pattern.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `scope`, `aud`, `exp`, and AS caller authorization.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens and OAuth roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials and HTTP authentication errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens prior to expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restrictions.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraints, `jti`/replay, and DPoP proofs.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS sender binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security recommendations.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): access-control and API security risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): keeping secrets out of logs.

**Version note:** Examples use modern Java and Spring Security; constructors/builders, exception mappings, Resilience4j APIs, and Spring Boot configuration binding may vary by version. Verify exact Javadoc/BOMs, configure timeouts on the real HTTP client, and test the filter/AS path before production. This is a STEP 4 knowledge article; specialist Content QA review occurs in STEP 6.
