# Limitations of Repository Mocks in Proving Data Correctness

In the **Persistence Testing** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, a common mistake is writing a unit test using `mock(Repository.class)`, seeing it turn green, and concluding that the data persistence operation is **correct, atomic, and safe under concurrent usage**. Mocks are useful tools, but those conclusions go far beyond what a mock actually verifies.

A Java repository sits between **application logic** and a **stateful storage engine**: constraints, transactions, isolation, locks, execution order, SQL dialect, JDBC driver, ORM mapping, and failures at network boundaries. When replacing a repository with an object returning test-defined data, many critical mechanisms on that list **are no longer executed**. The test remains valuable for checking service decisions, but it cannot be used on its own as proof of persistence correctness.

This lesson guides you in identifying the **evidence boundary** of mocks, building complementary tests against a real database, designing controlled concurrency and failure scenarios, and combining them into a testing strategy for Java applications. Examples primarily use JDBC, Spring, JPA/Hibernate, and PostgreSQL; specific version requirements should be checked against your stack.

> **Principle:** A test only proves a property under **the model and conditions the test executes**. If the database does not participate in the test, you must not infer from its result that the database properly enforced constraints, transactions, or isolation.

## 1. A Repository Is an Abstraction Boundary, Not a Database Copy

Consider a customer registration application:

```mermaid
flowchart TD
    A["HTTP / Use case"] --> B["RegistrationService"]
    B --> C["CustomerRepository interface"]
    C --> D["JDBC / JPA adapter"]
    D --> E["Connection + transaction manager"]
    E --> F["PostgreSQL: schema, locks, constraints, WAL"]
    B -. "Unit test" .-> M["Mock CustomerRepository"]
```

In production, `CustomerRepository` might run an `INSERT` statement, translate JDBC exceptions, participate in a transaction, and receive a unique constraint error. In a unit test, Mockito might return a simulated `Customer` as soon as `save()` is called, **without connecting to a DB and without knowing whether an email already exists**.

### 1.1. Four distinct levels of verification

| Test Type | What Actually Runs | What It Tests Well | What It Does Not Automatically Prove |
| --- | --- | --- | --- |
| **Unit test with mock Repository** | Service, domain logic, mock | Branching, input validation, repository call contracts, simulated error mapping | SQL, constraints, transactions, isolation, JDBC/ORM, durable data |
| **Unit test with in-memory fake Repository** | Service and a simulated store | Basic CRUD flows, simple state machines, invariants implemented by the fake | Real database having the same MVCC, locking, unique/FK, concurrency, and failure semantics |
| **Integration test with real database** | Adapter, driver, DB, migrations, and transactions | DDL, SQL, constraints, commit/rollback, query mapping, locks/isolation in tested cases | Full production topology, prolonged outages, cache/broker/replica, all concurrent schedules |
| **System/fault/recovery test** | Multiple real components or controlled fault simulation | Cross-service behavior, retries, crash windows, failover, restore, event delivery | A formal proof for every possible state |

There is no requirement that every test must hit a database: **using the right level for the right question** keeps tests both fast and backed by appropriate evidence. The mistake is taking results from the first level to conclude properties that are only enforced at later levels.

### 1.2. Mock, stub, fake, and spy are not the same

- **Stub:** provides canned answers for a call, such as `findByEmail()` returning `Optional.empty()`.
- **Mock:** allows configuring responses and verifying interactions, e.g., `verify(repository).save(...)`.
- **Fake:** a simplified repository implementation, perhaps backed by a `Map` for testing, yet still **a separate model** of persistence.
- **Spy:** wraps a real object or fake to observe/override certain calls; this does not automatically add database guarantees.

In practice, the Mockito library lets you use the same mock to both stub and verify. Distinguishing the terms matters for **the substance of the evidence**, not the library's factory method name.

## 2. What Exactly Does a Mock Test?

A simple service:

```java
public final class RegistrationService {
    private final CustomerRepository customers;

    public RegistrationService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer register(String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }
        if (customers.existsByEmail(email)) {
            throw new EmailAlreadyUsedException();
        }
        return customers.save(new Customer(email));
    }
}
```

With Mockito and JUnit 5, a unit test can illustrate:

```java
@Test
void rejectBlankEmailBeforeTouchingDatabase() {
    CustomerRepository repository = mock(CustomerRepository.class);
    RegistrationService service = new RegistrationService(repository);

    assertThrows(IllegalArgumentException.class,
                 () -> service.register(" "));
    verifyNoInteractions(repository);
}

@Test
void rejectEmailWhenRepositoryReportsItExists() {
    CustomerRepository repository = mock(CustomerRepository.class);
    when(repository.existsByEmail("a@example.invalid")).thenReturn(true);

    RegistrationService service = new RegistrationService(repository);
    assertThrows(EmailAlreadyUsedException.class,
                 () -> service.register("a@example.invalid"));
    verify(repository, never()).save(any());
}
```

The types `CustomerRepository`, `Customer`, and `EmailAlreadyUsedException` are abstractions assumed by the lesson; imports and project setup are omitted. The two tests prove useful things:

1. The service does not call the repository on a blank email input.
2. **If** the repository reports that the email exists, the service rejects it and does not call `save()`.

However, the two tests **do not prove** that the `existsByEmail` query works, that the table has a unique constraint, that two concurrent requests will not create duplicates, or that `save()` commits successfully. All of those belong to the part **not executed** in the unit test.

### 2.1. `verify(save)` is not proof of durable persistence

```java
verify(repository).save(any(Customer.class));
```

That statement only checks that an interaction occurred with the mock object. It does not confirm:

- The SQL statement sent to the DB;
- That the transaction committed;
- That required columns hold valid values;
- That FK/unique/check constraints were respected;
- That the value read back after commit equals the written value;
- That the data survives an application or database restart.

**Interaction correctness** (calling the right collaborator) and **data correctness** (data preserving invariants across commits, rollbacks, and concurrency) are related, but neither replaces the other.

## 3. Counterexample: Check-Then-Insert Does Not Prevent Duplicate Registrations

Suppose the business requirement is: **each normalized email belongs to at most one account**. The service above uses:

```text
if repository.existsByEmail(email) == false:
    repository.save(new Customer(email))
```

Mocks can let every sequential test pass. But in production, two competing requests:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: SELECT EXISTS email → false
    B->>DB: SELECT EXISTS email → false
    A->>DB: INSERT email
    B->>DB: INSERT email
    Note over DB: Without UNIQUE: can create 2 rows
```

Because `SELECT` and `INSERT` are **not atomic**, A's check result is stale by the time B inserts. Even `synchronized` in a single Java instance does not protect across multiple instances or a batch job writing directly.

### 3.1. Database constraints are the final line of defense

PostgreSQL example:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_normalized TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);
```

The `UNIQUE` constraint executes inside the DB across concurrent schedules that the application must support. When two transactions compete to insert the same value, one insert can succeed while the other hits a unique conflict (in PostgreSQL, typically SQLSTATE `23505`) once relevant wait/commit conditions resolve.

Note: the example uses `email_normalized` normalized by the application; **do not assume lowercasing is the right email normalization for every product**. Normalization rules, collations, Unicode characters, case sensitivity, and NULL semantics must be clearly defined alongside the schema, rather than only testing with an ASCII email.

### 3.2. Catching unique violations is part of business logic

The service can keep `existsByEmail` to fail fast, yet still must handle **unique errors from the DB** as valid concurrency outcomes rather than treating them as impossible internal errors. In the adapter, map a **known constraint in the operation's context** to an appropriate business error code; do not turn every `DataIntegrityViolationException` into `"Email already exists"`.

Sometimes security policy prohibits the API from disclosing whether an email is already registered. A DB unique error still needs to be handled, but **the public message** may need wording that prevents account enumeration.

### 3.3. Evidence should be split into two tests

| Test | Valid Conclusion |
| --- | --- |
| Mockito stubs `existsByEmail=true` then checks exception | Service handles the “already exists” result along the expected branch |
| Two real DB connections concurrently insert the same email, verifying constraint and row count | Schema/DB prevents duplicates in the tested concurrency scenario |

