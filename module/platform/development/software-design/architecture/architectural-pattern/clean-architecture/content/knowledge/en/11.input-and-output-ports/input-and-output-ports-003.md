# Interface Ownership and Port Placement Based on Usage Policy

## 1. Why Does Interface Placement Determine Changeability?

An e-commerce application has a use case for quoting shipping fees. The use case must read an order; the current implementation uses PostgreSQL. The development team creates an `OrderRepository` interface directly inside the `infrastructure.jpa` package and has the use case import it:

```java
// Anti-example: application imports an abstraction owned by infrastructure.
import infrastructure.jpa.OrderRepository;

public final class QuoteShipping {
    private final OrderRepository repository;

    public QuoteShipping(OrderRepository repository) {
        this.repository = repository;
    }
}
```

Even with an interface and constructor injection, **source-code dependency still points from application to infrastructure**. When the repository switches to another API or the infrastructure package is replaced, the use-case code may have to change its imports, return types, or call sites. Naming something `Repository` or adding an interface does not automatically make an architecture clean.

In **Clean Architecture**, the critical design question is:

> **Who needs a capability, who defines the contract for that capability, and who implements it?**

Under the **Dependency Rule**, components containing policy must not be locked into UI, database, framework, or vendor details. One way to achieve this is to **let the party owning the usage policy define the port/interface according to its own needs**, while outer adapters depend on that contract to implement it.

This lesson belongs to the **Input and Output Ports** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module goal is to apply Clean Architecture to separate business policy from UI, database, and frameworks via the Dependency Rule; design entities, use cases, boundaries, adapters, and composition roots; and test dependencies so the system stays easy to change.

**After this lesson, you can** distinguish input ports and types of output ports, decide whether an interface belongs in domain or application, explain import direction versus runtime call flow, build a complete Java example from HTTP to use case and database, test with fakes, and spot interfaces that have the right name but wrong ownership.

## 2. What Is a "Port"?

A **port** is **a communication contract at an architectural boundary**, representing a capability or usage style that the policy owner wants to provide or requires to be provided. A port is commonly an interface in object-oriented languages, though it can be expressed as a function, protocol, abstract type, or stable public signature.

The essence is not the `interface` keyword. The essence is **a contract describing intent**, free of implementation details that the policy side should not know.

For example, a use case might need:

```java
// Contract for a capability the application needs.
interface OrderReader {
    Optional<Order> findById(String id);
}
```

The use case wants to "find an order by ID"—it does not necessarily want to "run SELECT from the orders table", "use JpaRepository", or "call GET on service X".

### 2.1. Ports and Adapters Are Different

| Concept | Role | Example |
| --- | --- | --- |
| **Port** | Defines a needed or provided contract | `OrderReader.findById` |
| **Adapter** | Translates a specific protocol/mechanism into port calls or implements a port | `JdbcOrderReader`, `HttpQuoteController` |
| **Use case/interactor** | Executes policy and sequencing for an application action | `QuoteShippingInteractor` |
| **Domain entity/service** | Protects core invariants and business calculations | `Order.shippingFeeVnd()` |
| **Composition root** | Selects implementations, configures, and wires objects | Spring `@Configuration` or `main` |

A port **does not require having multiple adapters today**. Having only one JDBC adapter today is still valuable if this boundary shields policy from persistence details. Conversely, do not create an interface for every class that never crosses a boundary or has no swappable capability.

## 3. Input Ports, Output Ports, and Output Boundaries

### 3.1. Input Port: The Outside World Asks the Application to Achieve a Goal

An **input port** (*inbound/driving port*) describes **an action the application offers to callers**. For example:

```java
public interface QuoteShippingInputPort {
    void execute(QuoteShippingRequest request,
                 QuoteShippingOutputPort output);
}
```

- **Contract owner:** the **application/use case** layer.
- **Implementer:** the interactor/use case in the application layer.
- **Caller:** HTTP controller, CLI handler, message consumer, or test—all on the outside.
- **Signature:** request/response models owned by application or domain, never accepting `HttpServletRequest`/`ResponseEntity`.

In Clean Architecture, the interactor itself can **be the class with a public `execute(...)` method** without extracting an input port interface if there is no need for abstraction. When choosing an interface, do so for clear reasons such as encapsulating the use-case API, clarifying a module contract, or keeping multiple driving adapters decoupled from the concrete interactor class.

### 3.2. Output Port for Infrastructure: The Application Needs an External Capability

A use case may need data access, payment processing, event publishing, or notifications:

```java
public interface OrderReader {
    Optional<Order> findById(String orderId);
}
```

- **Contract owner:** normally the **application** layer, because the use case needs that capability.
- **Implementer:** infrastructure adapters such as JDBC, HTTP gateway, filesystem.
- **Runtime caller:** the use case calls the interface; the adapter object receives the call.
- **Import direction:** the adapter imports the application interface, not the other way around.

