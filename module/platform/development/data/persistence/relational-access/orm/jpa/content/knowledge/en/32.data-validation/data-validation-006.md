# Handling Validation Errors and Transaction State

In Java applications using **Jakarta Persistence (JPA)**, data can be validated at multiple layers: when receiving an HTTP request, when a service enforces business rules, when JPA synchronizes entities to the database, and when the database enforces constraints like `NOT NULL`, `UNIQUE`, `CHECK`, and foreign keys. When a check fails, the question is not just **"which error do we return to the user?"**—it is also **"what has the transaction written, can it still commit, and where must it roll back?"**.

Consider an order creation API:

```text
POST /api/orders
       |
       v
Validate request DTO
       |
       v
Service business validation
       |
       v
EntityManager.persist(order)
       |
       v
Flush / Bean Validation / SQL constraints
       |
       v
Commit or rollback
       |
       v
HTTP response
```

If `quantity` is invalid at the controller, the request can be rejected **before opening a write transaction**. Yet if validation fails during `flush()`, the JPA transaction may already be marked for rollback; catching the exception and trying to keep saving on the same persistence context is dangerous. If the database rejects a foreign key or duplicate unique value, the error can also appear **later than `persist()`**, even at commit.

This lesson explains **handling validation errors and transaction state** in the **Data Validation** chapter of **Data Persistence Relational Access ORM JPA**: validation layering, JPA integration with Jakarta Bean Validation, where errors arise and exception wrapping, `rollback-only` semantics, writing safe transactions in JPA and Spring, returning HTTP errors, retries, bulk operations, concurrency scenarios, and testing.

## 1. Four Data Validation Layers and Their Responsibilities

A resilient system does not put all validation into a single annotation.

| Layer | What Does It Check? | Typical Timing | Example |
|---|---|---|---|
| **Request validation** | Request shape, data types, bounds, field validity | During deserialization/validation at API boundary | `@NotBlank`, `@Size`, `@Positive` on DTO |
| **Business/domain validation** | Rules depending on state, permissions, workflows, or multiple entities | Inside service/domain commands | `SHIPPED` orders cannot revert to `DRAFT` |
| **JPA entity validation** | Jakarta Bean Validation constraints on entities per lifecycle groups | Before matching INSERT/UPDATE/REMOVE lifecycle events when provider integrates validation | Entity `@NotNull`, `@DecimalMin` |
| **Database constraints** | Preserves integrity regardless of which writer writes to the DB | When DB executes SQL, or at commit if deferred | `UNIQUE`, `FOREIGN KEY`, `CHECK`, `NOT NULL` |

These layers **complement** rather than replace each other. DTO validation rejects invalid requests early with friendly messages; database constraints protect against races and writers outside the API; JPA entity validation protects persistent entity state when operations pass through integrated lifecycles.

### 1.1. Three Errors with the Same User Meaning Yet Different Sources

Suppose a user submits quantity `-5`:

```java
public record CreateItemRequest(
    @Positive int quantity
) {}
```

If the controller uses `@Valid`, DTO validation stops the request immediately.

Yet a background job might construct:

```java
OrderItem item = new OrderItem(-5);
em.persist(item);
```

There, Bean Validation integrated with JPA detects `@Positive` on the entity at the lifecycle event.

If another JDBC job bypasses both DTO and JPA, database `CHECK (quantity > 0)` is the final barrier stopping corrupt data—if the schema defines that constraint.

### 1.2. Does `@NotNull` on an Entity Guarantee `NOT NULL` in the DB?

Never assume that. Whether DDL generators emit DDL from validation metadata depends on provider, configuration, and schema-generation mode. When production relies on migrations, **define database constraints explicitly** and verify they are actually present.

### 1.3. When Are Database Constraints Needed Despite Validation?

Example: product code uniqueness:

```text
T1 checks SKU-101 does not exist
T2 checks SKU-101 does not exist
T1 INSERTS SKU-101
T2 INSERTS SKU-101
```

Both pre-checks were "true" at read time. Only an **enforced `UNIQUE` constraint in the DB** (or a properly designed equivalent synchronization mechanism) protects uniqueness against such races.

## 2. An Entity Model with Validation

Suppose the system has tables `orders` and `order_items`.

### 2.1. `SalesOrder` Entity

```java
package example.sales.domain;

import jakarta.persistence.*;
import jakarta.validation.constraints.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(
    name = "sales_orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_order_tenant_code",
        columnNames = {"tenant_id", "order_code"}
    )
)
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false,
            updatable = false)
    private String tenantId;

    @NotBlank
    @Size(max = 40)
    @Column(name = "order_code", nullable = false,
            length = 40)
    private String orderCode;

    @NotNull
    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @NotNull
    @Column(name = "created_at", nullable = false,
            updatable = false)
    private Instant createdAt;

    @Version
    private Long version;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderItem> items = new ArrayList<>();

    protected SalesOrder() {}

    public SalesOrder(
            String tenantId,
            String orderCode,
            Instant createdAt) {
        this.tenantId = tenantId;
        this.orderCode = orderCode;
        this.createdAt = createdAt;
        this.status = OrderStatus.DRAFT;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getOrderCode() { return orderCode; }
    public OrderStatus getStatus() { return status; }
    public Long getVersion() { return version; }

    public void addItem(OrderItem item) {
        if (item == null) {
            throw new IllegalArgumentException(
                "Order item is required");
        }
        items.add(item);
        item.assignOrder(this);
    }

    public void markPaid() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only draft orders can be paid");
        }
        if (items.isEmpty()) {
            throw new IllegalStateException(
                "Cannot pay empty order");
        }
        status = OrderStatus.PAID;
    }
}
```

Enum:

```java
public enum OrderStatus {
    DRAFT, PAID, SHIPPED, CANCELLED
}
```

### 2.2. `OrderItem` Child Entity

```java
package example.sales.domain;

import jakarta.persistence.*;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_items")
public class OrderItem {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @NotBlank
    @Size(max = 80)
    @Column(name = "sku", nullable = false, length = 80)
    private String sku;

    @Positive
    @Column(name = "quantity", nullable = false)
    private int quantity;

    @NotNull
    @DecimalMin("0.00")
    @Column(name = "unit_price", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal unitPrice;

    protected OrderItem() {}

    public OrderItem(
            String sku, int quantity,
            BigDecimal unitPrice) {
        this.sku = sku;
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    void assignOrder(SalesOrder order) {
        this.order = order;
    }
}
```

These snippets illustrate constraint placement and transaction behavior; running them requires full JPA bootstrap, constructors/methods, mappings, and database schemas.

### 2.3. Corresponding Database Constraints

Conceptual DDL:

```sql
CREATE TABLE sales_orders (
    id          BIGINT PRIMARY KEY,
    tenant_id   VARCHAR(64) NOT NULL,
    order_code  VARCHAR(40) NOT NULL,
    status      VARCHAR(30) NOT NULL,
    created_at  TIMESTAMP NOT NULL,
    version     BIGINT NOT NULL,
    CONSTRAINT uq_order_tenant_code
        UNIQUE (tenant_id, order_code)
);

CREATE TABLE order_items (
    id          BIGINT PRIMARY KEY,
    order_id    BIGINT NOT NULL,
    sku         VARCHAR(80) NOT NULL,
    quantity    INTEGER NOT NULL,
    unit_price  DECIMAL(15, 2) NOT NULL,
    CONSTRAINT fk_item_order
        FOREIGN KEY (order_id)
        REFERENCES sales_orders(id),
    CONSTRAINT ck_item_quantity
        CHECK (quantity > 0),
    CONSTRAINT ck_item_price
        CHECK (unit_price >= 0)
);
```

DB dialects and migrations may vary; legacy data needs handling when adding constraints. `@Version` addresses entity optimistic concurrency, not `UNIQUE`, foreign keys, or `CHECK`.

## 3. DTO Validation and Entity Validation Serve Different Purposes

Request DTOs expose only fields clients are permitted to send:

```java
package example.sales.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import java.util.List;

public record CreateOrderItemRequest(
    @NotBlank @Size(max = 80) String sku,
    @Positive int quantity,
    @NotNull @DecimalMin("0.00") BigDecimal unitPrice
) {}

public record CreateOrderRequest(
    @NotBlank @Size(max = 40) String orderCode,
    @NotEmpty
    @Size(max = 100)
    List<@Valid CreateOrderItemRequest> items
) {}
```

Here:

- Clients **cannot** send `tenantId` to alter ownership.
- Clients cannot choose `status = PAID`.
- Entity graphs with JPA associations are not deserialized directly.
- Request DTO validation catches errors before constructing entities.
- Entity constraints still check persistent state when mutated by other jobs or services.

### 3.1. API Structure Need Not Match the Persistence Model

An API might let clients submit `unitPrice` only for privileged roles, or omit prices entirely and look up server pricing tables. DTO validation only checks input shape; **it does not verify whether a price is authorized**. The latter belongs to authorization and domain logic.

### 3.2. `@Valid` and Cascading Validation

`@Valid` cascades validation down into nested objects. In the DTO:

```java
List<@Valid CreateOrderItemRequest> items
```

validates each element. Without `@Valid` placed appropriately in the graph, validating the parent **does not automatically** check nested objects' constraints.

In JPA entity models, `cascade = CascadeType.PERSIST` is **persistence cascade**, whereas `@Valid` is **Bean Validation cascade**. They are not synonymous.

### 3.3. Do Not Use Validation Annotations Instead of a Business State Machine

`@NotNull OrderStatus status` only ensures status is non-null; it does not verify whether `SHIPPED -> DRAFT` is legal. State rules belong in domain methods, services, or context-aware custom constraints.

## 4. When Does JPA Invoke Jakarta Bean Validation?

In Jakarta Persistence, when a compatible Bean Validation provider is present and configured, the persistence provider automatically validates at standard lifecycle events.

The primary events are:

- **Pre-persist**: a new entity is about to be persisted/inserted.
- **Pre-update**: a managed entity has changes requiring an `UPDATE`.
- **Pre-remove**: groups can be configured; by default, no validation runs like pre-persist/pre-update.

### 4.1. Validation Does Not Run Immediately on Setters

```java
order.setOrderCode("");
```

Plain Java setters do not automatically throw `ConstraintViolationException` unless the setter validates itself. With JPA lifecycle integration, errors normally surface when the provider runs pre-update/pre-persist validation near flush time.

### 4.2. `persist()` Does Not Always Emit SQL Immediately

```java
em.persist(order);
// INSERT SQL may not have been sent yet.

em.flush();
// Provider synchronizes pending changes and may run validation.
```

Exact SQL and lifecycle timing depend on ID generation, flush mode, provider, and transaction context. Never write code assuming "`persist` succeeded, so the entity is valid and stored in the DB."

### 4.3. `@PreUpdate` May Not Run When There Is No `UPDATE`

If no persistent state changed requiring a SQL `UPDATE`, the provider may skip firing pre-update events. Thus JPA entity validation **cannot replace** an explicit validation call when business rules require validating an unmodified object.

### 4.4. When an Invalid Entity Is Already in Context

Suppose a managed entity field is changed to an invalid value:

```java
order.setOrderCode(" ");
```

When the transaction flushes, validation fails before `UPDATE` executes. Catching the error, fixing the field, and trying to continue saving **in the same transaction already marked `rollback-only`** is neither portable nor safe recovery.

## 5. Persistence Unit Validation Modes

