# Choosing Primitives, Records, and Simple Data Structures for Contracts

## 1. Design problem: boundary data must be simple without being ambiguous

A ticketing application needs to accept a quote request, retrieve event details, compute the total amount, and return the result to a website. When designing the use case contract, we can choose one of the following options:

```java
// Option A: multiple primitive parameters.
long quote(String eventId, int ticketCount);

// Option B: a record expressing a named request.
TicketQuoteResult quote(QuoteTicketsCommand command);

// Option C: an open-ended structure whose semantics are hard to control.
Map<String, Object> quote(Map<String, Object> data);
```

All three can move data from one place to another. However, they differ in **expressiveness**, **compile-time type checking**, **stability as the contract evolves**, and **limiting dependencies between layers**.

In **Clean Architecture**, data crossing a boundary must not pull HTTP, database, ORM, or framework details into business policy. That **does not mean every piece of data needs an interface or a complex class**. Sometimes `int` is enough. When data has several related fields, a `record` or a simple, typed, immutable structure makes the contract clearer. When a value carries its own business rules, a **Value Object** may be more appropriate than a plain DTO.

This lesson belongs to the **DTOs and Boundary Data** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. Following the module's objective, learners apply the Dependency Rule to separate policy from UI, databases, and frameworks; design entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system is easy to refactor as it evolves.

**Learning outcomes:** After this lesson, you will be able to choose when to use primitives, Java `record`s, or other data structures; identify who owns a DTO; know when to promote a primitive into a Value Object; design request/response models that do not leak infrastructure; and manage validation, missing data, immutability, and contract versioning.

## 2. What are DTOs and “boundary data”?

A **DTO** (*Data Transfer Object*) is an object or structure used to **carry data across a boundary**, typically without business workflows or I/O operations. A DTO is not automatically an entity, value object, ORM entity, or public API schema; it may be a simple `record` in the application layer or a dedicated JSON request type in a web adapter.

**Boundary data** consists of values passed where two components with **different responsibilities, lifecycles, or reasons to change** interact, such as:

1. **HTTP adapter → input port:** data from a URL/JSON payload is translated into a use-case command/request model.
2. **Use case → domain:** values with business semantics are used to make decisions and enforce invariants.
3. **Use case ↔ output/gateway port:** data is requested from persistence or a third-party provider via a policy-defined contract.
4. **Use case → presenter/output adapter:** an action's outcome is translated into JSON, HTML, CLI output, or a gRPC message.
5. **Persistence adapter → domain:** SQL rows, ORM projections, or database documents are mapped into internal data models.

### 2.1. “Simple” means simple in dependencies, not lacking semantics

Example of an application response model:

```java
// Application-owned type; requires no HTTP or ORM libraries.
public record TicketQuoteResult(
        String eventId,
        int ticketCount,
        long totalVnd) {}
```

This is a **simple data structure** because each field has a clear purpose and concrete type, and it holds no connection, request object, persistence session, or framework callback. It needs no custom getters, complex inheritance, or database access to exist.

By contrast, `Map<String, Object>` looks “simple” because it uses a single general type, yet it pushes field-name lookups, type casting, and missing-data detection to runtime. **Fewer lines of declaration do not mean a contract is simpler to maintain.**

### 2.2. Contracts must have an owner

| Data | Contract owner | Should contain | Must not carry into inner layers |
| --- | --- | --- | --- |
| HTTP request/response DTO | Web adapter/API contract | JSON field names, string formats, public layout | `HttpServletRequest`, `ResponseEntity` inside use cases |
| Input command/query | Application/use case | Parameters of an application action | Framework annotations, JSON parsers |
| Use-case result/response | Application/use case | Meaningful application outcome | SQL rows, ORM entities, HTTP status codes |
| Domain entity/Value Object | Domain | Invariants, behaviors, and business concepts | Serialization, database drivers, UI state |
| Persistence row/projection | Persistence adapter | Columns, keys, storage-specific codes | Never returned raw to input/output ports |
| SDK/provider DTO | External-service adapter | Third-party fields and enums | Never force use cases to import SDK types |

**Ownership** does not mean every layer must create an identical copy of the fields. Create a separate type when you need to protect an independent axis of change, safeguard data security, or express distinct semantics. If two components live in the same policy module and share the exact same concept, they can share an appropriate Value Object or record without mechanical copying.

## 3. How to choose: primitive, record, or another data structure?

### 3.1. Quick decision table

| Situation | Usually reasonable choice | Why |
| --- | --- | --- |
| A single value with unambiguous meaning in context | `int`, `boolean`, `String`, `Instant` | No wrapper object needed if there is no ambiguity |
| Multiple values together forming **one request or result** | Java `record` / immutable DTO | Named, explicit fields, and type-safe |
| A value with **domain invariants or operations** | Value Object (can be a record) | Protects semantics instead of arbitrary primitives |
| Data needs immutability but contains collections | Record/class with defensive copying | Prevents callers from mutating data after creation |
| Very large structure, custom construction rules, or specialized API | Immutable class with factory/builder | Flexible for complex construction and invariants |
| Truly dynamic data whose property names are unknown upfront | `Map<String, String>` / schema-backed structure | Fits extensible metadata with strict limits and validation |
| Query returning an item list and cursor | `List<Item>` + page/cursor record | Explicitly expresses pagination semantics |
| Contract depends on `Pageable`/`ResultSet`/`ResponseEntity` | **Redesign** into a policy-owned type | Isolates framework/database details |

