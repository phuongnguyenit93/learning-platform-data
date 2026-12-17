# Separating Integration Business Interfaces from Transport Configuration

## 1. Context: When Business Code Knows Too Much About HTTP

Suppose an Ordering system needs to check inventory before confirming an order. A quick implementation lets the business service directly construct `RestClient`, concatenate URLs, attach Bearer tokens, call `retrieve()`, catch `404`, and handle timeouts inside `placeOrder()`. That may work initially, yet when the upstream address changes, the authentication mechanism changes, or the stack switches from a synchronous to a reactive HTTP client, many business classes must change alongside it.

Example of a tightly coupled design:

```java
// Anti-pattern: business logic, endpoint, transport, and HTTP status mixed together.
public boolean canPlaceOrder(String sku) {
    RestClient client = RestClient.create(
            "https://inventory.example.com");
    StockDto stock = client.get()
            .uri("/v1/stocks/{sku}", sku)
            .retrieve()
            .body(StockDto.class);
    return stock != null && stock.available() > 0;
}
```

This snippet does not show who manages connection pooling, timeouts, authentication, or retries; on receiving `404`, it may throw an exception instead of returning a value, contradicting the expectation of "out of stock." Business logic also cannot be unit-tested cleanly if every invocation hits the network.

Spring provides **HTTP Interface** (*declarative HTTP client*) to define external APIs as an **annotated Java interface** and let Spring build an HTTP-calling proxy. However, for true separation, distinguish **two interfaces with different purposes**:

1. **Business port (domain/application port):** describes what capability the application needs, in domain business language.
2. **HTTP interface:** describes the upstream's HTTP communication contract: method, path, query, headers, request body, and response DTO.

A third layer is **transport**: HTTP client, proxy, TLS, timeouts, connection pool, codecs, authentication, and connection policies.

This lesson belongs to the **HTTP Interface** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, aimed at designing reliable HTTP clients for service integration: URIs, headers, methods, and responses; authentication; timeouts, retries, connection management; JDK HttpClient and Spring RestClient/WebClient practices; observability and abnormal network testing.

After this lesson, you will:

- Clearly distinguish **domain port**, **HTTP interface**, **adapter**, and **transport configuration**.
- Use `@HttpExchange`, `@GetExchange`, `@PostExchange`, and parameter annotations.
- Create HTTP proxies via `HttpServiceProxyFactory` with `RestClientAdapter` or `WebClientAdapter`.
- Design DTO, status, timeout, auth, and transport-error mapping without polluting the domain model.
- Swap transport, connection settings, or upstream APIs without editing business services.
- Test business logic via fake ports, HTTP interfaces via mock responses, and network transport via real servers.

> **Version Scope:** Examples focus on Spring Framework **6.1+**, Java **17+**, and Spring WebFlux/Reactor when using `WebClient`. Builder/adapter names and extension APIs can vary across Spring lines; verify the exact dependencies locked by your project. `@HttpExchange` and HTTP service proxies are not automatic features of every Java HTTP client.

## 2. Three Architectural Boundaries to See

```mermaid
flowchart LR
    A["OrderService\nbusiness logic"] --> P["StockGateway\napplication port"]
    P --> B["InventoryGatewayAdapter\ndomain / error mapping"]
    B --> I["InventoryHttpApi\n@HttpExchange contract"]
    I --> F["HttpServiceProxyFactory\nruntime proxy"]
    F --> T["RestClient / WebClient\nHTTP transport"]
    T --> X["DNS, TLS, proxy, gateway,\nInventory API"]
```

| Boundary | Dependencies That Belong | Should Not Contain |
| --- | --- | --- |
| **Application/domain port** | SKU, stock availability, domain objects, not-found cases | `RestClient`, `Mono` if domain is non-reactive, `HttpStatusCode`, URLs, headers |
| **Integration adapter** | Business port and HTTP interface; data/error translation rules | Creating a new HTTP client/connection pool on every call |
| **HTTP interface** | Method, URI template, query/path/header/body, upstream-contract response types | Order placement rules, TLS/connection pool lifecycle |
| **Proxy factory + transport** | How HTTP executes, timeouts, proxy, SSL, codecs, interceptors, observability | Domain rules like "insufficient SKU" or "order confirmation allowed" |

**The benefit goes beyond fewer lines of code.** This architecture lets you swap the connection mechanism while keeping the HTTP contract intact, or replace a provider's HTTP contract inside the adapter while keeping business services untouched.

### 2.1. Two kinds of interfaces, two kinds of stability

`StockGateway` belongs to the application and is named after what the system needs: "find stock availability for an SKU." `InventoryHttpApi` belongs to integration and mirrors the external API: "GET `/v1/stocks/{sku}`." If the upstream changes from JSON `{"available":3}` to a wrapper `{"data":...}`, only the adapter/HTTP DTO should be impacted, not every order-placement class.

**An HTTP interface does not automatically replace a domain port.** If `OrderService` depends directly on `InventoryHttpApi` and uses provider-shaped `StockWire` types, the application remains coupled to integration details even though it no longer calls `RestClient` manually.

## 3. What Is HTTP Interface in Spring?

An HTTP service interface is a Java interface annotated with **`@HttpExchange`** at the type or method level and method-specific annotations:

| Annotation | Role |
| --- | --- |
| `@HttpExchange` | Declares shared/per-method URL prefix, method, `accept`, or `contentType` |
| `@GetExchange` | HTTP GET to a specific path |
| `@PostExchange` | HTTP POST, usually with a request body |
| `@PutExchange` | HTTP PUT |
| `@PatchExchange` | HTTP PATCH |
| `@DeleteExchange` | HTTP DELETE |
| `@PathVariable` | Populates variables in the URI template |
| `@RequestParam` | Query/form parameters matching the contract and adapter |
| `@RequestHeader` | Request header or header values |
| `@RequestBody` | Request body processed by serializer |
| `@RequestPart` | Part of a multipart request per contract |

The library generates a runtime proxy executing the interface methods via an **HTTP client adapter** configured from `RestClient` or `WebClient`. From the caller's view, calling `httpApi.getStock("SKU-42")` looks like invoking a plain Java method, while underneath it remains a **network call that can be slow or fail**.

### 3.1. The interface is a contract, not where connections are created

```java
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.bind.annotation.PathVariable;

@HttpExchange(url = "/v1", accept = "application/json")
public interface InventoryHttpApi {

    @GetExchange("/stocks/{sku}")
    StockWire getStock(@PathVariable("sku") String sku);
}
```

`StockWire` is a DTO representing JSON returned by the external API; it will be defined shortly. This interface **contains no hostname, pool size, truststore, connect timeout, or fixed Bearer token**. Those belong to transport/adapter configuration.

If another API publishes the same path under a different base URL, one interface could be used to construct another proxy. However, **do not reuse one interface for two upstreams with different contracts merely because the paths look similar**; versioning and error semantics are also part of the contract.

## 4. Separating Domain Models from Wire DTOs

Suppose upstream returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "stock-42-v3"

{"sku":"SKU-42","available":7}
```

The HTTP DTO can simply be:

```java
// In package integration.inventory.http
public record StockWire(String sku, int available) {}
```

In the domain/application layer:

```java
// In package application.inventory
public record StockAvailability(String sku, int quantity) {
    public StockAvailability {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException(
                    "Stock quantity cannot be negative");
        }
    }
}
```

Separating types costs a few extra lines, yet solves real problems:

- Upstream can rename `available` to `inStockQuantity` while the domain keeps `quantity`.
- JSON may carry infrastructure fields irrelevant to business rules.
- Decoding/blank-field errors are caught at the **integration boundary**.
- Domain code avoids importing Spring HTTP packages just to represent stock status.
- When switching Inventory providers, the business port retains the application's contract.

**Do not infer that decoding JSON into a record means the data is valid.** A record can receive `available = -3` or `sku = null`; the adapter/domain must validate against contract and domain rules before exposing the result.

## 5. Defining a Transport-Independent Business Port

`StockGateway` should be named in application terminology:

```java
import java.util.Optional;

public interface StockGateway {
    Optional<StockAvailability> findBySku(String sku);
}
```

Why return `Optional`? In this example, the **business contract** specifies that a nonexistent SKU is an expected outcome represented by `Optional.empty()`. Not every API should map `404` to `Optional`; if `404` indicates a misconfigured route or a different upstream contract, handle it strictly per contract.

In the domain service:

```java
public final class OrderService {
    private final StockGateway stockGateway;

    public OrderService(StockGateway stockGateway) {
        this.stockGateway = stockGateway;
    }

    public boolean canReserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        return stockGateway.findBySku(sku)
                .map(stock -> stock.quantity() >= quantity)
                .orElse(false);
    }
}
```

`OrderService` knows nothing about `RestClient`, `WebClient`, HTTP paths, statuses, proxies, TLS, or tokens. It knows only the **required capability**. This boundary enables ultra-fast unit tests without opening TCP sockets.

### 5.1. Do not force the domain into reactive without an architectural decision

If the whole application layer is synchronous, keep the `Optional<StockAvailability>` port and implement it with `RestClient`. If the system is end-to-end reactive, a dedicated port with `Mono<...>` makes sense **if Reactor is an accepted architectural choice**; never accidentally leak `Mono` into the domain merely because `WebClient` is used underneath.

**Switching transport from blocking to reactive can change the programming model**, not just one line of config. Distinguish changing the **HTTP engine** from changing the **result types and threading model of the entire stack**.

## 6. Complete Example of an HTTP Interface Declaration

A hypothetical Inventory API supports both lookup and reservation:

```http
GET /v1/stocks/SKU-42 HTTP/1.1
Accept: application/json

POST /v1/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-842

{"sku":"SKU-42","quantity":2}
```

Interface definition:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

@HttpExchange(url = "/v1", accept = "application/json")
public interface InventoryHttpApi {

    @GetExchange("/stocks/{sku}")
    StockWire getStock(@PathVariable("sku") String sku);

    @PostExchange(
            url = "/reservations",
            contentType = "application/json")
    ResponseEntity<ReservationWire> reserve(
            @RequestBody ReservationWireRequest body,
            @RequestHeader("Idempotency-Key") String idempotencyKey);
}

record StockWire(String sku, int available) {}
record ReservationWireRequest(String sku, int quantity) {}
record ReservationWire(String reservationId, String status) {}
```

