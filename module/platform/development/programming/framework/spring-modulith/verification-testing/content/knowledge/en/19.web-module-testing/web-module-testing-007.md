# Verifying Transaction Boundaries Across Requests

## Learning Objectives

After this lesson, you will be able to:

1. Identify the **transaction boundary** of an HTTP use case: start, commit, rollback, and participating resources.
2. Explain why `@Transactional` belongs on an appropriate application service/use case rather than defaulting onto a web controller.
3. Use `@ApplicationModuleTest`, `MockMvc`, and a database test to verify data **committed after the request**, not merely `save()`d or `flush()`ed.
4. Create a failure **after writing data** and verify that the entire transaction write rolled back.
5. Distinguish transactions managed by Spring TestContext, application service transactions, and requests handled on an **HTTP server thread**.
6. Compare `webEnvironment = MOCK` with `RANDOM_PORT`, especially when tests have `@Transactional`.
7. Avoid false conclusions from `REQUIRES_NEW`, self-invocation, checked exceptions, test rollbacks, and `AFTER_COMMIT` event listeners.
8. Combine transaction boundary testing with `ApplicationModules.verify()`, event/database tests, and CI quality gates.

This lesson belongs to the **Web module testing** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The track goal is verifying Spring Modulith architectural boundaries using `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event testing, database testing, and integration testing, while building CI quality gates to prevent invalid dependencies and regressions. This lesson focuses on **observing the transactional impact of a request hitting the web adapter**, rather than merely checking HTTP status codes.

> **Sample code environment:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, Spring MVC, Spring Data JPA, JUnit 5, Mockito, and H2 for tests. With Spring Boot 4, update test starters/imports to match your actual version. The example uses Servlet's **thread-bound transaction** mechanism via JDBC/JPA; for WebFlux/reactive transactions, use testing approaches tailored to the Reactor context.

## 1. What Is a Request's Transaction Boundary?

Suppose the `POST /orders` endpoint receives an order request. In one use case, the system may need to:

1. Validate data in the web adapter.
2. Create a new order.
3. Save the order to the database.
4. Ask the `inventory` module to confirm/reserve stock.
5. Return HTTP 201 on success, or HTTP 409 if stock is insufficient.

If the order data was saved yet step 4 throws an error, **does the order roll back?** Looking at HTTP 409 alone cannot answer that.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant W as OrderController
    participant T as Transaction proxy
    participant S as OrderService
    participant DB as Database
    participant I as Inventory API
    C->>W: POST /orders
    W->>T: OrderApplication.place(...)
    T->>T: Begin transaction
    T->>S: place(...)
    S->>DB: INSERT purchase_orders
    S->>I: reserve(sku, quantity)
    alt Enough stock
        I-->>S: OK
        S-->>T: OrderResult
        T->>DB: COMMIT
        T-->>W: OrderResult
        W-->>C: 201 Created
    else Insufficient stock
        I-->>S: RuntimeException
        S-->>T: RuntimeException
        T->>DB: ROLLBACK
        T-->>W: Exception
        W-->>C: 409 Conflict (via advice)
    end
```

The diagram shows **the database transaction managed by the service** in the example; it does not mean a remote call to inventory automatically becomes a distributed transaction. If real `inventory` already wrote to a different database, rolling back `orders`'s database **does not automatically undo** that effect.

### Moments to Distinguish

| Moment | What Happened | Can You Conclude Data Committed? |
| --- | --- | --- |
| Controller receives request | HTTP binding/validation | No |
| Service calls `repository.save(...)` | Entity enters persistence context; SQL may or may not run depending on ID strategy | No |
| Service calls `saveAndFlush(...)` | JPA flushes SQL to the database in the current transaction | **No** |
| Service returns from transactional proxy | Transaction interceptor commits if not marked rollback-only and commit succeeds | Can verify after return |
| Service throws unchecked exception through proxy | Transaction is usually marked for rollback | Must verify no data remains after request |
| Controller returns 201 | Client sees HTTP success | Does not automatically prove all non-DB side effects completed |

**Conclusion:** `flush` and `commit` are not synonymous. Tests must read data **outside the executed transaction** to prove durable persistence within the tested database scope.

## 2. Transactions Do Not Equal Application Module Boundaries

Spring Modulith analyzes the `orders` and `inventory` modules and dependencies between them. However, module boundaries and transaction boundaries are **two independent concepts**.

| Boundary | Purpose | How to Verify |
| --- | --- | --- |
| Application module | Which Java types/modules may depend on each other | `ApplicationModules.verify()` |
| Application service transaction | Which DB operations must commit/roll back together | `@Transactional` + commit/rollback tests |
| HTTP adapter | Request/response/status/error mapping | `MockMvc`, live HTTP tests |
| External integration | Effects in inventory, payment, message brokers | Integration tests, contract tests, outbox/saga as needed |
| After-commit events | Listeners notified only after successful commit | `@TransactionalEventListener`, integration/event tests |

One module can have multiple use cases, each with its own transaction. Conversely, one use case can call another module's API without guaranteeing both modules share the same database or transaction manager.

`ApplicationModules.verify()` does **not** prove `@Transactional` was applied by a proxy, nor does it verify DB commits or rollbacks. Therefore, combine static and runtime testing.

## 3. Designing a Two-Module Example

We use `com.acme.bookstore` with:

- **`orders` module**: web adapter, transactional use case, and `purchase_orders` table.
- **`inventory` module**: publishes `StockReservation` API; may have a real implementation, yet is **mocked** in `orders` module tests.

