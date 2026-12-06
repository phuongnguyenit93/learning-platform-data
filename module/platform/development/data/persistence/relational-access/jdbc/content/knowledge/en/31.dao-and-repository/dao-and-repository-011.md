# Designing Contract Test Suites for Data Access Implementations

When a Java application uses a **DAO (Data Access Object)** or **Repository**, the business layer should depend on a **data access contract**, without caring whether data is stored via `JDBC`, another adapter, or an in-memory fake. However, two classes implementing the same Java interface **do not automatically behave identically**: one implementation might return `null` instead of `Optional.empty()`, forget to filter by owner, alter result ordering, or handle duplicate keys differently from the other.

A **contract test suite** defines **the behaviors every implementation must satisfy** and runs those exact tests against each implementation. With JDBC, this suite usually runs against a real database to verify `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, SQL constraints, and row mapping; with an in-memory implementation, it ensures the fake does not silently deviate in semantics and give business unit tests false confidence.

This lesson belongs to the **DAO and Repository** chapter of the **JDBC** module, focusing on interface design, testing CRUD, missing data, consistency, access scoping, transactions, and execution boundaries.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **contract tests**, **unit tests**, **integration tests**, and **mock-based tests**.
2. Translate business specifications into observable rules for a `Repository`.
3. Create an **abstract JUnit 5 test class** and fixture mechanism reusable across implementations.
4. Write shared tests for create, read, update, delete, search, pagination, and missing-row cases.
5. Verify `ownerId`/tenant scoping, validation, and error handling consistently across adapters.
6. Run both `JdbcNoteRepository` and `InMemoryNoteRepository` against the same test suite.
7. Design isolated test databases whose setup/teardown never masks real commits.
8. Identify which transaction contracts belong to a repository versus the service/Unit of Work layer.
9. Recognize fake limitations: fakes do not natively simulate real locks, isolation, constraints, or transactions.
10. Integrate contract suites into CI to catch regressions when changing SQL, drivers, DBMSs, or storage backends.

## 2. What does a contract test verify?

Consider this interface:

~~~java
public interface NoteRepository {
    void create(Note note);
    Optional<Note> findById(long ownerId, long id);
    boolean rename(long ownerId, long id, String newTitle);
    boolean delete(long ownerId, long id);
    List<Note> listByOwner(long ownerId, int limit);
}
~~~

There are at least two implementations:

~~~text
                  NoteRepository
                  /            \
                 /              \
     JdbcNoteRepository     InMemoryNoteRepository
          |                         |
       DataSource                Map<Long, Note>
          |
     PreparedStatement
          |
        Database
~~~

Having matching method signatures does not make two implementations behaviorally equivalent. Contract tests must specify behavior from the **caller's perspective**:

| Call | Observable Contract |
| --- | --- |
| `create(note)` | New note is stored and read back with matching fields; duplicate ID is rejected |
| `findById(owner, id)` | Returns `Optional.of(note)` when found for that owner; `Optional.empty()` when missing |
| `rename(owner, id, title)` | Returns `true` if record owned by `owner` exists and updates; `false` otherwise |
| `delete(owner, id)` | First deletion of existing record returns `true`; deleting again returns `false` |
| `listByOwner(owner, limit)` | Contains only records belonging to `owner`, sorted by ascending ID, up to `limit` items |
| Invalid inputs | Throws `IllegalArgumentException` (or `NullPointerException` for null objects per contract) |
| Data access failure | Throws repository-layer exception; never disguises errors as "not found" |
| Sequential successful operations | Subsequent calls observe prior changes per the documented consistency model |

**Contract tests do not care how SQL is constructed**, do not verify how many times `prepareStatement` was called, and do not force implementations to use identical schemas or collections. They protect **publicly observable semantics**.

### Differences across test tiers

| Test Type | Primarily Verifies | Example |
| --- | --- | --- |
| Unit test with mocks | Service logic and expected interactions | Service calls repository when preconditions hold |
| Shared contract test | All implementations honor identical API rules | Second `delete` must return `false` |
| JDBC integration test | Real JDBC mapping, schema/constraints/SQL | `create` followed by `findById` against test database |
| Transaction integration test | Real commit/rollback, isolation, SQL failures | Two operations must roll back together |
| Performance/chaos test | Memory, latency, pools, network drops, concurrency | Large reads, DB disconnects |

A **contract test can simultaneously be an integration test** when executed over real JDBC. Those two labels describe orthogonal axes: *what behavior we verify* and *what level of integration we run against*.

## 3. Specify the contract before writing tests

A good contract is specific enough that when a test fails, you immediately know whether the implementation is buggy or the specification is incomplete.

In this example, we specify:

- Note IDs are **globally unique** positive integers.
- `ownerId` is a positive integer supplied by an authenticated/authorized layer.
- `title` must be non-`null`, not blank/whitespace-only, and at most **100 Java characters**.
- `findById` returns `Optional.empty()` when missing or belonging to another owner; never `null`.
- `create` must never overwrite an existing note ID; it must throw `RepositoryFailure`.
- `rename` and `delete` must enforce both `ownerId` and ID, mutating only when the supplied owner matches.
- `rename` preserves ID and owner.
- `delete` returns `true` when deleting an existing row; `false` when not found.
- `listByOwner` returns at most `limit` rows (`limit` in **1..100**) sorted by ascending ID.
- Returned data is **caller-immutable**: modifying Java objects after reading must never silently mutate stored state.
- Single operations in this example are **self-completing**: callers need not hold connections or call `commit()` after each call.
- The contract does not promise atomicity across **multiple combined repository calls**; multi-step atomicity requires a separate Unit of Work/transaction boundary.

When those rules change (for instance, supporting upserts or sorting by creation time), intentionally update both the contract and shared tests rather than patching one implementation to pass.

### Contracts verify commitments, not implementation details

Avoid assertions like:

~~~java
verify(preparedStatement).setString(3, "Title");
verify(connection).close();
~~~

Those can belong in **JDBC adapter unit tests**, not a contract shared with `InMemoryNoteRepository`. Contracts ask:

~~~java
repository.create(new Note(101L, 7L, "Title"));

Note actual = repository.findById(7L, 101L).get();
assertEquals("Title", actual.title());
~~~

The right question is "does observable data match?" rather than "did the implementation call a particular internal method?"

## 4. Shared data model and interface

The code blocks below show one class/interface per block; in a real Java project, put each `public class`/`public interface` in its own matching `.java` file. Examples target **Java 8+** and **JUnit Jupiter (JUnit 5)**.

### 4.1. Immutable `Note` object

~~~java
public final class Note {
    private final long id;
    private final long ownerId;
    private final String title;

    public Note(long id, long ownerId, String title) {
        this.id = requirePositive(id, "id");
        this.ownerId = requirePositive(ownerId, "ownerId");
        this.title = requireTitle(title);
    }

    public long id() {
        return id;
    }

    public long ownerId() {
        return ownerId;
    }

    public String title() {
        return title;
    }

    public static long requirePositive(long value, String field) {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    field + " must be positive");
        }
        return value;
    }

    public static int requireLimit(int value) {
        if (value < 1 || value > 100) {
            throw new IllegalArgumentException(
                    "limit must be within 1..100");
        }
        return value;
    }

    public static String requireTitle(String value) {
        if (value == null
                || value.trim().isEmpty()
                || value.length() > 100) {
            throw new IllegalArgumentException(
                    "invalid title");
        }
        return value;
    }
}
~~~

`Note` has no setters. Once loaded, callers cannot mutate fields to silently alter stored state. `String` is also immutable. The 100-character limit here uses `String.length()` (UTF-16 code units); actual `VARCHAR(100)` storage limits vary by DBMS and Unicode encoding. If business rules demand 100 *code points* instead of UTF-16 code units, specify and test that explicitly.

### 4.2. Data access layer exception

~~~java
public final class RepositoryFailure extends RuntimeException {
    public RepositoryFailure(String message) {
        super(message);
    }

    public RepositoryFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Here `RepositoryFailure` covers storage errors such as duplicate keys or `SQLException`. It is **distinct** from `IllegalArgumentException` for contract-invalid inputs. Production systems can specialize further into `DuplicateKey`, `ConcurrencyConflict`, `Unavailable`, etc., though never adopt generic SQLState/vendor-code mappings without verification.

### 4.3. Repository interface

~~~java
import java.util.List;
import java.util.Optional;

public interface NoteRepository {
    void create(Note note);

    Optional<Note> findById(long ownerId, long id);

    boolean rename(long ownerId, long id, String newTitle);

    boolean delete(long ownerId, long id);

    List<Note> listByOwner(long ownerId, int limit);
}
~~~

**Important:** Each method takes only its explicit domain arguments—never arbitrary table names, column names, or SQL fragments from callers. In multi-tenant apps, `ownerId` must come from a service-verified auth context; safely binding values with `PreparedStatement` does not substitute for preventing users from spoofing `ownerId`.

## 5. Abstract contract test suite with JUnit 5

The idea is writing tests **once** and running them against every implementation. Each test receives a **fresh** fixture so tests remain order-independent and never share data.

### 5.1. Fixture owning resources

~~~java
public interface NoteFixture extends AutoCloseable {
    NoteRepository repository();

    @Override
    void close() throws Exception;
}
~~~

The fixture is responsible for:

- Providing a repository backed by **test-isolated storage**.
- Ensuring storage starts clean or uses isolated IDs/schemas.
- Closing test pools/databases or cleaning up the fixture afterward.
- Never swallowing cleanup errors.
- Never wrapping tests in an outer rollback transaction that masks missing JDBC commits.

For in-memory, the fixture simply instantiates a fresh `Map`. For JDBC, it must use an isolated test schema/database or namespace—never indiscriminately running `DELETE FROM`/`TRUNCATE` against a shared database.

### 5.2. Abstract contract suite

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

public abstract class NoteRepositoryContractTest {
    private NoteFixture fixture;
    protected NoteRepository repository;

    protected abstract NoteFixture newFixture() throws Exception;

    @BeforeEach
    void setup() throws Exception {
        fixture = newFixture();
        repository = fixture.repository();
    }

    @AfterEach
    void teardown() throws Exception {
        if (fixture != null) {
            fixture.close();
        }
    }

    @Test
    void createAndReadRoundTripPreservesData() {
        Note note = new Note(101L, 7L, "Vietnamese Note");

        repository.create(note);

        Optional<Note> loaded =
                repository.findById(7L, 101L);

        assertTrue(loaded.isPresent());
        assertEquals(101L, loaded.get().id());
        assertEquals(7L, loaded.get().ownerId());
        assertEquals("Vietnamese Note",
                loaded.get().title());
    }

    @Test
    void missingIdReturnsEmptyNotNull() {
        Optional<Note> missing =
                repository.findById(7L, 9999L);

        assertNotNull(missing);
        assertFalse(missing.isPresent());
    }

    @Test
    void createRejectsDuplicateAndDoesNotOverwrite() {
        repository.create(new Note(201L, 7L, "Original"));

        assertThrows(RepositoryFailure.class,
                () -> repository.create(
                        new Note(201L, 7L, "Replacement")));

        assertEquals("Original",
                repository.findById(7L, 201L)
                          .get().title());
    }

    @Test
    void renameReturnsTrueAndChangesOnlyTitle() {
        repository.create(new Note(301L, 7L, "Before"));

        assertTrue(repository.rename(7L, 301L, "After"));

        Note loaded = repository.findById(7L, 301L).get();

        assertEquals(301L, loaded.id());
        assertEquals(7L, loaded.ownerId());
        assertEquals("After", loaded.title());
    }

    @Test
    void renameAndDeleteMissingRowsReturnFalse() {
        assertFalse(repository.rename(7L, 444L, "Missing"));
        assertFalse(repository.delete(7L, 444L));
    }

    @Test
    void deleteRemovesRowAndSecondDeleteIsFalse() {
        repository.create(new Note(501L, 7L, "To Delete"));

        assertTrue(repository.delete(7L, 501L));
        assertFalse(repository.findById(7L, 501L).isPresent());
        assertFalse(repository.delete(7L, 501L));
    }

    @Test
    void ownerScopeIsEnforcedForAllOperations() {
        repository.create(new Note(601L, 7L, "Owner A's note"));

        assertFalse(repository.findById(8L, 601L).isPresent());
        assertFalse(repository.rename(8L, 601L, "Tamper attempt"));
        assertFalse(repository.delete(8L, 601L));
        assertTrue(repository.listByOwner(8L, 100).isEmpty());

        assertEquals("Owner A's note",
                repository.findById(7L, 601L)
                          .get().title());
    }

    @Test
    void listIsOwnerScopedOrderedAndLimited() {
        repository.create(new Note(30L, 7L, "Thirty"));
        repository.create(new Note(10L, 7L, "Ten"));
        repository.create(new Note(20L, 7L, "Twenty"));
        repository.create(new Note(15L, 8L, "Other owner"));

        List<Note> page = repository.listByOwner(7L, 2);

        assertEquals(2, page.size());
        assertEquals(10L, page.get(0).id());
        assertEquals(20L, page.get(1).id());
        assertEquals(7L, page.get(0).ownerId());
        assertEquals(7L, page.get(1).ownerId());
    }

    @Test
    void invalidInputIsRejectedConsistently() {
        assertThrows(IllegalArgumentException.class,
                () -> new Note(0L, 7L, "Bad ID"));
        assertThrows(IllegalArgumentException.class,
                () -> new Note(1L, -1L, "Bad owner"));
        assertThrows(IllegalArgumentException.class,
                () -> new Note(1L, 7L, null));
        assertThrows(IllegalArgumentException.class,
                () -> new Note(1L, 7L, "   "));

        assertThrows(IllegalArgumentException.class,
                () -> repository.findById(0L, 1L));
        assertThrows(IllegalArgumentException.class,
                () -> repository.rename(7L, 1L, null));
        assertThrows(IllegalArgumentException.class,
                () -> repository.listByOwner(7L, 0));
        assertThrows(IllegalArgumentException.class,
                () -> repository.listByOwner(7L, 101));
    }
}
~~~

These test methods use only the repository's **public API**. None know whether the implementation uses SQL or a `Map`.

### Explaining subtle details

- **Missing records return `Optional.empty()`**, never `null`, and never throw SQL exceptions for "not found."
- **Duplicate key:** the test asserts both the exception type and re-reads the original record, protecting the "no overwrite" rule.
- **Owner scoping:** tests reuse an existing ID with another owner to confirm `findById`, `rename`, `delete`, and `listByOwner` neither expose nor mutate out-of-scope data.
- **Ordering:** notes are inserted as `30, 10, 20`, yet listing must return `10, 20`. An in-memory `HashMap` cannot rely on arbitrary iteration order; implementations must explicitly sort.
- **Limit:** `limit=2` must cap output at two records rather than returning everything.
- **Invalid inputs:** validation rules must be **identical** even when a DBMS might otherwise accept blank strings or nullable columns.
- **Per-test fixture:** commits or deletes in one test must never leak into the next.

Note: JUnit 5 automatically executes `@Test` methods inherited from a superclass unless overridden or hidden per JUnit rules. Subclasses only need to supply `newFixture()` without copying tests.

## 6. First implementation: In-memory repository

An in-memory adapter enables fast service unit tests. Still, it must respect the contract rather than becoming an overly permissive fake.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;

public final class InMemoryNoteRepository
        implements NoteRepository {

    private final Map<Long, Note> byId = new HashMap<>();

    @Override
    public synchronized void create(Note note) {
        if (note == null) {
            throw new NullPointerException("note");
        }
        if (byId.containsKey(note.id())) {
            throw new RepositoryFailure("Note ID already exists");
        }
        byId.put(note.id(), note);
    }

    @Override
    public synchronized Optional<Note> findById(
            long ownerId, long id) {

        Note.requirePositive(ownerId, "ownerId");
        Note.requirePositive(id, "id");

        Note note = byId.get(id);
        if (note == null || note.ownerId() != ownerId) {
            return Optional.empty();
        }
        return Optional.of(note);
    }

    @Override
    public synchronized boolean rename(
            long ownerId, long id, String newTitle) {

        Note.requirePositive(ownerId, "ownerId");
        Note.requirePositive(id, "id");
        Note.requireTitle(newTitle);

        Note existing = byId.get(id);
        if (existing == null || existing.ownerId() != ownerId) {
            return false;
        }

        byId.put(id, new Note(id, ownerId, newTitle));
        return true;
    }

    @Override
    public synchronized boolean delete(
            long ownerId, long id) {

        Note.requirePositive(ownerId, "ownerId");
        Note.requirePositive(id, "id");

        Note existing = byId.get(id);
        if (existing == null || existing.ownerId() != ownerId) {
            return false;
        }
        byId.remove(id);
        return true;
    }

    @Override
    public synchronized List<Note> listByOwner(
            long ownerId, int limit) {

        Note.requirePositive(ownerId, "ownerId");
        Note.requireLimit(limit);

        return byId.values().stream()
                .filter(note -> note.ownerId() == ownerId)
                .sorted(Comparator.comparingLong(Note::id))
                .limit(limit)
                .collect(Collectors.toList());
    }
}
~~~

Key properties:

- `byId` is freshly allocated per fixture so tests stay isolated.
- Duplicate IDs are rejected rather than overwritten via `put`.
- Every read/write enforces owner checks; `create` relies on the validated `Note`.
- `rename` allocates a **new Note instance** preserving immutability.
- `listByOwner` always sorts by ascending ID before applying `limit`, independent of `HashMap` order.
- `synchronized` serializes map accesses, yet **does not give the fake real DBMS isolation or locking semantics**.

### Running the contract suite against the in-memory implementation

~~~java
public final class InMemoryNoteRepositoryContractTest
        extends NoteRepositoryContractTest {

    @Override
    protected NoteFixture newFixture() {
        NoteRepository repository = new InMemoryNoteRepository();

        return new NoteFixture() {
            @Override
            public NoteRepository repository() {
                return repository;
            }

            @Override
            public void close() {
                // Each test owns its own Map, no DB cleanup needed.
            }
        };
    }
}
~~~

Running JUnit executes all tests inherited from `NoteRepositoryContractTest`. If the in-memory fake breaks sorting or owner checks, **the shared suite itself** catches the discrepancy with no separate assertions needed.

## 7. Second implementation: Real JDBC repository

Running the same contract suite over JDBC requires an implementation backed by `DataSource` and real SQL. Example table:

~~~sql
CREATE TABLE repository_note (
    note_id BIGINT PRIMARY KEY,
    owner_id BIGINT NOT NULL,
    title VARCHAR(100) NOT NULL
);
~~~

Add an index supporting `listByOwner`:

~~~sql
CREATE INDEX idx_repository_note_owner_id
    ON repository_note (owner_id, note_id);
~~~

DDL runs via migrations/test setup **before tests execute**, never ad hoc inside repository methods. The SQL below uses common types and syntax; verify schema/index syntax and Unicode length constraints on your actual DBMS.

### 7.1. Complete JDBC adapter

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcNoteRepository
        implements NoteRepository {

    private final DataSource dataSource;

    public JdbcNoteRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    private static RepositoryFailure failure(
            String operation, SQLException cause) {
        // Never expose bound values or raw driver messages
        // directly on public APIs.
        return new RepositoryFailure(
                "Unable to perform " + operation, cause);
    }

    private static void requireAutoCommit(Connection c)
            throws SQLException {
        // Example contract: each call is an independent DB operation
        // committed at statement level.
        if (!c.getAutoCommit()) {
            throw new RepositoryFailure(
                    "DataSource must supply autoCommit=true");
        }
    }

    @Override
    public void create(Note note) {
        Objects.requireNonNull(note, "note");

        String sql = "INSERT INTO repository_note "
                   + "(note_id, owner_id, title) VALUES (?, ?, ?)";

        try (Connection c = dataSource.getConnection()) {
            requireAutoCommit(c);

            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setLong(1, note.id());
                ps.setLong(2, note.ownerId());
                ps.setString(3, note.title());

                if (ps.executeUpdate() != 1) {
                    throw new RepositoryFailure(
                            "INSERT did not affect exactly one row");
                }
            }
        } catch (SQLException ex) {
            throw failure("create", ex);
        }
    }

    @Override
    public Optional<Note> findById(long ownerId, long id) {
        Note.requirePositive(ownerId, "ownerId");
        Note.requirePositive(id, "id");

        String sql = "SELECT note_id, owner_id, title "
                   + "FROM repository_note "
                   + "WHERE owner_id = ? AND note_id = ?";

        try (Connection c = dataSource.getConnection()) {
            requireAutoCommit(c);

            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setLong(1, ownerId);
                ps.setLong(2, id);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        return Optional.empty();
                    }
                    return Optional.of(mapRow(rs));
                }
            }
        } catch (SQLException ex) {
            throw failure("findById", ex);
        }
    }

    @Override
    public boolean rename(long ownerId, long id, String newTitle) {
        Note.requirePositive(ownerId, "ownerId");
        Note.requirePositive(id, "id");
        Note.requireTitle(newTitle);

        String sql = "UPDATE repository_note SET title = ? "
                   + "WHERE owner_id = ? AND note_id = ?";

        try (Connection c = dataSource.getConnection()) {
            requireAutoCommit(c);

            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setString(1, newTitle);
                ps.setLong(2, ownerId);
                ps.setLong(3, id);
                return ps.executeUpdate() == 1;
            }
        } catch (SQLException ex) {
            throw failure("rename", ex);
        }
    }

    @Override
    public boolean delete(long ownerId, long id) {
        Note.requirePositive(ownerId, "ownerId");
        Note.requirePositive(id, "id");

        String sql = "DELETE FROM repository_note "
                   + "WHERE owner_id = ? AND note_id = ?";

        try (Connection c = dataSource.getConnection()) {
            requireAutoCommit(c);

            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setLong(1, ownerId);
                ps.setLong(2, id);
                return ps.executeUpdate() == 1;
            }
        } catch (SQLException ex) {
            throw failure("delete", ex);
        }
    }

    @Override
    public List<Note> listByOwner(long ownerId, int limit) {
        Note.requirePositive(ownerId, "ownerId");
        Note.requireLimit(limit);

        String sql = "SELECT note_id, owner_id, title "
                   + "FROM repository_note WHERE owner_id = ? "
                   + "ORDER BY note_id ASC";

        try (Connection c = dataSource.getConnection()) {
            requireAutoCommit(c);

            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setLong(1, ownerId);

                // Limits returned rows via JDBC.
                // Driver may not optimize server-side.
                ps.setMaxRows(limit);

                List<Note> result = new ArrayList<>(limit);

                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        result.add(mapRow(rs));
                    }
                }
                return result;
            }
        } catch (SQLException ex) {
            throw failure("listByOwner", ex);
        }
    }

    private static Note mapRow(ResultSet rs)
            throws SQLException {
        long id = rs.getLong("note_id");
        if (rs.wasNull()) {
            throw new SQLException("note_id is NULL");
        }

        long ownerId = rs.getLong("owner_id");
        if (rs.wasNull()) {
            throw new SQLException("owner_id is NULL");
        }

        String title = rs.getString("title");
        if (title == null) {
            throw new SQLException("title is NULL");
        }

        return new Note(id, ownerId, title);
    }
}
~~~

Notable details:

- **All values** are bound with `?`, never concatenated into SQL.
- `WHERE owner_id = ? AND note_id = ?` enforces owner scoping inside SQL, not just post-read filtering.
- `getLong` pairs with `wasNull()` so SQL `NULL` is never confused with `0`.
- `getBigDecimal`, batching, and cursors are omitted since this domain is simple; complex mappings need dedicated schema tests.
- `try-with-resources` closes connections, statements, and result sets on failure, including mapper exceptions.
- `ps.setMaxRows(limit)` caps JDBC-returned rows. **It does not guarantee the DBMS scans only `limit` rows server-side**. For large queries, switch to tested `LIMIT ?`/`FETCH FIRST` syntax with proper indexes.
- This adapter uses **one auto-committed statement per call**. It requires `DataSource` connections to have `autoCommit=true`; rather than silently flipping `false` to `true` inside an open transaction, it fails configuration fast.
- `RepositoryFailure` wraps `SQLException` so callers do not depend directly on vendor exceptions. Larger systems can classify errors (duplicate key, timeout, deadlock) via driver/SQLState adapters.

### About duplicate-key errors

In this schema, `note_id` is the primary key. A second `create` with the same ID must fail without overwriting the original. The JDBC adapter wraps the constraint violation into `RepositoryFailure`; the fake throws that exact exception type.

**Never treat every SQLState starting with `23` as a duplicate key** when designing specialized exceptions. SQLState class 23 covers *integrity constraint violations* broadly. If a contract demands a dedicated `DuplicateNoteException`, build an accurate DBMS/driver mapper and test the cause specifically.

### Be careful with update counts

`rename` checks `ps.executeUpdate() == 1`. This contract assumes updating an existing row counts as one affected row even if the new title equals the old title. Some DBMS/driver settings distinguish **matched rows** from **changed rows**. If supporting such environments, test renaming to the **exact same value** and decide the semantics ("row exists" vs. "value actually changed") instead of relying blindly on update counts.

## 8. Re-running the contract suite over JDBC

The subclass writes no duplicated assertions—only a fixture backed by a real database.

~~~java
import javax.sql.DataSource;

public final class JdbcNoteRepositoryContractTest
        extends NoteRepositoryContractTest {

    @Override
    protected NoteFixture newFixture() throws Exception {
        // PROJECT INFRASTRUCTURE MUST SUPPLY:
        // Provision isolated test DB/schema, apply migration
        // creating repository_note, return DataSource with autoCommit=true.
        TestDatabaseContext database =
                TestDatabase.createIsolatedNoteDatabase();

        NoteRepository jdbc =
                new JdbcNoteRepository(database.dataSource());

        return new NoteFixture() {
            @Override
            public NoteRepository repository() {
                return jdbc;
            }

            @Override
            public void close() throws Exception {
                database.close();
            }
        };
    }
}
~~~

`TestDatabase` and `TestDatabaseContext` are **project-implemented test harnesses**, not built into JDBC or JUnit. They may use Testcontainers, isolated schemas, temporary databases, or CI test DBs. They must:

1. Provision an **isolated** data store per test (or non-overlapping ID/tenant partitions).
2. Apply migrations creating tables and indexes **before running contract tests**.
3. Configure `DataSource` to supply connections with `autoCommit=true` for the adapter above.
4. Avoid wrapping the entire test in `@Transactional` and rolling back at the end if the goal is observing per-method commits.
5. Close pools/sessions and clean up namespaces on `close()` without affecting other databases.
6. Surface setup/cleanup errors to the test runner instead of ignoring them.

**This test class is an integration example requiring real database infrastructure.** It cannot execute on bare JDK alone because `DataSource` is an interface and the JDK ships no default DBMS. The in-memory suite runs immediately once JUnit is configured; the JDBC suite needs a driver, schema, and test database.

### Why must fixtures be genuinely isolated?

If two tests both insert `note_id=101` into the same table, the second fails due to leftover rows even though the repository works properly. If one test runs `DELETE FROM repository_note` on a shared DB, it wipes out another concurrent test's data.

Isolation strategies:

| Strategy | Pros | Caveats / Risks |
| --- | --- | --- |
| Fresh DB/container per test class | Strong isolation, clean reset | Higher startup overhead |
| Dedicated schema per test | Clean isolation, faster per DBMS | Requires schema and migration support |
| Dedicated tenant/ID namespace | Reuses shared DB | Must never truncate whole tables; requires strictly disjoint keys |
| Test-scoped auto-rollback transaction | Fast cleanup | Can **mask real commit failures** and cause false positives |
| Sequential tests on shared schema + cleanup | Simple setup | Slow; prone to data pollution on cleanup bugs |

For this lesson, **an isolated database/schema** is the clearest starting point. Optimize suite runtime later once test volume grows.

## 9. Contract properties easily overlooked

### 9.1. Not found differs from access errors

`findById` returns `Optional.empty()` when a note is absent or owned by someone else. If the DBMS drops connectivity, exhausts the pool, or rejects invalid SQL, throw a storage exception like `RepositoryFailure`. **Never** catch all `SQLException`s and return empty:

~~~java
try {
    // JDBC query...
} catch (SQLException failure) {
    return Optional.empty(); // Contract violation.
}
~~~

That makes the service mistake a system outage for "absent data," hiding failures and causing wrong business actions.

### 9.2. Owner scoping is part of the contract, yet is not full authorization

`ownerScopeIsEnforcedForAllOperations` verifies another owner's records cannot be read, renamed, or deleted when a different `ownerId` is passed. Still, callers could pass **an arbitrary `ownerId`**. The service must derive scope from verified authentication identity and enforce permissions before calling the repository.

Add service-level tests proving APIs **do not allow clients to spoof `ownerId`**. Repository contract tests cannot replace endpoint authorization tests.

### 9.3. Ordering and pagination

If the contract specifies ascending-ID ordering, every implementation must yield deterministic results. Tests intentionally insert notes out of order so implementations cannot rely on insertion order.

For large pages or `OFFSET`, specify offset contracts, tie-breaker ordering, and page limits explicitly. `listByOwner(owner, limit)` here simply returns **the first N records**, not a full pagination API. Never claim it supports "scanning millions of rows" without cursors/checkpoints.

### 9.4. Nulls, Unicode, and length bounds

A DBMS may treat empty strings, whitespace-only strings, or Unicode differently from a fake. When the contract forbids blank inputs, both adapters must validate before running SQL.

Tests should cover:

~~~java
@Test
void unicodeAndQuotedTextRoundTrip() {
    String title = "Đơn hàng 'Ưu tiên' – Hà Nội";

    repository.create(new Note(701L, 7L, title));

    assertEquals(title,
            repository.findById(7L, 701L).get().title());
}
~~~

This tests **round-trip binding and retrieval of valid data**, without needing destructive injection payloads. For extended Unicode (emojis, combining marks), the contract must specify whether the "100-character" limit measures UTF-16 code units, code points, or bytes, and test accordingly.

### 9.5. Returned objects must not expose mutable internal state

Because `Note` is immutable, the fake can safely return references without risking caller-side field mutation. If a domain uses mutable DTOs or returns internal mutable `List`s, add defensive contract tests:

- Mutating a returned object must not auto-persist to the DB without an explicit update call.
- Mutating a returned `List` must not alter stored data or corrupt internal caches.
- Re-reading must reflect repository state rather than externally mutated objects.

In ORM systems with a persistence context, "managed" entities can auto-flush changes; their contracts differ and must not blindly copy assumptions from immutable-DTO JDBC repositories.

## 10. Multi-step transactions: a separate contract requiring separate tests

Our `NoteRepository` has **standalone methods**, each borrowing a connection for one SQL statement. Therefore:

~~~java
repository.create(noteA);
repository.create(noteB);
~~~

**does not guarantee both creations share a transaction.** If the second fails, the first may already have committed. That is not a flaw in the single-method contract; it is **a new business requirement**.

To create two notes atomically, design an explicit Unit of Work or service transaction API:

~~~java
public interface NoteUnitOfWork {
    void createBoth(Note first, Note second);
}
~~~

Contract for `createBoth`:

- When both are valid, **both** appear after the method returns normally.
- When the second operation fails, **neither note** commits.
- Must never return success if only one record persisted.
- If commit fails due to connection loss, apply an **unknown-outcome** policy instead of blind retries.
- Both JDBC calls must share **the same `Connection`** with `autoCommit=false`, one `commit()`, or `rollback()` on failure; sub-DAOs receive caller-owned connections.

A dedicated test can assert:

~~~java
@Test
void failedSecondInsertRollsBackFirst() {
    // Seed existing committed note ID 902 in fixture.
    repository.create(new Note(902L, 7L, "Already exists"));

    Note first = new Note(901L, 7L, "New A");
    Note duplicate = new Note(902L, 7L, "New B");

    assertThrows(RepositoryFailure.class,
            () -> unitOfWork.createBoth(first, duplicate));

    // Observe AFTER transaction method completes.
    assertFalse(repository.findById(7L, 901L).isPresent());
    assertEquals("Already exists",
            repository.findById(7L, 902L).get().title());
}
~~~

`unitOfWork` is a **different** service/implementation from `NoteRepository` above. This test applies only when the fixture provides a real `NoteUnitOfWork` implementation; do not include it in the basic suite if the repository promises no multi-step transactions.

### Savepoints in transaction contracts

When a workflow has a mandatory step A and an optional step B, you can specify:

~~~text
BEGIN
  A: mandatory update
  SAVEPOINT optional
  B: optional secondary write
  If B fails with a recoverable error: ROLLBACK TO SAVEPOINT
COMMIT A
~~~

Contract tests must verify: A commits while B does not; yet if the outer transaction rolls back, **neither A nor B commits**. `Savepoint`s are not independent transactions. Across PostgreSQL, MySQL InnoDB, SQL Server, and Oracle, post-error recovery depends on error type and DBMS; run tests against your target database.

### Do not use mocks to prove real transactions

~~~java
verify(connection).commit();
verify(connection).rollback();
~~~

These assertions verify API orchestration in unit tests, yet still require **integration tests** with real transactions and an **independent observer connection** to confirm persisted state.

## 11. Fakes, caches, and eventual consistency

Not all data access implementations share identical default consistency semantics:

- **In-memory fakes** usually reflect updates immediately after `create`.
- **Single-statement auto-commit JDBC** normally makes committed writes visible immediately to subsequent calls, absent replica/cache lag.
- **Cached repositories** can serve stale reads without proper invalidation.
- **Read replicas** can lag behind writes, breaking immediate *read-after-write*.
- **Eventually consistent stores** need propagation time.

If the contract promises "reading right after creating sees the note," an adapter reading from a lagging replica **violates that contract**. Two clean choices exist:

1. Redesign the adapter to enforce contract-required read-your-writes.
2. Define a **separate contract** with explicit consistency semantics and bounded async polling/acceptance tests.

Never stick random `Thread.sleep(1000)` calls into baseline tests and call it a contract. Where eventual consistency applies, specify explicit visibility windows and use bounded polling.

### Test caches, not just the backing repository

A caching decorator can pass initial `findById` tests yet fail after mutations:

~~~text
create(note)
findById(...)     -> caches note
rename(...)       -> database updated
findById(...)     -> cache still returns old title  (FAIL)
~~~

Shared contract tests catch this whenever tests re-read **after mutations**. For multi-instance caches or TTLs, add dedicated tests covering invalidation and documented consistency guarantees.

## 12. Never let the test framework mask commits

A common mistake is wrapping an entire JUnit test in a framework-managed transaction that rolls back after the test:

~~~java
// Illustrates risk in frameworks with @Transactional:
@Transactional
@Test
void createWorks() {
    service.create(...);
    assertTrue(repository.findById(...).isPresent());
}
~~~

If the service joins the test's transaction, `findById` may simply observe *uncommitted* read-your-writes. The test passes without proving production commits work. For this lesson's contract:

- Each JDBC method self-completes; observers on subsequent calls must see committed data.
- Test DB fixtures use independent setup and cleanup rather than a hidden test-wide transaction.
- Complex service transactions must be tested separately with the real transaction manager and propagation settings.
- Never replace explicit `rollback()` with `Connection.close()` assuming every driver/pool rolls back identically.

When testing Spring services, check **transaction boundaries** carefully—including tests running **outside a default test transaction** to verify committed state over a separate connection.

## 13. Testing real SQL and data constraints that fakes cannot simulate

Supplement shared contract tests with **JDBC-specific tests** for adapter-specific risks:

| Risk | JDBC-Specific Test |
| --- | --- |
| PK/unique constraints | Duplicate `note_id` is genuinely rejected by DBMS |
| `NOT NULL` columns | No unexpected nulls bypass schema |
| Column length and Unicode | Test lengths 100, 101; emojis or combining marks if required |
| SQLState/vendor errors | Mapper translates errors properly without leaking sensitive values |
| Connection pool | Zero leaked connections when mappers/SQL throw |
| Multi-step transactions | Commit/rollback on one connection verified via fresh observer |
| Isolation/locking | Two-connection concurrency tests checking waits and outcomes |
| Timeouts/cancellation | Resource cleanup on `SQLException`/network timeout |
| Ordering/pagination | Deterministic `ORDER BY` backed by suitable indexes |
| Batching | Verify update counts and rollback when one batch entry fails |
| `NULL` and data types | `wasNull()`, `BigDecimal`, date/time/UTC per schema |
| Large results | Avoid materializing huge `ResultSet`s into unbounded `List`s |

Never force fakes to simulate an entire SQL engine. Fakes enforce the shared behavioral contract; driver quirks, transactions, and performance belong in database integration tests.

## 14. Test matrix and fixture lifecycle management

### Recommended matrix

| Behavior | In-memory | JDBC | Cache / Other Adapter |
| --- | --- | --- | --- |
| Create → find round-trip | Required | Required | Required per consistency contract |
| Missing → `Optional.empty` | Required | Required | Required |
| Duplicate does not overwrite | Required | Required | Required |
| Owner-scoped rename/delete | Required | Required | Required |
| Sort, limit, cross-owner isolation | Required | Required | Required |
| Input validation | Required | Required | Required |
| Real SQL constraints | N/A | Required | Per backend |
| Rollback/savepoints | N/A unless promised | Separate tests | Per transaction semantics |
| Connection leaks/timeouts | N/A | Separate tests | Per infrastructure |
| Eventual consistency | N/A if synchronous | Separate tests if replica used | Per contract |

### CI fixture rules

- **Never use production DBs.** Use dedicated test databases with explicit privileges.
- **Create schemas via migrations** and test against real driver configurations.
- **Never share IDs/schemas across parallel tests**, unless otherwise isolated.
- **Close resources** via `try-with-resources` and `NoteFixture.close()`.
- **Cleanup must stay scoped**—never `TRUNCATE` tables shared across parallel workers.
- **Maintain test order independence**; every `@Test` must pass standalone.
- **Never turn tests green by catching and ignoring exceptions.**
- **Preserve primary failures:** if cleanup fails after an assertion error, record both (e.g., as suppressed exceptions in the fixture manager).
- **Record DBMS/driver versions in CI results** to tell infrastructure shifts apart from code changes.
- **Test at the right boundary:** verify public API contracts rather than copy-pasting per-implementation SQL assertions.

With shared test DBs, setup/teardown must use explicit transactions and test-owned IDs/schemas. With dedicated containers, shut down containers/pools only after all connections return.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only mocking `Repository` in service tests | Never catches divergence between fake and JDBC | Run contract suite against every implementation |
| Writing completely separate tests per adapter | Assertions drift apart as requirements evolve | Reuse abstract JUnit contract class |
| Checking only return values without re-reading | Misses broken commits or flawed `WHERE` clauses | Verify observable persisted state |
| Returning `null` when missing in one adapter | Service hits `NullPointerException` | Enforce uniform `Optional.empty()` contract |
| Fake uses `Map.put` overwriting duplicate IDs | Unit tests allow writes the DB rejects | Reject duplicates and preserve original |
| Fake returns `HashMap` iteration order | Non-deterministic order, flaky tests | Sort per contract before applying limit |
| JDBC query omits owner predicate | Leaks or modifies another tenant's data | Enforce `WHERE owner_id = ?` everywhere |
| Catching every `SQLException` to return empty | Hides outages as "not found" | Separate missing-data results from DB errors |
| Wrapping commit tests in `@Transactional` | Uncommitted reads pass, creating false positives | Verify commits outside test transactions |
| JDBC methods open own connections while service assumes one transaction | Partial commits on failures | Design explicit Unit of Work |
| Passing H2 tests and assuming production equivalence | Dialect, constraint, and locking differences | Run integration tests on target DBMS |
| Fixture truncates shared tables | Breaks concurrent tests | Isolate schemas/namespaces and scope cleanup |
| Caching adapter skips invalidation | Serves stale titles after rename/delete | Apply shared contract + cache tests |
| Contract tests assert `PreparedStatement` calls | Cannot run on in-memory fake | Assert only publicly observable behavior |

## 16. Practice exercises

### Exercise 1 — Distinguish contract vs. implementation detail

Given these assertions:

~~~text
A. create(note) then findById returns matching title.
B. PreparedStatement.setLong(1, 7) was called once.
C. Second delete returns false.
D. getConnection() was called exactly twice.
E. listByOwner returns ascending IDs.
~~~

**Question:** Which assertions belong in the shared contract?

**Hint:** A, C, E. B and D depend on internal JDBC mechanics and do not apply to fakes or other adapters.

### Exercise 2 — Contract-violating fake

~~~java
void create(Note note) {
    byId.put(note.id(), note);
}
~~~

**Question:** What is the bug? Which contract test catches it?

**Hint:** `Map.put` overwrites existing entries on duplicate IDs. The duplicate test must assert an exception and re-read the original record to verify it was untouched.

### Exercise 3 — Authorization gap

JDBC adapter:

~~~sql
SELECT note_id, owner_id, title
FROM repository_note
WHERE note_id = ?;
~~~

**Question:** Why can this SQL violate the contract?

**Hint:** It omits `owner_id = ?`. Users from another owner can read the note if they know its ID; contract tests must query an existing ID under an unauthorized owner and expect `Optional.empty()`.

### Exercise 4 — Ordering and limits

A fake iterates `HashMap.values()` and takes the first two items. JDBC uses `ORDER BY note_id ASC`. A test inserts IDs 30, 10, and 20 in arbitrary order.

**Question:** Why test both ordering and limit together?

**Hint:** Two implementations could return the same count (2) yet different pages. The contract requires selecting IDs 10 and 20 before capping at 2.

### Exercise 5 — Misunderstood transactions

A service calls `repository.create(...)` twice while each method opens an auto-commit connection. The second call hits a duplicate key.

**Question:** Can you expect the first call to roll back automatically? How must the contract change?

**Hint:** No. You need a Unit of Work/service transaction covering both calls on a shared connection or transaction manager, tested for rollback via a separate connection.

### Exercise 6 — Hiding failures as missing data

A JDBC adapter catches every `SQLException` and returns `Optional.empty()`.

**Question:** Why is that dangerous? What should the contract specify?

**Hint:** A DB outage looks like a missing record. Contracts must distinguish missing data from infrastructure errors—for example, throwing `RepositoryFailure` on SQL failure.

### Exercise 7 — When fakes are no longer enough

A service encounters deadlocks, needs transaction retries on specific SQLStates, and must avoid duplicate records.

**Question:** Is running the contract suite on `InMemoryNoteRepository` sufficient?

**Hint:** No. You need integration and fault-injection tests on the real DBMS/driver because fakes do not simulate transaction isolation, locks, deadlocks, or uncertain commits.

### Exercise 8 — CI with two parallel workers

Two JDBC tests share `repository_note`, both insert ID 101, and each cleans up with `DELETE FROM repository_note`.

**Question:** What can go wrong, and how would you isolate them?

**Hint:** Unique conflicts, dirty reads, or deleting another test's data. Give each test its own schema/database, or isolated ID/tenant namespaces with scoped cleanup.

---

## 17. Checklist before adopting a contract test suite

- [ ] Is there an **explicit behavioral contract**: found/missing, duplicates, updates/deletes, ordering, limits, nulls, and errors?
- [ ] Do contract tests call only public repository APIs without depending on `PreparedStatement` specifics?
- [ ] Does every implementation run **the same** abstract suite rather than copying tests and tweaking assertions per adapter?
- [ ] Does each test use an isolated fixture with scoped cleanup?
- [ ] Does the JDBC suite run on the target DBMS/driver with real migrations and properly configured `DataSource`s?
- [ ] Are writes from completed calls visible to subsequent calls/connections per the consistency contract?
- [ ] Are cross-owner/tenant cases tested, not just happy-path owner cases?
- [ ] Do duplicate IDs fail without overwriting, and do access errors never collapse into `Optional.empty()`?
- [ ] Are sorting and limits enforced across all backends, including `Map`-based fakes?
- [ ] Is input validation consistent across implementations, with Unicode length semantics specified?
- [ ] Do multi-step transactions have their **own contract**, never inferred from standalone auto-commit methods?
- [ ] Do you avoid wrapping commit tests in `@Transactional` that masks real commit verification?
- [ ] Are supplementary integration tests in place for constraints, rollbacks/savepoints, locks, timeouts, and resource cleanup?
- [ ] Do logs and public error channels avoid leaking sensitive data or raw driver details?
- [ ] Does the suite pass standalone, in parallel, and in CI without touching external data?

**Conclusion:** Designing contract test suites for **DAOs and Repositories** means defining **caller-observable semantics** and running **one shared JUnit suite** across every implementation, from in-memory fakes to real JDBC. Doing so catches discrepancies in missing records, duplicates, ordering, owner scoping, limits, and error handling early. At the same time, keep boundaries clear: shared contract tests never replace integration tests for **transactions, SQL constraints, isolation, connections, and drivers**. Combining both test layers with isolated fixtures and post-commit state assertions makes your data access layer reliable and safely swappable without breaking business logic.
