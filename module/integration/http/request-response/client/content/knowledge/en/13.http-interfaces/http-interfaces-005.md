# RestClientAdapter, WebClientAdapter, and Version Capability Checks

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the goal is not only sending the right method, URI, headers, and body; you must also choose the right HTTP engine, handle authentication, classify responses/errors, configure timeouts, retries, connection management, and test abnormal network states. **Spring HTTP Interface** lets you describe a service invocation contract via a Java interface annotated with `@HttpExchange`, then create a client proxy via `HttpServiceProxyFactory`. Two commonly used adapters are **`RestClientAdapter`** (synchronous) and **`WebClientAdapter`** (reactive).

A point requiring special attention is **capabilities by Spring Framework version**. `@HttpExchange` appeared before `RestClientAdapter`; the underlying factory methods and adapter interfaces also changed across Spring 6.0, 6.1, 6.2, and subsequent lines. Code found on blogs does not necessarily compile against your project's actual dependencies.

This lesson belongs to the **HTTP Interface** chapter, uses Java 17+, and specifically presents **patterns for Spring Framework 6.1–6.2** along with migration paths from **6.0**. URLs such as `https://api.partner.example` are examples only. When using Spring Framework 7.x, check the Javadoc of the exact **locked version** in your build and run compatibility tests rather than assuming all APIs are immutable.

## 1. Learning Objectives

After this lesson, you can:

1. Understand the flow `@GetExchange`/`@PostExchange` → `HttpServiceProxyFactory` → adapter → real HTTP client.
2. Distinguish `RestClientAdapter` (backed by synchronous `RestClient`) from `WebClientAdapter` (backed by reactive `WebClient`), along with return type constraints.
3. Build a Java HTTP Interface and create a proxy with `HttpServiceProxyFactory.builderFor(...)` on Spring 6.1+.
4. Recognize why Spring 6.0 snippets like `WebClientAdapter.forClient(...)` or `HttpServiceProxyFactory.builder(adapter)` may be wrong or deprecated on 6.2+.
5. Verify the **actual Spring Framework version**, packages, overloads, and whether reactive types are supported by the adapter.
6. Understand that interface annotations **do not automatically configure** timeouts, retries, redirects, TLS, authentication, or connection pooling.
7. Write unit/integration tests for both adapters: method/path/headers/JSON, HTTP 4xx/5xx, timeouts, and response lifecycles.
8. Design upgrades/migrations with compile-tests and network-tests, avoiding `NoSuchMethodError`, adapter type errors, or duplicate write errors.

## 2. HTTP Interface Architecture: The Interface Does Not Send HTTP Itself

Example client contract:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

record OrderView(String id, String status) {}
record CreateOrderRequest(String sku, int quantity) {}

@HttpExchange(accept = MediaType.APPLICATION_JSON_VALUE)
interface OrdersHttpApi {
    @GetExchange("/v1/orders/{id}")
    OrderView getById(@PathVariable("id") String id);

