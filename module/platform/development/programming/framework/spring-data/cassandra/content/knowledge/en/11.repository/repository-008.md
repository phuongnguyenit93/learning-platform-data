# Optional, Lists, and Missing Results in Spring Data Cassandra Repositories

## 1. Why Do Repository Return Types Matter?

In **Spring Data Cassandra**, repositories let Java applications access **Apache Cassandra** through entity mapping and CQL queries. Choosing the right return type is not merely a Java syntax detail: it expresses **whether a query expects one or multiple rows**, **whether finding no data is normal**, and **how the application should respond**.

For example, an order system provides two features:

- **View order details by ID:** a valid ID might not exist yet, may have been deleted, or may have expired. The natural Java result is `Optional<OrderRow>`.
- **View a customer's events on a given day:** that day might have no events yet. The natural result is an **empty** `List<CustomerEventRow>`, not a placeholder record or an error.

This lesson belongs to the **Repository** chapter, topic **"Optional, Lists, and Missing Results"** of the `SPRING_DATA_CASSANDRA` module. Beyond repositories, the same principles apply when using `CassandraTemplate`, direct CQL queries, or building REST APIs. They must go hand in hand with Cassandra's query-driven table design, partition keys, consistency, paging, and performance characteristics.

**After this lesson, you should be able to:**

1. Distinguish `Optional<T>`, `List<T>`/`Iterable<T>`, `null` values, and data-access exceptions.
2. Choose return types based on a query's valid result cardinality rather than guessing from method names.
3. Handle `Optional.empty()` and empty lists properly in the service/API layer.
4. Avoid masking timeouts, connection failures, missing permissions, or mapping errors as "not found".
5. Explain why Cassandra is ill-suited to unbounded list queries, arbitrary searches, or `OFFSET`-style pagination.
6. Write tests covering 0, 1, and multiple rows as well as distributed failure cases.

## 2. Four Result Categories That Must Not Be Confused

| Case | Java Type / Representation | Interpretation |
| --- | --- | --- |
| Single-row lookup **finds** a match | `Optional.of(entity)` | Matching row was read |
| Single-row lookup finds **no** match | `Optional.empty()` | Query completed; no row returned from that read's perspective |
| Multi-row query finds **no** matches | `List.of()` or equivalent empty list | Query completed with a result set of size 0 |
| A column in a row has a missing value | `entity.getNote() == null` if the field is nullable | **The row exists**, but one field has no value |
| Network failure, timeout, bad query, broken mapping | **Exception** | No valid result exists to conclude data is absent |

**Conclusion:** `Optional.empty()` and an empty `List` are **successful query-level outcomes**. Exceptions mean **the operation could not complete as intended**. Never turn every exception into "empty".

For standard repositories, `findById(id)` returns `Optional<T>`. For custom list-reading methods, you can choose `List<T>` or a collection type supported by your Spring Data Cassandra version. Those types express a clearer contract than returning an ambiguous `Object` or `null`.

## 3. Design Tables Around Queries Before Choosing Return Types

Suppose an application requires two access patterns:

1. `findById(orderId)`: find **one order** by `order_id`.
2. `findRecentEvents(customerId, day)`: fetch up to 20 events **for one customer on one day**, newest first.

Two different needs call for two appropriate tables:

~~~sql
-- Look up one order by unique identifier.
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    note text
);

