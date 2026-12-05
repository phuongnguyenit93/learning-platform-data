# Choosing Entity, Interface Projection, or DTO by Use Case

In the **DTOs and Dynamic Projections** chapter of the **SPRING_DATA_COMMONS** module, the repository return type should follow from the work the caller will perform. An order cancellation command, a list table, and a data export file may all use order data while requiring different contracts.

**Choose an entity when working with aggregate behavior and state; consider an interface projection for a property-based read view; choose a DTO when you need a clearly controlled value structure.** A use case can also read via a projection and convert into a DTO at the response boundary. No single option is forced across every layer.

## 1. Comparing by responsibility

Spring Data allows query methods to return custom views of an aggregate instead of always returning the aggregate root. Interface projections are supplied via proxies; class-based projections instantiate DTOs via the appropriate creation mechanism. See [Spring Data Commons — Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html).

| Criterion | Entity/aggregate | Interface projection | DTO/class/record |
| --- | --- | --- | --- |
| Primary purpose | Represent business object and persisted state | Read a view through accessors | Carry a value set with a fixed shape |
| Prominent contract | Identity, state, behavior | Getters matching source data or supported computation | Constructor, components, and data-reading API |
| Common usage | Enforce rules and persist changes | Read fields needed for internal features | API responses, data exports, report rows |
| Things to watch | Transactions, lifecycle, and store mapping | Proxy source, nulls, nested properties | How DTO is built, parameter names/types, depth of copying |
| Automatically guarantees lighter queries? | No | No | No |

The columns are design guidelines, not a rigid rule that DTOs are only for external callers or interfaces are only for repositories.

### Entities do not equate to a fully loaded graph

"Returning an entity" describes the type of object received, not a guarantee that all relationships and collections have been loaded. Conversely, a projection with few getters does not guarantee every store reads only that exact number of fields.

Entity lifecycle also depends on the store. Do not carry assumptions about the JPA persistence context, lazy loading, or dirty checking indiscriminately to every Spring Data module.

### DTOs appear in two distinct ways

Keep these separate:

1. **DTO projection at query time:** the repository is declared to return a DTO type; the store and query infrastructure determine how that data is built.
2. **Response DTO created by the application:** a service maps from an already-read entity or projection into the structure the caller needs.

Both approaches can produce identical JSON while reading source data via different paths. Looking at the response shape alone is not enough to infer query performance.

## 2. One order model, three needs

Suppose a `PurchaseOrder` domain type is mapped in the application:

| Property | Java type | Role |
| --- | --- | --- |
| `id` | `Long` | Order identifier |
| `customerName` | `String` | Customer name |
| `status` | `OrderStatus` | Order status |
| `total` | `BigDecimal` | Order total |
| `currency` | `String` | Currency code |
| `createdAt` | `Instant` | Creation timestamp |
| `internalNote` | `String` | Internal processing note |

Illustrative enum:

```java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

Three use cases:

| Use case | Work to perform | Data or behavior needed |
| --- | --- | --- |
| Cancel an order | Check status rules and persist change | Aggregate cancellation behavior |
| View paid order list | Display simple values | ID, customer, status, total, currency |
| Export paid order data | Produce rows with a stable structure | The values above plus creation timestamp |

In this lesson, assume `PurchaseOrder.cancel()` enforces a rule allowing cancellation only in `NEW` status. That is an example business rule, not a built-in Spring Data feature.

The Java types below are used within the same example package. The domain type and store configuration are assumed in place; the snippets do not pick store-specific mapping annotations.

## 3. Use cases with behavior: working with entities

For cancellation, you need an object carrying business behavior rather than merely a set of getters for a screen.

The command's response can be very small:

```java
public record OrderCommandResult(Long id, OrderStatus status) {
}
```

Illustrative processing in a service:

```java
public OrderCommandResult cancel(Long orderId) {
    PurchaseOrder order = repository.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException(
                    "Order not found"));

    order.cancel();

    PurchaseOrder saved = repository.save(order);

    return new OrderCommandResult(
            saved.getId(),
            saved.getStatus());
}
```

Here `repository` is the `OrderRepository` declared in section 6; assume the entity provides the corresponding getters. The flow needs transaction boundaries and concurrency control appropriate for the store.

`CrudRepository` defines find and save operations in terms of the repository's domain type. When you need to continue using the saved object, use the instance returned from `save`. See [CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html).

With JPA, the service is usually where transactions spanning the repository calls of a unit of work are demarcated. Specific transaction rules belong to the JPA module; see [Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html).

### Why not read a view and construct an entity to save?

Suppose the list view lacks `internalNote` and other related aggregate state. Creating a new `PurchaseOrder` from the view and calling `save` does not mean missing values will automatically be preserved.

When updates are needed, pick a write path with an explicit contract. This example uses the aggregate to keep cancellation rules in the right place; do not use a read view as an implicit substitute for the whole persisted object.

### Entities in processing do not have to be the outward response

The service used the entity to execute behavior yet returned only `OrderCommandResult`. That is a sound combination: the object used to decide and update has a different responsibility from the data reporting the outcome.

If the entity is already available after the operation, building the response from it can also avoid a projection query just to re-read a few values already in hand.

## 4. Property-based read view: interface projection

The list table does not cancel orders, does not need internal notes, and does not need the aggregate's full API. You can express the data set to read as:

```java
import java.math.BigDecimal;

