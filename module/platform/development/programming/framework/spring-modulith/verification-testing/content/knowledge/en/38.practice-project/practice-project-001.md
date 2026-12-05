# Bootstrapping a Small Three-Module Spring Modulith Application

> **Chapter:** Practice Project  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — building and verifying architectural boundaries with `ApplicationModules`, module dependency rules, `@ApplicationModuleTest`, events, databases, integration testing, and CI quality gates to prevent invalid dependencies and regressions.

## 1. Problem Statement, Target Architecture, and Completion Criteria

Build a **runnable** Spring Boot application named `shop`, organized into **three application modules** discovered by Spring Modulith via three direct subpackages:

| Module | Responsibility | Exposed to Other Modules | Forbidden Actions |
| --- | --- | --- | --- |
| `inventory` | Look up sample stock availability | `inventory.StockAvailability` | Do not expose internal JDBC repository |
| `orders` | Accept order placement requests, check stock, save orders, publish `OrderPlaced` | `orders.PlaceOrderCommand`, `orders.OrderManagement`, `orders.OrderPlaced` | Do not call `inventory.internal` or write to `billing` tables |
| `billing` | Receive `OrderPlaced`, create sample receipt/billing record | No other API needs to be exposed yet | Do not read `orders.internal` to fetch aggregates |

The dependencies have clear directionality:

```mermaid
flowchart LR
    B["billing"] -->|"public OrderPlaced"| O["orders"]
    O -->|"public StockAvailability"| I["inventory"]
    I --- S["No dependency on orders/billing"]
```

There is no `inventory → orders`, `orders → billing`, or cycle. Events allow `orders` to **avoid knowing the consumer** `billing`, even though `billing` must know the event type published from `orders`.

**Minimum acceptance criteria:**

1. `POST /orders` with `SKU-001` and `quantity=2` returns HTTP `201`, writes one `placed_orders` row and one `billing_receipts` row.
2. `POST /orders` with `SKU-OUT` (out of stock) returns HTTP `409`, saves no order, and creates no billing receipt.
3. `ApplicationModules.of(ShopApplication.class).verify()` **PASSes** with the valid structure and **FAILs** if a production dependency violating a boundary is added.
4. `@ApplicationModuleTest` for `orders` boots only the module under test and a stub for public `StockAvailability`, then uses `PublishedEvents` to verify `OrderPlaced`.
5. `@SpringBootTest` verifies the coordination of all three modules, JDBC, and the synchronous event listener.
6. The build runs JUnit and returns a non-zero exit code when a required test fails.

**Intentional scope:** This is a starter project and does not yet solve concurrent reservation, idempotency, durable outbox, broker retry, or production security. The extension section at the end specifies when to add those guarantees so we avoid equating a "working demo" with an "exactly-once system."

## 2. Creating the Maven Project and Package Layout

### 2.1. Tools and Sample Versions

- JDK **21**.
- Maven Wrapper (`mvnw` / `mvnw.cmd`) from Spring Initializr or a pre-generated project.
- Spring Boot **3.5.0** and Spring Modulith **1.4.0** are an **illustrative version pair** from the same generation; when creating a new project, choose currently supported/compatible patches according to the BOM and verify dependency resolution in your actual environment.
- Spring Web, Spring JDBC, H2, Spring Modulith starter core/test, Spring Boot starter test.

The snippets use **Java 21**, JUnit Jupiter, AssertJ, and JDBC. H2 is only an **embedded database for practice** and must not be treated as evidence of locking/SQL behavior equivalent to production PostgreSQL.