```text
src/main/java/com/acme/bookstore/
├── BookstoreApplication.java
├── inventory/
│   ├── StockReservation.java
│   ├── StockUnavailableException.java
│   └── internal/
│       └── DemoStockReservation.java
└── orders/
    ├── OrderApplication.java
    ├── PlaceOrder.java
    ├── OrderResult.java
    ├── OrderRejectedException.java
    ├── internal/
    │   ├── PurchaseOrder.java
    │   ├── PurchaseOrderRepository.java
    │   └── DefaultOrderApplication.java
    └── web/
        ├── OrderController.java
        └── OrderErrorAdvice.java

src/test/java/com/acme/bookstore/
├── ModuleArchitectureTests.java
└── orders/
    ├── OrdersTransactionBoundaryTests.java
    └── OrdersRealHttpTransactionTests.java
```

With default detection, `orders` and `inventory` are application modules; `orders.web` and `orders.internal` are not automatically submodules.

```mermaid
flowchart LR
    M["MockMvc / HTTP server"] --> W["orders.web<br/>OrderController"]
    subgraph O["orders"]
        W --> A["OrderApplication<br/>published API"]
        A -.-> S["DefaultOrderApplication<br/>@Transactional"]
        S --> R["PurchaseOrderRepository"]
        R --> DB[("purchase_orders")]
    end
    S --> I["inventory.StockReservation<br/>public API"]
    I -.-> X["MockitoBean in module test"]
```

**Intentional point:** `orders` uses `inventory`'s API without importing `inventory.internal`. `orders`'s database is tested **for real**, while cross-module logic is controlled via Mockito.

## 4. Application Setup and Test Dependencies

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

Illustrating Gradle Groovy DSL **when the project has already configured a compatible Spring Boot/Spring Modulith BOM**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testRuntimeOnly 'com.h2database:h2'
}
```

H2 is an **in-test** database, not a full stand-in for production PostgreSQL/MySQL. When testing SQL features, locking, isolation, and commit semantics tied to the real engine, use **Testcontainers with the actual production engine**.

The test classes in this lesson use `@TestPropertySource(properties = "spring.jpa.hibernate.ddl-auto=create-drop")` to create a test schema. Automatic DDL like this is **strictly for tests** and should not be enabled against production databases.

### `inventory` Module API

```java
// src/main/java/com/acme/bookstore/inventory/StockReservation.java
package com.acme.bookstore.inventory;