There is no single universally best choice. Ask in order:

1. Does this data belong to the **business language** or a **technical protocol**?
2. Could it suffer from **unit confusion, ID-type mix-ups, or semantic ambiguity**?
3. Do these fields share a lifecycle and travel together as **a single message**?
4. Does it need **immutability, validation, or operations** that primitives cannot enforce on their own?
5. If HTTP or the database renames a field, should policy code be forced to change too?
6. Is a new interface/class genuinely needed, or would it just add meaningless mapping?

### 3.2. Decision flowchart

```mermaid
flowchart TD
    A["Value needs to cross a boundary"] --> B{"Has domain invariants or distinct semantics?"}
    B -->|Yes| C["Value Object or suitable domain type"]
    B -->|No| D{"Single simple value with clear meaning?"}
    D -->|Yes| E["Primitive / standard value type"]
    D -->|No| F{"Fixed set of fields with known schema?"}
    F -->|Yes| G["Record / immutable DTO"]
    F -->|No| H["Open structure with schema and validation"]
    C --> I["Map at adapter, test semantics"]
    E --> I
    G --> I
    H --> I
```

This workflow is a **guideline**, not a file-generation algorithm. A `record Money` is a Value Object, whereas a `record QuoteTicketsCommand` is an application DTO. `record` describes the **representation form**, while DTO/Value Object describes **responsibility and semantics**.

## 4. When primitives are the right choice

Primitives like `int`, `long`, `boolean` and standard value types like `String`, `Instant` are great choices when **meaning is unambiguous and risk of confusion is low**.

```java
// Parameters have clear meaning within a small context.
boolean hasEnoughSeats(int requested, int available) {
    return requested > 0 && requested <= available;
}
```

Inside a clearly named domain method, there is no need to invent `RequestedSeats` and `AvailableSeats` for every argument. Conversely, when multiple `String` parameters appear side by side:

```java
// Easy to accidentally swap order; Java still compiles.
void transfer(String fromAccountId, String toAccountId, long amount);

transfer(toAccountId, fromAccountId, amount); // Consequences can be severe.
```

Consider an `AccountId` Value Object and a command record with named fields. If both source and destination share the type `AccountId`, a record **clarifies field positions** though it cannot prevent swapping two values of the same type; distinct role types, named factories, or policy tests may still be helpful.

### 4.1. Be especially careful with money and time

- `long amount` lacks a unit: is it VND, cents, or major units?
- `double price` can introduce decimal representation errors when exact monetary math is required.
- `long timestamp` lacks both unit and epoch convention.
- `String date` does not state whether it is a business date, local time, or a UTC instant.

If the application only supports **whole VND**, `long amountVnd` can be a sufficiently clear contract. If handling multiple currencies, use `Money(amountMinor, currency)` or an equivalent Value Object. When an absolute point in time is needed, `Instant` is usually better than an arbitrary `String`; for a birth date or accounting date, `LocalDate` carries different semantics than `Instant`.

### 4.2. The “primitive obsession” rule

**Primitive obsession** is using basic types for a concept that requires **validity rules or dedicated behavior**, causing checks to be duplicated across many places. Warning signs include:

- Five use cases each checking `amount >= 0` or converting currency units manually.
- `orderId`, `customerId`, and `paymentId` are all `String` and frequently passed in the wrong slot.
- Every adapter parses dates/times using its own custom format.
- Business status codes passed around as arbitrary strings like `"PENDING"`, `"PAID"`, and `"OK"`.

**Do not cure primitive obsession by creating a wrapper class for every variable.** Introduce a Value Object only when it adds real value: preventing type mix-ups, centralizing invariants, or placing behavior back into the domain.

## 5. Java records: well-suited for messages with an explicit schema

Java `record` (stabilized in Java 16; examples use Java 17+) provides a concise way to declare a data carrier with **fixed components**.

```java
// example/application/QuoteTicketsCommand.java
package example.application;

public record QuoteTicketsCommand(String eventId, int quantity) {
    public QuoteTicketsCommand {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing event ID");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Ticket quantity must be positive");
        }
        eventId = eventId.strip();
    }
}
```

A record automatically generates accessors `eventId()`, `quantity()`, `equals`, `hashCode`, and `toString`, along with a canonical constructor. The compact constructor lets you validate and normalize data **before the record's state is assigned**.

### 5.1. What records provide and what they do not

| Property | What a record gives you | Caveats to watch |
| --- | --- | --- |
| Immutability | Component fields are `private final`, no default setters | **Shallow immutability**; a `List`/array can still be mutated via reference |
| Value equality | `equals`/`hashCode` derived from all components | Ideal for DTOs/VOs; does not automatically fit entity identity semantics |
| Conciseness | Minimal boilerplate, named accessors | Unsuitable for arbitrary class hierarchies or mutable-state objects |
| Validation | Compact constructor for simple checks | Does not automatically separate HTTP/application/domain validation |
| Boundary communication | Explicit field names and types | Renaming/adding fields impacts API/constructors/adapters |
| Logging | Auto-generated `toString` | Can leak PII/tokens if the whole object is logged |

### 5.2. A record does not mean “safe to share everywhere”

