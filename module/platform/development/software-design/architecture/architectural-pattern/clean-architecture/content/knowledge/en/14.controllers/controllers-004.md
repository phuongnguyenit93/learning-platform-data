# Calling Input Ports via Constructor Injection Instead of Instantiating Dependencies Directly

## 1. How Can a Small Controller Break Architectural Boundaries?

Suppose an order management application has an endpoint `POST /orders/{id}/confirm`. Upon receiving a request, the system must check that the order exists, the operator has permission to confirm it, the order is in an eligible state, and then persist the outcome.

A hastily written controller might look like this:

```java
// Anti-example: controller constructs infrastructure and business logic itself.
@RestController
class OrderController {
    @PostMapping("/orders/{id}/confirm")
    public String confirm(@PathVariable String id) {
        DataSource source = buildDataSourceFromEnvironment();
        JdbcOrderGateway gateway = new JdbcOrderGateway(source);
        ConfirmOrderInteractor useCase = new ConfirmOrderInteractor(gateway);
        return useCase.execute(new ConfirmOrderCommand(id, "C-7"))
                .status().name();
    }
}
```

This snippet merely illustrates an anti-example, not a standalone compilable file: `buildDataSourceFromEnvironment()` is a hypothetical helper. It highlights three serious problems:

1. **The controller knows concrete implementation classes** (`JdbcOrderGateway`, `ConfirmOrderInteractor`), instead of knowing the application's action contract.
2. **The controller decides how dependencies are constructed**, reads environment configuration, and may allocate expensive connections or resources on every request.
3. **The actor's identity is hard-coded** rather than read from a trusted authentication source, easily leading to authorization flaws.

When migrating from JDBC to an HTTP API or changing the web framework, the controller code also has to change. When testing the endpoint in isolation, tests may be forced to provision a database solely because the controller creates its own dependencies. Merely calling a class named `Interactor` is not enough to protect the architecture.

The solution is for the **controller to receive the input port via its constructor**, build only the **request model**, and invoke the port; the system startup point (*composition root*) creates the interactor, selects the gateway adapter, and wires the dependencies together.

This lesson belongs to the **Controllers** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Following the module's focus, Clean Architecture separates business policies from UI, databases, and frameworks through the **Dependency Rule**. Learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system can evolve without pulling unrelated policies along.

### Learning Outcomes

After this lesson, you will be able to:

- Explain why a controller should depend on an **application input port** rather than directly instantiating interactors or persistence adapters.
- Write pure Java **constructor injection** and configure a composition root using Spring.
- Distinguish **Dependency Inversion**, **Dependency Injection**, and an **IoC container** in the context of controllers.
- Separate HTTP concerns (reading requests, identity, error mapping) from the use case (orchestration, business authorization) and entity (invariants).
- Write unit tests for controllers using a fake port, unit tests for interactors using a fake gateway, and integration tests for web configuration.
- Recognize situations where DI is still wrong: infrastructure-owned interfaces, port signatures containing framework types, mutable singletons, and service locators.

## 2. What Does a Controller Do and Not Do?

In Clean Architecture, a controller is an **input adapter** (*driving adapter*): it translates a request from an external protocol into data understood by a use case's **input port**.

For the order confirmation endpoint, the core responsibilities are:

1. Receive the HTTP request and extract the order ID from the path.
2. Obtain the identity from the application's configured authentication mechanism, never trusting an arbitrary client-supplied `actorId`.
3. Construct `ConfirmOrderCommand` owned by the application layer.
4. Invoke `ConfirmOrderInputPort.execute(command)`.
5. Convert application-meaningful results or errors into HTTP responses per the API contract.

A controller **should not**:

- Open a `Connection`, create a `DataSource`, execute SQL, or instantiate a `JpaRepository`.
- Compute order confirmation policies itself or mutate entities to bypass invariants.
- Call `new ConfirmOrderInteractor(...)` directly inside a request handler.
- Directly invoke payment, email, or external API SDKs merely because the use case needs data.
- Pass `HttpServletRequest`, `ResponseEntity`, or a web framework's `Principal` deep into the domain.
- Treat HTTP input validation as the sole protection for a business invariant.

### 2.1. Responsibility Split Table

| Component | Which Decisions Does It Own? | Which Types Should It Know? | What Should It Not Know? |
| --- | --- | --- | --- |
| **HTTP controller** | Routing, input parsing, HTTP mapping, verified identity | HTTP DTOs, input port, application command/result | SQL, DB configuration, detailed confirmation policies |
| **Input port** | Contract of the capability provided by application | Application command/result; necessary domain types | Spring MVC, JDBC, ORM, URLs |
| **Interactor/use case** | Sequence of reading, checking permissions, calling entities, and saving | Input/output ports, domain entities/value objects | HTTP status codes, beans/configuration, controller |
| **Entity** | Invariants and business state transitions | Domain types, business values | HTTP, frameworks, databases |
| **Output gateway port** | Data capabilities required by the use case | Domain/application data | `ResultSet`, `EntityManager`, client SDKs |
| **Persistence adapter** | SQL/ORM mapping, transactions, infrastructure errors | Gateway port, domain, JDBC/JPA | Should not decide core business rules on behalf of core |
| **Composition root** | Selecting concrete adapters and wiring objects | Ports, interactors, adapters, framework configuration | Should not contain order confirmation policies |

### 2.2. Input Port Is an Inward-Facing Application Contract

An input port can be written as a Java interface:

```java
public interface ConfirmOrderInputPort {
    ConfirmOrderResult execute(ConfirmOrderCommand command);
}
```

In this example:

- **The controller calls** the input port.
- **The interactor implements** the input port.
- **Application owns** the interface, command, and result.
- **Composition root wires** the interactor into the controller through the input port.

An input port **does not strictly require an interface in every project**. A controller directly importing a use case class **owned by application** can still satisfy the Dependency Rule, because the import still points inward. However, this lesson intentionally uses an input port interface to clarify the contract, test the controller with a fake, and minimize how much the controller knows about a concrete interactor.

## 3. What Does Constructor Injection Actually Change?

Instead of the controller picking its own dependencies, it **declares required dependencies in its constructor**:

```java
public final class ConfirmOrderController {
    private final ConfirmOrderInputPort confirmOrder;

    public ConfirmOrderController(ConfirmOrderInputPort confirmOrder) {
        this.confirmOrder = Objects.requireNonNull(
                confirmOrder, "confirmOrder");
    }
}
```

The controller class:

- Knows only an **abstraction with application semantics**.
- Has an explicit dependency state without setters or static globals.
- Can be instantiated in tests with a fake without booting the entire application.
- Does not decide whether production uses JDBC, JPA, or an HTTP adapter.
- Can remain immutable along its dependency dimension (`final` field), making it convenient to share across requests when the controller itself holds no per-request state.

**Constructor injection** is one way to implement **Dependency Injection (DI)**. It does not automatically yield Dependency Inversion: if the constructor still accepts `JdbcOrderGateway`, or `ConfirmOrderInputPort` lives in an `infrastructure` package and carries JPA types, the controller or use case remains coupled to details.

### 3.1. Before and After: Three Different Dependency Shapes

```text
Inappropriate:
  HTTP controller --new--> JDBC adapter
  HTTP controller --new--> Interactor(JDBC adapter)
  Interactor -----------import---> JDBC adapter

Appropriate:
  HTTP controller ------import---> ConfirmOrderInputPort
  ConfirmOrderInteractor implements ConfirmOrderInputPort
  ConfirmOrderInteractor -----> OrderGateway (application port)
  JdbcOrderGateway -----------> OrderGateway (implements)
  Composition root -----------new/configure---> concrete objects
```

**Runtime flow** and **source code dependency direction** are not identical. At runtime, the controller calls the interactor; the interactor calls the JDBC adapter through `OrderGateway`. At compile time, code inside application never imports JDBC.

### 3.2. Why Not Use `new` Directly Inside the Controller?

If the controller writes:

```java
this.confirmOrder = new ConfirmOrderInteractor(
        new JdbcOrderGateway(dataSource));
```

it must know how to pick adapters, manage `DataSource` lifecycle, read configuration policies, and potentially pass new dependencies the interactor needs later. The controller now changes for **infrastructure reasons**, in addition to HTTP protocol changes.

In the composition root, those details **are allowed to appear** because that is the dedicated place to assemble the system:

```java
OrderGateway gateway = new JdbcOrderGateway(dataSource);
ConfirmOrderInputPort input = new ConfirmOrderInteractor(gateway);
ConfirmOrderController controller = new ConfirmOrderController(input);
```

This snippet is **illustrative wiring**, assuming `dataSource` has already been provided. It does not belong in the controller, entity, or use case. It can be written in plain Java or configured with an IoC container; what establishes the right boundary is **where implementations are chosen and the direction of imports**, not whether a container is used.

## 4. Full Dependency Path Diagram

```mermaid
flowchart TB
    subgraph Outer["Frameworks & Interface Adapters"]
      WEB["ConfirmOrderController"]
      JDBC["JdbcOrderGateway"]
      ROOT["Composition Root"]
    end
    subgraph App["Application / Use Cases"]
      INPUT["ConfirmOrderInputPort"]
      UC["ConfirmOrderInteractor"]
      OUTPUT["OrderGateway (output port)"]
      CMD["ConfirmOrderCommand / Result"]
    end
    subgraph Domain["Entities / Domain"]
      ORDER["Order.confirm()"]
    end
    WEB --> INPUT
    WEB --> CMD
    UC -.->|"implements"| INPUT
    UC --> OUTPUT
    UC --> ORDER
    UC --> CMD
    JDBC -.->|"implements"| OUTPUT
    JDBC --> ORDER
    ROOT --> WEB
    ROOT --> UC
    ROOT --> JDBC
```

Arrows in the diagram indicate knowing types, implementing contracts, or wiring. The **Dependency Rule** requires inner policy code not to reference types from outer rings. Accordingly:

- The web adapter may import the application input port.
- The interactor may import the domain and application output ports.
- The JDBC adapter may import the output port and domain to perform mapping.
- The composition root may import both adapters and application to wire objects together.
- Application/domain **must not** import controllers, `DataSource`, Spring MVC, or adapter classes.

### 4.1. Runtime Call Sequence

```mermaid
sequenceDiagram
    actor Client
    participant C as HTTP Controller
    participant U as Input Port / Interactor
    participant G as OrderGateway / JDBC Adapter
    participant D as Order Domain
    participant DB as Database
    Client->>C: POST /orders/O-42/confirm
    C->>U: execute(ConfirmOrderCommand)
    U->>G: findById("O-42")
    G->>DB: SELECT id, owner, subtotal, status, version
    DB-->>G: row
    G-->>U: Loaded(Order, version)
    U->>U: Check permission by actorId
    U->>D: confirm()
    D-->>U: Order(CONFIRMED)
    U->>G: save(confirmed, expectedVersion)
    G->>DB: UPDATE ... WHERE id AND version
    DB-->>G: 1 row or conflict
    G-->>U: completed
    U-->>C: ConfirmOrderResult
    C-->>Client: HTTP 200 + JSON
```

The controller does not know that persistence requires SQL, version numbers, or how many steps are involved. The use case does not know routes or HTTP responses; the entity does not know the database.

## 5. End-to-End Java 17 Example: Confirming an Order

Let us use the following hypothetical rules:

1. An order has `id`, owning customer ID `customerId`, merchandise subtotal in VND, and status `DRAFT` or `CONFIRMED`.
2. An order may only be confirmed if it is in `DRAFT` and its subtotal is greater than 0.
3. Only the customer owning the order may request confirmation in this example use case.
4. Every update must detect version changes to prevent lost updates under concurrency.
5. The REST endpoint `POST /orders/{id}/confirm` reads identity from the authenticated context, calls the input port, and returns the result.

Each code block below represents **a separate file** by package. Domain and application **do not depend on Spring or JDBC**; only adapters and bootstrap need technical libraries. Real systems may include more states, actor roles, payment checks, transactions, and domain events; this example focuses solely on clarifying constructor injection and the input boundary.

### 5.1. Domain: Protecting Invariants and State

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(
        String id, String customerId, long subtotalVnd, Status status) {

    public enum Status { DRAFT, CONFIRMED }

    public Order {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()
                || subtotalVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        Objects.requireNonNull(status, "status");
    }

    // Returns a new snapshot instead of letting callers mutate state directly.
    public Order confirm() {
        if (status != Status.DRAFT) {
            throw new CannotConfirm("Order is not in DRAFT status");
        }
        if (subtotalVnd == 0) {
            throw new CannotConfirm("Empty order cannot be confirmed");
        }
        return new Order(id, customerId, subtotalVnd, Status.CONFIRMED);
    }

    public static final class CannotConfirm extends RuntimeException {
        public CannotConfirm(String message) {
            super(message);
        }
    }
}
```

`Order.confirm()` is a **business behavior**, not an HTTP or SQL statement. Regardless of whether input arrives from web, CLI, or a message consumer, callers cannot invoke `confirm()` on an empty or already confirmed order without receiving an error.

Here `Order` is an immutable record to keep the example brief; if the model grows into an aggregate with a complex lifecycle, a class encapsulating state with explicit transition methods can be used. **Invariants and ownership of behavior** are what matter, not record syntax.

### 5.2. Application Defines Command and Result

```java
// example/application/ConfirmOrderCommand.java
package example.application;