public interface OrderListView {

    Long getId();

    String getCustomerName();

    OrderStatus getStatus();

    BigDecimal getTotal();

    String getCurrency();
}
```

The accessors match properties on `PurchaseOrder`. This interface is designed as a separate projection outside the domain type's inheritance hierarchy.

Advantages in this use case:

- The read signature shows the exact values the table needs.
- View consumers do not see methods to cancel or modify orders.
- The property set is easy to align with display requirements.
- Reads can be extended without returning the entire domain structure.

However, a projection proxy still has a backing data source. Getters may read from a map, an object, or a store-adapted result. An interface with only getters does not automatically create an immutable copy of all source data.

### When an interface is a concise choice

An internal service that reads a few properties and immediately computes or builds a response can use an interface projection conveniently. There is no need to write a class just to hold those exact getters.

If requirements shift toward value-based equality, manual construction in multiple places, or leaving the read context as standalone data, a DTO may express the contract more clearly.

### Keep getters serving a concrete need

Do not add line-item lists, full customer records, payment history, and metadata just to reuse one interface across every screen. Each added getter can expand the data volume or access paths the query must support.

A good interface projection is not necessarily the smallest possible one; it needs enough data for a defined read need. A view that is too narrow, forcing the service to issue extra queries per row, is also a design to revisit.

## 5. Explicit value contracts: DTOs and records

For data exports, the application needs a row holding concrete values. The illustrative record below uses Java 17 or later:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderExportRow(
        Long id,
        String customerName,
        OrderStatus status,
        BigDecimal total,
        String currency,
        Instant createdAt) {
}
```

This is the data structure of an export row, not the order entity. It does not need to know how to cancel orders or persist changes.

Java records provide components, a canonical constructor, and value-based methods such as `equals`, `hashCode`, and `toString`. Records are shallowly immutable; see [Java Record](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Record.html).

In the example, components use appropriate value types to carry read data. If a DTO holds a mutable collection or an entity inside, merely declaring a record does not make the referenced objects immutable.

### DTOs can be built at query time or after reading

A repository can return `OrderExportRow` directly if the store and query type support DTO projections. In that case, the constructor/component contract participates in result mapping.

The application can also construct the DTO from an already-read entity or interface projection. This option stabilizes the output data shape, yet it does not retroactively reduce the data fetched by the completed query.

If the DTO is a multi-constructor class instead of a record, ensure the framework recognizes the constructor meant for projection, such as using `@PersistenceCreator` when needed. Constructor selection and value mapping must still follow the store's query contract.

### DTOs fit dedicated aggregated results

A revenue report grouped by status and currency might need:

```java
import java.math.BigDecimal;

public record RevenueSummaryRow(
        String currency,
        OrderStatus status,
        Long orderCount,
        BigDecimal revenue) {
}
```

Such a row aggregates multiple orders; it is not a `PurchaseOrder` with fields omitted. Choosing a dedicated report type avoids fabricating an entity whose identity or status no longer makes sense.

The aggregation query and returned value types must be designed for the store. The code above only declares the desired shape; it does not perform counting or revenue summing itself.

## 6. One repository can serve multiple result types