-- Look up a list of events within a known partition.
CREATE TABLE events_by_customer_day (
    customer_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((customer_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

**Key explanation:**

- `orders_by_id.order_id` is the orders table's partition key; one ID matches at most one row.
- `events_by_customer_day` has a **composite partition key** `(customer_id, event_day)`; each day for each customer is a logical partition.
- `occurred_at` and `event_id` are **clustering columns**, identifying individual events and ordering within the partition.
- `event_id` distinguishes events occurring at the same timestamp.
- Partitioning by day is only an illustrative choice: measure traffic and partition size. A customer generating millions of events per day may need smaller buckets.

Corresponding queries:

~~~sql
-- Not found: returns 0 rows; found: at most 1 row.
SELECT * FROM orders_by_id
WHERE order_id = ?;

-- No events: returns 0 rows; may return multiple rows, up to 20.
SELECT * FROM events_by_customer_day
WHERE customer_id = ? AND event_day = ?
LIMIT 20;
~~~

**Never infer** that because a Java method returns `List<T>`, Cassandra can scan, filter, or sort arbitrarily. The CQL query still requires a key-based access path or a specifically chosen and verified indexing capability. Repositories only create a programming abstraction over Cassandra; they do not turn it into a relational database with arbitrary `JOIN`s and `OFFSET`s.

## 4. Optional<T>: A Single-Row Result That May Be Absent

### 4.1. Simple Entity and Repository

Entity class mapping `orders_by_id`:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderRow {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("state")
    private String state;

    @Column("note")
    private String note;

    protected OrderRow() { }

    public OrderRow(UUID orderId, UUID customerId, String state, String note) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.state = state;
        this.note = note;
    }

    public UUID getOrderId() { return orderId; }
    public UUID getCustomerId() { return customerId; }
    public String getState() { return state; }
    public String getNote() { return note; }
}
~~~

Repository:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderRow, UUID> {
    // findById(UUID id) is inherited from the CRUD repository.
}
~~~

`findById(...)` represents a **lookup by the full primary key**. Example:

~~~java
UUID orderId = UUID.fromString(
    "11111111-1111-4111-8111-111111111111"
);

Optional<OrderRow> result = orderRepository.findById(orderId);

if (result.isPresent()) {
    System.out.println(result.get().getState());
} else {
    System.out.println("Order not found");
}
~~~

This snippet assumes `orderRepository` is injected and `java.util.Optional` is imported. It illustrates presence checking; in service code you normally use `map(...)`, `orElseThrow(...)`, or `orElseGet(...)` rather than calling an unchecked `get()`.

### 4.2. Optional Operations You Should Know

| Usage | Meaning | When to Use |
| --- | --- | --- |
| `optional.map(OrderRow::getState)` | Transforms the value if present; stays `Optional.empty()` if absent | Extracting a property or mapping entity to DTO |
| `optional.flatMap(...)` | Chains into another `Optional` without nesting two `Optional` layers | Next step may also yield no result |
| `optional.filter(predicate)` | Keeps the value only if the predicate holds | Post-lookup conditional checks |
| `optional.orElse(defaultValue)` | Returns default value if empty | Cheap, pre-existing fallback value |
| `optional.orElseGet(supplier)` | **Lazily** produces default value if empty | Expensive fallback value |
| `optional.orElseThrow(supplier)` | Throws a business exception if empty | Case where the order is mandatory |
| `optional.ifPresent(consumer)` | Runs an action when present | Simple side effect with no return value |

Example mapping to a DTO in the service layer:

~~~java
public Optional<OrderSummary> findSummary(UUID orderId) {
    return orderRepository.findById(orderId)
        .map(row -> new OrderSummary(
            row.getOrderId(), row.getState()
        ));
}
~~~

`OrderSummary` is an application DTO. When the order does not exist, `findSummary` returns `Optional.empty()` without fabricating a dummy DTO with `orderId = null`.

**Note on `orElse`:** the argument to `orElse(expensiveFallback())` is evaluated **even when the Optional is non-empty**, because Java evaluates method arguments before invocation. If the fallback is costly, use `orElseGet(() -> expensiveFallback())`.

### 4.3. Do Not Abuse get(), null, or Placeholder Objects

Patterns to avoid:

~~~java
// Risks NoSuchElementException when the row is missing:
OrderRow a = orderRepository.findById(orderId).get();

// Masks "does not exist" with a fabricated row:
OrderRow b = orderRepository.findById(orderId)
    .orElse(new OrderRow(orderId, null, "UNKNOWN", null));

// When using Optional for a single-row contract, avoid returning null:
Optional<OrderRow> c = null;
~~~

`NoSuchElementException` from calling `Optional.get()` on an empty Optional should not be your default way to signal "order not found". A dummy row can also accidentally be written back to Cassandra or mislead callers into thinking real data exists.

**Principle:** use `Optional` for **potentially absent return values**, not to hide invalid data. On Spring Data mapped entities, avoid wrapping every stored field in `Optional<T>`; handle column `null`/absence according to domain semantics and converters.

## 5. List<T>: A Multi-Row Result That May Be Empty

### 5.1. Composite Key Class for the Events Table

For `events_by_customer_day`, a row requires all partition key and clustering columns:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class CustomerEventKey implements Serializable {
    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    protected CustomerEventKey() { }

    public CustomerEventKey(
            UUID customerId, LocalDate eventDay,
            Instant occurredAt, UUID eventId) {
        this.customerId = Objects.requireNonNull(customerId);
        this.eventDay = Objects.requireNonNull(eventDay);
        this.occurredAt = Objects.requireNonNull(occurredAt);
        this.eventId = Objects.requireNonNull(eventId);
    }

    public UUID getCustomerId() { return customerId; }
    public LocalDate getEventDay() { return eventDay; }
    public Instant getOccurredAt() { return occurredAt; }
    public UUID getEventId() { return eventId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CustomerEventKey)) return false;
        CustomerEventKey that = (CustomerEventKey) other;
        return Objects.equals(customerId, that.customerId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(occurredAt, that.occurredAt)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(customerId, eventDay, occurredAt, eventId);
    }
}
~~~

**All four key components are required** in `equals/hashCode` because rows in the same partition can differ by `occurred_at` or `event_id`. With CQL `timestamp`, normalize `Instant` precision to **milliseconds** before using it as a key if round-trip Java ↔ Cassandra comparisons are needed.

### 5.2. Entity and List-Returning Repository

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_customer_day")
public class CustomerEventRow {
    @PrimaryKey
    private CustomerEventKey key;

    @Column("event_type")
    private String eventType;

    protected CustomerEventRow() { }

    public CustomerEventRow(CustomerEventKey key, String eventType) {
        this.key = key;
        this.eventType = eventType;
    }

    public CustomerEventKey getKey() { return key; }
    public String getEventType() { return eventType; }
}
~~~

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface CustomerEventRepository
        extends CassandraRepository<CustomerEventRow, CustomerEventKey> {

    @Query("SELECT * FROM events_by_customer_day " +
           "WHERE customer_id = ?0 AND event_day = ?1 LIMIT 20")
    List<CustomerEventRow> findRecentEvents(
        UUID customerId, LocalDate eventDay
    );
}
~~~

The `@Query` annotation here illustrates a **concrete CQL query with the full partition key**. The two parameters `?0` and `?1` are bound positionally; Spring Data Cassandra supports query declaration styles depending on version, so check your project's Spring Data API and run integration tests.

Because the table orders by `occurred_at DESC`, this query returns the newest events **within the specified customer and day partition**. `LIMIT 20` caps the query's total rows, avoiding accidentally loading an entire history into a Java list. It does **not** fetch the entire history, nor does it create second-page pagination.

### 5.3. An Empty List Is a Valid Outcome

~~~java
List<CustomerEventRow> events =
    customerEventRepository.findRecentEvents(customerId, day);

if (events.isEmpty()) {
    // No matching events at read time.
    return List.of();
}

return events.stream()
    .map(row -> toResponse(row))
    .toList();
~~~

This snippet sits inside a method returning `List<EventResponse>`, assuming `customerId`, `day`, and `toResponse(...)` exist; `Stream.toList()` requires a supporting Java version. When a valid list query finds no rows, standard Spring Data repositories return an **empty collection**; your API should preserve that contract instead of returning `null`.

In general service code:

- **Single record:** `Optional<OrderRow>`, missing is `Optional.empty()`.
- **Multiple records:** `List<CustomerEventRow>`, missing is `[]`.
- Avoid `Optional<List<CustomerEventRow>>` for ordinary list queries: it creates both "absent list" and "empty list", whereas most business logic has no use for two distinct empty states.
- Avoid turning an empty list into a "placeholder" entity with a `null` key.

**Version note:** inherited CRUD methods may return `Iterable<T>` rather than `List<T>` depending on the repository interface and Spring Data version. For instance, `findAllById(ids)` typically returns `Iterable<T>`, and IDs without data are not represented as `Optional.empty()` placeholders in the result. When you must preserve exact input ordering or per-ID absence, build the keyed result structure in the service layer.

## 6. Absence Differs from Null Columns, Expired Data, or Access Errors

### 6.1. Row Does Not Exist

Given the query:

~~~sql
SELECT order_id, state, note
FROM orders_by_id
WHERE order_id = ?;
~~~

If Cassandra returns **0 rows**, the repository returns `Optional.empty()`. Yet that outcome reflects only **that read under its consistency level**. Do not conclude that the ID "never existed on any replica" or "can never appear".

### 6.2. Row Exists, One Field Is Null

For example, an order exists without a note yet:

~~~text
order_id = 11111111-1111-4111-8111-111111111111
state    = CREATED
note     = null
~~~

The result can be **`Optional.of(OrderRow)`**, with `order.getNote() == null`. These are two different levels of meaning: one at the **row** level, one at the **column** level.

If you need to represent "no note yet" in an API, design a DTO with a nullable field or explicit business status. Never assume that because one column is `null`, the whole row becomes `Optional.empty()`.

### 6.3. TTL, DELETE, and Tombstones

Cassandra supports **TTL** and delete operations. After data expires or is deleted, reads matching the condition no longer return that row; the repository receives an empty result. In storage, deletion markers (**tombstones**) may remain for a period and get cleaned up during compaction per Cassandra's rules.

This does not mean the repository surfaces tombstones as a "deleted" entity. If business logic must distinguish **never created**, **deleted**, and **expired**, design explicit status/audit attributes rather than expecting `Optional.empty()` to explain the cause.

### 6.4. Errors and Uncertain Outcomes in a Distributed System

| Situation | Right Way to Handle |
| --- | --- |
| Valid query returns 0 rows | `Optional.empty()` or empty list |
| CQL query has wrong key/type or missing table | Fix query/schema; record the exception |
| Client cannot connect to suitable nodes | Handle infrastructure error; do not report "not found" |
| `ReadTimeout` or `Unavailable` | Handle via retry/timeout and consistency policies |
| Mapping/converter error | Fix entity mapping/data or migration; do not turn into empty |
| Insufficient read permissions | Handle authorization error; do not substitute empty results |
| `WriteTimeout` right before reading | Prior write state may be uncertain; apply idempotency/reconciliation |

**Critical mistake:** catching every `Exception` and returning `Optional.empty()`. Doing so hides cluster failures and can cause HTTP endpoints to return **404 Not Found** when the data actually exists. Services should let technical errors flow through appropriate classification, logging, and response handlers.

## 7. Service Layer: Unifying Data Contracts

Repositories access data, while **services** interpret business meaning. There are two clean patterns for single-row lookups.

### 7.1. Returning Optional for Callers to Decide

~~~java
@Service
public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    public Optional<OrderRow> findById(UUID id) {
        Objects.requireNonNull(id, "id");
        return orders.findById(id);
    }
}
~~~

