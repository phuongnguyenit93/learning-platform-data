# Keeping Business Rules from Scattering Across Data Access Code

In the **Application Boundaries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a common design question is: **where should business conditions live when a Java application reads and writes a database?** If conditions are scattered across controllers, services, repositories, SQL queries, and triggers with no clear single owner, they easily drift out of sync whenever requirements change.

However, placing all conditions inside a single Java class is also insufficient: two transactions can both pass the check and then write invalid data under concurrent execution. A proper design distinguishes **where business meaning is defined** from **where invariants are atomically enforced**. Domain models and application services express business decisions; repositories/adapters perform data access; the database protects data and resolves contention under a consistent protocol.

This lesson explains how to establish rule ownership, organize persistence boundaries in Java, use conditional SQL without turning repositories into business-policy arbiters, and test both **business semantics** and **correctness under concurrent requests**.

## 1. The Problem: One Rule, Multiple Inconsistent Copies

Suppose a store only allows reserving items when a product is active, the order quantity falls within an allowed range, and stock is sufficient. Initially the rule is:

> Product must be **ACTIVE**; each order buys **1 to 5** units; inventory must never go negative.

A fast-growing system can accidentally implement this condition in several places:

- Controller A checks `quantity <= 5` before calling the repository.
- Service B only checks `quantity > 0`.
- One repository puts `status = 'ACTIVE'` in a `SELECT` query.
- Another repository updates `available = available - quantity` without checking stock levels.
- A batch job imports orders straight into the database, bypassing service checks.
- A trigger prevents negative stock but knows nothing about the **5 units/order** limit.

When the limit changes to **8 units/order**, updating one spot does not update the others. Users buying via API A may be rejected while the batch job accepts them; or two concurrent requests read sufficient stock and both deduct, driving stock negative.

Common symptoms:

| Symptom | Consequence |
| --- | --- |
| Duplicate `if` checks across controller/service/repository | Unclear which is the authoritative rule; easy to miss spots when editing. |
| Repositories return different results for the same rule | Business paths interpret rules inconsistently or incorrectly. |
| SQL statements packed with business branching | Hard to unit-test pure rules, hard to explain and reuse. |
| Checking only in Java then running unconditional `UPDATE` | Race conditions when data changes between read and write. |
| Only DB `CHECK`/triggers with no clear domain policy | Constraint errors become cryptic business messages; rule changes lack coordination. |
| Web/API queries apply different rules than jobs/consumers | Correctness depends on which entry point is used. |

The root issue is not "Java vs. SQL," but **a lack of clear ownership boundaries and a verifiable rule-change process**.

## 2. Separate Three Questions: What Is the Rule, Who Orchestrates, How Is It Stored?

A practical boundary layout for a Java application assigns these roles:

| Layer / Component | Question Owned | Example |
| --- | --- | --- |
| **Domain model / domain policy** | What is allowed? Which invariants must hold? | "Product is ACTIVE, quantity within limits, never oversell stock." |
| **Application service / use case** | Which steps form one business operation? Where is the transaction boundary? | Read product, check policy, reserve stock, insert order, commit. |
| **Repository port** | What does the business need to read/write, independent of storage? | `findForPurchase(sku)`, `reserveIfUnchanged(...)`. |
| **Persistence adapter** | Which SQL/JDBC/JPA implements the port? | `PreparedStatement`, mapping, checking affected row counts. |
| **Database** | Which data and conflicts must be protected at the write source? | Primary keys, `CHECK`, `UNIQUE`, transactions, conditional updates. |
| **API / controller** | How are requests parsed/validated and responses formatted over the protocol? | Parse JSON, authenticate, map domain errors to HTTP. |

Conceptual dependency diagram:

```text
HTTP / message / batch
         |
         v
Application Service (orchestrates use case, transaction)
         |                            |
         v                            v
Domain Policy / Aggregate       Repository Port
(rules and invariants)               ^
                                     |
                                JDBC/JPA Adapter
                                     |
                                     v
                                  Database
                          (constraints, locks, WAL)
```

You do not need a separate package or class for every box in small applications. What must hold is **dependency direction and ownership**:

- Domain policies **know nothing about** `ResultSet`, `EntityManager`, `DataSource`, HTTP responses, or table names.
- Repository adapters **do not invent** policies like "which customers qualify" inside SQL-only expressions.
- Application services **do not duplicate** the repository's SQL and mapping logic.
- The database enforces data constraints, yet **does not replace** semantics, error messages, and workflows in the application/domain.

This follows the spirit of *separation of concerns*, *hexagonal architecture*, and *domain-driven design*, not a mandate to apply full DDD to every CRUD problem.

## 3. Classify Conditions Before Choosing Where They Live

Not every `if` serves the same purpose. Classification helps keep logic from slipping into the wrong persistence layer.

| Condition Type | Example | Appropriate Owner / Enforcement Point |
| --- | --- | --- |
| **Input format** | Product code non-blank, quantity is an integer. | API boundary/validation; domain still guards invariants if called outside API. |
| **Business rule** | Max 5 units per order, sell only ACTIVE products. | Domain policy/aggregate owns the meaning. |
| **Single-row invariant** | Non-negative stock, status within allowed set. | Database `CHECK` and `UPDATE ... WHERE ...`; domain explains the rule. |
| **Multi-row invariant** | A class holds at most 30 students. | Domain/application defines; DB requires appropriate transactions, locks/constraints. |
| **Uniqueness** | Each `request_id` applies only once. | Use-case policy; `UNIQUE`/PK enforced at database. |
| **Security and authorization** | Users edit only their own orders. | Permission checks at application/security boundary; optional RLS/constraints for defense. |
| **Infrastructure details** | Deadlock retries, parameter binding, DB pagination. | Persistence/transaction adapters and suitable coordination layer. |
| **External integration rules** | Payment must be confirmed before shipment. | Application workflow/domain; supported by outbox/sagas/idempotency. |

**A rule may require enforcement at multiple layers while having a single owner of its meaning.** For example, "do not sell more than available stock" is expressed in the domain and protected in the database via an atomic conditional update and `CHECK` constraint. Having conditions in SQL **does not automatically mean scattered business logic** when SQL is an intentional enforcement of the same invariant.

The difference lies in answering: *Who approves rule changes? Which adapters must change with them? What tests prove every write path still complies?*

## 4. Anti-Pattern: Repository Both Deciding Policy and Writing Data

The Java snippet below illustrates an error-prone structure; **do not use this in production**:

```java
public void buy(String sku, int quantity) throws SQLException {
    try (Connection c = dataSource.getConnection()) {
        // Only this repository knows the max limit of 5.
        if (quantity < 1 || quantity > 5) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        // Reads stock first.
        int available = readAvailable(c, sku);
        if (available < quantity) {
            throw new IllegalStateException("Not enough stock");
        }

        // Fails to re-check conditions at write time.
        try (PreparedStatement ps = c.prepareStatement(
                "UPDATE inventory SET available = available - ? WHERE sku = ?")) {
            ps.setInt(1, quantity);
            ps.setString(2, sku);
            ps.executeUpdate(); // Ignores actual updated row count.
        }
    }
}
```

There are at least four problems here:

1. **Policy hidden in DAO:** if another flow also sells items, it easily uses a different limit.
2. **Missing status check:** inactive products can still have stock deducted.
3. **Check–write gap:** after `SELECT`, another transaction may buy out remaining stock; the `UPDATE` deducts anyway.
4. **Ignoring row count and commit outcome:** if the SKU does not exist, `executeUpdate()` returns 0, unnoticed by the method.

The fix is not simply moving all `if` statements up to the controller while keeping an unconditional `UPDATE`. You must **extract policy out of SQL code while still guarding the write operation at the database**.

## 5. Placing Pure Policy in the Domain

Let us take an illustrative rule: a purchase request must have positive quantity; the product must be active; quantity must fall within the product's allowed range; available stock must cover the reservation.

Represent the data the domain needs with simple Java types:

```java
public record PurchaseRequest(
        java.util.UUID requestId,
        String sku,
        int quantity
) {
    public PurchaseRequest {
        if (requestId == null || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
    }
}

public record ProductSnapshot(
        String sku,
        boolean active,
        int available,
        int minimumPerOrder,
        int maximumPerOrder,
        long version
) {
}
```