Suppose the example types reside in the same package and the application has configured an appropriate store module:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface OrderRepository
        extends CrudRepository<PurchaseOrder, Long> {

    List<OrderListView> findByStatusOrderByCreatedAtDescIdDesc(
            OrderStatus status);

    List<OrderExportRow> findExportByStatusOrderByCreatedAtDescIdDesc(
            OrderStatus status);

    <T> List<T> findByStatusOrderByCreatedAtDescIdDesc(
            OrderStatus status,
            Class<T> projectionType);
}
```

Meaning of each method:

| Usage path | Result type | Use case |
| --- | --- | --- |
| `findById` inherited from CRUD | `Optional<PurchaseOrder>` | Load aggregate for business processing |
| Query returning `OrderListView` | Interface projection | Internal read list |
| Query returning `OrderExportRow` | DTO projection | Data export rows |
| Query accepting `Class<T>` | Type selected at call time | Multiple views over the same read criteria |

The `Export` part before `By` in the query method name is descriptive; the predicate remains the `status` property. It distinguishes the DTO-returning method from the interface-returning method without altering CRUD contracts.

Do not redeclare a base method like `findById` with an incompatible return type expecting to turn it into a projection query. Keep the entity path and add dedicated query methods for read views.

### Fixed calls express intent directly in the API

```java
List<OrderListView> views =
        repository.findByStatusOrderByCreatedAtDescIdDesc(
                OrderStatus.PAID);

List<OrderExportRow> rows =
        repository.findExportByStatusOrderByCreatedAtDescIdDesc(
                OrderStatus.PAID);
```

Both methods share the same business filter yet return two structures serving two different consumers. This can be clearer than a single generic method when a service only has a few stable needs.

### Dynamic projections choose the shape at call time

```java
List<OrderExportRow> rows =
        repository.findByStatusOrderByCreatedAtDescIdDesc(
                OrderStatus.PAID,
                OrderExportRow.class);
```

`Class<T>` selects the result type without changing the `status` predicate or business rules. The chosen type must still have a projection structure that the store can process.

Dynamic projections fit when selecting a view per call provides clear benefit. It does not mean a repository method will arbitrarily support every application class passed in.

## 7. Combining an interface at the read layer with a response DTO

Suppose the API wants field names different from domain properties:

```java
import java.math.BigDecimal;

public record OrderCard(
        Long orderId,
        String customer,
        OrderStatus status,
        BigDecimal amount,
        String currency) {

    public static OrderCard from(OrderListView view) {
        return new OrderCard(
                view.getId(),
                view.getCustomerName(),
                view.getStatus(),
                view.getTotal(),
                view.getCurrency());
    }
}
```

The service can map explicitly:

```java
List<OrderCard> cards = repository
        .findByStatusOrderByCreatedAtDescIdDesc(OrderStatus.PAID)
        .stream()
        .map(OrderCard::from)
        .toList();
