# Controlling Data Crossing Boundaries to Prevent Sharing Implementation Details

## 1. Why Data Crossing Boundaries Can Still Break Architecture

An e-commerce application has a shipping fee quote feature. Initially, the API uses Spring MVC and JDBC to load orders from PostgreSQL. The team wants to later add a CLI, swap out the data access library, and test fee calculation without booting a web server.

A developer split packages into `controller`, `application`, and `persistence`, yet the use case still has this method:

```java
// Antipattern: outer-layer types enter the application layer.
public ResponseEntity<OrderJpaEntity> quoteShipping(
        HttpServletRequest request,
        Pageable page) {
    // ...
}
```

The issue is not package naming. **The boundary between layers has been punctured by outer-layer data types**:

- `HttpServletRequest` and `ResponseEntity` force the use case to know Spring and HTTP.
- `Pageable` brings a framework pagination convention into application policy.
- `OrderJpaEntity` brings persistence models, annotations, lazy loading, and potentially table structure into the consumer.

Even when code passes through an interface, **the interface signature can carry dependencies in the wrong direction**. Swapping HTTP, the ORM, or the database may then force edits to the use case. If a persistence object is serialized directly to JSON, clients can also accidentally depend on internal fields.

**Lesson goal:** Design and control data crossing boundaries among entities, use cases, boundaries, adapters, and frameworks in accordance with the **Dependency Rule**. Learners will be able to select inner-owned data types, map at adapters, prevent technical leakage, and write contract tests so the system remains easier to evolve.

This lesson belongs to the **Architectural Boundaries** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. Aligned with the module's Clean Architecture goal, the material focuses on separating business policies from UI, databases, and frameworks while supporting port/adapter design, composition roots, and dependency testing.

## 2. What Is an "Architectural Boundary" and What Data Crosses It?

An **architectural boundary** divides components with **different responsibilities and reasons to change**. For example:

1. **HTTP adapter → use case:** translates an HTTP-world request into an application command or request model.
2. **Use case → domain:** passes business values into an entity or domain service to apply policy.
3. **Use case ↔ persistence port:** the use case requests reads/writes via an inner-defined contract; the adapter implements it using SQL/ORM.
4. **Use case → presenter/output adapter:** returns outcomes meaningful to the application; the adapter converts them into JSON, HTML, gRPC, or another UI format.
5. **Use case ↔ external service:** the adapter translates vendor/SDK data into stable types the application understands.

When a call crosses a boundary, more than **values** cross; **data types, field names, validation rules, error representations, object lifecycles, and technology assumptions** cross too. Any of those can become coupling if not designed intentionally.

### 2.1. The Dependency Rule Applies to Both Parameter Types and Return Types

In Clean Architecture, source-code dependencies must point **inward**, toward business policies. This applies to the entire signature:

```text
Undesirable:
application/QuoteShipping --> org.springframework.http.ResponseEntity
application/OrderReader   --> org.springframework.data.domain.Page
domain/Order              --> jakarta.persistence.Entity

Preferred:
web/ShippingController    --> application/QuoteShippingCommand
application/QuoteShipping --> application/OrderReader
jdbc/JdbcOrderReader      --> application/OrderReader
jdbc/JdbcOrderReader      --> domain/Order
```

Outer-layer code **is allowed to know** inner-layer types to perform mapping and wiring. Inner layers must not know types owned by external frameworks, drivers, or SDKs.

**Practical rule:** data entering and leaving across a boundary must have an **explicit contract**, using types that the policy side can understand without importing implementation details. Simple data usually consists of immutable values, custom records/DTOs, or domain entities/value objects at the appropriate boundary.

### 2.2. Data Flow and Source-Code Dependency Direction

