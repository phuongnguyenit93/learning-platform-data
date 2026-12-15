# RowId and Checking Database RowIdLifetime in JDBC

## 1. Why understand RowId before using it?

In Java applications, the way to identify a durable record is usually a **primary key**, such as `customer_id`, `order_id`, or a UUID managed by the data design. However, some database management systems also have the concept of a **database-level row address/identifier**, commonly called `ROWID`. JDBC supports this type via `java.sql.RowId` and provides an important check: **`DatabaseMetaData.getRowIdLifetime()`**.

The goal of the lesson **"RowId and Checking Database RowIdLifetime"** in the **JDBC data** group is to understand three things that must go together:

1. **What is a RowId value?** It represents a SQL `ROWID` that the data source may interpret as a row address, logical or physical depending on the database.
2. **How long is a RowId valid?** The driver publishes this information via `RowIdLifetime`. You must not assume every RowId remains usable across `COMMIT`, across a new session, or years later.
3. **How is it used with JDBC?** Access it only when supported by the driver/database, use `ResultSet.getRowId` and `PreparedStatement.setRowId` within the appropriate scope, handle `SQLException` and SQL `NULL`, and prefer primary keys for long-term logical identification.

**Overarching principle:** `RowId` **is not automatically a primary key**, `RowIdLifetime.ROWID_VALID_FOREVER` **does not guarantee a permanent business key**, and a database-specific pseudo-column named `rowid`/`ctid` **is not automatically synonymous** with JDBC `java.sql.RowId`.

The lesson prioritizes APIs still supported in Java SE 26. The standalone test example uses **Java 17+**, compiled with `javac --release 17` and run on OpenJDK 24 with **29/29 checks PASS**. The program creates JDBC mocks using Java dynamic proxies so no real database is needed; the Oracle/PostgreSQL examples are marked separately as **driver/database-specific** and require integration tests.

### Learning outcomes

After this lesson, you will be able to:

- Accurately list the **five** `RowIdLifetime` values and distinguish `UNSUPPORTED`, `OTHER`, `TRANSACTION`, `SESSION`, and `FOREVER`.
- Call `connection.getMetaData().getRowIdLifetime()` and classify risk by **usage duration**, not guesswork.
- Read SQL `ROWID` via `ResultSet.getRowId(int/String)` and bind it via `PreparedStatement.setRowId`, without converting to strings arbitrarily.
- Understand that `RowId.getBytes()`, `equals`, `hashCode`, and `toString()` all have constraints on **origin, table, and validity**.
- Distinguish RowId from ResultSet row numbers, generated keys, database PKs, PostgreSQL `ctid`, and SQLite `rowid`.
- Fall back to PKs when the JDBC driver does not support `ROWID` or the lifetime is unsuitable.
- Test positive/negative paths from metadata to fetch/bind, and verify against a real database before production use.

## 2. `java.sql.RowId`: a SQL ROWID mapped to Java

The Javadoc of `java.sql.RowId` describes it as the **mapping of SQL `ROWID` into the Java programming language**. Think of it as an address for the data source to locate a row, though **the meaning of that address**—logical, physical, or hybrid—is determined by the database.

Key methods:

```java
public interface RowId {
    boolean equals(Object obj);
    byte[] getBytes();
    int hashCode();
    String toString();
}
```

This is an **API signature illustration**, not a Java file you declare yourself. Applications must `import java.sql.RowId`.

A `RowId` **does not** provide:

- Standard methods like `getTableName()` or `getDatabaseId()`.
- Automatic discovery of the PK assigned to the row.
- A portable API to reconstruct a RowId from an arbitrary `byte[]`.
- A mechanism guaranteeing the row still exists.
- A transaction lock or permission to read/modify data.

One database may use a physical row address; another database may not support SQL ROWID at all, or may provide a completely different kind of row address.

### RowId and easily confused concepts

| Concept | Nature | Usable as a long-term business key? |
| --- | --- | --- |
| `java.sql.RowId` | JDBC representation of SQL ROWID provided by driver | **Not by default**; depends on lifetime/source/table and schema |
| `RowIdLifetime` | Enum describing the validity span advertised by the database | Not a key |
| `ResultSet.getRow()` | Current row number of the ResultSet cursor | **No**: only describes cursor position |
| `ResultSet.getRowId(...)` | Reads SQL ROWID value of the selected column | Depends on driver and SQL |
| `Statement.getGeneratedKeys()` | Keys generated on INSERT (if supported) | Can be a PK; not automatically a ROWID |
| Primary key | Logical identifier constrained by schema | **Usually yes**, per business policy |
| Oracle `ROWID` pseudocolumn | Oracle-specific row identifier/location | Usable in specialized cases; does not replace PK |
| PostgreSQL `ctid` | Physical location of a **row version** | **No**; changes on UPDATE/move |
| SQLite `rowid` | An integer key per SQLite's storage model | Not automatically `java.sql.RowId`; SQLite semantics are separate |

**Specifically:** Having a SQL column named `ROWID` in a database does not mean the JDBC driver is guaranteed to support `ResultSet.getRowId` or `PreparedStatement.setRowId`. Check metadata, driver, and actual operations.

## 3. `DatabaseMetaData.getRowIdLifetime()` is the first step

Any application intending to use RowId via JDBC should inspect the metadata of the **actual connection in use**:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.RowIdLifetime;
import java.sql.SQLException;

