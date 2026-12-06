# Designing Repository Contracts Around Domain Needs

A sales system has an `orders` table. Looking solely at the database schema, a developer easily creates an `OrderRepository` interface with dozens of methods like `findAll()`, `updateColumn()`, and `deleteById()`, letting any layer call them freely. Yet real business rules may demand: **only pending orders can change shipping address**, **concurrent edits must not overwrite each other**, and **confirming an order must accompany consistent related changes**. A Repository contract mirroring the table schema fails to express those rules.

A **Repository** is a data access boundary seen by the application as a collection of domain objects or aggregates. A **repository contract** should describe **the business capabilities needed from persistence**, without forcing domain code to depend on JDBC, JPA, table names, or specific SQL.

This lesson belongs to the **Application Boundaries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners will design Repository interfaces from use cases and domain invariants, assign responsibilities to application services and adapters, place transaction boundaries properly, communicate errors and concurrency controls, and verify equivalence between contracts and Java implementations.

## 1. What Is a Repository Contract?

A Repository typically has two parts:

1. **Contract:** observable methods and rules—what input types it accepts, what it returns, which errors it signals, what concurrency guarantees it provides, and whether it participates in transactions.
2. **Implementation:** how that contract is fulfilled using JDBC, JPA, jOOQ, plain SQL, or an appropriate storage technology.

In Ports and Adapters (Hexagonal Architecture), a Repository contract is an **outbound port** required by the application layer, while the persistence layer supplies an **adapter** implementing that port.

~~~mermaid
flowchart TD
    A[HTTP controller / Message consumer] --> B[Application service]
    B --> C[Domain model and business rules]
    B --> D[OrderRepository interface - Port]
    D -. implemented by .-> E[JDBC / JPA Adapter]
    E --> F[(Database)]
~~~

Use-case code depends on the **interface**, not directly on a `JdbcOrderRepository` class. This does not automatically make all databases interchangeable—differences in transactions, isolation, queries, and types still require care—but it preserves dependency direction and eases testing.

**Distinguishing Repository from DAO:** DAOs usually orient around data/schema operations (tables, rows, SQL statements). Repositories usually orient around domain language and entity/aggregate lifecycles. In small projects the two terms can overlap; what matters is whether the contract protects architectural boundaries and use-case semantics.

## 2. Start from Domain Needs, Not Table CRUD

Consider the **change shipping address** use case:

> A customer opens the order details page. When submitting an address change, the system accepts it only if the order is still `PENDING` and nobody else modified the order since the customer opened the page. If the order already shipped or data changed, the system must reject clearly.

To fulfill this use case, the application service needs to:

- Find **an order by domain identifier**.
- Read the order's status, address, and data revision.
- Ask the domain model to validate the address-change rule.
- Save the change **only if the old revision still matches**.
- Distinguish not found, unauthorized, business rule violation, write conflict, and infrastructure error.

These needs drive the Repository design. An interface offering only `updateShippingAddress(id, text)` neither expresses revision checking nor upholds domain rules.

### Matrix from Use Case to Contract

| Use-Case Question | Data Access Need | Contract Characteristic |
| --- | --- | --- |
| Does the order exist? | Lookup by ID | `Optional<Order>` or equivalent result |
| Is changing address allowed? | Read relevant state | Return object carrying state needed for evaluation |
| Did data change since last read? | Use revision/version | Write operation carries `expectedRevision` |
| Must multiple changes save together? | Steps in one transaction | Transaction boundary owned by use case |
| When DB fails, what does API return? | Error classification | Never turn SQL timeout into "not found" |

Avoid adding `findAll()`, `deleteEverything()`, or arbitrary queries just because a framework auto-generates them; check whether they serve valid use cases with safe bounds.

## 3. Domain Language Expressed Through Names and Types

Method names and parameter types are key parts of the contract. Compare:

~~~java
// Interface too close to table structure, unclear business meaning.
interface GenericOrderDao {
    Map<String, Object> selectRow(String table, long id);
    void updateColumn(String table, long id, String field, Object value);
}
~~~

with:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void add(Order newOrder);
    long save(Order changedOrder, long expectedRevision);
}
~~~

The second interface is still minimal, yet communicates clearly: **objects belong to the Order domain**, follow an add/save lifecycle, and save conditionally by revision. The use case or domain model decides *whether the address may change*; the Repository performs the safe write.

Domain value types help prevent mix-ups:

~~~java
import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "Order ID");
    }
}

public record ShippingAddress(String street, String city) {
    public ShippingAddress {
        if (street == null || street.isBlank()
                || city == null || city.isBlank()) {
            throw new IllegalArgumentException("Invalid address");
        }
    }
}
~~~

An `OrderId` distinguishes order identifiers from `CustomerId` or `ProductId`, even when physical storage uses `UUID` or `BIGINT` for all three. Smaller modules may use primitives if extra value-object boilerplate is unwarranted; however, critical business boundaries deserve explicit names and types.

## 4. Repositories Operate on Aggregates, Not Individual Tables

In Domain-Driven Design, an **aggregate** is a consistency boundary of objects with an *aggregate root* serving as the entry point protecting internal invariants. Repositories are typically designed per aggregate root—not necessarily one Repository per table.

Example:

~~~text
Order (aggregate root)
  ├── OrderLine
  ├── ShippingAddress
  └── OrderStatus

Physical tables might be:
  orders
  order_lines
  order_shipping_addresses
~~~

An `order.changeShippingAddress(next)` operation must preserve order constraints; the adapter may write multiple tables to save the aggregate. The application service does not need to know which individual tables get updated.

Conversely, never create one giant aggregate containing Order, Inventory, Payment, and Shipment simply because an "order placement" workflow touches all four. Each group has distinct lifecycles, owners, and concurrency profiles. When split into multiple aggregates/services, design **intermediate states, transactions, outbox, or multi-step coordination** rather than promising a single Repository will commit everything.

**Guiding rule:** pick aggregate boundaries around **invariants that must stay consistent together and change together**, then design Repositories and underlying tables to match. That is a domain modeling decision, not something derived purely by counting tables.

## 5. Domain Model Example: An Order Protecting Its Own Rules

Consider an order with three statuses: `PENDING`, `SHIPPED`, and `CANCELLED`. Address changes are allowed only while `PENDING`.

~~~java
import java.util.Objects;

public enum OrderStatus {
    PENDING, SHIPPED, CANCELLED
}

public record Order(
        OrderId id,
        OrderStatus status,
        ShippingAddress shippingAddress,
        long revision) {

    public Order {
        Objects.requireNonNull(id);
        Objects.requireNonNull(status);
        Objects.requireNonNull(shippingAddress);
        if (revision < 0) {
            throw new IllegalArgumentException("Invalid revision");
        }
    }

    public Order changeShippingAddress(ShippingAddress next) {
        Objects.requireNonNull(next);
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException(
                    "Only pending orders can change shipping address");
        }
        return new Order(id, status, next, revision);
    }
}
~~~

This illustrates an **immutable** model using a Java record. `changeShippingAddress()` returns a new `Order` while **keeping the revision that was read**; the Repository uses that revision for a conditional write and returns the incremented revision upon success. Applications may choose mutable entities instead of records; what matters is keeping rules out of controllers and scattered SQL.

Concurrent execution scenario:

~~~text
T0: Order(id=O1, status=PENDING, revision=5)
T1: Customer reads revision=5 and prepares new address.
T2: Fulfillment marks status SHIPPED; revision increments to 6.
T3: Customer submits address change with expectedRevision=5.
T4: Write WHERE revision=5 no longer matches -> conflict.
~~~

The "is PENDING" rule is checked by the domain model on the loaded state; the **write-time version check** catches state transitions occurring after the read. This requires **every write path touching the aggregate to increment revision**, including shipping status updates via batch/native SQL. If any writer bypasses revision, this safeguard fails.