**Note:** These records are illustrative contract DTOs, not domain entities. `ResponseEntity<ReservationWire>` lets the adapter inspect status and headers such as `Location` on `201 Created`; 4xx/5xx HTTP errors can still raise exceptions according to client adapter policy.

There is no need to pass `RestClient` into `InventoryHttpApi`. The interface holds only annotations and data types. Spring builds the proxy implementation at application startup.

### 6.1. Path variable and query parameter

Paginated list endpoint example:

```java
import java.util.List;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;

// A method added inside the same @HttpExchange interface:
@GetExchange("/stocks")
List<StockWire> listStocks(
        @RequestParam("warehouse") String warehouse,
        @RequestParam("page") int page);
```

This is a **method snippet** intended inside an HTTP interface, not a standalone Java program. Spring resolvers handle queries and URI templates instead of manually concatenating `"?warehouse=" + input`. Even so, validate inputs and URL policies at the application boundary; never pass arbitrary user-supplied URLs/hosts to a credentialed client.

## 7. Creating a Synchronous Proxy with RestClientAdapter

For synchronous services, `RestClient` is a suitable transport. Spring builds the proxy through `HttpServiceProxyFactory`:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(jdkClient);
requestFactory.setReadTimeout(Duration.ofSeconds(4));

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(requestFactory)
        .build();

HttpServiceProxyFactory proxyFactory =
        HttpServiceProxyFactory.builderFor(
                RestClientAdapter.create(restClient))
                .build();

InventoryHttpApi inventoryApi =
        proxyFactory.createClient(InventoryHttpApi.class);

StockWire result = inventoryApi.getStock("SKU-42");
```

This illustrative snippet could issue a real network call if `getStock(...)` runs, though `example.com` is a sample hostname rather than a live service. Key takeaways:

1. **Base URL** resides in `RestClient`, rather than hardcoding the hostname in `@GetExchange`.
2. **Connect timeout, redirect policy, and request factory** live on the transport.
3. `HttpServiceProxyFactory` builds the interface implementation; the author avoids writing `retrieve()` boilerplate on every method.
4. `getStock(...)` is a **synchronous call** that can block the thread and throw HTTP/transport exceptions.
5. `JdkClientHttpRequestFactory` capabilities/configs vary by Spring version; the code sets timeouts on the factory per compatible Spring Framework 6.1+ APIs.
6. The interface does not create a connection pool: the **underlying HTTP client** owns connection reuse, DNS, TLS, and connection policies.

### 7.1. Configuring timeouts in the right scope

`connectTimeout` is not the deadline for the whole operation. Time can also be spent in DNS, proxy, TLS, waiting for a response, reading the body, retries, and business orchestration. If a system has an API gateway or service mesh, each hop has its own timeouts too.

**Do not "fix timeout errors" by changing `@GetExchange` or switching return types**; identify which hop timed out and adjust the corresponding transport/infrastructure configuration.

## 8. Separating Transport into Application Configuration

An application should create the HTTP client/proxy in one configuration location, not per business request. Spring Configuration example:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
public class InventoryHttpConfiguration {

    @Bean
    InventoryHttpApi inventoryHttpApi() {
        HttpClient jdk = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        JdkClientHttpRequestFactory transport =
                new JdkClientHttpRequestFactory(jdk);
        transport.setReadTimeout(Duration.ofSeconds(4));

        RestClient client = RestClient.builder()
                .baseUrl("https://inventory.example.com")
                .requestFactory(transport)
                .build();

        return HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(client))
                .build()
                .createClient(InventoryHttpApi.class);
    }

    @Bean
    StockGateway stockGateway(InventoryHttpApi httpApi) {
        return new InventoryGatewayAdapter(httpApi);
    }
}
```

For clarity, the URL and timeouts are shown inline. In real environments, place them in **managed and validated configuration** (e.g., per-environment properties) rather than hardcoding. Never let user HTTP inputs override host URLs that carry token access; allow only configured/trusted destinations.

`InventoryGatewayAdapter` will be defined in the next section. The `InventoryHttpApi` bean and transport should be **reused**; do not repeat `HttpServiceProxyFactory.builderFor(...)` for every business operation.

## 9. Adapter Mapping HTTP DTOs and HTTP Errors to the Domain Port

The HTTP interface expresses the upstream contract, while the adapter takes responsibility for **translating** that contract into application outcomes:

```java
import java.util.Optional;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class InventoryGatewayAdapter implements StockGateway {

    private final InventoryHttpApi httpApi;

    public InventoryGatewayAdapter(InventoryHttpApi httpApi) {
        this.httpApi = httpApi;
    }

    @Override
    public Optional<StockAvailability> findBySku(String sku) {
        try {
            StockWire wire = httpApi.getStock(sku);
            if (wire == null || wire.sku() == null
                    || wire.sku().isBlank() || wire.available() < 0) {
                throw new InventoryContractException(
                        "Upstream returned invalid Stock");
            }

            if (!sku.equals(wire.sku())) {
                throw new InventoryContractException(
                        "Response SKU does not match request SKU");
            }
            return Optional.of(
                    new StockAvailability(wire.sku(), wire.available()));

        } catch (HttpClientErrorException.NotFound notFound) {
            // Valid only when 404 means SKU does not exist per contract.
            return Optional.empty();

        } catch (RestClientResponseException httpError) {
            // 401/403/429/5xx do not turn into "out of stock".
            throw new InventoryDependencyException(
                    "Inventory HTTP " + httpError.getStatusCode().value(),
                    httpError);

        } catch (ResourceAccessException networkError) {
            throw new InventoryDependencyException(
                    "Failed to communicate with Inventory API", networkError);
        }
    }
}

class InventoryContractException extends RuntimeException {
    InventoryContractException(String message) { super(message); }
}

class InventoryDependencyException extends RuntimeException {
    InventoryDependencyException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The example relies on **`RestClient`'s default status-handling policy**; if a custom status handler is present, thrown exceptions may differ. Test against the real contract rather than assuming every 404 comes from the business API (a 404 due to a wrong gateway route is a different situation).

**Key points:**

- The port returns `Optional<StockAvailability>`, not `RestClientResponseException` or `ResponseEntity<StockWire>`.
- `404` may map to `Optional.empty()` **only when defined by the API**.
- `429`, `503`, and network errors are reported as **upstream unavailable/dependency failure**, never as out of stock.
- `200` with invalid JSON fields or mismatched SKU becomes a **contract error**.
- Never log `Authorization`, `Cookie`, or sensitive error bodies inside exceptions.

### 9.1. When upstream returns 204 or 202

If the API defines `204 No Content` as a valid result, the HTTP interface/adapter must explicitly represent **no body**; do not force `204` into `StockWire`. If the API returns `202 Accepted` for an async task, the adapter should return a result type such as `PendingReservation` and track the job per contract, never assuming inventory is already reserved.

**A single interface return type cannot replace status contracts.** If an endpoint has multiple complex response branches, choose `ResponseEntity<T>` or read the raw response in a suitable adapter/client and map to domain variants.

## 10. Receiving ResponseEntity When Status and Headers Are Needed

An HTTP interface can express that the caller needs HTTP metadata:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;

// Method placed inside InventoryHttpApi:
@GetExchange("/stocks/{sku}")
ResponseEntity<StockWire> getStockWithMetadata(
        @PathVariable("sku") String sku);
```

The adapter can use:

```java
ResponseEntity<StockWire> result =
        httpApi.getStockWithMetadata("SKU-42");

int status = result.getStatusCode().value();
String etag = result.getHeaders().getETag();
StockWire body = result.getBody();
```

These are two **illustrative code snippets**, not standalone runnable classes. `ResponseEntity` holds metadata for a normally processed response; **it does not disable default status handlers**. For 4xx/5xx, apply the client adapter's error policy.

Use `ResponseEntity` when metadata matters: `ETag` for caching/conditional requests, `Location` for `201 Created`, `Retry-After` for retry decisions, or `Content-Range` for range downloads. If business logic does not need them, do not pass HTTP response types through the domain just for debugging convenience.

## 11. Do Not Put Transport Details into Interface Annotations

The HTTP interface should hold the **contract**, not decisions specific to a deployment environment.

| Belongs to Contract (in HTTP Interface) | Belongs to Transport/Config (Outside Interface) |
| --- | --- |
| HTTP method: GET, POST, DELETE | Connect/read/response timeouts |
| Path `/v1/stocks/{sku}` | Environment-specific hostname/port for dev, staging, production |
| Query `warehouse=HCM`, `page=2` | Proxy host, proxy bypass, proxy authentication |
| `Accept: application/json`, request content type | TLS truststore, client certificate/mTLS, DNS |
| `Idempotency-Key` parameter if required by API | Connection pooling, idle eviction, socket tuning |
| Wire-contract JSON request/response types | Reactor Netty vs. JDK vs. Apache HttpClient 5 |
| `404`/`202`/`429` semantics per API docs | Thread/executor, logging, tracing, metrics |

**Caution:** some headers touch both the contract and infrastructure policies, such as Bearer `Authorization` or correlation IDs. The interface may declare a header parameter if callers must supply values per API; however, **credential generation/refresh mechanisms** belong in a lifecycle-managed provider/interceptor, never hardcoded in annotations.

Do not place a fixed backend address in `@HttpExchange(url="https://...")` if the goal is switching environments via config. Using relative paths and configuring base URL on the client cleanly separates environments.

## 12. Comparing RestClientAdapter and WebClientAdapter

`HttpServiceProxyFactory` can create proxies backed by multiple client adapters. Two common Spring options:

| Criterion | `RestClientAdapter` | `WebClientAdapter` |
| --- | --- | --- |
| Underlying HTTP client | Synchronous Spring `RestClient` | Reactive Spring `WebClient` |
| Natural return types | DTO, `ResponseEntity<T>`, sync types | `Mono<T>`, `Flux<T>`, and compatible reactive forms |
| Execution model | Caller may wait for HTTP I/O | Request executes upon publisher subscription |
| Backpressure/cancellation | No Reactive Streams return API | Reactive Streams, subscription cancellation, stream handling |
| Timeouts/connection pool | Per request factory: JDK, Apache, etc. | Per `ClientHttpConnector`, e.g., Reactor Netty |
| Appropriate use case | Synchronous MVC/application services | Non-blocking WebFlux pipelines, streaming |

**Do not swap `RestClientAdapter` for `WebClientAdapter` expecting an interface with synchronous return types to become non-blocking automatically.** Method shapes, thread models, and adapter capabilities must align; some return types are only supported by the matching adapter.