public interface StockReservation {
    void reserve(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/bookstore/inventory/StockUnavailableException.java
package com.acme.bookstore.inventory;

public class StockUnavailableException extends RuntimeException {

    public StockUnavailableException(String message) {
        super(message);
    }
}
```

Demo implementation so the **full-module** application has a bean:

```java
// src/main/java/com/acme/bookstore/inventory/internal/DemoStockReservation.java
package com.acme.bookstore.inventory.internal;

import com.acme.bookstore.inventory.StockReservation;
import com.acme.bookstore.inventory.StockUnavailableException;
import org.springframework.stereotype.Service;

@Service
class DemoStockReservation implements StockReservation {

    @Override
    public void reserve(String sku, int quantity) {
        if (!"BK-42".equals(sku) || quantity > 5) {
            throw new StockUnavailableException(
                    "Insufficient stock");
        }
    }
}
```

In `orders` `STANDALONE` tests, this bean is **not bootstrapped**. Instead, the test supplies `@MockitoBean StockReservation`, creating a stable test boundary.

## 5. Defining the `orders` Application API

```java
// src/main/java/com/acme/bookstore/orders/PlaceOrder.java
package com.acme.bookstore.orders;

public record PlaceOrder(String sku, int quantity) {
}
```

```java
// src/main/java/com/acme/bookstore/orders/OrderResult.java
package com.acme.bookstore.orders;

public record OrderResult(
        Long id, String sku, int quantity, String state) {
}
```

```java
// src/main/java/com/acme/bookstore/orders/OrderApplication.java
package com.acme.bookstore.orders;

import java.util.Optional;

public interface OrderApplication {
    OrderResult place(PlaceOrder command);
    Optional<OrderResult> findById(Long id);
}
```

```java
// src/main/java/com/acme/bookstore/orders/OrderRejectedException.java
package com.acme.bookstore.orders;

public class OrderRejectedException extends RuntimeException {

    public OrderRejectedException(String message) {
        super(message);
    }
}
```

`public` types placed in the `orders` base package are treated by Spring Modulith as the module's default API. The controller uses `OrderApplication` to invoke business logic without directly accessing JPA repositories.

## 6. Internal Entity and Repository

```java
// src/main/java/com/acme/bookstore/orders/internal/PurchaseOrder.java
package com.acme.bookstore.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected PurchaseOrder() {
    }

    PurchaseOrder(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    Long getId() {
        return id;
    }

    String getSku() {
        return sku;
    }

    int getQuantity() {
        return quantity;
    }
}
```

```java
// src/main/java/com/acme/bookstore/orders/internal/PurchaseOrderRepository.java
package com.acme.bookstore.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;

interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

`PurchaseOrder` and the repository are storage details **inside the `orders` module**. The web controller does not import them; tests verify persistence via `JdbcTemplate` to observe database state independently of the repository implementation.

### `save()`, `saveAndFlush()`, and Commit

In Spring Data JPA:

- `save()` schedules/executes persisting the entity per its state and ID strategy; the database might receive SQL early.
- `saveAndFlush()` instructs JPA to synchronize persistence-context changes to the database **right away**.
- **Neither guarantees the current transaction has committed.** If an unchecked exception later causes the transaction to roll back, the flushed row is still rolled back with the transaction.

To prove rollback **after SQL has already been sent**, the next example intentionally calls `saveAndFlush()` before calling the inventory API.

## 7. Placing `@Transactional` on the Application Service

```java
// src/main/java/com/acme/bookstore/orders/internal/DefaultOrderApplication.java
package com.acme.bookstore.orders.internal;

import com.acme.bookstore.inventory.StockReservation;
import com.acme.bookstore.inventory.StockUnavailableException;
import com.acme.bookstore.orders.OrderApplication;
import com.acme.bookstore.orders.OrderRejectedException;
import com.acme.bookstore.orders.OrderResult;
import com.acme.bookstore.orders.PlaceOrder;
import java.util.Optional;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultOrderApplication implements OrderApplication {

    private final PurchaseOrderRepository repository;
    private final StockReservation stock;

    DefaultOrderApplication(
            PurchaseOrderRepository repository,
            StockReservation stock) {
        this.repository = repository;
        this.stock = stock;
    }

    @Override
    @Transactional
    public OrderResult place(PlaceOrder command) {
        PurchaseOrder saved = repository.saveAndFlush(
                new PurchaseOrder(
                        command.sku(), command.quantity()));

        try {
            stock.reserve(command.sku(), command.quantity());
        } catch (StockUnavailableException exception) {
            throw new OrderRejectedException(
                    "OUT_OF_STOCK");
        }

        return toResult(saved);
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<OrderResult> findById(Long id) {
        return repository.findById(id).map(this::toResult);
    }

    private OrderResult toResult(PurchaseOrder entity) {
        return new OrderResult(
                entity.getId(),
                entity.getSku(),
                entity.getQuantity(),
                "PLACED");
    }
}
```

**Transaction placement:** `@Transactional` sits on **the public method of the concrete service bean**, invoked through the `OrderApplication` Spring proxy. This is the order-placement use case's boundary:

1. The transaction proxy starts a transaction before running `place(...)` if no suitable transaction exists.
2. The repository saves and flushes the entity.
3. The service invokes the `StockReservation` port.
4. If the call succeeds, the method returns `OrderResult`; the proxy commits.
5. If `StockUnavailableException` is converted to `OrderRejectedException` (unchecked) and escapes through the proxy, the transaction rolls back under default rules.

`@Transactional(readOnly = true)` on `findById` expresses read intent; **do not treat read-only as a security mechanism strictly forbidding every write statement**. Enforcement depends on the transaction manager, database, and ORM.

### Why Not Put `@Transactional` on the Controller?

Controllers should handle HTTP: mapping, DTOs, validation, status codes. The application service knows which business operations in a use case must be atomic. Wrapping a wide transaction around a controller can:

- Hold transactions open unnecessarily across response serialization logic.
- Obscure boundaries when the service is invoked from elsewhere (batches, event listeners, schedulers).
- Make tests misinterpret when commits occur.
- Couple HTTP protocol handling to business transaction policies.

This is a design guideline, not an absolute technical ban. A read-only endpoint should still keep read transactions at the appropriate use case/repository when needed.

### The Boundary Does Not Include Remote Inventory Systems

`stock.reserve(...)` in the demo is simulated with a mock. If it were an HTTP/gRPC call to another service or a separate database without a shared transaction manager, rolling back `orders`'s JPA transaction **does not undo** the external reservation.

When cross-service atomicity is needed, design appropriate **outbox, saga, idempotency, or compensation** patterns—never infer from a local `@Transactional` that a distributed transaction exists.

## 8. Web Controller and Error Mapping

```java
// src/main/java/com/acme/bookstore/orders/web/OrderController.java
package com.acme.bookstore.orders.web;

import com.acme.bookstore.orders.OrderApplication;
import com.acme.bookstore.orders.OrderResult;
import com.acme.bookstore.orders.PlaceOrder;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderApplication orders;

    public OrderController(OrderApplication orders) {
        this.orders = orders;
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResult> create(
            @Valid @RequestBody NewOrder request) {

        OrderResult result = orders.place(
                new PlaceOrder(
                        request.sku(), request.quantity()));

        return ResponseEntity
                .created(URI.create("/orders/" + result.id()))
                .body(result);
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderResult> find(
            @PathVariable Long id) {
        return ResponseEntity.of(orders.findById(id));
    }

    public record NewOrder(
            @NotBlank String sku,
            @NotNull @Min(1) Integer quantity) {
    }
}
```

The controller does not manage transactions and does not import `PurchaseOrderRepository`. It invokes an application API injected by Spring as a proxy when transaction infrastructure is configured.

Map a business error to HTTP 409:

```java
// src/main/java/com/acme/bookstore/orders/web/OrderErrorAdvice.java
package com.acme.bookstore.orders.web;

import com.acme.bookstore.orders.OrderRejectedException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrorAdvice {

    @ExceptionHandler(OrderRejectedException.class)
    public ProblemDetail rejected(
            OrderRejectedException exception) {

        ProblemDetail detail =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);
        detail.setTitle("Order rejected");
        detail.setDetail("The requested stock is unavailable");
        detail.setProperty("code", "OUT_OF_STOCK");
        return detail;
    }
}
```

Important note: **the exception is handled by advice after exiting the transactional service proxy**, so converting it to HTTP 409 at the web layer **does not prevent** the service transaction from rolling back.

Conversely, if **the service catches the error and returns a normal result** without marking rollback-only, the transaction may commit. Never rely on the controller returning 409 to assume the DB definitely rolled back.

## 9. Configuring a Module Test to Verify Real Transactions

A transaction test via `MockMvc` requires a **working database**—do not mock the repository:

```java
// src/test/java/com/acme/bookstore/orders/OrdersTransactionBoundaryTests.java
package com.acme.bookstore.orders;

import com.acme.bookstore.inventory.StockReservation;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ApplicationModuleTest
@AutoConfigureMockMvc
@TestPropertySource(properties =
        "spring.jpa.hibernate.ddl-auto=create-drop")
class OrdersTransactionBoundaryTests {

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcTemplate jdbc;

    @MockitoBean
    StockReservation stock;

    @BeforeEach
    void cleanDatabase() {
        jdbc.update("DELETE FROM purchase_orders");
    }

    // @Test methods added below.
}
```

**Four decisive choices:**

1. `@ApplicationModuleTest` defaults to **`STANDALONE`**: `orders`'s controller, service, entity, and repository run for real; `inventory` is not bootstrapped.
2. `@AutoConfigureMockMvc` sends HTTP requests through Spring MVC test infrastructure without opening a network port.
3. `@MockitoBean StockReservation` stubs **the external module's API**, while **not mocking `orders`'s database/repository**.
4. **No `@Transactional` on the test class or methods.** This avoids Spring TestContext opening an overarching transaction for the entire test, which would distort commit/rollback observation.

`@BeforeEach cleanDatabase()` uses a dedicated test database, runs sequentially, and resets rows between cases. In real databases with foreign keys or other dependencies, use proper fixtures/cleanup; do not copy a simple `DELETE` statement onto multi-table schemas without checking data relationships.

### Why Not Mock the Repository?

If you declare `@MockitoBean PurchaseOrderRepository`, you only verify Mockito interactions without real database work. You cannot conclude from that whether a transaction committed or rolled back.

Here, **`StockReservation` is mocked** because it lies outside the module, while **`PurchaseOrderRepository` stays real** to verify database transaction behavior.

## 10. Testing Commit: Reading Data After the HTTP Request Ends

Add static imports in `OrdersTransactionBoundaryTests`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.doNothing;
import static org.mockito.BDDMockito.then;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
```

Inject Jackson mapper in the same class:

```java
@Autowired
ObjectMapper mapper;
```

Test method:

```java
@Test
void successfulRequestCommitsOrder() throws Exception {
    doNothing().when(stock).reserve("BK-42", 1);

    var response = mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":1}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.sku").value("BK-42"))
            .andExpect(jsonPath("$.quantity").value(1))
            .andReturn();

