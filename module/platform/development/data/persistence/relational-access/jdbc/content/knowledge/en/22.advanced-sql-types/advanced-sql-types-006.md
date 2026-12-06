# Understanding the Role of Ref and RowId When Supported by the DBMS

JDBC provides two types less common than `INTEGER`, `VARCHAR`, or `TIMESTAMP`: `java.sql.Ref` and `java.sql.RowId`. Both may look like "an identifier to look up data again", yet they represent **two different concepts**. `Ref` is a SQL reference to a **structured-type object** in an object-relational model; `RowId` is a **DBMS-assigned row identifier/locator**. Both are useful only when the database and JDBC driver actually support them.

In the **Advanced SQL Types** chapter of the **JDBC** module, the goal is to recognize when to use `ResultSet.getRef()`, `PreparedStatement.setRef()`, `ResultSet.getRowId()`, and `PreparedStatement.setRowId()`; how to check `DatabaseMetaData.getRowIdLifetime()`; limits around transactions, lifecycles, security, and cross-DB portability; and why **standard primary keys and foreign keys remain the default choice** for most CRUD operations.

This lesson uses standard JDBC APIs, `DataSource`, `PreparedStatement`, and `ResultSet`. SQL examples rely on Oracle-style syntax where needed to illustrate `REF`/`ROWID`, since many DBMSs such as PostgreSQL, MySQL, and SQLite lack an equivalent model in JDBC in the same form. **Database-specific syntax or features must be verified on the active driver and version**, never inferred merely from the presence of a Java interface.

## 1. Quick Comparison Between SQL REF and ROWID

| Criterion | SQL `REF` / `java.sql.Ref` | SQL `ROWID` / `java.sql.RowId` |
| --- | --- | --- |
| Points to | A **structured-type SQL object** value in an object-relational system | A row according to the DB's internal locator/identifier mechanism |
| Purpose | Holds and dereferences a pointer to a typed SQL object | Re-locates a row by an internal identifier when permitted by the DB |
| Java representation | `Ref.getBaseTypeName()`, `getObject()`, `setObject()` | `RowId.getBytes()`, opaque value represented by the driver |
| Reading via JDBC | `ResultSet.getRef(...)` | `ResultSet.getRowId(...)` |
| Binding parameters | `PreparedStatement.setRef(...)` | `PreparedStatement.setRowId(...)` |
| JDBC type | `Types.REF` | `Types.ROWID` |
| Lifecycle | Depends on object structure and DB rules | `DatabaseMetaData.getRowIdLifetime()` reports validity duration |
| Replaces foreign/primary keys? | Not a portable replacement for foreign keys | Should not be treated as a durable business primary key |
| Prevalence | Mainly in certain object-relational DBs | DB-specific; creation and stability vary |

Easily confused names:

- `java.sql.Ref` **is not** `java.lang.ref.Reference`, `WeakReference`, a JVM object reference, or a variable holding a memory address.
- `java.sql.Ref` **is not** `REF_CURSOR` used to return cursors/result sets from stored procedures. `DatabaseMetaData.supportsRefCursors()` refers to **ref cursors**, not proof that the DB supports SQL `REF` columns.
- `RowId` **is not** `ResultSet.getRow()`. `getRow()` returns the row number *within the current cursor*, whereas `getRowId()` returns a DB/driver-supplied identifier.
- A primary key column such as `customer_id = 42` is a **schema-level data identifier**; it differs from the DBMS's internal RowId.

## 2. Ref: A Typed SQL Reference to a Structured Object

In object-relational SQL, a database may allow defining a structured type, creating objects of that type, and storing **typed references** to those objects. This differs from storing `customer_id BIGINT` to reference a regular `customers` table.

Compare the two modeling approaches:

```text
Standard relational model:
orders.customer_id -> customers.id         (FOREIGN KEY)

Object-relational model when supported by DB:
order_links.customer_ref -> SQL object of type CUSTOMER_OBJECT (REF)
```

Example syntax *illustrating Oracle*, not portable SQL that runs unchanged across all DBs:

```sql
CREATE TYPE customer_object AS OBJECT (
    customer_id NUMBER,
    full_name   VARCHAR2(120)
);
/

CREATE TABLE customer_objects OF customer_object (
    PRIMARY KEY (customer_id)
);

CREATE TABLE customer_links (
    link_id      NUMBER PRIMARY KEY,
    customer_ref REF customer_object SCOPE IS customer_objects
);
```

Here `customer_ref` carries SQL `REF` semantics pointing to the target object type. Dereferencing (e.g., `DEREF(...)` syntax on supporting DBs) can access the referenced object's value. The SQL above depends on Oracle's object-table feature, privileges to create types/objects, and SQL tools handling `/`; adjust DDL for other tools or DBs.

Meanwhile, a standard relational schema typically expresses the same requirement more simply:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE order_links (
    link_id BIGINT PRIMARY KEY,
    customer_id BIGINT REFERENCES customers(id)
);
```

This foreign key has broader support and simplifies constraint management, backups, migrations, schema evolution, and cross-service integration. **Do not create SQL REF merely because Java has `Ref`**; require a concrete object-relational modeling need and a verified DB/driver.

## 3. Key Methods of `java.sql.Ref`

`Ref` is an interface in the `java.sql` package. Key methods:

| Method | Role | Notes |
| --- | --- | --- |
| `getBaseTypeName()` | Returns the referenced structured SQL type name | May include schema name per DB/driver convention |
| `getObject()` | Retrieves the Java representation of the SQL object `Ref` points to | Result is often `Struct` or a mapped Java class; depends on driver and type map |
| `getObject(Map<String, Class<?>> map)` | Retrieves the object using a supplied SQL-type-to-Java mapping | Useful only when the driver supports custom type mapping |
| `setObject(Object value)` | Requests updating the referenced structured object value | Has DB-dependent effects; **should not** be called casually like a plain Java setter |

Related APIs:

- `ResultSet.getRef(int columnIndex)` and `getRef(String columnLabel)` read a `REF` value from a result.
- `CallableStatement.getRef(...)` can be used with stored-procedure parameters when supported by the driver.
- `PreparedStatement.setRef(int parameterIndex, Ref value)` binds a reference to a SQL parameter.
- `ResultSet.getObject(...)` may be used by a driver to supply another object; for explicit `Ref` semantics, call `getRef(...)` on an actual SQL `REF` column.
- `PreparedStatement.setNull(index, Types.REF)` represents SQL `NULL` for a `REF` parameter, provided the DB/driver supports that column and binding.

`Ref.getObject()` may require a database round-trip to fetch the target object; it can throw `SQLException` due to privileges, modified/deleted target objects, connection failures, or unsupported operations. Thus, **reading a `Ref` does not mean the target object's data has already been loaded**. Never loop over a thousand references calling `getObject()` per item without measuring actual round-trips.

To convert a Java value into a SQL structured object, JDBC also provides `java.sql.Struct` and `Connection.createStruct(typeName, attributes)` on supporting drivers. **`Struct` and `Ref` are not the same**: `Struct` represents a structured value, while `Ref` represents a reference to a structured value. Creating a `Struct` does not automatically create a valid `Ref` to an object in the database.

## 4. Reading a REF via DataSource, PreparedStatement, and ResultSet

Suppose the DB provides `customer_links(link_id, customer_ref)` as shown earlier. The example below distinguishes **row not found**, **row found with NULL REF column**, and **non-null REF**.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Ref;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerRefReader {
    private CustomerRefReader() {}

    public record RefSummary(
            boolean sqlNull, String referencedSqlType, String javaObjectType) {}

    public static Optional<RefSummary> inspect(
            DataSource source, long linkId) throws SQLException {
        String sql = """
                SELECT customer_ref
                FROM customer_links
                WHERE link_id = ?
                """;

        try (Connection con = source.getConnection();
             PreparedStatement ps = con.prepareStatement(sql)) {
            ps.setLong(1, linkId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty(); // No row found.
                }

                Ref ref = rs.getRef("customer_ref");
                if (ref == null) {
                    return Optional.of(new RefSummary(true, null, null));
                }

                String sqlTypeName = ref.getBaseTypeName();
                Object referencedObject = ref.getObject();
                String javaTypeName = referencedObject == null
                        ? null : referencedObject.getClass().getName();

                return Optional.of(new RefSummary(
                        false, sqlTypeName, javaTypeName));
            }
        }
    }
}
```

