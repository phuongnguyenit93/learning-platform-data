# Keeping Framework and Database Data Types Out of Core Contracts

## Learning Objectives

After this lesson, learners can:

1. Explain why framework, ORM, and database data types should not appear in domain or use case contracts.
2. Identify leaked dependencies through parameters, return types, generics, annotations, exceptions, and inheritance types.
3. Design input/output models and ports owned by the inside, while mapping them in adapters.
4. Distinguish domain entities, application models, transport DTOs, and persistence entities.
5. Verify the Dependency Rule with unit tests, integration tests, and architecture-level dependency rules.

## 1. Problem: A Data Type Can Bring an Entire Framework Along

In Clean Architecture, the **Dependency Rule** requires outer-circle source code to depend on inner circles. Domain and use cases contain the system's policies; frameworks, HTTP, ORMs, and databases are implementation mechanisms at the edges. Therefore, contracts published by the core must be expressed in data types controlled by the core itself.

Suppose a use case is tasked with reading orders. If its signature is:

~~~java
public interface GetOrder {
    org.springframework.data.domain.Page<OrderJpaEntity> execute(
        org.springframework.data.domain.Pageable page
    );
}
~~~

then the core already depends on Spring Data and the persistence entity type. Callers must know `Pageable`; implementers must return `Page` and `OrderJpaEntity`. Merely changing the ORM or pagination approach can force the application contract to change. Unit tests for the use case also get dragged into those technical types.

The problem is not a library name or using a specific class. **Data types in a signature are part of the contract and create source-code dependencies.** Once a framework/database type enters an inner contract, external technology gains the power to dictate how the core is called and how it represents results.

### Rules to Keep

- Domain uses only models and types meaningful to the business domain.
- Use cases publish inputs, outputs, and ports using types owned by domain/application.
- Adapters are allowed to use framework, ORM, driver, and database types to implement conversions.
- The composition root may know both core classes and concrete implementations to wire them together.

This applies to **contracts and dependency direction**; it does not mean banning frameworks from the entire application. Controllers can use `ResponseEntity`; repository adapters can use `JpaRepository`; JDBC adapters can use `ResultSet`. They simply need to stay on the right side of the boundary.

## 2. Data Types That Frequently Leak Technical Details

Leaked types do not appear only in function parameters. Inspect return types, fields, generic types, parent classes, annotations, and exceptions as well.

| Category | Examples that should not appear in inner contracts | Why it causes dependency |
| --- | --- | --- |
| HTTP / web framework | `HttpServletRequest`, `ResponseEntity`, `HttpStatus`, `MultipartFile` | Use case is tied to protocol and how the framework models requests/responses |
| ORM / persistence | `JpaRepository`, `EntityManager`, `Session`, `Page`, `Pageable`, `Specification`, `OrderJpaEntity` | Core must know querying mechanisms or storage structure |
| Database / driver | `ResultSet`, `PreparedStatement`, `SQLException`, database-specific JSON/array types | Business policy depends on a specific driver or database |
| Serialization / validation | `JsonNode`, `JsonObject`, Jackson annotations, validation library error types | Core model is dictated by how external data is read/written |
| Runtime / framework | `ApplicationContext`, `SecurityContext`, `Mono`, `Flux`, or specific DI types | Contract depends on runtime or active framework |
| Inheritance / annotations | Extending ORM base classes; attaching `@Entity`, `@Table`, `@Component`, `@Transactional` to core classes | Framework participates directly in core definitions or lifecycle |

This list is a checklist of warning signs, not an absolute ban on every library. A type belongs in a core contract only when its semantics genuinely belong to the application and the core controls it. For instance, `OrderId`, `Money`, `OrderStatus`, or `DateRange` can be domain types defined by the application.

### Indirect Leaks Are Still Leaks

An interface can look independent yet still carry outer details through:

- `List<OrderJpaEntity>` or `Optional<Page<OrderJpaEntity>>`: generics holding persistence types.
- `Function<JpaEntity, ResponseEntity<?>>`: callbacks forcing core to know both ORM and HTTP.
- `Map<String, Object>` directly holding column names or database JSON structures.
- `throws DataAccessException` or returning framework exceptions.
- `Order` carrying ORM/Jackson annotations and used simultaneously as domain model, request body, and database record.
- A port returning `IQueryable`, `Criteria`, SQL fragments, or library-specific query expressions.

Therefore, read the entire signature recursively: parameter types, return types, generic arguments, nested fields, and error types. Simply renaming an interface to `OrderRepository` creates no boundary if its method still accepts `Pageable` and returns `Page<OrderJpaEntity>`.

## 3. Designing Core-Owned Contracts

A good contract describes **what the use case needs or provides**, not how the framework executes it.

For example, an order-reading use case can use simple types owned by application/domain:

~~~java
// domain/order/OrderId.java
package domain.order;

import java.util.UUID;

public record OrderId(UUID value) {}
~~~

~~~java
// domain/order/OrderStatus.java
package domain.order;

public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

~~~java
// application/order/OrderDetails.java
package application.order;

import domain.order.OrderId;
import domain.order.OrderStatus;

public record OrderDetails(
    OrderId id,
    long totalVnd,
    OrderStatus status
) {}
~~~

~~~java
// application/order/OrderReader.java
package application.order;

import domain.order.OrderId;
import java.util.Optional;

public interface OrderReader {
    Optional<OrderDetails> findById(OrderId id);
}
~~~

~~~java
// application/order/GetOrder.java
package application.order;

import domain.order.OrderId;
import java.util.Optional;

public final class GetOrder {
    private final OrderReader orders;

    public GetOrder(OrderReader orders) {
        this.orders = orders;
    }

    public Optional<OrderDetails> execute(OrderId id) {
        return orders.findById(id);
    }
}
~~~

The types `OrderId`, `OrderDetails`, and `OrderStatus` belong to the model defined by the application. `OrderReader` is an output port owned by the inside. The use case does not know whether data comes from JPA, JDBC, another API, or a fake repository in tests.

`OrderDetails` here is an **application result model** tailored to the order-reading use case. It does not have to be a full domain entity. If a use case needs to execute domain behavior, it can work with domain entities and value objects; if it only needs to return a set of fields, a small result model can be clearer and carry fewer dependencies. Avoid substituting an ORM entity for either.

## 4. Adapters Map Between Core Contracts and External Types

Place a persistence adapter in the outer circle. The adapter may use Spring Data/JPA and a database-specific entity:

~~~java
// adapters/persistence/OrderJpaEntity.java
package adapters.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    protected OrderJpaEntity() {}

    @Id
    UUID id;
    long totalVnd;
    String status;
}
~~~

~~~java
// adapters/persistence/SpringDataOrders.java
package adapters.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface SpringDataOrders
        extends JpaRepository<OrderJpaEntity, UUID> {}
~~~

The adapter implements the port and converts ORM entities to core types:

~~~java
// adapters/persistence/JpaOrderReader.java
package adapters.persistence;

import application.order.OrderDetails;
import application.order.OrderReader;
import domain.order.OrderId;
import domain.order.OrderStatus;
import java.util.Optional;
import org.springframework.stereotype.Repository;

@Repository
public class JpaOrderReader implements OrderReader {
    private final SpringDataOrders rows;

    JpaOrderReader(SpringDataOrders rows) {
        this.rows = rows;
    }

    @Override
    public Optional<OrderDetails> findById(OrderId id) {
        return rows.findById(id.value()).map(row ->
            new OrderDetails(
                new OrderId(row.id),
                row.totalVnd,
                OrderStatus.valueOf(row.status)
            )
        );
    }
}
~~~

The example assumes the `status` value in the table always corresponds to an `OrderStatus` value. A real system must handle legacy or invalid data explicitly: the adapter can translate to a meaningful persistence error, record data integrity failures, and apply an appropriate recovery policy. Do not let `IllegalArgumentException`, `PersistenceException`, or Spring/JPA error types accidentally become part of core contracts.