This snippet requires importing `@Service`, `Optional`, `Objects`, and `UUID`. `Objects.requireNonNull` makes explicit that a **null ID is invalid input**, never to be turned into `Optional.empty()`. Normally, passing a null ID to a repository triggers `IllegalArgumentException` per Spring Data's API contract.

### 7.2. Throwing a Business Exception When Required

~~~java
public OrderRow requireOrder(UUID orderId) {
    return orders.findById(orderId)
        .orElseThrow(() -> new OrderNotFoundException(orderId));
}
~~~

`OrderNotFoundException` is an **application-defined** exception class. This fits cases where subsequent business steps cannot proceed without the order. Never throw exceptions for **normal empty lists**, such as a customer having zero events on a given day.

**Do not mechanically call `existsById` before `findById`**: two separate queries double round trips and still leave a race condition (the row can change between reads). When you need the data, reading directly with `findById` is usually better; `existsById` fits cases where you only need a presence check and have evaluated its cost.

### 7.3. List-Reading Methods Preserve Empty Results

~~~java
public List<CustomerEventRow> recentEvents(UUID customerId, LocalDate day) {
    Objects.requireNonNull(customerId, "customerId");
    Objects.requireNonNull(day, "day");
    return customerEventRepository.findRecentEvents(customerId, day);
}
~~~

