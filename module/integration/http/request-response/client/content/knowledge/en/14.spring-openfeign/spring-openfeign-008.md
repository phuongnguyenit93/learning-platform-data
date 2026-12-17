# Retryer and Differences Between Plain Feign and Spring Cloud OpenFeign

In module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, a reliable HTTP client does more than send the right URI, method, headers, and body: it must authenticate properly, classify responses and network errors, manage timeouts and connection pools, and avoid duplicate side effects when requests are resent. With **OpenFeign**, the question "does it retry automatically?" often receives the wrong answer because **plain Feign** and **Spring Cloud OpenFeign** have **different defaults**.

This lesson belongs to the **Spring Cloud OpenFeign** chapter, focusing on `feign.Retryer`, `RetryableException`, `ErrorDecoder`, per-client configuration, request safety/idempotency, and testing actual transmission counts. Examples use Java 17+, Feign, and a compatible Spring Boot/Spring Cloud release train; verify exact artifact names and API signatures against your project's versions. The host `api.partner.example` is illustrative.

> **Key point:** Feign core provides `Retryer.Default` to retry certain recoverable errors; Spring Cloud OpenFeign, under documented default configuration, creates a `Retryer.NEVER_RETRY` bean, **disabling automatic retries at the Feign layer**. Neither automatically retries every HTTP 500 or 503.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Feign core `Feign.builder()` from `@FeignClient` managed by Spring Cloud.
2. Explain the exact responsibilities of `Retryer.Default`, `Retryer.NEVER_RETRY`, `RetryableException`, and `ErrorDecoder`.
3. Classify I/O errors, HTTP statuses, and cases where `Retry-After` can influence retries.
4. Configure `Retryer` for a **single Feign client** without accidentally enabling retries across all clients in the application.
5. Understand `Retryer.clone()`, attempt counting, time limits, and thread-blocking risks.
6. Distinguish a **replayable body** from a **safe/idempotent HTTP operation**, especially for payment POSTs.
7. Prevent stacked retries across Feign, transport, load balancer, Spring Retry, and Resilience4j.
8. Use MockWebServer/JUnit to verify method, headers, raw body, status, errors, and actual HTTP request counts.
9. Design metrics and tracing separating logical calls from physical attempts.

## 2. Comparing Feign Core and Spring Cloud OpenFeign

**OpenFeign core** builds client proxies from a Java interface and a Feign contract, typically using `@RequestLine`, `@Param`, and `@Headers`. The application explicitly wires builder, encoder, decoder, transport, and retryer.

**Spring Cloud OpenFeign** creates client beans via `@FeignClient`, defaulting to the Spring MVC contract (such as `@GetMapping`), integrating Spring message converters, per-client configuration, service discovery/load balancing when enabled, and custom beans.

| Aspect | Feign Core | Spring Cloud OpenFeign |
| --- | --- | --- |
| Initialization | `Feign.builder().target(...)` | `@EnableFeignClients`, `@FeignClient` |
| Request annotations | `@RequestLine`, `@Param` | `@GetMapping`, `@PostMapping`, `@PathVariable` |
| Default contract | Native Feign | Spring MVC contract |
| Serialization | Feign `Encoder`/`Decoder` | Integrates Spring message converters in standard configs |
| Default Retryer | `Retryer.Default` | **`Retryer.NEVER_RETRY`** |
| Configuration | Java `Feign.Builder` | Dedicated beans, `@FeignClient(configuration=...)`, properties |
| Transport | `Client` supplied to builder | HTTP client selected by Spring Cloud config (JDK/OkHttp/Apache per version) |
| Error mapping | `ErrorDecoder` | Uses Feign's `ErrorDecoder` mechanism |
| Retries outside Feign | Implemented by app code | May also use Spring Retry, Resilience4j, LoadBalancer |

**Do not treat Spring Cloud OpenFeign as a separate `Retryer` implementation.** It uses Feign under the hood while choosing a different default retryer bean. Overriding the retryer in Spring **does not replace** timeouts, connection pooling, or business resilience strategies.

### 2.1. Why Does the Changed Default Matter?

Suppose `GET /v1/orders/A-42` hits a transient transport failure:

- **Feign core** may receive `RetryableException` and retry under `Retryer.Default`.
- **Spring Cloud OpenFeign** with `NEVER_RETRY` normally surfaces the exception immediately at the Feign layer.
- If the calling service wraps the client in `@Retryable`, the request can still be resent.
- Some errors may be retried inside the HTTP transport, gateway, or load balancer depending on configuration.

To be certain how many HTTP requests the system sends, inspect the **entire call chain** and count real requests at the server rather than reading only the retryer class name.

## 3. Retry Pipeline Inside Feign

