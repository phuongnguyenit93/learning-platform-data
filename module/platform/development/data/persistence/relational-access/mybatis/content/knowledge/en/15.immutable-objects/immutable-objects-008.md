# Mapping Collections and Child Objects with Immutable Structure

An order typically contains customer information and multiple line items. In Java, we can represent that structure with an immutable object: fields are established at initialization, child objects are also immutable, and the list of line items does not allow additions or removals from the outside.

In MyBatis, this problem is harder than mapping one row into one object. The result of a JOIN is multiple flat rows, whereas the application needs a nested aggregate structure. To make the result truly immutable, you need to know when all data for the entire aggregate has been collected and when the final constructor may be invoked.

This lesson uses Java 17, MyBatis Mapper XML, and an order model to clarify how mapping works, version-dependent limits to verify, and an implementation approach with clear immutability boundaries.

## 1. Distinguishing Three Levels of Immutability

Suppose we declare:

```java
public record OrderView(Long id, List<OrderLine> lines) {}
```

A record only prevents reassigning the `lines` reference after initialization. It does not automatically freeze the list passed in:

```java
List<OrderLine> source = new ArrayList<>();
OrderView view = new OrderView(10L, source);
source.add(new OrderLine(100L, "BOOK-01", 2));

// view.lines() also sees the newly added element.
```

Separate three concepts:

| Protection level | What is protected | What is not yet protected |
| --- | --- | --- |
| `final` field or record component | Reference cannot be reassigned after constructor | Referenced object may still be mutable |
| Unmodifiable collection | Cannot add, remove, or replace elements through that collection | Elements inside may be mutable objects |
| Deeply immutable structure | Collection and all elements and child objects are immutable | Still must avoid types retaining mutable state internally |

`Collections.unmodifiableList(source)` only creates an unmodifiable view. If anyone still holds `source` and mutates it, the view still changes. `List.copyOf(source)` creates a result unaffected by subsequent changes to the source collection, yet it only copies element references. Therefore, `OrderLine` must also be immutable.

With elements like `Date`, arrays, or a DTO with setters, using `List.copyOf` alone still fails to achieve full immutability. Choose immutable types such as `LocalDate`, copy defensively when needed, and never expose mutable references through accessors.

## 2. Why Does a JOIN Not Match an Aggregate Constructor Directly?

Suppose the query returns:

| order_id | order_number | customer_id | customer_name | line_id | sku | quantity |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | ORD-10 | 7 | An | 101 | BOOK-01 | 2 |
| 10 | ORD-10 | 7 | An | 102 | PEN-02 | 3 |
| 11 | ORD-11 | 8 | Binh | NULL | NULL | NULL |

The application needs two orders:

```text
Order(10, ORD-10)
  customer = CustomerSnapshot(7, An)
  lines = [OrderLine(101, BOOK-01, 2), OrderLine(102, PEN-02, 3)]

Order(11, ORD-11)
  customer = CustomerSnapshot(8, Binh)
  lines = []
```

The first row does not yet have enough data to complete order 10. You must read the second row as well, recognize that they belong to the same parent, and only then know the full list of line items.

MyBatis supports `association`, `collection`, constructor mapping, and object identity via `id` in `resultMap`. However, combining them into a constructor accepting an immutable collection depends on configuration and the capabilities of the version in use. Do not assume that every `<collection>` configuration can simply be swapped for a `List` constructor parameter with identical behavior.

Some newer versions have specialized handling for collections in constructors. When choosing that approach, verify the exact MyBatis version, constructor mapping configuration, result ordering, and cases with empty collections or multiplied rows. This lesson chooses a more controllable approach: map each row to an immutable projection, group data with an internal accumulator, and construct the immutable aggregate last.

```mermaid
flowchart LR
    A[SQL JOIN] --> B[List of OrderRow]
    B --> C[Group by orderId]
    C --> D[Collect and validate line items]
    D --> E[Order constructor]
    E --> F[List.copyOf and immutable child objects]
```

