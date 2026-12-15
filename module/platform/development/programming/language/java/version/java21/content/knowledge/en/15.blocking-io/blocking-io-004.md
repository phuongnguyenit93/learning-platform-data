# Integrating JDBC and verifying driver compatibility

JDBC is the standard database access API in Java. Operations such as opening a connection, sending SQL statements, and waiting for results are typically blocking: the calling thread waits until the driver receives a response or encounters an error. Java 21 adds virtual threads as a way to organize many blocking tasks more scalably, but using virtual threads does not automatically give the driver, connection pool, or database infinite concurrent capacity.

When introducing JDBC into a Java 21 application, verify three layers simultaneously: whether the driver supports the Java version and DBMS in use; whether the application manages `Connection`, `Statement`, and `ResultSet` lifecycles properly; and whether concurrent load matches connection pool limits as well as database capacity.

## Learning objectives

After this lesson, you will be able to:

- Organize blocking JDBC operations in platform threads or virtual threads.
- Use `DataSource` and try-with-resources to manage JDBC resources.
- Verify the loaded driver and identify the driver version, JDBC API level, and database runtime.
- Evaluate driver compatibility with Java 21 based on vendor documentation and practical testing.
- Understand the relationship between virtual threads, connection pools, and database connection limits.
- Detect and diagnose pinning when virtual threads perform blocking I/O.
- Design integration tests covering queries, transactions, timeouts, TLS, and concurrent load.

## 1. JDBC is blocking I/O

JDBC provides a synchronous API. When calling `executeQuery()`, `executeUpdate()`, or `DataSource.getConnection()`, the calling code normally waits for the result before proceeding. Wait time can come from:

- TCP connection establishment and TLS handshake.
- Database authentication.
- Waiting for the database to plan and execute SQL.
- Transmitting result data over the network.
- Waiting for the connection pool to provide an idle connection.

Synchronous query example:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "select id, display_name from customer where id = ?")) {

    statement.setLong(1, customerId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return resultSet.getString("display_name");
        }
        return null;
    }
}
```

The thread executing this snippet waits while the driver performs I/O. This is normal JDBC behavior; virtual threads do not turn JDBC into a reactive or non-blocking API. The benefit is that the runtime can suspend the virtual thread during supported blocking operations and use the carrier thread to run other work.

## 2. Choosing DataSource and managing JDBC resources

In real-world applications, obtain a `DataSource` from configuration or dependency injection rather than creating connections ad hoc in individual methods. `DataSource` separates connection configuration from query logic and can be backed by a connection pool.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static String findCustomerName(DataSource dataSource, long customerId)
        throws SQLException {
    String sql = "select display_name from customer where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setLong(1, customerId);

        try (ResultSet resultSet = statement.executeQuery()) {
            return resultSet.next()
                ? resultSet.getString("display_name")
                : null;
        }
    }
}
```

Try-with-resources closes `ResultSet`, `PreparedStatement`, and `Connection` when the block exits, even if an exception occurs. With a connection pool, `Connection.close()` usually returns the connection to the pool for reuse; it does not necessarily close the underlying physical socket immediately.

Key principles to follow:

- Close `ResultSet`, `Statement`, and `Connection` properly within their lifecycle.
- Use `PreparedStatement` and bind parameters instead of concatenating user input into SQL strings.
- Do not hold connections while performing work unrelated to the database.
- Do not share the same `Connection`, `Statement`, or `ResultSet` across multiple concurrent tasks unless the specific driver and API contract permit it; the standard design is for each task to borrow its own connection.
- Define clear transaction boundaries and always roll back failed transactions before returning the connection to the pool.

## 3. Using JDBC with virtual threads in Java 21

Virtual threads are well suited for many I/O-waiting tasks. You can run each database request on a virtual thread:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() ->
        findCustomerName(dataSource, 1001L));

    String customerName = future.get();
    System.out.println(customerName);
}
```

`newVirtualThreadPerTaskExecutor()` creates one virtual thread per submitted task. If the JDBC driver performs socket I/O in a way that allows the runtime to unmount virtual threads, carrier threads are released while tasks wait on I/O. This enables handling many concurrent waiting tasks without keeping a dedicated platform thread for each task.

Example sending multiple independent queries:

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<String>> results = new ArrayList<>();

    for (long id : customerIds) {
        results.add(executor.submit(
            () -> findCustomerName(dataSource, id)));
    }

    for (Future<String> result : results) {
        System.out.println(result.get());
    }
}
```

