# Slice Testing Adapter Layers Inside a Module

> **Chapter:** Test types  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Topic:** Testing an infrastructure slice of a Spring Modulith application module using Spring Boot test slices.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify which adapters should be tested with slice tests and choose the right annotation such as `@WebMvcTest`, `@DataJpaTest`, `@JsonTest`, or `@RestClientTest`.
- Write tests for a web adapter with `MockMvc`, checking status codes, JSON payloads, and data mapping without starting the full application.
- Write tests for a persistence adapter using the JPA slice, checking queries, entity-to-domain mapping, and behavior when data does not exist.
- Control each slice's dependencies intentionally using mocks, stubs, or `@Import`.
- Distinguish slice tests from pure Java unit tests, `@ApplicationModuleTest`, and architecture verification via `ApplicationModules.verify()`.
- Place appropriate tests into a CI quality gate to catch adapter regressions while enforcing cross-module dependency rules.

**Key point:** In Spring Modulith, adapters expose a module to HTTP, databases, JSON, or external systems. A **slice test** initializes only the Spring infrastructure required for the adapter's technology, enabling precise verification of how the adapter transforms data and interacts with related components. A slice test does *not* by itself verify the full behavior or architectural boundaries of an application module.

## 2. What Is a Slice Test and Where Does It Fit in Module Architecture?

An application module typically contains business logic and adapter layers responsible for communicating with the outside world. For example, the `ordering` module receives HTTP requests, invokes an application port, and queries data through JPA:

~~~text
com.acme.shop
├── ShopApplication.java                    # @SpringBootApplication
└── ordering                               # application module
    ├── OrderQuery.java                    # module API/port
    ├── OrderSummary.java                  # business DTO
    └── internal                           # internal implementation
        ├── web
        │   └── OrderController.java       # inbound HTTP adapter
        └── persistence
            ├── OrderJpaEntity.java
            ├── OrderJpaRepository.java
            └── JpaOrderQuery.java         # outbound JPA adapter
~~~

Runtime call diagram:

~~~mermaid
flowchart LR
    Client["HTTP client"] --> W["OrderController<br/>web adapter"]
    W --> P["OrderQuery<br/>port"]
    P -. "implemented by" .-> A["JpaOrderQuery<br/>persistence adapter"]
    A --> R["OrderJpaRepository"]
    R --> DB[("Database")]
~~~

In Spring Modulith, the root package `com.acme.shop.ordering` is the module's default public API; subpackages such as `internal.web` and `internal.persistence` are internal implementation. Internal classes within the **same** module may collaborate with one another, but other modules must not arbitrarily access those internal packages. If other packages need to be exposed, explicit named interfaces must be designed and dependency rules verified.

**Common test slices:**

| Adapter under test | Slice test | Components focused on | Not tested by default |
| --- | --- | --- | --- |
| HTTP MVC controller | `@WebMvcTest` | Routing, validation, HTTP status, request/response body, loaded MVC advice/filters | Real business services, JPA, entire module |
| JPA repository/adapter | `@DataJpaTest` | Entity mapping, Spring Data repositories, queries, and JPA-layer transactions | HTTP, full application flow, default production DB |
| JSON serialization | `@JsonTest` | JSON mapper, serializers/deserializers | HTTP routing and business processing |
| HTTP client adapter | `@RestClientTest` | HTTP client, request/response mapping with an appropriate mock server | Real connection to external services |
| JDBC adapter | `@JdbcTest` or equivalent slice | JDBC, SQL, database configuration included in the slice | MVC, beans outside the slice |

Slice tests still initialize a Spring context, but a **smaller context** than `@SpringBootTest`. Each annotation loads only the pieces relevant to the slice, so a dependency of the adapter may not exist in the test context even though it exists in the running application. This is intentional behavior, and we supply those dependencies using mocks, fakes, or by importing only the specific required components.

## 3. Example 1: Testing a Web Adapter with @WebMvcTest

Suppose the `GET /api/orders/{id}` endpoint must return order details as JSON. If the ID is not found, the controller returns `404 Not Found`. The controller only translates HTTP data into a port call; business policy belongs elsewhere in the module.

### 3.1. Adapter Input Contract

**`src/main/java/com/acme/shop/ordering/OrderSummary.java`**

~~~java
package com.acme.shop.ordering;

public record OrderSummary(String id, String customerId) {}
~~~