## 3. Defining the Return Model

The following records reside in the `com.example.order` package; each public record is placed in its own Java file. The checks illustrate model invariants and can be adjusted for actual domain rules.

### 3.1. Immutable Child Objects

```java
package com.example.order;

import java.util.Objects;

public record CustomerSnapshot(Long id, String name) {
    public CustomerSnapshot {
        Objects.requireNonNull(id, "customer.id");
        Objects.requireNonNull(name, "customer.name");
    }
}
```

```java
package com.example.order;

import java.util.Objects;

public record OrderLine(Long id, String sku, int quantity) {
    public OrderLine {
        Objects.requireNonNull(id, "line.id");
        Objects.requireNonNull(sku, "line.sku");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

### 3.2. Aggregate Protecting the Collection Inside the Constructor

```java
package com.example.order;

import java.util.List;
import java.util.Objects;

public record Order(
        Long id,
        String number,
        CustomerSnapshot customer,
        List<OrderLine> lines) {

    public Order {
        Objects.requireNonNull(id, "order.id");
        Objects.requireNonNull(number, "order.number");
        Objects.requireNonNull(customer, "order.customer");
        lines = List.copyOf(Objects.requireNonNull(lines, "order.lines"));
    }
}
```

In a record's compact constructor, assigning `lines = ...` replaces the value that will be stored in the record component. After the constructor, the `lines()` accessor returns an unmodifiable list. The `OrderLine` and `CustomerSnapshot` elements also contain only immutable data.

`List.copyOf` rejects `null` elements. This is an appropriate choice if the model specifies that every element must be a valid line item. An order with no line items is represented by an empty list, not a list containing a `null` element.

## 4. Mapping SQL into a Flat Projection

### 4.1. Using Nullable Types at the SQL Boundary

```java
package com.example.order;

public record OrderRow(
        Long orderId,
        String orderNumber,
        Long customerId,
        String customerName,
        Long lineId,
        String lineSku,
        Integer lineQuantity) {
}
```

`lineQuantity` is `Integer` because columns on the right side of a `LEFT JOIN` can be `NULL`, even when the base table column is declared `NOT NULL`. Convert to `int` only after confirming a real line item exists.

The projection reflects the shape of the SQL result; the aggregate reflects application invariants. These two types can differ while keeping the mapping clear.

### 4.2. Mapper Declaration

```java
package com.example.order;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderQueryMapper {
    List<OrderRow> selectRowsByOrderIds(
            @Param("orderIds") List<Long> orderIds);
}
```

### 4.3. Explicit Constructor resultMap Declaration

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderQueryMapper">

    <resultMap id="orderRowMap"
               type="com.example.order.OrderRow"
               autoMapping="false">
        <constructor>
            <idArg name="orderId" column="order_id"
                   javaType="java.lang.Long"/>
            <arg name="orderNumber" column="order_number"
                 javaType="java.lang.String"/>
            <arg name="customerId" column="customer_id"
                 javaType="java.lang.Long"/>
            <arg name="customerName" column="customer_name"
                 javaType="java.lang.String"/>
            <arg name="lineId" column="line_id"
                 javaType="java.lang.Long"/>
            <arg name="lineSku" column="line_sku"
                 javaType="java.lang.String"/>
            <arg name="lineQuantity" column="line_quantity"
                 javaType="java.lang.Integer"/>
        </constructor>
    </resultMap>

    <select id="selectRowsByOrderIds" resultMap="orderRowMap">
        SELECT
            o.id       AS order_id,
            o.number   AS order_number,
            c.id       AS customer_id,
            c.name     AS customer_name,
            l.id       AS line_id,
            l.sku      AS line_sku,
            l.quantity AS line_quantity
        FROM orders o
        JOIN customers c ON c.id = o.customer_id
        LEFT JOIN order_lines l ON l.order_id = o.id
        WHERE
        <choose>
            <when test="orderIds != null and !orderIds.isEmpty()">
                o.id IN
                <foreach collection="orderIds" item="orderId"
                         open="(" separator="," close=")">
                    #{orderId}
                </foreach>
            </when>
            <otherwise>
                1 = 0
            </otherwise>
        </choose>
        ORDER BY o.id, l.id
    </select>
</mapper>
```

