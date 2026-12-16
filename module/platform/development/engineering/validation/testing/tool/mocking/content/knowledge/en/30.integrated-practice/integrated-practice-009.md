# Comparing Mock, Fake, and Integration Tests at the Same Boundary

## 1. Three Ways to Test the Same Contract, Answering Three Different Questions

When testing Java, the question is not merely "should we use Mockito or not?" What matters more is **where we draw the test boundary** and **what evidence we need** about application behavior.

Suppose a newsletter subscription service depends on `SubscriberRepository`. The service must check whether an email already exists, insert a record for a new email, and avoid creating a duplicate record when the email is already registered. We can test that exact boundary in three ways:

1. **Mock:** Mockito replaces the repository with an object scripted per scenario. The test verifies **the service's orchestration logic and calls**.
2. **Fake:** An in-memory `Map`-backed repository holding real state across calls. The test verifies **multi-operation behavior** without needing a database.
3. **Integration test:** A real JDBC repository running against a test database. The test verifies **SQL, data mapping, and schema constraints** alongside service behavior.

All three are useful, yet **none fully replaces the others**. Calling `verify(repository).save(...)` on a mock does not mean data was persisted; a fake saving data properly does not prove production `INSERT` SQL is right; and a green integration test does not guarantee every service error branch is adequately tested.

**Goal of this lesson:** compare **mock, fake, and integration tests at the same `SubscriberRepository` boundary** using Java 17, JUnit Jupiter, and Mockito, so you can pick the right test double for the goal and avoid tests that break on refactoring.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we practiced stubbing, argument matchers, `verify`, `ArgumentCaptor`, and distinguishing mock/stub/fake/spy. This integrated practice lesson ties those techniques together into a multi-layered testing strategy.

### After This Lesson, You Will Be Able To

- Clearly state the **unit under test** and `SubscriberRepository`'s responsibilities.
- Write a Mockito unit test without touching any database.
- Build a stateful fake with an isolated lifecycle per test.
- Write a JDBC integration test against a real schema in an H2 test database.
- Distinguish guarantees around SQL/schema, state, interactions, and business rules.
- Recognize gaps between H2 fakes/test DBs and production databases.
- Combine test layers sufficiently while keeping refactoring flexible.

## 2. Sample Architecture: A Repository Port Between Business Logic and Infrastructure

```mermaid
flowchart LR
    T["JUnit test"] --> S["Real RegistrationService"]
    S --> P["SubscriberRepository (port)"]
    M["Mockito mock"] -.->|test service| P
    F["InMemorySubscriberRepository (fake)"] -.->|test state| P
    J["JdbcSubscriberRepository (real adapter)"] -.->|implements| P
    J --> D[("H2/PostgreSQL database")]
```

In production code, the service sees only the `SubscriberRepository` interface. It knows **nothing** about JDBC, SQL tables, H2, or `HashMap`. Each test suite plugs in a different implementation of **that exact same interface**:

| Layer | Real objects executing | Replaced or controlled objects | Primary contract |
| --- | --- | --- | --- |
| Mock unit test | `RegistrationService`, domain records | `SubscriberRepository` created by Mockito | Business decisions and invocations |
| Fake service test | `RegistrationService`, fake repository, domain records | No external DB; state stored in a `Map` | Read/write call sequences and state |
| JDBC integration test | `RegistrationService`, `JdbcSubscriberRepository`, test SQL engine | Controlled test DB with schema | SQL, mapping, constraints, and service–repository collaboration |

Never call a fake-backed test an *integration test with a real database* simply because two classes collaborate. A fake is still a **test double**. Conversely, an integration test may use in-memory H2: what distinguishes it from a fake is that SQL executes inside a **real database engine**, even if it is not production PostgreSQL.

## 3. Shared Rules Across All Three Suites

For a fair comparison, we keep business rules and inputs identical across all three approaches.

**Assumed contract:**

- `subscriberId` is non-null and non-blank.
- Email is trimmed and lowercased using `Locale.ROOT` before querying or saving.
- In this example, email must minimally contain characters both before and after `@`.
- If the email does not exist yet, the service persists a `Subscriber` and returns `CREATED`.
- If the email already exists, return `ALREADY_REGISTERED` with the existing ID, **without saving again**.
- The repository ensures each email is stored at most once; the JDBC adapter relies on the database unique constraint.

Normalizing emails by lowercasing the entire string is an **illustrative rule for this lesson**, not right for every email system. Production systems must define canonicalization policies per requirements, Unicode rules, and identity standards. Checking for `@` is likewise minimal validation, **not** a full RFC validator.

### Trio of Scenarios Used for Comparison

| Scenario | Input | Expectation |
| --- | --- | --- |
| Create new | ID `S-1`, email `" LAN@Example.Test "` | Normalized to `lan@example.test`; saves one record; returns `CREATED(S-1)` |
| Already exists | Register same email with ID `S-2` | Returns `ALREADY_REGISTERED(S-1)`; creates no second record |
| Storage-layer duplicate | Bypass service, call `save(...)` twice with same email | Repository must reject duplicates; database must enforce unique constraint |