Each task gets its own connection via `DataSource`. Do not share a single connection across virtual threads. Also, this example does not imply submitting an unbounded number of queries; concurrency limits must be designed around connection pool and database capacity.

### 3.1. Virtual threads do not increase database connection counts

Virtual threads reduce thread overhead when many tasks wait on I/O, but each query still requires resources on the database side. Connection pools have a limit on concurrent connections; databases also have limits on sessions, workers, CPU, memory, and I/O.

For example, if an executor spawns thousands of virtual threads while the pool only has 30 connections, most tasks will wait to acquire a connection. This is not necessarily an error, but you must monitor pool wait times, query durations, and work queues.

Do not create a small pool of virtual threads just to reuse them. Instead, use virtual-thread-per-task and constrain truly scarce resources, such as connections or concurrent queries.

A `Semaphore` can limit how many tasks enter the database access section if explicit backpressure is needed:

```java
Semaphore databasePermits = new Semaphore(20);

static String findWithLimit(
        DataSource dataSource,
        Semaphore permits,
        long customerId) throws SQLException, InterruptedException {

    permits.acquire();
    try {
        return findCustomerName(dataSource, customerId);
    } finally {
        permits.release();
    }
}
```

Set limits based on measured capacity and pool configuration. Avoid stacking multiple semaphore and pool layers with unaligned limits, as they can increase wait times and complicate diagnostics. If the pool already provides suitable queuing and limits, that mechanism itself can serve as the throttling point.

## 4. Transactions and connection lifecycles

A transaction must use the same connection for all statements belonging to that transaction. Do not split transaction steps across independent virtual threads if they must share the same transaction context.

```java
static void transfer(
        DataSource dataSource,
        long fromId,
        long toId,
        BigDecimal amount) throws SQLException {

    String debitSql = "update account set balance = balance - ? where id = ?";
    String creditSql = "update account set balance = balance + ? where id = ?";

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement debit = connection.prepareStatement(debitSql);
                 PreparedStatement credit = connection.prepareStatement(creditSql)) {

                debit.setBigDecimal(1, amount);
                debit.setLong(2, fromId);
                debit.executeUpdate();

                credit.setBigDecimal(1, amount);
                credit.setLong(2, toId);
                credit.executeUpdate();
            }

            connection.commit();
        } catch (SQLException | RuntimeException error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        }
    }
}
```

In production applications, verify updated row counts, handle business errors, and adhere to database transaction policies. This example simply illustrates that a single transaction uses one connection throughout; it is not one transaction per statement or per virtual thread.

If using a connection pool, verify that the pool resets connection state upon return, including auto-commit, isolation level, schema, read-only mode, and session properties that the application might alter.

## 5. Verifying driver compatibility with Java 21

No single check proves full driver compatibility. Combine vendor documentation, actual dependencies, runtime information, and integration testing in an environment close to production.

### 5.1. Checking the vendor support matrix

Before upgrading the JDK to Java 21 or changing drivers, verify the following in the vendor's official documentation and release notes:

- Does the driver version support Java 21 or JDK 21 according to the vendor's support matrix?
- Does the driver support the database server version and protocol currently operated?
- Is the driver compatible with the TLS, authentication mechanisms, certificates, and encryption policies in use?
- Does the driver version include fixes for socket I/O, timeouts, cancellation, transactions, or connection leaks?
- Does the driver depend on additional native libraries, modules, or runtime components?
- Do the connection pool and data-access framework versions support that JDK together with the driver?

Do not infer Java 21 support merely because the JAR loads or the application compiles successfully. Compilation only verifies a portion of the API at compile time; failures may surface only when the driver initializes, negotiates connections, or executes real queries.

Do not pick a driver version solely by highest version number. Choose a vendor-supported release matching your database server and tested in your application's environment.

### 5.2. Declaring dependencies explicitly

Declare the driver directly in the build file and manage versions in a controlled manner. Maven example with an illustrative version property:

```xml
<properties>
    <database.driver.version>REPLACE_WITH_SUPPORTED_VERSION</database.driver.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.vendor</groupId>
        <artifactId>database-jdbc-driver</artifactId>
        <version>${database.driver.version}</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Replace the illustrative artifact coordinates and version with official details for your chosen driver. With Gradle, declare the driver in `runtimeOnly` if your source code depends only on the JDBC API:

```groovy
dependencies {
    runtimeOnly("com.vendor:database-jdbc-driver:SUPPORTED_VERSION")
}
```

Do not leave dependency versions unpinned or drop in JARs arbitrarily from uncontrolled sources. In CI, inspect the dependency tree to catch duplicate driver versions, transitive dependencies pulling in older releases, or multiple drivers for the same database.

### 5.3. Inspecting the driver used at runtime

Once a `Connection` is obtained, use `DatabaseMetaData` to retrieve driver and database information:

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData metadata = connection.getMetaData();

    System.out.println("Driver: " + metadata.getDriverName());
    System.out.println("Driver version: " + metadata.getDriverVersion());
    System.out.println("JDBC level: "
        + metadata.getJDBCMajorVersion() + "."
        + metadata.getJDBCMinorVersion());
    System.out.println("Database: " + metadata.getDatabaseProductName());
    System.out.println("Database version: " + metadata.getDatabaseProductVersion());
}
```

