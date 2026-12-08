# Designing a Model Independent of UI and Transport Protocols

In MVC, the Model represents the data and business rules the application must protect. A well-designed Model can serve multiple ways of interacting: HTML pages, JSON APIs, mobile apps, background jobs, or messages from another system. When the UI changes or HTTP is replaced by another protocol, the core business rules continue to work unchanged.

This lesson focuses on defining Model boundaries, separating them from presentation and transport details, and connecting parts through clear data contracts. Java is used in examples; the principles apply across other languages and frameworks.

## 1. Objectives

After this lesson, you will be able to:

- Explain why the Model should not depend on HTML, JSON, HTTP, or UI frameworks.
- Distinguish Domain Models, use case models, DTOs, View Models, and persistence models.
- Design input and output data tailored to each boundary.
- Place business rules where they can be enforced consistently.
- Organize the flow from Controller to Model and back without letting the Model know request or response details.
- Test business rules independently of a web server and database.

## 2. What Does "Independent" Mean?

Imagine an ordering application. Users can place orders via a website form, a mobile app, or a partner API. Regardless of where input arrives from, certain rules must always hold true:

- An order must have at least one order line before confirmation.
- The quantity of each order line must be greater than 0.
- The total amount is computed from valid prices and quantities.
- Confirmed orders cannot have lines added arbitrarily.
- The price used for an order must be the price trusted by the system at order creation time.

These are rules of the ordering business domain. They do not belong specifically to the website, JSON, or HTTP. Therefore, they must be represented in the Model.

An independent Model exhibits these traits:

1. **Speaks business language.** Class names, attributes, and behaviors reflect concepts like `Order`, `OrderLine`, `Money`, or `confirm`, rather than `HttpRequest`, `JsonField`, or `FormSubmit`.
2. **Protects valid state.** Objects disallow operations that violate business invariants.
3. **Does not know how data arrived.** The Model does not read requests, cookies, sessions, headers, or URL parameters.
4. **Does not decide how data is presented.** The Model does not generate HTML, UI messages, JSON structures, or HTTP status codes.
5. **Can be invoked from multiple entry points.** Web controllers, command-line interfaces, message queue consumers, or scheduled jobs can all invoke the same use case.

Independence does not mean the Model cannot use standard Java libraries or collaborate with any component. What matters is that business rules are not tied to the details of a specific communication mechanism or framework.

### Model in MVC and Domain Model

The term "Model" in MVC is often used broadly: the part representing the application's state and behavior. In a large application, this part may comprise the Domain Model, use cases, data access ports, and read models.

The Domain Model describes the core concepts and rules of the business domain. An application use case coordinates a specific action, such as placing or cancelling an order. These two collaborate while holding different responsibilities:

- The Domain Model decides whether an operation is valid according to business rules.
- The use case decides which components to call, and in what order, to fulfill a user goal.
- The Controller receives the interaction and translates external protocol data into a use case invocation.

Do not treat the Model as merely a collection of classes with getters and setters. If all rules sit inside Controllers or plain data-manipulation services, business objects struggle to protect their own state.

## 3. Separating Model Types and Responsibilities

A system typically has multiple representations describing the same business domain. They may share some field names yet serve different purposes.

| Component | Responsibility | Example |
|---|---|---|
| Domain Model | Represents business concepts, state, and invariants | `Order`, `OrderLine`, `Money` |
| Application Model / Use Case | Coordinates a business goal across components | `PlaceOrder`, `CancelOrder` |
| Request DTO / Form Model | Accepts data matching the UI or API contract | `PlaceOrderRequest` |
| Response DTO | Returns data matching the API contract | `PlaceOrderResponse` |
| View Model | Prepares convenient data for a screen | `OrderDetailViewModel` |
| Persistence Model | Reflects how data is stored in the database | `OrderEntity`, ORM columns and relationships |

### Domain Model

The Domain Model holds rules that apply regardless of which interface accesses the application. For example, `Order.confirm()` checks whether the order has line items and permits transitioning only from `DRAFT` to `CONFIRMED`.

