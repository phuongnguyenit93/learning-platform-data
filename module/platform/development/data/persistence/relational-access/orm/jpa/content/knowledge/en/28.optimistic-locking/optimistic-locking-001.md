# The Lost Update Problem When Multiple Transactions Update Concurrently in JPA

In a multi-user application, two transactions can **read the same record before either writes a result**. If each transaction modifies data based on the value it read and writes it back without checking whether the record changed in the meantime, the later write can **overwrite the result of the earlier write**. This is a form of *lost update* — a missed-update error.

For example, a store has a product:

~~~text
Product#100:
  price = 100_000
  stock = 10
~~~

Two staff members open the price edit page at the same time. A enters 110,000, and B enters 120,000. Both forms are built from the initial price of 100,000.

~~~text
Time          Transaction A               Transaction B
-----------------------------------------------------------------
T1            Read price = 100_000
T2                                        Read price = 100_000
T3            Change price = 110_000
T4            COMMIT
T5                                        Change price = 120_000
T6                                        COMMIT
-----------------------------------------------------------------
Final result: price = 120_000; A's update of 110_000 is gone.
~~~

Sometimes a later change is **permitted** to overwrite an earlier one, such as under a “last write wins” business policy. However, when these are two independent concurrent operations, silent overwriting usually causes data loss without either party knowing.

JPA supports **optimistic locking**, typically via `@Version`, to detect situations where data was modified between the time it was read and the time it is updated. Instead of locking the record immediately on read, the application tracks a version and checks that **the version at write time must still match the version that was read**. If they do not match, the transaction is notified of a conflict and must decide to reload, merge data, or retry in a controlled manner.

This lesson covers:

- Where lost updates occur in JPA, from the database to the persistence context and the user interface.
- Why `@Transactional` or an UPDATE statement with a row lock **does not necessarily** prevent lost updates in every design.
- The `@Version` mechanism and conditional versioned updates; detecting conflicts at flush/commit.
- The difference between updating the same field and updating different fields; dirty checking, merge, and stale state.
- Limitations of native SQL, JPQL bulk updates, caching, automatic retries, and updates spanning multiple tables.
- How to coordinate repositories/services/APIs, handle HTTP conflicts, idempotency, and test with two real transactions.

## 1. What is a lost update?

A *lost update* is the phenomenon where a valid committed change is later **overwritten by another operation using stale data**, causing the effect of the first change to disappear from the final state.

Reward points balance example:

~~~text
Initially: points = 100

A reads 100, adds 20 -> wants to write 120
B reads 100, subtracts 30 -> wants to write 70

A writes 120 and commits.
B writes 70 and commits.

Correct result under two sequential operations should be 90,
but the final result is 70.
=> A's +20 is lost.
~~~

The mistake lies in the **read → compute in Java → write back an absolute value** pattern when the initial value may have changed.

### Another form: editing forms

Two users read the same shipping address:

~~~text
T0:
  recipientName = "An"
  phone = "090..."
  address = "Old address"

A edits phone.
B edits address on the old form.
~~~

If B submits **the entire old object** and the server applies all fields, B may accidentally restore the old phone number, erasing A's update. This case involves not only an arithmetic calculation but also how the API **merges data from forms/DTOs**.

### Lost update differs from “cannot read uncommitted changes”

A transaction reading old data is not necessarily a bug. The bug occurs when it **uses that old data to write a result that is no longer valid**, usually without detecting that another change occurred.

Not every case of two UPDATEs is a lost update. If A and B intentionally set a state one after another and policy requires the later command to win, that can be valid semantics. You must determine the **business intent** before choosing a concurrency mechanism.

## 2. Sequence of a lost update without @Version

Suppose we have a table:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL
);

INSERT INTO accounts(id, balance)
VALUES (1, 100.00);
~~~

The application executes:

~~~java
Account account = em.find(Account.class, 1L);
BigDecimal newBalance =
    account.getBalance().add(new BigDecimal("20.00"));
account.setBalance(newBalance);
~~~

With two transactions both reading `100.00`, absolute-value update SQL may look roughly like:

~~~sql
UPDATE accounts
SET balance = 120.00
WHERE id = 1;
~~~

and:

~~~sql
UPDATE accounts
SET balance = 70.00
WHERE id = 1;
~~~

When both are allowed to commit depending on isolation/DBMS, the UPDATE that writes later determines the final value. A predicate with only `WHERE id=1` does not express **“I am modifying based on the version I read.”**

### Timeline

~~~text
DB: balance = 100

Transaction A                    Transaction B
------------------------------   --------------------------------
BEGIN                            BEGIN
SELECT balance -> 100             SELECT balance -> 100
Compute 100 + 20 = 120            Compute 100 - 30 = 70
UPDATE balance = 120
COMMIT
                                 UPDATE balance = 70
                                 COMMIT

DB: balance = 70
~~~

This is a scenario that can occur in a DBMS/configuration that allows a later update to overwrite a value computed from an old snapshot. Some isolation levels or DBMSs may detect a write conflict and force the second transaction to roll back. **Do not conclude that every database at every isolation level will always allow this timeline to commit both.**

## 3. Why distinguish concurrency from transactions?

A transaction ensures that a group of operations has database commit/rollback semantics. It **does not automatically decide the policy for handling two transactions that both read and modify stale data**.

| Concept | Problem it addresses |
| --- | --- |
| Atomicity | A unit of work commits or rolls back according to transaction semantics |
| Isolation | How transactions see and affect one another |
| Optimistic locking | Detecting concurrent changes using a version/condition |
| Pessimistic locking | Requesting a database lock to coordinate concurrent access |
| Validation | Whether input values are valid under business rules |
| Idempotency | Whether a retried request is executed twice |

Example:

~~~java
@Transactional
public void changeBalance(...) {
    Account a = repository.findById(...).orElseThrow();
    a.setBalance(...);
}
~~~

This is **a transaction**, but you cannot infer that it is protected against lost updates if the entity is unversioned and isolation does not prevent the corresponding conflict type.

### Transaction rollback on error does not mean an error will occur

If the DB/provider does not detect a lost update, both transactions may return successfully with no exception for Spring/JTA to roll back. You must design **a concurrency detection condition**, not just put try/catch around commit.

## 4. Example model: product inventory management

Consider the Product entity:

~~~text
products
-------------------------------------------------------
id | tenant_id | sku | name | price | stock | version
~~~

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    name VARCHAR(160) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    stock INTEGER NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_product_tenant_sku
        UNIQUE (tenant_id, sku),
    CONSTRAINT ck_product_price
        CHECK (price >= 0),
    CONSTRAINT ck_product_stock
        CHECK (stock >= 0)
);
~~~

`version` is a persistent attribute managed under the optimistic locking strategy; it is not an order number, nor is it an edit timestamp from the client.

### Entity with @Version

~~~java
package com.example.shop;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(nullable = false, length = 80)
    private String sku;

    @Column(nullable = false, length = 160)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private int stock;

    @Version
    @Column(nullable = false)
    private Long version;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public int getStock() {
        return stock;
    }

    public Long getVersion() {
        return version;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must be non-negative");
        }
        this.price = newPrice;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Name must not be blank");
        }
        this.name = newName.strip();
    }

    public void decreaseStock(int quantity) {
        if (quantity <= 0 || stock < quantity) {
            throw new IllegalArgumentException(
                "Invalid quantity");
        }
        this.stock -= quantity;
    }
}
~~~

Java 17+ example with the `jakarta.persistence` namespace. Price uses `BigDecimal` instead of `double`. The `version` field is managed by the provider; **do not expose a public setter for clients to increment or set the version themselves**.

### Why have both CHECK(stock >= 0) and @Version?

They are two different layers of protection:

- `CHECK(stock >= 0)` prevents negative values at the database level.
- `@Version` detects that the version changed when a transaction attempts to write from stale state.

Constraints do not replace optimistic locking, and optimistic locking does not replace all DB data constraints.

## 5. How does @Version change SQL UPDATE?

When Product#10 has:

~~~text
price = 100000
version = 7
~~~

and a transaction edits the price:

~~~java
Product p = em.find(Product.class, 10L);
p.changePrice(new BigDecimal("120000.00"));
~~~

On flush, the JPA provider may generate SQL essentially like:

~~~sql
UPDATE products
SET price = 120000.00,
    version = 8
WHERE id = 10
  AND version = 7;
~~~

In practice, the SQL may update additional persistent columns, use bind parameters, and follow dialect-specific syntax:

~~~sql
UPDATE products
SET price = ?,
    version = ?
WHERE id = ?
  AND version = ?;
~~~

**The key point is the condition checking the old version.**

### How conflicts are detected

If the DB still has version=7:

~~~text
UPDATE affects 1 row
provider accepts the write,
new version = 8
~~~

If another transaction already raised the version to 8:

~~~text
WHERE version = 7 no longer matches
UPDATE affects 0 rows
provider detects stale version
=> optimistic locking conflict
~~~

Depending on the provider/transaction boundary, the application may receive `OptimisticLockException` or a framework-wrapped/translated exception at flush or commit.

### What role does Version play?

`@Version` is a **signal that someone else has written a change**, not a mechanism to prevent others from reading. Transactions can still read the same row; when updating, at least one side must handle a conflict if both are based on the same initial version.

