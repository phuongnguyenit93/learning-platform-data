# SQLXML: free(), Transaction Boundaries, and Avoiding Use-After-Free

## Learning Objectives

A `java.sql.SQLXML` object is not an XML-holding `String` you can keep indefinitely in application memory. JDBC may implement SQLXML as **a locator/handle tied to a connection and transaction**, holding resources in the driver or database. A common bug is retrieving SQLXML from a `ResultSet`, closing the connection or calling `free()`, and then attempting to read or bind it in another step.

This lesson focuses on **ownership, end-of-use timing, transaction boundaries, and preventing use-after-free**. After studying it, you will be able to:

- Explain the contract of `SQLXML.free()`: releases resources, disables further use, repeated calls are **no-ops**, and `SQLException` may arise during release.
- Know what remains permitted **after free** and what must be rejected; never treat `free` as `commit` or `Connection.close`.
- Distinguish **application-initiated termination** (`free`) from **transaction/connection-scoped lifetime** managed by the driver.
- Understand that Java SE 26 Javadoc guarantees SQLXML is **valid within the transaction in which it was created**, without promising every driver invalidates it immediately upon `commit/rollback` or permits use past that boundary.
- Sequence `createSQLXML → write → close writer/stream → setSQLXML → execute → free → commit/rollback` properly in a safe business flow, noting driver-dependent details.
- Read SQLXML from `ResultSet.getSQLXML` within ResultSet, statement, connection, and transaction scope; distinguish SQL `NULL` from a freed object.
- Avoid freeing **too early** before the driver consumes data at `PreparedStatement.executeUpdate`, and avoid retaining SQLXML across requests/connection-pool checkouts.
- Use `try/finally` for Java 17–25, or an `AutoCloseable` adapter to get **suppressed exceptions** with try-with-resources.
- Know the **Java 26/JDBC 4.5** change: `SQLXML extends AutoCloseable`; default `close()` calls `free()`, while `javac --release 17` still requires `free` or an adapter.
- Run a **database-free Java 17+ program** with 24 assertion checks covering free, transaction boundaries, premature release, stream lifecycle, closed connections, and an adapter.

**Current scope:** `SQLXML` belongs to `java.sql` and remains supported in Java SE 26. Use only currently applicable knowledge; do not rely on obsolete behavior or assume all drivers behave identically. Transaction simulation is clearly labeled a **test double**, not output from a real DBMS.

## 1. Three Concepts to Separate: Release, Transaction, Connection

A workflow using SQLXML is governed by three **distinct** lifecycles:

| Lifecycle | Managing object | Key event | Meaning |
| --- | --- | --- | --- |
| **SQLXML resource** | `SQLXML` | `free()` (or `close()` on JDK 26+) | Releases resources of the **SQLXML object itself**, rendering it unreadable/unwritable |
| **Database transaction** | `Connection` and DBMS | `commit()` / `rollback()`, autocommit | Commits or reverts SQL changes and ends the transaction per database semantics |
| **Logical JDBC connection** | `Connection`, often pooled | `close()` | Closes the application-owned handle; with a pool, may **return the connection to the pool** rather than physically closing it |

**Not identical:** `xml.free()` **does not** commit, does not roll back, does not delete an XML value already saved in a table, does not close `PreparedStatement`, and does not return `Connection` to the pool.

**Not identical:** `connection.commit()` **does not guarantee** every SQLXML is freed on time, or that reading/writing with the old locator always works after commit. JDBC SQLXML lifetime is tied to the transaction; applications should bound usage within that scope and explicitly free resources in code.

**Not identical:** `connection.close()` is not an excuse to omit `SQLXML.free()` in Java 17+ code. Closing resources per ownership helps prevent leaks even when drivers have supplemental cleanup mechanisms.

### Architectural example

```text
Request / Repository
    |
    +-- Connection logical handle -------------------+
    |                                                |
    |   Transaction T1                               |
    |      |                                         |
    |      +-- SQLXML object X (driver locator)       |
    |      |      |                                  |
    |      |      +-- initialize / bind / execute     |
    |      |      +-- X.free()  <-- done using X     |
    |      |                                         |
    |      +-- commit / rollback  <-- ends T1        |
    |                                                |
    +-- Connection.close() <-- done using handle ----+
```

When designing repository APIs, keep **SQLXML scope narrow**. Do not pass `SQLXML` directly up to controllers or hand its reference to a job running after the transaction has ended.

## 2. `SQLXML.free()`: Exact Contract

Current Java SE signature:

```java
void free() throws SQLException;
```

Official Java SE 26 documentation states:

1. `free()` closes and releases the resources held by the SQLXML object.
2. Once freed, SQLXML **can neither be read nor written**.
3. Any method invocation other than `free()` — and `close()` in JDK 26+ — results in `SQLException` if the object has been freed/closed.
4. Calling `free()` multiple times has **no additional effect (no-op)** on subsequent calls.
5. `free()` declares `throws SQLException` if releasing fails; `SQLFeatureNotSupportedException` is also listed in Javadoc for drivers lacking method support.

Meaning:

```java
SQLXML xml = connection.createSQLXML();
try {
    xml.setString("<message>Xin chào</message>");
    // Bind and execute while XML is still valid.
} finally {
    xml.free();
}
```

This is an **integration snippet inside a method**, requiring an open `connection`. Do not call `xml.getString()` after `finally` to inspect content; the object is already freed. Nor may you assume you can call `setString` again to "reuse memory".

### 2.1. Is free() idempotent?

**Yes**. Per the contract, `xml.free(); xml.free();` does not make a freed value valid again and subsequent calls are no-ops. However, **do not intentionally call it repeatedly across layers** just because the contract allows it: that signals unclear ownership.

Design example:

```java
void releaseXml(SQLXML xml) throws SQLException {
    if (xml != null) {
        xml.free();
    }
}
```

This snippet is only appropriate when the caller **truly owns the object** and is responsible for releasing it. Do not have service, repository, and framework layers all calling free on the same object without a clear owner.

### 2.2. free() has no "return value"

`free` returns `void`. Do not write logic inferring from any return status that data was committed or that the server deleted XML from a column. The method concerns **JDBC object resources**, not DML operations.

### 2.3. free() can fail

Example:

```java
try {
    xml.free();
} catch (SQLException releaseFailure) {
    // Record release failure and preserve root cause when appropriate.
}
```

This is a snippet with no main. **Never blindly catch and ignore** every SQLException. If an SQL operation has already failed earlier, avoid letting cleanup errors mask the primary failure; section 7 explains using an adapter and suppressed exceptions.

## 3. What Happens After free?

Per Java SE 26, the following calls are **no longer valid** on a freed `SQLXML`:

| Operation | Expected contract result after free |
| --- | --- |
| `getString()` | `SQLException` |
| `getCharacterStream()` | `SQLException` |
| `getBinaryStream()` | `SQLException` |
| `getSource(DOMSource.class)` | `SQLException` |
| `setString(newXml)` | `SQLException` |
| `setCharacterStream()` | `SQLException` |
| `setBinaryStream()` | `SQLException` |
| `setResult(DOMResult.class)` | `SQLException` |
| Second `free()` | No-op |
| `close()` on **JDK 26+** | No-op if already closed, per `close` contract |

**Do not treat `free` like a collection's `clear()`.** It **invalidates** the object itself rather than clearing text for a new write. To produce different XML content, call `Connection.createSQLXML()` to get a fresh object.

### Wrong and right

**Wrong:**

```java
SQLXML xml = connection.createSQLXML();
xml.setString("<first/>");
xml.free();
xml.setString("<second/>"); // SQLException: use-after-free
```

**Right:**

```java
SQLXML first = connection.createSQLXML();
try {
    first.setString("<first/>");
    // Bind / execute first.
} finally {
    first.free();
}

SQLXML second = connection.createSQLXML();
try {
    second.setString("<second/>");
    // Bind / execute second.
} finally {
    second.free();
}
```

Both are **integration snippets**, requiring a real Connection and statements. They demonstrate **object ownership**, rather than running SQL statements standalone.

### Do not probe "is it freed yet" by calling a getter

`SQLXML` has no standard `isFreed()` or `isClosed()` method in Java 17. Do not do:

```java
try {
    xml.getString(); // Used to guess if object is still alive?
} catch (SQLException ignored) {
    // Assume object was freed?
}
```

This is wrong because `getString()` is a **single-use read API** that can consume the readable state; moreover, `SQLException` has many causes such as SQL errors, malformed XML, or non-readable state **even before free**.

Application code should use **scope/ownership** to avoid use-after-free, not read methods as health checks.

## 4. Single-Read, Single-Write Is Not Equivalent to free

`SQLXML` has two separate state pairs:

- **readable / not readable**
- **writable / not writable**

**Read** methods include `getString`, `getCharacterStream`, `getBinaryStream`, `getSource`. **Write** methods include `setString`, `setCharacterStream`, `setBinaryStream`, `setResult`.

Per Javadoc:

- Calling **one read method** transitions to **not readable**. Implementations may simultaneously transition to not writable.
- Calling **one write method** transitions to **not writable**. Implementations may simultaneously transition to not readable.
- Calling **free/close** transitions both to an **unusable** state.

Distinction table:

| State | Freed yet? | Can read/write? |
| --- | --- | --- |
| Fresh object from `createSQLXML()` | No | No XML content yet; allows **one** initialization method |
| After `setString`/`setCharacterStream` | No | Cannot write again; **reading the same object may be rejected by driver** |
| Unread object from `ResultSet.getSQLXML` | No | Can read via **one** read API |
| After calling one read API | No | Cannot read again; driver may restrict writing |
| After calling `free()` | **Yes** | Cannot read, write, or bind/execute with that object |
| Connection/transaction ended | Indeterminate | **Do not rely** on old object even if not freed; post-boundary behavior depends on driver |

**Two distinct error types:** `SQLException` on a second read does not necessarily prove `free` happened; it may simply be **not readable** state. Do not classify every SQLXML error as "freed too early".

### Do not read back an object just used for writing

```java
SQLXML xml = connection.createSQLXML();
xml.setString("<ok/>");
// Not guaranteed: String copied = xml.getString();
```

Implementations are permitted to mark the object **not readable** as soon as writing begins. If the application needs to validate XML before sending, validate the input `String` with a secure XML parser or test the source object—do not require SQLXML to support read-back.

## 5. Transaction Boundaries: What Javadoc Guarantees and What It Does Not

Java SE 26 Javadoc states SQLXML is often implemented by drivers as a **logical pointer** to XML data, and the object **remains valid for the duration of the transaction in which it was created**. This is the basis for choosing usage scopes.

### 5.1. Minimum guarantee

An `SQLXML` created/fetched in transaction T1 **is expected to be used within that transaction**, unless the application has already called `free/close`. This does not mean "the DB keeps a Java XML object forever". There may be server-side data/locators or driver-optimized representations.

**The contract does not promise the object stays usable across transaction T2.** Therefore portable applications must not hold onto an old SQLXML past `commit`/`rollback` for reading or updating in a subsequent transaction.

### 5.2. Do not claim all drivers immediately invalidate right after commit

Some drivers materialize XML into client-side data, while others hold transaction-bound locators. **There is no universal rule that `commit()` always calls `free()` automatically, or that every `getString()` after `commit` must throw `SQLException`.** To know exact behavior, consult the driver/DBMS documentation and integration tests.

This is a key distinction:

- **After `free()`**: the API contract defines the object as invalid.
- **After a transaction boundary without free**: portable code can no longer rely on the object; outcomes may **vary across implementations**.
- **After `Connection.close()`**: do not use a locator tied to a closed Connection; some materialized objects might behave differently, yet portable code never relies on that.

### 5.3. Commit/rollback boundaries do not replace release

When an application ends a transaction, JDBC/DB may clean up locators or resources. However, **do not treat that as a substitute** for `SQLXML.free()`, because resources may linger until GC or driver cleanup, especially in long transactions.

Place `free()` in an application-owned scope to proactively release resources and reduce accumulation risk.

### 5.4. Auto-commit shortens scope

A JDBC `Connection` commonly starts in **auto-commit=true** mode; a completed statement may commit automatically per contract. Do not keep an `SQLXML` across statements expecting an indefinitely long transaction.

If business logic needs to write SQLXML and other DML operations as one unit, use `setAutoCommit(false)` and explicit `commit`/`rollback`. **Do not enable manual transactions solely to keep SQLXML "alive forever"**; scope, timeouts, and cleanup are still necessary.

### 5.5. Rollback

`rollback` undoes transaction changes per DB semantics. It **does not retroactively invoke `SQLXML.free()` per the Java contract**. After a rollback, do not reuse an old SQLXML object to reissue a write. When retrying business logic, **obtain a valid Connection/transaction and create a new SQLXML**, then bind a new statement as needed.

## 6. Safe Write Order: Do Not Free Before Execute

An XML write flow in JDBC:

```text
Connection open, transaction active
    |
    v
SQLXML xml = connection.createSQLXML()
    |
    v
xml.setString(...) / setCharacterStream() / setResult(...)
    |
    v
Close Writer / OutputStream / complete Result
    |
    v
PreparedStatement ps = connection.prepareStatement(sql)
    |
    v
ps.setSQLXML(1, xml)
    |
    v
ps.executeUpdate() / ps.execute()        <-- driver consumes XML
    |
    v
No longer need xml: xml.free()           <-- release SQLXML
    |
    v
connection.commit() or rollback depending on outcome
    |
    v
Connection.close()                       <-- return logical connection
```