The Domain Model should expose meaningful behaviors instead of letting external code mutate individual fields. This ensures every consumer of the object goes through the same rule set.

### Application Model and Use Cases

Use cases coordinate work at the application level. When placing an order, a use case may:

1. Accept a normalized order request.
2. Look up product prices from a trusted data source.
3. Construct the Domain Model.
4. Instruct the Domain Model to confirm the order.
5. Persist the order via a repository interface.
6. Return the order ID to the caller.

The use case should not know whether the request came from an HTML form or JSON. It accepts a stably structured command object and executes the work.

### DTOs and View Models

A DTO is a data contract at a boundary. Request DTOs reflect what clients are permitted to send; Response DTOs reflect what APIs are permitted to return. View Models reflect a screen's needs and may combine or format data from multiple objects.

A DTO may partially overlap with a Domain Model, but that is no reason to merge them into one. They have different lifecycles and reasons to change. An API may rename a field for backward compatibility while the business concept stays unchanged.

### Persistence Model

The persistence model reflects table structure, keys, indexes, and how an ORM maps data. It may include technical fields such as `created_at`, `row_version`, or foreign keys. These details are not necessarily business domain concepts.

For small CRUD applications, sharing a single class for both the Domain Model and Persistence Model can be pragmatic. However, once that class accumulates ORM annotations, serialization rules, or UI-specific fields, separating models reduces coupling and prevents data leaks.

## 4. Interaction Flow Across Boundaries

A typical MVC flow can be illustrated as follows:

~~~mermaid
sequenceDiagram
    actor User as User
    participant Client as UI / Client
    participant Controller as Controller
    participant UseCase as Use Case
    participant Model as Domain Model
    participant Repo as Repository
    participant DB as Database

    User->>Client: Submit order request
    Client->>Controller: HTTP request / form
    Controller->>Controller: Validate structure and map DTO
    Controller->>UseCase: PlaceOrderCommand
    UseCase->>Repo: Look up required data
    Repo->>DB: Read data
    DB-->>Repo: Result
    Repo-->>UseCase: Business data
    UseCase->>Model: Create and confirm Order
    Model-->>UseCase: Valid state or business error
    UseCase->>Repo: Save Order
    Repo->>DB: Write data
    DB-->>Repo: Save result
    Repo-->>UseCase: Complete
    UseCase-->>Controller: Use case result
    Controller->>Controller: Map to Response DTO / View Model
    Controller-->>Client: HTTP response / view
~~~

The key lies in two translations:

- On input, the Controller translates protocol data into a command the use case understands.
- On output, the Controller or presentation layer translates the use case result into data suited for the UI.

The Model does not need to know how either translation happens.

In a simple application, the Controller can perform mapping directly. As conversion rules grow, dedicated mappers or presenters can be extracted. Add a class when it resolves a real responsibility; avoid adding layers just to forward calls.

## 5. Example: Ordering Business Model

Suppose an application lets customers order products. The client sends product codes and quantities. Product prices are retrieved from a system-managed catalog; the client cannot dictate prices or totals.

### 5.1. Creating a Value Type for Money

Using a `Money` type avoids manipulating monetary amounts as arbitrary decimals. This type holds an amount alongside its currency and validates operations.

~~~java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount is required");
        Objects.requireNonNull(currency, "currency is required");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        return new Money(
            amount.multiply(BigDecimal.valueOf(quantity)),
            currency
        );
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other is required");

        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
~~~

`Money` does not know whether values came from JSON, form input, or a database. It simply protects monetary arithmetic rules.

This example does not specify a rounding policy because rounding may depend on business type, taxes, and currency. A real system should explicitly define decimal precision and rounding points, enforcing them consistently in the appropriate business domain.

### 5.2. Representing an Order Line

~~~java
import java.util.Objects;

public record OrderLine(String sku, int quantity, Money unitPrice) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        Objects.requireNonNull(unitPrice, "unitPrice is required");
    }

    public Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}
~~~

`OrderLine` ensures a line item cannot be constructed with a blank SKU or invalid quantity. When calculating the subtotal, it relies on multiplication defined in `Money`.

