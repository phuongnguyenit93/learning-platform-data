# SQLFeatureNotSupportedException and Driver Limitations

## 1. The Problem: Java Has the API, Yet the Database Driver Does Not Support It

`java.sql.SQLFeatureNotSupportedException` is a subclass of `SQLException` signaling that **the JDBC driver does not support an optional feature, an overload, or a specific mode**. This is not necessarily a Java coding error of a missing method: code may **compile successfully**, yet at runtime the driver/DBMS rejects a capability.

Within the **SQLXML** family, the following call paths have existed since JDBC 4.0/Java 6 and remain in Java SE 26:

~~~java
SQLXML xml = connection.createSQLXML();
xml.setString("<doc>Tiếng Việt</doc>");
preparedStatement.setSQLXML(1, xml);
~~~

This is an **excerpt**, not a standalone file: `connection` is an open `Connection`, `preparedStatement` is a `PreparedStatement` with a matching SQL XML parameter, and resources must be executed/closed in full scope. `createSQLXML()` may throw `SQLFeatureNotSupportedException` when the driver lacks an SQL XML data type; `setSQLXML(...)` may throw even if creating SQLXML succeeded.

**Principle:** a method existing in the JDK **does not guarantee** the driver, database, and SQL column actually execute that method.

### Learning Outcomes

1. Understand `SQLFeatureNotSupportedException`'s place in the `SQLException` hierarchy and SQLState class `0A`.
2. Distinguish **optional feature**, **optional overload**, and **unsupported mode** errors without confusing them with syntax/network/constraint errors.
3. Recognize limitations in `Connection.createSQLXML`, `PreparedStatement.setSQLXML`, `ResultSet.getSQLXML`, `SQLXML.getSource`, conversion, and cleanup.
4. Build proper capability detection: metadata is only an indicator; real integration tests verify each operation.
5. **Fail explicitly** or choose another deliberately designed storage path; never turn an XML-typed column into an arbitrary text fallback.
6. Run a standalone Java 17+ demo and compile a repository using `DataSource`/`SQLXML`.
7. Understand `SQLXML.free()` on Java 17, the new `AutoCloseable` in Java 26/JDBC 4.5, and validating input XML security.

## 2. Relationship to JDBC 4.0 and Current APIs

`SQLFeatureNotSupportedException` was introduced in **Java SE 6/JDBC 4.0**. Modern Java still uses this exception. `SQLXML` also appeared in JDBC 4.0 to represent the SQL XML data type.

| Component | Role | Key distinction |
| --- | --- | --- |
| `SQLException` | General JDBC error | Not synonymous with missing capability |
| `SQLNonTransientException` | Non-transient error group | Immediate retry usually does not help |
| `SQLFeatureNotSupportedException` | Unsupported optional JDBC capability | Subclass of `SQLNonTransientException` |
| `SQLXML` | SQL XML value in JDBC | Type support still depends on driver/DB |
| `Connection.createSQLXML` | Creates an SQLXML object | May not support SQL XML type |
| `PreparedStatement.setSQLXML` | Binds SQLXML to parameter | May reject overload/column type |
| `ResultSet.getSQLXML` | Reads SQL XML result column | May not support read mapping |
| `SQLXML.free()` | Releases SQLXML resources | Explicitly used on Java 17 |
| `SQLXML.close()` / `AutoCloseable` | Auto-close via try-with-resources | **JDBC 4.5/Java 26**; do not use under `--release 17` |

**Do not revive obsolete techniques:** do not rely on ancient drivers, do not treat `Class.forName` as mandatory in every modern JDBC app, and never swallow unsupported errors so the app proceeds as if data were saved. Examples use Java 17+ and APIs present in current Java SE 26.

## 3. Exception Hierarchy and SQLState Class 0A

~~~text
java.lang.Exception
       |
       v
java.sql.SQLException
       |
       v
java.sql.SQLNonTransientException
       |
       v
java.sql.SQLFeatureNotSupportedException
~~~

Oracle Javadoc describes three unsupported categories:

- **Optional feature not implemented**: e.g., SQL XML type is absent.
- **Optional overloaded method not implemented**: the driver supports some overloads but not a specific signature.
- **Optional mode not implemented**: e.g., a result-set type/concurrency mode the driver lacks.

### 3.1. SQLState class 0A

Per SQLState, class `0A` describes **feature not supported**; `0A000` is a common code. Do not claim **every** `SQLFeatureNotSupportedException` instance has `getSQLState() == "0A000"`: constructors and drivers may supply another state or null.

Example creating an error with an explicit state:

~~~java
SQLFeatureNotSupportedException unsupported =
        new SQLFeatureNotSupportedException(
                "Driver does not support SQL XML", "0A000");
System.out.println(unsupported.getSQLState()); // 0A000
~~~

This is an **excerpt**, requiring `import java.sql.SQLFeatureNotSupportedException`. In the test program in section 6, the fixture intentionally uses `"0A000"`, so stdout can be asserted exactly. On a real driver, only report the state returned by the driver itself.

### 3.2. Why is non-transient so important?

A feature not implemented by the driver **normally will not become supported simply via immediate retry**. A retry loop can hang requests and increase load without fixing the root cause.