Key points to understand:

- Aliases are declared for every column, avoiding collisions between multiple columns named `id` or `name`.
- The order of arguments in XML matches `OrderRow`'s canonical constructor; `name` clarifies the meaning of each argument. The project must use a MyBatis version compatible with records and an appropriate constructor name resolution setup. Enabling `-parameters` during Java compilation is a recommended choice for ordinary constructor classes.
- `javaType` uses the exact wrapper types of the projection. Do not use primitive aliases if the constructor expects `Long` or `Integer`.
- `idArg` describes the field's identifying role in the result map. With this flat result, each SQL row still produces one `OrderRow`; MyBatis does not automatically group into `Order` merely because `idArg` is present.
- `orderId` values are bound using `#{...}`. Never concatenate a list of IDs into SQL via `${...}`.
- An empty or `null` ID list produces an empty result. This avoids `IN ()` syntax errors and prevents accidentally dropping the filter to read the whole table.
- `JOIN customers` expresses that a customer is required in this example. If the domain allows a missing customer, change the JOIN and redesign how missing data is represented at the model layer.

`ORDER BY o.id, l.id` establishes a stable order for the output and for the collection in each order. If the domain has `line_position`, order by that together with a stable tiebreaker key. Do not rely on natural table order or incidental execution-plan order.

## 5. Grouping Data Before Creating the Immutable Object

An accumulator is allowed to be mutable during processing, as long as it is never exposed outside the method. The critical boundary is that the aggregate is constructed only after all rows belonging to it have been collected.

```java
package com.example.order;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class OrderAssembler {
    private OrderAssembler() {
    }

    public static List<Order> assemble(List<OrderRow> rows) {
        Objects.requireNonNull(rows, "rows");
        Map<Long, Accumulator> groups = new LinkedHashMap<>();

        for (OrderRow row : rows) {
            Objects.requireNonNull(row, "row");
            Long orderId = Objects.requireNonNull(row.orderId(), "orderId");
            Accumulator accumulator = groups.computeIfAbsent(
                    orderId, ignored -> new Accumulator(row));
            accumulator.accept(row);
        }

        List<Order> orders = new ArrayList<>(groups.size());
        for (Accumulator accumulator : groups.values()) {
            orders.add(accumulator.freeze());
        }
        return List.copyOf(orders);
    }

    private static final class Accumulator {
        private final Long id;
        private final String number;
        private final CustomerSnapshot customer;
        private final Map<Long, OrderLine> linesById = new LinkedHashMap<>();

        private Accumulator(OrderRow first) {
            id = first.orderId();
            number = Objects.requireNonNull(first.orderNumber(), "orderNumber");
            customer = new CustomerSnapshot(
                    first.customerId(), first.customerName());
        }

        private void accept(OrderRow row) {
            if (!Objects.equals(id, row.orderId())
                    || !Objects.equals(number, row.orderNumber())
                    || !Objects.equals(customer.id(), row.customerId())
                    || !Objects.equals(customer.name(), row.customerName())) {
                throw new IllegalStateException(
                        "Conflicting parent data for order " + id);
            }

            if (row.lineId() == null) {
                if (row.lineSku() != null || row.lineQuantity() != null) {
                    throw new IllegalStateException(
                            "Child data without lineId for order " + id);
                }
                return;
            }

            Integer quantity = Objects.requireNonNull(
                    row.lineQuantity(), "lineQuantity");
            OrderLine line = new OrderLine(
                    row.lineId(), row.lineSku(), quantity);
            OrderLine previous = linesById.putIfAbsent(line.id(), line);

            if (previous != null && !previous.equals(line)) {
                throw new IllegalStateException(
                        "Conflicting data for line " + line.id());
            }
        }

        private Order freeze() {
            return new Order(
                    id, number, customer, new ArrayList<>(linesById.values()));
        }
    }
}
```