The method uses Java 17+ and `Optional<RefSummary>` to **avoid conflating** a missing row with a SQL `NULL` column. When `Ref` is non-null yet `getObject()` returns null (or throws `SQLException`), the code does not assume a valid target object exists. Existence/dangling-reference rules must follow the DB and business requirements.

**Preconditions for this example:**

- SQL `REF` and the `SELECT` query run only on DBs supporting that model; many drivers throw `SQLFeatureNotSupportedException` or `SQLException`.
- `getRef()` and `getObject()` execute while the connection remains open; never store a `Ref` for a later request assuming it can be dereferenced across another connection or transaction.
- If the application only needs `customer_id` and `full_name`, a `SELECT JOIN` based on foreign keys is usually more portable and predictable in cost.
- Do not log target object contents arbitrarily as they may contain sensitive data; the example logs only the Java class name for technical observation.

### When `getObject()` Returns a `Struct`

On some drivers, the returned value may be `java.sql.Struct`:

```java
Object value = ref.getObject();
if (value instanceof java.sql.Struct struct) {
    String sqlType = struct.getSQLTypeName();
    Object[] attributes = struct.getAttributes();
    // Attribute order and types match the structured SQL type definition.
}
```

To extract structured attributes into business types, use a dedicated mapper matching type name and attribute order, check `NULL`, and test the driver/type map. Do not cast every `Ref.getObject()` directly to `Struct`: custom type mappings may return another Java object, and driver support varies.

## 5. Binding and Updating REF: Connection and Reference Must Be Compatible

Once the application has a valid `Ref`, it can use `PreparedStatement.setRef(...)` to write that reference into **a compatible REF column**, such as changing the linked customer in an object-relational table:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Ref;
import java.sql.SQLException;
import java.sql.Types;

public static int updateCustomerRef(
        Connection con, long linkId, Ref newRef) throws SQLException {

    String sql = "UPDATE customer_links "
               + "SET customer_ref = ? WHERE link_id = ?";

    try (PreparedStatement ps = con.prepareStatement(sql)) {
        if (newRef == null) {
            ps.setNull(1, Types.REF);
        } else {
            ps.setRef(1, newRef);
        }
        ps.setLong(2, linkId);
        return ps.executeUpdate();
    }
}
```

This is an **illustrative method** to place inside a Java class; the caller is responsible for closing `Connection` and calling `commit()/rollback()`. Do not apply `setRef` to a `BIGINT` foreign-key column, since SQL `REF` and numeric foreign keys are distinct types.

Do not assume a `Ref` obtained from **connection A** can be bound on **connection B** or moved to another database. Compatibility depends on the driver, matching SQL object type, and reference lifecycle. The safe strategy is operating on the same connection/transaction when possible, testing in practice, or re-querying by business key instead of retaining `Ref` objects long-term.

`Ref.setObject(...)` differs from `PreparedStatement.setRef(...)`: one requests replacing the referenced structured object's value, while the other binds the **reference value** as a SQL statement parameter. Never call `setObject` to silently alter target data when you only mean to change a relationship; use explicit SQL statements and transactions with clear semantics.

## 6. RowId: A Database-Provided Row Identifier

`java.sql.RowId` represents SQL `ROWID`, an **opaque** value generated and interpreted by the DB/driver. It may be implemented using physical location, storage layout, or another internal identifier; applications must never infer its structure from the name `ROWID`.

In some DBs, RowId helps quickly re-locate a known row without redesigning search queries, though this is a product-dependent capability. It differs from:

- **Primary key:** carries stable schema/application meaning and is normally used for relationships, REST APIs, events, and reporting.
- **Offset or row number:** position in a `ResultSet` can shift if underlying data changes or `ORDER BY` differs.
- **External ID:** RowId should not by default be serialized to JSON, placed in URLs, cached long-term, or sent in messages across services.

Typical API:

```java
RowId rowId = rs.getRowId("rid");         // Fetch value from an appropriate ROWID column.
byte[] opaqueBytes = rowId.getBytes();   // Driver-defined binary data.
ps.setRowId(1, rowId);                   // Bind to a compatible ROWID parameter.
```

`getBytes()` **does not produce a cross-DB interchange format**. Never arbitrarily convert the byte array to a string, alter bytes expecting a valid RowId, or treat `toString()` as a durable format. For a `NULL` RowId, `getRowId()` may return `null`; check before calling `getBytes()`.

## 7. Checking Lifecycle via `DatabaseMetaData.getRowIdLifetime()`

JDBC provides an important indicator: `Connection.getMetaData().getRowIdLifetime()`, returning the `java.sql.RowIdLifetime` enum.

| Value | Meaning at JDBC Interface Level | Design Implication |
| --- | --- | --- |
| `ROWID_UNSUPPORTED` | DB/driver does not support RowId | Do not rely on `getRowId()/setRowId()` as a required feature |
| `ROWID_VALID_TRANSACTION` | RowId is valid within the transaction | Do not assume reuse after `commit()` or `rollback()` |
| `ROWID_VALID_SESSION` | RowId is valid within the session | Do not carry RowId across different connections/sessions |
| `ROWID_VALID_FOREVER` | RowId is reported to have long-term stability | Still consider row deletion, movement, reorganization, and DB policies; never make it a business ID |
| `ROWID_VALID_OTHER` | DB has custom lifetime rules | Read vendor documentation and test before storing/reusing |

Example checking the capability:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.RowIdLifetime;
import java.sql.SQLException;
import javax.sql.DataSource;

public static RowIdLifetime inspectRowIdLifetime(
        DataSource source) throws SQLException {
    try (Connection con = source.getConnection()) {
        DatabaseMetaData meta = con.getMetaData();
        return meta.getRowIdLifetime();
    }
}
```