Domain policy expresses the **rule** without database dependencies:

```java
public final class PurchasePolicy {
    public void requireReservable(ProductSnapshot product, int quantity) {
        if (quantity <= 0) {
            throw new RuleViolation("INVALID_QUANTITY");
        }
        if (!product.active()) {
            throw new RuleViolation("PRODUCT_NOT_ACTIVE");
        }
        if (quantity < product.minimumPerOrder()
                || quantity > product.maximumPerOrder()) {
            throw new RuleViolation("QUANTITY_OUT_OF_RANGE");
        }
        if (product.available() < quantity) {
            throw new RuleViolation("INSUFFICIENT_STOCK");
        }
    }

    public static final class RuleViolation extends RuntimeException {
        public RuleViolation(String code) {
            super(code);
        }
    }
}
```

Benefits:

- One clear place explains **why** a request is rejected, instead of cryptic SQL constraint errors.
- Can be verified by **database-free unit tests**, fast and focused on business logic.
- Web controllers, consumers, and batch jobs all invoke **the application service using this policy** instead of copying `if` statements.
- When purchase limits evolve, the domain policy is the point of behavioral evaluation; adapters and schemas update if the new rule needs storage changes.

**Limitation to remember:** `ProductSnapshot` is only a **snapshot at read time**. After `requireReservable(...)` passes, another transaction may alter stock or product status. **A sound domain policy alone does not make concurrent writes correct.**

When `minimumPerOrder` and `maximumPerOrder` live in the database, the domain should not run SQL to read them. The repository maps them into `ProductSnapshot`, and the domain decides what those values mean.

## 6. Defining the Repository Port in Domain Language

Instead of letting application services stitch custom SQL together each time, define a port with meaningful operations:

```java
import java.util.Optional;
import java.util.UUID;

public interface ProductRepository {
    Optional<ProductSnapshot> findBySku(String sku);

    // Returns 1 when reservation succeeds; 0 when preconditions no longer hold.
    int reserveIfUnchanged(
            String sku, int quantity, long expectedVersion);
}

public interface ReservationRepository {
    void insertPending(UUID requestId, String sku, int quantity);
}
```

The repository port describes **what operation is needed**, without providing SQL strings, schema names, or HTTP rules. The name `reserveIfUnchanged` reveals that it is **conditional**; the method does not guarantee success merely because an earlier read looked valid.

Depending on complexity, you can return a richer outcome type than a raw row count:

```java
public enum ReserveWriteResult {
    RESERVED,
    CONDITION_NOT_MET
}
```

In real systems, clearly distinguish **no rows updated** from **SQL errors, deadlocks, serialization failures, or lost connections around commit**. A `CONDITION_NOT_MET` result does not let you immediately conclude "out of stock": the product could also have been deactivated, had its version bumped, or been deleted.

A repository port need not be a generic `save(T)` interface when business logic requires an atomic conditional update. A port like `reserveIfUnchanged` surfaces the concurrency contract that a generic `save` can obscure.

## 7. Application Service Owns the Use Case and Transaction Boundary

The application service orchestrates: read snapshot, invoke domain policy, request conditional write, insert reservation, then commit **both writes** or roll back. It does not know SQL column names, yet knows which steps make up the operation and that contention can happen.