    @PostExchange(
            url = "/v1/orders",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    OrderView create(
            @RequestBody CreateOrderRequest input,
            @RequestHeader("Idempotency-Key") String key);
}
~~~

Here:

- `@HttpExchange` defines shared metadata for the methods, such as the expected response media type.
- `@GetExchange` and `@PostExchange` specify the HTTP method along with the URI template.
- `@PathVariable` expands URI components from validated parameters.
- `@RequestBody` binds data for the HTTP client to serialize, depending on the codec/converter.
- `@RequestHeader` attaches a header **per call**, convenient for changing idempotency keys or tokens.
- Return type `OrderView` describes the **business value** to decode, not how to open a TCP connection.

**This interface is only a declaration.** It does not automatically generate a client bean unless you create a proxy or enable your project's corresponding client registration mechanism.

~~~mermaid
flowchart TD
    A["Interface with @HttpExchange"] --> B["HttpServiceProxyFactory.createClient(...)"]
    B --> C{"Which adapter?"}
    C --> D["RestClientAdapter"]
    C --> E["WebClientAdapter"]
    D --> F["RestClient: request spec + message converters"]
    E --> G["WebClient: reactive pipeline + codecs"]
    F --> H["ClientHttpRequestFactory"]
    G --> I["ClientHttpConnector"]
    H --> J["JDK / Apache HTTP engine"]
    I --> K["Reactor Netty / appropriate engine"]
    J --> L["Partner HTTP server"]
    K --> L
~~~

Key takeaway: **HTTP Interface is not a new HTTP engine**. The adapter connects the interface contract to an underlying client; the client/transport determines connections, DNS/TLS, pooling, redirects, much of timeout handling, and network behavior.

## 3. Classes to Remember and Package Paths

| Component | Package | Role |
| --- | --- | --- |
| `HttpServiceProxyFactory` | `org.springframework.web.service.invoker` | Creates Java proxies for annotated interfaces |
| `HttpExchangeAdapter` | `org.springframework.web.service.invoker` | Abstract HTTP exchange contract, since Spring 6.1 |
| `ReactorHttpExchangeAdapter` | `org.springframework.web.service.invoker` | Contract for reactive HTTP exchanges |
| `RestClientAdapter` | `org.springframework.web.client.support` | Connects proxy to `RestClient` |
| `WebClientAdapter` | `org.springframework.web.reactive.function.client.support` | Connects proxy to `WebClient` |
| `RestClient` | `org.springframework.web.client` | Fluent synchronous HTTP client |
| `WebClient` | `org.springframework.web.reactive.function.client` | Fluent non-blocking/reactive client |
| `@HttpExchange`, `@GetExchange`, `@PostExchange` | `org.springframework.web.service.annotation` | Declares method, URI, media types |
| `@PathVariable`, `@RequestBody`, `@RequestHeader` | `org.springframework.web.bind.annotation` | Maps Java parameters to the request |

Do not confuse Spring's `WebClientAdapter` with adapters from other libraries; even more importantly, do not confuse `org.springframework.web.service.annotation` (HTTP Interface) with `org.springframework.web.bind.annotation.GetMapping` (typically used for server-side controllers). A client-side HTTP calling interface uses `@GetExchange` and does not need `@GetMapping`.

Regarding dependencies: `RestClientAdapter` resides in **spring-web**, while `WebClientAdapter` resides in **spring-webflux**. Having only `spring-web` while importing `WebClientAdapter` causes a `cannot find symbol` compile error. Using Spring 6.0 while importing `RestClientAdapter` also fails because that class does not exist yet.

## 4. Compatibility Matrix: 6.0, 6.1, 6.2, 7.x

Here is how to read Spring Framework generations. Versions in the columns are **Spring Framework**, not Spring Boot:

| Capability | Spring Framework 6.0 | 6.1 | 6.2 | 7.x Line |
| --- | --- | --- | --- | --- |
| HTTP Interface `@HttpExchange` + `HttpServiceProxyFactory` | Yes | Yes | Yes | Yes |
| `WebClientAdapter` | Yes | Yes | Yes | Yes |
| `RestClient` | Not yet | **Yes, since 6.1** | Yes | Yes |
| `RestClientAdapter` | Not yet | **Yes, since 6.1** | Yes | Yes |
| `HttpExchangeAdapter` / `ReactorHttpExchangeAdapter` | Not yet in new structure | **Yes, since 6.1** | Yes | Yes |
| Legacy `HttpServiceProxyFactory.builder(adapter)` | Yes | Deprecated | **Removed from 6.2 API** | Should not be used |
| `HttpServiceProxyFactory.builderFor(adapter)` | Not yet | **Yes, since 6.1** | Yes | Yes |
| `WebClientAdapter.forClient(webClient)` | Yes | Deprecated | **Removed from 6.2 API** | Should not be used |
| `WebClientAdapter.create(webClient)` | Not in 6.0 | Yes | Yes | Yes |
| `RestClientAdapter.create(restClient)` | No | Yes | Yes | Yes |

**Version warning:** This table focuses on core initialization APIs verified against 6.0, 6.1, 6.2 Javadocs and 7.x documentation; it is not an exhaustive list of every Spring 7 feature. When upgrading to a new minor/major version, check exact Javadocs and compile/test against actually resolved artifacts.

### 4.1. Correct pattern for Spring 6.0: legacy WebClientAdapter

In the 6.0 line, you may encounter code like:

~~~java
// Spring Framework 6.0.x: illustrates LEGACY SYNTAX.
WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

WebClientAdapter adapter = WebClientAdapter.forClient(webClient);

HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builder(adapter).build();
~~~

This snippet is **not a recommendation for new projects**. It explains why an old example looks valid yet copying it onto 6.2+ fails with missing-method errors. `RestClient`/`RestClientAdapter` did not exist in 6.0, so you cannot simply rename the adapter to match newer snippets.

### 4.2. Recommended pattern for 6.1–6.2: builderFor + create

~~~java
RestClientAdapter restAdapter =
        RestClientAdapter.create(restClient);

HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builderFor(restAdapter).build();

OrdersHttpApi api = factory.createClient(OrdersHttpApi.class);
~~~

Similarly, use `WebClientAdapter.create(webClient)` for WebClient. The `builderFor(...)` pattern is the common convergence point since Spring 6.1, avoiding reliance on the obsolete `builder(adapter)` overload.

### 4.3. Why Spring Boot version is not the Spring Framework version

Spring Boot manages a **BOM** and a set of Spring module versions; the actual runtime version can still be altered by dependency overrides, plugins, classpath, other modules, or packaging.

The statement "the app runs Boot 3.x, so it definitely has `RestClientAdapter`" provides **insufficient information**. You must inspect the **actual resolved Spring Framework version**, especially `spring-web` and `spring-webflux`. Do not manually mix `spring-web 6.2.x` with `spring-webflux 6.0.x` just to make a class appear in the IDE.

## 5. RestClientAdapter: Using an HTTP Interface Synchronously

With Spring Framework 6.1+ and a dependency providing a suitable JSON converter:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .defaultHeader("X-Client-Name", "order-worker")
        .build();

RestClientAdapter adapter = RestClientAdapter.create(restClient);

OrdersHttpApi api = HttpServiceProxyFactory
        .builderFor(adapter)
        .build()
        .createClient(OrdersHttpApi.class);

// Blocking call per RestClient semantics.
OrderView order = api.getById("A-42");
~~~

Key points:

1. Calling `getById` on the proxy **performs a synchronous HTTP request** and returns `OrderView` (or throws an exception) before the method exits.
2. `RestClient` uses **`HttpMessageConverter`**; a Jackson converter must be available for DTO/JSON.
3. `RestClientAdapter` does not make calls asynchronous merely because the interface is implemented by a Java proxy.
4. The actual URI is `baseUrl` combined with the annotation URI after expanding variables.
5. Default headers are supplemental metadata; per-request headers like `Authorization` or `Idempotency-Key` must be managed safely.
6. `RestClientAdapter` does not provide a pool on its own. Pooling is handled by the request factory and transport.

### 5.1. Returning ResponseEntity when status/headers are needed

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange
interface OrderMetaApi {
    @GetExchange("/v1/orders/{id}")
    ResponseEntity<OrderView> get(@PathVariable("id") String id);
}
~~~

Usage example:

~~~java
OrderMetaApi metaApi = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(OrderMetaApi.class);

ResponseEntity<OrderView> response = metaApi.get("A-42");
int status = response.getStatusCode().value();
String etag = response.getHeaders().getETag();
~~~

`ResponseEntity` is needed when the contract uses `ETag`, `Location`, or response headers. However, **by default 4xx/5xx errors may still be mapped to exceptions by `RestClient`**, so do not assume every status will be returned as a `ResponseEntity`. If 404 is needed as a business value, configure appropriate status handling and test it.

### 5.2. Void and response bodies

~~~java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.DeleteExchange;

interface OrderCommandApi {
    @DeleteExchange("/v1/orders/{id}")
    void delete(@PathVariable("id") String id);
}
~~~

When the return type is `void`, the caller requires no response DTO. The adapter must still manage response content/lifecycle properly. **Do not** assume `void` ignores HTTP errors: 4xx/5xx errors can still propagate according to the underlying client's policy.

### 5.3. Difference between RestClientAdapter and REST controllers

HTTP Interface is a **client proxy**; `@RestController`/`@GetMapping` are typically used to **receive** server-side requests. The same Java interface can be used in certain server mechanisms per Spring documentation, yet you must not assume all client and server annotations always carry identical semantics. This lesson applies the interface strictly to call **partners from the client**.

## 6. WebClientAdapter: Same Contract Idea, Reactive Return Types

When the calling layer uses Project Reactor, write a distinct HTTP Interface returning `Mono` or `Flux`:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@HttpExchange(accept = MediaType.APPLICATION_JSON_VALUE)
interface ReactiveOrdersHttpApi {
    @GetExchange("/v1/orders/{id}")
    Mono<OrderView> getById(@PathVariable("id") String id);