### 2.2. Minimal `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>shop-modulith</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <name>shop-modulith</name>

    <properties>
        <java.version>21</java.version>
        <spring-modulith.version>1.4.0</spring-modulith.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.modulith</groupId>
                <artifactId>spring-modulith-bom</artifactId>
                <version>${spring-modulith.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-jdbc</artifactId>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <scope>runtime</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-starter-core</artifactId>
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
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

**Version note:** This is a baseline to reproduce the lesson's structure, not a claim that these are the latest versions. When creating a real project, use supported patch releases and a compatible BOM. Do not arbitrarily pair a newer Spring Boot with an older Spring Modulith just because Maven can resolve the dependencies.

### 2.3. Target File Layout

```text
shop-modulith/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/shop/
    │   │   ├── ShopApplication.java
    │   │   ├── inventory/
    │   │   │   ├── StockAvailability.java
    │   │   │   └── internal/JdbcStockAvailability.java
    │   │   ├── orders/
    │   │   │   ├── PlaceOrderCommand.java
    │   │   │   ├── OrderPlaced.java
    │   │   │   ├── OutOfStockException.java
    │   │   │   ├── OrderManagement.java
    │   │   │   ├── OrderController.java
    │   │   │   └── internal/JdbcOrderRepository.java
    │   │   └── billing/
    │   │       └── internal/BillingEventListener.java
    │   └── resources/
    │       ├── application.yml
    │       ├── schema.sql
    │       └── data.sql
    └── test/java/com/example/shop/
        ├── ModuleArchitectureTest.java
        ├── ShopFlowIntegrationTest.java
        └── orders/OrdersModuleTest.java
```

Place `ShopApplication` in the root package `com.example.shop`; the three packages `inventory`, `orders`, and `billing` sit **at the same level** directly beneath it. Do not accidentally place the modules under `com.example.shop.config` or `com.example.shop.app.modules` and assume Spring Modulith will discover them identically to the diagram.

### 2.4. Entry Point

`src/main/java/com/example/shop/ShopApplication.java`:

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

Spring Boot component-scans from `com.example.shop`, so it finds beans across all three modules. Spring Modulith analyzes direct subpackages as application modules under the default configuration. **Component scanning and architectural verification are two different mechanisms**: the fact that the application runs does not mean all module dependencies are valid.

## 3. H2 Configuration and Small, Ownership-Aligned Seed Data

### 3.1. `application.yml`

```yaml
spring:
  application:
    name: shop-modulith
  datasource:
    generate-unique-name: true
  sql:
    init:
      mode: always
```

This is a **local/demo configuration**; do not use it directly with a production DB. With H2 on the classpath and no manual JDBC URL set, Spring Boot picks an embedded database; `generate-unique-name: true` separates database names per application context, preventing two different test contexts from re-initializing the same fixed-name database. Boot executes `schema.sql` before `data.sql`. **Within the same cached context**, test methods can still see each other's data if not cleaned up.

### 3.2. `schema.sql`

```sql
-- Owner: inventory
CREATE TABLE inventory_stock (
    sku VARCHAR(64) PRIMARY KEY,
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0)
);

-- Owner: orders
CREATE TABLE placed_orders (
    id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

-- Owner: billing
CREATE TABLE billing_receipts (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

The schema consists of only three tables — **each module owns one table**. `billing_receipts.order_id` is a reference ID per the event contract, not an invitation for `billing` to access `orders.internal.JdbcOrderRepository`. In a real application, each module should own its corresponding migration/schema; use Flyway/Liquibase, a production DB engine, and clear migration conventions instead of relying on `schema.sql` for all environments.

### 3.3. `data.sql`

```sql
INSERT INTO inventory_stock (sku, available_quantity)
VALUES ('SKU-001', 10);

INSERT INTO inventory_stock (sku, available_quantity)
VALUES ('SKU-OUT', 0);
```

**Two SKUs are enough for the demo:** one positive control and one negative control. Do not seed a customer/payment/shipping graph because the current requirements do not use them. The fixed seed here only serves the local application; in integration tests, use distinct order IDs and clean up the exact rows.

### 3.4. Transaction Boundary to Keep in Mind When Reading the Example

Successful order placement performs two JDBC operations in **the same service transaction**:

```text
OrderManagement.place(command)  @Transactional
  ├── inventory.StockAvailability.hasStock(...)  [read]
  ├── orders JdbcOrderRepository.save(...)       [write]
  └── ApplicationEventPublisher.publishEvent(...)
         └── billing @EventListener(...)         [write, synchronous]
COMMIT
```

This is a **synchronous event** so the starter setup is easy to inspect. If `billing` throws a runtime exception inside the listener, the current DB transaction can roll back. That also shows the modules are **coupled in transaction and latency**: later extension lessons will move to after-commit/async publication with a durable mechanism. Do not claim the demo achieves at-least-once/exactly-once or protection against broker crashes.

## 4. `inventory` Module: Public Port, Private JDBC Adapter

### 4.1. Public API Only Returns Lookup Results

`src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {

    boolean hasStock(String sku, int quantity);
}
```

`orders` only needs to know **whether sufficient stock is available**. Do not leak `InventoryEntity`, `InventoryJdbcRepository`, or `DataSource` outside the module.

### 4.2. Implementation Lives in `internal`

`src/main/java/com/example/shop/inventory/internal/JdbcStockAvailability.java`:

```java
package com.example.shop.inventory.internal;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import com.example.shop.inventory.StockAvailability;

@Repository
public class JdbcStockAvailability implements StockAvailability {

    private final JdbcTemplate jdbc;

    public JdbcStockAvailability(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public boolean hasStock(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            return false;
        }

        List<Integer> quantities = jdbc.query(
                "SELECT available_quantity FROM inventory_stock "
                    + "WHERE sku = ?",
                (rs, rowNum) -> rs.getInt("available_quantity"),
                sku
        );

        return !quantities.isEmpty()
                && quantities.get(0) >= quantity;
    }
}
```

For `SKU-001`, the module returns `true` when quantity ≤ 10; for `SKU-OUT` or a non-existent SKU, it returns `false`. There is no need to mock JPA entities or build an inventory graph in the `orders` module.

**Business limitation:** Checking stock availability is not the same as **reserving/deducting stock**. Two concurrent requests can both read a quantity of 10. This is an intentional MVP limitation; when moving on to concurrency, add `reserve`/optimistic locking inside the `inventory` module along with appropriate integration tests.

### 4.3. First Boundary Check

In the `orders` service, only the following is allowed:

```java
import com.example.shop.inventory.StockAvailability;
```

Do not use:

```java
// Anti-pattern: orders production code accesses an internal API.
import com.example.shop.inventory.internal.JdbcStockAvailability;
```

Java can compile it because `JdbcStockAvailability` is `public`, yet **Spring Modulith architecture verification** must block dependencies into an internal package under the default module configuration. This is an intentional test in section 8.

## 5. `orders` Module: Public Command, Transaction, and REST Endpoint

### 5.1. Command Validated at the Boundary

`src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, String sku, int quantity
) {
    public PlaceOrderCommand {
        if (orderId == null || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("INVALID_ORDER_INPUT");
        }
    }
}
```

`orderId` is assigned once by the application for each new request. The demo does not yet support a client-supplied idempotency key; therefore, retrying the same HTTP request after a response timeout **can create a new order**. The extensions section will add request identity when addressing real-world retries.

### 5.2. Event Published via the Public Package

`src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String sku,
        int quantity
) {}
```

`OrderPlaced` resides in the root `orders` package, so it can be consumed by the `billing` module as a published contract when Spring Modulith applies the default public-package model. The event ID is separated from the order ID, laying the groundwork for deduplication/retry later.

Do not expose `JdbcOrderRepository` or a JPA entity representing the full internal table inside the event, because doing so would couple `billing` to the persistence details of `orders`.

### 5.3. Named Business Error

`src/main/java/com/example/shop/orders/OutOfStockException.java`:

```java
package com.example.shop.orders;