Spring example (the interfaces above are backed by repository adapters sharing the same transaction manager):

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public final class PurchaseApplicationService {
    private final ProductRepository products;
    private final ReservationRepository reservations;
    private final PurchasePolicy policy;

    public PurchaseApplicationService(
            ProductRepository products,
            ReservationRepository reservations,
            PurchasePolicy policy
    ) {
        this.products = products;
        this.reservations = reservations;
        this.policy = policy;
    }

    @Transactional
    public UUID reserve(PurchaseRequest request) {
        ProductSnapshot product = products.findBySku(request.sku())
                .orElseThrow(() -> new PurchasePolicy.RuleViolation(
                        "PRODUCT_NOT_FOUND"));

        policy.requireReservable(product, request.quantity());

        int changed = products.reserveIfUnchanged(
                request.sku(), request.quantity(), product.version());

        if (changed != 1) {
            // Do not assume out of stock: data may have changed.
            throw new ConcurrentProductChangeException();
        }

        // If INSERT fails, the transaction must roll back the stock reservation too.
        reservations.insertPending(
                request.requestId(), request.sku(), request.quantity());

        return request.requestId();
    }

    public static final class ConcurrentProductChangeException
            extends RuntimeException {
    }
}
```

To run this pattern in Spring, register `PurchasePolicy` as a bean (e.g., via `@Bean` in configuration) alongside repository adapter implementations. `@Transactional` must be invoked through the transaction management proxy; self-invocation inside the same class may skip the proxy. By default Spring typically rolls back on `RuntimeException`, which covers both exception types shown.

Responsibility boundaries:

- Application service decides **sequence** and preconditions for accepting an operation.
- Domain policy decides **rules**.
- Repository adapters **execute** the reservation and insert in the same transaction.
- The database guarantees atomic updates per SQL semantics and constraints.

This snippet illustrates a single reservation attempt. It is **not yet complete for retries after timeouts/uncertain commits**: production implementations need an idempotent `requestId` protocol, state reconciliation, and duplicate-write prevention. Section 11 covers how to add that without scattering logic across endpoints.

## 8. JDBC Adapter Turns Preconditions Into an Atomic Operation

Suppose PostgreSQL stores product state like this:

```sql
CREATE TABLE inventory (
    sku                TEXT PRIMARY KEY,
    status             TEXT NOT NULL
                       CHECK (status IN ('ACTIVE', 'INACTIVE')),
    available          INTEGER NOT NULL CHECK (available >= 0),
    min_per_order      INTEGER NOT NULL CHECK (min_per_order > 0),
    max_per_order      INTEGER NOT NULL
                       CHECK (max_per_order >= min_per_order),
    version            BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

CREATE TABLE reservations (
    request_id         UUID PRIMARY KEY,
    sku                TEXT NOT NULL REFERENCES inventory(sku),
    quantity           INTEGER NOT NULL CHECK (quantity > 0),
    status             TEXT NOT NULL CHECK (status IN ('PENDING', 'CONFIRMED'))
);
```

After the repository loads a `ProductSnapshot` with `version = 12`, the adapter must re-verify conditions in **the same `UPDATE` statement**:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version
  AND status = 'ACTIVE'
  AND available >= :quantity
  AND :quantity BETWEEN min_per_order AND max_per_order;
```

Here `:name` placeholders illustrate a SQL library supporting named parameters; with standard JDBC, replace them with `?` and bind via `PreparedStatement`. Since `sku` is the primary key, this updates at most one row.

**Why does SQL repeat business conditions if the domain already checked them?** Because the domain checked **a snapshot**, whereas SQL guarantees **at actual write time** that invariants are not violated. `version` guards against stale snapshots; `available >= :quantity` prevents negative stock; `status` and per-order bounds act as the final guard on the write path. These are **two enforcement forms of the same intentional rule**, not two places arbitrarily inventing policies.

A JDBC adapter implementing the update cleanly:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class JdbcStockQueries {
    public int reserveIfUnchanged(
            Connection connection,
            String sku,
            int quantity,
            long expectedVersion
    ) throws SQLException {
        String sql = """
            UPDATE inventory
            SET available = available - ?,
                version = version + 1
            WHERE sku = ?
              AND version = ?
              AND status = 'ACTIVE'
              AND available >= ?
              AND ? BETWEEN min_per_order AND max_per_order
            """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setInt(1, quantity);
            statement.setString(2, sku);
            statement.setLong(3, expectedVersion);
            statement.setInt(4, quantity);
            statement.setInt(5, quantity);
            return statement.executeUpdate();
        }
    }
}
```

This snippet passes `Connection` to illustrate multiple SQL statements **sharing the same transaction**. In a Spring app, the adapter should obtain the transaction-manager-managed connection via `JdbcTemplate` or an equivalent tool rather than calling `dataSource.getConnection()` directly and opening a standalone transaction.

In PostgreSQL under `READ COMMITTED`, when two transactions update the same row concurrently, the second waits and then re-evaluates predicates against the newly committed version once the first finishes. Under higher isolation levels, contention can trigger a **serialization failure** rather than returning 0 rows; adapters/services must classify errors according to DBMS behavior.

Every write path mutating fields that affect purchase eligibility—`status`, `available`, `min_per_order`, `max_per_order`—must **increment `version` under the same protocol**. If a batch job updates limits without bumping `version`, version-based optimistic locking can miss the change. Direct SQL predicates still offer defense-in-depth, yet a consistent system should not rely on one adapter accidentally catching bugs in another writer.

## 9. Interpreting Write Outcomes: Do Not Turn Technical Results Into Guessed Business Verdicts

In the SQL statement above, `executeUpdate()` can return:

| Result | What You Can Conclude | What You Should Not Conclude Yet |
| --- | --- | --- |
| **1 row** | Write conditions held and the row updated within the current transaction. | That the transaction is durably committed, if further steps remain. |
| **0 rows** | No row satisfied **all** predicates when the statement executed. | Specifically whether it was "out of stock", "inactive", or "stale version". |
| **SQLException** | Operation did not complete normally per driver contract. | Always a business error; always certain the transaction did not commit. |

The application service can translate 0 rows into **`PRODUCT_CHANGED`** and ask to reload fresh state. If a specific reason message is needed, re-query the product and run the domain policy to explain; keep in mind this is a **point-in-time diagnosis**, not proof that state remained unchanged since the failed update.

Avoid doing this:

```java
if (repository.reserveIfUnchanged(...) == 0) {
    throw new OutOfStockException(); // Unfounded assumption.
}
```

Return `OUT_OF_STOCK` only when backed by sufficient evidence per the use-case contract. For example, the product might have transitioned to `INACTIVE` or bumped `version` due to a price update. Defining business errors in the application/domain and mapping technical error codes in the adapter prevents controllers from guessing messages based on SQL.

## 10. Multi-Row Invariants Cannot Rely Solely on Pure Policies

Not every rule fits into a single-row `UPDATE ... WHERE`. Consider the rule "every shift must always keep at least one doctor on call." Two transactions both count 2 doctors on call, then each updates a **different doctor's** status to off-duty. Both can commit under snapshot isolation, leaving **0 doctors on call**—*write skew*.

A pure domain policy:

```java
if (onCallCount > 1) {
    allowLeave();
}
```

is right in **meaning**, yet insufficient when two doctors request leave simultaneously. Enforcement options include:

1. **`SERIALIZABLE` transactions** retrying the entire transaction on serialization failures.
2. **Locking a single shared row** representing the shift before counting and updating; every shift writer must follow this protocol.
3. **A counter on a single row** updated via `UPDATE ... SET on_call_count = on_call_count - 1 WHERE on_call_count > 1`, keeping the counter and detail table synchronized in the same transaction.
4. **Alternative constraints or data models** if the rule can be modeled so the database enforces it directly.

Key architectural point: **the domain owns the invariant**, while the concurrency strategy usually lives at the persistence boundary. Application services coordinate transactions; repository adapters know how to lock or issue conditional updates; the database executes isolation.

Avoid stuffing locking algorithms into domain models merely to "keep SQL out of repositories," and avoid burying the "when a doctor can take leave" rule solely inside a stored procedure with no clear model in the rest of the application.

## 11. Idempotency: An Essential Business Condition at the Write Boundary

A reservation request can arrive twice due to double-clicks, client timeout retries, or duplicate broker deliveries. **Two calls with the same operation do not represent two distinct purchase intents.**

With `PurchaseRequest`'s `requestId`, we can state the rule:

> The same `requestId` with the same payload applies at most once; the same ID with a different payload must be rejected.

To enforce this, the design needs:

- A primary key or `UNIQUE(request_id)` in the operation/order table.
- Recording the **processing outcome** and inventory deduction in **the same transaction**.
- On duplicate ID, **reading the committed outcome and comparing payloads** rather than deducting stock again.
- When `COMMIT` ACK is lost, reconciling by `requestId` against an authoritative source before considering retries.
- If using an outbox, writing the publish-intent event in the same transaction; consumers deduplicate by event ID.

In the service snippet from Section 7, `requestId` has a unique key in `reservations`, yet the service **did not check for duplicates before invoking policy/reserving stock**. If `INSERT` throws a duplicate-key error, the transaction rolls back to restore inventory; the adapter or outer orchestration layer must reconcile the prior result. Never simply catch a unique violation and return success without comparing payloads.

One way to clarify the contract splits handling inside the application service:

```text
reserve(requestId, sku, quantity):
    BEGIN
    look up committed outcome for requestId
    if found:
        verify payload matches
        return stored outcome; do not reserve stock again

    read product snapshot and apply PurchasePolicy
    attempt stock reservation via conditional UPDATE / version check
    insert reservation (UNIQUE requestId), outcome, and outbox if any
    COMMIT
    return committed outcome

    on UNIQUE conflict from concurrent request:
        ROLLBACK
        reconcile requestId; assume neither failure nor success without checking