This code proactively handles cases a naive grouping loop easily misses:

1. `LinkedHashMap` preserves the first-seen order of orders and line items.
2. A `LEFT JOIN` row with no child produces an empty list.
3. Repeated parent data is verified, avoiding silently taking values from the first row when later rows conflict.
4. Line items are identified by `lineId`. If a JOIN causes the same line to appear multiple times with identical data, it enters the collection only once.
5. Same ID with different data causes an explicit error rather than being overwritten by the last row.
6. The `Order` constructor copies the collection. The outermost result list is also frozen.

Deduplication by ID is suitable when the collection represents a set of distinct child entities. If the domain allows multiple occurrences of the same object or repeated ordering is meaningful, use a key that identifies each occurrence. Do not apply deduplication mechanically to every `List`.

The grouping logic above does not require rows of the same parent to be contiguous, since it keeps a map for the entire result set. Memory usage scales with the number of parents and children read. For bounded-memory streaming processing, design a different algorithm that guarantees SQL orders contiguously by parent and emits each aggregate only when its group finishes.

### Usage in a Service

```java
public List<Order> findOrders(List<Long> orderIds) {
    if (orderIds == null || orderIds.isEmpty()) {
        return List.of();
    }
    return OrderAssembler.assemble(
            orderQueryMapper.selectRowsByOrderIds(orderIds));
}
```

If using plain MyBatis, manage `SqlSession` with an appropriate read scope such as `try-with-resources`. If integrating Spring Boot and MyBatis-Spring, call the Spring-managed mapper; for an operation involving multiple reads that must be consistent, place transaction boundaries on the service.

## 6. When Is Direct Constructor Mapping of a Child Object Reasonable?

A one-to-one child object is usually simpler than a collection because all of its required data can sit on the same row. For example, a projection containing only the order and customer information:

```java
public record OrderHeader(
        Long id,
        String number,
        CustomerSnapshot customer) {
}
```

You can define a constructor result map for the child, then reference it from the parent's constructor argument:

```xml
<resultMap id="customerSnapshotMap"
           type="com.example.order.CustomerSnapshot"
           autoMapping="false">
    <constructor>
        <idArg name="id" column="id" javaType="java.lang.Long"/>
        <arg name="name" column="name" javaType="java.lang.String"/>
    </constructor>
</resultMap>

<resultMap id="orderHeaderMap"
           type="com.example.order.OrderHeader"
           autoMapping="false">
    <constructor>
        <idArg name="id" column="order_id" javaType="java.lang.Long"/>
        <arg name="number" column="order_number"
             javaType="java.lang.String"/>
        <arg name="customer" javaType="com.example.order.CustomerSnapshot"
             resultMap="customerSnapshotMap" columnPrefix="customer_"/>
    </constructor>
</resultMap>
```

The corresponding query must return the aliases `order_id`, `order_number`, `customer_id`, `customer_name`. In the child result map, `id` and `name` are unprefixed names; `columnPrefix` prepends `customer_` when used from the parent. Do not both write `customer_id` in the child map and add the same prefix on the parent, as that can look up `customer_customer_id` by mistake.

This example assumes the customer always exists. For an optional association, decide explicitly whether `null` is accepted by the parent constructor, and test how the MyBatis version in use handles all child columns being `NULL`. Settings for creating an instance on an empty row can affect the outcome; do not let a child object with all-`null` fields appear unexpectedly.