```mermaid
flowchart TB
    subgraph Outer["Interface adapters / Frameworks & Drivers"]
       HTTP["HTTP Controller (JSON, request, response)"]
       JDBC["JDBC Adapter (SQL, ResultSet)"]
       BOOT["Composition root (wiring)"]
    end
    subgraph App["Application / Use Cases"]
       CMD["QuoteShippingCommand"]
       UC["QuoteShippingUseCase"]
       PORT["OrderReader (output port)"]
       OUT["ShippingQuote (output model)"]
    end
    subgraph Domain["Domain / Entities"]
       ORDER["Order / shippingFeeVnd()"]
    end
    HTTP -->|"creates"| CMD
    CMD --> UC
    UC --> PORT
    UC --> ORDER
    UC --> OUT
    JDBC -.->|"implements"| PORT
    JDBC -->|"maps"| ORDER
    HTTP -->|"reads and presents"| OUT
    BOOT -->|"wires"| UC
    BOOT -->|"wires"| JDBC
```

Arrows represent **dependency, instantiation, and mapping relationships**. At runtime, the use case invokes `OrderReader.findById`; the executing object may be `JdbcOrderReader`. That does not force the use case to import JDBC, because the port belongs to application while the adapter depends on the port.

## 3. Distinguishing Data Models at Each Boundary

There is no single "universal DTO" suitable everywhere. Each data model has **its own owner and purpose**.

| Data type | Typical owner | Purpose | Should it be passed intact into domain/use case? |
| --- | --- | --- | --- |
| HTTP request, path/query params, JSON transport DTO | HTTP adapter | Protocol I/O, transport-level validation | Do not pass framework types straight in; convert to input model |
| Use-case command/request model | Application | Describe input of one action, protocol-agnostic | Yes; the use case owns this contract |
| Entity, value object, domain policy | Domain | Invariants, concepts, and business rules | Yes, at the proper boundary; do not expose raw entities as public APIs unnecessarily |
| Port interfaces and port contract types | Domain/Application per need | Express capabilities to be provided | Yes; avoid SDK/driver dependencies |
| ORM entity, SQL row, `ResultSet`, database document | Persistence adapter | Storage I/O and mapping | No; convert to inner-defined data |
| SDK request/response, third-party messages | External-service adapter | Interact with provider | No; convert to use-case model or outcome |
| Use-case response/output model | Application | Publish outcomes usable across multiple outputs | Yes; adapters convert to presentation format |
| HTTP response DTO, gRPC protobuf, UI view model | Output adapter | Format payload for one channel | Do not feed back into use case/domain |

### 3.1. What Does "Simple" Data Mean?

"Simple" does not mean returning `Map<String, Object>` or using only `String`. A clean contract can look like:

```java
// Application-owned type with no framework imports.
public record ShippingQuote(
        String orderId,
        long shippingFeeVnd,
        long totalVnd) {}
```

**Simplicity** here means: fields express exact meaning, have controlled types, and contain no session-management objects, connections, framework requests, lazy-loading proxies, or technical callbacks. In Java, immutable records are often convenient; in other languages, immutable DTOs, structs, data classes, or equivalent value objects serve the same role.

You do not need to copy objects on *every* internal call within a module sharing ownership. Clear mapping is needed at **boundaries with different reasons to change**; adding one-to-one DTOs at every line of code increases maintenance cost.

## 4. Process for Controlling Data Across Boundaries

A consistent approach involves five decisions:

1. **Identify contract ownership:** the use case decides which inputs, outcomes, and ports it needs; HTTP/ORM do not decide for it.
2. **Define semantics, not just types:** is `totalVnd` before or after fees? What timezone is `createdAt` in? What does `null` mean? Every field must have an agreed meaning.
3. **Map at adapters:** convert JSON/query/row/SDK structures into domain- or application-defined types, and back at output adapters.
4. **Validate inputs at the right level:** transport checks syntax, use case checks action preconditions, domain enforces invariants; adapters validate data from external sources before passing it inward.
5. **Verify contracts and import direction:** unit tests for domain/use case, integration tests for adapters, contract tests where needed, and architecture checks blocking reverse imports.

A check in an adapter may look structurally similar to a domain check yet serve a different purpose. For example, an adapter rejects non-numeric JSON; domain must still enforce `subtotalVnd >= 0` so no other entry channel can bypass it.