public class OutOfStockException extends RuntimeException {

    public OutOfStockException() {
        super("OUT_OF_STOCK");
    }
}
```

This is an application exception in the public API so the controller can map it to HTTP `409`. Avoid throwing an ambiguous `RuntimeException("something failed")` for a business branch that needs to be tested.

### 5.4. JDBC Repository in `orders.internal`

`src/main/java/com/example/shop/orders/internal/JdbcOrderRepository.java`:

```java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class JdbcOrderRepository {

    private final JdbcTemplate jdbc;

    public JdbcOrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void save(UUID id, String sku, int quantity) {
        jdbc.update(
            "INSERT INTO placed_orders (id, sku, quantity) "
                + "VALUES (?, ?, ?)",
            id, sku, quantity
        );
    }
}
```

`OrderManagement` is part of the `orders` module, so it is allowed to call that **same module's** internal repository. `billing` must not directly import the repository to look up orders.

### 5.5. Application Service Saves the Order and Publishes the Event

`src/main/java/com/example/shop/orders/OrderManagement.java`:

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.example.shop.inventory.StockAvailability;
import com.example.shop.orders.internal.JdbcOrderRepository;

@Service
public class OrderManagement {

    private final StockAvailability stock;
    private final JdbcOrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderManagement(
            StockAvailability stock,
            JdbcOrderRepository orders,
            ApplicationEventPublisher events) {
        this.stock = stock;
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public OrderPlaced place(PlaceOrderCommand command) {
        if (!stock.hasStock(command.sku(), command.quantity())) {
            throw new OutOfStockException();
        }

        orders.save(
                command.orderId(),
                command.sku(),
                command.quantity()
        );

        OrderPlaced placed = new OrderPlaced(
                UUID.randomUUID(),
                command.orderId(),
                command.sku(),
                command.quantity()
        );
        events.publishEvent(placed);
        return placed;
    }
}
```

Module boundaries are preserved in **imports**: `orders` knows only `inventory.StockAvailability`, not its implementation. `OrderManagement` does not know whether `billing` has a listener or not; this is the main benefit of event publication in the mini project.

Regarding transactions, when the service is invoked through a Spring-managed bean/proxy, `@Transactional` wraps the JDBC insert and synchronous event publication. If a synchronous listener writes to the DB using the same DataSource, those operations can participate in the same transaction. Do **not** assume that any external HTTP call, email, or broker publish is rolled back along with the DB.

### 5.6. REST Controller Only Translates HTTP to the Public Command

`src/main/java/com/example/shop/orders/OrderController.java`:

```java
package com.example.shop.orders;

import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderManagement orders;

    public OrderController(OrderManagement orders) {
        this.orders = orders;
    }

    public record CreateOrderRequest(String sku, int quantity) {}

    public record CreateOrderResponse(UUID orderId) {}

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public CreateOrderResponse create(
            @RequestBody CreateOrderRequest request) {
        PlaceOrderCommand command = new PlaceOrderCommand(
                UUID.randomUUID(), request.sku(), request.quantity());
        OrderPlaced placed = orders.place(command);
        return new CreateOrderResponse(placed.orderId());
    }

    @ExceptionHandler(OutOfStockException.class)
    public ResponseEntity<Map<String, String>> outOfStock() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(Map.of("code", "OUT_OF_STOCK"));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<Map<String, String>> invalidInput() {
        return ResponseEntity.badRequest()
                .body(Map.of("code", "INVALID_ORDER_INPUT"));
    }
}
```

