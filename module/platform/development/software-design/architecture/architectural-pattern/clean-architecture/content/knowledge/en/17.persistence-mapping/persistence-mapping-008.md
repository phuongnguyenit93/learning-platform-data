# Evaluating Tradeoffs Between a Separate Persistence Model and Reusing an Annotated Model

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **domain model**, **persistence model**, **application port**, and **mapping** along Clean Architecture's dependency direction.
2. Compare two options—**separating persistence entity/row models** vs **annotating domain entities directly with ORM metadata**—without assuming one option fits every project.
3. Identify real costs: mapping boilerplate, duplicated structures, framework leakage, ORM lifecycles, lazy loading, dirty checking, domain invariants, schema migrations, and testing.
4. Design mappings for **value objects, enums, identities, versions**, and entity state from database to domain, ensuring rehydrated data never breaks invariants.
5. Select an approach based on business complexity, schema churn rate, testing needs, and deployment boundaries; plan a safe transition if the initial choice stops fitting.
6. Verify the Dependency Rule and transaction/concurrency guarantees without mistaking **having annotations** for **having correct business behavior**.

## 1. The Real Question Is Not "How Many Classes?"

Suppose a sales system has an **Order**. We can persist it in two ways:

- **Option A — separate model:** `Order` is a pure Java domain entity. The database is represented by an `OrderJpaRow` with JPA annotations. A mapper translates between the two types. The repository adapter uses the ORM, while the use case sees only `Order` and the `OrderRepository` port.
- **Option B — reusing an annotated model:** `Order` itself carries both business behavior and annotations such as `@Entity`, `@Id`, `@Version`, and `@Column`. The repository adapter manipulates that same object via `EntityManager`.

Option A introduces **more classes**, yet cleanly separates reasons to change. Option B requires **less mapping code**, yet can introduce storage-technology rules into the entity. This lesson aims for **evidence-based tradeoff evaluation**, rather than dictating "every project must build two models" or "mappers are always wasteful."

In Clean Architecture, the Dependency Rule requires **inner-ring source code not to depend on outer rings**. Business objects should not need to know about controllers, frameworks, SQL drivers, or table structures just to decide whether an order's delivery address can be changed.

### Concepts Never to Equate

| Concept | What Does It Mean? | What Must Not Be Inferred |
| --- | --- | --- |
| **Domain entity** | Has identity, behavior, and business invariants | Does not have to correspond 1:1 to a table row |
| **Persistence entity/row** | Data shape used by ORM/DB to read, write, and track | Is not automatically a domain entity |
| **DTO/API model** | Data crossing HTTP/message contracts | Must not be reused directly as domain or row out of convenience |
| **Mapper** | Translates data across boundaries and validates meaning | Not mere mechanical field copying |
| **Repository port** | Read/write capability needed by a use case | Not `JpaRepository` or `EntityManager` |
| **Unit of Work / transaction** | Consistency boundary for writes | Not synonymous with a single entity's lifecycle |
| **ORM annotations** | Metadata guiding mapping and lifecycle | Does not replace domain rules or security policy |

A repository may return an **aggregate** to a state-mutating use case while returning a **read projection** to a list screen. Do not force every read path through a full object graph just because the framework supports it.

## 2. Running Use Case: Changing Delivery Address Before Dispatch

Consider the **ChangeDeliveryAddress** use case of a sales platform, with illustrative rules:

1. An authenticated buyer may change the address only on orders they own.
2. Orders in **DRAFT** or **CONFIRMED** status allow address changes; **DISPATCHED** or **CANCELLED** do not.
3. A delivery address must include street, city, postal code, and country **VN**.
4. Order total is non-negative, represented as **integer VND**.
5. If the order changed since the use case read it, the write must detect a **version conflict**; it must never overwrite an order that moved to `DISPATCHED`.
6. Report success only when the update commits per the transaction contract.

These are lesson assumptions, not mandatory rules for every sales system. They help separate distinct concerns:

- **Domain policy:** which statuses allow changing the address?
- **Application authorization:** who may edit which order?
- **Value invariants:** are the address and monetary amount valid?
- **Persistence:** which columns store data and how are version conflicts detected?
- **Presentation:** which HTTP code/message is returned to the buyer?

### Conceptual Data Model

~~~text
Domain:
Order
  id: OrderId
  ownerId: CustomerId
  status: OrderStatus
  deliveryAddress: DeliveryAddress
  total: MoneyVnd
  changeDeliveryAddress(next): void

Database:
sales_orders
  id VARCHAR(64) PK
  owner_id VARCHAR(64)
  status VARCHAR(24)
  address_street TEXT
  address_city TEXT
  address_postal VARCHAR(32)
  address_country CHAR(2)
  total_vnd BIGINT
  version BIGINT
~~~

Every value object does not need its own table: `DeliveryAddress` can be **flattened** into four columns; an `Order` aggregate with multiple line items can span multiple tables. Thus object models and relational models rarely share identical shapes.

## 3. Two Options on Dependency Diagrams

### Option A: Separate Persistence Model

~~~mermaid
flowchart TD
    CTRL["HTTP controller"] --> UC["ChangeDeliveryAddress use case"]
    UC --> DOM["Order / DeliveryAddress / MoneyVnd"]
    UC --> PORT["OrderRepository port"]
    DBAD["JpaOrderRepositoryAdapter"] -.->|implements| PORT
    DBAD --> MAPPER["OrderMapper"]
    MAPPER --> DOM
    MAPPER --> ROW["OrderJpaRow @Entity"]
    DBAD --> ROW
    ROW --> ORM["JPA provider / database"]
~~~

Inner layers do not import JPA, ORM entities, or transaction frameworks. **JpaOrderRepositoryAdapter** depends on the application port and domain types to implement read/write capabilities, and depends on JPA to persist.

### Option B: Directly Annotated Domain Entity

~~~mermaid
flowchart TD
    CTRL2["HTTP controller"] --> UC2["ChangeDeliveryAddress use case"]
    UC2 --> DOM2["Order @Entity / @Id / @Version"]
    UC2 --> PORT2["OrderRepository port"]
    AD2["JpaOrderRepositoryAdapter"] -.->|implements| PORT2
    AD2 --> DOM2
    DOM2 --> JPA["jakarta.persistence API"]
    AD2 --> ORM2["JPA provider / database"]
~~~

Option B can still keep the **controller and use case free of direct Hibernate Session dependencies**; however, **domain `Order` itself has a source dependency on the JPA API**. If a module treats JPA as an outer-ring detail, this relaxes the Dependency Rule. Some teams accept depending on a stable annotation standard in exchange for development speed; name that tradeoff honestly rather than claiming complete infrastructure isolation.

**Note:** arrows in these diagrams represent source code dependencies and implementation relationships, not claiming every runtime call always follows one rigid path. At runtime, the interactor calls the repository interface and the concrete instance can be a JPA adapter.

## 4. Comparison Across Key Dimensions

