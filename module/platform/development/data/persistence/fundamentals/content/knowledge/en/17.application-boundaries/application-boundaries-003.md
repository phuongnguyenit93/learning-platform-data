# Distinguishing Domain Objects, Persistence Entities, and DTOs

## 1. Why Does the Same "Order" Have Multiple Object Types?

A Java API receives an order placement request, checks inventory, saves data, and returns a response. Along the way, the same concept of an "order" can appear in three forms:

- **Domain object:** represents rules and state with business meaning: which orders can be confirmed, when an order can be cancelled, whether enough stock exists to place it.
- **Persistence entity:** represents data according to storage structure and mechanisms: primary keys, columns, relationships, versions, and JPA mapping rules.
- **DTO (Data Transfer Object):** the data shape used to communicate across a boundary: JSON from a client, API responses, messages, or requests sent to another system.

All three objects may contain similar fields, such as `id` and `status`, yet **serve different roles**. Using a single Java class for all three roles is an acceptable choice in a simple CRUD application; with complex business logic, it easily couples business rules, database schemas, and API contracts together.

This lesson belongs to the **Application Boundaries** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**. The goal is to structure persistence boundaries in Java so that data is read, mutated, and durably stored according to rules while supporting transactions, concurrency control, schema evolution, security, and query optimization.

## 2. Comparing the Three Roles by Responsibility

| Criterion | Domain Object | Persistence Entity | DTO |
| --- | --- | --- | --- |
| Primary question | "What does the business allow?" | "How is data stored and updated?" | "What fields must the other side of the boundary send/receive?" |
| Contents | Invariants, behavior, domain state, value objects | Columns, keys, relationships, ORM mappings, write version | Input/output fields per contract |
| Desired dependencies | Java and business concepts | JPA/JDBC, schema, ORM, or storage SDK | API contract, serialization, boundary validation |
| Lifecycle | Per use case or aggregate | Per persistence context/transaction or storage operation | Per request, response, or message |
| When does it change? | When business rules change | When storage model or query strategy changes | When API, events, or consumer needs change |
| Example | `StockItem.reserve(2)` | `InventoryRow` with `@Entity`, `@Version` | `ReserveStockRequest`, `StockResponse` |

A **domain object** does not have to be an *entity* in the Domain-Driven Design (DDD) sense. Inside a domain you may have:

- **Domain entity:** has a stable identity over time, such as `Order` with `orderId`.
- **Value object:** identified by its values, such as `Money(currency, amount)` or `Address`; typically suited for *immutability*.
- **Aggregate:** a cluster of objects modified through a single boundary preserving shared invariants, such as `Order` together with its line items.
- **Domain service:** a rule that does not naturally belong to a single object.

The word **entity** in JPA's `@Entity` merely states that the class is managed by the ORM as a persistence object. Not every JPA entity is a domain entity, and not every domain entity needs JPA annotations.

## 3. Tracing the Full Path of a Request

Suppose a product reservation API has the endpoint `POST /stock/{sku}/reserve`, receives `quantity`, and returns the remaining inventory count. A design with clear boundaries:

```mermaid
flowchart LR
    C["Client JSON"] --> D["Request DTO"]
    D --> U["Application use case"]
    U --> M["Domain StockItem.reserve"]
    U --> P["StockRepository (port)"]
    P --> A["JPA adapter"]
    A --> E["InventoryRow @Entity"]
    E <--> DB[("Database")]
    U --> R["Response DTO"]
    R --> C
```

Key responsibilities:

1. **API boundary** decodes JSON, authenticates the user, identifies the tenant, validates input shape, and maps errors to responses.
2. **Application use case** decides step ordering and transaction boundaries: read inventory, ask the domain to validate, write results, and construct the response.
3. **Domain** decides whether the requested quantity may be reserved; it needs no knowledge of SQL or HTTP.
4. **Repository interface** expresses read/write needs in the language required by the use case.
5. **Persistence adapter** translates data between the domain and storage, executes queries, and coordinates with JPA.

This diagram is a common organizational pattern, **not a mandatory rule for every application**. For small systems, a shared data model can reduce mapping code. What matters is knowing what coupling trade-off you are making and whether invariants, security, schema, and API can evolve safely.

