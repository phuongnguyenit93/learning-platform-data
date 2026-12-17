# Object Reuse Scope and Avoiding Runtime Configuration Mutation

In a service-integration system, `RestTemplate` is commonly used to call inventory, pricing, payment, or shipping partner APIs. A single service may issue hundreds of concurrent HTTP calls. Creating a new `RestTemplate` per request fragments configuration management; sharing one `RestTemplate` while mutating its interceptors, error handler, or request factory causes concurrent requests to observe **different, unpredictable configurations**.

This lesson belongs to the **Spring RestTemplate** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. It answers three questions: **when can a RestTemplate instance be reused**, **what must be configured before publishing to threads**, and **how do you vary per-request data without mutating global configuration**. Examples assume Spring Framework 6.1 / Spring Boot 3.3 on Java 21, referencing JDK `HttpClient` and Spring `RestClient`/`WebClient` where boundaries matter.

## 1. Key Engineering Conclusion: Share After Configuration, Never Reconfigure at Runtime

Under Spring Framework's usage model, `RestTemplate` is typically configured as a **shared component**. However, `RestTemplate`'s configuration is **not designed for concurrent mutation**. The sound pattern is:

1. Create `RestTemplate` and the HTTP transport/request factory.
2. Configure URI handlers, converters, interceptors, error handlers, timeouts, observability, and policies.
3. **Finish all configuration before allowing concurrent requests to use it.**
4. Reuse the configured instance across HTTP calls.
5. Pass per-request variations (URI, headers, tokens, payloads) in **per-request objects**, never by overwriting `RestTemplate` properties.

Do not misinterpret this as "every `RestTemplate` is always thread-safe under every configuration". Shared safety still depends on underlying pieces like `ClientHttpRequestFactory`, connection managers, converters, interceptors, and any application-written stateful components. An interceptor storing the previous request's token in an instance field introduces a race condition even if `RestTemplate` setters are never called.

### Distinguishing Three Kinds of State

| State Category | Examples | Appropriate Lifecycle | Mutable per Request? |
|---|---|---|---|
| **RestTemplate configuration** | request factory, URI template handler, message converters, interceptors, error handler | Initialized once before sharing | **No**—never mutate on shared instance during active requests |
| **Request data** | method, URI, query, `HttpHeaders`, bearer token, body, correlation ID | Created fresh per invocation | **Yes**, via dedicated new objects per request |
| **Transport resources** | connection pool, SSL/TLS, proxy, timeout settings, idle connections | Tied to bean/client or application context lifecycle | Managed centrally and thread-safely by transport; never hot-swap erratically |

Related but distinct goals:

- **Reusing `RestTemplate`:** sharing the client API facade and prepared configuration.
- **Reusing TCP/TLS connections:** managed by the request factory and underlying HTTP transport.
- **Reusing `HttpHeaders` or request bodies:** generally **avoid**, as data may differ per caller/tenant and be mutated.

A singleton `RestTemplate` **does not automatically imply connection pooling**. Conversely, multiple distinct `RestTemplate` instances can share **a single HTTP client/connection manager** if transport and security requirements allow.

## 2. Why Is a Shared RestTemplate Beneficial?

Suppose `OrderService` calls two APIs:

```text
GET  https://inventory.example.com/v1/stock?sku=ABC-123
POST https://payments.example.com/v1/payments
```

In a Spring Boot application, you can dedicate an HTTP adapter per partner. Instead of constructing `RestTemplate` inside every method, maintain **one configured instance per distinct policy group**:

```mermaid
flowchart TB
    A["OrderService"] --> B["InventoryGateway"]
    A --> C["PaymentGateway"]
    B --> D["Inventory RestTemplate<br/>fixed config"]
    C --> E["Payment RestTemplate<br/>fixed config"]
    D --> F["ClientHttpRequestFactory"]
    E --> G["ClientHttpRequestFactory"]
    F --> H["HTTP transport / pool"]
    G --> I["HTTP transport / pool"]
    H --> J["Inventory API"]
    I --> K["Payment API"]
```

Benefits gained:

- **Single point of configuration and testing** for URI handlers, common headers, auth, converters, and error policies.
- Uniform per-partner timeouts and connection pool management.
- Avoids re-creating interceptor/converter configurations on every call.
- Consistent attachment of standardized observability/logging.
- Clean isolation of differing policies: Inventory needs short deadlines; Payment needs idempotency, authentication, and reconciliation.