## 6. Repository Contracts Must Specify Operation Semantics

A real interface needs more than method signatures. It must document preconditions, postconditions, and observable errors.

~~~java
import java.util.Optional;

public interface OrderRepository {
    // Not found -> Optional.empty().
    // DB errors must not be turned into empty().
    Optional<Order> findById(OrderId id);

    // Create a new order. Duplicate ID -> explicit error.
    void add(Order newOrder);

    // Save aggregate if DB still holds expectedRevision.
    // Success -> return new revision.
    // 0 rows -> OrderWriteConflictException or equivalent error.
    long save(Order changedOrder, long expectedRevision);
}
~~~

In this lesson, conventions are:

- `findById` returns `Optional.empty()` solely when **no** matching order exists in query scope. Never return `null` and never swallow `SQLException` into empty.
- `add` rejects an existing ID; unique constraint violations must map to meaningful exceptions. If the use case must prevent duplicate submissions, also enforce an idempotency key/constraint.
- `save` is **not an upsert**: it must not create an order if missing, and always checks `expectedRevision`.
- `save` returns the new revision once the write updates the row; this return value **does not mean an outer transaction has already committed**.
- When no row matches ID/revision, the adapter throws `OrderWriteConflictException`; an extra query can distinguish "deleted" from "modified" if needed, though state could change immediately afterward anyway.
- All calls must join the **transaction context managed by the application service** when a use case requires multiple writes to succeed together.

In Java, shared exceptions can live alongside the contract and adapter:

~~~java
public class OrderWriteConflictException extends RuntimeException {
    public OrderWriteConflictException(String message) {
        super(message);
    }
}

public class OrderAlreadyExistsException extends RuntimeException {
    public OrderAlreadyExistsException(String message) {
        super(message);
    }
}
~~~

Error names and types must stay stable for callers. Never catch all infrastructure errors and throw `OrderWriteConflictException`: a database outage is completely different from another user modifying the order.

## 7. Application Service Orchestrates, Domain Decides, Repository Saves

Example address-change use case in Spring:

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ChangeShippingAddressService {
    private final OrderRepository orders;

    public ChangeShippingAddressService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public long change(UUID rawOrderId, ShippingAddress next,
                       long expectedRevision) {
        OrderId id = new OrderId(rawOrderId);
        Order current = orders.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));

        // Detect stale form from before the request began.
        if (current.revision() != expectedRevision) {
            throw new OrderWriteConflictException(
                    "Order changed since customer read it");
        }

        // Business rule lives in the domain model.
        Order changed = current.changeShippingAddress(next);

        // Database CAS catches races between SELECT and UPDATE.
        return orders.save(changed, current.revision());
    }
}

public class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(OrderId id) {
        super("Order not found: " + id.value());
    }
}
~~~

This example assumes a configured transaction manager, proper proxy invocation of `change()`, and an `OrderRepository` adapter participating in that Spring transaction. The returned value is **the revision produced by the write inside the transaction**; when the Spring proxy returns normally to the caller, the managed transaction has normally committed. If commit fails, the call throws at the transaction boundary.

Separation of responsibilities:

| Component | Responsibility | What It Must Not Do |
| --- | --- | --- |
| **Controller / API** | Validate input, extract principal, route HTTP request to use case, map errors | Write SQL directly or enforce rules by editing columns |
| **Application service** | Orchestrate use case, check business permissions, set transaction boundary, invoke repositories/services | Leak `ResultSet` / `EntityManager` into domain |
| **Domain model** | Hold rules, invariants, and valid state transitions | Depend on database connections or HTTP frameworks |
| **Repository port** | Declare load/save capabilities and outcomes/errors | Expose driver internals or provide unbounded ad-hoc CRUD |
| **Persistence adapter** | Map data, run SQL/ORM, check versions, translate infrastructure errors | Decide business workflows or send emails inside transactions |

