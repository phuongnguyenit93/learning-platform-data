# Circuit Breaker Integration, Fallbacks, and Fallback Limits

## 1. Context: One Failing Upstream Can Slow Down the Entire Application

An Order system uses Spring Cloud OpenFeign to call Catalog for product names, Inventory for stock checks, and Reservation to hold items. On a peak traffic day, Catalog begins returning `503 Service Unavailable` or responding very slowly. If every user request keeps calling Catalog directly, I/O-blocked threads pile up, pools saturate, retries amplify load, and a failure in an auxiliary service cascades into core functionality.

Two mechanisms typically address this problem:

1. **Circuit breaker:** monitors call outcomes and, once failures exceed a threshold, **stops allowing new requests to the troubled dependency** for a cooldown window.
2. **Fallback:** a contingency response when the origin result is unavailable—such as a clearly marked placeholder, a valid cached entry, or **throwing a meaningful error so business logic does not make wrong decisions**.

They serve different goals. A circuit breaker shields the system from a repeated fault source; a fallback expresses the **application decision** when source data is unavailable. A fallback does not heal the server, prove replacement data is accurate, or undo an HTTP transaction that already executed.

In the **Spring Cloud OpenFeign** chapter of module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, this lesson focuses on **circuit breaker integration, fallbacks, and fallback limits**, connected to reliable HTTP client design: URIs, headers, methods and responses, authentication, timeouts/retries, connection management, observability, and abnormal network testing.

Learning objectives:

- Understand `CLOSED`, `OPEN`, and `HALF_OPEN` states and how a circuit breaker gates upstream calls.
- Configure Spring Cloud OpenFeign with Spring Cloud CircuitBreaker/Resilience4j matching the project's version.
- Use `@FeignClient(fallback=...)` or `fallbackFactory=...`, understanding how cause visibility differs.
- Distinguish HTTP 404/429/503, I/O errors, timeouts, and breaker-open rejections instead of turning every failure into a "success" object.
- Design fallbacks carrying **degraded/fresh/verified** markers and know when to **fail closed**.
- Coordinate timeouts, retries, idempotency, connection pools, bulkheads, and business deadlines.
- Test both fallback logic and proof that an open breaker actually suppresses network requests.

> **Version scope:** examples use Spring Boot 3.x, modern Spring Cloud OpenFeign, Spring Cloud CircuitBreaker, and Resilience4j. APIs, breaker ID naming, and configuration conventions can vary across release trains; use a **Spring Cloud BOM compatible with Spring Boot** and check actual dependencies. Never copy legacy Hystrix snippets assuming they reflect current defaults.

## 2. Feign, Breaker, and Fallback Architecture

```mermaid
flowchart TD
    A["OrderService"] --> B["Integration adapter"]
    B --> C["Spring Cloud OpenFeign proxy"]
    C --> D["Circuit breaker"]
    D --> E{"Request permitted?"}
    E -->|CLOSED or permitted HALF_OPEN| F["Feign transport"]
    E -->|OPEN: rejected| G["fallback / fallbackFactory"]
    F --> H["Upstream service"]
    H --> I{"Outcome"}
    I -->|Success| J["Real DTO"]
    I -->|Error / timeout| G
    J --> K["Adapter maps to domain"]
    G --> K
```

This diagram is a conceptual model and does not imply every exception must be turned into a fallback value. **A fallback can throw an exception**, which is the right choice whenever no safe substitute data exists.

| Component | Primary Responsibility | What It Cannot Guarantee |
| --- | --- | --- |
| `@FeignClient` | Declares client name, methods, paths, request/response DTOs | Circuit breaker enabled by default |
| HTTP transport | DNS, TCP, TLS, proxies, pooling, request/response I/O | Knowing reservation rules |
| Circuit breaker | Tracks outcomes and rejects new requests per policy | Healing upstream or aborting all in-flight calls |
| Fallback | Returns intentionally degraded result or raises error | Data as accurate and fresh as origin |
| Retry | Decides whether to issue another attempt | Every POST being safe to resend |
| Bulkhead/rate limiter | Bounds concurrent work or call rate | Replacing timeouts or circuit breakers |
| Business adapter | Translates upstream data/errors into domain outcomes | Assuming a committed transaction rolled back |

**A Feign interface remains a network call**, even though calling it from Java resembles a local method. With standard synchronous OpenFeign, callers still wait on I/O, encounter connection resets, and catch exceptions.

## 3. Three Core Circuit Breaker States

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Enough samples and failures exceed threshold
    OPEN --> HALF_OPEN: Wait duration elapsed / trial permitted
    HALF_OPEN --> CLOSED: Probes meet recovery policy
    HALF_OPEN --> OPEN: Probes continue failing