    @GetExchange("/v1/orders/stream")
    Flux<OrderView> streamOrders();
}
~~~

Creating the proxy on Spring Framework 6.1+:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

WebClientAdapter adapter = WebClientAdapter.create(webClient);

ReactiveOrdersHttpApi api = HttpServiceProxyFactory
        .builderFor(adapter)
        .build()
        .createClient(ReactiveOrdersHttpApi.class);

// No HTTP exchange is created merely by calling a method returning Mono.
Mono<OrderView> pending = api.getById("A-42");

Flux<OrderView> stream = api.streamOrders();
// HTTP exchanges start when the publishers are subscribed to.
~~~

**Do not overlook the core differences:**

| Criterion | `RestClientAdapter` | `WebClientAdapter` |
| --- | --- | --- |
| Underlying client | `RestClient` | `WebClient` |
| Programming model | Synchronous/blocking | Reactive, `Mono`/`Flux`; can support synchronous returns by blocking |
| Transport configuration | `ClientHttpRequestFactory` | `ClientHttpConnector` |
| DTO conversion | `HttpMessageConverter` | HTTP message readers/writers (codecs) |
| Suitable return types | `T`, `ResponseEntity<T>`, `void`, headers | `Mono<T>`, `Flux<T>`, `Mono<ResponseEntity<T>>`, and other supported types |
| Body streaming | Depends on API/version; requires resource lifecycle evaluation | `Flux<T>` convenient for NDJSON/SSE when codecs support it |
| Timeouts | Transport + application deadline | Connector/adapter blocking timeout + reactive operators/deadline |
| Concurrency | Thread-per-blocking-call depending on usage | Non-blocking event loop with reactive pipelines |

### 6.1. Can WebClientAdapter serve methods returning synchronous DTOs?

Yes, in versions supporting the reactive exchange adapter and **blocking synchronous return types**: the adapter can wait for completion to return data synchronously per policy. However, that **does not make** a method returning `OrderView` non-blocking. If called from an event loop, blocking risks errors or throughput stalls.

For reactive code, prefer interfaces declaring `Mono<OrderView>` and `Flux<OrderView>`. For synchronous systems, prefer `RestClientAdapter` when reactive composition is unnecessary.

### 6.2. Adapter blockTimeout differs from HTTP network timeouts

Some Spring versions provide `WebClientAdapter#setBlockTimeout(Duration)` (inherited from `AbstractReactorHttpExchangeAdapter`). It helps when **`WebClientAdapter` must execute a synchronous call** and wait for completion. It does not replace `connectTimeout`, `responseTimeout`, connection pool acquire timeouts, or **overall deadlines when retrying multiple calls**.

~~~java
// Applies when the interface has synchronous methods running via WebClientAdapter.
// Spring 6.1/6.2: setBlockTimeout exists on AbstractReactorHttpExchangeAdapter.
WebClientAdapter adapter = WebClientAdapter.create(webClient);
adapter.setBlockTimeout(java.time.Duration.ofSeconds(5));

HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builderFor(adapter).build();
~~~

Per Spring guidance, prefer configuring timeouts on the HTTP client transport for granular network control. If the whole pipeline is `Mono/Flux`, also know whether a Reactor timeout applies to **a single subscription** or the entire business logic.

### 6.3. Do not mix reactive types into RestClientAdapter expecting them to work automatically

This example is **not** a target for `RestClientAdapter`:

~~~java
// Reactive interface; choosing WebClientAdapter is the right choice.
@GetExchange("/v1/orders/{id}")
Mono<OrderView> getReactive(@PathVariable("id") String id);
~~~

`RestClientAdapter` implements the synchronous exchange contract, not a reactive transport. Starting in Spring 6.1, `ReactorHttpExchangeAdapter` separates publisher-handling capabilities. A method returning `Mono`/`Flux` requires an adapter supporting reactive returns; verify immediately when creating the proxy and write integration tests rather than letting type errors surface in production.

## 7. How Should HTTP Interfaces Declare Methods and Parameters?

Familiar annotations:

| Annotation | Role | Warning |
| --- | --- | --- |
| `@HttpExchange` | Sets shared path, media types, headers at interface/method level | Not synonymous with configuring the HTTP engine |
| `@GetExchange` | GET | Usually bodyless |
| `@PostExchange` | POST | Check idempotency before retrying |
| `@PutExchange` | PUT | Replacement semantics; may require ETag |
| `@PatchExchange` | PATCH | Transport must support PATCH; use matching patch media type |
| `@DeleteExchange` | DELETE | Idempotent in effect, subsequent call statuses may differ |
| `@PathVariable` | Substitutes path variable | Validate ID; avoid double encoding |
| `@RequestParam` | Query/form parameter depending on contract | Do not concatenate input directly into URL |
| `@RequestHeader` | Per-request header | Do not log tokens; do not forward across cross-origin redirects |
| `@RequestBody` | Request body | JSON converter/codec must be present |
| `@RequestPart` | Multipart part | Needs compatible encoder, boundary, and streaming semantics |

Complete example with query, request body, and metadata:

~~~java
import java.util.List;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.*;

@HttpExchange(
        url = "/v1",
        accept = MediaType.APPLICATION_JSON_VALUE)
interface PartnerOrdersApi {

