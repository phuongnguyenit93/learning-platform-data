# Handling EntityNotFoundException When a Reference Is No Longer Valid

In JPA, having a Java reference to another entity **does not necessarily mean the referenced record exists in the database at the time of access**. When using `EntityManager.getReference()` or a lazy relationship, the provider can create a **reference/proxy** before needing to query the full state. If the application later needs to load the entity and the corresponding row does not exist, JPA can throw **`jakarta.persistence.EntityNotFoundException`**.

A typical scenario:

```java
Customer customer = em.getReference(Customer.class, 404L);

// At this point, a provider may not have run SELECT for the customer yet.
String name = customer.getName();

// If Customer #404 does not exist, loading state may throw
// EntityNotFoundException.
```

The first thing to understand is: **`getReference()` is not a reliable existence check**, and a valid Java proxy does not guarantee the database foreign key/row is still valid.

This article **"Handling EntityNotFoundException When a Reference Is No Longer Valid"** belongs to the **Errors and Recovery** chapter of the **Data Persistence Relational Access ORM JPA** topic. It covers identifying exception sources, distinguishing similar errors, managing transactions after failure, translating errors into appropriate business responses, fixing orphaned data and preventing them with foreign keys, along with practical integration tests.

Examples use Java 17+, Jakarta Persistence 3.x (`jakarta.persistence`), relational SQL, and JUnit 5; Spring Data JPA/Hibernate examples are labeled separately. For legacy JPA 2.x, the corresponding package is `javax.persistence`. Details of emitted SQL, proxy initialization timing, and framework exception wrapping depend on the JPA provider/transaction manager, so the article clearly distinguishes the **JPA contract** from **implementation behavior**.

---

## 1. Nature of EntityNotFoundException

`EntityNotFoundException` is a `PersistenceException` subtype used when JPA needs to access an entity/reference and cannot find the corresponding persistent entity under the expected conditions.

Example:

```java
import jakarta.persistence.EntityNotFoundException;
```

Common observable sequence:

1. `getReference(Customer.class, id)` is called with an ID that has no row.
2. JPA returns a reference that defers querying data, or detects the missing row right at the call.
3. The application accesses a property requiring the Customer's state to be loaded.
4. The provider cannot load that Customer row.
5. `EntityNotFoundException` is thrown.

Another source is a `@ManyToOne(fetch = FetchType.LAZY)` association holding a foreign key that points to a row no longer existing, especially when the schema lacks a real foreign key or already contains orphaned data.

**The exception does not mean every read that fails to find an entity must throw an error.** `EntityManager.find()` with a non-existent ID normally returns `null`, whereas `getReference()` carries a different contract.

### Key Terms to Remember

- **Reference:** represents an entity identity whose state may not yet be loaded.
- **Proxy/lazy initialization:** an implementation mechanism that defers DB queries.
- **Dangling reference:** a reference key pointing to a non-existent or unresolvable entity.
- **Database foreign key:** a constraint capable of preventing dangling references from being committed.
- **Transaction failure:** after a persistence error, the transaction may be marked rollback-only; do not continue the unit of work as if nothing happened.

## 2. Distinguishing `find()` and `getReference()`

| Characteristic | `EntityManager.find(Entity.class, id)` | `EntityManager.getReference(Entity.class, id)` |
| --- | --- | --- |
| Primary intent | Find entity by ID | Obtain a reference representing the identity |
| If row does not exist | Normally returns `null` | May throw `EntityNotFoundException` on call or when state is accessed |
| Can avoid immediate state load? | May leverage L1/L2, though intent is finding the entity | Yes, designed to allow deferred loading |
| Can be used as existence check? | More suitable in a fresh context, though races still apply | **No** |
| Can result be a proxy? | Possible depending on provider/mapping | Usually returns a lazy reference/proxy |
| Prevents another transaction from deleting the row later? | No | No |
| Checks authorization or tenant automatically? | No | No |
| Replaces an FK constraint automatically? | No | No |

Example:

```java
Customer found = em.find(Customer.class, 404L);

if (found == null) {
    throw new CustomerNotFoundException(404L);
}
```

Compared to:

```java
Customer reference = em.getReference(
    Customer.class,
    404L
);

// Do not treat the line above as proof that
// Customer #404 currently exists in the DB.
```

If business logic needs to confirm that the Customer exists, is active, and belongs to the right tenant, **find, validate, and apply business rules explicitly** rather than grabbing a proxy and hoping the provider validates it for you.

## 3. Why Does JPA Provide `getReference()`?

There are cases where the application only needs **entity identity** to set an association, without needing the full state of the related entity.

Example creating a PurchaseOrder belonging to a Customer:

```java
PurchaseOrder order = new PurchaseOrder();

Customer customer = em.getReference(
    Customer.class,
    customerId
);

order.setCustomer(customer);
em.persist(order);
```

A provider can use `customerId` to populate the foreign key without running a full SELECT on Customer. This can save a query when the ID is already verified from a trusted source and business logic does not need to read Customer.

However, that optimization involves trade-offs:

- `getReference()` may not have verified that Customer exists.
- Without a real FK, an order could persist an orphaned reference ID.
- With an FK, the DB may reject the INSERT at `flush()` or `commit()`.
- If the reference is only read after Customer was deleted, `EntityNotFoundException` can occur.
- If business logic needs `Customer.active` state, reference-by-ID is insufficient to check it.

**`getReference()` is a tool for working with identity, not an input validation API.**

## 4. A Running Entity Model

We use `Customer` and `PurchaseOrder`:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 160)
    private String displayName;

    @Column(nullable = false)
    private boolean active;

    protected Customer() {}

    public Customer(Long id, String displayName) {
        this.id = id;
        this.displayName = displayName;
        this.active = true;
    }

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
    public boolean isActive() { return active; }

    public void deactivate() {
        active = false;
    }
}
```

PurchaseOrder:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        nullable = false
    )
    private Customer customer;

    @Column(nullable = false)
    private String description;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            Long id,
            Customer customer,
            String description) {
        this.id = id;
        this.customer = customer;
        this.description = description;
    }

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public String getDescription() { return description; }
}
```

Conceptual DDL:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    version BIGINT,
    display_name VARCHAR(160) NOT NULL,
    active BOOLEAN NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    version BIGINT,
    customer_id BIGINT NOT NULL,
    description VARCHAR(250) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);
```

DDL may vary by DB dialect and ID/version strategy. This model illustrates error behavior, not a migration to apply verbatim on every database.

### Notable Points

- `@ManyToOne(fetch = LAZY)` allows deferring loading of Customer.
- `optional = false` and `nullable = false` describe a required relationship in the mapping.
- **An actually deployed SQL `FOREIGN KEY` constraint** is what protects references when writers use native SQL/JDBC.
- `@Version` handles optimistic concurrency per entity, not Customer existence checks.
- An inactive Customer is still an entity that **exists**; `EntityNotFoundException` is not the business error "customer is inactive."

---

## 5. Timeline: Reference Created Before the Error Appears

Example with a provider supporting lazy proxies:

```text
Transaction A
   │
   ├─ em.getReference(Customer, 404)
   │       │
   │       └─ proxy/reference with identity 404
   │          (may not SELECT yet)
   │
   ├─ order.setCustomer(reference)
   │
   ├─ em.persist(order)
   │
   ├─ another step needs customer.getDisplayName()
   │       │
   │       └─ SELECT Customer WHERE id=404
   │                       │
   │                       └─ No row
   │
   └─ EntityNotFoundException
```

An implementation may throw `EntityNotFoundException` **right at `getReference()`** if it chooses eager row verification. Therefore, tests and handlers should not assume the exception always surfaces specifically at the getter.

An implementation may also hold the reference and instead trigger a **database FK error** when the order is inserted, before anyone calls `customer.getDisplayName()`. Those two failures reflect two different checks.

## 6. Does `getId()` Initialize the Proxy?

Many providers, particularly Hibernate with certain proxy modes, can return the identifier from a reference without querying the full entity:

```java
Customer reference = em.getReference(
    Customer.class, 404L
);

Long id = reference.getId();
```

However, **do not rely on reading the ID as proof of existence or as a portable row-loading trigger**. How proxies define getters, bytecode enhancement, access types, and provider behavior can vary.

If you want to test whether a reference actually resolves, execute an operation whose contract loads the corresponding state in the real environment; if the goal is existence checking, use a lookup with explicit business checks.

An API also should not return an entity proxy and rely on the JSON serializer to pick the right moment to verify existence.

## 7. How Does a Broken FK Manifest?

Suppose a legacy schema lacks a foreign key:

```text
customers:
  id=10, display_name="Lan"

purchase_orders:
  id=500, customer_id=99

customers id=99: DOES NOT EXIST
```

When loading PurchaseOrder #500:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    500L
);

Customer customer = order.getCustomer();
```

Depending on the provider and mapping, `getCustomer()` may return a lazy reference for ID 99. When accessed:

```java
String name = customer.getDisplayName();
```

JPA must try to load state for Customer #99. Because no row exists, `EntityNotFoundException` (or a translated provider-specific exception) can occur.

**Order #500 still exists.** If an API is executing GET order and the error happens while loading Customer, returning "order not found" is semantically wrong. This is usually a **referential data integrity error** that needs monitoring and source remediation.

## 8. Why Can Orphaned Data Exist?

Common causes:

1. Production schema never created a real FK, even though Java has `@ManyToOne`.
2. The FK was disabled during a data import phase.
3. Legacy data predated adding the constraint.
4. Batch JDBC/native SQL wrote an invalid `customer_id`.
5. Customer was deleted by an external script while the constraint was inactive.
6. Another system writes directly to the database.
7. Data was migrated or synced incompletely across databases.
8. Reading from a lagging replica, or a consistency window prevents seeing the related row yet.
9. Provider/cache/persistence context holds an old reference while database state changed.
10. Mapping points to the wrong schema/table/tenant, or identifiers mismatch.
11. Soft-delete filters leave the physical row present yet unresolvable via the active query/provider path.
12. Application logic abuses `getReference()` to assign relationships from client-supplied IDs without validation policy.

Not every cause produces the exact same exception class. Some cases will throw a DB FK violation, `OptimisticLockException`, `LazyInitializationException`, or tenant access error instead of `EntityNotFoundException`.

Do not conclude "the database has orphans" based solely on the exception class; investigate entity identity, SQL, transactions, and mappings.

## 9. Finding Orphaned Data with SQL

With the two example tables:

```sql
SELECT
    o.id AS order_id,
    o.customer_id
FROM purchase_orders o
LEFT JOIN customers c
    ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

This SQL returns PurchaseOrders that have a `customer_id` without a matching Customer ID.

This is a **data-quality query**, not an auto-fix mechanism. When rows are detected:

- Determine whether they were created by a specific import/job.
- Check whether a migration is missing a constraint.
- Verify whether data was legitimately deleted per policy.
- Check replicated/partitioned/tenant databases in the right context.
- Decide whether to restore Customer, reassign Order, or remediate per business decision.
- After cleanup, add the FK and monitor integrity.

**Do not blindly overwrite `customer_id` with an arbitrary Customer ID just to make the exception disappear.** Linking the wrong Customer corrupts transaction records and violates privacy.

## 10. Does `optional = false` Prevent Orphans?

Annotation:

```java
@ManyToOne(
    fetch = FetchType.LAZY,
    optional = false
)
private Customer customer;
```

expresses a required association at the mapping level.

It does not prove the production database actually has an FK created. Adding:

```java
@JoinColumn(
    name = "customer_id",
    nullable = false
)
```

can assist DDL generation/mapping, yet **the running schema is the source of truth**.

Comparison:

| Mechanism | What it protects |
| --- | --- |
| `optional = false` | Intent that the relationship cannot be null in object mapping |
| `@JoinColumn(nullable = false)` | Column nullability metadata, assists DDL generation |
| `@NotNull` on property | Bean Validation when enabled |
| SQL `customer_id NOT NULL` | Column cannot store SQL NULL |
| SQL `FOREIGN KEY(customer_id) REFERENCES customers(id)` | ID points to an existing parent per DB constraint semantics |

A `customer_id NOT NULL` column can still hold 99 when `customers` has no 99 **if the FK is missing**. NOT NULL and FOREIGN KEY are not interchangeable.

## 11. Foreign Keys Are the Most Important Guardrail

With the constraint:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(id);
```

the database can reject INSERT/UPDATE of an order pointing to a non-existent Customer, and control parent DELETE when referencing rows exist per the referential action.

Benefits:

- Protects even non-JPA writers.
- Prevents orphans from invalid ID assignment.
- Prevents deleting parents in a way that breaks integrity when an appropriate `ON DELETE` action is set.
- Surfaces the error at write time rather than waiting for lazy navigation on another request.
- Establishes a clear data contract for imports/migrations.

### Boundaries of an FK

A foreign key **does not** replace:

- Checking whether Customer is active.
- Authorization/tenant scoping.
- Business rules forbidding placing Orders for a suspended Customer.
- Soft-delete policies.
- Transaction isolation/locking for complex rules.
- Handling stale reads from lagging replicas.
- Archiving or GDPR deletion policies.

An FK answers "is the referenced ID valid under database constraints?", not every business question.

## 12. Why Can a Valid FK Produce a Different Error Than EntityNotFoundException?

Suppose:

```java
Customer ghost = em.getReference(
    Customer.class, 404L
);

PurchaseOrder order = new PurchaseOrder(
    700L,
    ghost,
    "New order"
);

em.persist(order);
em.flush();
```

If the application **has not read `ghost`'s state**, the provider may simply use ID 404 for `customer_id`. When inserting the order, the database sees the FK points to a missing row and rejects it.

The outcome may be a `PersistenceException` whose cause is an SQL FK constraint violation, not `EntityNotFoundException`.

Thus:

- **Error when dereferencing:** often manifests as `EntityNotFoundException`.
- **Error when saving a foreign key to a missing ID:** often manifests as a database integrity/foreign-key violation.
- **Error when parent is deleted in another transaction:** may manifest as a lock/constraint/concurrency exception depending on schedule.

Do not catch only `EntityNotFoundException` and assume every "Customer does not exist" case is covered.

---

## 13. Distinguishing `EntityNotFoundException` from Similar Errors

| Error/mechanism | Typical scenario | Handling direction |
| --- | --- | --- |
| `EntityNotFoundException` | Reference/proxy cannot resolve entity | Identify ID, reference source, roll back, check integrity |
| `EntityManager.find(...) == null` | ID lookup finds no row | Translate to domain NotFound/404 if appropriate |
| `NoResultException` | `getSingleResult()` finds no row | Handle empty query result per API contract |
| `NonUniqueResultException` | `getSingleResult()` finds multiple results | Fix query / unique business invariant |
| `OptimisticLockException` | Stale version/state on write | Roll back, reload, handle conflict / controlled retry |
| `TransactionRequiredException` | Active transaction needed but absent | Fix transaction boundary |
| `LazyInitializationException` (Hibernate) | Lazy proxy accessed outside valid Session/context | Fix fetch/DTO/service boundary; do not assume row is gone |
| SQL FK violation | INSERT/UPDATE/DELETE violates referential constraint | Identify constraint, fix write path/data |
| `EntityExistsException` | Persisting an identity that already exists in context/DB | Handle duplicate identity/unique conflict |
| Access denied / tenant mismatch | Caller not allowed to view entity | Authorization/tenant mapping; do not treat as orphan by default |

**An exception name is a signal, not the full diagnosis.** Inspect when it occurred and the actual database data.

## 14. `NoResultException` Is Not the Same as `EntityNotFoundException`

A query:

```java
Customer customer = em.createQuery(
    "SELECT c FROM Customer c WHERE c.id = :id",
    Customer.class
).setParameter("id", customerId)
 .getSingleResult();
```

If there is no result, depending on the JPA API/version it may throw:

```java
jakarta.persistence.NoResultException
```

That differs from holding a reference and **failing to resolve the persistent entity**.

One way to avoid exceptions for lookups:

```java
Customer customer = em.find(
    Customer.class,
    customerId
);

if (customer == null) {
    throw new CustomerNotFoundException(customerId);
}
```

Or Spring Data:

```java
Customer customer = repository.findById(customerId)
    .orElseThrow(
        () -> new CustomerNotFoundException(customerId)
    );
```

This clarifies business intent: the caller looked up the Customer ID and did not find it. Transactions/locking/constraints are still needed if the Customer could be deleted after the check.

## 15. `LazyInitializationException` Does Not Mean the Row Is Lost

With Hibernate:

```java
PurchaseOrder order = service.loadOrder(id);

// Transaction/Session is already closed.
String name = order.getCustomer().getDisplayName();
```

If the lazy association is uninitialized and no valid Session remains, it may throw:

```java
org.hibernate.LazyInitializationException
```

Here the database **may still contain a valid Customer**; the application simply tried to access lazy state outside the persistence context lifecycle.

Conversely, if the session is open and JPA tries to load the Customer while the row is missing, `EntityNotFoundException` can occur.

Fixes for closed-Session errors:

- Load required data within the service transaction.
- Use DTO projections.
- Use fetch joins or `EntityGraph` per use case.
- Do not return entity graphs containing lazy proxies to an API serializer.
- Do not merely turn on Open Session in View to hide an unclear fetch plan.

**Do not blindly edit data or add FKs when the real error is `LazyInitializationException`.**

## 16. `EntityNotFoundException` and Soft Delete

Suppose Customer is not physically deleted, but has:

```java
private boolean deleted;
```

A system applies a filter "read only non-soft-deleted customers." When an Order points to a soft-deleted Customer:

- The Customer row may **still exist physically**.
- Filter/provider-specific SQL restrictions can prevent the association from resolving along certain loading paths.
- Behavior may be null, an exception, an uninitializable proxy, or provider-specific; check the actual mapping.
- Do not automatically equate "cannot resolve" with "row physically deleted."

### Policies Should Be Explicit

Choose one approach matching business needs:

1. Keep the association to inactive/soft-deleted Customers to preserve order history, while restricting sensitive data display per policy.
2. Store a snapshot of required customer details directly on the Order (per retention policy).
3. Separate the active filter from authorized historical resolution paths.
4. Use a dedicated archived reference object with clear semantics.
5. Do not delete relational data still required by the business.

Do not use `@NotFound(IGNORE)` as a blanket fix for every soft-delete issue.

## 17. What Is Hibernate's `@NotFound(IGNORE)`?

Hibernate has an extension:

```java
@org.hibernate.annotations.NotFound(
    action = org.hibernate.annotations.NotFoundAction.IGNORE
)
```

In certain mappings, this instructs Hibernate to treat an association whose FK references a missing row as having no association instead of throwing, **with provider-specific semantics**.

Considerations:

- Not part of standard Jakarta Persistence.
- Can make a relation "appear null" even though the FK column is not null.
- Hides orphaned data and leads to incomplete reports.
- Some mappings can affect lazy fetching/initialization, leading to unexpected eager queries.
- Does not fix database integrity.
- Can cause business logic to confuse "no Customer assigned" with "Customer vanished."
- Behavior varies across Hibernate versions, mappings, and constraints.

Use it only when **an explicit decision exists for legacy data that cannot be fixed immediately**, backed by tests and observability, while still planning to eliminate the source of orphans.

## 18. Avoid Confusing "Null Association" with "Dangling Association"

Three distinct states:

```text
A) order.customer_id = NULL
   → No association allowed by schema/mapping.

B) order.customer_id = 20
   customers.id=20 exists
   → Valid association.

C) order.customer_id = 99
   customers.id=99 does not exist
   → Dangling/invalid reference.
```

If the application turns case C into `null`, it can:

- Trick users into thinking the order has no customer.
- Corrupt "guest order count" reporting logic.
- Mask a faulty import job.
- Hide the cause of missing data from audits.
- Make adding an FK later harder.

**An association permitted to have no value** and **an association with broken referential integrity** should be handled and recorded differently.

## 19. When Should You Use `find()` Instead of `getReference()`?

Choose `find()` when:

- The ID comes from an untrusted client/request.
- You need to deliberately return 404 if Customer does not exist.
- You need to inspect `active` or business policies.
- You need to read Customer attributes.
- You need to apply tenant/authorization filters in the query.
- You need to raise a domain error before creating the Order.
- You want to avoid passing unverified proxies across multiple layers.
- When no row exists, logic must stop **immediately before** subsequent steps.

Example:

```java
public PurchaseOrder createOrder(
        EntityManager em,
        Long orderId,
        Long customerId,
        String description) {

    Customer customer = em.find(
        Customer.class,
        customerId
    );

    if (customer == null) {
        throw new CustomerNotFoundException(customerId);
    }

    if (!customer.isActive()) {
        throw new CustomerInactiveException(customerId);
    }

    PurchaseOrder order = new PurchaseOrder(
        orderId,
        customer,
        description
    );

    em.persist(order);

    return order;
}
```

This method assumes the caller established the transaction and proper permission/tenant context. It does not by itself eliminate a deletion race after the `find` step; DB foreign keys and transaction policies remain necessary.

## 20. When Is `getReference()` a Reasonable Choice?

It can be used when:

- The ID has already been verified in a trusted flow.
- The business operation only needs a relationship-by-ID.
- No attributes of the target need to be read.
- You want to avoid an unnecessary SELECT in a short transaction.
- The database has an FK and the application handles integrity failures properly.
- No policy requires checking target active/owned-by-tenant status at this moment.

Example of an internal import with pre-validated Customer IDs:

```java
Customer customer = em.getReference(
    Customer.class,
    trustedCustomerId
);

PurchaseOrder order = new PurchaseOrder(
    generatedOrderId,
    customer,
    description
);

em.persist(order);
```

However, "trusted" is an assumption about the source; it **does not guarantee Customer is not deleted by a concurrent transaction**. A foreign key remains an essential layer of defense.

### Do Not Use `getReference()` as "exists"

Anti-pattern:

```java
Customer customer = em.getReference(
    Customer.class,
    customerId
);

return customer != null; // Does not check the DB.
```

The reference can be non-null even when no row exists.

## 21. A Single `find()` Also Does Not Prevent Race Conditions

Suppose:

```text
Transaction A                          Transaction B
       │                                     │
find(Customer #10) → exists                 │
       │                                DELETE Customer #10
       │                                     │
       │                                  COMMIT
       │
persist(PurchaseOrder -> Customer #10)
       │
flush()/commit()
       │
FK violation / lock wait / conflict
```

If the DB has an FK, child insert and parent delete coordinate under locking/constraint semantics; the exact result depends on the engine and timing. Still, **"find saw the Customer" does not keep the row alive forever**.

Achieving business correctness may require:

- Proper FKs.
- Short transaction boundaries.
- Appropriate locks if parent state must be protected throughout the operation.
- Rules for deleting parents that have children.
- Optimistic versioning when parent state matters decisively.
- Controlled retries when a conflict is transient.

`find()` improves lookup semantics and error clarity; it does not replace concurrency control.

## 22. Should You Lock Customer When Creating an Order?

If the rule is "Orders cannot be created once Customer is deactivated or being deleted," reading state and then creating may not suffice under concurrent writers.

One option is requesting an appropriate lock:

```java
Customer customer = em.find(
    Customer.class,
    customerId,
    LockModeType.PESSIMISTIC_READ
);
```

or:

```java
Customer customer = em.find(
    Customer.class,
    customerId,
    LockModeType.PESSIMISTIC_WRITE
);
```

The choice depends on DB isolation, contention, and business logic. `PESSIMISTIC_READ` does not provide identical shared-lock guarantees across all DBs; `WRITE` is stronger but increases contention. For creating a child, a DB FK may already provide adequate existence coordination, whereas checking **active status** may require extra policy.

Do not enable WRITE locks on every Customer solely to avoid a rare exception if business invariants and workload do not warrant it.

## 23. Does `EntityNotFoundException` Automatically Roll Back the Transaction?

JPA considers `EntityNotFoundException` a persistence failure; with a persistence context participating in an active transaction, an exception thrown by the provider can mark the transaction **rollback-only** under the applicable JPA contract.

Safe practice:

1. **Do not attempt to continue the unit of work as successful.**
2. Classify the exception and log appropriate context.
3. Roll back the current transaction if you own it.
4. End/close the failed unit of work's EntityManager.
5. If recovery is needed, create a new transaction and context.
6. Reload real data; do not trust old proxies or stale managed graphs.
7. Handle the business result or retry based on root cause.

Do not write:

```java
try {
    customer.getDisplayName();
} catch (EntityNotFoundException ignored) {
    // Ignore.
}

em.persist(anotherOrder);
em.getTransaction().commit(); // May fail, rollback-only.
```

Even if `EntityTransaction.isActive()` is still true, that **does not prove the transaction can commit**. Treat the failure seriously and roll back unless a verified specific contract allows recovery within the current transaction.