```

### 3.1. CLOSED

The breaker **permits** calls to upstream and records outcomes. Depending on configuration, it tracks failure rate, slow call rate, minimum sample counts, and a sliding window.

For example, with `slidingWindowSize = 20`, `minimumNumberOfCalls = 10`, and `failureRateThreshold = 50`: thresholds are evaluated only after enough samples are recorded per Resilience4j rules. Never expect the first three failures to open the breaker if the policy still requires ten calls.

### 3.2. OPEN

The breaker **rejects new calls** instead of sending them to upstream. With Resilience4j, rejections manifest via `CallNotPermittedException` (or wrapped by the integration) and pass into the fallback layer.

**OPEN does not mean previously sent requests are cancelled.** A request admitted while `CLOSED` may still be waiting on a response. Nor can a breaker roll back operations already committed upstream.

### 3.3. HALF_OPEN

After the wait duration, the breaker can allow a **small number of trial calls** to assess recovery. If those probes meet the recovery threshold, it transitions back to `CLOSED`; if they fail, it returns to `OPEN`.

Elapsing the wait duration does not necessarily fire an automatic background HTTP probe when traffic is idle; transition timing depends on the implementation's state-transition configuration.

### 3.4. Special States

Resilience4j also supports `FORCED_OPEN`, `DISABLED`, or `METRICS_ONLY` depending on the API. These support operations and observability; dashboards and runbooks should handle more than just three states. Forcing `OPEN` requires a clear recovery procedure so a dependency is not left disabled unintentionally.

## 4. Breaker vs. Timeouts, Retries, Bulkheads, and Rate Limiters

| Mechanism | Question It Answers | Common Misconception |
| --- | --- | --- |
| Connect/read timeout | How long may one attempt wait on I/O? | Thinking `OPEN` replaces all timeouts |
| Circuit breaker | Should the next attempt reach this dependency? | Thinking `OPEN` cancels committed transactions |
| Fallback | Without an origin result, what should caller receive? | Thinking fallback always means success |
| Retry | Should another HTTP attempt be issued? | Thinking retries make POSTs idempotent |
| Bulkhead | How many operations may run concurrently? | Thinking a breaker caps threads/sockets from request #1 |
| Rate limiter | How many requests may be sent over time? | Thinking pool size equals QPS |
| Total deadline | How long can the workflow run including retries/queues? | Thinking one call's timeout bounds the whole flow |

Even with a well-tuned breaker, overly long Feign read timeouts can pin threads during the initial failures of an outage. A fallback calling three other services without timeouts can trigger **cascading failures**. Protect across layers with clear responsibilities.

## 5. Prerequisites to Enable Circuit Breakers for OpenFeign

Typically required:

1. Spring Cloud OpenFeign starter matching the release train.
2. Spring Cloud CircuitBreaker starter and implementation such as Resilience4j.
3. Enabling Feign circuit breaker integration via property.
4. Registering `fallback`/`fallbackFactory` as a matching Spring bean.
5. Configuring breaker instance names and policies, verified in tests since naming conventions can vary across versions.

Maven example without hardcoded versions (managed by compatible BOM):

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-openfeign</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-circuitbreaker-resilience4j</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

`spring-boot-starter-actuator` is optional for observability, not required for HTTP calls. Exporting Resilience4j/Micrometer metrics depends on active capabilities, registries, and configuration.

```yaml
spring:
  cloud:
    openfeign:
      circuitbreaker:
        enabled: true
```

**Having Resilience4j on the classpath does not prove Feign is wrapped by a breaker.** Verify the feature is enabled, the right interfaces are scanned, and fault tests invoke the fallback.

### 5.1. Registering Feign Interfaces in the Application

Spring must know which interfaces need proxies. Example:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = {
        CatalogReadClient.class,
        ReservationClient.class
})
public class OrderApplication {
    // SpringApplication.run(OrderApplication.class, args);
}
```

`CatalogReadClient` and `ReservationClient` are defined in the sections below. This snippet illustrates proxy registration; `CatalogFallbackFactory` and `ReservationFallbackFactory` must also be component-scanned or declared as beans. In multi-package/multi-module projects, define explicit scan scopes to avoid missing clients or duplicate registrations.

## 6. GET Feign Client with an Explicit Data Contract

Suppose Catalog returns product names for **optional display**. If Catalog temporarily fails, the UI can display a placeholder, provided that placeholder is never treated as verified data for pricing, inventory, or checkout decisions.

Illustrative upstream contract:

```http
GET /v1/products/SKU-42/summary HTTP/1.1
Host: catalog.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-42","title":"Bình nước 500 ml","verified":true}
```

Java:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "catalog-read",
        url = "${clients.catalog.base-url}",
        fallbackFactory = CatalogFallbackFactory.class)
public interface CatalogReadClient {

    @GetMapping("/v1/products/{sku}/summary")
    ProductSummary summary(@PathVariable("sku") String sku);
}

record ProductSummary(
        String sku,
        String title,
        boolean verified) {}
```

`ProductSummary` is a wire DTO **following this lesson's illustrative contract**. If an upstream does not publish a `verified` field, the adapter can map real responses into a `Verified` domain result while the fallback constructs a `Degraded` result. Never assume every successfully decoded response is automatically verified.

`@FeignClient(name=...)` identifies the client for configuration; `url` comes from the environment. When an explicit `url` is supplied, targets are usually resolved directly instead of through service-ID discovery/load balancing; to use discovery, verify client config and omit the explicit URL per architecture.

## 7. FallbackFactory: Knowing the Cause to Choose Behavior

`fallbackFactory` points to a bean implementing `FallbackFactory<CatalogReadClient>`. The factory receives `Throwable cause` and returns an implementation of the client interface for that fallback invocation:

```java
import feign.FeignException;
import org.springframework.cloud.openfeign.FallbackFactory;
import org.springframework.stereotype.Component;

@Component
public final class CatalogFallbackFactory
        implements FallbackFactory<CatalogReadClient> {

    @Override
    public CatalogReadClient create(Throwable cause) {
        return sku -> {
            // 401/403/404/400 usually are not transient service outages.
            if (cause instanceof FeignException httpError) {
                int status = httpError.status();
                if (status >= 400 && status < 500 && status != 429) {
                    throw new CatalogRequestRejectedException(
                            "Catalog HTTP " + status, cause);
                }
            }

            // Only for optional display content, never for checkout.
            return new ProductSummary(
                    sku,
                    "Product details temporarily unavailable",
                    false);
        };
    }
}

