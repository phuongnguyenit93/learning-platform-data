# Integrating DAOs into a Spring Application with Proper Transaction Boundaries

When a Java application starts with plain JDBC, each DAO (*Data Access Object*) typically calls `DataSource.getConnection()`, creates a `PreparedStatement`, runs SQL, and closes resources. That works well for standalone read calls. Yet once it evolves into a Spring application where multiple DAOs collaborate to execute **one atomic business operation**, having each DAO open and commit its own connection becomes dangerous: an earlier step may persist permanently even if a later step fails.

In this integrated practice lab, we **migrate a course enrollment flow onto Spring JDBC**, ensuring all three steps share **one transaction**:

1. Reserve an open seat in the course.
2. Create an enrollment record for the student.
3. Write an event to an outbox table so a worker can process it after commit.

We use `JdbcTemplate` for the first two DAOs, intentionally keep the third DAO in **plain JDBC** to practice participating in transactions via `DataSourceUtils`, and place the `@Transactional` boundary on the Service. Finally, integration tests verify **commit on success**, **rollback on failure**, clean isolation between runs, and avoiding the test framework's auto-rollback trap.

This lesson belongs to the **JDBC** module: it still exercises drivers, `DataSource`, `PreparedStatement`, `ResultSet`, parameterized SQL, CRUD, transactions, affected row counts, relational constraints, and error handling. **Spring is an orchestration layer atop JDBC**, not a replacement for understanding how connections and SQL behave.

## 1. Objectives, scope, and expected outcomes

After this lab, you will be able to:

- Define **DAOs as SQL executors** and the **Service as the use case's transaction manager**.
- Inspect a legacy JDBC DAO and explain why `autoCommit = true` risks partial writes.
- Wire DAOs as Spring constructor-injected beans sharing one `DataSource` and transaction manager.
- Combine `JdbcTemplate` with plain `PreparedStatement` code while sharing the **same Spring-managed connection**.
- Know when to configure `@Transactional(rollbackFor = SQLException.class)` for checked exceptions.
- Distinguish Spring JDBC's `DataAccessException` from plain JDBC's `SQLException`.
- Handle concurrent seat reservations safely with conditional `UPDATE`s, update-count checks, and unique constraints.
- Write integration tests observing committed DB state after Service calls and verifying rollbacks on duplicate enrollments or full courses.
- Recognize proxy `@Transactional` limitations: self-invocation, `REQUIRES_NEW`, `@Async`, and indeterminate commit outcomes.

**Scope:** One relational database supporting transactions. No JPA/Hibernate, no XA/distributed transactions, and no assumption that every DBMS shares identical generated-key syntax. Examples target **Java 17+ and Spring Boot 3.x/Spring JDBC**; check API docs when using other versions.

### Lab completion criteria

| Criterion | Verification |
| --- | --- |
| Valid enrollment | Available seats drop by 1; one enrollment row and one outbox event exist |
| Duplicate student/course enrollment | Unique constraint fails; available seats are **not** decremented |
| Course has no seats left | Neither enrollment nor outbox event is created |
| Plain JDBC DAO joins Spring transaction | If the last DAO fails, the first two roll back as well |
| Calls traverse Spring proxy | `@Transactional` is genuinely applied |
| Independent tests | Fixtures use unique identifiers and clean up; never touch production DB |
| Zero manual tx management in DAOs | No `commit()`, `rollback()`, or `setAutoCommit(false)` in any of the three DAOs |

## 2. Starting from the legacy DAO problem

A simplified version before integrating with Spring:

```java
// UNSUITABLE when a business flow must be atomic across multiple DAOs.
public void reserveSeatLegacy(DataSource dataSource, long courseId)
        throws SQLException {

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
                 "UPDATE classroom_course "
                 + "SET available_seats = available_seats - 1 "
                 + "WHERE course_id = ? AND available_seats > 0")) {

        ps.setLong(1, courseId);
        ps.executeUpdate(); // Doesn't even check update count yet.
        // Connection may still have autoCommit=true.
    }
}
```

If, after decrementing seats, another DAO borrows a connection and hits a unique-key error inserting the enrollment, the seat deduction **may already have committed**. Sharing one `DataSource` instance across DAOs does not make them share a physical connection or a transaction.

```text
OLD DESIGN
RegistrationService
    +-- CourseDao.getConnection()       -> UPDATE -> auto-commit
    +-- EnrollmentDao.getConnection()   -> INSERT -> fails
    +-- OutboxDao.getConnection()       -> never runs

Consequence: available seats dropped even though enrollment failed.

NEW DESIGN
Spring proxy -> @Transactional RegistrationService
    +-- CourseSeatDao (JdbcTemplate)       \
    +-- EnrollmentDao (JdbcTemplate)        > same Spring transaction
    +-- RegistrationOutboxDao (raw JDBC)   /
           |
       Success -> Spring commits
       Failure -> Spring rolls back
```

The fundamental shift is **moving transaction ownership out of individual DAOs**. In Spring imperative transaction management, the Service is invoked via a proxy, and Spring opens or joins a transaction and binds the underlying connection to the calling thread.

## 3. Setting up the Spring JDBC application

In a Spring Boot Maven project inheriting versions from Spring Boot parent/BOM, relevant dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <!-- Add the JDBC driver for your test/prod DBMS.
         Version comes from BOM or project management. -->
</dependencies>
```

These are **illustrative dependencies**, not a complete standalone `pom.xml`; configure Java 17+, an appropriate Spring Boot version, JDBC driver, and connection properties. Spring Boot normally auto-configures `JdbcTemplate` and a transaction manager when a single `DataSource` is present and auto-configuration conditions match; **do not register a duplicate second manager** if Boot already provides one.

When using Spring Framework without Boot, declare the JDBC transaction manager explicitly:

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class JdbcTransactionConfig {

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }

    @Bean
    public JdbcTemplate jdbcTemplate(DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }
}
```