The third scenario **cannot be proven** by Mockito `verify(...)` alone. It must be tested against actual storage implementations.

## 4. Shared Production Code for All Three Approaches

All production files below live in package `com.example.subscription` under `src/main/java/com/example/subscription/`. Each `public` declaration belongs in a matching Java file.

### 4.1. Domain Record `Subscriber`

File `Subscriber.java`:

```java
package com.example.subscription;

public record Subscriber(String id, String email) {
    public Subscriber {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        if (email == null || email.isBlank()
                || !email.contains("@")) {
            throw new IllegalArgumentException("email is required");
        }
    }
}
```

This is a **real** domain object. Mocking the repository does not mean mocking `Subscriber`. Records provide value-based equality, ideal for comparing expected results in tests.

### 4.2. Domain Outcomes

`RegistrationOutcome.java`:

```java
package com.example.subscription;

public enum RegistrationOutcome {
    CREATED,
    ALREADY_REGISTERED
}
```

`RegistrationResult.java`:

```java
package com.example.subscription;

public record RegistrationResult(
        RegistrationOutcome outcome,
        String subscriberId) {}
```

### 4.3. One Repository Interface, Not Three Separate Interfaces

`SubscriberRepository.java`:

```java
package com.example.subscription;

import java.util.Optional;

public interface SubscriberRepository {
    Optional<Subscriber> findByEmail(String normalizedEmail);
    void save(Subscriber subscriber);
}
```

Two operations suffice for this lesson:

- `findByEmail(...)` looks up by normalized email.
- `save(...)` persists the object; if a constraint is violated, the implementation throws according to its contract.

Never expose `Connection`, `ResultSet`, or `HashMap` in this interface. Those belong to **implementations**, not the ubiquitous domain language.

### 4.4. Real SUT: `RegistrationService`

File `RegistrationService.java`:

```java
package com.example.subscription;

import java.util.Locale;
import java.util.Objects;
import java.util.Optional;

public final class RegistrationService {
    private final SubscriberRepository repository;

    public RegistrationService(SubscriberRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public RegistrationResult register(
            String subscriberId, String rawEmail) {
        if (subscriberId == null || subscriberId.isBlank()
                || rawEmail == null) {
            throw new IllegalArgumentException("Invalid registration");
        }

        String email = rawEmail.trim().toLowerCase(Locale.ROOT);
        int at = email.indexOf('@');
        if (at <= 0 || at == email.length() - 1) {
            throw new IllegalArgumentException("Invalid email");
        }

        Optional<Subscriber> existing = repository.findByEmail(email);
        if (existing.isPresent()) {
            return new RegistrationResult(
                    RegistrationOutcome.ALREADY_REGISTERED,
                    existing.get().id());
        }

        repository.save(new Subscriber(subscriberId, email));
        return new RegistrationResult(
                RegistrationOutcome.CREATED, subscriberId);
    }
}
```

The service knows **when** to read/save, without knowing whether data lives in a mock, a `Map`, or a SQL table. Across all three suites, **the service itself is never mocked**.

### 4.5. Atomicity and Concurrency Contention

The `findByEmail → save` flow has a *check-then-act* gap: two concurrent requests can both read "not found" and both attempt to insert. Mock unit tests or unsynchronized fakes will not fully surface this race.

With a real database, a unique constraint still prevents duplicate rows, though one request fails on insert. **The sample service does not translate contention errors into `ALREADY_REGISTERED`.** Production systems need idempotency, transaction/unique-violation handling, or atomic upsert semantics matching DB behavior and business rules.

Never conclude "concurrency-safe" just because registering the same email **sequentially** twice passes.

## 5. Approach 1 — Unit Test With a Mockito Mock Repository

### 5.1. Objective

Here we want to verify:

- Is the email normalized before querying?
- If no subscriber exists, does the service request saving **the exact object**?
- If one already exists, does the service return the existing ID and **skip calling `save`**?
- Is bad input rejected before touching the repository?

No database is opened, no SQL runs, and no schema is checked.

### 5.2. JUnit Jupiter + Mockito Suite

File `src/test/java/com/example/subscription/RegistrationServiceMockTest.java`:

```java
package com.example.subscription;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceMockTest {
    @Mock SubscriberRepository repository;

    // Each test receives a fresh mock via MockitoExtension.
    @Test
    void savesNormalizedEmailWhenSubscriberIsNew() {
        RegistrationService service = new RegistrationService(repository);
        when(repository.findByEmail("lan@example.test"))
                .thenReturn(Optional.empty());

        RegistrationResult result =
                service.register("S-1", " LAN@Example.Test ");

        assertEquals(
                new RegistrationResult(RegistrationOutcome.CREATED, "S-1"),
                result);
        verify(repository).findByEmail("lan@example.test");

        ArgumentCaptor<Subscriber> captor =
                ArgumentCaptor.forClass(Subscriber.class);
        verify(repository).save(captor.capture());
        assertEquals(new Subscriber("S-1", "lan@example.test"),
                captor.getValue());
    }

    @Test
    void doesNotSaveAgainWhenEmailAlreadyExists() {
        RegistrationService service = new RegistrationService(repository);
        when(repository.findByEmail("lan@example.test"))
                .thenReturn(Optional.of(
                        new Subscriber("S-1", "lan@example.test")));

        RegistrationResult result =
                service.register("S-2", "LAN@example.test");

        assertEquals(
                new RegistrationResult(
                        RegistrationOutcome.ALREADY_REGISTERED, "S-1"),
                result);
        verify(repository, never()).save(any(Subscriber.class));
    }

    @Test
    void invalidEmailDoesNotTouchRepository() {
        RegistrationService service = new RegistrationService(repository);

        assertThrows(IllegalArgumentException.class,
                () -> service.register("S-3", "not-an-email"));

        verifyNoInteractions(repository);
    }
}
```

### 5.3. Interpreting the Mock Test Results

`when(repository.findByEmail(...)).thenReturn(...)` creates a canned response; it saves nothing. `verify(repository).save(...)` proves the service requested saving, **not that a row exists in the DB**.

In the new-subscriber test, `ArgumentCaptor` inspects the normalized email; because `Subscriber` is a record, the test could also be shorter:

```java
verify(repository).save(
        new Subscriber("S-1", "lan@example.test"));
```

Choose whichever style fits best. Captors help with multi-field commands; direct equality is short and clear for simple payloads. You do not need both verifications on **the exact same invocation**.

In the already-exists branch, `never().save(...)` is a meaningful check: the contract **forbids creating a second record**. Avoid adding `verifyNoMoreInteractions(...)` on every mock to lock tests onto step-by-step execution. If the service is refactored while preserving outputs and side effects, tests should not break needlessly.

### 5.4. What Mockito Cannot Catch Here

If the real JDBC adapter has broken SQL such as:

```sql
INSERT INTO subscribers (subscriber_id, email_address) VALUES (?, ?);
```

while the schema column is named `email`, all three mock tests still pass. They **never execute the adapter**, so they cannot catch wrong column names, transaction bugs, missing unique constraints, or database type mismatches.

## 6. Approach 2 — Stateful In-Memory Fake Repository

Mocks fit scripted responses and targeted interaction verification. When a scenario performs multiple *write-then-read* steps, stubbing every lookup becomes awkward:

```java
when(repository.findByEmail("lan@example.test"))
        .thenReturn(Optional.empty())
        .thenReturn(Optional.of(
                new Subscriber("S-1", "lan@example.test")));
```

Chained stubbing like that encodes a **test-dictated response schedule**, performing no real storage logic. A stateful fake reflects earlier `save(...)` calls naturally in subsequent `findByEmail(...)` calls.

### 6.1. A Fake Is a Real Implementation of the Interface, Yet Not a Real DB

Place `InMemorySubscriberRepository.java` under `src/test/java/com/example/subscription/`:

```java
package com.example.subscription;

import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemorySubscriberRepository implements SubscriberRepository {
    private final Map<String, Subscriber> byEmail = new HashMap<>();

    @Override
    public Optional<Subscriber> findByEmail(String normalizedEmail) {
        return Optional.ofNullable(byEmail.get(normalizedEmail));
    }

    @Override
    public void save(Subscriber subscriber) {
        Objects.requireNonNull(subscriber, "subscriber");
        if (byEmail.containsKey(subscriber.email())) {
            throw new IllegalStateException("Duplicate email");
        }
        byEmail.put(subscriber.email(), subscriber);
    }

    int size() {
        return byEmail.size();
    }
}
```

This fake implements both methods with real state. It uses no Mockito, SQL, transactions, or JPA. It intentionally enforces uniqueness only by **email**; it does not yet simulate primary-key uniqueness on ID, isolation, collation, or atomicity under concurrency.

This is a **documented limitation**, not a reason to assume fakes always behave identically to production. When relying heavily on a fake, test the exact contract the fake claims to uphold.

### 6.2. Testing the Same Service Without Stubbing the Repository

File `src/test/java/com/example/subscription/RegistrationServiceFakeTest.java`:

```java
package com.example.subscription;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class RegistrationServiceFakeTest {
    private InMemorySubscriberRepository repository;
    private RegistrationService service;

    @BeforeEach
    void setUp() {
        // Fresh state per test; never share a static fake.
        repository = new InMemorySubscriberRepository();
        service = new RegistrationService(repository);
    }

    @Test
    void writeThenReadUsesSameStoredSubscriber() {
        RegistrationResult created =
                service.register("S-1", " LAN@Example.Test ");

        assertEquals(
                new RegistrationResult(RegistrationOutcome.CREATED, "S-1"),
                created);
        assertEquals(
                Optional.of(new Subscriber("S-1", "lan@example.test")),
                repository.findByEmail("lan@example.test"));
        assertEquals(1, repository.size());
    }

    @Test
    void repeatedRegistrationDoesNotCreateSecondRecord() {
        assertEquals(
                RegistrationOutcome.CREATED,
                service.register("S-1", "LAN@example.test").outcome());

        RegistrationResult second =
                service.register("S-2", "lan@example.test");

        assertEquals(
                new RegistrationResult(
                        RegistrationOutcome.ALREADY_REGISTERED, "S-1"),
                second);
        assertEquals(1, repository.size());
    }

    @Test
    void fakeRejectsDuplicateEmailAtStorageBoundary() {
        repository.save(new Subscriber("S-1", "lan@example.test"));

        assertThrows(IllegalStateException.class,
                () -> repository.save(
                        new Subscriber("S-2", "lan@example.test")));
        assertEquals(1, repository.size());
    }
}
```

### 6.3. Strengths and Limitations of Fakes

Compared to Mockito mocks, a fake lets you verify **consistency across a chain of operations** without scripting each `thenReturn(...)`. If the service calls `save(...)` with the wrong email, later reads expose the discrepancy.

However, the fake above differs sharply from a real database:

- `HashMap` executes no SQL, column-name mappings, or JDBC parameter bindings.
- It enforces no separate primary-key constraint on `subscriber_id`.
- There are no transaction rollbacks, isolation levels, deadlocks, retries, or connection failures.
- `String` key equality may differ from database collation and case sensitivity.
- It is not thread-safe; testing concurrent requests against it produces unreliable results.
- It can share **the exact same bug as production** if both implementations encode the same mistaken assumption.

Hence fake-backed tests supplement unit tests and must never be treated as proof of production SQL correctness.

## 7. Approach 3 — Integration Test With JDBC Repository and Database

Now keep `SubscriberRepository` and `RegistrationService` unchanged, but swap in an adapter that **actually executes SQL**. For a compact, standalone example without requiring an external DB server, we use in-memory H2.

**Important distinctions:**

- H2 here is a **real database engine**, and `JdbcSubscriberRepository` is the real JDBC adapter. Thus this is an **integration test against H2**.
- H2 **is not production PostgreSQL/MySQL**. Passing on H2 proves only the contract against H2 and the test-created schema—not production SQL dialects, indexes, collations, or migrations.
- When production-database compatibility matters, test against the same engine and real migrations, such as PostgreSQL via Testcontainers.

### 7.1. SQL Schema With Constraints Independent of Java

Create the test table:

```sql
CREATE TABLE subscribers (
    subscriber_id VARCHAR(64) PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);
```

Unlike mocks, the database engine actually enforces:

- `INSERT` into declared columns.
- `SELECT` filtering by email.
- `PRIMARY KEY` constraint on ID.
- `NOT NULL` and `UNIQUE` constraints on email.

`VARCHAR(320)` is an illustrative bound; production may require different column types, collations, or indexes per DB and domain rules.

### 7.2. Infrastructure Exception for the Adapter

File `RepositoryAccessException.java` in the production package:

```java
package com.example.subscription;

import java.sql.SQLException;

public final class RepositoryAccessException extends RuntimeException {
    public RepositoryAccessException(String operation, SQLException cause) {
        super("Repository operation failed: " + operation, cause);
    }
}
```

The adapter uses this wrapper so checked `SQLException` does not leak into the domain interface. Production code may distinguish unique-constraint violations from connection/timeout failures rather than wrapping them uniformly; here we keep it minimal and **never swallow errors**.

### 7.3. Real JDBC Implementation

File `JdbcSubscriberRepository.java`:

```java
package com.example.subscription;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

import javax.sql.DataSource;

public final class JdbcSubscriberRepository implements SubscriberRepository {
    private final DataSource dataSource;

    public JdbcSubscriberRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    @Override
    public Optional<Subscriber> findByEmail(String normalizedEmail) {
        String sql = """
                SELECT subscriber_id, email
                FROM subscribers
                WHERE email = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setString(1, normalizedEmail);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Subscriber(
                        rows.getString("subscriber_id"),
                        rows.getString("email")));
            }
        } catch (SQLException error) {
            throw new RepositoryAccessException("findByEmail", error);
        }
    }

    @Override
    public void save(Subscriber subscriber) {
        Objects.requireNonNull(subscriber, "subscriber");
        String sql = """
                INSERT INTO subscribers (subscriber_id, email)
                VALUES (?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setString(1, subscriber.id());
            statement.setString(2, subscriber.email());
            statement.executeUpdate();
        } catch (SQLException error) {
            throw new RepositoryAccessException("save", error);
        }
    }
}
```

This implementation uses `PreparedStatement` instead of string concatenation, and closes connections, statements, and result sets via `try-with-resources`. It is minimal: each method opens its own connection and auto-commits per `DataSource` defaults; it **does not span `findByEmail → save` in a single transaction**.