```java
// Anti-example: the record holds a mutable external List reference.
public record CartDraft(java.util.List<String> skuList) {}

var list = new java.util.ArrayList<String>();
list.add("SKU-1");
var draft = new CartDraft(list);
list.clear(); // draft.skuList() is mutated as well.
```

The fix is to make a **defensive copy** and reject invalid entries:

```java
// example/application/CartDraft.java
package example.application;

import java.util.List;
import java.util.Objects;

public record CartDraft(List<String> skuList) {
    public CartDraft {
        Objects.requireNonNull(skuList, "skuList");
        if (skuList.stream().anyMatch(
                sku -> sku == null || sku.isBlank())) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        skuList = List.copyOf(skuList);
    }
}
```

`List.copyOf` produces an unmodifiable collection and rejects `null` elements. It **does not deep-copy** mutable objects inside the list. For `List<MutableAddress>`, use immutable elements or copy each element individually.

### 5.3. Do not use a record for an entity just to save lines of code

An entity with identity, lifecycle, and state-transition behavior usually requires different encapsulation than a data record. `Order` might need `confirm()` and reject edits once confirmed. Using a record for a stateful entity is possible only with careful attention to semantics and state transitions; a record **does not protect business workflows on its own**.

A **domain Value Object** such as `Money` fits a record well because value-based equality and immutability match its semantics. An **application DTO** such as `QuoteTicketsCommand` can also be a record, though it should not run SQL queries or core business calculations merely because its constructor supports validation.

## 6. When a simple data structure is not a record

### 6.1. Immutable classes

An immutable class remains appropriate when you need named factories, multiple construction paths, complex validation, or hidden fields:

```java
// Example of a value with its own API; a record is not mandatory.
public final class PageCursor {
    private final String encoded;

    private PageCursor(String encoded) {
        if (encoded == null || encoded.isBlank()) {
            throw new IllegalArgumentException("Invalid cursor");
        }
        this.encoded = encoded;
    }

    public static PageCursor fromEncoded(String raw) {
        return new PageCursor(raw);
    }

    public String encoded() {
        return encoded;
    }
}
```

This class demonstrates a private constructor and static factory. It **does not yet validate the cursor's internal syntax**, since cursor formats are system-specific; do not assume a non-blank check alone secures a pagination cursor. Do not let this object decode or query the database itself if that falls outside its responsibility.

### 6.2. Standard collections and wrapper records

`List<T>` is a sensible simple structure for an ordered list. However, a paginated result needs extra metadata:

```java
// example/application/PageSlice.java
package example.application;

import java.util.List;
import java.util.Objects;

public record PageSlice<T>(List<T> items, String nextCursor) {
    public PageSlice {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
        if (nextCursor != null && nextCursor.isBlank()) {
            throw new IllegalArgumentException("Invalid cursor");
        }
    }
}
```

This contract makes clear that `nextCursor == null` means **there is no next page**. Avoid mixing `null`, empty strings, and sentinel cursors without documentation. For public APIs, null/omitted conventions and serialization rules must remain consistent.

Some frameworks provide their own `Pageable`, `Page`, or `Slice`, yet use cases do not have to import them. Adapters translate those into an application-owned `PageSlice`. The contract must also specify **deterministic ordering**, maximum page size, and how cursors behave when underlying data changes.

### 6.3. Maps for dynamic metadata, not as a substitute for schema-backed DTOs

`Map<String, String> metadata` makes sense when the system accepts **extensible attributes whose keys are unknown upfront**. Still, you must constrain allowed keys, lengths, total size, value types, and security policy.

```java
// Use only when data is genuinely extensible metadata.
public record ImportAttachment(
        String filename, java.util.Map<String, String> labels) {
    public ImportAttachment {
        if (filename == null || filename.isBlank()) {
            throw new IllegalArgumentException("Missing filename");
        }
        labels = java.util.Map.copyOf(
                java.util.Objects.requireNonNull(labels, "labels"));
    }
}
```

For business workflows with known fields like `orderId`, `quantity`, and `currency`, passing `Map<String, Object>` instead of a DTO merely shifts field-name typos and type casts from the compiler to runtime. Use dynamic structures only when **the contract is genuinely dynamic and backed by schema/validation**.

## 7. DTO ownership under the Dependency Rule

### 7.1. Keep infrastructure types out of inner-layer contracts

A common mistake is placing an interface in the application layer whose signature uses JPA or Spring types:

```java
// Wrong: the interface lives in application, yet its signature leaks details.
public interface EventReader {
    org.springframework.data.domain.Page<EventJpaEntity> search(
            org.springframework.data.domain.Pageable pageable);
}
```

The use case gets locked to `Pageable`, `Page`, and `EventJpaEntity`. Inspect **the entire method signature**, not just the package containing the interface.

### 7.2. Which way does data cross boundaries?

```mermaid
flowchart TB
    subgraph Outer["Adapter / Framework / Driver"]
       HTTP["HTTP Controller: transport DTO"]
       DB["JDBC Reader: SQL rows"]
       ROOT["Composition Root"]
    end
    subgraph App["Application / Use Case"]
       COMMAND["QuoteTicketsCommand (record)"]
       USECASE["QuoteTickets"]
       PORT["EventPricingReader (port)"]
       RESULT["QuoteTicketsResult (record)"]
    end
    subgraph Domain["Domain"]
       PRICING["EventPricing / quoting policy"]
    end
    HTTP --> COMMAND
    COMMAND --> USECASE
    USECASE --> PORT
    DB -.->|"implements"| PORT
    DB -->|"mapping"| PRICING
    USECASE --> PRICING
    USECASE --> RESULT
    HTTP -->|"mapping output"| RESULT
    ROOT --> USECASE
    ROOT --> DB
```