This is the **recommended sequence when the object is not needed after execute**. In complex workflows with ResultSet streaming or driver-specific locators, place release based on when consumption has actually completed.

### 6.1. Why not free right after setSQLXML?

`PreparedStatement.setSQLXML` **assigns the parameter**, yet the driver may actually read the data during `executeUpdate/execute`. Thus:

```java
SQLXML xml = connection.createSQLXML();
xml.setString("<order/>");
ps.setSQLXML(1, xml);
xml.free();       // TOO EARLY if statement has not consumed XML yet
ps.executeUpdate();
```

This is an **anti-pattern** and must not be copied. It can cause SQLException or data errors because the object is already invalid before execute.

Better:

```java
SQLXML xml = connection.createSQLXML();
try {
    xml.setString("<order/>");
    ps.setSQLXML(1, xml);
    ps.executeUpdate();
} finally {
    xml.free();   // Only after execute or after the operation fails
}
```

This is a snippet inside a method requiring `connection`/`ps`; both transaction and statement must live in appropriate scopes.

### 6.2. Close Writer/OutputStream before bind/execute

When using `setCharacterStream` or `setBinaryStream`:

```java
SQLXML xml = connection.createSQLXML();
try {
    try (Writer writer = xml.setCharacterStream()) {
        writer.write("<note>Tiếng Việt</note>");
    } // Writer closed before bind.

    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO documents(payload) VALUES (?)")) {
        ps.setSQLXML(1, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
```

The `PreparedStatement.setSQLXML` Javadoc mentions `SQLException` when the associated `Result`/`Writer`/`OutputStream` has not been closed. The `SQLXML` Javadoc also requires all streams to be closed before `execute`.

**Do not rely on `flush()` as equivalent to `close()`**: many providers finalize XML data only when closing the writer/result, not when partial bytes/characters are flushed from a buffer.

### 6.3. Batch statements and consumption timing

When using `addBatch()`/`executeBatch()`, **do not free SQLXML after each `addBatch` if the batch has not yet executed**. The driver may need the object/stream at batch execution time. Consult the driver contract for batch parameter handling and free only after the batch has actually consumed the data. For multiple records, typically create a **separate SQLXML per record**; do not re-initialize one SQLXML across batch entries.

## 7. Java 17–25: Managing with `free()`, finally, and Suppressed Exceptions

### 7.1. Minimal, Java 17-compatible style

```java
SQLXML xml = connection.createSQLXML();
try {
    xml.setString(document);
    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setSQLXML(1, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
```

The snippet above requires appropriate `connection`, `document`, and `sql`. `Connection`/`PreparedStatement` are `AutoCloseable`, whereas on **Java 17–25** `SQLXML` **does not yet** extend `AutoCloseable`; hence `try (SQLXML xml = ...)` **does not compile** under `--release 17`.

### 7.2. Cleanup errors can mask the primary error

`SQLXML.free()` can throw `SQLException`. If `executeUpdate` already threw an exception and `free` inside `finally` throws as well, the `free` exception can replace the primary cause in standard exception propagation. This makes diagnosing data/transaction failures harder.

Thus critical production code needs a policy preserving both the **primary failure** and **release failure**. One Java 17 solution is an **AutoCloseable adapter** whose `close` simply calls `free`, delegating suppressed-exception handling to try-with-resources. This adapter leaves JDK 17's `SQLXML` interface untouched.

### 7.3. Java 17+ adapter for SQLXML

```java
import java.sql.SQLException;
import java.sql.SQLXML;

public final class SqlXmlLease implements AutoCloseable {
    private final SQLXML value;
    private boolean closed;

    public SqlXmlLease(SQLXML value) {
        this.value = java.util.Objects.requireNonNull(value);
    }

    public SQLXML get() {
        if (closed) throw new IllegalStateException("SQLXML lease closed");
        return value;
    }

    @Override
    public void close() throws SQLException {
        if (!closed) {
            closed = true;
            value.free();
        }
    }
}
```

This is a **standalone class** compilable with `javac --release 17 SqlXmlLease.java`. It is an application helper, **not a JDK API**. Setting `closed=true` before `free` avoids attempting a second release from the same lease if the first throws SQLException, though actual underlying resource state on free failure depends on the driver.

Example:

```java
try (SqlXmlLease lease =
         new SqlXmlLease(connection.createSQLXML());
     PreparedStatement ps = connection.prepareStatement(sql)) {
    SQLXML xml = lease.get();
    xml.setString(document);
    ps.setSQLXML(1, xml);
    ps.executeUpdate();
}
```

**Closing order matters:** in the resource list, `lease` is declared **before** `ps`, so try-with-resources closes **`ps` first, and then `lease` (calling free)**. Thus the statement finishes using it before the XML is freed.

If the body throws SQLException and `lease.close()` also fails, try-with-resources keeps the body exception as primary and adds the cleanup exception to `getSuppressed()`. Using an adapter avoids hard-to-maintain nested `finally` blocks.

### 7.4. Adapter does not replace transactions

The adapter only cleans up SQLXML. You still must decide `commit/rollback`, close Connection, and handle failures at the right application layer. Do not assume try-with-resources automatically commits when the body succeeds.

## 8. Java 26+: SQLXML Is AutoCloseable

**Current change** in Java SE 26/JDBC 4.5: `SQLXML` **extends `AutoCloseable`** and provides:

```java
default void close() throws SQLException;
```

The default implementation of `close()` **calls `free()`**. On an already closed object, a subsequent `close` is a no-op. This is documented in [SQLXML Java SE 26 Javadoc](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html).

| Java target | Can SQLXML be declared directly in try-with-resources? | Cleanup approach |
| --- | --- | --- |
| **17–25** | No | `free()` in finally or `AutoCloseable` adapter |
| **26+** | Yes | `try (SQLXML xml = ...)` auto-calls `close()` → `free()`; `free()` remains valid |

### JDK 26+ snippet (does not run on Java 17)

```java
// Compiles only when targeting Java 26 or higher.
try (SQLXML xml = connection.createSQLXML();
     PreparedStatement ps = connection.prepareStatement(sql)) {
    xml.setString(document);
    ps.setSQLXML(1, xml);
    ps.executeUpdate();
} // ps.close() first; xml.close() -> free() afterward.
```

**Do not copy this snippet into a project compiling with `--release 17`**. When targeting Java 17, `SQLXML` does not yet implement `AutoCloseable`, so the compiler rejects the resource declaration even if a newer JDK is installed. Use the `free` or adapter version instead.

### Why doesn't close automatically save data?

`close` and `free` only release **SQLXML** resources, not replace `executeUpdate` or `Connection.commit`. If you exit try-with-resources **before execute**, data may not be saved; usage and closing of SQLXML must still be ordered properly.

### Do not abuse repeated close()

The new Javadoc defines repeated close as a no-op; in terms of code ownership, **only one layer** should still decide scope. When multiple components hold references to the same SQLXML, they should not race to close the object.