This kind is often called an **outbound/driven port**, **gateway boundary**, **repository port**, or **secondary port** in Ports & Adapters terminology. Names vary; the role and dependency direction are what matter.

### 3.3. Output Boundary for Presenters: The Application Publishes Results

In the **Interactor – Output Boundary – Presenter** presentation of Clean Architecture, the use case invokes an output boundary to report outcomes to an outer presenter:

```java
public interface QuoteShippingOutputPort {
    void quoteReady(QuoteShippingResponse response);
    void orderNotFound(String orderId);
}
```

- **Contract owner:** the **application/use case** layer, because the use case determines which outcome categories are meaningful.
- **Implementer:** HTTP, CLI, desktop UI presenter, or another output adapter.
- **Data types:** inner/use-case types, containing no HTTP status codes or `ResponseEntity`.
- **Runtime call direction:** the use case calls the presenter through the interface.
- **Source import direction:** the presenter imports the output boundary; the use case does not import the presenter.

**Terminology note:** Some literature calls both repository gateways and presenter boundaries *output ports*, while others separate them into *outbound ports* and *output boundaries*. In team discussions, specify whether you mean **an external capability the use case calls** or **a contract for presenting use-case outcomes**, rather than relying on the ambiguous word "output".

### 3.4. Comparison Table of the Three Contract Types

| Contract | Where is it defined? | Who uses it at runtime? | Who implements it? | Example |
| --- | --- | --- | --- | --- |
| Input port | Application | HTTP/CLI adapter invoking the use case | Interactor in application | `QuoteShippingInputPort` |
| Outbound/gateway port | Application, or domain when domain itself needs a capability | Use case/domain policy calls it | Persistence/network adapter | `OrderReader`, `PaymentGateway` |
| Output boundary/presenter port | Application | Use case calls it to emit results | Presenter/output adapter | `QuoteShippingOutputPort` |

**Ports are not classified solely by data-flow direction.** An input port can return a result. An output port reading a database returns data *into* the use case. "Input"/"output" refers to **the direction of capability usage relative to the application core**, not `void` vs. return value.

## 4. Interface Ownership Based on Usage Policy

A pragmatic design rule is:

> **Place an abstraction at the lowest layer stable enough in policy that the consumer needs to know, avoiding forcing policy layers to import detail layers.**

This is not a mandate that "every interface goes in an `interfaces` folder". Identify **who has the authority to define the contract's semantics**.

### 4.1. When the Use Case Needs to Read Orders

`OrderReader` is placed in `application` because the use case defines what it needs: finding an order to calculate shipping. The database adapter depends on it.

```text
application
  QuoteShippingInteractor ---------> OrderReader (interface)
                                          ^
                                          | implements/import
adapter.jdbc                         JdbcOrderReader
                                          |
                                          v
                                      PostgreSQL
```

**If the interface is kept in `infrastructure`:** the use case must import infrastructure just to know `OrderReader`, defeating part of the Dependency Rule despite using DI.

### 4.2. When a Domain Policy Needs a Domain Concept

Sometimes a domain service genuinely needs to query a business capability, such as `BusinessCalendar` to determine valid settlement days:

```java
// Domain-level abstraction when domain policy needs this capability.
public interface BusinessCalendar {
    boolean isSettlementDay(LocalDate date, MarketId market);
}
```

Then `BusinessCalendar` can live in **domain**, provided it describes a core capability in domain language and domain policy depends on it directly. An outer adapter implements it using calendar data or a specialized service.

However, do not bring network I/O into the domain by default. If the use case can fetch the calendar via an application port and **pass a data snapshot into domain policy**, that is usually easier to test and reason about for consistency.

### 4.3. When Only an Adapter Needs a Technical Abstraction

Not every interface belongs in domain/application. For example, a `JsonSerializer` used only within the web adapter, or a `JdbcConnectionFactory` used only within the persistence adapter, can be defined in the adapter/infrastructure layer because **only that layer needs it**.

Do not force JSON serialization, HTTP retries, JDBC connection pools, or logging infrastructure into domain concepts just to "point every interface inward".

### 4.4. When Multiple Use Cases Share a Need

If `QuoteShipping` and `ConfirmOrder` both need to read orders, they can share an `OrderReader` port—**if the contract genuinely matches both needs**. Do not create an `IGenericRepository<T>` with `findAll`, `saveAll`, `criteriaQuery`, and dozens of methods merely for "reuse".

An oversized port forces the application to know ORM concepts or forces test fakes to implement unused methods. Prefer **small, purpose-driven interfaces**, and unify them only when semantics align, not because they touch the same storage table.

## 5. The Dependency Rule and Two Directions to Distinguish