Jakarta Persistence provides `ValidationMode` and `validation-mode` configuration.

| Mode | Meaning |
|---|---|
| `AUTO` | Automatically integrates validation if a compatible provider is present |
| `CALLBACK` | Requires lifecycle validation integration; must fail per contract if environment lacks support |
| `NONE` | Disables automatic JPA lifecycle validation |

Configuration example:

```xml
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">
  <persistence-unit name="salesPU"
                    transaction-type="RESOURCE_LOCAL">
    <class>example.sales.domain.SalesOrder</class>
    <class>example.sales.domain.OrderItem</class>
    <validation-mode>CALLBACK</validation-mode>
  </persistence-unit>
</persistence>
```

This is an illustrative skeleton; running it requires a JPA provider, Bean Validation provider, datasource, and complete metadata.

### 5.1. `AUTO` Does Not Mean "Validate Every Object Always"

Never assume enabling `AUTO` means:

- Every request DTO is validated.
- Every entity in the persistence context is validated on every flush.
- Bulk `UPDATE`/`DELETE` validates every row.
- Every DB constraint has a validation equivalent.

`AUTO` governs **lifecycle validation integration**, not all data operations.

### 5.2. `NONE` Does Not Disable Controller Validation

With `validation-mode = NONE`, HTTP frameworks still validate DTOs via `@Valid`, services can still invoke `Validator.validate(...)`, and the database still enforces constraints. It disables only automatic JPA lifecycle validation.

### 5.3. When to Use `CALLBACK`?

When JPA entity validation is mandatory for the persistence lifecycle and you want missing-provider misconfigurations caught early at startup. Still, never rely on `CALLBACK` alone for rules requiring database constraints or access control.

## 6. Validation Groups for Persist, Update, and Remove

Bean Validation lets you partition constraints into **groups**.

```java
package example.sales.validation;

public interface OnCreate {}
public interface OnUpdate {}
```

Entity:

```java
@NotBlank(groups = OnCreate.class)
@Column(name = "initial_code")
private String initialCode;

@NotNull(groups = {OnCreate.class, OnUpdate.class})
private Instant effectiveAt;
```

The provider can be configured to apply different groups for each persistence lifecycle event.

Standard properties:

```properties
jakarta.persistence.validation.group.pre-persist
jakarta.persistence.validation.group.pre-update
jakarta.persistence.validation.group.pre-remove
```

Normally, pre-persist and pre-update use `Default` unless overridden; pre-remove runs no validation groups by default.

### 6.1. Configuration Example

```xml
<properties>
  <property
    name="jakarta.persistence.validation.group.pre-persist"
    value="example.sales.validation.OnCreate"/>
  <property
    name="jakarta.persistence.validation.group.pre-update"
    value="example.sales.validation.OnUpdate"/>
</properties>
```

This illustrates assigning groups per lifecycle event. To keep `Default` constraints running as well, configure groups accordingly; do not assume choosing `OnCreate` automatically includes `Default` constraints.

### 6.2. Why Not Validate Before Remove by Default?

An older entity might hold fields invalid under current rules, yet the system must still permit deleting it. Requiring all current constraints to pass before removal could block cleanup of broken records. Enable pre-remove validation selectively only when a clear business rule requires it.

### 6.3. Validation Groups Do Not Change Transaction Boundaries

Using `OnCreate`/`OnUpdate` does not alter flush/commit timing or rollback semantics. It only selects **which constraint groups** run at each lifecycle event.

## 7. Jakarta Validation's `ConstraintViolationException`

When Bean Validation evaluates an entity and detects errors, the core exception is:

```java
jakarta.validation.ConstraintViolationException
```

It holds a set of `ConstraintViolation<?>` describing failed constraints.

Example:

```java
try {
    em.flush();
} catch (jakarta.validation.ConstraintViolationException e) {
    for (var violation : e.getConstraintViolations()) {
        String path =
            violation.getPropertyPath().toString();
        String message = violation.getMessage();

        System.err.printf(
            "Invalid property %s: %s%n",
            path, message);
    }
    throw e;
}
```

This example **inspects the errors and rethrows** so the transaction boundary rolls back; it is not a recipe for trying to patch the failed transaction and keep flushing.

### 7.1. What Does a Violation Contain?

A `ConstraintViolation<T>` provides:

- `getPropertyPath()`: property path, e.g., `orderCode` or `items[0].quantity` depending on object graph/validation path.
- `getMessage()`: interpolated validation message.
- `getMessageTemplate()`: original template, possibly containing keys/expressions.
- `getInvalidValue()`: rejected value.
- `getRootBean()` and `getLeafBean()`: involved objects.
- `getConstraintDescriptor()`: constraint metadata.

### 7.2. Never Return Raw `getInvalidValue()` to HTTP or Logs

`invalidValue` may contain passwords, tokens, addresses, payment details, or personal data. Build client responses from **whitelisted paths and error codes**, never by serializing full `ConstraintViolation` objects or entity graphs.

### 7.3. One Exception Can Carry Multiple Violations

If an entity violates both `orderCode` and `effectiveAt`, `getConstraintViolations()` contains both. Do not assume any fixed ordering in the set; sort deterministically by field/code if stable response ordering is needed.

### 7.4. Messages Are Not Stable Error Codes

`"must not be blank"` can change across locales, validation providers, or resource bundles. For stable API contracts, return:

```json
{
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "orderCode",
      "code": "NOT_BLANK",
      "message": "Order code must not be blank"
    }
  ]
}
```

Note that mapping a `ConstraintViolation` to `NOT_BLANK` must be defined by application policy; never derive stable error codes purely from human-readable text.

## 8. Same Name `ConstraintViolationException`, Different Packages

In Hibernate-based stacks, you can encounter at least **two completely different exceptions**:

| Exception | Package | Typical Source |
|---|---|---|
| `ConstraintViolationException` | `jakarta.validation` | Bean Validation constraint failed |
| `ConstraintViolationException` | `org.hibernate.exception` | Database rejected SQL due to an integrity constraint |

Example:

```java
catch (jakarta.validation.ConstraintViolationException e) {
    // Bean Validation errors:
    // property paths, message templates, groups...
}
```

differs from:

```java
catch (org.hibernate.exception.ConstraintViolationException e) {
    // Database constraint error via Hibernate.
    // May expose constraintName / SQLException.
}
```

### 8.1. Why Are They Easily Confused?

Both share the same short class name yet behave differently:

- Jakarta Validation's exception carries `ConstraintViolation`s suited for building field errors.
- Hibernate's database exception wraps a `SQLException` and constraint name when provided by the driver/dialect; **it has no Bean Validation `getConstraintViolations()`**.
- Spring often translates DB errors into `DataIntegrityViolationException` rather than letting raw Hibernate exceptions reach controllers.

### 8.2. Avoid Wrong Imports

Use fully qualified names in services or logging if needed:

```java
if (failure instanceof
        jakarta.validation.ConstraintViolationException) {
    // ...
}
```

Never catch Hibernate's database exception and expose `SQLException.getMessage()` straight to users as a validation message; it leaks schema, SQL, and table names.

### 8.3. Database Errors Differ from Bean Validation

A database constraint can fail even when all entity constraints are valid:

- Two transactions create the same `order_code` in the same tenant.
- A foreign key references a deleted customer.
- A `CHECK` on totals/quantities is not modeled in Bean Validation.
- Deadlocks, serialization conflicts, or optimistic locking failures.
- Constraints evaluated at commit rather than when the insert ran.

Classify DB errors by **constraint and business semantics**, rather than treating all of them as HTTP 400 field errors.

## 9. Validation Errors Can Arise at Multiple Points in Time

A simple-looking method:

```java
@Transactional
public Long createOrder(CreateOrderRequest request) {
    SalesOrder order =
        mapToOrder(request);

    em.persist(order);
    return order.getId();
}
```

can mislead readers into thinking all errors occur on `em.persist(order)`. In reality:

1. DTO validation runs **before the service method is invoked**.
2. Domain methods can throw immediately when constructing the entity.
3. Bean Validation can execute during persist/update lifecycle processing, often tied to flush.
4. SQL integrity errors occur when statements execute.
5. Some errors are detected only at **transaction commit**, potentially after the service method body returns.

### 9.1. Timeline

```mermaid
sequenceDiagram
    participant C as Controller
    participant S as Transactional Service
    participant J as JPA Provider
    participant D as Database

    C->>C: Validate request DTO
    C->>S: createOrder(request)
    S->>J: persist(order)
    J-->>S: Entity managed / pending insert
    S->>J: flush / transaction completion
    J->>J: Lifecycle validation
    alt Bean Validation failed
        J-->>S: ConstraintViolationException
        S-->>C: Transaction fails / rollback
    else Entity constraints valid
        J->>D: INSERT/UPDATE
        alt DB constraint failed
            D-->>J: SQL constraint error
            J-->>S: Persistence/framework exception
            S-->>C: Transaction fails / rollback
        else SQL accepted
            D-->>J: Statement result
            J-->>S: Flush completed
            S->>D: COMMIT
            D-->>S: Commit success or failure
            S-->>C: Success only if transaction completes
        end
    end
```

The diagram shows logical flow; `flush` need not be called explicitly, and exceptions may emerge at different boundaries depending on the transaction manager.

### 9.2. Flush Mode Affects SQL and Validation Timing

Under `FlushModeType.AUTO`, the provider may flush before a matching query so the query observes pending changes. Consequently, a validation error can surface on `getResultList()` rather than on the preceding `persist`.

Under `FlushModeType.COMMIT`, behavior before queries differs, yet the provider still flushes at commit. **Changing flush mode neither disables validation nor guarantees commit succeeds.**

### 9.3. Deferred Database Constraints

Some RDBMSs support deferred constraints—such as foreign keys or unique constraints checked at transaction end. An `INSERT` may succeed temporarily while **`COMMIT` is rejected**.

Hence `em.flush()` succeeding **does not prove the transaction will commit**. Never emit "saved successfully" notifications or external side effects before final transaction completion.

## 10. Understanding `flush()`, `commit()`, and `rollback()`

| Operation | Meaning | Do Not Confuse With |
|---|---|---|
| `em.persist(entity)` | Enlists new entity in persistence context and schedules INSERT per lifecycle | SQL committed |
| `em.flush()` | Synchronizes pending changes to DB inside the transaction | Commit |
| `transaction.commit()` | Attempts to finish the transaction successfully, including needed flushes | Merely "pushing SQL" |
| `transaction.rollback()` | Discards uncommitted transactional DB changes | Reverting external side effects |
| `em.clear()` | Detaches managed entities in the context | Rollback or fixing a failed transaction |

### 10.1. Example

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

SalesOrder order = new SalesOrder(
    tenantId, "SO-2026-001", Instant.now());
em.persist(order);

em.flush();  // May throw validation/DB exception.
tx.commit(); // Can also fail.
```

If `flush` succeeds yet `commit` fails, never return a success response. All transactional writes are saved **only after commit actually succeeds**.

### 10.2. Why Not Call `clear()` to "Fix the Error"?

`clear` only detaches objects; it does not turn a `rollback-only` transaction back into a committable one. A constraint violation fails the unit of work—not merely a dirty cache.

### 10.3. Never Emit External Events Right After Flush

If flush inserted a row before commit, an external email or message broker could receive an event even though the DB transaction later rolls back. Use an outbox or after-commit workflow instead of treating flush as commit.

## 11. Transaction States: Active, Rollback-Only, and Completed

Every transaction follows a lifecycle, observable differently across resource-local JPA, JTA, and Spring.

```text
             begin
      NEW -------------> ACTIVE
                           |
             +-------------+-------------+
             |                           |
          all valid              validation/DB error
             |                           |
          commit                  rollback-only
             |                           |
         COMMITTED                     rollback
                                         |
                                      ROLLED BACK