Never over-optimize by using **one global RestTemplate whose config gets mutated dynamically per host**. Partners with different TLS, proxy, timeout, credential, and quota policies warrant separate instances configured at startup. What matters is **deliberate configuration boundaries**, not minimizing object counts at all costs.

## 3. Operations to Avoid Once RestTemplate Is Shared

The following configuration APIs belong during initialization, **not while an instance serves concurrent multi-threaded requests**:

| Component | API Examples | Risk When Mutated at Runtime |
|---|---|---|
| HTTP transport | `setRequestFactory(...)` | Concurrent requests see mismatched transports, pools, TLS, or timeouts |
| Interceptors | `setInterceptors(...)`, mutating list from `getInterceptors()` | Race conditions, missing logs, duplicate headers, inconsistent auth |
| Message converters | `setMessageConverters(...)`, mutating list from `getMessageConverters()` | JSON/XML converters shift mid-flight; flaky serialization/deserialization errors |
| Error handler | `setErrorHandler(...)` | Identical `404`/`503` responses map to inconsistent exceptions |
| URI handling | `setUriTemplateHandler(...)` or default URI variables | URI encoding or base URL changes while requests are constructed |
| Observability | `setObservationRegistry(...)` and related conventions | Traces/metrics drop or diverge across calls |
| Custom components | Mutable fields inside interceptors, converters, or error handlers | State leaks across requests/tenants; breaks reentrancy |

**Warning:** setters aren't the only hazard. If `getMessageConverters()` returns a mutable list and code calls `add()` or `clear()` after sharing, that is still **runtime mutation**.

### Anti-Pattern Example: Swapping Interceptors to Send Per-User Tokens

```java
// DO NOT DO THIS: race condition example.
public String callWithToken(String token) {
    restTemplate.setInterceptors(
            java.util.List.of((request, body, execution) -> {
                request.getHeaders().setBearerAuth(token);
                return execution.execute(request, body);
            }));

    return restTemplate.getForObject(
            "https://inventory.example.com/v1/stock?sku=ABC-123",
            String.class);
}
```

Two requests A and B can interleave as follows:

```text
Thread A: setInterceptors(tokenA)
Thread B: setInterceptors(tokenB)
Thread A: starts HTTP call
                  ↓
          may execute with interceptor/tokenB
                  ↓
          Request A carries token B — tenant/user isolation breach
```

Beyond race conditions, continuously replacing interceptors wipes out logging, tracing, or other startup-configured interceptors. **Never use RestTemplate configuration to hold request context.**

### Anti-Pattern Example: Swapping Request Factory for Different Timeouts

```java
// DO NOT DO THIS on a shared RestTemplate.
restTemplate.setRequestFactory(factoryWithShortTimeout);
Stock stock = restTemplate.getForObject(uri, Stock.class);

// On another thread:
restTemplate.setRequestFactory(factoryWithLongTimeout);
```

Depending on thread scheduling, requests can run on the wrong policy's factory. If the old factory owns connection resources, hot-swapping without lifecycle management can leak or prematurely close active connections.

Instead, define **separate beans/clients per policy**, or supply per-request transport timeouts where the underlying API supports it and pool interactions are verified.

## 4. Spring Boot 3.3: Creating RestTemplate Beans Once at Startup

In Spring Boot 3.3, `RestTemplateBuilder` builds `RestTemplate` instances with Boot customizers applied. Boot typically **provides the builder rather than pre-declaring a single global `RestTemplate` bean**. Thus applications define the beans they need:

```java
import java.time.Duration;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration
public class InventoryHttpConfiguration {

    @Bean
    RestTemplate inventoryRestTemplate(RestTemplateBuilder builder) {
        return builder
                .setConnectTimeout(Duration.ofMillis(700))
                .setReadTimeout(Duration.ofSeconds(2))
                .build();
    }
}
```

Explanation:

- Spring invokes the `@Bean` method during application context initialization and manages its scope. **Singleton** is the default Spring bean scope.
- Timeout values here are illustrative; how the request factory/transport enforces `connectTimeout` and `readTimeout` depends on the classpath library. Never assume `readTimeout` bounds the entire body transfer or business workflow.
- Once the bean is initialized and in use, **never invoke configuration setters on `RestTemplate`**.
- To add interceptors, converters, or error handlers, wire them inside the factory method/builder or dependent beans before returning the bean.
- Avoid scattering ad-hoc `new RestTemplate()` creations when centralized timeout, observability, and policy governance are needed.