```mermaid
flowchart TB
    subgraph Outer["Interface Adapters / Frameworks & Drivers"]
      WEB["HTTP Controller"]
      PRES["HTTP Presenter"]
      JDBC["JDBC Order Reader"]
      BOOT["Composition Root"]
    end
    subgraph UseCase["Application / Use Case"]
      IN["QuoteShippingInputPort"]
      UC["QuoteShippingInteractor"]
      OUT["QuoteShippingOutputPort"]
      READER["OrderReader"]
    end
    subgraph Domain["Domain / Enterprise Rules"]
      ORDER["Order.shippingFeeVnd()"]
    end
    WEB -->|"depends on"| IN
    UC -.->|"implements"| IN
    UC --> OUT
    UC --> READER
    UC --> ORDER
    PRES -.->|"implements"| OUT
    JDBC -.->|"implements"| READER
    JDBC --> ORDER
    BOOT --> UC
    BOOT --> JDBC
```

Every **import across an architectural boundary** must point inward toward inner policies or contracts. Yet **at runtime**, flow can proceed like this:

```text
Controller --> InputPort --> Interactor --> OrderReader --> JdbcOrderReader --> DB
                                   |
                                   +--> Domain Order (calculates fee)
                                   |
                                   +--> OutputPort --> HttpQuotePresenter
```

The use case can call the JDBC adapter and presenter **through interfaces**, without importing either concrete adapter class. That is how the Dependency Inversion Principle enforces the Dependency Rule.

Three related yet distinct concepts:

- **Dependency Inversion Principle (DIP):** specifies that both policy modules and detail modules depend on abstractions.
- **Dependency Injection (DI):** the technique of supplying a concrete object for a dependency; e.g., a constructor receiving `OrderReader`.
- **Composition root/IoC container:** where objects are created and wired, whether manually with `new` or via a framework.

**Having DI or an IoC container is not sufficient proof of proper port design.** If a use-case constructor accepts `JdbcOrderReader` or a port returns `ResultSet`, the use case is still locked into technology.

## 6. End-to-End Example: Quoting Shipping Fees Across Both Sides of Ports

Business assumptions:

1. An order has an ID, item subtotal in VND, and delivery zone.
2. Item subtotal of **500,000 VND or more** gets free shipping.
3. Orders below the threshold pay **25,000 VND** inner-city or **40,000 VND** outer-city.
4. The quote feature takes an order ID, reads the order, calculates the fee, and outputs the result; if the order is not found, reports an application-meaningful error.

The code below is a Java 17 example presented as **separate files** by package. Domain/application use neither Spring nor JDBC; adapters handle those.

### 6.1. Domain Entity Protects Data and Calculation

```java
// demo/domain/Order.java
package demo.domain;

import java.util.Objects;

public record Order(String id, long subtotalVnd, Zone zone) {
    public enum Zone { INNER_CITY, OUTER_CITY }

    public Order {
        if (id == null || id.isBlank() || subtotalVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        Objects.requireNonNull(zone, "zone");
    }

    public long shippingFeeVnd() {
        if (subtotalVnd >= 500_000L) return 0L;
        return zone == Zone.INNER_CITY ? 25_000L : 40_000L;
    }

    public long totalWithShippingVnd() {
        return Math.addExact(subtotalVnd, shippingFeeVnd());
    }
}
```

`Order` knows nothing about HTTP routes, `JdbcOrderReader`, `ResponseEntity`, or database schemas. The shipping fee rule here is modeled as a **core order rule**; in a system with carrier-based rates or complex campaigns, the calculation can be extracted into a `ShippingFeePolicy` domain service without changing port ownership principles.

### 6.2. Application Defines Request and Response Models

```java
// demo/application/QuoteShippingRequest.java
package demo.application;

public record QuoteShippingRequest(String orderId) {
    public QuoteShippingRequest {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }
    }
}
```

```java
// demo/application/QuoteShippingResponse.java
package demo.application;

public record QuoteShippingResponse(
        String orderId,
        long shippingFeeVnd,
        long totalVnd) {}
```

The input model expresses a **business action** rather than `@PathVariable`; the output model expresses a **use-case-meaningful outcome** rather than HTTP JSON. Only adapters convert between transport models and these application types.

### 6.3. Input Port Owned by Application

```java
// demo/application/QuoteShippingInputPort.java
package demo.application;

public interface QuoteShippingInputPort {
    void execute(QuoteShippingRequest request,
                 QuoteShippingOutputPort output);
}
```

This is **the API provided by the use case**. The controller depends on the interface and does not need to know the interactor class. `execute` accepts an output boundary **per invocation**; this also avoids bugs from sharing a stateful presenter across concurrent HTTP requests.

### 6.4. Two Output Ports Needed by the Application

**Order reader port** (*gateway/outbound port*):

```java
// demo/application/OrderReader.java
package demo.application;

import demo.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String id);
}
```

**Presenter output boundary**:

```java
// demo/application/QuoteShippingOutputPort.java
package demo.application;

public interface QuoteShippingOutputPort {
    void quoteReady(QuoteShippingResponse response);
    void orderNotFound(String orderId);
}
```