**Source-code import direction:** web/JDBC adapters may import application/domain; application may import domain; domain never imports application, controllers, ORMs, or SQL drivers. Data flows in both directions at runtime, while **structural dependencies still point inward toward policy**.

An HTTP adapter typically constructs the command from URL/JSON and builds the HTTP response from the result. There is no need to create an `IQuoteTicketsCommand` interface for a data-carrying record.

## 8. End-to-end example: event ticket quoting contract

Business assumptions:

- An event has an ID, unit price in **whole VND**, available seats, and a per-quote ticket limit.
- Requested ticket quantity must be **positive**, not exceed the per-order limit, and not exceed available seats.
- Total price is **unit price multiplied by ticket count**, computed accurately with overflow detection.
- The use case fetches pricing info via an output port and returns the result; the HTTP adapter decides the route and JSON field names.
- This is only a **quote**, not a seat reservation; seat counts can change after the quote is returned. A real booking system must re-verify at purchase time and manage concurrency.

The examples use Java 17, each code block corresponding to a logical file; domain/application have zero dependencies on Spring or JDBC.

### 8.1. Domain: pricing and limits are business rules

```java
// example/domain/EventPricing.java
package example.domain;

public record EventPricing(
        String eventId,
        long unitPriceVnd,
        int seatsAvailable,
        int maxTicketsPerOrder) {

    public EventPricing {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Invalid event ID");
        }
        if (unitPriceVnd < 0 || seatsAvailable < 0
                || maxTicketsPerOrder <= 0) {
            throw new IllegalArgumentException("Invalid event data");
        }
    }

    public long quoteTotalVnd(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Ticket quantity must be positive");
        }
        if (quantity > maxTicketsPerOrder) {
            throw new QuoteNotPossible("Exceeds per-order limit");
        }
        if (quantity > seatsAvailable) {
            throw new QuoteNotPossible("Not enough seats available");
        }
        return Math.multiplyExact(unitPriceVnd, quantity);
    }

    public static final class QuoteNotPossible extends RuntimeException {
        public QuoteNotPossible(String message) {
            super(message);
        }
    }
}
```

`EventPricing` is an **immutable snapshot of price and availability** used for calculation. In a production system, an event might be an entity with richer identity and state; here the snapshot encapsulates enough domain rules to demonstrate boundary type selection.

Domain knows nothing about SQL schemas, HTTP JSON, or `ResponseEntity`. Seat status from the database arrives as domain data after adapter mapping.

### 8.2. Application: command record, result record, and reader port

```java
// example/application/QuoteTicketsCommand.java
package example.application;

public record QuoteTicketsCommand(String eventId, int quantity) {
    public QuoteTicketsCommand {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing event ID");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Ticket quantity must be positive");
        }
        eventId = eventId.strip();
    }
}
```

```java
// example/application/QuoteTicketsResult.java
package example.application;

public record QuoteTicketsResult(
        String eventId, int quantity, long totalVnd) {}
```

```java
// example/application/EventPricingReader.java
package example.application;

import example.domain.EventPricing;
import java.util.Optional;

@FunctionalInterface
public interface EventPricingReader {
    Optional<EventPricing> findById(String eventId);
}
```

`QuoteTicketsCommand` groups parameters that travel together, so a named record is clearer than two floating primitives. `QuoteTicketsResult` holds **exactly the data the use case chooses to publish**, with no database connection, serializer object, or SQL column names. `EventPricingReader` uses a domain type and Java core's `Optional`; when an event is not found, it returns `Optional.empty()`, **never** using empty to mask a connection failure.

Repeating `quantity > 0` in both the command and domain **serves distinct purposes**: the command rejects invalid use-case input early, while the domain still guards the calculation if invoked from another flow. Checks do not have to be identical in every application.

### 8.3. Use case: coordinates without knowing technology

```java
// example/application/QuoteTickets.java
package example.application;

import example.domain.EventPricing;
import java.util.Objects;

public final class QuoteTickets {
    private final EventPricingReader events;

    public QuoteTickets(EventPricingReader events) {
        this.events = Objects.requireNonNull(events, "events");
    }

    public QuoteTicketsResult execute(QuoteTicketsCommand command) {
        Objects.requireNonNull(command, "command");
        EventPricing pricing = events.findById(command.eventId())
                .orElseThrow(() -> new EventNotFound(command.eventId()));
        long total = pricing.quoteTotalVnd(command.quantity());
        return new QuoteTicketsResult(
                pricing.eventId(), command.quantity(), total);
    }

    public static final class EventNotFound extends RuntimeException {
        public EventNotFound(String eventId) {
            super("Event not found: " + eventId);
        }
    }
}
```

`EventNotFound` is a meaningful use-case situation; the HTTP adapter may map it to 404, while a CLI prints a different message. Domain's `QuoteNotPossible` expresses inability to quote the requested count; translating it to HTTP 409 or another response belongs to the API adapter.