There is no need to discard the first test. **Keep both**, as one protects service policy while the other protects the invariant at the persistence layer.

## 4. Schema-Protected Invariants That Mocks Do Not Run

A fake `Map` can be written to reject duplicate keys, yet it does not automatically implement full PostgreSQL semantics. Differences commonly appear in:

| Database Mechanism | Example Invariant | What Can a Mock Miss? |
| --- | --- | --- |
| **Primary key / unique** | No two orders with the same code | Concurrent writes, NULL/collation/case normalization, when the constraint is evaluated |
| **Foreign key** | No address referencing a non-existent customer | Insert/delete ordering, `ON DELETE` rules, concurrent transactions with parent |
| **NOT NULL / CHECK** | `quantity > 0`, `balance >= 0` | Mapper sending wrong data, SQL expressions, SQL NULL handling |
| **Data type / range** | Amounts, timestamps, and UUIDs in valid domain | Overflow, precision/scale, timezones, character encoding |
| **Unique partial/expression index** | Only one active code, normalized email is unique | Index predicate, expression/collation rules, missing index after migration |
| **Trigger / generated column / default** | DB-generated values or updated audits | Fake stores exact input object without reflecting DB-generated values |
| **Transaction-scoped constraint** | Some constraints can be checked at commit | Tests that skip `flush`/`commit`, wrong timing when catching exceptions |
| **Row-level security / privileges** | Only the permitted tenant accesses rows | Fakes do not enforce DB principal privileges, policies, or search paths |

### 4.1. CHECK constraints have SQL semantics

In PostgreSQL:

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT positive_quantity CHECK (quantity > 0),
    CONSTRAINT non_negative_price CHECK (unit_price >= 0)
);
```

A fake `OrderItemRepository` storing objects in a map might accept `quantity=-1`, or conversely reject a value the DB handles differently by data type. If a test only verifies `save()` was called with `quantity=1`, it has not proved the real schema has those constraints.

**Notable SQL detail:** in PostgreSQL, a `CHECK` condition is considered satisfied if the expression evaluates to `TRUE` **or `NULL`/unknown**; to forbid `NULL`, a separate `NOT NULL` or appropriate condition is required. Unit tests on Java booleans (only true/false) easily overlook SQL's three-valued logic.

### 4.2. Foreign keys and cascades

Suppose `order_items.order_id` references `orders.id`. A fake might `save(item)` with no matching order because it manages only one collection. In the DB, the insert could fail with `23503` (foreign key violation), or deleting the parent could trigger `ON DELETE CASCADE` or be rejected per schema.

Tests should:

1. Run schema/migrations equivalent to production.
2. Insert a child missing its parent and verify the constraint.
3. Delete the parent across different relationship states.
4. Verify which rows remain/were deleted after **commit**.
5. Check whether the outcome matches the data retention policy, not merely FK validity.

Do not blindly enable cascades just to make tests pass: a wrong cascade can wipe transactional data that the system must retain.

### 4.3. DB-generated data and mapping back

The database may assign IDs, `created_at`, `version`, or `generated column` values. A mocked `save()` often returns the input object itself:

```java
when(repository.save(any(Customer.class)))
    .thenAnswer(invocation -> invocation.getArgument(0));
```

Service tests can pass even if the real adapter fails to retrieve generated keys, maps `NUMERIC` incorrectly, or uses `Instant`/`LocalDateTime` with wrong timezone semantics. To test an adapter, **write → commit → read back** in a new unit of work and compare **persisted values**, not merely the newly constructed Java object.

### 4.4. Migrations are also part of the contract

If tests manually create a schema different from production, they can falsely “prove” constraints/indexes that do not exist after migration, or miss renamed columns. Hence integration tests should use **the application's actual migration scripts** against a compatible database.

Not every integration test has to run migrations from scratch, yet the test environment must ensure schemas come from **the same source of schema changes** and check versions/compatibility.

## 5. Transactions: Calling a Repository Successfully Is Different from Committing Successfully

A money transfer use case needs to **debit A and credit B atomically**. A mock can verify both calls:

```java
verify(accounts).debit(fromAccount, amount);
verify(accounts).credit(toAccount, amount);
```

Yet the two methods could use **two different connections, each auto-committing**, causing `debit` to be saved and `credit` to fail. Mocks cannot observe connection ownership, `autoCommit`, `TransactionManager`, or rollback results.

### 5.1. Transaction boundaries must be part of the test

Example with Spring imperative/declarative transactions:

```java
@Service
public class TransferService {
    private final AccountRepository accounts;

    public TransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(long fromId, long toId, long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount");
        }
        int debited = accounts.debitIfEnough(fromId, amount);
        if (debited != 1) {
            throw new InsufficientFundsException();
        }
        accounts.credit(toId, amount);
    }
}
```

This is an illustrative API: `debitIfEnough` must be a conditional atomic DB operation, `credit` must join **the same transaction**, and `InsufficientFundsException` is assumed to be a runtime exception. `@Transactional` only takes effect when invoked through the appropriate proxy/transaction manager mechanism and the repository uses the managed resource.

A unit test can verify the `amount <= 0` or `debited != 1` branches. But an integration test needs to:

- Persist the initial states of both accounts in the real DB.
- Induce a failure **after debiting A but before crediting B completes**.
- Let the service transaction **actually finish by rolling back**.
- Re-read A and B from a new connection/transaction.
- Verify that **both balances remain unchanged** with no half-committed side effects.

If the two repositories commit independently, the real test exposes the mismatch that Mockito missed.

### 5.2. `flush()` is not `commit()`

In JPA:

```java
@Transactional
public void createOrder(Order order) {
    entityManager.persist(order);
    entityManager.flush();
    // DB may have received the INSERT.
    // The transaction can still roll back after this step.
}
```

`flush()` sends changes to the DB within the current transaction; it can surface some constraint errors earlier, yet **does not guarantee the transaction has committed**. Meanwhile, constraints configured as deferrable or errors occurring only upon transaction completion can appear later.

A unit test doing `verify(entityManager).flush()` only checks that the method was called; real persistence tests must observe **error timing** and **data after commit/rollback**.

### 5.3. Catching exceptions improperly can cause unintended commits

Dangerous example:

```java
@Transactional
public TransferResult transfer(...) {
    accounts.debit(...);
    try {
        accounts.credit(...);
    } catch (DataAccessException ex) {
        return TransferResult.failed();
    }
    return TransferResult.success();
}
```

If an exception is swallowed and the transaction is considered to have completed normally, the transaction manager may attempt to commit, unless the resource was marked rollback-only or the transaction failed via another mechanism. Actual behavior depends on the database and framework. Mocking `credit` to throw an exception and checking that the method returns `failed()` **does not prove that the debit rolled back**.

To test this, open a real transaction, trigger an appropriate error, and inspect state after the transaction boundary ends; when rollback is intended, design propagation/rules (`rollbackFor` if needed) or explicit rollback-only marking.

### 5.4. Why can tests with `@Transactional` sometimes hide bugs?

In Spring tests, a test method annotated with `@Transactional` can auto-roll back at the end. A test:

```java
@Test
@Transactional
void savesOrder() {
    orderRepository.save(new Order(...));
    assertEquals(1, orderRepository.count());
}
```

can read back the row from **the test's own transaction** even though the data never committed. It does not test `AFTER_COMMIT` listeners, commit-time constraints, post-commit events, or read visibility for other transactions.

If the goal is to test real commits, design the test so that **the transaction truly commits**, then read via **a new transaction/connection**. With Spring Test, mechanisms like `TestTransaction` or separating setup/execution/verification from the test transaction can be used; you must understand how each test configuration manages default rollbacks.

**Automatic test rollback is a useful feature for data isolation**, but must never be treated as proof that production transactions commit properly.

## 6. Concurrency: In-Memory Collections Do Not Simulate Isolation

Fake repositories often use `HashMap`, `ConcurrentHashMap`, or lists:

```java
final class InMemoryInventoryRepository {
    private final Map<Long, Integer> available = new ConcurrentHashMap<>();