public record ConfirmOrderCommand(String orderId, String actorId) {
    public ConfirmOrderCommand {
        if (orderId == null || orderId.isBlank()
                || actorId == null || actorId.isBlank()) {
            throw new InvalidCommand();
        }
        orderId = orderId.strip();
        actorId = actorId.strip();
    }

    public static final class InvalidCommand extends RuntimeException {
        public InvalidCommand() {
            super("Missing order confirmation information");
        }
    }
}
```

```java
// example/application/ConfirmOrderResult.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public record ConfirmOrderResult(String orderId, Order.Status status) {
    public ConfirmOrderResult {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }
        Objects.requireNonNull(status, "status");
    }
}
```

`ConfirmOrderCommand` describes **the data the use case needs**. It does not accept `HttpServletRequest`, `@PathVariable`, `Principal`, or security framework objects. `ConfirmOrderResult` does not contain `ResponseEntity` or HTTP 200.

In this example, `actorId` is an ID mapped by the outer layer from an authenticated principal, **not a client-filled value used to confirm someone else's order**. A real system must distinguish `Principal.getName()` (which may be a username/email) from an internal `CustomerId`; the adapter/security layer must map trusted identity into the type accepted by application.

### 5.3. Input Port Is the Stable API Called by the Controller

```java
// example/application/ConfirmOrderInputPort.java
package example.application;

@FunctionalInterface
public interface ConfirmOrderInputPort {
    ConfirmOrderResult execute(ConfirmOrderCommand command);
}
```

The interface:

- Is owned by **application** because it defines the capability “confirm an order”.
- Uses only application and domain data types.
- Requires no knowledge of JDBC or Spring.
- Allows a simple fake in controller unit tests.

The method returns `ConfirmOrderResult` directly because this is a **synchronous** use case. Another Clean Architecture style might use a `ConfirmOrderOutputBoundary` calling a presenter instead of returning a result; either approach works as long as HTTP types are not pulled inside.

### 5.4. Output Port for the Interactor to Request Reads and Saves

```java
// example/application/OrderGateway.java
package example.application;

import example.domain.Order;
import java.util.Objects;
import java.util.Optional;

public interface OrderGateway {
    Optional<LoadedOrder> findById(String orderId);

    void save(Order updatedOrder, long expectedVersion);

    record LoadedOrder(Order order, long version) {
        public LoadedOrder {
            Objects.requireNonNull(order, "order");
            if (version < 0) {
                throw new IllegalArgumentException("Invalid version");
            }
        }
    }

    final class Conflict extends RuntimeException {
        public Conflict(String orderId) {
            super("Order changed: " + orderId);
        }
    }
}
```

This is an **outbound/gateway port** owned by application, not a Spring Data interface. `LoadedOrder` holds the entity and a version token. The use case knows only that `save` must verify the previously read version; how persistence works is the adapter's responsibility.

Because this lesson focuses on input ports, there is no need to build an entire generic repository framework. Small, action-oriented ports prevent leaking `Pageable`, `EntityManager`, or `ResultSet`.

### 5.5. Interactor Implements Input Port and Uses Output Port

```java
// example/application/ConfirmOrderInteractor.java
package example.application;

import example.application.OrderGateway.LoadedOrder;
import example.domain.Order;
import java.util.Objects;

public final class ConfirmOrderInteractor
        implements ConfirmOrderInputPort {

    private final OrderGateway orders;

    public ConfirmOrderInteractor(OrderGateway orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public ConfirmOrderResult execute(ConfirmOrderCommand command) {
        Objects.requireNonNull(command, "command");
        LoadedOrder loaded = orders.findById(command.orderId())
                .orElseThrow(OrderMissing::new);
        Order order = loaded.order();

        // Authorization check in use case; do not trust actorId from URL/body.
        if (!order.customerId().equals(command.actorId())) {
            throw new NotAllowed();
        }

        Order confirmed = order.confirm(); // Invariant belongs to domain.
        orders.save(confirmed, loaded.version());

        return new ConfirmOrderResult(
                confirmed.id(), confirmed.status());
    }

    public static final class OrderMissing extends RuntimeException {}
    public static final class NotAllowed extends RuntimeException {}
}
```

The interactor uses constructor injection for `OrderGateway` because **the application needs a persistence capability**, yet must not instantiate `new JdbcOrderGateway(...)` itself. The controller, in turn, injects the **input port** rather than knowing this concrete interactor. These are **two distinct DI boundaries**:

```text
Controller -> ConfirmOrderInputPort -> Interactor
                                         |
                                         v
                                 OrderGateway -> Jdbc Adapter
```

Checking ownership in the use case is the **example's authorization rule**, not representative of every system. Real systems may require staff roles, delegation policies, tenant isolation, and auditing. In particular, never merely check an `actorId` taken from the body; establish identity through a trusted authentication source and ensure other code paths enforce equivalent policies.

### 5.6. Controller Accepts the Input Port in Its Constructor

```java
// example/adapter/web/ConfirmOrderController.java
package example.adapter.web;

import example.application.ConfirmOrderCommand;
import example.application.ConfirmOrderInputPort;
import example.application.ConfirmOrderResult;
import java.security.Principal;
import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
public final class ConfirmOrderController {
    private final ConfirmOrderInputPort confirmOrder;

    public ConfirmOrderController(ConfirmOrderInputPort confirmOrder) {
        this.confirmOrder = Objects.requireNonNull(
                confirmOrder, "confirmOrder");
    }

    public record ConfirmOrderHttpResponse(
            String orderId, String status) {}

    @PostMapping("/{id}/confirm")
    public ResponseEntity<ConfirmOrderHttpResponse> confirm(
            @PathVariable("id") String id,
            Principal principal) {
        if (principal == null) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "Authentication required");
        }

        ConfirmOrderResult result = confirmOrder.execute(
                new ConfirmOrderCommand(id, principal.getName()));
        return ResponseEntity.ok(new ConfirmOrderHttpResponse(
                result.orderId(), result.status().name()));
    }
}
```

Points to observe:

1. **Field is an interface:** `ConfirmOrderInputPort`, not `ConfirmOrderInteractor` or `JdbcOrderGateway`.
2. **Constructor declares the dependency:** without an input port, the controller cannot validly operate.
3. **No `new` use case in the endpoint:** the handler builds a lightweight command **per request** and invokes the provided dependency.
4. **Data separation across the boundary:** `Principal` and `ResponseEntity` remain in the web adapter; command/result belong to application.
5. **No fields storing `actorId` or request state:** a singleton controller can serve multiple requests without leaking data between them.

`principal.getName()` in this example is **assumed** to be an authenticated customer ID such as `C-7`. If the framework returns a username, email, or external subject, the web/security adapter must map it to the internal `CustomerId` before calling the use case. **Do not assume every principal name has the same ID format as `Order.customerId`.**

Similarly, a principal can be obtained via Spring Security annotations if the application uses Spring Security. Even then, framework annotations and objects stay in the **web/security adapter** and do not pollute the input port.

### 5.7. Mapping Application Errors to HTTP on the Outside

```java
// example/adapter/web/ConfirmOrderHttpErrors.java
package example.adapter.web;