```

Why isn't pre-reading sufficient? Because two concurrent transactions can both observe no row for `requestId` and both proceed. **The database unique constraint** is the decisive arbiter under contention. This does not contradict domain rule ownership: the database enforces uniqueness for a protocol defined by the use case.

## 12. When Using JPA/Hibernate: Avoid Conflating Aggregates with Database Tables

JPA maps entities to tables, yet an ORM entity is **not automatically a good domain aggregate**. You can use JPA entities directly as domain models when rules and boundaries are simple; in complex systems, separating persistence entities from domain models avoids coupling to lazy loading, lifecycle callbacks, and framework internals.

Design options:

| Option | When Suitable | What to Control |
| --- | --- | --- |
| Domain model is also the JPA entity | Compact domain logic aligning well with aggregate boundaries. | Keep rules from scattering across setters, listeners, controllers, and native SQL. |
| Pure domain model, separate persistence entity | Complex domain, multiple adapters, need independent tests. | Added mapping overhead; ensure updates do not drop fields/versions. |
| Repository uses JPQL/SQL for conditional updates | Protects invariants at write time. | Bulk updates can bypass automatic `@Version`; update version explicitly. |
| `@Version` for optimistic locking | Prevents overwriting one entity based on stale version. | Does not automatically protect multi-entity invariants or non-ORM write paths. |

JPA example:

```java
@jakarta.persistence.Entity
@jakarta.persistence.Table(name = "inventory")
public class InventoryEntity {
    @jakarta.persistence.Id
    private String sku;