**Authorization note:** whether a user is allowed to edit an order must also be checked against the authenticated principal and order ownership; checking `revision` only prevents overwrites, **not unauthorized access**.

## 8. Implementing a JDBC Adapter for the Contract

An adapter can implement `OrderRepository` using `JdbcTemplate`. The snippet below focuses on `findById` and `save`; `add` must execute an `INSERT` and map primary-key duplicate violations per contract.

~~~java
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class JdbcOrderRepository implements OrderRepository {
    private final JdbcTemplate jdbc;

    public JdbcOrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        String sql = "SELECT id, status, ship_street, ship_city, revision " +
                     "FROM customer_orders WHERE id = ?";
        List<Order> rows = jdbc.query(sql, (rs, rowNum) -> new Order(
                new OrderId(UUID.fromString(rs.getString("id"))),
                OrderStatus.valueOf(rs.getString("status")),
                new ShippingAddress(
                        rs.getString("ship_street"),
                        rs.getString("ship_city")),
                rs.getLong("revision")), id.value());
        return rows.stream().findFirst();
    }

    @Override
    public void add(Order newOrder) {
        jdbc.update(
                "INSERT INTO customer_orders " +
                "(id, status, ship_street, ship_city, revision) " +
                "VALUES (?, ?, ?, ?, ?)",
                newOrder.id().value(),
                newOrder.status().name(),
                newOrder.shippingAddress().street(),
                newOrder.shippingAddress().city(),
                newOrder.revision());
        // Catch duplicate-key DataAccessException and translate to
        // OrderAlreadyExistsException per adapter policy.
    }

    @Override
    public long save(Order changedOrder, long expectedRevision) {
        String sql = "UPDATE customer_orders " +
                "SET status = ?, ship_street = ?, ship_city = ?, " +
                "revision = revision + 1 " +
                "WHERE id = ? AND revision = ?";

        int rows = jdbc.update(sql,
                changedOrder.status().name(),
                changedOrder.shippingAddress().street(),
                changedOrder.shippingAddress().city(),
                changedOrder.id().value(),
                expectedRevision);

        if (rows != 1) {
            throw new OrderWriteConflictException(
                    "Order missing or revision changed");
        }
        return expectedRevision + 1;
    }
}
~~~

**Assumptions:** `customer_orders` has primary key `id` of driver-compatible UUID type, column `revision BIGINT NOT NULL`, and matching columns; this adapter is illustrative, not production-complete code. `add` needs real duplicate-key error translation rather than just a comment. Mapping can use dedicated converters if DB status codes differ from Java enums.

The core mechanism of `save` is:

~~~sql
UPDATE customer_orders
SET ship_street = :street,
    ship_city = :city,
    revision = revision + 1
WHERE id = :id
  AND revision = :expectedRevision;
~~~

Version check and update happen **in one SQL statement**. When two requests both read `revision=5`, one succeeds and bumps revision to `6`; the other cannot silently overwrite. Some databases/isolation levels raise a serialization error instead of returning `0` rows—adapters must handle that per contract.

### An Important Design Nuance in the Example

`save` updates all columns belonging to the modeled `Order` scope. If the project has other writers updating additional fields on the same aggregate, they **must** check and increment the same revision. If you only want to update the address without touching other columns, the adapter may use a specialized statement as long as it preserves the contract and invariants. Never push specialized SQL back into the controller just to optimize one column.

## 9. Repository and Transaction Boundary Are Not the Same Thing

One `save()` call does not necessarily equal a **complete business transaction**. Confirming an order may require:

1. Updating order status.
2. Writing an audit or outbox record.
3. Reserving stock in the same database, if business rules require.
4. Returning success only after all atomic operations commit.

If every Repository opens and commits its own independent transaction, an order can end up confirmed without an audit/outbox row. In Spring, `@Transactional` usually sits at the **application service**, and repository adapters join the same transaction manager.