### Injecting the Right Client for Each Partner

When multiple `RestTemplate` beans exist, use `@Qualifier` to clarify boundaries:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Service
public class InventoryGateway {
    private final RestTemplate template;

    public InventoryGateway(
            @Qualifier("inventoryRestTemplate") RestTemplate template) {
        this.template = template;
    }

    // API methods reuse the same configured template.
}
```

A separate `paymentRestTemplate` bean can use different TLS, proxy, pool, or timeout policies. Never mutate one bean's properties per partner name on each call.

### Should You Use Prototype Scope to Avoid Races?

Usually **no**—creating a fresh `RestTemplate` per request is unnecessary. The real problem isn't "multiple threads using the same object", it is **mutating configuration while threads use that object**. If each prototype instance spins up its own transport, per-request instantiation explodes connection/client counts and complicates lifecycle cleanup. Prefer startup-configured singletons paired with isolated per-request data.

## 5. Varying Data per Request via HttpEntity and HttpHeaders

The safe approach creates **fresh URI, HttpHeaders, and HttpEntity objects per call**, keeping `RestTemplate`'s own configuration immutable during request handling.

Example where Inventory API requires caller-specific bearer tokens and SKUs:

```java
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.util.UriComponentsBuilder;
import org.springframework.beans.factory.annotation.Qualifier;

@Service
public class InventoryGateway {
    private final RestTemplate template;

    public InventoryGateway(
            @Qualifier("inventoryRestTemplate") RestTemplate template) {
        this.template = template;
    }

    public Stock getStock(String rawSku, String accessToken) {
        URI uri = UriComponentsBuilder
                .fromUriString("https://inventory.example.com")
                .path("/v1/stock")
                .queryParam("sku", "{sku}")
                .encode()
                .buildAndExpand(Map.of("sku", rawSku))
                .toUri();

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(accessToken);

        HttpEntity<Void> request = new HttpEntity<>(headers);
        ResponseEntity<Stock> response = template.exchange(
                uri, HttpMethod.GET, request, Stock.class);

        Stock body = response.getBody();
        if (body == null || body.sku() == null
                || body.available() == null
                || body.available() < 0) {
            throw new IllegalStateException(
                    "Inventory response violates contract");
        }
        return body;
    }

    public record Stock(String sku, Integer available) {}
}
```

In this snippet:

1. `template` is a **shared field whose configuration never mutates**.
2. `uri` is built fresh per SKU via URI builder to ensure accurate query encoding.
3. `headers` is a fresh object holding that specific call's `Authorization` and `Accept`.
4. `HttpEntity<Void>` represents a bodyless request; `GET` does not need `Content-Type`.
5. `exchange(...)` runs synchronously and returns `ResponseEntity<Stock>`.
6. `response.getBody()` may be `null`; the code validates the payload before returning.

**Never keep a static `HttpHeaders` and call `setBearerAuth` before each request.** Similarly, never share a mutable request entity across threads to swap tokens/SKUs. Authentication state belongs to the active call, not global `RestTemplate` config.

In the example, the base URL is fixed to focus on concurrency. In production, read base URLs from controlled configuration and validate destinations to mitigate SSRF.

### Body Data Also Belongs to Each Request

For `POST /payments`, every request gets its own DTO and headers:

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
headers.set("Idempotency-Key", idempotencyKey);
headers.setBearerAuth(accessToken);

HttpEntity<PaymentRequest> request =
        new HttpEntity<>(new PaymentRequest(orderId, amount), headers);

ResponseEntity<PaymentResponse> response = paymentTemplate.exchange(
        "https://payments.example.com/v1/payments",
        HttpMethod.POST,
        request,
        PaymentResponse.class);
```

Here `PaymentRequest`/`PaymentResponse` are application-defined DTOs. The example demonstrates per-request headers/bodies; it does not implement retries or server-side idempotency. On `POST` timeouts, resending with the same key is safe only when **the partner API guarantees idempotency by contract** or reconciliation exists.

## 6. Shared Interceptors: Stateless or Thread-Safe

A `ClientHttpRequestInterceptor` can be invoked concurrently whenever multiple requests share a `RestTemplate`. Therefore interceptors **must not store request context in shared mutable fields**.

### Interceptor Adding Fixed Headers and Request IDs

Example interceptor storing no state from prior requests:

```java
import java.io.IOException;
import java.util.UUID;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class RequestIdInterceptor
        implements ClientHttpRequestInterceptor {

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        if (!request.getHeaders().containsKey("X-Correlation-Id")) {
            request.getHeaders().set(
                    "X-Correlation-Id", UUID.randomUUID().toString());
        }
        return execution.execute(request, body);
    }
}
```

You do not need `synchronized` around the entire HTTP call just to run this interceptor. It allocates fresh per-call values without writing to shared fields.

Register the interceptor **when building the bean**:

```java
@Bean
RestTemplate inventoryRestTemplate(RestTemplateBuilder builder) {
    return builder
            .additionalInterceptors(new RequestIdInterceptor())
            .build();
}
```

Incoming requests may already carry an upstream correlation ID; the interceptor generates one only if absent. In traced systems, follow organizational context-propagation standards rather than minting disconnected IDs arbitrarily per hop.

### Auth Interceptors Must Match Token Scope

If an entire client uses **one service credential** managed by a thread-safe token provider, an interceptor can pull the current token from the provider per request. Yet if tokens belong to **individual calling users/tenants**, passing the header directly via `HttpEntity` as in Section 5 is far clearer.

Never write tokens into an interceptor field:

```java
// DO NOT DO THIS: field written by multiple requests.
private String currentBearerToken;

public void changeToken(String token) {
    currentBearerToken = token;
}
```

Even with `volatile`, the sequence "Thread A sets token, Thread B sets token, Thread A executes" still sends the wrong token. `volatile` ensures visibility—it **does not bind a token value to a specific request**.

### Logging Interceptors Must Also Be Safe

When logging requests/responses, use controlled metadata such as HTTP method, endpoint template, status, and duration. Never log raw `Authorization`, cookies, payment bodies, personal data, or tokens. An interceptor that reads the response body to log can exhaust the stream and break deserialization unless buffering/lifecycles are carefully managed; always weigh memory costs and cap body size if payload inspection is required.

## 7. Message Converters and ErrorHandler: Finalize at Initialization

`RestTemplate` maintains a `HttpMessageConverter` list to translate between HTTP bodies and Java objects, plus a `ResponseErrorHandler` governing error statuses. Both shape **the semantics of every call**, so freeze them before sharing the client.

### 7.1. Message Converters Govern JSON/XML and Charsets

Example configuring a custom converter at startup:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.web.client.RestTemplate;

public static void configureJsonBeforeUse(
        RestTemplate template,
        ObjectMapper mapper) {

    MappingJackson2HttpMessageConverter jsonConverter =
            new MappingJackson2HttpMessageConverter(mapper);

    // Illustrative: converter choice must match actual contract.
    template.getMessageConverters().add(0, jsonConverter);

    // Call ONLY during startup, BEFORE publishing template
    // to threads executing HTTP requests.
}
```

Inserting a converter as above can create a duplicate JSON converter if defaults already include Jackson. In production, manage the converter list deliberately (updating or replacing the target converter) to avoid redundant entries. Any `ObjectMapper` customizations must also be finalized at startup or kept immutable/thread-safe—never mutate global serializers/deserializers per request.

Once multiple threads share the converter list, code must never execute:

```java
// DO NOT DO THIS while shared template is active:
template.getMessageConverters().clear();
template.setMessageConverters(newConverters);
```

Doing so causes identical JSON responses to randomly succeed or fail with missing-converter errors or ordering bugs.

### 7.2. Error Handler Is a Shared Policy, Not a Per-Request Variable

By default, `RestTemplate` raises errors on matching HTTP statuses such as `4xx` and `5xx`. Different endpoints may interpret codes differently—e.g., `404` means "SKU missing" in Inventory, while `409` in Payments follows an idempotency contract.

**Never call `setErrorHandler(...)` before individual calls** to simulate method-specific policies. Better approaches:

- Keep a **consistent error handler** throwing exceptions with status and safe metadata; let individual adapters map errors per endpoint.
- For endpoints needing complete status/body control, use `RestTemplate.execute(...)` with a dedicated response extractor, managing response streams and decoding directly.
- Build **separate startup-configured RestTemplates** if status policies genuinely conflict and cannot be unified.

For example, a `503` error response from a gateway can arrive with `Content-Type: text/html`. Never force every error body through a JSON DTO parser and lose the HTTP status on parse failure. At the adapter layer, preserve status/headers and parse error bodies only when media type, size, and schema match.

## 8. RestTemplate and HTTP Connection Pools Have Separate Lifecycles

`RestTemplate` is a high-level synchronous API. Connection creation/reuse, TLS, proxies, connect timeouts, response timeouts, and pooling belong to **`ClientHttpRequestFactory`**. When using `HttpComponentsClientHttpRequestFactory` with Apache HttpClient 5 Classic, Apache manages the pool.

### 8.1. Singleton RestTemplate Does Not Mean One TCP Connection

One `RestTemplate` instance can execute many concurrent requests. The underlying transport can:

- Reuse HTTP/1.1 keep-alive connections where appropriate.
- Open multiple connections per route within pool bounds.
- Close broken, TTL-expired, or non-reusable connections.
- Queue requests waiting for a free connection when the pool is full.

Hence **never equate a singleton RestTemplate with "only one connection"**. The pool is a distinct resource with its own concurrency and lifecycle. Conversely, creating a new `RestTemplate` per call isn't "safer" if every instance shares a misused mutable transport.

### 8.2. Shared Apache HttpClient 5 Example in Spring Boot 3.3

The pattern below builds the pool and Apache client once, then wires a request factory referencing that client:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

@Configuration
public class PooledInventoryClientConfig {

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheHttpClient() {
        ConnectionConfig connection = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofMilliseconds(700))
                .build();

        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setDefaultConnectionConfig(connection)
                        .setMaxConnTotal(80)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig request = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
                .setResponseTimeout(Timeout.ofSeconds(2))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(request)
                .build();
    }

    @Bean
    RestTemplate inventoryRestTemplate(
            RestTemplateBuilder builder,
            CloseableHttpClient inventoryApacheHttpClient) {

        return builder
                .requestFactory(() ->
                        new HttpComponentsClientHttpRequestFactory(
                                inventoryApacheHttpClient))
                .build();
    }
}
```