    long id = mapper.readTree(
            response.getResponse().getContentAsString())
            .path("id").asLong();

    // Request has ended; test is NOT inside @Transactional.
    Integer persisted = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_orders WHERE id = ?",
            Integer.class,
            id);

    assertThat(persisted).isEqualTo(1);

    // A subsequent request still finds the persisted data.
    mvc.perform(get("/orders/{id}", id))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(Math.toIntExact(id)))
            .andExpect(jsonPath("$.state").value("PLACED"));

    then(stock).should().reserve("BK-42", 1);
}
```

**Why is this a meaningful commit check?**

- The `POST` request goes through the controller to `DefaultOrderApplication.place(...)` annotated with `@Transactional`.
- The service persists the entity in H2, gets the mocked inventory result, and returns.
- The transaction proxy finishes committing as the service returns to the controller.
- After `MockMvc.perform(...)` ends, the test runs **a separate JDBC query**; because the test has no enclosing transaction, this query does not read uncommitted test-transaction state.
- The follow-up `GET` request also runs through the module's read use case and sees the data.

This test remains scoped as a **module integration test with an H2 database**. It does not prove durability under database server crashes or replication to another system.

### Is HTTP 201 Alone Enough?

**No.** If a service returns `OrderResult` before persisting data or if the transactional proxy wasn't activated properly, a controller can still emit HTTP 201. Asserting **the row exists in the database after the request** is what protects the persistence requirement.

## 11. Testing Rollback: Failing Intentionally After `saveAndFlush()`

This is the centerpiece test of the topic. We simulate inventory rejecting after the repository has written/flushed:

```java
import static org.mockito.Mockito.doThrow;

import com.acme.bookstore.inventory.StockUnavailableException;

@Test
void failedRequestRollsBackFlushedRow() throws Exception {
    doThrow(new StockUnavailableException(
            "Not enough stock"))
            .when(stock)
            .reserve("BK-42", 2);

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":2}
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code")
                    .value("OUT_OF_STOCK"));

    Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_orders",
            Integer.class);

    assertThat(count).isZero();
    then(stock).should().reserve("BK-42", 2);
}
```

Logic chain:

1. `repository.saveAndFlush(...)` runs **before** calling `stock.reserve(...)`.
2. Mockito throws `StockUnavailableException` when the service calls the inventory port.
3. The service translates it into `OrderRejectedException`, extending `RuntimeException`.
4. The exception exits the method through the transaction proxy → **rolls back** the insert/flush.
5. `OrderErrorAdvice` maps the error to **409 Conflict**.
6. A JDBC query **after the request** returns `COUNT(*) = 0`.

What this proves is that **database state after the failed transaction has no leftover order**. That is far stronger than checking only that Mockito threw an exception or HTTP returned 409.

**Warning:** In a real system, calling `inventory.reserve` might already have mutated the inventory system before throwing. A local JPA rollback does not undo mutations outside the same transaction manager. The mocked example verifies only `orders`'s database boundary; cross-module/cross-resource integration tests must additionally verify inventory consistency.

### Verifying Invalid Input Never Starts a Service Write

```java
@Test
void invalidRequestDoesNotStartBusinessWrite()
        throws Exception {

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"","quantity":0}
                    """))
            .andExpect(status().isBadRequest());

    Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_orders",
            Integer.class);

    assertThat(count).isZero();
    then(stock).shouldHaveNoInteractions();
}
```

In this example, validation runs in the web adapter and rejects the request before invoking `OrderApplication.place(...)`. `COUNT(*) = 0` proves **no new row exists**, and `shouldHaveNoInteractions()` guards against calling the inventory API. The test does not by itself prove no read-only transaction was opened by other infrastructure.

## 12. Why `@Transactional` on Tests Can Give False Confidence

This is a common trap for developers used to `@DataJpaTest` or repository tests:

```java
// RISK ILLUSTRATION: do not use this pattern to verify commits
@ApplicationModuleTest
@AutoConfigureMockMvc
@Transactional
class MisleadingOrdersHttpTests {

    @Test
    void aRowInsideTestTransactionIsNotProofOfCommit()
            throws Exception {

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"sku":"BK-42","quantity":1}
                        """))
                .andExpect(status().isCreated());

        // A query inside the SAME test transaction can see the row.
        assertThat(jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders",
                Integer.class)).isEqualTo(1);
    }
}
```

This snippet **focuses strictly on the transaction trap** without declaring full fields/mocks/imports; do not copy it as a standalone test class without the remaining configuration.

In a `@Transactional` test managed by Spring TestContext:

- The test framework opens a transaction before the method and rolls it back afterward by default.
- With **standard Servlet `MockMvc` running on the same thread**, a `@Transactional(propagation = REQUIRED)` service typically **joins the test-opened transaction** instead of committing upon service return.
- A JDBC query inside the test can see newly written rows even though **they have not committed**.
- At test completion, Spring TestContext rolls everything back. A `COUNT(*) = 1` assertion **inside that transaction does not prove commit**.

| Check | `@Transactional` on Test + MockMvc | **Non-`@Transactional`** Test + MockMvc |
| --- | --- | --- |
| Can see row after `saveAndFlush()` | Yes, because same transaction | Yes, if service committed |
| Does `REQUIRED` service start a new transaction? | Usually **no**, it joins the test transaction | Usually **yes**, if no outer transaction exists |
| Automatic rollback at test end? | Yes, by default | No test-managed transaction to roll back |
| Suitable for verifying post-request commit? | Misleading | **More appropriate** |
| Data cleanup | Test rollback may clean data | Needs explicit fixture cleanup |

### If You Genuinely Need to Control the Test Transaction

Spring TestContext provides `TestTransaction`:

```java
import org.springframework.test.context.transaction.TestTransaction;