~~~mermaid
flowchart TD
    A["Feign proxy method"] --> B["RequestTemplate + Encoder"]
    B --> C["HTTP Client / network"]
    C --> D{"Attempt result?"}
    D -- "2xx" --> E["Decoder returns DTO"]
    D -- "HTTP 4xx/5xx" --> F["ErrorDecoder -> Exception"]
    D -- "I/O / transport" --> G["Feign classifies/wraps exception"]
    F --> H{"RetryableException?"}
    G --> H
    H -- "No" --> I["Propagate error to caller"]
    H -- "Yes" --> J["Retryer.continueOrPropagate"]
    J --> K{"Attempts remain and policy allows?"}
    K -- "No" --> I
    K -- "Yes" --> L["Backoff / retry"]
    L --> B
~~~

This is a **conceptual model** and does not claim every internal class or branch stays identical across versions.

**Three core types:**

- **`ErrorDecoder`** receives an HTTP error response and decides which Java exception to return. It is not responsible for resending requests.
- **`RetryableException`** signals an error that Feign's pipeline **may consider retrying**. It does not prove the HTTP method or idempotency makes retrying safe.
- **`Retryer`** is invoked when Feign must decide whether to **continue or propagate** a `RetryableException`. It does not automatically inspect every HTTP response status.

Never assume `503 Service Unavailable` = `RetryableException` in all situations. That depends on `ErrorDecoder`, the `Retry-After` header, and the Feign version.

## 4. Feign Core: Retryer.Default and NEVER_RETRY

Interface using native Feign annotations:

~~~java
import feign.Headers;
import feign.Param;
import feign.RequestLine;

interface CoreOrdersApi {
    @RequestLine("GET /v1/orders/{id}")
    @Headers("Accept: application/json")
    String getById(@Param("id") String id);
}
~~~

Creating a Feign core proxy with bounded retries:

~~~java
import feign.Feign;
import feign.Retryer;

CoreOrdersApi client = Feign.builder()
        .retryer(new Retryer.Default(
                200,   // initial period: milliseconds
                1000,  // maxPeriod: milliseconds
                3))    // maxAttempts, including initial attempt
        .target(CoreOrdersApi.class, "https://api.partner.example");

String json = client.getById("A-42");
~~~

In standard `Retryer.Default`, the third argument is the **maximum total attempts including the first attempt**, not "three additional retries." The two durations are **backoff intervals**, not connect/read timeouts or total deadlines. Configuring this does not mean every 503 error will trigger all three attempts.

Disabling retries in Feign core:

~~~java
CoreOrdersApi client = Feign.builder()
        .retryer(Retryer.NEVER_RETRY)
        .target(CoreOrdersApi.class, "https://api.partner.example");
~~~

In both examples, `String` is only illustrative; real JSON DTOs require appropriate encoders/decoders. Feign core's default contract does not understand Spring's `@GetMapping` unless `SpringMvcContract` or a compatible contract is configured.

### 4.1. What Does Feign Core Retry by Default?

Feign core retries **certain I/O errors** when represented as `RetryableException`, as well as certain `RetryableException`s produced by `ErrorDecoder`. Do not generalize this into "Feign retries all `IOException`s or all 5xx responses," because retryable classification and recovery depend on error type, Feign version, and transport.

In particular, a timeout **after sending a POST** is dangerous: the server may have committed the transaction before the response was lost. Even if Feign considers the network error retryable, business semantics may **forbid resending**.

## 5. Spring Cloud OpenFeign: Retries Disabled by Default at the Feign Layer

A typical Feign client in Spring:

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "partnerOrders",
        url = "${partner.orders.base-url}")
public interface PartnerOrdersClient {

    @GetMapping("/v1/orders/{id}")
    OrderView getById(@PathVariable("id") String id);
}
~~~

Enabling registration:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = PartnerOrdersClient.class)
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

Without overriding `Retryer`, Spring Cloud OpenFeign in documented lines registers `Retryer.NEVER_RETRY`. This **disables automatic retries orchestrated by Feign itself**. Error HTTP responses still map to Feign exceptions per decoder/status handling, and I/O exceptions still propagate to the caller.

### 5.1. Why Is a Conservative Default Useful?

For `POST /payments` or `POST /orders`, if the connection drops after the body is sent, the client cannot know whether the server persisted the record. Automatically resending can create a duplicate transaction. Disabling retries at the Feign layer lets the **business layer—with idempotency keys, status queries, and deadlines—decide** whether retrying is safe.

The tradeoff is that GET calls can fail early on transient glitches. When GETs are genuinely safe per contract, **enable retries intentionally** for that client/operation and test them.

### 5.2. NEVER_RETRY Does Not Guarantee Exactly One HTTP Exchange

`Retryer.NEVER_RETRY` does not eliminate every possibility of additional requests:

- **Spring Retry `@Retryable`** or service-layer retry loops outside Feign.
- **Resilience4j Retry** or custom application retry loops.
- Connection recovery/retries inside the **underlying HTTP transport** (depending on engine/config).
- Retries by **Spring Cloud LoadBalancer** if configured.
- Redirects or authentication challenges generating follow-up HTTP exchanges.
- Proxies/gateways forwarding a request multiple times.