`DataSource` here is created by application config or a connection pool. If Spring Boot auto-configures these beans, **do not copy `JdbcTransactionConfig` blindly**.

For a single database with local JDBC transactions, `JdbcTransactionManager` or `DataSourceTransactionManager` are both suitable. A transaction manager governs only operations **using its bound `DataSource`**; two separate `DataSource`/pool instances pointing at the exact same JDBC URL do not automatically share transactions.

### Reference package layout

```text
application
├── RegistrationApplication.java
├── dao
│   ├── CourseSeatDao.java
│   ├── EnrollmentDao.java
│   └── RegistrationOutboxDao.java
├── service
│   ├── RegistrationService.java
│   └── NoSeatAvailableException.java
└── test
    └── RegistrationServiceIT.java
```

This is an **organizational sketch**, not a mandate to create extra files in the lesson. Snippets below assume matching packages or proper imports; real Java source files require `package` declarations matching directory layout.

## 4. DDL and data constraints for the lab

Three tables:

```sql
-- Illustrative DDL close to standard SQL.
-- GENERATED ALWAYS AS IDENTITY / CHECK need adapting per DBMS.
CREATE TABLE classroom_course (
    course_id       BIGINT PRIMARY KEY,
    title           VARCHAR(120) NOT NULL,
    available_seats INTEGER NOT NULL
        CHECK (available_seats >= 0)
);

CREATE TABLE classroom_enrollment (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id     BIGINT NOT NULL,
    student_id    VARCHAR(64) NOT NULL,

    FOREIGN KEY (course_id)
        REFERENCES classroom_course(course_id),
    UNIQUE (course_id, student_id)
);

CREATE TABLE registration_outbox (
    event_id      VARCHAR(36) PRIMARY KEY,
    enrollment_id BIGINT NOT NULL,
    event_type    VARCHAR(32) NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (enrollment_id)
        REFERENCES classroom_enrollment(enrollment_id)
);
```

Purpose of each constraint:

| Constraint | What it protects |
| --- | --- |
| `classroom_course.course_id` primary key | One seat-count record per course |
| `CHECK (available_seats >= 0)` | Blocks negative seat counts on engines enforcing check constraints |
| `UNIQUE (course_id, student_id)` | Prevents a student from enrolling twice in the same course |
| FK enrollment → course | Prevents enrolling into a nonexistent course |
| FK outbox → enrollment | Ensures internal events reference a real enrollment |
| `event_id` unique key | Identifies events if workers reprocess them |

Some DBMSs require different identity syntax (`IDENTITY`, `AUTO_INCREMENT`, or sequences), and drivers differ in generated-key support. **Write migrations in your target DBMS dialect** rather than assuming the illustrative DDL works identically everywhere.

### Business contract

A `register(courseId, studentId)` call:

1. Accepts only `courseId > 0` and non-blank `studentId` within length bounds.
2. Succeeds only when `available_seats > 0`.
3. Allows at most one `(courseId, studentId)` pair.
4. On success, records an `ENROLLED` event in the **same DB transaction**.
5. If any step fails, leaves neither a decremented seat count nor a partial enrollment record.

To keep the lab focused, students do not have their own table; `student_id` is an app-supplied identifier string. Production systems may add a students table, scheduling windows, authorization, tuition status, and extra unique constraints.

## 5. First DAO: reserving a seat via `JdbcTemplate.update`

Do not run `SELECT available_seats`, compute the new count in Java, and write it back; two concurrent transactions could read the same stale count and overwrite each other. Use an **atomic conditional `UPDATE`**:

```sql
UPDATE classroom_course
SET available_seats = available_seats - 1
WHERE course_id = ? AND available_seats > 0;
```

**`NoSeatAvailableException.java`:**

```java
public class NoSeatAvailableException extends RuntimeException {
    public NoSeatAvailableException(long courseId) {
        super("Unknown course or no available seat: " + courseId);
    }
}
```

**`CourseSeatDao.java`:**

```java
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class CourseSeatDao {
    private static final String RESERVE_SQL = """
            UPDATE classroom_course
            SET available_seats = available_seats - 1
            WHERE course_id = ? AND available_seats > 0
            """;

    private final JdbcTemplate jdbc;

    public CourseSeatDao(JdbcTemplate jdbc) {
        this.jdbc = Objects.requireNonNull(jdbc, "jdbc");
    }

    public void reserveOne(long courseId) {
        int updated = jdbc.update(RESERVE_SQL, courseId);
        if (updated == 0) {
            throw new NoSeatAvailableException(courseId);
        }
        if (updated != 1) {
            throw new IllegalStateException(
                    "Expected one course row, got " + updated);
        }
    }
}
```

**Why does `JdbcTemplate` join the transaction?** When wired to the same `DataSource`, `JdbcTemplate` acquires connections through Spring's mechanism, reusing the connection bound to the current thread by the transaction manager. The DAO never calls `commit()` or `rollback()`; `jdbc.update(...)` returns the update count while Spring manages statement and connection scopes.

### Check the update count before proceeding

| `jdbc.update` return value | Interpretation |
| ---: | --- |
| `1` | Decremented one row **inside the current transaction** |
| `0` | Course missing or no seats remaining |
| Other than `0` or `1` | Anomalous for a primary-key predicate; fail loudly |

**Decrementing a seat does not mean it is committed.** If the enrollment DAO or outbox DAO fails later, the transaction rolls back the seat decrement too. Under concurrent registrations, the DB uses row locking/MVCC and checks `available_seats > 0` at update time; test this against your target DBMS and isolation level.

## 6. Second DAO: inserting enrollment and retrieving generated key

This DAO uses `JdbcTemplate` with `GeneratedKeyHolder` to capture `enrollment_id`, which the Service then passes to the outbox DAO.

**`EnrollmentDao.java`:**