For transactional business operations, design transaction/persistence boundaries explicitly. This lesson does not suggest this minimal code resolves production race conditions or transactional consistency.

### 7.4. Dependencies Needed for Testing

In a Java project with compatible dependency management, required components include:

```text
Production:
  Java 17+
  java.sql and javax.sql (JDK)
  JDBC driver matching production database (when needed)

Test:
  org.junit.jupiter:junit-jupiter
  org.mockito:mockito-junit-jupiter  (needed only for mock tests)
  com.h2database:h2               (H2 JDBC driver for integration tests)
```

This example pins no specific versions; select compatible JUnit Jupiter, Mockito, and H2 versions via your project's BOM or version catalog. Mockito is unnecessary in the JDBC test—one benefit of separating test types.

### 7.5. Complete Integration Test With H2

Create `src/test/java/com/example/subscription/RegistrationServiceJdbcIntegrationTest.java`:

```java
package com.example.subscription;

import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class RegistrationServiceJdbcIntegrationTest {
    private JdbcDataSource dataSource;
    private JdbcSubscriberRepository repository;
    private RegistrationService service;

    @BeforeEach
    void setUp() throws SQLException {
        String databaseName = "subscribers_"
                + UUID.randomUUID().toString().replace("-", "");

        dataSource = new JdbcDataSource();
        dataSource.setURL(
                "jdbc:h2:mem:" + databaseName + ";DB_CLOSE_DELAY=-1");

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.executeUpdate("""
                    CREATE TABLE subscribers (
                        subscriber_id VARCHAR(64) PRIMARY KEY,
                        email VARCHAR(320) NOT NULL UNIQUE
                    )
                    """);
        }

        repository = new JdbcSubscriberRepository(dataSource);
        service = new RegistrationService(repository);
    }

    @Test
    void registersAndPersistsRowInActualDatabase() throws SQLException {
        RegistrationResult result =
                service.register("S-1", " LAN@Example.Test ");

        assertEquals(
                new RegistrationResult(RegistrationOutcome.CREATED, "S-1"),
                result);
        assertEquals(
                Optional.of(new Subscriber("S-1", "lan@example.test")),
                repository.findByEmail("lan@example.test"));

        // Verify independently via JDBC, not solely through the adapter itself.
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "SELECT subscriber_id, email " +
                     "FROM subscribers WHERE email = ?")) {

            statement.setString(1, "lan@example.test");
            try (ResultSet rows = statement.executeQuery()) {
                assertTrue(rows.next());
                assertEquals("S-1", rows.getString("subscriber_id"));
                assertEquals("lan@example.test", rows.getString("email"));
                assertFalse(rows.next());
            }
        }
    }

    @Test
    void registeringSameEmailTwicePersistsOnlyOneRow()
            throws SQLException {
        RegistrationResult first =
                service.register("S-1", "lan@example.test");
        RegistrationResult second =
                service.register("S-2", "LAN@EXAMPLE.TEST");

        assertEquals(RegistrationOutcome.CREATED, first.outcome());
        assertEquals(
                new RegistrationResult(
                        RegistrationOutcome.ALREADY_REGISTERED, "S-1"),
                second);

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(
                     "SELECT COUNT(*) FROM subscribers")) {
            assertTrue(rows.next());
            assertEquals(1, rows.getInt(1));
        }
    }

    @Test
    void databaseEnforcesUniqueEmailEvenWithoutServiceCheck() {
        repository.save(new Subscriber("S-1", "lan@example.test"));

        RepositoryAccessException error =
                assertThrows(RepositoryAccessException.class,
                        () -> repository.save(
                                new Subscriber("S-2", "lan@example.test")));

        // H2 uses SQLState 23505 for unique constraint violations.
        SQLException sqlError = (SQLException) error.getCause();
        assertEquals("23505", sqlError.getSQLState());
    }
}
```

**Why give each test a unique database name?** With H2 `mem:` and `DB_CLOSE_DELAY=-1`, data persists across connections until the JVM closes the database. Unique database names keep test A from accidentally reading test B's rows under parallel execution. In large suites, weigh the memory cost and cleanup strategy for multiple databases, keeping **test isolation** front and center.

### 7.6. What Does This JDBC Test Prove?

The first test simultaneously checks:

- The service normalizes the email and returns the right outcome.
- The adapter executes `INSERT` matching the schema.
- `findByEmail` executes `SELECT` and maps JDBC rows into `Subscriber`.
- An **independent query outside repository methods** reads the persisted row, guarding against symmetric bugs where both `save` and `findByEmail` fail in matching ways yet round-trip green.

The duplicate test invokes **the adapter directly**, bypassing the service's `findByEmail` guard. That provides direct proof that **the database engine enforces the unique constraint**—whereas the fake checked uniqueness only via `HashMap`.

If `INSERT` uses a wrong column name, references a missing table, binds parameters backward, or lacks a unique constraint in the schema, integration tests can catch it—depending on scenarios and assertions.