Therefore, measure actual request counts at the server/gateway rather than inferring behavior solely from the `Retryer` class.

## 6. HTTP 503, ErrorDecoder, and RetryableException

An HTTP response has **reached the application layer** and carries a status code. An I/O exception can happen before any complete response arrives. Feign handles them differently.

| Situation | What Feign Typically Sees | Retry Immediately? |
| --- | --- | --- |
| HTTP 200 | Decodes response into DTO/String | No |
| HTTP 400/415 | `FeignException` or custom error exception | No; fix request |
| HTTP 401/403 | Status-based exception | Do not retry identical token/permissions |
| HTTP 404 | Exception or value per `dismiss404`/policy | Not retried by default |
| HTTP 429/503 with `Retry-After` | Default decoder **may** produce `RetryableException` | Decided by `Retryer` and budget |
| HTTP 503 without `Retry-After` | Default decoder usually produces status exception | Do not assume `Retryer` is called |
| HTTP 500 | HTTP error | Not every 500 is transient |
| Connect/reset/timeout | `RetryableException`/transport error per Feign version | Weigh failure point and idempotency |
| Invalid TLS certificate | Transport/config error | Never retry identically |

### 6.1. Role of Retry-After

A server may return:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/problem+json

{"code":"PARTNER_BUSY"}
~~~

In many Feign versions, `ErrorDecoder.Default` recognizes a valid `Retry-After` header and constructs a `RetryableException`. Then:

- `Retryer.Default` may wait and retry within bounds.
- `Retryer.NEVER_RETRY` **does not retry** at the Feign layer.
- A custom `Retryer` decides according to its policy.

`Retry-After` can be **delta-seconds** or an **HTTP-date**, not always an integer. Check which formats your project's decoder version parses properly, and cap wait time against the total deadline. The presence of this header never proves a request is safe to retry.

### 6.2. Is a 503 Without Retry-After Retried?

**Not automatically.** `ErrorDecoder.Default` typically returns a regular `FeignException` without `RetryableException`, so `Retryer` never gets a chance to retry that response. To retry 503 regardless of headers, a custom decoder/response policy must **explicitly** mark it retryable, scoped strictly to eligible endpoints/methods.

Never convert all 4xx/5xx responses into `RetryableException` just to "be more resilient." Doing so can retry malformed JSON requests, expired credentials, or duplicate payments.

### 6.3. Custom ErrorDecoder for Business Errors

Example translating 404 into a dedicated exception while delegating other statuses:

~~~java
import feign.Response;
import feign.codec.ErrorDecoder;

public final class PartnerErrorDecoder implements ErrorDecoder {
    private final ErrorDecoder delegate = new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        if (response.status() == 404) {
            return new OrderNotFoundException(
                    "Partner could not find the order");
        }
        return delegate.decode(methodKey, response);
    }
}

final class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(String message) {
        super(message);
    }
}
~~~

This example avoids reading the error body to keep stream lifecycles simple. If a custom decoder needs error JSON, **read once**, bound size, preserve important statuses/headers, and close resources properly. Never read the body first and then pass the drained stream to `delegate`.

### 6.4. RetryableException Is a Technical Signal, Not a Business Decision

Even when an exception is marked retryable, it **does not know** how far the partner processed a POST. `Retryer` has no visibility into partner transaction state, and a timeout never proves the request failed server-side. Combine HTTP semantics, body replayability, idempotency, and deadlines into the policy.

## 7. Practical Retry Decision Table

| Operation / Outcome | Recommended Policy | Additional Conditions |
| --- | --- | --- |
| Idempotent GET/HEAD, connection reset | Bounded retry | Transient error, deadline remains |
| GET returning 429/503 | May retry | Decoder classification, `Retry-After`, backoff, quota |
| PUT replacing stable representation | May retry | Replayable body, ETag/concurrency contract |
| DELETE already deleted on first attempt | Contract-dependent | Idempotent in effect; retry may yield 404 |
| PATCH incrementing count by one | Usually no | Non-idempotent without deduplication |
| Order POST, timeout after upload | **Do not retry blindly** | Server-side idempotency key or status lookup |
| Payment POST with supported idempotency key | Controlled retry possible | Keep identical key/payload/scope, honor TTL and deadline |
| HTTP 400/415 | No | Fix serialization, method, `Content-Type` |
| HTTP 401/403 | Not identically | Fix credentials/permissions; cap refreshes |
| HTTP 404 | Usually no | May be a normal business outcome |
| HTTP 500 | Not by default | Classify transience per contract |
| TLS trust failure | No | Fix certificate config; never retry blindly |