No data → empty list. If a special use case strictly mandates at least one event, the service can **explicitly enforce that rule**; the repository does not know business rules on its own.

## 8. REST API: 404 for a Single Resource, 200 [] for a List

For REST APIs, a clean convention is:

| HTTP Request | Case | Illustrative Response |
| --- | --- | --- |
| `GET /orders/{orderId}` | Order exists | `200 OK` and order JSON |
| `GET /orders/{orderId}` | Row not found | `404 Not Found` |
| `GET /customers/{customerId}/events?day=...` | Events exist | `200 OK` and JSON array |
| `GET /customers/{customerId}/events?day=...` | No events | `200 OK` and `[]` |
| Any request | Cassandra timeout/connection error | Appropriate infrastructure error response, typically 5xx; never disguise as 404 or 200 `[]` |

Concise controller example:

~~~java
@RestController
public class OrderController {
    private final OrderQueryService orderService;

    public OrderController(OrderQueryService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/orders/{id}")
    public ResponseEntity<OrderResponse> getOrder(@PathVariable UUID id) {
        return orderService.findById(id)
            .map(row -> ResponseEntity.ok(
                new OrderResponse(row.getOrderId(), row.getState())
            ))
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

`OrderResponse` is an application-defined DTO. The code requires importing Spring Web annotations/controller classes, `UUID`, and `ResponseEntity`. Mapping entities to DTOs lets the API control exposed fields rather than leaking every stored column.

For the list endpoint:

~~~java
@GetMapping("/customers/{id}/events")
public List<EventResponse> getEvents(
        @PathVariable UUID id,
        @RequestParam LocalDate day) {
    return eventService.recentEvents(id, day).stream()
        .map(this::toResponse)
        .toList();
}
~~~

This illustrates a controller method backed by `eventService` and a `toResponse` mapper. When there are no rows for the input, the method returns **`[]`** instead of throwing an error. For larger APIs, you can return a wrapper containing `items` and `nextPageToken`; when there are no items, `items: []`, while any next token depends on actual paging state.

**Note:** the **404/200** convention is an API design choice, not a rule imposed by Cassandra. Access-control policies, resource-hiding requirements, or special domain states may call for different conventions; document and apply them consistently.

## 9. Optional and List Do Not Replace Pagination

### 9.1. Why Must Queries Be Bounded?

Suppose a customer generates millions of events. An **unbounded** repository list read can increase:

- Rows transferred over the network.
- Memory and CPU spent decoding entities and converting data.
- Endpoint latency and timeout risk.
- Tombstones traversed when data uses TTL or heavy deletes.

`List<T>` is an **in-memory result container**, not an incremental query mechanism. `LIMIT 20` in the example protects a single read, yet fetching the **next page** requires a real paging mechanism.

### 9.2. Cassandra Paging Uses State, Not OFFSET

The Java driver/Cassandra uses **paging state** to resume a query where it left off. It does not have semantics like "skip 1,000,000 rows and take the next page" via `OFFSET`. In Spring Data Cassandra, depending on version, repositories can support `Slice<T>` and state-based paging APIs; if exposing cursors to clients, verify the exact driver/repository API and paging-state authorization.

~~~mermaid
flowchart LR
    A[Client requests list] --> B[CQL with partition key + limit]
    B --> C[Current page: items]
    C --> D{Next paging state exists?}
    D -->|Yes| E[Return nextPageToken per API contract]
    E --> F[Client requests next page]
    F --> B
    D -->|No| G[Done: no more pages]
~~~

**Avoid confusion:**

1. **An empty list** does not by itself explain whether a next page exists; inspect paging metadata per the API in use.
2. **`LIMIT 20`** caps total rows for *one query*; it does not generate a second page automatically.
3. **Paging state** must stay bound to the exact same query and parameters; never reuse one customer/day's token for another customer/day.
4. The dataset **can change between reads**. Paging does not automatically provide an immutable snapshot under concurrent writes/deletes.
5. `Page<T>` with total pages/elements normally requires counting data; on Cassandra, counting a large dataset can be very expensive. If you only need "is there a next page?", prefer `Slice<T>` or cursor continuation when supported.

If a problem requires random jumps to page N plus exact total counts under heavy load, revisit product requirements and data models instead of forcing Cassandra to act like a relational query with `OFFSET`.

## 10. Most Common Confusion: Single-Row, Multi-Row, Count, and Existence Return Types

| Need | Suggested Contract | Notes |
| --- | --- | --- |
| Lookup by **full primary key** | `Optional<T> findById(ID)` | Can be empty; aligns with key access path |
| Fetch multiple rows by partition key | `List<T>` or suitable collection type | Can be empty; requires limits/paging |
| Check existence by ID | `boolean existsById(ID)` | Do not replace `findById` when you need the actual data |
| Read multiple IDs at once | `Iterable<T> findAllById(ids)` per repository API | Missing IDs may be omitted from the collection without positional slots |
| Return a direct entity `T` from a single query | Usable per contract/version | Handle `null`/nullability and multi-row exceptions; `Optional<T>` is usually preferred |
| Query by a non-key attribute | No efficient API by default | Requires a suitable table/index/access path |
| Read a large dataset by page | `Slice<T>`/cursor per version support | Never fetch everything and slice the list in Java |
| Count an entire large table | Avoid careless `count()` | On Cassandra, counting/scanning can be very costly |

**A query returning at most one row does not always mean the query is sound.** For example, fetching a `List` and calling `get(0)` after a partition-less scan does not turn it into a safe lookup. When a method expects exactly one row while the underlying query could return many, redesign conditions, ordering, and result bounds; single-result APIs may throw errors if result cardinality violates the contract.

With `findBy...` derived query methods, Spring Data can generate CQL from entity properties, yet **it does not guarantee the generated CQL will be accepted or perform efficiently in Cassandra** for arbitrary field names. Always verify partition keys, clustering, indexes, and the actual CQL.

## 11. Consistency and the Meaning of "Not Found"

In a distributed system, "query succeeded with no rows" depends on **read timing, replica state, consistency level, and applied mutations**. Distinguish carefully:

- **No row in the read result:** the repository returns empty per contract.
- **Read failed due to insufficient replicas or timeout:** an exception; no valid result exists to conclude absence.
- **Data was just written at low consistency:** a subsequent read may not yet see every update as business logic expects.
- **Data was deleted or TTL-expired:** the row no longer appears; distinguishing the cause requires separate audit/status tracking.

For example, take a keyspace with **replication factor 3** in one datacenter. With `LOCAL_QUORUM`, reads and writes require responses from a quorum of local replicas (typically **2 out of RF=3**). This alters request guarantees and costs, yet you must never describe every read as strictly linearizable or immune to transient states. Choose consistency for the **business domain** and test under load and replica failures.

**Especially for APIs:** never retry infinitely just trying to turn `Optional.empty()` into a populated result, and never turn `ReadTimeout` into empty. If requirements demand seeing newly written data immediately, clarify the read-after-write contract, consistency level, and write confirmation flow.

## 12. Testing All Return States Thoroughly

Test **Java contracts**, **mapping/CQL**, and **Cassandra failure behavior** separately. Mocking repositories verifies service logic, yet does not prove Cassandra permits the query.

### 12.1. Service Unit Tests with Optional

~~~java
@Test
void missingOrderReturnsEmpty() {
    UUID id = UUID.randomUUID();
    when(orderRepository.findById(id)).thenReturn(Optional.empty());

    Optional<OrderRow> result = orderService.findById(id);

    assertTrue(result.isEmpty());
}

@Test
void existingOrderIsReturned() {
    UUID id = UUID.randomUUID();
    OrderRow row = new OrderRow(id, UUID.randomUUID(), "CREATED", null);
    when(orderRepository.findById(id)).thenReturn(Optional.of(row));

    Optional<OrderRow> result = orderService.findById(id);

    assertTrue(result.isPresent());
    assertEquals("CREATED", result.orElseThrow().getState());
    assertNull(result.orElseThrow().getNote());
}
~~~

This example uses JUnit 5 and Mockito; `orderService`/`orderRepository` must be constructed or injected appropriately in the test. `Optional.isEmpty()` requires Java 11 or later. The test explicitly checks that **a row with `note = null`** differs from **no row**.

### 12.2. Testing Empty Lists

~~~java
@Test
void noEventsReturnsEmptyList() {
    UUID customerId = UUID.randomUUID();
    LocalDate day = LocalDate.of(2026, 11, 25);

    when(eventRepository.findRecentEvents(customerId, day))
        .thenReturn(List.of());

    List<CustomerEventRow> events =
        eventService.recentEvents(customerId, day);

    assertNotNull(events);
    assertTrue(events.isEmpty());
}
~~~

This mock test verifies **the service does not convert an empty list into `null` or an exception**. For controllers, add HTTP tests: GET on a missing ID returns 404; GET on a valid list with no rows returns 200 and JSON `[]`.

### 12.3. Testing That Errors Do Not Become "Not Found"

~~~java
@Test
void databaseFailureMustNotLookLikeMissingOrder() {
    UUID id = UUID.randomUUID();
    when(orderRepository.findById(id))
        .thenThrow(new IllegalStateException("Simulated database failure"));

    assertThrows(IllegalStateException.class,
        () -> orderService.findById(id));
}
~~~

This is a **simulated service-layer failure**, not a real Cassandra exception class. It verifies something crucial: the service does not swallow every exception and return `Optional.empty()`. In integration/fault-injection tests, verify how the application maps driver/framework errors to proper infrastructure error responses instead of returning a false 404.

### 12.4. Integration Tests with Cassandra

On a test cluster/keyspace:

1. Create `orders_by_id` and `events_by_customer_day` with matching schemas.
2. For an unwritten `orderId`, call `findById`: expect `Optional.empty()`.
3. Write an order with `note = null`, read it back: `Optional` holds the entity while `note` remains null.
4. Create two customers with events across different days. Query a `(customer_id, event_day)` pair with no data: receive an empty list.
5. Write 25 events in the same partition, query with `LIMIT 20`: receive **at most 20 rows** in clustering order; do not assume the query returned all events.
6. Verify two events sharing the same `occurred_at` with different `event_id` exist independently.
7. Trigger deletes/TTLs on test data and observe how read results change; do not assume tombstones surface directly as entities.
8. Test cluster limits/failure modes within environment permissions: timeouts or insufficient replicas must surface as distinct errors, not empty results.
9. If paging is implemented, verify cursors work only with matching query parameters and cannot be mixed across two customers.

Integration tests verify **CQL rules, mapping, partition keys, and real outcomes**; unit tests only verify service contracts. Pick compatible Spring Boot/Spring Data Cassandra/Java driver versions, set accurate contact points/local datacenter, and never run fault injection against production clusters.

## 13. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `findById(id).get()` without checking | `NoSuchElementException` when row is missing | Use `map`, `orElseThrow`, or explicit empty handling |
| Returning `null` from a repository/service to mean no list | Callers hit NPEs or write redundant checks | Consistently return an empty collection |
| Returning `Optional<List<T>>` for ordinary list queries | Two overlapping empty states complicate contracts | Prefer `List<T>` or an explicit cursor result |
| Treating a `null` column as a missing row | False 404 on real existing data | Distinguish row absence from field absence |
| Catching all exceptions and returning `Optional.empty()` | Masks DB outages and produces false 404s | Let errors pass through proper handlers and retry policies |
| Calling `existsById` then `findById` on every request | Extra read round trip, still has a race condition | Call `findById` directly when the entity is needed |
| Querying lists without `LIMIT`/paging | Risk of oversized reads, memory spikes, and latency | Design bounded queries and use paging state |
| Derived queries on arbitrary columns | CQL may be rejected or resource-intensive | Design query-driven tables/indexes |
| Using `Page` with full-table counts like an RDBMS | Heavy counting cost and poor performance | Prefer `Slice`/cursor where supported |
| Treating empty as proof data never existed | Wrong in systems with deletes, TTL, and replication | Add audit/status tracking and account for consistency |
| Using `LIMIT 20` thinking it yields page 2 | Cannot continue to subsequent results | Use proper paging APIs instead of incrementing OFFSET |

## 14. Comprehensive Hands-On Exercise

**Prompt:** Build an API that reads a single order and lists up to 20 of a customer's newest events per day. The API must cleanly distinguish **not found**, **empty list**, **null column**, and **database error**.

Steps:

1. Create `orders_by_id` and `events_by_customer_day` in a topology-appropriate test keyspace.
2. Map `OrderRow` and `CustomerEventRow`; configure repositories for both tables.
3. Implement service methods `findById(UUID)` returning `Optional<OrderRow>` and `recentEvents(UUID, LocalDate)` returning `List<CustomerEventRow>`.
4. Apply `@Query` with the full partition key for the list query, `LIMIT 20`, and clustering-driven ordering.
5. Create the single-order GET endpoint: found → 200; missing → 404. Create the list GET endpoint: items → 200 array; none → 200 `[]`.
6. Insert test data including an order with `note = null`, a customer with zero events, and a customer with more than 20 events.
7. Test 0/1/many row states, null columns, deletes/TTL, and simulated infrastructure errors.
8. Explain why fetching subsequent pages requires **paging state/cursors** and cannot randomly access pages by `OFFSET`.
9. Document the consistency level, interpretation of empty reads, and timeout/retry policies.

**Completion criteria:** repositories and services accurately represent **an optional single row** via `Optional<T>`, **multiple rows** via `List<T>` or an equivalent collection type, and **access failures** via categorized exceptions. No unbounded scans occur and errors are never disguised as empty data.

## 15. Self-Check Questions

1. Why is `Optional<T>` better suited to `findById(...)` than returning a placeholder entity?
2. What is the difference between `Optional.empty()` and `entity.getNote() == null`?
3. Why should ordinary list queries not return `Optional<List<T>>`?
4. What should a list query method return when no rows match?
5. Should a `ReadTimeout` error be converted into 404 or `[]`? Why or why not?
6. Why can calling `existsById` followed by `findById` incur extra cost and still fail to eliminate race conditions?
7. Does `findAllById(ids)` guarantee each input ID appears as a result element?
8. Why does a repository method returning `List<T>` not imply CQL can filter arbitrarily?
9. In `events_by_customer_day`, which columns must appear in the query criteria to locate a partition?
10. Does `LIMIT 20` mean Spring Data caches the next 20 rows to serve page 2?
11. Why can `Page<T>` with total counts be unsuitable for Cassandra at scale?
12. If an order was just deleted or TTL-expired, does `Optional.empty()` explain why on its own?
13. When the consistency level changes, how should a zero-row read result be interpreted?
14. To verify this lesson properly, why are both service unit tests and Cassandra integration tests needed?

**Key Takeaway:** **`Optional<T>` for a single row that may be absent; `List<T>` for multiple rows that may be empty; exceptions for queries that failed to complete validly.** These choices clarify Java/API contracts without changing Cassandra's nature: queries must align with partition keys, enforce sensible limits/paging, and be interpreted in light of consistency, replication, TTL, and distributed failures.