## 6. Two transactions reading version=7

~~~text
Initially:
  Product#10.price = 100000
  Product#10.version = 7

Transaction A                          Transaction B
------------------------------------   ---------------------------------
BEGIN                                  BEGIN
SELECT Product -> price=100k, v=7      SELECT Product -> price=100k, v=7
changePrice(110k)                      changePrice(120k)
FLUSH:
  UPDATE ... WHERE version=7
  1 row, DB version -> 8
COMMIT
                                       FLUSH:
                                         UPDATE ... WHERE version=7
                                         0 rows because DB version=8
                                       CONFLICT
                                       ROLLBACK

Committed result:
  price = 110000
  version = 8
  B is notified of an update conflict.
~~~

The actual order may differ: B might flush before A; a transaction might wait on a row lock; the provider/DBMS might report the conflict at commit rather than immediately at update. **The essence is that two stale writes with the same version cannot silently overwrite each other through a version-aware write path.**

### Who gets priority?

Optimistic locking **does not pick employee A or B by role, transaction age, or when they opened the form**. It only determines which operation updated the version successfully and which became stale. If the business requires prioritizing one data source over another, that is a separate rule that must be designed in the service/API.

### Is SELECT ... FOR UPDATE needed when using @Version?

Not required. Optimistic locking typically shines when **conflicts are rare**, because it avoids holding a long database lock from the moment the user reads until they update. In exchange, the application must handle conflicts when they occur.

## 7. What does “optimistic” mean?

*Optimistic concurrency control* assumes that **most transactions will not modify the same data at the same time**.

Workflow:

~~~text
1. Read Product + current version.
2. Allow the application to process without holding long-lived exclusive locks.
3. On write, verify that the read version is still valid.
4. If valid: write and increment version.
5. If not: report conflict, roll back/retry/merge according to business rules.
~~~

Benefits:

- No need to hold row locks for the entire time a user keeps a form open.
- Well suited for CRUD and low-contention business workflows.
- Detects concurrent modifications explicitly.
- Relatively straightforward to expose the version in HTTP APIs to prevent stale form overwrites.

Trade-offs:

- Under high contention, a fraction of transactions must roll back.
- Users may need to resolve conflicts.
- Automatic retries are not always safe.
- Native/bulk write paths outside JPA must adhere to the version protocol.

## 8. Managed entities and dirty checking

With an `EntityManager` inside a transaction:

~~~java
em.getTransaction().begin();

Product p = em.find(Product.class, 10L);
p.changePrice(new BigDecimal("130000.00"));

em.getTransaction().commit();
~~~

In `RESOURCE_LOCAL`, the provider can detect that the managed Product has changed and flush a version-aware UPDATE before commit. Calling `em.merge(p)` is not necessary when `p` is already managed.

### Distinguishing four points in time

| Point in time | What happens |
| --- | --- |
| `find()` | Entity becomes managed, carrying the read state/version |
| Setter/domain method | Modifies the Java object in the persistence context |
| `flush()` | Synchronizes SQL UPDATE and checks version when the provider executes the write |
| `commit()` | Ends the transaction; may trigger flush and concurrency/constraint errors |

### Do not infer “setter succeeded = DB update succeeded”

~~~java
p.changePrice(newPrice);
return "OK";
~~~

If the transaction has not committed yet, calling a setter does not guarantee the result is persisted. An optimistic conflict may only be detected at flush/commit outside the method, especially when using Spring/JTA.

## 9. Conflicts can appear at flush or commit

Resource-local example:

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = em.find(Product.class, productId);
    product.changePrice(newPrice);

    em.flush();    // Optimistic conflict may be detected here.
    tx.commit();   // Or the error may appear at commit.

} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

`flush()` can help detect conflicts earlier before the service takes the next step, but it **is not commit**. A commit can still fail after flush due to other constraints, rollback-only transactions, resource failures, or subsequent concurrency conditions.

### Why not catch the error and continue the old transaction?

After an optimistic conflict, the transaction usually must roll back. `OptimisticLockException` typically marks the transaction rollback-only under JPA rules. The persistence context may also hold state out of sync with the database.

Avoid:

~~~java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    // Only log and continue calling em.persist(...) and commit.
}
~~~

**Recommended approach:** roll back the failed transaction, close/clear the context according to lifecycle management, and then decide whether the user needs to reload or whether the application is allowed to retry in a **new transaction**.

## 10. What data types does @Version use?

JPA supports a specified set of version types, commonly integers and certain temporal types:

~~~java
@Version
private Long version;
~~~

or:

~~~java
@Version
private Integer version;
~~~

Some models use `java.sql.Timestamp` as the version. Spec versions/providers may have different type compatibility rules; when portability is needed, **`Long`** is usually a clear choice.

### Numeric version vs. timestamp version

| Type | Advantages | Limitations |
| --- | --- | --- |
| Long/Integer | Sequential increment, exact comparison | Requires consistent provider/DB management |
| Timestamp | Can help inspect modification time | Depends on clock precision, DB/provider, and mapping |

Do not use a client clock or a regular `updatedAt` field as a “safe version” without a compare-and-swap protocol enforced at the database.

### Who may modify the version?

**The provider or a unified DB protocol** must manage the version. The application should not do:

~~~java
product.setVersion(product.getVersion() + 1);
~~~

to “solve optimistic locking.” Manually changing the version on a managed entity can break the check mechanism or cause provider errors.

## 11. Does @Version need to be part of the primary key?

No. For example:

~~~text
id       = 10
version  = 7
~~~

- `id` identifies the entity identity.
- `version` identifies the generation/state snapshot on which the write is based.

SQL UPDATE typically uses **both id and version** in the predicate:

~~~sql
WHERE id = ? AND version = ?
~~~

When the version increments, the Product identity remains Product#10. Do not arbitrarily include version in entity identity `equals/hashCode`, because the version changes during a managed entity's lifecycle.

## 12. Do updates to two different attributes still conflict?

Example:

~~~text
Product#10, version=7
  name  = "Java Handbook"
  price = 100000

A changes name to "Java Persistence Handbook".
B changes price to 120000.
~~~

With **entity-level version** optimistic locking, both modify the same Product#10.

~~~text
A UPDATE -> version 8.
B is still holding version 7 -> conflict.
~~~

### Why block even when fields differ?

`@Version` typically protects **the entity's persistent state as a unit**, not just an individual modified column. There can be invariants spanning multiple fields, so two “different-column” updates may still need coordination.

### Should automatic merging be allowed?

It depends on the business rules. If `name` and `price` are truly independent, an API can:

1. Load the new version.
2. Determine which fields A changed.
3. Check whether the fields B wants to modify were changed by anyone else.
4. Re-apply safe changes onto the new state.
5. Commit a new transaction.

You cannot assume all different-field changes are safe to merge. For example, `discount` and `price` are different fields, yet together they determine the amount the customer pays.

## 13. Does @DynamicUpdate solve lost updates?

Hibernate has a `@DynamicUpdate` extension, which can make SQL UPDATE include only columns detected as dirty in the SET clause:

~~~java
@org.hibernate.annotations.DynamicUpdate
@Entity
public class Product {
    // ...
}
~~~

This is a **Hibernate-specific feature**, not portable JPA.

It can reduce the number of columns in an UPDATE and limit some unintended overwrites when unversioned. However:

- Two transactions editing **the same column** can still lose updates.
- Changes to different columns can violate shared invariants.
- An explicit conflict-detection strategy is still needed if silent overwrites are unacceptable.
- Behavior depends on provider dirty tracking, generated SQL, and mapping.

**Do not treat `@DynamicUpdate` as a replacement for `@Version`.**

## 14. Transaction isolation and lost updates

JPA does not mandate a fixed isolation level for every persistence unit. The database/transaction manager determines READ COMMITTED, REPEATABLE READ, SERIALIZABLE, or another mechanism.

### READ COMMITTED

In many DBMSs, READ COMMITTED allows a transaction to read committed values and compute a result in Java; when it executes an UPDATE, if the query uses only the PK and does not check version, it can overwrite a value computed from stale state.

However, exact behavior still depends on row locking, UPDATE timing, and the DBMS.

### REPEATABLE READ / Snapshot isolation

These modes can help reduce certain anomalies, and some DBMSs reject concurrent writes to the same row instead of allowing silent lost updates. However, isolation level names do not fully describe exact semantics across every engine.

### SERIALIZABLE

Serializable requires the outcome of committed transactions to be equivalent to a valid serial execution order; the DBMS may force a transaction to roll back with a serialization failure. However, this comes with contention costs, and the application must retry properly.

### Reference table

| Mechanism | Same-row lost update | Notes |
| --- | --- | --- |
| READ COMMITTED without version | Can occur | Depends on read/write pattern and DBMS |
| REPEATABLE READ | DBMS-dependent | May detect write conflicts or have different semantics |
| SERIALIZABLE | Should not commit non-serializable history | Can roll back and require retry |
| `@Version` | Detects stale entity updates via version-compliant write paths | Does not automatically protect bulk/native writes |
| `PESSIMISTIC_WRITE` | Coordinates access with DB locks | Can wait, time out, or deadlock |
| Atomic conditional SQL | Prevents specific race classes | Must design complete business predicates |