**Idempotent** describes the **intended effect** of sending equivalent requests multiple times; it does not require identical HTTP status codes. **Repeatable body** only describes whether bytes can be re-emitted, not whether side effects are deduplicated.

## 8. Configuring a Dedicated Retryer in Spring Cloud OpenFeign

There are two main ways: a **bean via `@FeignClient(configuration=...)`** or **configuration properties**. Avoid declaring the same policy in multiple places without controlling precedence.

### 8.1. Per-Client Bean

~~~java
import feign.Retryer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Place outside global component scan so it does not apply globally.
@Configuration(proxyBeanMethods = false)
public class PartnerFeignConfiguration {

    @Bean
    Retryer partnerRetryer() {
        return new Retryer.Default(200, 1000, 3);
    }
}
~~~

Binding the configuration:

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "partnerOrders",
        url = "${partner.orders.base-url}",
        configuration = PartnerFeignConfiguration.class)
public interface PartnerOrdersClient {

    @GetMapping("/v1/orders/{id}")
    OrderView getById(@PathVariable("id") String id);
}
~~~

`PartnerFeignConfiguration` must **sit outside default component scanning** or be structured so only this client uses it. If `@Configuration` is globally component-scanned, the bean can leak into the parent context and affect other Feign clients.

### 8.2. Configuration Properties per Client Name

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          partnerOrders:
            connectTimeout: 2000
            readTimeout: 5000
            retryer: com.example.integration.PartnerRetryer
~~~

`partnerOrders` must match the **Feign client configuration key** (`name`/`contextId` per release train). The `Retryer` class needs an instantiable form: a no-arg constructor or a Spring-managed bean depending on your version's binding rules. When constructor-injecting dependencies, explicit `@Bean` configuration is clearer to manage.

**Do not assume from YAML alone that the client changed its `Retryer`.** If both beans and properties exist, or a different `contextId` applies, verify the effective configuration via integration tests.

### 8.3. Bean vs. Properties Precedence

In common Spring Cloud OpenFeign versions, **properties take precedence over bean configuration** by default when both define the same option. A flag exists:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        default-to-properties: false
~~~

This flag changes configuration precedence across **multiple Feign clients**. Never toggle it globally just to patch one bug without auditing every client and your Spring Cloud release train.

### 8.4. Want to Disable Retries Explicitly?

~~~java
@Bean
Retryer partnerRetryer() {
    return Retryer.NEVER_RETRY;
}
~~~

A clean organization splits read-only clients from write clients when retry policies differ sharply. A per-client `Retryer` does not magically know that `POST /payments` is riskier than `GET /health` if both share the same client.

## 9. Retryer.clone and Per-Invocation State

Feign `Retryer` has the core contract:

~~~java
public interface Retryer extends Cloneable {
    void continueOrPropagate(RetryableException e);
    Retryer clone();
}
~~~

Normally, Feign obtains a **cloned `Retryer` for each invocation**, preventing attempt counters from colliding across concurrent calls.

### 9.1. Simple Custom Retryer to Illustrate Lifecycle

~~~java
import feign.RetryableException;
import feign.Retryer;

public final class LimitedRetryer implements Retryer {
    private final int maxAttempts;
    private final long delayMillis;
    private int attempt = 1;

    public LimitedRetryer(int maxAttempts, long delayMillis) {
        if (maxAttempts < 1 || delayMillis < 0) {
            throw new IllegalArgumentException("Invalid retry config");
        }
        this.maxAttempts = maxAttempts;
        this.delayMillis = delayMillis;
    }

    @Override
    public void continueOrPropagate(RetryableException cause) {
        if (attempt >= maxAttempts) {
            throw cause;
        }
        attempt++;

        try {
            Thread.sleep(delayMillis);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw cause;
        }
    }

    @Override
    public Retryer clone() {
        // Each invocation gets a fresh counter.
        return new LimitedRetryer(maxAttempts, delayMillis);
    }
}
~~~

**This example is not a production retry policy:**

- Retries every `RetryableException` up to the cap without checking HTTP method or idempotency.
- Fixed delay; lacks exponential backoff, jitter, `Retry-After`, and total deadline.
- `Thread.sleep` **blocks the synchronous Feign thread**; concurrent retries can cause thread exhaustion.
- On interruption, the interrupt flag is restored and the exception propagated; callers must still abort workflows cleanly.
- Returning `this` from `clone()` with a mutable counter shares state across concurrent calls and corrupts attempt counts.

Using `Retryer.NEVER_RETRY` or `Retryer.Default` explicitly reduces custom code, yet **both still require testing against real endpoints and errors**.

### 9.2. Cloning Does Not Mean Deep-Copying Every Resource

Immutable parameters such as `maxAttempts`/`delayMillis` can be shared. Only **mutable per-call state** such as attempt counters must be isolated. Thread-safe metrics registries or loggers can be shared intentionally. If a custom retry policy tracks an idempotency key, bind it to the **logical operation context**, never generating a new key inside `clone()`.

