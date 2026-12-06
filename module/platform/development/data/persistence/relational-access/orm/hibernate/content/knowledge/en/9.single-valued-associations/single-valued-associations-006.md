# Missing foreign keys, inconsistent data, and error handling in Hibernate single-valued associations

In Hibernate ORM, single-valued associations (*to-one associations*) consist of **`@ManyToOne`** and **`@OneToOne`**. Each Java property references at most one other entity, while in the database (DBMS), that reference is typically represented by **a foreign key (FK) value**. When data is clean and constraints are enforced, Hibernate can rely on that value to locate the related record. When a foreign key is missing, points to a non-existent row, or is enforced only in application code, behavior differs across write time, entity loading, proxy initialization, and transaction flush.

This lesson uses Jakarta Persistence with Hibernate ORM 6.x, primarily illustrating with Hibernate 6.6. Exact exception names and when they are thrown also depend on version, fetch mode, proxy/bytecode enhancement configuration, JDBC driver, and DBMS. The focus is on distinguishing **data legitimately having no relationship** from **data violating referential integrity**, and choosing how to prevent, detect, and remediate errors.

## 1. Distinguishing four states of a foreign key

Suppose an orders table stores `customer_id` referencing a customers table:

~~~sql
create table customers (
    id bigint primary key,
    full_name varchar(120) not null
);

create table purchase_orders (
    id bigint primary key,
    customer_id bigint,
    order_code varchar(40) not null
);
~~~

Data can exist in the following states:

| Data in `purchase_orders` | Data in `customers` | Meaning | Is it an FK violation? |
| --- | --- | --- | --- |
| `customer_id = 10` | `customers.id = 10` exists | Valid reference | No |
| `customer_id IS NULL` | Any | No customer attached | No, if relationship/column allows null |
| `customer_id = 999` | No `customers.id = 999` | **Dangling/broken foreign key**: FK points to non-existent record | Yes, if DB enforces FK constraint |
| `customer_id = 10` | Row 10 exists but is filtered out by tenant, soft delete, or access rights | Record exists physically but is invisible in query context | **Not necessarily** a physical broken FK |

The SQL example above does not yet have an FK constraint. Thus, the DBMS can permit storing `customer_id = 999`. If we add:

~~~sql
alter table purchase_orders
add constraint fk_order_customer
foreign key (customer_id) references customers(id);
~~~

then the DBMS will reject writing references to non-existent customers, assuming the constraint is actively enforced. **An FK constraint does not require a `NOT NULL` column**: a nullable column with an FK can still hold null; when a non-null value is present, it must reference a valid record. If business rules require an order to have a customer, both **NOT NULL** and **FOREIGN KEY** are needed.

A common phrasing error is calling `customer_id IS NULL` a "broken foreign key." Null can be a completely valid state for an optional relationship. Only when business rules require a customer is it missing required data.

## 2. Mapping `@ManyToOne`, `@OneToOne`, and the FK-owning side

### 2.1. Required many-to-one relationship

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_order_customer")
    )
    private Customer customer;

    protected PurchaseOrder() {}

    public Customer getCustomer() {
        return customer;
    }

    public void setCustomer(Customer customer) {
        this.customer = customer;
    }
}

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    private String fullName;

    protected Customer() {}
}
~~~

Different declarations carry distinct responsibilities:

- **`@ManyToOne`** describes an association from many orders to one customer; each order holds only one `customer` reference.
- **`fetch = LAZY`** requests deferring loading of the customer entity when possible; this is a fetch strategy, not an integrity constraint.
- **`optional = false`** declares a required relationship in the object model; Hibernate can use this info for nullability and optimizations. It does not replace constraints in the DBMS.
- **`@JoinColumn(nullable = false)`** describes a non-nullable join column in ORM-generated DDL and mapping metadata. A deployed schema only enforces this if an actual constraint exists.
- **`@ForeignKey(name = ...)`** supplies a constraint name when Hibernate participates in DDL generation. It does not alter an existing database if the application relies on migrations managed by another tool.

If an existing table has an unconstrained `customer_id`, adding `@JoinColumn(nullable = false)` in code without running a migration **does not convert the existing column into NOT NULL**. Likewise, an annotation declaring an FK name does not mean the DB enforces it.

### 2.2. One-to-one requires additional uniqueness

~~~java
@Entity
@Table(name = "user_profiles")
public class UserProfile {
    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "user_id",
        nullable = false,
        unique = true,
        foreignKey = @ForeignKey(name = "fk_profile_user")
    )
    private AppUser user;

    protected UserProfile() {}
}
~~~

With a one-to-one mapping placing the FK in `user_profiles`, evaluate four points together:

1. **FK:** `user_id` must reference an existing user.
2. **UNIQUE:** one user cannot have multiple profiles of the same kind.
3. **NOT NULL:** add only when a profile must be attached to a user.
4. **Deletion rules:** when deleting a user, the profile will be blocked from deletion, cascade-deleted, or handled separately depending on constraints and business policy.

Having an FK without UNIQUE still allows multiple profile rows to point to the same user. Hibernate cannot guarantee one-to-one semantics if the database and other write paths do not enforce the corresponding constraints.

Another one-to-one form is a **shared primary key** via `@MapsId`:

~~~java
@Entity
@Table(name = "user_profiles")
public class UserProfile {
    @Id
    private Long id;

    @OneToOne(optional = false, fetch = FetchType.LAZY)
    @MapsId
    @JoinColumn(name = "id")
    private AppUser user;

    protected UserProfile() {}
}
~~~

In this model, `user_profiles.id` is both the profile's primary key and its foreign key to `users.id`. It avoids a separate FK column and suits dependent entities whose identity derives from the primary entity. Still, **the existing schema must be properly designed/migrated**: adding `@MapsId` to an entity does not fix legacy data automatically.

### 2.3. Owning side and `mappedBy`

In a bidirectional relationship, the **owning side** is the side mapping the FK or join table and controlling database relationship updates. The opposite side uses `mappedBy` to point to the owning property:

~~~java
// In Customer:
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders = new ArrayList<>();
~~~

For a bidirectional one-to-one, one side owns `@JoinColumn`; the other declares `@OneToOne(mappedBy = "...")`. **Modifying only the non-owning field** without synchronizing the owning side can leave Java state and the FK written to the database out of sync. Helper methods updating both sides in memory help avoid this bug.

## 3. Why can "orphan" data appear?

A non-null FK value without a matching target record typically arises when:

- **The database lacks an FK constraint**: manually created schemas, legacy schemas, or DDL previously configured without constraints.
- **Imports/ETL or scripts load data out of order**: orders inserted before customers without appropriate constraint deferral.
- **Direct SQL deletes** when FKs are absent or disabled: deleting a customer while leaving referencing orders behind.
- **Incomplete migrations or cross-system syncs**: mis-mapped IDs, missing parent records, or changed identifiers without updating children.
- **Intentional soft references** to data in another service or database; a physical FK cannot be enforced across those boundaries.
- **Write paths bypassing the ORM**: triggers, batch SQL, integrations, or admin tools inserting data that violates entity assumptions.
- **Incomplete tenant constraints**: referencing a customer belonging to another tenant whose physical ID happens to exist, if only single-column ID checks are used.

Beyond physical broken FKs, there are **"invisible" records** caused by `@Filter`, soft-delete restrictions, tenant predicates, or authorization rules. Do not automatically null out `customer_id` merely because an ORM query cannot see the customer; distinguish **physically non-existent** from **outside the permitted access scope**.

## 4. Errors that can appear at different stages

| Stage | Example situation | Error category or symptom to examine |
| --- | --- | --- |
| `SessionFactory` startup | Wrong relationship mapping, invalid join column, missing target entity | `MappingException`/`AnnotationException` or equivalent bootstrap error |
| `persist`/`flush` of new entity | Required relationship is null or points to unsaved transient object | `PropertyValueException`, `TransientPropertyValueException`, or equivalent |
| SQL write execution | FK/NOT NULL/UNIQUE/CHECK violated in DBMS | JDBC error translated by Hibernate to `org.hibernate.exception.ConstraintViolationException`, or `PersistenceException`/framework wrapper |
| `find`/lazy initialization | FK has a value, yet target row does not exist | May hit `EntityNotFoundException` when initializing reference/proxy; depends on fetch mechanism |
| Loading relation with `@NotFound(EXCEPTION)` | FK points to non-existent target row | Per Hibernate 6.x User Guide, may hit `FetchNotFoundException` directly when loading the association |
| Loading relation with `@NotFound(IGNORE)` | FK points to non-existent target row | Hibernate presents association as `null`, potentially masking data corruption |
| Loading one-to-one relation | Multiple rows match a value expected to be unique | Hibernate may report a cardinality error or produce unpredictable results if schema lacks UNIQUE |
| Query with filter/soft delete | Target key exists but is excluded from valid results | Association cannot be resolved in context; does not mean physical FK data is broken |

**Error timing matters.** `entityManager.persist()` may only modify the persistence context. SQL `INSERT`/`UPDATE` statements may fire on `flush()` or `commit()`; with `GenerationType.IDENTITY` or certain other operations they may run earlier. Therefore, catching exceptions solely around `persist()` while leaving commit outside the handler **does not guarantee catching FK errors**.