Both interfaces live in application, yet **serve different purposes**. `OrderReader` requests a data capability from the outside. `QuoteShippingOutputPort` lets the interactor publish appropriate outcomes for a presenter to format. Both are used here without letting SQL or HTTP invade signatures.

### 6.5. Interactor Implements Input Port and Calls Output Ports

```java
// demo/application/QuoteShippingInteractor.java
package demo.application;

import demo.domain.Order;
import java.util.Objects;
import java.util.Optional;

public final class QuoteShippingInteractor
        implements QuoteShippingInputPort {

    private final OrderReader orders;

    public QuoteShippingInteractor(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public void execute(QuoteShippingRequest request,
                        QuoteShippingOutputPort output) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(output, "output");

        Optional<Order> found = orders.findById(request.orderId());
        if (found.isEmpty()) {
            output.orderNotFound(request.orderId());
            return;
        }

        Order order = found.get();
        output.quoteReady(new QuoteShippingResponse(
                order.id(),
                order.shippingFeeVnd(),
                order.totalWithShippingVnd()));
    }
}
```

The interactor knows nothing of HTTP status 404, JDBC `ResultSet`, or presenter classes. When an order is not found, it publishes an **application-meaningful state**; the HTTP adapter chooses to return 404, while a CLI adapter might print "Order not found" with an appropriate exit code.

**Synchronous design of this example:** `execute` invokes output immediately within one execution. If a use case runs asynchronously, passing a short-lived stateful presenter should be replaced with an appropriate contract such as `CompletionStage<Result>`, message/reply correlation, or another mechanism—avoid assuming the result is ready immediately upon return.

### 6.6. JDBC Adapter Implements the Order Reader Port

```java
// demo/adapter/jdbc/JdbcOrderReader.java
package demo.adapter.jdbc;

import demo.application.OrderReader;
import demo.domain.Order;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcOrderReader implements OrderReader {
    private final DataSource source;

    public JdbcOrderReader(DataSource source) {
        this.source = source;
    }

    @Override
    public Optional<Order> findById(String id) {
        String sql = """
                SELECT id, subtotal_vnd, area_code
                FROM orders
                WHERE id = ?
                """;
        try (var connection = source.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) return Optional.empty();
                long subtotal = rows.getLong("subtotal_vnd");
                if (rows.wasNull()) {
                    throw new IllegalStateException(
                            "subtotal_vnd column is NULL");
                }
                Order.Zone zone = switch (rows.getString("area_code")) {
                    case "CITY" -> Order.Zone.INNER_CITY;
                    case "OUTSIDE" -> Order.Zone.OUTER_CITY;
                    default -> throw new IllegalStateException(
                            "Unsupported area code");
                };
                return Optional.of(new Order(
                        rows.getString("id"), subtotal, zone));
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Unable to read order", ex);
        }
    }
}
```

The adapter knows `DataSource`, SQL queries, column names, and `CITY`/`OUTSIDE` mapping rules. **Application knows none of those.** If the schema changes or the database is replaced with an HTTP API, another adapter implementing `OrderReader` can be written without modifying the use case, provided contract semantics are preserved.

The example uses `IllegalStateException` to keep code concise. In a real application, if the use case must distinguish connection loss, corrupted data, and not-found, **define application errors or result models** and let the adapter translate technical errors accordingly. `Optional.empty()` means "order does not exist"—**never use it in place of a timeout error**.

### 6.7. HTTP Presenter Implements the Output Boundary

```java
// demo/adapter/web/HttpQuotePresenter.java
package demo.adapter.web;

import demo.application.QuoteShippingOutputPort;
import demo.application.QuoteShippingResponse;
import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

public final class HttpQuotePresenter
        implements QuoteShippingOutputPort {

    public record QuoteHttpResponse(
            String orderId, long feeVnd, long totalVnd) {}
    public record ErrorHttpResponse(String errorCode) {}

    private ResponseEntity<?> response;

    @Override
    public void quoteReady(QuoteShippingResponse quote) {
        response = ResponseEntity.ok(new QuoteHttpResponse(
                quote.orderId(),
                quote.shippingFeeVnd(),
                quote.totalVnd()));
    }

    @Override
    public void orderNotFound(String orderId) {
        response = ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorHttpResponse("ORDER_NOT_FOUND"));
    }

    public ResponseEntity<?> response() {
        return Objects.requireNonNull(
                response, "Use case has not published a result");
    }
}
```

**Only the presenter** imports `ResponseEntity` and `HttpStatus`; `QuoteShippingOutputPort` has no Spring dependencies. Two different adapters can follow different presentation conventions without editing the interactor.

This presenter class holds mutable `response` state, so **a new instance must be created per request** in this example design. Do not register it as a singleton shared across concurrent requests. Another option is having the input port **return a result model** and letting a stateless presenter format it; choose the contract best suited to your technology and async needs.