**Do not switch the entire application to SERIALIZABLE just to avoid designing conflict handling.** Choose the strategy suited to each operation and workload.

## 15. An UPDATE's row lock does not replace versioning

Transactional DBMSs typically use locking or conflict detection for UPDATE statements. But if the logic is:

~~~text
READ balance = 100
COMPUTE 100 + 20 = 120 in Java
...
UPDATE balance = 120
~~~

then having the UPDATE wait for a lock to be released does not mean **the value 120 was recomputed** from the database after the lock was granted.

SQL like:

~~~sql
UPDATE accounts
SET balance = balance + 20
WHERE id = 1;
~~~

is fundamentally different from:

~~~sql
UPDATE accounts
SET balance = 120
WHERE id = 1;
~~~

The first tells the database to update **based on the current value at execution time under DBMS locking/semantics**; the second sets an absolute value computed from a potentially stale Java snapshot.

### When is atomic SQL appropriate?

For counters, stock quantities, or pure increments, a conditional UPDATE can be simpler and more efficient than loading an entity and adding in Java.

However, if the business logic must check multiple fields, record audits, emit domain events, maintain optimistic versions, and use the managed entity afterward, all of those effects must be fully designed.

## 16. Atomic decrement: an example of safer inventory reservation

Instead of:

~~~java
Product p = em.find(Product.class, id);
if (p.getStock() >= quantity) {
    p.decreaseStock(quantity);
}
~~~

and assuming no competing transactions exist, you can use a conditional SQL statement:

~~~sql
UPDATE products
SET stock = stock - :quantity,
    version = version + 1
WHERE id = :productId
  AND tenant_id = :tenantId
  AND stock >= :quantity;
~~~

In a suitable DBMS, this conditional operation avoids naive check-then-act races on stock when multiple UPDATEs contend for the same row.

Result:

~~~text
affectedRows = 1 -> stock decremented.
affectedRows = 0 -> no matching row or insufficient stock.
~~~

### Distinguish the causes of 0 rows

Do not return “out of stock” when the row ID does not exist or belongs to another tenant. An API can return a generic message to avoid resource leakage, or check separately according to authorization policy. Crucially, **do not omit the tenant predicate**.

### Why increment version in SQL?

Native SQL does not automatically trigger the `@Version` mechanism of managed JPA entities. Incrementing version helps other JPA update paths holding an old version detect that the row changed, provided they follow the same version protocol.

### Be careful with the persistence context

If Product#10 was already loaded via `em.find()`, after a native UPDATE the managed object may still hold stale stock/version values. You must `refresh()`, `clear()`, or design to avoid using stale state within the same transaction.

## 17. Manual check-and-set version in SQL

If an API wants to update only when the client provides an expectedVersion:

~~~sql
UPDATE products
SET price = :newPrice,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND version = :expectedVersion;
~~~

This is a version-based **compare-and-swap**:

- Row matches ID, tenant, and expectedVersion: update succeeds.
- Version has changed: UPDATE affects 0 rows.
- Row does not exist / does not belong to tenant: also affects 0 rows.

The service must define how to distinguish 404/403/409 according to security and business policies.

### Why check version in SQL instead of only in Java?

Incorrect:

~~~java
if (product.getVersion().equals(expectedVersion)) {
    // After the check, another transaction may commit.
    updateDatabaseWithoutVersionCondition();
}
~~~

Between the check and the UPDATE there can be a **time-of-check-to-time-of-use race**. The version condition must be enforced **within the write operation itself** or through JPA's versioned entity update mechanism.

### Use @Version or hand-written CAS?

When working with managed entities and dirty checking, `@Version` is usually the clear JPA choice. When a business operation uses atomic bulk SQL, apply the version condition manually and synchronize the persistence context. Do not mix the two mechanisms without defining who owns state.

## 18. Spring @Transactional and @Version

Example Spring service:

~~~java
package com.example.shop;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import java.util.Objects;

@Service
public class ProductAdminService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void changePrice(
            long tenantId,
            long productId,
            BigDecimal newPrice) {

        Product product = em.find(
            Product.class, productId);

        if (product == null
                || !Objects.equals(
                    product.getTenantId(), tenantId)) {
            throw new IllegalArgumentException(
                "Product not found in tenant");
        }

        product.changePrice(newPrice);

        // No need for merge if product remains managed.
        // The provider will flush/version-check before commit.
    }
}
~~~

In this example, Spring's `@Transactional` creates or joins a transaction when the method is invoked through proper transaction management (typically via a proxy).

**Having a transaction without the expectedVersion from when the user opened the form** can still fail to protect against **stale form updates minutes apart**. Reason: each HTTP request typically opens a new transaction, loads the fresh Product, and updates the latest version; the server does not know that the client was looking at older data beforehand.

This issue is covered specifically in the API concurrency section.

## 19. Two forms of stale state to distinguish

### A. Two concurrently open transactions

~~~text
Transaction A: find Product(version=7)
Transaction B: find Product(version=7)
A commits version=8
B commits -> optimistic conflict
~~~

`@Version` on managed entities helps detect conflicts along version-aware write paths.

### B. Two form edits across multiple requests

~~~text
GET /products/10
  -> Client A receives version=7
  -> Client B receives version=7

Client A PUT /products/10 price=110k
  -> New service tx finds Product(version=7)
  -> commits version=8

Client B PUT /products/10 price=120k
  -> New service tx finds Product(version=8)
  -> commits version=9
~~~

If the server **does not receive/check the version B saw at GET**, B's request can still succeed because it just loaded the new entity at version=8. `@Version` only controls state within the new transaction from the moment the server loads it; it does not automatically remember **the client's version history**.

### Solution

The API must pass and verify **expectedVersion**, or use HTTP conditional requests such as `ETag`/`If-Match` under a clearly designed protocol.

**This is a critical distinction:** `@Version` at the database and optimistic concurrency across a multi-request UI editing session must **be connected through the API contract**.

## 20. DTO with expectedVersion

Read DTO:

~~~java
package com.example.shop.api;

import java.math.BigDecimal;

public record ProductView(
        Long id,
        String name,
        BigDecimal price,
        Long version) {
}
~~~

Example JSON response:

~~~json
{
  "id": 10,
  "name": "Java Handbook",
  "price": 100000.00,
  "version": 7
}
~~~

Update DTO:

~~~java
package com.example.shop.api;

import java.math.BigDecimal;

public record ChangePriceRequest(
        BigDecimal newPrice,
        Long expectedVersion) {
}
~~~

Client sends:

~~~json
{
  "newPrice": 110000.00,
  "expectedVersion": 7
}
~~~

### Do not trust a self-declared version as an authorization check

Version is an **update precondition**, not an authorization token. The API must still verify that the user is authorized to edit the tenant's Product. A client can guess or tamper with a version, so without access control, version does not protect data.

## 21. Checking expectedVersion in the service

An approach using managed entity + `@Version`:

~~~java
@Transactional
public void changePrice(
        long tenantId,
        long productId,
        ChangePriceRequest request) {

    if (request == null || request.expectedVersion() == null) {
        throw new IllegalArgumentException(
            "Missing expectedVersion");
    }

    Product product = em.find(Product.class, productId);
    if (product == null
            || !Objects.equals(
                product.getTenantId(), tenantId)) {
        throw new ProductNotFoundException(productId);
    }

    if (!Objects.equals(
            product.getVersion(),
            request.expectedVersion())) {
        throw new ProductConflictException(
            "Product was updated by another transaction");
    }

    product.changePrice(request.newPrice());
}
~~~

`ProductNotFoundException` and `ProductConflictException` are custom exceptions defined by the application. Assume the method sits inside a service using a transaction-bound EntityManager with the corresponding DTO and `Objects` imports.

### Can a race occur after the Java version check?

Yes, it can:

~~~text
T1: em.find Product(version=7)
T2: check request.expectedVersion=7 -> matches
T3: another transaction commits version=8
T4: service updates price and flushes
~~~

However, if `Product` remains a **managed entity with `@Version`**, the UPDATE at T4 will check `version=7` and detect the conflict. Therefore, you need **both the client's expectedVersion check** and the **version-aware write at the database** to protect the two different time windows.

### Do not catch an exception and return HTTP success

Custom conflict exceptions are usually unchecked so that the transaction rolls back under default Spring configuration. Mapping exceptions to HTTP responses should happen outside the appropriate transaction boundary. Do not catch a conflict and commit as if the update succeeded.

## 22. OptimisticLockException and framework exceptions

JPA defines `jakarta.persistence.OptimisticLockException` for optimistic locking conflicts.

In a Spring application, the exception may be translated into Spring `DataAccessException` subclasses such as `ObjectOptimisticLockingFailureException` or wrapped by an exception at the transaction boundary, depending on the stack and detection point.

Do not write code expecting only a single exception class across all providers:

~~~java
try {
    updateSomething();
} catch (OptimisticLockException ex) {
    // Guaranteed to catch every conflict?
}
~~~

If the conflict occurs when the transaction manager commits **after the service method has returned**, a try/catch inside the service method will not catch that error.

### Three exception categories to distinguish