Additionally, `jakarta.validation.ConstraintViolationException` (Bean Validation error) **differs from** `org.hibernate.exception.ConstraintViolationException` (SQL/JDBC constraint error). They have different causes and handling points despite sharing the same simple class name.

## 5. Three distinct mechanisms: DB constraints, `@ForeignKey(NO_CONSTRAINT)`, and `@NotFound`

This is the most frequently misunderstood area of single-valued associations when legacy data is dirty.

### 5.1. Physical FK: the default preference

~~~sql
create table purchase_orders (
    id bigint primary key,
    customer_id bigint not null,
    constraint fk_order_customer
        foreign key (customer_id) references customers(id)
);
~~~

With the DBMS enforcing the constraint, an `INSERT` or `UPDATE` assigning a non-existent customer ID is rejected. When deleting a customer still referenced by orders, the DBMS also applies the FK rule: by default usually blocking the delete, unless the schema specifies an appropriate `ON DELETE` behavior.

The major benefit is that **all write paths share the same invariant**, including plain JDBC, migration tools, batch jobs, and services not using Hibernate. Hibernate validation and annotations are supplementary layers; real integrity belongs to the DBMS.

### 5.2. `@ForeignKey(NO_CONSTRAINT)`: skips DDL FK only

~~~java
import jakarta.persistence.ConstraintMode;
import jakarta.persistence.ForeignKey;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.FetchType;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(
    name = "customer_id",
    foreignKey = @ForeignKey(ConstraintMode.NO_CONSTRAINT)
)
private Customer customer;
~~~

This declaration tells ORM DDL generation tools **not to generate an FK constraint** for that join column. It **does not** mean "if the customer record is not found, return null," nor does it guarantee data validity. If the application manages integrity itself and wants to keep standard lazy behavior, this is a mechanism distinct from `@NotFound`. However, omitting the FK shifts validation responsibility across all write paths onto application design and data operations.

An already existing DB FK constraint will not be dropped simply because Java source adds `NO_CONSTRAINT`; a migration is needed to alter the schema.

### 5.3. `@NotFound(EXCEPTION)`: accepts a schema without FK, but errors on broken references

~~~java
import org.hibernate.annotations.NotFound;
import org.hibernate.annotations.NotFoundAction;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
@NotFound(action = NotFoundAction.EXCEPTION)
private Customer customer;
~~~

In Hibernate 6.x, `@NotFound` is designed for relationships where the database **does not enforce a physical FK** and invalid references may exist. With `EXCEPTION` (the default value), Hibernate checks whether the target exists when loading the association; if missing, the Hibernate ORM 6.x User Guide describes a `FetchNotFoundException`.

Two consequences to consider:

1. **`@NotFound` implies no FK constraint for DDL generation purposes**.
2. **Single-valued associations annotated with `@NotFound` are treated as eager**, even when declared `fetch = LAZY`. Hibernate must check whether the target actually exists to decide between throwing or returning null.

This changes the fetch plan and can increase SQL count or result sizes when querying many records. If the primary goal is detecting data discrepancies early and clearly, `EXCEPTION` has value; yet it still does not replace DB constraints.

### 5.4. `@NotFound(IGNORE)`: represents a missing target as null

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
@NotFound(action = NotFoundAction.IGNORE)
private Customer customer;
~~~

With `purchase_orders.customer_id = 999` and no customer ID 999, Hibernate presents `order.getCustomer() == null`. This mechanism is useful as a **temporary compatibility measure** when forced to read legacy data that cannot be fixed right away.

Yet there are three serious trade-offs:

- **Loss of distinction:** Java returns null for both genuinely null FK columns and non-null FKs whose target cannot be found. Knowing the raw value requires an independent inspection path.
- **Loading cost:** a to-one relation with `@NotFound` is no longer lazy as normally requested; it can trigger extra queries or alter the fetch plan.
- **Risk of altering data:** in certain flush/update situations, a null association state can overwrite the original broken FK value, especially when static updates include the FK column. Do not treat `IGNORE` as a guaranteed read-only, completely safe mode for all write operations.

If the relationship is required by business rules, `IGNORE` does not "fix" an order missing a customer; it merely lets a read path continue and can mislead business logic. Monitoring, alerting, a data cleanup plan, and clear read/write permissions are necessary when applying it.

### 5.5. Quick decision table

| Declaration / design | Physical FK? | When target does not exist | Lazy to-one |
| --- | --- | --- | --- |
| Normal JPA mapping + DB FK | Yes, should be default | DB prevents creation on valid writes; legacy data needs cleanup before adding FK | Per mapping and Hibernate capabilities |
| JPA mapping + `NO_CONSTRAINT` | No FK generated by Hibernate DDL | Standard runtime behavior; errors may appear at dereference/proxy initialization | Not forced eager by `NO_CONSTRAINT` |
| `@NotFound(EXCEPTION)` | Implicitly skips creating FK | Errors when loading association; Hibernate 6.x describes `FetchNotFoundException` | **Eager** |
| `@NotFound(IGNORE)` | Implicitly skips creating FK | Treats association as null | **Eager** |