    private String status;
    private int available;

    @jakarta.persistence.Version
    private long version;

    protected InventoryEntity() {
    }
}
```

On ORM-managed entity writes, `@Version` detects concurrent edits per provider mechanics. However, native SQL or bulk JPQL like `UPDATE InventoryEntity ...` may **not automatically check or increment `@Version`** the way managed entity updates do. When using those paths, specify who updates version and how to sync the persistence context if corresponding entities are managed.

Never let domain policies depend on whether a lazy-loaded attribute happens to be fetched. The domain must receive **all data needed to evaluate rules**, or invoke a domain service coordinated per contract. Repositories own querying and mapping; never use lazy-loading exceptions as business control flow.

## 13. Testing Boundaries to Prevent Scattered Conditions

Testing aims not just for high line coverage, but to expose write paths that bypass rules.

### 13.1. Domain Policy Unit Tests

No database needed to test "active, valid quantity, sufficient stock":

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PurchasePolicyTest {
    private final PurchasePolicy policy = new PurchasePolicy();

    @Test
    void rejectsQuantityAboveMaximum() {
        ProductSnapshot stock = new ProductSnapshot(
                "BOOK-1", true, 20, 1, 5, 12);

        PurchasePolicy.RuleViolation error = assertThrows(
                PurchasePolicy.RuleViolation.class,
                () -> policy.requireReservable(stock, 6));

        assertEquals("QUANTITY_OUT_OF_RANGE", error.getMessage());
    }

    @Test
    void acceptsValidPurchase() {
        ProductSnapshot stock = new ProductSnapshot(
                "BOOK-1", true, 8, 1, 5, 12);
        assertDoesNotThrow(() -> policy.requireReservable(stock, 3));
    }
}
```

