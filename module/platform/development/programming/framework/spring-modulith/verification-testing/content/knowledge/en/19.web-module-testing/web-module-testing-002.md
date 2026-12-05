# Calling Controllers via MockMvc or WebTestClient

## Learning Objectives

After this lesson, you will be able to:

1. Choose `MockMvc` or `WebTestClient` based on **Spring MVC**, **Spring WebFlux**, and the test environment in use.
2. Execute HTTP requests to a controller inside an `@ApplicationModuleTest` without starting the entire system.
3. Write assertions for status codes, headers, JSON bodies, validation, business errors, and calls across another module's API.
4. Use `MockMvcWebTestClient` to test Spring MVC with the `WebTestClient` interface without opening an HTTP server.
5. Distinguish `WebTestClient.bindToApplicationContext(...)`, `MockMvcWebTestClient.bindTo(...)`, and `WebTestClient.bindToServer()`.
6. Diagnose bootstrap, security, reactive/Servlet stack, asynchronous test, and dependency data issues.
7. Combine HTTP testing with `ApplicationModules.verify()`, event tests, database tests, and CI quality gates to prevent invalid dependencies and regressions.

This lesson belongs to the **Web module testing** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The focus is on **calling controllers via an HTTP test client** and accurately interpreting each assertion: whether the request genuinely passes through the expected Spring Web components, whether external modules are properly isolated, and what the HTTP result actually proves. Static architecture verification, module tests, and runtime integration tests support each other but do not replace one another.

> **Example version:** The Java imports below prioritize **Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, Java 17+, and JUnit 5**. Spring Boot 4 has changes to starters and test annotation packages: check the Javadoc for your exact version when applying. For Spring Boot 3.4+, `@MockitoBean` resides in `org.springframework.test.context.bean.override.mockito`.

## 1. Choosing the Tool Before Writing Tests

`MockMvc` and `WebTestClient` can both send HTTP-like requests and verify responses. However, the underlying execution mechanisms differ in important ways.

| Criterion | `MockMvc` | `WebTestClient` |
| --- | --- | --- |
| Native environment | Servlet-based Spring **MVC** | Spring **WebFlux**, live HTTP server, or MVC adapter |
| API style | `perform(...).andExpect(...)` | `get()/post()...exchange().expectStatus()...` |
| Runs without opening network port | Yes | Yes, when bound to mock controller/context |
| Runs against real HTTP server | Not directly; use a separate HTTP client | Yes, with `bindToServer()` |
| Tests MVC `DispatcherServlet`, filters, and validation | Yes, per `MockMvc` configuration | Yes, when using **`MockMvcWebTestClient`** |
| Tests reactive WebFlux handlers | Not a natural fit | Yes, with `WebTestClient.bindToApplicationContext(...)` |
| Streaming and reactive responses | Has some MVC async support; limited without a real server | Better suited API for reactive/streaming; use live server for real network characteristics |

Three common options in a Spring Modulith application:

```mermaid
flowchart TD
    A["Need to call controller in test"] --> B{"Which stack does the app use?"}
    B -->|"Spring MVC / Servlet"| C{"Need a real HTTP server?"}
    C -->|"No"| D["MockMvc<br/>or MockMvcWebTestClient"]
    C -->|"Yes"| E["WebTestClient.bindToServer()<br/>with RANDOM_PORT"]
    B -->|"Spring WebFlux"| F{"Need a real HTTP server?"}
    F -->|"No"| G["WebTestClient<br/>bindToApplicationContext"]
    F -->|"Yes"| E
```

**Do not directly use `WebTestClient.bindToApplicationContext(...)` as a replacement for Spring MVC's `MockMvc`.** That method sets up a WebFlux processing chain. If the application is Spring MVC, use `MockMvcWebTestClient` or start a server and use `WebTestClient.bindToServer()`.

**Test boundary:** `@ApplicationModuleTest` decides **which modules are bootstrapped**; `MockMvc` or `WebTestClient` decides **how requests are sent to the web adapter**. These two choices are independent in purpose.

## 2. Spring MVC Example Structure: The `orders` Module

We start from the `com.acme.bookstore` application:

```text
src/main/java/com/acme/bookstore/
├── BookstoreApplication.java
├── catalog/
│   └── BookCatalog.java                 <- catalog module API
└── orders/
    ├── OrderPlacement.java             <- orders module API
    ├── internal/
    │   ├── OrderPlacementService.java  <- real service in orders
    │   └── BookUnavailableException.java
    └── web/
        ├── OrderController.java        <- controller under test
        └── OrderErrorHandler.java      <- HTTP error mapping

src/test/java/com/acme/bookstore/orders/
└── OrdersMvcHttpTests.java
```

