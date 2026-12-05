# WebBootstrap for Modules with Web Adapters in Spring Modulith

## 1. Goal of Testing Modules with Web Adapters

In a Spring Modulith application, a business module like `order` can contain both **use cases** (order processing logic) and **web adapters** (REST controllers translating HTTP requests into use-case calls). To verify this module, unit testing `OrderService` alone is not enough: you also need to verify request mapping, JSON binding, HTTP status codes, and how the controller collaborates with the service.

Conversely, bootstrapping the entire application with `@SpringBootTest` for every HTTP check can pull in unrelated modules like `billing` or `reporting`. **`@ApplicationModuleTest` lets you initialize an application context along module boundaries while configuring the web environment to test HTTP adapters.**

In the lesson title, **WebBootstrap** is a descriptive term for bootstrapping a module to test web adapters. It is **not** the name of an annotation or `BootstrapMode` value published by Spring Modulith. The actual API used in practice is `@ApplicationModuleTest` with the `webEnvironment` attribute, paired with Spring Boot HTTP testing tools such as `MockMvc`.

This lesson belongs to the **ApplicationModuleTest** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** curriculum. The overall goal of the module is verifying application boundaries with `ApplicationModules`, dependency rules, event and database testing, and introducing CI quality gates to detect invalid dependencies and regressions.

After this lesson, you will be able to:

- Distinguish **module loading mode** (`BootstrapMode`) from **web environment** (`SpringBootTest.WebEnvironment`).
- Use `@ApplicationModuleTest` and `@AutoConfigureMockMvc` to test REST endpoints inside a module without opening a network port.
- Explain when to use `MOCK`, `RANDOM_PORT`, `DEFINED_PORT`, or `NONE`.
- Verify web adapter boundaries, handle external module dependencies, and organize API/security/event tests in CI.

## 2. Two Independent Configuration Axes: Module and Web Environment

`@ApplicationModuleTest` builds on `@SpringBootTest` mechanics and supports **two separate option groups**:

| Group | Attribute / API | Question to answer |
| --- | --- | --- |
| **Module scope** | `mode = BootstrapMode.STANDALONE` | Which *business application modules* are loaded into the context? |
| **Module scope** | `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`, `extraIncludes` | Are real beans from dependent or explicitly added modules required? |
| **Web environment** | `webEnvironment = SpringBootTest.WebEnvironment.MOCK` | Should a mock web application context be created to test HTTP without running a real server? |
| **Web environment** | `RANDOM_PORT`, `DEFINED_PORT`, `NONE` | Should an HTTP server listen on a real port, or is no web runtime needed? |

For example, a REST test class can simultaneously select **the `order` module in `STANDALONE`** and **the `MOCK` web environment**:

```java
package com.example.shop.order.web;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.STANDALONE,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
class OrderWebBootstrapTests {
    // @Test methods added in the hands-on section.
}
```

These two choices have distinct effects: `mode` determines which business modules are scanned; `webEnvironment` determines the web infrastructure characteristics initialized by Spring Boot Test. Switching to `RANDOM_PORT` **does not** automatically load every module in the application. Switching to `DIRECT_DEPENDENCIES` **does not** automatically start a real HTTP server.

For Spring MVC, `webEnvironment = MOCK` is the **default** of `@ApplicationModuleTest`, so you may omit this attribute if desired. When using `MockMvc`, configure it explicitly with `@AutoConfigureMockMvc` and ensure the Spring MVC test dependency is present.

## 3. `WebEnvironment` Values and How to Choose

`webEnvironment` takes Spring Boot's `SpringBootTest.WebEnvironment` enum. Spring Modulith does not define a separate web enum.

| Value | Context and server | Typical testing tool | When to use |
| --- | --- | --- | --- |
| `MOCK` *(default)* | Creates a mock web application context when a web stack is present; **does not start a real server** | `MockMvc` with Spring MVC | Testing routing, JSON, statuses, filters, and controller/service collaboration within a module |
| `RANDOM_PORT` | Starts an embedded web server on a **random port** | HTTP client sending real requests | Testing network HTTP behavior, servlet/web server config, and runtime filters |
| `DEFINED_PORT` | Starts a web server on a configured port (`server.port` or default) | HTTP client sending real requests | Only when a fixed port is strictly required; prone to port conflicts in CI |
| `NONE` | Creates a context without a web environment | Bean/service assertions | Testing modules that need no HTTP runtime |