// Only use in tests with an active test-managed transaction.
TestTransaction.flagForCommit();
TestTransaction.end();

// After end(), inspect data using a new transaction/connection.
// TestTransaction.start() can be used if a new test-managed transaction is needed.
```

This fits tests with specialized commit/rollback control requirements, whereas for **verifying transaction boundaries across HTTP requests**, it is usually simpler **not to put `@Transactional` on the test** from the start.

**Do not call `TestTransaction.end()` in tests without a test-managed transaction**: that API requires an active test-managed transaction state. And never use `@Commit` to claim data read **before** commit was committed.

## 13. Comparing `MOCK` and `RANDOM_PORT` for Transactions

`@ApplicationModuleTest` builds on `@SpringBootTest` and supports `webEnvironment`. With Spring MVC Servlet:

| Characteristic | `MOCK` + `MockMvc` | `RANDOM_PORT` + HTTP Client |
| --- | --- | --- |
| Real HTTP server | No | Yes, random port |
| Where does the request run? | Usually on the test thread | Server processes on a separate thread |
| Can test-managed `@Transactional` enclose a `REQUIRED` service? | **Yes**, when on the same thread | **No** across HTTP/network to server thread |
| Does test-end rollback automatically undo server transactions? | Can roll back service work that joined the test transaction | **No** |
| Verifying status/JSON | Yes | Yes |
| Verifying real server commits | Watch out for test transactions | Read DB after response and manage cleanup |
| Cost | Usually lower | Starts embedded server and network resources |

Spring Boot explicitly states that with `RANDOM_PORT` or `DEFINED_PORT`, client and server operate in **separate transactions**; rolling back a `@Transactional` test does not automatically roll back server-side request transactions.

### Live HTTP Server Example with `TestRestTemplate`

The following test class is an **independent variant** of `OrdersTransactionBoundaryTests`. It remains scoped to the `orders` module while starting a real HTTP server:

```java
// src/test/java/com/acme/bookstore/orders/OrdersRealHttpTransactionTests.java
package com.acme.bookstore.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.doNothing;

import com.acme.bookstore.inventory.StockReservation;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestPropertySource(properties =
        "spring.jpa.hibernate.ddl-auto=create-drop")
class OrdersRealHttpTransactionTests {

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @MockitoBean
    StockReservation stock;

    @BeforeEach
    void cleanDatabase() {
        jdbc.update("DELETE FROM purchase_orders");
    }