```

In this flow:

| Layer | Type | Representative data names |
| --- | --- | --- |
| Domain and query | `PurchaseOrder` | `id`, `customerName`, `total` |
| Read view | `OrderListView` | Getters matching source properties |
| Response contract | `OrderCard` | `orderId`, `customer`, `amount` |

Do not pass `OrderCard.class` to a derived dynamic projection and assume names like `orderId`, `customer`, and `amount` will automatically map to differently named properties. The mapper above explicitly expresses that correspondence. A custom-declared query may have a different mapping contract, yet it must be designed separately.

### When is this mapping step useful?

It is useful when the response contract must be named and evolved independently of the repository read model, or when a concrete value object is needed for downstream steps after reading.

If an internal feature only consumes a few getters right at the call site and needs no separate data contract, `OrderListView` can be used directly. There is no need to create extra DTOs merely so every layer in a diagram has a distinct class.

A response DTO is also not a mechanism that guarantees consistency across multiple reads. A record holding received values does not create a transaction or data snapshot across a series of prior queries.

## 8. Selection matrix by use case

| Situation | Option to consider first | Conditions or limits |
| --- | --- | --- |
| Cancel order per status rules | Entity/aggregate in a write flow | Requires transaction boundary and proper persistence mechanism |
| Internal table reading simple properties | Interface projection | Getters match data and store supports that query |
| API response with custom field names and structure | Response DTO | Explicit mapping step from source |
| Export file with stable row structure | DTO/record | Choose direct query construction or post-read mapping |
| Summary report across multiple orders | Dedicated report DTO type | Aggregation query has explicit types, grouping, and data unit |
| Read-only detail screen | Projection or DTO sufficient for the screen | An entity is not mandatory just because the screen is called "details" |
| Need to check existence | Appropriate `existsBy…` | No need to construct a multi-field result object |
| Need only a count | Appropriate count query | Result is a numeric value |
| Entity already loaded for command processing | Build response from existing entity if sufficient | Do not assume you must re-query a projection |
| Multiple display shapes for same filter | Dynamic projection or separate query methods | Choose based on API clarity and store capabilities |

Return forms such as scalars, collections, projections, and wrappers are described in [Repository query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html). That list covers general capabilities; verify against the store module to know which combinations are actually supported.

To use the matrix, start with the business question. "Need to cancel an order" and "need to display order status" are two distinct requirements even though both involve the `status` property.

## 9. Evaluating query cost across multiple dimensions

Do not adopt a fixed ranking of "DTO is fastest, interface is second, entity is slowest". Outcomes depend on the query, data, mapping, provider, and usage pattern.

### Properties per result

A closed interface projection with property-matching accessors helps the infrastructure determine required data. A DTO projection uses a constructor/component contract for a similar aim. However, dynamic expressions or explicitly declared queries can alter optimization behavior.

For JPA, selecting top-level properties and accessing nested properties carry different constraints; nested properties leading to joins can cause joined parts to be materialized more broadly than expected. See [Projections with JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html).

### Number of result rows

A small DTO per order still does not solve loading millions of orders into a `List`. Designing pagination, slicing, or scrolling is orthogonal to choosing entity vs. projection vs. DTO.

The examples use `List` to illustrate bounded datasets. For growing lists, choose a wrapper and chunked retrieval mechanism suited to the store.

### Number of query round-trips

An overly narrow projection can force the service to query entities row by row. For example, reading 100 views and then calling `findById` 100 times for missing fields creates 100 extra read round-trips.

Include sufficient data for the feature from query design time, or pick an intentional batch-loading strategy. Do not judge efficiency solely by the getter count of the initial view.

### Object-creation cost and post-read usage

Interface projections involve proxy mechanics; DTOs incur allocation and value-holding costs. Response mappers allocate additional output objects. These are costs to observe against real data, not reasons to abandon a design with clear contracts.

When evaluating in a project, compare executed queries, data transferred, read round-trips, and processing time for the same functional requirement. Do not compare two queries fetching different data and conclude one result type is always superior.

## 10. Misconceptions that lead to wrong type choices

### "Always use a projection for reads"

A read flow may already hold the needed entity or need the model's domain calculations over proper state. Picking a projection merely because an operation is a read can trigger unnecessary re-reads.

Conversely, a detail screen that needs no domain behavior can still use a dedicated DTO or view. Base the decision on the actual work required.

### "Getter-only interfaces are immutable snapshots"

A projection proxy has a backing source; lacking setters on the interface only restricts the API visible to callers. It does not automatically copy or freeze every source object.

If you need a self-contained result to pass across application boundaries, design explicit DTO data and mapping timing. For DTOs holding mutable references, continue checking what copying depth is needed.

### "A DTO is an entity with fewer fields"

A DTO is not a safe partial state to arbitrarily convert back into an entity and save. Values absent from the DTO must be handled by a deliberately designed update flow.

In the example, `OrderExportRow` serves data exports. It cannot stand in for `PurchaseOrder`'s cancellation contract.

### "DTO equality is the same as business identity"

Records generate equality across all components. If the requirement is that each order appears once by `id`, express that rule using the order identifier.

Two rows with the same `id` but different values read at two points in time may not be equal under record equality. Conversely, a report DTO may not represent a single order at all for `id` to be used that way.

### "Adding all getters makes a view reusable longer"

A single interface covering every screen tends to accumulate fetched data and coupling over time. An overly tiny DTO that forces callers to fetch more data also causes friction.

Design contracts sized cleanly for a group of use cases with shared needs, name them clearly, and revisit when needs evolve. Do not minimize class count by hiding business distinctions.

### "Changing the return type works identically across all stores"

The same Commons declaration does not mean every query in JPA, MongoDB, or other stores shares the exact same projection, constructor-mapping, and relationship-handling capabilities.

When integrating, confirm the exact module, query form, and version. For multi-constructor DTOs, native queries, or aggregated results, verify the object-creation contract as well rather than only changing the generic parameter of `List`.

## 11. Practice: choosing and explaining

Using the order model from this lesson, work through each step:

1. Describe the data and behavior needed for cancellation, the paid orders list, and the export file.
2. Pick a read type for each use case; justify by responsibility rather than code brevity.
3. Declare `OrderListView`, `OrderExportRow`, and the corresponding query methods.
4. Keep CRUD's `findById` for workflows operating on entities.
5. Map the view to `OrderCard`; explain why response field names do not need to match domain properties at this step.
6. Use the dynamic projection method with `OrderExportRow.class`; note that query predicates and ordering remain unchanged.
7. Design a dedicated report row shape by status and currency instead of misusing an entity for aggregated results.
8. Identify how to fetch chunks if order counts grow large, rather than merely narrowing fields and loading everything.
9. List the metrics/evidence to inspect before concluding that a projection or DTO choice reduced read cost.

The code snippets and scenarios are design examples, not test or benchmark reports. The goal is a fitting contract at every boundary: the right object to execute business rules, sufficient data to fulfill reads, and a meaningful response structure for consumers.