The HTTP response returns only `orderId`, and does **not** directly expose internal JDBC rows or the event envelope to the client. This is a small but clear step to distinguish between **HTTP DTO**, **application command**, and **domain event**, even though all three may share some fields.

## 6. `billing` Module: Consuming Events Without Calling `orders` Internals

### 6.1. Simple Synchronous Listener to Observe the Flow

`src/main/java/com/example/shop/billing/internal/BillingEventListener.java`:

```java
package com.example.shop.billing.internal;

import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import com.example.shop.orders.OrderPlaced;

@Component
public class BillingEventListener {

    private final JdbcTemplate jdbc;

    public BillingEventListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @EventListener
    public void on(OrderPlaced event) {
        jdbc.update(
            "INSERT INTO billing_receipts "
                + "(event_id, order_id, quantity) VALUES (?, ?, ?)",
            event.eventId(),
            event.orderId(),
            event.quantity()
        );
    }
}
```

**Point to observe:** `billing` imports `orders.OrderPlaced` — the public event contract — rather than `orders.internal.JdbcOrderRepository`. `orders` has no reverse import to `billing`; thus, no module cycle is created.

### 6.2. What Exactly Does the Demo Prove?

| Included in MVP | Not Yet in MVP |
| --- | --- |
| Producer publishes `OrderPlaced` via `ApplicationEventPublisher` | Durable event publication/outbox |
| `@EventListener` listener is invoked synchronously by Spring | Async processing / after-commit listener |
| Billing writes a row with `eventId` for observation | Replay/idempotency when the same event is redelivered |
| JDBC sharing the same DataSource can join the service transaction | Distributed transaction with an external service |
| Public event contract between two modules | Authorization, privacy policy, consumer schema versioning |

Because `billing_receipts.event_id` has a primary key, a re-sent event ID can trigger a duplicate-key exception. **That is not safe duplicate handling**: for an idempotent consumer, you need a receipt + business effect in one transaction, payload conflict checks, and a retry policy. This lesson only bootstraps the three modules and protects their boundaries; it does not claim to solve reliability problems.

### 6.3. Actual Call Diagram

```mermaid
sequenceDiagram
    actor Client
    participant O as orders
    participant I as inventory
    participant D as JDBC / H2
    participant B as billing
    Client->>O: POST /orders {sku,quantity}
    O->>I: hasStock(sku,quantity)
    I->>D: SELECT inventory_stock
    D-->>I: available_quantity
    I-->>O: true
    O->>D: INSERT placed_orders
    O->>B: publish OrderPlaced (synchronous)
    B->>D: INSERT billing_receipts
    O-->>Client: 201 {orderId}
```

This sequence is observed when using synchronous `@EventListener`; when switching to `@ApplicationModuleListener` or an asynchronous broker listener, the commit/callback ordering and testing approach must change. Do not mechanically change the annotation and keep assertions expecting "the billing row exists immediately after HTTP 201" if the listener becomes eventual.

## 7. Running the Application and Testing via HTTP

### 7.1. Boot the Project

Inside the `shop-modulith` directory (with the Maven Wrapper created):

```bash
# Linux/macOS:
./mvnw spring-boot:run

# Windows PowerShell uses the equivalent wrapper:
# .\mvnw.cmd spring-boot:run
```

If the Spring context fails to start, check the root cause first: missing JDBC/H2 dependency, invalid SQL schema, duplicate bean name, incompatible BOM versions, or packages not located under `com.example.shop`. Do not randomly add fixture data to "patch" a dependency injection failure.

### 7.2. Happy Path

```bash
curl -i -X POST http://localhost:8080/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"SKU-001","quantity":2}'
```

The expected result is HTTP `201 Created` and JSON containing a server-assigned `orderId`:

```json
{
  "orderId": "11111111-1111-1111-1111-111111111111"
}
```

The UUID above only illustrates the **format**, not a fixed ID that the server actually returns. With the example's `OrderManagement`, success creates:

```text
placed_orders:
  id=<returned orderId>, sku=SKU-001, quantity=2

billing_receipts:
  event_id=<separate UUID of OrderPlaced>
  order_id=<same orderId>, quantity=2
```

Do not pre-create `billing_receipts` via SQL seed for the happy-path test: if you seed the outcome before calling the service, the test can PASS even if the production listener does nothing.

### 7.3. Out of Stock

```bash
curl -i -X POST http://localhost:8080/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"SKU-OUT","quantity":1}'
```

Expect HTTP `409 Conflict`:

```json
{
  "code": "OUT_OF_STOCK"
}
```

Because validation succeeds and `StockAvailability.hasStock` returns `false`, `OrderManagement.place` throws `OutOfStockException` **before** the JDBC insert and event publication.

### 7.4. Invalid Input

```bash
curl -i -X POST http://localhost:8080/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"SKU-001","quantity":0}'
```

Expect HTTP `400 Bad Request` with `{"code":"INVALID_ORDER_INPUT"}`. This is `PlaceOrderCommand` validation, not "out of stock." Do not use the same error fixture for both branches and treat them as equivalent.