`ROWID_VALID_FOREVER` is an informational hint reported by the driver, **not a guarantee that RowId is an immutable primary key for every business need**. Deleted or reorganized rows follow DB-specific rules, and there is no guarantee RowId from DB A is compatible with DB B.

Especially with connection pools, consecutive calls to `dataSource.getConnection()` may return **different physical sessions**. If metadata reports `ROWID_VALID_SESSION`, do not store a RowId for arbitrary reuse in a later request on a new logical connection. If it reports `ROWID_VALID_TRANSACTION`, strictly confine it to the current transaction.

## 8. RowId Example with Oracle ROWID Syntax

Databases differ in how RowId is queried. The following SQL is an **Oracle syntax example** (`ROWID` pseudo-column):

```sql
SELECT ROWID AS rid, id, full_name
FROM customers
WHERE id = ?;

SELECT full_name
FROM customers
WHERE ROWID = ?;
```

The Java example below deliberately **accepts a connection inside a caller-managed transaction**; it reads a RowId and reuses that same RowId on the **same connection**. This avoids the misconception that a RowId read in one transaction remains valid indefinitely:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.RowId;
import java.sql.RowIdLifetime;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Optional;

public final class CustomerRowIdReader {
    private CustomerRowIdReader() {}

    public static Optional<String> findNameInCurrentTransaction(
            Connection con, long customerId) throws SQLException {

        if (con.getAutoCommit()) {
            throw new IllegalStateException(
                    "Caller must manage a transaction on this connection");
        }
        RowIdLifetime lifetime = con.getMetaData().getRowIdLifetime();
        if (lifetime == RowIdLifetime.ROWID_UNSUPPORTED) {
            throw new SQLFeatureNotSupportedException(
                    "Driver does not support SQL ROWID");
        }

        RowId rid;
        String findRowId = "SELECT ROWID AS rid FROM customers WHERE id = ?";
        try (PreparedStatement ps = con.prepareStatement(findRowId)) {
            ps.setLong(1, customerId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                rid = rs.getRowId("rid");
                if (rid == null) {
                    throw new SQLException("ROWID must not be NULL for this row");
                }
            }
        }

        String findByRowId = "SELECT full_name FROM customers WHERE ROWID = ?";
        try (PreparedStatement ps = con.prepareStatement(findByRowId)) {
            ps.setRowId(1, rid);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    // RowId no longer locates the row per DB contract.
                    return Optional.empty();
                }
                return Optional.ofNullable(rs.getString("full_name"));
            }
        }
    }
}
```

**Conditions to run this example:** the DB provides a `ROWID` pseudo-column and the driver supports `getRowId()/setRowId()` on that expression/column. `DatabaseMetaData.getRowIdLifetime()` is only an **initial signal**; many vendor/version combinations still impose specific limits on RowId binding or SQL usage. The caller must start a transaction (e.g., `setAutoCommit(false)`), manage `commit/rollback`, restore state, and close the connection. Since the method only reads, if the sole goal is fetching `full_name` by `customerId`, the simplest approach remains **a single `SELECT full_name WHERE id = ?`**.

Do not treat `Optional.empty()` from a RowId lookup as proof that a record was deleted if metadata or the driver allows RowIds to expire. When you must distinguish "row does not exist" from "RowId is no longer valid", return an explicit status result type and re-query by primary key to verify.

## 9. When Is RowId Useful, and Why Is It Usually Not a Business Key?

Some applications may use RowId within a **short-lived, same-DB, same-session/transaction** scope when supported by the driver and a row has already been identified:

- Re-fetching a row via a DB-provided locator within a verified internal workflow.
- Optimizing a vendor-recommended access path **after benchmarking** against primary-key index lookups.
- Interacting with DB features where RowId is part of the SQL protocol or administrative tooling provided.

However, RowId is unsuitable as:

- An order or customer ID returned by a REST API.
- A foreign key in standard relational business tables.
- A key exchanged between two different databases.
- A long-term cache key or durable event ID without explicit vendor guarantees.
- Proof of authorization: anyone holding a RowId must still pass access control and tenant checks.

Dangerous example:

```java
// Never expose an opaque RowId in APIs as a business ID:
String publicCustomerId = rowId.toString();
```

Even if RowId yields a readable string on DB A, migrating to DB B, moving data, or upgrading drivers can alter its representation. RowId also carries no ownership or record-version information.

## 10. Common Alternative: Primary Keys and Conditional Updates

When the problem is "update the exact row that was read", the highly portable solution is a **primary key** combined with version control when concurrent writes occur.

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    display_name VARCHAR(120),
    version BIGINT NOT NULL DEFAULT 0
);
```