### 7.7. What H2 Still Does Not Prove

Even though real JDBC executes, H2 **does not guarantee**:

- Production PostgreSQL/MySQL accepts identical SQL syntax, casts, functions, and column types.
- Collations, case sensitivity, normalization, or unique indexes match production behavior.
- Real Flyway/Liquibase migrations produce the expected production schema.
- Transaction isolation, locking, deadlocks, and concurrent inserts behave identically.
- Production networking, connection pooling, TLS, credentials, or permissions are wired right.

For PostgreSQL-backed systems, add integration tests running **real PostgreSQL via Testcontainers** with project migrations applied, especially when queries or consistency depend on engine behavior. Testcontainers needs a compatible Docker/container runtime, so configure pipelines accordingly for stability.

## 8. Comparing All Three Approaches on the **Exact Same Scenario**

Suppose a user registers email `" LAN@Example.Test "` first and then re-registers under ID `S-2`.

| Question | Mockito mock | In-memory fake | JDBC integration with H2 |
| --- | --- | --- | --- |
| Does service normalize email before calling port? | **Yes**, verify exact argument | **Yes**, read state by normalized email | **Yes**, inspect DB row/query |
| On new registration, does service request `save`? | **Yes**, `verify`/`ArgumentCaptor` | **Indirectly**, via stored state | **Yes**, real row in table |
| Does reading back return the saved record? | Only if test programs successive stubs | **Yes**, fake holds state | **Yes**, real SELECT |
| Does re-registering avoid a second record? | **Yes**, `never().save` in existing branch | **Yes**, `size() == 1` | **Yes**, `COUNT(*) == 1` |
| Do SQL `INSERT`/`SELECT` match table/columns? | **No** | **No** | **Yes**, against H2 schema |
| Does the database enforce real `UNIQUE`? | **No** | **No**, only fake duplicate check | **Yes**, against H2 |
| Does production PostgreSQL share identical semantics? | **No** | **No** | **Not enough**, if testing H2 only |
| Runs without any DB engine? | **Yes** | **Yes** | **No** |
| Infrastructure overhead / runtime? | Usually lowest | Low | Higher, setup-dependent |
| Risk of brittleness from verifying implementation? | Higher if over-verified | Lower when asserting state | Lower on outcome/schema assertions, yet tied to real SQL/schema |

**No single column always wins.** Each test kind supplies different evidence. Pick by risk: orchestration logic, stateful consistency, or persistence compatibility.

### 8.1. Do Not Use `verify(...)` Instead of Checking Stored Data

```java
verify(repository).save(expectedSubscriber);
```

makes sense only on a **mock** when the call itself is what you are checking. On a fake or real JDBC adapter, assert **state or observable results**:

```java
assertEquals(
        Optional.of(new Subscriber("S-1", "lan@example.test")),
        repository.findByEmail("lan@example.test"));
```

In integration tests, also query SQL rows independently as shown in Section 7.5. Spying on a JDBC repository merely to `verify` `save(...)` adds overhead and implementation coupling without improving SQL evidence.

### 8.2. Do Not Assume a Fake Catches Concurrency Bugs

Our `HashMap` fake is created per test and runs sequentially. It suffices for *write-then-read* behavior, yet simulates zero database transactions.

If the requirement is "two concurrent requests registering the same email must create only one row," you need boundary tests and production mechanisms: **database unique constraints**, duplicate-exception handling or atomic upserts, and real concurrent execution tests. A passing sequential fake does not provide that evidence.

## 9. A Shared Contract Test Reusable Across Fake and JDBC

When multiple implementations share one interface, you can write a **repository contract test** for shared properties, for example:

```java
package com.example.subscription;

import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;

abstract class SubscriberRepositoryContractTest {
    protected abstract SubscriberRepository createEmptyRepository();

    @Test
    void savedSubscriberCanBeFoundByEmail() {
        SubscriberRepository repository = createEmptyRepository();
        Subscriber subscriber =
                new Subscriber("S-1", "lan@example.test");

        repository.save(subscriber);

        assertEquals(
                Optional.of(subscriber),
                repository.findByEmail("lan@example.test"));
    }
}
```

Each implementation can supply a subclass creating an empty repository:

- Fake subclass returns `new InMemorySubscriberRepository()`.
- JDBC subclass sets up a test database/schema and returns `new JdbcSubscriberRepository(dataSource)`.

This is an **extensible skeleton**, not two finished subclasses; reuse Section 7.5's H2 setup when implementing the JDBC subclass. JUnit Jupiter inherits `@Test` methods from abstract superclasses.

The benefit is verifying shared rules across both fake and database. Still, contract tests do not replace **implementation-specific tests** for SQL constraints, transactions, queries, or implementation limits. Never abstract away every DB assertion into a "shared contract" if doing so hides valuable database evidence.

## 10. Which Boundaries Need Mocks, Fakes, or Integration?

Practical selection criteria:

| Criterion | Mock | Fake | Integration test |
| --- | --- | --- | --- |
| Testing service branches | **Great fit** | Fits when state simplifies scenarios | Often too heavy for every branch |
| Multiple consecutive write/read steps | Chained stubbing gets cumbersome | **Great fit** | Fits when DB semantics matter |
| Simulating infrastructure failures on demand | `thenThrow(...)` directly | Fake must be built to inject errors | Needs environment/fault injection |
| Proving SQL/mapping/constraints | No | No | **Right tool** |
| Environmental dependency & speed | Low | Low | Higher |
| Swapping adapter implementation behind stable port | Tests rarely change | Tests rarely change | Adapter tests may need updates |
| Catching bugs inside the fake itself | Not applicable | Needs dedicated contract tests | Real DB acts as reference |
| Covering production engine compatibility | No | No | Only with matching engine/schema/migrations |

### 10.1. When to Prefer a Mock

Pick Mockito mocks when verifying **SUT business decisions** across small, distinct scenarios:

- Subscriber exists vs. does not exist.
- `save(...)` throws an error.
- Invalid input never touches the repository.
- Side effect happens or is forbidden at the boundary.

Keep stubs local to each test instead of declaring every response in `@BeforeEach`. `verify(...)` only contractual interactions, keeping expected outputs independent of stubs.

### 10.2. When a Fake Is Simpler Than a Mock

Pick a fake when tests need a consistent stateful model across multiple steps:

- Save then read.
- Create then query from another view.
- Repeated registrations.
- Testing higher-level behavior where dozens of `when(...)` stubs obscure intent.

Keep fakes small, clear in rules, per-test in lifecycle, and covered by contract tests. If your fake starts reimplementing SQL dialects, transaction isolation, retries, and schema migrations, you are writing an in-memory database—switch to integration tests instead.

### 10.3. When Integration Tests Are Mandatory

Choose integration tests whenever bugs can live in the **interaction between adapter and real infrastructure**:

- Wrong SQL table or column names.
- JPA mappings diverging from schema.
- Unique, foreign-key, or check constraints.
- HTTP serialization, paths/queries/headers, or status mappings.
- Transaction rollbacks and isolation.
- DB engine behaviors or real API quirks absent from fakes.

Integration tests are only as reliable as the **real infrastructure they exercise**. H2 tests do not guarantee PostgreSQL; stubbed HTTP responses do not prove real providers accept your requests.

## 11. Failure Injection: Three Approaches Catch Different Faults

One way to evaluate suite strength is injecting faults into each layer and checking which tests fail.

| Intentional fault | Mock test | Fake test | JDBC integration test |
| --- | --- | --- | --- |
| Service skips email normalization | **Catches** via exact `verify(findByEmail)` | Can catch via state/re-registration | Can catch via stored row/query |
| Service calls `save` twice | **Catches** if checking call count | Fake blocks duplicate or shows odd state | DB constraint blocks duplicate |
| Fake keys map incorrectly | Does not run fake | **Catches** on write-read | Unrelated to fake |
| JDBC changes `email` to `email_address` | No | No | **Catches** on insert/query |
| DB drops unique constraint | No | No | **Catches** via direct JDBC duplicate insert |
| Service sees "already exists" yet still saves | **Catches** via `never().save(...)` | Catches via duplicate/state | Blocked by constraint |
| PostgreSQL collation differs from H2 | No | No | **Uncertain**, if running H2 only |
| Two concurrent requests register same email | Standard mock unit insufficient | Sequential fake insufficient | Needs concurrency/transaction test on real engine |

**"Catches"** in this table means **capability given well-designed tests and assertions**, not an automatic result of any DB test. An integration test that never attempts a duplicate insert will miss a dropped unique constraint even while running a real DB.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only mocks and concluding data persisted | No SQL or database ever ran | Add adapter/integration tests |
| Calling a fake a "real database" | Misses schema, transactions, collations, indexes | Document fake boundaries clearly |
| Running H2 integration tests and assuming production PostgreSQL works | Dialect/semantics mismatch | Run matching engine and migrations when needed |
| One `static` fake shared across the suite | Cross-test data leaks, parallel flakiness | Fresh fake per test |
| Mocking `RegistrationService` itself | Business logic never runs | Construct real SUT |
| Scattering `verifyNoMoreInteractions(...)` everywhere | Locks tests to implementation details | Verify key constraints and outcomes |
| Using `anyString()` for email when normalization is contractual | Masks passing unnormalized email | Stub/verify exact normalized argument |
| Fake always returns the same subscriber | Ignores write/read state | Write stateful fake or use mock if stubbing suffices |
| Integration test reads back only via same adapter mapping | Symmetric write/read bugs slip past | Add independent SQL assertions where appropriate |
| Believing check-then-save is concurrency-safe | Race triggers duplicate failures | DB unique + atomic/idempotent design |
| Skipping database unique-constraint tests | Broken migrations/schemas slip into production | Test duplicate inserts directly at the adapter |
| Expecting fakes and DBs to match every error detail | Over-complex, error-prone fake | Share core contract and keep DB semantics separate |