### 5.3. Protecting Order State

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class Order {
    private final UUID id;
    private final UUID customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(UUID id, UUID customerId) {
        this.id = Objects.requireNonNull(id, "id is required");
        this.customerId =
            Objects.requireNonNull(customerId, "customerId is required");
    }

    public void addLine(OrderLine line) {
        ensureDraft();
        lines.add(Objects.requireNonNull(line, "line is required"));
    }

    public Money total() {
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An empty order has no total"
            );
        }

        return lines.stream()
            .map(OrderLine::subtotal)
            .reduce(Money::add)
            .orElseThrow();
    }

    public void confirm() {
        ensureDraft();

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }

        total(); // Verify that all order lines share the same currency.
        status = OrderStatus.CONFIRMED;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be changed"
            );
        }
    }

    public UUID id() {
        return id;
    }

    public UUID customerId() {
        return customerId;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public OrderStatus status() {
        return status;
    }
}
~~~

~~~java
public enum OrderStatus {
    DRAFT,
    CONFIRMED
}
~~~

The order enforces critical rules itself: only draft orders can be modified, an order must contain at least one line before confirmation, and lines must be combinable. The line list is returned as an unmodifiable copy so callers cannot bypass `addLine()`.

This is a small example illustrating boundaries. A real system might also require payment statuses, inventory, cancellation, refunds, shipping addresses, and corresponding transition rules.

### 5.4. Use Case Coordinating Order Placement

The use case input is an HTTP-independent command:

~~~java
import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
    UUID customerId,
    List<ItemRequest> items
) {
    public record ItemRequest(String sku, int quantity) {}
}
~~~

External dependencies are represented via interfaces. This example uses `ProductCatalog` to fetch trusted prices and `OrderRepository` to save the order:

~~~java
public interface ProductCatalog {
    ProductPrice findPrice(String sku);
}

public record ProductPrice(String sku, Money price) {}

public interface OrderRepository {
    void save(Order order);
}
~~~

The use case coordinates the components:

~~~java
import java.util.UUID;

public final class PlaceOrder {
    private final ProductCatalog catalog;
    private final OrderRepository orders;

    public PlaceOrder(ProductCatalog catalog, OrderRepository orders) {
        this.catalog = catalog;
        this.orders = orders;
    }

    public UUID handle(PlaceOrderCommand command) {
        if (command == null || command.items() == null
                || command.items().isEmpty()) {
            throw new IllegalArgumentException(
                "At least one item is required"
            );
        }

        Order order = new Order(
            UUID.randomUUID(),
            command.customerId()
        );

        for (PlaceOrderCommand.ItemRequest item : command.items()) {
            ProductPrice product = catalog.findPrice(item.sku());

            order.addLine(new OrderLine(
                product.sku(),
                item.quantity(),
                product.price()
            ));
        }

        order.confirm();
        orders.save(order);

        return order.id();
    }
}
~~~

The use case does not accept `HttpServletRequest`, return `ResponseEntity`, or care whether data came from JSON or a form. It works strictly with business commands, the Model, and the interfaces it needs.

In a real application, handle missing products, discontinued items, price changes, unauthorized customers, and persistence errors explicitly. Order saving, stock reservation, and payment transactions must also align with the system's consistency policy. Because the snippet above focuses on Model boundaries, it omits full implementation of those policies.

### 5.5. Controller Translating the HTTP Contract

A request DTO can hold input structural constraints:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Positive;
import java.util.List;

public record PlaceOrderRequest(
    @NotEmpty List<@Valid LineRequest> items
) {
    public record LineRequest(
        @NotBlank String sku,
        @Positive int quantity
    ) {}
}
~~~

The Controller receives the request, retrieves customer identity from the authentication context, and maps it to a command:

~~~java
import java.util.UUID;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrder placeOrder;

    public OrderController(PlaceOrder placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<PlaceOrderResponse> create(
            @AuthenticationPrincipal AppPrincipal principal,
            @Valid @RequestBody PlaceOrderRequest request) {

        PlaceOrderCommand command = new PlaceOrderCommand(
            principal.customerId(),
            request.items().stream()
                .map(item -> new PlaceOrderCommand.ItemRequest(
                    item.sku(),
                    item.quantity()
                ))
                .toList()
        );

        UUID orderId = placeOrder.handle(command);

        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(new PlaceOrderResponse(orderId));
    }
}
~~~

The Response DTO exposes only the data the API needs:

~~~java
import java.util.UUID;

public record PlaceOrderResponse(UUID orderId) {}
~~~

This is illustrative Spring MVC-style code; types like `RestController`, `ResponseEntity`, and HTTP annotations belong to the communication layer. They do not appear in `Order`, `OrderLine`, or `Money`.

An important security point is that `customerId` comes from the authenticated `principal`. If the client submitted `customerId` in the body, users could attempt to place orders on behalf of other customers. Likewise, prices and totals are looked up or computed on the server rather than trusting client-supplied values.

## 6. Designing Data Contracts at Boundaries

A data contract is an agreement between two parts of a system on the structure and meaning of exchanged data. Each boundary should have a contract suited to its purpose.

### 6.1. Request DTOs Express Client Intent

Requests should contain only the information the client is allowed to provide to request an action. In the ordering example, `sku` and `quantity` suffice to describe desired items.

Do not let clients submit fields directly such as:

- `unitPrice` or `totalAmount` when pricing is managed by the system.
- `status` when status must be governed by business workflow.
- `isAdmin`, `role`, or permission flags.
- `createdAt`, `approvedBy`, or internal audit fields.

Accepting only necessary fields reduces mass assignment risk, where clients send extra fields trying to alter state they are not permitted to control.

### 6.2. Distinguishing Structural Validation from Business Validation

Different kinds of checks belong in appropriate places:

| Check Kind | Example | Appropriate Location |
|---|---|---|
| Input structure | Required fields, non-blank strings, valid data types | Request DTO / Controller |
| Object rules | Positive quantity, confirmed order cannot be edited | Domain Model |
| Use case rules | Product still for sale, customer permitted to order | Application Use Case and business policies |
| Storage constraints | Unique keys, foreign keys, transactions | Persistence adapter and database |

Never rely solely on form validation. A use case may be invoked from another API or a background job, so business rules must be enforced in the Model or use case even when the Controller already validated input.

### 6.3. Response DTOs and View Models Serve Consumers

API responses should have a stable structure and expose only intended fields. View Models may hold formatted data for a specific screen, such as display names, status labels, currency strings, or permitted user actions.

Do not return Domain Models or ORM objects directly. Doing so lets internal changes accidentally break the API, exposes sensitive fields, or causes circular references during serialization.

### 6.4. Explicit Mapping at Boundaries

Mappers convert one data type to another. Explicit mapping provides several advantages:

- Clear visibility into what data is permitted to enter business logic.
- Tight control over which fields are exposed externally.
- Ability to rename or reshape API fields without altering the Domain Model.
- Ability to test conversions without running the whole application.

Not every class needs a dedicated mapper. If mapping is only a few lines and clearly sits in the Controller, keeping it there can be simpler. When mapping is reused or contains substantial logic, extract it into a dedicated component.

## 7. Error Handling Without Putting HTTP in the Model

The Model must express what went wrong in business terms. For example:

- An empty order cannot be confirmed.
- A confirmed order cannot accept additional lines.
- Two monetary amounts in different currencies cannot be added directly.
- A product is no longer available to order.

These errors can be represented via business exceptions, result types, or a consistent error mechanism. What matters is that they carry no HTTP status codes or web-layer dependencies.

The Controller or a boundary error translator maps business errors to appropriate responses. Illustrative mapping:

| Scenario | Common HTTP Response |
|---|---|
| Malformed request or missing required field | `400 Bad Request` |
| Well-formed data violating business rules | `422 Unprocessable Content` or `400 Bad Request`, per API convention |
| Resource does not exist | `404 Not Found` |
| Current state conflicts with operation | `409 Conflict` |
| Unexpected error | `500 Internal Server Error` |