static RowIdLifetime inspectLifetime(Connection connection)
        throws SQLException {
    DatabaseMetaData metadata = connection.getMetaData();
    return metadata.getRowIdLifetime();
}
```

This is an **illustrative method**, placed inside a class with an open `Connection`; it is not a standalone program.

`DatabaseMetaData.getRowIdLifetime()` returns **`RowIdLifetime`**, not `boolean`. It reports whether the data source supports SQL ROWID and at least up to what boundary a RowId remains valid.

### Five enum values and their exact meanings

| `RowIdLifetime` | Java SE meaning | Safe interpretation |
| --- | --- | --- |
| `ROWID_UNSUPPORTED` | Data source does not support SQL `ROWID` type | Do not use JDBC RowId API; use PK/fallback |
| `ROWID_VALID_OTHER` | **Indeterminate** lifetime, not among the three named categories | Do not assume usability even for one transaction; requires vendor contract |
| `ROWID_VALID_TRANSACTION` | RowId valid **at least for the containing transaction** | Rely on RowId only within the **same transaction** under a conservative policy |
| `ROWID_VALID_SESSION` | RowId valid **at least for the containing session** | Usable within the same session, even across transactions, while the row remains valid |
| `ROWID_VALID_FOREVER` | Lifetime **effectively unlimited** | May suit longer scopes, yet still not a guarantee of PK or that the record won't be deleted |

The keyword **"at least"** is crucial. `ROWID_VALID_TRANSACTION` does not mean a RowId **definitely expires right after COMMIT**; it means JDBC only provides a minimum guarantee within the transaction. The driver/database **may** keep it valid longer, but the application must not rely on that assumption without an additional contract.

Similarly, `ROWID_VALID_SESSION` does not guarantee an identifier can be carried over to **another physical database session**, for instance after a pool returns a connection and issues a new one.

### Sound inference rules

- `TRANSACTION`: use within the transaction that produced the RowId; do not assume validity across commit.
- `SESSION`: use within the session that produced the RowId, including transactions in that session; do not assume validity across another session.
- `FOREVER`: no finite lifetime limit advertised by metadata; still requires **same table, same source, row existence, permissions, and consistency**.
- `OTHER`: no standard guarantee boundary can be inferred from the enum; treat as **insufficient information**.
- `UNSUPPORTED`: do not invoke `getRowId/setRowId` as a required logic branch.

An application must still handle `SQLException`, because even metadata might fail to read due to a connection error.

## 4. Decision matrix for using RowId by scope

Ask **where and when will the RowId be used?**

| Intended usage | TRANSACTION | SESSION | FOREVER | OTHER / UNSUPPORTED |
| --- | --- | --- | --- | --- |
| Within the transaction reading the RowId | Minimum lifetime guaranteed | Yes | Yes | Do not assume |
| After COMMIT, same database session | Not guaranteed | Yes | Yes | Do not assume |
| Across a different session | Not guaranteed | Not guaranteed | Has a broader minimum lifetime | Do not assume |
| Long-term storage as business identifier | **No** | **No** | **Still should not** replace PK | **No** |

"Yes" in the table means **metadata provides enough lifetime information to attempt using it within the same table/data source while the row remains valid**; it does not mean the SQL operation is guaranteed to succeed or that the database is immune to transaction isolation, concurrent updates, row moves, and authorization.

### A conservative check policy

```java
enum Scope {
    CURRENT_TRANSACTION,
    SAME_SESSION_AFTER_COMMIT,
    OTHER_SESSION
}

static boolean allowed(RowIdLifetime lifetime, Scope scope) {
    return switch (lifetime) {
        case ROWID_VALID_FOREVER -> true;
        case ROWID_VALID_SESSION ->
                scope != Scope.OTHER_SESSION;
        case ROWID_VALID_TRANSACTION ->
                scope == Scope.CURRENT_TRANSACTION;
        case ROWID_VALID_OTHER, ROWID_UNSUPPORTED -> false;
    };
}
```

This is a snippet from the complete runnable program in section 8, using a **Java 17 switch expression**. It is **the lesson's conservative policy**, not a default JDK method.

If the app requires long-term storage in APIs/DBs/caches, even `FOREVER` is not enough to turn RowId into a business key by default: the key may not identify rows in other tables/sources, rows can be deleted, and row addresses may be reused per DB semantics.

### What is a "session" in an application with a connection pool?

A **physical database session** can outlive the logical `Connection` borrowed by the application. When the app calls `connection.close()`, the pool usually reclaims the logical handle while keeping the underlying database session alive. Later, another request may borrow the same or a different session.

Therefore, **"same DataSource" does not equal "same session"**. Do not save a RowId obtained from borrowing connection A and assume borrowing connection B is guaranteed to remain within `ROWID_VALID_SESSION`, even when both come from the same pool.

If single-transaction usage is needed, manage transaction boundaries explicitly. If needed across requests, storing the **primary key** is better.

## 5. Where does RowId come from in JDBC?

`RowId` is normally read from a **SQL column of type ROWID** in a `ResultSet`. Java provides:

```java
RowId id = resultSet.getRowId(1);
RowId id2 = resultSet.getRowId("rid");
```

- Column indices in JDBC start at **1**.
- `"rid"` must be a column label matching the query, commonly using `AS rid` for clarity.
- The cursor must be on a valid row (`resultSet.next() == true`).
- For SQL `NULL`, `getRowId` returns **`null`**.
- `getRowId` may throw `SQLException` on DB/column/cursor/closed-result errors.
- `getRowId` may throw `SQLFeatureNotSupportedException` if the driver does not support the method.

**Not every query has a ROWID column.** If `SELECT id, name FROM ...` only includes a PK and name, calling `getRowId("rid")` will not make the database conjure a special column. The query must explicitly select the appropriate ROWID column/pseudocolumn per the database's syntax.

Do not confuse:

```java
resultSet.getRow();  // Cursor's row number
resultSet.getRowId(1); // SQL ROWID value in the first column
```

These two APIs serve completely different purposes.

## 6. Using `PreparedStatement.setRowId` properly

When the driver supports SQL ROWID, `PreparedStatement` allows parameter binding via:

```java
void setRowId(int parameterIndex, RowId value)
        throws SQLException;
```

An illustrative update query for Oracle:

```sql
UPDATE app_events SET status = ? WHERE ROWID = ?
```

Using the statement:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE app_events SET status = ? WHERE ROWID = ?")) {
    ps.setString(1, "DONE");
    ps.setRowId(2, rowId);
    int changed = ps.executeUpdate();
}
```

This is an **integration snippet**, requiring a real `Connection`, a `rowId` read from the right database/table with a valid lifecycle, and a SQL dialect supporting `ROWID`. Do not treat the statement above as universal SQL for PostgreSQL, MySQL, or SQLite.

`setRowId` converts the RowId object into a SQL ROWID value per driver; it **does not use `toString()` as a SQL literal**. JDBC Javadoc specifies it may throw `SQLFeatureNotSupportedException` if the driver does not support the method.

### Why bind instead of concatenating the RowId string?

Avoid:

```java
String sql = "UPDATE app_events SET status='DONE' "
        + "WHERE ROWID='" + rowId.toString() + "'";
```

This example is an **anti-pattern**. `RowId.toString()` has a driver-dependent format and **is not necessarily a valid SQL ROWID literal**. Moreover, concatenating data into SQL bypasses parameter binding and breeds injection-prone habits.

Using:

```java
ps.setRowId(2, rowId);
```

adheres to the JDBC type system. If a driver does not support typed binding, find a **documented vendor-specific alternative** or switch to a primary key; do not guess how to encode bytes into a SQL string.

### Checking affected row count

`executeUpdate()` returns the update count. If you expect exactly **one** row and get `0`, the row may no longer exist, the RowId may no longer point to the intended row, the WHERE condition did not match, or transactions/concurrency altered the data.

If the result differs from `1` in an operation required to modify one row, handle it as a **concurrency/business integrity issue** rather than silently ignoring it.

## 7. `RowId.getBytes()`, `equals`, and `toString()`: understanding comparison constraints

### 7.1. Bytes are a driver-determined representation

`RowId.getBytes()` returns a `byte[]` representing the SQL ROWID. Javadoc states **the length is driver-defined**. Do not assume:

- Length is always 8 or 16 bytes.
- It is a UUID.
- It is the UTF-8 encoded form of `toString()`.
- You can pass the byte array to another driver and portably reconstruct a RowId.
- You can use the bytes as a system-wide unique key.