This assumes compatible Apache HttpClient 5 and Spring Web dependencies are present. Timeouts and pool sizes are illustrative; benchmark under real load before deploying.

**Lifecycle ownership:** the `CloseableHttpClient` bean is closed when the Spring application context shuts down. Never close the transport inside an HTTP call method, as concurrent requests share it. If multiple `RestTemplate` instances reference the same client, ensure they share an appropriate scope/lifecycle so the client isn't closed while another template still uses it.

Clean lifecycle management requires clear ownership of the connection manager. Avoid spawning hidden pools, forgetting to close them, or creating one pool per tenant/request without clear operational justification.

### 8.3. Don't Confuse Timeout Layers

| Layer | Example | Role |
|---|---|---|
| RestTemplate + request factory | `HttpComponentsClientHttpRequestFactory` | Bridges Spring Web API to Apache HTTP transport |
| Apache connection manager | `ConnectionConfig.setConnectTimeout` | Bounds establishing new connections |
| Apache request policy | `RequestConfig.setConnectionRequestTimeout` | Bounds waiting for pool lease |
| Apache request policy | `RequestConfig.setResponseTimeout` | Bounds waiting for response |
| Application | Total business deadline | Encompasses all attempts, retries, backoff, parsing, and DB writes |

Configuring timeouts once at startup fits **the design scope of this lesson**. When endpoints need distinct timeouts, separate client configs, pass per-request Apache `RequestConfig` via proper transport hooks, or enforce SLAs in the adapter—never mutate a singleton RestTemplate's request factory at runtime.

## 9. Changing Requirements at Runtime: How to Reconfigure Safely

Legitimate runtime changes do arise:

- A service account's Bearer token expires and must refresh.
- An API endpoint migrates to a new hostname.
- Timeouts or pool bounds need tuning after load testing.
- An observability interceptor is added for updated tracing standards.
- TLS/mTLS certificates rotate.
- A partner integration toggles retries or a circuit breaker.

**Not every requirement is handled the same way.** Distinguish *dynamic data* from *transport configuration*:

| Requirement | Preferred Approach | Why |
|---|---|---|
| Token varying per request/user | Header on fresh `HttpEntity` per call | Prevents cross-thread token leakage |
| Periodic service token refresh | Thread-safe token provider; interceptor reads current token | Avoids mutating interceptor list at runtime |
| Per-request correlation ID | Fresh header or stateless interceptor | Avoids writing request IDs to shared fields |
| Endpoint host/version change | Controlled config; build new client config per lifecycle when needed | Avoids mutating URI handlers mid-flight |
| Pool/TLS/proxy/timeout change | Build new transport/client, shift traffic safely, close old after drain | Avoids races and killing in-flight connections |
| Converter/error policy change | Prepare new `RestTemplate` before publishing or restart/redeploy | Guarantees uniform behavior for active calls |