```java
import java.sql.PreparedStatement;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Repository;

@Repository
public class EnrollmentDao {
    private static final String INSERT_SQL = """
            INSERT INTO classroom_enrollment(course_id, student_id)
            VALUES (?, ?)
            """;

    private final JdbcTemplate jdbc;

    public EnrollmentDao(JdbcTemplate jdbc) {
        this.jdbc = Objects.requireNonNull(jdbc, "jdbc");
    }

    public long insert(long courseId, String studentId) {
        KeyHolder keys = new GeneratedKeyHolder();

        int updated = jdbc.update(connection -> {
            PreparedStatement ps = connection.prepareStatement(
                    INSERT_SQL, new String[] { "enrollment_id" });
            ps.setLong(1, courseId);
            ps.setString(2, studentId);
            return ps;
        }, keys);

        if (updated != 1) {
            throw new IllegalStateException(
                    "Expected one enrollment row, got " + updated);
        }
        Number value = keys.getKey();
        if (value == null || value.longValue() <= 0) {
            throw new IllegalStateException(
                    "Driver returned no valid enrollment_id");
        }
        return value.longValue();
    }
}
```

`JdbcTemplate` closes the statement and manages the connection around the callback. **Never close `connection` inside `PreparedStatementCreator`**, because Spring owns that connection for the active transaction.

Limitations to note:

- `prepareStatement(sql, columnNames)` and `GeneratedKeyHolder` depend on JDBC driver generated-key support. Some drivers/DBs need `Statement.RETURN_GENERATED_KEYS` or vendor-specific key-return syntax.
- `keys.getKey()` expects a **single numeric key**. If a DB returns multiple keys or another type, handle the key map/type explicitly.
- `UNIQUE (course_id, student_id)` is the final safeguard against duplicate enrollments; a pre-check `SELECT` **never** suffices under concurrency.
- On unique constraint violations, `JdbcTemplate` typically translates `SQLException` into an unchecked `DataAccessException` such as `DataIntegrityViolationException` (exact subclass depends on DB/translator).

**Never use `SELECT MAX(enrollment_id)`** to find the newly inserted ID: that could belong to another transaction. Sequences/identities can also leave gaps after rollbacks; tests must never expect gapless IDs.

## 7. Third DAO: plain JDBC still inside Spring's transaction

Here is the key exercise: preserve plain JDBC `Connection`/`PreparedStatement` code, yet **never** call `dataSource.getConnection()` directly while a Spring transaction is active.

Spring provides `DataSourceUtils.getConnection(dataSource)` and `DataSourceUtils.releaseConnection(connection, dataSource)`. When an imperative Spring JDBC transaction is active on the current thread for that `DataSource`, `DataSourceUtils` returns the **Spring-bound transactional connection** and refrains from closing the physical connection when the DAO finishes.

**`RegistrationOutboxDao.java`:**

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;
import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.stereotype.Repository;

@Repository
public class RegistrationOutboxDao {
    private static final String INSERT_SQL = """
            INSERT INTO registration_outbox
                (event_id, enrollment_id, event_type)
            VALUES (?, ?, ?)
            """;

    private final DataSource dataSource;

    public RegistrationOutboxDao(DataSource dataSource) {
        this.dataSource =
                Objects.requireNonNull(dataSource, "dataSource");
    }

    // Checked SQLException from plain JDBC.
    public void insert(
            String eventId, long enrollmentId,
            String eventType) throws SQLException {

        Connection connection =
                DataSourceUtils.getConnection(dataSource);
        try {
            try (PreparedStatement ps =
                         connection.prepareStatement(INSERT_SQL)) {
                ps.setString(1, eventId);
                ps.setLong(2, enrollmentId);
                ps.setString(3, eventType);

                int updated = ps.executeUpdate();
                if (updated != 1) {
                    throw new SQLException(
                            "Expected exactly one outbox row");
                }
            }
        } finally {
            DataSourceUtils.releaseConnection(connection, dataSource);
        }
    }
}
```

### Why not use `try (Connection connection = dataSource.getConnection())`?

This is an **anti-pattern** in a DAO meant to participate in the Service's transaction:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(SQL)) {
    // May grab a brand-new connection outside the Service's transaction.
}
```

If it grabs a different connection than the one Spring bound, the outbox write can commit independently, fail to see the uncommitted `classroom_enrollment` row, or violate the foreign key. Still use `try-with-resources` to **close `PreparedStatement`**, while obtaining and releasing the connection through **`DataSourceUtils.getConnection` and `DataSourceUtils.releaseConnection`** rather than closing it manually inside the DAO.

**Exception:** Spring provides `TransactionAwareDataSourceProxy` so third-party JDBC code calling `DataSource.getConnection()/close()` can still join transactions. However, never assume an arbitrary `DataSource` is wrapped in that proxy. For your own DAOs, `JdbcTemplate` or `DataSourceUtils` is explicit and unambiguous.

### Writing to outbox does not mean the event was delivered

`RegistrationOutboxDao.insert` writes a **database row** inside the transaction; it **does not send** anything to a broker or email server. External workers should read only **committed** outbox rows, publish events, and update delivery state per their own design. Workers also need idempotency/deduplication; a DB transaction does not turn a broker and database into a distributed transaction.

## 8. The Service is where `@Transactional` boundaries live

By now, none of the three DAOs start transactions or call `commit()`. The Service coordinates business validation, seat reservation, enrollment creation, and outbox recording, while Spring's transaction interceptor commits or rolls back the whole method.

**`RegistrationService.java`:**