## 5. Practical Example: Quoting Shipping Fees Without Exposing Spring or JDBC

Assumptions:

- An order has a merchandise subtotal (`subtotalVnd`) and a delivery zone.
- Orders of **500,000 VND** or more ship free; below that threshold, **25,000 VND** for inner city or **40,000 VND** for outer city.
- REST API route is `GET /orders/{id}/shipping-quote`.
- Data is stored in PostgreSQL, accessed by a JDBC adapter.

We want to switch HTTP frameworks, replace JDBC, or test pricing policy **without modifying the use case** as long as the business contract holds. The code below uses Java 17+ syntax organized by package. Framework dependencies appear only in adapter snippets.

### 5.1. Domain Holds Only Data and Business Policy

```java
// demo/domain/Order.java
package demo.domain;

import java.util.Objects;

public record Order(String id, long subtotalVnd, Zone destination) {
    public enum Zone { INNER_CITY, OUTER_CITY }

    public Order {
        if (id == null || id.isBlank() || subtotalVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        Objects.requireNonNull(destination, "destination");
    }

    public long shippingFeeVnd() {
        if (subtotalVnd >= 500_000L) return 0L;
        return destination == Zone.INNER_CITY ? 25_000L : 40_000L;
    }
}
```

`Order` has no JPA annotations, `ResultSet`, or HTTP response types. It enforces valid data and computes fees according to domain policy. For simplicity, the example uses integer VND. Systems with multiple currencies or complex rounding need an appropriate `Money` value object; that is a **domain decision**, not whatever numeric shape JSON or a driver happens to return.

### 5.2. Application Owns Input Models, Output Models, and Output Ports

```java
// demo/application/QuoteShippingCommand.java
package demo.application;

public record QuoteShippingCommand(String orderId) {
    public QuoteShippingCommand {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }
    }
}
```

```java
// demo/application/ShippingQuote.java
package demo.application;

public record ShippingQuote(
        String orderId,
        long shippingFeeVnd,
        long totalVnd) {}
```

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

`QuoteShippingCommand` contains no `HttpServletRequest`, `@RequestBody`, query maps, or HTTP headers. `ShippingQuote` contains no `ResponseEntity` or JSON formatting. `OrderReader` returns a **domain-owned entity**, not `OrderJpaEntity` or `ResultSet`.

Having a port return an entity makes sense **at the persistence → application boundary**, because application needs the entity's behavior. Conversely, returning an entire entity from an output model to external UIs often couples UIs to internal structure, risks data leaks, and breaks public APIs when domain refactors occur. Thus the output model should declare **only what the use case intentionally publishes**.

### 5.3. Use Case Depends Only on Inner Contracts

```java
// demo/application/QuoteShippingUseCase.java
package demo.application;

import demo.domain.Order;
import java.util.Objects;

public final class QuoteShippingUseCase {
    private final OrderReader orders;

    public QuoteShippingUseCase(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    public ShippingQuote execute(QuoteShippingCommand command) {
        Objects.requireNonNull(command, "command");
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));

        long feeVnd = order.shippingFeeVnd();
        long totalVnd = Math.addExact(order.subtotalVnd(), feeVnd);
        return new ShippingQuote(order.id(), feeVnd, totalVnd);
    }

    // Error expresses use case meaning; not tied directly to HTTP 404.
    public static final class OrderNotFound extends RuntimeException {
        public OrderNotFound(String id) {
            super("Order not found: " + id);
        }
    }
}
```

In the use case:

- Input and output types belong to application.
- Fee calculation lives in domain, not duplicated in the controller.
- `OrderReader` is an output port shaped around use case needs, implementable by a database or a fake.
- "Order not found" is represented as an application error; **not yet deciding** whether it becomes HTTP 404, a gRPC error, or a CLI message.

`Math.addExact` prevents integer overflow when summing amounts. Real systems must also enforce authorization to view an order: users must not guess an `orderId` to read someone else's order. The use case/port should accept authenticated identity and enforce access policy; this example keeps one parameter to stay focused on data contracts.