| Criterion | A. Separate Domain & Persistence Models | B. Single ORM-Annotated Model |
| --- | --- | --- |
| **Source dependencies** | Domain imports no ORM | Domain carries annotations / sometimes ORM types |
| **Class count and mapping** | More types; requires bidirectional mappers | Little mapping between domain and persistence |
| **Domain invariants** | Enforced via factories/`restore`; ORM rows do not auto-become domain | ORM may populate fields bypassing business constructors |
| **Reasons to change** | Schema/ORM churn stays mostly in adapter | Schema changes may require editing domain class/annotations |
| **Dirty checking** | Managed via persistence row or on-save translation | Directly tracks annotated entity while managed |
| **Lazy loading / proxies** | Isolated outside domain | May exist directly on domain entity |
| **Performance** | Has mapping/copy cost; gains fetch and projection control | Avoids some copies; easily coupled to persistence context |
| **Pure unit testing** | Domain instantiated via constructors/factories, zero ORM | Still unit-testable, yet ORM lifecycle needs separate tests |
| **Schema migrations** | Both models evolve independently via mapper | Higher risk of ripple effects onto domain |
| **Simple CRUD apps** | Boilerplate may outweigh benefits | Often attractive when domain is thin |
| **Complex domains / multi-store** | Boundaries usually deliver high value | Higher coupling risk |
| **Primary risk** | Buggy mappers, excessive copying, duplicated models, maintenance cost | Infrastructure coupling; fields/lifecycle shaped by ORM |

There is no rule that "separate models = always faster/slower." Pure CPU mapping cost is often small compared to database I/O, though mapping huge aggregates, redundant deep copies, or N+1 queries can be substantial. Measure **query counts, latency, memory, managed entity counts, and change complexity** rather than guessing by lines of code.

## 5. Option A — Pure Domain Model Without Annotations

We express key values and behaviors in Java 17. Classes live in the domain module/package and **do not import `jakarta.persistence`, Spring, or Hibernate**.

### 5.1. `Money` and `Address` Protect Invariants

~~~java
// domain/MoneyVnd.java
package domain;

public record MoneyVnd(long units) {
    public MoneyVnd {
        if (units < 0) {
            throw new IllegalArgumentException("NEGATIVE_MONEY");
        }
    }

    public MoneyVnd plus(MoneyVnd other) {
        return new MoneyVnd(Math.addExact(units, other.units()));
    }
}
~~~

Here `MoneyVnd` stores **integer VND**, avoiding `double`. If a system supports multiple currencies, value objects need explicit currency and scale/minor-unit rules. Never let mappers infer units from user locale.

~~~java
// domain/DeliveryAddress.java
package domain;

public record DeliveryAddress(
        String street,
        String city,
        String postalCode,
        String countryCode
) {
    public DeliveryAddress {
        street = required(street);
        city = required(city);
        postalCode = required(postalCode);
        countryCode = required(countryCode);
        if (!countryCode.equals("VN")) {
            throw new IllegalArgumentException("UNSUPPORTED_COUNTRY");
        }
    }

    private static String required(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ADDRESS_REQUIRED");
        }
        return value.trim();
    }
}
~~~

The address is an **immutable value object**: it has no separate storage identity just for use inside `Order`. A JPA adapter can store these four fields as four columns. The domain needs no `@Embeddable`, `@Column`, or database naming rules.

### 5.2. `Order` Has Behavior Instead of Public Setters

~~~java
// domain/OrderStatus.java
package domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    DISPATCHED,
    CANCELLED
}
~~~

~~~java
// domain/Order.java
package domain;

import java.util.Objects;

public final class Order {
    private final String id;
    private final String ownerId;
    private OrderStatus status;
    private DeliveryAddress deliveryAddress;
    private final MoneyVnd total;

    private Order(
            String id,
            String ownerId,
            OrderStatus status,
            DeliveryAddress address,
            MoneyVnd total
    ) {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_ORDER_IDENTITY");
        }
        this.id = id;
        this.ownerId = ownerId;
        this.status = Objects.requireNonNull(status);
        this.deliveryAddress = Objects.requireNonNull(address);
        this.total = Objects.requireNonNull(total);
    }

    // Factory for reconstituting already-verified data.
    public static Order restore(
            String id, String ownerId, OrderStatus status,
            DeliveryAddress address, MoneyVnd total
    ) {
        return new Order(id, ownerId, status, address, total);
    }

    public void changeDeliveryAddress(DeliveryAddress next) {
        Objects.requireNonNull(next);
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("ORDER_NOT_EDITABLE");
        }
        deliveryAddress = next;
    }

    public void markDispatched() {
        if (status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("INVALID_DISPATCH");
        }
        status = OrderStatus.DISPATCHED;
    }

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public OrderStatus status() { return status; }
    public DeliveryAddress address() { return deliveryAddress; }
    public MoneyVnd total() { return total; }
}
~~~

Domain `Order` has identity, state, and behavior. It has no no-arg ORM constructor, no public status setter, and no annotations on address. When the use case changes the address, it **invokes behavior** rather than setting four columns. The core can be tested completely without a database.

### Must Data Version Always Be a Domain Property?

Not necessarily. If `version` is used solely for optimistic concurrency, it can live in an **application wrapper** alongside the aggregate on read. Domain `Order` then needs no `@Version` or knowledge of database mechanics:

~~~java
// application/LoadedOrder.java
package application;

import domain.Order;

public record LoadedOrder(Order aggregate, long version) {
    public LoadedOrder {
        if (aggregate == null || version < 0) {
            throw new IllegalArgumentException("INVALID_LOADED_ORDER");
        }
    }
}
~~~

This is a design option, not an absolute rule. A **business revision** (an officially published document revision) may genuinely be a domain concept; whereas a `@Version` token used for compare-and-swap at commit can live at the port/persistence layer.

### 5.3. Application Repository Port

~~~java
// application/OrderRepository.java
package application;

import domain.DeliveryAddress;
import java.util.Optional;

public interface OrderRepository {
    Optional<LoadedOrder> findById(String orderId);

    SaveOutcome saveAddressIfVersionMatches(
            String orderId,
            long expectedVersion,
            DeliveryAddress address
    );

    enum SaveOutcome { SAVED, CONFLICT }
}
~~~

The port contains no `JpaRepository`, `EntityManager`, ORM `Optional`, or table names. It states clearly what the use case needs: **read an order with its version** and **save the address if status and version are still valid**.

### 5.4. Use Case Owns Authorization Policy and Orchestration

~~~java
// application/ChangeDeliveryAddress.java
package application;

import domain.DeliveryAddress;
import domain.Order;

public final class ChangeDeliveryAddress {
    private final OrderRepository orders;

    public ChangeDeliveryAddress(OrderRepository orders) {
        this.orders = orders;
    }

    public Result execute(
            String orderId,
            String authenticatedOwnerId,
            DeliveryAddress nextAddress
    ) {
        var loaded = orders.findById(orderId);
        if (loaded.isEmpty()) return Result.NOT_FOUND;

        LoadedOrder snapshot = loaded.orElseThrow();
        Order order = snapshot.aggregate();
        if (!order.ownerId().equals(authenticatedOwnerId)) {
            return Result.NOT_AUTHORIZED;
        }
        try {
            order.changeDeliveryAddress(nextAddress);
        } catch (IllegalStateException ex) {
            return Result.NOT_EDITABLE;
        }

        var saved = orders.saveAddressIfVersionMatches(
                order.id(), snapshot.version(), order.address()
        );
        return saved == OrderRepository.SaveOutcome.SAVED
                ? Result.CHANGED
                : Result.CONCURRENT_CHANGE;
    }

    public enum Result {
        CHANGED, NOT_FOUND, NOT_AUTHORIZED,
        NOT_EDITABLE, CONCURRENT_CHANGE
    }
}
~~~