    int getAvailable(long productId) {
        return available.getOrDefault(productId, 0);
    }

    void putAvailable(long productId, int quantity) {
        available.put(productId, quantity);
    }
}
```

`ConcurrentHashMap` provides thread safety for appropriate map operations, yet the sequence:

```java
if (getAvailable(id) >= requested) {
    putAvailable(id, getAvailable(id) - requested);
}
```

is **not atomic**. Even if `synchronized` is added to the fake, it can still differ from PostgreSQL: the DB coordinates via transactions/row locks, while `synchronized` inside a single JVM does not protect across multiple service instances or operations outside the JVM.

### 6.1. Lost update

Suppose inventory is `10`, and each request orders `6` units:

```text
A reads available=10
B reads available=10
A computes available=4
B computes available=4
A UPDATE available=4; COMMIT
B UPDATE available=4; COMMIT
```

If the system writes an absolute value without a condition/lock, both operations can report success after accepting 12 total units, while the DB reports 4 remaining. This is a form of **lost update / check-then-act race**.

An SQL statement like:

```sql
UPDATE inventory
   SET available = available - :quantity
 WHERE product_id = :product_id
   AND available >= :quantity;
```

combined with checking affected rows ensures the condition and update are executed by the DB as **one atomic statement** on the relevant row, under the corresponding transaction/isolation. Two requests trying to subtract 6 from 10 cannot both succeed if all write paths obey the same constraint. A mock merely returning `1` for `updateIfEnough` **does not prove the real SQL contains `available >= ?`**.

### 6.2. Write skew

Some invariants do not live on a single row:

```text
on_call table:
doctor A: on_call=true
doctor B: on_call=true
Rule: at least one doctor must always be on call.
```

Under a schedule with an isolation level permitting write skew, transaction A reads “B is still on call” and takes A off call; concurrently, transaction B reads “A is still on call” and takes B off call. Both write **two different rows** and can commit, leaving nobody on call.

A sequential fake test will not reproduce the right snapshot/isolation and concurrent write schedule. Protecting the invariant may require serializable isolation with retries, extra locks, or a data model where operations contend on a shared resource. **Do not assume simple unique/FK constraints already protect every multi-row invariant**.

### 6.3. Deadlocks, lock timeouts, and serialization failures

In PostgreSQL, two transactions acquiring locks in opposite orders can deadlock. The database can abort one transaction and return an SQLSTATE such as `40P01`; serialization anomalies under `SERIALIZABLE` can lead to `40001`.

A mock can be configured:

```java
when(repository.update(...))
    .thenThrow(new RetryablePersistenceException());
```

This tests **the service's retry policy when receiving a simulated exception**. It does not construct a lock graph, prove the DB actually throws the error at the right moment, prove the old transaction rolled back, or prove the retry uses **a new transaction and freshly read data**.

Proving that requires integration/concurrency tests with multiple connections, transaction boundaries, and controlled scheduling.

## 7. Isolation Is Database Behavior, Not a Collection Type

A fake can return data in the exact order written by the test:

```text
save(A)
find(A) → A
```

In a real database, **open transactions**, read snapshots, and isolation levels govern what a transaction sees. The exact same sequence of Java repository calls can yield different outcomes under `READ COMMITTED`, `REPEATABLE READ`, or `SERIALIZABLE`, depending on the specific implementation.

### 7.1. Scenarios that must be tested directly against the DB

| Scenario | Question to Verify | Why Do Fakes Easily Mislead? |
| --- | --- | --- |
| Uncommitted write | Does transaction B see uncommitted data from transaction A? | A fake using a shared map might “dirty read” or immediately see all mutations |
| Non-repeatable read | Can two SELECTs in the same transaction return different values? | Fakes lack MVCC snapshots and isolation |
| Phantom/predicate changes | Can the result of a conditional query change mid-transaction? | Fakes do not simulate predicate locking/SSI |
| Lost update | Do two concurrent writers updating the same value lose an update? | Sequential tests create no contention |
| Write skew | Can two transactions modifying separate rows break an invariant? | Fakes lack proper snapshot isolation |
| Lock wait / deadlock | Which transaction waits/aborts, when does it timeout? | `synchronized` and the DB lock manager behave differently |
| Serialization retry | When a transaction aborts, does the retry re-read fresh data? | Fakes do not produce real rollbacks/transaction states |
| Read replica lag | Can a read-after-write via a replica return stale data? | Fakes typically have a single always-fresh map |

Do not use theoretical isolation tables to claim all databases behave identically. PostgreSQL, for example, has specific MVCC/SSI characteristics; a level with the same name in another DB may have differences. **Testing against the system's actual database** is how you verify the specific contract.

### 7.2. Connection context must be observable

An integration test should know:

- Whether `autoCommit` is enabled or disabled.
- Which connection executes each operation; whether they share a transaction.
- The current isolation level and read-only mode.
- Where the transaction actually calls `commit()`/`rollback()`.
- Whether a connection is returned to the pool while still in an errored transaction state.
- Whether a retry call reuses objects in a persistence context from the failed transaction.

A mocked `DataSource` returning a fake `Connection` can verify `commit()` was called, but **does not prove which rows the commit affected or how the database handled errors**.

### 7.3. Concurrency tests need controlled synchronization points

Running:

```java
IntStream.range(0, 100).parallel().forEach(i -> service.reserve(...));
```

can generate load, yet **does not guarantee** triggering the race schedule. A controlled test should place barriers:

```text
Transaction A:
    reads predicate/row
    signals ready → waits at barrier

Transaction B:
    reads the same data
    signals ready → waits at barrier

Barrier opens:
    A and B execute writes together
    let DB resolve contention
    observe real commit/rollback
```

Use `CountDownLatch`, `CyclicBarrier`, or an equivalent test hook; always include timeouts and cleanup so tests do not hang if one side fails early. For transaction tests, barriers must be placed **before lock waiting begins**, otherwise both sides can deadlock on the test's own barrier.

## 8. JPA/Hibernate Also Has Behavior Invisible in Mocks

Spring Data JPA makes `repository.save(entity)` feel very much like a collection operation. However, JPA manages entity state and synchronization via a **persistence context**:

### 8.1. Managed, detached, and dirty checking

A managed entity can be updated without calling `save()` again:

```java
@Transactional
public void confirmOrder(Long id) {
    Order order = entityManager.find(Order.class, id);
    order.setStatus(OrderStatus.CONFIRMED);
    // Dirty checking / flush may write changes at transaction end.
}
```

A unit test relying on `verify(repository).save(order)` might fail even though the JPA implementation is correct; conversely, a mocked `findById()` returning a Java object can make a test pass even when the production entity is detached and changes are not flushed as expected.

Adapter tests should observe **DB state after the transaction**, without forcing `save()` calls if that is not the business contract.

### 8.2. First-level cache and identity map

Within the same `EntityManager`, `find()` can return the same managed instance; another transaction committing an update does not automatically refresh that entity. A mock returning a new object every time can **hide** stale entity issues; a mock always returning the same object can create semantics different from the database.

When testing read-your-writes, refreshes, and stale reads, clearly distinguish:

- Reading within the same persistence context.
- Reading with a new `EntityManager`/transaction.
- Reading from the primary vs. a read replica.
- Whether second-level cache or query cache is enabled.

### 8.3. Lazy loading and N+1

If an entity has `LAZY` relationships, accessing a field after the session closes can trigger `LazyInitializationException` or equivalent framework behavior. A mock returning a `Customer` already populated with `orders` and `addresses` will not expose that.

A loop:

```java
List<Order> orders = orderRepository.findRecent();
for (Order order : orders) {
    renderCustomerName(order.getCustomer().getName());
}
```

can produce **N+1 SELECTs** or out-of-transaction lazy loading. Unit tests verifying only the output do not reveal the number of SQL round trips. Only integration tests with controlled SQL logging/statement counting or metrics/query plans can detect actual behavior.

### 8.4. `@Version` must be enforced by the DB/ORM

```java
@Entity
public class Order {
    @Id
    private Long id;