    @Test
    void serverTransactionCommitsIndependentlyOfClient()
            throws Exception {

        doNothing().when(stock).reserve("BK-42", 1);

        ResponseEntity<String> response = http.postForEntity(
                "/orders",
                Map.of("sku", "BK-42", "quantity", 1),
                String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders",
                Integer.class);

        assertThat(count).isEqualTo(1);
    }
}
```

A separate HTTP server runs, yet **the default bootstrap mode is still `STANDALONE`**: external `inventory` remains mocked. `RANDOM_PORT` **does not mean** all modules run.

Do not add `@Transactional` to this test class assuming it will clean up rows written by the HTTP server. Even if the test thread has a transaction, **the server thread** created its own transaction whose commit is not rolled back by the test client.

### Cleanup for Live HTTP Tests

In the example, `@BeforeEach` clears the table via JDBC. For complex systems, ensure:

- A dedicated test database/schema, never shared with production/dev.
- Cleanup respecting foreign-key order or isolated fixture IDs.
- No parallel test execution modifying the same rows without an isolation strategy.
- Proper container/schema lifecycle management when using Testcontainers.

Do not use `Thread.sleep(...)` to "wait for commit" on a normal synchronous HTTP request. When the controller returns a response only **after the service transaction completes**, querying the DB immediately after the response is the right check. If a handler is intentionally asynchronous, wait for completion with a bounded condition.

## 14. Rollback Rules: Unchecked, Checked, and Caught Errors

Spring `@Transactional` by default rolls back when a `RuntimeException` or `Error` escapes the transactional method.

| Situation | Default Behavior to Watch |
| --- | --- |
| `RuntimeException` escapes proxy | Transaction is marked for rollback |
| `Error` escapes proxy | Transaction is marked for rollback |
| Checked exception escapes proxy | **Does not roll back by default** in classic config; needs explicit rule |
| Checked exception with `rollbackFor = ...` | Rolls back if matching declared rule |
| Service catches exception and returns normally | Transaction may **commit** unless previously marked rollback-only |
| `@Transactional(noRollbackFor = ...)` | Specified exception type may not trigger rollback per config |
| `@Transactional(propagation = REQUIRES_NEW)` on another bean | Starts a separate transaction; its commit can survive even if outer caller rolls back |

If business logic uses a checked exception and must roll back:

```java
// Policy illustration: applies only if the method actually throws
// a checked exception declared in its signature.
@Transactional(rollbackFor = BusinessCheckedException.class)
public void performBusinessOperation()
        throws BusinessCheckedException {
    // ...
}
```

`BusinessCheckedException` is a **hypothetical type for policy illustration**, not present in the demo project from sections 3–13. When applying it, define the corresponding exception and Java contract.

### Trap of Catching Exceptions Inside the Service

```java
// RISK ILLUSTRATION — do not replace the main place(...) method
@Transactional
public OrderResult placeSilently(PlaceOrder command) {
    repository.saveAndFlush(
            new PurchaseOrder(
                    command.sku(), command.quantity()));

    try {
        stock.reserve(command.sku(), command.quantity());
    } catch (StockUnavailableException ignored) {
        // Log and return success: transaction may commit!
    }

    return new OrderResult(
            1L, command.sku(), command.quantity(), "PLACED");
}
```

This snippet illustrates an anti-pattern. In a real system, to keep the transaction rolling back, either let an appropriate exception exit through the proxy, mark rollback-only using the transaction API, or revise the policy explicitly. Do not make the controller return HTTP 409 thinking it automatically undoes data already committed by the service.

### `REQUIRES_NEW` Does Not Share the Outer Transaction's Fate

If another bean has a method:

```java
@Transactional(
        propagation = org.springframework.transaction
                .annotation.Propagation.REQUIRES_NEW)
public void persistAuditAttempt(...) {
    // Write business audit log in a new transaction.
}
```

and is called **through a Spring proxy** from the main service, the audit transaction can commit independently. When the order transaction later rolls back, you cannot assert that **every table** is empty. If the design intentionally records audits even when orders fail, tests should separately verify the audit table still contains the entry.

The snippet above is **illustrative code for an additional bean/method**; it is not standalone Java code meant to compile verbatim with `...`.

## 15. Self-Invocation Can Bypass `@Transactional`

Under default proxy-based transaction management, Spring only intercepts calls **passing through the proxy**. Example:

```java
@Service
class MisconfiguredOrderService {

    public void entry(PlaceOrder command) {
        persist(command);  // this.persist(...), bypasses proxy
    }

    @Transactional
    public void persist(PlaceOrder command) {
        // Expects a new transaction here, yet self-invocation
        // can skip the transaction interceptor.
    }
}
```

You cannot assume a transaction exists simply by seeing `@Transactional` on an internally called method. In our main example, the controller injects `OrderApplication` and calls **public methods through the Spring bean proxy**, so the boundary has a sound basis to operate.

**Common fixes:** extract the transactional use case into a separate bean so calls pass through the Spring-managed proxy, or place the transaction on the public entry method. Avoid encouraging self-injection creating circular dependencies just to work around self-invocation without reviewing architecture.

In tests with a real database, **the rollback test in section 11** is a practical signal that catches far more transaction/proxy misconfigurations than checking annotations with reflection alone.

## 16. Transactional Events After Commit

A use case may publish `OrderPlaced` **inside the transaction**, while a listener in another module should only run after a successful commit.

```java
// Example event type in the orders base package:
package com.acme.bookstore.orders;

public record OrderPlaced(Long orderId) {
}
```

```java
// Illustrative code added inside transactional method place(...):
events.publishEvent(new OrderPlaced(saved.getId()));
```

Here `events` is an `ApplicationEventPublisher` injected by Spring into the service **when you actually extend the example to publish events**. This snippet is omitted from the main implementation in section 7 so the DB/rollback tests remain self-contained.

A listener running only after commit can be declared as:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
void onOrderPlaced(OrderPlaced event) {
    // Send notification or trigger next step.
}
```

This is an **example method** inside a Spring listener bean, not a complete class. Import `TransactionalEventListener`, `TransactionPhase`, and `OrderPlaced` in real implementations.

**Key distinctions:**

- Publishing an event **inside a transaction** does not mean an `AFTER_COMMIT` listener already ran.
- By default, `@TransactionalEventListener` binds to the **commit phase**; if the transaction rolls back, an `AFTER_COMMIT` listener is not triggered.
- If no transaction is active, such a listener **does not run** by default unless `fallbackExecution` is enabled.
- If the listener lives in a **`notifications` module outside `orders`**, `orders`'s `STANDALONE` test does not bootstrap that listener by default.
- `@ApplicationModuleListener` in Spring Modulith may also run asynchronously in its own transaction, requiring appropriate test tools to wait for events/side effects.
- `PublishedEvents` can verify **an event was published**, yet publishing itself does not prove **the transaction committed or an after-commit listener finished**.

Spring Modulith provides `Scenario` to test event-driven interactions, wait for outcomes, and clean up. When a stimulus starts its own transaction, data may **not roll back with the test transaction**: use cleanup mechanisms provided by `Scenario`/the test framework rather than assuming `@Transactional` on the test handles everything.

### Three Distinct States to Protect