Additional tests should cover inactive products, zero/negative quantities, below-minimum quantities, exact-match stock, insufficient stock, and upper boundary values.

### 13.2. Adapter Integration Tests Against a Real Database

Test conditional `UPDATE`s instead of only mocking repositories:

1. Seed a product with `available = 5`, `version = 7`, `status = ACTIVE`.
2. Open **two independent connections/transactions**, letting both read version 7.
3. Have both attempt to reserve 4 units.
4. Let both execute `reserveIfUnchanged(...)` and commit/roll back per outcome.
5. Assert **at most one request succeeded**, stock is non-negative, and final version reflects the winning write.
6. Change `status` or `max_per_order` via a valid write path and verify a request holding the old snapshot cannot silently apply.

Sequential tests never prove concurrency protocols work. Actively interleave two transactions and verify **final committed state**, not merely transient row counts.

### 13.3. Application Service Tests

Verify ordering and transaction outcomes:

- When domain policy rejects, the reservation write is never invoked.
- When conditional update returns 0, no order is recorded and "out of stock" is not assumed without cause.
- When inserting the reservation fails after deducting stock, the transaction rolls back **both changes**.
- When two requests share `requestId`, final state never deducts stock twice.
- When commit succeeded but ACK was lost, reconciliation looks up by ID instead of creating a new request.
- Whether invoked from API or batch, both paths pass through the shared policy.

### 13.4. Contract Tests Across Adapters

If you have a JDBC adapter, a JPA adapter, and a test adapter, all implementations must satisfy the same contract: `reserveIfUnchanged` returns success only when write conditions held, without "inventing" extra policies. A shared contract test suite run against every adapter catches behavioral drift.

**Mocks cannot replace concurrency integration tests.** Mocks fail to reproduce database locks, snapshots, serialization failures, unique constraints, and race conditions.

## 14. Changing Rules and Evolving Schemas Without Breaking the System

Suppose requirements change from "max 5 per order" to "limits depend on product category and promotion campaigns." If the rule sits scattered across five SQL queries and three controllers, some path will almost certainly keep enforcing the old rule.

A controlled change plan:

1. **Specify the new rule with concrete scenarios:** which category has which limit, effective timestamp, and whether existing orders are affected.
2. **Update the domain policy** and unit tests first; if time-bound, define precisely which timestamp serves as the reference.
3. **Review data the domain needs.** Do you need `min_per_order`, `max_per_order`, `policy_version`, or a new policy table?
4. **Design compatible migrations** for old and new app versions running concurrently. For example: add and backfill columns first, deploy code able to read both states, then tighten constraints.
5. **Update DB enforcement boundaries:** conditional updates, constraints/triggers if any, version increments, and batch/job write paths.
6. **Test mixed rollouts:** old and new instances can submit requests simultaneously; a Java-only change will not teach the DB the new policy on its own.
7. **Monitor rejection/conflict rates** post-deploy to spot adapters or clients still applying stale rules.

For pricing or limit rules requiring history, a `version` column on the product row may not explain **why an order was accepted earlier**. Persist the policy version, applied values, or decision facts in business records per audit requirements.

When policy changes take effect on a schedule, specify which **policy version** in-flight requests use and how to prevent a transaction from reading an old policy while applying new data. That is a boundary between **time-dependent business rules** and **transaction protocols**, not merely adding a column.

## 15. Performance and Security Are Not Excuses to Bypass Boundaries

A common reason teams push logic into SQL is wanting to be "faster by avoiding pulling data into Java." That can be valid for certain workloads, yet distinguish carefully:

- **Putting write conditions in SQL** to avoid races and reduce round trips is sound.
- **Putting all business decisions and error messages into isolated, hard-to-test SQL statements** raises change costs and rule-drift risk.
- **Using stored procedures** for complex atomic operations can work when backed by clear APIs/contracts, tests, and consistent definitions in domain/application layers.
- **Splitting one transaction into multiple transactions just to release connections earlier** breaks atomicity; redesign the workflow and recovery mechanism if splitting is desired.