### 12.1. A separate reactive HTTP interface

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1", accept = "application/json")
public interface ReactiveInventoryHttpApi {

    @GetExchange("/stocks/{sku}")
    Mono<StockWire> getStock(@PathVariable("sku") String sku);
}
```

Creating the proxy with `WebClientAdapter`:

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

ReactiveInventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(WebClientAdapter.create(webClient))
        .build()
        .createClient(ReactiveInventoryHttpApi.class);

Mono<StockWire> result = api.getStock("SKU-42");
```

With typical WebClient publishers, **the HTTP call starts upon subscription**, not merely when creating the `result` variable. `Mono<StockWire>` is part of the reactive contract; do not call `block()` on the WebFlux event loop to force it back into synchronous execution.

### 12.2. A reactive port can be a separate choice

```java
public interface ReactiveStockGateway {
    Mono<StockAvailability> findBySku(String sku);
}
```

If the architecture is reactive from controller to repository, this port can fit well. For unit tests, use `StepVerifier` or a test publisher. If the domain is pure and should not depend on Reactor, use a different abstraction at the proper boundary. No single port style fits every application.

## 13. Configuring WebClient Transport for Production Systems

With `WebClient` and Reactor Netty, timeouts are configured on the **HTTP connector**, not in `@GetExchange`:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(4));

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

In real networks, also consider connection pools, TLS, idle timeouts, DNS, proxy CONNECT, service meshes, and overall deadlines. Reactor Netty's `responseTimeout` is not a business deadline covering chained calls or unbounded streams.

**Reactive does not mean free:** if an adapter runs unbounded `flatMap` fan-out, hundreds of HTTP requests still consume sockets, buffers, CPU, and upstream quota. Design concurrency limits, rate limits, and retry budgets at the application/connector level.

## 14. Configuring Apache HttpClient 5 Without Changing the HTTP Interface

If a synchronous application needs pooling and per-route connection limits, you can swap the request factory from JDK to Apache HttpClient 5 **without modifying `InventoryHttpApi`**:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(4))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apacheClient))
        .build();

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(client))
        .build()
        .createClient(InventoryHttpApi.class);
```

In this example, `HttpServiceProxyFactory`, `RestClientAdapter`, and `InventoryHttpApi` were explained in previous sections. Use Apache HttpClient 5.x compatible with Spring Framework 6.x and keep `org.apache.hc.client5...` imports; do not mix Apache HttpClient 4.x packages.

**The separation is unmistakable:** `@GetExchange` annotations, paths, return DTOs, and business-handling code **remain unchanged** when swapping the JDK request factory for Apache pooling transport.

`apacheClient` and `manager` resources must follow the application lifecycle (Spring bean/shutdown); do not close them after each method call. `maxConnTotal` limits total connections and `maxConnPerRoute` limits connections per route—not requests per second.

## 15. Auth and Correlation ID: Handling at the Right Boundary

An HTTP interface can accept `@RequestHeader("Authorization")`, yet business services should not have to **fetch Bearer tokens** just to check stock. A machine-to-machine policy can reside on the transport:

```java
import org.springframework.web.client.RestClient;

// tokenProvider is the service managing real credentials/refresh.
RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestInterceptor((request, body, execution) -> {
            String token = tokenProvider.currentServiceToken();
            request.getHeaders().setBearerAuth(token);
            return execution.execute(request, body);
        })
        .build();
```

`tokenProvider` is merely an injected dependency example, not a built-in Spring API. Real systems must clarify:

- Is the credential a **service token** or an **on-behalf-of-user token**?
- Does the token have expiry, refresh, thread-safety, and per-caller context?
- Are host/path on the allowlist permitted to receive credentials?
- Could redirects send credentials to another host?
- Are `Authorization` and `Proxy-Authorization` managed separately?

`X-Request-ID`, `traceparent`, or tracing headers should also be attached in a unified observability layer. Do not force every business method to pass a request ID string if tracing can manage context cleanly.

**Never hardcode Bearer tokens in annotations, store user tokens in mutable fields of singleton interceptors, or log credentials.**

## 16. Timeouts and Retries Do Not Live in @HttpExchange

A call to `httpApi.getStock("SKU-42")` can fail at multiple stages:

```mermaid
flowchart TD
    A["HTTP Interface proxy"] --> B["Transport / connection pool"]
    B --> C["DNS / TCP / TLS / proxy"]
    C --> D["API Gateway / service mesh"]
    D --> E["Inventory Service"]
    B -.-> F["Pool lease timeout"]
    C -.-> G["Connect / TLS failure"]
    D -.-> H["502 / 503 / 504"]
    E -.-> I["404 / 429 / 5xx or invalid body"]