~~~mermaid
sequenceDiagram
    participant API as Controller
    participant S as Application Service
    participant R as OrderRepository
    participant O as OutboxRepository
    participant DB as Database
    API->>S: confirmOrder(orderId)
    Note over S,DB: One transaction managed by application service
    S->>R: findById(orderId)
    R->>DB: SELECT order
    DB-->>R: Current Order
    S->>S: Order.confirm() per domain rules
    S->>R: save(changed, expectedRevision)
    R->>DB: UPDATE ... WHERE revision = ?
    S->>O: add(OrderConfirmed event)
    O->>DB: INSERT outbox_event
    S->>DB: COMMIT via transaction manager
    DB-->>S: Success
    S-->>API: Result
~~~

You do not need `beginTransaction()`, `commit()`, or `rollback()` methods on every Repository interface when transactions are managed by the application/framework. Still, **the contract must state transaction participation expectations** so implementations never accidentally open separate connections or auto-commit unexpectedly.

With plain JDBC, you can use a `UnitOfWork` abstraction or pass a transaction-scoped connection through adapters in a controlled manner. Avoid making application services depend directly on `java.sql.Connection` solely to group two operations into one transaction if your goal is keeping the application core independent of infrastructure.

### Do Not Run Slow External I/O Inside Transactions

Sending emails or calling payment gateways between `BEGIN` and `COMMIT` keeps transactions open too long and cannot roll back external effects. To publish events after commit, write a **transactional outbox** record in the same DB transaction and let a separate worker dispatch it; receivers still need idempotency to handle duplicate deliveries.

## 10. When Are Specialized Behavior Methods Needed?

Both styles of contracts have their place:

**Aggregate-collection style:**

~~~java
Optional<Order> findById(OrderId id);
long save(Order changed, long expectedRevision);
~~~

Fits when the application loads an aggregate, applies domain rules, and persists it as a unit.

**Conditional domain-specific operation style:**

~~~java
ReservationOutcome reserveIfAvailable(
        ProductId productId, int quantity, RequestId requestId);
~~~

Fits when an invariant can be enforced efficiently in SQL, such as atomic inventory deduction with `available >= quantity`. The application service still defines the business behavior, while the adapter executes the atomic DB operation.

Do not force a simple stock deduction into:

~~~java
int count = stockRepository.findAvailable(productId);
stockRepository.setAvailable(productId, count - quantity);
~~~

This read–compute–write pattern risks **lost updates** under concurrent requests. A better contract is `tryReserve(productId, quantity)`, with clear semantics on quantity, errors, and side effects.

Still, do not turn a Repository into a kitchen-sink class holding workflows, email sending, payment orchestration, and HTTP permission checks. Specialized methods should express only **a persistence capability needed to protect invariants**, never becoming a "second application service."

## 11. Designing Read Queries Around Usage

Not every screen needs a full aggregate. An order list page may need only ID, creation date, status, and total. If `findAll()` loads the full `Order` along with line items, addresses, and history, the system wastes I/O and memory.

A dedicated **read port** can be designed:

~~~java
public record OrderSummary(
        OrderId id,
        OrderStatus status,
        java.math.BigDecimal total) {}

public interface OrderQuery {
    Page<OrderSummary> findSummaries(
            CustomerId customerId, OrderFilter filter, PageRequest page);
}
~~~

In this example, `Page`, `OrderFilter`, and `PageRequest` are application-defined contract types, not necessarily `org.springframework.data.domain.Page`. Parameters should clarify allowed sorts, maximum page sizes, and filter semantics.

Model selection guide:

| Need | Reasonable Data Shape |
| --- | --- |
| Edit an order and enforce domain rules | Load `Order` aggregate with revision |
| Display a list of many orders | `OrderSummary` DTO/projection |
| Aggregate/summary reporting | Read model or dedicated query service |
| Traversing huge datasets | Keyset/cursor pagination with explicit ordering and resource lifecycle contracts |