If you want to debug in hex:

```java
byte[] raw = rowId.getBytes();
String hex = java.util.HexFormat.of().formatHex(raw);
```

`HexFormat` has existed since Java 17, fitting this lesson's examples. Log only when ID data is permitted to be logged; even as a row address, it can leak database details or raise security/privacy concerns.

### 7.2. `toString()` is not necessarily a SQL literal

The Javadoc for `RowId.toString()` explicitly notes the format is driver-supplied and **may not match a SQL literal form**. Do not build prepared SQL from it, and do not rely on a string format like `"AAAB..."` across all drivers.

### 7.3. `equals` has origin and lifetime constraints

According to `RowId.equals` Javadoc, if two RowIds:
- **Are both valid**, and
- Belong to the **same table** on the **same data source**,

then if they are equal, they refer to the **same row**.

However, if:
- One or both are no longer guaranteed valid,
- They originate from different data sources,
- Or they come from two different tables in the same database,

then **two RowIds may have `equals == true` and still not refer to the same row**. Therefore, store identity context alongside the RowId value if the application spans multiple tables/data sources.

### 7.4. Do not make `RowId` the primary key of business entities

Suppose an application stores `order_id = 42` (PK) and `rowId` for optimized single-transaction operations. `order_id` is the durable logical identity used by business logic. `rowId` is a database-specific token that may be useful within its guaranteed scope.

If you put RowId into a URL `/orders/<row-id>` or a long-lived message queue, the system can lose lookup capability across database migrations, pool/session changes, table changes, or RowId expiration. PK/UUID remains the better default for API design and durable links.

## 8. Self-running Java 17+ program: 29 tests covering the full lifecycle

The practice exercise creates an **in-memory mock database** using Java dynamic proxies:

```text
Connection (proxy)
  ├── getMetaData()
  │      └── DatabaseMetaData (proxy)
  │              └── getRowIdLifetime()
  ├── prepareStatement("SELECT rid ...")
  │      └── PreparedStatement (proxy)
  │              └── ResultSet (proxy)
  │                     └── getRowId("rid" or 1)
  └── prepareStatement("UPDATE ... WHERE rid = ?")
         └── PreparedStatement (proxy)
                 └── setRowId(...)
                 └── executeUpdate()
```

**Why use a mock?** Java SE includes the JDBC interfaces, but does not ship with a real database. The demo separates **API mechanics** from a specific SQL dialect so it runs with just JDK 17+. The program uses no network, pool, credentials, or external libraries. Real integration still requires testing the specific driver and server.

The program verifies:
- The enum set has exactly 5 values.
- Lifetime policy for transaction/session/other session.
- **Mock** `RowId` bytes, identity context, `equals`/`hashCode`, and `toString`.
- Metadata read via `Connection.getMetaData`.
- `getRowId` by column index and label.
- `setRowId` on `PreparedStatement` and update count.
- Unsupported driver throwing `SQLFeatureNotSupportedException`.
- SQL `NULL` returned as `null`.
- Resources closed with try-with-resources.

### 8.1. Save file `RowIdLifetimeDemo.java`

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.RowId;
import java.sql.RowIdLifetime;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Objects;

public final class RowIdLifetimeDemo {

    enum Scope {
        CURRENT_TRANSACTION,
        SAME_SESSION_AFTER_COMMIT,
        OTHER_SESSION
    }

    static boolean allowed(RowIdLifetime lifetime, Scope scope) {
        return switch (lifetime) {
            case ROWID_VALID_FOREVER -> true;
            case ROWID_VALID_SESSION ->
                    scope != Scope.OTHER_SESSION;
            case ROWID_VALID_TRANSACTION ->
                    scope == Scope.CURRENT_TRANSACTION;
            case ROWID_VALID_OTHER, ROWID_UNSUPPORTED -> false;
        };
    }

    private static int passed;