**`src/main/java/com/acme/shop/ordering/OrderQuery.java`**

~~~java
package com.acme.shop.ordering;

import java.util.Optional;

public interface OrderQuery {
    Optional<OrderSummary> findById(String id);
}
~~~

This is an example read port for order data inside the `ordering` module. Placing this interface in the API package is a design choice for this illustrative scenario; in a real system, public API visibility should be based on cross-module contracts.

### 3.2. Web Adapter

**`src/main/java/com/acme/shop/ordering/internal/web/OrderController.java`**

~~~java
package com.acme.shop.ordering.internal.web;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.acme.shop.ordering.OrderQuery;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderQuery query;

    OrderController(OrderQuery query) {
        this.query = query;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderResponse> findById(@PathVariable("id") String id) {
        return query.findById(id)
                .map(order -> ResponseEntity.ok(
                        new OrderResponse(order.id(), order.customerId())))
                .orElseGet(() -> ResponseEntity.notFound().build());
    }

    public record OrderResponse(String id, String customerId) {}
}
~~~

The controller resides in `internal.web`; its test is placed in the same package so it can access the package-private class and constructor. The response DTO is declared as a `record`. With modern Spring MVC, Jackson can serialize records with public components.

### 3.3. Writing a Test That Loads Only the Web Slice

**`src/test/java/com/acme/shop/ordering/internal/web/OrderControllerWebTest.java`**

~~~java
package com.acme.shop.ordering.internal.web;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import com.acme.shop.ordering.OrderQuery;
import com.acme.shop.ordering.OrderSummary;

@WebMvcTest(OrderController.class)
class OrderControllerWebTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OrderQuery query;

    @Test
    void returns_order_as_json_when_found() throws Exception {
        when(query.findById("ORD-001")).thenReturn(
                Optional.of(new OrderSummary("ORD-001", "CUS-007")));

        mvc.perform(get("/api/orders/{id}", "ORD-001"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value("ORD-001"))
                .andExpect(jsonPath("$.customerId").value("CUS-007"));

        verify(query).findById("ORD-001");
    }

    @Test
    void returns_404_when_order_does_not_exist() throws Exception {
        when(query.findById("ORD-404"))
                .thenReturn(Optional.empty());

        mvc.perform(get("/api/orders/{id}", "ORD-404"))
                .andExpect(status().isNotFound());
    }
}
~~~

**Mechanism:**

1. `@WebMvcTest(OrderController.class)` restricts the test scope to Spring MVC, including the specified controller and web components applicable to the slice.
2. `MockMvc` simulates HTTP requests and dispatches them through Spring MVC without starting a real HTTP server.
3. `@MockitoBean` creates/replaces the `OrderQuery` bean in the test context, avoiding pulling the JPA adapter and database into the web slice.
4. `when(...).thenReturn(...)` sets up test data; `jsonPath` and `status` verify the HTTP contract. Use `verify(...)` only when you need to ensure the controller passed the exact ID to the port.

**Version note:** `@MockitoBean` is part of Spring Framework 6.2+ (commonly used with Spring Boot 3.4+). On Spring Boot 3.2/3.3, an equivalent example may use `@MockBean` from `org.springframework.boot.test.mock.mockito.MockBean`. Do not use both annotations together. Choose based on your actual version and supported project API.

**If the application uses Spring Security:** the web slice may load security filters and return `401` or `403` if requests are not authenticated/authorized. In that case, configure the proper security context for the test (e.g., `@WithMockUser` when `spring-security-test` is present), or intentionally test the security response. Only disable filters if **security is genuinely out of scope** for the test and that decision is clearly documented. The GET endpoint in this example assumes the caller has access.

### 3.4. Improving Web Slice Quality

Add tests covering the actual endpoint contract:

| Scenario | Recommended assertions |
| --- | --- |
| Resource exists | `200`, JSON structure, fields, and values |
| Resource does not exist | `404`, body matching contract |
| Invalid input | `400` when validation or controller advice handles it |
| Unauthorized/unauthenticated user | `401`/`403` depending on security policy |
| API changes a field or data type | JSON test fails and reports contract mismatch |

For endpoints that accept a request body, add serialization/deserialization, `Content-Type`, and `@Valid` validation tests. Do not assert only `200`: a controller can return `200` while emitting JSON with missing fields, wrong IDs, or the wrong shape.

## 4. Example 2: Testing a Persistence Adapter with @DataJpaTest