    @Version
    private Long version;

    private String status;
}
```

`@Version` lets the provider check conflicts when writing entities via optimistic locking. A mocked `save()` returning the entity without version checking **does not prove** two transactions using stale versions are rejected.

Real tests should:

1. Load the same order/version in two independent persistence contexts.
2. Modify and commit the first context.
3. Attempt to update from the second context.
4. Verify the optimistic locking conflict at the point the provider detects it (flush/commit), then re-read the DB to ensure the committed state was not overwritten.

Do not share one `EntityManager` across two threads: it is generally **not designed for concurrent use**. Each thread/test worker needs its own transaction boundary and persistence context.

### 8.5. Table names, column names, and mapping

Other issues mocks do not check:

- Wrong column names after migrations, invalid JPQL/native queries.
- Wrong enum mapping between Java and DB.
- `BigDecimal` precision/scale and rounding.
- `OffsetDateTime`/`Instant` and timezone policies.
- Cascade `PERSIST`, `MERGE`, `REMOVE`, and orphan removal.
- Entity `equals`/`hashCode` with generated IDs.
- Soft-delete filters and tenant scoping in actual SQL statements.
- Permission errors or schema search path issues in real environments.

These issues must be tested at **adapter + schema + transaction** rather than relying on an object returned from Mockito.

## 9. Simulated / In-Memory Databases Also Have Limits

Replacing mocks with an H2 in-memory database is a step forward: it can execute SQL and some constraints. Yet it is still **not PostgreSQL** simply because both support basic SQL syntax.

Differences that require verification:

| Issue | Risk When Testing on a Different DB from Production |
| --- | --- |
| SQL dialect | Different `ON CONFLICT`, `RETURNING`, JSONB, arrays, partial indexes, window/locking syntax |
| Types | UUID, NUMERIC, JSON, timezones, collations, and Unicode may differ |
| Locks/isolation | Row locks, MVCC snapshots, `FOR UPDATE SKIP LOCKED`, deadlocks, and serialization |
| Index/query plan | Same SQL has different plans/performance, different index support |
| Migration DDL | Default/generated columns, expression/partial indexes, different constraints |
| Transaction failures | Different SQLSTATE and error timing; different commit/rollback semantics |
| Concurrency | Fake/in-memory DBs are often too fast or synchronize differently, hiding races |
| DB extensions | `pg_stat_statements`, `citext`, `pgcrypto`, and other extensions unavailable |

**H2 compatibility mode is not a miniature production PostgreSQL.** It is useful for fast tests in the right scope, but properties relying on PostgreSQL must be verified on PostgreSQL. SQLite also has its own write/locking model and data types; it does not automatically substitute for another DB.

### 9.1. When is a fake still a good choice?

A fake is valuable when:

- You want to run thousands of domain logic cases quickly.
- Simulating read/write outcomes behind a stable interface.
- Testing state machines, validation, and service-level error mapping.
- Creating teaching examples for cases independent of DB-specific features.

The condition is **not extending conclusions** to constraints/isolation/drivers that the fake does not simulate. If the application relies heavily on SQL dialects, a fake that tries to look “DB-like” yet remains incomplete can create a false sense of security.

## 10. Testing on Real PostgreSQL with Testcontainers

**Testcontainers** lets you spin up a containerized database for Java integration tests. The purpose is not to make every unit test slow, but to run tests **that depend on database semantics** on a production-equivalent backend.

The example below uses JUnit 5, Testcontainers, and the PostgreSQL JDBC driver (imports omitted). The test creates a minimal table for illustration; **in real projects, run the migration scripts used in production** rather than silently creating a different test schema.

```java
@Testcontainers
class CustomerConstraintIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private Connection open() throws SQLException {
        return DriverManager.getConnection(
            postgres.getJdbcUrl(),
            postgres.getUsername(),
            postgres.getPassword()
        );
    }

    @BeforeEach
    void recreateSchema() throws SQLException {
        // Teaching example; do not run this DDL reset style in production.
        try (Connection connection = open();
             Statement sql = connection.createStatement()) {
            sql.execute("DROP TABLE IF EXISTS customers");
            sql.execute("""
                CREATE TABLE customers (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    email_normalized TEXT NOT NULL UNIQUE
                )
                """);
        }
    }

    private void insertEmail(String email) throws SQLException {
        try (Connection connection = open();
             PreparedStatement ps = connection.prepareStatement(
                 "INSERT INTO customers(email_normalized) VALUES (?)")) {
            ps.setString(1, email);
            ps.executeUpdate();
        }
    }

    private long countEmail(String email) throws SQLException {
        try (Connection connection = open();
             PreparedStatement ps = connection.prepareStatement(
                 "SELECT count(*) FROM customers WHERE email_normalized = ?")) {
            ps.setString(1, email);
            try (ResultSet rows = ps.executeQuery()) {
                rows.next();
                return rows.getLong(1);
            }
        }
    }

    @Test
    void cannotCommitTwoCustomersWithSameEmail() throws SQLException {
        String email = "one@example.invalid";
        insertEmail(email); // new connection autocommits by default.

        SQLException failure = assertThrows(SQLException.class,
            () -> insertEmail(email));

        assertEquals("23505", failure.getSQLState());
        assertEquals(1L, countEmail(email));
    }
}
```

Dependencies, imports, and container runtime configuration must be provided by the project; Testcontainers/JUnit/driver versions must be compatible. The example targets only **unique constraint behavior** on PostgreSQL, not a full registration service test or production email normalization guarantees.

What the real test **executed**, unlike a mock:

1. Created a schema with a unique constraint.
2. Sent two SQL `INSERT`s through the JDBC driver.
3. Received error `23505` from PostgreSQL on unique violation.
4. Re-read the database via a new connection, confirming only one row exists.

### 10.1. Adding a test with two competing writers

An example controlling the starting point:

```java
@Test
void concurrentInsertOfSameEmailDoesNotCreateDuplicates()
        throws Exception {
    String email = "race@example.invalid";
    CyclicBarrier startTogether = new CyclicBarrier(2);
    ExecutorService executor = Executors.newFixedThreadPool(2);

    Callable<String> worker = () -> {
        try (Connection connection = open();
             PreparedStatement ps = connection.prepareStatement(
                 "INSERT INTO customers(email_normalized) VALUES (?)")) {
            ps.setString(1, email);
            startTogether.await(5, TimeUnit.SECONDS);
            try {
                ps.executeUpdate();
                return "INSERTED";
            } catch (SQLException conflict) {
                if ("23505".equals(conflict.getSQLState())) {
                    return "DUPLICATE";
                }
                throw conflict;
            }
        }
    };

    try {
        Future<String> first = executor.submit(worker);
        Future<String> second = executor.submit(worker);

        Set<String> outcomes = Set.of(
            first.get(10, TimeUnit.SECONDS),
            second.get(10, TimeUnit.SECONDS)
        );
        assertEquals(Set.of("INSERTED", "DUPLICATE"), outcomes);
        assertEquals(1L, countEmail(email));
    } finally {
        executor.shutdownNow();
    }
}
```

Both workers open two separate connections and attempt to insert the same email nearly simultaneously. The DB must arbitrate the constraint; since each connection is in default autocommit mode, one insert succeeds and one is rejected when no other abnormal operations occur. `Set.of(...)` will also throw an exception if the two results are identical, causing the test to fail — matching the expectation of **one success, one conflict**.

To use in large projects, avoid sharing/truncating the same table when test classes run in parallel; isolate schemas/databases per test suite or configure appropriate non-parallel execution. Add timeouts to prevent hanging CI on connection failures. If the goal is to test the **real service**, replace the direct `INSERT` call with calls to the real service/repository implementation while keeping the real DB and verifying final state.

### 10.2. Why not just use a `@BeforeEach` insert followed by SELECT?

A sequential integration test verifying SQL syntax and basic constraints is valuable, yet **does not automatically prove** concurrency handling. When concurrency is the goal:

- Each worker must have its **own transaction/connection**.
- The execution schedule must have suitable synchronization points to create contention.
- Results must be observed **after commit/rollback**, not just row counts returned inside an open transaction.
- Final invariants must be checked, such as `COUNT=1` or constant total balance.
- Runs should be repeated with multiple schedules/seeds when hunting hard-to-reproduce races.

**A real database is a necessary condition for persistence concurrency tests, yet not sufficient by itself** if the test fails to trigger the problematic schedule.

### 10.3. Test schemas should be representative of production

A production-like test environment should match on key points:

- Database engine and major version.
- Extensions, collations, encoding, timezone, and transaction isolation.
- Schema migrations (Flyway/Liquibase or equivalent process).
- Indexes, FKs, CHECKs, uniques, partitions, and triggers affecting business logic.
- Driver/JPA dialect, pool configuration, and transaction manager.
- Representative data types, including magnitudes, correlations, and value distributions.

This does not mean every small integration test needs production data volume. Tests for **correctness** need matching schemas/semantics; benchmarks need separate **data volume and load distributions** to avoid drawing performance conclusions from a table with a few rows.

## 11. Do Not Use a Single Happy-Path Test as Proof of Overall Correctness

A test like:

```text
given account A=100, B=50
when transfer(A, B, 20)
then A=80, B=70
```

checks only **one case**. Evaluating persistence requires a set of invariants and scenarios:

| Invariant / Property | Test Data | Failure or Adversarial Scenario |
| --- | --- | --- |
| Non-negative inventory | Stock `0`, `1`, `N`, requests `0`, `1`, `N+1` | Two concurrent buyers, timeouts, and retries |
| Single unique email | Normal emails, case/Unicode per policy, NULL | Two simultaneous requests, race on `exists` |
| Valid FKs | Existing or missing parent/child | Delete parent while child exists, concurrent child insert |
| Atomic transactions | Two updates must succeed together | Error after first step, rollback, commit failure |
| Optimistic version | Two entities with the same stale `version` | One commits first, the other flushes/commits |
| Idempotency | Same request ID + same/different payload | Lost ACK, concurrent retries, restart |
| Isolation | Multiple transactions reading/writing the same predicate | Lost update, write skew, phantom |
| Durable data | Committed values | Read via new connection and appropriate DB recovery tests |
| Authorization/tenancy | Two tenants sharing the same local ID | Query missing tenant predicate, wrong DB principal |
| Cache/read replica | DB committed newer version | Stale fill, replica lag, read-your-writes |

### 11.1. Check invariants instead of mocking responses

For transfers:

\[
\text{balance}_A + \text{balance}_B = \text{constant}
\]

as long as no fees or external transactions change the total. With 100 concurrent transfer requests, the total-balance and non-negative invariants (per contract) should hold **after all transactions are confirmed finished**.

A mock returning `TransferResult.success` does not verify that invariant. A real test can read back all involved accounts after workers finish, count successful operations, compare against the transaction log, and verify no transfer was lost or duplicated.

### 11.2. Property-based testing and history generation

Beyond fixed-example cases, you can generate sequences of commands:

```text
create account
deposit(amount)
withdraw(amount)
transfer(from, to, amount)
retry(operation_id)
restart service worker
```

After each sequence, verify invariants: ledger sum, balance limits, unique operation IDs, monotonic state versions. Property-based testing or state-machine/model-based testing can increase coverage. However, **the reference model (oracle) must also be correct**; if the oracle uses a fake sharing the same design bug as production, both systems can fail identically and the test still passes.

### 11.3. History verification must account for timed-out operations that may have executed

In concurrency/linearizability tests, a write that timed out on the client is not guaranteed to have rolled back in the DB. When analyzing operation histories, do not automatically record “failed, no state effect” for every timeout. Distinguish:

- **Confirmed succeeded.**
- **Confirmed rejected/rolled back.**
- **Unknown outcome**, requiring reconciliation by operation ID or authoritative source.

Conversely, a mocked test saying “on timeout throw exception” cannot describe the case where the DB committed yet the response was lost.

## 12. Connections, Timeouts, and Commit Errors: Where Mocks Easily Give False Conclusions

Persistence failures happen across multiple phases:

```mermaid
flowchart TD
    A["Borrow connection"] --> B["BEGIN / set isolation"]
    B --> C["Execute SQL / flush"]
    C --> D["COMMIT"]
    D --> E["Client receives ACK"]
    A --> F["Pool timeout / connect failure"]
    C --> G["Deadlock / constraint / statement timeout"]
    D --> H["Commit exception / connection drop"]
    H --> I["Outcome may be unknown"]