```

| Error Seen at Adapter | Possible Origin | How to Classify |
| --- | --- | --- |
| `404 Not Found` | Service lacks SKU, or wrong route at gateway | Verify contract and source before mapping to `Optional` |
| `401` / `403` | Credential/permission issue at gateway or service | Do not turn into "out of stock"; inspect auth policy |
| `429` + `Retry-After` | API/gateway rate limit | Bound retries to budget, do not retry infinitely |
| `503 Service Unavailable` | Gateway, mesh, or upstream | Real HTTP response; check traces/health and retry eligibility |
| `504 Gateway Timeout` | Upstream timeout at gateway | Distinct from local connect/read timeout by default |
| DNS/TCP/TLS/connect timeout | Transport/network | No complete HTTP status |
| `200` + schema-invalid data | Decoder/contract/upstream data | Do not treat as business success |

**Interface annotations carry no information about whether an operation is "safe to retry."** Inventory-checking `GET` can retry per policy; side-effecting reservation `POST` must have an idempotency key, deadline, attempt limit, and reconciliation rules.

### 16.1. Multi-layer retries

If the application retries 3 times, the gateway retries 2 times, and the mesh retries 2 times per attempt, in the worst case up to **12 upstream attempts** can occur for one operation. This is an example of **retry amplification**. Do not implement retries solely in an interceptor while ignoring gateway/mesh retries. The business port knows whether an operation needs idempotency, while transport/retry policies must be coordinated across layers.

## 17. Idempotency of POST in HTTP Interfaces

Reservation POST example:

```java
@PostExchange(url = "/reservations", contentType = "application/json")
ResponseEntity<ReservationWire> reserve(
        @RequestBody ReservationWireRequest body,
        @RequestHeader("Idempotency-Key") String idempotencyKey);
```

Keeping `Idempotency-Key` as an **HTTP contract parameter** makes sense when upstream requires this header and the adapter manages a write operation's lifecycle. However:

1. Retries of the same logical operation must use the **same key**, per the server's contract.
2. A new operation must receive a fresh, properly scoped key.
3. This header only works if the **server enforces idempotency semantics**; there is no universal guarantee from the HTTP client.
4. A timeout or `Call.cancel()` does not prove the request never reached the server or caused no side effects.
5. When the outcome is unclear, a **reservation lookup API**, webhook, or reconciliation workflow may be needed instead of immediately resending.

Never place `UUID.randomUUID()` inside an HTTP interceptor invoked on **every attempt** if doing so causes the same transaction to lose its original idempotency key. The key should belong to the state of the **logical business operation**.

## 18. Preserving Generic Types and Metadata as APIs Evolve

An HTTP interface can declare responses as collections or generic wrappers:

```java
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.web.service.annotation.GetExchange;

// Methods placed inside an @HttpExchange interface:
@GetExchange("/stocks")
List<StockWire> listStocks();

@GetExchange("/stocks/page")
ResponseEntity<StockPageWire> getPage();

record StockPageWire(
        List<StockWire> items,
        String nextCursor) {}
```

The snippet above illustrates **method signatures + DTOs**; do not place `record` declarations directly between methods inside a Java interface in real projects unless intentionally defining nested types with exact structure. Typically, place DTOs as separate types in the integration package.

For responses shaped like `ApiEnvelope<List<StockWire>>`, the return type must express the full generic signature; Spring's converter needs that type metadata to decode accurately. Never use `List.class` and manually cast `LinkedHashMap` entries to `StockWire`.

**Pagination does not automatically become streaming.** `getPage()` fetches only one page; an adapter iterating cursors must issue new requests with page limits, timeouts, and stopping conditions per contract. An HTTP interface describes only **a single request/response**, not a multi-page workflow.

## 19. Testing the Domain with a Fake Port, No Network Needed

The primary benefit of layering is testing Ordering logic **independent of HTTP statuses**. Example:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderServiceTest {

    @Test
    void allowsOrderWhenStockIsEnough() {
        StockGateway fakeGateway = sku ->
                Optional.of(new StockAvailability(sku, 5));
        OrderService orderService = new OrderService(fakeGateway);

        assertTrue(orderService.canReserve("SKU-42", 2));
        assertFalse(orderService.canReserve("SKU-42", 6));
    }

    @Test
    void rejectsWhenSkuNotFound() {
        StockGateway fakeGateway = sku -> Optional.empty();
        OrderService orderService = new OrderService(fakeGateway);

        assertFalse(orderService.canReserve("MISSING", 1));
    }
}
```

This is a **domain/application unit test** needing no `RestClient`, proxy factory, tokens, HTTP test server, or network. Even if Inventory switches tomorrow from REST to gRPC or another provider, this test stays valid because `StockGateway`'s contract does not change.

**Do not use network tests as a substitute for business unit tests.** HTTP tests have higher cost and flakiness; pure unit tests keep domain error signals clear.

## 20. Testing the HTTP Interface with MockRestServiceServer