Direct constructor mapping fits when the data shape is clear and invariants are satisfied at instantiation time. Flat projection plus an assembler remains useful when there are multiple validation rules, multiple optional associations, or a need to merge data from multiple queries.

## 7. Common Ways Immutability or Data Is Lost

### 7.1. Freezing a Collection Before MyBatis Finishes Populating It

With collection mapping approaches that instantiate an object and then append elements, the following constructor can sever the link to the collection the mapper is populating:

```java
public Order(Long id, List<OrderLine> lines) {
    this.id = id;
    this.lines = List.copyOf(lines);
}
```

The constructor above is right for an immutable class when called with a complete list. The issue lies in when it is called: if the passed-in list has only partial data and the mapper keeps mutating the source list afterward, the copy inside `Order` never receives the rest.

Another variant is supplying an unmodifiable collection when the mapping mechanism needs to call `add`. That can throw `UnsupportedOperationException`. Do not fix this by silently stripping immutability from the domain; use an accumulation layer, or a constructor collection configuration verified to be properly supported on your project's version.

### 7.2. Relying on Setters or Reflection as the Contract of an Immutable Model

A class without setters is not truly immutable if the mapper still relies on field injection after the constructor. Records have final fields and specific constraints; do not design around assuming MyBatis will always be able to write to every private final field via reflection.

For immutable types, declare explicit constructor mapping or an appropriate object creation strategy. `ObjectFactory` can assist with instantiation in custom cases, though merely creating an instance does not solve collection completion timing or aggregate invariants.

### 7.3. Lazy Loading Associations or Collections of an Immutable Domain

Lazy loading requires deferring data retrieval and typically involves proxies. Records are final; many class-proxying mechanisms do not apply directly. Moreover, an object that looks complete yet triggers queries later can complicate session lifecycles and expectations around point-in-time snapshots.

If the returned result is an immutable snapshot, complete all queries and assembly before returning. If on-demand loading is needed, design a separate query API rather than hiding fetches inside a snapshot's collection.

### 7.4. Using Constructor Nested Selects While Ignoring Query Count

A constructor argument can be populated via an appropriate nested select. That does not mean the cost of reading many parents will be low: one parent query plus one child query per parent can still become N+1.

Caching can reduce some repeated reads, yet it is not proof that the design avoids N+1. Measure executed statement counts with data containing many distinct parents. When choosing a nested select, check both collection completeness before freezing and actual query cost.

## 8. Two Batched Queries for Large Datasets

A large JOIN can repeat parent data many times. When loading two independent collections together, such as 5 line items and 4 tags, a single order can generate 20 rows. Deduplicating in Java only fixes the result shape; it does not eliminate the cost of transferring and processing the multiplied rows.

An often clearer alternative is:

1. Query a page of orders along with one-to-one data.
2. Collect the parent IDs on the page; if the page is empty, finish.
3. Query all line items using `WHERE order_id IN (...)`.
4. If there is another collection, read it with a separate batched query.
5. Group children by parent ID, then build each immutable aggregate with its complete list.

This approach supports parent-level pagination and avoids N+1. For database bind-parameter limits, split the ID list into batches of suitable size. Never concatenate IDs into a SQL string to work around the limit.

When page order is determined by creation date or ranking score, preserve the parent order from the page query. An `IN (...)` query does not guarantee returning rows in the order of input IDs.

Two queries also introduce a consistency requirement. If data changes between reading parents and reading children, the snapshot may not reflect a single point in time. Transactions and isolation levels must match domain requirements and the database engine in use. `@Transactional(readOnly = true)` by itself does not guarantee every database engine and every isolation level provides the same snapshot across multiple statements.

### Avoid Paginating Directly Over JOIN Rows

Putting `LIMIT 10` on a JOIN result usually limits to 10 result rows, not 10 orders. A multi-line order can be cut in half; the constructor still creates an object, yet its collection will be missing data.

Paginate the parent list first and then read children for those IDs, or use a subquery/CTE to paginate parents before joining. Page boundaries must be based on the aggregate being returned.