### 7.5. A Smoke-Test Table Ready to Copy into a Pull Request

| Request | HTTP | Order Row | Billing Receipt |
| --- | --- | --- | --- |
| `SKU-001`, qty 2 | 201 | +1 | +1 |
| `SKU-OUT`, qty 1 | 409 | +0 | +0 |
| `SKU-001`, qty 0 | 400 | +0 | +0 |
| Non-existent SKU, qty 1 | 409 | +0 | +0 |

Each happy-path request creates a new order ID; because the demo does not yet use idempotency, resending the same HTTP JSON will create a new order if stock is sufficient. Tests must not label that behavior "safe retry."

## 8. Checking Boundaries with `ApplicationModules.verify()`

A running application and correct HTTP responses do not prove that the module architecture is protected. A dependency on `inventory.internal` can still compile if the Java class in that package is `public`.

### 8.1. Structural JUnit Test Independent of Database Data

`src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesTheThreeModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

There is no need to seed `inventory_stock`, `placed_orders`, or `billing_receipts` for this test. `ApplicationModules.of(...)` analyzes the application structure and `verify()` checks architectural rules enforced by the framework such as module boundaries/cycles/dependencies.

**How to interpret the result:**

- PASS: No violations detected against the rules Spring Modulith checks. It does **not** prove that transactions, JSON payloads, event delivery, or security are correct.
- FAIL: Read the dependency path between modules and the offending Java types; fix the import/architecture, do not disable `verify()`.

### 8.2. Negative Probe to Ensure the Gate Works

On an **unmerged** test branch, add a production Java type in the `orders` package with a field directly referencing the **internal implementation** of `inventory`:

```java
// Temporary only to prove the architectural test FAILs.
package com.example.shop.orders;

import com.example.shop.inventory.internal.JdbcStockAvailability;

class IntentionallyBadDependency {
    private JdbcStockAvailability forbidden;
}
```

Because `JdbcStockAvailability` is `public`, Java can compile it, but the bytecode relationship `orders → inventory.internal` violates the default public API boundary and `ModuleArchitectureTest` must FAIL. After confirming, **delete the test type** and return to depending on the published `StockAvailability`.

**Do not just add an unused `import`**: the compiler may strip it from bytecode, leaving the architectural check with no real dependency to detect. Use an actual field/constructor/method reference like in the example, then revert.

### 8.3. Adding Dependency Rules as the Project Grows

When stricter control is needed, you can configure `@ApplicationModule(allowedDependencies = ...)` in `package-info.java` or `@NamedInterface` for exposed packages. However, you do not need those annotations right away to have the three default modules. Only introduce them once you know exactly which module is allowed to depend on which.

An accurate check for the current project is:

```text
Allowed:
  orders   -> inventory (public StockAvailability)
  billing  -> orders    (public OrderPlaced)

Disallowed:
  orders   -> billing
  inventory-> orders
  billing  -> orders.internal.*
  orders   -> inventory.internal.*
```

### 8.4. Do Not Substitute a Database Integration Test for a Structural Test

A `@SpringBootTest` can PASS even if `orders` directly injects `JdbcStockAvailability` from `inventory.internal`: the functional result is still right, yet the architecture is breached. Structural gates and behavioral gates **protect against different classes of bugs**, and CI needs both.

## 9. `@ApplicationModuleTest` and Integration Tests Across Three Modules

### 9.1. Testing the `orders` Module Standalone, Stubbing Public API from `inventory`

By default, `@ApplicationModuleTest` bootstraps the module under test in standalone scope, so the production bean `inventory.internal.JdbcStockAvailability` may not be loaded. Provide a `StockAvailability` stub in the test **via the public interface**.

`src/test/java/com/example/shop/orders/OrdersModuleTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import com.example.shop.inventory.StockAvailability;

@ApplicationModuleTest
@Import(OrdersModuleTest.InventoryStub.class)
class OrdersModuleTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class InventoryStub {