## 10. Feign Timeouts and Total Deadlines

Typical Spring Cloud OpenFeign configuration:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          partnerOrders:
            connectTimeout: 2000
            readTimeout: 5000
~~~

`connectTimeout` and `readTimeout` in common setups are expressed in **milliseconds**. Always verify property bindings for your exact version.

| Duration Type | Effect | What It Does Not Mean |
| --- | --- | --- |
| Connect timeout | Bounds new connection establishment | Bounds total HTTP call |
| Read timeout | Bounds reading/waiting per HTTP transport | Bounds all retry attempts |
| Pool acquire timeout | Wait time for a pooled connection | Equivalent to TCP connect timeout |
| Retry backoff | Intentional pause between attempts | Network timeout |
| Total deadline | Budget covering business call, retries, and backoff | A single request timeout |

If each attempt has a 5-second read timeout, three attempts plus backoff **can exceed 15 seconds**. With an 8-second SLA, enforce a total deadline in the workflow-owning layer and ensure no new attempt starts after the budget expires.

Some blocking I/O does not abort immediately on thread interruption alone. Test your concrete connector/engine rather than claiming "timeout cancels every in-flight request instantaneously."

## 11. Retry-After, Backoff, and Jitter

A response may instruct the client to wait:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

or:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
~~~

`Retry-After` can be delta-seconds or an HTTP-date. Production policies must handle both if supported by the partner API, tolerate clock skew, enforce an upper bound, and **never sleep past the deadline**.

Exponential backoff commonly uses:

\[
d(n) = \min(d_{\max}, d_0 \times 2^{n-1})
\]

With `d0 = 200 ms`, base intervals are 200, 400, 800, 1600 ms until hitting the ceiling. **Jitter** prevents multiple instances from retrying simultaneously after a shared failure. Retry storms are real: adding attempts when upstream is overloaded worsens outages.

Do not assume `Retryer.Default` automatically provides full jitter, total deadlines, or handles all `Retry-After` formats. When strict rate-limit compliance is needed, verify your Feign version's exact behavior and enforce policies at the business/gateway layer if necessary.

## 12. Repeatable Body Is Not an Idempotent Operation

Suppose a client POSTs an order with a JSON body. Feign can re-encode the JSON on every attempt, yet **still cannot know whether the server succeeded**.

~~~mermaid
sequenceDiagram
    participant C as Feign client
    participant S as Partner server
    C->>S: POST /v1/payments, Idempotency-Key=K
    S->>S: Record transaction under K
    S--xC: Response lost
    Note over C: Timeout does not prove payment did not happen
    C->>S: Retry POST with same K (only if contract allows)
    S-->>C: Return result for K, no duplicate created
~~~

Distinguish four checks:

1. **Transient error?** Can retrying reasonably resolve the failure?
2. **Replayable body?** Can the encoder/stream emit the **exact bytes** again?
3. **Idempotent operation?** Does receiving a repeated request yield the same intended effect on the server?
4. **Budget left?** Do attempt caps, deadline, and downstream capacity allow it?

For POSTs with `Idempotency-Key`, retry only if the partner genuinely enforces key storage/deduplication with clear scope, TTL, and payload rules. **Never generate a fresh key on each attempt**; doing so turns a retry into a brand-new transaction.

### 12.1. Single-Use Entities and Streams

Multipart file uploads, live streams, or caller-supplied `InputStream`s may **not be rewindable**. One attempt draining the source can cause the next attempt to send a truncated or empty body. `Retryer` does not magically recreate consumed sources.

Verify:

- Whether the encoder buffers all bytes or streams, and heap impact on large uploads.
- Whether the source is stable and reopenable.
- Whether payload bytes vary across attempts (timestamps, boundaries, random nonces).
- Whether server-side hashes match across attempts when contracts require byte-for-byte identity.
- Whether the API supports resumable uploads or chunk-level integrity.

**Body repeatability is a technical property, not permission to retry.** A static file can upload identical bytes twice and still create two resources if idempotency is missing.

## 13. Multi-Layer Retries and True Cost

~~~mermaid
flowchart LR
    A["Service method"] --> B["Spring Retry/Resilience4j"]
    B --> C["Feign Retryer"]
    C --> D["HTTP transport"]
    D --> E["Load balancer / gateway"]
    E --> F["Upstream"]
~~~

This diagram shows **potential retry locations**; it does not mean all are active or ordered identically in every configuration.

Suppose Spring Retry allows 3 service invocations, and Feign `Retryer` allows up to 3 attempts each. Worst case produces **9 HTTP attempts** before counting any internal transport retries. When 100 clients hit 503 simultaneously, traffic multiplies while downstream is already overloaded.

**Recommended design:** assign one layer to **own the total attempt budget and deadline**, and configure other layers accordingly. For idempotent GETs, one centralized retry policy usually suffices. For payment POSTs, keep the policy in the layer capable of business reconciliation and idempotency key management.