    @GetExchange("/orders/{id}")
    OrderView get(@PathVariable("id") String id);

    @GetExchange("/orders")
    List<OrderView> list(
            @RequestParam("page") int page,
            @RequestParam("size") int size);

    @PostExchange(
            url = "/orders",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderView> create(
            @RequestBody CreateOrderRequest input,
            @RequestHeader("Idempotency-Key") String idempotencyKey);

    @DeleteExchange("/orders/{id}")
    ResponseEntity<Void> delete(@PathVariable("id") String id);
}
~~~

**Validate parameters before proxy invocation:** `page >= 1`, bounded `size`, valid `id` format, and tenant authorization. Annotations help build the request; **they do not perform business validation or authorization automatically**.

If PATCH is needed, e.g. `@PatchExchange(contentType="application/merge-patch+json")` must match the body structure and server contract; do not send PATCH with an arbitrary JSON object assuming the server understands "merge."

## 8. Version Capability Checks: How to Be Certain?

Effective sequence when code fails to compile or misbehaves:

1. **Identify the actual Spring Framework version** on both compile classpath and runtime classpath.
2. **Identify the artifact containing the class**: `spring-web`, `spring-webflux`, Reactor/Netty as needed.
3. **Inspect the exact version's Javadoc** for method/class/interface names.
4. **Compile a compatibility smoke test** using the exact adapter/proxy creation pattern to be deployed.
5. **Run an HTTP loopback test** verifying method, headers, body, return types, status handling, and request count.
6. **Test the real transport** to verify timeouts, retries, redirects, and pool management once the proxy is constructed.

### 8.1. Commands to inspect resolved dependencies (not upgrade commands)

Gradle example:

~~~bash
./gradlew dependencyInsight \
  --dependency spring-web \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-webflux \
  --configuration runtimeClasspath
~~~

Maven example:

~~~bash
mvn dependency:tree -Dincludes=org.springframework:spring-web
mvn dependency:tree -Dincludes=org.springframework:spring-webflux
~~~

These commands are **reference tools for learners to inspect their own projects**; running them is not required to follow this lesson. A log line showing "Spring Boot version" does not replace checking the dependency tree. When an application is packaged as a fat jar or runs in a container, verify runtime artifacts match compile-time ones.

### 8.2. Detecting classes/APIs via reflection during diagnostics

The snippet below is strictly for **diagnosing capability presence**, not for choosing adapters via reflection on every HTTP call:

~~~java
public final class SpringAdapterCapabilities {
    private static boolean hasClass(String fqcn) {
        try {
            Class.forName(fqcn, false,
                    SpringAdapterCapabilities.class.getClassLoader());
            return true;
        } catch (ClassNotFoundException | LinkageError ex) {
            return false;
        }
    }

    private static boolean hasBuilderFor() {
        try {
            Class<?> factory = Class.forName(
                    "org.springframework.web.service.invoker."
                            + "HttpServiceProxyFactory");
            Class<?> adapter = Class.forName(
                    "org.springframework.web.service.invoker."
                            + "HttpExchangeAdapter");
            factory.getMethod("builderFor", adapter);
            return true;
        } catch (ReflectiveOperationException | LinkageError ex) {
            return false;
        }
    }