```java
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RegistrationService {
    private final CourseSeatDao courseSeatDao;
    private final EnrollmentDao enrollmentDao;
    private final RegistrationOutboxDao outboxDao;

    public RegistrationService(
            CourseSeatDao courseSeatDao,
            EnrollmentDao enrollmentDao,
            RegistrationOutboxDao outboxDao) {
        this.courseSeatDao =
                Objects.requireNonNull(courseSeatDao, "courseSeatDao");
        this.enrollmentDao =
                Objects.requireNonNull(enrollmentDao, "enrollmentDao");
        this.outboxDao =
                Objects.requireNonNull(outboxDao, "outboxDao");
    }

    // Checked SQLException from plain JDBC must also trigger rollback.
    @Transactional(rollbackFor = SQLException.class)
    public long register(long courseId, String studentId)
            throws SQLException {

        if (courseId <= 0) {
            throw new IllegalArgumentException(
                    "courseId must be positive");
        }
        if (studentId == null || studentId.isBlank()
                || studentId.length() > 64) {
            throw new IllegalArgumentException(
                    "studentId must contain 1..64 characters");
        }

        // Step 1: decrement seat inside current transaction.
        courseSeatDao.reserveOne(courseId);

        // Step 2: create enrollment; unique constraint blocks duplicates.
        long enrollmentId = enrollmentDao.insert(
                courseId, studentId);

        // Step 3: record outbox event in the same JDBC transaction.
        outboxDao.insert(
                UUID.randomUUID().toString(),
                enrollmentId,
                "ENROLLED");

        // Never call connection.commit() here.
        // Spring proxy returns to caller only after the transaction
        // interceptor completes commit or rollback.
        return enrollmentId;
    }
}
```

Caller obtains the Service from Spring's container, never `new RegistrationService(...)` outside the container:

```java
long enrollmentId = registrationService.register(
        42L, "student-123");
System.out.println("Enrollment: " + enrollmentId);
```

In a Spring MVC controller, constructor-inject the Service, invoke `register(...)`, and translate outcomes into HTTP responses. **Never catch all exceptions inside the Service and return `-1`** when the transaction must roll back. Let exceptions propagate out of the transactional method, then map them to HTTP statuses in an outer controller or exception handler.

### Lifecycle of a `register` invocation

```text
Controller -> RegistrationService Spring proxy
                  |
              Begin transaction
                  |
          CourseSeatDao.reserveOne
                  |
          EnrollmentDao.insert
                  |
          RegistrationOutboxDao.insert
                  |
           +------+-------+
           |              |
       Success        Exception
           |              |
        commit          rollback
           |              |
     Return enrollmentId  Rethrow to caller
```

| Stage | Pre-commit DB state |
| --- | --- |
| After `reserveOne` | One seat decremented, **uncommitted** |
| After `EnrollmentDao.insert` | Enrollment exists inside Service's tx; other connections may not see it |
| After `RegistrationOutboxDao.insert` | Event exists in same tx; workers should not see it before commit |
| After successful commit | All three changes become visible together |
| Any step throws matching rollback rule | Spring rolls back the entire uncommitted transaction |

If the outbox DAO opened an outside connection, atomicity would fail. Writing `DataSourceUtils` properly in Section 7 is **not optional**.

## 9. Why is `rollbackFor = SQLException.class` critical?

Spring's classic default rollback rules:

- **`RuntimeException` and `Error`:** trigger rollback.
- **Checked exceptions** like `SQLException`: do **not** trigger rollback by default unless configured otherwise.

In this lab:

| Error source | Typical exception | Rolls back? |
| --- | --- | --- |
| `CourseSeatDao` finds no seats | `NoSeatAvailableException` (unchecked) | Yes, by default rule |
| `EnrollmentDao` violates unique key | `DataIntegrityViolationException`/`DataAccessException` (unchecked) | Yes, by default rule |
| Plain JDBC `RegistrationOutboxDao` fails | Checked `SQLException`, or translated by Spring | Yes, via `rollbackFor = SQLException.class` or unchecked rule |
| Invalid `studentId` input | `IllegalArgumentException` (unchecked) | Matches rule, though no DML ran yet |

Omitting `rollbackFor` when the final DAO throws `SQLException` after the first two DAOs modified the DB can cause Spring to **attempt committing** if a checked exception escapes and the transaction isn't marked rollback-only. Some DBs mark transactions aborted on SQL errors, yet relying on that is **not a trustworthy application rollback strategy**.

An alternative design has the plain JDBC DAO translate `SQLException` into Spring's `DataAccessException` via an exception translator. Then the Service can rely on unchecked rules—just preserve root causes and exact error classification rather than wrapping everything in a generic `RuntimeException`.

### Never catch and swallow exceptions inside a transactional method

```java
// Illustrative anti-pattern:
@Transactional
public boolean registerQuietly(...) {
    try {
        // seatDao.reserveOne(...);
        // enrollmentDao.insert(...);
        return true;
    } catch (RuntimeException failure) {
        return false; // Proxy sees a normal return!
    }
}
```

This snippet will not compile verbatim because of `...` placeholders. The real danger is a `@Transactional` method catching exceptions and returning normally: Spring treats a normal return as success and tries to commit **if the transaction wasn't already marked rollback-only**. Where an inner call already marked rollback-only, the caller gets `UnexpectedRollbackException` when the outer interceptor tries to commit.

The clean approach is **letting the right exception exit the transactional method**, or when design requires catching and still rolling back, explicitly marking rollback-only and testing it. Never rely on `return false` as a substitute for rollback.

## 10. When is `@Transactional` bypassed?

The annotation takes effect only when Spring applies transaction advice. Under standard proxy mode, calls must pass through the **Spring-managed proxy**.

### Self-invocation

```java
@Service
public class RegistrationFacade {
    public void handle() throws SQLException {
        // Direct call on `this`, bypassing registerInternal's proxy.
        registerInternal();
    }

    @Transactional(rollbackFor = SQLException.class)
    public void registerInternal() throws SQLException {
        // ... multiple DAOs ...
    }
}
```

If `handle()` has no transaction, `@Transactional` on `registerInternal()` **will not activate** for an internal `this` call in proxy mode. The clearest fix is moving the transactional method into a **separate bean** injected into the caller, or placing `@Transactional` on the public entry point called via proxy from another bean.

Other pitfalls to watch:

- Constructing the Service with `new` outside the Spring container bypasses Spring interception.
- `private`, `final`, and certain visibility/proxy configurations may prevent advice from applying. The lab uses a **non-final public method**.
- When a project defines **multiple transaction managers**, specify the right one for your DAOs' DataSource, e.g., `@Transactional(transactionManager = "registrationTxManager")`.
- In imperative Spring JDBC, transaction context binds to the thread. DAOs invoked on another thread via `@Async` or `CompletableFuture` **do not automatically join the caller's transaction**.
- Never pass a single mutable transaction-holding `Connection` across multiple threads to force-share a transaction.

### A mismatched DataSource also breaks boundaries

`JdbcTemplate` using `DataSource A` while `RegistrationOutboxDao` uses `DataSource B` with the same JDBC URL **does not** share a connection. All DAOs participating in a local JDBC transaction must use the **exact DataSource registered with the transaction manager**, or a supported Spring proxy.

Never equate `@Transactional` with distributed transactions. Writing to a second database or publishing to a message broker requires dedicated patterns like sagas, outboxes, idempotency, or distributed transactions where supported and justified.

## 11. Propagation: default `REQUIRED` vs. `REQUIRES_NEW`

Spring `@Transactional` defaults to `Propagation.REQUIRED`: join an existing transaction if present, otherwise start a new one.

| Propagation | Behavior | Impact on this lab |
| --- | --- | --- |
| `REQUIRED` | Joins active tx or starts a new one | Ideal for a Service orchestrating DAOs |
| `MANDATORY` | Requires an active tx; throws if none | Useful for internal APIs that must run inside a tx |
| `REQUIRES_NEW` | Suspends outer tx, starts an independent tx | **Wrong** when outbox or enrollment must roll back with Service |
| `NESTED` | When supported, uses a savepoint inside one physical tx | Not an independent commit; depends on driver/manager |
| `SUPPORTS` | Joins if active, otherwise runs non-transactionally | Does not guarantee atomic writes when called standalone |

If `RegistrationOutboxDao` ran in another Service marked `REQUIRES_NEW`, the event could commit on its own—or **fail to see the uncommitted enrollment** because it runs in a separate transaction. Either breaks “seat + enrollment + event are one unit.”

`REQUIRES_NEW` also demands an extra pool connection: the outer transaction keeps its connection while the inner transaction borrows another. Under small pools and high concurrency, this causes waits or deadlocks. Never slap `REQUIRES_NEW` on DAOs to “be safer.”

## 12. Integration testing: observing real commits and rollbacks

Unit tests with mocked DAOs verify call order yet **cannot prove** all SQL ran in one transaction. Integration tests must run against a **real database or test database with matching transaction/constraint semantics**, wired through the intended driver and transaction manager.

A common trap: annotating a test method with `@Transactional` makes Spring Test open a transaction before the test and roll back afterward. With default `REQUIRED`, the Service **joins the test's transaction**, so a green test fails to prove the Service **actually commits on its own in production**.

To test the Service's own commit and rollback, the example below:

- Uses `@SpringBootTest` **without `@Transactional` on the test**.
- Creates a unique `courseId` and `studentId` per test.
- Cleans up in `@AfterEach` in reverse foreign-key order: **outbox → enrollment → course**.
- Invokes the **Spring-injected** Service, never `new`.
- Queries the DB again via `JdbcTemplate` after the Service call returns.