## 9. A Realistic Transaction Example (Requires JDBC Driver and Database)

The following method organizes **transaction + release + statement lifetime**. This is **integration code** and cannot run standalone because `DataSource` and table `xml_documents` must actually exist:

```java
static int insertDocument(DataSource dataSource, String xmlText)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            int rows;
            try (SqlXmlLease lease =
                     new SqlXmlLease(connection.createSQLXML());
                 PreparedStatement ps = connection.prepareStatement(
                         "INSERT INTO xml_documents(payload) VALUES (?)")) {
                SQLXML xml = lease.get();
                xml.setString(xmlText);
                ps.setSQLXML(1, xml);
                rows = ps.executeUpdate();
            } // ps closes; SQLXML freed before commit.
            connection.commit();
            return rows;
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
```

Requires imports `javax.sql.DataSource`, `java.sql.Connection`, `PreparedStatement`, `SQLXML`, `SQLException`, and the `SqlXmlLease` helper from section 7. `xml_documents(payload)` is an example table/column; the SQL type must support XML in the chosen DBMS.

### 9.1. Advantages of this structure

- `Connection` lives only for a single request/transaction.
- Switches to manual transaction via `setAutoCommit(false)`.
- SQLXML exists only within the code-owned scope.
- `setSQLXML` binds only while XML is unfreed.
- `executeUpdate` occurs before the statement and XML are cleaned up.
- `PreparedStatement` closes before SQLXML per the resource list order.
- SQLXML is `free`d before `commit`, while the transaction is still active and the statement no longer needs the value.
- Any rollback exception is added to `failure.getSuppressed()` to preserve the root cause.
- `Connection` closes in the right scope, even on failure.

### 9.2. Support scope and caveats

- `SqlXmlLease` itself supports Java 17+; JDK 26 can use SQLXML directly in try-with-resources.
- SQL XML column syntax differs across DBMSs, and `createSQLXML/setSQLXML` may throw `SQLFeatureNotSupportedException` on unsupported drivers.
- Nested transactions or framework-managed transactions (e.g., container-managed, Spring) **do not necessarily permit the repository to call commit/rollback directly**. If the framework owns the transaction, only write SQLXML within that transaction and leave commit/rollback to the framework.
- The snippet omits retries, isolation-level policies, or XML validation; add them per product requirements.
- If an SQL driver needs to keep a locator past `executeUpdate`, run integration tests and adjust the release boundary per contract; never free before the statement finishes consuming it.

### 9.3. When SQLXML comes from ResultSet