    public static void main(String[] args) {
        System.out.println("RestClientAdapter: " + hasClass(
                "org.springframework.web.client.support.RestClientAdapter"));
        System.out.println("WebClientAdapter: " + hasClass(
                "org.springframework.web.reactive.function.client.support."
                        + "WebClientAdapter"));
        System.out.println("builderFor: " + hasBuilderFor());
    }
}
~~~

**Meaning and limitations:**

- If `RestClientAdapter=false`, you may be on Spring 6.0 or missing compatible `spring-web`.
- If `WebClientAdapter=false`, `spring-webflux` may be missing or there is a classpath/module error.
- If `builderFor=false`, the API version may be 6.0 or dependencies are inconsistent.
- A class **being present does not prove** it works with every return type, codec, transport, or version.
- `NoClassDefFoundError`, `NoSuchMethodError`, or `ClassCastException` after deployment may reflect a **compile/runtime mismatch**; inspect resolved artifacts rather than adding reflection to mask the error.

Runtime capability detection is purely a **diagnostic**. In production services, select a supported version in the build and let **compile/tests fail fast** instead of silently falling back to another adapter when an API is missing.

### 8.3. Symptoms and Troubleshooting Table

| Symptom | Common Cause | Check / Fix |
| --- | --- | --- |
| `cannot find symbol RestClientAdapter` | Spring 6.0 or missing compatible `spring-web` | Upgrade Spring Framework appropriately, use `web.client.support` package |
| `cannot find symbol WebClientAdapter` | Missing `spring-webflux` | Add matching dependency and compatible version |
| `cannot find symbol builderFor` | Using 6.0 API | Use legacy 6.0 builder or upgrade to 6.1+ |
| `forClient(WebClient) not found` | 6.0 code on Spring 6.2+ | Use `WebClientAdapter.create(webClient)` |
| `builder(adapter) not found` | Legacy code on 6.2+ | Use `HttpServiceProxyFactory.builderFor(adapter)` |
| `NoSuchMethodError` at runtime | Mismatched compile/runtime Spring jars | Inspect `runtimeClasspath`, BOM, fat jar |
| Proxy initializes but fails returning `Mono` | Adapter/method incompatible with reactive return | Choose `WebClientAdapter` and reactive method |
| `Unsupported HTTP method PATCH` | Backend request factory does not support it | Choose supporting request factory, test on wire |
| `415 Unsupported Media Type` | Converter/codec, Content-Type/body mismatch | Check serializer and server contract |
| `404` becomes exception even when method returns DTO | Default status handling | Configure appropriate client response/status policy |
| Sync call from event-loop errors/slows down | Blocking reactive thread | Switch interface to Mono/Flux and process non-blocking |
| Expected API to send once, server receives multiple | Underlying retry/redirect or multiple subscriptions | Check transport policy and actual request count |

## 9. Writing Version-Based Compatibility Smoke Tests

Instead of guessing which adapter works, write **two small tests** against the project's exact dependencies:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.junit.jupiter.api.Test;

import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class HttpInterfaceCapabilityTest {

    @Test
    void createsRestClientProxy() {
        RestClient client = RestClient.builder()
                .baseUrl("http://127.0.0.1:8080")
                .build();
        OrdersHttpApi proxy = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(client))
                .build()
                .createClient(OrdersHttpApi.class);
        assertNotNull(proxy);
        // Proxy creation only: no HTTP network call made yet.
    }

    @Test
    void createsWebClientProxy() {
        WebClient client = WebClient.builder()
                .baseUrl("http://127.0.0.1:8080")
                .build();
        ReactiveOrdersHttpApi proxy = HttpServiceProxyFactory
                .builderFor(WebClientAdapter.create(client))
                .build()
                .createClient(ReactiveOrdersHttpApi.class);
        assertNotNull(proxy);
    }
}
~~~

**Requirements:** the test above requires Spring Framework **6.1+**, both `spring-web` + `spring-webflux` modules, and compatible test dependencies. No running server is needed because the test **does not invoke proxy methods**. It verifies **APIs exist and the factory creates proxies**, yet **does not verify wire requests/responses**. To verify methods/headers/bodies/timeouts, run the integration tests below.

If a synchronous server application only uses `RestClientAdapter`, there is no need to pull all of `spring-webflux` into runtime solely to run both tests; isolate compatibility test profiles/modules when appropriate.

## 10. Integration Testing RestClientAdapter with MockRestServiceServer

`MockRestServiceServer` from `spring-test` lets you verify requests emitted by **`RestClient`** without opening an HTTP socket. This is a good test for **URIs, methods, headers, and JSON message conversion** of HTTP Interfaces.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class RestAdapterHttpInterfaceTest {

    @Test
    void sendsGetWithExpandedPath() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        OrdersHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(builder.build()))
                .build()
                .createClient(OrdersHttpApi.class);

        server.expect(requestTo(
                    "https://api.partner.example/v1/orders/A-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("Accept", "application/json"))
                .andRespond(withSuccess(
                        "{\"id\":\"A-42\",\"status\":\"PAID\"}",
                        MediaType.APPLICATION_JSON));

        OrderView found = api.getById("A-42");
        assertNotNull(found);
        assertEquals("A-42", found.id());
        assertEquals("PAID", found.status());

        server.verify();
    }

    @Test
    void sendsPostBodyAndIdempotencyHeader() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        OrdersHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(builder.build()))
                .build()
                .createClient(OrdersHttpApi.class);

        server.expect(requestTo(
                    "https://api.partner.example/v1/orders"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header("Idempotency-Key", "order-create-A42"))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(content().json(
                        "{\"sku\":\"CA-PHE\",\"quantity\":2}"))
                .andRespond(withStatus(HttpStatus.CREATED)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"id\":\"A-42\",\"status\":\"NEW\"}"));

        OrderView created = api.create(
                new CreateOrderRequest("CA-PHE", 2),
                "order-create-A42");

        assertEquals("A-42", created.id());
        server.verify();
    }
}
~~~

**Test scope:** proves the adapter/proxy invokes `RestClient` properly, annotations translate to the HTTP request spec, JSON is serialized/deserialized, and status handling runs. It **does not prove** HTTPS/TLS, connection pooling, network retries, redirects, or request bodies at the TCP socket level.

Note that `MockRestServiceServer.bindTo(builder)` attaches a test interceptor/factory to the builder **before `builder.build()`**. If you build `RestClient` first and bind a different builder, the test may fail to observe the client.

## 11. Integration Testing WebClientAdapter via a Real HTTP Server