In systems that prefer typed error handling over exceptions, you can use an application **result type**, such as a sealed interface with `Success`, `NotFound`, and `Unavailable` records. That is a contract design choice, not mandatory for every use case; what matters is keeping `SQLException`, `HttpStatus`, and vendor error types out of use-case logic.

### 8.4. Persistence adapter: SQL rows are not use-case types

```java
// example/adapter/jdbc/JdbcEventPricingReader.java
package example.adapter.jdbc;

import example.application.EventPricingReader;
import example.domain.EventPricing;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcEventPricingReader implements EventPricingReader {
    private final DataSource source;

    public JdbcEventPricingReader(DataSource source) {
        this.source = source;
    }

    @Override
    public Optional<EventPricing> findById(String eventId) {
        String sql = """
                SELECT id, unit_price_vnd, available_seats, max_per_order
                FROM events
                WHERE id = ?
                """;
        try (var connection = source.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, eventId);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) return Optional.empty();

                long price = rows.getLong("unit_price_vnd");
                if (rows.wasNull()) {
                    throw new IllegalStateException("Unit price is NULL");
                }
                int available = rows.getInt("available_seats");
                if (rows.wasNull()) {
                    throw new IllegalStateException("Available seats is NULL");
                }
                int maxPerOrder = rows.getInt("max_per_order");
                if (rows.wasNull()) {
                    throw new IllegalStateException("Max per order is NULL");
                }
                return Optional.of(new EventPricing(
                        rows.getString("id"), price,
                        available, maxPerOrder));
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Failed to read ticket pricing", ex);
        }
    }
}
```

The adapter knows tables, columns, JDBC, and how to handle `NULL`. The use case receives only `EventPricing`. If the schema renames columns or JDBC is replaced with REST/gRPC, the mapping implementation can change **without editing the total-calculation policy**, as long as contract semantics remain compatible.

The sample throws `IllegalStateException` to illustrate a technical error. If the use case needs to distinguish timeouts, corrupt data, and unavailable sources, define application-owned error types or result models and have the adapter map to them; never force the use case to catch `SQLException`.

### 8.5. Web adapter: transport DTOs can differ from application records

```java
// example/adapter/web/TicketQuoteController.java
package example.adapter.web;

import example.application.QuoteTickets;
import example.application.QuoteTicketsCommand;
import example.application.QuoteTicketsResult;
import example.domain.EventPricing;
import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/events")
public final class TicketQuoteController {
    private final QuoteTickets useCase;

    public TicketQuoteController(QuoteTickets useCase) {
        this.useCase = Objects.requireNonNull(useCase, "useCase");
    }

    public record TicketQuoteHttpRequest(int quantity) {}
    public record TicketQuoteHttpResponse(
            String eventId, int tickets, long totalMinor, String currency) {}
    public record ErrorHttpResponse(String code) {}

    @PostMapping("/{id}/ticket-quotes")
    public TicketQuoteHttpResponse quote(
            @PathVariable("id") String id,
            @RequestBody TicketQuoteHttpRequest body) {
        Objects.requireNonNull(body, "body");
        QuoteTicketsResult result = useCase.execute(
                new QuoteTicketsCommand(id, body.quantity()));
        return new TicketQuoteHttpResponse(
                result.eventId(), result.quantity(),
                result.totalVnd(), "VND");
    }

    @ExceptionHandler(QuoteTickets.EventNotFound.class)
    public ResponseEntity<ErrorHttpResponse> notFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorHttpResponse("EVENT_NOT_FOUND"));
    }

    @ExceptionHandler(EventPricing.QuoteNotPossible.class)
    public ResponseEntity<ErrorHttpResponse> unavailable() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ErrorHttpResponse("QUOTE_NOT_POSSIBLE"));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ErrorHttpResponse> invalidRequest() {
        return ResponseEntity.badRequest()
                .body(new ErrorHttpResponse("INVALID_REQUEST"));
    }
}
```

The controller has its own DTOs: `TicketQuoteHttpRequest` holds JSON fields; `TicketQuoteHttpResponse` uses `tickets`, `totalMinor`, and `currency` per the API schema. The use case knows only `QuoteTicketsCommand` and `QuoteTicketsResult`. Naming the API field `totalMinor` **does not force** the application to rename `totalVnd`.

**Scope of the example:** the HTTP adapter assumes the backend only supports whole VND, so `totalMinor` corresponds to whole VND. If USD in cents is introduced later, redesign the Money domain model and monetary contract; never change the `currency` value while keeping VND unit math.

The error mapping above is for an illustrative API; production systems need consistent error contracts, handling for mistyped payloads, authentication/authorization, rate limits, and protection against internal information leaks. `@RequestBody` deserialization can fail before entering the method, so HTTP-layer exception handlers are needed for serialization errors.

### 8.6. Composition root wiring the use case and adapters

```java
// example/bootstrap/TicketQuoteConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcEventPricingReader;
import example.application.EventPricingReader;
import example.application.QuoteTickets;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TicketQuoteConfiguration {
    @Bean
    public EventPricingReader eventPricingReader(DataSource source) {
        return new JdbcEventPricingReader(source);
    }

    @Bean
    public QuoteTickets quoteTickets(EventPricingReader events) {
        return new QuoteTickets(events);
    }
}
```