import example.application.ConfirmOrderCommand;
import example.application.ConfirmOrderInteractor;
import example.application.OrderGateway;
import example.domain.Order;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class ConfirmOrderHttpErrors {
    public record ErrorHttpResponse(String code) {}

    @ExceptionHandler(ConfirmOrderCommand.InvalidCommand.class)
    public ResponseEntity<ErrorHttpResponse> invalidInput() {
        return ResponseEntity.badRequest()
                .body(new ErrorHttpResponse("INVALID_COMMAND"));
    }

    @ExceptionHandler(ConfirmOrderInteractor.OrderMissing.class)
    public ResponseEntity<ErrorHttpResponse> notFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorHttpResponse("ORDER_NOT_FOUND"));
    }

    // Per the example policy, do not confirm order existence
    // to someone who does not own the order.
    @ExceptionHandler(ConfirmOrderInteractor.NotAllowed.class)
    public ResponseEntity<ErrorHttpResponse> concealed() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorHttpResponse("ORDER_NOT_FOUND"));
    }

    @ExceptionHandler(Order.CannotConfirm.class)
    public ResponseEntity<ErrorHttpResponse> invalidState() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ErrorHttpResponse("ORDER_NOT_CONFIRMABLE"));
    }

    @ExceptionHandler(OrderGateway.Conflict.class)
    public ResponseEntity<ErrorHttpResponse> staleVersion() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ErrorHttpResponse("ORDER_CHANGED"));
    }
}
```

For this example, **404 is chosen for both missing and unauthorized** so existence of orders is not disclosed to strangers. In another API, policy may require 403; this must align with product security and contract rules. State or version errors map to 409; the domain **does not** know HTTP 409.

This snippet does not include handlers for parser errors, content types, authentication/authorization filters, or unexpected SQL exceptions. A real product requires a consistent **error contract**, safe logging, and 5xx responses that never leak hosts, SQL statements, stack traces, or personal data.

### 5.8. JDBC Adapter Implements Output Port, Outside the Controller

```java
// example/adapter/jdbc/JdbcOrderGateway.java
package example.adapter.jdbc;