```

### 12.1. Mocks can test error-handling branches

For example, a service configured to retry a transaction on `TransientTransactionConflict`:

```java
when(unitOfWork.execute())
    .thenThrow(new TransientTransactionConflict())
    .thenReturn(successResult);

var result = service.executeWithRetry(command);
assertEquals(successResult, result);
verify(unitOfWork, times(2)).execute();
```

This is a well-targeted test if the question is **max retry policy and backoff when a collaborator reports a conflict**. But the mock does not verify:

- Which PostgreSQL errors actually map to `TransientTransactionConflict`.
- Whether the first transaction rolled back.
- Whether the second attempt uses a new connection/transaction.
- Whether external side effects of the first attempt were duplicated.
- Whether the previous commit state was truly guaranteed to have failed.

### 12.2. Failures must be distinguished by phase

| Phase | Example | What Must Be Tested for Real |
| --- | --- | --- |
| Before sending SQL | Pool acquisition timeout | No DB operations from this call; appropriate response/queue |
| During statement | Unique, FK, CHECK, syntax, lock wait | DB returns right error code, transaction rolls back properly |
| `flush()` in ORM | Constraint or optimistic conflict | Error timing, persistence context state |
| `commit()` | Network drops after DB may have committed | Does not perform the business operation a second time on retry |
| Post-commit | Cache invalidation, broker publish, HTTP provider | DB is not mistakenly assumed rolled back; workflow/outbox continues |
| Read replica | Replica has not replayed write point | Freshness-sensitive APIs do not serve stale data |

Especially with `Connection.commit()` or write ACKs in distributed systems, an exception/timeout **does not automatically prove the change did not occur**. A system may need to store `request_id` in the same transaction and query an authoritative source before retrying.

### 12.3. Fault injection must have safe scope and environment

Techniques used in integration/system tests:

- A network proxy that can cut or delay connections between service and DB.
- A test hook throwing an exception **after a write step but before commit**.
- Stopping/restarting a test container at a defined milestone.
- Artificial lock contention to trigger `lock_timeout`.
- Broker returning ACK then intentionally dropping the worker's connection before saving publish status.

Do not run network-breaking, DB-killing, or intentional deadlock tests on production. A test inducing post-commit failures must have **a mechanism to observe final state**; seeing only an exception cannot confirm failover/recovery worked properly.

## 13. Repository Mocks Do Not Test External Side Effects

An order-placement use case often involves:

```text
BEGIN DB transaction
  UPDATE inventory
  INSERT orders
COMMIT
PUBLISH OrderCreated
SEND confirmation email
```

Unit tests with `mock(orderRepository)` and `mock(eventPublisher)` can verify **the intent to call** both collaborators. Yet they cannot catch the Java process dying **after commit but before publishing**, or the broker receiving the message while the ACK is lost.

### 13.1. Why is `verify(eventPublisher).publish(...)` insufficient?

```java
verify(orderRepository).save(any(Order.class));
verify(eventPublisher).publish(any(OrderCreated.class));
```

These assertions do not verify:

- That the order and inventory change committed atomically.
- That the event is published **only when** the DB commit succeeds.
- That if the process crashes post-commit, the event is still published later.
- That the event is not sent **twice** due to retries.
- That the consumer does not execute side effects twice on duplicate broker delivery.
- That an email is not sent for a rolled-back order.

Those are **cross-resource** properties. A normal database transaction does not automatically span a message broker, Redis, or an HTTP provider, and mocks do not create the crash windows that must be observed.

### 13.2. Transactional outbox and testing durability of intent

A common design:

```text
BEGIN
  UPDATE inventory
  INSERT orders
  INSERT outbox_events(OrderCreated)