The web test above proves the translation from HTTP request to `OrderQuery`. It does **not** prove that `JpaOrderQuery` finds the right data. To test the JPA adapter, use another slice with entities, repositories, and a test database.

### 4.1. Entity and Spring Data Repository

**`src/main/java/com/acme/shop/ordering/internal/persistence/OrderJpaEntity.java`**

~~~java
package com.acme.shop.ordering.internal.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
class OrderJpaEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String externalId;

    @Column(nullable = false)
    private String customerId;

    protected OrderJpaEntity() {
        // JPA requires a no-argument constructor.
    }

    OrderJpaEntity(String externalId, String customerId) {
        this.externalId = externalId;
        this.customerId = customerId;
    }

    String getExternalId() {
        return externalId;
    }

    String getCustomerId() {
        return customerId;
    }
}
~~~

**`src/main/java/com/acme/shop/ordering/internal/persistence/OrderJpaRepository.java`**

~~~java
package com.acme.shop.ordering.internal.persistence;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

interface OrderJpaRepository extends JpaRepository<OrderJpaEntity, Long> {
    Optional<OrderJpaEntity> findByExternalId(String externalId);
}
~~~

For Spring Boot 3+, JPA uses the `jakarta.persistence` package. If a project uses an older version, imports and dependencies must be adjusted accordingly.

### 4.2. Adapter Implementing the Port

**`src/main/java/com/acme/shop/ordering/internal/persistence/JpaOrderQuery.java`**

~~~java
package com.acme.shop.ordering.internal.persistence;

import java.util.Optional;

import org.springframework.stereotype.Repository;

import com.acme.shop.ordering.OrderQuery;
import com.acme.shop.ordering.OrderSummary;

@Repository
class JpaOrderQuery implements OrderQuery {

    private final OrderJpaRepository repository;

    JpaOrderQuery(OrderJpaRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<OrderSummary> findById(String id) {
        return repository.findByExternalId(id)
                .map(entity -> new OrderSummary(
                        entity.getExternalId(),
                        entity.getCustomerId()));
    }
}
~~~

There are two responsibilities to verify here: querying by `externalId` and mapping from `OrderJpaEntity` to `OrderSummary`. Because `@DataJpaTest` only auto-loads eligible JPA components, we explicitly use `@Import` to bring the `JpaOrderQuery` adapter into the test context.

### 4.3. JPA Slice Test

**`src/test/java/com/acme/shop/ordering/internal/persistence/JpaOrderQueryTest.java`**

~~~java
package com.acme.shop.ordering.internal.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

import com.acme.shop.ordering.OrderSummary;

@DataJpaTest
@Import(JpaOrderQuery.class)
class JpaOrderQueryTest {

    @Autowired
    OrderJpaRepository repository;

    @Autowired
    JpaOrderQuery adapter;

    @Test
    void maps_persisted_entity_to_order_summary() {
        repository.saveAndFlush(
                new OrderJpaEntity("ORD-001", "CUS-007"));

        assertThat(adapter.findById("ORD-001"))
                .contains(new OrderSummary("ORD-001", "CUS-007"));
    }