    static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + name);
        System.out.println("PASS " + name);
        passed++;
    }

    static final class MockRowId implements RowId {
        final String source;
        final String table;
        private final byte[] bytes;

        MockRowId(String source, String table, byte[] bytes) {
            this.source = source;
            this.table = table;
            this.bytes = bytes.clone();
        }

        @Override public byte[] getBytes() {
            return bytes.clone();
        }

        @Override public String toString() {
            return "mock@" + HexFormat.of().formatHex(bytes);
        }

        @Override public boolean equals(Object other) {
            return other instanceof MockRowId x
                    && source.equals(x.source)
                    && table.equals(x.table)
                    && Arrays.equals(bytes, x.bytes);
        }

        @Override public int hashCode() {
            return Objects.hash(
                    source, table, Arrays.hashCode(bytes));
        }
    }

    @SuppressWarnings("unchecked")
    static <T> T create(Class<T> api, InvocationHandler handler) {
        return (T) Proxy.newProxyInstance(
                RowIdLifetimeDemo.class.getClassLoader(),
                new Class<?>[] { api }, handler);
    }

    static final class MiniDb {
        final RowIdLifetime lifetime;
        final MockRowId rid;
        String note = "old";

        MiniDb(RowIdLifetime lifetime, MockRowId rid) {
            this.lifetime = lifetime;
            this.rid = rid;
        }

        DatabaseMetaData meta() {
            return create(DatabaseMetaData.class, (p, m, a) -> {
                if (m.getName().equals("getRowIdLifetime")) {
                    return lifetime;
                }
                throw new SQLFeatureNotSupportedException(m.getName());
            });
        }

        Connection connection() {
            return create(Connection.class, new InvocationHandler() {
                boolean closed;

                @Override
                public Object invoke(
                        Object p, java.lang.reflect.Method m, Object[] a)
                        throws SQLException {
                    return switch (m.getName()) {
                        case "close" -> {
                            closed = true;
                            yield null;
                        }
                        case "isClosed" -> closed;
                        default -> {
                            if (closed) {
                                throw new SQLException("closed handle");
                            }
                            yield switch (m.getName()) {
                                case "getMetaData" -> meta();
                                case "prepareStatement" ->
                                        statement((String) a[0]);
                                default ->
                                        throw new SQLFeatureNotSupportedException(
                                                m.getName());
                            };
                        }
                    };
                }
            });
        }

        ResultSet result(boolean found) {
            return create(ResultSet.class, new InvocationHandler() {
                boolean closed;
                boolean visited;
                boolean onRow;

                @Override
                public Object invoke(
                        Object p, java.lang.reflect.Method m, Object[] a)
                        throws SQLException {
                    return switch (m.getName()) {
                        case "close" -> {
                            closed = true;
                            yield null;
                        }
                        case "isClosed" -> closed;
                        default -> {
                            if (closed) {
                                throw new SQLException("result closed");
                            }
                            yield switch (m.getName()) {
                                case "next" -> {
                                    onRow = !visited && found;
                                    visited = true;
                                    yield onRow;
                                }
                                case "getRowId" -> {
                                    if (!onRow) {
                                        throw new SQLException("no row");
                                    }
                                    if (lifetime
                                            == RowIdLifetime.ROWID_UNSUPPORTED) {
                                        throw new SQLFeatureNotSupportedException(
                                                "ROWID unsupported");
                                    }
                                    Object col = a[0];
                                    if (!(Integer.valueOf(1).equals(col)
                                            || "rid".equals(col))) {
                                        throw new SQLException("unknown column");
                                    }
                                    yield rid;
                                }
                                default ->
                                        throw new SQLFeatureNotSupportedException(
                                                m.getName());
                            };
                        }
                    };
                }
            });
        }

        PreparedStatement statement(String sql) {
            boolean find = sql.equals(
                    "SELECT rid FROM demo WHERE id = ?");
            boolean update = sql.equals(
                    "UPDATE demo SET note = ? WHERE rid = ?");

            if (!find && !update) {
                throw new IllegalArgumentException(
                        "SQL not supported by mock");
            }

            return create(PreparedStatement.class,
                    new InvocationHandler() {
                boolean closed;
                Integer rowPk;
                String newNote;
                RowId whereRid;

                @Override
                public Object invoke(
                        Object p, java.lang.reflect.Method m, Object[] a)
                        throws SQLException {
                    return switch (m.getName()) {
                        case "close" -> {
                            closed = true;
                            yield null;
                        }
                        case "isClosed" -> closed;
                        default -> {
                            if (closed) {
                                throw new SQLException("statement closed");
                            }
                            yield switch (m.getName()) {
                                case "setInt" -> {
                                    if (!find || (Integer) a[0] != 1) {
                                        throw new SQLException(
                                                "wrong parameter");
                                    }
                                    rowPk = (Integer) a[1];
                                    yield null;
                                }
                                case "setString" -> {
                                    if (!update || (Integer) a[0] != 1) {
                                        throw new SQLException(
                                                "wrong parameter");
                                    }
                                    newNote = (String) a[1];
                                    yield null;
                                }
                                case "setRowId" -> {
                                    if (lifetime
                                            == RowIdLifetime.ROWID_UNSUPPORTED) {
                                        throw new SQLFeatureNotSupportedException(
                                                "ROWID unsupported");
                                    }
                                    if (!update || (Integer) a[0] != 2) {
                                        throw new SQLException(
                                                "wrong parameter");
                                    }
                                    whereRid = (RowId) a[1];
                                    yield null;
                                }
                                case "executeQuery" -> {
                                    if (!find || rowPk == null) {
                                        throw new SQLException(
                                                "wrong query state");
                                    }
                                    yield result(rowPk == 7);
                                }
                                case "executeUpdate" -> {
                                    if (!update || newNote == null
                                            || whereRid == null) {
                                        throw new SQLException(
                                                "wrong update state");
                                    }
                                    if (!whereRid.equals(rid)) {
                                        yield 0;
                                    }
                                    note = newNote;
                                    yield 1;
                                }
                                default ->
                                        throw new SQLFeatureNotSupportedException(
                                                m.getName());
                            };
                        }
                    };
                }
            });
        }
    }

    private static final byte[] RAW = {
            0x10, 0x20, 0x30, 0x40
    };

    public static void main(String[] args) throws Exception {
        check("five-lifetimes",
                RowIdLifetime.values().length == 5);

        check("transaction-current",
                allowed(RowIdLifetime.ROWID_VALID_TRANSACTION,
                        Scope.CURRENT_TRANSACTION));
        check("transaction-not-next",
                !allowed(RowIdLifetime.ROWID_VALID_TRANSACTION,
                        Scope.SAME_SESSION_AFTER_COMMIT));
        check("transaction-not-other-session",
                !allowed(RowIdLifetime.ROWID_VALID_TRANSACTION,
                        Scope.OTHER_SESSION));

        check("session-current",
                allowed(RowIdLifetime.ROWID_VALID_SESSION,
                        Scope.CURRENT_TRANSACTION));
        check("session-after-commit",
                allowed(RowIdLifetime.ROWID_VALID_SESSION,
                        Scope.SAME_SESSION_AFTER_COMMIT));
        check("session-not-other-session",
                !allowed(RowIdLifetime.ROWID_VALID_SESSION,
                        Scope.OTHER_SESSION));

        check("forever-other-session",
                allowed(RowIdLifetime.ROWID_VALID_FOREVER,
                        Scope.OTHER_SESSION));
        check("other-not-assumed",
                !allowed(RowIdLifetime.ROWID_VALID_OTHER,
                        Scope.CURRENT_TRANSACTION));
        check("unsupported-not-assumed",
                !allowed(RowIdLifetime.ROWID_UNSUPPORTED,
                        Scope.CURRENT_TRANSACTION));

        MockRowId rid = new MockRowId("source-A", "demo", RAW);
        MockRowId same = new MockRowId("source-A", "demo", RAW);
        MockRowId otherTable =
                new MockRowId("source-A", "elsewhere", RAW);
        MockRowId otherSource =
                new MockRowId("source-B", "demo", RAW);

        check("rowid-hex",
                HexFormat.of().formatHex(rid.getBytes())
                        .equals("10203040"));

        byte[] copy = rid.getBytes();
        copy[0] = 0;
        check("bytes-defensive-copy",
                rid.getBytes()[0] == 0x10);

        check("same-id-equals",
                rid.equals(same)
                && rid.hashCode() == same.hashCode());
        check("different-table-not-equal-in-mock",
                !rid.equals(otherTable));
        check("different-source-not-equal-in-mock",
                !rid.equals(otherSource));
        check("tostring-vendor-specific",
                rid.toString().equals("mock@10203040"));

        MiniDb db = new MiniDb(
                RowIdLifetime.ROWID_VALID_SESSION, rid);

        try (Connection c = db.connection()) {
            RowIdLifetime life =
                    c.getMetaData().getRowIdLifetime();

            check("jdbc-metadata-session",
                    life == RowIdLifetime.ROWID_VALID_SESSION);
            check("metadata-allows-in-scope",
                    allowed(life, Scope.CURRENT_TRANSACTION));

            RowId selected;
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT rid FROM demo WHERE id = ?")) {
                ps.setInt(1, 7);
                try (ResultSet rs = ps.executeQuery()) {
                    check("resultset-has-row", rs.next());
                    selected = rs.getRowId("rid");
                    check("getrowid-by-label",
                            selected.equals(rid));
                    check("getrowid-by-index",
                            rs.getRowId(1).equals(selected));
                    check("resultset-exhausted", !rs.next());
                }
            }

            try (PreparedStatement ps = c.prepareStatement(
                    "UPDATE demo SET note = ? WHERE rid = ?")) {
                ps.setString(1, "new");
                ps.setRowId(2, selected);
                check("bind-rowid-updated-one",
                        ps.executeUpdate() == 1);
            }

            check("updated-record",
                    db.note.equals("new"));

            try (PreparedStatement ps = c.prepareStatement(
                    "UPDATE demo SET note = ? WHERE rid = ?")) {
                ps.setString(1, "not-used");
                ps.setRowId(2, otherSource);
                check("other-source-id-no-match-in-mock",
                        ps.executeUpdate() == 0);
            }
        }

        MiniDb unsupported = new MiniDb(
                RowIdLifetime.ROWID_UNSUPPORTED, rid);

        try (Connection c = unsupported.connection()) {
            check("metadata-unsupported",
                    c.getMetaData().getRowIdLifetime()
                            == RowIdLifetime.ROWID_UNSUPPORTED);

            boolean failedRead = false;
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT rid FROM demo WHERE id = ?")) {
                ps.setInt(1, 7);
                try (ResultSet rs = ps.executeQuery()) {
                    rs.next();
                    try {
                        rs.getRowId(1);
                    } catch (SQLFeatureNotSupportedException expected) {
                        failedRead = true;
                    }
                }
            }
            check("unsupported-getrowid-throws",
                    failedRead);

            boolean failedBind = false;
            try (PreparedStatement ps = c.prepareStatement(
                    "UPDATE demo SET note = ? WHERE rid = ?")) {
                try {
                    ps.setRowId(2, rid);
                } catch (SQLFeatureNotSupportedException expected) {
                    failedBind = true;
                }
            }
            check("unsupported-setrowid-throws",
                    failedBind);
        }

        MiniDb nullable = new MiniDb(
                RowIdLifetime.ROWID_VALID_FOREVER, null);

        try (Connection c = nullable.connection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT rid FROM demo WHERE id = ?")) {
            ps.setInt(1, 7);
            try (ResultSet rs = ps.executeQuery()) {
                rs.next();
                check("sql-null-rowid-is-null",
                        rs.getRowId("rid") == null);
            }
        }

        System.out.println("passed=" + passed);
    }
}
```

### 8.2. Running on JDK 17+

In a terminal at the directory containing `RowIdLifetimeDemo.java`:

```bash
javac --release 17 -encoding UTF-8 RowIdLifetimeDemo.java
java RowIdLifetimeDemo
```

Similar commands work on Windows PowerShell; `-encoding UTF-8` specifies the Java source charset. No database driver or `jdbc:...` configuration is needed.

**Why use dynamic proxies?** Java's `Connection`/`PreparedStatement`/`ResultSet`/`DatabaseMetaData` have many methods. `Proxy.newProxyInstance` with `InvocationHandler` lets the fixture implement only the exact methods used in the lesson. Remaining methods throw `SQLFeatureNotSupportedException`. This is not a real database and does not support arbitrary SQL.

### 8.3. Exact stdout from the verified run

```text
PASS five-lifetimes
PASS transaction-current
PASS transaction-not-next
PASS transaction-not-other-session
PASS session-current
PASS session-after-commit
PASS session-not-other-session
PASS forever-other-session
PASS other-not-assumed
PASS unsupported-not-assumed
PASS rowid-hex
PASS bytes-defensive-copy
PASS same-id-equals
PASS different-table-not-equal-in-mock
PASS different-source-not-equal-in-mock
PASS tostring-vendor-specific
PASS jdbc-metadata-session
PASS metadata-allows-in-scope
PASS resultset-has-row
PASS getrowid-by-label
PASS getrowid-by-index
PASS resultset-exhausted
PASS bind-rowid-updated-one
PASS updated-record
PASS other-source-id-no-match-in-mock
PASS metadata-unsupported
PASS unsupported-getrowid-throws
PASS unsupported-setrowid-throws
PASS sql-null-rowid-is-null
passed=29
```

This fixture suite was compiled with **`javac --release 17`**, executed on **OpenJDK 24**, and produced **29/29 PASS assertions**.

### 8.4. What the tests actually prove

| Group | Test | Meaning |
| --- | --- | --- |
| Enum | `five-lifetimes` | Exactly 5 standard states exist |
| Transaction | `transaction-*` | Do not assume RowId validity after COMMIT or in another session |
| Session | `session-*` | Usable within session, but not guaranteed across another session |
| Forever | `forever-other-session` | Unlimited lifetime per metadata is permitted by policy |
| Unknown/Unsupported | `other-not-assumed`, `unsupported-not-assumed` | Fail-closed when no guarantee boundary exists |
| Bytes | `rowid-hex`, `bytes-defensive-copy` | Mock row ID holds its own bytes and returns defensive copies |
| Identity | `same-id-equals`, `different-*-not-equal-in-mock` | Mock incorporates source and table into equality |
| SQL Metadata | `jdbc-metadata-session` | Read via `Connection.getMetaData().getRowIdLifetime()` |
| SQL ResultSet | `getrowid-by-label/index` | Typed getter has two overloads |
| SQL PreparedStatement | `bind-rowid-updated-one` | Binder accepts RowId and mock updates one row |
| Negative source | `other-source-id-no-match-in-mock` | Mock rejects ID from outside source |
| Unsupported JDBC | `unsupported-getrowid-throws`, `unsupported-setrowid-throws` | `SQLFeatureNotSupportedException` thrown |
| SQL NULL | `sql-null-rowid-is-null` | Getter can return `null` |

**Important:** `MockRowId` intentionally includes `source` and `table` in `equals/hashCode` to help learners see identity context. JDBC **does not require** every driver to embed this info into the object itself. On a real driver, two RowIds from different sources/tables *can be equal* without identifying the same row. Do not turn mock behavior into claims applicable to every database.

Likewise, `MiniDb` does not fully simulate transaction isolation, concurrency, row movement, or physical storage. The tests only verify **correct Java API usage**, not that a specific database supports durable RowIds.

## 9. Real integration example: Oracle ROWID within the same transaction

Oracle Database provides the `ROWID` pseudocolumn in Oracle's SQL dialect, and the Oracle JDBC driver can handle ROWIDs. You can combine `getRowIdLifetime` with an explicit transaction when needing to update by ROWID.

### 9.1. SQL concept

Assume the application has the table:

```sql
CREATE TABLE app_events (
    id NUMBER PRIMARY KEY,
    status VARCHAR2(40) NOT NULL
);
```

**This is illustrative Oracle SQL**, not portable DDL for every database. Conditions for using `ROWID` are an Oracle database, appropriate SQL privileges, and a driver supporting typed ROWID methods.

Reading ROWID:

```sql
SELECT ROWID AS rid
FROM app_events
WHERE id = ?
FOR UPDATE
```

Because `id` is the PK, the query identifies the **logical row** first, while ROWID is used to reference the row within the same transaction. `FOR UPDATE` is used to **lock the row** per Oracle semantics to reduce concurrent update conflicts, not as a way to turn ROWID into a long-term PK.

Update:

```sql
UPDATE app_events
SET status = ?
WHERE ROWID = ?
```

### 9.2. Illustrative JDBC method

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.RowId;
import java.sql.RowIdLifetime;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;

static int updateWithOracleRowId(
        Connection conn, long eventId, String newStatus)
        throws SQLException {

    // Caller owns a live connection and transaction.
    if (conn.getAutoCommit()) {
        throw new SQLException(
                "Explicit transaction required for this example");
    }

    DatabaseMetaData meta = conn.getMetaData();
    RowIdLifetime lifetime = meta.getRowIdLifetime();

    if (lifetime == RowIdLifetime.ROWID_UNSUPPORTED
            || lifetime == RowIdLifetime.ROWID_VALID_OTHER) {
        throw new SQLFeatureNotSupportedException(
                "No guaranteed ROWID lifetime for this operation");
    }

    RowId rid;
    try (PreparedStatement read = conn.prepareStatement(
            "SELECT ROWID AS rid FROM app_events "
            + "WHERE id = ? FOR UPDATE")) {
        read.setLong(1, eventId);

        try (ResultSet rs = read.executeQuery()) {
            if (!rs.next()) {
                return 0;
            }

            rid = rs.getRowId("rid");
            if (rid == null) {
                throw new SQLException("Unexpected null ROWID");
            }
        }
    }

    try (PreparedStatement update = conn.prepareStatement(
            "UPDATE app_events SET status = ? WHERE ROWID = ?")) {
        update.setString(1, newStatus);
        update.setRowId(2, rid);

        int changed = update.executeUpdate();
        if (changed != 1) {
            throw new SQLException(
                    "Expected one row, updated " + changed);
        }
        return changed;
    }
}
```