COMMIT

Worker reads outbox → publishes to broker → marks SENT
```

Here a DB integration test needs to verify:

1. If order creation fails, the transaction rolls back **both the order and the outbox**.
2. If order creation succeeds, **both rows exist together** when read by a new transaction.
3. A worker crashing after DB commit can still read and send unprocessed outbox rows.
4. Losing a broker ACK after publish does not **lose** the event, though it may cause **duplicate delivery**.
5. The consumer uses event ID/idempotency to avoid unintended duplicate business mutations.

Mocking `outboxRepository.insert(...)` only checks a call inside the service; it is not evidence of **atomicity between outbox and aggregate**.

### 13.3. Testing cache and replicas goes beyond “GET returns right value”

Cache-aside has a race condition:

```text
Reader A: cache miss; SELECT DB gets version v10; pauses
Writer B: UPDATE DB to v11; COMMIT; invalidates cache
Reader A: PUT v10 into cache after invalidation
Reader C: GET cache → v10
```

A mock cache returning/accepting scripted values easily masks real ordering. Testing version rules or invalidation requires tests with a barrier **after DB SELECT but before cache PUT**, and a cache implementation/coordination close to reality.

Similarly, a fake read replica that is always immediately in sync will fail to catch read-your-writes bugs when the primary committed but the replica lags. The right test tier needs a topology or fault model capable of introducing replication lag.

### 13.4. Do not assume “exactly once” because a mock is called once

In systems with retries, brokers, or worker restarts, the same logical operation can execute multiple times. A unit test using `verify(..., times(1))` only counts calls along **one execution path**; it does not prove the system performs side effects exactly once under all failure conditions.

Instead of relying on call counts, assert meaningful invariants:

```text
Same request_id sent 3 times.
Expected:
  - At most 1 order per ordering intent.
  - At most 1 business charge operation if provider supports idempotency.
  - Physical event may be delivered multiple times.
  - Projections and business data are not double-credited/debited.
```

**At-least-once delivery + idempotent effects** is generally more realistic than expecting messages to be delivered exactly once.

## 14. Designing a Test Suite by Hypothesis and Evidence

A good strategy is not “as many integration tests as possible”, but **matching each risk to the right test layer**, and interpreting results within each test's scope.

### 14.1. Matrix from invariants to tests

| Objective to Prove | Unit/Mock | DB Integration | Multi-component/Fault Test |
| --- | --- | --- | --- |
| Service rejects negative quantity | **Primary** | Can add constraint check | Not needed by default |
| Service maps business errors correctly | **Primary** | Verify adapter produces real error | API contract if needed |
| SQL matches schema and types | No | **Primary** | Not needed by default |
| Unique/FK/CHECK enforced | No | **Primary** | Test concurrency if risky |
| Two repositories roll back in one transaction | No | **Primary** | Test crash if recovery required |
| Isolation/optimistic locking | Can test retry policy | **Primary**, multiple connections | Chaos with failover when needed |
| Query plan / N+1 | No | **Primary**, with metrics/plans | Load test to measure p99 |
| Request retry does not create duplicate order | Test idempotency decision | Test unique + state | **Primary** for lost ACK/restart |
| Event not lost after commit | No | Outbox atomicity | **Primary** with worker/broker crash |
| Cache does not return stale snapshot past SLA | Unit test version policy | Can verify read source | **Primary** with multiple instances/lag |
| Backup/restore does not resurrect deleted data | No | Verify deletion markers | **Primary** via restore drill |

**“Primary”** means the test level with the most appropriate observability, not the only one. Additional checks at other layers can catch bugs earlier.

### 14.2. A reference suite structure

```text
Unit tests (many, very fast)
  - business validation / state machines
  - mapping outcomes from repository abstractions
  - max retry counts, deadlines, error codes

Repository integration tests (fewer, using real DB)
  - SQL / JDBC / JPA mappings
  - migrations, constraints, generated values
  - commit, rollback, optimistic locking

Concurrency integration tests (controlled)
  - lost updates, unique races, write skew, deadlocks
  - version checks, new-transaction retries

System / fault / recovery tests (selected by risk)
  - lost ACKs, post-commit crashes, outbox replay
  - replica lag, cache invalidation, failover
  - restore, durable data, and reconciliation
```

An organization might run unit tests on every commit, integration tests on every pull request, and fault tests periodically or before high-risk changes. This schedule is an **operational suggestion**, not a fixed rule. What matters is that tests not run frequently **still have clear owners, triggers, and failure criteria**.

### 14.3. Contract testing for repository abstractions

If an application has multiple adapters (PostgreSQL, in-memory fake, remote service), a **shared behavioral test suite** can be defined:

```text
save, then find → data matches contract
insert duplicate → reports conflict per contract
delete missing → returns published semantics
update with wrong version → does not overwrite
list with pagination → stable order per contract
```

Running shared scenarios across appropriate adapters catches divergence between fakes and production. However, **do not infer from a fake passing contract tests that all transaction, lock, and recovery properties match the DB**. The contract suite must explicitly declare observable conditions; tests still need **backend-specific cases**.

### 14.4. Do not let in-memory fakes become the domain source of truth

If the domain needs a complex invariant, define it via **business rules and independent tests**, then verify the DB implementation preserves the invariant. Do not write a fake with the same flawed simulated SQL logic and treat the fake as an oracle.

For instance, a fake checking `findByEmail()` then `put()` can reproduce the service's exact TOCTOU bug; running two separate tests on the fake and production both pass sequentially, yet fail to enforce uniqueness. **A reliable oracle** can be the constraint + invariant `count(email) <= 1`, not whether both implementations return the same object in a single call.

## 15. Test Fixtures, Isolation, and CI Also Determine Evidence Quality

An integration test with a real DB can still be **unreliable** if the test environment produces inconsistent outcomes due to leftover data, parallel test runs, or unclosed resources.

### 15.1. Independent test data

Pragmatic rules:

1. Each test or test group should have **isolated** schema/database/tenant fixtures matching suite boundaries.
2. Use synthetic data, dedicated IDs, and controlled timestamps; do not load production PII into test containers.
3. When cleaning up via `TRUNCATE` or `DELETE`, understand FKs, sequences, and transaction states so you do not alter what the test is trying to verify.
4. When testing commit/rollback, **do not wrap the entire test in an always-rolling-back transaction** and mistake that result for production semantics.
5. If tests share `@Container` and run in parallel, manage data collisions. A `@BeforeEach` `DROP TABLE` can wipe another test's data.
6. Do not let tests depend on the execution order of other tests.

Example `transfer` test reading back with a new connection:

```text
Setup: accounts A=100, B=50; COMMIT.

Act:
  call transfer service through the real transaction proxy.
  intentionally inject fault on write B.
  wait for service to exit transaction via rollback.

Assert on a new connection/transaction:
  A=100
  B=50
  no committed transfer ledger entry