This applies the spirit of **lightweight CQRS**: separating display-optimized read APIs from invariant-protecting write APIs without requiring two databases or complex event infrastructure.

### Pagination Contracts Must Be Explicit

A Repository returning an unbounded list without a max page size risks exhausting memory. With offset pagination, define deterministic ordering and understand cost/skip-or-duplicate shifts as data changes. With keyset pagination, bind cursors to sort/filter criteria and validity windows; never assume a constant snapshot across multiple requests unless the architecture guarantees one.

## 12. Domain Errors, Concurrency Errors, and Infrastructure Errors

A good Repository contract lets the application service **make the right error decision**, instead of catching a generic `Exception`, returning HTTP 500, or blindly retrying.

| Situation | Contract Representation | Typically Appropriate Handling |
| --- | --- | --- |
| Order not found on read | `Optional.empty()` | Use case returns not-found or withholds existence per authorization |
| Address change preconditions unmet | Domain rule error from `Order.changeShippingAddress()` | Inform caller current status forbids change |
| Data modified concurrently | `OrderWriteConflictException` | Return conflict, reload, or let user resolve |
| Create with duplicate ID | `OrderAlreadyExistsException` | Distinguish duplicate request from entity collision |
| Lost connection, SQL timeout, DB overloaded | Infrastructure / persistence failure | Observe; perform bounded retry if safe |
| Commit interrupted by network, outcome unknown | Indeterminate state | Look up/reconcile via idempotency key |

Never turn every `DataAccessException` into a conflict error, since connection loss does not mean someone else edited the row.

**Caution with retries:** once a transaction fails, retrying requires a fresh transaction on fresh data and re-evaluating invariants. Never retry infinitely or re-run external actions like payment charges without idempotency. When commit fails due to network loss, never assume the transaction rolled back.

## 13. Read Consistency: Current, Snapshot, or Replica?

A method named `findById` reading from a lagging replica can return stale data. This directly affects use cases:

- Display-only screens can accept **eventual consistency** if product requirements allow.
- A command verifying and updating invariants cannot rely on a stale replica read to blindly write to the primary without write-time protection.
- If "read your writes" is required, the contract must specify that guarantee or route to an authoritative source.

You can separate them explicitly:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id); // Authoritative source for commands.
    long save(Order changed, long expectedRevision);
}

public interface OrderReadModel {
    Optional<OrderSummary> findSummary(OrderId id); // May be eventually consistent.
}
~~~

You do not have to name methods `findStronglyConsistent` everywhere; what matters is documenting requirements that **cannot be satisfied** by a lagging replica. Switching an adapter from primary to replica can be a **consistency contract change**, not just an infrastructure optimization.

## 14. Testing the Repository Contract, Not Just Mocking It

An in-memory/fake Repository is great for testing use-case logic. Yet **mocks do not prove** a JDBC/JPA adapter genuinely joins transactions, detects conflicts, or maps types properly. Two complementary test layers are needed.

### 14.1. Domain and Application Service Unit Tests

Scenarios:

1. `PENDING` order changes shipping address validly.
2. `SHIPPED` or `CANCELLED` order rejects address change.
3. Form `expectedRevision` differs from current revision -> `save` is not called.
4. Repository returns empty -> service reports not found.
5. Repository signals conflict -> service does not return success.

A fake Repository in tests should simulate version rules faithfully, e.g.:

~~~java
// Sketch of save method in a fake:
public long save(Order changed, long expectedRevision) {
    Order stored = byId.get(changed.id());
    if (stored == null || stored.revision() != expectedRevision) {
        throw new OrderWriteConflictException("Conflict");
    }
    long next = expectedRevision + 1;
    byId.put(changed.id(), new Order(
            changed.id(), changed.status(),
            changed.shippingAddress(), next));
    return next;
}
~~~

Fakes should honor contract semantics rather than returning a hardcoded success for every call.