For `WebClientAdapter` and `Mono`, use **`MockWebServer`** with `StepVerifier` to make real HTTP calls over loopback. The example below uses MockWebServer 4.12.x (package `okhttp3.mockwebserver`), Java 17+, JUnit 5, and Spring WebFlux:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

import reactor.test.StepVerifier;

class WebAdapterHttpInterfaceTest {

    @Test
    void reactiveGetIsSubscribedAndDecoded() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"A-42\",\"status\":\"PAID\"}"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            ReactiveOrdersHttpApi api = HttpServiceProxyFactory
                    .builderFor(WebClientAdapter.create(client))
                    .build()
                    .createClient(ReactiveOrdersHttpApi.class);

            StepVerifier.create(api.getById("A-42"))
                    .expectNextMatches(order ->
                            "A-42".equals(order.id())
                            && "PAID".equals(order.status()))
                    .verifyComplete();

            RecordedRequest request =
                    server.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(request);
            assertEquals("GET", request.getMethod());
            assertEquals("/v1/orders/A-42", request.getPath());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Points to remember:

- Calling `api.getById("A-42")` returning `Mono<OrderView>` only creates the **pipeline**; `StepVerifier` subscribes and executes the HTTP request.
- A new subscription can issue a new request, because WebClient publishers are typically **cold**. Do not subscribe twice just to collect both a result and a metric.
- Check the server's request count rather than inferring from proxy method invocation counts; redirects/retries can create multiple physical exchanges.
- `MockWebServer` provides real sockets, yet does not automatically simulate the entire Internet, DNS/TLS enterprise proxies, or complex packet loss.

### 11.1. Testing error statuses

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"code\":\"TEMPORARILY_UNAVAILABLE\"}"));

StepVerifier.create(api.getById("A-42"))
        .expectErrorMatches(error ->
                error instanceof
                        org.springframework.web.reactive.function.client
                                .WebClientResponseException ex
                && ex.getStatusCode().value() == 503)
        .verify();
~~~

This snippet is a **code fragment placed inside a test where `server`/`api` exist and a response has been enqueued**. With `WebClient`'s default status handling, HTTP 503 maps to a reactive error. Note that 503 is a **received HTTP response**, not a connection error; the exception class is how Spring surfaces the status to the application.

### 11.2. Testing streaming

If the interface has method `Flux<OrderView> streamOrders()`, the server must return a streaming-compatible media type and body, such as `application/x-ndjson`:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/x-ndjson")
        .setBody(
                "{\"id\":\"A-1\",\"status\":\"NEW\"}\n"
                + "{\"id\":\"A-2\",\"status\":\"PAID\"}\n"));

StepVerifier.create(api.streamOrders())
        .expectNextMatches(o -> "A-1".equals(o.id()))
        .expectNextMatches(o -> "A-2".equals(o.id()))
        .verifyComplete();
~~~

The test must verify the codec recognizes the stream format; you can declare `accept = "application/x-ndjson"` on `@GetExchange` or configure matching headers if required by the contract. Do not use `collectList()` on unbounded streams and do not assume `Flux` always uses little RAM if a decoder has to buffer large payloads.

## 12. HTTP and Transport Errors: Adapters Do Not Change Their Nature

Example when a proxy calls GET:

| Scenario | `RestClientAdapter` | `WebClientAdapter` | What to Do |
| --- | --- | --- | --- |
| 200 JSON | Returns `OrderView` | Emits `OrderView` in `Mono` | Validate schema and types |
| 204 | May have no DTO | `Mono.empty()` for absent body | Handle null/empty explicitly |
| 404 | Default exception from `RestClient` | `onError` with `WebClientResponseException` | Decide whether 404 is error or absence per contract |
| 429/503 | HTTP status error, may map to exception | HTTP status error in reactive pipeline | `Retry-After`, budget, idempotency |
| DNS/TCP/TLS failure | Network/client layer exception | `onError` from transport | Do not treat as HTTP status 500 |
| Read timeout after POST | Exception; server outcome uncertain | Error signal; server outcome uncertain | Do not retry blindly; idempotency or status lookup |
| 307/308 | Depends on `ClientHttpRequestFactory` | Depends on `ClientHttpConnector` | Check body replay, auth, Location |
| Invalid body/codec | Message converter error or HTTP 415 | Codec error or HTTP 415 | Check charset, media type, and DTO |

**Do not write application code assuming "using an adapter gives safe retries."** `RestClientAdapter` and `WebClientAdapter` do not design business retries automatically. Retries may live in transport, response handling, Resilience4j/Reactor, or the application; multiple concurrent retry layers can multiply actual requests.

### 12.1. Do not retry POST solely because the payload is replayable

An HTTP Interface such as:

~~~java
@PostExchange(
        url = "/v1/payments",
        contentType = MediaType.APPLICATION_JSON_VALUE)
PaymentResult pay(
        @RequestBody PaymentRequest input,
        @RequestHeader("Idempotency-Key") String key);
~~~

can re-serialize JSON, yet the server may have already processed the first call before the client timed out. To resend, you must have **server-supported idempotency**, reuse the exact same key with matching scope and payload, and know the state and deadline. Switching return types between synchronous and reactive does not make side effects safer.

### 12.2. Distinguish HTTP Interface annotations from transport policies

- `@HttpExchange`/`@PostExchange` describe the method/path/media type contract.
- `RestClient.Builder`/`WebClient.Builder` configure base URL, defaults, status handling, codecs/filters.
- `ClientHttpRequestFactory`/`ClientHttpConnector` determine connection handling, TLS, proxies, redirects, and part of timeouts.
- The service layer decides idempotency/retries/backoff/deadlines/circuit breakers.