## 4. Domain Object: Expressing Behavior and Protecting Invariants

In the inventory example, the domain object must uphold the invariant **`available >= 0`** and forbid reserving invalid quantities. It does not need `@Table`, `@Column`, or `@JsonProperty`.

```java
import java.util.Objects;
import java.util.UUID;

public record StockItem(UUID id, UUID tenantId, String sku, int available) {
    public StockItem {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku is blank");
        }
        if (available < 0) {
            throw new IllegalArgumentException("available must be >= 0");
        }
    }

    public StockItem reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (quantity > available) {
            throw new InsufficientStock(sku);
        }
        return new StockItem(id, tenantId, sku, available - quantity);
    }

    public static final class InsufficientStock extends RuntimeException {
        public InsufficientStock(String sku) {
            super("Not enough stock for " + sku);
        }
    }
}
```

Characteristics of this model:

- `reserve` is **domain behavior**: callers do not need to duplicate inventory check conditions everywhere.
- The `record` is immutable at the Java object level; the method returns **a new state** without mutating the old record's state.
- `id` is the item's stable identity in the application; `tenantId` and `sku` establish access scoping. Using a UUID as the ID is a design choice, not a JPA or DDD requirement.
- The domain exception `InsufficientStock` speaks about **business outcome**, not `SQLException` or HTTP status codes.

### What the Domain Object Cannot Guarantee Alone

If two transactions both read `available = 1`, both can call `reserve(1)` and produce two new objects with `available = 0`. Each object's local invariant holds, yet **two reservations could be committed concurrently** if the storage layer does not control contention.

The domain protects rules **over the state it has received**. Transactions, constraints, and concurrency mechanisms must protect the transition **from the state read to the state committed**.

For monetary values, timestamps, or rates, use domain-appropriate types (such as `BigDecimal` paired with a currency code and rounding rules), rather than letting internal data be dictated arbitrarily by JSON representations or column types.

## 5. Persistence Entity: Serving the Persistence Mechanism

The same inventory data can be stored in a PostgreSQL table:

```sql
CREATE TABLE inventory (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    sku VARCHAR(64) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_inventory_tenant_sku UNIQUE (tenant_id, sku)
);
```

The `id`, `tenant_id`, and `sku` fields describe identity and data scope; `CHECK` serves as a database-level defense layer. The `version` column supports **optimistic locking**, detecting two transactions concurrently editing a stale version.

Example JPA entity for that table:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.persistence.Version;
import java.util.UUID;