### 14.2. Integration/Contract Tests Against a Real Database

A test suite run against every Repository implementation should verify at least:

| Scenario | What to Verify |
| --- | --- |
| Add a valid Order | Reading back yields equivalent data |
| Add duplicate ID | No duplicate records; error matches contract |
| Find missing ID | Returns empty, not a spurious DB error |
| Save with matching revision | Updates one row and increments revision per rule |
| Save with stale revision | Rejected; committed data is not overwritten |
| Two concurrent transactions on same Order | Only one update based on old revision succeeds |
| Transaction updates then fails | Rollback leaves no partial state |
| Connection or constraint error | Error mapped and connection released properly |
| Enum, UUID, nullable/decimal mapping | No loss or corruption of domain values |

In particular, test **two independent connections/transactions** to reproduce races. Do not rely solely on H2 for isolation conclusions if production runs PostgreSQL or MySQL, as locking and snapshot mechanisms differ. Testcontainers or matching integration environments verify real behavior much more faithfully.

## 15. With Spring Data JPA, Do Not Let the Framework Dictate the Entire Contract

Spring Data JPA offers `JpaRepository<T, ID>` with convenient CRUD, paging, and derived queries. Using it inside the persistence layer is productive, yet **application code does not have to depend directly on that full interface**.

One structure:

~~~text
application/domain:
  OrderRepository                 <- port used in use cases

infrastructure/persistence:
  SpringDataOrderJpaRepository    <- extends JpaRepository<OrderEntity, UUID>
  JpaOrderRepositoryAdapter       <- implements OrderRepository
  OrderEntity + mapper
~~~

The benefit is that the application service sees only `findById`, `add`, and `save`, while the adapter controls entity mapping, queries, and `@Version` handling.

JPA-specific cautions:

- `EntityManager` has a **persistence context**, dirty checking, and flush; calling `save()` in an adapter does not necessarily send SQL immediately, and optimistic lock errors may surface at flush/commit.
- JPA entities may carry proxies/lazy associations. Returning entities across layers risks leaking lifecycles and triggering post-transaction lazy-loading errors.
- If an application interface promises "save immediately detects conflicts," the adapter must flush or verify explicitly—though flush is still not commit.
- When using `@Version`, **every writer** (including bulk updates/native SQL) must follow the version checking/incrementing policy.
- Multi-repository transactions should be coordinated by a shared transaction manager; avoid letting individual adapters start independent transactions.

An adapter must never lie about postconditions merely to look identical to a JDBC implementation. If two technologies differ in when errors become observable, document that difference clearly for use cases.

## 16. Warning Signs of Poorly Designed Repository Contracts

| Sign | Risk | Fix |
| --- | --- | --- |
| Interface exposes `ResultSet`, `EntityManager`, `Session`, or arbitrary SQL strings | Domain/application coupled to infra, hard to test | Return domain types/DTOs; move SQL into adapter |
| One Repository per table regardless of aggregates | Domain rules fragmented, easy partial commits | Organize by aggregate and use case |
| Only `save(Object)` with no mention of version | Stale overwrites or accidental upserts | Define CAS/`expectedRevision` or concurrency policy |
| Unbounded `findAll()` | Memory and DB overload | Add filters, pagination, and sorting |
| Every error turned into `Optional.empty()` | Masks infrastructure errors as "missing data" | Classify errors explicitly |
| Repository sends emails or calls payment providers | Mixes persistence with external side effects, hard to roll back | Orchestrate in application service; use outbox when needed |
| Each repository method auto-commits | Cannot compose multiple actions into one atomic use case | Place transaction boundary at service/unit of work |
| API layer mutates status columns directly | Bypasses domain invariants and concurrency policy | Route through use case and domain operation |
| API depends on table column names | Hard to evolve schema without editing business code | Use domain types and adapter mapping |
| Dozens of ad-hoc `findBy...` methods | Port becomes confusing, disconnected from use cases | Group queries by purpose; add read models when helpful |
| Assuming reads always hit primary | Breaks when switching to replicas | Specify consistency needs in contract |