For synchronous `RestClientAdapter` proxies, Spring Test's `MockRestServiceServer` lets you verify that annotations produce the right **method, path, query/headers, and body**, and how JSON decodes:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class InventoryHttpApiTest {

    @Test
    void proxySendsGetToExpectedPathAndDecodesDto() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.com");

        MockRestServiceServer mockServer =
                MockRestServiceServer.bindTo(builder).build();

        InventoryHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(builder.build()))
                .build()
                .createClient(InventoryHttpApi.class);

        mockServer.expect(requestTo(
                        "https://inventory.example.com/v1/stocks/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-42\",\"available\":7}",
                        MediaType.APPLICATION_JSON));

        StockWire wire = api.getStock("SKU-42");

        assertEquals("SKU-42", wire.sku());
        assertEquals(7, wire.available());
        mockServer.verify();
    }
}
```

This example uses Spring Framework 6.1+ with Spring Test on the test classpath. `MockRestServiceServer` binds to `RestClient.Builder` **before creating the proxy**; thus the mock actually intercepts the requests executed by the interface proxy.

Other minimum checks:

- `@PathVariable` encodes SKUs with special characters properly;
- `@RequestParam` produces accurate queries without dropping values;
- `@RequestBody` sends the right `Content-Type`, JSON, and fields;
- `@RequestHeader("Idempotency-Key")` is not omitted on POST;
- `ResponseEntity` retains `Location`, `ETag`, and body per contract;
- `404`, `429`, and `503` enter the expected error branches.

**Limitation:** `MockRestServiceServer` primarily verifies requests/responses at the Spring layer. It **does not prove** connect timeouts, DNS, TLS, or connection pooling on real transport. Do not treat mock tests as proof that infrastructure is configured correctly.

## 21. Testing the Adapter: Mapping Errors Without Leaking HTTP into the Domain

To test `InventoryGatewayAdapter`, replace `InventoryHttpApi` with a fake:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class InventoryGatewayAdapterTest {

    @Test
    void mapsRemoteWireDtoToDomain() {
        InventoryHttpApi fakeApi = new InventoryHttpApi() {
            @Override
            public StockWire getStock(String sku) {
                return new StockWire(sku, 4);
            }

            @Override
            public org.springframework.http.ResponseEntity<ReservationWire>
                    reserve(ReservationWireRequest request, String key) {
                throw new UnsupportedOperationException();
            }
        };

        StockGateway gateway = new InventoryGatewayAdapter(fakeApi);
        Optional<StockAvailability> found =
                gateway.findBySku("SKU-42");

        assertTrue(found.isPresent());
        assertEquals(4, found.orElseThrow().quantity());
    }
}
```

If the real interface adds methods like `listStocks()` or `getStockWithMetadata()` as in the **illustrative extension snippets** above, the fake must implement them too; this test matches the baseline interface containing `getStock` and `reserve` defined in Section 6.

Adapter unit tests should also verify:

1. `200` with `wire == null` or `available < 0` → contract error.
2. `200` with a returned SKU differing from the requested SKU → contract error.
3. `404` per API contract → `Optional.empty()`.
4. `401/403/429/503` → classified dependency error, not returned as out of stock.
5. DNS/TLS/timeout → transport error properly wrapped.

You do not need to boot a Spring context for every adapter unit test; fakes/stubs keep tests fast. For HTTP exceptions, use a mock HTTP interface or combine with mock-server integration tests when verifying real Spring-thrown exceptions.

## 22. Testing Transport Separately with a Real HTTP Server and Failure Injection

To verify the network layer, use an HTTP test server/proxy with real sockets; MockWebServer, WireMock, or an equivalent test server matching project dependencies can be used.

| Scenario | Test Layer | What to Verify |
| --- | --- | --- |
| Domain independent of network | Fake `StockGateway` | Ordering rules work across stock states |
| HTTP annotation mapping | `MockRestServiceServer` | Method/path/query/header/body and generic DTOs are accurate |
| Adapter contract mapping | Fake `InventoryHttpApi` or mock responses | 404/429/503/invalid responses map to proper application errors |
| Connect timeout | Controlled test network/proxy | Cannot connect → transport error, no fake HTTP 500 |
| Response/read timeout | Server stays silent after accepting request | Timeout error per request factory |
| Truncated body | Server closes connection mid-body | Does not emit success DTO, resources reclaimed |
| Pool lease timeout | Small Apache pool, concurrent calls holding connections | Requests wait for lease and fail boundedly |
| Invalid TLS certificate | HTTPS test server with invalid trust setup | Safely rejected, hostname verification stays enabled |
| Gateway 504 | Proxy returns `504` before client deadline | Distinguish gateway-generated HTTP response from client timeout |
| POST processed then response lost | Server records side effect then resets | No automatic retry causing duplicate transaction, idempotency preserved |
| Swap JDK ↔ Apache transport | Same HTTP interface + contract tests | HTTP contract unchanged, only transport config changes |

**Do not check only the response status.** Under abnormal network errors, count the **actual requests reaching the backend**, attempt counts, closed/released connections, and when errors occur. A gateway retry can cause the upstream to receive multiple requests even though Java invoked the proxy method once.

## 23. Comparing Before and After Separating Interfaces

| Aspect | Business Calling RestClient Directly | Port + Adapter + HTTP Interface |
| --- | --- | --- |
| URIs and methods | Repeated across services | Centralized in HTTP interface |
| Timeouts/proxy/TLS | Scattered or recreated per client | Centralized in transport configuration |
| Data types | Upstream DTOs leak into domain | Mapper translates wire DTOs to domain types |
| HTTP 404/429/503 | Scattered `catch` blocks, easy to miss branches | Consistently classified in adapter |
| Business unit tests | Forced to mock HTTP client | Fake `StockGateway`, no network needed |
| HTTP contract tests | Tangled inside service tests | Dedicated proxy interface tests |
| Swapping HTTP stack | Edit many callers | Swap adapter/request factory when return model aligns |
| Swapping provider | Business service may need edits | Update HTTP interface, DTOs, and adapter |
| Trade-off | Fewer classes, hard to stay consistent at scale | Extra classes/types, requires clear boundary design |

**Not every application needs the same number of layers.** For a short script issuing a single GET, a simple `RestClient` may suffice. For an integration module with multiple APIs, auth, retries, timeouts, and tests, separation lowers change cost and correctness risk.