Optimistic locking example using parameterized SQL:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CustomerUpdater {
    private CustomerUpdater() {}

    public static boolean renameIfUnchanged(
            DataSource source,
            long customerId,
            long expectedVersion,
            String displayName) throws SQLException {

        String sql = """
                UPDATE customers
                SET display_name = ?, version = version + 1
                WHERE id = ? AND version = ?
                """;

        try (Connection con = source.getConnection();
             PreparedStatement ps = con.prepareStatement(sql)) {
            ps.setString(1, displayName);
            ps.setLong(2, customerId);
            ps.setLong(3, expectedVersion);
            return ps.executeUpdate() == 1;
        }
    }
}
```

Returning `false` means the update did not affect exactly one row: either the record does not exist or `version` changed; if the caller must distinguish those cases, run a follow-up query per business contract. This handles **lost updates** explicitly without relying on RowId lifetimes. For multi-step operations, wrap related SQL statements in a transaction managed with `Connection.setAutoCommit(false)`, `commit()`, and `rollback()`.

To link two tables, use `FOREIGN KEY`. To pass IDs across services, use a stable business identifier (such as a UUID or managed primary key), never `Ref` objects or `RowId` bytes.

## 11. Checking SQL Type and Driver Support

`DatabaseMetaData.getRowIdLifetime()` is the dedicated check for RowId. For SQL `REF`, JDBC **has no single check sufficient to guarantee every `getRef/getObject/setRef` operation works**.

`DatabaseMetaData.getTypeInfo()` can report SQL types advertised by the driver, typically featuring a `DATA_TYPE` column matching `java.sql.Types` constants:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public static void inspectAdvancedTypes(DataSource source)
        throws SQLException {

    try (Connection con = source.getConnection()) {
        DatabaseMetaData meta = con.getMetaData();
        System.out.println("RowId lifetime = " + meta.getRowIdLifetime());

        try (ResultSet types = meta.getTypeInfo()) {
            while (types.next()) {
                int jdbcType = types.getInt("DATA_TYPE");
                if (jdbcType == Types.REF || jdbcType == Types.ROWID) {
                    System.out.println(types.getString("TYPE_NAME")
                            + " maps to " + jdbcType);
                }
            }
        }
    }
}
```