`ResultSet.getSQLXML` supplies XML **already stored in the DB**, unlike a fresh object from `createSQLXML`. Process it before `ResultSet`/`Connection` closes.

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT payload FROM xml_documents WHERE id = ?")) {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            SQLXML value = rs.getSQLXML(1);
            if (value != null) {
                try {
                    String xmlText = value.getString(); // Read once.
                    // Process xmlText here.
                } finally {
                    value.free();
                }
            }
        }
    }
}
```

This is an integration snippet requiring `id`, Connection, JDBC driver, table, and `throws SQLException`. If the SQL column is NULL, `getSQLXML` may return Java `null`; **never call `free()` on null**.

### 9.4. Do not return an SQLXML object out of a repository

**Anti-pattern:**

```java
SQLXML getDocument(DataSource source, long id) throws SQLException {
    try (Connection conn = source.getConnection()) {
        // Returning SQLXML from ResultSet then closing Connection here.
        // Caller may encounter an expired locator.
        throw new UnsupportedOperationException("Illustrative anti-pattern");
    }
}
```

This snippet is an **intentional anti-pattern sketch**, not a method for applications. The right direction is: **materialize** bounded text/data right inside the scope, or return a streaming API that owns both Connection/ResultSet with a very clear lifecycle. Never leak a raw SQLXML locator outside the transaction.

## 10. Runnable Java 17+ Example: free, Transactions, and Use-After-Free

To practice **writing test assertions** without installing a database, the example below uses `java.lang.reflect.Proxy` to simulate a `Connection` and `PreparedStatement`, while implementing `MemoryXml` against the `SQLXML` interface.

The fixture **intentionally simulates** a database driver with **transaction-bound locators**: after `commit` or `rollback`, an SQLXML created in the prior transaction is rejected. This is a **mock policy**, not a mandatory rule for every driver. The **free() and use-after-free** logic follows Javadoc; the mock also tests premature release and unclosed writers.

### 10.1. Mock scope

- Supports `Connection.createSQLXML()`, `setAutoCommit(false)`, `commit`, `rollback`, `close`, `prepareStatement`.
- `PreparedStatement.setSQLXML(1, xml)` and `executeUpdate()` simulate driver consumption of XML.
- `MemoryXml` supports `setString/getString`, `setCharacterStream/getCharacterStream`, `setBinaryStream/getBinaryStream`, `free`, along with readable/writable states.
- `getSource/setResult` on the test double intentionally throw `SQLFeatureNotSupportedException` while active; the fixture is **not a complete JDBC driver**. For a real SQLXML-supporting driver, Javadoc requires full implementation of those APIs.
- `XmlLease` is a Java 17 adapter using try-with-resources to call `free`.
- JDBC methods outside the mock scope throw `SQLFeatureNotSupportedException` and **do not actually send data to a DB**.

### 10.2. Structure

```text
sqlxml-free-demo/
└── SqlXmlFreeDemo.java
```

No external JARs, credentials, or database needed. The code is compiled with `javac --release 17` and executed on OpenJDK 24.

### 10.3. Complete `SqlXmlFreeDemo.java` File

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLXML;
import javax.xml.transform.Source;
import javax.xml.transform.Result;

public final class SqlXmlFreeDemo {
    private static final class Session {
        boolean closed;
        boolean autoCommit = true;
        long generation;
        String stored;

        Connection open() {
            return (Connection) Proxy.newProxyInstance(
                SqlXmlFreeDemo.class.getClassLoader(),
                new Class<?>[]{Connection.class}, (proxy, method, args) -> {
                    String name = method.getName();
                    if (name.equals("close")) { closed = true; return null; }
                    if (name.equals("isClosed")) return closed;
                    if (closed) throw new SQLException("Connection closed");
                    return switch (name) {
                        case "setAutoCommit" -> { autoCommit = (Boolean) args[0]; yield null; }
                        case "getAutoCommit" -> autoCommit;
                        case "commit", "rollback" -> {
                            if (autoCommit) throw new SQLException("Not in manual transaction");
                            generation++;
                            yield null;
                        }
                        case "createSQLXML" -> new MemoryXml(this);
                        case "prepareStatement" -> prepare();
                        default -> throw new SQLFeatureNotSupportedException("Mock: " + name);
                    };
                });
        }

        PreparedStatement prepare() {
            final boolean[] closedStatement = {false};
            final MemoryXml[] param = {null};
            return (PreparedStatement) Proxy.newProxyInstance(
                SqlXmlFreeDemo.class.getClassLoader(),
                new Class<?>[]{PreparedStatement.class}, (proxy, method, args) -> {
                    String name = method.getName();
                    if (name.equals("close")) { closedStatement[0] = true; return null; }
                    if (name.equals("isClosed")) return closedStatement[0];
                    if (closed || closedStatement[0]) throw new SQLException("Statement closed");
                    switch (name) {
                        case "setSQLXML":
                            if ((Integer) args[0] != 1 || !(args[1] instanceof MemoryXml xml)) {
                                throw new SQLException("Only mock SQLXML index 1 supported");
                            }
                            xml.ensureActive();
                            if (xml.writerOpen) throw new SQLException("Writer must close before bind");
                            param[0] = xml;
                            return null;
                        case "executeUpdate":
                            if (param[0] == null) throw new SQLException("No XML param");
                            stored = param[0].textForExecute();
                            return 1;
                        default:
                            throw new SQLFeatureNotSupportedException("Mock statement: " + name);
                    }
                });
        }
    }

    private static final class MemoryXml implements SQLXML {
        final Session session;
        final long bornGeneration;
        String text;
        boolean freed;
        boolean writable = true;
        boolean readable;
        boolean writerOpen;
        int releaseCount;

        MemoryXml(Session session) {
            this.session = session;
            this.bornGeneration = session.generation;
        }

        static MemoryXml fromQuery(Session session, String text) {
            MemoryXml xml = new MemoryXml(session);
            xml.writable = false;
            xml.readable = true;
            xml.text = text;
            return xml;
        }

        void ensureActive() throws SQLException {
            if (freed) throw new SQLException("SQLXML already freed");
            if (session.closed) throw new SQLException("Connection closed");
            if (bornGeneration != session.generation) {
                throw new SQLException("Mock locator expired at transaction boundary");
            }
        }

        void startWrite() throws SQLException {
            ensureActive();
            if (!writable) throw new SQLException("Not writable");
            writable = false;
            readable = false;
        }

        String readOnce() throws SQLException {
            ensureActive();
            if (!readable || writerOpen) throw new SQLException("Not readable");
            readable = false;
            return text;
        }

        String textForExecute() throws SQLException {
            ensureActive();
            if (writable || writerOpen || text == null) {
                throw new SQLException("XML data incomplete");
            }
            return text;
        }

        @Override public void free() {
            if (freed) return;
            freed = true;
            text = null;
            writerOpen = false;
            releaseCount++;
        }
        @Override public void setString(String value) throws SQLException {
            startWrite();
            text = value;
        }
        @Override public String getString() throws SQLException {
            return readOnce();
        }
        @Override public Writer setCharacterStream() throws SQLException {
            startWrite();
            writerOpen = true;
            return new StringWriter() {
                private boolean closed;
                @Override public void close() {
                    if (closed) return;
                    text = toString();
                    writerOpen = false;
                    closed = true;
                }
            };
        }
        @Override public Reader getCharacterStream() throws SQLException {
            return new StringReader(readOnce());
        }
        @Override public OutputStream setBinaryStream() throws SQLException {
            startWrite();
            writerOpen = true;
            return new ByteArrayOutputStream() {
                private boolean closed;
                @Override public void close() {
                    if (closed) return;
                    text = new String(toByteArray(), StandardCharsets.UTF_8);
                    writerOpen = false;
                    closed = true;
                }
            };
        }
        @Override public InputStream getBinaryStream() throws SQLException {
            return new ByteArrayInputStream(
                    readOnce().getBytes(StandardCharsets.UTF_8));
        }
        @Override public <T extends Source> T getSource(Class<T> type)
                throws SQLException {
            ensureActive();
            throw new SQLFeatureNotSupportedException("Mock omits getSource");
        }
        @Override public <T extends Result> T setResult(Class<T> type)
                throws SQLException {
            ensureActive();
            throw new SQLFeatureNotSupportedException("Mock omits setResult");
        }
    }

    private static final class XmlLease implements AutoCloseable {
        final SQLXML value;
        boolean closed;
        XmlLease(SQLXML value) { this.value = value; }
        @Override public void close() throws SQLException {
            if (!closed) {
                closed = true;
                value.free();
            }
        }
    }

    @FunctionalInterface
    interface SqlAction { void run() throws SQLException; }

    static boolean rejected(SqlAction action) {
        try { action.run(); return false; }
        catch (SQLException expected) { return true; }
    }
    static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        Session session = new Session();
        Connection connection = session.open();
        MemoryXml afterClose;
        try (connection) {
            connection.setAutoCommit(false);
            check("manualTransaction", !connection.getAutoCommit());
            try (PreparedStatement ps =
                         connection.prepareStatement("INSERT INTO demo(xml) VALUES (?)")) {
                MemoryXml first = (MemoryXml) connection.createSQLXML();
                ps.setSQLXML(1, first);
                check("emptyNotExecutable", rejected(ps::executeUpdate));
                first.setString("<item>Xin chào</item>");
                check("secondWriteRejected",
                        rejected(() -> first.setString("<other/>")));
                check("executeBeforeFree", ps.executeUpdate() == 1
                        && session.stored.equals("<item>Xin chào</item>"));
                first.free();
                first.free();
                check("freeIdempotent", first.releaseCount == 1);
                check("readAfterFreeRejected", rejected(first::getString));
                check("writeAfterFreeRejected",
                        rejected(() -> first.setString("<again/>")));
                check("sourceAfterFreeRejected",
                        rejected(() -> first.getSource(null)));
                check("streamAfterFreeRejected",
                        rejected(first::getCharacterStream));
                check("bindAfterFreeRejected",
                        rejected(() -> ps.setSQLXML(1, first)));

                MemoryXml writerXml = (MemoryXml) connection.createSQLXML();
                Writer writer = writerXml.setCharacterStream();
                writer.write("<stream>Đã đóng</stream>");
                check("bindWhileWriterOpenRejected",
                        rejected(() -> ps.setSQLXML(1, writerXml)));
                writer.close();
                ps.setSQLXML(1, writerXml);
                check("closedWriterExecutes", ps.executeUpdate() == 1
                        && session.stored.equals("<stream>Đã đóng</stream>"));
                writerXml.free();

                MemoryXml tooEarly = (MemoryXml) connection.createSQLXML();
                tooEarly.setString("<x/>");
                ps.setSQLXML(1, tooEarly);
                tooEarly.free();
                check("freeBeforeExecuteRejected", rejected(ps::executeUpdate));

                MemoryXml readOnly = MemoryXml.fromQuery(session, "<db>ok</db>");
                check("firstReadWorks", readOnly.getString().equals("<db>ok</db>"));
                check("secondReadRejected", rejected(readOnly::getString));
                readOnly.free();
            }

            MemoryXml atCommit = (MemoryXml) connection.createSQLXML();
            atCommit.setString("<commit/>");
            connection.commit();
            check("commitExpiryInMock",
                    rejected(() -> atCommit.textForExecute()));
            atCommit.free();
            check("freeAfterCommit", atCommit.releaseCount == 1);

            MemoryXml atRollback = (MemoryXml) connection.createSQLXML();
            atRollback.setString("<rollback/>");
            connection.rollback();
            check("rollbackExpiryInMock",
                    rejected(() -> atRollback.textForExecute()));
            atRollback.free();

            MemoryXml fresh = (MemoryXml) connection.createSQLXML();
            fresh.setString("<new-transaction/>");
            check("freshTransactionCanCreate",
                    fresh.textForExecute().equals("<new-transaction/>"));
            fresh.free();

            MemoryXml leased = (MemoryXml) connection.createSQLXML();
            try (XmlLease lease = new XmlLease(leased)) {
                lease.value.setString("<managed/>");
            }
            check("java17LeaseCallsFree", leased.releaseCount == 1);
            check("leaseObjectNowInvalid", rejected(leased::getString));

            afterClose = (MemoryXml) connection.createSQLXML();
            afterClose.setString("<closed/>");
        }
        check("connectionClosed", connection.isClosed());
        check("connectionCloseInvalidatesMock",
                rejected(afterClose::getString));
        afterClose.free();
        check("createAfterCloseRejected",
                rejected(connection::createSQLXML));
    }
}
```