This information confirms which driver and database the runtime is actually connecting with. The JDBC level reported by metadata describes the JDBC specification level supported by the driver; it does not by itself prove full driver compatibility with every JDK 21 characteristic.

You can also log the running runtime version:

```java
System.out.println("Java runtime: " + Runtime.version());
System.out.println("Java vendor: " + System.getProperty("java.vendor"));
```

Never log connection URLs containing passwords, access tokens, credentials, or sensitive data when collecting diagnostics.

### 5.4. JDBC driver discovery

Modern JDBC drivers typically register via the service provider mechanism and are automatically discovered by the JDBC driver manager when the driver JAR is present on the appropriate runtime classpath or module path. For applications using a `DataSource` provided by a framework or pool, configure the `DataSource` implementation according to vendor instructions.

There is no need to add `Class.forName("...")` calls to every application solely to load a JDBC driver. Use explicit loading only if a specific driver or deployment environment requires it and vendor documentation instructs doing so.

## 6. Integration testing drivers on Java 21

Compatibility testing must connect to the actual database server type and driver used in deployment. JDBC mocks are useful for testing logic in some layers, but cannot replace testing the real driver for protocol behavior, TLS, timeouts, and transactions.

An integration test suite should include:

| Test category | What to verify |
|---|---|
| Basic connectivity | Open connection, authenticate, read metadata, and close connection |
| Queries | Prepared statements, data types, nulls, Unicode, and large result sets |
| Writes | Insert/update/delete, generated keys, and batching if used by the application |
| Transactions | Commit, rollback, isolation levels, and mid-transaction failures |
| Timeouts | Connection timeout, query timeout, and driver-specific socket/network timeouts |
| Cancellation | Cancel task while a query is running and verify the connection remains usable |
| TLS and authentication | Certificates, hostname verification, truststore, and production auth mechanisms |
| Connection pool | Borrow/return connections, validation, leak detection, and recovery after network errors |
| Concurrency | Multiple concurrent queries, pool limits, and behavior when the pool is exhausted |
| Virtual threads | Blocking I/O, cancellation, thread pinning, and realistic load |

Run tests on the exact JDK 21 build that production will use. If production uses a container image or custom runtime image, test on that same environment type to catch differences in modules, CA certificates, native libraries, and system configuration.

### 6.1. Load testing with platform threads vs. virtual threads

To evaluate the benefits of virtual threads, compare equivalent workloads under two configurations:

- Platform threads with a bounded number of workers.
- Virtual thread per task, while bounding concurrent queries to pool/database capacity.

Measure the following metrics:

- Throughput and p95/p99 latency.
- Wait time to acquire a connection from the pool.
- Active connections, waiting connections, and timeout counts.
- CPU, heap, allocations, and thread counts.
- Queries timed out, retried, or failed.
- Virtual thread pinning events during blocking.

If increasing virtual threads only lengthens the connection wait queue—raising latency without increasing throughput—the bottleneck lies in the pool or the database. Do not evaluate performance solely by how many threads can be created.

## 7. Diagnosing pinning when JDBC runs on virtual threads

In Java 21, a virtual thread can be pinned to a carrier thread when blocking in certain situations, notably when holding an intrinsic monitor (`synchronized`) or executing a native/foreign call. When pinned, the virtual thread cannot unmount from the carrier normally during that period.

JDBC drivers may use socket I/O, synchronization, or native components depending on implementation. Therefore, do not assume all drivers behave identically on virtual threads. Measure using the actual driver and realistic workload.

### 7.1. Using JDK 21 pinning diagnostics

You can run a Java 21 application with the diagnostic flag:

```bash
java -Djdk.tracePinnedThreads=full -jar application.jar
```

When a virtual thread is pinned while blocking, the runtime can print stack traces to help locate the relevant code. This option is for diagnostics and should not be left enabled permanently in production without evaluating log volume and observability overhead.