```

Once a transaction is marked **`rollback-only`**, the system has determined that transaction **cannot commit successfully**. Subsequent Java code may keep executing, yet that will not make the unit of work valid.

### 11.1. Rollback-Only Differs from Completed Rollback

- **Rollback-only**: the transaction may still be active, yet marked so only rollback is permitted.
- **Rolled back**: rollback has actually executed and the transaction is finished.
- **Active**: a transaction is in progress; active alone does not prove it is committable.
- **Committed**: the transaction completed successfully.

This is a general conceptual model. Not every transaction API exposes identical state enums or queries.

### 11.2. Errors Before Opening a Transaction

Controller rejects a request DTO via `@NotBlank` before the service starts a transaction: **there is no write transaction to roll back**. Never open a write transaction just for simple request validation.

### 11.3. Errors Inside a Transaction

When JPA lifecycle Bean Validation fails while the context participates in a transaction, the persistence provider marks it `rollback-only` per integration semantics. Fixing the entity and continuing to commit in the same unit of work is neither portable nor safe recovery.

### 11.4. Database SQL Errors

After a `SQLException`, many DBs, drivers, and transaction managers consider the transaction failed and allow only rollback; the provider's persistence context may also be unsafe to reuse. **Roll back and open a fresh transaction/context**, rather than continuing to persist other entities in the same context.

## 12. `EntityTransaction` in Resource-Local JPA

When bootstrapping a resource-local `EntityManager`, manage transactions via:

```java
EntityTransaction tx = em.getTransaction();
```

Methods:

```java
tx.begin();
tx.commit();
tx.rollback();
tx.isActive();
tx.getRollbackOnly();
tx.setRollbackOnly();
```

### 12.1. Checking Rollback-Only

```java
if (tx.isActive() && tx.getRollbackOnly()) {
    // Unit of work must not be considered committable.
    tx.rollback();
}
```

You do not need `getRollbackOnly()` in every catch block: once an operation throws a persistence or validation exception while the transaction is active, the safe rule is **roll back the failed unit of work**.

### 12.2. Safe Structure with `try/catch/finally`

```java
public Long createOrder(
        EntityManagerFactory emf,
        String tenantId,
        String orderCode) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        SalesOrder order = new SalesOrder(
            tenantId, orderCode, Instant.now());
        em.persist(order);

        tx.commit();
        return order.getId();

    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
        throw failure;

    } finally {
        em.close();
    }
}
```

Key points:

- The `EntityManager` serves a single unit of work here.
- If persist/flush/commit throws a `RuntimeException`, attempt rollback if the transaction is active.
- Never swallow the original exception.
- Close the `EntityManager` whether successful or failed.
- Never reuse a context after a persistence failure.
- `return` occurs only after `tx.commit()` succeeds.

This compact snippet omits fatal JVM errors, retries, and logging; real applications should use standard framework resource/transaction management.

### 12.3. Never Use `getTransaction()` with a JTA-Managed `EntityManager`

An `EntityManager` bound to JTA/container-managed transactions forbids calling `em.getTransaction().begin()` as in resource-local mode. JTA/Spring/the container owns transaction boundaries. Never mix transaction ownership models.

### 12.4. Commit Errors May Be Wrapped Exceptions

In resource-local JPA, `commit` can throw `jakarta.persistence.RollbackException` when unable to commit; the root cause may be a wrapped validation or DB constraint exception. When classifying errors, walk the cause chain **with bounded depth**, rather than inspecting only the outermost exception class.

## 13. Transactions with Spring `@Transactional`

Spring commonly manages transactions via:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long create(CreateOrderRequest request,
                       String authorizedTenantId) {
        SalesOrder order =
            toEntity(request, authorizedTenantId);

        em.persist(order);

        return order.getId();
    }
}
```

Spring opens a transaction at the proxy/aspect boundary, runs the method, and commits/rolls back per rules. Service code does not call `em.getTransaction()` when Spring owns the transaction.

### 13.1. Errors Occurring After Method `return`

The method body returns `order.getId()`; yet the Spring transaction interceptor still flushes and commits before the proxy call finishes. If validation fails at transaction completion, the controller receives an exception rather than success.

Hence:

```java
Long id = orderService.create(request, tenantId);
return ResponseEntity.created(...).build();
```

builds a success response only if the transactional service call completed normally—assuming the transaction boundary actually lives at the service rather than an outer enclosing layer.

### 13.2. Spring's Default Rollback Rules

With standard `@Transactional` settings:

- Unchecked exceptions (`RuntimeException`) and `Error` trigger rollback by default.
- Checked exceptions **do not** trigger rollback by default unless `rollbackFor` or another policy is configured.

Example:

```java
@Transactional(rollbackFor = BusinessValidationException.class)
public void submitOrder(...) throws BusinessValidationException {
    // ...
    throw new BusinessValidationException(
        "Order is not eligible");
}
```

Assuming `BusinessValidationException` extends `Exception` (checked). If you prefer unchecked domain exceptions, extend `RuntimeException` and default rollback rules already apply.

### 13.3. `noRollbackFor` Cannot Fix a Transaction Failed by JPA or the DB

Once the JPA provider or DB has marked the transaction `rollback-only` after a persistence failure:

```java
@Transactional(noRollbackFor = SomeException.class)
```

cannot "revive" the transaction into a success. It affects only the transaction interceptor's rollback decision for matching exceptions; **it cannot override failure state in the persistence provider or database**.

### 13.4. Never Catch and Swallow Validation Exceptions in the Same Transaction

Anti-pattern:

```java
@Transactional
public void importOrders(List<CreateOrderRequest> inputs) {
    for (var input : inputs) {
        try {
            em.persist(toEntity(input));
            em.flush();
        } catch (ConstraintViolationException ex) {
            // Dangerous: swallows error and continues in the same tx.
        }
    }
}
```

After a flush error, the persistence context/transaction may be `rollback-only`; continuing the loop **gives no guarantee** valid records will commit. For partial success, isolate each item or chunk into its own transaction under an explicit policy.

### 13.5. Self-Invocation Bypasses `@Transactional`

In Spring proxy mode:

```java
public void outer() {
    this.innerTransactional(); // internal call
}

@Transactional
public void innerTransactional() {
    // ...
}
```

Calling `this.innerTransactional()` bypasses the proxy, so transaction advice on `innerTransactional` may not run. If actual transaction boundaries differ from expectations, validation and rollback timing change too. Use clean public service boundaries or `TransactionTemplate`.

## 14. `UnexpectedRollbackException`: Why a Method "Looks Successful" Yet Still Rolls Back

A frequent Spring scenario:

```java
@Transactional
public void processOrder(...) {
    try {
        innerService.persistSomething(...);
    } catch (RuntimeException ex) {
        log.warn("Ignored failure", ex);
    }

    // Code continues and returns normally.
}
```

If `innerService` participates in the **same transaction** (e.g., propagation `REQUIRED`) and an exception marked the transaction `rollback-only`, catching the exception in the outer method **does not clear the `rollback-only` flag**. When Spring attempts to commit, the transaction manager throws:

```java
org.springframework.transaction.UnexpectedRollbackException
```

to report that the transaction rolled back even though the outer caller expected a commit.

### 14.1. Timeline

```text
Outer @Transactional starts T1
    |
    v
Inner @Transactional(REQUIRED) joins T1
    |
    v
JPA Bean Validation / DB constraint fails
    |
    v
T1 marked rollback-only
    |
    v
Outer catches exception and returns normally
    |
    v
Spring attempts to complete transaction
    |
    v
UnexpectedRollbackException / rollback
```

This outcome is **far better** than silently reporting success while the database did not commit.

### 14.2. Do Not "Fix" This by Dropping the Transaction

Removing `@Transactional` just to silence the exception breaks atomicity. Choose the real remedy intentionally:

- For **all-or-nothing**: let the exception propagate and roll back the entire transaction.
- For **partial success**: separate independent operations into truly independent transactions.
- For pre-DB checks: run programmatic validation and business checks before opening a write transaction when appropriate.
- For writing audit logs even when a transaction fails: use an independent transaction or outbox per requirements, avoiding implicit coupling.

### 14.3. Where Should Exceptions Be Caught?

Typically catch **outside the transaction boundary** to construct HTTP responses, rather than suppressing persistence failures mid-transaction. If a service must translate errors, catch and rethrow another unchecked domain/application exception so the transaction still rolls back.

## 15. Programmatic Validation: Checking Before Writing

Jakarta Bean Validation provides:

```java
import jakarta.validation.Validator;
import jakarta.validation.ConstraintViolation;
```

Example:

```java
public final class InputValidator {

    private final Validator validator;

    public InputValidator(Validator validator) {
        this.validator = validator;
    }

    public <T> void validate(T input) {
        Set<ConstraintViolation<T>> violations =
            validator.validate(input);

        if (!violations.isEmpty()) {
            throw new InputValidationException(violations);
        }
    }
}
```

`InputValidationException` is an application-defined exception; in production, avoid retaining or serializing full object graphs carrying sensitive values in client responses. Add `Set` and related imports as needed.

### 15.1. Validate Before Opening a Transaction When Possible

```text
Parse request
    |
    v
Validate DTO
    |
    +-- invalid -> 400/422, no write transaction opened
    |
    v
Begin transactional command
    |
    v
Business rules + persist
```

Benefits: common errors fail early, saving transaction/connection overhead and simplifying per-field error responses.

### 15.2. Programmatic Validation Does Not Make DB Checks Redundant

Even when `validator.validate(dto)` returns zero violations:

- Database state may change from concurrent transactions.
- Unique constraints may fail.
- FKs may become invalid.
- Entities may be mis-mapped from DTOs.
- Business rules may depend on server-side state absent from the DTO.

Therefore DB constraints and transactional commands remain mandatory.

### 15.3. Validating Entities Before `persist`?

You can call:

```java
Set<ConstraintViolation<SalesOrder>> violations =
    validator.validate(order);
```

to fail fast before `persist`. Yet keep **groups** and **cascading validation** in mind: a plain `validate(order)` call does not automatically mirror custom JPA lifecycle groups unless passed explicitly, and being valid before `persist` does not guarantee state stays valid after subsequent mutations.

### 15.4. Should You Validate the Same Object Twice?

Sometimes yes: DTO validation secures the request boundary, while JPA lifecycle validation acts as a safety net for persisted state. Still, avoid repeating expensive validations needlessly; divide responsibilities cleanly rather than running DB-querying domain checks inside every Bean Validation callback.

## 16. Business Validation: Throwing Intentional Errors

Example:

```java
public void markPaid() {
    if (status != OrderStatus.DRAFT) {
        throw new InvalidOrderTransitionException(
            status, OrderStatus.PAID);
    }

    if (items.isEmpty()) {
        throw new InvalidOrderTransitionException(
            "Cannot pay an empty order");
    }

    status = OrderStatus.PAID;
}
```