final class CatalogRequestRejectedException
        extends RuntimeException {
    CatalogRequestRejectedException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Important points:

- `cause` may be a `FeignException`, timeout, socket error, or breaker-open exception. **It may also be wrapped in another exception**; in production, inspect bounded cause chains rather than relying on a single `instanceof`.
- `404` may mean the SKU does not exist; the fallback above **does not invent a fake product** for it.
- `401/403` may indicate invalid tokens/permissions; never mask auth failures with placeholders assuming the dependency is merely slow.
- `429` is allowed to degrade **only for auxiliary product cards**, which does not permit unbounded retries.
- `verified=false` must be enforced by consumers/adapters as **unverified data**, not treated as decorative.
- The factory receives the cause but does not replace `ErrorDecoder`, timeouts, or retries.

If a method drives critical business decisions, **never copy-paste a placeholder-returning fallback** onto it.

## 8. How `fallback` and `fallbackFactory` Differ

| Criterion | `fallback = SomeClass.class` | `fallbackFactory = SomeFactory.class` |
| --- | --- | --- |
| Required bean | A Spring bean implementing the Feign interface | A bean implementing `FallbackFactory<T>` |
| Per-failure `Throwable` available? | Not passed directly to fallback methods | Yes, via `create(Throwable cause)` |
| Best suited for | Simple, uniform degraded responses | Distinguishing HTTP, network, and breaker-open failures |
| Risk | Tends to return the same default for every failure | Branching logic can grow complex and obscure errors |

Static fallback example:

```java
import org.springframework.stereotype.Component;

@Component
public final class CatalogStaticFallback
        implements CatalogReadClient {

    @Override
    public ProductSummary summary(String sku) {
        return new ProductSummary(
                sku, "Details temporarily unavailable", false);
    }
}
```

To use this, change `@FeignClient` to `fallback = CatalogStaticFallback.class` **instead of** `fallbackFactory = CatalogFallbackFactory.class`. Never attach both simultaneously expecting the framework to pick one.

The fallback class or factory must be a Spring-managed bean matching the exact interface. Defining a Java class alone is insufficient if component scanning or bean configuration misses it.

## 9. Fallbacks Trigger Not Only When the Breaker Is OPEN

There are at least three distinct moments:

1. Breaker `CLOSED`: request is sent, returns `503`/timeout → can trigger fallback.
2. Breaker `OPEN`: new request is rejected before dispatch → fallback runs without **the backend receiving that request**.
3. Breaker `HALF_OPEN`: a trial probe runs and fails → fallback can run while the breaker updates its state.

| Scenario | Can New Request Reach Backend? | Expected Result |
| --- | --- | --- |
| CLOSED + `200` | Yes | Real data |
| CLOSED + `503` | Yes | Degraded result or contract error |
| CLOSED + `404` | Yes | NotFound / contract error, no fake stock |
| OPEN + new call | Typically no | Fallback or explicit exception |
| HALF_OPEN + `200` probe | Yes | Real data; breaker records recovery |
| Bad token `401` | Yes | Auth error, not masked |
| POST commits then response lost | May have arrived | Outcome unknown; must reconcile |

**Seeing fallback data in the UI does not prove the breaker is OPEN.** It may still be `CLOSED` after an isolated failure; measure fallback counts and breaker state separately.

## 10. Configuring Feign Timeouts and Resilience4j

Example `application.yml` matching Feign client names:

```yaml
clients:
  catalog:
    base-url: https://catalog.example.com
  reservation:
    base-url: https://reservation.example.com

spring:
  cloud:
    openfeign:
      circuitbreaker:
        enabled: true
      client:
        config:
          catalog-read:
            connectTimeout: 1500
            readTimeout: 2500
          reservation-write:
            connectTimeout: 1500
            readTimeout: 3000
```

Feign `connectTimeout` and `readTimeout` here are in **milliseconds**. These are sample values; tune them from SLAs, DNS/TLS, proxies, retries, payload sizes, and real networks. `connectTimeout` does not cover DNS, TLS, upload/download, and business processing combined.

### 10.1. Breaker ID Naming Can Depend on Version

Spring Cloud OpenFeign follows conventions to derive breaker names from interface/method signatures; release train changes can affect generated names and property IDs. If a Resilience4j instance name mismatches, expected policies **will not apply to the Feign method**.

Example enforcing stable naming via `CircuitBreakerNameResolver`:

```java
import org.springframework.cloud.openfeign.CircuitBreakerNameResolver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FeignCircuitBreakerNaming {
    @Bean
    CircuitBreakerNameResolver circuitBreakerNameResolver() {
        return (feignClientName, target, method) ->
                feignClientName.replace('-', '_')
                        + "_" + method.getName();
    }
}
```

With `catalog-read` and method `summary`, the expected name is **`catalog_read_summary`**. If methods are overloaded or multiple clients/methods collide, this simple resolver **can collide**; production setups should use unique conventions (e.g., including signatures) and verify actual IDs in metrics/registries.

```yaml
resilience4j:
  circuitbreaker:
    instances:
      catalog_read_summary:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
```

Thresholds above are illustrative. Exact `OPEN` → `HALF_OPEN` transitions, slow-call counting, and failure rates depend on implementation policies; verify them rather than guessing.

## 11. Do Not Count Business Errors as Outages

Circuit breakers can be configured to record or ignore specific exceptions. If `404` for a missing SKU counts as an **upstream failure**, a burst of invalid SKU lookups can trip the breaker to `OPEN` even when the server is healthy.

| Error or HTTP Status | Typical Interpretation | Classification Guidance |
| --- | --- | --- |
| Connect/read timeout, connection reset | Network/transport failure | Usually count as failure if dependency-related |
| `500/502/503/504` | Application/gateway/upstream error | Usually count as failure; check contract and source |
| `429` | Quota/rate limit | Separate throttle/retry policy; not necessarily server down |
| Business `404` | SKU does not exist | Usually do not count as availability failure |
| `400` from bad request | Caller data/contract error | Do not count as outage |
| `401/403` | Auth/permissions | Alert on auth failure; do not quietly fall back |
| `200` with invalid JSON schema | Contract/decoder violation | May count as dependency failure per policy |
| Caller cancels request | Caller no longer needs data | Do not automatically blame upstream |

Resilience4j offers `recordExceptions`, `ignoreExceptions`, and result/exception predicates. **Having `ErrorDecoder` throw a custom exception does not automatically make the breaker ignore it**; configure recording rules to match.

### 11.1. ErrorDecoder for Classifying HTTP Errors

Feign `ErrorDecoder` maps response statuses into meaningful exceptions:

```java
import feign.Response;
import feign.codec.ErrorDecoder;

public final class CatalogErrorDecoder implements ErrorDecoder {
    private final ErrorDecoder delegate =
            new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        if (response.status() == 404) {
            return new CatalogNotFoundException(
                    "SKU does not exist per Catalog contract");
        }
        return delegate.decode(methodKey, response);
    }
}

final class CatalogNotFoundException
        extends RuntimeException {
    CatalogNotFoundException(String message) { super(message); }
}
```

Register the decoder in the configuration of the **intended Feign client**. Never let global component scanning accidentally replace `ErrorDecoder` across other Feign clients. If 404 represents a valid absent outcome, the adapter should map `CatalogNotFoundException` to NotFound while configuring the breaker **not to count it as an availability failure**.

## 12. "No Stock" Differs from "Unknown Stock"

An Inventory API returning `available = 0` is a **verified out-of-stock** result. An API timeout means **stock is unknown**; returning `0` from a fallback corrupts semantics.

```text
available = 0, verified=true
   => Checked, currently out of stock.

available = ?, source=FALLBACK
   => Could not check, MUST NOT infer zero.
```

| Domain Outcome | Meaning | Appropriate Usage |
| --- | --- | --- |
| `Available(5)` | Verified data available | Reservation rules may proceed |
| `OutOfStock` | Verified zero | Deny reservation |
| `NotFound` | SKU missing per contract | Report not found |
| `Unavailable` | No reliable result received | Report unverified; block commit |
| `Stale(snapshot, age)` | Cached data with provenance | Use only where explicitly allowed by policy |

**`Unavailable` is not `OutOfStock`.** For checkout pricing, balances, or authorization checks, returning a "safe default" value can itself violate the contract; verify what the domain genuinely allows.

### 12.1. Representing Degraded Outcomes with a Dedicated Type

```java
public sealed interface CatalogCard
        permits CatalogCard.Verified, CatalogCard.Degraded {

    record Verified(String sku, String title)
            implements CatalogCard {}

    record Degraded(String sku, String message)
            implements CatalogCard {}
}
```

The adapter converts `ProductSummary` into one of the two variants:

```java
public CatalogCard toCard(ProductSummary summary) {
    return summary.verified()
            ? new CatalogCard.Verified(
                    summary.sku(), summary.title())
            : new CatalogCard.Degraded(
                    summary.sku(), summary.title());
}
```

`toCard` is a method inside an adapter class, not a top-level Java function. Two variants ensure the UI **never confuses a placeholder with verified data**.

## 13. When Is a Fallback Appropriate?

| Task | Degradable? | Strategy |
| --- | --- | --- |
| Auxiliary product name/description | Yes, for display only | Placeholder with `verified=false` |
| Related product recommendations | Usually yes | Hide widget or return list flagged `degraded=true` |
| Non-realtime analytical reports | Conditionally | Cache with timestamp/TTL and stale marker |
| Stock check during order confirmation | Usually no | Return `Unavailable`; block commit |
| Checkout pricing | Contract-dependent, usually strict | Do not use stale prices unless permitted |
| Creating reservation | Cannot fake success | Return unknown state / reconcile |
| Payment | Cannot pretend recorded | Idempotency key, status lookup |
| Access/authorization check | Never fall back to allow | Fail closed or constrained policy |

**An empty list can also mask errors.** "No recommendations found" differs from "recommendation service failed"; if lists affect KPIs, auditing, or ordering logic, attach a `degraded` flag or dedicated result type.

## 14. Side Effects and Unknown Outcomes After POST

```mermaid
sequenceDiagram
    participant O as Order Service
    participant F as OpenFeign / breaker
    participant R as Reservation API
    O->>F: createReservation(command,key)
    F->>R: POST /v1/reservations
    R->>R: Persist reservation successfully
    Note over F,R: Connection drops before response reaches client
    F-->>O: Timeout / network failure / fallback
    Note over O: Uncertain whether reservation already exists
```

If a fallback returns `ReservationReceipt("SUCCESS")`, the client trusts an unverified transaction. If a fallback resends POST without preserving the idempotency key, it can create **two reservations**.

Therefore, for write operations:

1. Never return success without reliable confirmation.
2. Preserve the **same idempotency key** across attempts of the same logical operation **when upstream enforces it**.
3. Provide status lookup APIs, webhooks, or reconciliation to resolve unknown outcomes.
4. Separate 4xx HTTP responses from transport failures lacking status.
5. Cap total attempts and enforce a deadline; never retry endlessly inside fallbacks.

**An OPEN circuit breaker or client timeout cannot undo a side effect already committed on the server.**

## 15. Reservation Feign Client Example: Fallback Must Fail Closed

Defining a reservation API where write requests carry a business **idempotency key**:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
        name = "reservation-write",
        url = "${clients.reservation.base-url}",
        fallbackFactory = ReservationFallbackFactory.class)
