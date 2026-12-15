# Integration Testing for HTTP, Databases, and Filesystems in Java 27

A Java method can pass unit tests yet fail when communicating with a real HTTP server, JDBC driver, database, or filesystem. **Integration testing** focuses on those boundaries: protocols, serialization, status codes, transactions, SQL constraints, charsets, paths, permissions, and resource lifecycles.

This lesson belongs to the **Testing and Quality** chapter in the **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge** module. The examples use current JDK APIs such as `java.net.http.HttpClient`, `com.sun.net.httpserver.HttpServer`, JDBC (`java.sql` and `DataSource`), NIO.2 (`java.nio.file`), and **JUnit Jupiter**. External libraries such as JUnit, H2, and Testcontainers are used with clear roles; legacy APIs or creating test data against production systems are avoided.

> **Principle:** a test only proves the behavior of **the boundary it actually executes**. An HTTP client calling a stub server does not prove a production provider; H2 does not share identical semantics with PostgreSQL/MySQL; `@TempDir` uses a real filesystem but does not prove every rule of every OS.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish unit, component, integration, contract, and end-to-end tests.
2. Test a real `HttpClient` against a loopback HTTP server on an ephemeral port, checking status, body, charset, and errors.
3. Test JDBC repositories with an isolated database per test, checking commit/rollback, constraints, and concurrent updates.
4. Recognize the limits of H2 and know when to run a real DBMS via containers/CI.
5. Test file operations with `@TempDir`, UTF-8, `CREATE_NEW`, file-already-exists errors, and invalid filenames.
6. Manage `@BeforeEach`, `@AfterEach`, connections, servers, HTTP clients, and file handles.
7. Prevent flaky tests using isolated data, port 0, deadlines, contract-accurate assertions, and avoiding thread-order assumptions.
8. Build test plans with fault injection, cleanup, security, and standalone CI execution.

## 2. What Do Integration Tests Actually Verify?

Three primary boundaries:

```text
Java HTTP client ──(TCP/HTTP)──> HTTP server
Java repository  ──(JDBC/SQL)──> Database engine
Java file store  ──(NIO.2)────> Filesystem
```

| Test Type | Real Components | Evidence Obtained | Not Yet Guaranteed |
|---|---|---|---|
| Unit | Isolated logic, mocked dependencies | Branches, calculations, validation | Sockets, SQL, filesystem |
| HTTP client integration | `HttpClient` + test HTTP server | Method/path/status/response over real HTTP | Real provider honoring contract |
| Repository integration | JDBC driver + test DB | SQL, constraints, transactions of that DB | Every feature of other DBMSs |
| Filesystem integration | `Files` + test directory | Bytes, text, paths, I/O errors on current runtime | Every filesystem/OS |
| Contract | Agreed schema/rules | Message-level compatibility | Full production workflows |
| End-to-end | Multiple running services | Realistic user journeys | All edge cases and invariants |

A test that mocks `PreparedStatement.executeUpdate()` and asserts 1 row has no idea whether the real SQL is valid. A test mocking `HttpClient.send` never crosses HTTP transport. Those tests remain useful at the **unit** level, but should not substitute for integration tests.

## 3. Characteristics of a High-Quality Integration Test

| Property | Concrete Action |
|---|---|
| **Deterministic** | Clear inputs and assertions; no reliance on random execution order |
| **Isolated** | Dedicated database, dedicated directory, OS-assigned port |
| **Repeatable** | Runnable individually or as a suite, many times in a row |
| **Time bounded** | Requests/awaits have deadlines; never hangs CI indefinitely |
| **Observable** | Inspects post-commit/rollback state, real files, real responses |
| **Owned resources** | Closes HTTP servers/clients, connections, streams, executors |
| **Representative** | Executes the real SQL/serialization/code paths to be proven |
| **Safe** | Uses no production data or credentials; never deletes outside its sandbox |

A test can be short and still be a strong integration test if it exercises a real boundary, uses an isolated fixture, and asserts strong postconditions.

## 4. Designing the Sample Test Suite

We will write three production classes and three test classes:

```text
integration-example/
├── pom.xml
└── src/
    ├── main/java/com/example/integration/
    │   ├── ItemClient.java
    │   ├── AccountRepository.java
    │   └── ReportStore.java
    └── test/java/com/example/integration/
        ├── HttpIntegrationTest.java
        ├── DatabaseIntegrationTest.java
        └── FilesystemIntegrationTest.java
```

- **HTTP:** real test server listening on `127.0.0.1`; handler returns controlled responses.
- **Database:** in-memory H2 executing real SQL and transactions; each test creates its own DB.
- **File:** `@TempDir` supplies a real directory; production code uses `Files`.

Every Java file has `package com.example.integration;` so the project can be built uniformly.

## 5. Stable Libraries and APIs

| API/Library | Role |
|---|---|
| `java.net.http` | Standard JDK HTTP client |
| `jdk.httpserver` | Simple HTTP server for development/testing; not a production framework |
| `java.sql`, `javax.sql.DataSource` | Standard JDBC API |
| `java.nio.file` | Files, directories, streams, and open options |
| JUnit Jupiter | `@Test`, `@BeforeEach`, `@AfterEach`, `@TempDir`, assertions |
| Maven Surefire | Runs JUnit tests and generates reports |
| H2 | In-memory database engine for basic SQL testing |
| Testcontainers or dedicated CI DB | Runs real PostgreSQL/MySQL when checking dialects or locking |