This is a **Java integration method**, not a standalone program. It requires the Oracle JDBC driver, a `Connection` to an Oracle Database, the `app_events` table, and sample data. Since no Oracle server was run in the fixture, **no specific stdout or DB result is claimed** for this snippet.

**Important regarding ownership:** The method **does not commit, roll back, or close** `conn`. The caller owns the transaction:

```java
// Illustration: caller has a real DataSource and manages the transaction.
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);

    try {
        int changed = updateWithOracleRowId(
                c, 42L, "DONE");
        c.commit();
    } catch (SQLException ex) {
        c.rollback();
        throw ex;
    }
}
```

This is also an illustrative snippet. In applications using a transaction manager/framework, do not manage `commit/rollback/setAutoCommit` manually if the framework owns coordination. Choose proper transaction boundaries and pool reset policies.

### 9.3. Why query using PK first, and only then ROWID?

- The PK `id` is the stable logical identity of the event.
- `SELECT ... FOR UPDATE` locks the row within the same transaction per the SQL dialect.
- `ROWID` is only used as a **short-lived** DB-specific address for the subsequent update operation.
- If the database/driver does not support typed ROWID, falling back to `UPDATE app_events SET status=? WHERE id=?` is usually simpler, more portable, and easier to maintain.

In many CRUD applications, **ROWID is not needed**. Using the PK from the start is easier to understand and less vendor-dependent. RowId is only useful when a clear optimization/driver capability case exists and benchmarks/integration tests demonstrate its benefit.