Do not push another layer's responsibilities onto annotations, as upgrade regressions become harder to detect.

## 13. Authentication and Security Configuration for HTTP Interface

### 13.1. Fixed credentials per downstream

In machine-to-machine integrations, credential providers can be configured on the appropriate client. Avoid putting arbitrary multi-tenant tokens into a shared client's `defaultHeader` and updating it across threads.

An explicit approach when tokens vary per request is declaring:

~~~java
@GetExchange("/v1/orders/{id}")
OrderView getAuthorized(
        @PathVariable("id") String id,
        @RequestHeader("Authorization") String authorization);
~~~

The caller supplies `"Bearer " + token` from a secure credential provider. In Spring applications, a dedicated interceptor/filter can also fetch and refresh tokens without placing credentials on every method; the choice depends on maintainability and trust boundaries.

### 13.2. Cross-origin redirects

If an upstream returns `Location` pointing to another host, auto-following redirects can alter URI/method/body. With 301/302, POST→GET conversion may happen; with 307/308, the method must be preserved when following per HTTP semantics. Control:

- Scheme, host, port, and allowlist of redirect targets.
- HTTPS→HTTP downgrades; never send bearer tokens over unapproved connections.
- Whether `Authorization`/cookies belong to the same scope.
- Whether the body publisher can replay complete data.
- Whether hop limits and overall deadlines are sufficient.
- Whether caller-supplied URLs could trigger SSRF via proxies/redirects.

HTTP Interface annotations do not automatically block all of these scenarios. Test with **production request factory/connectors** and target servers simulating real redirects.

## 14. Upgrading Between Versions: Controlled Migration

### 14.1. From Spring 6.0 to 6.1+

An older proxy:

~~~java
// LEGACY SYNTAX - Spring 6.0
WebClientAdapter adapter = WebClientAdapter.forClient(webClient);
HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builder(adapter).build();
~~~

Migrate to:

~~~java
// COMMON PATTERN SINCE SPRING 6.1
WebClientAdapter adapter = WebClientAdapter.create(webClient);
HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builderFor(adapter).build();
~~~

Then, if a synchronous application needs to change its backend, you can switch from `WebClientAdapter` with sync returns to `RestClientAdapter`; however, you must re-test status handling, converters/codecs, timeouts, callbacks/interceptors, concurrency, and streaming. **Never promise that swapping adapters leaves behavior unchanged.**

### 14.2. From Spring 6.1 to 6.2

- Replace all `builder(adapter)` with `builderFor(adapter)`.
- Replace `WebClientAdapter.forClient(...)` with `WebClientAdapter.create(...)`.
- Check usages of APIs deprecated in 6.1 and removed in 6.2, such as the legacy `HttpClientAdapter`.
- Align `spring-web` and `spring-webflux` via the BOM; do not mix two arbitrary minor versions.
- Recompile, create proxies, and run tests with real requests and failure cases.

### 14.3. When upgrading to Spring 7.x

- Check the Javadoc of the **exact minor/patch**. Client APIs and HTTP Interface support may continue to expand.
- Keep the `builderFor(...)` and `create(...)` patterns while still supported by the current API; do not rely on 6.0 blog posts.
- Verify new proxy/factory methods actually exist in resolved dependencies; do not assume "newer version must have it."
- Cross-check Java runtime baseline, Spring Boot BOM, transport, Jackson/JSON mapper, and test dependencies for the target release.
- Specifically test **return types** of every interface method and **cancellation/resource release** for reactive `WebClient`.

### 14.4. Pre-merge upgrade checklist

| Check Item | Passing Criteria |
| --- | --- |
| Artifact versions | `spring-web`, `spring-webflux`, and dependencies are consistent |
| Adapter API | `RestClientAdapter`/`WebClientAdapter` classes are present |
| Factory API | `builderFor(HttpExchangeAdapter)` compiles and runs |
| Proxy creation | Creates proxies cleanly for all interfaces |
| Return types | `T`/`ResponseEntity<T>` for Rest, `Mono/Flux` for Web |
| JSON & headers | DTOs, Content-Type, Accept, auth, and queries are accurate |
| 4xx/5xx | Error mappings follow contract |
| Network failures | Timeout/DNS/TLS classified properly, not turned into fake HTTP statuses |
| Redirect/retry | Method/body, credentials, idempotency, attempt counts are accurate |
| Resource lifecycle | Response bodies are consumed/released, no pool exhaustion |
| Observability | Traces/metrics use route templates, no leaked tokens/PII |

## 15. Common Misconceptions

**"`@HttpExchange` appeared when `RestClient` was added."** No. Spring HTTP Interface has existed since 6.0, whereas `RestClient`/`RestClientAdapter` arrived in 6.1.

**"`WebClientAdapter` only exists in Spring 6.1."** No. `WebClientAdapter` existed since 6.0; the factory API changed in 6.1.

**"`HttpServiceProxyFactory.builder(adapter)` is always right because blogs use it."** No. The old syntax was deprecated in 6.1 and removed in 6.2; use `builderFor(...)` on 6.1+.

**"`RestClientAdapter` and `WebClientAdapter` are equivalent in blocking behavior."** No. `RestClient` is synchronous and `WebClient` is reactive; `WebClientAdapter` can block when returning synchronous types, yet that is not non-blocking.

**"Switching adapters does not alter errors/statuses."** Cannot be guaranteed. `RestClient` and `WebClient` have different status handlers, converters/codecs, and transport policies.

**"An interface defining POST gets retries/idempotency automatically."** No. Annotations only declare HTTP method/body; business logic must decide when resending is safe.