The Maven example uses **JUnit Jupiter 6.0.0**, **H2 2.3.232**, and matching Maven plugins. These are **illustrative versions**, not claims of being the latest; choose versions approved by your organization and check security updates before production adoption.

## 6. Maven POM for JDK 27

Create `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>integration-example</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>27</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>6.0.0</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <argLine>--add-modules jdk.httpserver</argLine>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

Maven requires a real **JDK 27** so the compiler recognizes `--release 27`. The `jdk.httpserver` module is enabled on the test JVM; in a named-module project, manage `requires jdk.httpserver` according to your module structure.

Run from the project directory:

```bash
java -version
mvn -version
mvn test
```

No Internet connection is needed during **test execution**; Maven may require network access on the first run to download dependencies not yet cached in the local repository.

## 7. HTTP Integration: Why Use a Real Loopback Server?

HTTP client tests should not mock every call to `HttpClient.send` if the goal is verifying request/response behavior over the protocol. A local server can:

- Receive the real HTTP method and path generated by the client.
- Inspect `Accept`, `Content-Type`, and request bodies.
- Return 200, 404, 429, 503, or deliberately malformed JSON.
- Return UTF-8 payloads and verify round-trip handling.
- Shut down after each test without relying on Internet or DNS.

**Use port 0** so the OS picks a free ephemeral port. Avoid hardcoding 8080, since CI workers or other processes may already bind it.

## 8. Production Code: ItemClient.java

File `src/main/java/com/example/integration/ItemClient.java`:

```java
package com.example.integration;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

public final class ItemClient {
    private final HttpClient http;
    private final URI baseUri;

    public ItemClient(HttpClient http, URI baseUri) {
        this.http = Objects.requireNonNull(http);
        this.baseUri = Objects.requireNonNull(baseUri);

        if (!baseUri.toString().endsWith("/")) {
            throw new IllegalArgumentException(
                    "Base URI must end with '/'");
        }
    }

    public String fetch(String id)
            throws IOException, InterruptedException {

        if (id == null || !id.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid item ID");
        }

        HttpRequest request = HttpRequest.newBuilder(
                        baseUri.resolve("items/" + id))
                .GET()
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(3))
                .build();

        HttpResponse<String> response = http.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8)
        );

        if (response.statusCode() != 200) {
            throw new IOException(
                    "Unexpected HTTP status: " + response.statusCode());
        }

        return response.body();
    }
}
```

**Injecting `HttpClient`** lets tests and application owners manage lifecycle, TLS, and proxies without altering business code. `ItemClient` handles a simple protocol; with a real JSON parser, add parsing and schema-validation tests as well.

### 8.1. Timeouts

`HttpRequest.timeout` bounds the request duration; `HttpClient.Builder.connectTimeout` bounds establishing the connection. Do not confuse these timeouts with an overall workflow deadline or guaranteed cancellation of server-side work.

### 8.2. Safe Paths

This example restricts IDs to letters, digits, hyphens, and underscores; therefore `../other` is rejected before constructing a request. If an application allows Unicode or complex paths, apply contract-appropriate URI encoding rather than unchecked string concatenation.

## 9. Complete HTTP Test: HttpIntegrationTest.java

File `src/test/java/com/example/integration/HttpIntegrationTest.java`:

```java
package com.example.integration;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.*;