`authenticatedOwnerId` must be extracted by the inbound adapter from a **verified principal**, never self-declared by the client. This sample catches `IllegalStateException` from domain behavior; in larger systems, define specific domain error types so programming bugs are not swallowed accidentally.

**Specifically:** the use case does not open JPA framework transactions itself. Transaction/commit boundaries are implemented by the adapter or a unit-of-work port / transaction orchestrator per application contract. If saving fails, the in-memory entity may have mutated without **meaning the database committed**; discard the snapshot or reload per policy.

## 6. Separate Persistence Model with JPA Annotations

This model resides in the **adapter**. It can satisfy ORM requirements for no-arg constructors, field access, proxies, or dirty checking without forcing the domain entity to change shape.

### 6.1. JPA Row Model

~~~java
// adapters/persistence/OrderJpaRow.java
package adapters.persistence;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "sales_orders")
@Access(AccessType.FIELD)
public class OrderJpaRow {
    @Id
    @Column(name = "id", length = 64, nullable = false)
    private String id;

    @Column(name = "owner_id", nullable = false)
    private String ownerId;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "address_street", nullable = false)
    private String addressStreet;

    @Column(name = "address_city", nullable = false)
    private String addressCity;

    @Column(name = "address_postal", nullable = false)
    private String addressPostal;

    @Column(name = "address_country", nullable = false)
    private String addressCountry;

    @Column(name = "total_vnd", nullable = false)
    private long totalVnd;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected OrderJpaRow() {
        // Constructor for JPA.
    }

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public String status() { return status; }
    public String addressStreet() { return addressStreet; }
    public String addressCity() { return addressCity; }
    public String addressPostal() { return addressPostal; }
    public String addressCountry() { return addressCountry; }
    public long totalVnd() { return totalVnd; }
    public long version() { return version; }

    public void setAddressColumns(
            String street, String city,
            String postal, String country
    ) {
        addressStreet = street;
        addressCity = city;
        addressPostal = postal;
        addressCountry = country;
    }
}
~~~

This covers **existing** records. Creating new orders requires constructors/factories for the persistence row with initial fields and ORM versioning conventions; never instantiate a row missing required fields and save expecting the database to fill them in. The adapter can restrict visibility of row mutators to the persistence package.

Annotations remain on the outside. If the schema renames `address_postal` to `delivery_postcode`, changes stay mainly in `OrderJpaRow`/mapper/migrations instead of forcing domain `DeliveryAddress` to rename fields to match columns.

### 6.2. Row-to-Domain Mapper

~~~java
// adapters/persistence/OrderMapper.java
package adapters.persistence;

import application.LoadedOrder;
import domain.DeliveryAddress;
import domain.MoneyVnd;
import domain.Order;
import domain.OrderStatus;

public final class OrderMapper {
    public LoadedOrder toLoadedOrder(OrderJpaRow row) {
        if (row == null) {
            throw new IllegalArgumentException("ROW_REQUIRED");
        }
        try {
            OrderStatus status = OrderStatus.valueOf(row.status());
            DeliveryAddress address = new DeliveryAddress(
                    row.addressStreet(),
                    row.addressCity(),
                    row.addressPostal(),
                    row.addressCountry()
            );
            Order order = Order.restore(
                    row.id(),
                    row.ownerId(),
                    status,
                    address,
                    new MoneyVnd(row.totalVnd())
            );
            return new LoadedOrder(order, row.version());
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new CorruptStoredOrderException(row.id(), ex);
        }
    }
}
~~~

~~~java
// adapters/persistence/CorruptStoredOrderException.java
package adapters.persistence;

public final class CorruptStoredOrderException
        extends RuntimeException {
    public CorruptStoredOrderException(String id, Throwable cause) {
        super("INVALID_PERSISTED_ORDER: " + id, cause);
    }
}
~~~

**The mapper does more than copy:** it converts status strings into known enums, address columns into valid value objects, monetary integers into `MoneyVnd`, and `version` into an application wrapper. If a row holds an unknown status, blank address, or negative amount, the adapter **reports corrupt stored data** rather than silently building a fake domain entity.

Exceptions may carry the order ID in internal logs if policy permits, yet must never be exposed raw in public HTTP responses. In multi-tenant systems, both IDs and mapping details may require filtering before logging.

### 6.3. Reverse Mapping for Writes

When the use case changes the address, the adapter does not need to serialize the entire domain into a detached JPA entity. It can load the **managed** row, extract permitted changed attributes, and write per contract:

~~~java
// adapters/persistence/JpaOrderRepositoryAdapter.java
package adapters.persistence;

import application.LoadedOrder;
import application.OrderRepository;
import domain.DeliveryAddress;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.Optional;

@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    @PersistenceContext
    private EntityManager em;

    private final OrderMapper mapper = new OrderMapper();

    @Override
    @Transactional(readOnly = true)
    public Optional<LoadedOrder> findById(String id) {
        OrderJpaRow row = em.find(OrderJpaRow.class, id);
        return Optional.ofNullable(row).map(mapper::toLoadedOrder);
    }

    @Override
    @Transactional
    public SaveOutcome saveAddressIfVersionMatches(
            String id, long expectedVersion,
            DeliveryAddress address
    ) {
        OrderJpaRow row = em.find(OrderJpaRow.class, id);
        if (row == null || row.version() != expectedVersion) {
            return SaveOutcome.CONFLICT;
        }
        if (!"DRAFT".equals(row.status())
                && !"CONFIRMED".equals(row.status())) {
            return SaveOutcome.CONFLICT;
        }
        row.setAddressColumns(
                address.street(),
                address.city(),
                address.postalCode(),
                address.countryCode()
        );
        em.flush(); // Optimistic lock may be detected here.
        return SaveOutcome.SAVED;
    }
}
~~~

This illustrates a **Spring + JPA adapter**, not a use case. `@Transactional`, `EntityManager`, and `@Repository` appear strictly where framework dependencies are allowed. The core sees only `OrderRepository`.

**Caveats to note when using this snippet:**

- Checking `version` read from the database **is not enough** if another transaction updates right afterward. `@Version` lets the ORM enforce optimistic locking at flush/commit on modified managed rows.
- When two transactions race, the ORM can throw `OptimisticLockException`, `StaleObjectStateException`, or a wrapped equivalent. **That is not a `SAVED` outcome**; the adapter/transaction boundary must roll back and normalize it to `CONFLICT` per policy.
- Never catch an optimistic lock exception inside a transaction already marked rollback-only and proceed as if it can commit.
- `em.flush()` **does not mean committed**. If this method participates in a larger outer transaction, `SAVED` reflects only flushing inside that transaction; reporting success must wait until the enclosing transaction commits.
- When invoked via a Spring transactional proxy that **owns the transaction**, commit typically occurs upon exiting through the proxy. Self-invocation inside the same class, async boundaries, or nested transactions change behavior; write integration tests matching real wiring.
- If the new address equals the old address, the ORM may emit no `UPDATE` or increment `version` due to zero dirty changes. The contract must specify **no-op** behavior and what `SAVED` means; never assume `version` always increments by one on every call.

If the use case wants a **`SAVED`/`CONFLICT`** result without relying on ORM exceptions, the adapter can run a **conditional `UPDATE`** by version and status in SQL, inspect affected row counts, and manage the persistence context carefully. Bulk updates bypass dirty checking and leave held managed entities stale; avoid mixing both update paths in the same persistence context without a clear refresh/clear strategy.