## 10. PostgreSQL `ctid` and SQLite `rowid` must not be equated with Java RowId

### 10.1. PostgreSQL `ctid`

PostgreSQL has a system column `ctid`, which is the physical location of a **row version** within a table. Current PostgreSQL documentation warns:
- `ctid` can help locate a row version quickly in certain short-lived/internal operations.
- `ctid` changes when a row is **UPDATEd** or moved by `VACUUM FULL`.
- Therefore, **do not use `ctid` as a long-term row identifier**; use a primary key instead.

PostgreSQL SQL example:

```sql
SELECT ctid, id FROM app_events WHERE id = ?;
```

This is an illustrative PostgreSQL query. **Do not claim** pgJDBC `ResultSet.getRowId("ctid")` will return a valid `java.sql.RowId`; `ctid` has PostgreSQL-specific type/semantics, not proof that JDBC SQL `ROWID` is supported.

If you use pgJDBC, inspect the real driver's metadata and use the APIs documented by the driver for system columns; for durable business logic, **use a PK**.

### 10.2. SQLite `rowid`

SQLite has a `rowid` concept associated with certain table kinds. It has **SQLite-specific** semantics and is not automatically equivalent to `java.sql.RowId` across all SQLite JDBC drivers. In particular, `WITHOUT ROWID` tables do not use the standard `rowid` model.

If a SQLite schema uses `INTEGER PRIMARY KEY`, its relationship to SQLite rowid follows specific SQLite rules. With Java, the appropriate access path is usually via the numeric key per driver/schema, rather than forcing `RowId` if the JDBC driver lacks typed API support.

### 10.3. Oracle `ROWID` and SQL ROWID support

Oracle is a clear example of a ROWID pseudocolumn and Java RowId mapping, yet even in Oracle:
- Specific table types/features and row movement can affect usage.
- Lifetime, transactions, and driver behavior must be checked.
- `ROWID` should not replace primary keys in public APIs/business entities.
- `toString()` must not be treated as a portable SQL literal.

**General rule:** SQL having a keyword/variant named "rowid" ≠ the JDBC driver supporting `RowId` typed methods. Trust only what metadata and the driver API actually provide.

## 11. Why is checking metadata alone not enough?

`DatabaseMetaData.getRowIdLifetime()` reports capability/lifetime **at the data source level**; it does not automatically guarantee:

- Every table has a selectable SQL ROWID column.
- Every pseudo-column maps to `Types.ROWID`.
- A specific query is validly converted by the driver via `ResultSet.getRowId`.
- `PreparedStatement.setRowId` supports the exact parameter/SQL statement.
- The row has not been deleted/moved or changed transaction visibility.
- The user has SELECT/UPDATE privileges.
- The same `RowId` can be used across connections/pool sessions under application policy.

Therefore, perform **two layers of checks**:

1. **Capability/lifetime check:** `conn.getMetaData().getRowIdLifetime()` and a policy suited to the usage scope.
2. **Feature integration check:** SELECT a real ROWID column, read via `getRowId`, bind via `setRowId`, and confirm affected rows/data per schema & driver.

If metadata returns `ROWID_VALID_OTHER`, do not invent a safe threshold. If it returns `ROWID_UNSUPPORTED`, halt the RowId path and use the primary key. If an API throws `SQLFeatureNotSupportedException`, do not attempt to convert bytes/strings using undocumented tricks.

### Errors and exceptions