Not every specialized method is "overengineering." A `reserveIfAvailable` method can be the **right** abstraction when it expresses an invariant and relies on atomic DB checks. Conversely, a generic Repository that looks reusable yet fails to keep use cases safe ends up costing more in bugs.

## 17. Contract Design Exercise

Suppose a system has this requirement:

> A customer reserves 3 tickets for an event. If enough tickets remain, the system must deduct remaining tickets and record the reservation. Resending the same request due to a timeout must not reserve tickets twice. An admin screen needs to view reservations filtered by status and time.

Answer these questions:

1. Which aggregate protects the "non-negative ticket count" invariant? Would you pick one Repository per table?
2. Design an interface for **reserving tickets if available** so two concurrent requests cannot both pass when only enough tickets exist for one.
3. If deducting tickets and creating the reservation share the same database, where should the transaction boundary sit?
4. When a request is resent after commit due to a lost response, should you block all identical requests based solely on `quantity` and `eventId`?
5. Does the admin list need full aggregates, or can it use a DTO/read port?

One possible contract sketch:

~~~java
public interface TicketInventoryRepository {
    // Atomic operation in DB; deducts only if enough remain.
    boolean tryReserve(EventId eventId, int quantity);
}

public interface ReservationRepository {
    void add(Reservation reservation);
    Optional<Reservation> findByRequestId(RequestId requestId);
}

public interface ReservationQuery {
    Page<ReservationSummary> search(
            ReservationFilter filter, PageRequest page);
}
~~~

In your answer, note that `EventId`, `RequestId`, `Reservation`, `Page`, etc., are domain/contract types to be defined. `tryReserve` can be implemented via conditional SQL update:

~~~sql
UPDATE ticket_inventory
SET available = available - :quantity
WHERE event_id = :eventId
  AND available >= :quantity;
~~~

Continue only when exactly one row is updated. If recording the reservation alongside ticket deduction, share the **same transaction** and roll back everything if inserting the reservation fails. To prevent duplicates, use `RequestId`/an idempotency key with a unique constraint and store the outcome in the same transaction. Two distinct ticket-buying intents can legitimately share the same `eventId` and `quantity`, so never deduplicate by payload alone.

This is **one design direction**, not a rule requiring three separate Repositories. If ticket counts belong to the same aggregate with an appropriate consistency boundary, behaviors can be combined. Justify your choice using invariants, update frequency, transaction scope, and real read/write patterns.

## 18. Checklist When Writing Repository Contracts

Before finalizing an interface, verify:

1. **Use cases:** are all methods genuinely needed, and do names use domain language?
2. **Consistency unit:** which aggregate is targeted, and which invariants must hold?
3. **Data types:** does it return domain models/DTOs instead of driver objects or persistence entities?
4. **Missing-data semantics:** how does `Optional.empty()` stay distinct from connection errors or conflicts?
5. **Concurrency control:** does it need expected versions, atomic updates, locks, or specific isolation?
6. **Transactions:** who opens/commits/rolls back, and which repositories must join together?
7. **Errors and retries:** which errors are retryable, when is commit outcome unknown, and is idempotency required?
8. **Reads:** are consistency, sorting, filtering, page size, and performance clearly defined?
9. **Security:** where are principal/tenant scopes and permissions enforced to prevent cross-tenant reads?
10. **Evolution:** does changing the schema or adapter force edits in the application service?
11. **Testing:** do fakes honor the contract, and do integration tests verify transactions/races on a real DB?

**Conclusion:** A good Repository contract is not the interface with the most CRUD methods, but a boundary clear enough that application services and domain models execute business logic correctly even as underlying persistence evolves. Start from domain invariants, express meaningful behaviors and errors, and let adapters handle SQL/ORM, connections, transaction participation, and physical optimizations transparently.