public interface ReservationClient {

    @PostMapping("/v1/reservations")
    ReservationReceipt create(
            @RequestBody ReservationCommand command,
            @RequestHeader("Idempotency-Key") String operationKey);
}

record ReservationCommand(String sku, int quantity) {}
record ReservationReceipt(String reservationId, String state) {}
```

Never write a fallback returning `new ReservationReceipt("?", "SUCCESS")`. Instead, throw an exception signaling an **unknown outcome**:

```java
import feign.FeignException;
import org.springframework.cloud.openfeign.FallbackFactory;
import org.springframework.stereotype.Component;

@Component
public final class ReservationFallbackFactory
        implements FallbackFactory<ReservationClient> {

    @Override
    public ReservationClient create(Throwable cause) {
        return (command, operationKey) -> {
            // Specific 4xx HTTP response: handle per contract.
            if (cause instanceof FeignException httpError) {
                int status = httpError.status();
                if (status >= 400 && status < 500
                        && status != 429) {
                    throw new ReservationHttpOutcomeException(
                            "Reservation HTTP " + status, cause);
                }
            }
            // For network errors, 429, 5xx, breaker-open, etc.:
            // never assume the request never reached the server.
            throw new ReservationOutcomeUnknownException(
                    "Unable to verify reservation creation outcome",
                    cause);
        };
    }
}