If the DB already enforces foreign key constraints and data adheres to them, **`@NotFound` is unnecessary**. When you want inconsistent data surfaced clearly as errors, it is usually better to clean up the data and add constraints rather than leaving ignore logic in place permanently.

## 6. Read scenarios: distinguishing a non-existent target ID from an uninitialized proxy

Suppose a standard mapping has `fetch = FetchType.LAZY` and a non-null FK pointing to a non-existent ID. A code path might look like:

~~~java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 101L);
Customer customer = order.getCustomer();

// Depending on proxy / fetching, this may trigger a query to load Customer:
String name = customer.getFullName();
~~~

You cannot assume the error will always throw at `find()`, `getCustomer()`, or `getFullName()` across all configurations. When Hibernate uses a proxy for an association, the stand-in object can exist before the target is loaded. Initializing the proxy discovers the missing target and may throw `jakarta.persistence.EntityNotFoundException` or a related Hibernate exception.

By contrast, calling:

~~~java
Customer customer = entityManager.find(Customer.class, 999L);
~~~

when no customer ID 999 exists typically returns `null` (assuming no other exceptions). Meanwhile:

~~~java
Customer reference = entityManager.getReference(Customer.class, 999L);
~~~

can return an unverified reference immediately; accessing it to load actual data may later throw `EntityNotFoundException`. `getReference()` is not a reliable "existence check" before creating a link.

Therefore, **an API returning 404 for a non-existent order** differs from **an order existing while its customer relationship is broken**. The latter is an internal integrity defect and should not be misreported to users as "customer not found" if doing so obscures data corruption.

## 7. Write scenarios: transient references, nulls, invalid FKs, and flush timing

### 7.1. Assigning an unsaved entity

~~~java
PurchaseOrder order = new PurchaseOrder();
order.setCustomer(new Customer()); // Customer lacks a valid ID / is unsaved.
entityManager.persist(order);
~~~

If the relationship lacks appropriate cascade persist and `customer` is a transient object, Hibernate can throw `TransientPropertyValueException`, `TransientObjectException`, or an equivalent error. This **differs from** the case where the foreign key already has a value whose target was deleted from the DB. Hibernate recognizes that the referenced object does not yet have an acceptable persistent state for writing an FK.

The right fix is normally loading an existing managed customer or **intentionally** persisting the new customer within the same transaction if business rules allow. Do not enable `cascade = CascadeType.ALL` just to avoid errors when an order references an independent customer: cascade persist/remove can cause unwanted entity lifecycle side effects.

### 7.2. Assigning a target by ID when the record does not exist

~~~java
Customer customerRef = entityManager.getReference(Customer.class, customerId);
order.setCustomer(customerRef);
entityManager.persist(order);
~~~

`getReference` does not necessarily check immediately whether that ID record exists. If the ID does not exist and the DB has an FK constraint, the `INSERT` is typically rejected when SQL executes. If the schema lacks an FK, an **orphan reference** may be written successfully and fail only on later reads.

If an API needs to return a friendly error when a customer does not exist, it can call `find` and check, yet **pre-checking does not replace the FK**: after `find` succeeds, another transaction can still delete the target row before this transaction writes, depending on isolation and locking. DB constraints are the final safeguard.

### 7.3. Required mapping with a null FK