| Question | Appropriate Test Form |
| --- | --- |
| Does the order exist after HTTP 201? | JDBC/JPA query after the request, outside test transactions |
| Is the order absent after HTTP 409? | JDBC/JPA query after the request on the failure path |
| Did the `AFTER_COMMIT` listener actually run? | Module/event integration test with the listener bootstrapped and waiting for outcome |

That is why request-based transaction tests **do not replace** Spring Modulith event tests.

## 17. Testing Isolation, Concurrency, and Real Databases

H2 is helpful for learning transaction boundaries, but some behaviors must be verified on a **production-compatible database**:

| Topic | What Simple H2 Tests Prove | What to Add for Production? |
| --- | --- | --- |
| Single-row commit/rollback | Yes, within H2 connection/database scope | Test with production engine |
| Constraints and foreign keys | Partially, per H2 schema | Real schema migrations and constraints |
| Locks/timeouts/deadlocks | Not representative | Concurrency tests on real database |
| Isolation levels | Engine- and config-dependent | Concurrent transaction tests |
| Multiple transaction managers | Unverified in single-DB demo | Specify managers and transaction scopes explicitly |
| External API side effects | No, because inventory is mocked | Integration/contract tests, idempotency, compensation |
| Crash after commit before HTTP response | No | Client idempotency and retry design |
| After-commit event listeners | No real listener in demo | Event integration tests with `Scenario`/Awaitility |

If an ordering requirement must prevent overselling, `orders`'s transaction alone is not enough. You must test **concurrent requests**, locking/optimistic-versioning strategies in inventory, and how the two modules reconcile quantities.

### Do Not Let `@Transactional` Hide Cleanup Bugs

A solid test strategy includes:

1. A test database isolated from dev/production data.
2. Each test knowing its **initial state** and **how data will be cleaned up**.
3. Commit/rollback assertions running **after the request/transaction genuinely finishes**.
4. Not relying on `COUNT(*) = 0` while parallel tests create rows.
5. Not slapping `@DirtiesContext` onto every test as a default fix for dirty state; it is expensive and does not substitute for proper DB cleanup.

## 18. CI Quality Gates for Transaction Boundaries

A test suite should protect both module boundaries and transactions:

| Verification Layer | Question | Example |
| --- | --- | --- |
| Module structure | Does `orders` call only `inventory`'s public API? | `ApplicationModules.verify()` |
| Web validation | Is bad input blocked before DB writes? | HTTP 400, zero rows |
| Commit | Does HTTP 201 create a row visible after the request? | JDBC query after `MockMvc` |
| Rollback | Does a failure after `saveAndFlush()` remove the row? | HTTP 409, `COUNT(*)=0` |
| Live server | Is the server transaction independent of the test transaction? | `RANDOM_PORT` + `TestRestTemplate` |
| Events/database | Do post-commit side effects execute properly? | `Scenario`, listener tests, Testcontainers |

Add an independent architecture test:

```java
// src/test/java/com/acme/bookstore/ModuleArchitectureTests.java
package com.acme.bookstore;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesRemainValid() {
        ApplicationModules.of(
                BookstoreApplication.class).verify();
    }
}
```

Run through your JUnit-configured build tool:

```bash
./gradlew test
```

Or:

```bash
./mvnw test
```

In CI, if integration tests or Testcontainers live in separate tasks or profiles, run those required groups as well. Do not conclude "transactions are tested" if the pipeline only runs unit tests with mocked repositories or `@Transactional` tests observing uncommitted state.

### A Refactor That Tests Should Catch

Suppose a developer removes `@Transactional` from `DefaultOrderApplication.place(...)`. Repository `saveAndFlush()` may still run in **its own repository transaction**, committing the row before calling inventory. When inventory subsequently throws, the saved row **may fail to roll back** with the use case.

In that case:

- The HTTP 409 test might still pass because `OrderErrorAdvice` handles the exception.
- `failedRequestRollsBackFlushedRow()` will catch the leftover row in the database.
- An assertion inspecting service annotations could also catch the change, yet **testing DB state** directly proves the transactional consequence.

This shows why a **rollback test injecting a failure after a write** provides value beyond checking HTTP status alone.

## 19. Diagnosing Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| HTTP 201 yet JDBC finds no row | Mocked repository, transaction rolled back, wrong datasource, or code did not persist | Check repository bean, datasource, and service call path |
| HTTP 409 yet row still remains | `@Transactional` inactive, wrong rollback rule, or `REQUIRES_NEW` | Inspect proxy, propagation, and exception path |
| `saveAndFlush()` succeeds and test treats it as commit | Confusing flush with commit | Query independently **after the request** |
| `@Transactional` test sees row then rolls back itself | Test-managed transaction wraps the service | Remove `@Transactional` from commit/rollback tests |
| `RANDOM_PORT` test leaves row despite test `@Transactional` | Server uses separate transaction/thread | Clean DB explicitly or use isolated fixtures/schema |
| `NoSuchBeanDefinitionException: StockReservation` | `inventory` module excluded in STANDALONE | Use `@MockitoBean StockReservation` |
| Module test lacks entity/repository | Wrong JPA auto-config, entity scan, package, or dependency | Check module bootstrap and Spring Data JPA setup |
| H2 SQL/DDL errors | Reserved table/column name, dialect mismatch, or missing schema | Check `purchase_orders`, test DDL, and dialect |
| Rollback query gives confusing results | Same test transaction or same persistence context | Read from an appropriate connection/transaction after request |
| Rollback missing on checked exception | Default rollback excludes checked exceptions | Declare `rollbackFor` and matching test |
| `@Transactional` on private/internal call skipped | Self-invocation or non-proxied method | Move transaction to public proxy-invoked service entry |
| Event test sees publish yet listener hasn't run | `AFTER_COMMIT`, async, or unbootstrapped listener | Verify commit and use event integration tests |
| HTTP returns 403 before reaching service | Security/CSRF filter blocked request | Supply test principal/CSRF per policy |
| H2 tests pass, production hits lock errors | H2 does not represent production concurrency/locking | Testcontainers + real database engine |