| Situation | Possible error | How to handle |
| --- | --- | --- |
| Metadata query fails | `SQLException` | Log diagnostics and handle DB connection/error |
| RowId method unsupported by driver | `SQLFeatureNotSupportedException` | Switch to PK/fallback if available |
| Wrong column label/index | `SQLException` | Verify SELECT/`AS` alias |
| ResultSet cursor not on a valid row | `SQLException` | Read only after `rs.next()` |
| SQL NULL | `getRowId` returns `null` | Handle explicitly; never invoke methods on null |
| RowId expired or row vanished | Update count 0 or DB exception | Do not retry endlessly; follow PK/transaction policy |
| Wrong driver/SQL dialect used | SQL syntax/type conversion error | Design a vendor-specific adapter |
| Connection already closed | `SQLException` | Do not hold RowId/ResultSet out of scope |
| Using RowId from a different source/table | May not identify the intended row | Enforce source/table context checks |
| Concurrency conflict | Wrong update count, lock/deadlock/timeout | Transaction/optimistic locking/retry policy |

## 12. Design pattern: prefer PK, treat RowId as an optimization/capability

For ordinary entities, querying by PK is the default:

```java
try (PreparedStatement ps = conn.prepareStatement(
        "UPDATE app_events SET status = ? WHERE id = ?")) {
    ps.setString(1, newStatus);
    ps.setLong(2, eventId);
    int changed = ps.executeUpdate();
}
```

This is an **illustrative snippet** in scope with `conn`, `eventId`, and `newStatus`, applying when the schema has `id` as PK. It needs no RowId API and is more portable across databases.

Consider RowId only when:
- The database/driver explicitly supports the type.
- The application has a measured need for the feature/optimization.
- The validity scope is guaranteed by metadata and the workflow.
- The SQL query/driver has been tested in practice.
- The product has a fallback plan when the database does not support it.
- Access does not violate privileges/transactions/pool semantics.

### Adapter to avoid scattering vendor SQL

You can define an interface in the persistence layer:

```java
interface RowLocator {
    int updateStatus(long id, String status)
            throws java.sql.SQLException;
}
```

This is an illustrative interface containing no implementation. An Oracle adapter can optimize using RowId within one transaction, while a generic adapter uses PK. Business code only calls methods on the interface rather than embedding vendor-specific ROWID SQL everywhere.

### Protecting optimistic concurrency

If data is modified concurrently and the product requires preventing lost updates from overwriting someone else's changes, using RowId alone **is not enough**. Use a version column or condition `WHERE id=? AND version=?`, inspect affected rows, and apply domain retry/collision policies.

RowId describes a DB-level address/identifier; it **does not replace locks or optimistic version checks**.

## 13. Integration testing by database/driver

| Test case | Action | Expectation |
| --- | --- | --- |
| Metadata | `getRowIdLifetime()` | One of five enum values, handled per policy |
| Unsupported | `ROWID_UNSUPPORTED` | Do not force `getRowId`/`setRowId` |
| Unknown | `ROWID_VALID_OTHER` | Do not assume valid across COMMIT |
| Transaction lifetime | Read + bind in same transaction | Treat only that scope as guaranteed |
| Session lifetime | Same session across commit | Meets minimum guarantee if row remains |
| Cross-session | New connection from pool | Do not trust `SESSION` RowId across borrowed handles |
| Forever | Use across appropriate boundary | Still verify same source/table and row existence |
| Oracle typed SELECT | `SELECT ROWID AS rid ...` | `getRowId("rid")` non-null when row exists |
| Oracle typed bind | `setRowId(2,rid)` | Correct update count |
| SQL NULL | `ResultSet.getRowId(...)` | Returns `null` |
| Driver not supported | get/set methods | `SQLFeatureNotSupportedException` |
| Wrong column | `getRowId("missing")` | `SQLException`, not silent |
| Different table/source | Compare RowIds with different context | Do not infer identity solely from equals/bytes |
| Delete/update/move | Alter row between points in time | Behavior verified per database semantics |
| Pool release/reborrow | Close Connection A, borrow B | Do not assume same physical session |
| Database restore/migration | IDs from old environment | Never reuse as business PKs |
| Security | Do not log raw IDs/connection secrets | Log only authorized diagnostics |
| SQL dialect | PostgreSQL/SQLite/Oracle | Do not equate `ctid`/`rowid` = JDBC `RowId` |
| Isolation | Concurrent writers | Check locks/version/update count |
| Driver upgrade | Change JDBC driver/JDK | Re-run capability/feature tests |

**Do not treat fake tests as "production proof".** Pure Java tests with 29 PASS prove you use the Java API and policies properly; integration tests with a real database prove the driver supports SQL ROWID with your schema/SQL and workflow.

### Invariant tests for RowId

For two RowIds issued by the driver in the **same table, same data source, and still valid**:
- `a.equals(b)` true → they represent the same ROWID per Javadoc.
- `a.equals(b)` true → `a.hashCode() == b.hashCode()` per Java equality contract.
- Do not use byte equality or `toString()` equality **alone** to infer the same row across sources/tables.

For RowIds from different sources/tables, there is no portable assumption of global uniqueness.

## 14. Security, performance, and operational notes

**Do not turn RowId into a user-facing secret or access token.** A database identifier does not replace authorization. Every query using RowId must still enforce user/tenant permissions and server policies.

**Do not store RowId in long-term caches** unless there is an explicit contract: lifetime scope, database/table identity, invalidation, row movement, and record deletion. Caching by business PK is safer and more portable.

**Never pass `RowId.toString()` into SQL via string concatenation.** Use `PreparedStatement.setRowId` when supported; otherwise, use PK or documented vendor APIs. String concatenation is both non-portable and unsafe against injection.

**Do not adopt RowId as a default optimization.** Querying by indexed PK is already optimal and simple. Any ROWID advantage must be proven on a real database via profiling, not simply because it sounds like a "physical address".

**Do not pass RowId between microservices as a global identifier.** If two systems use different databases/schemas/tables, RowIds share no identity contract; use event IDs/PKs/UUIDs per schema.

**Keep transactions short** if a workflow requires same-transaction RowId. Long transactions and locking can hurt concurrency/performance.

**Watch out for connection pools.** `ROWID_VALID_SESSION` does not mean two `DataSource.getConnection()` calls are guaranteed to share the same physical session. Returning a connection to the pool ends the application's scope.

**If RowIdLifetime is OTHER**, always record an indeterminate state rather than arbitrarily mapping it to "FOREVER" or "SESSION". Only enable the feature if vendor/DB docs give an explicit contract and integration tests are strong.

## 15. Common mistakes to avoid

**1. Treating RowId as an always-stable primary key.**  
Wrong. RowId is a SQL row locator governed by the driver/data source; PKs are normally the durable logical identity.

**2. Skipping `DatabaseMetaData.getRowIdLifetime()` before use.**  
Wrong when workflows depend on lifetime; capability detection and handling for all 5 enum values are required.

**3. Thinking `ROWID_VALID_TRANSACTION` means RowId definitely expires right after COMMIT.**  
No. It guarantees **at least** the transaction, making no commitment beyond.

**4. Thinking `ROWID_VALID_SESSION` remains valid across every connection from the same pool.**  
No. Borrowed logical handles are not guaranteed to share the same physical session.