### 13.1. Circuit Breakers Do Not Replace Retries

A circuit breaker stops calling an upstream when errors mount; retries add calls while upstream is failing. Both mechanisms require clear ordering and accounting. If a fallback returns a backup outcome after a POST timeout, **never assume the POST failed**; verify transaction state.

### 13.2. Redirects Can Replay Request Bodies

`307/308` redirects preserve method and body when followed; `301/302` may rewrite POST to GET depending on client policy. Feign `Retryer` and redirects are distinct, yet **both produce extra HTTP exchanges**. If a redirect changes origin:

- Never forward bearer tokens or cookies to untrusted hosts.
- Disallow policy-violating HTTPS→HTTP downgrades.
- Validate host, port, scheme, and allowlists against SSRF.
- Check body replayability, hop counts, and total deadlines.

## 14. Testing Retryer with MockWebServer

Unit tests looking only at `Retryer` prove nothing about real wire traffic. **MockWebServer** opens a loopback HTTP server, serves queued responses in order, and counts requests reaching the server. Examples use Feign core, JUnit 5, and `com.squareup.okhttp3:mockwebserver:4.12.0` (test scope).

### 14.1. Testing NEVER_RETRY: Stops After One 503

~~~java
import static org.junit.jupiter.api.Assertions.*;