class HttpIntegrationTest {
    private HttpServer server;
    private HttpClient http;
    private ItemClient client;

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/items/", exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    reply(exchange, 405, "{\"error\":\"method\"}");
                    return;
                }

                String path = exchange.getRequestURI().getPath();

                if ("/items/42".equals(path)) {
                    reply(exchange, 200, "{\"id\":\"42\"}");
                } else {
                    reply(exchange, 404, "{\"error\":\"missing\"}");
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        URI base = URI.create(
                "http://127.0.0.1:"
                        + server.getAddress().getPort() + "/");

        http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        client = new ItemClient(http, base);
    }

    private static void reply(
            HttpExchange exchange, int status, String body)
            throws IOException {

        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);

        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");

        exchange.sendResponseHeaders(status, bytes.length);

        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    @AfterEach
    void stopServer() {
        if (http != null) {
            http.close();
        }
        if (server != null) {
            server.stop(0);
        }
    }

    @Test
    void fetchesRealHttpResponse() throws Exception {
        assertEquals("{\"id\":\"42\"}", client.fetch("42"));
    }

    @Test
    void translatesHttp404IntoIOException() {
        IOException error = assertThrows(
                IOException.class,
                () -> client.fetch("unknown")
        );

        assertTrue(error.getMessage().contains("404"));
    }

    @Test
    void rejectsUnsafePathBeforeSendingRequest() {
        assertThrows(
                IllegalArgumentException.class,
                () -> client.fetch("../secret")
        );
    }
}
```

### 9.1. Boundary Verified

The test uses a real `HttpClient` and a real `HttpServer`. Sockets, HTTP responses, charsets, and request paths travel through the networking stack rather than invoking a mocked method directly.

The server handler here is a **test stub**, not the production provider. Thus the test verifies the **consumer-to-HTTP boundary**, without proving the external provider matches the stub's schema or semantics.

### 9.2. Why `@AfterEach`?

After each test, the `HttpClient` is closed and the server is stopped. Even if an assertion fails, JUnit's lifecycle still runs cleanup. Never rely on GC to close sockets, executors, or response streams. If setup can fail midway, structure cleanup safely to handle partial initialization.

## 10. HTTP Test Cases Beyond the Happy Path

| Scenario | Assertion Needed |
|---|---|
| 200 + valid JSON | Returns/parses data accurately |
| 400/404 | Error handling matches contract |
| 401/403 | Does not retry endlessly with stale credentials |
| 429/503 | Retries/backs off **only if** operation is idempotent/permitted |
| 200 + invalid JSON schema | Parsing/validation fails cleanly |
| Body containing Vietnamese text | Decodes UTF-8 properly |
| Unresponsive server | Request enforces deadline |
| Connection refused | Connection error classified properly |
| Multiple consecutive requests | No broken connection/response reuse |
| TLS test | Verifies real trust store / hostname verification |

**Never** disable certificate validation or trust every TLS certificate just to make HTTPS tests pass. When testing TLS, use valid test certificates and trust stores.

### 10.1. Do Not Use `sleep` as a Readiness Check

`Thread.sleep(500)` does not prove a server is ready. Use readiness signals, a port bound after `start`, or bounded condition polling. In the `HttpServer` example, the server is already `start()`ed before any request is issued.

## 11. Databases: Mocking JDBC Is Not Enough

For repositories, integration tests should execute real operations:

- `INSERT`, `SELECT`, `UPDATE`, and `PreparedStatement` parameters.
- `PRIMARY KEY`, `CHECK`, and `NOT NULL` constraints.
- Affected row counts from `executeUpdate()`.
- Transaction `commit` and `rollback`.
- Concurrent updates when concurrency is part of the design.

If production runs PostgreSQL, testing against H2 only verifies general SQL behavior **inside H2**, and provides no evidence for `SELECT FOR UPDATE`, `SERIALIZABLE`, JSONB, stored procedures, or vendor-specific dialects.

## 12. Production Code: AccountRepository.java

File `src/main/java/com/example/integration/AccountRepository.java`:

```java
package com.example.integration;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Objects;