| Error | Nature |
| --- | --- |
| Validation/business conflict | Request violates rules or cannot be accepted |
| JPA optimistic conflict | Versioned data changed during the write |
| Serialization/deadlock conflict | DB isolation/locking prevents transaction commit |

All three can cause a request to fail, but their retry strategies and user-facing messages differ.

### User-facing message

Instead of returning a technical message containing SQL and table names:

> The product was modified since you opened the page. Please reload the data and review before saving again.

This presents the conflict at the business level without leaking infrastructure details.

## 23. HTTP API: 409 Conflict and 412 Precondition Failed

There are two common ways to represent optimistic concurrency in HTTP:

1. The JSON request carries `expectedVersion`, and the service returns **409 Conflict** when the current state does not match.
2. The server issues an **ETag**, and the client sends `If-Match` on PUT/PATCH; if the precondition fails, the server typically returns **412 Precondition Failed**.

These are HTTP/API design choices; JPA does not generate those status codes automatically.

### Example GET with ETag

~~~http
GET /api/products/10 HTTP/1.1
Authorization: Bearer ...
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-10-v7"

{
  "id": 10,
  "name": "Java Handbook",
  "price": 100000.00
}
~~~

### Conditional PUT

~~~http
PUT /api/products/10 HTTP/1.1
If-Match: "product-10-v7"
Content-Type: application/json

{
  "price": 110000.00
}
~~~

The server checks the corresponding resource/version. If the current version is already 8:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{
  "code": "STALE_PRODUCT_VERSION",
  "message": "Data has changed, please reload."
}
~~~

### Notes on ETag

- ETag is an HTTP representation/resource validator, not a mandatory JPA field.
- If deriving ETag solely from the entity version, you must define cases where the representation depends on other data and caching semantics.
- With `If-Match`, follow HTTP **strong comparison**; do not use a weak ETag (`W/` prefix) and expect strong preconditions to match the same way.
- Do not treat a client-supplied ETag as access permission; authorization remains independent.
- Handle missing preconditions per contract, potentially returning `428 Precondition Required` if the API requires all updates to be conditional.

## 24. Does field-level PATCH prevent lost updates?

Suppose client B sends:

~~~json
{
  "price": 120000.00
}
~~~

instead of sending the entire old Product. This reduces the risk of **overwriting fields the client did not intend to edit**.

However, PATCH **does not solve lost updates on its own** if two clients edit `price`:

~~~text
A PATCH price=110000
B PATCH price=120000 on stale data
~~~

Without a precondition/version check, B can still silently overwrite A's price change.

### Two complementary mechanisms

| Mechanism | Goal |
| --- | --- |
| PATCH only modified fields | Avoid overwriting fields the client did not intend to change |
| ExpectedVersion/If-Match | Detect that the resource changed since the client read it |
| `@Version` on flush | Detect another transaction updating between server read and write |

Good designs typically use **both write-set scoping and concurrency preconditions**, depending on business requirements.

## 25. Detached entities, merge, and lost updates

An entity becomes detached when the EntityManager closes, or upon `clear()` or `detach()`. When calling:

~~~java
Product managed = em.merge(detachedProduct);
~~~

JPA copies the state of the detached entity onto a managed instance. Do not misunderstand `merge()` as “fill in only the fields the client changed.”

### Dangerous scenario

~~~text
T0: Product (name="A", price=100, version=7)

Client X holds detached object version=7.
Client Y updates price=120, DB version=8.

X sends old detached object:
   name="B"
   price=100
   version=7

Service merges entire state.
~~~

If the detached entity's version is preserved properly and the provider applies optimistic checking, merge/flush can detect the stale version and reject it. But if the application **drops the version**, constructs a new entity with default values, bypasses checks, or writes raw SQL, copying stale state can erase Y's updates.

### Do not merge entities constructed directly from requests

Anti-pattern:

~~~java
Product input = objectMapper.readValue(
    requestBody, Product.class);
em.merge(input);
~~~

This obscures critical questions:

- Which fields is the user actually allowed to edit?
- Which fields were omitted from the request?
- Does `null` mean “clear” or “do not update”?
- Which version did the client observe?
- Were tenant/ownership verified?
- Which associations are allowed to change?

A request DTO with explicit fields + `expectedVersion`, updating an **authorized managed entity**, is generally much safer.

## 26. Which instance does merge() return?

Example:

~~~java
Product managedCopy = em.merge(detached);
~~~

`merge()` **returns the managed instance** in the persistence context; the `detached` argument does not become managed itself. If you continue mutating the detached object after merging:

~~~java
em.merge(detached);
detached.changePrice(new BigDecimal("100000.00"));
~~~

subsequent changes on `detached` will not be dirty-checked on the managed copy.

### Can stale version be detected during merge?

Yes, the provider can check the version during `merge` or defer it until `flush`/`commit` depending on the case. Never assume the exception is guaranteed to be thrown **immediately at `em.merge()`**.

### Application rule of thumb

For editing a few fields from a UI, **load managed + verify expectedVersion + apply domain methods** is usually clearer than merging an entire client-supplied object graph.

## 27. Bulk JPQL UPDATE bypasses automatic optimistic checking

Example:

~~~java
int affected = em.createQuery(
        "UPDATE Product p " +
        "SET p.price = :newPrice " +
        "WHERE p.tenantId = :tenant",
        null /* do not use this overload in real code */)
    .executeUpdate();
~~~

The snippet above only illustrates the syntax idea; for a real bulk update use the proper overload below, without passing `null` for `resultClass`.

~~~java
int affected = em.createQuery(
        "UPDATE Product p " +
        "SET p.price = :newPrice " +
        "WHERE p.tenantId = :tenant")
    .setParameter("newPrice", new BigDecimal("150000.00"))
    .setParameter("tenant", tenantId)
    .executeUpdate();
~~~

This is a **JPQL bulk update** acting directly on the database. It is not executed by loading each managed Product and dirty-checking like `product.changePrice(...)`.

Consequences:

- JPA does not automatically ensure each row undergoes `@Version` checking as managed entity updates do.
- Products already managed in the persistence context may retain stale state.
- Per-entity lifecycle callbacks/business logic do not run automatically as with setter operations.
- Version may not increment unless explicitly written into the query or handled by an explicit provider extension.

### When a bulk update needs a version condition

If updating **a single Product** with `expectedVersion`:

~~~java
int updated = em.createQuery(
        "UPDATE Product p " +
        "SET p.price = :newPrice, " +
        "p.version = p.version + 1 " +
        "WHERE p.id = :id " +
        "AND p.tenantId = :tenant " +
        "AND p.version = :expected")
    .setParameter("newPrice", newPrice)
    .setParameter("id", id)
    .setParameter("tenant", tenantId)
    .setParameter("expected", expectedVersion)
    .executeUpdate();

if (updated != 1) {
    throw new ProductConflictException(
        "Unable to update with requested version");
}
~~~

This is a **manual CAS protocol**, not automatic optimistic locking. You must ensure the version uses a suitable numeric type and the query is supported by the DB/provider.

### Synchronizing the persistence context after bulk updates

If a Product entity was already managed, it may still hold the old price/version. Avoid using it for further writes unless you plan to `refresh()`, `clear()`, or simply avoid loading the entity before the bulk update.

## 28. Native SQL and stored procedures can bypass @Version

Example of another procedure:

~~~sql
UPDATE products
SET price = 170000.00
WHERE id = 10;
~~~

If called from JPA:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("update_product_price");
sp.execute();
~~~

then **`@Version` on the Java entity does not automatically inject `AND version = ?` into SQL inside the stored procedure**. The procedure may alter the row without incrementing the version, causing other JPA transactions to miss the change.

### Mandatory convention when multiple write paths exist

If a product is updated via:

- JPA dirty checking.
- JPQL bulk UPDATE.
- Native SQL.
- Stored procedures.
- Another application using JDBC.

then all write paths touching the same row must share a **unified concurrency protocol**. For example:

~~~text
UPDATE business columns
SET version = version + 1
WHERE id = ... AND version = expectedVersion
~~~

or a DB-trigger/lock/rowversion strategy properly designed with the provider. Do not assume that an annotation in one Java application protects SQL executed by all other applications.

## 29. @Version and read-only transactions

A read-only query:

~~~java
Product p = em.find(Product.class, id);
long v = p.getVersion();
~~~

does not normally increment the version. `@Version` detects write conflicts; it does not mean every SELECT increments the version.

With Spring:

~~~java
@Transactional(readOnly = true)
public ProductView findProduct(Long id) {
    // Query DTO or load entity read-only.
}
~~~

`readOnly=true` can affect flush mode and optimizations depending on Spring/provider; it **is not an optimistic locking mechanism replacing `@Version`**.

### Keeping version in read DTOs

If a GET serves data for an edit screen, the response should include `expectedVersion` or an ETag reflecting the appropriate version. If an endpoint only displays a public listing, exposing the version may not be necessary.

## 30. LockModeType.OPTIMISTIC

JPA supports explicit optimistic lock modes:

~~~java
Product p = em.find(
    Product.class,
    productId,
    LockModeType.OPTIMISTIC);
~~~

Or:

~~~java
em.lock(p, LockModeType.OPTIMISTIC);
~~~

`LockModeType.OPTIMISTIC` can instruct the provider to ensure the entity's version is not incompatibly modified by another transaction during the transaction's scope, even if the current operation mostly reads.