    @Test
    void returns_empty_when_no_order_matches() {
        assertThat(adapter.findById("ORD-404")).isEmpty();
    }
}
~~~

**Mechanism:**

- `@DataJpaTest` initializes the JPA slice with entities, repositories, and related components; it does not load MVC controllers or most general application services.
- `@Import(JpaOrderQuery.class)` adds the exact adapter under test. Do not use `@SpringBootTest` just to obtain this bean.
- `saveAndFlush(...)` flushes test data to the persistence context/database before querying; in certain constraint tests, flushing is especially necessary so errors surface at the expected observation point.
- Under default configuration, `@DataJpaTest` runs each test inside a transaction and rolls it back, helping prevent data leakage between cases. It also typically uses an embedded test database when configuration and dependencies allow.
- Assertions check both found and not-found scenarios. If the adapter maps a field incorrectly, the first test fails.

**Do not extrapolate from an embedded database to a production database.** SQL dialects, indexes, constraints, native queries, and transaction behavior can differ between H2 and PostgreSQL/MySQL/etc. If the adapter contract relies on real database characteristics, consider using Testcontainers with the matching database engine. With suitable test database configuration, you can use `@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)` to avoid replacing the configured datasource, then provide it via Testcontainers/`@ServiceConnection` or the mechanism appropriate for your Spring Boot version. That setup belongs to infrastructure integration testing and must be balanced against CI speed.

### 4.4. Avoiding Misconceptions About the JPA Slice Scope

The test above verifies that the repository and adapter map results within a test database environment. It **does not verify** that the controller and JPA adapter coexist, have their beans wired properly, execute transactions through an application service, or publish and receive events as intended. Those questions require `@ApplicationModuleTest` or an appropriate integration test.

## 5. Boundaries Between Slice Tests and Spring Modulith Testing

Spring Modulith helps structure a Spring Boot application into application modules with clear APIs and dependency boundaries. Tests should be partitioned according to **the question you want to verify**:

| Test type | Primary question | Starts Spring? | Example |
| --- | --- | --- | --- |
| Pure Java unit test | Do business rules produce the right result? | No | Subtotal/discount calculation |
| Web slice | Does the endpoint map request/response properly? | Yes, MVC slice | `@WebMvcTest(OrderController.class)` |
| JPA slice | Are JPA entities/queries/adapters right? | Yes, JPA slice | `@DataJpaTest` + `@Import` |
| Architecture verification | Do modules depend in the right direction and respect APIs? | No full application startup needed | `ApplicationModules.of(ShopApplication.class).verify()` |
| Module integration test | Do beans and interactions inside the module work when Spring is wired? | Yes, module context | `@ApplicationModuleTest` |
| End-to-end/integration | Does a request flow end-to-end through real database/events? | Yes, may require infrastructure | `@SpringBootTest` and dedicated tests |

Separate architecture verification example:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {

    @Test
    void modules_follow_architecture_rules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test verifies module structure and dependencies against Spring Modulith's rules, but **does not** test endpoint JSON or SQL mapping. Both slice tests above can also pass even if another module accidentally references `ordering.internal.persistence.OrderJpaEntity` directly. Therefore, architecture verification must be an independent check in the quality gate.

`@ApplicationModuleTest` is typically used when you need to initialize the Spring scope of an application module to verify wiring, application use cases, transactions, event-driven interactions, and integration with real or configured replacement components. It is not a default replacement for slice tests: when you only need to assert HTTP mapping or repository queries, slice tests pinpoint errors more clearly with fewer moving parts.

### When Should You Escalate from a Slice Test?

- The controller passes in `@WebMvcTest` but fails on bean mapping, security filters, transactions, or dependencies when assembled in the real application.
- A JPA query passes against the test database but fails on production SQL dialect or schema.
- A domain event is published and a listener resides in another module, requiring verification of delivery, transaction boundaries, or the event publication registry.
- An adapter is conditionally configured via profiles/bean factories and only appears in the runtime integration context.
- You need to verify an application path combining **multiple adapters** together.

In those cases, use `@ApplicationModuleTest` or an integration test with appropriate scope and dependencies; do not blindly expand a slice into the entire application.

## 6. Designing High-Quality Slice Tests

### 6.1. Define the Observable Contract

For **web adapters**, verify HTTP method/path, status, JSON body, validation, authentication/authorization, and error format per the API contract.

For **persistence adapters**, verify query criteria, entity↔domain mapping, null/empty-result handling, unique constraints, sorting/pagination, and transaction cases when within test scope.

For **outbound HTTP adapters**, verify URL, HTTP verb, headers, request body, timeout/error mapping, and service responses using a mock server. Avoid making real network calls in slice tests unless there is a clear reason.

### 6.2. Isolate Dependencies at the Right Boundary

In the web slice, `OrderQuery` is mocked because the goal is to check how the controller invokes the port and builds the response. If you mock `OrderController` itself, the test no longer tests the adapter.

In the JPA slice, the real repository and JPA are loaded to verify queries. If you mock `OrderJpaRepository`, you only test a trivial pass-through in `JpaOrderQuery` and miss the critical behavior of the persistence adapter.

Dependency selection rules:

- **Keep real** the component that determines the slice's value: Spring MVC in a web slice; entity mapping and repositories in a JPA slice.
- **Replace** dependencies outside the slice: application services/ports in a web test, external HTTP servers in a client test.
- **Selectively import** classes not auto-loaded that are directly needed for the adapter contract; avoid importing entire configuration trees.

### 6.3. Write Independent, Easily Diagnosable Tests

- Keep input data, IDs, URLs, and expected values explicit inside each test.
- Do not depend on execution order, data left behind by another test, or the system clock.
- Name tests after behavior: `returns_404_when_order_does_not_exist` helps maintainers understand which contract broke.
- For JPA constraints, explicitly flush before asserting exceptions so failures do not wait until transaction completion.
- When discrepancies arise between fakes/mocks and the real system, add a module/integration test at the corresponding seam.

## 7. Common Issues and Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` in `@WebMvcTest` | Controller depends on a service/port outside the MVC slice | Provide `@MockitoBean`, test configuration, or intentionally import the real bean |
| `401`/`403` instead of `200` | Security filters are active | Configure authentication/roles/CSRF according to the contract |
| `NoSuchBeanDefinitionException` for adapter in `@DataJpaTest` | `@Repository` implementation class is not scanned in the JPA slice | Use `@Import(Adapter.class)` |
| JPA test passes on H2 but fails in production | Differences in dialect, schema, native SQL, or constraints | Add tests against the matching database, e.g., via Testcontainers |
| `LazyInitializationException` outside the slice | Accessing a lazy relation outside a real transaction | Review transaction design and promote to an integration test |
| Web test passes while module violates dependency rules | Slice tests do not verify the module graph | Run `ApplicationModules.verify()` separately |
| Slow tests due to starting too many contexts | Unnecessary `@SpringBootTest` or uncontrolled proliferation of distinct test contexts | Choose the smallest slice that fits the goal; avoid gratuitously differing test configs |

The errors above are diagnostic hints, not automatic conclusions. Read the actual exception and test configuration before modifying application code.

## 8. CI and Quality Gates

To **prevent invalid dependencies and regressions**, an effective pipeline should layer multiple checks. You can organize them by speed and infrastructure requirements:

1. **Unit tests:** run plain Java logic, extremely fast, no Spring needed.
2. **Slice tests:** run MVC, JPA, JSON, and outbound-client adapters in narrow contexts.
3. **Architecture verification:** catch module boundary violations, disallowed dependencies, or dependency cycles.
4. **Module/integration tests:** verify module wiring, transactions, real databases, and critical event flows.

In Gradle/Maven, standard test classes under `src/test/java` can run together under the `test` task/goal; if splitting test suites or CI jobs, configure required steps so neither architecture verification nor adapter tests are skipped. Passing tests are a quality gate requirement, while coverage depends on the contracts expressed in the tests.

Do not optimize by turning off integration tests wholesale; use slice tests to speed up adapter feedback loops, and retain **enough** module/integration tests to verify interactions that do not appear in slices.

## 9. Hands-On Exercises

### Exercise 1 — Web Adapter

Extend `OrderController` with `GET /api/orders?customerId=...`. Define the corresponding port and write a `@WebMvcTest` verifying:

- A request with a valid `customerId` returns a list matching the JSON contract.
- A request missing `customerId` is handled per the API specification.
- The controller passes the right parameter to the port and the response does not accidentally leak JPA entity fields.

### Exercise 2 — Persistence Adapter

Add a repository query finding orders by `customerId`, sorted by external ID. Write a `@DataJpaTest` with at least three records to verify ordering, data completeness, and the not-found case. If you use native SQL or database-specific constraints, run an additional variant against the production database type.

### Exercise 3 — Choosing the Test Type

For each requirement below, specify the smallest test sufficient to catch a failure:

1. The controller returns `200` instead of `404` when an order does not exist.
2. The adapter accidentally maps `customerId` into `id`.
3. The `payment` module imports `ordering.internal.persistence.OrderJpaEntity`.
4. When saving an order, an event is published and another module receives it after transaction commit.

**Suggested answers:** (1) web slice; (2) JPA slice for the data adapter, or web slice if the bug is in the response mapper; (3) architecture verification; (4) module/integration test for events and transactions.

## 10. Key Takeaways

**Slice tests verify an adapter's contract inside a narrowed Spring environment.** `@WebMvcTest` fits HTTP mapping checks, while `@DataJpaTest` fits JPA mapping/query checks together with the imported adapter. Keep real the component that produces the behavior under verification, replace dependencies outside the slice, and write assertions against the observable contract.

In Spring Modulith, module quality also depends on **boundary rules**, **wiring**, **databases**, **events**, and cross-module communication. Therefore, combine slice tests with `ApplicationModules.verify()`, `@ApplicationModuleTest`, and necessary integration tests in CI to block both adapter bugs and architectural violations.