### 5.4. Persistence Adapter Converts SQL Rows to Domain Entities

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
                    throw new IllegalStateException("subtotal_vnd is NULL");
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
            throw new IllegalStateException("Failed to read order", ex);
        }
    }
}
```

The adapter **knows** table names, `CITY`/`OUTSIDE` codes, `DataSource`, and `ResultSet`. It translates these details into `Order.Zone` before passing data to the use case. If the schema changes area codes to `URBAN`/`RURAL`, edits stay localized to the adapter as long as delivery-zone semantics remain compatible.

SQL exceptions are translated into errors not exposing `SQLException` at the contract surface. In real projects, define an application-owned data access error type (such as `OrderReadUnavailable`) if the use case needs to distinguish transient errors, timeouts, or permanent failures. Never return raw SQL strings, database hosts, or stack traces to clients.

Note: code uses Java text blocks and switch expressions, assuming Java 17+. Schema, connections, transactions, authorization, and retries must be implemented and tested separately.

### 5.5. HTTP Adapter Converts Transport DTOs and Application DTOs

```java
// demo/adapter/web/ShippingController.java
package demo.adapter.web;

import demo.application.QuoteShippingCommand;
import demo.application.QuoteShippingUseCase;
import demo.application.ShippingQuote;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
public final class ShippingController {
    private final QuoteShippingUseCase quoteShipping;

    public ShippingController(QuoteShippingUseCase quoteShipping) {
        this.quoteShipping = quoteShipping;
    }

    @GetMapping("/{id}/shipping-quote")
    public QuoteHttpResponse quote(@PathVariable("id") String id) {
        ShippingQuote result = quoteShipping.execute(
                new QuoteShippingCommand(id));
        return new QuoteHttpResponse(
                result.orderId(), result.shippingFeeVnd(), result.totalVnd());
    }

    @ExceptionHandler(QuoteShippingUseCase.OrderNotFound.class)
    public ResponseEntity<String> notFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body("Order not found");
    }

    public record QuoteHttpResponse(
            String orderId,
            long feeVnd,
            long totalVnd) {}
}
```

The controller owns `QuoteHttpResponse`: using the name `feeVnd` per the current API. The use case owns `ShippingQuote`: using `shippingFeeVnd` per the application contract. The field-name difference is a **mapping decision**, not code duplication.

If a client uses gRPC or CLI, a new adapter can transform `ShippingQuote` into another format. If the public API later renames `feeVnd` to `shippingFeeAmount`, the adapter can change without forcing the use case to change.

Mapping `OrderNotFound` to HTTP 404 illustrates one case. Real systems need consistent handling for invalid inputs, authentication, authorization, data-source errors, and safe response formats.

### 5.6. Composition Root Wires Dependencies

```java
// demo/bootstrap/ShippingConfiguration.java
package demo.bootstrap;

import demo.adapter.jdbc.JdbcOrderReader;
import demo.application.OrderReader;
import demo.application.QuoteShippingUseCase;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ShippingConfiguration {
    @Bean
    public OrderReader orderReader(DataSource source) {
        return new JdbcOrderReader(source);
    }

    @Bean
    public QuoteShippingUseCase quoteShipping(OrderReader orders) {
        return new QuoteShippingUseCase(orders);
    }
}
```

The framework appears only in `adapter` and `bootstrap`. If manual DI replaces Spring, the composition root can still instantiate `new QuoteShippingUseCase(new JdbcOrderReader(source))`. **An IoC container does not automatically ensure clean boundaries**: the fact that application depends only on `OrderReader` is what enforces the Dependency Rule.

### 5.7. Tracing a Request from Outside In and Back Out

| Step | Data crossing | Who decides representation? | What must not bleed across |
| --- | --- | --- | --- |
| 1. HTTP receives `GET /orders/O-42/shipping-quote` | String path variable `O-42` | HTTP adapter | `HttpServletRequest` entering use case |
| 2. Controller calls use case | `QuoteShippingCommand("O-42")` | Application | HTTP status, headers, route metadata |
| 3. Use case calls port | `OrderReader.findById("O-42")` | Application | SQL, JDBC connection, ORM queries |
| 4. JDBC adapter returns data | `Order("O-42", 250000, INNER_CITY)` | Domain/application contract | `ResultSet`, column names, `CITY` code |
| 5. Domain calculates fee | 25,000 VND | Domain | JSON fields, framework |
| 6. Use case returns result | `ShippingQuote("O-42", 25000, 275000)` | Application | `ResponseEntity` |
| 7. Controller returns HTTP | `{"orderId":"O-42","feeVnd":25000,"totalVnd":275000}` | HTTP adapter/API contract | Entities and unpublished DB fields |

Numeric values in the table illustrate the stated rules. If an order is 500,000 VND or above, `shippingFeeVnd` must be 0 regardless of whether data came from JDBC or another adapter.

## 6. Choosing the Right Mapping Location: Anti-Corruption Layer at the Boundary

Mapping's job is to **translate technical language or another system's language into the language of your own model**. Suppose an external shipping service returns:

```json
{
  "shipment_ref": "S-991",
  "rate_in_minor_units": 25000,
  "region": "urban"
}
```

The internal use case only needs a fee and availability status:

```java
// demo/application/ShippingRate.java
package demo.application;