This flow has two directions to distinguish:

- **Source-code dependency:** `JpaOrderReader` imports `OrderReader`, `OrderDetails`, and `OrderId`; application does not import `JpaOrderReader`, `JpaRepository`, or `OrderJpaEntity`.
- **Runtime execution:** the use case calls `OrderReader`; the actual object injected by the composition root is `JpaOrderReader`, which then calls Spring Data and the database.

### HTTP Adapters Also Need Mapping

Controllers accept HTTP protocol types, convert them into use case inputs, and convert results into response DTOs:

~~~java
// adapters/http/OrderResponse.java
package adapters.http;

import application.order.OrderDetails;
import java.util.UUID;

record OrderResponse(UUID id, long totalVnd, String status) {
    static OrderResponse from(OrderDetails details) {
        return new OrderResponse(
            details.id().value(),
            details.totalVnd(),
            details.status().name()
        );
    }
}
~~~

~~~java
// adapters/http/OrderController.java
package adapters.http;

import application.order.GetOrder;
import domain.order.OrderId;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class OrderController {
    private final GetOrder getOrder;

    OrderController(GetOrder getOrder) {
        this.getOrder = getOrder;
    }

    @GetMapping("/orders/{id}")
    ResponseEntity<OrderResponse> find(@PathVariable UUID id) {
        return getOrder.execute(new OrderId(id))
            .map(OrderResponse::from)
            .map(body -> ResponseEntity.ok(body))
            .orElseGet(() -> ResponseEntity.<OrderResponse>notFound().build());
    }
}
~~~

`ResponseEntity`, `@RestController`, `@GetMapping`, and `@PathVariable` live inside the HTTP adapter. The use case only accepts `OrderId` and returns `Optional<OrderDetails>`. If the API switches from REST to GraphQL, CLI, or a message consumer, the inbound adapter can change how it parses and formats results while the use case contract remains unchanged if the business goal stays the same.

The composition root instantiates the Spring Data repository, `JpaOrderReader`, `GetOrder`, and the controller. It is permitted to know concrete implementations to wire them; that is the wiring point's job, not a reason to pull Spring into domain.

## 5. Four Kinds of Models That Should Not Be Merged Into One

A common cause of dependency leaks is reusing the same class for every layer. Models may hold similar data yet serve different contracts.

| Model | Owner | Purpose | Example |
| --- | --- | --- | --- |
| **Domain entity / value object** | Domain | Represent concepts, state, and business invariants | `Order`, `OrderId`, `Money` |
| **Application input/output model** | Use case | Express data needed to execute and results of a use case | `PlaceOrderInput`, `OrderDetails` |
| **Transport DTO** | Communication adapter | Match HTTP, GraphQL, or message request/response shapes | `CreateOrderRequest`, `OrderResponse` |
| **Persistence entity / record** | Storage adapter | Match tables, documents, schemas, and ORM mappings | `OrderJpaEntity`, `OrderRow` |

All four kinds are not always required. A simple use case can accept a domain value object directly; a small adapter can map with pure functions without a mapper framework. What matters is **not letting an outer-circle model become a mandatory contract of the inner circle**.

### Why Not Just Use the JPA Entity as the Domain Entity?

A JPA entity can carry:

- `@Entity`, `@Table`, `@Column` annotations and mapping rules.
- Lazy proxies, bidirectional associations, ORM-managed collections.
- ID generation, optimistic locking, and persistence state.
- Nullability conventions, column types, and session-bound lifecycles.

Meanwhile, a domain entity needs to express identity, behavior, and business invariants. Merging both roles can force edits to the domain model whenever schema or ORM changes; instantiating and testing domain logic may also end up requiring a persistence context. Adapter mapping lets each model change for its own reasons.

### Does Every Boundary DTO Need a Duplicate Copy?

No. Do not create intermediate classes just to rename a field without protecting any contract. Create a separate model when:

- The outer structure differs from the data or semantics the core needs.
- One side changes independently of the other.
- Schema, protocol details, or sensitive data must be hidden.
- Validation, normalization, or unit/type conversion is needed.
- Sharing would force one layer to depend on another layer's library.

If both sides genuinely share a stable domain type and sharing drags in no external dependencies, that type can be used. The goal is meaningful boundaries, not DTO count.

## 6. Pagination, Sorting, and Complex Queries

This is where framework types often slip into ports unnoticed. For example, Spring Data's `Pageable`, `Sort`, and `Specification` are convenient for adapters, yet should not become use case contracts.

Instead, the core can define queries in application language:

~~~java
public record OrderPageQuery(
    int pageNumber,
    int pageSize,
    OrderSort sort
) {}

public enum OrderSort {
    CREATED_AT_ASC,
    CREATED_AT_DESC,
    TOTAL_DESC
}

public record PageResult<T>(
    java.util.List<T> items,
    int pageNumber,
    int pageSize,
    long totalItems
) {}

public interface SearchOrders {
    PageResult<OrderDetails> execute(OrderPageQuery query);
}
~~~

The adapter converts `OrderPageQuery` into `Pageable`/`Sort`, calls the repository, and converts `Page<OrderJpaEntity>` into `PageResult<OrderDetails>`. The use case should validate non-negative `pageNumber`, positive `pageSize`, and maximum `pageSize` limits per application policy. The adapter is responsible for translating the contract into library APIs.

For complex business queries, do not leak `Specification`, `Criteria` APIs, or SQL fragments outward. Name them by goal: `findOverdueOrders(cutoff)`, `searchOrders(criteria)`, or `loadOrderSummary(id)`. The adapter can use a query builder, SQL view, or stored procedure to fulfill that port.

## 7. Exceptions, Transactions, and Annotations Also Belong to Boundaries

### Translating Technical Errors Into Meaningful Outcomes

Do not make use cases catch `SQLException`, `DataAccessException`, or ORM-specific exceptions. Ports should express outcomes the application needs to distinguish, such as:

- Order not found.
- Cannot write data due to version conflict.
- Data store temporarily unavailable.

The adapter catches technical errors locally and maps them to application-defined error types, or to the result/error mechanism agreed upon in the port. Controllers then map application errors to HTTP statuses; message consumers can map them to retry or dead-letter policies. Avoid swallowing technical errors and returning "not found", as that distorts semantics and hides failures.

### Transactions Should Not Pollute Domain

The requirement that multiple operations succeed or fail together can originate from a use case. However, `EntityManager`, `PlatformTransactionManager`, or `@Transactional` annotations are persistence/framework mechanisms. You can place a transaction interceptor/decorator or transaction configuration in adapters/composition root, wrapping use case execution. Placing Spring annotations directly on a use case introduces a compile-time dependency on Spring in application; weigh whether that convenience is worth narrowing the boundary.

For a workflow spanning multiple services, a single database transaction does not guarantee system-wide atomicity. Model states, retries, idempotency, outboxes, or sagas according to business needs and infrastructure capabilities.

### Annotations and Inheritance

Annotations also create dependencies even without appearing in method signatures. For example, a domain class with `@Entity`, `@JsonProperty`, `@Component`, or `@Transactional` already depends on the corresponding library's API. Similarly, a port extending `JpaRepository` lets Spring Data define the contract.

Keep framework annotations in adapters/configuration. If metadata is needed for business logic, use types or structures owned by domain/application instead of borrowing technical annotations.

## 8. How to Check the Dependency Rule

Boundaries can be checked at multiple levels, from manual checks to automation.

### Inspect Signatures and Imports

During review, check whether domain/application packages import:

- `org.springframework..`, `org.hibernate..`, `jakarta.persistence..`
- Database drivers or APIs such as `java.sql..` in use case contracts.
- HTTP, serialization, validation, or SDK types belonging only to adapters.