@Entity
@Table(
    name = "inventory",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_inventory_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
public class InventoryRow {
    @Id
    @Column(name = "id", nullable = false)
    private UUID id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private UUID tenantId;

    @Column(name = "sku", length = 64, nullable = false, updatable = false)
    private String sku;

    @Column(name = "available", nullable = false)
    private int available;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected InventoryRow() {
        // Constructor used by JPA.
    }

    public UUID id() { return id; }
    public UUID tenantId() { return tenantId; }
    public String sku() { return sku; }
    public int available() { return available; }
    public long version() { return version; }

    public void setAvailable(int nextAvailable) {
        this.available = nextAvailable;
    }
}
```

The persistence entity contains details specific to the persistence layer:

- `@Entity`, `@Id`, `@Column`, `@Version` are contracts with the JPA provider.
- `version` is row conflict-management metadata; it is not necessarily a domain concept to publish to users.
- `InventoryRow` has a JPA-accessible constructor and fields for the provider to track changes (*dirty checking*).
- The table enforces `CHECK` and `UNIQUE` constraints to protect data even if another write path bypasses the domain method.

This snippet illustrates **reading and updating an existing record**. It does not yet include a constructor or factory for inserting new records; the creation path must decide who assigns the ID, when `version` is initialized, and how required fields are populated.

### JPA Entity Lifecycle Differs from Domain Object Lifecycle

A JPA entity can be in the *new/transient*, *managed*, *detached*, or *removed* state. When `InventoryRow` is managed inside a persistence context, JPA can emit a SQL `UPDATE` at flush/commit merely because an application changed a Java property. Reading from another context can yield a different Java object representing the same database row.

A domain `StockItem` has no inherent concept of "being managed by `EntityManager`", "lazy proxy", or "flush". It simply carries the business state from the moment it was instantiated from read data.

## 6. DTO: Describing Data Crossing the API Boundary

Suppose the client is only allowed to request the quantity to reserve. The Request DTO should not accept internal fields like `available`, `version`, `tenantId`, `isAdmin`, or server-controlled identifiers.

```java
public record ReserveStockRequest(int quantity) {}

public record StockResponse(
        String sku,
        int availableAfterReservation) {}
```

The API might receive:

```json
{
  "quantity": 2
}
```

and return:

```json
{
  "sku": "LAPTOP-1",
  "availableAfterReservation": 6
}
```

These DTOs are **communication contracts**, not the final source of invariant enforcement:

- The API layer can validate `quantity > 0` early to return clear input errors; the domain must still validate when executing business logic.
- `tenantId` must come from a **trusted authentication context**; never accept an arbitrary tenant from JSON and treat it as authorization.
- Do not return a JPA entity directly just because it "already has all the fields": doing so can expose internal info or unintentionally change the API when columns are added to the table.
- DTOs are versioned or evolved according to the API contract independently of schema evolution.

**Request DTOs and Response DTOs should be separated when read/write permissions differ.** For example, the client may send `quantity` but must not send `availableAfterReservation`; a shared DTO can lead to mass assignment bugs when a framework auto-binds all fields.

### Validation in Three Places

| Location | Example Check | Why |
| --- | --- | --- |
| DTO/API | `quantity` is a positive integer, valid JSON format | Fast, user-friendly feedback for malformed requests |
| Domain | `quantity <= available`, product status permits reservation | Protects business rules across every call path |
| Database | `CHECK (available >= 0)`, unique keys, optimistic locking | Prevents bad data under concurrent writes or alternate write paths |

Do not drop domain checks simply because DTO validation exists; likewise, do not skip friendly API error explanations simply because DB constraints exist.

## 7. Mapper: Transforming Data Where Boundaries Meet

A mapper lets a persistence entity supply data to the domain without pulling JPA annotations into the domain:

```java
public final class StockMapper {
    private StockMapper() {}

    public static StockItem toDomain(InventoryRow row) {
        return new StockItem(
                row.id(), row.tenantId(), row.sku(), row.available());
    }

    public static void copyChanges(StockItem item, InventoryRow row) {
        if (!row.id().equals(item.id())
                || !row.tenantId().equals(item.tenantId())
                || !row.sku().equals(item.sku())) {
            throw new IllegalArgumentException("Stock identity mismatch");
        }
        row.setAvailable(item.available());
    }
}
```

In this example, the mapper copies only the **business-mutable attribute**: remaining quantity. It leaves `version` untouched for JPA optimistic locking, does not overwrite `tenantId` or `sku`, and never accepts write values directly from a request DTO.

Mapping is not always a one-to-one field copy:

- A domain value object like `Money` may be stored as two columns: `amount` and `currency`.
- A domain aggregate may span multiple tables, with read/write ordering respecting invariants and foreign keys.
- A Response DTO may aggregate data or pick a subset; it need not mirror table structure.
- MapStruct or manual mappers can be used. For critical mapping rules, explicit code is easier to control than indiscriminate auto-mapping by field name.

**Mappers should not silently perform I/O or commit transactions.** If a mapping step triggers lazy loading and DB queries, costs become unpredictable. Design repositories to return all data needed by the use case and control fetching explicitly.

## 8. Repository Port and Persistence Adapter

The application layer can work through a small interface using domain language:

```java
import java.util.Optional;
import java.util.UUID;

public interface StockRepository {
    Optional<StockItem> find(UUID tenantId, String sku);
    void save(StockItem stock);
}
```

The JPA adapter implements the interface, while the domain object knows nothing about JPQL or `EntityManager`:

```java
import jakarta.persistence.EntityManager;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Repository;

@Repository
public final class JpaStockRepository implements StockRepository {
    private final EntityManager entityManager;

    public JpaStockRepository(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    public Optional<StockItem> find(UUID tenantId, String sku) {
        return entityManager.createQuery(
                    "SELECT r FROM InventoryRow r " +
                    "WHERE r.tenantId = :tenantId AND r.sku = :sku",
                    InventoryRow.class)
                .setParameter("tenantId", tenantId)
                .setParameter("sku", sku)
                .getResultStream()
                .findFirst()
                .map(StockMapper::toDomain);
    }

    @Override
    public void save(StockItem item) {
        InventoryRow row = entityManager.find(InventoryRow.class, item.id());
        if (row == null) {
            throw new IllegalStateException("Stock was removed");
        }
        StockMapper.copyChanges(item, row);
        // The managed row will be flushed within the transaction managed by the application layer.
    }
}
```

This example carries two assumptions:

1. `find` and `save` are called inside **the same transaction/persistence context**. If a domain object is held across multiple transactions, appropriate version checks and update conditions must be added; you cannot rely on `EntityManager.find(...)` at save time to prove the prior domain state has not changed.
2. The `StockItem` domain object carries only the ID supplied by the repository. The adapter checks `tenantId` and `sku` on write; the API must still authenticate the tenant from the security context. Strict multi-tenant systems may also require database access policies, filters, or schema isolation.

In an application using direct JDBC, the adapter can replace `EntityManager` with `PreparedStatement` and SQL queries while `StockItem`, DTOs, and use-case contracts remain intact. That is one benefit of well-designed boundaries.

## 9. Application Use Case: Coordinating Transactions and Returning DTOs

The use case defines the **execution sequence**, rather than scattering inventory rules as SQL expressions inside controllers:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class ReserveStockUseCase {
    private final StockRepository repository;

    public ReserveStockUseCase(StockRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public StockResponse reserve(
            UUID authenticatedTenantId, String sku, ReserveStockRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("Missing request");
        }
        StockItem stock = repository.find(authenticatedTenantId, sku)
                .orElseThrow(() -> new IllegalArgumentException("Stock not found"));

        StockItem reserved = stock.reserve(request.quantity());
        repository.save(reserved);
        return new StockResponse(reserved.sku(), reserved.available());
    }
}
```

When Spring genuinely manages the transaction for this call, the execution flow is:

```text
HTTP request
  -> decode and validate Request DTO
  -> extract tenant ID from security context
  -> call ReserveStockUseCase (transaction begins)
     -> repository reads inventory row
     -> mapper creates StockItem
     -> StockItem.reserve(quantity) enforces business rule
     -> repository loads managed InventoryRow and updates available
     -> transaction flush + COMMIT
  -> return StockResponse
```

The Java method constructs `StockResponse` before Spring executes commit at the interceptor boundary; **ordinary callers only receive the result after the transaction interceptor finishes successfully**. If flush/commit fails, the framework can throw an exception instead of returning a success response. Verify the proper transaction manager, proxy/interceptor call path, and rollback configuration. An internal call bypassing the proxy in certain Spring configurations may ignore `@Transactional`.

### When Two Requests Reserve the Same Product Concurrently

Suppose initial stock is 1; two transactions T1 and T2 both read 1, and both create a domain `StockItem(available=0)`:

| Step | T1 | T2 |
| --- | --- | --- |
| 1 | Reads `available=1, version=4` via JPA | — |
| 2 | — | Reads `available=1, version=4` via JPA |
| 3 | Domain returns new stock of 0 | Domain returns new stock of 0 |
| 4 | Flushes row update, increments `version` → 5; commits | — |
| 5 | — | Attempts flush based on version 4 → optimistic locking conflict |

With `@Version` and a properly supporting provider, T2 cannot silently overwrite T1's update as if no contention existed. It will receive `OptimisticLockException` or a framework-translated exception; the transaction must roll back. Retrying the **entire use case** will read stock 0 and reject the reservation.

In practice, T1/T2 ordering can reverse. One of them may wait on a lock and then fail the version check; what must be verified is **the committed outcome**, not an assumed thread ordering.

**Note:** `@Version` guards against conflicts on an entity row; it does not deduplicate business requests by itself. If the same request arrives twice while stock is plentiful, both attempts can succeed unless an **idempotency key** or business constraint is in place. For reservation workflows that record a reservation ticket, write that ticket and deduct inventory in the same transaction, guarded by an appropriate operation identifier.

### Conditional SQL Update Alternative

When only decrementing a quantity on a single row is needed, the persistence adapter can also execute an atomic SQL statement:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity;
```

If the updated row count is 0, the repository must distinguish "not found" from "insufficient stock" per contract. This is an appropriate option when favoring atomic database updates, but **business logic and the repository contract** must clearly specify the behavior so other flows do not deduct stock inconsistently. If using bulk updates alongside JPA, note that they can bypass managed entity state and automatic optimistic locking; manage versions, flush/clear, and the persistence context carefully.

## 10. ID, Equality, and Version Do Not Always Belong to the Same Model

The three layers can use different identifiers because they serve different boundaries:

| Data | Domain | Persistence | DTO |
| --- | --- | --- | --- |
| Identity | `StockItem.id` or domain key (`tenantId`, `sku`) | Primary key `id`, unique (`tenant_id`, `sku`) | Expose ID only when the API contract needs it |
| Version | Can be hidden from domain, or an intentional concurrency token | `version`, `@Version`, `WHERE version = ?` condition | May be exposed as ETag/If-Match for conditional updates |
| Timestamps | Business moments like "when confirmed" | `created_at`, `updated_at`, audit columns | ISO-8601 or API-specified format |
| Relationships | Domain references/aggregate members | Foreign keys, join tables, lazy associations | IDs or nested structures per client needs |

### Be Careful with Equality

- For **value objects**, value-based equality is usually appropriate.
- For **domain entities**, stable identity usually matters more than mutable attributes; two different states of the same order still belong to the same domain entity.
- For **JPA entities**, implementing `equals`/`hashCode` requires care around entity lifecycle, post-persist generated keys, proxies, and collections. Do not default to using all fields or auto-generated `equals` annotations on entities with nested relationships.
- For **DTOs**, equality if needed usually compares transmitted fields, though DTOs are not the authority for business identity.

If the domain chooses `record StockItem`, records default to comparing all fields, including `available`. That fits if the record is treated as a **state snapshot**; if a mutable entity model with ID-based equality is needed, design a different domain class. Do not assume from the word "entity" that every object shares the same equality rules.

## 11. Boundaries Easily Broken

### 11.1. Returning JPA Entities Directly as JSON

```java
// Example requiring careful consideration:
public InventoryRow getStock(UUID id) {
    return entityManager.find(InventoryRow.class, id);
}
```

When a controller serializes an entity directly:

- Adding an internal column to the entity can unexpectedly break or alter the API.
- Lazy associations can trigger extra queries, `LazyInitializationException`, or circular serialization references.
- Internal details, versions, audit fields, or sensitive data can be exposed unintentionally.
- Clients become coupled to schema/ORM details, making migrations harder to ship.

Returning an entity does not always cause an immediate error; the issue is that **the API contract must not be dictated primarily by storage mappings**.

### 11.2. Binding a Request DTO Directly Into a Persistence Entity

```java
// Do not let the framework accept an entire InventoryRow straight from JSON
// and call entityManager.merge(row) when the client may only change quantity.
```

If a client sends extra fields like `tenantId`, `available`, `version`, `role`, or `isApproved` and the framework auto-binds them, the application can suffer **mass assignment** or unauthorized field updates. Use a request DTO containing only writable fields, verify authentication context, and invoke controlled domain behavior.

### 11.3. Placing Every Rule in Controllers or SQL

When controllers check `available`, calculate prices, and update statuses via ad-hoc SQL snippets, API paths, batch jobs, and consumers easily diverge in rules. A domain boundary centralizes behavior; meanwhile, **DB constraints** remain necessary to protect the write point.

### 11.4. Forcing Every Report Through Full Aggregates

Not every read query needs to reconstruct a domain aggregate. A list of 10,000 orders displaying code, total, and status can be fetched via a **DTO projection** straight from a query selecting the right columns. This reduces mapping overhead, memory usage, and unnecessary queries.

Domain models shine when **making business decisions and changing state**; DTO projections usually fit read paths with a well-defined result shape and no domain behavior.

## 12. When an Aggregate Spans Multiple Tables

In real applications, an order involves `orders`, `order_lines`, shipping address, and payment status. The `Order` domain object can enforce "cancelled orders cannot be re-confirmed", "total equals sum of line items after discount rules", and "no line items with negative quantity".

Persistence might look like:

```text
Domain aggregate:
Order
  - orderId
  - customerId
  - status
  - lines: List<OrderLine>
  - confirm(), cancel(), total()

Persistence:
orders(id, customer_id, status, version, ...)
order_lines(id, order_id, sku, quantity, unit_price, ...)

API:
CreateOrderRequest(customer-facing fields)
OrderDetailResponse(id, status, lines, total)
OrderListItemResponse(id, status, total)
```

The mapper must define which relationships are loaded, which objects may mutate, and persistence ordering consistent with foreign keys. Do not enable cascading on every relationship merely to "avoid writing repositories": cross-aggregate deletes/updates can cause severe side effects if ownership is misunderstood.

For actions modifying multiple tables within a single consistency boundary, the transaction should cover the related writes. An aggregate **does not mean** all linked data must share one transaction or one process; business rules must dictate atomic change boundaries.

If a use case updates two independent storage systems, `@Transactional` on a single JPA datasource does not make them a distributed transaction. Outbox, idempotency, reconciliation, or another coordination protocol may be required.

## 13. Mapping and Queries Directly Impact Performance

Clean boundaries do not mean every read/write must allocate many objects and run many queries. Things to measure:

| Issue | Symptom | Improvement Option |
| --- | --- | --- |
| **N+1 queries** | Fetch N orders then lazy-load each line-item collection | Fetch join, entity graph, batch fetching, or query projection per case |
| **Over-fetching** | Only need order total, yet load every line item and relation | Select only required columns into a read-model DTO |
| **Lazy loading outside transaction** | Exceptions or extra queries during response serialization | Complete queries/mapping inside a controlled boundary |
| **Redundant conversions** | Mapping through unnecessary intermediate objects | Simplify the read path while keeping the API contract clear |
| **Lost updates** | Merging detached entities overwrites newer state | `@Version`, conditional updates, explicit transactions |
| **Large batches** | Persistence context holds too many managed entities | Pagination, controlled batch flush/clear, choose suitable write paths |

A query projection such as:

```sql
SELECT sku, available
FROM inventory
WHERE tenant_id = :tenant_id
ORDER BY sku
LIMIT :limit OFFSET :offset;
```

can feed an inventory list directly if the application only needs display fields. However, `OFFSET` pagination can be costly at deep offsets and results may shift as data changes; consider keyset pagination and product read-consistency requirements.

**Do not optimize solely by counting classes.** Measure query counts, transaction duration, memory allocation, latency, and ease of evolution before deciding whether to merge or split models.

## 14. Evolving Schema and API Without Breaking Domain Rules

Suppose the operations team wants to add `reserved` and `damaged` to the storage model to distinguish sellable inventory:

```text
Before:
inventory.available

After:
inventory.on_hand
inventory.reserved
inventory.damaged
available_to_sell = on_hand - reserved - damaged
```

If API, domain, and ORM all treat `available` directly as one column, this change ripples across multiple layers at once. With well-designed boundaries, the adapter can compute domain `availableToSell` from the new storage fields per the defined contract, while the API continues exposing a stable field to clients for a transition period.

This **does not mean the domain never changes**. When the business redefines what "sellable" means, domain rules must be reviewed too. The purpose of layering is to **change the right place with the right responsibility**, not hide real business changes.

Rollout usually requires:

1. **Expand:** add columns/tables and allow old and new application versions to coexist during overlapping deployments.
2. **Migrate/backfill:** populate data under deterministic rules and verify discrepancies.
3. **Switch:** new application uses the new schema; keep the API contract or intentionally version the API.
4. **Contract:** drop old columns/read paths after confirming no dependencies remain.

During migration, review data constraints, legacy rows, deployment rollbacks, indexes, and query plans. Mappers provide a central place to manage conversion, though migrations must still protect data under real load.

## 15. Testing Each Layer According to Its Responsibility

**Domain tests:** run without a database. For example, `reserve(3)` from stock 8 returns 5; `reserve(0)` and `reserve(9)` are rejected; the old object is unmutated. Verifies rules every caller must obey.

**Mapper tests:** verify accurate field mapping, nulls, enums, timestamps, money, and identity; ensure sensitive fields are not accidentally copied from requests into entities. With automated mapping, detect unauthorized fields if added.

**Persistence integration tests:** use a real DBMS or an environment matching constraint/locking behavior. Verify `UNIQUE`, `CHECK`, `@Version`, flush/commit, tenant scoping, transaction state on error, and rollback capability.

**API contract tests:** requests cannot supply internal fields; responses contain only published fields; validate input errors and business error mapping.

**Concurrency tests:** use two transactions on two connections reading and attempting to update the same row; verify at most one valid update wins under conflict, and the losing transaction leaves no partial writes. For retries of the same request, add idempotency keys and business constraints, because optimistic locking **does not** automatically detect two executions of the same intent.

### Questions to Evaluate Boundaries

- If a column is renamed, do domain rules change or only the adapter/mapper?
- If the JSON response changes, why would the persistence entity have to change?
- If a new API only reads aggregates/summaries, must it load the full aggregate?
- Who guarantees `tenantId` comes from an authenticated context and every query scopes properly by tenant?
- If two requests write concurrently, which component detects version conflicts and handles the transaction?
- If a new entry point like a background job or consumer is added, can it reuse the use case and domain rules?

## 16. Self-Check Exercises

**Scenario 1.** `OrderEntity` has `@Entity` and `@OneToMany`, and the controller returns it raw as JSON. After adding an `internalNote` column, the API begins exposing that field. Which boundary is tightly coupled, and how do you fix it?

**Scenario 2.** A client sends JSON containing `quantity` and `tenantId`, and the controller maps both straight onto the entity. Why is this a security risk? Where should `tenantId` come from?

**Scenario 3.** Two transactions both call `StockItem.reserve(1)` on initial stock 1 and both produce a new object with stock 0. Is the domain object wrong? Which mechanism must arbitrate at save time?

**Scenario 4.** A list screen of 5,000 orders only needs ID, status, and total amount. Is it mandatory to load the entire `Order` aggregate and its line-item relationships?

**Scenario 5.** A team uses `@Version` and assumes that a client sending the exact same request twice is guaranteed to create only one order ticket. Is this claim true?

**Scenario 6.** The schema changes from a single `available` column to three columns: `on_hand`, `reserved`, and `damaged`. Which classes need review, and how do you deploy without breaking clients on the old API?

**Scenario 7.** A repository method returns a `managed` entity, and after exiting the transaction, the controller accesses a lazy `orderLines` collection. What can happen?

**Suggested answers:**

1. The API is exposing the persistence entity directly. Use a response DTO explicitly specifying published fields, mapped inside a controlled boundary.
2. The client can forge a tenant and alter unauthorized data. Derive tenant from a verified authentication context; request DTOs must contain only allowed input fields.
3. The domain enforces rules on each snapshot, while transactions and the database must resolve concurrency via version checks, locks, or conditional updates.
4. No. A DTO projection or query read model saves queries, transferred data, and memory.
5. False. `@Version` detects concurrent write conflicts on an entity; retries of the same intent require operation identifiers and appropriate data constraints.
6. The adapter and mapper definitely need review; the domain may need updates if business semantics change. Use multi-step migrations and intentional API contracts.
7. Out-of-boundary queries or lazy initialization errors can occur; fetch/map required data inside the proper transaction or use a projection.

## Conclusion

**Domain objects** hold business rules and invariants; **persistence entities** serve mapping, identity, and change tracking at the database; **DTOs** define data accepted or published across communication boundaries. Mappers and repository adapters connect those roles, while application use cases coordinate transactions and business state transitions.

When designing persistence in Java, clarify **who may change which data**, **where invariants are checked**, **when conflicts are detected**, and **whether API contracts need to know table structures**. Model separation is a tool to answer these questions cleanly; the degree of separation should fit your business complexity, security requirements, schema evolution needs, and real performance costs.