public final class AccountRepository {
    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void createSchema() throws SQLException {
        String sql = """
                CREATE TABLE IF NOT EXISTS accounts (
                    id BIGINT PRIMARY KEY,
                    balance BIGINT NOT NULL CHECK (balance >= 0)
                )
                """;

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute(sql);
        }
    }

    public void insert(long id, long balance) throws SQLException {
        String sql = """
                INSERT INTO accounts(id, balance) VALUES (?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, id);
            statement.setLong(2, balance);
            statement.executeUpdate();
        }
    }

    public long balance(long id) throws SQLException {
        String sql = "SELECT balance FROM accounts WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new IllegalArgumentException(
                            "Unknown account: " + id);
                }
                return result.getLong("balance");
            }
        }
    }

    public boolean withdraw(long id, long amount)
            throws SQLException {

        if (amount <= 0) {
            throw new IllegalArgumentException(
                    "Amount must be positive");
        }

        String sql = """
                UPDATE accounts
                SET balance = balance - ?
                WHERE id = ? AND balance >= ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, amount);
            statement.setLong(2, id);
            statement.setLong(3, amount);

            return statement.executeUpdate() == 1;
        }
    }

    public void transfer(long fromId, long toId, long amount)
            throws SQLException {

        if (fromId == toId || amount <= 0) {
            throw new IllegalArgumentException(
                    "Invalid transfer request");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                String debit = """
                        UPDATE accounts
                        SET balance = balance - ?
                        WHERE id = ? AND balance >= ?
                        """;

                try (PreparedStatement statement =
                             connection.prepareStatement(debit)) {

                    statement.setLong(1, amount);
                    statement.setLong(2, fromId);
                    statement.setLong(3, amount);

                    if (statement.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Cannot debit sender");
                    }
                }

                String credit = """
                        UPDATE accounts
                        SET balance = balance + ?
                        WHERE id = ?
                        """;

                try (PreparedStatement statement =
                             connection.prepareStatement(credit)) {

                    statement.setLong(1, amount);
                    statement.setLong(2, toId);

                    if (statement.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Receiver not found");
                    }
                }

                connection.commit();

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

### 12.1. Invariants in the Example

- Non-negative balance enforced by `CHECK (balance >= 0)` and the SQL predicate.
- `withdraw` is a conditional single-statement update, avoiding an unprotected `SELECT` in Java followed by writing a literal from a stale snapshot.
- `transfer` uses **one connection, one transaction**. If the receiver is missing, the sender's debit must roll back.

This is a demo for testing, not a complete payment system: it omits idempotency keys, auditing, arithmetic overflow checks, retry/lock-ordering limits, and handling ambiguous outcomes after losing connection during commit.

## 13. Per-Test In-Memory Database Fixture

`JdbcDataSource` is an **H2** class used in tests, not in production source code.

```java
JdbcDataSource ds = new JdbcDataSource();
ds.setURL("jdbc:h2:mem:it_" +
        java.util.UUID.randomUUID().toString().replace("-", ""));
ds.setUser("sa");

Connection anchor = ds.getConnection();
```

**Why keep an `anchor` connection?** By default, an H2 in-memory database named by URL can shut down when its last connection closes. The sample repository opens a separate connection per call; without keeping one connection open until the end of the test, the schema could vanish between calls.

Avoid adding `DB_CLOSE_DELAY=-1` everywhere by default: it can keep the database alive until JVM exit, preventing expected fixture cleanup. Each test uses a unique name and closes `anchor` during teardown.

## 14. Complete DB Test: DatabaseIntegrationTest.java

File `src/test/java/com/example/integration/DatabaseIntegrationTest.java`:

```java
package com.example.integration;

import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.sql.Connection;
import java.sql.SQLException;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class DatabaseIntegrationTest {
    private JdbcDataSource dataSource;
    private Connection anchor;
    private AccountRepository repository;

    @BeforeEach
    void openDatabase() throws SQLException {
        dataSource = new JdbcDataSource();

        String name = "it_" +
                UUID.randomUUID().toString().replace("-", "");

        dataSource.setURL("jdbc:h2:mem:" + name);
        dataSource.setUser("sa");

        anchor = dataSource.getConnection();

        repository = new AccountRepository(dataSource);
        repository.createSchema();
        repository.insert(1L, 100L);
        repository.insert(2L, 50L);
    }

    @AfterEach
    void closeDatabase() throws SQLException {
        if (anchor != null) {
            anchor.close();
        }
    }

    @Test
    void conditionalWithdrawPreventsNegativeBalance()
            throws SQLException {

        assertTrue(repository.withdraw(1L, 80L));
        assertFalse(repository.withdraw(1L, 80L));

        assertEquals(20L, repository.balance(1L));
    }

    @Test
    void transferRollsBackWhenReceiverIsMissing()
            throws SQLException {

        assertThrows(
                IllegalStateException.class,
                () -> repository.transfer(1L, 999L, 30L)
        );

        assertEquals(100L, repository.balance(1L));
        assertEquals(50L, repository.balance(2L));
    }

    @Test
    void concurrentWithdrawalDoesNotLoseBalance()
            throws Exception {

        CountDownLatch start = new CountDownLatch(1);

        Callable<Boolean> attempt = () -> {
            start.await();
            return repository.withdraw(1L, 80L);
        };

        try (var executor = Executors.newFixedThreadPool(2)) {
            var first = executor.submit(attempt);
            var second = executor.submit(attempt);

            start.countDown();

            int successful =
                    (first.get(10, TimeUnit.SECONDS) ? 1 : 0)
                    + (second.get(10, TimeUnit.SECONDS) ? 1 : 0);

            assertEquals(1, successful);
            assertEquals(20L, repository.balance(1L));
        }
    }
}
```

### 14.1. Evidence from Transaction Rollback

`transfer(1,999,30)` debits the sender before discovering the receiver does not exist. The test asserts not only the exception, but also `balance(1) == 100`. That proves **the first step's side effect rolled back**.

If a test only checked the exception, a buggy implementation could throw after already committing the debit.

### 14.2. Evidence from Concurrent Updates

Two threads both try to withdraw 80 from an initial balance of 100; only one transaction may succeed. Which thread wins is **nondeterministic**, while the checked invariant is:

- Exactly one withdrawal succeeds.
- Final balance equals 20.
- No negative balance or lost update occurs.

`CountDownLatch` helps the two tasks start close together without forcing a specific CPU schedule. A single green run does not prove all interleavings; combine with stress tests and formal reasoning when concurrency invariants are critical.

### 14.3. Timeout Bounds and Cleanup

`Future.get(10, TimeUnit.SECONDS)` bounds how long the test caller waits. For tests that genuinely risk hanging, plan `shutdownNow()`/interruption and protect waiting threads. `ExecutorService.close()` waits for tasks to finish; avoid unbounded tasks in CI suites.

## 15. Testing Database Schemas, Constraints, and Negative Paths

Testing valid data is not enough. Cover at least the following:

| Condition | Assertion |
|---|---|
| Successful insert | `SELECT` returns the exact record |
| Duplicate primary key | Database throws `SQLException` |
| Negative balance | `CHECK (balance >= 0)` rejects it |
| Null in required column | `NOT NULL` rejects it |
| Insufficient balance | `withdraw` returns false, balance unchanged |
| Missing receiver | `transfer` rolls back sender |
| Concurrent updates | Account invariants still hold |
| Broken connection | Does not pretend transaction committed |
| Deadlock/serialization failure | Classifies and retries the **entire transaction** when appropriate |

Example asserting a constraint:

```java
@Test
void refusesNegativeBalance() {
    assertThrows(
            SQLException.class,
            () -> repository.insert(3L, -1L)
    );
}
```

Placed inside `DatabaseIntegrationTest`, this test uses the same fixture from `@BeforeEach`. No need to mock SQL errors because H2 enforces the real constraint.

### 15.1. Same Isolation Name Does Not Mean Identical Semantics

Passing a test on H2 under default isolation does not prove the application behaves identically on PostgreSQL `READ COMMITTED`/`REPEATABLE READ`. DBMS engines differ in MVCC, predicate locking, deadlock detection, collations, indexes, and SQL dialects.

### 15.2. Do Not Retry Every SQLException

SQL syntax errors, bad passwords, or business constraint violations are normally not transient. With a lost connection right after `commit()`, commit outcome can be uncertain; retrying side-effectful business work requires proper idempotency or reconciliation.

## 16. When to Use Real PostgreSQL/MySQL for Integration Tests?

When production uses a concrete DBMS, test these features on that actual engine:

- `SELECT ... FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`.
- Isolation levels, MVCC, deadlocks, and serialization failures.
- JSONB, arrays, `ON CONFLICT`, `RETURNING`, or stored procedures.
- Transactional DDL, triggers, collations, and timezones.
- Real schema migrations, indexing, and engine-specific constraints.
- Driver/DBMS SQLState codes and timeout behavior.

You can use **Testcontainers** or ephemeral CI-managed databases. Workflow:

```text
Start disposable DB container
    -> wait until database is ready
    -> obtain JDBC URL and credentials
    -> apply production migrations
    -> insert known test fixtures
    -> run repository tests
    -> assert persisted state and transaction boundaries
    -> stop container and clean resources
```

To use Testcontainers, add the dependency for your project's chosen version and ensure a compatible Docker/container runtime. The flow above is a **process**, not an assumption that Testcontainers lives inside the JDK.

### 16.1. Do Not Put a Custom H2 Schema in a Real PostgreSQL Suite

A copy-pasted test schema can subtly diverge from production migrations. Against a real DBMS, **run the application's actual migrations** and then seed test data. If production logic uses framework-managed transactions, test that exact transaction boundary rather than wrapping the entire test in a synthetic outer transaction.

## 17. Isolation and Data Lifecycles in DB Tests

Four options:

| Strategy | When Appropriate | Risk |
|---|---|---|
| Fresh DB per test | Small tests, maximum isolation | Startup can be slow |
| Dedicated schema per test | Shared single DB service | Requires schema cleanup |
| Transaction rollback after test | Code uses the same transaction | Code opening another connection/thread escapes rollback |
| Table cleanup per fixture | Suite with a shared DB | Collisions during parallel runs |

The example uses distinct in-memory DB names so tests share no data. `@AfterEach` closes the anchor connection so the database ends its lifecycle when the last connection closes.

**Do not treat test-framework rollback as a guarantee for transactions opened by the application on separate connections.** For asynchronous flows or multi-service tests, use sufficiently strong database/schema/namespace isolation.

## 18. Testing Real Filesystems with @TempDir

File integration tests must not write to the current working directory, `user.home`, `C:\temp`, or a fixed system path. JUnit Jupiter supports `@TempDir`:

```java
import org.junit.jupiter.api.io.TempDir;
import java.nio.file.Path;

class ExampleTest {
    @TempDir
    Path sandbox;
}
```

Inside `sandbox`, tests create and inspect real files via NIO. JUnit manages the temporary directory lifecycle; if a test opens streams or channels, code must still close them so JUnit can clean up, especially on Windows.

### 18.1. Why Not Just Mock Files.writeString?

Mocking `Files` can test simulated error branches, but does not verify UTF-8 encoding, open options, file-already-exists behavior, permissions, or bytes actually written to disk.

## 19. Production Code: ReportStore.java

File `src/main/java/com/example/integration/ReportStore.java`:

```java
package com.example.integration;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

public final class ReportStore {
    private final Path directory;

    public ReportStore(Path directory) {
        this.directory = Objects.requireNonNull(directory);
    }

    public Path save(String name, String content) throws IOException {
        Path file = fileFor(name);

        Files.createDirectories(directory);

        return Files.writeString(
                file,
                Objects.requireNonNull(content),
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
        );
    }

    public String read(String name) throws IOException {
        return Files.readString(
                fileFor(name),
                StandardCharsets.UTF_8
        );
    }

    private Path fileFor(String name) {
        if (name == null
                || !name.matches("[A-Za-z0-9_-]+\\.txt")) {
            throw new IllegalArgumentException(
                    "Only simple .txt names are supported");
        }

        return directory.resolve(name);
    }
}
```

### 19.1. UTF-8 Is Part of the Contract

`Files.writeString` and `Files.readString` explicitly pass `StandardCharsets.UTF_8`. Testing with accented Vietnamese text catches charset conversion errors or environment-dependent defaults.

### 19.2. CREATE_NEW Does Not Overwrite

`StandardOpenOption.CREATE_NEW` requires creating a new file; if the target exists, the operation fails instead of overwriting. This enforces the "unique report name" contract.

### 19.3. Path Validation Alone Is Not a Full Security Sandbox

The regex blocks `../`, absolute paths, and separators, yet if the root directory is attacker-controlled, symlinks or TOCTOU races can still occur. In untrusted environments, enforce deeper checks on ownership, symbolic links, and path resolution rather than relying solely on `normalize()`.

## 20. Complete Filesystem Test: FilesystemIntegrationTest.java

File `src/test/java/com/example/integration/FilesystemIntegrationTest.java`:

```java
package com.example.integration;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class FilesystemIntegrationTest {

    @TempDir
    Path sandbox;

    @Test
    void writesAndReadsUtf8Text() throws IOException {
        ReportStore store = new ReportStore(sandbox);
        String content = "Báo cáo: tiếng Việt có dấu\n";

        Path path = store.save("report.txt", content);

        assertTrue(Files.exists(path));
        assertEquals(content, store.read("report.txt"));
        assertEquals(
                content,
                Files.readString(path, StandardCharsets.UTF_8)
        );
    }

    @Test
    void rejectsDuplicateInsteadOfOverwriting()
            throws IOException {

        ReportStore store = new ReportStore(sandbox);

        store.save("report.txt", "first");

        assertThrows(
                FileAlreadyExistsException.class,
                () -> store.save("report.txt", "second")
        );

        assertEquals("first", store.read("report.txt"));
    }

    @Test
    void rejectsParentTraversal() throws IOException {
        ReportStore store = new ReportStore(sandbox);

        assertThrows(
                IllegalArgumentException.class,
                () -> store.save("../secret.txt", "bad")
        );

        try (var files = Files.list(sandbox)) {
            assertEquals(0L, files.count());
        }
    }
}
```

### 20.1. Why Assert Content After Failure?

If a second write is rejected yet the implementation truncated the existing file before throwing, asserting only the exception would miss the bug. `assertEquals("first", store.read(...))` verifies the real postcondition.

### 20.2. @TempDir Does Not Fake the Filesystem

`@TempDir` creates a directory on the real OS/filesystem; `FileAlreadyExistsException`, file handles, and byte encodings are exercised for real. Still, passing on Linux does not prove identical file-locking or case-sensitivity behavior on Windows.

## 21. Safe Overwrites, Atomic Moves, and Durability

If the contract requires **updating an existing report**, you can write to a temp file in the same directory and rename it:

```java
Path temporary = Files.createTempFile(
        directory, ".report-", ".tmp");

try {
    Files.writeString(
            temporary,
            newContent,
            StandardCharsets.UTF_8
    );

    Files.move(
            temporary,
            target,
            java.nio.file.StandardCopyOption.ATOMIC_MOVE,
            java.nio.file.StandardCopyOption.REPLACE_EXISTING
    );

} finally {
    Files.deleteIfExists(temporary);
}
```

This is an **illustrative snippet**: `directory`, `newContent`, and `target` must be declared. `ATOMIC_MOVE` is not guaranteed on all filesystems and may throw `AtomicMoveNotSupportedException`. When falling back to a non-atomic move, document clearly that atomicity guarantees have changed.

### 21.1. Tests Needed

- Destination file is not left half-written if writing the temporary file fails.
- Destination file is replaced properly on success.
- Temporary file is cleaned up on failure.
- Code handles unsupported atomic moves per the chosen policy.

**Atomic replacement does not guarantee data has been durably flushed to physical storage.** If business requirements demand crash durability, evaluate `FileChannel.force`, filesystem guarantees, and OS contracts.

## 22. Filesystem Differences Between CI and Production

| Aspect | What to Test |
|---|---|
| Linux vs Windows | Open file handles, rename/delete semantics |
| Case-sensitive vs insensitive | Uppercase/lowercase filenames |
| Unicode normalization | Accented filenames and text |
| Permissions | Real non-root user permissions; root can bypass expected failures |
| Symlinks | Paths escaping a directory even after normalization |
| Atomic move | Whether the target filesystem supports it |
| File locks | Verifiable reliably only on an OS with matching semantics |
| Disk full | Requires fault injection or a controlled sandbox; never fill CI disks |

Never implement a "disk full" test by writing unbounded data to the source volume or shared volume; that endangers the entire pipeline.

## 23. HTTP + DB + File in One Workflow

```mermaid
flowchart LR
    A["HTTP request"] --> B["Validate"]
    B --> C["JDBC transaction"]
    C --> D["DB commit"]
    D --> E["Write report file"]
    E --> F["HTTP result"]
```

The hardest problem here is **partial failure**.

- A JDBC transaction only governs SQL statements inside that transaction.
- `Files.writeString` touches the filesystem outside the JDBC transaction.
- If the DB commits and then file writing fails, the DB does not automatically roll back.
- If a file was created and then the DB rolls back, the file does not vanish automatically.

### 23.1. Choose the Contract Before Writing Tests

A system may:

1. Return an error and roll back before committing (if all changes remain inside the transaction).
2. Persist a `PENDING_EXPORT` state and let a worker write the file after commit.
3. Write an outbox record in the same DB transaction and retry file writing idempotently.
4. Apply compensation for reversible workflows.

No single answer fits every domain. Tests must assert the **final state defined by the chosen contract**, never assuming files and databases share a distributed transaction.

## 24. Testing Async Workflows and Eventual Consistency

If report export runs in the background, asserting `Files.exists` immediately after HTTP 202 can fail before the worker finishes. Instead of a fixed `Thread.sleep(3000)`, **wait for the condition up to a deadline**:

```java
long deadline = System.nanoTime()
        + java.time.Duration.ofSeconds(5).toNanos();

boolean completed = false;

while (System.nanoTime() < deadline) {
    if (Files.exists(expectedReport)) {
        completed = true;
        break;
    }

    Thread.sleep(20);
}

org.junit.jupiter.api.Assertions.assertTrue(
        completed,
        "Report was not created before deadline"
);
```

This is an **illustrative snippet**; `expectedReport` is a `Path` created by the test. Polling must be bounded, handle interruption, and avoid treating an incomplete file as success.

Within the same process, coordinate via `CountDownLatch`/`CompletableFuture` instead of polling files. Across processes, observe real HTTP/DB/file conditions.

## 25. Fault Injection by Boundary

| Boundary | Fault to Induce | Controlled Mechanism |
|---|---|---|
| HTTP | 404, 429, 503 | Test server handler |
| HTTP | Invalid schema/charset body | Response fixture |
| HTTP | Timeout, broken connection | Coordinated server + deadline |
| DB | Duplicate primary key, CHECK violation | Test database |
| DB | Rollback after an update | Transaction integration test |
| DB | Deadlock or lock wait | Real DBMS in dedicated suite |
| File | Existing filename | `CREATE_NEW` inside `@TempDir` |
| File | Invalid path | Input validation |
| File | Permission denied | Sandbox with configured permissions |
| Workflow | File write failure after DB commit | Stub/fault injector at filesystem boundary + verify business state |

Never call a test "failure injection" if it merely mocks an exception and ignores all postconditions. Verify **what committed, what rolled back, and what state must be restored**.

## 26. Determinism: Common Sources of Flaky Tests

Typical bugs:

- Fixed port 8080 occupied by another service.
- Shared database named `test` across multiple CI workers.
- Tests depending on test-method execution order.
- Unclosed server/file handles.
- Using `Thread.sleep` as primary synchronization.
- Comparing SQL rows without `ORDER BY`.
- Comparing JSON by key order when the contract does not require it.
- Using `Instant.now()` and default timezones for exact assertions.
- Assuming thread A always finishes before thread B.
- Hardcoding paths like `C:\temp` or `/tmp`.

### 26.1. Inject Clock Instead of Guessing Time

```java
import java.time.Clock;
import java.time.Instant;

final class ExpiryPolicy {
    private final Clock clock;

    ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean expired(Instant deadline) {
        return !Instant.now(clock).isBefore(deadline);
    }
}
```

Tests can pass `Clock.fixed(...)` for expiration data without depending on when CI runs.

## 27. Test Lifecycle and Cleanup

Resource ownership must be explicit:

| Resource | Created | Cleaned Up |
|---|---|---|
| HTTP server | `@BeforeEach` or test fixture | `@AfterEach`, stop server |
| HTTP client | Test/app owner | `close()` when requests are done |
| JDBC connection | Per operation/transaction | `try-with-resources` |
| H2 anchor connection | `@BeforeEach` | `@AfterEach` |
| Temp directory | JUnit `@TempDir` | JUnit extension lifecycle |
| `Files.list` stream | Inside test | `try-with-resources` |
| Executor | Test owner | Shutdown and await per contract |
| DB container | Test suite/CI fixture | Teardown after suite |

Never automatically shut down a pool or `DataSource` **injected from outside** when a single method ends, unless that component genuinely owns it.

## 28. Running the Test Suite in CI

Run the full suite:

```bash
mvn test
```

Run a single class:

```bash
mvn -Dtest=HttpIntegrationTest test
mvn -Dtest=DatabaseIntegrationTest test
mvn -Dtest=FilesystemIntegrationTest test
```

Surefire usually writes reports under `target/surefire-reports/`.

Verify as well:

- Running a single class in isolation.
- Running every class multiple times.
- Running in CI with JDK 27 and real OS/container configuration.
- Zero port/database/file collisions under parallel execution.
- Actionable assertions and stack traces on test failures.
- No credentials, secrets, or production data in logs.

For slow DB container tests, use Maven Failsafe, profiles, or tags to separate unit, local integration, and real-DBMS integration stages; that is a pipeline choice and does not mean every test needs a container.

## 29. Security and Test Environments

### 29.1. Never Hit Production by Mistake

Test configuration must point to isolated URLs/DBs using least-privilege accounts. Never read a shared CI `DATABASE_URL` pointing at production and run `DROP TABLE` or migrations against it.

### 29.2. Bind HTTP Test Servers to Loopback

For unauthenticated test stubs, bind `127.0.0.1` instead of `0.0.0.0` so test endpoints are not exposed on the network.

### 29.3. Never Disable TLS Verification

HTTPS tests should use proper test certificates/trust stores; never configure "trust all" as a shortcut around SSL errors.

### 29.4. Never Delete Files Outside the Sandbox

Clean up only test-created resources. Never delete all of `java.io.tmpdir` or paths constructed from unvalidated input.

### 29.5. Protect Test Artifacts

Test reports, database dumps, HTTP logs, and output files can contain sensitive data. Enforce access controls, retention limits, and CI cleanup policies.

## 30. Common Misconceptions

| Misconception | Reality |
|---|---|
| Mocking every dependency is an integration test | Never exercises real HTTP/DB/files |
| Using `HttpClient` automatically tests the real provider | Test handler may only be a stub |
| H2 has the same isolation as PostgreSQL | Must test production engine for engine-specific semantics |
| Test rollback rolls back every connection | Fails when code opens new connections or threads |
| Port 8080 is always free | Bind ephemeral port 0 instead |
| `Thread.sleep(500)` guarantees readiness | Only a guess at wait time |
| Asserting no exception is thrown suffices | Must assert responses and postconditions |
| `@TempDir` is a fake filesystem | It is a real filesystem managed by JUnit |
| `CREATE_NEW` overwrites existing files | Fails when the file already exists |
| `Files.move(ATOMIC_MOVE)` works everywhere | May be unsupported on some filesystems |
| File writes roll back with JDBC transactions | Two separate resource managers |
| DB tests must run against production | Never run tests against live production data |
| One passing concurrency test proves zero races | Only proves one observed interleaving |
| HTTP timeout stops server-side processing | Not guaranteed |
| Testing as many external systems as possible is always better | Increases slowness and flakiness if unisolated |
| Passing in the full suite run is enough | Must also pass standalone without order dependencies |

## 31. Integration Test Review Checklist

**HTTP:** request method/path, status/headers/body, UTF-8, timeouts, ephemeral port, lifecycle, stub vs. real provider clarity?

**Database:** SQL via real driver, matching schema/migrations, transactions/rollback, constraints, data isolation, concurrency tests, H2 vs. production differences?

**Filesystem:** `@TempDir`, UTF-8, open options, duplicate/missing files, path traversal, stream cleanup, OS-specific behavior?

**Overall:** repeatable, order-independent, deadlines enforced, no unintended Internet calls, no leaked secrets, failure injection checks postconditions, every resource has an owner?

## 32. Practice Exercises

### Exercise 1. Classifying Test Levels

Given five tests—mocking `HttpClient.send`, using a local `HttpServer`, in-memory H2, a PostgreSQL container, and a staging end-to-end journey—classify each and state the exact boundary it verifies.

### Exercise 2. Testing HTTP Headers

Modify the test server to return 406 if a request lacks `Accept: application/json`. Test that `ItemClient` sends the right header and distinguishes HTTP 406 from network errors.

### Exercise 3. UTF-8 Over HTTP

Have the server return `{"name":"Cà phê Việt"}` in UTF-8; assert the client receives the exact string. If using a JSON parser, compare field values rather than key ordering.

### Exercise 4. HTTP Timeouts

Create a handler waiting on a bounded latch; configure a request timeout and assert the appropriate error. Clean up the server/handler even when the test fails.

### Exercise 5. Database Constraints

Attempt to insert `balance < 0` and a duplicate `id` into H2. Assert `SQLException` and verify invalid data was not persisted.

### Exercise 6. Rollback

Force `transfer` to fail during the credit step; test that the sender's balance remains unchanged after the failure. Explain why asserting only the exception is insufficient.

### Exercise 7. Concurrent Withdrawal

Have two threads withdraw 80 from an initial balance of 100. Only one withdrawal may succeed. Explain why `UPDATE ... WHERE balance >= ?` is safer than an unprotected `SELECT` followed by `UPDATE balance=?`.

### Exercise 8. Real PostgreSQL

Spin up a PostgreSQL database/container, run production migrations, and test `SELECT FOR UPDATE` plus serialization/deadlock SQLStates. List assumptions that H2 could not verify.

### Exercise 9. Testing UTF-8 Files

Using `@TempDir`, save `Xin chào\n`, read back both bytes and text, and assert exact contents and expected length.

### Exercise 10. Duplicate Files and Path Traversal

Test `CREATE_NEW` on an existing filename, `../other.txt`, and names containing path separators. Explain why regex validation has limits against symlinks and races.

### Exercise 11. Eventual Consistency

A background job writes a report; write a test using a latch or bounded polling instead of a fixed sleep. Assert the final state and handle timeouts cleanly.

### Exercise 12. HTTP + DB + File Workflow

Design a test for an HTTP request that creates a DB record and a report file. Trigger a file-write failure after DB commit, define the expected state (pending job/compensation/retry), and assert the endpoint does not report "completed" while the report file is missing.

## 33. Summary

**Integration tests** prove that Java components communicate properly across real boundaries, rather than only proving a method works when all dependencies are mocked.

- For **HTTP**, use a real `HttpClient` with an ephemeral-port loopback server or a real provider depending on the goal. Assert status, body, charset, and errors while recognizing stub limitations.
- For **databases**, use real JDBC against an isolated test database to verify SQL, constraints, and transactions. H2 fits basic tests; PostgreSQL/MySQL specifics require the real DBMS.
- For **filesystems**, use `Files` with `@TempDir` to test UTF-8 read/write, duplicate handling, path validation, and cleanup without risking external files.

A trustworthy suite must be **self-contained, time-bounded, postcondition-checked, resource-managed, and repeatable in CI**. When integrating multiple systems, clearly define commit/rollback scopes and partial-failure handling. Choosing the right boundary to test matters far more than either mocking everything or spinning up unnecessary external services.

## References

- [Java SE 27 API — HttpClient](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 27 API — HttpRequest](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.html)
- [Java SE 27 API — HttpServer](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 27 API — Connection](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html)
- [Java SE 27 API — PreparedStatement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html)
- [Java SE 27 API — DataSource](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html)
- [Java SE 27 API — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html)
- [Java SE 27 API — Path](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html)
- [JUnit Jupiter 6 — User Guide](https://docs.junit.org/6.0.0/user-guide/)
- [JUnit 6 API — TempDir](https://docs.junit.org/6.0.0/api/org.junit.jupiter.api/org/junit/jupiter/api/io/TempDir.html)
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [H2 Database](https://h2database.com/html/main.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