## 9. Testing at Both Boundaries

Test both SQL-to-projection mapping and projection-to-immutable-model assembly. Testing only the assembler method does not catch wrong column aliases, wrong constructor selection, or `NULL` behavior from the JDBC driver.

| Case | Expectation to verify |
| --- | --- |
| One parent with two children | One aggregate, two line items with right data and order |
| Two parents, one without children | Two aggregates; empty parent's collection is `[]` |
| Same child row repeated by JOIN | Deduplicated by chosen key, no duplicate entries added |
| Same child ID with conflicting data | Explicit error per assembler policy |
| Conflicting parent data across rows | Does not silently take first or last row |
| `lineId` present but quantity missing | Data error, does not turn `NULL` into 0 |
| Required association missing | Caught by mapping or invariant |
| Empty input ID list | Empty result, does not scan entire table |
| Source collection mutated after constructor | Aggregate retains its created contents |
| Attempt to mutate returned collection | Blocked |
| Data spanning multiple pages | No aggregate has a truncated collection |

Example testing defensive copying with JUnit 5:

```java
@Test
void orderMustOwnAnImmutableSnapshotOfItsLines() {
    List<OrderLine> source = new ArrayList<>();
    source.add(new OrderLine(101L, "BOOK-01", 2));

    Order order = new Order(
            10L, "ORD-10", new CustomerSnapshot(7L, "An"), source);

    source.clear();

    assertEquals(1, order.lines().size());
    assertThrows(UnsupportedOperationException.class,
            () -> order.lines().add(new OrderLine(102L, "PEN-02", 3)));
}
```

For MyBatis integration tests, use the real mapper configuration and a database behaving compatibly with the deployment environment. Test at least a parent with multiple children and a `LEFT JOIN` with no children. If choosing direct constructor collection mapping, add cases with interleaved parents, repeated identical IDs, prefixed aliases, and the result ordering settings the project uses.

Count SQL statements when testing nested select or batched loading strategies. Measure both returned data and query count; a correct result can still be produced with excessive database round trips.

## 10. Choosing a Strategy by Data Structure

| Structure to read | Suitable starting strategy | Things to watch |
| --- | --- | --- |
| Flat immutable object | Constructor resultMap | Column names, argument types, `NULL`, and right constructor |
| Parent and one-to-one immutable child | Nested constructor via resultMap | Prefixes, optional associations, invariants |
| Parent and one immutable collection | Flat projection then assembler | Child identity, empty rows, order, and memory |
| Page of parents with multiple collections | Read parents then batch-read children | Consistency, parameter limits, page order |
| Directly supported constructor collection | Use exact version's config and integration tests | Constructor invocation timing, data completeness, grouping |

`resultOrdered="true"` is a promise about data ordering for certain nested-result processing mechanisms; it does not sort SQL on the application's behalf and does not turn a mutable model into an immutable one. Only enable it when the query truly guarantees each parent's rows are grouped as MyBatis requires.

MyBatis caching does not create immutability either. An unmodifiable collection can still contain mutable elements, and an object with setters can still be mutated by callers. Ensure the immutable contract of your Java types first, then evaluate object sharing scope and cache configuration in the application.

## 11. Key Takeaways

- Immutability must extend to collections, elements, and all exposed child objects.
- An aggregate's constructor must receive complete data; a list holding only the first element is not yet the final collection of a JOIN result.
- Constructor mapping of a one-to-one object and constructor mapping with collections are two problems of different complexity.
- SQL projections can use nullable wrappers, while domain models can require data after validation.
- A mutable accumulator kept private during reading is a sensible tool for producing immutable results.
- Aliases, identifying keys, ordering, empty associations, pagination, and query counts are all part of mapping correctness.
- If choosing MyBatis's direct constructor collection mapping capability, verify it on your actual version and configuration via integration tests.