## 7. Concurrency Guarantees: Domain Policy and Commit Conditions Are Two Separate Layers

When two requests both read Order `version = 7`:

~~~text
Request A                         Request B
---------                         ---------
Read version 7                    Read version 7
Change address in domain          Change address in domain
Save with expectedVersion = 7     Save with expectedVersion = 7
Commit succeeds, version = 8      Conflict, rollback
~~~

A conditional update query can be expressed as:

~~~sql
-- SQL pseudocode; parameter syntax depends on DBMS.
UPDATE sales_orders
SET address_street = :street,
    address_city = :city,
    address_postal = :postal,
    address_country = :country,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status IN ('DRAFT', 'CONFIRMED');
~~~

If affected rows = 1, the update passed the guard; **final success still depends on commit**. If 0, data changed or status is no longer editable—handle as a conflict or re-read to distinguish the cause per policy.

**Why do we need both domain and database guards?** The domain enforces behavior over in-memory snapshots across all adapters and unit tests. At commit, the database/ORM enforces actual concurrency checks. Dropping either can put rules in the wrong layer or open race conditions.

Not every change fits inside a single database transaction. If payments, shipping, or message brokers are also involved, use idempotency, outboxes, or matching reconciliation workflows. Mappers cannot guarantee cross-system consistency on their own.

## 8. Option B — Reusing an ORM-Annotated Domain Entity

In simple applications, creating two nearly identical models feels redundant. Option B lets JPA manage **domain `Order` directly**, while keeping business behavior on that entity.

### 8.1. An Entity Carrying Both Behavior and Annotations

The following is an **alternative** to the pure `Order` in Section 5; never place both classes simultaneously in the same production package. The snippet intentionally highlights source-level coupling.

~~~java
// domain/Order.java — Option B version, not used alongside A.
package domain;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.Objects;

@Entity
@Table(name = "sales_orders")
@Access(AccessType.FIELD)
public class Order {
    @Id
    @Column(name = "id", length = 64, nullable = false)
    private String id;

    @Column(name = "owner_id", nullable = false)
    private String ownerId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "address_street", nullable = false)
    private String addressStreet;

    @Column(name = "address_city", nullable = false)
    private String addressCity;

    @Column(name = "address_postal", nullable = false)
    private String addressPostal;

    @Column(name = "address_country", nullable = false)
    private String addressCountry;

    @Column(name = "total_vnd", nullable = false)
    private long totalVnd;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    // JPA requires a no-arg constructor per provider/spec.
    protected Order() {}

    public Order(
            String id, String ownerId,
            DeliveryAddress address, MoneyVnd total
    ) {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_IDENTITY");
        }
        this.id = id;
        this.ownerId = ownerId;
        this.status = OrderStatus.DRAFT;
        setAddressFields(Objects.requireNonNull(address));
        this.totalVnd = Objects.requireNonNull(total).units();
    }

    public void changeDeliveryAddress(DeliveryAddress next) {
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("ORDER_NOT_EDITABLE");
        }
        setAddressFields(Objects.requireNonNull(next));
    }

    private void setAddressFields(DeliveryAddress next) {
        addressStreet = next.street();
        addressCity = next.city();
        addressPostal = next.postalCode();
        addressCountry = next.countryCode();
    }

    public DeliveryAddress deliveryAddress() {
        return new DeliveryAddress(
                addressStreet, addressCity,
                addressPostal, addressCountry
        );
    }

    public MoneyVnd total() {
        return new MoneyVnd(totalVnd);
    }

    @PostLoad
    private void validateAfterHydration() {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()
                || status == null || version < 0) {
            throw new IllegalStateException("INVALID_STORED_ORDER");
        }
        deliveryAddress(); // Triggers Value Object validation.
        total();           // Rejects negative money.
    }

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public OrderStatus status() { return status; }
    public long persistenceVersion() { return version; }
}
~~~

In this option there is **no public status setter**. JPA field access populates private fields, while regular callers must invoke business methods. Thus **adding annotations does not automatically create an anemic domain model**.

However, tradeoffs appear immediately:

- Domain `Order` must import **`jakarta.persistence`**, a storage-mechanism API in strict layering.
- Domain must expose a no-arg constructor for JPA. When the ORM rehydrates the object, the business constructor is no longer the sole creation path.
- Domain fields mirror columns `address_street`, `address_city`, etc.; persistence layout changes can force domain edits.
- Domain carries `@Version` and `@PostLoad`; persistence lifecycle concepts participate directly in the business object's lifecycle.
- Entities cannot simply be `final` across all providers/proxy strategies; support for final classes, constructors, field access, or records must be checked per provider version.
- Managed instances can be auto-flushed by ORM dirty checking; when state commits depends on transaction boundaries.

**Balancing point:** `@PostLoad` here helps catch some corrupt data, yet that callback itself proves the domain is bound to the ORM lifecycle. To validate rehydrated data without callbacks, Option A's mapper calling `Order.restore` offers a more natural boundary.

### 8.2. Do JPA Annotations Require Public Getters and Setters?

Not always. JPA can use **field access** (annotations on fields) to populate private fields; writing public setters for every field is usually a design habit rather than an ORM requirement. Check the rules of your **specific JPA spec, provider, proxies, and mapping style**.

What to avoid:

~~~java
// Anti-pattern: any caller can break domain policy.
public void setStatus(OrderStatus status) {
    this.status = status;
}

public void setTotalVnd(long amount) {
    this.totalVnd = amount;
}
~~~

If a use case can call `setStatus(DISPATCHED)` from `DRAFT` without business checks, the entity no longer protects order lifecycles. Separating a persistence model does **not automatically** fix that mistake; Option A's domain model still needs proper behavior and invariants.

### 8.3. Issues with Field Access and Callbacks

ORMs can populate fields via mechanisms different from domain constructors/factories. Objects may briefly exist in an incomplete state during creation/hydration. Never invoke business behavior from loading callbacks or rely on validation checks before all required relations are loaded unless the provider guarantees it.

Some entities accumulate `@PrePersist`, `@PreUpdate`, or `@PostLoad` callbacks. As callbacks grow and mix in domain logic, relationships between **object state**, **database state**, and **transactions** become unpredictable. Infrastructure callbacks should focus on infrastructure concerns; business policies need explicit execution points in entities or use cases.

### 8.4. Can Mappers / `@Embeddable` Keep the Domain Closer to Pure?

An intermediate approach annotates the entity while mapping value objects via `AttributeConverter` or `@Embeddable`. This avoids flattening address strings inside the entity, though it may impose ORM conventions on value objects—no-arg constructors, access strategies, or provider-compatible types.

Example:

~~~java
// Extended Option B: field-level mapping illustration.
@jakarta.persistence.Embedded
@jakarta.persistence.AttributeOverrides({
    @jakarta.persistence.AttributeOverride(
        name = "street",
        column = @jakarta.persistence.Column(name = "address_street")
    ),
    @jakarta.persistence.AttributeOverride(
        name = "city",
        column = @jakarta.persistence.Column(name = "address_city")
    )
})
private AddressEmbeddable address;
~~~

This illustrates only two fields and assumes **`AddressEmbeddable` is a provider-compatible mapped type**; it does not replace the full `Order` code above. Real implementations must declare postal/country fields, construction, `equals`/`hashCode`, and conversion rules.