**Illustrative `RegistrationServiceIT.java`** (JUnit Jupiter):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.SQLException;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class RegistrationServiceIT {
    @Autowired
    private RegistrationService service;

    @Autowired
    private JdbcTemplate jdbc;

    private Long courseId;
    private String studentId;

    @BeforeEach
    void seed() {
        courseId = ThreadLocalRandom.current()
                .nextLong(1L, Long.MAX_VALUE);
        studentId = "student-" + UUID.randomUUID();

        jdbc.update("""
                INSERT INTO classroom_course
                    (course_id, title, available_seats)
                VALUES (?, ?, ?)
                """, courseId, "Spring JDBC Lab", 2);
    }

    @AfterEach
    void cleanup() {
        if (courseId == null) {
            return;
        }
        jdbc.update("""
                DELETE FROM registration_outbox
                WHERE enrollment_id IN (
                    SELECT enrollment_id FROM classroom_enrollment
                    WHERE course_id = ?
                )
                """, courseId);
        jdbc.update(
                "DELETE FROM classroom_enrollment WHERE course_id = ?",
                courseId);
        jdbc.update(
                "DELETE FROM classroom_course WHERE course_id = ?",
                courseId);
    }

    @Test
    void successfulRegistrationCommitsAllThreeSteps()
            throws SQLException {

        long id = service.register(courseId, studentId);
        assertTrue(id > 0L);

        Integer seats = jdbc.queryForObject("""
                SELECT available_seats
                FROM classroom_course WHERE course_id = ?
                """, Integer.class, courseId);
        assertEquals(1, seats.intValue());

        Long enrollmentCount = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM classroom_enrollment
                WHERE enrollment_id = ? AND course_id = ?
                      AND student_id = ?
                """, Long.class, id, courseId, studentId);
        assertEquals(1L, enrollmentCount.longValue());

        Long eventCount = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM registration_outbox
                WHERE enrollment_id = ? AND event_type = ?
                """, Long.class, id, "ENROLLED");
        assertEquals(1L, eventCount.longValue());
    }

    @Test
    void duplicateEnrollmentRollsBackReservedSeat()
            throws SQLException {

        // First call commits; seats drop from 2 to 1.
        long firstId = service.register(courseId, studentId);
        assertTrue(firstId > 0L);

        // Second call: seat DAO drops 1 to 0 UNCOMMITTED;
        // unique(course_id, student_id) in enrollment DAO fails.
        assertThrows(DataIntegrityViolationException.class,
                () -> service.register(courseId, studentId));

        // Rollback must restore seats to 1, not leave 0.
        Integer seats = jdbc.queryForObject(
                "SELECT available_seats FROM classroom_course "
                + "WHERE course_id = ?",
                Integer.class, courseId);
        assertEquals(1, seats.intValue());

        Long enrollments = jdbc.queryForObject(
                "SELECT COUNT(*) FROM classroom_enrollment "
                + "WHERE course_id = ? AND student_id = ?",
                Long.class, courseId, studentId);
        assertEquals(1L, enrollments.longValue());

        Long events = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM registration_outbox
                WHERE enrollment_id = ?
                """, Long.class, firstId);
        assertEquals(1L, events.longValue());
    }

    @Test
    void noAvailableSeatDoesNotCreateEnrollmentOrEvent() {
        jdbc.update("""
                UPDATE classroom_course
                SET available_seats = 0 WHERE course_id = ?
                """, courseId);

        assertThrows(NoSeatAvailableException.class,
                () -> service.register(courseId, studentId));

        Long enrollments = jdbc.queryForObject(
                "SELECT COUNT(*) FROM classroom_enrollment "
                + "WHERE course_id = ?",
                Long.class, courseId);
        assertEquals(0L, enrollments.longValue());

        Long events = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM registration_outbox o
                JOIN classroom_enrollment e
                    ON e.enrollment_id = o.enrollment_id
                WHERE e.course_id = ?
                """, Long.class, courseId);
        assertEquals(0L, events.longValue());
    }
}
```

### Real-world test prerequisites

This is a **Spring Boot Test + JUnit 5** example, not a standalone Java SE program. The project needs an application context, proper `DataSource`/transaction manager, JDBC driver, and **migrations creating the three tables**. Confirm the test database supports transactions, unique constraints, foreign keys, and generated keys.

`ThreadLocalRandom` reduces `course_id` collisions across parallel tests yet **does not prove** uniqueness unconditionally; the database still enforces primary keys. `UUID` gives `studentId`/event IDs negligible collision risk, not a replacement for data controls. Above all, test tables must never be production tables.

Across drivers and DBs, Spring's exception translator may map unique violations to a subclass other than `DataIntegrityViolationException`. When porting tests to a new DBMS, verify the actual exception type and SQLState instead of blindly catching any exception and declaring unique handling works.

Cleanup can fail if the DB drops or CI kills the process before `@AfterEach`. Thus, a **job-dedicated test database/schema** is an essential extra safeguard so leftover fixtures can be wiped cleanly.

## 13. Testing rollback specifically for checked `SQLException`

The integration tests above verify rollback on `JdbcTemplate` exceptions and unchecked business errors. Yet `@Transactional(rollbackFor = SQLException.class)` specifically guards **checked exceptions**. To verify this rule deliberately, add a test-only bean that decrements a seat and then throws `SQLException` **after the UPDATE succeeded**.

This test bean **is not production logic** and does not simulate full DB/driver faults. It verifies that transaction advice rolls back when a checked exception escapes through the Spring proxy.

```java
// Place in a top-level or nested public static class in tests,
// registered as a Spring bean so it gets proxied.
public static class CheckedRollbackProbe {
    private final CourseSeatDao seats;

    public CheckedRollbackProbe(CourseSeatDao seats) {
        this.seats = seats;
    }

    @Transactional(rollbackFor = SQLException.class)
    public void reserveThenFail(long courseId) throws SQLException {
        seats.reserveOne(courseId);
        throw new SQLException("Injected checked failure");
    }
}
```

Tests can import a test-only configuration:

```java
@TestConfiguration
public static class ProbeConfig {
    @Bean
    public CheckedRollbackProbe checkedRollbackProbe(
            CourseSeatDao seats) {
        return new CheckedRollbackProbe(seats);
    }
}
```

This assumes Spring Boot Test `@TestConfiguration`, Spring `@Bean`, `@Transactional`, and `java.sql.SQLException` imports. In the test class, use `@Import(ProbeConfig.class)` and `@Autowired CheckedRollbackProbe probe` to inject the **proxied bean**. Test method:

```java
@Test
void checkedSQLExceptionRollsBackSeat() {
    long id = ThreadLocalRandom.current()
            .nextLong(1L, Long.MAX_VALUE);
    jdbc.update("""
            INSERT INTO classroom_course
                (course_id, title, available_seats)
            VALUES (?, ?, ?)
            """, id, "Checked rollback probe", 1);

    try {
        assertThrows(SQLException.class,
                () -> probe.reserveThenFail(id));

        Integer seats = jdbc.queryForObject("""
                SELECT available_seats
                FROM classroom_course WHERE course_id = ?
                """, Integer.class, id);
        assertEquals(1, seats.intValue());
    } finally {
        jdbc.update(
                "DELETE FROM classroom_course WHERE course_id = ?", id);
    }
}
```

This is a **supplementary test snippet**, not a complete standalone JUnit class: `probe` and `jdbc` must be Spring-injected, the test must not carry `@Transactional`, and `classroom_course` must exist. Omitting `rollbackFor` on the probe can change behavior: Spring might not trigger rollback for a checked `SQLException`. In real systems, DAOs may translate errors to `DataAccessException` or the DB may abort the transaction; this focused test isolates **Spring's rollback rule** from side effects.

**Never break a production schema to induce test errors.** Use isolated fixtures, test configs, and controlled faults—never alter production `@Transactional` settings just to make a test pass.

## 14. Ambiguous commit failures and duplicate-enrollment APIs

Even a sound transaction still faces a hard edge case: the DB committed, yet the network dropped before the app received confirmation. The caller receives an exception during commit and **cannot be sure the enrollment was not created**.

Illustration:

```text
Client sends register(course=42, student=A)
       |
       v
Spring transaction -> writes seat, enrollment, outbox
       |
       v
DB COMMIT completes
       |
      Network drops before server returns ACK
       |
       v