### 23.1. Migrating from direct RestTemplate/RestClient calls

A safe migration path:

1. **Identify existing contracts:** methods/paths/headers/bodies, status/error semantics, and timeouts.
2. **Define the domain port** with return/error types matching business needs.
3. **Move upstream DTOs to the integration package**, adding mappers/validators.
4. **Create the `@HttpExchange` interface** describing endpoints; build the proxy from existing transport.
5. **Wrap the proxy in an adapter** implementing the port, explicitly handling 404/429/503 and network errors.
6. **Refactor the domain service** to depend solely on the port.
7. **Write tests per layer:** fake port → mock HTTP interface → network tests; compare behavior before/after.
8. **Only then consider swapping transport** to JDK/Apache/WebClient, verifying timeouts, pooling, and observability step by step.

If migrating from `RestTemplate` to HTTP Interface, do not simultaneously rewrite the entire model to reactive without planning transactions, threading, tracing, and testing.

## 24. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Adding `@HttpExchange` makes the domain HTTP-independent." | Only when the domain depends on a **business port**, not on upstream interfaces/DTOs. |
| "HTTP interface replaces the connection pool." | The proxy calls via an HTTP client; pooling belongs to the request factory/connector. |
| "You can set connect timeout in `@GetExchange`." | Method annotations describe HTTP contracts; timeouts live in transport/operation policies. |
| "Swapping `RestClientAdapter` to `WebClientAdapter` never requires code edits." | Return types and sync/reactive models must match; boundaries usually need design updates. |
| "`Mono<T>` starts calling the network as soon as the variable is created." | Standard WebClient publishers require a subscription. |
| "`ResponseEntity<T>` always returns 404/500 as values." | Default status handlers may still throw exceptions before returning the entity. |
| "404 always means out of stock." | Could be a route/gateway error; map only per verified endpoint contract. |
| "200 and a parsed DTO mean valid business data." | Schema, fields, SKU, and domain rules still need validation. |
| "Putting a Bearer token in annotations is enough." | Refresh, scope, trust boundaries, redirect handling, and secret redaction are still needed. |
| "Retrying just means calling the proxy's Java method again." | Each call may issue a new HTTP request, causing duplicate side effects. |
| "`Idempotency-Key` protects every POST automatically." | Only effective if the target API truly supports it and the contract defines it properly. |
| "`MockRestServiceServer` proves TLS/pool timeouts are right." | It mainly verifies HTTP contracts; dedicated network tests are required. |
| "Changing the request factory changes business logic." | When layers are cleanly separated, only transport and network behavior are adjusted. |

## 25. Production Implementation Checklist

1. **Domain port:** Is there an interface in business language, free of URIs, Spring HTTP types, or provider JSON?
2. **HTTP interface:** Does it accurately describe methods, URI templates, queries/headers/bodies, and response types without hardcoding environments/credentials?
3. **DTO mapping:** Are data, JSON/schema versions, and Optional/NotFound/DependencyError mappings validated per contract?
4. **Factory:** Are `HttpServiceProxyFactory` and an appropriate `RestClient`/`WebClient` adapter initialized once per lifecycle?
5. **Transport:** Are request factory/connector, DNS, proxy, TLS, connection pool, and timeouts chosen properly for the environment?
6. **Timeout budget:** Are connect, pool lease, response/read timeouts, and overall workflow deadlines distinguished?
7. **Credentials:** Are per-caller/service tokens, refresh, redirect host trust, log redaction, and proxy auth governed by clear policies?
8. **Status/errors:** Are HTTP 401/403/404/429/503/504, transport failures, decode errors, and business errors distinguished?
9. **Retry/idempotency:** Are max attempts, backoff/jitter, `Retry-After`, and protection against duplicate POST side effects in place?
10. **Lifecycle/resources:** Are response bodies consumed/closed, and shared pools/clients closed only on shutdown?
11. **Observability:** Are trace/request IDs, per-attempt latency, error classes, and connection/pool metrics recorded without leaking sensitive data?
12. **Test coverage:** Are fake port, HTTP contract mock, and network fault tests in place, counting backend requests under retries/cancellations?

## 26. Summary

**Separating integration business interfaces from transport configuration** means placing each decision at its rightful boundary:

- **`StockGateway`** expresses the capability `OrderService` needs, without mentioning TCP, HTTP statuses, or tokens.
- **`InventoryGatewayAdapter`** translates upstream data and errors into domain-understood outcomes/errors.
- **`InventoryHttpApi`** with **`@HttpExchange`, `@GetExchange`, `@PostExchange`** declaratively describes the HTTP contract.
- **`HttpServiceProxyFactory`** and **`RestClientAdapter`/`WebClientAdapter`** build the request-executing implementation.
- **Transport configuration** owns base URLs, proxies, TLS, timeouts, connection pools, appropriate retry/resilience policies, and network observability.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, a reliable HTTP client is not just "calling a URL successfully." It must allow testing request/response contracts, swapping transports without corrupting business logic, safeguarding credentials and idempotency, classifying errors accurately, bounding timeouts/retries, and testing hard-to-reproduce network failures. When domain ports, HTTP interfaces, and transport are cleanly separated, the system can evolve without turning infrastructure changes into sweeping edits across business logic.