**Tradeoffs remain:** annotations and lifecycle constraints simply shift from `Order` to `AddressEmbeddable` rather than disappearing. The domain can keep `DeliveryAddress` pure while the adapter translates to a separate embeddable—at which point the design moves closer to Option A.

## 9. Dependency Rule: Degree of "Purity" Must Be Defined by Project Contract

Clean Architecture stresses **keeping policy independent of mechanisms**. Yet real teams accept different dependency levels, which fall into three tiers:

| Tier | Example | Consequence |
| --- | --- | --- |
| **Strict separation** | Domain imports zero ORM annotations; adapter owns separate row models | Clear dependencies; ORM swaps stay isolated; requires mappers |
| **Pragmatic annotations** | Domain imports standard `jakarta.persistence` without provider-specific APIs | Less mapping code; still has source coupling to persistence mechanisms |
| **Deep framework coupling** | Domain uses Hibernate `Session`, lazy collection APIs, query frameworks, transaction managers | Core hard to test or swap infrastructure; boundaries heavily eroded |

Do not lump the last two tiers together and claim identical risk. Using a few JPA annotations is less severe than an entity opening transactions via Hibernate `Session`; yet both remain dependencies that **strict Clean Architecture aims to avoid**.

If an organization mandates that **the domain module must compile without any persistence library**, Option B violates the architectural contract—even if the app runs fine. If a small monolith accepts the JPA API as a stable technical dependency, that is an explicit, documented, and tested tradeoff.

### Do Not Inspect Imports Only in the Use Case

A use case may look independent because it calls only `OrderRepository`, yet if `Order` returned from the port is a Hibernate proxy with lazy collections, business code still depends **implicitly** on an open session. Checking direct provider imports alone is not enough: examine **lifecycles, data types, and runtime behavior**.

## 10. Real Tradeoffs: Boilerplate, Mapper Cost, and Schema Churn

### 10.1. Costs of a Separate Model

Option A adds:

1. One or more persistence entity/row models.
2. Row → domain, domain → row mappers, or **conditional update methods**.
3. Mapping and migration tests.
4. Policies for managing identity, version, and relationships during aggregate reconstitution.

If a CRUD table has 70 simple fields, minimal behavior, and rarely changes, duplicating 70 properties may not pay for itself. Mapper generators like MapStruct reduce typing, yet **cannot make decisions about invariants, identity, versions, collections, nulls, or transactions**.

### 10.2. Costs of Directly Annotated Entities

Option B saves mapper code, yet pays elsewhere:

- Modifying domain classes when column names, join tables, cascades, or provider mappings change.
- Harder to separate ORM lifecycle from behavioral testing and serialization.
- Invariants can be bypassed when the ORM populates fields, when bulk SQL updates bypass entities, or when frameworks bind HTTP requests onto managed objects.
- Persistence-context state can diverge from committed state.
- Domain must satisfy proxy, constructor, non-final class, fetch-strategy, and VO-mapping constraints.

Thus **fewer files** does not mean **lower total cost of change**.

### 10.3. Mappers Should Not Copy Whole Object Graphs

Not every operation needs to load a full aggregate tree and convert every child entity. A screen listing 100 orders can use:

~~~java
// application/OrderSummary.java
package application;

import domain.OrderStatus;
import domain.MoneyVnd;
import java.time.Instant;

public record OrderSummary(
    String id,
    OrderStatus status,
    MoneyVnd total,
    Instant createdAt
) {}
~~~

A SQL query or JPA projection can map directly to `OrderSummary` inside the adapter instead of loading 100 `Order` entities with lines and relations. This preserves **application-owned response types** without forcing domain entities to know optimized read mechanisms.

### 10.4. Schemas and Domains Evolve at Different Rates

Infrastructure changes such as:

- Splitting an address table out of the orders table.
- Switching `VARCHAR` to validated `JSONB`.
- Adding indexes or history tables.
- Switching drivers or moving to a data service.

can happen inside adapters and mappers under Option A while the domain keeps `DeliveryAddress`. Conversely, if business requirements change what **deliverable address** means, the domain must change under both A and B. Never claim "separate models mean the domain never changes"; they only **isolate non-business changes**.

## 11. ORM Challenges Do Not Disappear with Annotations

### 11.1. Managed, Detached, and Transient States

An ORM like JPA distinguishes lifecycle states:

- **New/transient:** object not yet managed or saved.
- **Managed:** tracked by the persistence context; field mutations can flush.
- **Detached:** previously managed, now outside the persistence context; changes do not auto-save.
- **Removed:** marked for deletion in the transaction.

If domain `Order` is the JPA entity, `changeDeliveryAddress` may be called on either a managed or detached object. Succeeding **does not prove** the change committed. Under Option A, pure `Order` is always an in-memory business object; the adapter decides when to mutate managed rows.

### 11.2. Dirty Checking Does Not Replace Transaction Boundaries

When the ORM detects changes on a managed entity, it can emit SQL at flush. Yet flush does not guarantee commit succeeds; the DB can reject on constraints, concurrency, timeouts, or later rollbacks.

**Use case postconditions** must correspond to committed effects or confirmed intermediate states, not "assigned a field in RAM." If business rules trigger success notifications, never send them before commit; use a transactional outbox for reliable post-commit delivery.

### 11.3. Lazy Loading and Session Boundaries

`@OneToMany`, `@ManyToOne`, or `@ElementCollection` relations load at different times depending on mappings and fetch strategies. If domain behavior traverses a lazy collection after the persistence context closes, it can throw lazy-initialization errors (provider-dependent). Enabling "Open Session in View" as a quick fix lets controllers or presenters trigger SQL and blurs presentation boundaries.

Under Option A, the adapter preloads data **required by invariants** and constructs a complete aggregate. Yet if the mapper omits a crucial relation and builds the domain object as if complete, invariants are checked against wrong data. Separating models **does not automatically** eliminate fetch planning.

### 11.4. One-to-Many, Cascades, and Orphan Removal

For example, `Order` has many `OrderLine`s. An ORM can map them with `@OneToMany` or `@ElementCollection`:

~~~java
// Conceptual example inside a persistence entity.
@jakarta.persistence.OneToMany(
    mappedBy = "order",
    cascade = jakarta.persistence.CascadeType.ALL,
    orphanRemoval = true
)
private java.util.List<OrderLineJpaRow> lines;
~~~

In the domain, `OrderLine` may be an immutable value object or a child entity with identity and behavior. An ORM rule to "delete line items when removed from the collection" must match business deletion rights **exactly**. Never let an arbitrary collection swap destroy auditable historical data.

With a separate mapper, define **collection synchronization**: match by ID, update surviving lines, insert new ones, and delete conditionally. Wiping and re-inserting all rows loses child IDs, versions, and history while adding cost.

### 11.5. N+1 and Excessive Eager Fetching

If an order listing accesses each `order.lines` via a lazy collection, the system may run one extra query per Order (N+1). Conversely, eagerly fetching every relation can inflate object graphs or produce huge duplicate `JOIN` rows.

Solutions belong to adapter/query design: targeted fetch joins, entity graphs, batch loading, read projections, or separate read queries. Picking Option A or B **does not replace** measuring actual SQL and inspecting query plans.

### 11.6. Identity and `equals`/`hashCode`

Domain entities have business identity; databases may use separate primary keys. If an ORM generates IDs only after persist, ID-based `equals`/`hashCode` can mutate while the object sits in a `HashSet`, causing unpredictable behavior. With proxies, `getClass`-based or reference equality also needs careful policy.