If `InvalidOrderTransitionException` extends `RuntimeException`, Spring `@Transactional` rolls back when the exception exits the transactional method. That is an **application exception**, not `jakarta.validation.ConstraintViolationException`.

### 16.1. Error Taxonomy

| Category | Example | Typical Ownership |
|---|---|---|
| Input format | String too long, negative quantity | Request validation |
| Invalid entity state | Blank `orderCode` before UPDATE | JPA lifecycle validation |
| Domain transition | Invalid `SHIPPED → DRAFT` | Business validation |
| Authorization | Tenant A edits Tenant B's order | Security |
| Database integrity | `UNIQUE`/`FK`/`CHECK` violation | RDBMS |
| Concurrency | Optimistic version conflict | Transaction consistency |
| Infrastructure | Connection timeout, DB unavailable | Reliability |

### 16.2. Never Map Every Error to 400

A database outage is not a client validation error. Nor should raw domain internals leak in a 400 response. HTTP statuses and messages must reflect root causes in a controlled way.

### 16.3. Check Authorization Before Disclosing Violation Details

If a user lacks access to `Order#101`, the API must not reveal that the order exists or which specific fields are invalid. Query scoping and HTTP error mapping must uphold tenant and ownership policies.

## 17. Mapping HTTP Errors: 400, 422, 409, 412, 500

Typical API contract:

| Scenario | Possible Status | Notes |
|---|---:|---|
| Unparseable JSON, basic type mismatch | 400 | Malformed request |
| DTO `@NotBlank`/`@Positive` fails | 400 or 422 | Pick consistently per contract |
| Invalid domain state transition | 409 or 422 | Depends on error semantics |
| Unique business key already exists | 409 | Must identify specific constraint |
| `If-Match` mismatch | 412 | Conditional request semantics |
| Entity outside tenant / nonexistent | 403 or 404 | Choose per security policy |
| Provider/DB connection outage | 500/503 | Do not mislabel as client error |
| Unexpected application bug | 500 | Log server-side, hide internals |

### 17.1. Structured Error Response

Example:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Invalid input data",
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "POSITIVE_REQUIRED",
      "message": "Quantity must be greater than 0"
    },
    {
      "field": "orderCode",
      "code": "ORDER_CODE_REQUIRED",
      "message": "Order code must not be blank"
    }
  ],
  "traceId": "req-7df3"
}
```

`traceId` is illustrative; production should use system-generated correlation IDs adhering to logging/privacy policies.

### 17.2. Classifying DB Errors via Constraint Mapping

Suppose the database rejects `uq_order_tenant_code`. An application can map the confirmed constraint name:

```text
uq_order_tenant_code -> ORDER_CODE_ALREADY_EXISTS
```

Returning:

```json
{
  "code": "ORDER_CODE_ALREADY_EXISTS",
  "message": "Order code is already used in this scope"
}
```

Never map **every** `DataIntegrityViolationException` to `ORDER_CODE_ALREADY_EXISTS`; it might be an FK, NOT NULL, or CHECK violation. Constraint names can be absent or formatted differently across databases/dialects; when uncertain, return a safe generic error and log details securely.

### 17.3. Avoid Returning Raw `SQLException`

Never send:

```json
{
  "sql": "insert into sales_orders ...",
  "constraint": "fk_payment_order_internal",
  "stackTrace": "org.hibernate... "
}
```

to end clients. Internal SQL and constraint diagnostics belong in server logs, not public API contracts.

### 17.4. Handling Validation Errors with i18n

Do not rely on `violation.getMessage()` as a machine-readable business code for clients. Public responses should use stable `code`s and localizable `message`s. Exposed field names should align with the DTO contract rather than leaking internal JPA entity paths.

## 18. Spring MVC: Handling Request DTO Errors

Controller example:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderCommandService service;
    private final CurrentTenant currentTenant;

    public OrderController(
            OrderCommandService service,
            CurrentTenant currentTenant) {
        this.service = service;
        this.currentTenant = currentTenant;
    }

    @PostMapping
    public ResponseEntity<Void> create(
            @Valid @RequestBody CreateOrderRequest request) {

        Long id = service.create(
            request, currentTenant.authorizedTenantId());

        URI uri = URI.create("/api/orders/" + id);
        return ResponseEntity.created(uri).build();
    }
}
```

`CurrentTenant` is an application abstraction extracting the authenticated tenant from security context; it is not a standard JPA/Spring class.

In typical Spring MVC setups, `@Valid @RequestBody` throws `MethodArgumentNotValidException` when validation fails. Newer Spring MVC versions may produce other exception types such as `HandlerMethodValidationException` for method-level validation depending on signature and config; verify against your framework version.

### 18.1. Handler for Request Validation

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiError> invalidBody(
            MethodArgumentNotValidException ex) {

        List<FieldIssue> issues = ex.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> new FieldIssue(
                error.getField(),
                "INVALID_FIELD",
                safeMessage(error)))
            .toList();

        return ResponseEntity.badRequest().body(
            new ApiError("VALIDATION_FAILED", issues));
    }
}
```

Response models:

```java
public record FieldIssue(
    String field,
    String code,
    String message
) {}

public record ApiError(
    String code,
    List<FieldIssue> errors
) {}
```

`safeMessage(error)` is an application helper applying message mapping/i18n/allowlisting. Add Spring imports and other exception handlers as needed. This is a **handler skeleton**, not standalone compilable code.

### 18.2. Controller Validation Avoids Opening a Transaction

When `@Valid` fails before calling `service.create`, no service write transaction opens or needs rollback. That is one major benefit of boundary request validation.

### 18.3. Service Validation Is Still Required

Batch jobs or message consumers may invoke the service without going through Spring MVC. Relying solely on `@Valid` in controllers leaves non-HTTP callers unprotected. Service, domain, and entity constraints must still guard invariants.

## 19. Spring: Translating JPA and Database Exceptions

In Spring Data JPA / Spring ORM, persistence errors can surface under various exception classes:

| Exception Example | Common Meaning |
|---|---|
| `jakarta.validation.ConstraintViolationException` | Bean Validation failure |
| `org.springframework.dao.DataIntegrityViolationException` | Spring-translated database integrity failure |
| `org.springframework.orm.ObjectOptimisticLockingFailureException` | Optimistic concurrency conflict |
| `org.springframework.transaction.UnexpectedRollbackException` | Transaction rolled back despite outer caller expecting commit |
| `org.springframework.transaction.TransactionSystemException` | Transaction system error; may wrap deeper causes |
| `jakarta.persistence.RollbackException` | JPA commit failed |
| `jakarta.persistence.PersistenceException` | Broad JPA error category |

Exception translation depends on:

- Whether calls go through a repository proxy or raw `EntityManager`.
- Transaction manager and JPA provider.
- Whether failure happened in a repository method, flush, or commit.
- Provider and database dialect.

Never write a single `catch(DataIntegrityViolationException)` expecting it to cover all Bean Validation and commit errors.

### 19.1. Handling Errors at the Transaction Boundary

Recommended flow:

```text
Controller
   -> Transactional service proxy
       -> EntityManager / repository
       -> commit / rollback
   -> Exception handler (outside transaction)
       -> classify failure
       -> build safe response
```

An application exception handler is the right place to map exceptions escaping after transaction completion. When unwrapping cause chains, do so **in a bounded, controlled manner**; do not traverse arbitrarily or expose nested exception details blindly.

### 19.2. Never Classify Using SQL Message Substrings

Anti-pattern:

```java
if (ex.getMessage().contains("duplicate key")) {
    return 409;
}
```

DB messages vary by vendor, locale, and driver, change across versions, and may include sensitive data. Rely on provider-supported constraint metadata, verified SQLState codes for the target DB, or operation/constraint-specific error mappings.

### 19.3. A DB Violation Does Not Always Mean the HTTP Client Sent Bad Input

For example, an FK violation from a race where a customer was deleted between service check and `INSERT` is a concurrency/domain conflict, not "malformed JSON." Return an error code meaningful to the user action while retaining DB constraints as the safety net.

## 20. When Should `flush()` Be Called Explicitly?

`em.flush()` helps when:

- You want validation/SQL errors surfaced at a clear transactional step.
- Subsequent work in the same transaction depends on DB-generated effects.
- Writing integration tests verifying persistence timing.

Example:

```java
@Transactional
public Long create(CreateOrderRequest request,
                   String tenantId) {

    SalesOrder order = toEntity(request, tenantId);
    em.persist(order);

    em.flush();
    return order.getId();
}
```

However:

1. `flush` **does not** commit.
2. It may flush **all** pending changes in the persistence context.
3. Deferred constraints can still fail at commit.
4. Excessive flushing increases round-trips and fragments JDBC batching.
5. After a flush failure, roll back; never keep using the context as if nothing happened.

### 20.1. Why `saveAndFlush()` Does Not "Guarantee Saved"?

In Spring Data JPA:

```java
repository.saveAndFlush(order);
```

pushes changes to the database sooner, yet the transaction **has not committed**. If the outer transaction rolls back later, the row vanishes. Never trigger external side effects right after `saveAndFlush` assuming durable success.

### 20.2. Using Flush in Tests vs. Production

In `@Transactional` tests, without flushing, an invalid entity can sit in the persistence context without ever hitting SQL before test teardown rolls back. Thus constraint tests typically need `em.flush()` to observe actual failures.

## 21. Never Implement "Partial Success" by Catching Inside One Transaction

Suppose importing 1,000 orders where 10 are invalid. Three main policies exist:

**Policy A — All-or-nothing**

```text
If any order is invalid:
roll back the entire batch.
```

**Policy B — Partial success**

```text
Each order or chunk runs in an independent transaction.
Valid items commit; failed items are recorded individually.
```

**Policy C — Staging**

```text
Store raw imports in a staging table/status.
Validate and remediate data.
Publish/commit only approved records.
```

Each policy trades off atomicity, throughput, reporting, and idempotency.

### 21.1. Why Catching Inside One Transaction Fails to Achieve Partial Success

If item #12 causes a DB constraint violation, the transaction can become `rollback-only`; items #13–#1000 will not commit even if code keeps looping. This is especially stark in PostgreSQL, which places a transaction into aborted state after any SQL error until rollback or savepoint recovery.

### 21.2. Separate Transactions per Record or Chunk

In Spring, a collaborator service defines:

```java
@Service
public class ImportOneOrderService {