### When is it needed?

A use case reads data and relies on it to decide a write **on another entity**. If you want to detect that the read entity itself was modified before commit, an explicit optimistic lock may be appropriate.

### Applicability conditions

- The entity must support versioned optimistic locking appropriately.
- An active transaction is normally required for the lock operation.
- Verification timing may be at flush/commit depending on the provider.

**Do not confuse `OPTIMISTIC` with a physical database row lock like `SELECT FOR UPDATE`.**

## 31. LockModeType.OPTIMISTIC_FORCE_INCREMENT

Another lock mode:

~~~java
Product p = em.find(Product.class, id);
em.lock(p, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
~~~

It requests a provider-managed version increment even when no persistent property was directly modified by the application, under conditions supported by the specification.

### Example: aggregate root and child associations

Suppose PurchaseOrder has multiple OrderLines:

~~~text
PurchaseOrder#10 version=5
  lines: Line#1, Line#2
~~~

An operation modifying only an OrderLine may not automatically increment `PurchaseOrder.version` across every mapping/provider. If the business treats **the entire Order + Lines as one concurrency aggregate unit**, you can consider:

~~~java
em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
~~~

to make Order's version reflect a change that needs aggregate-level protection.

### Do not treat force increment as an automatic solution for every aggregate

Ensure all write paths to `OrderLine` follow the same convention; if a stored procedure modifies Lines without incrementing Order's version, an Order edit screen checking version may still fail to notice the change.

`OPTIMISTIC_FORCE_INCREMENT` incurs an extra write cost and can cause unnecessary conflicts; use it only when business invariants require it.

## 32. PESSIMISTIC_WRITE differs from optimistic locking

With pessimistic locking:

~~~java
Product p = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE);
~~~

The provider requests a write lock in the database according to DBMS semantics, such as a form of `SELECT FOR UPDATE`.

| Criterion | Optimistic (`@Version`) | Pessimistic (`PESSIMISTIC_WRITE`) |
| --- | --- | --- |
| On read | Does not normally hold a long exclusive row lock | May acquire a DB lock |
| When contention is detected | At update/flush/commit | When acquiring lock or updating |
| Application must handle | Version conflicts and retry/merge | Lock waits/timeouts/deadlocks |
| Best suited for | Rare conflicts, CRUD forms | High contention, invariants needing locks |
| Cost | Retries on conflict | Holds locks, reduces concurrency |
| Locking across user form think time | No | Should never hold transactions/locks that long |

### Do not hold pessimistic locks across user form editing

A GET request returns a form, the user keeps it open for 15 minutes, and then submits PUT. Never hold a database transaction and a `PESSIMISTIC_WRITE` lock open for 15 minutes: it causes blocking, timeouts, deadlocks, and resource exhaustion.

For **long-running conversations**, `expectedVersion`/ETag is the appropriate solution in most systems.

## 33. Lost update vs. write skew

Another concurrency anomaly is **write skew**:

~~~text
Rule:
  At least 1 doctor must remain on call.

A reads: B is on call.
B reads: A is on call.

A updates A's row -> OFF.
B updates B's row -> OFF.

Two different rows, both commit,
resulting in zero doctors on call.
~~~

If A and B update **two different entity rows**, each row's version can remain valid. `@Version` on A does not compare against B's version and vice versa.

### Distinction

| Anomaly | Nature |
| --- | --- |
| Lost update | Two concurrent writes on the same state; one change is overwritten |
| Write skew | Two transactions read a shared condition and write different rows, breaking an invariant |
| Dirty read | Reading uncommitted changes of another transaction |
| Non-repeatable read | Re-reading the same row and seeing a different committed value |
| Phantom | Re-running the same predicate query and seeing a changed set of rows |

Solving write skew may require locking a shared row, `SERIALIZABLE` isolation, DB constraints, or redesigning the aggregate/invariant. **Do not expect `@Version` on individual entities to solve all concurrency anomalies.**

## 34. Lost update vs. duplicate requests

A client calls:

~~~text
POST /orders
  -> Server COMMITs the order
  -> Response is lost

Client retries POST /orders
  -> Creates a second order.
~~~

This is an **idempotency** problem, not the same Product being overwritten by a stale transaction.

### Why is @Version not enough?

Two requests can create **two new entities** with two different IDs; neither insert conflicts with the other's version.

Use an idempotency key and a unique constraint, such as:

~~~sql
UNIQUE (tenant_id, request_key)
~~~

and define how the application returns the result of an already-processed request.

### Optimistic conflict retries also need idempotency

If a retried transaction contains **external side effects** (emails, payment charges, message brokers), do not blindly repeat everything. Use transactional outbox/idempotency/compensation according to business scope.

## 35. Should optimistic conflicts be retried automatically?

**Not every optimistic conflict should be retried.**

Two types of tasks:

### A. Tasks that can be safely recomputed

For example, adding points for a unique event, with an idempotency key and logic computed from fresh data:

~~~text
Attempt 1:
  Read points=100, v=7
  Compute +20
  Commit -> conflict
  Rollback

Attempt 2 (new transaction):
  Read points=130, v=8
  Compute +20 -> 150
  Commit succeeds
~~~

If business rules permit retrying and no duplicate side effects occur, you can retry **the entire unit of work in a new transaction** a bounded number of times.

### B. Users manually editing data

Employee B wants to enter a price of 120,000 based on a page showing 100,000. Meanwhile A entered 110,000. If the server automatically retries by loading the new version and blindly writing 120,000:

~~~text
Optimistic conflict -> retry -> write 120000
~~~

then **the purpose of detecting the conflict so the user can inspect A's change is defeated**.

### Rules

- For **machine-recomputable operations**: retry the entire transaction when logic is genuinely safe.
- For **human decisions**: generally return a conflict so the UI displays the changes and asks the user.
- For payments/order creation/external systems: require idempotency and outcome verification before retrying.

## 36. Retries require a new transaction and persistence context

Avoid:

~~~java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    Product again = em.find(Product.class, id);
    again.changePrice(...);
    em.flush();
}
~~~

Because the transaction may already be rollback-only and the persistence context still holds stale error state.

Conceptually sound pattern:

~~~text
for attempt 1..maxRetries:
    Start new transaction
    Use new persistence context
    Read fresh committed data
    Re-check invariants
    Recompute change idempotently
    Try flush/commit
    If conflict:
        rollback
        if retryable and attempts remain -> continue
        else -> report error
~~~

### Spring-specific caveat

If a `@Transactional` method wraps **the entire retry loop**, each iteration may still run inside the same transaction instead of creating a new one. Place the retry loop **outside the transaction boundary**, or use a `TransactionTemplate` / proxy-managed call so each attempt gets its own transaction.

Do not call `Thread.sleep` inside a transaction holding locks or stale context. Backoff, if needed, must occur between attempts.

## 37. How to expose version in API DTOs?

A GET for editing:

~~~json
{
  "id": 10,
  "name": "Java Handbook",
  "price": 100000.00,
  "stock": 10,
  "version": 7
}
~~~

A PUT/PATCH may only need:

~~~json
{
  "newPrice": 110000.00,
  "expectedVersion": 7
}
~~~

### Should clients be allowed to set the new version?

No. Clients only **declare the version they observed**, so the server can compare it against the current version.

Incorrect:

~~~java
product.setVersion(request.version() + 1);
~~~

Correct flow:

~~~text
Client sends expectedVersion = 7.
Server finds current Product and verifies authorization.
Server compares expectedVersion with loaded version.
Server applies domain update on managed entity.
Provider increments/checks version on flush/commit.
~~~

### Can version change on update?

If an operation does not change persistent state, the provider may not execute an UPDATE or increment the version in some cases. Do not treat version as a “Save button click count”; it reflects managed state changes under provider rules.

## 38. Partial updates and avoiding stale full-object overwrites

Suppose a PUT API accepts the full Product DTO:

~~~json
{
  "name": "Java Handbook",
  "price": 100000.00,
  "stock": 10,
  "version": 7
}
~~~

If the client only edits `name` but sends `price`/`stock` from the old form, the service:

~~~java
product.rename(request.name());
product.changePrice(request.price());
// Sets stock from request even though the user never edited it...
~~~

risks writing back stale state if `@Version` is not properly maintained or checks are skipped. Even with `@Version`, sending all fields causes more operations to conflict because the resource version changed.

### Clearer design

- `PATCH /products/{id}/price` endpoint whose request carries only `newPrice` + `expectedVersion`.
- Dedicated endpoints to adjust stock according to business semantics (reserve/release/adjust), without an arbitrary stock setter.
- Separate DTO validation and authorization per operation.
- Allow the UI to display a diff on conflict.

**The same Product can undergo different kinds of changes**; a “replace entire entity” endpoint is not always the best business API.

## 39. A deliberate conflict-merging approach

Suppose:

~~~text
Version 7:
  name="Java Handbook"
  price=100000

A changes name to "Java/JPA Handbook", commits version 8.
B intends to change price to 110000 based on version 7.
~~~

If business rules allow merging two independent fields:

1. B sends both `expectedVersion=7` and **only the price delta**.
2. Server detects current version=8.
3. Server loads the fresh data.
4. Determines that the change since base version 7 was `name`, not `price`. This requires a **base snapshot, change history, or domain logic capable of distinguishing them**.
5. If safe, applies `price=110000` onto the current Product at version=8.
6. Commits the update to version=9 with version checking.

### What if there is no base snapshot?

Knowing only that the client sent `expectedVersion=7` and `currentVersion=8` **is not enough to prove nobody else modified `price`**. There could have been two price changes that coincidentally returned to the old price. For accurate automatic merging, you need a diff/history or explicit business rules.

### Defer the decision to the UI when needed

For sensitive data, the UI can display:

~~~text
You entered:
  price = 110000

Latest data:
  name = "Java/JPA Handbook"
  price = 100000

Choose:
  - Reload and discard changes
  - Confirm applying the new price
~~~

The next confirmation must use **the current version**, never reusing the failed `expectedVersion`.

## 40. A complete service to protect stale forms

Plain JPA `RESOURCE_LOCAL` service example. Domain exceptions are unchecked classes defined by the application:

~~~java
package com.example.shop;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import java.math.BigDecimal;
import java.util.Objects;

public class ProductUpdateService {

    private final EntityManagerFactory emf;

    public ProductUpdateService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public long changePrice(
            long tenantId,
            long productId,
            BigDecimal newPrice,
            long expectedVersion) {

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Product product =
                em.find(Product.class, productId);

            if (product == null
                    || !Objects.equals(
                        product.getTenantId(), tenantId)) {
                throw new IllegalArgumentException(
                    "Product not found");
            }

            if (product.getVersion() == null
                    || product.getVersion() != expectedVersion) {
                throw new ProductConflictException(
                    "Version is no longer valid");
            }

            product.changePrice(newPrice);

            // Check optimistic conflict early if the provider
            // executes UPDATE at flush time.
            em.flush();

            // Do not return success before commit completes.
            tx.commit();
            return product.getVersion();

        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

Because `product.version` is `Long`, comparing it with `long expectedVersion` unboxes `Long` to `long` due to the primitive operand, comparing **values** rather than wrapper object identity. Even so, `Objects.equals(product.getVersion(), Long.valueOf(expectedVersion))` is also readable and avoids mistakes in real code.

### Illustrative custom exception

~~~java
public class ProductConflictException
        extends RuntimeException {

    public ProductConflictException(String message) {
        super(message);
    }
}
~~~

### Returned version value

After a successful flush/commit, the provider may have updated `Product.version`. Different stacks or version strategies update state at different points; if an API needs an exact post-commit ETag/version, verify the behavior of your provider and transaction boundary.

### Do not call this service inside a JTA-managed transaction

The example using `em.getTransaction()` is solely for `RESOURCE_LOCAL`. With a JTA/Spring transaction-managed EntityManager, an external transaction manager handles begin/commit/rollback as shown in the next sections.

## 41. Spring transaction boundary and error mapping

With Spring, a service often only needs:

~~~java
@Service
public class ProductService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void changePrice(
            long productId,
            long tenantId,
            long expectedVersion,
            BigDecimal newPrice) {

        Product p = em.find(Product.class, productId);
        if (p == null || p.getTenantId() != tenantId) {
            throw new ProductNotFoundException(productId);
        }

        if (!Objects.equals(
                p.getVersion(),
                Long.valueOf(expectedVersion))) {
            throw new ProductConflictException(
                "Product has been modified");
        }

        p.changePrice(newPrice);
        // Can flush explicitly if you want errors to surface
        // before the method returns; commit is still handled by Spring.
    }
}
~~~

Assume Spring/JPA/`BigDecimal` imports and custom exceptions are declared.

A controller can map conflicts to:

~~~java
@ExceptionHandler(ProductConflictException.class)
public ResponseEntity<ProblemDetail> conflict(
        ProductConflictException ex) {

    ProblemDetail problem = ProblemDetail.forStatus(409);
    problem.setTitle("Product update conflict");
    problem.setDetail(ex.getMessage());
    return ResponseEntity.status(409).body(problem);
}
~~~

This is Spring MVC-specific, not standard JPA API. For HTTP `If-Match`, use `412` semantics matching preconditions.

### Watch out for commit-time exceptions

If transaction commit happens in an interceptor **after** the service method, a conflict may be thrown outside any try/catch placed inside the method. Controller advice or an appropriate exception-translation layer must recognize the actual optimistic concurrency exceptions of the stack.

### Rollback

Spring normally rolls back when an unchecked exception propagates out of a transactional method. Do not catch an optimistic exception and return success, because the transaction may already be rollback-only.

## 42. Multi-tenancy and optimistic locking

A Product has:

~~~text
id = 10
tenantId = 300
version = 7
~~~

Version cannot replace authorization:

~~~java
Product p = em.find(Product.class, productId);
if (p.getVersion().equals(expectedVersion)) {
    p.changePrice(...);
}
~~~

Without tenant/permission checks, a user who knows an ID and version could modify resources outside their scope.

### Semantically safer query

The application can query Product by both ID and tenant:

~~~java
List<Product> found = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.id = :id " +
        "AND p.tenantId = :tenant",
        Product.class)
    .setParameter("id", productId)
    .setParameter("tenant", currentTenantId)
    .setMaxResults(1)
    .getResultList();
~~~

Only afterward should you check version and specific operation permissions. Even with tenant filtering in the query, define policies for all associations and related data.

### 0 affected rows from CAS can mean several things

If SQL:

~~~sql
UPDATE products
SET price = ?, version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND version = ?;
~~~

returns 0, it could be because:

- The Product does not exist.
- The Product does not belong to the tenant.
- The version changed.
- Another business condition in the WHERE clause was not met.

Do not reveal details about out-of-tenant resources with messages like “Product exists but you lack permission” if system policy requires hiding resource existence.

## 43. Optimistic version and associations

Suppose:

~~~text
Order#10 version=3
  |
  +-- OrderLine#100
  +-- OrderLine#101
~~~

If a transaction only edits the quantity on OrderLine#100, does `Order.version` necessarily increment?

**Do not assume so across all mappings/providers.** Incrementing the root's version can depend on:

- Owning/inverse side of the relationship.
- Operations on collections and child entities.
- Each entity's versioning mechanism.
- Provider-specific optimistic locking behavior.
- Whether the application calls `OPTIMISTIC_FORCE_INCREMENT` or a domain method modifying the root.

### If conflicts must be protected at the Order level

Define every operation changing an OrderLine as modifying the Order aggregate in domain terms:

~~~java
PurchaseOrder order = em.find(
    PurchaseOrder.class, orderId);
em.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT);
// Operate on OrderLines.
~~~

Or design separate versions on child entities and enforce invariants/order totals consistently.

### Do not version every entity unconditionally

Some immutable read models, append-only logs, or rarely modified data may use different concurrency strategies. Choose versioning based on **write operations and invariants that need conflict detection**.

## 44. Impact of caching and the persistence context

The persistence context maintains one managed instance per entity identity:

~~~java
Product p1 = em.find(Product.class, id);
Product p2 = em.find(Product.class, id);

System.out.println(p1 == p2); // true
~~~

However, calling `find()` a second time in the same context does not normally read a fresh database snapshot. If another transaction updated the Product, the old Java object may still hold the old version/price.

### When refresh is needed

~~~java
em.refresh(p1);
~~~

brings database state back into the managed entity according to transaction/provider rules. However:

- Refresh can overwrite pending changes on the entity.
- Refresh does not make uncommitted changes from other transactions visible.
- Refresh does not automatically reconcile user edit decisions.
- After an optimistic conflict that marked a transaction rollback-only, do not treat refresh in the same failed context as a safe recovery.

### Second-level cache

If L2 cache is enabled, the provider needs an invalidation/locking policy compatible with versioned updates. However, native SQL or external applications may bypass invalidation; cache can become stale depending on configuration. Verify cache integration rather than inferring safety from `@Version` alone.

## 45. Flush and clear around bulk updates

A flow:

~~~java
Product p = em.find(Product.class, id);

int affected = em.createQuery(
        "UPDATE Product p SET p.stock = p.stock - 1, " +
        "p.version = p.version + 1 " +
        "WHERE p.id=:id AND p.stock > 0")
    .setParameter("id", id)
    .executeUpdate();
~~~

After the bulk update, `p.getStock()` and `p.getVersion()` may still hold stale state. One way to manage this:

~~~java
em.refresh(p);
~~~

or:

~~~java
em.clear();
Product reloaded = em.find(Product.class, id);
~~~

### Do not call clear before handling pending changes

`clear()` detaches all managed entities and can discard unflushed changes. If pending JPA state must be synchronized before a bulk update:

~~~java
em.flush();
// bulk UPDATE
em.clear();
~~~

but keep in mind that `flush` can send SQL for **the entire context**, not just the Product of interest.

### Do not combine bulk UPDATE and managed updates on the same row without a protocol

If `p` is dirty, bulk-updating the version and then committing later can lead to optimistic conflicts or complicated overwrites. It is better to use **one primary write strategy per operation** and control flush/refresh boundaries.

## 46. Timestamp versions and precision

If an application uses a timestamp as a change signal:

~~~java
@Version
private java.sql.Timestamp version;
~~~

note that:

- The database and Java may differ in fractional-second precision.
- Clocks across nodes/application/database may drift out of sync.
- Timestamp type mapping and generation depend on the provider/DBMS.
- Data updated multiple times within a low-resolution interval may need another mechanism to guarantee distinction.

In many CRUD applications, a `Long version` is easier to reason about and less clock-dependent. If the DB provides `rowversion`/SCN or its own revision mechanism, map it properly per provider and enforce the same protocol across all write paths.

## 47. Testing lost updates with two EntityManagers

A unit test mocking a repository does not prove that the database/provider performs optimistic checks. You need an integration test that creates **two independent persistence contexts**.

Setup:

~~~text
products:
  id=10
  price=100000
  stock=10
  version=7
~~~

Test flow:

~~~text
EM_A / Transaction A             EM_B / Transaction B
------------------------------   ----------------------------------
BEGIN                            BEGIN
find Product#10, v=7             find Product#10, v=7
changePrice(110000)              changePrice(120000)
flush + commit succeeds
                                 flush/commit -> conflict
                                 rollback
~~~

Read the result with a fresh EntityManager:

~~~text
price = 110000
version = 8
No silent overwrite to 120000.
~~~

### Test skeleton

~~~java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    emA.getTransaction().begin();
    emB.getTransaction().begin();

    Product a = emA.find(Product.class, productId);
    Product b = emB.find(Product.class, productId);

    a.changePrice(new BigDecimal("110000.00"));
    b.changePrice(new BigDecimal("120000.00"));

    emA.flush();
    emA.getTransaction().commit();

    try {
        emB.flush();
        emB.getTransaction().commit();
        throw new AssertionError(
            "Expected optimistic conflict");
    } catch (OptimisticLockException expected) {
        if (emB.getTransaction().isActive()) {
            emB.getTransaction().rollback();
        }
    }
} finally {
    if (emA.getTransaction().isActive()) {
        emA.getTransaction().rollback();
    }
    if (emB.getTransaction().isActive()) {
        emB.getTransaction().rollback();
    }
    emA.close();
    emB.close();
}
~~~

This is an **illustrative skeleton**. Real tests must account for the provider wrapping `OptimisticLockException`, throwing at commit rather than flush, or DB isolation reporting a serialization failure; do not catch every `RuntimeException` and conclude the optimistic check worked. On some databases, `emA.flush` may hold a row lock and cause `emB` to block under different interleavings. Set up controlled fixtures, isolation, and transaction timelines.

### Storage-level verification

After both transactions, use a **fresh EntityManager** to read the committed row and verify price/version. Do not inspect via `EM_B`, which is stale after rollback.

## 48. Concurrency tests are not just sequential tests

A test:

~~~java
serviceA.update();
serviceB.update();
~~~

in two transactions with **non-overlapping read times** will not reproduce the case where two transactions both hold the old version. B must read **before A commits**, and write only afterward.

### Two testing approaches

**A. Manually coordinating two EntityManagers** as in the skeleton above:

- Open two transactions.
- Have both read the same version.
- Commit A.
- Flush/commit B.

**B. Using two threads + barrier/latch** when testing actual lock contention/concurrent behavior:

~~~text
Worker A             Barrier             Worker B
BEGIN/find v=7  ---- wait ----     BEGIN/find v=7
                  release
UPDATE/COMMIT                      UPDATE/COMMIT
~~~

For threaded concurrency tests:

- Each thread has its own EntityManager/transaction.
- Connection pool is large enough for two concurrent transactions.
- Configure timeouts to prevent hanging tests.
- Classify optimistic conflicts, deadlocks, and serialization failures by DBMS.
- Never share a single EntityManager across threads.
- Do not use `Thread.sleep(...)` instead of deterministic synchronization primitives.

## 49. Testing stale forms across two HTTP requests

Testing overlapping transactions alone is not enough. You must also test client edits based on an older GET:

1. GET Product#10 → version=7 for A and B.
2. A sends PATCH `newPrice=110000`, `expectedVersion=7` → succeeds, version=8.
3. B sends PATCH `newPrice=120000`, `expectedVersion=7` → **409 Conflict** or **412 Precondition Failed** per API contract.
4. Fresh GET → `price=110000`, `version=8`.

### Why is this test different from the optimistic transaction test?

In step 3, the server typically opens a new transaction and can load Product version=8 **after A has already committed**. If the API does not check `expectedVersion` from the client, JPA `@Version` will not know on its own that B was acting on state from version=7.

This test protects **long-running user edits**, not just short-lived transaction concurrency.

## 50. Testing write paths outside JPA

If the system also has a stored procedure:

~~~sql
UPDATE products
SET stock = stock - 1
WHERE id = 10;
~~~

then you must test that this write path either follows the version protocol or has clearly separated ownership.

A test:

1. `EM_A` reads Product#10 version=7.
2. Native/procedure updates stock and commits.
3. `EM_A` modifies price based on Product version=7.
4. Expect an optimistic conflict **only if the native/procedure also updates version per convention**.

If the procedure does not increment version, the test may allow the write to succeed, proving that **the `@Version` annotation alone does not protect against external writers outside the provider**.

## 51. Common issues and how to handle them

| Symptom | Possible cause | Approach |
| --- | --- | --- |
| Two staff write prices; the later one silently overwrites | No optimistic precondition | `@Version` + `expectedVersion`/`If-Match` |
| `@Version` is present, yet stale forms still save | Server fetches fresh before each update, ignoring client version | Pass/check `expectedVersion` from earlier GET |
| UPDATE affects 0 rows | Version/tenant/business predicate mismatch | Classify conflict/not found per policy |
| `OptimisticLockException` at flush | Entity stale at UPDATE time | Roll back, surface conflict, or safely retry |
| Exception only appears at commit | Provider deferred SQL / transaction boundary | Handle errors at the transaction boundary |
| Continuing with EntityManager after conflict | Transaction rollback-only / context stale | Roll back, use fresh context/transaction |
| Native UPDATE modifies row without incrementing JPA version | Non-JPA SQL does not adhere to versioning | Explicitly check/increment version in SQL |
| Bulk JPQL update misses stale entity | Bypasses per-entity version checking | Conditional bulk CAS or managed updates |
| Managed entity reads old price after bulk | Persistence context out of sync | Deliberate `refresh`/`clear` |
| `@DynamicUpdate` assumed sufficient | Only trims SET columns; does not resolve all conflicts | Use version/invariant protection |
| Two transactions editing different fields still conflict | Version protects entity level | Review domain merge policy, do not blindly bypass |
| Two transactions editing different rows still break shared rule | Write skew, no shared version root | Shared lock/constraint/`SERIALIZABLE` |
| Automatic retry overwrites user decision | Retry applies old absolute value | Return conflict for user confirmation |
| Retrying with same EM after `OptimisticLockException` | Old transaction already failed | Retry in a new transaction |
| Incrementing version via setter | Breaks provider protocol | Let provider/DB protocol manage version |
| Unstable timestamp version | Resolution/clock/mapping issues | Consider numeric version |
| Negative stock despite transactions | Check-then-act without invariant protection | Atomic conditional SQL and constraints |
| Client retry creates two orders | Duplicate request, not lost update | Idempotency key / unique constraint |
| Success response sent before commit, then commit fails | Wrong transaction ownership | Confirm only after transaction succeeds |
| Product in another tenant gets modified | Version used instead of authorization | Verify tenant/ACL independently |
| Mocked unit tests pass, production has lost updates | No DB concurrency verification | Two-context integration tests |
| `PESSIMISTIC_WRITE` causes many timeouts | Long/contended locks | Shorten transactions, consider optimistic |
| L2 cache returns stale data | Out-of-sync invalidation/native writes | Verify cache and version strategy |

## 52. Workflow for handling a versioned update

An API workflow:

~~~text
Client GETs resource
    |
    v
Receives DTO + expectedVersion or ETag
    |
    v
User edits
    |
    v
PATCH/PUT with old precondition
    |
    v
Server verifies identity/tenant/ACL
    |
    v
Loads current managed Product version
    |
    +-- Not found / unauthorized -> error per policy
    |
    +-- Version mismatch -> 409/412, do not write
    |
    v
Applies domain method only for allowed fields
    |
    v
Flush/version-aware UPDATE
    |
    +-- 0 rows / conflict -> ROLLBACK
    |
    v
COMMIT succeeds
    |
    v
Returns updated resource/ETag
~~~

### Indispensable principles

1. Request input must be validated.
2. Authorization/tenant is independent of version.
3. Client version must bind to **the read the user acted upon**, not the state the server just fetched.
4. Database write must still verify version at update time.
5. Do not return success before commit.
6. Conflicts need a meaningful business handling path.
7. Non-JPA write paths must follow the same protocol.
8. Retries must consider idempotency and fresh data.

## 53. When is @Version-style optimistic locking unnecessary?

Not every UPDATE requires loading an entity and using `@Version`:

- An event counter can use atomic `UPDATE counter = counter + 1`.
- An append-only event table can use unique keys/idempotency.
- Operations requiring serialized access on a hot resource can use pessimistic locking.
- Read-only reports that never mutate state may not need `@Version` on read models.
- Tables with their own database concurrency mechanism can use a suitable provider-specific strategy.