~~~java
// Wrong: retrying a missing feature indefinitely.
while (true) {
    try {
        connection.createSQLXML();
        break;
    } catch (SQLFeatureNotSupportedException ignored) {
        // No policy to change driver/schema/configuration.
    }
}
~~~

This is a **counter-example**, not a complete program. For a non-transient exception, the solution is typically **changing implementation/configuration or taking an alternate path per business requirements**.

### 3.3. Do not treat every SQLException as unsupported

| Exception type | Scenario | Approach |
| --- | --- | --- |
| `SQLFeatureNotSupportedException` | Feature/overload/mode absent | No blind retry; feature gate/fail explicitly |
| `SQLSyntaxErrorException` | Syntax error or missing SQL object | Fix SQL/schema |
| `SQLIntegrityConstraintViolationException` | PK/FK/unique constraint error | Check business data |
| `SQLTimeoutException` | Statement/operation timeout | Check timeout, transaction state, idempotency |
| `SQLTransientConnectionException` | Recoverable connection issue | Bounded retry if operation is safe |
| `SQLRecoverableException` | Error needing recovery step, possibly new connection | Consult driver/docs and transaction |
| General `SQLException` | Other errors, vendor-specific details | Classify by SQLState, vendor code, cause |

Counter-example snippet:

~~~java
try {
    ps.setSQLXML(1, xml);
} catch (SQLException e) {
    ps.setString(1, xml.getString()); // No schema basis.
}
~~~

This is not a portable fallback. It **masks validation/network/SQL errors**, unilaterally changes the data type, and assumes the SQLXML object is still readable. Under SQLXML's read/write state, calling `getString` after `setString` is not a guaranteed right in every implementation.

## 4. SQLXML Has Multiple Points That May Be Unsupported by Drivers

~~~text
Connection
    |
    | createSQLXML()                [may be unsupported]
    v
SQLXML object
    |
    | setString / setResult         [may fail format, conversion]
    v
PreparedStatement.setSQLXML()       [may be unsupported overload]
    |
    | executeUpdate()               [may fail DB/column/schema/size]
    v
SQL XML column
    |
    | SELECT / ResultSet.getSQLXML() [may be unsupported read]
    v
SQLXML.getString/getSource/getCharacterStream
    |
    | free() before leaving transaction/scope
    v
Close ResultSet, Statement, Connection
~~~

One driver may create SQLXML successfully yet fail to bind it to a column or operation. Another driver may bind it yet not support a convenient XML Source/Result type; or the DB may have a vendor-specific XML type not mapped via `Types.SQLXML`.

**SQLXML is an API contract for SQL XML values**, not synonymous with a `VARCHAR` holding text containing XML angle brackets. Switching an XML-typed column to text can alter validation, indexing, XPath/XQuery support, storage layout, transaction semantics, and security policies.

### 4.1. Specific operations

| API | What to verify |
| --- | --- |
| `Connection.createSQLXML()` | Does the driver create an XML object? |
| `SQLXML.setString(String)` | Does it accept the value representation? Errors may wait until bind/execute |
| `SQLXML.setCharacterStream()/setBinaryStream()` | Source/encoding/Writer lifecycle |
| `SQLXML.setResult(Class<T>)` | JAXP result format and driver conversion |
| `PreparedStatement.setSQLXML(int, SQLXML)` | Method + SQL column type support |
| `ResultSet.getSQLXML(int/String)` | Reading XML type, row/NULL, and cursor lifetime |
| `SQLXML.getSource(Class<T>)` | XML parser Source support, security, and memory |
| `SQLXML.free()` | Releasing resources after the driver finishes using it |

**Note:** some errors are detected late at `executeUpdate` rather than at `setSQLXML`. Thus catching only around the setter is insufficient to guarantee the entire save operation succeeded.

### 4.2. When is native SQLXML needed?

Only when the product/DB genuinely requires the SQL XML type (such as querying XML inside the DB, indexed XML paths, or database-side validation) is missing the SQLXML API a blocker. If the app merely needs to store raw XML text, a **deliberately designed text/CLOB column** may fit better; however, define validation/encoding/size policies and **do not treat the two storage types as equivalent**.

## 5. DatabaseMetaData Is Not an Absolute SQLXML Support Flag

`DatabaseMetaData.getTypeInfo()` returns metadata about SQL data types advertised by the database/driver. You can inspect `DATA_TYPE` against `Types.SQLXML`:

~~~java
try (ResultSet types = connection.getMetaData().getTypeInfo()) {
    boolean reported = false;
    while (types.next()) {
        if (types.getInt("DATA_TYPE") == Types.SQLXML) {
            reported = true;
            break;
        }
    }
    System.out.println("reported-sqlxml-type=" + reported);
}
~~~

This is a snippet requiring `import java.sql.*;` and a valid `connection`. **There is no fixed stdout**: the result depends on the DB/driver. If `reported==true`, it still **does not prove** `createSQLXML`, `setSQLXML`, `getSQLXML`, or `getSource` work on every SQL statement/column. If false, the DB might still provide XML via a **vendor-specific type** or text schema without advertising `Types.SQLXML`.

**There is no `DatabaseMetaData.supportsSQLXML()` to replace full testing steps.**

### 5.1. Confidence ladder