**Limitations:** the list from `getTypeInfo()` only describes advertised metadata; missing `Types.REF` does not necessarily rule out vendor-specific object-relational syntax, and having `Types.REF` **does not prove** that DDL, `getRef()`, `Ref.getObject()`, or `setRef()` will work for every table or query.

A reliable verification flow for a required feature:

1. Confirm JDK version, JDBC driver, DB server, and vendor data-type specifications.
2. Check `getRowIdLifetime()` for RowId; check `getTypeInfo()` for SQL type metadata where helpful.
3. Build a **minimal vendor-accurate schema** with a SQL `REF` column or `ROWID` query in a test DB.
4. Run a round-trip test **reading with `getRef/getRowId`, binding with `setRef/setRowId`, and re-querying** under the required connection/transaction rules.
5. Test unsupported scenarios, `NULL`, deleted/moved rows, transaction/session boundaries, and permission errors.
6. Maintain a primary-key/foreign-key fallback using parameterized SQL when these features are unavailable.

Never catch `SQLException` and proceed as if successful. `SQLFeatureNotSupportedException` (a subclass of `SQLNonTransientException`) may signal an unsupported feature, yet drivers can also report lack of support with another `SQLException`; preserve `SQLState`, vendor error code, and cause for diagnostics.

## 12. Transactions, Connection Pools, and Batching: Practical Limits

### 12.1. A Connection Is Not a Permanent Reference Store

`Ref` and `RowId` are obtained from JDBC resources tied to a **specific database and driver**. When a connection or session closes, a transaction ends, or data is reorganized, reusing them may fail or carry different meaning per DB.

Inside a transaction, do not expect `rollback()` to "undo" effects outside the DB; related SQL statements must share the same connection to preserve atomicity. If `commit()` loses the connection and its outcome is unknown, never retry a write merely because you still hold a `Ref` or `RowId`; verify state using a **stable business key**.

A connection pool may hand out a new logical connection backed by a different physical session. Even when `RowIdLifetime` reports `ROWID_VALID_SESSION`, that is no guarantee a RowId can be used in an arbitrary subsequent request.

### 12.2. Parameter Binding and NULL Handling

Putting `Ref`/`RowId` into SQL must still use `PreparedStatement` with `?` placeholders. Never concatenate an object's string representation into SQL.

```java
// Use only on columns/parameters that actually are supported SQL REF or ROWID.
if (ref == null) {
    ps.setNull(1, java.sql.Types.REF);
} else {
    ps.setRef(1, ref);
}

if (rowId == null) {
    ps.setNull(2, java.sql.Types.ROWID);
} else {
    ps.setRowId(2, rowId);
}
```

This illustrates binding **two parameters** in a SQL statement of the matching types, not a pattern usable on arbitrary tables. Column types must match and the driver must support them. If a column allows `NULL`, Java `null` differs from a non-null reference whose target object was deleted or became inaccessible.

### 12.3. Do Not Automatically Assume Batching Works with REF/ROWID

`PreparedStatement.addBatch()`/`executeBatch()` or `executeLargeBatch()` remain JDBC's batch APIs, yet a driver supporting `setRef` on a single statement **may not fully support** the same types during batch rewriting. If batching reference updates is required:

- Bind all `REF`/`ROWID` parameters on each iteration before calling `addBatch()`.
- Verify SQL types, data ordering, and transactions.
- Inspect `BatchUpdateException.getUpdateCounts()` or `getLargeUpdateCounts()` on failure; drivers may halt at the first error or continue.
- Never retry an entire batch when `commit()` outcome is uncertain without idempotency/reconciliation.
- When portability matters, prefer batching by ordinary primary keys.

## 13. Access Control, Consistency, and Performance

An internal row reference **is not a pass to bypass authorization**. When operating with `Ref` or `RowId`, the DB still enforces SQL privileges and the application must enforce tenant/user authorization just as with primary keys.