### 6.8. Controller Is a Driving Adapter Calling the Input Port

```java
// demo/adapter/web/QuoteShippingController.java
package demo.adapter.web;

import demo.application.QuoteShippingInputPort;
import demo.application.QuoteShippingRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public final class QuoteShippingController {
    private final QuoteShippingInputPort input;

    public QuoteShippingController(QuoteShippingInputPort input) {
        this.input = input;
    }

    @GetMapping("/{id}/shipping-quote")
    public ResponseEntity<?> quote(@PathVariable("id") String id) {
        HttpQuotePresenter presenter = new HttpQuotePresenter();
        input.execute(new QuoteShippingRequest(id), presenter);
        return presenter.response();
    }
}
```

The controller knows the web framework and request path. It knows `QuoteShippingInputPort` but **does not know `QuoteShippingInteractor`**; the input port belongs to application, so dependency direction is proper.

This example omits authentication, order access authorization, and input error mapping; those capabilities must be designed for real deployment. Knowing an `orderId` does not automatically mean a caller is authorized to view its shipping quote.

### 6.9. Composition Root Wires the Objects

```java
// demo/bootstrap/QuoteShippingConfiguration.java
package demo.bootstrap;

import demo.adapter.jdbc.JdbcOrderReader;
import demo.application.OrderReader;
import demo.application.QuoteShippingInputPort;
import demo.application.QuoteShippingInteractor;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuoteShippingConfiguration {
    @Bean
    public OrderReader orderReader(DataSource source) {
        return new JdbcOrderReader(source);
    }

    @Bean
    public QuoteShippingInputPort quoteShipping(
            OrderReader orderReader) {
        return new QuoteShippingInteractor(orderReader);
    }
}
```

Spring requires a `DataSource` configured at the outer layer. In Spring, the controller can be scanned via `@RestController` with its constructor receiving `QuoteShippingInputPort`. Domain/application components carry no framework annotations.

In a small application, wiring can be done manually:

```java
OrderReader reader = new JdbcOrderReader(dataSource);
QuoteShippingInputPort useCase =
        new QuoteShippingInteractor(reader);
// Pass useCase to the controller/CLI handler at the entry point.
```

The manual DI snippet above illustrates wiring, not a standalone runnable Java file: `dataSource` is provided by startup configuration. With or without a container, **the composition root is allowed to know both ports and adapters**, while the application never imports outer implementations.

## 7. Data Type Ownership Also Belongs to the Port Contract

An interface can reside in the right package yet still violate the Dependency Rule if types in its signature belong to frameworks or adapters:

```java
// Anti-example: port lives in application, but its signature leaks ORM types.
interface OrderReader {
    org.springframework.data.domain.Page<OrderJpaEntity> search(
            org.springframework.data.domain.Pageable pageable);
}
```

A use case needing pagination might need:

```java
// Application contract driven by need, not copying ORM APIs verbatim.
public record SearchOrdersQuery(
        String customerId, int limit, String nextCursor) {}

public record OrderSlice(
        java.util.List<OrderSummary> items,
        String nextCursor) {}
```

The application port accepts `SearchOrdersQuery` and returns `OrderSlice`; the persistence adapter translates to its own query style. You must define ordering, cursor stability, page limits, and behavior when data changes—replacing `Pageable` with a custom-named class is not enough by itself.

### 7.1. Rules for Request/Response Models

- **Input models** of a use case represent an action and validate required application-level fields; never import `HttpServletRequest`, `ServerRequest`, `@RequestParam`, or JSON serializer types.
- **Output models** represent the outcomes the use case intentionally publishes; do not return an entire entity/ORM graph to the API unnecessarily.
- **Port data types** are owned by domain/application or come from low-dependency standard libraries where genuinely appropriate, such as `Instant`, `Optional`, or immutable collections.
- **Adapters** translate across boundaries: SQL queries to entities, SDK responses to domain snapshots, use-case outputs to HTTP/CLI DTOs.
- **Errors** with application semantics should not directly be SQL error codes, provider HTTP statuses, or ORM exceptions.

A domain type `Order` can cross a read port because the use case needs entity behavior. However, exposing `Order` directly on a public API is a **different decision**, requiring consideration of data minimization, access permissions, and contract versioning.

### 7.2. Contract Placement Across Multiple Bounded Contexts

Not every part of an enterprise should share one global `OrderRepository`. "Order" in the sales context may differ from "Order" in shipping or accounting. A port should belong to **the module that needs the capability** and use that context's language; an integration adapter translates data from the external context into the model understood by the consumer.

When one contract serves multiple independent modules, clarify **who owns versioning and modification rights**. Putting interfaces into a shared library just so everyone can import them can create version coupling when one team edits a DTO and forces multiple modules to re-release.