    @Transactional(
        propagation = Propagation.REQUIRES_NEW)
    public ImportResult importOne(ImportRow row) {
        // Map, validate, persist, flush.
        // Failure -> rolls back only this item's transaction.
        return ImportResult.success(row.externalId());
    }
}
```

Outer orchestration loop:

```java
for (ImportRow row : rows) {
    try {
        results.add(importService.importOne(row));
    } catch (RuntimeException failure) {
        results.add(ImportResult.failure(
            row.externalId(), classify(failure)));
    }
}
```

`ImportRow`, `ImportResult`, and `classify` are illustrative application types/functions. `importService` must be called through a **separate Spring proxy** for `REQUIRES_NEW` to take effect; calling `this.importOne` on the same bean in proxy mode normally does not start a new transaction.

### 21.3. `REQUIRES_NEW` Is Not Free

It may hold an extra database connection while an outer transaction retains resources, increase commit overhead, and exhaust connection pools under concurrent imports. Size chunks, timeouts, concurrency, and pool capacities carefully.

### 21.4. `NESTED` and Savepoints

`Propagation.NESTED` can use database savepoints when supported by the transaction manager. Yet not every JPA provider / `JpaTransactionManager` flow supports portable recovery semantics after a Hibernate/JPA flush exception. **Never assume savepoints let you safely keep using the same `EntityManager`**; verify explicitly on your DB and transaction manager stack.

### 21.5. Accurate Per-Record Reporting

For partial success, return:

```json
{
  "accepted": 2,
  "rejected": 1,
  "results": [
    {"externalId": "R-001", "status": "IMPORTED"},
    {"externalId": "R-002", "status": "INVALID"},
    {"externalId": "R-003", "status": "IMPORTED"}
  ]
}
```

Report `IMPORTED` only after the item/chunk's transaction **committed successfully**, never right after `persist`. If processed asynchronously, model explicit `PENDING`/`COMMITTED`/`FAILED` states.

## 22. Optimistic Locking Is Also a Transaction-Boundary Conflict

When an entity has `@Version`:

```java
@Version
private Long version;
```

two transactions can both load version 7:

```text
T1                          T2
----------------------------------------------
Load Order#101 v7           Load Order#101 v7
Change status               Change address
Flush & commit -> v8
                            Flush UPDATE WHERE version=7
                            -> optimistic conflict
                            -> rollback
```

The thrown error may be:

```java
jakarta.persistence.OptimisticLockException
```

or a Spring/Hibernate wrapped/translated equivalent.

### 22.1. This Is Not a `@NotNull` Violation

An entity can satisfy every Jakarta Bean Validation rule and still be rejected because the database version advanced. Use a distinct error taxonomy:

```text
VALIDATION_FAILED
ORDER_STATE_CONFLICT
ORDER_VERSION_CONFLICT
ORDER_CODE_ALREADY_EXISTS
DATABASE_UNAVAILABLE
```

### 22.2. Stale HTTP Requests Need `expectedVersion`

If a browser GETs order v7, someone else updates it to v8, and then the browser PATCHes, the service loads v8 fresh. JPA sees only the newly loaded version v8 and allows the update to succeed unless the request **sends the version the user originally viewed**.

Solution:

```java
public record UpdateOrderRequest(
    @NotNull Long expectedVersion,
    @NotBlank String orderCode
) {}
```

In the service:

```java
if (!Objects.equals(
        order.getVersion(),
        request.expectedVersion())) {
    throw new StaleOrderException();
}
```

After the application-level comparison, `@Version` protects the window between the check and the SQL write if another transaction updates concurrently.

### 22.3. HTTP Conditional Requests

If the API uses `ETag` and `If-Match`, a precondition mismatch normally maps to `412 Precondition Failed`. With command-level `expectedVersion`, `409 Conflict` is common. Align status mapping with the API contract rather than picking one blindly.

### 22.4. Never Continue the Old Transaction After an Optimistic Conflict

`OptimisticLockException` marks the participating transaction for rollback per JPA semantics. To retry, roll back, open a **fresh transaction and persistence context**, reload current state, and re-apply the command if policy allows.

## 23. Conflicts Between Pre-Checks and Database Constraints

Suppose a service checks uniqueness:

```java
if (repository.existsByTenantIdAndOrderCode(
        tenantId, request.orderCode())) {
    throw new DuplicateOrderCodeException();
}

SalesOrder order = ...;
em.persist(order);
```

Despite the early check, a concurrent transaction can insert the same code right before this transaction commits, causing the DB `UNIQUE` constraint to reject it.

### 23.1. Two Complementary Layers

**Pre-check**:

- Produces good UX messages.
- Avoids writes guaranteed to fail.
- Cannot prevent races on its own.

**Database `UNIQUE` constraint**:

- Protects data across concurrent writers.
- Protects JDBC jobs, bulk updates, and native SQL.
- May surface errors late at flush or commit.

### 23.2. Handling Strategy

```text
Pre-check known duplicate
    -> throw DuplicateOrderCodeException
    -> rollback/no write
    -> 409

Concurrent race passes pre-check
    -> DB unique constraint fails
    -> rollback
    -> map known unique violation to 409
```

If the provider cannot identify the constraint name reliably, do not guess that every integrity error on the operation is a duplicate code.

### 23.3. Never Unconditionally Retry Duplicate Inserts

If a client submits the same `orderCode` twice, retrying the exact same payload will never clear a `UNIQUE` violation. Ask the user for another code, or use an idempotency key for safely retryable operations.

## 24. Validation with Cascading Persistence: Parent and Child

Suppose:

```java
SalesOrder order = new SalesOrder(
    tenantId, orderCode, Instant.now());

order.addItem(new OrderItem(
    "BOOK-1", -3, new BigDecimal("10.00")));

em.persist(order);
em.flush();
```

With `cascade = CascadeType.ALL` from order to items, JPA cascades `persist` to the child. When Bean Validation runs at the child's pre-persist event, `@Positive` on `OrderItem.quantity` fails.

### 24.1. Two Cascades to Distinguish

- JPA `CascadeType.PERSIST`: cascades **persistence operations** to child entities.
- Bean Validation `@Valid`: cascades **constraint validation** from an object to nested objects.

Even when parent `items` **omits `@Valid`**, a child persisted via JPA cascade still undergoes its **own lifecycle validation** at its child pre-persist event. Conversely, calling `validator.validate(parent)` does not validate children unless validation cascade is configured.

### 24.2. What Happens to the Transaction When a Child Fails?

When one transaction creates the order and its items, a child validation failure **fails the entire unit of work**. Never expect the order to commit while silently dropping the invalid item.

If business rules require skipping invalid items and saving valid ones, define that policy before assembling the aggregate or process them in separate validatable operations/transactions.

### 24.3. Do Not Rely on Child Validation Order

When multiple items are invalid, never build responses assuming item #0 always validates before item #1 in the JPA lifecycle. Cascade/lifecycle order varies across providers and associations. To show **all input errors in order**, validate the DTO collection prior to the transaction.

### 24.4. Bidirectional Relationships and Validity

`order.addItem(item)` adds to the collection and sets `item.order`. Adding a child only to the inverse collection while omitting the owning `@ManyToOne` leads to null/invalid SQL FKs—a mapping/domain invariant bug that `@Valid` will not repair.

## 25. Bean Validation in Lifecycle Callbacks and Validation Ordering

JPA callbacks like `@PrePersist` and `@PreUpdate` can normalize state:

```java
@PrePersist
protected void normalizeBeforeInsert() {
    if (orderCode != null) {
        orderCode = orderCode.trim();
    }
}
```

Validation integration also connects to that lifecycle event. When designing systems:

- Do not rely on non-portable ordering between custom listener callbacks, Bean Validation hooks, and provider internals for critical business invariants.
- Fields normalized only at flush may differ from earlier request validation results.
- To normalize and validate in a guaranteed order, perform it in **application/domain code before `persist`**, keeping entity constraints as backup.

### 25.1. Avoid Calling Repositories Inside Bean Validation Constraint Validators

A custom `ConstraintValidator` querying the database for uniqueness during JPA flush can trigger:

- Re-entrant persistence access.
- Implicit extra flushes.
- Database contention.
- Races even when the pre-check returns true.
- Unpredictable rollback handling when a validator throws unexpectedly.

For cross-row uniqueness, use database constraints; for pre-checks, execute them explicitly in the service while letting the DB catch races.

### 25.2. Constraint Validators Should Be Simple and Side-Effect Free

Format/magnitude validators should be deterministic checks—never sending emails, mutating other entities, or calling flaky network services. Validation failure must be predictable, not the start of an external workflow.

## 26. Bulk JPQL, Native SQL, and Validation

A major distinction: **bulk mutations bypass per-entity lifecycle validation**.

### 26.1. Bulk JPQL `UPDATE`

```java
int count = em.createQuery(
        "update OrderItem i " +
        "set i.quantity = -1 " +
        "where i.sku = :sku")
    .setParameter("sku", "BOOK-1")
    .executeUpdate();
```

Bulk `UPDATE` does not run Jakarta Bean Validation on each managed `OrderItem` like normal entity updates. If the database has:

```sql
CHECK (quantity > 0)
```

the DB rejects the `UPDATE` (or at commit per constraint semantics). Without `CHECK`, bulk updates can persist invalid states despite `@Positive` on the entity.

### 26.2. Bulk `DELETE`

```java
em.createQuery(
    "delete from OrderItem i where i.order.id = :orderId")
  .setParameter("orderId", orderId)
  .executeUpdate();
```

Do not expect `@PreRemove`, pre-remove Bean Validation groups, or JPA cascade remove to run per entity like normal managed removal.

### 26.3. Native SQL and JDBC Also Bypass Bean Validation

```sql
UPDATE order_items SET quantity = -1 WHERE id = 7;
```

faces only DB constraints. In multi-writer systems, **DB integrity rules must be designed independently**.

### 26.4. Stale Persistence Context After Bulk Operations

Bulk DML does not automatically sync managed instances already in the persistence context. If an `OrderItem` was loaded prior to a bulk `UPDATE`, the Java object retains its old quantity.

After bulk operations, use `flush`/`clear`/`refresh` or a fresh persistence context per operation semantics. Never call `clear` trying to recover a transaction that already hit a DB constraint failure.

### 26.5. Bulk DML and Optimistic Versioning

Bulk JPQL `UPDATE` does not automatically check or increment `@Version` per entity like managed dirty checking. When optimistic guards are needed, explicitly add `WHERE`/`SET` version clauses (for compatible types), check affected row counts, and handle cache impacts.

## 27. Validation and External Side Effects

An easy operational bug:

```java
@Transactional
public void submitOrder(...) {
    em.persist(order);
    emailService.sendConfirmation(order.getId());
    // Later flush/commit discovers a validation error.
}
```

An already-sent email does not roll back when the database transaction fails.

### 27.1. Three Distinct Milestones

```text
Java method returned
JPA flush completed
Database transaction committed
```

Only a **successful commit** confirms the database transaction completed. Even after commit, email servers and message brokers are external systems with their own reliability and consistency concerns.

### 27.2. Transactional Outbox

Recommended approach:

```text
Begin DB transaction
  Validate + apply domain command
  Persist SalesOrder
  Persist OutboxEvent
Commit DB transaction
  |
  v
Outbox worker reads committed event
  |
  v
Publish email/message
  |
  v