### Investigation Workflow

1. **Module scope:** Does `@ApplicationModuleTest` bootstrap `orders` properly? Is inventory mocked at its public API?
2. **Test transaction:** Is the test `@Transactional`? Does the request use `MockMvc` or a live HTTP server?
3. **Service boundary:** Is `@Transactional` on the concrete bean method and invoked via a proxy?
4. **Database:** Did `saveAndFlush` send SQL without committing yet? Did the test query after the request and outside test-managed transactions?
5. **Exception:** Does the error escape through the transaction interceptor and trigger the rollback rule?
6. **External effects:** Which side effects belong to another transaction manager or after-commit listeners?
7. **Quality gate:** Run `ApplicationModules.verify()`, commit tests, rollback tests, and matching event/integration tests.

## 20. Hands-On Exercise

**Scenario:** The `POST /orders` endpoint writes to `purchase_orders` and then checks inventory. The tech lead wants to guarantee **no orphaned orders** exist when stock is insufficient, and that successful requests truly commit.

**Tasks:**

1. Create `BookstoreApplication`, the `orders` and `inventory` modules, and the package tree from section 3.
2. Use Spring Data JPA, test H2, and real `PurchaseOrderRepository` inside `orders`.
3. Write `DefaultOrderApplication.place(...)` with `@Transactional`, `saveAndFlush()`, then `StockReservation.reserve(...)`.
4. Write `OrderController` returning 201 on success and advice returning 409 when inventory rejects.
5. Create `OrdersTransactionBoundaryTests` under `com.acme.bookstore.orders` with `@ApplicationModuleTest`, `@AutoConfigureMockMvc`, `@MockitoBean StockReservation`, and **without `@Transactional` on the test**.
6. Send HTTP 201 via `MockMvc`, extract the response ID, check `purchase_orders` via JDBC **after the request**, then confirm reading via GET.
7. Configure mock `doThrow(...)` after `saveAndFlush()`, verify HTTP 409 and `COUNT(*)=0`.
8. Send invalid JSON/validation requests and verify **no DB writes** or inventory interactions occur.
9. On a test branch, **remove `@Transactional` from the service**, watch the rollback test fail, then restore it.
10. Write a `@Transactional` test wrapping `MockMvc`, observe that reading rows in the same transaction does not prove commit, and explain the difference.
11. Create a `RANDOM_PORT` variant with `TestRestTemplate` and explicit database cleanup without relying on test-client rollback.
12. If adding `OrderPlaced`, write an event test confirming the `AFTER_COMMIT` listener runs only after a successful commit.
13. Run `ApplicationModules.of(BookstoreApplication.class).verify()` and the transaction tests in CI; add Testcontainers if the production database has critical isolation/locking behaviors.

**Completion criteria:**

- Explain accurately why **commit ≠ flush**, and identify why `@Transactional` belongs on the application service.
- Have an HTTP 201 test proving the row is visible **after the request**.
- Have an HTTP 409 test proving the transaction rolls back the flushed write when the service throws an unchecked exception.
- Avoid using same-thread `@Transactional` tests as proof of commit.
- Distinguish `MockMvc` from live HTTP tests and know how to clean up data in both cases.
- Maintain architecture, database, and event quality gates aligned with business scope.

## 21. Self-Check Questions

1. Does `saveAndFlush()` mean the transaction has committed? Why or why not?
2. Why should `@Transactional` sit on a use case/application service instead of wrapping the entire controller by default?
3. If a `@Transactional` test sends a request via `MockMvc` and sees the row via JDBC, is that sufficient proof of commit?
4. Can HTTP 201 appear when the database hasn't actually persisted the data? What assertion should be added?
5. Why must the 409 test intentionally throw **after `saveAndFlush()`** to test the rollback boundary meaningfully?
6. If `@Transactional` is removed from the service, how can Spring Data repositories form independent transactions and what consequence follows?
7. What does `RANDOM_PORT` change about threads and transactions compared to `MockMvc`?
8. Does `@TransactionalEventListener(AFTER_COMMIT)` run when a transaction rolls back? Is a standalone `PublishedEvents` assertion enough to prove the listener ran?
9. Why doesn't a local JPA rollback automatically undo an inventory reservation already performed in an external system?
10. When is `rollbackFor` needed, and why can a method calling another `@Transactional` method on `this` bypass the proxy?
11. If `REQUIRES_NEW` writes an audit log in a separate transaction, what should an order-rollback test expect?
12. How should quality gates combine `verify()`, HTTP contracts, database state, and event tests?

## Summary

**Verifying transaction boundaries across requests** means verifying DB effects after an HTTP use case, not just checking `@Transactional` presence or HTTP status codes. Place transactions on **application services** invoked through Spring proxies, use `@ApplicationModuleTest` and `MockMvc` to run real controllers, services, and repositories inside the module, and mock cross-module APIs with `@MockitoBean`. In tests **without a test-managed transaction**, assert the row exists **after HTTP 201** and disappears **after HTTP 409** caused by an unchecked exception thrown after `saveAndFlush()`. Always distinguish `MOCK` from `RANDOM_PORT`, understand `flush` vs. `commit`, default rollback rules, and `REQUIRES_NEW`. Finally, keep `ApplicationModules.verify()` in CI alongside event tests, production-compatible database tests, and integration tests to protect both **architectural boundaries** and **business consistency**.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework — Using `@Transactional` and Proxy Semantics](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework — Rolling Back Declarative Transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Modulith — Application Events and Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html)