Java Flight Recorder also includes the `jdk.VirtualThreadPinned` event. Record a JFR profile during load tests and inspect this event alongside stack traces to determine whether pinning occurs in the driver, connection pool, or application code. Choose event settings and thresholds appropriate for the pinning durations you want to investigate.

### 7.2. How to respond when pinning is detected

1. Determine whether the stack trace points to application code, the connection pool, the driver, or a native library.
2. Check vendor release notes and guidance for a driver or pool version that resolves the issue.
3. If pinning is in application code, reduce monitor hold duration around blocking operations; do not hold `synchronized` while waiting on the database or network.
4. If pinning comes from native calls, engage the vendor regarding virtual thread support or suitable driver options.
5. Re-measure on the exact JDK, driver, and pool configuration after making changes.

Do not mechanically delete `synchronized` just to avoid pinning. Synchronization may be protecting critical invariants. First understand the protected state, then redesign the lock scope or update the problematic library.

## 8. Timeouts, cancellation, and retries

Virtual threads help organize blocking tasks, but do not eliminate the need for timeouts on database operations. Distinguish between:

- **Connection timeout:** maximum time waiting to acquire or establish a connection, depending on pool/driver settings.
- **Query timeout:** execution time limit for a statement via `Statement.setQueryTimeout()`; exact precision and how the driver translates this to a protocol timeout depend on the implementation.
- **Network/socket timeout:** I/O wait limit at the network layer per driver configuration.
- **Request deadline:** overall time budget the application allocates for the entire request, potentially including pool wait, query, processing, and sending the response.

Align layer timeouts with the overall deadline. For example, a query timeout longer than the request deadline will not help the request finish on time. Test how the driver reacts when timeouts occur: is the statement canceled, is the connection safely returned to the pool, and does the transaction need to be rolled back?

Not every `Future.cancel(true)` call guarantees the database server stops the query immediately. Effectiveness depends on the executor, driver, protocol, and server. Test cancellation against the real driver and inspect connection state afterward.

Retries are appropriate only for transient errors and operations with safe retry semantics. Do not automatically retry a write transaction if it is unclear whether the server already committed; if commit outcome is ambiguous, design idempotency keys or a business-state verification mechanism.

## 9. Checklist for deploying JDBC on Java 21

Before rolling out a new driver version or virtual threads to production, confirm:

- The driver version is vendor-supported on JDK 21 and the database server in use.
- Dependencies are pinned and only the single expected driver version exists at runtime.
- The actual driver loads properly; `DatabaseMetaData` returns expected information.
- `DataSource` and the connection pool have appropriate limits, timeouts, validation, and leak detection configured.
- Every `Connection`, `Statement`, and `ResultSet` is closed cleanly within its lifecycle.
- Transactions use a single connection consistently and roll back on failure.
- Connections or statements are not shared across concurrent tasks.
- Concurrent load is bounded to pool and database capacity.
- Tests cover queries, updates, transactions, timeouts, cancellation, TLS, and recovery after network failures.
- If using virtual threads, pinning has been checked and throughput/latency measured on the actual driver.
- Logs do not contain credentials or sensitive data.

## 10. Design principles

- Treat JDBC as a blocking API; virtual threads help manage many I/O-waiting tasks without changing the nature of the API.
- Use a `DataSource` and connection pool supported by the vendor on the target JDK.
- Select drivers based on official support matrices, release notes, and integration tests.
- Use `try-with-resources` to close JDBC resources and define clear transaction boundaries.
- Each concurrent task should have its own connection; do not share connections across multiple concurrently operating threads.
- Bound concurrent queries to database capacity, even when using virtual threads.
- Monitor pool wait time, query latency, timeouts, and pinning rather than monitoring thread counts alone.
- Treat `DatabaseMetaData` as runtime identification evidence, not a guarantee of full compatibility.
- Do not rely on `Class.forName()` as a mandatory step in every modern JDBC application; follow the specific driver's guidance.

Integrating JDBC on Java 21 requires combining a supported driver, proper resource management, and appropriate concurrency limits. Virtual threads can make blocking handling more scalable, but only testing with the actual driver, pool, and database will verify whether the application meets operational requirements.

## References

- [Java SE 21 API — JDBC](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/module-summary.html): the `java.sql` module and JDBC APIs.
- [Java SE 21 API — `DataSource`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html): abstraction providing database connections.
- [Java SE 21 API — `DatabaseMetaData`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/DatabaseMetaData.html): driver, JDBC level, and database runtime information.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): blocking behavior, pinning, and virtual thread diagnostics in Java 21.
- [Java SE 21 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): task execution and executor lifecycle management.