### 10.4. Compile and Run Commands

In the `sqlxml-free-demo` directory containing `SqlXmlFreeDemo.java`:

```bash
javac --release 17 SqlXmlFreeDemo.java
java SqlXmlFreeDemo
```

Commands like the above work in PowerShell, cmd, Bash, or other terminals if JDK 17+ is on `PATH`. The code uses standard modules `java.base`, `java.sql`, and `java.xml`, needing no JDBC driver installed. Java 17 supports the switch expressions and pattern matching for `instanceof` used in the code.

### 10.5. Exact Stdout Run on OpenJDK 24

```text
manualTransaction=true
emptyNotExecutable=true
secondWriteRejected=true
executeBeforeFree=true
freeIdempotent=true
readAfterFreeRejected=true
writeAfterFreeRejected=true
sourceAfterFreeRejected=true
streamAfterFreeRejected=true
bindAfterFreeRejected=true
bindWhileWriterOpenRejected=true
closedWriterExecutes=true
freeBeforeExecuteRejected=true
firstReadWorks=true
secondReadRejected=true
commitExpiryInMock=true
freeAfterCommit=true
rollbackExpiryInMock=true
freshTransactionCanCreate=true
java17LeaseCallsFree=true
leaseObjectNowInvalid=true
connectionClosed=true
connectionCloseInvalidatesMock=true
createAfterCloseRejected=true
```

**24/24 assertions PASS**. Method `check` throws `AssertionError` if the condition is false; `=true` lines are **not** printed unconditionally. The code compiled with `javac --release 17` and ran on Windows OpenJDK 24. Temporary test files were cleaned up.

### 10.6. Reading Each Test Group

| Group | Assertions | What it proves |
| --- | --- | --- |
| Manual transaction | `manualTransaction` | Mock connection switched to manual transaction |
| Uninitialized | `emptyNotExecutable` | Cannot execute an XML without content yet |
| Single write | `secondWriteRejected` | Cannot re-initialize XML via write API |
| Execute then free | `executeBeforeFree` | Object remains valid when mock statement consumes it; mock data recorded |
| Idempotent free | `freeIdempotent` | Calling free twice only releases once |
| No use-after-free | `readAfterFreeRejected`, `writeAfterFreeRejected`, `sourceAfterFreeRejected`, `streamAfterFreeRejected` | All read/write methods after free are rejected |
| No binding invalid object | `bindAfterFreeRejected`, `freeBeforeExecuteRejected` | Rejected when binding after free or executing after premature free |
| Writer completion | `bindWhileWriterOpenRejected`, `closedWriterExecutes` | Close Writer before driver consumes XML |
| Read-once | `firstReadWorks`, `secondReadRejected` | Object read from query allows only one read API |
| Transaction-bound mock locator | `commitExpiryInMock`, `rollbackExpiryInMock` | **Mock-specific** invalidation; does not claim every driver behaves like this |
| Cleanup after boundary | `freeAfterCommit` | Mock permits release after commit; do not turn into a promise for every driver |
| Fresh transaction | `freshTransactionCanCreate` | Create new object in new scope |
| Java 17 adapter | `java17LeaseCallsFree`, `leaseObjectNowInvalid` | `XmlLease.close()` calls free and object cannot be reused |
| Closing Connection | `connectionClosed`, `connectionCloseInvalidatesMock`, `createAfterCloseRejected` | Mock connection rejects operations after close |

**Important:** `commitExpiryInMock=true` **does not** mean the Java spec requires every SQLXML to throw SQLException after commit. The fixture intentionally chooses a strict transaction-bound policy to teach **not relying on locators past scope**. Similarly, `MemoryXml.fromQuery` is simulated data for read-once, **not a real `ResultSet`**. Do not use the mock instead of database integration tests.

## 11. Connection Pools, Request Scope, and Async Processing

### 11.1. Pool returns a logical handle

When using HikariCP, an application server, or another pool, `dataSource.getConnection()` usually issues a **logical Connection**. Calling `close` on the handle returns it to the pool per pool contract rather than necessarily closing the physical socket.

An `SQLXML` created from that handle may represent XML managed by the underlying driver/session. If you store SQLXML in a singleton or return it out of a service, another request might **re-borrow the physical connection** while old code still holds a locator.

This causes:

- Use-after-free when another component has called `free`.
- Using a locator after the transaction/request has ended.
- Driver state errors or inconsistent `SQLException`s across environments.
- Memory/resource leaks from not freeing on time.
- Ambiguity over who owns `SQLXML` or who needs to close it.

### 11.2. Do not return SQLXML directly from async APIs

Do not pass `SQLXML` into queues, `CompletableFuture`, callbacks, or Reactor publishers for processing after the connection scope ends, unless you design a streaming API that **safely retains full resource ownership**. Instead:

- For small XML, read once inside the transaction and return a materialized `String`/DTO or node tree.
- For large XML, stream while holding Connection/ResultSet with backpressure, timeouts, cancellation, and cleanup.
- If offline processing is desired, persist the XML/document into storage with a lifetime independent of the JDBC locator, and pass only a valid reference.

**Do not assume** an XML object can be used concurrently by multiple threads. `SQLXML` does not promise universal thread safety; the owner should use it within one sequential workflow or per driver contract.

## 12. SQLXML.free vs. Closing Writer/Stream/ResultSet/Statement