Mark sent / retry idempotently
```

If validation or a DB constraint triggers rollback, the outbox row rolls back too, so the worker never sees an uncommitted "order created" event.

### 27.3. After-Commit Callbacks Have Limitations Too

Spring transaction synchronizations run callbacks after commit, yet if the process crashes right after DB commit before publishing, the event is lost. For critical delivery, an outbox with retries and idempotency is more durable.

### 27.4. Idempotency and Retries

If a client resends a create request after a timeout unsure whether commit succeeded, use an idempotency key or unique business key per contract to avoid duplicate orders. Validation alone does not solve "at-least-once delivery."

## 28. Retries: Only After Rollback and Only When Business-Safe

Not every error is retryable:

| Failure | Retry with Same Data? | Appropriate Action |
|---|---|---|
| `@NotBlank` failed | No | Require user to fix input |
| `@Positive` failed | No | Require user to fix quantity |
| Invalid domain transition | Not automatically | Reload and review state |
| `UNIQUE` code duplicate | Usually no | Change code or perform idempotency lookup |
| Missing FK | Not automatically | Check reference and authorization |
| Optimistic lock conflict | Conditionally | New transaction, reload, re-evaluate command |
| Deadlock / serialization failure | Yes | New transaction, bounded retry/backoff |
| Transient connection failure | Yes | Classify DB/driver and verify commit outcome |

### 28.1. Retries Must Never Reuse a Failed `EntityManager`

After a `ConstraintViolationException` at flush or a SQL error:

```text
roll back old transaction
close/discard affected persistence context
open new transaction + context
read current state
recompute operation
retry if policy allows
```

Never do:

```java
catch (ConstraintViolationException ex) {
    order.setOrderCode("FIXED");
    em.flush(); // retrying inside the failed context
}
```

### 28.2. Backoff and Retry Budgets

For transient technical failures, enforce a bounded retry count, exponential backoff with jitter where appropriate, and request deadlines. Unbounded retries amplify load on an overloaded DB.

### 28.3. Do Not Blindly Retry External Payment Operations

If a transaction calls a payment gateway and times out, you do not know whether the charge succeeded. Use idempotency keys and reconciliation; retrying the DB transaction does not protect external money movements.

## 29. JTA vs. Application-Managed Resource-Local Transactions

In Jakarta EE / JTA, transactions can be container-managed. Instead of:

```java
EntityTransaction tx = em.getTransaction();
```

applications use CMT (Container-Managed Transactions) or a JTA transaction manager.

### 29.1. Container-Managed Transactions

Jakarta EE service example:

```java
@Stateless
public class OrderApplicationService {

    @PersistenceContext
    private EntityManager em;

    public void createOrder(SalesOrder order) {
        em.persist(order);
    }
}
```

Under EJB CMT, the container manages transactions via attributes/configuration, and exception rollback follows EJB/JTA contracts. Never copy resource-local `em.getTransaction()` calls here.

### 29.2. JTA Rollback-Only State

Depending on environment, APIs such as `jakarta.transaction.TransactionSynchronizationRegistry` allow inspecting or setting `rollback-only`:

```java
@Resource
private TransactionSynchronizationRegistry txRegistry;

boolean rollbackOnly = txRegistry.getRollbackOnly();
```

Valid only inside an active JTA context with proper resource injection; do not drop this into a Java SE resource-local app expecting it to work.

### 29.3. Validation Errors Differ from EJB Application Exceptions

CMT rollback rules for checked vs. unchecked application exceptions can differ from Spring `@Transactional`. Follow your active framework's transaction policy rather than assuming identical rollback semantics across Spring, JTA, EJB, and resource-local JPA.

### 29.4. Never Mix Two Transaction Managers on One Unit of Work

Mixing Spring JDBC transactions, JTA, resource-local `EntityTransaction`, or multiple datasources without an explicit coordination strategy can commit part of the work while rolling back the rest. Validation failures then expose transaction-boundary mismatches that no exception handler can repair.

## 30. Entity State and Transaction State Are Two Independent Axes

A `SalesOrder` transitions through:

```text
NEW -> MANAGED -> DETACHED
         |
         v
       REMOVED
```

Meanwhile, a transaction transitions through:

```text
ACTIVE -> COMMITTED
ACTIVE -> MARKED_ROLLBACK -> ROLLED_BACK
ACTIVE -> ROLLED_BACK
```

Never assume:

- A **managed** entity means the transaction is active and committable.
- Calling `persist` means the entity already succeeded `INSERT`.
- Having an entity ID means the row is committed.
- Calling `em.remove` means the row is permanently deleted.
- An open persistence context means `rollback-only` was cleared.

### 30.1. Entity Has a Generated ID Yet the Transaction Rolls Back

The provider can allocate/assign an ID **before transaction commit**. On rollback, the Java object still holds an ID even though no row exists in the database. Never treat "non-null ID" as proof of commit.

### 30.2. After Rollback, Do Not Treat In-Memory State as Synchronized

Discard any persistence context that hit a persistence failure and open a fresh context. In-memory Java objects may no longer match database state after rollback.

### 30.3. A Valid Detached Entity Does Not Prove DB Validity

A detached object can pass `validator.validate` yet hit a stale version or unique conflict on `merge`/`persist`. Validation evaluates **object constraints**, not whether the full transaction will commit.

## 31. Logging and Observing Errors Without Leaking Data

When validation or transactions fail, log diagnostically while classifying data carefully:

**Log in a controlled way:**

- Correlation ID and operation name.
- Normalized error code.
- Allowed constraint codes and field paths.
- Transaction boundary (pre-validation, flush, commit).
- Exception type and a concise cause chain.
- SQLState / constraint identifier if policy permits.
- Latency and retry attempt count.

**Avoid logging automatically:**

- Full request bodies containing PII or payment data.
- Raw `ConstraintViolation.getInvalidValue()`.
- Passwords or access tokens.
- Raw SQL with sensitive bind parameters.
- Entire entity graphs and lazy associations.

### 31.1. Useful Metrics

| Metric | Meaning |
|---|---|
| `http.validation.rejected` | Request DTO rejected prior to transaction |
| `jpa.validation.failure` | Lifecycle Bean Validation failed |
| `db.integrity.conflict` | `UNIQUE`/`FK`/`CHECK` failure |
| `tx.rollback.count` | Rolled-back transactions |
| `tx.rollback_only.count` | Transactions marked `rollback-only` |
| `optimistic.conflict.count` | Optimistic locking conflicts |
| `retry.attempts` | Retry counts |
| `batch.import.partial_success` | Partial-success ratios |
| `transaction.duration` | Transaction latency |

Do not assume frameworks export these exact metric names out of the box; they illustrate useful instrumentation targets.

### 31.2. Reducing Log Noise

Invalid user input is routine business flow and rarely warrants `ERROR` stack traces for every `@NotBlank` failure. Conversely, database outages and unexpected invariant violations need alerting. Classify errors before choosing log severity.

## 32. Integration Test: Bean Validation Failing at `flush`

Unit tests on domain methods check local invariants. To confirm **JPA invokes Bean Validation and transactions roll back**, write integration tests against a real provider and production-like database.

### 32.1. Resource-Local JPA Test

Assume `SalesOrder` has Bean Validation constraints and the persistence unit runs `CALLBACK` mode.

```java
@Test
void invalidOrderFailsDuringPersistence() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        SalesOrder invalid = new SalesOrder(
            "TENANT_A", "", Instant.now());

        em.persist(invalid);

        assertThrows(
            jakarta.validation.ConstraintViolationException.class,
            em::flush);

        // Do not try to fix and commit in the same transaction.
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }
}
```

Keep in mind:

- With certain ID strategies/providers, validation can trigger **right at `persist`** instead of `flush`. Choose mappings/observation points fitting your provider or assert the entire transactional operation fails.
- `ConstraintViolationException` may be wrapped in `PersistenceException` or framework exceptions at some boundaries.
- Tests require a Bean Validation provider such as Hibernate Validator (matching the Jakarta version) and valid configuration.
- Never mock `EntityManager` to "prove" callback integration.

### 32.2. Verifying the Database Stored No Row

After rollback, open a **fresh `EntityManager`**:

```java
EntityManager verify = emf.createEntityManager();
try {
    Long count = verify.createQuery(
            "select count(o) from SalesOrder o " +
            "where o.tenantId = :tenantId " +
            "and o.orderCode = :code",
            Long.class)
        .setParameter("tenantId", "TENANT_A")
        .setParameter("code", "")
        .getSingleResult();

    assertEquals(0L, count);
} finally {
    verify.close();
}
```

Keep test fixtures isolated; pre-existing legacy rows with `orderCode=""` would pollute assertions. Use clean test DBs/Testcontainers and isolated data.

### 32.3. If Validation Fails Earlier Than `flush`

Use:

```java
assertThrows(
    jakarta.validation.ConstraintViolationException.class,
    () -> {
        em.persist(invalid);
        em.flush();
    });
```

if the provider throws that class directly. If wrapped, inspect type and cause chain. The essential check is that **transactional persistence fails, rolls back, and leaves no invalid row in the DB**.

## 33. Integration Test: Database Constraints Differ from Bean Validation

Suppose `orderCode` has `@NotBlank`, while the DB also enforces `UNIQUE(tenant_id, order_code)`.

### 33.1. Fixture with Two Orders Sharing One Code

```java
SalesOrder first = new SalesOrder(
    "TENANT_A", "SO-101", Instant.now());
SalesOrder second = new SalesOrder(
    "TENANT_A", "SO-101", Instant.now());
```

Each entity **passes `@NotBlank`**; yet persisting both hits the `UNIQUE` constraint disallowing duplicate business keys.

Test steps:

1. Commit `first` in transaction `T1`.
2. Create `second` in transaction `T2`.
3. Call `persist` + `flush`/`commit`.
4. Assert persistence/DB integrity failure.
5. Roll back `T2` if active.
6. Verify in a fresh context that only `first` exists.

### 33.2. Do Not Assert Bean Validation Exception by Mistake

A duplicate failure usually looks like:

```text
SQLException / SQLIntegrityConstraintViolationException
   -> provider PersistenceException / Hibernate JDBCException
       -> Spring DataIntegrityViolationException (possibly)
```

Do not assume it is `jakarta.validation.ConstraintViolationException`. Integration tests should assert **the application's normalized error category**, not rely on a single nested driver exception across all databases.

### 33.3. Testing the Race

To prove a pre-check is insufficient, synchronize two independent transactions:

```text
T1: exists(code) -> false
T2: exists(code) -> false
T1: INSERT, COMMIT
T2: INSERT, constraint failure / ROLLBACK
```

You do not need identical exception ordering across every RDBMS, yet you must prove the database ends with at most one row per unique key.

## 34. Integration Test: `rollback-only` in Spring

Another important Spring test verifies an inner service joining an outer transaction and marking it `rollback-only`.

Conceptual example:

```java
@Service
public class InnerService {

    @Transactional
    public void saveInvalidOrder() {
        em.persist(new SalesOrder(
            "TENANT_A", "", Instant.now()));
        em.flush();
    }
}

@Service
public class OuterService {

    private final InnerService inner;

    public OuterService(InnerService inner) {
        this.inner = inner;
    }

    @Transactional
    public void run() {
        try {
            inner.saveInvalidOrder();
        } catch (RuntimeException ex) {
            // Demonstration of swallowing error.
        }
        // Outer method returns normally.
    }
}
```

With Spring proxy boundaries active and the inner service joining via `REQUIRED`, the transaction is marked `rollback-only`. Calling from outside:

```java
assertThrows(
    UnexpectedRollbackException.class,
    outerService::run);