## 13. Practical Implementation Workflow in Real Projects

1. **Specify the port contract:** clearly document `findByEmail` and `save` semantics, inputs, and key errors.
2. **Separate test subjects:** testing `RegistrationService` is distinct from testing `JdbcSubscriberRepository`.
3. **Write high-value mock unit tests:** existing subscriber, new creation, input validation, and repository failures.
4. **Add a fake only when stateful scenarios genuinely benefit:** keep fakes small and per-test; do not build them just to try every double.
5. **Use shared contract tests across multiple implementations:** verify shared save/find and duplicate policies.
6. **Write adapter integration tests:** initialize schema/fixtures, run real JDBC, verify persisted data via an independent query path.
7. **For critical production DBs:** run the matching engine and real migrations (e.g., via Testcontainers), especially where SQL/transactions/constraints matter.
8. **Ensure test isolation:** unique DB names/schemas, transaction rollbacks, or cleanups; never rely on test execution order.
9. **Keep assertions contract-driven:** avoid over-verifying call graphs; never compute expected values using production code.
10. **Re-evaluate on refactoring:** migrating JDBC to JPA should not require editing service unit tests on the port, while new integration tests must cover the new persistence adapter.

## 14. Practice Exercises

1. **Same input, three tests.** Use ID `S-1` and email `" LAN@Example.Test "`. Write mock, fake, and JDBC tests; list the independent evidence obtained from each.
2. **Delete the `save` call.** Temporarily remove `repository.save(...)` in the service. Which mock test fails? Which fake/JDBC test catches the missing record? Why is asserting only `CREATED` insufficient?
3. **Broken normalization.** Remove `toLowerCase(Locale.ROOT)` in the service. Using uppercase input, identify which assertion distinguishes right from wrong code at each layer.
4. **Test duplicates.** Drop the `UNIQUE` constraint on `email` in the test schema. Re-run `databaseEnforcesUniqueEmail...` and explain why the fake would still reject duplicates.
5. **Where fake diverges from DB.** Save two subscribers with different emails yet identical `id`. Do the current fake and JDBC behave identically? Identify which invariant the fake lacks.
6. **Swap SQL column.** Change `WHERE email = ?` to `WHERE email_address = ?`. Why do Mockito and fake tests miss the bug? Which JDBC test fails?
7. **Independent readback.** Remove the direct SQL assertion and rely solely on `repository.findByEmail(...)` after `save(...)`. Analyze what kind of bug symmetric adapter round-trips can hide.
8. **Concurrent contention.** Design (no need to execute) two concurrent `register` requests for the same email against a database. Predict the race condition, propose a unique constraint, and design exception/idempotency handling.
9. **Adapter refactoring.** Swap JDBC for JPA while keeping `SubscriberRepository`. List which service tests stay untouched and which integration tests must be added or updated.
10. **Optimize CI time.** You have 100 service-branch scenarios and 8 SQL scenarios. Propose how to split mock/fake/integration tests and explain why all 100 tests need not hit a database.
11. **Fix brittle tests.** Remove non-contractual `verifyNoMoreInteractions(...)` from a Mockito unit test; keep `verify(...).save(...)` or `never().save(...)` where meaningful.
12. **Pick tools for an HTTP port.** Apply the comparison table to an HTTP gateway: mock port for the service, fake for stateful simulation, local HTTP mock server/WireMock for the adapter, and contract tests with the provider when needed. State each layer's limits.

### Self-Assessment Checklist

- [ ] I can point to **the exact same port** being mocked, faked, or implemented via real JDBC.
- [ ] I distinguish Mockito unit tests from stateful fake tests and integration tests.
- [ ] I know `verify(save)` does not mean a row was persisted.
- [ ] I understand `Map`-backed fakes execute no real SQL, transactions, or constraints.
- [ ] I have JDBC tests verifying SQL and schema against a test database.
- [ ] I do not equate H2 with the production engine/schema.
- [ ] I create isolated fakes/databases per test, avoiding shared mutable state.
- [ ] I check both business outcomes and side effects when required by contract.
- [ ] I use `ArgumentCaptor` or direct equality for payloads without over-verifying.
- [ ] I recognize the race window between `findByEmail` and `save`.
- [ ] I know when shared contract tests across implementations make sense.
- [ ] I can justify a balanced mock, fake, and integration test strategy at reasonable cost.

**Takeaway:** Across the same `SubscriberRepository` boundary, **Mockito mocks** test service orchestration without touching infrastructure; **in-memory fakes** test stateful interactions without running SQL; and **JDBC integration tests** verify that the adapter and database engine execute queries, mappings, and constraints properly. None proves everything alone. Gather the right evidence at the right layer, keep domain objects and the SUT real, respect test-double limits, and avoid verifying implementation details so tests stay both fast and resilient under refactoring.