Resource operations often confused:

| Resource | How to clean up? | Role |
| --- | --- | --- |
| `Writer` from `SQLXML.setCharacterStream()` | `writer.close()` (try-with-resources) | Completes **XML data being written** |
| `OutputStream` from `setBinaryStream()` | `out.close()` | Completes bytes/XML encoding before bind/execute |
| `Reader` from `getCharacterStream()` | `reader.close()` | Ends reading and returns stream resources |
| `InputStream` from `getBinaryStream()` | `in.close()` | Ends reading binary stream |
| `SQLXML` | `free()` (or `close()` on JDK26+) | Releases **SQLXML object/locator** |
| `PreparedStatement` | `ps.close()` | Releases JDBC statement |
| `ResultSet` | `rs.close()` | Releases JDBC cursor/result |
| `Connection` | `connection.close()` | Ends logical JDBC connection handle |
| Transaction | `commit` / `rollback` | Commits/reverts SQL changes |

**Closing Writer is not the same as freeing SQLXML**, and **freeing SQLXML is not the same as closing Writer before execute**. Each has its own end-of-use point.

### FAQ: when using only setString, is there any stream to close?

No. `setString` does not return a Writer/OutputStream to the caller; when using `setString`, you simply ensure SQLXML is not freed too early and release the object once done. Still, XML may be rejected by the DB/driver for invalid format or schema at set/execute time.

## 13. SQLException, SQLFeatureNotSupportedException, and Cleanup Policy

### 13.1. `SQLException` after free is a contract violation

A `getString` or `setString` after free can throw `SQLException` because the object is no longer valid. Review the **resource lifecycle order** rather than retrying the same instance with the same method.

If you want to retry the operation, create a **new SQLXML** in a valid transaction and repeat the workflow. Never use a freed object.

### 13.2. `SQLException` at commit is not equivalent to free failure

`Connection.commit()` can fail due to network/DB; `free()` can fail during resource release. These are two different error classes requiring different logging/rollback policies. In particular, if commit fails, DB state may be uncertain; do not blindly retry INSERT and create duplicate data.

### 13.3. `SQLFeatureNotSupportedException`

Javadoc allows methods unsupported by a driver to throw `SQLFeatureNotSupportedException`. That does not mean `SQLXML` was removed from Java. It may be a **driver/DB/schema limitation**, requiring capability checks and selecting a business-approved solution (such as storing XML text in CLOB if the DB lacks an XML type).

### 13.4. Do not erase traces of the primary error

If `executeUpdate` fails and release fails too, record both the **primary exception** and **suppressed exception**. Try-with-resources with an adapter handles this automatically for `XmlLease.close`. In transaction code, when rollback fails inside `catch`, add the rollback error as suppressed and still rethrow the primary cause.

## 14. XML Correctness and Security: Related Scope

`SQLXML.free()` **does not** prove input XML is well-structured, does not parse XML, and does not eliminate XXE/DTD risks. If XML data comes from untrusted sources:

- Limit length, nesting, and payload size before processing.
- Use `PreparedStatement.setSQLXML` to bind rather than concatenating XML directly into SQL literals.
- When parsing XML, configure JAXP/StAX/SAX/DOM to restrict external DTDs, external entities, and resource access per your trust model.
- Escape text/attributes using an XML serializer; do not concatenate unescaped `String`s into markup.
- When transforming XML into internal data, do so within the scope where resources remain valid.
- Avoid logging verbatim sensitive XML just to debug use-after-free or transaction errors.

Malformed XML data may only be rejected when the driver executes SQL, not necessarily immediately at `setString`. Therefore cleanup and rollback paths must handle **late errors as well**.

## 15. Troubleshooting by Symptom

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| `SQLException` right after `xml.free()` on read | Clear use-after-free | Do not read again; materialize before free if needed |
| `SQLException` on second `setString` call | SQLXML is already not writable, not necessarily freed | Create a new SQLXML |
| `SQLException` on second `getString` call | SQLXML is already not readable | Read once; keep app `String`/DTO |
| Error at `ps.setSQLXML` while Writer is open | Stream/Result not closed | Close Writer/OutputStream, complete Result before bind |
| Error at `executeUpdate` after freeing XML | Object released too early | Place free after execute |
| Error appears only after commit | Locator may have exceeded transaction scope | Do not reuse object; create fresh in new transaction |
| Error appears only after rollback | Old locator not portable across rollback | Rebuild XML in new transaction |
| Error after `Connection.close()` | Logical JDBC handle left scope | Do not take SQLXML outside repository scope |
| Memory/resource growth in long transaction | Unfreed/unclosed SQLXML/streams | Narrow scope, try-with-resources, finally |
| `free` itself throws SQLException | Driver error on release | Preserve primary exception and record release failure |
| Java 17 fails to compile `try(SQLXML x=...)` | SQLXML not AutoCloseable yet | Use free or adapter; JDK 26 directly supports it |
| XML stored but byte-for-byte differs from input | DB/driver may canonicalize/re-serialize XML | Evaluate by XML semantics; do not assume identical bytes |
| Driver does not support `createSQLXML` | Feature/schema limitation | Check driver/DB; use another valid storage approach |
| API returns null SQLXML | SQL column is NULL | Check null before getter/free |

## 16. Integration Testing Matrix to Have for a Real Database

| Test | Expectations to verify |
| --- | --- |
| Create SQLXML, write, bind, execute, free | Data actually saved/read properly within the same transaction |
| Free twice | Subsequent call has no extra effect; object not reused |
| Getter/setter after free | SQLException per contract |
| Unclosed write stream | setSQLXML or execute rejects per Javadoc |
| Free before execute | Do not rely on freed object; design prevents this bug |
| SQLXML from ResultSet | Read once, free within ResultSet/Connection scope |
| ResultSet SQL NULL | getSQLXML returns null per driver/JDBC contract |
| Use old locator after commit | **Observe driver behavior only**; app does not rely on it |
| Use old locator after rollback | **Observe driver behavior only**; app does not rely on it |
| Connection pool release/reborrow | No use-after-close, leaks, or cross-request locators |
| SQL error on execute then free | Primary error preserved, release error logged/suppressed |
| Commit/rollback failure | No blind retry; transaction state investigated |
| Unicode XML handling | Diacritics, emoji, XML entities preserved accurately |
| Invalid XML | Error reported, transaction rolled back, resources freed |
| Large XML | Memory/latency/streaming measured; avoid holding full XML if unnecessary |
| Driver upgrade | SQLXML, transaction, and resource-close contracts still hold |

The test suite in section 10 checks the **mock model** and does not replace the matrix above. Integration tests need the real driver version and SQL XML column type used by the product.

## 17. Implementation Checklist