## 24. Correct Resource-Local Rollback Pattern

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    Customer reference = em.getReference(
        Customer.class,
        customerId
    );

    String name = reference.getDisplayName();

    // Other business operations in the same transaction...

    em.getTransaction().commit();
} catch (RuntimeException failure) {
    if (em.getTransaction().isActive()) {
        try {
            em.getTransaction().rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }

    throw failure;
} finally {
    em.close();
}
```

In Spring/JTA environments, the transaction manager normally owns commit/rollback; **do not manually call `em.getTransaction()`** on a transaction-scoped container-managed EntityManager.

This template only illustrates resource management; in production services, know which layer maps reference exceptions and avoid leaking implementation details to clients.

## 25. Why Not Reuse a Reference After Rollback?

A proxy/reference created in a failed persistence context may:

- Carry an identifier without ever having loaded valid state.
- Be bound to a closed EntityManager/Session.
- Fail to reflect newly repaired/restored database data.
- Throw another exception on access (such as lazy initialization failure).
- Be detached and lack a valid lifecycle.

After rollback:

```java
// DO NOT treat "oldReference" as representing the current DB.
Customer oldReference = ...;
```

To re-check:

```java
EntityManager fresh = emf.createEntityManager();

try {
    Customer current = fresh.find(
        Customer.class,
        customerId
    );

    // null or entity per observed committed state.
} finally {
    fresh.close();
}
```

Creating a new context also eliminates effects of the old identity map. If using an L2 cache or replica, also check cache/isolation policies to understand data freshness.

## 26. Difference Between Java Object State and Database State

Suppose a managed PurchaseOrder already loaded a Customer proxy. Meanwhile, a direct writer deletes the Customer or the database already contains an orphan.

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId
);

Customer ref = order.getCustomer();
```

In Java, `ref` may exist and `ref != null`. Yet the DB may lack the corresponding row.

**Java reference ≠ referential integrity.**

Similarly, after rollback, setters/callbacks executed on an Order object are not automatically reverted to committed DB values. Do not serialize an object from a failed transaction and present it as official data.

## 27. What If EntityManager Already Has the Entity in L1?

JPA maintains an identity map in the persistence context. Suppose:

```java
Customer customer = em.find(Customer.class, 10L);
```

Then another transaction deletes Customer #10 and commits. If the current EntityManager still holds Customer #10 managed:

```java
Customer again = em.find(Customer.class, 10L);
```

it may return the same managed instance **without querying the DB again**. Do not infer from the second `find` that the row still exists.

When you need to check fresh committed state:

- Use a fresh EntityManager.
- Consider `refresh()` or an appropriate load policy, noting that refreshing a missing row can throw an exception.
- Check transaction isolation/snapshots.
- Check L2 cache and read replicas.
- Do not reuse a long-lived extended persistence context for freshness checks without a clear policy.

Thus, a missing reference error can be detected late, while an already-managed entity may temporarily mask a deleted row.

## 28. Does `refresh()` Help Detect a Deleted Row?

When an entity is managed, you can call:

```java
em.refresh(customer);
```

This instructs JPA to reload persistent state from the database. If the row does not exist under transaction/provider visibility, refresh can throw `EntityNotFoundException` per the applicable contract.

However:

- `refresh()` is not a side-effect-free existence check.
- It can overwrite unflushed changes on the managed entity.
- It may trigger cascade REFRESH.
- Isolation levels can restrict visible state.
- After an exception, treat the transaction as potentially rollback-only.
- Do not call refresh on a detached entity expecting it to succeed.

Use refresh when your goal is genuinely to reload a managed entity's state, not as a "probe" for every client-submitted ID.

## 29. An Entity Deleted Between `getReference` and the Getter

Timeline:

```text
A: getReference(Customer #10)
         │
B: DELETE Customer #10, COMMIT
         │
A: customer.getDisplayName()
         │
A: tries to load row #10, not found
         │
A: EntityNotFoundException
```

This can occur in systems without sufficient locking/transaction visibility to keep the row alive across that window. If A already loaded/locked the row or isolation provides an older snapshot, the outcome may differ.

This is why `getReference` should not be treated as "reserving" an entity identity for later use.

If business logic requires "Customer exists and remains active throughout the Order operation," design **transaction and business coordination** rather than merely patching catch blocks.

## 30. When the Exception Comes from JSON Serialization

An API returning an entity directly:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder get(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
```

If the serializer traverses:

```text
PurchaseOrder.customer.displayName
```

it can trigger lazy initialization **outside the service transaction**. When the target is missing, the error surfaces inside the serializer instead of the repository/service.

Consequences:

- The error happens late, sometimes after HTTP response writing has begun.
- Controller/service cannot easily classify the cause.
- The exception may get wrapped by the framework.
- Logs look like a JSON error instead of a data error.
- Risk of accidentally loading deep association graphs or leaking data.

Better approach: **return a DTO** and resolve required associations inside the transaction.

```java
public record OrderView(
    Long id,
    Long customerId,
    String customerName,
    String description
) {}
```

The service prepares the DTO while still inside the transaction, handling missing relations cleanly.

## 31. A Service Converting Entity to DTO Explicitly

Example:

```java
@Transactional(readOnly = true)
public OrderView getOrder(Long id) {
    PurchaseOrder order = orderRepository.findById(id)
        .orElseThrow(
            () -> new OrderNotFoundException(id)
        );

    Customer customer;

    try {
        customer = order.getCustomer();

        // Access needed attribute, may trigger lazy load.
        String customerName = customer.getDisplayName();

        return new OrderView(
            order.getId(),
            customer.getId(),
            customerName,
            order.getDescription()
        );
    } catch (EntityNotFoundException failure) {
        throw new OrderDataIntegrityException(
            id,
            "Order refers to missing Customer",
            failure
        );
    }
}
```

This is a Spring-style example depending on application classes/repositories/exceptions. Crucially: when catching `EntityNotFoundException`, **the transaction may be rollback-only**, so the custom exception must still propagate for the transaction boundary to roll back. Do not catch and return success.

Also do not map this case to `OrderNotFoundException`, because the Order exists; the related Customer data failed to resolve.

If the application must return a historical Order even if the Customer was deleted, design a **data representation/snapshot policy** rather than dereferencing a broken FK.

## 32. Avoid Catching Errors Too Broadly

Anti-pattern:

```java
try {
    return order.getCustomer().getDisplayName();
} catch (RuntimeException ex) {
    return "Unknown";
}
```

This swallows:

- `EntityNotFoundException`.
- `LazyInitializationException`.
- Database connection failures.
- Programming bugs.
- Security violations.
- Mapping errors.

Consequence: the API returns seemingly valid data while the system loses integrity error signals.

If business logic truly allows "Customer no longer has displayable data," define an **explicit domain state** and query the Order without breaking the transaction—for instance, information snapshotted on the Order or a query/projection designed knowing Customer may be absent.

Do not treat every exception as "customer was deleted."

## 33. Should You Return HTTP 404, 409, or 500?

There is no single HTTP code for every `EntityNotFoundException`. Choose based on **ID source and the object the user is operating on**.

| Case | Usually appropriate code | Explanation |
| --- | --- | --- |
| Client GET `/customers/404`, Customer does not exist | 404 | Requested resource does not exist |
| Client POST Order with invalid `customerId` | 400/404/422 per API contract | Related resource is invalid; return clear error |
| Customer deleted concurrently during Order creation | 409 or 422 per policy | Conflict with new state; consider retry/reload |
| GET `/orders/500`, Order exists but customer FK is orphaned | 500 or internally handled integrity error | Do not pretend the Order does not exist |
| `getSingleResult` query finds no row | 404/empty result per use case | Not EntityNotFound by default |
| User cannot view Customer in another tenant | 403 or non-leaking 404 | Authorization policy, not orphaned data by default |
| Transaction/DB unavailable | 500/503 | Infrastructure error; do not turn into customer-not-found |

A system may standardize a different contract (such as 422 for missing related resources), as long as it is **consistent and accurately distinguishes domain states**.

### Do Not Expose Internal Identities

If Customer is missing due to data integrity issues, logs should hold sufficient correlation ID/order ID for investigation, while responses must not expose raw SQL, stack traces, or Customer details from other tenants.

## 34. Handle at the Application Boundary Instead of the Proxy Boundary

A domain exception type:

```java
public final class CustomerNotFoundException
        extends RuntimeException {

    private final Long customerId;

    public CustomerNotFoundException(Long customerId) {
        super("Customer not found");
        this.customerId = customerId;
    }

    public Long getCustomerId() {
        return customerId;
    }
}
```

Service:

```java
@Transactional
public Long createOrder(CreateOrderCommand command) {
    Customer customer = customerRepository
        .findById(command.customerId())
        .orElseThrow(
            () -> new CustomerNotFoundException(
                command.customerId()
            )
        );

    // Check permissions, tenant, active status, business invariants.
    PurchaseOrder order = createDomainOrder(customer, command);

    orderRepository.save(order);
    return order.getId();
}
```

`CreateOrderCommand` and `createDomainOrder` are application types/helpers to implement. Key point: **proactively translate invalid IDs into a domain exception**, rather than waiting for a JPA proxy to fail late.

A database FK is still required to block races, since Customer could be deleted between check and INSERT.

## 35. Spring Data JPA `findById` and `getReferenceById`

Repository:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {}
```

Two common APIs:

```java
Optional<Customer> found =
    customerRepository.findById(id);
```

and:

```java
Customer reference =
    customerRepository.getReferenceById(id);
```

**Spring Data JPA's `getReferenceById`** normally relies on JPA `getReference` and can return a lazy reference without guaranteeing the row was verified.

Do not write:

```java
Customer customer = repository.getReferenceById(id);

if (customer != null) {
    // Assumes Customer exists.
}
```

Use `findById` instead when the business flow needs to confirm existence and load state.

### Legacy API Names

Some Spring Data versions had `getOne` or `getById` with lazy-reference semantics; they were replaced/deprecated across library versions. When reading older code, verify the **actual method contract for that Spring Data version** before assuming it queried the DB.

## 36. Spring Exception Translation Can Change the Type

In Spring applications, JPA provider exceptions can be translated by the Spring DAO layer into another exception, such as an object retrieval failure subtype.

Therefore:

```java
catch (EntityNotFoundException ex)
```

in a controller will not always catch the exact exception coming out of a repository proxy or transaction interceptor.

Practice:

1. Identify which exception Spring exposes at the boundary.
2. Inspect the cause chain and root class.
3. Map known failures to domain/API responses.
4. Do not catch all `DataAccessException` instances and treat them as 404.
5. Check whether the transaction was marked rollback-only.
6. Retain internal logs with the full cause.
7. Write integration tests for handlers on the **actual Spring/provider stack**.

A solid exception translation strategy separates business lookups (`findById(...).orElseThrow()`) from unexpected dangling references.

## 37. Do Not Swallow Exceptions Inside `@Transactional` and Commit

Dangerous example:

```java
@Transactional
public void processOrder(Long orderId) {
    PurchaseOrder order = repository.findById(orderId)
        .orElseThrow();

    try {
        order.getCustomer().getDisplayName();
    } catch (EntityNotFoundException ex) {
        // Ignore and continue.
    }

    anotherRepository.save(...);
}
```

Because a persistence failure can mark the transaction rollback-only, the transaction manager may throw a rollback-related error when the method finishes. Even if it does not throw immediately, the unit of work may no longer be trustworthy to continue.

Better direction:

- Throw a domain/integrity exception out of the transaction.
- Let the transaction interceptor roll back.
- If recovery is possible, perform it **in a new transaction**.
- Do not reuse entities/proxies from the failed context.

In Spring, an internal `this.method()` call may bypass the transaction proxy under proxy-based configuration; understand the real transaction boundary before designing recovery.

## 38. What Does Recovery Mean When an Entity Is Missing?

Not every error is suitable for retrying.

Classify by cause:

| Cause | Appropriate recovery |
| --- | --- |
| Client sent non-existent ID | Return domain validation/not-found; ask for a valid ID |
| Customer deleted per business rules | Do not create new Order; pick another Customer or return conflict |
| Order has orphan FK from legacy data | Fix data migration/integrity; do not retry infinitely |
| Replica out of sync | Apply read-consistency policy; bounded retry may fit by design |
| Transaction reading stale state | Roll back, open new context, read current state |
| Wrong tenant/schema mapping | Fix query/mapping/authorization; do not retry |
| Hibernate proxy used after Session closed | Fix fetch/DTO/transaction boundary |
| Database FK violation at commit | Identify constraint, handle domain conflict, roll back |
| Soft-delete setup stops history link from resolving | Fix modeling / filter access policy |

**Do not hardcode `retry(3)` by default for `EntityNotFoundException`.** If the parent was genuinely deleted, retrying will not recreate the row and only increases DB load.

## 39. When Are Bounded Retries Considered?

Some distributed systems have eventual consistency or read-replica lag. A reference may fail to resolve on a replica at read time, while the data appears after replication delay.

In this situation you need:

- Evidence of a transient cause, not mere speculation.
- A consistency policy stating explicitly that readers may be stale.
- Bounded retry/backoff or fallback to reading primary when needed.
- Idempotency for operations with side effects.
- A new transaction/context for each attempt after persistence failure.
- Overall time limits and timeouts.
- Metrics to detect prolonged lag.
- A clear error if data remains absent.

Example flow:

```text
Attempt #1:
  begin new transaction/context
  lookup/reference access
  missing → rollback and close

Check known transient condition (e.g. replica lag policy)
          │
          ├─ no transient evidence → fail
          └─ yes → bounded backoff
                        │
                        ▼
Attempt #2:
  begin NEW transaction/context
  repeat authoritative lookup
```

Do not reuse a rolled-back EntityManager to "retry" the same proxy; do not retry infinitely.

## 40. Soft Delete and Hard Delete Must Be Designed for History

In an order system, hard-deleting a Customer can break historical lookups. Options:

1. **Do not hard-delete** Customers referenced by Orders; DB FKs default to RESTRICT/NO ACTION depending on engine.
2. **Soft-delete** the Customer, keeping the row so the association stays valid; restrict displayed data per policy.
3. **Snapshot** durable Customer info onto the Order at transaction time.
4. **Separate archive tables** and build intentional historical mappings/queries.
5. **Cascade deletion** if the business truly permits deleting all children; consider audit/legal retention.
6. **SET NULL** for optional associations if Orders are allowed to exist without a Customer.
7. **Anonymization** instead of row deletion to meet data policies while preserving integrity.

Do not pick `ON DELETE CASCADE` just to avoid `EntityNotFoundException` if it would unintentionally wipe out historical orders.

## 41. Database `ON DELETE` Differs from JPA Cascade

Example FK:

```sql
FOREIGN KEY (customer_id)
REFERENCES customers(id)
ON DELETE CASCADE
```

When the database deletes a Customer, the DB can automatically delete referencing PurchaseOrders.

This is not equivalent to:

```java
@ManyToOne(cascade = CascadeType.REMOVE)
private Customer customer;
```

JPA cascade is propagation of **entity lifecycle operations** within the ORM; DB cascade is an SQL referential action. The two mechanisms differ in callbacks, persistence context, caches, and non-ORM writers.

In particular, **do not carelessly put `CascadeType.REMOVE` on `@ManyToOne Customer`**: deleting one Order could make the ORM attempt to delete the shared Customer, impacting other Orders. This is usually a dangerous mapping.

To protect Order → Customer, normally let Customer have an independent lifecycle and use an explicit FK.

## 42. Is `ON DELETE SET NULL` Appropriate?

If business rules allow an Order to remain after Customer deletion without a reference:

```sql
FOREIGN KEY (customer_id)
REFERENCES customers(id)
ON DELETE SET NULL
```

can be an approach, provided the `customer_id` column **allows NULL**. If the schema defines `NOT NULL` or mapping sets `optional = false` per a domain invariant, update the model appropriately first.

Do not choose SET NULL if Orders require a Customer for tax or reconciliation. Snapshots or archived customer references may be used instead.

**Fixing `EntityNotFoundException` by nulling data is only valid when the business contract permits the relationship to cease existing.**

## 43. Preventing Orphans in Imports and Bulk Jobs

An import job may bypass JPA mappings:

```sql
INSERT INTO purchase_orders
    (id, version, customer_id, description)
VALUES (1000, 0, 999, 'Imported order');
```

If no FK exists yet, orphaned rows can be written and fail only when an application request lazy-loads the Customer.

A sound import pipeline:

- Checks schema FKs before running.
- Validates and normalizes input IDs.
- Loads/validates parent keys in batches if needed.
- Writes child rows inside an appropriate DB transaction.
- Lets the FK block IDs invalidated by concurrent races.
- Records rejected rows with reason codes.
- Does not disable FKs arbitrarily for speed.
- If constraints must be disabled for a migration, re-verifies and rebuilds/validates before production traffic.
- Tracks orphan row counts post-import.
- Defines a policy for records that fail to map to a Customer.

Application pre-checks provide friendly import errors, but **do not replace FKs**.

## 44. Process for Fixing Existing Orphaned Data

If Order #500 already points to missing Customer #99, remediation usually includes:

1. **Freeze the offending writer** if orphans are still being generated.
2. Query the orphan list via appropriate joins.
3. Count them and classify creation sources.
4. Cross-check audits, backups, and source systems.
5. Choose a business-approved remediation:
   - Restore Customer if valid and sufficient data exists.
   - Reassign Order to the verified true Customer.
   - Migrate to an archived/snapshot/nullable model if business allows.
   - Quarantine records for manual handling if evidence is insufficient.
6. Run the migration in controlled transactions/batches.
7. Verify zero orphans remain within rule scope.
8. Add FK/NOT NULL or upgrade constraints.
9. Deploy compatible application code.
10. Set up monitoring to catch recurrence.

Do not assign a single "default" Customer to all orphaned Orders, as this mixes transaction records, breaks tenant isolation, and violates retention rules.

## 45. Migrations Adding Foreign Keys Must Handle Legacy Data

Do not run:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(id);
```

and assume it will succeed when the schema already contains orphans. Many DBs reject creating an FK if existing data violates it.

Before migrating:

```sql
SELECT COUNT(*) AS orphan_count
FROM purchase_orders o
LEFT JOIN customers c ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

After cleanup, add the FK appropriately for your database. For large tables, plan online migrations, lock durations, constraint validation, and rolling deploys. Capabilities like `NOT VALID`/`VALIDATE CONSTRAINT` are **dialect-specific**; do not treat them as portable JPA SQL.

### Post-Deployment Monitoring

- Orphan row count = 0.
- FK constraint physically exists and is enabled.
- FK violation counts per import/service.
- `EntityNotFoundException` rate by entity/association.
- Endpoints experiencing data integrity errors.
- Lock wait/timeout durations when creating/deleting parents.
- Divergence between primary and replicas if any.

## 46. Read Replicas, Caches, and Transaction Isolation

A reference resolution failure can be affected by data visibility:

- **Read replica lag:** parent row was just written on primary, not yet received by replica.
- **Transaction isolation:** snapshot may not see changes from another transaction.
- **First-level cache:** EntityManager holds a previously loaded entity.
- **Second-level cache:** shared cache may retain stale state/identity if invalidation fails.
- **Tenant schema routing:** parent and child queries hit two different schemas/tenants.
- **Soft-delete filters:** parent physically exists yet is filtered out along one fetch path.

Do not enable `CacheRetrieveMode.BYPASS` and assume every visibility issue vanishes. Bypassing L2 does not clear the first-level identity map and does not cure replica lag.

During investigation, identify **database endpoint, transaction, schema, tenant, EntityManagerFactory, and cache policy** before altering mappings.

## 47. Tenant Mapping Mismatches Can Mimic Missing Rows

Suppose Customer #10 exists in tenant A, Order belongs to tenant B with `customer_id=10`, and Customer queries always filter by tenant B.

If the application uses only global IDs and an improperly scoped FK, the relationship may:

- Resolve the wrong Customer from another tenant.
- Fail to resolve due to filters.
- Lead to security bugs or `EntityNotFoundException`.
- Make adding composite constraints harder.

A multi-tenant model must examine:

- Are IDs global or only unique per tenant?
- Do FKs include `tenant_id`?
- Do join columns point to the right schema?
- Does the application service verify tenant scope?
- Is DB row-level security configured appropriately?
- Are soft-delete/security filters consistent between roots and associations?

**Do not return 404 for an unauthorized ID only after arbitrarily dereferencing a cross-tenant proxy.** Authorization must be enforced at the boundary before exposing data.

## 48. Use DTO Projections to Avoid Unnecessary Dereferencing

If a screen only needs an Order's Customer ID rather than the Customer name, you can query a scalar/DTO:

```java
public record OrderSummary(
    Long id,
    Long customerId,
    String description
) {}
```

If PurchaseOrder maps a Customer association, JPQL can navigate paths to the identifier depending on provider semantics, though if you want **guaranteed reads of only the FK column** for a specific mapping/SQL, check the generated SQL. A native/SQL projection may be clearer when investigating legacy data:

```sql
SELECT id, customer_id, description
FROM purchase_orders
WHERE id = ?;
```

This allows displaying basic Order info without querying the Customer row.

Still, DTO projections **do not fix a broken FK**. Use this option only when the business use case genuinely does not need Customer state and the API contract supports it.

## 49. Does `JOIN FETCH` Cure Orphans?

Example:

```java
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.id = :id
```

With an inner join, an Order with an orphaned Customer FK may **disappear from results**, because there is no parent row to join.

That does not prove the Order does not exist.

A `LEFT JOIN FETCH`:

```java
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.customer
WHERE o.id = :id
```

may change observed behavior, though mapping behavior with an invalid FK must still be checked per provider. **Do not use join fetch as data integrity repair.** It only changes the fetch plan/query shape and can hide orphaned rows when using an inner join.

For diagnosis, SQL `LEFT JOIN` + `WHERE c.id IS NULL` is the accurate tool to find orphans.

## 50. What Should a "Self-Healing" API Never Do?

Avoid seemingly quick hacks:

- Catch `EntityNotFoundException` and silently return `null` for every association.
- Automatically insert a placeholder Customer at the missing ID.
- Enable Hibernate `@NotFound(IGNORE)` across the entire domain model.
- Delete orphaned Orders without business approval.
- Retry infinitely within the same transaction.
- Drop database foreign keys to reduce exceptions.
- Disable optimistic locking when encountering retrieval errors.
- Return raw stack traces to clients.
- Use `EntityManager.clear()` to "fix the DB."
- Treat `getReference(...) != null` as an existence check.
- Turn every reference error into HTTP 404 on the root resource.
- Send success events/emails before the transaction commits.

Proper recovery is not merely suppressing exceptions; it must **preserve data correctness, business semantics, and debuggability**.

---

## 51. Basic Test: `find()` Returns Null If Row Does Not Exist

A simple JUnit 5 test with a configured `EntityManagerFactory emf`:

```java
@Test
void findReturnsNullForMissingCustomer() {
    Long missingId = chooseNonexistentCustomerId();

    EntityManager em = emf.createEntityManager();

    try {
        Customer found = em.find(
            Customer.class,
            missingId
        );

        assertNull(found);
    } finally {
        em.close();
    }
}
```

`chooseNonexistentCustomerId` must be a helper picking an ID guaranteed not to exist in the fixture, not hardcoding an arbitrary number hoping the database hasn't used it.

The test proves **lookup semantics of `find`** in the test context. It does not prove another transaction cannot create a Customer with that ID right after `find`.

## 52. Key Test: `getReference()` with a Non-Existent ID

Because the exception may be thrown at `getReference` or when accessing state, the test should cover both:

```java
@Test
void getReferenceThrowsWhenMissingEntityStateIsNeeded() {
    Long missingId = chooseNonexistentCustomerId();

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        assertThrows(
            EntityNotFoundException.class,
            () -> {
                Customer reference = em.getReference(
                    Customer.class,
                    missingId
                );

                // Force state access rather than only checking
                // reference != null or reading ID.
                reference.getDisplayName();
            }
        );
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
}
```

The test targets Jakarta Persistence `EntityNotFoundException`. With providers/frameworks that wrap or translate exceptions, assert the proper root cause instead of accepting any `RuntimeException`.

Do not write tests that merely do:

```java
Customer ref = em.getReference(Customer.class, missingId);
assertNotNull(ref);
```

and conclude `ref` has a valid row. The reference may be created without any SELECT.

## 53. Testing in a New Transaction After an Exception

A recovery test:

```java
@Test
void failedReferenceAccessDoesNotCorruptCommittedData() {
    Long existingId = seedAndCommitCustomer();
    Long missingId = chooseNonexistentCustomerId();

    EntityManager failing = emf.createEntityManager();

    try {
        failing.getTransaction().begin();

        assertThrows(
            EntityNotFoundException.class,
            () -> failing.getReference(
                Customer.class,
                missingId
            ).getDisplayName()
        );
    } finally {
        if (failing.getTransaction().isActive()) {
            failing.getTransaction().rollback();
        }
        failing.close();
    }

    EntityManager fresh = emf.createEntityManager();

    try {
        Customer existing = fresh.find(
            Customer.class,
            existingId
        );

        assertNotNull(existing);
    } finally {
        fresh.close();
    }
}
```

`seedAndCommitCustomer` is a fixture helper that creates a Customer in a completed transaction. The test proves that after the failed transaction is rolled back/closed, further lookups succeed in a fresh context.

Do not reuse `failing` after the exception to inspect DB state.

## 54. Creating Controlled Orphan Data Fixtures

To test a lazy association pointing to a missing row, a database **with a proper FK will reject creating orphaned data**. Do not break production schemas to create fixtures.

Test options include:

1. Test separately against a schema/fixture **intentionally lacking an FK**, simulating a legacy DB.
2. Create an experimental table without an FK and map a dedicated test entity.
3. Use a controlled migration fixture on a disposable database.
4. If the database allows temporarily disabling constraints for migration, do so only in an isolated test DB and restore/validate afterward; avoid if unnecessary.
5. Use `getReference` with a missing ID to test `EntityNotFound` **without needing an orphan row**.

A legacy schema fixture:

```sql
-- Use only in a disposable test database intentionally lacking an FK.
CREATE TABLE legacy_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    description VARCHAR(250) NOT NULL
);

INSERT INTO legacy_orders (
    id, customer_id, description
)
VALUES (
    500, 999, 'Legacy order with broken reference'
);
```

For a realistic test, map `LegacyOrder` to this table with an association to Customer and an appropriate ID strategy/schema. Never target the real `purchase_orders` table and drop FKs on a live database.

## 55. Integration Test for a Broken Lazy Association

With the legacy fixture having Order #500 → missing Customer #999:

```java
@Test
void accessingBrokenLazyAssociationFails() {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        LegacyOrder order = em.find(
            LegacyOrder.class,
            500L
        );

        assertNotNull(order);

        assertThrows(
            EntityNotFoundException.class,
            () -> order.getCustomer()
                .getDisplayName()
        );
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
}
```

Test assumptions:

- `LegacyOrder` has `@ManyToOne(fetch=LAZY)` accordingly.
- The FK column points to an ID with no Customer.
- The provider supports lazy associations and throws the expected exception on that stack.
- No provider-specific `@NotFound(IGNORE)` or filter alters behavior.
- No stale object resides in L1/L2 from another fixture.

If the provider initializes the association eagerly or throws when loading Order, the assertion boundary may need to encompass both `find` and navigation. To test portably that **"invalid relation is detected"**, wrap the whole operation; to test **exact lazy dereference timing**, write a stack-specific test.

## 56. Testing Database FKs Directly with JDBC

To prove the schema is protected, test inserting an Order pointing to a missing Customer via JDBC:

```java
@Test
void databaseRejectsDanglingForeignKey() {
    Long missingId = chooseNonexistentCustomerId();

    assertThrows(SQLException.class, () -> {
        try (Connection connection =
                 dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(
                     "INSERT INTO purchase_orders " +
                     "(id, version, customer_id, description) " +
                     "VALUES (?, ?, ?, ?)"
                 )) {

            statement.setLong(1, nextOrderId());
            statement.setLong(2, 0L);
            statement.setLong(3, missingId);
            statement.setString(4, "Invalid customer");
            statement.executeUpdate();
        }
    });
}
```

The test assumes a database with immediate FK checks on INSERT and appropriate connection autocommit. With **deferrable FK constraints**, commit may be needed for the DB to raise the error; with test-managed transactions, perform appropriate rollback/cleanup.

This test **does not** verify `EntityNotFoundException`; it tests the other line of defense: the DB rejecting orphans before data can commit.

Both tests matter when a system must tolerate legacy DBs while preventing new orphans.

## 57. Spring Data Test: `getReferenceById` vs. `findById`

Example:

```java
@Test
@Transactional
void referenceByIdMayFailWhenAccessed() {
    Long missingId = chooseNonexistentCustomerId();

    assertThrows(
        EntityNotFoundException.class,
        () -> customerRepository
            .getReferenceById(missingId)
            .getDisplayName()
    );
}
```

In Spring, exceptions are translated/wrapped depending on the provider/repository layer, so adjust the expected exception type to match your stack. Also, a `@Transactional` test may roll back afterward, so do not treat it as a test of committed constraint enforcement.

Another test:

```java
@Test
void findByIdReportsMissingAsOptionalEmpty() {
    Long missingId = chooseNonexistentCustomerId();

    assertTrue(
        customerRepository.findById(missingId)
            .isEmpty()
    );
}
```

Both tests help the team read method names accurately and avoid using `getReferenceById` to check existence.

## 58. Concurrency Test: Customer Deleted After Lookup

A proper test requires **two independent transactions** and a database with locking/FK semantics equivalent to production.

Example schedule:

```text
Transaction A                 Transaction B
      │                             │
Find Customer #10                   │
      │                          Try delete #10
      │                             │
Persist Order -> Customer #10       │
      │                             │
Flush / Commit                      │
      │                             │
                        Commit delete or conflict
      └───────────────┬─────────────┘
                      ▼
          DB referential integrity
          must remain valid
```

Outcomes may be A commits and B's delete is rejected by the FK, B deletes first and A's insert is rejected by the FK, or one transaction waits/times out depending on isolation and scheduling.

**Do not assert a single rigid exception class/timing across all DBs**; instead assert the final invariant:

- No committed Order points to a non-existent Customer.
- One transaction may be validly rejected.
- Error mapping does not report data as saved when the transaction rolled back.
- The test uses two separate EntityManagers/connections, never sharing one EntityManager across threads.

Use `CountDownLatch`/`ExecutorService` to coordinate ordering and avoid `Thread.sleep` flakiness.

## 59. Deleting a Parent That Still Has Children

Suppose:

```text
Customer #10
 └─ PurchaseOrder #500 (customer_id=10)
```

If the DB FK defaults to disallowing parent deletion while children remain, executing:

```sql
DELETE FROM customers WHERE id=10;
```

will be rejected when constraints are checked, unless a referential action or migration allows another behavior.

This is usually **desired behavior** if Orders must be retained for reconciliation.

In JPA, calling:

```java
em.remove(customer);
em.flush();
```

may surface the database error as an FK constraint violation, not `EntityNotFoundException`. Do not catch `EntityNotFoundException` to handle "Customer still has Orders and cannot be deleted"; handle referential integrity/business rules appropriately.

## 60. Structured Logging When Detecting a Broken Reference

A useful log might record:

```text
event=JPA_DANGLING_REFERENCE
root_entity=PurchaseOrder
root_id=500
association=customer
target_entity=Customer
target_id=999
transaction_correlation_id=...
tenant_id=...
root_cause=EntityNotFoundException
```

Log only permitted fields; never log raw Customer PII or payment card data.

Diagnostic details needed:

1. Entity/association causing the error.
2. Root and target identities (if authorized to log).
3. Query/use case and transaction boundary.
4. Was the ID supplied by the client or stored as an FK in the DB?
5. Database/schema/tenant/replica being read.
6. Are L1/L2 caches or soft-delete filters active?
7. Did any migration/import/batch job run around the time of the error?
8. Actual SQL emitted at the point of the exception.
9. Error cause chain across ORM/Spring.
10. Has the transaction rolled back and the connection returned to the pool?

Do not guess the root cause merely from a message like "Unable to find entity with id …".

## 61. Measuring and Alerting Reference Errors in Production

Metrics to add:

- `entity_not_found_total` by entity type/association.
- `dangling_fk_rows` from data-quality jobs.
- `fk_violation_total` by constraint.
- Rate of 404s for non-existent client input.
- Rate of 500s from unexpected broken relations.
- Import rejection count.
- Retry attempts under replica-lag policies.
- Error counts by tenant/schema/provider version.
- Time-to-remediate for integrity incidents.

Crucially, **do not mix valid user 404s for non-existent IDs with true data integrity errors**; mixing them hides migrations that are producing orphan rows.

For orphaned data, an alert can run scheduled load-bounded SQL `LEFT JOIN` scans and notify operators to stop the source of bad writes.

## 62. Exercise 1: Identifying the Error at `getReference`

```java
Customer c = em.getReference(
    Customer.class, 999L
);

System.out.println(c != null);
```

**Question:** Does printing `true` prove Customer #999 exists?

**Answer:** No. The reference can be created without checking the row. Accessing state may throw `EntityNotFoundException`, and a provider may also choose to throw eagerly at `getReference`.

## 63. Exercise 2: Choosing an API to Actively Return 404

A GET endpoint needs to look up a Customer by ID and return 404 if missing.

**Hint:** `em.find(Customer.class, id)` then check `null`, or Spring `findById(id).orElseThrow(...)`. Do not use `getReference` as an existence check.

## 64. Exercise 3: Creating an Order with a Proxy

```java
Customer c = em.getReference(Customer.class, 999L);
PurchaseOrder o = new PurchaseOrder(500L, c, "Test");
em.persist(o);
em.flush();
```

The DB has a Customer FK.

**Question:** Are you guaranteed to get `EntityNotFoundException` at flush?

**Answer:** No. If the provider uses only ID 999 during INSERT, the DB may reject it with an FK constraint violation. `EntityNotFoundException` usually relates to resolving entity state, not all FK insert failures.

## 65. Exercise 4: Broken Lazy Relationship

Order #500 has `customer_id=999`, and the DB lacks Customer #999.

**Question:** Why might `order.getCustomer()` not throw, while `getDisplayName()` throws?

**Answer:** The association getter can return a proxy; only when persistent state is read must the provider SELECT Customer and discover the missing row.

## 66. Exercise 5: DB NOT NULL and FK

`customer_id BIGINT NOT NULL`, yet no FOREIGN KEY exists.

**Question:** Can `customer_id=999` be saved?

**Answer:** Yes, if no other SQL constraint blocks it. NOT NULL only forbids NULL; it does not check the target row.

## 67. Exercise 6: Distinguishing Errors

A request loads Order successfully; when the serializer reads `customer.name`, it throws `LazyInitializationException`.

**Question:** Should you fix a missing Customer row?

**Answer:** You cannot conclude the row is missing yet. This is typically accessing lazy state outside the Hibernate Session; fix fetch/DTO/transaction boundaries first.

## 68. Exercise 7: Wrong HTTP Status

GET `/orders/500`: Order exists, but the customer FK points to a missing ID.

**Question:** Should you return 404 "Order not found"?

**Answer:** No. The root resource exists; this is an integrity/association error. Classify and handle per API/data remediation policy rather than hiding the error.

## 69. Exercise 8: Rollback-Only

Catching `EntityNotFoundException` inside a transaction and continuing to persist a new entity.

**Question:** Is this safe?

**Answer:** No. Persistence failures can mark the transaction rollback-only. Roll back, close the context, and start a new transaction if recovery is needed.

## 70. Exercise 9: Retry

Customer #999 was genuinely hard-deleted.

**Question:** Will retrying `getReference` 100 times help?

**Answer:** No. Fix the ID/business flow or data integrity; use bounded retries only with evidence of a transient cause such as replica lag.

## 71. Exercise 10: Finding Orphans

Write SQL to detect Orders whose Customer FK does not exist.

**Suggested answer:**

```sql
SELECT o.id, o.customer_id
FROM purchase_orders o
LEFT JOIN customers c ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

## 72. Exercise 11: Deleting a Customer

A Customer has many Orders that must be preserved for reconciliation.

**Question:** Should you add `ON DELETE CASCADE` to stop reference errors?

**Answer:** Usually no. Cascading could unintentionally delete historical Orders. Use a no-delete, soft-delete, anonymization, or snapshot policy as appropriate.

## 73. Exercise 12: Soft Delete

The Customer row remains in the DB, yet an active-only filter keeps the lazy association from resolving.

**Question:** Is this definitely a physically broken FK?

**Answer:** No. Inspect filters, tenant visibility, and mappings. Design dedicated historical read paths when needed.

## 74. Exercise 13: Spring Data JPA

`repository.getReferenceById(id)` returns a non-null object.

**Question:** Has the method verified the row exists?

**Answer:** No such guarantee. For untrusted input, use `findById` and handle `Optional.empty`.

## 75. Exercise 14: L1 Stale State

Customer is managed in EntityManager A; EntityManager B deletes the row and commits.

**Question:** Is `emA.find(Customer.class, id)` guaranteed to query the DB?

**Answer:** No. L1 can return the old managed object. Use a new context or refresh per policy if fresh committed state is needed.

## 76. Exercise 15: Real Testing

A unit test mocks `EntityManager.getReference` to return a fake Customer.

**Question:** Does this test prove `EntityNotFoundException` occurs when a row is missing?

**Answer:** No. A JPA provider + database integration test is required, not just a Mockito mock.

## 77. Exercise 16: Two Concurrent Transactions

A finds Customer, B deletes Customer, A creates Order pointing to Customer.

**Question:** Is the `find` step sufficient to prevent orphans?

**Answer:** No. DB FKs, transaction locking, and invariants are what protect against races.

## 78. Exercise 17: Mapping vs. Production Schema

Java declares `@JoinColumn(nullable=false)` while the DB migration lacks an FK.

**Question:** Are references guaranteed valid?

**Answer:** No. Mapping metadata and DB referential constraints are separate layers. Verify the running schema.

## 79. Exercise 18: Wrong HTTP Input ID

Client sends `customerId=999` in `CreateOrderRequest`, which does not exist.

**Question:** Where should the error be returned?

**Answer:** The application service verifies Customer, raises a domain error, and the API maps 404/400/422 per contract. An FK is still needed for races/external writers.

## 80. Exercise 19: `@NotFound(IGNORE)`

Hibernate `@NotFound(IGNORE)` turns an association into null when the target is missing.

**Question:** Does it fix orphaned data?

**Answer:** No. It is a vendor extension that can mask errors and alter fetching behavior. Proper remediation and explicit policies are required.

## 81. Exercise 20: DTO Instead of Entity Serialization

Controller returns `PurchaseOrder` directly; serializer accesses lazy Customer and crashes.

**Question:** What design change is appropriate?

**Answer:** Have the service load/project the necessary data within the transaction and return an `OrderView` DTO. Classify missing associations in the service, not in the serializer.

## 82. Exercise 21: Parent Deletion

`em.remove(customer)` fails due to an FK constraint holding Orders.

**Question:** Is this `EntityNotFoundException`?

**Answer:** Not necessarily; this is typically a DB referential-integrity violation. Handle the rule for deleting Customers that have Orders.

## 83. Exercise 22: Refetch After Rollback

A transaction fails creating a proxy with ID=999 and rolls back.

**Question:** Should the next request keep reading the old proxy?

**Answer:** No. Open a new transaction/context, reload state if needed, and do not reuse proxies from a failed context.

## 84. Exercise 23: Should You Create a Placeholder Customer?

An imported Order lacks a Customer, having only an email/name of uncertain account ownership.

**Question:** Should you create Customer #999 to satisfy the FK?

**Answer:** Not without verifying identity. Quarantine the Order, cross-check sources/audits, and apply business-approved remediation.

## 85. Exercise 24: SQL Inner Join

`SELECT o FROM PurchaseOrder o JOIN FETCH o.customer` omits a legacy Order with an orphaned FK.

**Question:** Does this prove the Order does not exist?

**Answer:** No. An inner join can exclude rows lacking a parent. Use a direct order lookup or `LEFT JOIN` diagnostic SQL to confirm orphans.

## 86. Exercise 25: Recovery Plan

**Requirement:** The system repeatedly throws `EntityNotFoundException` on `PurchaseOrder.customer` after an import batch.

**Suggested resolution:** Gather IDs and transaction context, inspect FKs/schema, run the orphan query, pinpoint the import source, stop creating more orphans, clean up per business policy, add/validate the FK, fix the import writer, write JDBC + JPA lazy-access integration tests, and monitor errors post-deploy. Do not just add a catch returning null.

---

## 87. Production Diagnosis and Handling Checklist

When encountering `EntityNotFoundException`:

1. Did you verify whether the root exception is `jakarta.persistence.EntityNotFoundException` or a wrapper/provider exception?
2. Did it occur at `getReference`, property getter, `refresh`, query, serializer, or flush?
3. Was `find` called on the root entity beforehand?
4. Was the missing ID submitted by a client or already stored in a foreign key of another row?
5. Does the root entity exist while only the association target is missing?
6. Does the mapping use `@ManyToOne(fetch = LAZY)` or lazy `@OneToOne`?
7. Was Spring `getReferenceById` misused as an existence check?
8. Did you distinguish `NoResultException`, `LazyInitializationException`, `OptimisticLockException`, and FK constraint violations?
9. Was the persistence context managed, detached, or closed at failure time?
10. Was the transaction marked rollback-only?
11. Did you roll back and close the EntityManager according to ownership?
12. Is any code reusing a proxy after rollback or EntityManager close?
13. Does an actual foreign key exist in the production schema?
14. Is the FK enabled/validated or disabled during imports?
15. Is there legacy orphaned data from external writers?
16. Is `NOT NULL` present without a `FOREIGN KEY`?
17. Is the FK scoped properly across tenant/schema/partition?
18. Could a soft-delete filter prevent the target from resolving?
19. Are reads coming from a lagging replica or stale cache?
20. Is `@NotFound(IGNORE)` hiding invalid data?
21. Is there an SQL `LEFT JOIN` diagnostic query to list orphans?
22. Is there business-approved remediation for each orphan type?
23. Did you avoid assigning placeholder IDs to unrelated Customers?
24. Was the orphan-creation path fixed in JDBC/native/bulk imports?
25. Is there a transaction/locking/versioning policy for parent deletion races?
26. Does the API return 404 for missing roots without masking orphaned associations?
27. Are DTO projections used to avoid lazy access inside JSON serializers?
28. Are exception translation and cause chains handled properly for Spring/the provider?
29. Is there an integration test for `getReference` to a missing row?
30. Is there an integration test for lazy associations to orphans in an isolated fixture?
31. Is there a JDBC FK constraint test against the real schema?
32. Is there a concurrency test for parent delete vs. child insert?
33. Is committed state read back in a fresh context after rollback?
34. Does monitoring separate client 404s from unexpected broken FKs?
35. Are schema migrations/cleanup checked before adding FKs?
36. Is there a Customer deletion/anonymization policy that preserves Order history?
37. Are network side effects avoided before the unit of work commits?
38. Are infinite retries prevented for genuinely missing entities?
39. Are tenant info and PII protected in logs and error responses?
40. Are identity/fetch/recovery conventions documented for consistent use across code paths?

This checklist separates three decision groups:

- **Resolving the current request:** identify the missing ID and return an accurate domain or integrity error.
- **Safeguarding transactions:** roll back / open a new context, and do not continue a failed unit of work.
- **Fixing the system at the root:** FKs, migrations, imports, soft deletes, concurrency, and monitoring.

## Conclusion

**`EntityNotFoundException` signals that an entity or reference JPA needs to resolve is no longer valid or cannot be found when state is loaded.** It is especially common with `getReference()` and lazy associations because **a Java reference can exist before the database row is checked**.

Key principles to remember:

- `EntityManager.find()` normally returns `null` for missing IDs; `getReference()` can defer verification and throw `EntityNotFoundException` on invocation or when state is accessed.
- Spring Data JPA's `getReferenceById()` is likewise not a reliable existence check.
- An Order with an FK to a missing Customer does not mean the Order does not exist; do not automatically map it to an HTTP 404 for the Order.
- Do not confuse `EntityNotFoundException` with `NoResultException`, Hibernate `LazyInitializationException`, `OptimisticLockException`, or database FK violations.
- After a persistence failure, the transaction may be rollback-only. **Roll back, close the context, and use a new transaction to recover or re-read**, rather than swallowing the exception and continuing.
- **Real database foreign keys** are the primary defense against orphaned references from multiple writers and races; JPA mapping annotations do not guarantee production schemas have FKs.
- When orphans exist, diagnose with SQL, identify the source, and repair data per business rules; `@NotFound(IGNORE)` is not a default integrity fix.
- Soft deletes, caches, replica lag, tenant filters, and serialization can affect resolution; inspect the exact context.
- Integration tests require a real JPA provider, database, transactions, and independent contexts—not just mocked `getReference`.

Four essential questions when handling this error are: **"Where did this reference come from? Is the row truly missing or merely hidden from view? Is the current transaction still safe to continue? And what constraint will prevent a similar error from committing next time?"** Answering them clearly turns `EntityNotFoundException` from a quick `try/catch` patch into **a disciplined approach to identity, lifecycle, integrity, and recovery**.