        @Bean
        StockAvailability availableStockForOrdersTest() {
            return (sku, quantity) -> true;
        }
    }

    @Autowired
    OrderManagement management;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void publishesThePublicEventContract(PublishedEvents published) {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-001", 2);

        try {
            OrderPlaced result = management.place(command);

            assertThat(result.orderId()).isEqualTo(orderId);
            assertThat(result.sku()).isEqualTo("SKU-001");
            assertThat(result.quantity()).isEqualTo(2);

            assertThat(published.ofType(OrderPlaced.class))
                    .anySatisfy(event -> {
                        assertThat(event.orderId()).isEqualTo(orderId);
                        assertThat(event.eventId())
                                .isEqualTo(result.eventId());
                        assertThat(event.quantity()).isEqualTo(2);
                    });

            Integer orderRows = jdbc.queryForObject(
                    "SELECT COUNT(*) FROM placed_orders WHERE id = ?",
                    Integer.class, orderId);
            assertThat(orderRows).isEqualTo(1);
        } finally {
            jdbc.update("DELETE FROM placed_orders WHERE id = ?", orderId);
        }
    }
}
```

**Three things being verified:** Public `OrderManagement` handles the command; the JDBC repository saves the row; Spring `PublishedEvents` receives an event with the matching order ID/event ID. This test does not need to seed billing receipts because `billing` is not part of the standalone module context.

**Notes to avoid misunderstanding:**

- Because `orders` still has a JDBC repository, **H2 and `schema.sql`** are still required for this module test. `@ApplicationModuleTest` does not mean "no DB" when the production module uses a DB.
- If you configure another module bootstrap mode, the test bean may conflict with the production `StockAvailability`; keep standalone mode or use an appropriate test replacement.
- `anySatisfy` only proves **there is** a matching event, not **exactly one** event. When strict count verification is needed, add a count assertion matching the `PublishedEvents` API in your current Spring Modulith version.
- The `management.place` call goes through the Spring-managed bean/proxy. Do not mechanically add `@Transactional` to the test method if you intend to observe the service's commit.

### 9.2. Three-Module Integration Test + JDBC + Real Listener

`src/test/java/com/example/shop/ShopFlowIntegrationTest.java`:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import com.example.shop.orders.OrderManagement;
import com.example.shop.orders.OutOfStockException;
import com.example.shop.orders.PlaceOrderCommand;

@SpringBootTest
class ShopFlowIntegrationTest {

    @Autowired
    OrderManagement management;

    @Autowired
    JdbcTemplate jdbc;

    private int countOrders(UUID orderId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM placed_orders WHERE id = ?",
            Integer.class, orderId);
    }

    private int countReceipts(UUID orderId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM billing_receipts WHERE order_id = ?",
            Integer.class, orderId);
    }

    @Test
    void placesOrderAndCreatesBillingReceipt() {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-001", 2);

        try {
            var placed = management.place(command);

            assertEquals(orderId, placed.orderId());
            assertEquals(1, countOrders(orderId));
            assertEquals(1, countReceipts(orderId));
        } finally {
            jdbc.update(
                "DELETE FROM billing_receipts WHERE order_id = ?", orderId);
            jdbc.update(
                "DELETE FROM placed_orders WHERE id = ?", orderId);
        }
    }

    @Test
    void outOfStockHasNeitherOrderNorBillingEffect() {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-OUT", 1);

        assertThrows(OutOfStockException.class,
                () -> management.place(command));

        assertEquals(0, countOrders(orderId));
        assertEquals(0, countReceipts(orderId));
    }
}
```

**Why is this integration test different from the module test?**

- Spring Boot initializes **all three modules**.
- The real `inventory.internal.JdbcStockAvailability` is used against seeded `inventory_stock`.
- The real `billing.internal.BillingEventListener` receives the synchronous event.
- Both written rows in `placed_orders` and `billing_receipts` are observed after the service call/transaction.

The test methods are **not** annotated with `@Transactional`; placing an outer transaction around them would change commit timing and same-connection assertions compared to production. The two tests use distinct UUIDs, so they can run against the same H2 instance without colliding on order IDs; if the project runs tests in parallel, you must also consider schema lifecycle and shared seeds.

### 9.3. Evidence That Must Not Be Conflated

| Test | Proves | Does Not Prove |
| --- | --- | --- |
| `ModuleArchitectureTest` | Static boundary/module dependencies | Business flow, SQL, event commit |
| `OrdersModuleTest` | `orders` module + JDBC + published event contract | Full-context billing listener execution |
| `ShopFlowIntegrationTest` | Coordination across three modules via a single call and synchronous listener | Broker delivery, async retry, crash durability |
| HTTP smoke test | REST/controller/error mapping | Architecture free of internal imports |

This is why the practice project requires **structural tests, module tests, and full integration tests** rather than a single large `@SpringBootTest`.

## 10. Quality Gate in CI and How to Diagnose a Red Build

### 10.1. Running All Three Test Groups

With Maven Wrapper and test classes ending in `Test` as in the example:

```bash
# Structural gate: fast, no need to run the full application context.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Full JUnit tests + configured packaging/lifecycle:
./mvnw -B verify
```

On Windows PowerShell, change `./mvnw` to `.\mvnw.cmd`. If you do not yet have the Maven Wrapper, generate the project via Spring Initializr with the wrapper or use a pre-installed Maven matching your project version.

**Read the test report**, not just `BUILD SUCCESS`:

| Test | Expected Outcome | Failures to Catch |
| --- | --- | --- |
| `ModuleArchitectureTest` | Executed, PASS | Dependency on `internal` / module cycles |
| `OrdersModuleTest` | Executed, PASS | Public event mapping or wrong module wiring |
| `ShopFlowIntegrationTest` | Two tests executed, PASS | Saves even when stock is false; billing listener fails to write |

Maven Surefire usually writes reports under `target/surefire-reports`. With three classes ending in `Test`, default Surefire naming typically discovers them; you still must verify the reports, test counts, and actual configuration. If you later name integration tests `*IT`, you need to configure Maven Failsafe/lifecycle or a separate job; `mvn verify` does not automatically guarantee all `*IT` tests are run.