### When Hot-Swapping Configuration Is Unavoidable

Architecturally, **build a completely configured new client instance**, then route new requests to it via an explicit thread-safe publication mechanism. In-flight requests finish on the old instance/transport; close the old pool only after all active references drain. Never implement switching via a sequence of `setInterceptors`, `setRequestFactory`, and `setErrorHandler` calls on the same object.

Full hot-swapping spans lifecycle governance beyond `RestTemplate`: in-flight draining, rollback, metrics, TLS/secret rotation, and cancellation. For most applications, **rolling out updated configuration via controlled redeployment** is simpler and far less error-prone than custom hot-swap logic.

### ThreadLocal Is Not a Default Solution

An interceptor reading tokens from `ThreadLocal` works only when context propagation, cleanup, and threading models are strictly controlled. Across async boundaries, executor pools, or virtual threads, assuming an entire request runs on one thread often breaks. Prefer **explicitly passing tokens/request context** in request data or using tested framework security-context propagation.

## 10. Comparing RestTemplate, RestClient, WebClient, and JDK HttpClient

With Spring Framework 6.1 and Spring Boot 3.3, projects can choose among several HTTP clients:

| Client | Model | Core Sharing & Config Rule |
|---|---|---|
| **RestTemplate** | Synchronous, traditional Spring API | Finish configuring before sharing; never mutate setters/lists concurrently; transport must be thread-safe |
| **RestClient** | Synchronous, fluent API from Spring Framework 6.1 | Build one instance from a configured builder and reuse; supply dynamic data per request |
| **WebClient** | Reactive, returns `Mono`/`Flux` | Build from builder and reuse; configure connector/codecs/filters before sharing |
| **JDK HttpClient** | Synchronous `send` or asynchronous `sendAsync` | Build client once and reuse; per-call state goes into `HttpRequest`; connect timeout lives on client builder |

`RestTemplate` remains supported in Spring Framework 6.1 and is practical for **maintaining stable existing systems**. `RestClient` brings fluent syntax to new synchronous code; no urgent mass migration is needed merely because an app runs Spring 6.1. For reactive streams, `WebClient` fits better—though never switch to reactive solely to dodge bugs caused by mutating a singleton `RestTemplate`.

Common rule across all four: **configure the client explicitly once; keep request data per-call; give transports/pools deliberate lifecycles**.

## 11. Synchronous RestTemplate and Java 21 Virtual Threads

Java 21 introduces virtual threads, allowing many synchronous I/O-waiting tasks to run with lower thread overhead under suitable conditions. This **does not make concurrent mutation of RestTemplate configuration safe**.

Example with multiple virtual threads calling one shared `RestTemplate` bean:

```text
Virtual thread A -> Shared RestTemplate -> Request A
Virtual thread B -> Shared RestTemplate -> Request B
Virtual thread C -> Shared RestTemplate -> Request C
                        │
                        ▼
               HTTP transport / pool
                        │
                        ▼
               Quota-limited Partner API
```

If every thread merely calls `exchange(...)` with its own URI/headers and shared components are thread-safe, sharing works cleanly. Yet if one thread mutates `setInterceptors(...)` or the pool saturates, virtual threads solve neither the race condition nor upstream limits.

You still must enforce:

- Concurrency limits per service/route.
- Connection request timeout, connect timeout, and response timeout on an appropriate transport.
- Overall business deadline, distinguishing timeouts from HTTP statuses.
- Bounded retries and operation idempotency.
- Observability on pool stats, p95/p99 latency, JSON/HTTP errors, and concurrency.

Virtual threads are an **execution model for blocking tasks**, not a substitute for governing shared state.

## 12. Errors and Retries: Don't Obscure Them via Shared Config

A shared `RestTemplate` can serve multiple endpoints, while error mapping remains explicit at adapter boundaries.