```

observes the unexpected rollback, depending on provider, transaction manager, and where the original exception surfaced. Adjust exception assertions to your stack while always verifying **rollback semantics + final DB state**.

### 34.1. Do Not Wrap the Test Method Itself in `@Transactional`

Marking the test method `@Transactional` causes the fixture's outer transaction to mask the real transaction boundary you want to observe. Run without an enclosing test transaction or use `TransactionTemplate` for explicit boundaries.

### 34.2. Testing Checked Exception Rollback Rules Separately

For checked application exceptions:

```java
@Transactional(rollbackFor = OrderBusinessException.class)
public void operation() throws OrderBusinessException {
    // ...
}
```

Verify DB changes roll back per policy. Do not confuse an application checked exception with a persistence error that already marked the transaction `rollback-only`.

### 34.3. Testing Partial-Success Imports

When orchestration invokes a `REQUIRES_NEW` service per item:

```text
Input A valid   -> commit
Input B invalid -> rollback
Input C valid   -> commit
```

Verify DB state contains A and C while omitting B, and avoid holding an outer transaction in ways that skew `REQUIRES_NEW` behavior or exhaust connection pools.

## 35. Integration Test: Request Validation and HTTP Errors

Spring MVC test:

```java
mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "orderCode": "",
              "items": [
                {
                  "sku": "BOOK-1",
                  "quantity": -3,
                  "unitPrice": 10.00
                }
              ]
            }
            """))
    .andExpect(status().isBadRequest())
    .andExpect(jsonPath("$.code")
        .value("VALIDATION_FAILED"));
```

This is a test skeleton; configure endpoints, security context, `@Valid`, handlers, and dependencies. If the API contract specifies 422, assert 422 accordingly.

Verify:

- Transactional service is never invoked when the DTO is invalid.
- Zero database rows are created.
- Raw invalid values / sensitive request bodies are omitted from the response.
- Field paths/codes align with the public DTO contract.
- Nested item violations render safely.
- Trace/correlation IDs expose no internal secrets.

### 35.1. Test Authorization Before Disclosing Data Details

A caller from tenant B must never discover internal validation states or existence of tenant A's orders. Ensure responses follow 403/404 security policy without messages like "order has invalid field X" on unauthorized resources.

### 35.2. Test Service and Background Entrypoints

API tests do not replace integration tests for batch jobs or message consumers calling services directly. Verify non-HTTP callers still hit domain/entity validation and roll back as designed.

## 36. Error-Handling Decision Matrix

| Where Detected | Active Write Transaction? | Transaction Action | Caller / User Handling |
|---|---|---|---|
| JSON deserialization fails | Usually no | Nothing to roll back | 400, indicate payload format error |
| DTO `@Valid` fails | Usually no | Do not open write transaction | 400/422, field errors |
| Domain check fails pre-persistence | Possibly | Roll back if inside atomic command tx | 409/422 per business contract |
| JPA lifecycle Bean Validation fails | Likely active | Roll back affected tx, discard context | Safe validation/domain mapping |
| DB `UNIQUE` fails | Write tx executing | Roll back, do not keep committing | 409 if matching known business key |
| DB `FK`/`CHECK` fails | Write tx executing | Roll back | Map per constraint/context |
| Optimistic locking fails | Write tx | Roll back, reload in fresh tx | 409 or 412 per contract |
| Deadlock / serialization failure | Failed tx | Roll back | Bounded retry if idempotent |
| DB connection outage | Unknown immediate outcome | Verify tx/outcome, discard broken resources | 5xx, never fake 400 |
| Outbox publish fails post-commit | DB already committed | Cannot roll back prior commit | Retry/idempotency, monitor delivery |

### 36.1. Decision Flow Diagram

```mermaid
flowchart TD
    R["Receive operation"]
    V{"Request DTO valid?"}
    Bad["Return input error 400/422\nNo write tx opened"]
    T["Begin transaction"]
    B{"Authorization + business rules?"}
    FailB["Roll back if tx open\nReturn domain/security error"]
    P["Persist/update/remove"]
    F["Flush/commit"]
    S{"Transaction succeeded?"}
    Success["Return success\nAfter commit succeeds"]
    E{"Classify failure"}
    Invalid["Bean Validation failed\nroll back + safe validation error"]
    Integrity["DB integrity failed\nroll back + constraint-specific error"]
    Concurrency["Optimistic/serialization conflict\nroll back + review/retry policy"]
    Infra["Infrastructure failure\nroll back/discard + 5xx"]

    R --> V
    V -->|"No"| Bad
    V -->|"Yes"| T --> B
    B -->|"No"| FailB
    B -->|"Yes"| P --> F --> S
    S -->|"Yes"| Success
    S -->|"No"| E
    E --> Invalid
    E --> Integrity
    E --> Concurrency
    E --> Infra
```

### 36.2. Never "Catch Exception and Return 200"

Anti-pattern:

```java
try {
    service.save(request);
} catch (Exception ex) {
    log.warn("Skipped", ex);
}
return ResponseEntity.ok("Saved");
```

This reports success even when the transaction rolled back and zero rows persisted. Always report the true outcome and cause at the proper boundary.

## 37. Anti-Patterns in Validation and Transaction Handling

### 37.1. Putting `@Valid` Only on the Controller

Commands invoked from batch jobs, Kafka consumers, or scheduled tasks skip controllers and miss HTTP boundary validation. Maintain domain, entity, and database safeguards.

### 37.2. Entity Annotations Only, No Database Constraints

`@NotBlank`/`@Positive` do not guard JDBC writers or bulk JPQL mutations. Enforce DB constraints for every invariant the database can express.

### 37.3. Calling `persist()` and Assuming Committed

`persist` may only enlist the entity and schedule `INSERT`. Failures can wait until flush/commit, and an assigned ID does not prove the row committed.

### 37.4. Catching `ConstraintViolationException` Mid-Transaction and Keeping Flushing

After a JPA flush validation failure, the transaction may be `rollback-only`. Roll back and open a new context/transaction instead of patching input inside the failed unit of work.

### 37.5. Using `noRollbackFor` to "Fix" DB Errors

Spring rollback rules cannot rehabilitate a transaction already marked failed by the persistence provider or database.

### 37.6. Failing to Distinguish Bean Validation from DB Constraint Errors

`jakarta.validation.ConstraintViolationException` differs from `org.hibernate.exception.ConstraintViolationException`. Importing the wrong class silently breaks exception mapping.

### 37.7. Mapping Every `DataIntegrityViolationException` to Duplicate Key

Database integrity covers FKs, CHECKs, NOT NULL, and UNIQUE across varying vendor dialects. Map to `ORDER_CODE_ALREADY_EXISTS` only with clear constraint evidence.

### 37.8. Returning `getInvalidValue()` and Stack Traces to Clients

Exposes sensitive values, schemas, SQL, and entity internals. Use safe error codes, field allowlists, localized messages, and structured server logs.

### 37.9. Retrying All Errors Unconditionally

Invalid inputs and duplicate codes do not fix themselves on retry. Retry only transient errors when operations are idempotent/rebasable inside fresh transactions.

### 37.10. One Transaction for an Entire Batch While Expecting Partial Success

One SQL error marks the transaction `rollback-only`. For partial success, use per-record/chunk transactions or a staging workflow.

### 37.11. Calling `REQUIRES_NEW` via `this` on the Same Bean

In Spring proxy mode, self-invocation bypasses transaction interceptors. Call through another bean/proxy or use programmatic transaction boundaries.

### 37.12. Sending Emails After `saveAndFlush()`

Flush is not commit. If the transaction rolls back afterward, the email cannot be unsent. Use an outbox or after-commit workflow.

### 37.13. Trusting Uniqueness Pre-Checks Alone Against Races

Two transactions can both see "code absent." Add a `UNIQUE` constraint and handle DB conflicts.

### 37.14. Confusing JPA Cascade with Bean Validation Cascade

`CascadeType.PERSIST` persists children and runs child lifecycle validation; `@Valid` traverses nested graphs during root validation. They are distinct.

### 37.15. Running Bulk `UPDATE` Expecting `@PreUpdate`/Validation per Row

Bulk JPQL bypasses per-entity lifecycles. Enforce valid bulk mutations via SQL predicates, constraints, and migrations.

### 37.16. Catching Errors Only Inside the Service Body, Missing Commit Exceptions

Frameworks commit after the service body returns; transaction completion throws outside it. Handle errors at the outer transaction boundary.

### 37.17. Using `clear()` as a Substitute for Rollback

`em.clear()` only detaches managed entities; it does not roll back SQL transactions, clear `rollback-only`, or erase DB errors.

### 37.18. Assuming Checked Exceptions Always Roll Back in Spring

Spring rolls back on unchecked exceptions by default; checked exceptions require `rollbackFor` or explicit policies. Never confuse application rollback rules with JPA provider `rollback-only`.

### 37.19. Reusing the Same `EntityManager` After a Persistence Failure

The persistence context may be stale or inconsistent with the DB after rollback. Discard it and load fresh entities in a new context.

### 37.20. Never Testing Against the Target Database

Constraint deferral, SQLState, concurrency/locking, and transaction-abort behavior differ substantially between H2 and PostgreSQL/Oracle/MySQL. Test critical integrity rules on a production-equivalent RDBMS.

## 38. Practice Exercises

### Exercise 1 — Validation Layering

Given `CreateOrderRequest(orderCode="", quantity=-3)`, identify which errors request validation, entity validation, and DB constraints catch. Explain why relying on a single layer is unsafe.

### Exercise 2 — Validation Failure at Flush

Write a resource-local transaction calling `em.persist` on a `SalesOrder` with `@NotBlank orderCode` set to blank. Call `flush` and handle the exception with rollback and closing the `EntityManager`, without reusing the failed context.

### Exercise 3 — Distinguishing Exceptions

Compare:

```java
jakarta.validation.ConstraintViolationException
org.hibernate.exception.ConstraintViolationException
```

Write code extracting Bean Validation violations via `getConstraintViolations()` and classifying a DB constraint name without leaking SQL.

### Exercise 4 — Rollback-Only

An inner Spring service fails Bean Validation on flush. The outer service catches `RuntimeException` and returns normally. Explain why `UnexpectedRollbackException` occurs at transaction completion.

### Exercise 5 — Checked Exceptions and Spring Rollback

A domain method throws checked `OrderBusinessException` after mutating a managed entity. Choose a rollback policy with `@Transactional(rollbackFor=...)` and write an integration test verifying database state.

### Exercise 6 — Uniqueness Race

`T1` and `T2` both observe `orderCode="SO-1"` absent and create orders. Design the `UNIQUE` constraint and 409 mapping; explain why the pre-check is insufficient.

### Exercise 7 — DTO vs. Entity Validation

Design `CreateOrderRequest` with nested `List<@Valid CreateOrderItemRequest>` and an entity with `@Positive quantity`. List non-HTTP entrypoints that still rely on entity validation.

### Exercise 8 — Bean Validation Groups

Create `OnCreate` and `OnUpdate`. Assign constraints and configure `jakarta.persistence.validation.group.pre-persist`/`pre-update`. Explain the effect of forgetting the `Default` group.

### Exercise 9 — Delete Validation

Why shouldn't the `Default` validation group be enabled for every pre-remove operation, especially when cleaning up legacy data no longer meeting newer constraints?

### Exercise 10 — Bulk `UPDATE`

Write a bulk JPQL update setting `quantity` to an invalid value. Explain why entity `@Positive` does not run per row, and add a DB `CHECK` constraint.

### Exercise 11 — Late Transaction Commit

`em.flush()` succeeds, yet a deferred DB constraint rejects `commit`. Why shouldn't the service send a webhook after `flush`? Design an outbox workflow.

### Exercise 12 — Partial Import

A batch of 5 orders has an invalid item #3. Compare all-or-nothing, per-item `REQUIRES_NEW`, and staging workflows. Pick one and state its trade-offs.

### Exercise 13 — Optimistic Locking

A client GETs an order at version 7; the DB advances to 8; the client PATCHes with `expectedVersion = 7`. Design the service comparison, DB `@Version` check, and 409/412 mapping per API contract.

### Exercise 14 — Retries

Build a retry decision table for: `@NotBlank`, duplicate key, optimistic conflict, serialization failure, and network timeout after payment capture. For retryable cases, explain why a fresh transaction and idempotency are mandatory.

### Exercise 15 — Spring MVC Handler

Design a `@RestControllerAdvice` for `MethodArgumentNotValidException` mapping field errors to stable codes/messages while omitting `getRejectedValue()`.

### Exercise 16 — Validation Outside HTTP

A message consumer calls `OrderCommandService` directly without a controller. Design unit/integration tests verifying domain, entity, and DB constraints remain enforced.

### Exercise 17 — Audit Rollback

A `@PostPersist` listener sent an email, then the transaction rolled back due to a DB FK constraint. Analyze the bug and redesign using a transactional outbox.

### Exercise 18 — Testing Real Transactions

Write an integration test against a real JPA provider calling persist/flush on an invalid entity, rolling back, and opening a fresh `EntityManager` to prove zero rows persisted.

### Exercise 19 — Rollback and Persistence Context

A developer calls `em.clear()` after `ConstraintViolationException` and then calls `em.persist(validOrder)`. Explain why `clear()` does not clear `rollback-only` and outline the proper rollback/discard/new-transaction flow.

### Exercise 20 — Diagnosing a Production Bug

Production logs HTTP 500 when users submit duplicate order codes. Outline how to trace whether the failure originates from request validation, Bean Validation, DB `UNIQUE`, or commit wrapping, and design secure error mapping and logging.

## 39. Self-Check Questions

**1. Why are multiple validation layers needed?**

Because DTOs, domain logic, JPA lifecycles, and the DB protect distinct boundaries and invariants; no single layer covers all writers and concurrency races.

**2. Does `@Valid` on a controller protect scheduled jobs?**

No. Scheduled jobs bypass controllers unless calling that same validation boundary.

**3. Does `@NotBlank` on an entity guarantee DB `NOT NULL`?**

Never assume so; verify and migrate schema constraints explicitly.

**4. Does `persist` succeeding prove the database commit succeeded?**

No.

**5. Is `flush` the same as `commit`?**

No. It synchronizes pending SQL inside a transaction that can still roll back.

**6. When do JPA Bean Validation errors usually appear?**

When the persistence lifecycle runs pre-persist/pre-update validation, typically around flush; exact timing depends on the provider.

**7. What does `jakarta.validation.ConstraintViolationException` contain?**

`ConstraintViolation` instances carrying property paths, messages, constraint metadata, and related details.

**8. Should `getInvalidValue()` be returned in API responses?**

No, as it may leak sensitive data.

**9. Is Hibernate's database `ConstraintViolationException` a Bean Validation exception?**

No. It resides in `org.hibernate.exception` and represents a SQL integrity constraint failure.

**10. What can Spring translate DB integrity errors into?**

`DataIntegrityViolationException`, depending on entrypoint and exception translation.

**11. Does JPA `ValidationMode.NONE` disable controller DTO validation?**

No. It governs automatic persistence lifecycle validation only.

**12. What are the standard validation modes?**

`AUTO`, `CALLBACK`, `NONE`.

**13. Does pre-remove run the `Default` validation group by default like pre-persist?**

No; pre-remove runs no validation groups by default.

**14. How are Bean Validation groups configured per lifecycle event?**

Via `jakarta.persistence.validation.group.pre-persist`, `pre-update`, and `pre-remove`.

**15. Is `@Valid` the same as `CascadeType.PERSIST`?**

No; one cascades validation, while the other cascades persistence.

**16. What happens if a cascade-persisted child has an invalid field?**

Child lifecycle validation can fail and force the aggregate's transaction to roll back.

**17. What does `rollback-only` mean?**

The transaction may still be active, yet is marked so it can never commit successfully.

**18. Should you catch a persistence validation error and continue committing in the same transaction?**

No. Roll back and start a fresh unit of work and context.

**19. Which transaction model uses `EntityTransaction`?**

JPA resource-local transactions—not JTA-managed `EntityManager`s.

**20. Does Spring `@Transactional` roll back on checked exceptions by default?**

Normally no; configure `rollbackFor` or another policy when required.

**21. Can `noRollbackFor` repair an aborted DB transaction?**

No.

**22. Why does Spring throw `UnexpectedRollbackException`?**

Because an outer caller expects commit while the transaction was already marked `rollback-only` and rolled back.

**23. How does `REQUIRES_NEW` differ from `REQUIRED`?**

`REQUIRES_NEW` opens an independent transaction, whereas `REQUIRED` joins an active transaction; watch connection pool and resource overhead.

**24. Does `NESTED` guarantee safe recovery after a Hibernate flush exception?**

Not by default; it depends on savepoint/transaction manager/provider support and persistence context state.

**25. Why is a uniqueness pre-check insufficient?**

Two transactions can both pass the pre-check before either commits; DB constraints guard the race.

**26. Does bulk JPQL run JPA Bean Validation per entity?**

Not via per-entity lifecycle callbacks.

**27. Does native JDBC SQL enforce entity `@Positive`?**

No; a database `CHECK` constraint is required.

**28. Is an optimistic locking exception a validation constraint error?**

No; it is a concurrency conflict.

**29. What tokens can clients send to prevent stale overwrites?**

`expectedVersion` in DTOs or `If-Match`/ETag per HTTP semantics.

**30. Can you retry a `@NotBlank` error with the same payload?**

Normally no; the input data must be fixed.

**31. When retrying a transactional failure, should you reuse the failed `EntityManager`?**

No. Roll back, discard, and open a new transaction and context.

**32. Why shouldn't emails be sent right after flush?**

The transaction may still roll back, whereas sent emails cannot be rolled back with the DB.

**33. What problem does a transactional outbox solve?**

Persisting business state and event records atomically in the same DB transaction so a post-commit worker reliably delivers/retries side effects.

**34. When do deferred database constraint errors surface?**

Potentially at commit, even after prior SQL statements and flushes succeeded.

**35. Does `clear()` clear `rollback-only`?**

No. It only detaches managed entities.

**36. Does a non-null generated ID prove the row is persisted?**

No. The transaction can still roll back.

**37. Should API handlers return raw SQL and stack traces?**

No; return safe error codes/messages and log securely server-side.

**38. Why shouldn't every `DataIntegrityViolationException` map to duplicate key?**

Because it may stem from FKs, CHECKs, NOT NULL, or other constraints.

**39. Do JPA constraint tests usually need `flush`?**

Yes, to push pending SQL and lifecycle checks unless the provider fails earlier.

**40. What is the golden rule when a validation failure occurs in a JPA transaction?**

Never treat the failed transaction/context as committable; roll back, identify the cause, and open a fresh transaction/context if needed.

## 40. Checklist for Designing Validation and Transaction Handling

When reviewing a create/update/delete use case:

1. **DTO validation:** Are types, required fields, sizes, and nested items validated before opening a transaction?
2. **Business validation:** Are states, permissions, tenant, and transitions checked in the service/domain?
3. **Entity validation:** Do JPA validation mode, provider, and groups fit the workflow?
4. **Database constraints:** Do `NOT NULL`, `UNIQUE`, `FK`, and `CHECK` protect invariants even for non-JPA writers?
5. **Error taxonomy:** Are `jakarta.validation.ConstraintViolationException` and DB constraint errors kept distinct?
6. **SQL failure timing:** Does the design account for flush, implicit query flush, and commit?
7. **Transaction ownership:** Is it clear who opens, commits, and rolls back—Spring, JTA, or resource-local `EntityTransaction`?
8. **Rollback-only:** Are persistence failures ever swallowed mid-transaction causing unexpected rollbacks?
9. **Exception rules:** Does Spring's checked/unchecked rollback policy match business rules?
10. **Clean recovery:** After persistence failures, do we roll back and discard the affected context?
11. **Partial success:** Do batch jobs use per-record/chunk/staging strategies rather than catching mid-transaction?
12. **Concurrency:** Are duplicate keys and optimistic version conflicts handled as real conflicts?
13. **Bulk/native DML:** Where validation/lifecycle/version checks are bypassed, are DB constraints sufficient?
14. **HTTP errors:** Are 400/422/409/412/5xx mapped consistently without exposing internals?
15. **Safe messages:** Are invalid values, raw SQL, stack traces, and internal property paths kept private?
16. **External side effects:** Are emails, events, and payments coordinated via outbox/idempotent workflows?
17. **Retries:** Are only transient/rebasable errors retried in fresh transactions with limits/backoff?
18. **Integration tests:** Are rollbacks and post-rollback DB state verified with a real provider and RDBMS, not mocks alone?
19. **Observability:** Do logs/metrics distinguish errors occurring at request, flush, or commit?
20. **Commit outcome:** Are HTTP success and `"IMPORTED"` statuses reported only after the transaction truly commits?

## 41. Summary

**Validation error handling in JPA is inseparable from transaction semantics.** An exception may indicate malformed input, an entity violating Bean Validation, an illegal business invariant, a database integrity conflict, an optimistic concurrency conflict, or an infrastructure outage. These differ in origin, HTTP status, retry policy, and rollback behavior.

Key practical principles:

1. **Validate early at the request boundary** to return clear field errors and avoid opening write transactions on obviously invalid payloads.
2. **Keep domain rules in services and entity methods**, enforcing authorization and tenant checks separately; validation annotations do not replace workflows or security.
3. **Use JPA Bean Validation to protect persistent state**, understanding `validation-mode`, validation groups, and lifecycle timing.
4. **Enforce integrity with database constraints**, especially for uniqueness, foreign keys, quantities, and non-ORM writers; pre-checks cannot stop races.
5. **Distinguish Jakarta Bean Validation exceptions from Hibernate/DB integrity exceptions**, handling exception wrapping at flush and commit.
6. **`persist`/`flush` does not equal `commit`.** Errors can still surface at commit and roll back after the service method returns.
7. **When persistence validation or DB errors fail a transaction, roll back.** Never swallow exceptions and continue on the same persistence context; `clear()` cannot rescue `rollback-only`.
8. **Spring `@Transactional` follows explicit rollback rules**, especially for checked exceptions, `REQUIRED`/`REQUIRES_NEW`, and self-invocation; `UnexpectedRollbackException` signals an outer caller attempted to commit a `rollback-only` transaction.
9. **Partial success requires deliberate transaction boundaries**, typically per-record/chunk or staging workflows—never catching flush errors and continuing in one unit of work.
10. **Retries must be conditional**, starting in a fresh transaction/context with idempotency, never blindly retrying invalid inputs or duplicate keys.
11. **External side effects do not roll back with the database**; send emails/events post-commit, using a transactional outbox for reliability.
12. **Integration tests must verify real transaction outcomes**, including flush/commit failures, `rollback-only`, DB constraints, concurrency, and post-rollback DB state.

The recommended flow summarizes as:

```text
HTTP / message / batch input
    |
    v
Validate DTO + authorize
    |
    v
Begin write transaction
    |
    v
Apply domain command + persist
    |
    v
JPA lifecycle validation + DB constraints
    |
    +-- fail -> rollback + safe error
    |
    v
Commit successfully
    |
    v
Success response + reliable post-commit workflow
```

**Rule of thumb:** *Validate as early as possible, yet never equate validation success with commit success; once persistence or a transaction fails, roll back, classify the exact error, and retry only in a fresh transaction when business policy permits.*