These values describe Spring Boot Test modes, **not** Spring Modulith's `STANDALONE`, `DIRECT_DEPENDENCIES`, or `ALL_DEPENDENCIES` modes.

```mermaid
flowchart TD
    A[Need to test the module's web adapter?] --> B{Need a real HTTP server?}
    B -->|No| C[MOCK + AutoConfigureMockMvc]
    B -->|Yes| D[RANDOM_PORT + HTTP client]
    A -->|No, only checking beans| E[NONE or default module test]
    C --> F[Select BootstrapMode per dependencies]
    D --> F
    E --> F
    F --> G[Assert behavior and module boundaries]
```

**Note:** With `MOCK`, requests sent via `MockMvc` execute inside the test process without crossing a real socket. Results validate Spring MVC controllers and the mocked web stack; they **do not prove** reverse proxy setup, TLS, network connectivity, or production embedded server characteristics.

## 4. Hands-On Example: Web Adapter for the `order` Module

We will build a `POST /orders` API that accepts JSON `sku` and `quantity`, invokes a use case in `order`, returns HTTP `201 Created`, and publishes an `OrderPlaced` domain event.

The example uses **Spring MVC on Spring Boot 3.5.x, Spring Modulith 1.4.x, JUnit Jupiter, AssertJ, and MockMvc**. The `@AutoConfigureMockMvc` import below targets **Spring Boot 3.x**. In **Spring Boot 4.x**, this annotation moved to `org.springframework.boot.webmvc.test.autoconfigure` and the project needs the corresponding MVC test dependency; check section 9 before copying the code.

### 4.1. Module structure

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── order/
│   │   ├── OrderService.java
│   │   ├── OrderPlaced.java
│   │   └── web/
│   │       └── OrderController.java
│   └── reporting/
│       └── ReportService.java
└── test/java/com/example/shop/
    └── order/
        └── web/
            └── OrderWebIntegrationTests.java
```

`order.web` is a **sub-package of the `order` module**, not a separate application module under default module detection. A test class placed in `com.example.shop.order.web` still resolves `order` as the target module.

Place the application class in the root package:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### 4.2. Required dependencies

Example with Maven and Spring Boot 3.x:

```xml
<!-- Assuming the project manages Boot/Modulith versions via an appropriate BOM. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

The web starter provides Spring MVC and JSON serialization; the test starters provide JUnit, AssertJ, `MockMvc`, and Spring Modulith test support. If the application uses WebFlux instead of Spring MVC, choose appropriate testing tools and configuration rather than copying the `MockMvc` example verbatim.

### 4.3. Write the use case and domain event

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        UUID orderId = UUID.randomUUID();
        // Simplified example: a real system also persists order state.
        events.publishEvent(new OrderPlaced(orderId, sku, quantity));
        return orderId;
    }
}
```

The use case knows nothing about HTTP: it takes Java parameters, validates minimal rules, and publishes an event. This allows `order` to be invoked from a REST adapter, scheduled job, or event listener without depending on Spring MVC.

### 4.4. Write the REST controller as a web adapter

File `src/main/java/com/example/shop/order/web/OrderController.java`:

```java
package com.example.shop.order.web;

import java.util.UUID;
import com.example.shop.order.OrderService;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> place(@RequestBody PlaceOrderRequest request) {
        UUID id = orders.place(request.sku(), request.quantity());
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new OrderResponse(id.toString(), "ACCEPTED"));
    }

    public record PlaceOrderRequest(String sku, int quantity) {}

    public record OrderResponse(String orderId, String status) {}
}
```

This is a thin adapter: it accepts JSON, delegates to `OrderService`, and returns a response and HTTP status. Making the nested records public allows Jackson to serialize/deserialize JSON in this example. It **does not yet include** `@Valid`, an exception handler, or persistence; HTTP 400 error cases and transactions must be configured properly before writing corresponding assertions.

### 4.5. Verify requests and responses with `MockMvc`

File `src/test/java/com/example/shop/order/web/OrderWebIntegrationTests.java`:

```java
package com.example.shop.order.web;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.web.servlet.MockMvc;
import com.example.shop.order.OrderPlaced;

@ApplicationModuleTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class OrderWebIntegrationTests {

    @Autowired MockMvc mvc;

    @Test
    void createsOrderAndPublishesEvent(PublishedEvents events) throws Exception {
        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-01","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("ACCEPTED"))
            .andExpect(jsonPath("$.orderId").isNotEmpty());

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::sku, "SKU-01"))
                .hasSize(1);
    }
}
```

What is verified:

1. The test class belongs to package `order.web`, so the target module is `order`.
2. `@ApplicationModuleTest` builds a context with real `order` module beans in `STANDALONE` mode and `MOCK` web environment.
3. `@AutoConfigureMockMvc` configures `MockMvc` to simulate requests through Spring MVC, including request mapping, JSON binding, and response serialization.
4. Assertions check HTTP `201`, JSON fields `status` and `orderId`, plus the published business event with the matching `sku`.

Since no real HTTP port is opened, this is a **module integration test at the MVC boundary**, not an end-to-end network test. Expected results assume no security filter or other configuration blocks `POST /orders`; if the project enables Spring Security, see section 8.

## 5. From Web Adapters to Dependencies in Other Modules

Suppose `OrderService` needs to check stock through `inventory`'s public API `InventoryAvailability`. A `STANDALONE` module test may then fail with `UnsatisfiedDependencyException` because the real implementation of `InventoryAvailability` is not loaded.

Two sensible approaches exist depending on your goal:

**Test `order` HTTP behavior in isolation:** Keep `STANDALONE` and mock the external API. With Spring Framework 6.2+:

```java
package com.example.shop.order.web;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrderWebWithInventoryMockTests {

    @MockitoBean InventoryAvailability inventory;

    // Add @Autowired MockMvc and @Test with given(...).willReturn(...).
}
```

The `InventoryAvailability` interface here is an **extended example not yet declared in the `OrderService` sample from section 4**. To run this test, actually add the interface and corresponding constructor dependency to the application. The mock controls external module responses while `order`'s controller and service remain real beans.

**Test HTTP together with the direct dependency's real implementation:** Select `mode = BootstrapMode.DIRECT_DEPENDENCIES` when the module model confirms `order → inventory`:

```java
@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class OrderWebWithInventoryIntegrationTests {
    // Integration test covering HTTP + order service + inventory service.
}
```

In a real Java file, this snippet requires importing `ApplicationModuleTest`, `ApplicationModuleTest.BootstrapMode`, `SpringBootTest`, and `AutoConfigureMockMvc`. Widening the mode may cause the context to need `inventory`'s database/schema or infrastructure; that is an intentional consequence of multi-module integration testing.

**Key takeaway:** A web adapter lives inside `order`, yet having a REST controller grants no automatic permission to access internal beans of another module. Dependencies must be valid and verified by `ApplicationModules`.

## 6. When You Need a Real HTTP Server: `RANDOM_PORT`

For scenarios that must verify HTTP behavior through an embedded server, choose:

```java
package com.example.shop.order.web;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderRealHttpTests {
    // Use an HTTP client to send requests to the server on a random port.
}
```

With `RANDOM_PORT`, Spring Boot starts a real server on an available port. Use `@LocalServerPort` with an HTTP client compatible with your Spring Boot version (or `java.net.http.HttpClient`) to send requests. Keep in mind:

- `RANDOM_PORT` **does not widen** `BootstrapMode`: business module scope is still governed by `mode` and `extraIncludes`.
- Requests cross a real HTTP connection, so tests can verify server-dependent behavior that `MockMvc` does not cover.
- In Spring Boot 4, auto-configuration of test HTTP clients such as `TestRestTemplate` changed compared to 3.x; check dependencies and new annotations rather than assuming clients are always auto-injected.
- Real-server tests usually consume more resources than `MockMvc`. In CI, prefer `RANDOM_PORT` over `DEFINED_PORT` to reduce port collision risks when tests run in parallel.

When a module requires a real broker, database, TLS, or reverse proxy, you must still provision/configure that infrastructure; `RANDOM_PORT` only governs how the embedded web server starts in the test process, rather than supplying a full production environment.

## 7. Combining Module Slicing with Spring MVC Slicing

`@ApplicationModuleTest` supports testing **multiple layers within one module** (controller → service → repository if present). When you only want to verify controller mapping/serialization, you can use a **Spring MVC horizontal slice** via `@WebMvcTest`.

Spring Modulith provides `@ModuleSlicing` to pair **module-level vertical slicing** with Spring Boot slice tests. This fits testing a real controller with a mocked service:

```java
package com.example.shop.order.web;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import com.example.shop.order.OrderService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.modulith.test.ModuleSlicing;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ModuleSlicing
@WebMvcTest(OrderController.class)
class OrderControllerSliceTests {

    @Autowired MockMvc mvc;
    @MockitoBean OrderService orders;