Nevertheless, for **business entities with multiple independent updates across transactions**, versioned optimistic locking is a common and clear starting point.

### Do not confuse “not using @Version” with “needing no concurrency design”

Without versioning, you still need a way to prevent lost updates/broken invariants: atomic SQL, constraints, locks, isolation, append-only design, or a proven suitable strategy. **Omitting the annotation does not make contention disappear.**

## 54. Practice exercises

### Exercise 1 — Identifying a lost update

Initially `balance=100`. A adds 20, B subtracts 30; both read 100 initially, then A writes 120 and B writes 70. What is the correct result for two independent operations, and why is 70 wrong?

**Hint:** 90; +20 was overwritten.

### Exercise 2 — Writing version-conditioned SQL

Product#10 has `version=5`. Write an UPDATE setting `price=200000` only if `version` is still 5, while incrementing `version`.

**Hint:** `UPDATE ... SET price=?, version=version+1 WHERE id=10 AND version=5`.

### Exercise 3 — Conflict signals

An UPDATE with `WHERE id=? AND version=?` affects 0 rows. Can you conclude solely that “the version is wrong”?

**Hint:** No; the ID may not exist, the tenant may not match, or another condition may not be satisfied.

### Exercise 4 — Does @Version auto-increment on setter call?

Immediately after `product.changePrice()`, is the version guaranteed to have incremented and the database committed?

**Hint:** No. The provider controls version handling on sync/commit.

### Exercise 5 — Flush and commit

The provider detects `OptimisticLockException` at `em.flush()`. Should you catch it and proceed to commit that transaction?

**Hint:** No; roll back and handle the conflict from a proper transaction/context.

### Exercise 6 — Two different fields

A edits `Product.name`, B edits `Product.price` on the same `version=7`. Why might `@Version` reject B even though the fields do not overlap?

**Hint:** Version protects entity state, not individual columns.

### Exercise 7 — @DynamicUpdate

Can Hibernate's `@DynamicUpdate` alone guarantee that lost updates never happen?

**Hint:** No; two transactions can edit the same field, and multi-field invariants can still be affected.

### Exercise 8 — Transaction vs. concurrency

A method has Spring `@Transactional`, but the entity has no `@Version`. Does that guarantee avoiding lost updates at every isolation level?

**Hint:** No; a transaction boundary is not enough to define conflict detection.

### Exercise 9 — Managed entity

An entity is already managed and modified inside a transaction. Must you call `em.merge(entity)` to get version checking?

**Hint:** No; dirty checking on a managed entity is the normal write path.

### Exercise 10 — Detached form

Two users GET Product at `version=7`. A PUTs and commits `version=8`. B PUTs, and the server simply calls `em.find()` for the fresh `version=8` and writes without checking B's `version=7`. Can a silent overwrite occur?

**Hint:** Yes; you need `expectedVersion` from B's earlier GET.

### Exercise 11 — HTTP conditional update

If a client sends `If-Match: "product-10-v7"` when the resource is already at `version=8`, what is the appropriate HTTP status for the precondition failure?

**Hint:** `412 Precondition Failed`; for conflicts using a body version contract, `409` may be used by design.

### Exercise 12 — PATCH

Does a PATCH sending only the `price` field automatically protect two users editing `price` concurrently?

**Hint:** No; you still need `expectedVersion`/ETag or another conflict mechanism.

### Exercise 13 — Merge

A detached entity has an old `price` and a new `name`. Why should `em.merge(detached)` not be treated as “update only `name`”?

**Hint:** `merge` copies detached state; it does not infer which delta the user intended.

### Exercise 14 — Bulk JPQL

Does `UPDATE Product p SET p.price=:x` automatically perform per-entity version checks and increment `@Version`?

**Hint:** There is no such guarantee as with managed updates; design a bulk CAS or use managed entities.

### Exercise 15 — Native SQL

A procedure updates `stock` without incrementing `version`. Will another JPA transaction holding the old version necessarily detect that `stock` changed?

**Hint:** No; the version protocol must be unified.

### Exercise 16 — Atomic increment

Two transactions each need to increment a counter by 1. Why is `UPDATE counter=counter+1` better than reading `counter` and setting `old+1` for pure accumulation?

**Hint:** The addition executes against DB state at UPDATE time under locking/isolation, avoiding stale absolute assignment.

### Exercise 17 — Multi-row invariant

Two transactions edit two different Doctor rows, leaving nobody on call. Does `@Version` on each Doctor detect this automatically?

**Hint:** Not by default; this is write skew.

### Exercise 18 — Optimistic force increment

A versioned Order has OrderLines. When changing only a Line, why might you consider `OPTIMISTIC_FORCE_INCREMENT` on Order?

**Hint:** To protect invariants at the aggregate root level under the application protocol.

### Exercise 19 — Retry

User B entered `price=120000` from an old form. Should you automatically retry an optimistic conflict by always writing `120000` onto the new version?

**Hint:** Usually no; let the user see and resolve the conflicting change.

### Exercise 20 — Transactional retry

If a transaction fails due to an optimistic conflict, should the next retry use the same EntityManager and old transaction, or a new transaction/context?

**Hint:** A new one; reload state, re-check invariants, and verify idempotency.

### Exercise 21 — Pessimistic lock

Should you hold a `PESSIMISTIC_WRITE` row lock for the entire 30 minutes a staff member keeps a form open?

**Hint:** No; it causes contention and ties up resources.

### Exercise 22 — Version and authorization

A user guesses a valid Product ID and version. Should they be allowed to update if the tenant does not match?

**Hint:** No; version does not replace access permissions.

### Exercise 23 — Two-EntityManager test

How should an integration test prove that version-aware UPDATE rejects an overwrite?

**Hint:** Open two EMs/transactions, have both read the same version before one commits; flush/commit the second and assert conflict, then read the DB with a fresh EM.

### Exercise 24 — Stale HTTP request test

Why is testing two overlapping transactions not enough to protect user forms?

**Hint:** Request B can start a new transaction after A and load the fresh version; you must check `expectedVersion` from the earlier GET.

### Exercise 25 — External changes outside JPA

A JDBC job updates `price` without incrementing `version`. What integration test would you add?

**Hint:** JPA reads the old version, JDBC updates and commits, JPA modifies/flushes; verify that the protocol requires incrementing version to catch the conflict.

## 55. Quick reference table

| Topic | Key understanding / practice |
| --- | --- |
| Lost update | Writing a value from stale state, overwriting another write |
| `@Transactional` | Transaction boundary; does not automatically replace version checking |
| `@Version` | Metadata enabling JPA to verify version on managed entity write paths |
| Version-aware SQL | `UPDATE ... SET version=version+1 WHERE id=? AND version=?` |
| `affected rows=0` | Mismatch on PK/version/tenant/other predicate |
| When conflicts occur | May occur at flush or commit |
| After optimistic conflict | Roll back, use a new transaction/context |
| `ETag`/`If-Match` | Protects stale forms across multiple HTTP requests |
| `409`/`412` | Contract choice; `412` for failed `If-Match` precondition |
| Merging detached | Copies state, not a patch-by-delta |
| Bulk JPQL / Native SQL | Do not automatically perform per-entity optimistic checks like managed updates |
| `@DynamicUpdate` | Optimizes SET columns; does not replace versioning |
| Atomic increment | Computes against DB values when business rules allow |
| `PESSIMISTIC_WRITE` | DB lock, with waiting/timeouts/deadlocks |
| `OPTIMISTIC_FORCE_INCREMENT` | Can increment version to protect an aggregate |
| Write skew | Multi-row invariant; per-row `@Version` is insufficient |
| Retry | Only when business rules/idempotency permit; new transaction |
| Multi-tenancy | Verify permissions separately from `expectedVersion` |
| Integration test | Two EMs read old version, one commits, one conflicts |
| Stale form test | GET version 7, A updates to 8, B sending 7 is rejected |

## Conclusion

**The lost update problem when multiple transactions update concurrently** arises when a write is based on stale state without detecting that another write occurred during the read–write interval. A transaction and a successful setter call are not enough to ensure the last operation does not erase someone else's data. Depending on the DBMS/isolation, the database may catch some conflicts, yet the application needs a concurrency protocol with clear semantics.

In JPA, **`@Version` is the standard optimistic locking mechanism**: the provider updates conditionally on the old version matching, then increments the version; if the row changed, the operation fails with an optimistic conflict rather than silently overwriting. Conflicts can be detected at flush or commit; afterward, you must typically roll back and decide whether to retry or prompt the user to resolve the conflict.

To protect **editing forms across multiple HTTP requests**, do not only place `@Version` on the entity—you must also carry **`expectedVersion` or `ETag`/`If-Match` from GET to PUT/PATCH**, verify the precondition, and keep version-aware writes at the database. Other write paths such as bulk JPQL, native SQL, stored procedures, or JDBC must adhere to the same protocol; single-row versioning also does not replace permission checks, idempotency, constraints, or solutions for multi-row write skew.

The practical principle is **read with a version, update only permitted fields, verify the version on write, commit the entire unit of work, and handle conflicts deliberately**. Designed this way, the system does not promise everyone can update simultaneously without conflict, but it guarantees that important conflicts **are detected rather than silently overwriting data**.