### 10.2. Sample CI Workflow (GitHub Actions)

`.github/workflows/modulith-gate.yml` in **the practice project you create**, not a file auto-generated by this lesson's worker:

```yaml
name: modulith-gate

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
      - name: Compile, architecture, module and integration tests
        run: ./mvnw -B verify
```

The illustrative workflow uses JDK 21 and the Maven Wrapper committed with the project. In a real organization, pin action revisions per security policy and configure branch protection so **`modulith-gate / verify` is a required check**. If Maven cannot execute due to missing executable permission on the wrapper on Linux, fix the file permissions in the project rather than skipping the job.

Do not use `-DskipTests`, `mvn ... || true`, or CI `continue-on-error: true` to keep the build green when tests fail. A skipped architectural gate cannot prevent boundary violations on merge.

### 10.3. Quality Gate Diagram

```mermaid
flowchart TD
    PR["Push / pull request"] --> COMP["Compile"]
    COMP --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"FAIL"| RED["CI FAIL"]
    ARCH --> MOD["@ApplicationModuleTest + PublishedEvents"]
    MOD -->|"FAIL"| RED
    MOD --> INT["@SpringBootTest: 3 modules + H2"]
    INT -->|"FAIL"| RED
    INT --> REPORT["Verify JUnit discovery/report"]
    REPORT --> GREEN["Required check PASS"]
```

### 10.4. Practical Troubleshooting Table During Bootstrapping

| Symptom | First Cause to Check | Resolution |
| --- | --- | --- |
| Missing `StockAvailability` bean in module test | Standalone `orders` test excludes `inventory.internal` beans | Import a test stub via the public interface |
| Full app has two `StockAvailability` beans | Test config was scanned into runtime or duplicate collaborators exist | Keep `@TestConfiguration` in test scope; inspect context/imports |
| `JdbcTemplate` fails to initialize | Missing Spring JDBC/H2 DataSource | Check dependencies and embedded DB configuration |
| `Table "PLACED_ORDERS" not found` | `schema.sql` did not run in the test context | Check `spring.sql.init.mode`, file path, and DataSource |
| `Table already exists` in second context | Two contexts share a fixed-name H2 database | Use a unique database name per context; do not unintentionally share a JDBC URL |
| HTTP 409 for `SKU-001` | Incorrect seed or `StockAvailability` mapping | Check `data.sql` and the `inventory_stock` query |
| HTTP 500 instead of 409 | Exception handler does not catch `OutOfStockException` properly | Check service throw and controller advice |
| Billing row missing while order row exists | Listener not scanned, using async/after-commit without waiting, or event failure | Check `@EventListener`, component scan, transaction lifecycle |
| Module test PASSes but full integration FAILs | Module test stub masks a real bean/DB bug | Fix full-context wiring; do not turn integration into all mocks |
| `verify()` FAILs even though code compiles | Invalid public/internal module import or cycle | Inspect dependency path and fix via public API |
| CI green even though JUnit didn't run | Test discovery/task was skipped | Inspect Surefire XML; configure a real required check |

### 10.5. Negative Probes Protecting Both Architecture and Behavior

On a temporary branch, run each experiment and **revert**:

1. Add a real field reference from `orders` to `inventory.internal.JdbcStockAvailability`: **structural test FAILs**.
2. In `OrderManagement.place`, remove `events.publishEvent(placed)`: **OrdersModuleTest FAILs** due to missing `PublishedEvents`.
3. In `BillingEventListener`, remove `jdbc.update(...)`: **ShopFlowIntegrationTest FAILs** due to missing receipt.
4. In `JdbcStockAvailability`, always return `true`: integration negative case `SKU-OUT` **FAILs**.

If a mutation does not turn the expected test red, investigate whether the test is asserting on the wrong target, the seed data fails to exercise that branch, or the job is not actually running the test. **Never merge** mutated code.

## 11. Extension Exercises, Handover Checklist, and Self-Check

### 11.1. Practice in Four Stages

**Stage A — Bootstrap skeleton:** Create the Maven project, root `ShopApplication`, and the exact three packages `inventory`, `orders`, `billing`. Add Modulith/JDBC/H2/test dependencies. Run `ModuleArchitectureTest` early to confirm the module model can be analyzed.

**Stage B — Run the first use case:** Implement public `StockAvailability` and `inventory.internal`; `OrderManagement` uses the public API, saves `placed_orders`, and publishes `OrderPlaced`. Add `BillingEventListener` consuming only the public event. Use the exact two inventory seeds and test HTTP 201/409/400.

**Stage C — Verify at the right layers:** Write the architectural test, the module event test with a `StockAvailability` stub, and the full-context integration test checking the billing receipt. Each test has a single reason to exist, avoids unnecessary seed data, and never pulls another module's internal repository into fixtures.

**Stage D — Intentionally break and fix:** Introduce an internal dependency, remove event publication, and remove the billing write. For each fault, predict which test will FAIL; verify the actual report, then revert. Run `mvn verify` as a required check before merging.