Continue checking generics, annotations, superclasses, exceptions, and nested types. An import inside an adapter is normal; the same import inside core needs clear justification.

### Unit-Test Core with Fake Ports

The `GetOrder` use case can be tested with a fake in-memory `OrderReader`. The test only constructs `OrderId` and `OrderDetails` and asserts behavior. If running a unit test requires booting a Spring context, opening a database, or building an HTTP request, the contract may be too close to infrastructure.

### Integration-Test Adapters

The JPA adapter needs separate tests covering mapping, queries, transactions, and invalid-data handling. A test database compatible with production can catch schema/SQL mismatches. These tests verify the port's implementation mechanism; they do not replace domain/use case unit tests.

### Automated Dependency Checks

In Java, ArchUnit can be used in tests to forbid domain/application from depending on infrastructure packages. Illustrative example:

~~~java
@Test
void coreMustNotDependOnFrameworkOrPersistence() {
    noClasses()
        .that().resideInAnyPackage("..domain..", "..application..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "org.springframework..",
            "org.hibernate..",
            "jakarta.persistence..",
            "adapters.."
        )
        .check(importedClasses);
}
~~~

The snippet assumes the project already configures ArchUnit and `importedClasses` contains the classes to check. Adjust packages and exceptions to the actual layout. Module boundaries in build tools or dependency rules in linters can also be added so dependency violations are caught right in CI.

## 9. Procedure When Outer Types Leak Into Core

1. **Find who owns the type:** identify whether it comes from HTTP, ORM, database, framework, SDK, or serialization libraries.
2. **Determine the semantics the core actually needs:** does the use case need an `OrderId`, search criteria, or a paged result? It does not necessarily need `HttpServletRequest`, `Pageable`, or `OrderJpaEntity`.
3. **Define an inner contract:** create a small input/output model or port named in domain/application language.
4. **Write mappers in adapters:** convert external data to core types before calling the use case; convert core results/errors to protocol or persistence types afterward.
5. **Keep errors and transactions at the boundary:** map technical exceptions, configure transaction mechanisms outside, and keep framework annotations/managers out of domain.
6. **Test both sides:** unit-test the use case with fakes; integration-test mapping and data access; run import/dependency-rule checks.
7. **Evaluate abstraction cost:** keep separate models/ports only when they protect a real contract or reason to change; remove meaningless pass-through wrappers.

## 10. Self-Assessment Scenario

An order search use case currently has the signature:

~~~java
Page<OrderJpaEntity> search(
    Pageable pageable,
    Specification<OrderJpaEntity> filter
);
~~~

The team wants to migrate from Spring Data JPA to JDBC while also adding a CLI for operations staff to look up orders.

Answer the following:

1. Which types in the signature make the use case depend on the framework/persistence?
2. Should the CLI construct `Pageable` and `Specification` to call the use case? Why?
3. How should the inner contract describe querying, sorting, pagination, and results?
4. Which component translates that contract into SQL/JDBC or Spring Data?
5. Which tests confirm the core is framework-independent while adapters still query accurately?

**Suggested approach:** replace the signature with an `OrderSearchCriteria` and `OrderPageQuery` owned by application, returning `PageResult<OrderSummary>` or a result type fitting use case needs. The Spring Data adapter translates the query into `Pageable`/`Specification`; the JDBC adapter translates it into parameterized SQL. Both the HTTP controller and CLI construct the input model and invoke the use case. Unit tests check filtering/pagination policy in application; separate integration tests verify each adapter honors the contract. Do not make the filter criteria an SQL expression or ORM Criteria API.

## Key Takeaways

**Core contracts must be written in language and data types owned by the core.** `ResponseEntity`, `Pageable`, `JpaRepository`, ORM entities, SQL exceptions, and framework annotations belong to adapters or outer configuration. Adapters are responsible for converting between models; the composition root connects implementations to ports. When that boundary holds, use cases can be invoked from HTTP, CLI, or message consumers, tested with fakes, and remain stable when frameworks or storage technologies change.