Under Option A, the domain can use a pre-assigned immutable `OrderId`, while the row uses DB keys per mapping. Under B, if `Order` is a JPA entity, design `equals`/`hashCode`, ID generation, and proxy semantics compatibly. **Never treat two entities as equal just because all their fields match**: that is value-object semantics, not entity identity.

### 11.7. Where Does Validation Live?

Bean Validation annotations like `@NotNull` or `@Size` help with technical input shape but do not replace business invariants. For example:

- `address_street NOT NULL`: protects storage structural integrity.
- `DeliveryAddress` requires non-blank fields and supported country: value object invariant.
- `Order` permits address changes only in `DRAFT`/`CONFIRMED`: entity lifecycle rule.
- Caller owns the order: use case policy.
- Version matches at commit: persistence guarantee.

Defense in depth across layers is reasonable, provided the **source of truth for each policy** is clearly identified.

## 12. Mapping Value Objects, Enums, Timestamps, and Legacy Data

### 12.1. Money and Precision

For integer VND totals, database `BIGINT` and Java `long` represent integers cleanly within defined bounds. When handling multiple currencies or decimals:

- Lock down currency, minor unit, and scale in the domain.
- Use `BigDecimal` or an exact decimal type with explicit rounding rules—never `double` for exact money.
- Never convert cents stored as integers to major units while forgetting scale.
- Mappers check overflow, negatives, `NULL`, and out-of-range values.

Changing a schema from integer VND to minor units requires verifying during migration whether historical records convert safely—never just renaming `total` to `amount`.

### 12.2. Enums and Data Compatibility

`@Enumerated(EnumType.STRING)` avoids ordinal-reordering fragility compared to `ORDINAL`, yet **renaming an enum constant** can still break reading old data. Option A can explicitly map stored codes to domain enums and support transition periods:

~~~java
// adapters/persistence/OrderStatusCodec.java
package adapters.persistence;

import domain.OrderStatus;

public final class OrderStatusCodec {
    public OrderStatus decode(String code) {
        return switch (code) {
            case "DRAFT" -> OrderStatus.DRAFT;
            case "CONFIRMED" -> OrderStatus.CONFIRMED;
            case "SHIPPED", "DISPATCHED" ->
                    OrderStatus.DISPATCHED;
            case "CANCELLED" -> OrderStatus.CANCELLED;
            default -> throw new IllegalArgumentException(
                    "UNKNOWN_STORED_STATUS"
            );
        };
    }
}
~~~

This example assumes **`SHIPPED`** is a legacy code equivalent in meaning to `DISPATCHED`. That is valid only with business confirmation; a mapper must never treat two distinct states as equivalent merely because their names sound similar.

Option B can also use an `AttributeConverter` instead of `EnumType.STRING` to keep stored codes decoupled from enum names, though converters are ORM components requiring tests across provider upgrades. Needing complex converters signals that domain and storage are starting to evolve at different rates.

### 12.3. Time