import example.application.OrderGateway;
import example.domain.Order;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcOrderGateway implements OrderGateway {
    private final DataSource source;

    public JdbcOrderGateway(DataSource source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public Optional<LoadedOrder> findById(String orderId) {
        String sql = """
                SELECT id, customer_id, subtotal_vnd, status, version
                FROM orders WHERE id = ?
                """;
        try (var connection = source.getConnection();
             var stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, orderId);
            try (var rows = stmt.executeQuery()) {
                if (!rows.next()) return Optional.empty();

                long subtotal = rows.getLong("subtotal_vnd");
                if (rows.wasNull()) {
                    throw new IllegalStateException("subtotal_vnd NULL");
                }
                long version = rows.getLong("version");
                if (rows.wasNull()) {
                    throw new IllegalStateException("version NULL");
                }
                Order order = new Order(
                        rows.getString("id"),
                        rows.getString("customer_id"),
                        subtotal,
                        Order.Status.valueOf(rows.getString("status")));
                return Optional.of(new LoadedOrder(order, version));
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Failed to read order", ex);
        }
    }

    @Override
    public void save(Order updatedOrder, long expectedVersion) {
        Objects.requireNonNull(updatedOrder, "updatedOrder");
        if (updatedOrder.status() != Order.Status.CONFIRMED) {
            throw new IllegalArgumentException("Only CONFIRMED status can be saved");
        }
        String sql = """
                UPDATE orders SET status = ?, version = version + 1
                WHERE id = ? AND version = ? AND status = 'DRAFT'
                """;
        try (var connection = source.getConnection();
             var stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, updatedOrder.status().name());
            stmt.setString(2, updatedOrder.id());
            stmt.setLong(3, expectedVersion);
            if (stmt.executeUpdate() != 1) {
                throw new Conflict(updatedOrder.id());
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Failed to save order", ex);
        }
    }
}
```

The adapter knows table names, SQL columns, `DataSource`, row reading, and conditional updates. It maps data into `Order` and returns it via `OrderGateway`. **The controller does not import a single line of JDBC code.**

`WHERE version = ? AND status = 'DRAFT'` is part of an **optimistic concurrency** mechanism for this example. For it to hold, **every update path for the same record must increment version consistently**. If an owner or other field changes without incrementing version, an authorization check based on an earlier read might no longer hold at write time. Real systems must consider transactions, tenant/owner predicates, multi-table updates, commit-time authorization, and transaction isolation levels.

The code above does not wrap the read–write sequence in a transaction and updates only one table; it should not be viewed as a complete solution for every concurrency scenario. Transactions can be implemented at the application boundary/adapter per system policy, without making the domain depend on framework transaction annotations.

If the gateway loses its connection, the adapter converts `SQLException` into an infrastructure failure without leaking driver types in the port signature. When the use case needs to distinguish transient errors for retry, define an application-owned error or `Result` type instead of forcing the interactor to import `SQLException`.

## 6. Composition Root Is Where Implementations Are Selected

In a Spring Boot example, `@Configuration` can wire the beans together:

```java
// example/bootstrap/OrderConfirmationConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcOrderGateway;
import example.application.ConfirmOrderInputPort;
import example.application.ConfirmOrderInteractor;
import example.application.OrderGateway;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderConfirmationConfiguration {

    @Bean
    public OrderGateway orderGateway(DataSource source) {
        return new JdbcOrderGateway(source);
    }

    @Bean
    public ConfirmOrderInputPort confirmOrderInputPort(
            OrderGateway gateway) {
        return new ConfirmOrderInteractor(gateway);
    }
}
```

`ConfirmOrderController` is discovered by Spring via `@RestController`, and Spring injects the `ConfirmOrderInputPort` bean into the controller's **single constructor**. With a single matching constructor, Spring does not require `@Autowired` on the constructor.

Spring Boot expects an externally configured `DataSource` (URL, credentials, and connection pool). **Never hardcode connection secrets into controllers, use cases, or example Markdown files.**

### 6.1. Dependency Lifecycles

| Dependency | Typical Lifecycle | Notes |
| --- | --- | --- |
| Controller | Typically singleton in Spring MVC | Keep dependency fields immutable; never store `actorId`/request body in fields |
| Input port/interactor | Usually singleton if stateless | Any dependencies used must be thread-safe in how they are used |
| JDBC gateway | Can be singleton holding `DataSource` | Never hold a single `Connection` shared across requests |
| DataSource/connection pool | Managed by bootstrap/framework | Acquire and release connections properly; manage resource shutdown |
| Request DTO/command | Created per request | Never keep as mutable singleton state |
| HTTP response DTO | Created per request outcome | Never reuse a shared mutable response |

Constructor injection determines only **how dependencies are received**, not thread safety automatically. A singleton controller with fields `lastUserId` or `lastResult` still suffers from race conditions and cross-user data leaks.

### 6.2. What If There Are Two Implementations of an Input Port?

If Spring finds two beans of type `ConfirmOrderInputPort`, injection becomes **ambiguous**. The solution is to configure a single appropriate bean explicitly, or use bean names/`@Qualifier` at the wiring layer per project standards. The controller should not choose using `instanceof` or by reading environment variables to `new` an implementation itself.

When requirements call for selecting different policies by tenant or feature, define a meaningful strategy/abstraction and place the decision in the appropriate layer; **a factory inside the controller is not a clean default solution**.

### 6.3. Swapping Adapters Without Changing the Controller

Suppose PostgreSQL is replaced by an internal service. Only a different adapter implementing `OrderGateway` is needed:

```java
// Composition root concept:
OrderGateway gateway = new RemoteOrderGateway(remoteClient);
ConfirmOrderInputPort input = new ConfirmOrderInteractor(gateway);
ConfirmOrderController controller = new ConfirmOrderController(input);
```

`RemoteOrderGateway` and `remoteClient` here are **illustrative names**, not classes already defined in the example. If the contract remains compatible, the controller does not change because it only calls the input port. However, if the partner API has different update semantics—such as lacking optimistic concurrency—one cannot claim swapping adapters is free; the port's consistency and error guarantees must still be satisfied.

## 7. Comparing Constructor Injection with Alternatives

| Design Approach | Example | Consequence | When to Consider |
| --- | --- | --- | --- |
| **Constructor injection via input port** | `Controller(ConfirmOrderInputPort port)` | Required dependencies explicit, testable with fakes, low coupling | Suitable default for controllers |
| Inject concrete interactor class | `Controller(ConfirmOrderInteractor uc)` | Still points inward to application, though controller knows implementation | Acceptable if an input port interface is unnecessary |
| Field injection | `@Autowired private ConfirmOrderInputPort port;` | Hard to enforce invariants at construction, hard to construct in plain Java | Generally discouraged in new code |
| Setter injection | `setConfirmOrder(port)` | Object may be unconfigured or mutated later | Only when dependency is genuinely optional/intentionally replaceable |
| `new` interactor/adapter in controller | `new ConfirmOrderInteractor(new JdbcOrderGateway(...))` | Controller owns wiring and knows infrastructure | Avoid in controllers |
| Service locator in handler | `container.getBean(ConfirmOrderInputPort.class)` | Hidden dependencies, couples controller to container | Avoid whenever constructor injection is possible |
| Static global/self-managed singleton | `ConfirmOrderService.getInstance()` | Global state, hard to test and manage lifecycles | Never use to bypass DI |

### 7.1. Field Injection Hides Initialization Requirements

```java
// Not preferred:
@RestController
class ConfirmOrderController {
    @Autowired
    private ConfirmOrderInputPort confirmOrder;
}
```

A test or library instantiating this class via `new ConfirmOrderController()` receives a controller missing its dependency. Constructor injection ensures **missing dependencies are caught at construction time**, and the class can be used in unit tests without starting a container.

### 7.2. Service Locator Remains a Runtime Dependency

```java
// Anti-example: every handler asks the IoC container for its dependency.
ConfirmOrderInputPort port =
        applicationContext.getBean(ConfirmOrderInputPort.class);
port.execute(command);
```

With a service locator, the constructor signature no longer states what the controller needs. Tests must prepare or fake a container, and the controller must know the container API. **The IoC container belongs in the composition root**, not inside request handler business logic without a compelling technical reason.

### 7.3. A Misplaced Interface Still Breaks the Dependency Rule

```java
// Anti-example: placing port in infrastructure and returning framework types.
package infrastructure.order;

public interface ConfirmOrderInputPort {
    org.springframework.http.ResponseEntity<OrderJpaEntity>
        execute(org.springframework.web.context.request.WebRequest request);
}
```

Even though the controller accepts an interface via its constructor, **application cannot implement this interface without depending on Spring/JPA**. Place the input port in application and use commands/results in the language of the use case; let the web adapter translate HTTP data and the persistence adapter translate ORM types.

## 8. Testing Controllers in Isolation: The Biggest Benefit of Constructor Injection

Because the controller receives the input port via its constructor, **tests can pass a fake** and observe the exact command produced. There is no need to start a server, connect to a database, or boot a Spring context for simple coordination checks.

### 8.1. Controller Unit Test Using a Fake Input Port

```java
// example/adapter/web/ConfirmOrderControllerTest.java — JUnit 5
package example.adapter.web;

import example.application.ConfirmOrderCommand;
import example.application.ConfirmOrderInputPort;
import example.application.ConfirmOrderResult;
import example.domain.Order;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmOrderControllerTest {
    @Test
    void mapsAuthenticatedRequestToInputPort() {
        AtomicReference<ConfirmOrderCommand> captured =
                new AtomicReference<>();
        ConfirmOrderInputPort fake = command -> {
            captured.set(command);
            return new ConfirmOrderResult(
                    command.orderId(), Order.Status.CONFIRMED);
        };

        // Constructor injection: no Spring context or database used.
        ConfirmOrderController controller = new ConfirmOrderController(fake);
        var response = controller.confirm("O-42", () -> "C-7");

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertEquals("O-42", captured.get().orderId());
        assertEquals("C-7", captured.get().actorId());
        assertNotNull(response.getBody());
        assertEquals("CONFIRMED", response.getBody().status());
    }

    @Test
    void refusesAnonymousCallerBeforeInvokingUseCase() {
        ConfirmOrderInputPort fake = command -> {
            throw new AssertionError("Use case must not be called");
        };
        ConfirmOrderController controller = new ConfirmOrderController(fake);

        ResponseStatusException error = assertThrows(
                ResponseStatusException.class,
                () -> controller.confirm("O-42", null));
        assertEquals(HttpStatus.UNAUTHORIZED, error.getStatusCode());
    }

    @Test
    void requiresDependencyAtConstruction() {
        assertThrows(NullPointerException.class,
                () -> new ConfirmOrderController(null));
    }
}
```

This test verifies **that the controller calls the right input port, passes the right identity, and maps the result**. It does not test entity confirmation logic or SQL. Because a plain Java controller can be instantiated with `new` **inside tests**, there is no contradiction with the rule “never `new` an interactor/adapter inside a controller”.

### 8.2. Interactor Unit Test with a Fake Gateway

```java
// example/application/ConfirmOrderInteractorTest.java — JUnit 5
package example.application;

import example.application.OrderGateway.LoadedOrder;
import example.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmOrderInteractorTest {
    static final class FakeGateway implements OrderGateway {
        Optional<LoadedOrder> loaded = Optional.empty();
        Order saved;
        long savedVersion = -1L;
        int saveCount;

        @Override
        public Optional<LoadedOrder> findById(String id) {
            return loaded;
        }

        @Override
        public void save(Order order, long expectedVersion) {
            saved = order;
            savedVersion = expectedVersion;
            saveCount++;
        }
    }

    @Test
    void confirmsOwnedDraftAndPersistsWithVersion() {
        var draft = new Order(
                "O-42", "C-7", 120_000L, Order.Status.DRAFT);
        FakeGateway gateway = new FakeGateway();
        gateway.loaded = Optional.of(new LoadedOrder(draft, 12L));

        ConfirmOrderInputPort useCase =
                new ConfirmOrderInteractor(gateway);
        ConfirmOrderResult result = useCase.execute(
                new ConfirmOrderCommand("O-42", "C-7"));

        assertEquals(Order.Status.CONFIRMED, result.status());
        assertNotNull(gateway.saved);
        assertEquals(Order.Status.CONFIRMED, gateway.saved.status());
        assertEquals(12L, gateway.savedVersion);
        assertEquals(1, gateway.saveCount);
    }

    @Test
    void refusesOtherCustomerWithoutSaving() {
        FakeGateway gateway = new FakeGateway();
        gateway.loaded = Optional.of(new LoadedOrder(
                new Order("O-42", "C-7", 120_000L, Order.Status.DRAFT),
                12L));

        var useCase = new ConfirmOrderInteractor(gateway);
        assertThrows(ConfirmOrderInteractor.NotAllowed.class,
                () -> useCase.execute(
                        new ConfirmOrderCommand("O-42", "C-999")));
        assertEquals(0, gateway.saveCount);
    }

    @Test
    void refusesEmptyOrderBeforeSaving() {
        FakeGateway gateway = new FakeGateway();
        gateway.loaded = Optional.of(new LoadedOrder(
                new Order("O-42", "C-7", 0L, Order.Status.DRAFT),
                12L));

        var useCase = new ConfirmOrderInteractor(gateway);
        assertThrows(Order.CannotConfirm.class,
                () -> useCase.execute(
                        new ConfirmOrderCommand("O-42", "C-7")));
        assertEquals(0, gateway.saveCount);
    }

    @Test
    void reportsNotFoundWithoutSaving() {
        FakeGateway gateway = new FakeGateway();
        var useCase = new ConfirmOrderInteractor(gateway);

        assertThrows(ConfirmOrderInteractor.OrderMissing.class,
                () -> useCase.execute(
                        new ConfirmOrderCommand("missing", "C-7")));
        assertEquals(0, gateway.saveCount);
    }
}
```

Application tests do not import `JdbcOrderGateway`, Spring MVC, or `DataSource`. Swapping the persistence adapter leaves these tests untouched as long as `OrderGateway` continues to meet its contract.

### 8.3. Web MVC Test for Routes, JSON, and Exception Mapping

A pure controller unit test does not verify Spring MVC configuration, routes, serializers, or controller advice. You can use Spring MVC Test in **standalone** mode to check a protocol slice:

```java
// example/adapter/web/ConfirmOrderWebTest.java — Spring MVC Test illustration
package example.adapter.web;

import example.application.ConfirmOrderInputPort;
import example.application.ConfirmOrderResult;
import example.domain.Order;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ConfirmOrderWebTest {
    @Test
    void postRouteReturnsApiResponse() throws Exception {
        ConfirmOrderInputPort fake = cmd -> new ConfirmOrderResult(
                cmd.orderId(), Order.Status.CONFIRMED);

        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(new ConfirmOrderController(fake))
                .setControllerAdvice(new ConfirmOrderHttpErrors())
                .build();

        mvc.perform(post("/orders/O-42/confirm")
                .principal(() -> "C-7"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("O-42"))
            .andExpect(jsonPath("$.status").value("CONFIRMED"));
    }
}
```

The example assumes Spring MVC Test and JSON converter dependencies are on the test classpath. `standaloneSetup` **does not replace integration tests for security filter chain configuration or the full Spring Boot context**. In a real application, add tests for:

- Unauthenticated requests are blocked by the real security configuration.
- Principals are accurately mapped to internal customer IDs.
- CSRF, authentication, and authorization policies fit the POST method.
- Error contracts for 400/404/409 and safe 5xx responses.
- Input port beans are properly injected at system startup.

### 8.4. Integration Tests for Composition Root and JDBC Adapter

Other essential tests:

- **Wiring:** the context has exactly one matching `ConfirmOrderInputPort` bean, the controller receives the right dependency, and no circular dependencies exist.
- **JDBC mapping:** valid rows become domain entities, unexpected NULLs/statuses are caught, and connections are properly closed.
- **Optimistic concurrency:** if two transactions read the same old version, only one valid update succeeds per contract; the other receives `OrderGateway.Conflict`.
- **Other write paths:** every order-update flow increments version properly; no other script/adapter bypasses and invalidates version checks.
- **Security:** clients cannot send a spoofed `actorId` to confirm someone else's order; unauthorized record existence is never leaked.

**Constructor injection separates layers for testing, but does not by itself guarantee transaction, security, or mapping correctness.**

## 9. Common Practical Mistakes When Applying DI to Controllers

### 9.1. Injecting an Input Port Whose Interface Lives in Infrastructure

```text
Inappropriate:
  web.Controller -> infrastructure.ConfirmOrderInputPort
  application.Interactor -> infrastructure.ConfirmOrderInputPort

Appropriate:
  web.Controller -> application.ConfirmOrderInputPort
  application.Interactor implements application.ConfirmOrderInputPort
```

An interface is owned by **the policy that uses it**. Both package placement and signature types must be inspected. Having an interface will not save the codebase if the use case imports an outer layer just to access it.

### 9.2. Injecting a Framework Repository into the Controller and Calling It Directly

```java
// Inappropriate for an action requiring use case policies.
@RestController
class OrderController {
    private final JpaOrderRepository repository;

    OrderController(JpaOrderRepository repository) {
        this.repository = repository;
    }

    // Handler mutates status and saves directly...
}
```

This is still **constructor injection**, yet the controller manipulates persistence directly and risks bypassing domain/use case rules. For trivial CRUD, an app might accept a different design; however, when protecting Clean Architecture policies, the controller should call a use case input port.

### 9.3. Letting the Controller Make Business Decisions

```java
// Anti-example: only the HTTP channel checks, other channels can bypass.
if (order.getSubtotalVnd() > 0 && order.getStatus() == DRAFT) {
    order.setStatus(CONFIRMED);
}
```

The use case or domain must enforce the rules. The controller decides only HTTP details and may reject syntactically invalid inputs early; it must not be the **sole line of defense** for invariants.

### 9.4. Passing HTTP/Security Framework Objects Directly into the Input Port

```java
// Anti-example: application is forced to know the HTTP world.
interface ConfirmOrderInputPort {
    ResponseEntity<?> execute(HttpServletRequest request);
}
```

Convert the request into `ConfirmOrderCommand` containing verified identity, order ID, and required business data. The HTTP adapter handles routes, headers, and response formatting. If the domain needs roles/authorization context, define **application/domain types** instead of `HttpServletRequest`.

### 9.5. Using a Static Context or `getBean()` Inside Methods

Whenever a handler looks up the container itself, dependencies are hidden, tests are harder to substitute, and code couples to container APIs. If an input port is required, **receiving it via the constructor** is far clearer.

### 9.6. Injecting Dependencies While Holding Per-Request State in a Singleton

```java
// Wrong if the controller is a singleton serving concurrent requests.
private String currentCustomerId;
private ConfirmOrderResult lastResult;
```

Two requests can overwrite and misread each other's data. Use local variables inside handlers and immutable commands/results. If per-session state is needed, pick an intentional scope/ownership model rather than hiding state inside a singleton.

### 9.7. Making Everything an Injectable Service

Not every simple calculation needs an interface and a bean. Pure domain computations can be methods on entities, value objects, or domain services. A controller only needs to know **use case entry points**, rather than injecting ten repositories, clocks, generators, and gateways and orchestrating policies itself.

### 9.8. Defining an Input Port Interface That Returns an HTTP Presenter Type

```java
// Avoid: framework types appear in application.
interface ConfirmOrderInputPort {
    ResponseEntity<ConfirmHttpResponse> execute(ConfirmOrderCommand cmd);
}
```

Choose `ConfirmOrderResult` or an application-owned output boundary; let the web adapter map to `ResponseEntity`. When adding a CLI, gRPC, or batch entry point, the use case will not need to import a web framework.

## 10. Architectural Questions to Answer Before Refactoring

### 10.1. Does the Input Port Belong in Domain or Application?

An input port describes **an application use case**, such as `ConfirmOrder` or `ApproveRefund`, so it typically belongs in **application**. The domain owns core invariants and policies and does not need to know which specific HTTP endpoint invokes which use case.

When a domain service needs external data, it can receive snapshots from the use case or depend on abstractions with domain semantics. That belongs to **output/domain boundaries**, not a reason to place a controller's input port inside the domain.

### 10.2. Is an Input Port Interface Needed for Every Controller?

No. If a controller depends on a use case class belonging to application without knowing infrastructure, the Dependency Rule still holds. However, an input port interface is worth considering when:

- Multiple input adapters need to share a clear application contract.
- You want to unit test controllers using a simple fake.
- You want to hide concrete interactor classes or support environment-specific implementations.
- You want to restrict the API surface the web adapter is permitted to invoke.

Do not create interfaces merely to attach an `I` prefix. Additional abstraction costs should be justified by boundary-protection goals.

### 10.3. Should a Controller Return Results Directly from the Input Port?

For synchronous requests, `ConfirmOrderResult execute(command)` can be a simple, effective contract. The web adapter maps the result into a separate response DTO. Another system might use an application-defined **output boundary/presenter**, where the use case invokes the presenter to decouple presentation.

Both styles can satisfy Clean Architecture. What matters is that **HTTP types never appear in application contracts** and presenter lifetimes (if holding mutable state) match each request.

### 10.4. Where Should Transactions Be Configured?

A controller should not start or commit transactions for business operations itself. Transaction boundaries can be coordinated by application services and applied via decorators, adapters, or outer framework configuration depending on the architecture. If Spring transaction annotations are placed directly on an interactor, the team must recognize that as **a framework dependency in application** and weigh the trade-off against framework independence.

No single approach fits every system; consistency requirements across multi-table writes, event publishing, optimistic locking, and retries must be made explicit. **DI does not replace transaction design.**

### 10.5. Where Are Permissions Enforced?

Security middleware can authenticate callers, block routes, or enforce protocol policies; the use case must still enforce rules on who may act on a specific order. A batch job or message consumer bypassing the HTTP filter chain might invoke the use case through a different input adapter.

In this example, the controller passes `actorId` extracted from a verified principal, and the use case checks ownership. In multi-tenant systems or complex role schemes, the command may carry an application-owned `ActorContext` value object alongside an authorization port, while still verifying at a trusted boundary and honoring concurrency semantics.

## 11. Process for Refactoring a Controller That Creates Its Own Dependencies

Suppose an existing controller calls `new JdbcOrderGateway(...)` and `new ConfirmOrderInteractor(...)`. A small, risk-controlled roadmap:

1. **Document current endpoint behavior.** Status codes, bodies, auth errors, access permissions, and order confirmation rules.
2. **Define the use case's input command/result.** Include only data needed by application; no framework request/response objects.
3. **Create `ConfirmOrderInputPort` in application.** Name the method for the action `execute(command)` rather than HTTP routes/methods.
4. **Have the interactor implement the input port.** The interactor imports only domain and output gateway ports.
5. **Extract persistence into an adapter implementing `OrderGateway`.** Keep SQL/ORM mapping and error translation outside domain/application.
6. **Change the controller's constructor to accept the input port.** Remove `new` instantiations from the controller; keep only request parsing, command mapping, and response mapping.
7. **Place wiring in the composition root.** Create beans for ports, interactor, gateway adapter, and configure `DataSource` or infrastructure dependencies.
8. **Write three layers of tests.** Controller unit tests with a fake port; interactor unit tests with a fake gateway; web/JDBC integration and wiring tests.
9. **Test swapping an implementation.** Inject a fake/in-memory gateway or different adapter; verify whether policy or controller had to change.
10. **Review imports and lifecycles.** Controller does not import JDBC/concrete Interactor, application does not import Spring/JPA, singleton controllers carry no request state.

In large systems, refactor one endpoint/use case at a time to limit blast radius. There is no need to replace the database, authentication, or API contract all at once when the goal is cleaning one boundary.

## 12. Pull Request Review Checklist

Before approving a new or refactored controller, verify:

1. **Does the constructor explicitly declare required dependencies?** Dependency fields should be `private final` and null-checked on construction.
2. **Is the dependency an application-owned input port?** If injecting a concrete class, ensure it still belongs to the proper layer.
3. **Does the controller `new` interactors, repositories, connections, or SDK clients?** Those belong in the composition root or appropriate adapters.
4. **Does the input port contain HTTP/ORM/framework types?** Inspect parameters, return types, and error types.
5. **Does the controller make business policy decisions itself?** If so, move them to domain/use case.
6. **Does identity come from a verified source?** Are object permissions checked in the use case and resource existence concealed when required?
7. **Does a singleton controller hold mutable per-request state?** If so, switch to local variables/immutable DTOs or choose an intentional scope.
8. **Can the controller be instantiated with a fake input port in unit tests?** Do tests avoid booting a database unnecessarily?
9. **Does the composition root configure dependencies and lifecycles accurately?** Avoid duplicate beans, circular dependencies, and environment mismatches.
10. **Are errors and outgoing data mapped separately in the HTTP adapter?** Never return raw SQL errors or domain objects exposing internal fields.

## 13. Practice Exercises

### Exercise A — Refactor a Controller Using `new`

Given the snippet:

```java
@RestController
class RefundController {
    @PostMapping("/refunds/{id}/approve")
    public String approve(@PathVariable String id) {
        var repo = new JpaRefundRepository(/* ... */);
        var service = new ApproveRefundService(repo);
        return service.approve(id);
    }
}
```

**Requirements:** Design `ApproveRefundInputPort`, `ApproveRefundCommand`, and a controller receiving the input port via constructor injection. Indicate where the adapter and interactor should be instantiated.

*Hint:* `application.ApproveRefundInputPort` describes the action, `ApproveRefundInteractor` implements it, `RefundGateway` belongs to application, `JpaRefundAdapter` implements the gateway, and the composition root wires the objects. The HTTP adapter reads the approver's identity from the authenticated context and maps the result to a response.

### Exercise B — Distinguish DI, DIP, and IoC Containers

Three options:

```java
// A
Controller(JdbcOrderGateway gateway) { /* ... */ }

// B
Controller(ConfirmOrderInputPort port) { /* ... */ }

// C
Controller(ApplicationContext context) { /* handler calls getBean */ }
```

**Requirements:** Which option uses constructor injection? Which isolates the controller from concrete implementations? Which hides dependencies inside the handler?

*Hint:* Both A and B accept dependencies via constructors, yet B depends on a use case contract. C injects the container and performs service location; using an IoC container cannot be equated with automatically satisfying DIP.

### Exercise C — Test the Controller Without a Database

Design a fake `ConfirmOrderInputPort` that captures the passed `ConfirmOrderCommand`. Verify:

- A URL with `orderId = "O-42"` populates the command properly.
- An authenticated principal maps to the right `actorId`.
- A `CONFIRMED` result maps to HTTP 200 and schema-compliant JSON.
- A request without a principal never calls the use case.

*Hint:* Instantiating the controller directly with `new ConfirmOrderController(fake)` in a test is fundamentally different from the controller instantiating an interactor **itself** in production.

### Exercise D — Swap the Adapter While Keeping the Controller

A system replaces `JdbcOrderGateway` with an adapter calling an external order service. The new service does not provide a version field and only supports unconditional status updates.

**Requirements:** Analyze why you cannot simply swap the wiring and claim the two adapters are equivalent; propose an optimistic concurrency contract or alternative consistency solution.

*Hint:* `OrderGateway.save(order, expectedVersion)` promised concurrent update detection. The new adapter must provide equivalent behavior (ETag/If-Match, compare-and-set, transactions, or redesigned contract/policy). Never silently ignore `expectedVersion`.

### Exercise E — Security and Lifecycle Question

A singleton controller has a `currentUserId` field. Each request assigns this field from `Principal` and then invokes the use case. Two requests arrive nearly simultaneously.

**Requirements:** Identify the risk, fix the code using local variables/immutable commands, and explain where order ownership should be checked. Write a test showing requests do not share state.

*Hint:* Never store per-request data in singleton fields. Put the actor from a trusted principal into the command; the use case checks ownership and the gateway handles concurrent data safely. Isolated tests do not replace real security context tests.

## 14. Summary

**A controller is an input adapter, not a composition root.** Controllers should receive input ports via constructor injection, translate external requests into application commands, invoke use cases, and map results or errors back to the protocol. Choosing interactors, gateways, databases, and technical dependencies belongs in the composition root.

**Constructor injection makes dependencies explicit, though it does not guarantee clean architecture on its own.** To truly satisfy the Dependency Rule, the input port and its data types must belong to the policy side; the interactor depends on domain and output ports, while infrastructure adapters depend on those contracts to implement them. Testing with fake input ports and fake gateways, combined with integration tests for wiring, security, and persistence, enables swapping controllers/frameworks or data adapters while minimizing impact on core business policies.