final class ReservationHttpOutcomeException
        extends RuntimeException {
    ReservationHttpOutcomeException(
            String message, Throwable cause) {
        super(message, cause);
    }
}

final class ReservationOutcomeUnknownException
        extends RuntimeException {
    ReservationOutcomeUnknownException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

This illustrates **not fabricating receipts**, not a complete state machine. Statuses `400`, `401`, `403`, `404`, and `409` carry distinct contract semantics needing proper mappers. For `429` or `5xx`, some servers guarantee the request was not processed; without such a guarantee, the prudent policy is **checking status before retrying**. Moreover, `cause` may be wrapped; applications need consistent cause unwrapping.

**Idempotency note:** headers prevent duplicates only if upstream **actually implements and enforces them**. Keep `operationKey` constant across attempts of one logical operation; new operations use fresh keys per contract. Fallbacks must never invent a new key and replay the POST.

## 16. ErrorDecoder, Breaker Metrics, and HTTP Statuses

Feign uses `ErrorDecoder` to translate HTTP error statuses into exceptions. When a circuit breaker is enabled, exceptions emitted by the decoder can be recorded as failures and trigger fallback. This makes it easy for "HTTP 404 SKU missing" to be miscounted as an upstream outage.

```text
GET /v1/products/MISSING/summary
   -> HTTP 404
   -> Feign exception / ErrorDecoder
   -> CircuitBreaker records failure per policy
   -> fallbackFactory receives cause
   -> If placeholder returned for all errors:
      caller loses the real signal that SKU does not exist.
```

When defining policies:

- `404`: map to **NotFound** per contract, not data degradation.
- `401/403`: separate authentication/authorization; **never return fake success**.
- `400/422`: caller/validation error; fix the caller or contract mapping.
- `429`: rate limit requiring quota/throttling and `Retry-After`; do not assume server outage.
- `500/502/503/504`: service/gateway errors; record exact source and apply breaker/retry per contract.
- DNS/TCP/TLS failures: typically **have no HTTP status**; do not fill in `500`.

**A decoder returning a custom exception does not automatically exclude it from the breaker.** Configure `recordExceptions`, `ignoreExceptions`, or predicates in Resilience4j, and test against actual backend request counts.

### 16.1. When Returning Fallback Data Hides HTTP Status

If a Feign interface returns `ProductSummary`, callers will not see HTTP `503` once the factory returns a placeholder. That **does not mean upstream is healthy**. Retain visibility via:

1. Metrics on underlying HTTP error statuses and transport failures.
2. Metrics counting fallback invocations and outcomes.
3. Trace IDs correlating application calls and gateways.
4. Explicit `degraded`, `verified`, or `source` fields/variants for callers.
5. Retry hints such as `Retry-After` in the policy layer when needed, never mixed arbitrarily into success DTOs.

## 17. Coordinating Retries with Circuit Breakers

One logical request can generate multiple attempts when application code, Feign, gateways, and service meshes all retry.

```mermaid
flowchart LR
    A["1 logical request"] --> B["App retry x3"]
    B --> C["Gateway retry x2"]
    C --> D["Mesh retry x2"]
    D --> E["Up to 12 attempts hitting backend"]
```

These numbers illustrate multiplicative retries across layers. Actual counts depend on error conditions and per-layer policies. Never configure "infinite retries just to be sure," especially when a breaker is `OPEN`: immediate retries only hit breaker rejections without helping the backend recover.

**Retry principles:**

- Cap total attempts **across the entire logical operation**, not merely per client.
- Retry only when HTTP method and API contract allow; `GET` is far safer than side-effecting `POST`.
- Use jittered backoff to avoid synchronized client storms.
- Honor `Retry-After` for `429/503` within time budgets.
- Enforce a **total deadline** covering queues, network I/O, fallbacks, and backoff.
- Track retries at every hop; one Feign call does not always mean one backend attempt.
- Preserve idempotency keys across attempts of a single transaction when supported by the server.

### 17.1. Retry Defaults Differ from Feign Core

In common Spring Cloud OpenFeign lines, the framework registers `Retryer.NEVER_RETRY` by default, unlike Feign core's built-in retries for certain I/O errors. However, a project may have registered a custom `Retryer`, Spring Retry, or resilience wrapper; **never infer from the framework name whether retries are on or off**. Server tests must count actual received requests.

### 17.2. Ordering Between Retries and Breaker Matters

If retries run **inside** the breaker, one logical call may spend multiple attempts before the breaker observes an outcome. If retries run **outside**, each retry passes through the breaker independently. How wrappers compose in your active stack governs metrics and when the breaker opens. Verify both **retry counts** and **circuit states** instead of assuming a universal order across versions.

## 18. Timeouts, Deadlines, and Slow Fallbacks

A circuit breaker is not a timeout. An admitted Feign call can still stall on DNS, TLS, server processing, or body streaming. Overly generous read timeouts can tie up many threads **before the breaker collects enough samples to open**.

```text
Policy example:
  Feign connectTimeout = 1.5 seconds
  Feign readTimeout    = 2.5 seconds
  Circuit breaker      = opens on failure rate after min samples
  Order operation      = 4-second total deadline
```

Numbers are illustrative. Connect/read timeouts do not automatically enforce an **absolute deadline for the whole workflow**, and fallback execution itself must fit inside the total budget.

### 18.1. TimeLimiter Does Not Replace HTTP Timeouts

When using Resilience4j `TimeLimiter` via integration, cancellation/timeout behavior depends on synchronous vs. asynchronous execution, executors, and transport. **A wrapper timeout does not guarantee the socket closes immediately or the server stops work.** With synchronous OpenFeign, configure connect/read timeouts on the transport and test in realistic environments.

### 18.2. Fallbacks Must Not Trigger Cascading Failures

A fallback making three synchronous calls to rescue a failing API can overload the system during an incident. When a fallback uses a backup service or cache:

- Enforce dedicated timeouts and concurrency limits on the backup dependency.
- Never call back into the same `OPEN` upstream in a loop.
- Cap fallback steps and share the total deadline.
- Never mask a fallback failure with another fake success.
- Prefer local caches with TTLs and explicit stale policies for non-critical reads.

## 19. Cache Fallbacks: Stale Data Is Not Live Truth

A cache may supply product names/descriptions when Catalog is unavailable, provided you track **when the data was captured**, where it is permitted, and whether tenant/user isolation is preserved.

```json
{
  "sku": "SKU-42",
  "title": "Bình nước 500 ml",
  "cachedAt": "2026-12-10T10:00:00Z",
  "source": "CACHE",
  "verifiedNow": false
}
```

This payload is illustrative; cache entries must record **the actual time fetched/verified**, never setting `cachedAt=now()` on read.

| Question | Policy Decision Needed |
| --- | --- |
| Maximum age? | Per-endpoint TTL / stale window |
| Cache miss? | Return `Unavailable`, never invent data |
| Cache contains PII? | Keys must include tenant/auth scope |
| Contains prices/inventory? | Avoid stale data at checkout unless contract permits |
| When server recovers? | Refresh cleanly, bound load, verify fresh data |
| Corrupted/wrong-schema cache? | Never serve as valid fallback |
| Freshness indicators? | `source=CACHE`, `age`, `fresh=false`, or distinct type |

When no valid cache exists or policy forbids stale data, **fail closed** rather than returning illusory success.

## 20. Bulkheads and Rate Limiters: Protecting Resources Before the Breaker Opens

Before the breaker reaches its minimum sample count to `OPEN`, concurrent calls continue entering a slow dependency, potentially exhausting thread pools and connection pools.

```mermaid
flowchart TD
    A["Concurrent requests to Order API"] --> B["Bulkhead / concurrency limit"]
    B --> C["Circuit breaker"]
    C --> D["Feign transport with timeouts"]
    D --> E["Upstream"]
    A -.-> F["Rate limiter / quota policy"]
    F -.-> B
```

**Bulkheads** cap concurrent executions per group; **rate limiters** cap call rate over time. **Connection pools** bound and reuse sockets. **Circuit breakers** block calls once error/slow-call history hits policy thresholds. They complement each other without substituting for one another.

For example, if a partner allows 100 requests/second, a 20-connection pool does not enforce 100 requests/second. Likewise, an `OPEN` breaker does not immediately free already-running worker threads.

## 21. Granularity and Breaker Naming

Choosing one shared breaker or multiple granular breakers depends on **blast radius and criticality**:

| Scope | Benefit | Risk |
| --- | --- | --- |
| One breaker per Feign method | Separates read/write, SLAs, and error types | More instances and ID governance |
| One breaker per upstream | Easier dependency-level monitoring | One broken endpoint trips healthy endpoints |
| By business criticality | Isolates checkout from UI widgets | Requires crisp domain boundaries |
| Per dynamic tenant/ID | Fine-grained isolation | Huge cardinality, memory, and ops overhead |

**Never use bare method names if they can collide across clients.** A resolver like `catalog_read_summary` improves clarity, though overloaded methods require unique signatures/IDs verified in metrics.

For an interface mixing reference GETs and payment POSTs, a single fallback strategy is awkward: GET may degrade while POST must fail closed. Either split `CatalogReadClient` from `ReservationClient` or apply method-level policies carefully.

## 22. Observability: Measuring Both Root Failures and Fallbacks

If fallbacks cause Order API to return 200, dashboards tracking only Order's HTTP status make every dependency look healthy. Capture at least:

| Signal | Why Needed |
| --- | --- |
| Circuit state | Know `OPEN`/`CLOSED`/`HALF_OPEN` |
| Permitted/rejected call counts | Verify pre-transport blocking works |
| Failure rate / slow call rate | Understand why breakers transition |
| Fallback invocation count | Measure degraded traffic volume |
| Fallback outcome type | Placeholder, cache, exception/fail-closed |
| Feign HTTP status | Real `404`, `429`, `503`, `504` statuses |
| Transport exception class | DNS/TLS/connect timeout/read timeout/reset |
| Latency per attempt and operation | Catch timeouts or retries breaching SLAs |
| Retry attempt count | Spot retry amplification |
| Pool/bulkhead metrics | Spot resource saturation |

Spring Cloud, Resilience4j, Micrometer, and Actuator emit metrics when the right dependencies and capabilities are enabled. **Never assume a metric automatically appears just by adding an annotation**; verify exact metric names, tags, and registries in your release train.

### 22.1. Never Log Sensitive Data Inside fallbackFactory

Log only upstream name, normalized route, operation, error category, status if present, and trace ID. Never log:

- `Authorization`, `Cookie`, API keys, or `Proxy-Authorization`;
- Payment bodies, user payloads, or security secrets;
- Full URIs carrying query tokens or PII;
- Raw `FeignException.getMessage()` if it embeds unfiltered response bodies;
- An individual `ERROR` log for **every** rejected call during an outage, causing log flooding.

Use metrics for counts and sampled logs for representative errors. Never use random request IDs or SKUs as high-cardinality metric labels.

## 23. Business Adapters Must Enforce the Degraded Marker

Domain adapters must never pass `ProductSummary` blindly into checkout. A UI adapter can branch on `verified`:

```java
public final class CatalogCardAdapter {

    private final CatalogReadClient client;

    public CatalogCardAdapter(CatalogReadClient client) {
        this.client = client;
    }

    public CatalogCard getCard(String sku) {
        ProductSummary response = client.summary(sku);

        if (response == null || response.sku() == null
                || !sku.equals(response.sku())) {
            throw new IllegalStateException(
                    "Invalid catalog response");
        }

        if (response.verified()) {
            return new CatalogCard.Verified(
                    response.sku(), response.title());
        }
        return new CatalogCard.Degraded(
                sku, "Detailed information temporarily unavailable");
    }
}
```

`CatalogCard` is the two-variant sealed interface from Section 12. If `CatalogFallbackFactory` throws `CatalogRequestRejectedException` on a 4xx, the adapter **must not swallow it**; higher error handlers can map it to 404/401/403 or a dependency error per contract.

Specifically, **"received an object" does not mean "received authoritative data."** Write tests proving no consumer uses `CatalogCard.Degraded` to confirm prices, stock, or transactions.

## 24. Unit-Testing fallbackFactory Without an HTTP Server

Unit tests verify fallback logic **once invoked**, separate from whether Spring wiring enables the breaker.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class CatalogFallbackFactoryTest {
    @Test
    void returnsUnverifiedDataForOptionalRead() {
        CatalogReadClient fallback =
                new CatalogFallbackFactory().create(
                        new IOException("simulated network failure"));

        ProductSummary result = fallback.summary("SKU-42");

        assertEquals("SKU-42", result.sku());
        assertFalse(result.verified());
    }
}
```

Tests for write operations must **prove no fake success receipt can be emitted**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class ReservationFallbackFactoryTest {
    @Test
    void doesNotInventSuccessfulReservation() {
        ReservationClient fallback =
                new ReservationFallbackFactory().create(
                        new IOException("response lost"));

        assertThrows(
                ReservationOutcomeUnknownException.class,
                () -> fallback.create(
                        new ReservationCommand("SKU-42", 2),
                        "checkout-operation-42"));
    }
}
```

These tests verify factory behavior alone. **They do not prove** Spring Cloud CircuitBreaker wraps the Feign client, transitions to `OPEN`, or blocks outgoing HTTP requests.

## 25. Integration Testing: Proving the Circuit Breaker Actually Works

Use a real-socket HTTP test server (WireMock, MockWebServer, or equivalent) inside a Spring test context with Feign + CircuitBreaker enabled:

1. Enable `spring.cloud.openfeign.circuitbreaker.enabled=true` in the test.
2. Register `CatalogReadClient` and `CatalogFallbackFactory` as beans.
3. Point `clients.catalog.base-url` to the HTTP test server (never live internet endpoints).
4. Match the breaker instance ID **to your resolver** with small thresholds for deterministic tests.
5. Enqueue controlled `503` responses and verify the breaker transitions to `OPEN`.
6. Issue another call and assert the **fallback runs** while the **test server receives zero additional HTTP requests**.
7. Advance to `HALF_OPEN` via state/test clock, return `200`, and verify recovery per policy.
8. Verify `401/404` do not return placeholders when disallowed by contract.

Illustrative configuration scenario:

```text
Breaker instance: catalog_read_summary
Sliding window:   10
Minimum calls:     5
Failure threshold: 50%

Send enough 503 responses to cross threshold -> OPEN
Send new request:
    expect fallback verified=false
    expect backend request count does not increase
Allow breaker to try HALF_OPEN:
    server returns 200
    expect probe is permitted and metrics reflect outcome
```

**Never guess that three errors open the breaker:** check minimum calls, sliding window, exception predicates, and retries. Tests must **reset breaker state** or use isolated instance IDs so prior tests do not cause flaky failures.

### 25.1. Testing Timeouts and Network Faults Independently

A mock responder returning `503` **does not verify connect timeouts**. To test transport behavior:

- TCP connect fails to complete within limit or is refused;
- Server accepts connection then stalls response delivery;
- Server sends headers then drops mid-body;
- Gateway returns `504` before client timeout;
- POST commits side effects before response is lost;
- Proxy/LB closes a stale keep-alive socket;
- Invalid TLS certificate is rejected safely.

Record **actual requests received by the backend**, total attempts, and fallback outcomes. Never inspect a Java exception alone and assume the server never processed the call.

## 26. Fallback Policy Test Matrix

| Scenario | HTTP/Network Condition | Expected Outcome |
| --- | --- | --- |
| Catalog healthy | `200` valid JSON | Real data, `verified=true` |
| Catalog missing SKU | `404` | NotFound per contract, no fake product |
| Bad credentials | `401/403` | Auth failure reported, not masked by fallback |
| Quota exceeded | `429` + `Retry-After` | Appropriate throttling/retry; optional UI degrade only |
| Transient outage | `503` | Placeholder `verified=false` if policy allows |
| Gateway timeout | HTTP `504` | Distinguish gateway status from local timeout |
| `200` JSON schema error | Decoder/contract failure | Never treated as authoritative data |
| DNS/TLS error | No HTTP response | Classified as transport failure |
| Connection reset | I/O failure | Retry only when safe |
| Circuit OPEN | Call blocked before transport | Backend count stays flat; fallback/exception runs |
| HALF_OPEN probe succeeds | `200` | Breaker records recovery |
| Cache past TTL | Stale data beyond limit | Never served as fresh data |
| Fallback network dependency fails | Backup service down | No infinite retries; clear error reported |
| Reservation succeeds | `201` valid receipt | Real success recorded |
| Reservation committed, response lost | Transport failure | No fake success; lookup/reconcile |
| Retry without idempotency | POST resent | Test exposes duplicate-creation risk |
| 3 retry layers | Multiple backend attempts | Total attempts counted and capped |
| Peak traffic + slow upstream | Saturated pools/threads | Bulkhead/timeouts/breaker protect resources |

**Assert business correctness, not merely that a fallback ran.** For data degradation, assert flags/variants; for writes, assert no fake receipts; for `OPEN`, assert backend request count does not grow.

## 27. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Adding `fallback` automatically turns on circuit breaking." | Requires starter dependencies, enabled property, and bean wiring. |
| "Fallback runs only when the breaker is OPEN." | A failing call while `CLOSED` also invokes the fallback. |
| "OPEN breaker cancels all in-flight requests." | It mainly blocks new requests; in-flight calls have separate lifecycles. |
| "A circuit breaker is a timeout." | Independent connect/read timeouts and total deadlines are still required. |
| "Fallback returning a DTO means business success." | Data may be placeholder/stale; mark and enforce it. |
| "404 always proves the dependency is broken." | It can be a valid API NotFound outcome. |
| "429 means the server crashed." | It signals quota/rate limiting requiring dedicated policy. |
| "`fallbackFactory` retries automatically." | The factory chooses the fallback implementation; retrying is separate. |
| "`fallback` and `fallbackFactory` should be combined." | Choose one mechanism per client. |
| "Cached data is fresh enough for checkout." | Stale data usage depends on contract and operation criticality. |
| "POST timeout means the server did not commit." | Response may be lost after commit; outcome is unknown. |
| "Sending `Idempotency-Key` alone protects POSTs." | The server must actively enforce the idempotency contract. |
| "More retries always speed up recovery." | Retries can cause amplification and worsen overload. |
| "Once OPEN, bulkheads and rate limiters are unnecessary." | Each protects a different resource boundary. |
| "Order API returning 200 means all upstreams are healthy." | Fallbacks can mask outages; track separate dependency metrics. |
| "Any Resilience4j instance ID automatically matches Feign." | Names must match the resolver in your active version. |
| "Declarative Feign interface means non-blocking." | Standard Feign is synchronous; callers block waiting. |
| "Every exception should count as a breaker failure." | Classify 4xx, cancellations, contract errors, and network failures separately. |

## 28. Production Readiness Checklist

1. **Dependencies:** Are Spring Cloud OpenFeign, Spring Cloud CircuitBreaker, and Resilience4j aligned with the Spring Boot BOM?
2. **Activation:** Is `spring.cloud.openfeign.circuitbreaker.enabled` enabled in target environments and tested?
3. **Beans:** Are `@FeignClient`s scanned, and are fallback/factory beans typed properly without conflicts?
4. **Circuit naming:** Do Feign method breaker IDs match Resilience4j instances/metrics without overload collisions?
5. **Thresholds:** Are sliding window, minimum calls, failure/slow rates, `OPEN` wait, and `HALF_OPEN` probes sized from traffic?
6. **Error classification:** Are `404`, `401/403`, `429`, `503`, transport errors, and decoder errors mapped per contract?
7. **Safe fallbacks:** Do placeholders carry `verified/degraded/source` flags or domain variants, never supplying fake data to critical decisions?
8. **Write operations:** Do fallbacks avoid fake receipts, and are idempotency keys plus status reconciliation in place for unknown outcomes?
9. **Timeouts:** Are Feign connect/read timeouts, TLS/proxy/gateway timeouts, and operation deadlines consistent?
10. **Retries:** Are Feign `Retryer`, service retries, and gateway/mesh retries accounted for, with total attempts, backoff, and quotas bounded?
11. **Isolation:** Do bulkheads, rate limiters, connection pools, and thread budgets protect capacity before the breaker opens?
12. **Caching:** Are cache keys, TTLs, timestamps, tenant/auth scopes, and stale policies defined?
13. **Observability:** Are breaker state, rejected calls, fallback outcomes, statuses, transport failures, and retry/latency metrics recorded without PII?
14. **Testing:** Do unit tests cover fallbacks/fail-closed rules, and integration tests cover `OPEN`/`HALF_OPEN` plus backend request counts?
15. **Operations:** Are dashboards, alerts, runbooks, and state-recovery/manual-override procedures in place?

## 29. Summary

**Spring Cloud OpenFeign** models HTTP clients as interfaces. Combined with **Spring Cloud CircuitBreaker** and an engine like Resilience4j, calls can be monitored, gated when a dependency degrades, and routed to **`fallback`** or **`fallbackFactory`**. Circuit breakers curb **cascading failures**, yet never replace timeouts, retry policies, connection pools, bulkheads, or business deadlines.

**A fallback does not mean success.** For auxiliary product descriptions, a placeholder or cache marked `verified=false` can offer graceful degradation. For order-confirmation inventory, payments, reservations, and authorization checks, applications must **fail closed, preserve unknown state, and reconcile** instead of inventing successful outcomes.

For module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, a reliable HTTP client separates Feign interfaces, transports, resilience policies, and business adapters; distinguishes HTTP statuses from network errors; coordinates retries/timeouts/idempotency; monitors both root errors and fallback rates; and verifies actual backend request counts. Only when **business truth and full observability are preserved** does a fallback improve reliability instead of silently hiding outages.