### 11.2. Three-Module Project Acceptance Checklist

- [ ] Exactly three direct application module packages exist: `inventory`, `orders`, `billing`.
- [ ] `ShopApplication` is in the root package, and Spring Boot component scan discovers all beans.
- [ ] `pom.xml` uses compatible Spring Boot and Spring Modulith BOMs; Java version is consistent.
- [ ] `inventory.StockAvailability` is a public port; JDBC implementation resides in `inventory.internal`.
- [ ] `orders.OrderManagement` imports only public `StockAvailability`, never `inventory.internal`.
- [ ] `orders` saves `placed_orders` via its own module's repository.
- [ ] `OrderPlaced` is a public event contract; `billing` does not read `orders.internal`.
- [ ] `billing` has a real listener and creates `billing_receipts` from the event.
- [ ] `schema.sql`/`data.sql` serve the local demo and are not misused as production migrations.
- [ ] HTTP happy path returns `201`, out of stock returns `409`, invalid input returns `400`.
- [ ] `ModuleArchitectureTest` runs `ApplicationModules.verify()` and PASSes on valid source.
- [ ] Negative architectural probe with an **actually used dependency** makes `verify()` FAIL.
- [ ] `@ApplicationModuleTest` boots the `orders` module and stubs external dependencies via public interfaces.
- [ ] `PublishedEvents` sees `OrderPlaced` published by the real service with matching order identity/payload.
- [ ] `@SpringBootTest` verifies both positive and negative paths across inventory/DB/billing.
- [ ] Tests use distinct UUIDs per scenario; cleanup does not delete another test's rows.
- [ ] Maven `verify` reports executed tests; CI required check reflects failures.
- [ ] Limitations regarding synchronous listeners, H2 demo, non-reserving stock, and missing retry/idempotency are clearly documented.

### 11.3. Ordered Extension Path After MVP PASSes

| Next Step | Minimal Change | Additional Verification |
| --- | --- | --- |
| **Inventory reservation** | Add `reserve` with transaction/locking | Two concurrent requests do not oversell |
| **Durable events** | Use Spring Modulith publication support/outbox per chosen version | Events are not lost when transaction/relay fails |
| **Async listener** | Switch to after-commit semantics, e.g. `@ApplicationModuleListener` when appropriate | Wait for effect by ID/timeout rather than asserting immediately |
| **Idempotent billing** | Receipt keyed by consumer+event ID and unique constraint | Redelivering the same event does not write effects twice |
| **Production database** | Replace H2 with PostgreSQL/Testcontainers + Flyway | Migrations, transactions, constraints, and isolation |
| **Observability & security** | Minimal metadata logging, auth/validation/metrics | Do not leak contact/token data via events/logs |

Do not cram all extensions into the starter exercise and overwhelm the learner's initial checkpoint. Only advance when **the three minimum tests already PASS** and the limitations of the previous step are understood.

### 11.4. Self-Check Questions

1. Why does placing `ShopApplication` inside `com.example.shop` affect discovery of the three modules?
2. In the dependency diagram, why is `billing → orders` valid when referencing only public `OrderPlaced`, whereas `orders → billing` creates a cycle risk?
3. Does a passing Java compilation prove that an `inventory.internal` import is valid according to Spring Modulith?
4. When running `@ApplicationModuleTest` only for `orders`, why is a `StockAvailability` test stub needed?
5. Why must the stub implement the **public interface** instead of injecting `inventory.internal.JdbcStockAvailability`?
6. What does `PublishedEvents` prove about `OrderPlaced`? Does it prove that the billing row was committed?
7. Why must `ShopFlowIntegrationTest` observe both `placed_orders` and `billing_receipts`?
8. With a synchronous `@EventListener`, how can a listener failure affect the source transaction?
9. What changes in the test when switching `@EventListener` to an after-commit/async listener?
10. Why does the demo `StockAvailability.hasStock` not yet prevent overselling?
11. Why is having a primary key on `billing_receipts.event_id` not sufficient to guarantee idempotent redelivery?
12. If CI returns `BUILD SUCCESS` while `OrdersModuleTest` is absent from the report, would you consider the quality gate to have protected the event contract?

### 11.5. Deliverables Upon Project Completion

The learner's deliverable package includes: the module dependency diagram; Maven/Java/SQL/YAML source code following the structure; three JUnit test groups; sanitized screenshots/text of HTTP `201`/`409` responses or console test logs; the Surefire report confirming tests executed; and a short log of two negative probes (one architectural, one behavioral) that FAILED for the expected reason on a test branch.

**Remember:** Bootstrapping a **three-module** Spring Modulith application is more than creating three packages. You need properly directed public APIs (`orders → inventory`, `billing → orders` via events), clear data ownership per module, a runnable flow, and **three verification layers**: `ApplicationModules.verify()` for architecture, `@ApplicationModuleTest`/`PublishedEvents` for module behavior, and `@SpringBootTest` for JDBC/event integration. When CI genuinely runs all three, the project has a small, extensible foundation capable of catching regressions early.