The composition root is permitted to know Spring, the JDBC adapter, and the use case because its job is **wiring concrete details into abstractions**. `QuoteTickets` does not instantiate `JdbcEventPricingReader` itself and does not need a DI container to compile or be tested. Manual DI works equally well as long as source-code dependency direction is preserved.

### 8.7. Tracing data across the boundaries

| Step | Data type | Meaning | Owner |
| --- | --- | --- | --- |
| HTTP receives `{"quantity":2}` with path `EV-01` | `TicketQuoteHttpRequest` + `String id` | Protocol, JSON field names, and URL | HTTP adapter |
| Invoke use case | `QuoteTicketsCommand("EV-01", 2)` | Intent to quote two tickets | Application |
| Use case reads price | `EventPricingReader.findById("EV-01")` | Need for pricing and seats | Application port |
| Adapter queries SQL | `unit_price_vnd=100000`, `available_seats=20`, `max_per_order=4` | Storage representation | JDBC adapter |
| Map into domain | `EventPricing("EV-01", 100000, 20, 4)` | Valid snapshot for calculation | Domain |
| Use case returns result | `QuoteTicketsResult("EV-01", 2, 200000)` | Total price per application rules | Application |
| Controller returns JSON | `{"eventId":"EV-01","tickets":2,"totalMinor":200000,"currency":"VND"}` | Public API contract | HTTP adapter |

The system quotes from a snapshot. Between quoting and purchasing, seat counts may change; **an immutable record is not a transaction lock**. When booking, re-check inventory and use transactions/locking/constraints or an appropriate consistency mechanism.

## 9. Validation at three levels: syntax, use case, and domain invariants

A good data contract makes clear **which side has authority to enforce each rule**:

| Level | Question | Example |
| --- | --- | --- |
| Transport/input adapter | Is the payload readable, properly formatted, sized, and within protocol limits? | JSON has integer `quantity`, path has a string, payload size within limit |
| Application request model/use case | Does the command have sufficient valid data to execute the action? | Non-blank `eventId`, positive `quantity`, user authorized to view price |
| Domain entity/VO/policy | Do state and calculations satisfy business policy? | Does not exceed max tickets, does not exceed remaining seats, non-negative money |

You do not need to duplicate every condition identically across all three layers. However, **the controller rejecting negative ticket counts does not replace the domain guarding its calculation** if a batch job or another use case calls the domain directly.

### 9.1. Nulls, absent fields, and default values

This is one of the most dangerous sources of contract drift:

- Does `quantity = 0` mean buying zero tickets, or did a parser apply a default for an omitted field?
- Does `couponCode = null` mean no coupon used, or not yet entered by the user?
- Does `discountVnd = 0` mean calculated as zero, or not yet calculated?
- Does `nextCursor = null` mean end of results, or a failed query?

**Distinguish states that carry business meaning.** When three states exist—“omitted,” “explicitly empty/null,” and “provided value”—design types/serialization or explicit state representations accordingly; never merge them if behavior differs.

`Optional<T>` works well for **absent return values** from a port, such as `Optional<EventPricing>` when an event is missing. Putting `Optional` fields inside every HTTP DTO can complicate serialization/deserialization libraries and does not by itself separate “absent” from “null”; choose framework-appropriate conventions at the **adapter** while keeping a uniform model inside the use case.

### 9.2. Shallow immutability, collections, and sensitive data

A `record` containing `List<MutableUserProfile>` can be mutated externally even though its field is `final`. Consider immutable elements, defensive copies, or passing only a minimal projection.

Records auto-generate `toString` with all components; if those include addresses, access tokens, or account numbers, logging the object directly can leak data. **DTOs do not automatically provide security**—you still need access control, field allowlisting, and log redaction.

## 10. Contracts evolve over time: do not treat records as eternal schemas

Records shorten code, yet **do not automatically guarantee version compatibility**:

- Adding a component to a record constructor can break existing `new` call sites from compiling.
- Renaming a component changes its Java accessor and, depending on the framework, its serialized JSON field name.
- Changing `long amountVnd` to `BigDecimal` or `Money` impacts mappings and caller contracts.
- Sharing one DTO across web, database, and event queues causes minor edits to ripple across multiple systems.

### 10.1. Distinguishing three kinds of compatibility

| Scope | What needs control | Example |
| --- | --- | --- |
| **Java source compatibility** | Constructors, accessors, and types used by callers | Adding a record field requires updating callers |
| **Wire/API compatibility** | JSON names, enums, money/date formats, required fields | Old API clients fail to understand new fields or misread units |
| **Storage/data compatibility** | Database schemas, legacy records, migrations | Column `unit_price_vnd` split into amount/currency |

For internal Java contracts inside a single repository, updating a record and all callers in one commit is often completely acceptable. For public APIs or message events consumed independently by multiple services, intentional **versioning and evolution rules** are essential—never assume adding fields is always compatible.

### 10.2. When can DTOs be shared?

You can share a type when components have **the same semantics, the same owner, and the same reasons to change**. For example, two internal use cases that genuinely need the same `Money` domain VO should not create `MoneyUseCaseA` and `MoneyUseCaseB` just to avoid importing domain.

Split types when:

- Public APIs require different fields/names than use-case results.
- ORM entities carry lazy proxies, annotations, relations, or non-public fields.
- Event queues require versioned, independently released contracts.
- Two bounded contexts attach different meanings to the same term like “order.”