~~~java
@ManyToOne(optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
~~~

If `customer` is null on write, Hibernate may detect the invalid state before sending SQL, or the DB may reject it when SQL executes depending on configuration. Both levels should therefore be designed: **input/business-case validation** and **actual NOT NULL/FK constraints**.

### 7.4. Errors may surface only at commit

~~~java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public void createOrder(SessionFactory sessionFactory, PurchaseOrder order) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            session.persist(order);
            tx.commit(); // SQL/constraint error may appear here.
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
~~~

After a Hibernate/JDBC error during flush or transaction write, **roll back and discard the current session/persistence context**. Do not keep editing entities and retrying commit on the same session assuming action queues and snapshots remain valid.

In Spring/JPA, commit may be executed by a transaction interceptor **after the `@Transactional` method returns**. A `try/catch` wrapping only `persist()` inside the service might miss DB errors occurring when the interceptor commits. Handle these at **transaction boundaries** and an appropriate exception translation layer, such as `DataIntegrityViolationException` in the Spring ecosystem, with controlled cause unwrapping.

## 8. Detecting orphan foreign keys with SQL

When data integrity is suspect, the most reliable check is **inspecting the schema and physical data**. Using the order–customer example:

~~~sql
select
    o.id as order_id,
    o.customer_id
from purchase_orders o
left join customers c on c.id = o.customer_id
where o.customer_id is not null
  and c.id is null
order by o.id;
~~~

This query lists orders with a non-null `customer_id` that have no matching customer row. An alternative formulation with `NOT EXISTS`:

~~~sql
select o.id, o.customer_id
from purchase_orders o
where o.customer_id is not null
  and not exists (
      select 1
      from customers c
      where c.id = o.customer_id
  );
~~~

The SQL above uses illustrative table/column names; adapt identifiers and tenant keys for real schemas. If data is multi-tenant, joining on `id` alone can miss logical mismatches:

~~~sql
-- Example valid only if both tables contain tenant_id.
select o.id, o.tenant_id, o.customer_id
from purchase_orders o
left join customers c
       on c.id = o.customer_id
      and c.tenant_id = o.tenant_id
where o.customer_id is not null
  and c.id is null;
~~~

Here a row might point to an existing customer ID belonging to a different tenant. A single-column FK on `customer_id` will not catch that bug; consider composite unique/foreign keys or tenant enforcement in DB/app depending on your model.

### 8.1. Checking nulls in required relationships

~~~sql
select id
from purchase_orders
where customer_id is null;
~~~

If business rules require all orders to have a customer, this list must be remediated before applying `NOT NULL`. Null columns and broken FKs are two distinct remediation groups: null rows may need a customer attached, while broken references require identifying the original valid ID or clearing the link per business rules.

### 8.2. Checking duplicate one-to-one relationships

Suppose `user_profiles.user_id` is meant to be unique:

~~~sql
select user_id, count(*) as duplicate_count
from user_profiles
where user_id is not null
group by user_id
having count(*) > 1;
~~~

If the query returns rows, the schema is not enforcing the intended one-to-one uniqueness. Do not add `UNIQUE` before resolving duplicates, and do not arbitrarily pick one profile to keep without business/audit rules.

### 8.3. Distinguishing broken FKs from soft deletes and filters

If the customers table has a `deleted_at` column, Hibernate excluding soft-deleted rows from associations **does not mean** the physical anti-join SQL above will flag them as broken FKs. Check both scopes simultaneously:

- **Physical integrity:** does the customer row still exist by PK/FK?
- **Logical integrity:** does the customer belong to the current tenant, remain active, and qualify to be referenced under business rules?

These two questions can yield different answers. Do not rely solely on `order.getCustomer() == null` to decide whether to run a data repair script.

## 9. Fixing bad data: choose the right semantics

Once you have a list of orphan FKs, no single repair script fits every case. Common strategies include:

| Situation | Strategy | Conditions to verify |
| --- | --- | --- |
| Order must have a customer; wrong ID from import | Restore/reconcile the right customer and update `customer_id` | Reliable ID mapping basis; avoid attaching the wrong customer and leaking data |
| Relationship is genuinely optional | Set FK to null on records lacking a target, with audit logging | App understands null semantics; no required audit trail lost |
| Parent record deleted by mistake | Restore parent record from a trusted source | Consistent with history, constraints, and legal/retention rules |
| Child record no longer valid | Controlled delete or archive | Permitted by business rules; all dependent relations handled |
| Data from an external system | Convert hard FK to an external identifier and reconciliation mechanism | Truly an external system reference, not a same-DB association |
| Soft-deleted parent | Apply visibility/retention rules rather than deleting physical FK arbitrarily | Business assessment of hidden parents |
| Duplicate one-to-one rows | Deduplicate, merge, or intentionally migrate to a 1-n model | Clear criteria for choosing canonical record and preserving history |

Example fix **only when** the relationship is permitted to be null and approved by the business:

~~~sql
-- Fairly portable SQL illustration; inspect affected row count first.
update purchase_orders o
set customer_id = null
where o.customer_id is not null
  and not exists (
      select 1
      from customers c
      where c.id = o.customer_id
  );
~~~

This statement can break business invariants if orders must have a customer. In real deployments, scope the impact, record modified rows, run inside a transaction with a rollback/recovery plan, and lock/coordinate writers to prevent new inconsistencies while repairing.

When using `@NotFound(IGNORE)`, broken records may still appear as null in the object graph. Running repairs through the ORM without distinguishing raw FK values is **risky**; physical SQL inventory queries are far more reliable for reconciliation.

## 10. Reintroducing constraints after fixing data

When business rules allow physical FKs, a sustainable process usually follows:

1. **Measure** counts of nulls, orphan FKs, and one-to-one duplicates.
2. **Classify** by ingestion source, tenant, creation date, and delete/soft-delete rules.
3. **Fix the broken writers**: batch imports, migrations, mappers, relationship-update code, external integrations.
4. **Clean up existing data** with audited scripts tested first on a staging copy.
5. **Add or validate constraints** in the DB: FK, NOT NULL, UNIQUE matching cardinality and business rules.
6. **Monitor** to catch regressions immediately if new write paths appear.

For large tables, adding an FK may lock or scan the table depending on the DBMS. PostgreSQL provides an option to add a constraint without validating all pre-existing rows right away:

~~~sql
-- PostgreSQL-specific: verify version, locks, and migration plan.
alter table purchase_orders
add constraint fk_order_customer
foreign key (customer_id) references customers(id)
not valid;

-- After existing data is repaired:
alter table purchase_orders
validate constraint fk_order_customer;
~~~

In PostgreSQL, a `NOT VALID` FK constraint still enforces checks on subsequent writes, while pre-existing data is verified when `VALIDATE CONSTRAINT` runs. This **is not portable SQL**; other DBMSs have different online migration strategies, lock levels, and syntax. Never treat `NOT VALID` as a way to skip repairing old data indefinitely.

For one-to-one relationships, resolve duplicates before adding `UNIQUE(user_id)`. For required relationships, add `NOT NULL` after clearing all null values; exact behavior and DDL syntax depend on the DBMS.

## 11. Designing application error handling for users and operations

An API typically needs to separate three error classes:

1. **Invalid input / business semantics:** the user submits a non-existent or unauthorized customer ID; the application service returns a deterministic response such as 400/404/422 per the API contract.
2. **Concurrent operation conflict:** the customer was just deleted/updated, and the write hits an FK/lock/version violation; return an appropriate response, sometimes 409 Conflict if client-resolvable.
3. **Stored data inconsistency:** the DB contains an order with a dangling FK or duplicate one-to-one; this is normally a server-side integrity defect requiring logging, alerting, and data remediation—not disguised as normal request input error.

~~~mermaid
flowchart TD
    A[Request to attach Customer to Order] --> B[Validate ID and access permissions]
    B --> C{Customer valid per business rules?}
    C -- No --> D[Return input / not-found error per API]
    C -- Yes --> E[Run transaction and write FK]
    E --> F{DB accepts commit?}
    F -- Yes --> G[Return result]
    F -- No --> H[Rollback, classify constraint/concurrency]
    H --> I[Structured log and safe response]
~~~

### 11.1. Example service returning a DTO with clear data boundaries

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {
    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public OrderView getOrder(long orderId) {
        PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new OrderNotFoundException(orderId);
        }

        Customer customer = order.getCustomer();

        if (customer == null) {
            // Only reached if business requires customer and e.g. @NotFound(IGNORE) or null FK occurs.
            throw new IllegalStateException(
                    "Order has no valid customer: " + orderId
            );
        }

        return new OrderView(orderId, customer.getId());
    }
}