A system should standardize how errors are categorized across its API. Do not let the Domain Model decide whether an error becomes `409` or `422`, because the same business logic may be invoked through non-HTTP interfaces.

Technical messages must also be handled carefully. Clients should receive only enough information to understand and fix their request; stack traces, SQL statements, tokens, secret keys, and internal details must never appear in public responses.

## 8. Security at the Model Boundary

An independent Model design must still account for security. The Controller is a boundary receiving untrusted input; data must be validated and identity authenticated before executing operations.

Practical principles include:

1. **Never trust self-declared client data.** Prices, totals, payment statuses, and roles must be determined or verified from trusted sources.
2. **Use allowlists for input.** Map only permitted fields from request DTOs into commands.
3. **Derive identity from the authentication context.** Never allow users to swap `customerId` or `ownerId` arbitrarily in requests.
4. **Enforce authorization at the right level.** Controllers can guard endpoints; use cases must still verify the caller is permitted to perform the action on the specific resource.
5. **Never return internal objects directly.** Response DTOs restrict publicly exposed data.
6. **Keep secrets out of Models and DTOs.** Passwords, tokens, and credentials require dedicated handling policies and must never be logged or returned casually.

Authentication tells you who the caller is; authorization decides whether they are allowed to perform the action. Access control must never rely merely on a hidden button in the UI.

## 9. Keeping the Model Independent of the Database

A common way to reduce coupling is having use cases interact with a repository interface while a repository implementation handles database access.

~~~java
import java.util.UUID;

public interface OrderRepository {
    void save(Order order);
    Order findById(UUID id);
}
~~~

The implementation may use JPA, JDBC, or another storage service. If ORM structure differs from the Domain Model, an adapter translates between `Order` and `OrderEntity`.

This organization helps:

- The Domain Model does not need to know table names, columns, or ORM annotations.
- Storage mechanisms can change with minimal impact on business rules.
- Use cases can be tested using fake repositories.
- Transaction policies can be placed at the appropriate application layer.

Not every project needs full separation of these two models. For simple CRUD apps, sharing entity and domain objects can reduce conversion code. Consider separating them when business rules grow complex, APIs have independent lifecycles, storage schemas change often, or annotations begin coupling business classes tightly to a framework.

## 10. Testing the Model and Boundaries

When the Model is independent of UI and transport protocols, business rules can be verified without starting a web server or database.

### 10.1. Unit Testing the Domain Model

Example with JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.Currency;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderTest {
    private final Currency vnd = Currency.getInstance("VND");

    @Test
    void cannotConfirmAnEmptyOrder() {
        Order order = new Order(UUID.randomUUID(), UUID.randomUUID());

        assertThrows(IllegalStateException.class, order::confirm);
    }

    @Test
    void calculatesTotalFromItsLines() {
        Order order = new Order(UUID.randomUUID(), UUID.randomUUID());

        order.addLine(new OrderLine(
            "BOOK-01",
            2,
            new Money(new BigDecimal("50000"), vnd)
        ));

        assertEquals(
            new BigDecimal("100000"),
            order.total().amount()
        );
    }

    @Test
    void cannotChangeAnOrderAfterConfirmation() {
        Order order = new Order(UUID.randomUUID(), UUID.randomUUID());
        order.addLine(new OrderLine(
            "BOOK-01",
            1,
            new Money(new BigDecimal("50000"), vnd)
        ));
        order.confirm();

        assertThrows(
            IllegalStateException.class,
            () -> order.addLine(new OrderLine(
                "BOOK-02",
                1,
                new Money(new BigDecimal("30000"), vnd)
            ))
        );
    }
}
~~~

These tests focus on Model behavior and invariants. They do not need to know whether the order came from a form, an API, or a background job.

### 10.2. Testing Use Cases with Fake Dependencies

`ProductCatalog` and `OrderRepository` can be replaced with fake implementations in tests. This verifies the use case:

- Looks up the right products.
- Uses catalog prices rather than client-provided prices.
- Creates orders under the right customer.
- Does not persist orders when business rules fail.
- Returns the order ID upon successful save.