| Check | What does it mean? | Limitations |
| --- | --- | --- |
| Compile Java 17+ source | APIs exist in the JDK | No database involved |
| Driver version + DB product | Identifies the environment combination | Insufficient to determine per-method support |
| `getTypeInfo()` includes `Types.SQLXML` | Driver advertises SQL XML type | Operations not yet verified |
| Create SQLXML object | Tests creation | Binding/reading not yet verified |
| Bind and `executeUpdate` on XML column | Tests write path | Read path not yet verified |
| SELECT + `getSQLXML` + round-trip | Tests specific workload | Does not prove all encodings/sizes/schemas |
| Large/XML security/integration tests | Evaluates operations and risks | Depends on data, version, load |

If SQL XML is required by a feature, **evaluate at startup/CI against a sandbox database** with clear feature gating. Never write test payloads into production tables with triggers/auditing just to probe.

## 6. Runnable Java 17+ Example: Supported, Create-Unsupported, and Bind-Unsupported

This standalone program uses **Java dynamic proxies** for `Connection`, `PreparedStatement`, and `SQLXML` to test branches **without needing a database server**. There are three modes:

- `SUPPORTED`: mock supports creating/binding XML and saves the payload into a check variable.
- `CREATE_UNSUPPORTED`: mock throws `SQLFeatureNotSupportedException` from `Connection.createSQLXML()`.
- `BIND_UNSUPPORTED`: mock creates XML fine but throws the exception from `PreparedStatement.setSQLXML(...)`.

For `CREATE_UNSUPPORTED`, the code verifies **no silent fallback occurs**; afterward, it separately invokes a **deliberately declared** text-column path. For `BIND_UNSUPPORTED`, the code verifies `SQLXML.free()` and JDBC closes happen despite the error.

**Do not misunderstand:** the mock contains no SQL parser, JDBC network protocol, or real XML type, and is not a template for writing a vendor JDBC driver. The result tests only **application error-handling logic**.

### 6.1. File UnsupportedSqlXmlDemo.java

~~~java
import java.lang.reflect.*;
import java.sql.*;

public final class UnsupportedSqlXmlDemo {
    private static final String XML = "<doc>Tiếng Việt</doc>";

    private enum Mode { SUPPORTED, CREATE_UNSUPPORTED, BIND_UNSUPPORTED }

    private static void check(boolean ok, String detail) {
        if (!ok) throw new AssertionError(detail);
    }

    private static SQLFeatureNotSupportedException unsupported(String operation) {
        return new SQLFeatureNotSupportedException(
                "Fixture does not support " + operation, "0A000");
    }

    private static final class XmlValue implements InvocationHandler {
        String value;
        boolean written;
        boolean freed;

        SQLXML proxy() {
            return (SQLXML) Proxy.newProxyInstance(
                    SQLXML.class.getClassLoader(), new Class<?>[]{SQLXML.class}, this);
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            switch (method.getName()) {
                case "setString":
                    if (freed || written) throw new SQLException("XML no longer writable");
                    value = (String) args[0];
                    written = true;
                    return null;
                case "free":
                    freed = true;
                    return null;
                case "getString":
                    if (freed) throw new SQLException("XML has been freed");
                    return value;
                default:
                    throw unsupported("SQLXML." + method.getName());
            }
        }
    }

    private static final class Session implements InvocationHandler {
        final Mode mode;
        XmlValue xmlValue;
        String savedXml;
        String savedText;
        boolean connectionClosed;
        boolean statementClosed;

        Session(Mode mode) {
            this.mode = mode;
        }

        Connection connection() {
            return (Connection) Proxy.newProxyInstance(
                    Connection.class.getClassLoader(),
                    new Class<?>[]{Connection.class}, this);
        }

        private PreparedStatement statement(String sql) {
            InvocationHandler h = new InvocationHandler() {
                boolean bound;
                String localValue;

                @Override
                public Object invoke(Object proxy, Method method, Object[] args)
                        throws Throwable {
                    switch (method.getName()) {
                        case "setSQLXML":
                            if (mode == Mode.BIND_UNSUPPORTED)
                                throw unsupported("PreparedStatement.setSQLXML");
                            check(sql.startsWith("INSERT INTO xml_docs"), "wrong XML table");
                            check(((Integer) args[0]) == 1, "wrong index");
                            check(xmlValue != null && xmlValue.written, "XML missing");
                            localValue = xmlValue.value;
                            bound = true;
                            return null;
                        case "setString":
                            check(sql.startsWith("INSERT INTO text_docs"), "wrong text table");
                            check(((Integer) args[0]) == 1, "wrong index");
                            localValue = (String) args[1];
                            bound = true;
                            return null;
                        case "executeUpdate":
                            check(bound, "SQL parameter not bound");
                            if (sql.startsWith("INSERT INTO xml_docs"))
                                savedXml = localValue;
                            else
                                savedText = localValue;
                            return 1;
                        case "close":
                            statementClosed = true;
                            return null;
                        case "isClosed":
                            return statementClosed;
                        default:
                            throw unsupported("PreparedStatement." + method.getName());
                    }
                }
            };
            return (PreparedStatement) Proxy.newProxyInstance(
                    PreparedStatement.class.getClassLoader(),
                    new Class<?>[]{PreparedStatement.class}, h);
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            switch (method.getName()) {
                case "createSQLXML":
                    if (mode == Mode.CREATE_UNSUPPORTED)
                        throw unsupported("Connection.createSQLXML");
                    xmlValue = new XmlValue();
                    return xmlValue.proxy();
                case "prepareStatement":
                    return statement((String) args[0]);
                case "close":
                    connectionClosed = true;
                    return null;
                case "isClosed":
                    return connectionClosed;
                default:
                    throw unsupported("Connection." + method.getName());
            }
        }
    }