public record OrderView(Long orderId, Long customerId) {}
~~~

`OrderNotFoundException` is a hypothetical business exception. This code illustrates that **an order not existing** and **an order existing without a valid customer** are two distinct situations. With a broken FK and a standard lazy mapping, Hibernate may throw an exception **before** reaching the `customer == null` check; therefore, handlers at service/transaction boundaries must also classify ORM exceptions.

When using `@NotFound(IGNORE)`, `customer == null` can cover cases where `customer_id` is non-null yet the target vanished. The service lacks sufficient info from that field alone to distinguish "no customer" from "broken reference." Auditing requires a raw FK inspection source or an appropriate query.

### 11.2. Do not turn every integrity error into "not found"

In Spring applications, the framework can translate write constraint failures into `DataIntegrityViolationException`; in plain JPA, you may see `PersistenceException` wrapping Hibernate/JDBC causes. Translation depends on integration, version, and where the transaction ends.

Classification should rely on the **constraint name**, SQLState/vendor error code, or verifiable cause type; do not match full exception message strings as a stable contract. A `ConstraintViolationException` can also stem from UNIQUE, NOT NULL, or CHECK constraints, not solely FKs. Never expose raw SQL, sensitive table names, or internal data to clients.

When logging for investigation, record business correlation ID, operation type, entity ID, constraint name/SQLState if permitted, transaction outcome, and affected record count. Avoid logging personal data or full payloads.

### 11.3. Choosing a sensible retry policy