**5. Treating `ROWID_VALID_FOREVER` like a permanent business entity PK.**  
No. It does not prevent row deletion, source/table mismatches, or concurrency issues.

**6. Treating `ROWID_VALID_OTHER` as equivalent to `FOREVER`.**  
No. It is an **indeterminate** lifetime. A conservative policy should not accept it by default.

**7. Calling `getRowId` on any ResultSet even when the query selects no ROWID.**  
Wrong. You must explicitly select the database's ROWID column/pseudocolumn.

**8. Confusing `ResultSet.getRow()` with `ResultSet.getRowId()`.**  
One is the cursor position; the other is the typed SQL ROWID value.

**9. Concatenating `RowId.toString()` into a SQL literal.**  
Not portable; Javadoc does not guarantee it is a SQL literal. Use typed `setRowId`.

**10. Assuming `RowId.getBytes()` always has the same length or equals UTF-8 `toString`.**  
Wrong. Byte representation and length are determined by the driver.

**11. Comparing two RowIds from two data sources and concluding they match the same row.**  
Javadoc warns they **can be equal** yet refer to different rows; always check source/table/lifetime.

**12. Not handling `null` from `getRowId`.**  
SQL NULL can become Java `null`.

**13. Not handling `SQLFeatureNotSupportedException`.**  
An API existing in JDBC does not force every driver to support the method.

**14. Holding a RowId in a queue/event message for days when only session lifetime exists.**  
No guarantee exists. Use a business PK.

**15. Using PostgreSQL `ctid` as a long-term row identifier.**  
PostgreSQL docs clearly state `ctid` changes on UPDATE/move and is not a PK.

**16. Treating SQLite `rowid` as a `java.sql.RowId` object on every JDBC driver.**  
No. SQLite semantics and JDBC driver support are two separate contracts.

**17. Not checking the affected row count when UPDATEing by RowId.**  
It may update 0 rows because the row vanished or did not match; validate against expectations.

**18. Thinking metadata status alone proves the SQL update runs.**  
Not enough. Dialect, privileges, column mapping, driver support, and transaction state still apply.

**19. Using RowId to bypass tenant filtering/authorization.**  
Wrong. An identifier is not access permission; user/tenant scope and SQL policies are still needed.

**20. Neglecting transaction and connection lifecycles.**  
RowId lifetime depends on transaction/session; try-with-resources and commit/rollback must be explicit.

## 16. Self-check questions

**1. What does `java.sql.RowId` represent?**  
The Java mapping of SQL ROWID, a form of row address whose logical/physical meaning is decided by the data source.

**2. What is the standard method to check how long RowId remains valid?**  
`connection.getMetaData().getRowIdLifetime()`.

**3. How many values does the `RowIdLifetime` enum have?**  
Five: `ROWID_UNSUPPORTED`, `ROWID_VALID_OTHER`, `ROWID_VALID_TRANSACTION`, `ROWID_VALID_SESSION`, and `ROWID_VALID_FOREVER`.

**4. Does `ROWID_VALID_TRANSACTION` mean RowId only exists until COMMIT and definitely becomes invalid afterward?**  
No. It guarantees **at least** within the transaction, with no commitment afterward.

**5. Is `ROWID_VALID_SESSION` guaranteed across a new connection from the pool?**  
No. The connection pool may assign a different physical session.

**6. Does `ROWID_VALID_FOREVER` guarantee a row cannot be deleted?**  
No. It describes RowId validity from the data source, without guaranteeing the row persists or replacing PKs.

**7. How does `getRowId("rid")` differ from `getRow()`?**  
`getRowId` reads the SQL ROWID value; `getRow` returns the cursor's row number.

**8. What Java value does SQL NULL in a ROWID column return?**  
`null` per `ResultSet.getRowId`.

**9. Is `setRowId` portable across every JDBC driver?**  
The method is standard JDBC, but a driver may not support it and may throw `SQLFeatureNotSupportedException`.

**10. Can you construct SQL using `rowId.toString()`?**  
You should not. Its format is not guaranteed to be a ROWID SQL literal; bind via `setRowId`.

**11. Does equality of two RowIds from different tables prove they point to the same row?**  
No. Javadoc requires checking same table, same data source, and still valid.

**12. Is PostgreSQL `ctid` a durable key?**  
No. It describes the physical row version location, changing on UPDATE or move.

**13. If metadata returns `ROWID_VALID_OTHER`, how should it be handled by default?**  
Do not infer a standard lifetime automatically; fall back to PK or require an explicit vendor contract.

**14. Why test on a real database after a JDK-only demo gets 29 PASS?**  
Because the mock only proves Java API behavior; a real database involves drivers, SQL dialects, table mappings, transactions/isolation, and permissions.

**15. When should you choose a PK instead of RowId?**  
When data needs logical identity, durability, persistence across sessions/services, or portability; it is the sound default for most CRUD.

## 17. Authoritative current references

- [Oracle Java SE 26 — `java.sql.RowId`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/RowId.html): definition of ROWID, bytes/strings, and `equals` caveats on source/table/lifetime.
- [Oracle Java SE 26 — `java.sql.RowIdLifetime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/RowIdLifetime.html): five enum values and minimum validity.
- [Oracle Java SE 26 — `java.sql.DatabaseMetaData`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DatabaseMetaData.html): `getRowIdLifetime()` and database capability metadata.
- [Oracle Java SE 26 — `java.sql.ResultSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getRowId(int/String)`, cursor, and SQL NULL.
- [Oracle Java SE 26 — `java.sql.PreparedStatement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setRowId(int, RowId)` and `SQLFeatureNotSupportedException`.
- [Oracle Java SE 26 — `java.sql.Connection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): connections, transactions, lifetime/close.
- [Oracle Java SE 26 — `java.sql.SQLFeatureNotSupportedException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): method unsupported by driver.
- [Oracle Java SE 26 — `java.sql.Types`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Types.html): SQL type code `ROWID` if driver returns matching type metadata.
- [Oracle Database 26 JDBC — `oracle.sql.ROWID`](https://docs.oracle.com/en/database/oracle/oracle-database/26/jajdb/oracle/sql/ROWID.html): Oracle driver's ROWID mapping; a specific implementation, not synonymous with the whole standard.
- [Oracle JDBC FAQ](https://www.oracle.com/database/technologies/faq-jdbc.html): how the Oracle driver exposes ROWID in ResultSet and bind operations.
- [PostgreSQL 18 — System Columns, `ctid`](https://www.postgresql.org/docs/current/ddl-system-columns.html): `ctid` is the row version location, changing on UPDATE/`VACUUM FULL`; primary keys are for logical identity.

**Key takeaway:** `RowIdLifetime` answers "within what scope does the data source guarantee **at a minimum** that RowId stays valid?", not "is this a permanent primary key?". Check metadata, operate with `getRowId/setRowId` when supported, stay within the same source/table and proper transaction/session, verify update counts, and prefer **primary keys** for long-term business identity.