public record ShippingRate(long feeVnd, boolean available) {
    public ShippingRate {
        if (feeVnd < 0) {
            throw new IllegalArgumentException("Fee cannot be negative");
        }
    }
}
```

The **adapter/anti-corruption layer** converts `rate_in_minor_units` to `feeVnd` after verifying the currency is VND and confirming the provider's representation. Never assume every `minor_units` equals 1 VND: for some currencies, minor units are 1/100 of the main unit. If the provider alters schemas or region codes, the adapter absorbs the change while application imports no SDK types.

A good contract **does not pretend to understand untranslated information**. If application must verify that a quote stays valid for 15 minutes, express the expiration explicitly (e.g., `Instant validUntil`) rather than silently dropping the provider's field.

### 6.1. Who Owns Ports and DTOs?

Contracts should be defined around the **needs of the policy-holding side**:

```text
application/PaymentGateway:
    charge(ChargeRequest) -> ChargeResult

adapter/stripe/StripeGateway:
    accepts ChargeRequest
    converts to Stripe SDK request
    calls Stripe
    converts Stripe SDK response to ChargeResult
```

If `ChargeResult` returns `Stripe.PaymentIntent` directly, the abstraction already depends on the vendor. Naming it `PaymentGateway` cannot rescue the design; the use case still has to understand Stripe statuses, error codes, and object types. Define internally meaningful states (succeeded, declined, requires further action, indeterminate...) and place mapping in the adapter, preserving all semantics required for the application to decide safely.

## 7. Data Contract Properties That Must Be Controlled

A contract is more than a list of fields. When reviewing a DTO/port, check these properties:

| Property | Question to answer | Intentional representation |
| --- | --- | --- |
| **Units** | Is this VND, cents, percentage, or seconds? | Names like `amountVnd`, `Money` value object, documented units |
| **Time** | UTC or local time? Instant or business date? | `Instant` for a point in time; `LocalDate` for a business date |
| **Null/missing data** | Does absence mean unknown, not applicable, or default value? | Optional types or explicit states, clear convention |
| **Identity and access** | Who may access the record? Is the ID trustworthy if sent by client? | Separate authenticated principal, check authorization at trusted boundary |
| **Immutability** | Can the object be mutated unexpectedly after crossing the boundary? | Immutable DTOs, records, or defensive copies |
| **Errors** | How are not found, invalid, and temporarily unavailable distinguished? | Use-case-side result/error model, mapped at adapters |
| **Versioning** | When adding/changing fields, can older adapters keep working? | Versioning, semantically clear defaults, contract tests |
| **Ordering/size** | Does element order matter? Could there be millions of rows? | Pagination/cursor/streaming contract driven by use case needs |

### 7.1. Keep Validation Rules at the Right Level

**Transport validation:** checks valid JSON body, overly long strings, required fields, ID syntax, or payload limits. These checks normally belong in adapters.

**Application validation:** checks that the command carries sufficient data to run the use case, authorization, preconditions, and workflow state.

**Domain validation:** protects invariants such as `subtotalVnd >= 0`, credit limits, fee rules, or valid state transitions.

An adapter may reject data early to provide clear messages, yet it must not be the **sole line of defense** for a critical invariant. Batch jobs, tests, or other adapters must still be unable to construct invalid entities.

### 7.2. Do Not Share Objects with Hidden State Across Boundaries

An ORM entity may hold lazy-loading proxies. If a controller serializes that entity:

- Accessing a property can trigger unintended queries.
- Serialization can fail after the transaction/session closes.
- Bidirectional relationships can cause infinite loops or over-fetching.
- Internal fields such as staff IDs, admin notes, or sensitive data can accidentally appear in JSON.
- Client APIs become coupled to persistence model property names and associations.

Explicit output DTOs decide **exactly which fields are published** and nothing else. Still, DTOs do not solve authorization on their own; the system still needs authentication, authorization, and visibility checks.

### 7.3. Errors Are Also Data Crossing Boundaries

A use case should not return `ResponseEntity.notFound()`, nor should a controller inspect PostgreSQL error code `23505` to decide business logic.

Layered mapping example:

```text
Persistence:
  SQLException / constraint violation / timeout
       -> adapter interprets in context