```

If the service has an outbox, assertions should also verify that the outbox event **does not exist** after rollback.

### 15.2. Concurrency tests must avoid self-inflicted deadlocks

Common bugs inside tests themselves:

- Holding an uncommitted setup transaction while starting workers; workers block forever on setup's locks.
- Sharing one `Connection` or `EntityManager` across threads.
- Placing a barrier **after** an SQL statement waiting on a lock, leaving one worker waiting on the DB and the other waiting on the barrier.
- Using `Thread.sleep(100)` instead of explicit event synchronization, making tests flake between red and green.
- Omitting timeouts on `Future.get()`, `barrier.await()`, or SQL statements.
- Failing to close `ResultSet`, `PreparedStatement`, `Connection` in `finally`/`try-with-resources`.

A contention test should have a **defined schedule**, outcome counters for success/failure, bounded wait times, and final data verification.

### 15.3. Using real transactions in tests while keeping speed

There is no need to start a PostgreSQL container **per test method** if the cost is too high. You can:

- Reuse a container per test class or suite at an appropriate isolation level.
- Use separate schemas for parallel tests.
- Run migrations once and reset data appropriately.
- Separate slow lock/concurrency tests from very fast unit tests.
- Leverage fixture builders with minimal data to cut setup/teardown overhead.

Watch out: **reusing environments must not let tests affect one another**. A test needing real rollback cannot rely solely on JUnit cleanup to mask post-commit state.

### 15.4. Measuring test timing and stability

For concurrency tests, passing 100 times increases confidence yet **does not prove all schedules**. Record:

```text
test_case
database_version
isolation_level
schema_migration_version
driver_version
seed
thread_count / connection_count
operation outcomes
timing/timeout
invariant checks
```

When a test fails intermittently, do not just bump `sleep()` or disable it. Distinguish:

- A real logic bug triggered by a rare schedule.
- Resource-starved CI infrastructure or slow DB startup.
- Unsafely shared test fixtures.
- Timeouts set too low for the environment.
- Insufficient evidence collected to pinpoint where the failure happened.

Turning a race bug into a **controlled schedule** is usually far better than “stress-looping in hopes of catching it”.

## 16. Data Security Testing: Mocks Easily Miss Tenant Boundaries

In persistence, correctness is not only balances and constraints. **Never returning another tenant's data** is also a critical invariant.

Suppose a repository has:

```java
Optional<Customer> findById(long customerId);
```

In a multi-tenant application where IDs are only unique per tenant, this API may lack context. A unit test with a mock that always returns the active tenant's customer will miss an SQL query missing the `tenant_id` predicate.

A safer interface for many use cases:

```java
Optional<Customer> findVisibleById(
    long tenantId,
    long customerId
);
```

Yet **renaming the method does not prove the SQL is right**. Integration/security tests should set up:

```text
Tenant A: customer_id=101, email=A@example.invalid
Tenant B: customer_id=101, email=B@example.invalid

Request as Tenant A:
  find customer_id=101 → sees only A
  must not update/delete B's row

Request as Tenant B:
  find customer_id=101 → sees only B
```

If the DB uses row-level security (RLS), tests must execute with roles/session contexts reflecting production, not solely with a **superuser/bypass role** that skips policy evaluation. If the app uses query-level tenant scoping instead of RLS, verify the actual SQL includes proper predicates, including native queries and batch operations.

### 16.1. Sensitive data in exceptions and logs

A mock might throw `new DataAccessException("failure") {}`. A real driver can return messages containing constraint names, tables, duplicate values, or SQL strings. Therefore, API-boundary contract/security tests should verify:

- Never return raw `SQLException.getMessage()` or stack traces to clients.
- Never auto-serialize `Throwable`/`cause` in JSON.
- Public error codes are stable, distinguishing validation, conflict, and system errors per policy.
- Logs/traces are sanitized, excluding passwords, tokens, and sensitive bind parameters.
- Even on error, tenants cannot infer another tenant's data.

Test with synthetic canary data, e.g. `sensitive-case-101@example.invalid`, trigger a unique violation, and verify the response excludes the canary when disclosure is prohibited. **Never use real secrets** in fixtures.

### 16.2. Repository behavior can depend on privileges and transaction context

A Spring Data JPA method may succeed under broad DB privileges in tests yet fail under production roles. Conversely, tests that always mock repository success hide SQL permissions and RLS policies. Some integration tests should run with **production-equivalent credentials/privileges**, enough to expose differences without using real user data.

## 17. When Tests Are Green Yet Production Fails: Root Cause Analysis

### 17.1. The test verified interaction instead of final state

```java
verify(accounts).credit(2L, 50L);
```

It looks as if the service “credited money”. Yet the DB adapter might run `UPDATE accounts SET balance=50` instead of `balance=balance+50`, or update the wrong row due to missing tenant scope. The mock test never sees the SQL. **Fix:** add adapter integration tests and assert committed DB state.

### 17.2. Tests ran single-threaded, production has concurrent writers

Tests creating two users sequentially see the unique check work. Production receives two simultaneous requests, and both observe `exists=false`. **Fix:** enforce a DB unique constraint and test concurrent inserts, then verify the service maps unique errors properly.

### 17.3. Tests only called `flush`, never committed

Inside default-rollback test transactions, `saveAndFlush()` passes yet bugs appear at commit or `AFTER_COMMIT` listeners fail to fire. **Fix:** test real commits, open a new connection/transaction to verify, and test post-commit workflows.

### 17.4. Tests used H2 while production uses PostgreSQL

Native queries pass in H2 compatibility mode yet PostgreSQL rejects syntax/indexes/functions or has different isolation. **Fix:** run migrations and repository tests on appropriate PostgreSQL, keeping H2 only where it supplies sufficient semantics.

### 17.5. Tests mocked the saved return object

A mocked `save()` returns an entity with an ID, yet the real adapter fails to read generated keys or maps enums wrongly. **Fix:** write then read from a fresh DB connection, verifying generated fields and mapping.

### 17.6. Tests checked retries without checking duplicate side effects

A mock throws conflict once then succeeds, so the test passes because the service retries twice. Production times out after commit, and the retry creates **two orders or two charges**. **Fix:** operation IDs, idempotent writes, and fault tests with lost ACK/unknown outcomes.

### 17.7. Transaction tests shared one connection across workers

Two threads fail to create two independent transactions, so outcomes do not represent contention between real clients. **Fix:** each worker borrows its own connection and transaction, checking both results and logs/metrics when needed.

### 17.8. Tests observed data only via cache or stale persistence context

The service returns the mutated entity so the test sees the new state, yet the DB rolled back or the primary still holds the old version. **Fix:** inspect the authoritative source via a new unit of work rather than treating a mutated in-memory object as proof of commit.

## 18. Checklist for Evaluating Evidence from a Mock-Based Test

When reviewing a test containing `mock(CustomerRepository.class)`, ask:

1. **What is the target under test?** Domain policy, service orchestration, or the data contract itself?
2. **Which methods are mocked?** If `save`, `findById`, and `delete` are all mocked, is any real persistence mechanism left running?
3. **What do assertions check?** Business state, public errors, method calls, or committed data?
4. **Is the naming overclaiming?** A test named `dataIsPersistedAtomically` that only runs `verify(save)` signals a scope mismatch.
5. **Which constraints protect the invariant?** Have UNIQUE, FK, CHECK, NOT NULL, versions, or SQL predicates been tested on a real DB?
6. **Is concurrency tested?** At least two independent connections/transactions, with a barrier-controlled schedule?
7. **Does it truly commit/roll back?** Or is the test wrapped in a transaction that auto-rolls back at the end?
8. **Are flush and commit distinguished?** Constraint/optimistic lock failures can surface late.
9. **Is the SQL/JPA adapter tested?** Mapping, generated columns, lazy loading, N+1, native queries?
10. **Does the test DB match engine/schema?** Are migrations, collations, versions, and isolation representative of production?
11. **Is post-failure state checked?** Reading final state from a new transaction, ensuring no partial writes?
12. **Are retries safe?** For unknown commits, are operation IDs/idempotency present?
13. **Are other system boundaries tested?** Outbox, cache, read replicas, duplicate messages, side effects?
14. **Are tenants and PII protected?** RLS/predicates, production roles, non-leaking responses/logs?
15. **Is the test reliable in CI?** Independent fixtures, timeouts, no improper connection sharing, no order dependency?
16. **Are conclusions stated at the right scope?** “Service handles mock response” differs from “database preserves invariant under all schedules”.

### 18.1. Template for interpreting test results

Instead of:

> “Tested `save()` with Mockito so account registration can never duplicate emails.”

Write:

> “Unit tests verify the service rejects registration when the repository reports the email exists. Integration tests on PostgreSQL with a unique constraint and two competing connections verify two inserts of the same email do not create two rows in the tested schedules. Failover/replication/restore cases were not covered by these two tests.”

This wording **respects the evidence boundary**, showing reviewers what was empirically proven and what still requires testing.

## 19. Practical Exercises: Replacing Assumptions with Right-Layered Tests

### 19.1. Exercise A — account registration

**Prompt:** `RegistrationService.register(email)` checks `existsByEmail()` before `save()`. Mockito unit tests are all green, yet production occasionally gets two profiles with the same email differing in case.

Design tests in order:

1. Define the product's **email uniqueness semantics**: case-sensitive or case-insensitive, where normalization happens, and which collation applies.
2. Write unit tests for validation and business errors when the repository reports a conflict.
3. Create a schema with a **constraint matching the chosen semantics**, not merely `UNIQUE(email)` when the product requires uniqueness on normalized email.
4. Run migrations on test PostgreSQL and test pairs of nearly identical values under normalization rules.
5. Fire two concurrent requests using two connections/transactions and verify only one insert succeeds.
6. Verify the API does not leak constraint names/sensitive values beyond the public contract.

**Passing criteria:** Only one account can be committed per email under the defined rules; contention yields a stable business outcome; tests do not depend on `sleep()` or scheduling luck.

### 19.2. Exercise B — money transfer

**Prompt:** A service calls `debit(A, 30)` then `credit(B, 30)`. Unit tests verify both methods are called once.

Add tests for:

1. **Transaction rollback:** Induce a failure in the credit step and verify no debit was committed.
2. **Concurrent transfer:** Two tasks both attempt to debit A; verify non-negative balance and accurate ledger/sum.
3. **Optimistic/pessimistic strategy:** If using versions or locking, trigger conflicts and verify full-transaction retries.
4. **Commit uncertainty:** Cut the response after commit and retry with the same operation ID; verify money is not transferred twice.
5. **Timeout budget:** When the DB is slow, the service returns an outcome or unknown status per contract; it does not retry infinitely.

**Passing criteria:** Balance and idempotency invariants hold under the tested schedules; unknown outcomes are never recorded as guaranteed rollbacks.

### 19.3. Exercise C — outbox and cache

**Prompt:** After `UPDATE orders`, the service directly calls `cache.evict()` and `eventPublisher.publish()`.

Create cases:

```text
Case 1: DB UPDATE succeeds, transaction rolls back.
Case 2: DB COMMIT completes, process crashes before publish.
Case 3: Broker receives event, ACK is lost.
Case 4: Reader loads stale DB version, pauses before cache PUT;
        writer commits new version and invalidates;
        reader resumes and PUTs stale version.