For operations involving transactions or external system interactions, supplement with integration tests to verify real adapter behavior and transaction boundaries.

### 10.3. Testing Controllers and Contracts

Controller tests focus on communication responsibilities:

- Malformed requests are rejected.
- Disallowed fields cannot overwrite business data.
- Identity is extracted from the principal.
- Requests map to the right command.
- Use case results map to the right response or view.
- Business errors translate into consistent responses.

Thus, each layer has tests aligned with its responsibilities. A JSON format change should not force rewriting unit tests for `Money` or `Order`.

## 11. Design Patterns That Easily Cause Coupling

### Putting HTTP into the Domain Model

Inappropriate example:

~~~java
public class Order {
    public ResponseEntity<?> confirm(HttpServletRequest request) {
        // Check request, update order, and build HTTP response.
        return ResponseEntity.ok().build();
    }
}
~~~

`Order` now depends on the Servlet API and Spring MVC. It cannot be conveniently used in a background job or another interface. Keep business behavior in the Model, and let the Controller translate the outcome into an HTTP response.

### Putting All Business Rules in the Controller

If the Controller calculates prices, checks status, and updates multiple tables itself, rules get duplicated when new endpoints or entry points are added. Moving rules to the Domain Model and use cases ensures consistent enforcement.

### Returning Entities or Domain Models Directly from APIs

This turns internal structure into a public contract. A new entity field may leak unintentionally; an ORM relationship may cause circular references; renaming a field may break clients. Use Response DTOs or View Models to control output data.

### Using One Class for Every Purpose

A class serving simultaneously as form, API request, domain object, ORM entity, and response accumulates unrelated annotations and rules. When different consumers change for different reasons, editing one feature risks breaking another. Separate along meaningful boundaries rather than mechanically splitting every minor case.

### Creating Too Many Forwarding Layers

Independence does not mean creating interfaces, mappers, and services for every class. If a small application has only one caller and a trivial mapping, extra layers obscure the flow. Extract components only when they provide a valuable boundary, reusability, or test seam.

## 12. Practical Design Workflow

When starting a new MVC feature, follow this sequence:

1. **Describe the user goal.** Phrase the action in business terms, e.g., "a customer places an order."
2. **Identify rules that must always hold true.** List validity conditions, states, and permitted transitions.
3. **Build the Domain Model.** Choose entities, value objects, and behaviors sufficient to enforce those rules.
4. **Define the use case.** Describe the coordination sequence, data lookups, and return value.
5. **Define the input contract.** Create a request DTO or form model tailored to the specific interface.
6. **Map to a command.** Convert transport data into the data type understood by the use case.
7. **Define the output contract.** Create a Response DTO or View Model exposing only necessary data.
8. **Place error translation at boundaries.** Keep business errors in the Model; translate them to messages and response codes in the communication layer.
9. **Test by responsibility.** Verify invariants in the Domain Model, coordination in the use case, and contracts in the Controller.
10. **Review dependencies.** Ensure core rules do not import HTTP, UI, serialization, or ORM packages just to function.

Before finishing, ask yourself:

- If an HTML page is replaced with a JSON API, must the Domain Model change?
- If the same business logic is invoked from a background job, can the use case be reused?
- Can clients submit prices, statuses, or identities to overwrite data?
- Can core rules be tested without running a web server?
- Do responses accidentally expose storage schema or internal fields?
- Are any business rules duplicated across multiple Controllers?

If answers reveal the Model depends on UI or transport protocols, revisit the boundaries and move responsibilities to the right classes.

## 13. Conclusion

A Model independent of UI and transport protocols keeps an application's business rules stable even as user interaction channels change. The Domain Model protects state and behavior; use cases coordinate workflows; DTOs and View Models define boundary contracts; Controllers translate between external protocols and internal contracts.

This design facilitates business logic reuse across multiple entry points, faster testing, and tighter control over exposed data. The degree of layer separation should match the system's actual complexity, while responsibility boundaries should be kept clear from the start.