Order creation time is an **instant**; birthdates or holidays may be **calendar dates**. Mapping SQL `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, or `BIGINT` epochs requires agreeing on precision, timezones, and nullability.

Never add or subtract timezone offsets inside a mapper when the database already stores UTC instants. If you need an appointment at "9 AM local time," the domain should hold a type capturing date, local time, timezone, and DST handling rules. Presenters handle display formatting for viewers.

### 12.4. Corrupt Historical Data

When a mapper reads an `OrderRow` with a null address, unknown status, or negative total, choose per explicit policy:

1. **Fail fast** and monitor corrupt records rather than fabricating fake business data.
2. Execute a **verified data migration** transforming legacy states into new ones.
3. Use a versioned **compatibility mapper** accepting legacy formats during transition once semantics are confirmed.
4. In a dedicated recovery use case, model a "needs review" state if that is a genuine domain concept.

Never default `"null total = 0"`, `"unknown status = PAID"`, or `"missing address uses account holder's address"`. Such fallbacks can violate financial, authorization, and delivery policies.

## 13. Decision Framework: When to Choose Which Option?

Do not decide based solely on "fewer files" or "architectural purity." Weigh **immediate cost** against **sensitivity to expected changes**.

### 13.1. Evaluation Questions Before Choosing

| Question | If "Yes" | Suggested Lean |
| --- | --- | --- |
| Does the domain have rich invariants, state machines, and complex behavior? | Entities need strong policy protection | Favors **A** |
| Must the domain build/test with zero ORM dependencies? | Clear module boundary requirement | **A** is nearly mandatory |
| Might you swap providers/DBs or run multiple storage adapters? | Schemas and lifecycles likely diverge | Favors **A** |
| Does the database already have a legacy schema hard to align with domain? | Legacy codes, join tables, technical columns | Favors **A** |
| Is the feature mostly CRUD with models matching tables 1:1? | Few business invariants, low churn | **B** can be more economical |
| Small project, tight schedule, single stable ORM? | Mapper cost may not pay off | Consider **B** |
| Relying intentionally on lazy graphs/dirty checking in complex transactions? | ORM lifecycle used deliberately | **B** is convenient if tightly controlled |
| Many UI-tailored read flows? | No aggregate needed per query | Read projections, mostly **independent** of A vs B |
| Sensitive data, audit rules, multi-step transactions? | Strict postconditions | Prefer easily verifiable models; usually **A** |
| Do schema and business rules change together? | Single team owns full lifecycle | **B** may suffice |

### 13.2. Three Realistic Scenarios

**Scenario 1 — Simple configuration management app.** A catalog screen with three fields, no complex relationships, and one database. Using directly annotated entities behind a repository port can be pragmatic. Still validate inputs, enforce authorization, and never expose raw JPA entities over the API.

**Scenario 2 — Payment or order system with complex lifecycles.** Entities carry rich rules, value objects, conditional writes, and multi-system integrations. A dedicated persistence model forms a valuable protective boundary: ORM/schema issues never unconsciously drag domain policy along.

**Scenario 3 — Legacy system using annotated entities everywhere.** Rewriting everything at once may be unwise. Keep existing entities, introduce input/output boundaries for new use cases, eliminate ORM access from controllers, and gradually extract pure domains for aggregates experiencing high churn or bugs. Incremental transition carries less risk than rewriting whole object graphs in one shot.

### 13.3. A Pragmatic Evaluation Matrix

Rate each criterion as **Low / Medium / High** for risk and cost rather than inventing arbitrary numeric scores:

| Measured Criterion | Evidence to Gather |
| --- | --- |
| **Business rule churn** | Rules changing per sprint, bugs from setters bypassing invariants |
| **Schema churn** | Migration count, column/table changes, legacy compatibility bugs |
| **Mapper cost** | Number of mappings, handwritten lines, mapper bug rate, tooling support |
| **Performance** | Query counts, p95/p99 latency, rows fetched, memory, CPU profiles |
| **ORM coupling** | Domain import graph, code touching lazy collections, logic in callbacks |
| **Independent testability** | Can domain tests run without a DB? Are mapping integration tests reliable? |
| **Team/module boundaries** | Different teams owning domain vs persistence? Build/module rules? |
| **Transition risk** | Flows tied to the entity, historical data, transactions, public APIs |

Document the decision in a brief **ADR (Architecture Decision Record)**: context, chosen option, rationale, accepted consequences, and revisit triggers. There is no "law" saying every entity with over 10 fields must be split.

## 14. Designing Tests to Prove Benefits and Expose Risks

Good architectural choices must be verified at the right boundaries. Both A and B need **domain tests, mapping/ORM integration tests, and concurrency tests**; test styles and isolation differ.

### 14.1. ORM-Free Domain Unit Tests for Option A

~~~java
// test/domain/OrderTest.java — JUnit 5
package domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    private DeliveryAddress original() {
        return new DeliveryAddress(
                "12 Duong A", "Ha Noi", "100000", "VN"
        );
    }

    private DeliveryAddress nextAddress() {
        return new DeliveryAddress(
                "23 Duong B", "Ha Noi", "100000", "VN"
        );
    }

    @Test
    void draftCanChangeAddress() {
        Order order = Order.restore(
                "O-1", "C-1", OrderStatus.DRAFT,
                original(), new MoneyVnd(200_000)
        );

        order.changeDeliveryAddress(nextAddress());
        assertEquals(nextAddress(), order.address());
    }

    @Test
    void dispatchedCannotChangeAddress() {
        Order order = Order.restore(
                "O-2", "C-1", OrderStatus.DISPATCHED,
                original(), new MoneyVnd(200_000)
        );

        assertThrows(
                IllegalStateException.class,
                () -> order.changeDeliveryAddress(nextAddress())
        );
        assertEquals(original(), order.address());
    }

    @Test
    void invalidAddressCannotExist() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new DeliveryAddress(
                        "", "Ha Noi", "100000", "VN"
                )
        );
    }
}
~~~

These tests check **when an address may change** without booting Spring or a database. Under Option B, behavior can still be unit-tested via the business constructor; additionally test JPA to confirm the ORM reconstitutes the entity properly and `@PostLoad`/field access never bypasses constraints.

### 14.2. Application Tests Using a Fake Repository

~~~java
// test/application/ChangeDeliveryAddressTest.java
package application;

import domain.DeliveryAddress;
import domain.MoneyVnd;
import domain.Order;
import domain.OrderStatus;
import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

class ChangeDeliveryAddressTest {
    @Test
    void concurrentUpdateDoesNotReportSuccess() {
        Order order = Order.restore(
                "O-3", "C-3", OrderStatus.CONFIRMED,
                new DeliveryAddress(
                        "A", "Ha Noi", "100000", "VN"
                ),
                new MoneyVnd(50_000)
        );

        OrderRepository fake = new OrderRepository() {
            @Override
            public Optional<LoadedOrder> findById(String id) {
                return Optional.of(new LoadedOrder(order, 7));
            }

            @Override
            public SaveOutcome saveAddressIfVersionMatches(
                    String id, long version, DeliveryAddress address
            ) {
                assertEquals("O-3", id);
                assertEquals(7, version);
                return SaveOutcome.CONFLICT;
            }
        };

        var result = new ChangeDeliveryAddress(fake).execute(
                "O-3", "C-3",
                new DeliveryAddress(
                        "B", "Ha Noi", "100000", "VN"
                )
        );
        assertEquals(
                ChangeDeliveryAddress.Result.CONCURRENT_CHANGE,
                result
        );
    }
}
~~~

The fake proves the use case **does not report success when the port returns `CONFLICT`**. It does not prove the real JPA adapter detects concurrency. Pair fake-based application tests with the database tests below.

### 14.3. Mapping Contract Tests

For Option A, important cases:

| Test Case | What Must Hold |
| --- | --- |
| Valid row → domain | ID, status, address, `MoneyVnd`, and version restore accurately |
| Domain changes address → save → reload | Invariants hold, address retains exact meaning |
| Row with unrecognized status | Mapper rejects corrupt data rather than defaulting to `DRAFT` |
| Row with negative money or schema-violating `NULL` | No fake-valid `Order` created |
| Row missing `countryCode` | Domain VO rejects, adapter records data error |
| `BIGINT` near boundary | No silent rounding or overflow |
| Migration from legacy enum codes | Compatibility codec honors confirmed policy |
| Column length/charset limits | Vietnamese diacritics and Unicode are not truncated or corrupted |
| Reloading same ID after external edit | Does not rely mistakenly on stale managed objects |

**Execution:** for JPA adapters, test against a database with matching capabilities/semantics to production, inserting fixtures via SQL or persistence factories, calling the repository adapter, and verifying domain state. Never test a mapper against a fake clone of production mapping logic—both could share the same bug.

### 14.4. Transaction and Optimistic Concurrency Tests

A key integration test:

1. Create a `CONFIRMED` Order at version 7.
2. Two independent transactions both read version 7.
3. Transaction A updates the address and commits.
4. Transaction B attempts to write at version 7.
5. Verify B reports conflict or throws an optimistic lock normalized by the adapter/transaction boundary; **never** overwrite A's address.
6. Re-read the row and verify final version, status, and address.

Do not simply invoke two calls sequentially in the same persistence context: ORM first-level caches, shared transactions, or a single `EntityManager` mask real concurrency interactions. Use **two separate transactions/persistence contexts** with explicit commit boundaries.

### 14.5. Lifecycle Tests When Using Annotated Models

If choosing Option B, beyond domain tests also test:

- Does JPA instantiate and load the entity via the protected no-arg constructor properly?
- Are private fields populated accurately under `AccessType.FIELD`?
- Does `@PostLoad` detect bad data without triggering unintended lazy loads?
- Do changes via business methods get persisted by dirty checking at commit?
- Could an in-memory detached entity mutation be mistaken for saved?
- Does `@Version` catch concurrent updates under real conditions?
- Do proxies or lazy collections cause domain methods to issue surprise SQL?
- Is `equals`/`hashCode` stable across ID generation and proxies?

Direct constructor unit tests alone cannot prove any of these JPA lifecycle behaviors.

### 14.6. Architecture Tests

If choosing Option A and requiring persistence-free domains, use ArchUnit:

~~~java
// test/architecture/DomainArchitectureTest.java
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition
        .noClasses;

class DomainArchitectureTest {
    @Test
    void domainMustNotDependOnPersistenceFramework() {
        var rule = noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "jakarta.persistence..",
                "org.hibernate..",
                "org.springframework.."
            );

        rule.check(new ClassFileImporter().importPackages("domain"));
    }
}
~~~

In a real codebase, configure exact packages/modules and also forbid application from importing persistence adapters. Under Option B, banning `jakarta.persistence` on domain **will fail by design**; document an ADR accepting that dependency and test remaining boundaries (e.g., banning Hibernate `Session`, repository implementations, and database drivers from the domain).

**Never pick B while leaving A's failing rule in place and ignoring red tests.** Chosen architecture and automated fitness checks must align.

## 15. Anti-Patterns Around Mapping and Annotations

| Symptom | Consequence | Improvement |
| --- | --- | --- |
| Controller returns JPA entity directly as JSON | Data leaks, lazy loading errors, circular references | Application result + presenter DTO |
| Domain carries `@Entity` and calls `EntityManager` directly | Policy mixed with infrastructure mechanics | Repository port and adapter |
| Domain exposes public setters for all states | Callers bypass business invariants | Named behaviors, guards, VOs |
| Mapper runs `BeanUtils` copying all fields blindly | Overwrites ID/version/status, hard to audit | Explicit use-case-driven mapping |
| Rehydrating corrupt data by inventing fake defaults | Wrong postconditions and amounts | Fail fast, migrate, or explicit recovery policy |
| Merging uncontrolled detached graphs | Overwrites fields or drops/corrupts relations | Conditional writes, load managed row, update allowed fields |
| Ignoring `@Version` and transactions | Lost updates / race conditions | Optimistic locking or conditional `UPDATE` |
| Catching every ORM exception and returning `NOT_FOUND` | Masks DB failures as business outcomes | Dedicated infrastructure error classification |
| Mapper always builds full object graph for list views | N+1 queries and high memory | Read projections, fetch/batch strategies |
| Replacing every ORM entity with 1:1 copy-only domain classes | Heavy boilerplate with no semantic gain | Re-evaluate boundaries and costs |
| Domain uses provider `LazyCollection` types | Runtime/compile-time coupling | Preload aggregates in adapter or use projections |
| Calling transaction/`flush` inside domain behavior | Hard to test or swap storage | Unit of Work at adapter/boundary |
| Sending business emails inside `@PostUpdate` | Unclear commit/retry semantics | Use case coordination / post-commit outbox |
| Choosing options by file count | Ignores cost of change and operations | Evidence-based ADR |

### Anti-Pattern: Annotations Letting the Request Dictate Domain State

~~~java
// Never bind REST bodies directly into managed/persisted entities.
@org.springframework.web.bind.annotation.PutMapping("/orders/{id}")
public Order update(
        @org.springframework.web.bind.annotation.RequestBody
        Order incoming
) {
    return jpaRepository.save(incoming);
}
~~~

Clients could supply arbitrary `status`, `ownerId`, `total`, or `version`, depending on binding/mapping. Having `@Entity` neither performs authorization nor guarantees valid state transitions. Controllers must translate requests into **field-restricted inputs**, use cases check authorization and invoke domain behavior, and repositories guard commits. That rule holds whether choosing A or B.

## 16. Transitioning Safely Between Options

### 16.1. Moving from B to A When Domain Complexity Grows

An incremental plan:

1. **Capture current behavior** with unit and integration tests, especially non-happy paths.
2. **Define application repository ports** without returning `JpaRepository`, `EntityManager`, or ORM `Page` to use cases.
3. **Move critical business logic** into pure domain entities/VOs, starting with invariants most often bypassed.
4. **Retain the old annotated entity as the persistence row** inside the adapter and write a mapper building the new domain model.
5. **Split listing reads into projections** to avoid mapping whole aggregates unnecessarily.
6. **Migrate use cases incrementally** to pure domain models rather than rewriting every endpoint at once.
7. **Add mapping, transaction, and architecture tests**, comparing before/after behavior.
8. **Clean up old code** only once all callers stop depending directly on the annotated domain entity.

If renaming classes and packages, avoid touching the database schema at the same time. Moving a Java class to `OrderJpaRow` **does not require renaming tables or columns**; keeping schemas stable during code refactors reduces risk.

### 16.2. Moving from A to B When Mapping Costs Outweigh Benefits

If an app is strictly simple CRUD and parallel models cause repetitive churn:

1. Check which domain behaviors, VOs, and invariants truly need preservation.
2. Check module constraints: is domain permitted to import JPA?
3. Write an ADR documenting accepted tradeoffs.
4. Create the annotated entity **without adding public setters just for the ORM**; use appropriate access strategies.
5. Keep request DTOs and response DTOs separate; never bind or serialize entities directly over HTTP.
6. Write integration tests for hydration, optimistic locking, lazy loading, and transactions.
7. Remove old mappers once behavioral equivalence is proven without losing historical data.

Mapping automation alone is not a reason to keep A; conversely, deleting a mapper does not offset the risk of pulling unsuitable ORM details into a complex domain.

### 16.3. Coexisting Styles Within One Project

It is completely fine to use **A for behavior-rich aggregates** and **B for simple config/CRUD tables** in the same system. Just establish explicit conventions:

- Which domain cores must stay free of ORM dependencies?
- Which persistence entities may cross ports, and up to which layer?
- Can a JPA entity ever appear in application? Under strict rules, the answer is **no**.
- What triggers moving a model from B to A?
- Which tests are mandatory before changing mapping style?

**Consistency of criteria** matters more than making every class in a codebase look superficially identical.

## 17. Applied Exercise: Digital Wallet and Transaction Ledger

An e-wallet system currently uses a single `@Entity`-annotated `Wallet` class with fields:

~~~text
wallet_id: UUID
owner_id: UUID
balance_minor_units: BIGINT
currency: VARCHAR(3)
status: ACTIVE | FROZEN | CLOSED
version: BIGINT
~~~

The controller currently reads `Wallet` via `JpaRepository` and calls `setBalance` and `setStatus` directly. New requirements: only `ACTIVE` wallets can transfer funds; balance cannot go negative; two concurrent transfers cannot overspend the balance; every transaction must leave an immutable ledger record; an external payment gateway will be integrated.

**Exercise requirements:**

1. List at least five risks of keeping direct controller mutations on `@Entity`.
2. Propose a **domain `Wallet`** with `debit`, `credit`, `freeze`, a `Money` value object, identity, and invariants.
3. Design a `WalletRepository` port, `LoadedWallet`/version, and separate persistence model; state under what conditions using `@Entity` directly on `Wallet` could be acceptable.
4. Sketch source dependency directions: controller → use case → repository port, JPA adapter → port/domain, payment adapter → gateway port.
5. Design postconditions to write wallet balance and ledger entry atomically in one transaction; show optimistic locking or conditional `UPDATE` handling.
6. If the payment gateway confirms a transaction before the DB commits and the response times out, describe intermediate states, idempotency, and reconciliation—never claim to roll back external systems automatically.
7. Write a test matrix: insufficient balance, `FROZEN` wallet, negative amount, two requests with same version, corrupt stored data, `Money`/currency mapping, gateway failure, transaction rollback, and duplicate callbacks.
8. Propose an ADR selecting A or B with rationale based on business churn, auditing, concurrency, and module constraints.

### Solution Hints

For a digital wallet, high risks around **balances and consistency** strongly favor Option A: a pure domain `Wallet` protecting behavior, `WalletJpaRow` as the schema/ORM model, mappers validating balances and currencies, a repository port enforcing save-if-version, and ledger/outbox entries inside well-defined transactions. Still, separating models **does not automatically make transfers atomic**: transactions, locking, and unique idempotency constraints in adapters plus real concurrency tests are essential.

A small system could still use Option B with strict behavioral controls, no setters, thorough concurrency tests, and accepted JPA dependencies in the domain. Yet with immutable ledger requirements and multi-system integrations, coupling costs typically outweigh saving a few mappers. Record the decision in an ADR and revisit as needs evolve.

## 18. Summary: Choose Boundaries by Reasons to Change

**A separate persistence model** shields domain and use cases from table structures, annotations, proxies, and ORM lifecycles. In exchange, you maintain mappers and manage identity, versions, relationships, and data tests. **Directly annotated domain models** reduce mapping code and leverage dirty checking quickly, yet bring persistence mechanics into entities where invariants and dependency directions become harder to protect.

Never equate class count with architectural quality. Choose based on **business complexity, rate of change, required independence, real performance, and testability**. Whichever option you choose, controllers must never mutate entities arbitrarily, repository ports should not expose frameworks, persistence must protect commits and concurrency, and use cases/domain must keep authority over business rules. That is how you apply the **Dependency Rule** practically so systems stay adaptable as databases and frameworks change.