Client sees error; retries?
```

In this lab, `UNIQUE (course_id, student_id)` prevents **two enrollments** for the same pair. Still, that alone **is not a complete idempotent API**:

- A retry could hit “no seats available” because `reserveOne` runs **before** the enrollment insert, even though the first registration already succeeded.
- If seats remain, the retry temporarily decrements a seat, hits the unique constraint, and rolls back—keeping data consistent yet returning an error instead of the original `enrollment_id`.
- A true idempotent API needs an explicit **request key**, persisted outcome, and reconciliation path for ambiguous commits.

In production, add a `registration_request` table or unique `request_id` column linking each unique business request to its result. Repeated calls with the same key follow an explicit contract: return the stored result if complete, or wait/reconcile if in progress. Never retry `DataAccessException`s blindly forever.

### Never retry inside a failed transaction

When an `INSERT` is rejected by a unique constraint or deadlock, do not try to continue writing to the outbox on **that same failed transaction**. In several DBs, the transaction is already marked aborted. For *transient* errors safe to retry, roll back/end the current transaction first, then rerun the **entire use case in a fresh transaction** with bounded attempts and backoff.

Full courses or duplicate enrollments are meaningful business/constraint rejections, **not transient glitches to retry infinitely**.

## 15. Separating atomicity, concurrency, and outbox delivery

`@Transactional` ensures **atomicity** across statements in one DB transaction; it does not automatically prevent all concurrent races or cover external side effects.

### Multiple students enrolling for the last seat

Suppose `available_seats = 1`. Two concurrent transactions run:

```sql
UPDATE classroom_course
SET available_seats = available_seats - 1
WHERE course_id = ? AND available_seats > 0;
```

With proper row locking and isolation, at most one transaction decrements the seat; the other waits and gets update count `0`, or hits a concurrency error handled per DB policy. `CHECK available_seats >= 0` adds a data guardrail. **Never run an unguarded `SELECT` outside the transaction assuming the seat count won't change.**

To test concurrency, run two tasks with distinct student IDs against a 1-seat course and verify:

1. At most **one enrollment commits**.
2. `available_seats` stays non-negative.
3. Committed outbox events equal successful enrollments.
4. Connections return to the pool with no infinite deadlock wait.

Bound tests with timeouts and synchronize via `CountDownLatch`/barriers rather than guessing timing with `Thread.sleep(...)`. A 1-connection pool cannot run two concurrent DB transactions as needed.

### Outbox commits with enrollment; delivery happens afterward

```text
RegistrationService @Transactional
  CourseSeatDao.reserveOne(...)
  EnrollmentDao.insert(...)
  RegistrationOutboxDao.insert(...)
         |
       COMMIT
         |
   Worker reads committed outbox
         |
   Sends event to broker (may retry)
         |
   Consumer needs deduplication/idempotency