    @Test
    void mapsRequestAndSerializesResponse() throws Exception {
        UUID id = UUID.fromString("00000000-0000-0000-0000-000000000123");
        given(orders.place("SKU-01", 2)).willReturn(id);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"sku":"SKU-01","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").value(id.toString()));
    }
}
```

This example uses the Spring Boot **3.x** namespace for `@WebMvcTest` and Spring Framework 6.2+ for `@MockitoBean`; on Boot 4, update the `@WebMvcTest` import. `@WebMvcTest` already auto-configures `MockMvc`, so adding `@AutoConfigureMockMvc` on this class is unnecessary.

| Goal | Suitable testing approach |
| --- | --- |
| Controller and HTTP contract only; mocked service | `@ModuleSlicing` + `@WebMvcTest` + mock service |
| Controller together with real service inside **one module** | `@ApplicationModuleTest` + `@AutoConfigureMockMvc` |
| HTTP integration through a real server still scoped to a module | `@ApplicationModuleTest(webEnvironment = RANDOM_PORT)` |
| HTTP integration across multiple business modules | `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES/ALL_DEPENDENCIES)` with matching web environment |

A green controller slice test does not prove services, transactions, or domain events work properly. Therefore, keep full module tests for critical flows.

## 8. Real-World Web Adapters: Validation, Security, Exceptions, and Transactions

**Validation and HTTP errors.** The sample code in section 4 only covers the happy path. An `IllegalArgumentException` from a use case does not automatically become HTTP `400 Bad Request` in every configuration; to test status 400, add explicit request constraints (such as `@Valid`, `@NotBlank`, `@Min(1)` with the validation starter) or a `@RestControllerAdvice` mapping domain errors to HTTP responses. Only then write assertions for the error body and status. Never write a test expecting 400 unless the adapter defines that error contract.

**Spring Security.** If the application includes Spring Security, filters may reject `POST /orders` with `401`/`403` before reaching the controller. With `MockMvc`, use `spring-security-test`, `@WithMockUser`, and `SecurityMockMvcRequestPostProcessors.csrf()` matching your real security configuration. `@AutoConfigureMockMvc(addFilters = false)` can help tests focused solely on mappings, yet it **bypasses security filter verification**; write dedicated tests whenever authorization is required for an endpoint.

**External module dependencies.** An `order` web adapter should not call directly into `inventory.internal`. If a controller needs data from another module, prefer placing that rule in the use case and calling a valid module API. In `STANDALONE`, mock/fake external APIs or load real dependencies intentionally; do not use `ALL_DEPENDENCIES` as a cure-all for missing beans.

**Transactions and databases.** If `OrderService` persists orders via a repository, module tests need a datasource, schema/migrations, and appropriate data. `MockMvc` runs inside the test process without substituting for a database. With `RANDOM_PORT`, requests typically run on a separate server thread, so test-transaction rollbacks do not automatically roll back side effects. Plan data cleanup and transaction boundaries when asynchronous event listeners are involved.

**Domain events.** `PublishedEvents` tells you an event was published during the test. It does not prove a listener in another module received it and updated the database successfully. If the goal is testing asynchronous handling outcomes, consider `Scenario` and select an appropriate scope to load listeners.

## 9. Spring Boot 3.x vs. 4.x Compatibility Notes

The Java examples above use Spring Boot 3.x imports. When upgrading to Spring Boot 4.x, Spring Boot reorganized several web testing packages:

| Component | Spring Boot 3.x | Spring Boot 4.x |
| --- | --- | --- |
| `@AutoConfigureMockMvc` | `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc` | `org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc` |
| `@WebMvcTest` | `org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest` | `org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest` |
| MVC test dependency | Typically included via `spring-boot-starter-test` / related starters | Ensure the MVC test module/starter is present, e.g. `spring-boot-starter-webmvc-test` |

`@ApplicationModuleTest` and `@ModuleSlicing` remain in `org.springframework.modulith.test`, while `MockMvc` stays in `org.springframework.test.web.servlet`. When copying examples, check the **actual versions** used by your application and Spring Modulith to avoid import errors or missing test auto-configuration.

## 10. Diagnosing Web Bootstrap Errors

| Symptom | What to check first | Resolution |
| --- | --- | --- |
| Cannot inject `MockMvc` | Was `@AutoConfigureMockMvc` added? Is Spring MVC test dependency present? | Add matching annotation/dependency; ensure `webEnvironment = MOCK` |
| Endpoint returns `404` | Is the controller package inside the loaded module? Are `@RequestMapping`/HTTP method right? | Check target module, `@RestController`, mappings, and handler mapping logs |
| Endpoint returns `401` or `403` | Security filters, authentication, and CSRF for POST | Configure user/role/token and CSRF in tests; test access control separately |
| Endpoint returns `400` | JSON type mismatch, request binding, or validation | Inspect payload, `Content-Type`, DTO fields, and validation constraints |
| Endpoint returns `500` | Exception from service, missing dependency, data error | Read root cause exception; add exception handler if HTTP contract expects it |
| Context fails with `UnsatisfiedDependencyException` | Controller/service needs a bean outside `STANDALONE` | Mock external API or widen mode according to test goals |
| `RANDOM_PORT` fails to bind | Web starter/server, port, profile, runtime config | Check dependencies and web server logs; avoid `DEFINED_PORT` in CI unnecessarily |
| JPA test reports schema/datasource error | Persistence infrastructure and entity scanning within module scope | Prepare appropriate schema/migrations and test datasource |
| `@ModuleSlicing`/`@WebMvcTest` misses service | MVC slice does not load business services by default | Mock the service or switch to `@ApplicationModuleTest` if real beans are needed |

To observe how Spring Modulith selects modules and restricts scanning, enable:

```properties
logging.level.org.springframework.modulith=DEBUG
```

Logs describe the target module, loaded modules, and component/entity scanning adjustments. Exact log strings vary by version. With MockMvc, `.andDo(print())` in tests helps inspect requests, responses, and selected handlers; enable verbose output only while diagnosing.

## 11. Preserving Architectural Boundaries and Setting CI Quality Gates

A working web adapter does not prove the module structure is valid. For example, a controller could sneak in a dependency on an internal class of `inventory`; a test with a widened context might still pass while module rules are broken. Separate an architecture verification test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void applicationModulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks structural/dependency constraints across modules. `@ApplicationModuleTest` also supports `verifyAutomatically` (defaulting to `true` in current APIs), yet a dedicated architecture test keeps quality gate results clear when CI runs only a subset of integration tests.

A sound test suite for a module with web adapters typically includes: **unit tests** for pure business logic, **MVC slice tests** for mapping/validation/security, **module integration tests** for HTTP + service + event/repository in `STANDALONE`, and **selected multi-module or real-server integration tests** when needed. CI should run architecture verification alongside them to prevent boundary regressions even when endpoints still return expected HTTP responses.

## 12. Practice Exercises

1. Add `GET /orders/{id}` to the `order` module. Write an `@ApplicationModuleTest` + `MockMvc` test verifying the JSON response and HTTP `404` for a missing ID; define the 404 handler/logic before writing assertions.
2. Add `@Valid` and the validation starter to `PlaceOrderRequest`; write a `POST /orders` test with an invalid `quantity` checking the error body and status `400`.
3. Enable Spring Security and write two tests: unauthenticated requests are rejected, while requests with a valid role and proper CSRF token succeed.
4. Have `order` depend on a public API of `inventory`. Compare a `STANDALONE` + `@MockitoBean` web test against a `DIRECT_DEPENDENCIES` test using the real implementation.
5. Switch the same test from `webEnvironment = MOCK` to `RANDOM_PORT`. Analyze differences in HTTP transport, runtime, and transactional data cleanup.
6. Write a `@ModuleSlicing` + `@WebMvcTest` test for the controller, then compare the evidence obtained against an `@ApplicationModuleTest` using the real service.
7. Introduce an illegal dependency into another module's `internal` package, run `ApplicationModules.verify()` in CI, and check whether the quality gate blocks the violation even though the MockMvc test might still pass.

**Takeaway:** Testing the web adapter of a Spring Modulith module requires choosing **module boundaries** and **web environment** independently. Use `@ApplicationModuleTest` + `@AutoConfigureMockMvc` to test HTTP inside the module context without opening a network port; choose `RANDOM_PORT` only when a real HTTP server is genuinely needed. Combine request/response, service, event, persistence tests, and `ApplicationModules.verify()` to protect both web contracts and application architecture in CI.

### References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — `ApplicationModuleTest` (`webEnvironment`, `mode`, `extraIncludes`)](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Boot 3.5 API — `WebMvcTest`](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/web/servlet/WebMvcTest.html)
- [Spring Boot 4 API — `AutoConfigureMockMvc`](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/webmvc/test/autoconfigure/AutoConfigureMockMvc.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