- **Invalid FK due to non-existent customer ID:** retrying the exact same request will not fix the data; fix input or sync the parent record.
- **Optimistic locking conflict / transient deadlock:** can retry in a new unit of work under a bounded retry policy for idempotent operations.
- **Already corrupted data integrity in DB:** retrying only repeats the error; alert, quarantine the job, or repair data.
- **Reference to an unsynchronized external system:** use eventual consistency/reconciliation mechanisms and bounded business-time retries instead of forcing an unenforceable hard FK.

After a transaction error, roll back and open a **fresh** transaction/session before retrying. Never retry on a persistence context that failed during flush.

## 12. Deleting the parent entity: `cascade`, `orphanRemoval`, and `ON DELETE`

A common FK error occurs when deleting a customer who still has many orders:

~~~sql
delete from customers where id = 10;
~~~

If `purchase_orders` has an FK `customer_id` referencing `customers.id` with no cascading delete rule, the DB will reject it. Do not assume Hibernate will automatically delete all references simply because `@ManyToOne` is mapped.

Distinguish:

| Mechanism | Who coordinates | Practical meaning |
| --- | --- | --- |
| `CascadeType.REMOVE` | JPA/Hibernate | Propagates entity deletion along the mapped association direction; requires reviewing ownership and object lifecycles. |
| `orphanRemoval = true` | JPA/Hibernate on supported associations | Deletes child entities detached from an owning relationship with matching semantics; **not** a general fix for broken FKs. |
| FK `ON DELETE RESTRICT/NO ACTION` | DBMS | Blocks parent deletion while referencing children remain (per constraint check timing). |
| FK `ON DELETE CASCADE` | DBMS | When parent is deleted, DB automatically deletes matching children per actual schema. |
| FK `ON DELETE SET NULL` | DBMS | When parent is deleted, DB sets child FK to null; only valid if column/relationship is nullable. |
| Soft delete | Application/mapping | Keeps physical rows, changes visibility state. FK may remain physically valid while association is filtered. |

`CascadeType.REMOVE` on a `@ManyToOne` pointing to a shared entity like `Customer` is usually **dangerous**: deleting one order must never accidentally delete a customer referenced by other orders. When a child's lifecycle depends on the parent in a one-to-one relationship, cascade/orphan removal may fit better, though it still needs deliberate design.

If the DB uses `ON DELETE CASCADE` while Hibernate still holds affected entities in the persistence context, understand synchronization scope and stale-state risks. Depending on mapping and operations, do not assume every managed object updates immediately after a DB-executed cascade delete.

## 13. One-to-one relationships have specific failure modes

### 13.1. Missing UNIQUE

`@OneToOne` expresses that each owner has at most one target. If the FK is stored on the child table without a unique constraint, two child rows can point to the same owner. An inverse one-to-one query can find multiple targets for the same ID and Hibernate may throw an exception on load. Editing Java mappings while ignoring duplicate data will not fix the problem.

### 13.2. Inverse side does not know whether the association is null or populated

In a bidirectional one-to-one where the FK resides in the child table, when loading only the parent table, Hibernate may need an extra query to determine whether a target exists. `fetch = LAZY` on the inverse side is not always honored as expected without suitable bytecode enhancement/configuration. If child rows are missing or duplicated, loading behavior becomes even more sensitive. Do not treat "switch everything to LAZY" as a remedy for inconsistent data.

### 13.3. `@MapsId` and integrity

With a shared primary key one-to-one, the child's ID simultaneously references the parent. If the child exists without a parent, that is a broken FK. If the parent exists while the child has not been created yet, that by itself **does not necessarily** violate the child table's FK; it may simply reflect a missing optional component under business rules. A unidirectional DB constraint does not guarantee "every parent must have exactly one child"; that requirement may need simultaneous creation workflows, business checks, or appropriate schema structure.

## 14. Concurrency, isolation, and multi-tenant constraints

Even if the application calls `find(Customer.class, id)` before writing an order, a race condition can still occur:

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as Database
    A->>DB: SELECT customer id=10 (row exists)
    B->>DB: DELETE customer id=10
    B->>DB: COMMIT
    A->>DB: INSERT order customer_id=10
    DB-->>A: FK violation if constraint is enforced
~~~

Without a DB FK, transaction A could write an orphan FK. This illustrates why application-level checks are necessary for business error messages, yet cannot replace constraints. Isolation levels and locking strategies can change operation ordering and feasibility; concrete plans should be based on the DBMS.

In single-schema multi-tenant systems, `customer_id` alone may not suffice to ensure the customer belongs to the same tenant. Example:

~~~sql
-- Illustrative model: each customer has a unique (tenant_id, id).
alter table customers
add constraint uq_customers_tenant_id_id unique (tenant_id, id);

alter table purchase_orders
add constraint fk_order_customer_same_tenant
foreign key (tenant_id, customer_id)
references customers (tenant_id, id);
~~~