**"Having the adapter class on the classpath means all methods work."** No. Return types, versions, codecs, transports, and runtime dependencies must be tested.

**"Using reactive returns on `RestClientAdapter` turns `RestClient` into `WebClient`."** No. A reactive adapter is required.

**"`RestClientAdapter` creates a connection pool automatically."** No. Pooling is managed by the HTTP engine/request factory.

**"Successful compilation is enough for a Spring upgrade."** No. Real tests for request/response and network behavior—including timeouts, redirects, and cancellation—are required.

**"`MockRestServiceServer` proves TLS and real connections work."** No. It checks request specs/conversions at the Spring layer; use an HTTP test server/proxy when verifying real networking.

## 16. Comprehensive Exercise

You are responsible for integrating an order service with two applications:

- **Application A:** synchronous Spring MVC/worker, wants to receive `OrderView` directly.
- **Application B:** reactive WebFlux, wants to receive `Mono<OrderView>` and stream `Flux<OrderView>`.

Perform the following:

1. Create `OrdersHttpApi` with `@GetExchange`, `@PostExchange`, `@PathVariable`, `@RequestBody`, and `@RequestHeader`.
2. Create `ReactiveOrdersHttpApi` using the same paths while returning corresponding `Mono/Flux` types.
3. For Spring Framework 6.1–6.2, create proxies using `RestClientAdapter.create(...)` or `WebClientAdapter.create(...)` and `HttpServiceProxyFactory.builderFor(...)`.
4. Check a 6.0 project: explain why `RestClientAdapter`/`builderFor(...)` fail to compile, and how to use the 6.0 `WebClientAdapter` syntax if locked to that version.
5. Write `MockRestServiceServer` tests for synchronous GET/POST, verifying JSON body and idempotency header.
6. Write `MockWebServer` + `StepVerifier` tests for reactive GET and NDJSON stream; assert method/path/request count.
7. Send 404/429/503 errors and a post-POST timeout; distinguish HTTP status exceptions from network exceptions.
8. Toggle redirects and retries at transport to record actual request counts; verify credentials and bodies do not reach disallowed hosts.
9. Use the dependency tree and exact-version Javadocs to produce an evidence-backed compatibility table for the project.
10. Add a smoke test running in CI whenever upgrading the Spring BOM; if methods/classes are missing or behavior changes, fail explicitly rather than falling back silently via reflection.

### Self-Check Questions

**Question 1.** Does `RestClientAdapter` exist in Spring Framework 6.0?  
**Answer:** No. It was introduced in Spring 6.1 alongside `RestClient`.

**Question 2.** Which Spring Framework version introduced `WebClientAdapter`?  
**Answer:** Spring Framework 6.0; however, the appropriate factory methods changed across versions.

**Question 3.** On Spring 6.2, how should the factory be created?  
**Answer:** `HttpServiceProxyFactory.builderFor(adapter).build()`; avoid the legacy `builder(adapter)` overload.

**Question 4.** Why shouldn't you return `Mono<OrderView>` through `RestClientAdapter` and assume it is reactive?  
**Answer:** `RestClientAdapter` is an adapter for a synchronous client; reactive returns require `WebClientAdapter`/`ReactorHttpExchangeAdapter` support.

**Question 5.** Does successfully creating a proxy prove the `PATCH` method works with the transport?  
**Answer:** No. You must send a real request through the request factory/connector and verify the server receives the exact method/body.

**Question 6.** Why must you inspect `runtimeClasspath` in addition to `compileClasspath`?  
**Answer:** Dependencies can differ at deployment; classes/methods that compiled cleanly can raise `NoSuchMethodError` or linkage errors if runtime uses incompatible jars.

**Question 7.** When a WebClient HTTP Interface returns `Mono<OrderView>`, is the request sent as soon as the method is called?  
**Answer:** Typically not; the request executes when the publisher is subscribed to. Multiple subscriptions can trigger multiple exchanges.

**Question 8.** If a REST API returns `503`, does the adapter automatically turn it into an `IOException`?  
**Answer:** No. 503 is an HTTP response; the underlying client maps it into a status error/exception per its mechanism. `IOException` belongs to transport errors.

## 17. Version-Specific Reference Documentation

When in doubt about an API, consult the Javadoc of the **exact resolved Spring Framework version**, especially:

- [Spring Framework 6.0: HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.0.0/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) — legacy builder.
- [Spring Framework 6.1: HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.1.21/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) — `builderFor(...)` and deprecation of legacy APIs.
- [Spring Framework 6.2: HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) — builder API on the 6.2 line.
- [Spring Framework 6.2: RestClientAdapter](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/client/support/RestClientAdapter.html) — `create(RestClient)`, `since 6.1`.
- [Spring Framework 6.2: WebClientAdapter](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/reactive/function/client/support/WebClientAdapter.html) — `create(WebClient)`, reactive exchange methods.
- [Spring REST Clients reference (current documentation line)](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — describes HTTP Interface and adapter configuration; read alongside the Javadoc of your running version rather than equating the current branch page with 6.2.

Do not let version numbers mentioned in an article replace your real project's **dependency tree** or compile/integration tests. Documentation provides a reference, while running artifacts determine the actually available APIs.

> **Key Takeaway:** `@HttpExchange` defines the **HTTP contract**, `HttpServiceProxyFactory` builds the **proxy**, and `RestClientAdapter`/`WebClientAdapter` connect the proxy to a **synchronous or reactive client**. Before choosing an adapter, check **Spring Framework version, module dependencies, factory methods, return types, and transport**; before deploying, test methods, URIs, JSON, errors, retries/redirects, and network resources on a real system.