| Situation | Initial Error Category | Action |
|---|---|---|
| `404` on Inventory API | HTTP error or not-found per contract | Never treat as network failure |
| `429` | HTTP rate limiting | Throttle, honor `Retry-After` if applicable |
| `503` | HTTP server unavailable | Bounded GET retry if deadline remains |
| TCP/TLS failure | Transport error (typically `ResourceAccessException`) | Inspect root cause; never disable TLS checks to "make it pass" |
| Connect/read timeout | Transport timeout per request factory | Never conclude side-effecting request failed |
| `200` with HTML instead of JSON | Media type / deserialization error | Report contract violation |
| JSON with `available=-1` | Business/schema validation error | Reject invalid payload |
| `POST /payments` timeout | Undetermined side-effect outcome | Retain idempotency key, reconcile; prevent double charge |

Never call `setErrorHandler(...)` to "temporarily ignore" a `404` for one endpoint, as it alters behavior across every caller sharing that client. Standardize the adapter's error model and map deliberately by method/endpoint.

Spring Boot can wire metrics/tracing depending on dependencies and builders used. Observation interceptors must be thread-safe, redact sensitive data, and preserve response bodies. **Never assume sharing RestTemplate automatically gives you retries, circuit breakers, or optimal connection pooling**; each capability must be designed and tested explicitly.

## 13. Testing Reuse and Catching Dynamic Configuration Bugs

Passing a sequential unit test does not prove "thread-safety". Test **concurrent requests hitting the same instance**, and verify configuration is never mutated at runtime.

### 13.1. Test Matrix

| Scenario | What to Confirm |
|---|---|
| One `RestTemplate`, 100 concurrent GETs | Results match each SKU; headers/bodies never cross between requests |
| Two callers with different tokens | Server receives each request's matching token |
| Distinct correlation IDs | Never overwritten by concurrent calls |
| One request times out while another succeeds | No global timeout/error-handler mutation between calls |
| Pool of 5 connections, 30 concurrent requests | Pool wait/concurrency caps work; zero connection leaks |
| `4xx`/`5xx` responses | Uniform error mapping across threads |
| Schema-invalid JSON responses | No bogus default business objects returned |
| Calls to two differently configured partners | Each adapter invokes its designated `RestTemplate`/transport |
| Concurrent service token refresh | Thread-safe token provider; no unprotected shared field writes |
| Rotating pool/endpoint while calls are in flight | In-flight calls aren't terminated prematurely; new client applies new config |
| Logging/tracing under load | No leaked bearer tokens; no scrambled request IDs |
| Runtime mutation of converters/error handlers | Architecture tests flag mutations outside startup |

### 13.2. Scenario to Catch Token Leakage

Set up a mock HTTP server exposing `/v1/whoami` that echoes back an identifier decoded from the received auth header (using test tokens only, never real tokens). Run interleaved concurrent calls:

```text
Thread A: token-A, request-01
Thread B: token-B, request-02
Thread A: token-A, request-03
Thread B: token-B, request-04
...
```

Under a sound design, every request builds its own `HttpHeaders` and the server always pairs the expected token with each request. Under the `setInterceptors(...)` anti-pattern, thread scheduling swaps tokens A and B and exposes the leak.

Use barriers/latches for controlled concurrency rather than relying solely on `Thread.sleep()`. In CI, repeat across multiple iterations or stress tests; a single clean pass **does not prove a concurrent design is race-free**.

### 13.3. Bind MockRestServiceServer Only on Dedicated Test Instances

Spring Test's `MockRestServiceServer` mocks requests/responses for `RestTemplate`. Binding a mock server can **replace the instance's request factory**. Therefore:

1. Construct a dedicated `RestTemplate` inside the test.
2. Bind `MockRestServiceServer` **before** test threads call the client.
3. Never bind a mock onto a singleton serving real calls or shared across concurrent tests.
4. Use a real socket-level mock HTTP server when verifying connection pools, TLS, timeouts, or transport concurrency.

In particular, in-memory JSON mocks never prove TCP connection reuse or pooling works properly.

### 13.4. Architecture Tests: Forbidding Post-Startup Mutation

Define a project rule: only designated configuration packages may invoke `setRequestFactory`, `setInterceptors`, `setErrorHandler`, `setMessageConverters`, or `setUriTemplateHandler`. Business adapters may call only HTTP operations like `exchange`, `getForEntity`, `postForEntity`, or `execute`.

Enforcement can combine code review, static analysis / architecture tests, and concurrency suites. Never wrap `RestTemplate` in `synchronized` to "patch" misplaced config mutations: that destroys concurrency without fixing per-request context isolation.

## 14. Comprehensive Scenario: Multi-Tenant System with Two Upstreams

A Spring Boot 3.3 application integrates:

- Inventory API: `GET /stock`; user/tenant-scoped token; fast requests.
- Payment API: `POST /payments`; service-account token; requires idempotency and reconciliation.
- Both must obey independent deadlines, retry policies, and observability.

**Poor design:**

```text
globalRestTemplate (singleton)
    ├── setRequestFactory(shortTimeout) when calling Inventory
    ├── setRequestFactory(longTimeout) when calling Payment
    ├── setInterceptors(tokenTenantA) when tenant A calls
    ├── setInterceptors(tokenTenantB) when tenant B calls
    └── setErrorHandler(...) swapped per endpoint
```

Outcomes include leaked tenant tokens, payment calls receiving wrong timeouts, vanished observability interceptors, and inconsistent HTTP status mapping.

**Sound design:**

```mermaid
flowchart TB
    A["InventoryGateway"] --> B["Inventory RestTemplate<br/>fixed config"]
    C["PaymentGateway"] --> D["Payment RestTemplate<br/>fixed config"]
    E["Request context A"] --> F["HttpEntity A<br/>token A, headers A"]
    G["Request context B"] --> H["HttpEntity B<br/>token B, headers B"]
    F --> A
    H --> A
    B --> I["Inventory pool / transport"]
    D --> J["Payment pool / transport"]
    K["Payment request DTO<br/>idempotency key"] --> C
```

Implementation steps:

1. Define two clearly named beans at startup, each backed by its own matching request factory/transport.
2. Finalize converters, interceptors, error handlers, timeouts, TLS, pools, and observability before exposing the beans.
3. `InventoryGateway` takes token and SKU from request context, creating dedicated `URI`, `HttpHeaders`, and `HttpEntity` per call.
4. `PaymentGateway` uses a dedicated credential provider and derives idempotency keys from **transaction intent**, never minting fresh keys on retries.
5. Never invoke `RestTemplate` config setters inside `getStock` or `createPayment`.
6. Enforce concurrency limits and overall deadlines; separate HTTP statuses from network/timeout and decoding errors.
7. When transport changes are needed, build a new client version and roll over safely so in-flight requests are undisturbed.
8. Write concurrency/integration tests measuring pool leases, timeouts, connection counts, token isolation, and trace correlation.

**Key takeaway:** immutable singleton configuration paired with isolated per-request data enables safe reuse without sacrificing caller isolation. Separating clients per partner also isolates security and operational blast radii.

## 15. Self-Check Questions

1. Why can `RestTemplate` be shared once configuration is fixed, yet becomes unsafe when interceptors/converters are mutated concurrently?
2. At which layer does the difference between reusing `RestTemplate` and reusing TCP connections live?
3. Why should you never call `setInterceptors(...)` with per-user bearer tokens?
4. How does passing dynamic tokens via `HttpEntity`/`HttpHeaders` eliminate that race condition?
5. When Inventory and Payment need different timeouts/TLS, should you continuously reconfigure one `RestTemplate` or create separate configured clients?
6. In Spring Boot 3.3, how do `RestTemplateBuilder` and `RestTemplate` beans differ in role?
7. Why can multiple threads invoke a stateless interceptor without storing a `currentToken` field?
8. Why is mutating the list returned by `getMessageConverters()` at runtime still dangerous even without calling a setter?
9. Does a singleton `RestTemplate` automatically guarantee optimal pooling? Who owns pool lifecycle?
10. When hot-swapping TLS/timeouts, why must old clients/connection managers remain alive for in-flight requests?
11. Why must `MockRestServiceServer` never be bound to a shared `RestTemplate` used by other threads?
12. When Inventory GET returns `404` and Payment POST times out, why can't both share one retry policy?
13. Do Java 21 virtual threads make mutating `RestTemplate` config across requests safe?
14. Can a sequential test detect token leakage between two tenants? How should concurrency tests be structured?
15. Which metrics prove client/pool reuse isn't causing resource bottlenecks?

**Key takeaway:** `RestTemplate` works effectively as **a fully configured, shared client**. What is unsafe is **mutating configuration on an active instance** or storing per-request data in shared components. Build beans and transports at startup, manage connection pool lifecycles separately, supply URI/headers/tokens/bodies via per-request objects, keep interceptors/converters/error handlers thread-safe, and use concurrency tests to catch state leakage. On Java 21 and Spring Boot 3.3, this preserves authentication, timeouts, error mapping, observability, and business safety under load.