## 8. Boundary Testing: Proving Adapters Are Swappable

### 8.1. Unit-Testing the Interactor with a Fake Gateway and Fake Presenter

```java
// demo/application/QuoteShippingInteractorTest.java — JUnit 5
package demo.application;

import demo.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteShippingInteractorTest {
    static final class CapturingOutput
            implements QuoteShippingOutputPort {
        QuoteShippingResponse quote;
        String missingId;

        @Override
        public void quoteReady(QuoteShippingResponse response) {
            quote = response;
        }

        @Override
        public void orderNotFound(String orderId) {
            missingId = orderId;
        }
    }

    @Test
    void calculatesQuoteWithoutJdbcOrHttp() {
        OrderReader fake = id -> Optional.of(
                new Order("O-42", 200_000L,
                        Order.Zone.INNER_CITY));
        QuoteShippingInputPort useCase =
                new QuoteShippingInteractor(fake);
        CapturingOutput presenter = new CapturingOutput();

        useCase.execute(new QuoteShippingRequest("O-42"), presenter);

        assertNotNull(presenter.quote);
        assertEquals("O-42", presenter.quote.orderId());
        assertEquals(25_000L, presenter.quote.shippingFeeVnd());
        assertEquals(225_000L, presenter.quote.totalVnd());
        assertNull(presenter.missingId);
    }

    @Test
    void reportsMissingOrderThroughOutputBoundary() {
        OrderReader fake = id -> Optional.empty();
        QuoteShippingInputPort useCase =
                new QuoteShippingInteractor(fake);
        CapturingOutput presenter = new CapturingOutput();

        useCase.execute(new QuoteShippingRequest("missing"), presenter);

        assertEquals("missing", presenter.missingId);
        assertNull(presenter.quote);
    }

    @Test
    void isFreeShippingAtThreshold() {
        OrderReader fake = id -> Optional.of(
                new Order("O-500", 500_000L,
                        Order.Zone.OUTER_CITY));
        CapturingOutput presenter = new CapturingOutput();

        new QuoteShippingInteractor(fake).execute(
                new QuoteShippingRequest("O-500"), presenter);

        assertEquals(0L, presenter.quote.shippingFeeVnd());
        assertEquals(500_000L, presenter.quote.totalVnd());
    }
}
```

What is verified:

1. Uses a **fake `OrderReader`**, requiring no database.
2. Uses a **fake `QuoteShippingOutputPort`**, requiring no web framework.
3. Tests assert **use-case/domain behavior**, independent of SQL table names or JSON fields.
4. Swapping JDBC for an HTTP API adapter requires no rewriting of application tests, provided business contract semantics remain unchanged.

If a use case persists data, add tests verifying save call ordering, expected version passing, and no writes when domain rejects. For asynchronous boundaries, test timeouts, cancellation, or completion per the chosen contract.

### 8.2. Integration Tests and Contract Tests for Adapters

Unit tests do not prove the two outer adapters work properly. Verify separately:

- **JDBC adapter:** schema, `CITY`/`OUTSIDE` codes, NULL values, connection failures, and row-to-entity mapping.
- **HTTP presenter/controller:** JSON fields `feeVnd`/`totalVnd`, not-found → 404 mapping, invalid input, and exposed-data limits.
- **Composition root:** `OrderReader` bean exists, input port is wired correctly, controller receives expected dependencies.
- **Replacement adapter:** a new `HttpOrderReader` must pass the same contract cases for `found`, `not found`, source errors, and data edge cases.

Contract tests become even more valuable when adapters or systems are released independently, though they do not replace testing inner business rules.

### 8.3. Automated Import Direction Checks

Use ArchUnit, linters, module checks, or build rules to prevent wrong-way dependencies:

```text
domain:
  MUST NOT import application, adapter, bootstrap, Spring/JPA/HTTP SDKs

application:
  MAY import domain
  MUST NOT import adapter, bootstrap, Spring MVC, JDBC/ORM types

adapter:
  MAY import application/domain and needed technical libraries

bootstrap:
  MAY import application, adapter, frameworks to wire components
```

Example of an ArchUnit rule for code in package `demo`:

```java
import com.tngtech.archunit.core.importer.ClassFileImporter;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

var classes = new ClassFileImporter().importPackages("demo");

noClasses().that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..adapter..", "..bootstrap..")
        .check(classes);
```

This is an example of **one rule**, not a complete architectural verification suite. Add rules preventing domain from depending on application, and watch for framework/package types leaking into port signatures. If `application` imports `org.springframework.data.domain.Page` without importing any `adapter` class, framework coupling still exists.

## 9. Misplaced Ports and How to Fix Them

### 9.1. Interface in Infrastructure, Imported Backwards by Use Case

```text
Wrong:
  application.QuoteShipping --> infrastructure.jpa.IOrderRepository

Fix:
  application.QuoteShipping --> application.OrderReader
  infrastructure.jpa.JpaOrderReader --> application.OrderReader
```