On security, tenant and permission checks must never be mere UI filters. When a repository updates multi-tenant resources, `WHERE` should include ownership/tenant scope while the application service verifies caller authorization per policy. Databases can add **row-level security** when architecture demands it, provided session/connection pool configs prevent tenant context leaks across requests.

Always use `PreparedStatement` or parameter binding, never concatenating raw input into SQL. API validation provides friendly messages; constraints and authorization at the data source prevent corruption if an alternate path bypasses the API.

## 16. Refactoring Roadmap for a Codebase with Scattered Rules

You do not need to rewrite the whole system at once. For a critical business flow, proceed incrementally:

1. **Pick one high-risk invariant**, such as no overselling, no double charging, or no editing shipped orders.
2. **Trace every write path for that workflow:** APIs, consumers, jobs, ops scripts, and integrations; inventory every place permitted to mutate data.
3. **Document the rule and write business tests** establishing expected outcomes independent of current implementation.
4. **Create one domain policy/aggregate method** owning the meaning; route entry points through the shared application service.
5. **Define a repository port with clear semantics;** replace ad-hoc `UPDATE`s with conditional/versioned operations or the chosen locking mechanism.
6. **Add DB constraints and transactions** protecting data even across alternate writers, paired with real-DB concurrency tests.
7. **Remove duplicate old rule copies** once test coverage is solid; avoid keeping two independent decision points out of fear of change.
8. **Observe in production:** track condition errors, version conflicts, transaction rollbacks, retries, and connection hold times.

For zero-downtime systems, coordinate migrations and multi-version rollouts carefully. Crucially, never move an invariant from SQL to Java and **drop the DB constraint before every adapter and job complies with the new protocol**.

## 17. Self-Check Questions

**Question 1.** Given `PurchasePolicy.requireReservable(...)`, why does `UPDATE inventory` still need `WHERE available >= ?`?

Because the policy checks a potentially stale read. The predicate inside the write protects against another transaction modifying stock between read and write.

**Question 2.** Does putting `status = 'ACTIVE'` in SQL automatically violate the rule against scattering business logic?

**No.** If the domain owns the meaning "sell only ACTIVE products," the SQL predicate can serve as the enforcement arm of that same invariant. Problems arise when SQL statements **invent conflicting rules** or fall out of sync when the policy changes.

**Question 3.** A repository returns 0 rows from `reserveIfUnchanged`. Can you always report `INSUFFICIENT_STOCK`?

**No.** The update could also fail because version changed, the product was deactivated, or it was deleted. Define a conflict outcome and classify specific causes only with sufficient evidence.

**Question 4.** Two doctors both request leave and each transaction uses a version check on their own row. Why can zero doctors still end up on call?

Because per-row versions do not protect joint conditions across **multiple rows**. That is write skew, requiring serializable isolation, a shared lock, or a suitable invariant-enforcing model.

**Question 5.** A batch job edits `max_per_order` directly without incrementing `version`. What bug can occur?

Requests holding an earlier snapshot may fail to detect the change via version checks. Every relevant write path must obey the version protocol and be covered by integration tests.

**Question 6.** Why must `UNIQUE(request_id)` accompany storing the outcome and updating inventory in the same transaction?

So that after a crash, observing the request ID's stored outcome reflects the exact committed state of the inventory change. If written in separate transactions, a gap remains where retries could execute the operation twice.

**Question 7.** Should a domain policy know about `SQLException`, `SQLSTATE 40001`, or `DataSource`?

**No.** Those are persistence/transaction details. Adapters and application services translate errors into meaningful results/conflicts while the domain stays focused on business rules.

## Conclusion

**Keeping business conditions from scattering** does not mean writing `if` checks in a single Java class and removing database protections. A sustainable approach combines: **one owner defining rule meaning**, an application service coordinating use cases and transactions, repository ports with clear contracts, and DB constraints/atomic SQL enforcing invariants right at the write source.

When designing Java persistence, favor readable and testable domain rules, minimize infrastructure coupling, and always account for concurrency, uncertain commit outcomes, schema evolution, and every write path in the system. A business rule is truly safe only when **every execution path upholds the invariant together**, even under racing requests or mid-flight write failures.