import feign.Feign;
import feign.FeignException;
import feign.RequestLine;
import feign.Retryer;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class FeignNeverRetryTest {
    interface Probe {
        @RequestLine("GET /probe")
        String get();
    }

    @Test
    void neverRetrySendsOneRequest() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "0")
                    .setBody("busy"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok"));

            Probe api = Feign.builder()
                    .retryer(Retryer.NEVER_RETRY)
                    .target(Probe.class, server.url("/").toString());

            assertThrows(FeignException.class, api::get);
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

The test includes `Retry-After` to verify `NEVER_RETRY` even when the decoder marks the response retryable. Its conclusion applies only to the **Feign core layer** under that setup; Spring Cloud may add transport or resilience layers.

### 14.2. Testing Default Retryer When ErrorDecoder Emits RetryableException

~~~java
import static org.junit.jupiter.api.Assertions.*;

import feign.Feign;
import feign.RequestLine;
import feign.Retryer;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class FeignDefaultRetryTest {
    interface Probe {
        @RequestLine("GET /probe")
        String get();
    }

    @Test
    void retriesThenReturnsOk() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "0")
                    .setBody("temporarily unavailable"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok"));

            Probe api = Feign.builder()
                    .retryer(new Retryer.Default(20, 100, 2))
                    .target(Probe.class, server.url("/").toString());

            assertEquals("ok", api.get());
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Test precondition:** the active Feign core version must have `ErrorDecoder.Default` turn `Retry-After: 0` into a `RetryableException`. If the test behaves unexpectedly, check which decoder is installed and the Feign core dependency rather than raising retry counts to "fix" the test. Do not infer that a 503 **lacking `Retry-After`** will retry automatically either.

### 14.3. Testing Request Bodies and Idempotency

For POST:

- Use `RecordedRequest.getMethod()` to assert **POST** across all attempts.
- Compare `getBody().readByteArray()` or SHA-256 digests to verify identical payloads across attempts.
- Verify the `Idempotency-Key` header stays unchanged within the same operation.
- Simulate the server **receiving and recording the transaction before losing the response**; assert server business state, not just final status.
- Never retry arbitrary POSTs simply because a test server returned 503.

Socket reset, TLS handshake, and partial body tests require intentional server/proxy fault simulation; disconnects occurring **before the server records the request** mean `getRequestCount()` alone cannot confirm whether bytes reached the server.

## 15. Testing Spring Cloud OpenFeign Inside a Spring Context

Feign core tests do not verify that Spring Cloud registered `Retryer.NEVER_RETRY` or applied your override. Write an integration test using a **real `@FeignClient`**, pointing its base URL to MockWebServer and counting real requests.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import feign.FeignException;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(classes = OrdersApplication.class)
class SpringFeignDefaultRetryTest {
    private static final MockWebServer SERVER = startServer();

    @Autowired
    PartnerOrdersClient client;

    private static MockWebServer startServer() {
        MockWebServer server = new MockWebServer();
        try {
            server.start();
            return server;
        } catch (IOException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    @DynamicPropertySource
    static void partnerUrl(DynamicPropertyRegistry registry) {
        registry.add("partner.orders.base-url",
                () -> SERVER.url("/").toString());
    }

    @AfterAll
    static void shutdown() throws IOException {
        SERVER.shutdown();
    }

    @Test
    void defaultPolicyDoesNotRetryAtFeignLayer() {
        SERVER.enqueue(new MockResponse()
                .setResponseCode(503)
                .addHeader("Retry-After", "0")
                .setBody("busy"));

        SERVER.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"id\":\"A-42\",\"status\":\"PAID\"}"));

        assertThrows(FeignException.class,
                () -> client.getById("A-42"));
        assertEquals(1, SERVER.getRequestCount());
    }
}
~~~

**Precondition:** this test holds only if `partnerOrders` **has no custom `Retryer`**, is not wrapped in service-layer retries, and has no extra transport/load-balancer retries. If `PartnerFeignConfiguration` from Section 8 is attached to the same client, expecting **one** attempt is no longer valid. Separate test profiles/clients and verify effective configuration.

When multiple tests share a static server, request counts accumulate and queued responses can create ordering dependencies. Use per-test servers/contexts, path-based dispatchers, or clean isolation rules rather than relying on sequential test execution.

### 15.1. Required Test Matrix

| Scenario | Server / Error | What to Verify |
| --- | --- | --- |
| Spring default | 503 + `Retry-After` | One Feign attempt when `NEVER_RETRY` and no outer retry |
| Core default | `RetryableException` from decoder | Multiple attempts within limits |
| 400, 415 | Bad input | No retry |
| 401, 403 | Credentials/permissions | Not resent identically |
| 429/503 with `Retry-After` | Server-supplied wait | Does not exceed budget/deadline |
| 503 without `Retry-After` | Default decoder | Do not assume retry occurred |
| Socket reset | Connection drop | Classified as Feign/network exception |
| Timeout after POST body | Server commits then drops response | No duplicate side effects |
| Streaming body | One-shot stream | Never resends truncated or empty body |
| Multi-layer retry | Feign + Spring Retry | Total requests stay within cap |
| Pool pressure | Concurrent calls | No unbounded thread/connection blocking |
| Redirect 307/308 | Different path/origin | Method/body/auth obey policy |
| Deadline expired | Long backoff | No attempt sent after deadline |

### 15.2. Verifying Different Outcomes for the Same Error Code

The exact same 503 response with `Retry-After` can:

- Be retried by Feign core `Retryer.Default` and then succeed with 200.
- Throw immediately under Spring Cloud OpenFeign `Retryer.NEVER_RETRY`.
- Be caught by `@Retryable` at the service layer and invoke the Feign proxy again.
- Be retried by the underlying transport in a network phase invisible to `Retryer`'s attempt counter.

**Checking only the final 200/503 outcome is insufficient** to know how many requests were transmitted or whether side effects occurred.

## 16. Observability: Tracking Both Logical Calls and HTTP Attempts

| Signal | Source | Notes |
| --- | --- | --- |
| Feign client name | `partnerOrders` | Never use user-supplied names as metric tags |
| URI template | `/v1/orders/{id}` | Never log raw order IDs/emails/tokens |
| HTTP method | GET/POST/... | Classify retry policies per operation |
| Final status/exception | Feign proxy/caller | Does not reveal intermediate attempts |
| Actual attempts | Transport/gateway/server logs | Reconcile against `Retryer` metrics |
| Retry reason | `ErrorDecoder`/I/O/resilience layer | Record which layer triggered retry |
| Actual backoff | `Retryer`/retry policy | Compare against `Retry-After` and total deadline |
| Pool leased/pending | HTTP engine | Retry storms can saturate pools |
| Idempotency outcome | Server/business state | Never log sensitive keys |
| Correlation ID | Request-scoped context | Preserve per logical operation across retries |

Feign's `Logger.Level.FULL` logs headers and bodies, risking exposure of `Authorization`, tokens, cookies, or payment payloads. Never enable full production traffic logging without redaction and tight controls. For metrics, use normalized downstream/method/URI-template/status-class and error-kind tags to prevent cardinality explosions.

When a call succeeds on the third attempt, record **two distinct metrics**: logical operation success and physical HTTP attempt errors/successes. Merging them obscures upstream failure rates.

## 17. Common Misconceptions

**"Feign core and Spring Cloud OpenFeign share the same default retry behavior."** No. Spring Cloud OpenFeign normally registers `Retryer.NEVER_RETRY`, unlike core's default.

**"HTTP 503 is always handled by Retryer."** No. Feign must produce a `RetryableException`; 503 alone does not guarantee that.

**"Presence of Retry-After guarantees the request will be retried."** No. Decoder, retryer, and budget must all permit it.

**"NEVER_RETRY guarantees upstream receives at most one request."** Not strictly: transport, gateways, redirects, or outer service layers can emit additional exchanges.

**"A POST with a replayable JSON byte array is idempotent."** No. Replayability does not stop the server from creating two orders.

**"A timeout means the server never processed the request."** No. The response can be lost after side effects have committed.

**"maxAttempts=3 means three extra retries."** No in standard `Retryer.Default`: three is total attempts including the initial try.

**"A shared mutable Retryer is thread-safe."** No. `clone()` must isolate per-invocation state.

**"Any @Configuration Retryer class applies only to one Feign client."** No. Component scanning can expose the bean globally.

**"Properties and beans share identical precedence across all Spring Cloud versions."** Never assume; verify effective configuration.

**"readTimeout alone bounds total retry time."** No. Per-attempt times, backoff, connect waits, and pool waits accumulate.

**"Enabling retries in both Feign and Resilience4j is safer."** It multiplies attempts, causing retry storms and duplicate transactions.

**"Mocking exceptions suffices to test retries."** No. Verify actual request counts and bodies on a test HTTP server.

## 18. Implementation Checklist

- [ ] Verified Feign core/Spring Cloud/Boot/transport versions are compatible.
- [ ] Identified the **effective `Retryer`** for each named client.
- [ ] Verified which `ErrorDecoder` generates `RetryableException` for statuses/`Retry-After`.
- [ ] Specified which operations permit retries and which do not.
- [ ] Verified request bodies replay **identical bytes**.
- [ ] For side-effecting POST/PATCH calls, verified server-side idempotency or reconciliation.
- [ ] Defined `maxAttempts`, total deadline, and backoff/jitter.
- [ ] Configured connect, read, and pool acquire timeouts per transport.
- [ ] Prevented stacked retries from exceeding the overall budget.
- [ ] Verified custom `Retryer.clone()` isolates per-call state and handles interrupts.
- [ ] Prevented forwarding credentials/sensitive bodies to untrusted redirect targets.
- [ ] Measured actual server request counts, not just logical invocation counts.
- [ ] Tested 400/401/429/503, socket resets, partial uploads, and lost responses.
- [ ] Scrubbed tokens, PII, and transaction details from metrics and logs.

## 19. Comprehensive Exercise

You have two Feign clients: a GET client for order lookup and a POST client for payment capture.

1. Build a Feign core client with `Retryer.Default(200, 1000, 3)`. Use MockWebServer returning retryable errors then 200; count HTTP requests.
2. Switch to `Retryer.NEVER_RETRY` and verify request count drops to 1 under the test conditions.
3. Build a Spring Cloud OpenFeign `@FeignClient` without overrides, run an integration test with 503 + `Retry-After`, and verify the active policy.
4. Configure `Retryer.Default` solely for the GET client without letting `@Configuration` be globally scanned.
5. Implement a custom `LimitedRetryer` and prove attempt counters are isolated across two concurrent calls.
6. Test 429 and 503 with and without `Retry-After` alongside `ErrorDecoder`; explain why the same status yields different outcomes.
7. Simulate a payment POST committed by the server before dropping the response. Keep `NEVER_RETRY` if deduplication is absent; once idempotency is added, verify no duplicate transaction occurs.
8. Add `Retry-After`, backoff, and a total deadline; measure elapsed time and request counts, ensuring no sleeping past budget.
9. Enable Spring Retry at the service layer to observe stacked retries; then enforce single-layer ownership of the total budget.
10. Emit metrics for logical operations, physical attempts, statuses, errors, and upstreams; verify logs exclude sensitive bodies and tokens.

### Self-Check Questions

**1.** Where does the primary default difference lie?  
**Answer:** Feign core uses `Retryer.Default`, whereas standard Spring Cloud OpenFeign registers `Retryer.NEVER_RETRY`.

**2.** Does Feign `Retryer` receive every HTTP 503?  
**Answer:** No. A response reaches `Retryer` only when the error-decoding pipeline produces a `RetryableException`.

**3.** Does `Retryer.NEVER_RETRY` guarantee a single physical HTTP request?  
**Answer:** Not strictly. Other layers can still retry, follow redirects, or issue extra exchanges.

**4.** Why is `Retryer.clone()` necessary?  
**Answer:** So each invocation gets its own state (such as attempt counter), avoiding races across concurrent calls.

**5.** Does a `RetryableException` after a POST prove the server did not record the payment?  
**Answer:** No. The client can lose the response after the server commits the side effect.

**6.** Is Feign `readTimeout=5000` a 5-second total deadline across three attempts?  
**Answer:** No. Read timeout applies per read phase; attempts and backoff add up.

**7.** Why use MockWebServer to count requests?  
**Answer:** Because the final status does not reveal how many times the client retried; a test server records actual wire traffic.

**8.** What conditions are required before retrying an order-creation POST?  
**Answer:** Eligible failure, replayable body, server-enforced idempotency or reconciliation, and remaining attempt/deadline budget.

> **Key takeaway:** **Plain Feign** and **Spring Cloud OpenFeign** share the `Retryer`/`RetryableException` mechanism yet **differ in their default retryer**. Retrying is safe only when the failure and policy permit it, the body is replayable, **business semantics prevent duplicate side effects**, and all attempts fit within the deadline. Configure policies explicitly, test real wire traffic, and observe every retry layer.