1. **Owner:** Identify which layer owns `SQLXML` and is responsible for calling `free`.
2. **Scope:** Keep `SQLXML` only within the required transaction/connection lifetime.
3. **Read/write once:** Never treat SQLXML as an object for repeated reads/writes.
4. **Do not free before use:** Release only after statements/streams/transformers have finished.
5. **Stream completion:** Close all associated Writers/OutputStreams/Results before bind/execute.
6. **PreparedStatement:** Use `setSQLXML` with placeholders; never concatenate raw XML into SQL.
7. **Transaction:** Maintain an explicit commit/rollback policy; `free` does not replace transactions.
8. **Driver caveat:** Do not assume commit/rollback always calls free or always keeps locators active.
9. **ResultSet SQL NULL:** Check `xml != null` before getters/free.
10. **Java version:** Java 17–25 use free/adapter; JDK 26+ has SQLXML AutoCloseable.
11. **Primary failure:** Preserve exceptions when cleanup/rollback fails.
12. **Pool:** Do not carry SQLXML across different requests/checkouts.
13. **Async:** Do not pass XML locators to background tasks after the JDBC scope closes.
14. **Large XML:** Use streams when needed and process within resource scope.
15. **Security:** Do not confuse cleanup with XML validation/XXE defense.
16. **No reuse:** To send a second XML, create a new SQLXML.
17. **Instrumentation:** Monitor connection/statement/SQLXML resource leaks in tests.
18. **Compatibility:** Test the actual driver and DBMS, not only mocks.
19. **No internal classes:** Never use reflection to extract raw locators and bypass lifecycle.
20. **No unnecessary release loops:** One owner, one scope, one deliberate release.

## 18. Self-Check Questions

**1. Does `SQLXML.free()` delete the XML value from the SQL table?**

No. It releases resources held by the JDBC object. Values already saved in the DB are governed by DBMS DML/transactions.

**2. Can `free()` be called twice?**

Yes. Subsequent calls are no-ops per contract. However, ownership should be clear rather than intentionally freeing across multiple layers.

**3. After free, is `getString()` allowed to return an old cached string?**

No. Per the `SQLXML` contract, methods other than `free/close` after the object is closed must throw `SQLException`.

**4. Can `getString()` be called twice if not freed yet?**

Do not assume so; read APIs have at-most-once semantics and transition state to **not readable**.

**5. After `setString`, can SQLXML always call `getString` before execute?**

No. The driver is allowed to mark the object not readable upon writing.

**6. Does `commit` mean Java automatically calls `SQLXML.free`?**

Never infer that. Transaction boundaries and SQLXML release are two separate responsibilities.

**7. Does SQLXML always throw SQLException right after commit?**

There is no guarantee every driver behaves identically. Portable code **never uses SQLXML past transaction scope**; the mock simulates strict expiration to teach scope boundaries.

**8. Why not free immediately after `PreparedStatement.setSQLXML`?**

Because the driver may need the object when `executeUpdate`/`execute` runs, so freeing early causes use-after-free.

**9. In Java 17, does `try(SQLXML xml=...)` compile?**

No. `SQLXML` only started extending AutoCloseable in JDK 26. Use `free` or an `AutoCloseable` adapter for Java 17.

**10. In Java 26, what does `SQLXML.close()` do?**

Its default implementation calls `free()`. It enables try-with-resources; it does not execute SQL or commit.

**11. Is calling `close` on Writer the same as calling SQLXML.free?**

No. Writer.close finalizes written data. SQLXML.free releases the entire object when no longer needed.

**12. Should a repository return `SQLXML` for a controller to process after Connection closes?**

No. Read/materialize or stream within the scope owning the resource; do not pass locators to other requests.

**13. When a statement fails and free also fails, which exception should take priority?**

Keep the primary SQL operation cause and record the cleanup failure as a suppressed exception when possible. Try-with-resources with an adapter handles this automatically.

**14. What does `ResultSet.getSQLXML` return on an SQL NULL column?**

It may return Java `null`; null-check before `getString`/`free`.

**15. How do `free()` and `rollback()` differ?**

`free` releases SQLXML resources; `rollback` undoes transaction changes per the database contract.

**16. Why does the mock test simulate expiration after commit without claiming it as a universal rule?**

Because Javadoc only guarantees lifetime within the transaction; how drivers represent locators or materialized data varies. The mock chooses the strict case to teach not relying on out-of-scope resources.

**17. If you need to read XML multiple times, what should you do?**

Read SQLXML **once** and materialize a `String`/DOM or application-owned data if memory allows; or design streaming/queries with explicit lifecycles.

**18. If SQLXML.create is unsupported on a driver, will free fix it?**

No. `SQLFeatureNotSupportedException` from `createSQLXML` reflects a driver capability; choose a DB/schema-appropriate XML storage approach instead of retrying resource release.

## Current Official Sources

- [Oracle Java SE 26 — `SQLXML`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html): idempotent `free`, transaction lifetime, read/write-once, use-after-free `SQLException`, and `close()` from JDK 26.
- [Oracle Java SE 26 — `Connection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `createSQLXML`, `commit`, `rollback`, `close`, and transaction semantics.
- [Oracle Java SE 26 — `PreparedStatement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setSQLXML` and closing requirements for Result/Writer/OutputStream.
- [Oracle Java SE 26 — `ResultSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getSQLXML`, SQL NULL, and result resources.
- [Oracle Java SE 26 — `SQLException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): JDBC errors and suppressed exceptions.
- [Oracle Java SE 26 — `SQLFeatureNotSupportedException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): optional driver capability.
- [Oracle Java SE 26 — `AutoCloseable`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html): try-with-resources and suppressed exceptions.
- [Oracle Java SE 26 — `java.sql package`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): JDBC 4.5 adding AutoCloseable to `SQLXML` and several other SQL types.
- [Oracle Java SE 17 — `SQLXML`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLXML.html): `free` is the valid cleanup, though Java 17 `SQLXML` is not yet AutoCloseable.
- [Oracle JDBC Tutorial — SQLXML Objects](https://docs.oracle.com/javase/tutorial/jdbc/basics/sqlxml.html): transaction lifetime and release; use to cross-check the contract, not old driver examples as modern integration code.
- [Microsoft Learn — SQLXML and JDBC Driver for SQL Server](https://learn.microsoft.com/en-us/sql/connect/jdbc/sqlxml-interface): example of one vendor documenting SQLXML states and release; do not generalize vendor traits into the Java spec.

**Takeaway:** **`free()` invalidates SQLXML**; never read/write/bind again afterward. SQLXML has a usage scope **tied to the transaction and Connection**, though how a driver behaves **after commit/rollback** differs from the guaranteed error **after free**. Complete streams, bind, and execute before releasing; keep one clear owner; never pass locators across requests or pool checkouts. On **Java 17–25** use `free` or an adapter; on **Java 26+** `AutoCloseable.close()` (calling `free` by default) is also available. Releasing **does not replace transaction commit/rollback**.