```

Propose an appropriate workflow: write to an **outbox** in the same transaction as the order when events must be durable; idempotent consumers by event ID; use versioning/repair for caches when stale fills must be avoided. Use mocks for retry/error-mapping policies, but test outbox atomicity against a real DB and fault/replay at the proper level.

**Passing criteria:** No events published for rolled-back transactions, no intent lost after commit, duplicate physical messages accepted without duplicate business side effects; cache preserves its published freshness guarantee.

### 19.4. Exercise D — reviewing a pull request

A pull request adds a test:

```java
@Test
void savesDataToDatabase() {
    CustomerRepository repository = mock(CustomerRepository.class);
    when(repository.save(any())).thenAnswer(i -> i.getArgument(0));

    RegistrationService service = new RegistrationService(repository);
    Customer created = service.register("unit@example.invalid");

    assertNotNull(created);
    verify(repository).save(any(Customer.class));
}
```

Ask four questions:

1. Does the test definitely reach `save()`, given `existsByEmail` defaults to `false` on the mock?
2. Does the test name **`savesDataToDatabase`** fit what is actually tested?
3. Which tests must be added to check generated IDs, unique constraints, commit, and re-reading?
4. If `save()` is called in reality yet the SQL uses a misspelled column name, would the current test catch it?

**Guidance:** The mock lets `existsByEmail` return the default boolean `false` and proceed to `save()`. The test only verifies repository invocation and the returned object; rename it to reflect **service interaction**, and add integration tests running the real adapter/schema and reading state from a new connection/transaction. It cannot catch misspelled SQL column names because no SQL is sent.

## 20. Self-Check Questions

**Question 1.** What does `verify(repository).save(any())` prove? Does it prove `COMMIT` succeeded?

**Hint:** It proves the mock received the expected call. No database/transaction necessarily ran, so it does not prove commit or durability.

**Question 2.** Why can a unit test of `existsByEmail` then `save` pass even when two users can register the same email?

**Hint:** The test creates no race between SELECT and INSERT. A DB unique constraint and tests with two independent transactions/connections are needed; the service must handle conflicts.

**Question 3.** Can a fake repository backed by `ConcurrentHashMap` prove PostgreSQL isolation?

**Hint:** No. Map thread-safety differs from MVCC, locks, snapshots, and transaction semantics. The get–compute–put sequence may also be non-atomic.

**Question 4.** Why can `@Transactional` on a Spring test method hide bugs that only happen at commit time?

**Hint:** The test typically auto-rolls back; it may never commit and `AFTER_COMMIT` listeners do not run. Test real commits when behavior depends on committing.

**Question 5.** Is JPA `entityManager.flush()` enough to prove data durability?

**Hint:** Not yet. Flush only sends changes within the current transaction; the transaction can still roll back or fail at commit.

**Question 6.** Does H2 running a native SQL query prove the query is compatible with production PostgreSQL?

**Hint:** No. Dialects, constraints, types, isolation, and extensions can differ; run integration tests on a compatible engine/schema when needed.

**Question 7.** What are the minimum ingredients needed to test lost updates?

**Hint:** Multiple independent transactions/connections, deterministic initial data, a controlled schedule letting both read stale data, and assertions on final committed state.

**Question 8.** Why does a mock configured to throw `SerializationFailure` not prove production retries are correct?

**Hint:** The mock only tests the exception-handling branch. You must prove the real DB throws the error under matching conditions, the old transaction rolled back, and the retry uses a fresh transaction/data read.

**Question 9.** `@Version` is declared on an entity. Does a passing mock `save(entity)` test prove optimistic locking works?

**Hint:** No. Two independent persistence contexts must write concurrently, checking version errors at flush/commit alongside final DB state.

**Question 10.** When `Connection.commit()` throws a timeout, can we be sure the DB didn't save so the client can retry the debit?

**Hint:** No. The ACK may be lost after commit; durable operation IDs and reconciliation are required, not blind retries.

**Question 11.** Does a unit test mocking both `orderRepository` and `eventPublisher` to be called once guarantee events aren't lost after a crash?

**Hint:** No. You need tests for transactional outbox or durable workflows across commit–crash–publish and idempotent consumers.

**Question 12.** Are real integration tests sufficient to prove every production execution will succeed?

**Hint:** Not completely. They increase evidence for the tested conditions/schemas/schedules. Failover, replication, hardware faults, workloads, and untested schedules can still lie outside scope.

**Question 13.** Why can re-reading data through the same `EntityManager` after `save()` trick a test into thinking data committed?

**Hint:** The first-level cache returns the managed object holding RAM state; end the transaction and read from a new context/connection when the goal is committed data.

**Question 14.** What is the best way to combine fast unit tests with data correctness checks?

**Hint:** Use mocks to test domain/service decisions; DB integration for schema, SQL, commit/rollback; concurrency tests for races/isolation; system/fault tests for crashes, retries, and external systems. Match each invariant to a test level capable of observing it.

**Key takeaway:** **Repository mocks are tools for testing decisions and interactions at application boundaries, not substitutes for a real database.** To evaluate data correctness in Java persistence, verify invariants right where they are enforced: constraints, transactions, isolation, JDBC/JPA mappings, and retry/recovery mechanisms. Combine multiple test levels, read post-commit state from an authoritative source, construct concurrent schedules, and **only draw conclusions within what the test actually observed**.