```

If enrollment rolls back, the outbox insert rolls back too. Yet a worker may publish the event and crash before marking it “sent,” causing a duplicate send on restart. Outbox **does not guarantee exactly-once delivery** via JDBC transactions alone. Event IDs, delivery tracking, retries, and idempotent consumers are still necessary.

### When is another transaction needed?

If a business flow updates **two separate databases**, a single `JdbcTransactionManager` manages transactions on **one `DataSource`** only. Cross-resource atomicity requires JTA/XA where supported, or a saga/outbox workflow with compensating steps and recovery.

Never switch individual DAOs to `@Transactional(REQUIRES_NEW)` thinking it “improves safety”; it easily causes **partial commits** and consumes extra pool connections.

## 16. Debugging when `@Transactional` does not work

| Symptom | Cause to check | How to investigate |
| --- | --- | --- |
| Seats drop despite `EnrollmentDao.insert` failing | DAO self-commits or uses another tx | Check `DataSource`, `DataSourceUtils`, `JdbcTemplate`, and tx manager |
| Spring skips rollback on `SQLException` | Checked exception excluded by default rule | Add `rollbackFor` or translate exception |
| Test passes yet production commits differently | Test `@Transactional` wrapped the Service | Run test without test tx; verify real commits |
| `@Transactional` seems ignored | Service created with `new`, self-invocation, proxy skipped | Inject bean from Spring, call through proxy, verify config |
| Outbox sees enrollment as “missing” | DAO opened independent connection/tx | Share `DataSource` and Spring-bound connection |
| `getGeneratedKeys` returns no ID | Driver/DB dislikes chosen overload | Check generated-key API/SQL syntax |
| Duplicate enrollments for same student | Missing DB unique constraint | Add `UNIQUE (course_id, student_id)` and test concurrency |
| Negative inventory or seats | Separate read-then-write SQL, missing constraint | Atomic conditional UPDATE and DB constraints |
| Transaction holds connection too long | Network I/O or heavy work inside Service | Keep tx short; move side effects to worker |
| Pool exhausted under `REQUIRES_NEW` | Nested tx holds extra connection | Use `REQUIRED` for one atomic use case |
| DAO on `@Async` fails to roll back with Service | Tx context is thread-bound | Use separate tx and outbox |
| Client sees error yet DB wrote record | Commit error or lost reply | Request ID, reconciliation, bounded retry |

### Observing active transaction state during diagnostics

In tests or diagnostics, APIs like `TransactionSynchronizationManager.isActualTransactionActive()` reveal whether a Spring transaction is active on the current thread. Logging this in the Service and DAOs catches calls bypassing proxies.

However, **a `true` “transaction active” boolean does not prove every DAO shares the same physical connection**. If a DAO queries a second `DataSource`, a thread-local transaction still exists while that DAO's SQL runs outside it. Stronger proof is an **integration test forcing rollback across all DAOs** and querying DB state afterward.

Never log full JDBC URLs, passwords, tokens, or personal data in diagnostics. Log `SQLState`, vendor error codes, operation names, non-sensitive correlation IDs, and connection pool metrics.

## 17. Checklist for refactoring legacy JDBC DAOs to Spring

1. **Identify atomic business units.** List every SQL statement that must succeed together, including audit/outbox writes.
2. **Pick one `DataSource`.** Wire the transaction manager and all participating DAOs to the same source.
3. **Place transaction boundaries on the Service.** Public methods invoked via Spring bean/proxy—never internal `this` calls.
4. **Remove commit/rollback from DAOs.** Use `JdbcTemplate` or accept the active transactional connection; never manage whole-use-case lifecycles inside DAOs.
5. **Upgrade plain JDBC deliberately.** For DAOs not yet ported to `JdbcTemplate`, use `DataSourceUtils.getConnection/releaseConnection`; close statements/result sets in `try-with-resources`.
6. **Audit parameterized SQL.** Every value passes through `?` placeholders; never concatenate user input.
7. **Validate update counts and constraints.** An `UPDATE` returning `0` can be a business rejection, not success.
8. **Configure rollback rules.** Handle checked `SQLException` per contract; never swallow errors or overuse `REQUIRES_NEW`.
9. **Write integration tests that don't mask commits.** Cover success, mid/end-DAO failures, duplicates, full courses, generated keys, and concurrency.
10. **Reconcile external side effects.** Use outbox/idempotency or compensation; never send emails/HTTP calls expecting DB rollback to undo them.
11. **Prepare operational observability.** Monitor pool metrics, SQL exceptions, transaction latency, hold times, and explicit retry rules.
12. **Verify on target DBMS/driver.** Catch DDL, unique constraint, isolation, and generated-key differences before production.

## 18. Exercises and self-check questions

**Exercise 1 — Identify the transaction owner.** Three DAOs reserve seats, create enrollments, and log events. Which DAO should call `Connection.commit()` under `@Transactional`?

**Answer:** None of them. The boundary lives on the Service; Spring's transaction manager commits/rolls back the whole use case.

**Exercise 2 — Is matching JDBC URL enough?** `EnrollmentDao` uses `DataSource A` and `RegistrationOutboxDao` uses `DataSource B` pointing to the same URL. Are they guaranteed to share one transaction?

**Answer:** No. Two `DataSource`s can yield two separate connections/transactions. Use the Spring-managed connection or an appropriate abstraction.

**Exercise 3 — `DataSourceUtils`.** Why should a plain JDBC DAO call `releaseConnection(...)` in `finally` instead of `connection.close()` directly?

**Answer:** Because the connection may belong to Spring's ongoing transaction. `releaseConnection` respects ownership and avoids closing the transactional connection before the Service finishes.

**Exercise 4 — Checked exceptions.** `RegistrationOutboxDao` throws `SQLException` after seats were decremented and enrollment inserted. With plain `@Transactional` defaults, what risk exists?

**Answer:** Checked exceptions do not trigger rollback by default. Use `rollbackFor = SQLException.class` or translate into unchecked `DataAccessException`.

**Exercise 5 — Duplicate enrollment.** Enrollment 1 succeeds leaving 1 seat. A second attempt with the same `studentId` decrements the seat temporarily and then hits the unique constraint. After rollback, how many seats remain?

**Answer:** Still 1 seat, because the second decrement and failed insert share the same transaction and roll back together.

**Exercise 6 — Self-invocation.** A Service calls its own `@Transactional` method via `this`. In proxy mode, will transaction advice apply to that inner call?

**Answer:** No. Place the boundary on an entry point called through the Spring proxy, or extract into another bean.

**Exercise 7 — `REQUIRES_NEW`.** If the outbox insert runs in its own separate transaction, will it roll back together with enrollment?

**Answer:** No. The separate transaction can commit independently or fail to see the uncommitted enrollment, breaking atomicity between outbox and enrollment.

**Exercise 8 — Test transactions.** Why can putting `@Transactional` on a test class with auto-rollback mask Service commit bugs?

**Answer:** A `REQUIRED` Service simply joins the test's transaction. To prove the Service commits/rolls back on its own, invoke it outside a test transaction and clean up fixtures separately.

**Exercise 9 — One seat, two students.** When two transactions try enrolling into a course with 1 seat left, why is `UPDATE ... WHERE available_seats > 0` better than read-then-write?

**Answer:** The condition executes atomically with the update in the DB, preventing lost updates and overbooking under proper transaction/isolation settings. Always test on the real DB.

**Exercise 10 — Duplicate delivered events.** Outbox commits, yet a worker publishes the event and crashes before marking it sent. Can the worker send it again on restart?

**Answer:** Yes. Workers/consumers still need idempotency or deduplication by event ID; a JDBC transaction does not guarantee broker-level exactly-once delivery.

**Exercise 11 — Indeterminate commit.** A client hits a network error right as Spring commits. Can you assume the DB definitely rolled back and blindly call `register` again?

**Answer:** No. The server may have committed with a lost reply. Use request IDs and state reconciliation.

**Exercise 12 — Upgrade the lab.** Convert `RegistrationOutboxDao` to `JdbcTemplate.update(...)`. What must remain unchanged?

**Hint:** Parameterized SQL, update count check, sharing `DataSource` and transaction manager with the other two DAOs, no manual commits, letting errors escape `@Transactional`, and integration tests verifying commit/rollback across all three steps.

## Summary

**Integrating DAOs into a Spring application with proper transaction boundaries** takes more than slapping `@Transactional` on a method. You must establish **the Service as transaction owner**, ensure every DAO shares the **same Spring-managed `DataSource`/connection**, avoid manual commits or premature closes, and align exception handling with rollback rules. The course-enrollment lab pairs `CourseSeatDao` (atomic conditional `UPDATE`), `EnrollmentDao` (generated keys and unique constraints), and `RegistrationOutboxDao` (plain JDBC via `DataSourceUtils`), orchestrated by `RegistrationService.register` with `@Transactional(rollbackFor = SQLException.class)`. Integration tests without an outer test transaction verify real commits and rollbacks. In real deployments, also account for proxies/self-invocation, propagation, thread context, contention, ambiguous commit outcomes, and idempotency/outbox handling for external side effects—giving you a rock-solid foundation for combining **standard JDBC and Spring** across multi-DAO use cases.