In the default structure, `catalog` and `orders` are two sibling application modules. `orders.web` and `orders.internal` are subpackages belonging to **the same `orders` module**, not automatically separate modules.

```mermaid
flowchart LR
    H["HTTP request"] --> C["orders.web<br/>OrderController"]
    C --> S["orders.internal<br/>OrderPlacementService"]
    S -->|"BookCatalog"| K["module catalog"]
```

Place the Spring Boot class in the root package:

```java
// src/main/java/com/acme/bookstore/BookstoreApplication.java
package com.acme.bookstore;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class BookstoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(BookstoreApplication.class, args);
    }
}
```

Declare the `catalog` module API:

```java
// src/main/java/com/acme/bookstore/catalog/BookCatalog.java
package com.acme.bookstore.catalog;

public interface BookCatalog {
    boolean available(String isbn);
}
```

Declare the `orders` API:

```java
// src/main/java/com/acme/bookstore/orders/OrderPlacement.java
package com.acme.bookstore.orders;

public interface OrderPlacement {
    String place(String isbn);
}
```

Implement the business logic inside the `orders` module:

```java
// src/main/java/com/acme/bookstore/orders/internal/BookUnavailableException.java
package com.acme.bookstore.orders.internal;

public class BookUnavailableException extends RuntimeException {

    public BookUnavailableException(String isbn) {
        super("Book is unavailable: " + isbn);
    }
}
```

```java
// src/main/java/com/acme/bookstore/orders/internal/OrderPlacementService.java
package com.acme.bookstore.orders.internal;

import com.acme.bookstore.catalog.BookCatalog;
import com.acme.bookstore.orders.OrderPlacement;
import org.springframework.stereotype.Service;

@Service
class OrderPlacementService implements OrderPlacement {

    private final BookCatalog catalog;

    OrderPlacementService(BookCatalog catalog) {
        this.catalog = catalog;
    }

    @Override
    public String place(String isbn) {
        if (!catalog.available(isbn)) {
            throw new BookUnavailableException(isbn);
        }

        // Fixed ID to illustrate HTTP testing, not for production use.
        return "order-" + isbn;
    }
}
```

Because `OrderPlacementService` references `BookCatalog`, the static model has the dependency **`orders → catalog`**. In the `orders` module test in `STANDALONE` mode, `catalog`'s real implementation is not bootstrapped. We will replace the `BookCatalog` port with a mock.

## 3. HTTP Controller and Request/Response Contract

```java
// src/main/java/com/acme/bookstore/orders/web/OrderController.java
package com.acme.bookstore.orders.web;

import com.acme.bookstore.orders.OrderPlacement;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderPlacement orders;

    public OrderController(OrderPlacement orders) {
        this.orders = orders;
    }

    @PostMapping
    public ResponseEntity<CreatedOrder> create(
            @Valid @RequestBody CreateOrder request) {

        String id = orders.place(request.isbn());
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new CreatedOrder(id));
    }

    public record CreateOrder(@NotBlank String isbn) {}
    public record CreatedOrder(String id) {}
}
```

The record classes are DTOs for the web adapter; `@NotBlank` and `@Valid` describe input constraints. To get HTTP 400 for a blank `isbn`, the project must have a Bean Validation provider (with Boot 3, typically `spring-boot-starter-validation`).

Map a business error intentionally:

```java
// src/main/java/com/acme/bookstore/orders/web/OrderErrorHandler.java
package com.acme.bookstore.orders.web;

import com.acme.bookstore.orders.internal.BookUnavailableException;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrorHandler {

    @ExceptionHandler(BookUnavailableException.class)
    public ResponseEntity<Map<String, String>> unavailable(
            BookUnavailableException error) {

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(Map.of("code", "BOOK_UNAVAILABLE"));
    }
}
```

**Expected HTTP contract:**

| Request | Condition | Response |
| --- | --- | --- |
| `POST /orders`, JSON `{"isbn":"isbn-7"}` | Catalog returns `true` | 201, JSON `{"id":"order-isbn-7"}` |
| `POST /orders`, JSON `{"isbn":""}` | Fails validation | 400 |
| `POST /orders`, JSON `{"isbn":"missing"}` | Catalog returns `false` | 409, JSON containing `code=BOOK_UNAVAILABLE` |
| `POST /orders`, `text/plain` | Controller only accepts data bound to `@RequestBody CreateOrder` | Typically 415 without a matching converter |

Tests should not only assert a success status; they must protect both **the returned payload** and **the actual path through the service inside the module**.

## 4. Configuring Controller Calls with MockMvc

Add the Spring MVC, validation, and test starter dependencies matching your Spring Boot/Spring Modulith version. Gradle Groovy DSL example with the Spring Modulith BOM already configured in the project:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

Place the test **under the `orders` module package**:

```java
// src/test/java/com/acme/bookstore/orders/OrdersMvcHttpTests.java
package com.acme.bookstore.orders;

import com.acme.bookstore.catalog.BookCatalog;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersMvcHttpTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    BookCatalog catalog;

    // @Test methods go here.
}
```

Configuration breakdown:

- `@ApplicationModuleTest`: bootstraps the module containing the test (`orders`), defaulting to `STANDALONE` and `webEnvironment = MOCK`.
- `@AutoConfigureMockMvc`: provides `MockMvc` backed by the Spring MVC `WebApplicationContext`. Just `webEnvironment = MOCK` **does not guarantee a MockMvc bean is automatically present**.
- `@MockitoBean BookCatalog`: supplies a mock dependency for `OrderPlacementService` while the `catalog` module does not run for real.
- `@Autowired MockMvc`: entry point for sending simulated HTTP requests through the MVC stack without a TCP port.

Because `@ApplicationModuleTest` builds on `@SpringBootTest`, **do not also annotate the same class with `@SpringBootTest`** as a second configuration. If you want to state the web environment explicitly, you can declare `@ApplicationModuleTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)`, though that is already the default.

## 5. Calling POST with MockMvc and Verifying the Response

In `OrdersMvcHttpTests`, add static imports:

```java
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

Then add the test:

```java
@Test
void placesOrderThroughMvc() throws Exception {
    given(catalog.available("isbn-7")).willReturn(true);

    mvc.perform(post("/orders")
            .contentType("application/json")
            .accept("application/json")
            .content("""
                    {"isbn":"isbn-7"}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                    "application/json"))
            .andExpect(jsonPath("$.id").value("order-isbn-7"));

    then(catalog).should().available("isbn-7");
}
```

This test verifies **multiple layers simultaneously**:

1. MVC routing locates `POST /orders`.
2. The JSON request body is deserialized into `CreateOrder`.
3. The controller calls the real `OrderPlacement` inside the `orders` module.
4. The service crosses the mocked `BookCatalog` at the module boundary.
5. The HTTP response has status 201 and JSON matching the contract.

In the example, the string `"application/json"` is used for brevity; you can use `MediaType.APPLICATION_JSON` to avoid literal repetition. `contentTypeCompatibleWith` allows JSON-compatible content types rather than forcing exact `charset` parameter matches.

### Checking Headers Too

If a controller promises to return a specific header (e.g., `Location`), implement it in the controller and then assert it:

```java
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

// Only apply when the controller actually sets the Location header.
// .andExpect(header().string("Location", "/orders/order-isbn-7"));
```

Do not write an assertion requiring `Location` if the controller does not produce that header yet. HTTP 201 does not automatically mean the response includes a specific resource URL.

### Inspecting Output for Diagnostics

```java
import static org.springframework.test.web.servlet.result.MockMvcResultHandlers.print;

mvc.perform(post("/orders")
        .contentType("application/json")
        .content("""
                {"isbn":"isbn-7"}
                """))
        .andDo(print());
```

This prints `MockMvc`'s request/response during investigation. Do not rely on log text for assertions; use structured matchers.

## 6. Testing Key Error Cases with MockMvc

Two common failure cases are invalid input and business rejection. Place the following tests in the same `OrdersMvcHttpTests` class.

### Validation: HTTP 400

```java
@Test
void rejectsBlankIsbn() throws Exception {
    mvc.perform(post("/orders")
            .contentType("application/json")
            .content("""
                    {"isbn":""}
                    """))
            .andExpect(status().isBadRequest());

    then(catalog).shouldHaveNoInteractions();
}
```

`@Valid` and `@NotBlank` reject the request **before the service is called**. The Mockito assertion proves the test actually enforces the input boundary rather than allowing an unnecessary business call. Without a Bean Validation provider, the 400 outcome might not behave as expected.

### Business Error: HTTP 409

```java
@Test
void convertsBusinessErrorToConflict() throws Exception {
    given(catalog.available("missing")).willReturn(false);

    mvc.perform(post("/orders")
            .contentType("application/json")
            .content("""
                    {"isbn":"missing"}
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code").value("BOOK_UNAVAILABLE"));

    then(catalog).should().available("missing");
}
```

The difference:

| Test | What It Guards | Failure Kind |
| --- | --- | --- |
| Blank ISBN | Data validity at the web boundary | 400, service not called |
| Unavailable book | Business policy and exception mapping | 409, service called |
| Controller not found | Wrong package scan/mapping | 404 |
| Unauthenticated or insufficient role | Security filter chain | 401 or 403 |
| Unhandled malfunction | Bug in handler/service/configuration | 5xx or test exception |

Do not simply change `status().isCreated()` to `isConflict()` without changing the mock setup. The execution path must create the **specific business condition** described by the assertion.

### Difference Between JSON Errors and Business Errors

For example, malformed JSON may be rejected by MVC before invoking the controller, whereas syntactically valid JSON that fails validation goes through binding and stops before calling the service. When diagnosing the cause of an HTTP 400, you can inspect the exception type:

```java
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mvc.perform(post("/orders")
        .contentType("application/json")
        .content("{broken-json"))
        .andExpect(status().isBadRequest());
```

If the application has a `@RestControllerAdvice` handling binding/validation errors under a custom contract, assert **your application's own error body** rather than assuming every app returns the same error JSON.

## 7. WebTestClient for Spring MVC: `MockMvcWebTestClient`

Some teams want a unified `WebTestClient` syntax to express HTTP contracts while their actual application remains **Spring MVC/Servlet**. Spring Framework provides the `MockMvcWebTestClient` bridge.

In an MVC test that already has `@Autowired MockMvc mvc`, you can create the client:

```java
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.test.web.servlet.client.MockMvcWebTestClient;

WebTestClient client = MockMvcWebTestClient.bindTo(mvc).build();
```

Example **additional test method in `OrdersMvcHttpTests`**:

```java
@Test
void placesOrderWithWebTestClientFacade() {
    given(catalog.available("isbn-7")).willReturn(true);

    WebTestClient client =
            MockMvcWebTestClient.bindTo(mvc).build();

    client.post()
            .uri("/orders")
            .contentType(org.springframework.http.MediaType.APPLICATION_JSON)
            .bodyValue(java.util.Map.of("isbn", "isbn-7"))
            .exchange()
            .expectStatus().isCreated()
            .expectHeader().contentTypeCompatibleWith(
                    org.springframework.http.MediaType.APPLICATION_JSON)
            .expectBody()
            .jsonPath("$.id").isEqualTo("order-isbn-7");
}
```

**Important:** This client **does not switch the application to Spring WebFlux** and does not open an HTTP server. It translates requests from the `WebTestClient` API into calls through `MockMvc`, so it still exercises the Spring MVC controller, message converters, advice, and filters configured on `mvc`.

To use this bridge, the test classpath must contain `WebTestClient` and the required WebFlux client classes. For a Boot 3.4–3.5 Spring MVC project, one way to add them is:

```groovy
dependencies {
    testImplementation 'org.springframework:spring-webflux'
}
```

`spring-webflux` in **test scope** supplies the necessary client API; it does not require changing the production application to reactive. When both MVC and WebFlux are on the classpath, Spring Boot normally defaults to the Servlet application type unless configured otherwise.

### Alternative Binding: From WebApplicationContext

```java
import org.springframework.test.web.servlet.client.MockMvcWebTestClient;
import org.springframework.web.context.WebApplicationContext;

WebTestClient client =
        MockMvcWebTestClient.bindToApplicationContext(webContext).build();
```

`webContext` is a `WebApplicationContext` holding controllers and Spring MVC infrastructure. **Security/filters note:** If the application uses Spring Security or `MockMvc` has custom filters, binding directly to the `MockMvc` configured by `@AutoConfigureMockMvc` is usually clearer. Do not assume the filter configuration of the two binding approaches is identical without checking.

### Should You Migrate All MVC Tests to WebTestClient?

Not necessarily. `MockMvc` is often more convenient when inspecting Servlet details such as `HandlerMethod`, `ModelAndView`, async dispatch, request attributes, or specific filters. `WebTestClient` is convenient when the team wants a consistent HTTP assertion style across mock MVC, WebFlux, and live servers.

## 8. Another Example: Testing a Spring WebFlux Module

**This is an independent application variant; do not add the following controllers to the Spring MVC project from sections 2–7.** A WebFlux project should use a consistent reactive stack; merely adding `spring-boot-starter-webflux` to an MVC project does not automatically turn MVC controllers into reactive controllers.

Suppose the `offers` module in `com.acme.bookstore` exposes an offer query API:

```text
src/main/java/com/acme/bookstore/
├── BookstoreApplication.java
└── offers/
    ├── OfferView.java
    ├── OfferQuery.java
    ├── internal/OfferQueryService.java
    └── web/OfferController.java

src/test/java/com/acme/bookstore/offers/
└── OffersReactiveHttpTests.java
```

The difference here is that **the controller and service use Reactor `Mono`/`Flux`**, and the test sends requests with `WebTestClient` in a WebFlux mock environment.

Key dependencies for the WebFlux variant:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

Module data type and query contract:

```java
// src/main/java/com/acme/bookstore/offers/OfferView.java
package com.acme.bookstore.offers;

public record OfferView(String id, String title) {}
```

```java
// src/main/java/com/acme/bookstore/offers/OfferQuery.java
package com.acme.bookstore.offers;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface OfferQuery {
    Mono<OfferView> findById(String id);
    Flux<OfferView> findAll();
}
```

To keep the test independent of a database, implement an in-memory list:

```java
// src/main/java/com/acme/bookstore/offers/internal/OfferQueryService.java
package com.acme.bookstore.offers.internal;

import com.acme.bookstore.offers.OfferQuery;
import com.acme.bookstore.offers.OfferView;
import java.util.List;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
class OfferQueryService implements OfferQuery {

    private final List<OfferView> offers = List.of(
            new OfferView("promo-a", "New customer"),
            new OfferView("promo-b", "Weekend sale")
    );

    @Override
    public Mono<OfferView> findById(String id) {
        return Flux.fromIterable(offers)
                .filter(offer -> offer.id().equals(id))
                .next();
    }

    @Override
    public Flux<OfferView> findAll() {
        return Flux.fromIterable(offers);
    }
}
```

WebFlux controller:

```java
// src/main/java/com/acme/bookstore/offers/web/OfferController.java
package com.acme.bookstore.offers.web;

import com.acme.bookstore.offers.OfferQuery;
import com.acme.bookstore.offers.OfferView;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/offers")
public class OfferController {

    private final OfferQuery offers;

    public OfferController(OfferQuery offers) {
        this.offers = offers;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<OfferView>> byId(
            @PathVariable String id) {

        return offers.findById(id)
                .map(ResponseEntity::ok)
                .defaultIfEmpty(ResponseEntity.notFound().build());
    }

    @GetMapping
    public Flux<OfferView> all() {
        return offers.findAll();
    }
}
```

On `GET /offers/{id}`, `Mono.empty()` maps to HTTP 404; when data exists, it returns HTTP 200 and JSON. The `GET /offers` endpoint returns a list from `Flux`; in this finite example, the client can collect the entire body into a list.

## 9. Calling a WebFlux Controller with WebTestClient

Spring Boot 3.4–3.5 supports auto-configuring `WebTestClient` in a WebFlux mock environment via `@AutoConfigureWebTestClient`.

```java
// src/test/java/com/acme/bookstore/offers/OffersReactiveHttpTests.java
package com.acme.bookstore.offers;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@ApplicationModuleTest
@AutoConfigureWebTestClient
class OffersReactiveHttpTests {

    @Autowired
    WebTestClient client;

    @Test
    void readsExistingOffer() {
        client.get()
                .uri("/offers/promo-a")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.id").isEqualTo("promo-a")
                .jsonPath("$.title").isEqualTo("New customer");
    }

    @Test
    void returns404WhenOfferIsMissing() {
        client.get()
                .uri("/offers/unknown")
                .exchange()
                .expectStatus().isNotFound();
    }

    @Test
    void readsOfferCollection() {
        client.get()
                .uri("/offers")
                .exchange()
                .expectStatus().isOk()
                .expectBodyList(OfferView.class)
                .hasSize(2);
    }
}
```

Here the test still bootstraps only the `offers` module via `@ApplicationModuleTest`; `WebTestClient` is bound to the WebFlux context in mock mode, **without opening an HTTP port**. The test exercises the WebFlux handler, decoder/encoder, and service within the initialized module.

**Note for Spring Boot 3.4:** `@AutoConfigureWebTestClient` in **mock** mode only supports WebFlux; it does not automatically bind `WebTestClient` to Spring MVC. If you try `@AutoConfigureWebTestClient` in a Servlet MVC `@ApplicationModuleTest(webEnvironment = MOCK)` and inject `WebTestClient`, you may hit a missing-bean error. For MVC, use `@AutoConfigureMockMvc`, and if you want the fluent client interface, switch to `MockMvcWebTestClient.bindTo(mvc)`.

### Manually Binding to a WebFlux ApplicationContext

When you need to create the client manually, you can use:

```java
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

WebTestClient client =
        WebTestClient.bindToApplicationContext(applicationContext)
                .build();
```

`applicationContext` must be a **WebFlux application context with proper WebFlux handler configuration**. This still runs without a network server. When you want Spring Boot's auto-configuration and customizers, prefer `@AutoConfigureWebTestClient`.

### When Handling Non-Terminating Data Streams

`expectBodyList(...)` suits a finite `Flux`. With **server-sent events** or infinite streaming responses, you cannot expect the client to collect the entire body and return. Instead, verify element counts or termination conditions via `returnResult(...)` and `StepVerifier`, or run a test against a real server if you need to verify network-level streaming behavior.

```java
// Illustrating how to test a finite response stream:
var result = client.get()
        .uri("/offers")
        .exchange()
        .expectStatus().isOk()
        .returnResult(OfferView.class);

reactor.test.StepVerifier.create(result.getResponseBody())
        .expectNextCount(2)
        .verifyComplete();
```

The snippet above can be used as a **separate test method** in `OffersReactiveHttpTests` after adding `reactor-test` to the test classpath. It applies to the example's finite `/offers` endpoint, not as a recipe for testing every infinite stream. For SSE, handle the `text/event-stream` media type and limit wait times/items to prevent hanging tests.

## 10. Using WebTestClient Against a Real HTTP Server

To verify the network layer, Servlet/Netty container, or behavioral differences between mock and server environments, you can use `RANDOM_PORT`.

Example **in the Spring MVC variant from sections 2–7**, placing a standalone test under `com.acme.bookstore.orders`:

```java
package com.acme.bookstore.orders;

import static org.mockito.BDDMockito.given;

import com.acme.bookstore.catalog.BookCatalog;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersLiveHttpTests {

    @LocalServerPort
    int port;

    @MockitoBean
    BookCatalog catalog;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();
    }

    @Test
    void placesOrderOverRealHttp() {
        given(catalog.available("isbn-7")).willReturn(true);

        client.post()
                .uri("/orders")
                .contentType(
                        org.springframework.http.MediaType.APPLICATION_JSON)
                .bodyValue(java.util.Map.of("isbn", "isbn-7"))
                .exchange()
                .expectStatus().isCreated()
                .expectBody()
                .jsonPath("$.id").isEqualTo("order-isbn-7");
    }
}
```

This test runs a **real server on a random port**, yet `@ApplicationModuleTest` still controls **module scope**. It does not automatically bootstrap every module in the application, provide a database, or turn the test into an end-to-end test across all external systems.

The `WebTestClient`/WebClient library must still be on the test classpath. In a Spring Boot 3 MVC project, you can add `testImplementation 'org.springframework:spring-webflux'`; doing so does not require bringing WebFlux into the production runtime.

### Comparing Three Client Approaches

| Test | Real HTTP Server? | Request-Handling Framework | Module Scope |
| --- | --- | --- | --- |
| `MockMvc` + `@ApplicationModuleTest` | No | Spring MVC via Servlet mocks | Per `@ApplicationModuleTest` |
| `MockMvcWebTestClient.bindTo(mvc)` | No | Same Spring MVC via `MockMvc` | Per `MockMvc` created from module context |
| WebFlux `WebTestClient` bound to context | No | Spring WebFlux handler chain | Per `@ApplicationModuleTest` |
| `WebTestClient.bindToServer()` + `RANDOM_PORT` | Yes | Real server/container of test app | Per `@ApplicationModuleTest` |

**When is a live server needed?** When testing container configuration, network-level filters, cookies/redirects/encoding over real HTTP, or certain streaming behaviors. For most mapping/JSON/validation tests of an MVC module, `MockMvc` is shorter and less resource-intensive.

## 11. Testing Security and Asynchronous Handling

### Protecting Authenticated Requests

When Spring Security is present in the application, `MockMvc` can pass through the configured Security filter chain. If an endpoint requires authentication and CSRF, a `POST` test must supply corresponding credentials:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

mvc.perform(post("/orders")
        .with(user("customer").roles("CUSTOMER"))
        .with(csrf())
        .contentType("application/json")
        .content("""
                {"isbn":"isbn-7"}
                """))
        .andExpect(status().isCreated());
```

This example assumes the endpoint permits the `CUSTOMER` role, the application context has the corresponding security filters, and the `catalog.available("isbn-7")` mock is stubbed to return true. `spring-security-test` is required on the test classpath. **Do not remove all filters or set `addFilters = false` just to turn a test from 403 into 201**, unless the explicit goal is testing the controller without security and dedicated security tests exist separately.

With WebFlux, security integrates via `SecurityWebFilterChain`, where simulating users/CSRF differs from Servlet `MockMvc`; see `SecurityMockServerConfigurers` in Spring Security Test. Do not apply Servlet `MockMvcRequestPostProcessors` to a WebFlux client.

### Asynchronous Spring MVC Controllers

If a controller returns `Callable` or `DeferredResult`, `MockMvc` may require **async dispatch**:

```java
// Example standalone endpoint in a Spring MVC controller:
@GetMapping("/health-async")
public java.util.concurrent.Callable<String> healthAsync() {
    return () -> "ready";
}
```

Test (in a class with `MockMvc mvc`):

```java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.request;

var result = mvc.perform(get("/orders/health-async"))
        .andExpect(request().asyncStarted())
        .andReturn();

mvc.perform(asyncDispatch(result))
        .andExpect(status().isOk())
        .andExpect(content().string("ready"));
```

The controller snippet above only illustrates MVC async behavior; **do not add it to the application if the exercise has no async endpoint**. When using `MockMvcWebTestClient`, Spring's test framework handles the corresponding async dispatch behind the adapter to verify the response.

## 12. Diagnosing Failing HTTP Tests

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Cannot inject `MockMvc` | Missing `@AutoConfigureMockMvc`, test not running a Servlet mock context | Check Spring MVC starter, annotation, `webEnvironment=MOCK` |
| Cannot inject `WebTestClient` in MVC MOCK | Boot 3.4 `@AutoConfigureWebTestClient` targets WebFlux mock | Use `MockMvcWebTestClient.bindTo(mvc)` or live-server client |
| `WebTestClient.bindToApplicationContext` does not handle MVC controller | Used WebFlux binding on Servlet MVC context | Use `MockMvcWebTestClient.bindToApplicationContext` or bind to `MockMvc` |
| POST returns 404 | Wrong route, controller not bootstrapped, test in wrong module package | Check request mapping, owning module, and test class package |
| POST returns 400 despite seemingly valid JSON | Validation failed, JSON binding error, mismatched fields | Inspect request/response and exception; check DTO and converters |
| POST returns 415 | Unsupported `Content-Type` | Use `application/json`, check message converters |
| POST returns 401/403 | Security or CSRF | Set up test user/principal and CSRF appropriately |
| POST returns 500 instead of 409 | Advice not scanned or exception differs from expected | Check `@RestControllerAdvice`, stack trace, mapping |
| `NoSuchBeanDefinitionException` for catalog API | `STANDALONE` bootstrap does not create external modules | Use `@MockitoBean` or deliberately expand mode |
| WebFlux test hangs/waits too long | Infinite body stream, uncompleted subscription, timeout too low | Bound the stream or use StepVerifier and deliberate timeouts |
| `WebTestClient` class missing at test runtime | WebFlux/client dependencies missing from test classpath | Declare matching test dependencies without mixing stacks |
| Controller test passes, yet database fails | HTTP test uses mocks and skips persistence | Add `@ApplicationModuleTest` with real persistence/Testcontainers and integration tests |

### Quick Debugging Workflow

1. **Identify the web stack:** Spring MVC/Servlet or WebFlux? Did you accidentally include both starters and cause Boot to pick a different stack?
2. **Check module scope:** Which package is the test under? Is `@ApplicationModuleTest` bootstrapping `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES`?
3. **Check the HTTP client:** `MockMvc`, WebFlux `WebTestClient`, `MockMvcWebTestClient` adapter, or live server?
4. **Read errors by layer:** 404 is routing, 400 is binding/validation, 401/403 is security, 409 is business logic, 5xx is system/unhandled exception.
5. **Check cross-module APIs:** Does the mock match the type? Was the module dependency scanned? Is there a boundary-violating reference into `internal`?
6. **Run architecture and runtime tests separately:** `verify()` checks static dependencies; HTTP tests check adapters; integration tests check database/events.

When suspecting an incorrect bootstrap, enable logging:

```properties
logging.level.org.springframework.modulith=DEBUG
```

This log shows which modules are included in the test run. Do not conclude "the context is right" solely because the HTTP status succeeded: inspect which modules were bootstrapped and verify the actual call path.

## 13. Combining Architecture Quality Gates and Runtime Testing

An endpoint might return 201 while the module still illegally depends on internal details of another module. Therefore, maintain an independent static verification test:

```java
// src/test/java/com/acme/bookstore/ModuleArchitectureTests.java
package com.acme.bookstore;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(BookstoreApplication.class).verify();
    }
}
```

Quality gates should have complementary layers:

| Test | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `ApplicationModules.verify()` | Boundaries and static dependencies satisfy verified rules | JSON binding or HTTP behavior |
| `MockMvc` in module test | Spring MVC routing, validation, status/JSON, internal service | Real HTTP server, database when mocked |
| WebFlux `WebTestClient` in module test | Reactive handlers, codecs, and matching body publishers | Real network behavior if bound to mock |
| `WebTestClient.bindToServer()` | HTTP exchange over a real server for the test scope | Modules/external systems not bootstrapped |
| Event tests | Publishers and listeners handle events properly in test scope | Does not automatically replace end-to-end |
| Database/integration tests | Repositories, transactions, and real connectivity per test config | Does not automatically enforce all module rules |

With Maven/Gradle configured for JUnit 5:

```bash
./gradlew test
```

Or:

```bash
./mvnw test
```

If the project separates HTTP integration tests into a distinct task/source set, CI must run **both the architecture test and required integration groups**, not just one. In particular, tests using real databases, Testcontainers, or brokers may require a compatible CI environment.

A passing HTTP response does not prove `OrderPlaced` was published and received, nor does it confirm the order-writing transaction committed. Those guarantees require assertions from corresponding event module tests and database/integration tests.

## 14. Hands-On Exercise

**Scenario:** The Bookstore application has an `orders` module with an HTTP adapter and a `catalog` module containing an inventory-check API. The team wants to test the order-creation endpoint without bootstrapping the entire system, while learning how to pick clients for both web stacks.

**Part A — Spring MVC and MockMvc:**

1. Create the MVC structure from sections 2–3, adding `spring-boot-starter-web`, validation, and appropriate test dependencies.
2. Create `OrdersMvcHttpTests` in package `com.acme.bookstore.orders`, annotated with `@ApplicationModuleTest` and `@AutoConfigureMockMvc`.
3. Use `@MockitoBean BookCatalog`, send a JSON POST with `MockMvc`, and assert HTTP 201 and `$.id`.
4. Add HTTP 400 for a blank ISBN and HTTP 409 for an unavailable book; verify the 400 case does not invoke catalog.
5. Use `MockMvcWebTestClient.bindTo(mvc)` to verify the same 201 contract with `WebTestClient` syntax. Explain why the app is still MVC here.
6. If Security is enabled, add authenticated requests and CSRF to the tests per the app's real policy.

**Part B — Spring WebFlux (in a separate project variant):**

7. Use the WebFlux starter and create module `offers`, `OfferQuery`, `OfferQueryService`, and `OfferController` per section 8.
8. Annotate with `@ApplicationModuleTest` and `@AutoConfigureWebTestClient`; call `GET /offers/promo-a`, `GET /offers/unknown`, and `GET /offers`.
9. Verify HTTP 200/404, JSONPath, and element count via `expectBodyList`. Try `returnResult` with `StepVerifier` if `reactor-test` is added.

**Part C — Scope and quality gates:**

10. Run `ApplicationModules.of(BookstoreApplication.class).verify()`; intentionally add a reference from `orders` into `catalog.internal` on a test branch, observe the violation, then revert it.
11. Compare results/resources between `MockMvc` in `STANDALONE` and `WebTestClient.bindToServer()` with `RANDOM_PORT`.
12. Add separate event/database tests if the production scenario uses repositories and publishes events.

**Completion criteria:** You can send HTTP requests via the right tool, verify both status and body, distinguish the MVC bridge from WebFlux, explain mock context vs. live server, use mocks at module boundaries, and integrate the tests into CI.

## 15. Self-Check Questions

1. What mechanism does `MockMvc` use to call Spring MVC controllers without opening a TCP port?
2. For Spring MVC `@ApplicationModuleTest(webEnvironment = MOCK)`, why is `@AutoConfigureMockMvc` usually also needed?
3. Why shouldn't you assume `@AutoConfigureWebTestClient` automatically creates a client for an MVC mock context in Spring Boot 3.4?
4. What is the difference between `MockMvcWebTestClient.bindTo(mvc)` and `WebTestClient.bindToApplicationContext(context)`?
5. What does `WebTestClient.bindToServer()` with `RANDOM_PORT` verify that a mock client does not directly verify?
6. Why should a POST test returning 400 assert that the `BookCatalog` mock was never invoked?
7. If POST returns 403 in an app with Spring Security, what should you check before modifying the controller?
8. When is `expectBodyList(OfferView.class)` unsuitable for a WebFlux endpoint?
9. If HTTP tests via `MockMvc` pass while `verify()` reports an invalid dependency, which result should you trust and what should you fix?
10. Is HTTP 201 enough to confirm events were handled and the database transaction committed?

## Summary

To **call controllers in web module tests**, first choose the right web stack and `@ApplicationModuleTest` scope. For **Spring MVC**, use `@AutoConfigureMockMvc` and `MockMvc.perform(...)` to test routing, JSON, validation, and business errors; if you want `WebTestClient` syntax on an MVC mock context, use **`MockMvcWebTestClient`**. For **Spring WebFlux**, use `@AutoConfigureWebTestClient` or bind `WebTestClient` to the WebFlux context to test reactive controllers; when you need to test a real HTTP server, switch to `RANDOM_PORT` and `bindToServer()`. Keep cross-module dependencies mocked or intentionally bootstrapped. In CI, combine HTTP tests with **`ApplicationModules.verify()`**, `@ApplicationModuleTest`, event tests, and database tests to protect both **architectural boundaries** and **runtime behavior**.

### References

- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Spring Framework — WebTestClient (MVC and WebFlux)](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [Spring Framework — MockMvcWebTestClient API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/web/servlet/client/MockMvcWebTestClient.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Boot 3.4 — AutoConfigureWebTestClient API](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/autoconfigure/web/reactive/AutoConfigureWebTestClient.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — ApplicationModuleTest API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