Application:
  OrderNotFound | OrderReadUnavailable | Conflict
       -> use case decides handling or returns outcome
HTTP:
  404 | 503 | 409 + safe response body
CLI:
  user message + appropriate exit code
```

You cannot map every SQL unique constraint error to a business "order already exists" error without verifying the specific constraint and operation; error mapping requires context. **Indeterminate errors** (such as timeouts after sending a payment request) must be separated from definitive failures to avoid duplicate side effects on retries.

## 8. Antipatterns That Commonly Leak Implementation Details

### 8.1. Ports Returning Framework/ORM Types

```java
// Broken boundary: application imports Spring Data and persistence types.
interface OrderReader {
    org.springframework.data.domain.Page<OrderJpaEntity> findAll(
            org.springframework.data.domain.Pageable pageable);
}
```

When a use case genuinely needs pagination, describe the need with application-owned types like `OrderSearch(criteria, limit, cursor)` and `OrderSlice(items, nextCursor)`. The adapter maps those to repository pagination. Do not clone an entire ORM API into an "abstract interface," as inner layers still end up coupled to framework semantics.

### 8.2. Using Database Entities Directly as HTTP Responses

```java
// Antipattern: serializer can traverse every JPA entity relationship.
@GetMapping("/orders/{id}")
public OrderJpaEntity get(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
```

Even when this works, it locks the API contract to the persistence schema and risks data leaks. Use response DTOs defined in the HTTP adapter containing only intentionally published fields.

### 8.3. Passing Ambiguous Maps/Strings to "Avoid Dependencies"

```java
// No framework imports, yet the contract is hard to verify.
Map<String, Object> execute(Map<String, Object> request);
```

There is no compile-time contract for `orderId`, `feeVnd`, or currency units; every mistake turns into runtime casting errors. **Framework independence** is necessary, yet **sound semantics and type safety** remain essential. Truly dynamic extension fields may use maps, backed by consistent schema/validation.

### 8.4. Creating One "System-Wide DTO" Containing Everything

A `CustomerDto` shared across public APIs, domain models, storage, and message queues quickly accumulates unrelated fields, forcing every layer to change together. Contracts at each boundary serve distinct purposes. Repeating a couple of fields like `id` and `name` across two records is usually cheaper than forcing sides with different change lifecycles onto one object.

However, **do not copy blindly** between two records that share ownership and semantics. Split when needed to limit dependencies or control exposure; avoid redundant conversion layers that add no value.

## 9. When to Convert Data vs. Pass References?

Choose mapping based on **the independence of the boundary**:

- **HTTP → application boundary:** construct a use-case input model; the controller owns parsing and conversion.
- **SQL/ORM → domain boundary:** construct valid entities/value objects from rows/documents; avoid passing lazy/proxy entities into application.
- **Use case → HTTP/gRPC boundary:** convert response models into channel-specific API/view models.
- **Between two domain functions in the same bounded context:** share the same value objects or entities when semantics and responsibility match; do not copy merely to satisfy layer counts.
- **Between independent systems:** evaluate schemas, versions, data ownership, and compatibility; dedicated contracts prevent leaking internal models.

### 9.1. The Cost of Mapping

Mapping has costs: extra code, tests, object copying, and potential overhead on large payloads. For very large datasets, rather than loading everything into one list and copying multiple times, use **pagination or streaming** with a use-case-defined contract and safe resource management in the adapter.

What to avoid is passing an open `ResultSet` or ORM session into a use case merely to "avoid copying." That shifts resource lifecycle, error handling, and thread safety onto the policy layer. If true streaming is required, explicitly design lifecycle, backpressure, cancellation, and resource bounds in an appropriate contract.

### 9.2. Bounded Contexts and Distributed Integration

If an "order" in sales differs from an "order" in accounting, do not share the exact same entity solely because the name matches. An integration adapter can translate concepts into the receiving context's model (*anti-corruption layer*). This becomes even more critical when teams release independently.

Do not turn internal use-case contracts into public event contracts unnecessarily. Message brokers, schema registries, event versioning, and backward compatibility serve different purposes than in-process boundaries.

## 10. Testing to Prevent Leakage of Implementation Details

### 10.1. Unit Testing Use Cases with Fake Ports

For the shipping fee example, tests run without Spring or PostgreSQL:

```java
// demo/application/QuoteShippingUseCaseTest.java — JUnit 5
package demo.application;

import demo.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteShippingUseCaseTest {
    @Test
    void quotesShippingUsingOnlyApplicationAndDomainTypes() {
        OrderReader fake = id -> Optional.of(
                new Order("O-42", 250_000L, Order.Zone.INNER_CITY));
        var useCase = new QuoteShippingUseCase(fake);

        ShippingQuote actual =
                useCase.execute(new QuoteShippingCommand("O-42"));

        assertEquals("O-42", actual.orderId());
        assertEquals(25_000L, actual.shippingFeeVnd());
        assertEquals(275_000L, actual.totalVnd());
    }

    @Test
    void reportsMissingOrderWithoutHttpOrSqlException() {
        OrderReader fake = id -> Optional.empty();
        var useCase = new QuoteShippingUseCase(fake);

        assertThrows(QuoteShippingUseCase.OrderNotFound.class,
                () -> useCase.execute(new QuoteShippingCommand("missing")));
    }
}
```

Beyond the cases above, test orders hitting the 500,000 VND threshold, outer-city orders, blank inputs, and invalid data. These tests verify use case/domain behavior; they do not verify JDBC or serialization.

### 10.2. Integration Tests for Mappers and API Contracts

At the adapter level, verify:

- **JDBC mapping:** `CITY`/`OUTSIDE` map accurately to `Order.Zone`; NULLs, invalid codes, and connection errors are handled; SQL queries the right record.
- **HTTP contract:** `GET /orders/O-42/shipping-quote` returns `feeVnd` and `totalVnd` accurately; "not found" maps to HTTP 404; response exposes no JDBC details.
- **Composition root:** beans/objects wire into the right ports; no missing dependencies or circular initialization.
- **Provider adapters:** new SDK DTOs/responses convert accurately, especially currency units, unfamiliar statuses, and unknown errors.

Contract tests are particularly valuable when client/server or provider/adapter deploy independently. Tests use representative payloads and agreed schemas rather than merely asserting that a mapper called its own helper.

### 10.3. Verifying Architecture via Import Rules

Enforce checks in build scripts, linters, or ArchUnit to catch reverse dependencies:

```text
domain       -> must not import application, web, jdbc, frameworks, external SDKs
application  -> may import domain; must not import web, jdbc, Spring MVC, ORM
adapter      -> may import application/domain and specialized libraries
bootstrap    -> may import adapter/application/framework to wire dependencies
```

Example ArchUnit rule in a project using package `demo`:

```java
// Architecture check; requires ArchUnit dependency in test configuration.
import com.tngtech.archunit.core.importer.ClassFileImporter;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

var classes = new ClassFileImporter().importPackages("demo");

noClasses().that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..adapter..", "..bootstrap..")
        .check(classes);
```

This rule checks only part of dependency direction. Supplement it by checking `domain` does not depend on `application` or frameworks, and inspect **types appearing in public port signatures**. A project might import nothing from package `adapter` yet still depend on `org.springframework.data.domain.Page`—which is also a boundary violation.

## 11. Checklist for Reviewing Boundary Contracts

Before approving an interface/DTO at a boundary, check:

1. **Who owns it?** Must the use case know types defined by controllers/ORMs/SDKs?
2. **Are field names business vocabulary?** Are any fields merely SQL column names or HTTP details?
3. **Are units and semantics clear?** Are money, timestamps, quantities, missing values, and rounding defined?
4. **Has unnecessary data been stripped?** Do DTOs contain passwords, internal notes, proxies, sessions, or vendor-internal state?
5. **Are errors categorized on the right side?** Is the use case forced to know HTTP statuses or driver error codes?
6. **If the adapter changes, must policy code change?** Imagine swapping JDBC for an HTTP API and see which imports would change.
7. **Are there appropriate tests?** Unit tests using fake ports, integration tests checking mapping, contract tests guarding public protocols.

This checklist targets **a specific boundary**; it does not demand every object pass through multiple conversion layers. Good boundary documentation records *semantics and ownership* so future adapter authors never have to guess.

## 12. Practice Exercises

### Exercise A: Spotting Leaked Data

An `ApproveRefund` use case has the signature:

```java
ResponseEntity<RefundJpaEntity> execute(
        HttpServletRequest request,
        StripeRefund stripeRefund);
```

**Task:** List at least three wrong-way dependencies, then propose suitable input models, output models, and ports.

*Hint:* Application can accept `ApproveRefundCommand(refundId, approvedBy)` with authenticated identity; return `RefundApprovalResult`; require an application-defined `RefundRepository` and `PaymentRefundGateway`. The HTTP adapter, JPA adapter, and Stripe adapter handle mapping to their respective types. Core refund policy belongs in domain.

### Exercise B: Designing Mapping from a Provider

A provider returns `amount_cents = 2500`, `currency = "USD"`, `status = "pending_review"`. The team wants `PaymentResult(amountVnd, success)`.

**Task:** Point out what cannot be converted safely under the current definition and propose a new contract.

*Hint:* You must not convert 2,500 USD cents to VND without an exchange-rate rule and effective timestamp. `pending_review` means neither success nor failure. A contract with `Money(amountMinor, currency)` and a multi-value status expresses reality more accurately; currency conversion/pricing policies must be defined separately if needed.

### Exercise C: Verifying Modifiability

The team replaces JDBC/PostgreSQL with an order-reading API in a partner system. The API returns `total_before_tax` and `region = "M"` or `"S"`.

**Task:** Identify where edits are needed and list business questions to ask before mapping the new data to `Order`.

*Hint:* Add/replace an `OrderReader` adapter and write mapping tests. Verify whether `total_before_tax` means the same as `subtotalVnd`, which zones `M`/`S` correspond to, and whether the API provides acceptable data freshness. If semantics differ, **do not force-map to fit the old type**—update the contract and policies accordingly.

## 13. Key Takeaways

**Architectural boundaries are protected by both source-code dependency direction and data contracts.** A nicely named interface is still flawed if its parameters or return types carry HTTP requests, ORM entities, SQL rows, or SDK responses into policy code.

Use cases and domain should work with **business-meaningful data, explicit types, and stable ownership**. Adapters translate transport, persistence, and provider models; the composition root wires implementations. Unit tests, integration tests, contract tests, and import checks ensure that when UIs, databases, or frameworks change, unrelated business policies remain intact.