### 10.3. When payloads are large

Records do not solve the memory cost of a list with millions of items. Design `PageSlice<T>`, cursors, or streaming **around use-case needs**, and let the adapter map to the database's paging mechanism.

Never pass an open `ResultSet` or ORM stream into the domain just to avoid mapping: that forces the use case to manage connection lifetimes, transactions, and driver errors. If true streaming is needed, the contract must explicitly specify lifecycle, cancellation, backpressure, and resource bounds.

## 11. Testing contracts and adapter replaceability

### 11.1. Unit testing request records and domain

```java
// example/application/QuoteTicketsCommandTest.java — JUnit 5
package example.application;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteTicketsCommandTest {
    @Test
    void normalizesEventIdAndRejectsInvalidQuantity() {
        var command = new QuoteTicketsCommand(" EV-01 ", 2);
        assertEquals("EV-01", command.eventId());
        assertThrows(IllegalArgumentException.class,
                () -> new QuoteTicketsCommand("EV-01", 0));
        assertThrows(IllegalArgumentException.class,
                () -> new QuoteTicketsCommand(" ", 2));
    }
}
```

```java
// example/domain/EventPricingTest.java — JUnit 5
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EventPricingTest {
    @Test
    void calculatesValidQuote() {
        var pricing = new EventPricing("EV-01", 100_000L, 20, 4);
        assertEquals(200_000L, pricing.quoteTotalVnd(2));
    }

    @Test
    void rejectsTooManyTickets() {
        var pricing = new EventPricing("EV-01", 100_000L, 20, 4);
        assertThrows(EventPricing.QuoteNotPossible.class,
                () -> pricing.quoteTotalVnd(5));
    }

    @Test
    void rejectsOverflowInsteadOfReturningWrongMoney() {
        var pricing = new EventPricing("EV-01", Long.MAX_VALUE, 3, 3);
        assertThrows(ArithmeticException.class,
                () -> pricing.quoteTotalVnd(2));
    }
}
```

Application record tests verify the **input contract**. Domain tests verify **business rules and calculations**. Neither web frameworks nor databases are required for these checks.

### 11.2. Unit testing use cases with fake ports

```java
// example/application/QuoteTicketsTest.java — JUnit 5
package example.application;

import example.domain.EventPricing;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteTicketsTest {
    @Test
    void returnsTypedResultWithoutJdbcOrHttp() {
        EventPricingReader fake = id -> Optional.of(
                new EventPricing("EV-01", 100_000L, 20, 4));
        var useCase = new QuoteTickets(fake);

        QuoteTicketsResult result =
                useCase.execute(new QuoteTicketsCommand("EV-01", 2));

        assertEquals("EV-01", result.eventId());
        assertEquals(2, result.quantity());
        assertEquals(200_000L, result.totalVnd());
    }

    @Test
    void usesApplicationErrorWhenEventIsMissing() {
        EventPricingReader fake = id -> Optional.empty();
        var useCase = new QuoteTickets(fake);

        assertThrows(QuoteTickets.EventNotFound.class,
                () -> useCase.execute(
                        new QuoteTicketsCommand("missing", 1)));
    }
}
```

Try swapping the fake for a SQL adapter, partner API, or in-memory adapter: use-case tests stay unchanged as long as `EventPricingReader` honors the same contract.

### 11.3. Integration/contract tests for adapters

You still must verify what unit tests do not cover:

- JDBC accurately maps `unit_price_vnd`, `available_seats`, and `max_per_order`; NULL/invalid values never silently become 0.
- Mistyped HTTP request bodies are rejected; responses use the exact API names `tickets`, `totalMinor`, and currency code `VND`.
- `EventNotFound` maps to 404; policy rejections are not misclassified as database failures.
- SQL/HTTP adapters do not introduce `ResultSet`, `Pageable`, `ResponseEntity`, or provider types into application signatures.
- The composition root wires `EventPricingReader` properly; swapping adapters leaves domain algorithms untouched.
- Independently released APIs/consumers have contract tests covering schemas, optional fields, and versioning.

### 11.4. Enforcing imports via package boundaries

An architectural rule can be stated as:

```text
domain:
    no dependencies on application, web, jdbc, ORM, HTTP SDKs

application:
    may depend on domain
    no dependencies on adapter, Spring MVC, JPA/JDBC types

adapter:
    may depend on application/domain and required technical libraries

bootstrap/composition root:
    may know adapters, use cases, and frameworks for wiring
```

Review **every type appearing in public signatures** too. An application port that imports no class from `adapter` yet returns `org.springframework.data.domain.Page` still couples the core to a framework.

## 12. Common poor choices

### 12.1. “Whenever it is data, use a Map for flexibility”

`Map<String,Object>` sacrifices type safety, pushes field-name typos to runtime, and strips IDE refactoring support. Use records for stable schemas; reserve Maps for genuinely open metadata with strict limits and validation.

### 12.2. “Whenever there are two fields, create a domain class”

`QuoteTicketsCommand` has two components yet only describes use-case input; do not force it into a domain entity. Responsibility and semantics determine placement—not field count or using a `record`.

### 12.3. “Records automatically make everything immutable”

Records are only shallowly immutable. A contained `List` or member object can be mutated externally. Use `List.copyOf` and immutable elements or defensive copying; test that callers cannot alter DTO state through retained references.