For example, updating by RowId **without checking business keys** can make it harder for the application to confirm it is updating the right user. If the DB supports RowId and the application must use it, include appropriate business predicates (ID/tenant/version) in SQL; better yet, use primary keys and optimistic locking directly as in Section 10.

Performance considerations:

| Decision | Potential Impact | How to Verify |
| --- | --- | --- |
| Repeated `Ref.getObject()` calls | May trigger a DB query/round-trip per reference | Measure round-trips and generated SQL queries; consider `JOIN`s |
| Lookup by RowId | May be fast in scenarios optimized by the DB | Compare execution plans and latency against PK index lookups |
| Holding many `Ref`/`RowId` long-term | Risk of exceeding lifetimes, hard migrations, connection coupling | Restrict scope to the current request/transaction |
| Exposing RowId via APIs | Couples to vendor encoding, hard to secure | Replace with business ID/UUID |
| Binding `REF` in batches | Support differs across drivers; may fail or skip rewriting | Benchmark and run real integration tests |

**Never conclude "RowId is faster than primary key" as a universal rule.** On DBMSs with proper primary-key indexes, PK lookups can be very efficient, easier to maintain, and less tied to physical row layout. Performance must be measured with representative data, statistics, and transaction patterns.

## 14. Common Misconceptions

| Misconception | Reality | How to Correct |
| --- | --- | --- |
| `Ref` is a normal foreign key | SQL `REF` references a structured object, not a numeric FK value | Use FKs for standard relational schemas |
| `Ref` is a Java reference or weak reference | It is a JDBC interface mapping SQL `REF` | Keep JVM and DB boundaries clear |
| Supporting `REF_CURSOR` means supporting `Ref` | `REF_CURSOR` is a cursor, distinct from SQL `REF` | Test actual `REF` columns |
| Having `getRef()` in JDK means every DB runs it | Driver/DB must support the actual SQL type | Verify with integration tests |
| `Ref.getObject()` always returns `Struct` | Depends on type mapping and driver | Check runtime type before casting |
| `RowId.getBytes()` is a cross-DB ID | Opaque data with no portable format | Use primary keys/UUIDs |
| `RowIdLifetime.ROWID_VALID_FOREVER` equals a business ID | Describes DB RowId stability, not business semantics | Never use RowId as a public ID |
| `ResultSet.getRow()` equals RowId | `getRow()` is the row position in the result set | Use `getRowId()` only on supported ROWID columns |
| Non-unsupported `getRowIdLifetime()` guarantees all ROWID SQL works | SQL and binding still depend on vendor/column/driver | Test real `getRowId/setRowId` |
| Having RowId removes the need for a primary key | Hard to manage relationships, authorization, optimistic locking | Maintain clear PK/FK schemas |
| Keeping `Ref`/`RowId` after closing connection is always safe | Lifetimes, sessions, and drivers may restrict validity | Scope tightly and re-query by PK |
| `setRef` and `Ref.setObject` do the same thing | One binds a reference; the other operates on the structured object | Choose the API matching intended write semantics |

## 15. Testing Against Real DBs and Drivers

These APIs depend more heavily on the vendor than most basic SQL types. Unit tests with fake `RowId` or fake `Ref` only test application code; they **do not prove** the DB supports RowId/SQL REF or that objects remain valid across transactions.

| Scenario | What to Verify |
| --- | --- |
| `DatabaseMetaData.getRowIdLifetime()` | Which value the driver returns; whether app transaction/session policy aligns |
| DB does not support RowId | Primary-key fallback branch is used; CRUD still works cleanly |
| Reading non-`NULL` REF column | `getRef()`, `getBaseTypeName()`, and `getObject()` work on the created structured type |
| `REF` column = `NULL` | `getRef()` returns `null` where supported; mapper does not confuse it with missing row |
| Re-reading REF after target object deleted/moved | DB behavior is handled per business rules rather than guessed from Java API |
| `PreparedStatement.setRef()` | Can update compatible reference column, commit, and read back accurately |
| REF across another connection | Detects and handles if the driver does not support it |
| Reading/binding RowId | `getRowId()` then `setRowId()` on the chosen DB/transaction |
| RowId after `commit()/rollback()` | Honors actual `RowIdLifetime` instead of assumptions |
| Row deleted and recreated | Old RowId is never treated as proof identifying the new row |
| Driver upgrade | Re-test type mapping, SQLState, RowId representation, and lifecycles |
| Fallback PK queries | Same business behavior works on DBs without REF/ROWID |
| Batch using `REF`/`ROWID` | Verify counts, rollback, and errors before/after commit |