Do not just move the interface file while keeping `EntityManager`, `JpaSpecificationExecutor` parameters, or `Page<OrderJpaEntity>` return types. Redesign **contract semantics around the use case**.

### 9.2. A "Shared" Interface Used Across Layers but Defined by a Framework

```java
// Anti-example: application depends on a Spring Data contract.
public interface OrderRepository
        extends org.springframework.data.repository.CrudRepository<
                OrderJpaEntity, String> {}
```

This can be a useful interface **inside the persistence adapter**, but it should not be treated as an application port. Extract `OrderReader` or `OrderWriter` tailored to needs, and let the adapter use Spring Data repositories internally.

### 9.3. Output Port Forces Use Case to Return HTTP Responses

```java
// Wrong: application contract depends on protocol.
interface QuoteShippingOutputPort {
    ResponseEntity<QuoteHttpResponse> present(QuoteResult result);
}
```

Keep the result-reporting contract in application, and let the HTTP presenter convert it to `ResponseEntity`. When adding a CLI later, the interactor does not have to drag in `org.springframework.http`.

### 9.4. Domain Service Calls a Provider Directly Because It "Needs Data"

```java
// Domain should not import vendor SDKs.
interface PaymentCheck {
    StripePaymentIntent load(String paymentId);
}
```

Even with a meaningful interface name, `StripePaymentIntent` still leaks the vendor. The use case can fetch a `PaymentStatus` snapshot through an application port, and domain policy evaluates the snapshot. If domain genuinely needs a port, the contract must belong to domain and return data in domain language.

### 9.5. Creating Ports for Every Class Mechanically

`ShippingFeeCalculator` performs a pure calculation with no swappable infrastructure and does not necessarily need `IShippingFeeCalculator`. Creating unused interfaces that establish no real boundary and solve no dependency issue only hurts readability.

**Choose abstractions based on boundaries and changes that need isolation**, not class names, implementation counts, or a dogma that "every class must have an interface".

### 9.6. Presenter Sharing Mutable State Across Concurrent Requests

If `HttpQuotePresenter` holds a `response` field and is registered as a singleton, concurrent requests can overwrite one another's results. In our example, the controller creates a new presenter per invocation. Alternatively, have the use case **return an immutable value** with a stateless presenter, which fits some applications better. **Dependency lifetime is a practical concern**, not merely naming input/output ports.

## 10. Practical Decisions on Contract Scope

### 10.1. Should an Interface Live in Domain or Application?

Ask:

- **Who actually needs to call this capability?** If only a use case fetches orders, `OrderReader` belongs in application.
- **Does it express a core business condition or an action for a specific use case?** Domain policy may own `BusinessCalendar` when it is a stable domain abstraction.
- **Can it be solved with pure input data?** If so, having the use case fetch a snapshot and pass it into the domain is usually simpler.
- **Does the signature depend on infrastructure types?** If so, replace them with value objects, domain entities, or application DTOs.
- **Do imports point toward policy?** The implementer should know the port; the policy side should not know the adapter.

### 10.2. Is It Acceptable to Have No Input Port Interface?

Yes. When module boundaries are clean, `QuoteShippingInteractor.execute(QuoteShippingRequest)` can serve as a stable API. The controller depends on an application class rather than an application interface; **the Dependency Rule still holds** because imports still point into application. An input port interface is useful when exposing an explicit contract or reducing coupling to the implementation class, but it is not the sole marker of clean architecture.

### 10.3. Presenter Output Boundary vs. Returning a Result?

Both approaches can comply with Clean Architecture:

| Approach | Contract | Best suited when | Watch out for |
| --- | --- | --- | --- |
| **Presenter output boundary** | `execute(request, output)` then `output.quoteReady(result)` | You want clear separation between result publishing and presentation, multiple output adapters, specialized view models | Lifetime, presenter state, async handling |
| **Return result model** | `QuoteResult execute(request)` | Synchronous use cases, simple flows, easy middleware composition | Controller/presenter still maps result to HTTP/gRPC; never return framework types from use cases |

Do not equate "having a presenter interface" with "always better". Pick a consistent approach for your language, framework, and requirements while **keeping data ownership on the policy side**.

### 10.4. Asynchronous Communication, Transactions, and Errors

If a use case publishes events or calls a payment gateway:

- The port must distinguish **success**, **definite failure**, and **unknown outcome** (e.g., timeout after the provider may have received the request).
- Specify idempotency, retries, timeouts, and consistency in the contract or use-case policy.
- Do not expose `KafkaProducer`, `StripeClient`, or `SQLException` through application ports.
- A message consumer interface is an **input adapter**; a broker publisher can be an **output adapter** implementing an application-defined port.
- Transactions and outboxes may be needed when persisting data and publishing events must stay consistent; a port by itself does not create transactional guarantees.