### 12.4. “Same field names, so share one DTO system-wide”

HTTP, application, and ORM contracts have different reasons to change. A shared DTO can pull serializer annotations and DB columns into use cases, or expose internal fields to clients. Accept meaningful mapping at boundaries.

### 12.5. “Multiply money with double because JSON sends numbers”

An API may encode prices as integer minor units or decimal strings. Domain money decisions must specify exact units and precision. Adapters validate format and map; the domain calculates using an appropriate money model. Never assume all currencies have two decimal places.

### 12.6. “Output DTO equals the entire domain entity”

Entities may hold restricted details or evolve structurally during domain refactors. Use-case results and output adapters should expose **strictly the needed data**, preventing internal leaks and API coupling to ORM/lazy loading.

### 12.7. “More DTOs equals Clean Architecture”

If three records share every field, the same owner, and the same change lifecycle, mapping three times only adds overhead. Split types **when the boundary carries meaning**; share a domain Value Object if contracts truly share the same semantics.

## 13. Practical workflow for designing a new contract

1. **Describe the scenario in business language.** For example, “quote tickets by event ID and quantity.”
2. **Identify boundaries and owners.** HTTP DTOs belong to the web adapter; commands/results to application; entities/value objects to domain; row/SDK DTOs to adapters.
3. **Choose the smallest clear representation.** A primitive for a single unambiguous value; a record for a schema-bound group of fields; a VO when invariants/behavior exist; a Map when metadata is genuinely dynamic.
4. **Define units and missing values.** VND or cents, whether quantity 0 is valid, what `null` or omitted fields mean, and whether timestamps include zones.
5. **Pass only needed fields across boundaries.** Keep sensitive data, proxies, connections, state, and framework types out.
6. **Map inside adapters following dependency direction.** Controllers build commands; persistence adapters construct domain snapshots; presenters turn results into JSON.
7. **Define errors and data lifecycles.** Distinguish not-found from source failures, snapshot quotes from live mutable state, and retry or pagination behavior.
8. **Write contract and mapping tests.** Test records/VOs, use cases with fake ports, and adapter integration/contract tests.
9. **Anticipate future change.** If the API or database schema changes, would domain/use-case classes truly need edits? If only mapping changes, the boundary is working.

## 14. Self-assessment exercises

### Exercise A — Primitive or Value Object?

A use case accepts `String fromAccountId`, `String toAccountId`, `long amount`, `String currency`.

**Task:** Choose types for each component and explain how to prevent swapping source/destination accounts, mismatched currency units, and negative amounts. When is keeping a primitive acceptable?

*Hint:* Consider `AccountId`, `Money`, and a command record expressing transfer intent. Domain enforces transaction conditions and balances; use case verifies permissions and orchestrates data access. Primitives suffice only when semantics are crystal clear and mix-up risk is low.

### Exercise B — Record with a mutable List

Given:

```java
record CartRequest(java.util.List<String> items) {}
```

**Task:** Write a compact constructor that creates a defensive copy and rejects `null` lists and blank SKUs. Try mutating the input `List` after construction to verify the DTO does not change.

*Hint:* Use `Objects.requireNonNull`, `List.copyOf`, and per-item checks. For mutable element objects, address deep immutability.

### Exercise C — Contract ownership

An application repository port has the method:

```java
Page<TicketJpaEntity> findAll(Pageable pageable);
```

**Task:** Redesign a simple application query/result type and specify which adapter translates it to the JPA API.

*Hint:* `TicketSearchQuery(limit, cursor)`, `PageSlice<TicketSummary>`; the persistence adapter translates `Pageable`/ORM projections into application types. Clarify ordering and cursor semantics.

### Exercise D — Versioning and renamed fields

Web API v1 returns `{"totalMinor":200000,"currency":"VND"}`; the app wants to switch to `{"amount":{"value":"200000","unit":"VND"}}`.

**Task:** Identify what must change in the HTTP adapter, what in use case/domain stays untouched, and versioning/contract-testing options to avoid breaking older clients.

*Hint:* Decouple the wire/API contract from `QuoteTicketsResult`; as long as total-amount semantics remain whole VND, the use case does not change. API v1/v2 can coexist depending on compatibility commitments.

### Exercise E — Quoted seats vs. reserved seats

The system returns a quote when 2 seats remain, yet two customers book 2 seats nearly simultaneously.

**Task:** Explain why an immutable `record EventPricing` and typed ports alone do not prevent overselling. What transaction boundaries and tests are needed when moving from quoting to booking?

*Hint:* Re-checking/locking/constraints are needed in persistence and the booking use case, using version checks or transactions; record unit tests only prove calculation on a single snapshot.

## 15. Takeaways

**Boundary data should be simple in dependencies yet explicit in semantics.** Primitives suit small, unambiguous values; `record`s suit groups of fields with clear schemas and shared lifecycles; Value Objects fit values carrying invariants or business behavior; immutable classes, collections, or Maps fit specific scenarios.

In Clean Architecture, **choosing types goes hand in hand with determining contract ownership**. Application owns commands/results and use-case ports; domain owns policies, entities, and value objects; adapters translate HTTP/SQL/SDK data into forms policy layers understand. By protecting dependency direction, missing-data handling, units, immutability, and contract evolution, you can change UIs, databases, or frameworks without forcing unrelated business rules to change.