This composite foreign key is only valid if columns, nullability, and unique/primary keys are compatibly designed. Evaluate composite FK null semantics and tenant policies across all tables. If data is protected via row-level security, filters, or `@TenantId`, determine how physical integrity is enforced as well. **Filters showing fewer rows do not mean physical FKs apply the same filter conditions.**

## 15. Designing by scenario: which solution to choose?

### Scenario A — An order must always have a customer

**Choose:** `@ManyToOne(optional=false)`, `@JoinColumn(nullable=false)`, `NOT NULL` column, and DB FK constraint. The application service checks ID and access rights first; the DB is the final safeguard. Do not use `@NotFound(IGNORE)` to hide errors, because an order without a valid customer violates a core business invariant.

### Scenario B — Legacy system with thousands of orphan FKs that must remain readable

**Choose a phased approach:** run anti-join inventories, fix broken write paths, classify data, and migrate in stages. During transition, `@NotFound(EXCEPTION)` is useful if you want errors surfaced early; use `@NotFound(IGNORE)` only if the application can safely validate null associations and has a separate broken-FK audit mechanism. Monitor how much data is masked and the eager-fetch cost, then remove the temporary workaround once the DB can be constrained.

### Scenario C — Profile is genuinely optional

**Choose:** a one-to-one with matching uniqueness, without creating a profile until the user completes onboarding. A user without a profile is a valid state, distinct from a profile having an FK to a non-existent user. If the profile uses a shared primary key stored in the child table, a user lacking a child does not violate the child → user FK.

### Scenario D — Service A stores IDs of resources owned by Service B

**Choose:** treat it as an **external reference** rather than forcing `@ManyToOne` onto an entity outside the same database/transaction. Use immutable identifiers, confirmation states, retries/reconciliation, and eventual consistency rules; physical FKs cannot normally span database/service boundaries. Do not abuse `@NotFound(IGNORE)` to turn an unreliable integration contract into a pseudo ORM relationship.

### Scenario E — Deleting a user while preserving order history

**Choose:** define archiving, anonymization, or soft-delete policies. Avoid hard-deleting parents that leave orders dangling if traceability is required. Set the FK to RESTRICT and have the application handle inactive user states. Never put `CascadeType.REMOVE` from order to user.

## 16. Principles to prevent recurring errors

1. **Clearly define whether an association is required or optional.** Null can be valid; an FK pointing to a non-existent target is a different state.
2. **Enforce constraints in the DB whenever possible.** FK, NOT NULL, and UNIQUE protect write paths outside Hibernate too.
3. **Do not confuse DDL annotations with the real schema.** `@JoinColumn(nullable=false)` and `@ForeignKey` do not alter already deployed tables on their own.
4. **Use `@NotFound` intentionally.** `IGNORE` masks broken FKs as null; both `IGNORE` and `EXCEPTION` make to-one associations eager and implicitly omit FK creation in Hibernate DDL.
5. **Distinguish when errors fire.** Errors can surface during hydration/proxy initialization, flush, commit, or when the DB blocks a DELETE.
6. **After SQL/flush errors, roll back the transaction and discard the session.** Retry in a new transaction if the error is retryable.
7. **Do not enable delete cascades blindly.** Parent/child lifecycles and ON DELETE rules must reflect business semantics.
8. **Distinguish physical broken FKs from targets hidden by filters/soft-delete/tenancy.** Repair data only after confirming the true cause.
9. **Audit and migrate before adding constraints.** Existing data must be restored/deduplicated per rules before validating constraints.
10. **Log and monitor at transaction boundaries.** Use constraint names, SQLState/causes, correlation IDs, and broken-record metrics; never treat integrity errors as ordinary input errors.

## 17. References

- [Hibernate ORM 6.6 User Guide – Associations / `@NotFound`](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): describes `NotFoundAction.EXCEPTION`, `IGNORE`, eager fetch implications, and relationships without physical foreign keys.
- [Hibernate ORM 6.6 `PropertyValueException` Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/PropertyValueException.html): invalid null properties and references to unsaved transient entities.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): select the user guide and migration guide matching your version.
- [Jakarta Persistence API](https://jakarta.ee/specifications/persistence/): standard specification for `@ManyToOne`, `@OneToOne`, `@JoinColumn`, `@ForeignKey`, `EntityManager`, `EntityNotFoundException`, and transaction behavior.

For single-valued associations, the most important question is **"Does the DB truly guarantee that the referenced record exists and that there is the right number of target records per business rules?"** Hibernate mappings describe relationships and govern entity loading; DB constraints protect data; application logic determines business responses; migration and audit tools clean up historical drift. Keeping those four roles clear helps you safely handle already broken FKs while preventing new ones from arising.