    static int insertTypedXml(Connection c, String xmlText) throws SQLException {
        SQLXML xml = c.createSQLXML();
        try {
            xml.setString(xmlText);
            try (PreparedStatement ps =
                         c.prepareStatement("INSERT INTO xml_docs(body) VALUES (?)")) {
                ps.setSQLXML(1, xml);
                return ps.executeUpdate();
            }
        } finally {
            xml.free(); // Java 17: SQLXML is not AutoCloseable.
        }
    }

    static int insertExplicitTextColumn(Connection c, String xmlText)
            throws SQLException {
        // Only for a schema deliberately defined with a text column.
        try (PreparedStatement ps =
                     c.prepareStatement("INSERT INTO text_docs(body_text) VALUES (?)")) {
            ps.setString(1, xmlText);
            return ps.executeUpdate();
        }
    }

    public static void main(String[] args) throws Exception {
        Session full = new Session(Mode.SUPPORTED);
        try (Connection c = full.connection()) {
            int count = insertTypedXml(c, XML);
            check(count == 1, "full insert");
        }
        check(XML.equals(full.savedXml), "full payload");
        check(full.xmlValue.freed, "SQLXML not released");
        check(full.connectionClosed && full.statementClosed, "JDBC resources not closed");
        System.out.println("typed-xml-insert=1");
        System.out.println("typed-xml-value=" + full.savedXml);
        System.out.println("typed-xml-freed=true");

        Session cannotCreate = new Session(Mode.CREATE_UNSUPPORTED);
        try (Connection c = cannotCreate.connection()) {
            try {
                insertTypedXml(c, XML);
                throw new AssertionError("createSQLXML should fail");
            } catch (SQLFeatureNotSupportedException expected) {
                check("0A000".equals(expected.getSQLState()), "SQLState lost");
                check(expected instanceof SQLNonTransientException, "exception hierarchy");
                System.out.println("create-unsupported-state=" + expected.getSQLState());
            }
            check(cannotCreate.savedXml == null
                    && cannotCreate.savedText == null, "unexpected hidden fallback");
            System.out.println("silent-fallback=false");

            int rows = insertExplicitTextColumn(c, XML);
            check(rows == 1 && XML.equals(cannotCreate.savedText),
                    "explicit text schema path");
        }
        System.out.println("explicit-text-insert=1");
        System.out.println("text-column-value=" + cannotCreate.savedText);

        Session cannotBind = new Session(Mode.BIND_UNSUPPORTED);
        try (Connection c = cannotBind.connection()) {
            try {
                insertTypedXml(c, XML);
                throw new AssertionError("setSQLXML should fail");
            } catch (SQLFeatureNotSupportedException expected) {
                check("0A000".equals(expected.getSQLState()), "bind SQLState");
                System.out.println("bind-unsupported-state=" + expected.getSQLState());
            }
        }
        check(cannotBind.xmlValue != null && cannotBind.xmlValue.freed,
                "SQLXML must be freed even if binding fails");
        check(cannotBind.statementClosed && cannotBind.connectionClosed,
                "failed resources not closed");
        check(cannotBind.savedXml == null, "failed write should not execute");
        System.out.println("failed-bind-freed=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 6.2. Compiling and Running

In the directory containing `UnsupportedSqlXmlDemo.java`:

~~~bash
javac -encoding UTF-8 --release 17 UnsupportedSqlXmlDemo.java
java UnsupportedSqlXmlDemo
~~~

**Exact** stdout verified on OpenJDK 24 with `--release 17`:

~~~text
typed-xml-insert=1
typed-xml-value=<doc>Tiếng Việt</doc>
typed-xml-freed=true
create-unsupported-state=0A000
silent-fallback=false
explicit-text-insert=1
text-column-value=<doc>Tiếng Việt</doc>
bind-unsupported-state=0A000
failed-bind-freed=true
tests=PASS
~~~

### 6.3. Explaining the Results

- `typed-xml-insert=1` and `typed-xml-value=...`: proxy simulates successful typed XML binding; there is no database INSERT.
- `typed-xml-freed=true`: `SQLXML.free()` is called after the success path.
- `create-unsupported-state=0A000`: proxy throws an exception **with a mock-defined SQLState** at the creation step.
- `silent-fallback=false`: the program **does not** automatically switch a typed XML operation to text when an exception occurs.
- `explicit-text-insert=1`: **after an explicit decision**, the program invokes a separate text storage path, assuming a pre-designed text schema.
- `bind-unsupported-state=0A000`: creating SQLXML succeeds yet binding is rejected; both steps must be tested individually.
- `failed-bind-freed=true`: `SQLXML.free()` is called inside `finally` even when statement binding fails.
- `tests=PASS`: fixture assertions and cleanup checks completed. This is a **mock contract test**, not a vendor compatibility report.

### 6.4. What should NOT be inferred from the mock?

The mock does not verify real XML types, DB-side XML validation, commit/rollback, any vendor's SQL syntax, size limits, charset conversions, network timeouts, parser XXE, or performance. It **only verifies that Java code handles exceptions and lifetimes properly**. To confirm production SQLXML support, run **integration tests against a real DB**.

## 7. SQLXML Lifecycle on Java 17 and Java 26

### 7.1. Create, set, bind, execute, free

Java 17-compatible pattern:

~~~java
SQLXML xml = connection.createSQLXML();
try {
    xml.setString("<doc>Tiếng Việt</doc>");
    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO xml_docs(body) VALUES (?)")) {
        ps.setSQLXML(1, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
~~~

**Snippet**: the database must support an SQL XML column and the caller manages Connection/transaction. `free()` in `finally` is important to release resources even when the setter/execution throws SQLException. Do not call `free` before the driver finishes consuming the XML; the driver may defer reading/conversion until execute.

### 7.2. SQLXML is not yet AutoCloseable in Java 17

- **Java 17:** `SQLXML` **does not extend `AutoCloseable`**; use `xml.free()`, do not write `try (SQLXML xml = ...)` with `--release 17`.
- **Java 26/JDBC 4.5:** `SQLXML` and SQL data objects like `Blob/Clob/NClob/Array` now extend `AutoCloseable` with `close()`, allowing try-with-resources when building/running on the matching JDK.
- `Connection`/`PreparedStatement`/`ResultSet` have been AutoCloseable since **Java 7/JDBC 4.1**, so the Java 17 example uses try-with-resources for them normally.

Do not teach SQLXML AutoCloseable as a Java 6 feature; it is a newer change. If code needs to **run under Java 17**, use `free()`.

### 7.3. SQLXML has read/write state and transaction lifetime

An SQLXML object may be a **logical pointer** to DB data, typically valid within the transaction in which it was created. The `getString/getSource/getCharacterStream` and `setString/setResult/setCharacterStream` paths have state rules; do not freely read/write multiple times or use after `free`. Some drivers may mark the object no longer readable/writable after one operation.

If using `setCharacterStream()`, **close the Writer** before `setSQLXML` to ensure complete XML. If using `getSource`, the parser/XSLT must be configured safely; never assume XML is safe from XXE just because it passed through JDBC.

### 7.4. Cleanup errors and the primary error

`xml.free()` also declares `throws SQLException`. If `setSQLXML` fails and `free` also fails, a bare `finally` block can lose track of the initial error; in strict frameworks, preserve the primary exception/suppressed cleanup error or log both per policy. **Do not ignore cleanup errors** when they signal potential DB resource leaks.

## 8. Real Repository: DataSource, SQLXML, and Metadata

Given a `javax.sql.DataSource` configured with a driver/database, a repository can write XML using `createSQLXML`/`setSQLXML`, read XML using `getSQLXML`, and check `getTypeInfo()` as a type-support signal.

### 8.1. File RealSqlXmlRepository.java

~~~java
import java.sql.*;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class RealSqlXmlRepository {
    private final DataSource dataSource;

    public RealSqlXmlRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public int insertXml(long id, String xmlText) throws SQLException {
        try (Connection c = dataSource.getConnection()) {
            SQLXML xml = c.createSQLXML();
            try {
                xml.setString(xmlText);
                try (PreparedStatement ps = c.prepareStatement(
                        "INSERT INTO xml_docs(id, body) VALUES (?, ?)")) {
                    ps.setLong(1, id);
                    ps.setSQLXML(2, xml);
                    return ps.executeUpdate();
                }
            } finally {
                xml.free();
            }
        }
    }

    public Optional<String> findXml(long id) throws SQLException {
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT body FROM xml_docs WHERE id = ?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) return Optional.empty();
                SQLXML xml = rs.getSQLXML("body");
                if (xml == null) return Optional.empty();
                try {
                    return Optional.ofNullable(xml.getString());
                } finally {
                    xml.free();
                }
            }
        }
    }

    public boolean reportsSqlXmlType() throws SQLException {
        try (Connection c = dataSource.getConnection();
             ResultSet types = c.getMetaData().getTypeInfo()) {
            while (types.next()) {
                if (types.getInt("DATA_TYPE") == Types.SQLXML) return true;
            }
            return false;
        }
    }
}
~~~

Compile:

~~~bash
javac -encoding UTF-8 --release 17 RealSqlXmlRepository.java
~~~

**Compiled successfully on OpenJDK 24 with `--release 17`.** The file has no `main()`; the code **has not been executed against a vendor DB**, because it requires a driver, `DataSource`, DB credentials/permissions, and table `xml_docs(id, body)` with a compatible XML column type. DDL/XML types differ across DBMSs, so no fake portable SQL CREATE TABLE is supplied.

### 8.2. Optional.empty in findXml

The code returns `Optional.empty()` when **no row exists** or when the row has SQL NULL XML. This is a **choice of the sample repository**, not a JDBC requirement. If the domain must distinguish "missing row" from "row with NULL body", build a dedicated DTO/result type.

### 8.3. Large XML should not call getString unconditionally

`SQLXML.getString()` can allocate a large String; if XML documents are hundreds of MB, look at `getCharacterStream/getBinaryStream/getSource`, streaming parsers, and driver resource limits. Do not return SQLXML objects/Readers dependent on ResultSet after closing the connection or ending the transaction.

### 8.4. Transactions and connection pools

The two calls `insertXml`/`findXml` in the code each open a separate Connection and are not guaranteed to belong to the **same transaction**. If a workflow requires atomicity, manage it at the transaction-manager tier or pass an active transactional Connection. With a pooled DataSource, `close` typically returns the logical Connection to the pool; SQLXML must not be held past that scope.

## 9. Safe Fallback Policy

### 9.1. No silent fallback for SQL XML typed semantics

When a product requires the SQL XML type (DB-side validation, XML SQL operators, indexed XML paths), a driver lacking `createSQLXML` is a **blocker**. Do not switch immediately to `setString` on an XML column assuming equivalence is preserved.

### 9.2. When text storage is a valid design

If the product **only stores an XML document as text**, you can intentionally design a `VARCHAR/CLOB/TEXT` column (per DBMS), use `PreparedStatement.setString/setCharacterStream`, and assume responsibility for XML validation/security yourself. However, that is a **different storage contract**:

- The DB may not automatically check XML well-formedness or XSD.
- XML-specific operators/indexes are not guaranteed.
- Charset, collation, size, and truncation differ from native XML.
- Application-tier parsers must prevent XXE/DTD resource abuse.
- Changing schemas/query paths requires migration/testing, not a silent decision inside a catch block.

**Use a fallback only when explicitly decided upfront**, with a designed schema and round-trip tests. Otherwise, report the missing capability.

### 9.3. Dangerous counter-example

~~~java
try {
    xmlStmt.setSQLXML(1, xml);
} catch (SQLException ignored) {
    xmlStmt.setString(1, xml.getString()); // Wrong: schema and XML state unclear.
}
xmlStmt.executeUpdate();                  // May write wrong data.
~~~

This is a counter-example snippet. It swallows any `SQLException`, reuses an SQLXML state that may not even be validly readable, silently swaps data types, and risks writing invalid data into the column. The right approach is not executing if binding fails, classifying the error, rolling back/cleaning up, and applying an appropriate policy.

## 10. Diagnosing Missing Driver Capabilities

Do not log merely a string like "DB error". Useful diagnostic details (with secrets stripped):

| Field | Meaning |
| --- | --- |
| Operation | `createSQLXML`, `setSQLXML`, `getSQLXML`, `getSource`, or execute |
| Exception class | `SQLFeatureNotSupportedException` or another `SQLException` subclass |
| SQLState | May be null; class `0A` if present |
| Vendor error code | `SQLException.getErrorCode()` |
| Cause / next exceptions | `getCause()`, `getNextException()`, chained SQLExceptions |
| Driver/DB product version | Helps build an accurate capability matrix |
| SQL column type | Native SQL XML, vendor-specific XML, text/CLOB? |
| Environment | JDK version, driver artifact version, connection config (never log credentials) |
| Payload limits | Large size/encoding/schema validation may be involved |

### 10.1. Catching by specific type

~~~java
try {
    writeXml();
} catch (SQLFeatureNotSupportedException unsupported) {
    // Stop typed SQLXML path; report unsupported feature per policy.
    throw unsupported;
} catch (SQLException databaseError) {
    // Other DB errors: syntax, constraint, timeout, connection...
    throw databaseError;
}
~~~

This is an excerpt; `writeXml()` must be defined and the enclosing method must allow `throws SQLException`. The **subclass** branch must precede `SQLException`. On drivers that do not return the exact subclass, reading SQLState/vendor code can aid diagnosis, though **do not force-cast** or assume every `SQLException` means unsupported.

### 10.2. SQLState can be null

Do not write `e.getSQLState().startsWith("0A")` without checking for null. When inspecting, rely on **exception class + SQLState + operation + version**, not just a single field. An `SQLFeatureNotSupportedException` without a state still denotes unsupported by its class, and conversely an SQLException with SQLState 0A may originate from a vendor-specific implementation.

### 10.3. Do not log raw XML or JDBC URLs containing secrets

XML can hold PII/business documents; JDBC URLs/SQLExceptions can contain hosts, usernames, or credentials. Log correlation IDs, operations, and metadata with secrets stripped. In UIs, show a capability-unsupported message instead of raw stack traces.

## 11. XML Security: SQLXML Does Not Automatically Block XXE

`SQLXML` is only an API for passing SQL XML data. Whenever the application parses XML from users or from the DB, it must also handle:

- **XXE**: external entities can access unauthorized files/networks.
- **DTD/entity expansion**: CPU/memory/resource exhaustion.
- **Oversized payloads, overly deep XML nesting, excessive element/attribute counts**.
- **XML schema validation**: application-level business rules are still needed.
- **Encoding**: XML byte streams and Java Strings/Readers differ.
- **Reader/Writer/Source/Result lifecycle**: data must be completed before bind/parse.
- **SQL injection**: XML text must be bound via `PreparedStatement`, never concatenated into SQL.

If the app uses DOM/SAX/StAX/JAXP, configure restrictions on external DTDs/schemas/network, use `XMLConstants.FEATURE_SECURE_PROCESSING` and parser-specific flags to block external entities, limit size/depth, and **fail closed if the parser lacks required security settings**.

`xml.setString(...)` succeeding **does not prove** the XML passed DB XSD validation, does not prove the app is safe from XXE, and does not prove all XML operators work. Test the real parsing/validation path and DB vendor.

## 12. Beyond SQLXML: Other Unsupported Driver Cases You Will Encounter

| Feature | Example | What to check |
| --- | --- | --- |
| National character types | `setNClob`, `setNCharacterStream` | Is there an SQL national type/overload? |
| Large objects | `createBlob/createClob/createNClob` | Does the DB/driver support LOB types? |
| Row identifier | `ResultSet.getRowId` | Does the DBMS have a ROWID mapping? |
| Scrollable/updatable result sets | `TYPE_SCROLL_SENSITIVE`, `CONCUR_UPDATABLE` | Are the type/concurrency pair supported and is the query updatable? |
| Generated keys | `RETURN_GENERATED_KEYS` | Does driver/schema/statement return keys? |
| SQLType overloads | `setObject(..., SQLType)` | JDBC 4.2+; default method may throw |
| Sharding | `setShardingKeyIfValid` | JDBC 4.3+; default may throw unsupported |
| SQL XML | `createSQLXML/setSQLXML/getSQLXML` | Test each operation + column type |

**Keep history accurate:** `SQLXML` and `SQLFeatureNotSupportedException` originated in JDBC 4.0/Java 6, whereas `SQLType` and sharding were added later. They are presented here because the exception-handling pattern remains useful in modern Java, not to teach obsolete APIs.

**Do not confuse with `UnsupportedOperationException`** from Java Collections or other APIs. JDBC uses `SQLFeatureNotSupportedException` for optional JDBC capabilities covered by the `SQLException` contract.

## 13. Testing on a Real Driver/Database

The mock in section 6 only tests exception handling; integration tests against a specific vendor and DB server are needed.

| Test case | Action | Result to verify |
| --- | --- | --- |
| Create | `Connection.createSQLXML()` | Succeeds or reports unsupported clearly? |
| Write object | `SQLXML.setString/setCharacterStream` | Accurate data; errors classified |
| Bind | `PreparedStatement.setSQLXML` | Driver accepts XML |
| Execute & commit | INSERT into test XML column | Persists with SQL XML semantics |
| Read | SELECT and `ResultSet.getSQLXML` | Content round-trip and SQL NULL |
| Source | `SQLXML.getSource(...)` | Supports required parser/source class |
| Free | `SQLXML.free()` on both success and failure | No resource leaks |
| Metadata | `getTypeInfo()` with/without `Types.SQLXML` | Understood as metadata only |
| Error class/state | SQLState class `0A`, vendor code, cause | Not conflating every SQLException |
| UTF-8/Unicode | Vietnamese, emoji, XML namespaces | No character loss |
| Malformed XML | Invalid XML declaration/structure | DB/app validation handles properly |
| Large XML | Multi-MB, streaming | Memory/timeout/quota satisfied |
| Security | XXE/DTD/large entity inputs | Parser safe, no external access |
| Cross-version | Upgrade JDK/driver/DBMS | Capability matrix re-verified |

### 13.1. Do not arbitrarily run probes against production data

Test INSERTs can fire triggers/transaction commits/auditing. Use a dedicated schema, non-sensitive data, and safe rollback/cleanup. When using auto-commit, probes can leave rows behind; never run probes blindly assuming tests are side-effect-free.

### 13.2. Do not treat a single PASS test as permanent certification

A feature may be supported on driver A + DB version X yet fail on driver B or when changing the SQL column type. Record:

- JDK release.
- Driver artifact/version, pool wrappers.
- DB product/version/edition.
- SQL column type/schema.
- Operations tested: create, bind, execute, read, stream.
- XML size, namespaces, encoding, and security.
- Transaction behavior and permissions.

## 14. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Java compiles but `createSQLXML` fails | Driver lacks XML type | Fail explicitly; check vendor/schema |
| `setSQLXML` fails after create succeeded | Uneven support across operations | Free object; do not execute partial write |
| Retrying unsupported in a loop | Non-transient exception | Stop and choose a feature policy |
| `getSQLState()==null` causes NPE | Driver/constructor omitted state | Check for null |
| Treating every `SQLException` as unsupported | Other network/syntax/constraint errors | Classify by class/state/cause |
| Concluding `getTypeInfo` having SQLXML is enough | Metadata doesn't verify runtime | Test round-trip |
| Assuming JDBC 4.x drivers support all XML | XML is an optional capability | Test per vendor/schema |
| Automatic `setString` fallback on XML column | SQL type semantics unclear | Explicit text design or report error |
| `free` before execute | SQLXML object released too early | Free in finally after execute |
| Keeping SQLXML past connection close | Object may be a logical pointer | Use within transaction/scope |
| Using `try(SQLXML)` with `--release 17` | Java 17 SQLXML not AutoCloseable | Use `free()` |
| Repeated `getString` on consumed object | SQLXML has read/write states | Pick one read path |
| Calling setSQLXML while Writer is open | XML content incomplete | Close Writer before bind |
| Large XML causes OOM | `getString`/DOM buffers everything | Stream when supported with size limits |
| XML triggers XXE | Parser didn't lock external entities | Secure JAXP, fail-closed |
| Mock PASS mistaken for DB support | Proxy does not run SQL | Vendor integration tests |

## 15. Questions and Exercises

**Question 1.** Does `SQLFeatureNotSupportedException` belong to the transient or non-transient group?

**Answer:** It extends `SQLNonTransientException`; immediately retrying the same unsupported feature usually does not help.

**Question 2.** What does SQLState `0A` mean?

**Answer:** The "feature not supported" class. `0A000` is a common code, though actual SQLState may be null or differ by driver.

**Question 3.** If Java has `Connection.createSQLXML()`, does that guarantee the driver supports SQL XML?

**Answer:** No. Having the compile-time API does not prove runtime capabilities.

**Question 4.** What if creating SQLXML succeeds but `setSQLXML` throws an error?

**Answer:** Abort the typed XML operation, clean up with `SQLXML.free()`, and handle the exception. Do not automatically convert to text on the same column.

**Question 5.** Why shouldn't `getJDBCMajorVersion() >= 4` be used as a feature flag?

**Answer:** The version does not guarantee optional features/overloads/modes. Integration tests per operation and schema are required.

**Question 6.** Can Java 17 use `try(SQLXML xml = ...)`?

**Answer:** No. `SQLXML` is not yet AutoCloseable; call `free()` in `finally`. Java 26/JDBC 4.5 provides AutoCloseable/close.

**Question 7.** Is a text column equivalent to native SQL XML?

**Answer:** No. XML validation, SQL operators, indexes, and encoding/size policies differ; a dedicated design is needed.

**Question 8.** Does `SQLXML.setString` automatically block XXE?

**Answer:** No. XML parser/XXE security and business validation must be handled separately.

**Question 9.** Is `getTypeInfo()` reporting `Types.SQLXML` sufficient proof that `ResultSet.getSQLXML` won't fail?

**Answer:** No. Metadata is only a signal; reading must be tested with real data/columns.

**Question 10.** What does PASS on the mock in section 6 demonstrate?

**Answer:** That exception-handling logic, the fixture's SQLState, and resource cleanup behave as programmed; it does not prove real driver/DB support.

### Practice exercises

1. Change the fixture mode and assert both create and bind failures in two independent tests.
2. Add a counter verifying `xml.free()` is called exactly once when binding fails.
3. Change the fixture SQLState to `"0A123"` and write a classifier matching **class 0A** instead of hard-coding `0A000`.
4. Instantiate `new SQLFeatureNotSupportedException("unsupported")` without passing a state and handle null safely.
5. Add a mock for unsupported `ResultSet.getSQLXML` to test the read path separately.
6. Use `RealSqlXmlRepository` against a sandbox database with an XML type and verify the INSERT/SELECT round-trip.
7. For a database supporting only text, define a **separate text column** and write XXE-locked XML validation/parsing.
8. Try `SQLXML` on Java 17 and Java 26 under the respective compilation targets and observe the AutoCloseable difference.
9. Test Unicode XML with Vietnamese/emoji, namespaces, and large payloads on a vendor driver.
10. Build a per-driver-version capability matrix covering creation, binding, reading, Source/Result, cleanup, and limits.

## 16. Current Official Documentation

- [Java SE 26 — SQLFeatureNotSupportedException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): `SQLNonTransientException` relationship and SQLState class `0A`.
- [Java SE 26 — SQLNonTransientException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLNonTransientException.html): non-transient classification.
- [Java SE 26 — SQLException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, chained exceptions.
- [Java SE 26 — SQLXML](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html): read/write states, `free`/`close`, Source/Result.
- [Java SE 17 — SQLXML](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLXML.html): `free()` and Java 17 lifecycle.
- [Java SE 26 — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `createSQLXML` and exceptions.
- [Java SE 26 — PreparedStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setSQLXML`.
- [Java SE 26 — ResultSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getSQLXML`.
- [Java SE 26 — CallableStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/CallableStatement.html): XML parameters.
- [Java SE 26 — DatabaseMetaData](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DatabaseMetaData.html): `getTypeInfo`.
- [Java SE 26 — Types](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Types.html): `Types.SQLXML`.
- [Java SE 26 — DataSource](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): connections for applications.
- [Java SE 26 — java.sql package summary](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): JDBC 4.0, JDBC 4.5, and SQLXML AutoCloseable.
- [Java SE 26 — java.xml module](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/module-summary.html): XML/JAXP APIs and security configuration.

**Takeaway:** `SQLFeatureNotSupportedException` indicates **an optional JDBC feature/overload/mode not supported by the driver**, usually unfixable by blind retries. For SQLXML, **creating, binding, executing, reading, and processing XML** must be verified individually on a real driver/database/schema. When a capability is absent, fail explicitly or pick a **deliberately designed and tested** alternative storage design. On Java 17, call `SQLXML.free()` after the driver has consumed the value, even on errors; manage XML/XXE security and resource limits in the application.