This shows that a port is more than a Java interface. **Semantics around outcomes, errors, and timing are also part of the contract** to protect.

## 11. How to Refactor Misplaced Interfaces

Consider a project where `OrderService` depends on `JpaOrderRepository` and every controller accesses this class directly. An incremental migration path:

1. **Pick a use case to isolate.** For example, shipping quote; write behavioral test cases to preserve before refactoring.
2. **Identify policy owners.** Application needs to look up orders by ID and calculate fees; domain owns the fee policy.
3. **Design action-oriented input model and input port.** `QuoteShippingRequest`, and `QuoteShippingInputPort` if an interface adds value.
4. **Design need-oriented outbound ports.** `OrderReader.findById`, without copying the entire JPA API.
5. **Move implementation dependencies outward.** `JpaOrderReader implements OrderReader`; map ORM entities to domain.
6. **Choose result-reporting mechanism.** Output boundary presenter or result model; controller maps to HTTP.
7. **Update the composition root.** Wire input port → interactor → output gateway adapter; stop interactor from calling `new` on infrastructure.
8. **Write tests and verify imports.** Unit tests with fakes, adapter integration tests, Dependency Rule checks.
9. **Test swapping adapters.** An in-memory fake or new HTTP adapter must work with the same port; check whether domain/use-case formulas need changes.

Do not simultaneously refactor ports and overhaul the entire persistence schema unless necessary. Changing one boundary at a time with behavioral tests helps pinpoint whether a bug comes from mapping or policy.

## 12. Self-Assessment Exercises

### Exercise A — Identify Interface Ownership

Given four interfaces:

1. `OrderReader` for a use case to read orders from any source.
2. `PaymentGateway` for a use case to request payment capture.
3. `JsonSerializer` used solely by the web adapter when building HTTP responses.
4. `BusinessCalendar` used by a domain service to decide settlement dates.

**Task:** Identify the layer with the rightful reason to own each interface and which side implements it.

*Hint:* (1) and (2) normally belong to application; (3) belongs to adapter; (4) can belong to domain if domain policy directly needs the abstraction, or pass calendar data as a snapshot through application to keep domain pure.

### Exercise B — Spot Fake DIP

A `PlaceOrderUseCase` receives `JpaOrderRepository` via constructor and calls `saveAndFlush`. The developer says: "We used constructor injection, so we follow Clean Architecture."

**Task:** Explain what is wrong, define a simple `OrderWriter` tailored to the use case's needs, and sketch import directions after fixing it.

*Hint:* DI does not automatically achieve DIP. The port must belong to the policy side without `JpaEntity`/`EntityManager` in its signature; the adapter uses JPA on the outside to implement it.

### Exercise C — Design an Output Boundary

The `ApproveRefund` use case has two outcomes: approved successfully, and rejected because the refund exceeds the business limit.

**Task:** Write an `ApproveRefundOutputPort` owned by application and two presenters: REST (HTTP 200 or 422/409 per API contract) and CLI (message/exit code). Ensure the use case does not import `ResponseEntity`.

*Hint:* The port can have `approved(RefundApprovalResult)` and `rejected(RefundRejection)`. Which HTTP status fits must be defined by API semantics, never hardcoded in the domain.

### Exercise D — Choose Which Interface Is Unnecessary

A `TaxCalculator` is a pure function called solely by `Invoice`, with no database, clock, or network dependencies. Meanwhile, `ExchangeRateReader` must fetch rates from an external service.

**Task:** Explain why `ITaxCalculator` may be unnecessary while a port is warranted for exchange rate data; determine whether the domain should receive an exchange-rate snapshot or hold a domain port.

*Hint:* Base the decision on real boundaries and swappability/testing needs, not on the word "service".

### Exercise E — Check Dependency Direction and Data

A `SearchOrdersInputPort` accepts `Pageable` and returns `Page<OrderJpaEntity>`; the presenter serializes the entity straight to JSON.

**Task:** Redesign input/output models and mappings; analyze which data risks leaking on the API and what tests should be added.

*Hint:* Place `OrderSearchCriteria`, `OrderSlice`, and `OrderSummary` in application per needs; the adapter translates `Pageable`/ORM models to those types; the HTTP presenter exposes only required fields.

## 13. Key Takeaways

**Interfaces should be owned by the side with the usage policy**, not automatically placed where the implementing class lives. In Clean Architecture, **input ports** describe actions the application provides, **outbound/gateway ports** describe external capabilities needed by application/domain, and **output boundaries** describe results the use case passes to a presenter.

**Placing interfaces in the right layer and keeping signatures framework-free** preserves the Dependency Rule at the source-code level. Adapters depend on ports to map and implement; the composition root wires objects; unit tests use fake ports to verify policy without databases or web servers. When swapping UIs, databases, or vendors, unrelated policy code remains untouched, provided port semantics and contracts continue to be honored.