### Essential Business Test Flows

1. Insert a customer with a stable primary key and a link to that customer (using FK or REF depending on DB).
2. Read the reference using the corresponding API; inspect `NULL`, read privileges, and returned SQL type.
3. Modify the target data and re-query; determine change visibility per transaction isolation.
4. Commit, acquire a new connection, and retry per the **vendor's RowIdLifetime/Ref contract**; if no longer valid, the app must re-query by PK.
5. Use primary-key optimistic locking as a baseline; compare behavior across two concurrent transactions.
6. Force `setRef/setRowId` to fail or lose connection; preserve `SQLException`, `SQLState`, and any suppressed rollback/close errors.

Never run row-movement or data-migration tests on production environments. Perform RowId experiments only in a test DB with representative data and appropriate privileges.

## 16. Practice Exercises

**Exercise 1 — Classification:** For the requirements "link an order to a customer", "re-locate a row within the same transaction", and "expose customer ID in an API", choose foreign key, SQL REF, or RowId. Explain DB support factors and ID stability.

**Exercise 2 — Checking RowId:** Write code using `DataSource` to call `getRowIdLifetime()`, print the enum value, and select a fallback branch when receiving `ROWID_UNSUPPORTED`. Test on two different drivers and record results.

**Exercise 3 — Reading REF:** On a DB supporting SQL structured types/REF, create an object and a row with a REF column. Use `ResultSet.getRef()`, `Ref.getBaseTypeName()`, and `Ref.getObject()`; test SQL `NULL`, a non-existent row, and an inaccessible target object.

**Exercise 4 — Binding:** Assume a `Ref` was retrieved inside a valid transaction. Write a `PreparedStatement` to update the reference column and handle rollback on failure. Explain why you cannot simply call `setLong()` as for a foreign key if the column is truly a SQL REF.

**Exercise 5 — Durable identifiers:** A service plans to push `RowId.getBytes()` onto a queue for a worker to process the next day. Identify the risks under `ROWID_VALID_TRANSACTION`, `ROWID_VALID_SESSION`, connection switching, and migrations. Redesign using a stable business ID with a version column.

## 17. Adoption Checklist

- [ ] Are SQL REF/ROWID truly needed, or do standard PK/FK designs already solve the problem?
- [ ] Have you distinguished SQL REF, RefCursor, Java references, RowId, and `ResultSet.getRow()`?
- [ ] Have you verified the DB/driver actually supports the column type and `getRef/getObject/setRef` or `getRowId/setRowId`?
- [ ] For RowId, have you checked `DatabaseMetaData.getRowIdLifetime()` and constrained usage to transaction/session scope?
- [ ] Are you avoiding storing or exposing RowId externally as a durable ID without vendor guarantees?
- [ ] Does the mapper distinguish missing rows, `NULL` REF/ROWID columns, and invalidated references?
- [ ] For `Ref.getObject()`, do you understand type mapping, access privileges, extra round-trips, and missing target objects?
- [ ] Are parameter values bound via `PreparedStatement`, without concatenating binary/string RowId representations into SQL?
- [ ] Have transactions, rollbacks, connection pools, and batches been verified with the vendor SQL feature in use?
- [ ] Do you have a PK/FK fallback and integration tests for real drivers/DBs, including unsupported cases?

In **JDBC**, `Ref` provides access to a **typed SQL reference** to a structured object, while `RowId` represents a **DBMS-dependent row identifier** with a driver-reported lifetime. Both APIs enable integration with DBMSs offering advanced features, without changing fundamental relational design principles: **use primary/foreign keys for business identifiers, use `PreparedStatement` for queries, and verify driver capabilities before depending on REF/ROWID**.
