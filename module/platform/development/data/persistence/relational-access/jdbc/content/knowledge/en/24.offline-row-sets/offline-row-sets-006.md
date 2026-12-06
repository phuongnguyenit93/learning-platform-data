# Role of FilteredRowSet and JoinRowSet in JDBC

## 1. Why Are Offline RowSets Needed?

When working with **JDBC**, the standard way to read data is executing SQL via `PreparedStatement` and iterating over a `ResultSet`. In this model, `ResultSet` is typically bound to an open `Statement` and `Connection`. Reading rows, closing resources, and handling transactions must follow the connection's lifecycle.

However, not every operation requires keeping a database connection open:

- A screen needs to fetch a list of employees **once**, then switch back and forth between subsets matching filter criteria without immediately re-querying.
- An admin tool has loaded two small datasets and wants to **combine** them in Java to display joined information.
- A workflow needs to process a copy of data, inspecting or temporarily editing it before deciding whether to sync back to the database.
- A test suite wants to manipulate a row set with JDBC-like metadata and cursor without holding a `Connection` open across the entire computation step.

The **RowSet** interfaces in `javax.sql.rowset` support these needs. Specifically:

- **`FilteredRowSet`** provides a filtered view over RowSet data using a `Predicate` object.
- **`JoinRowSet`** combines two or more RowSets based on designated *match columns*.
- **`CachedRowSet`** serves as a foundational type for keeping a copy of data in memory and working after the connection closes.

This lesson belongs to the **Offline Row Sets** chapter of the **JDBC** module, connecting data retrieval via drivers, `DataSource`, `PreparedStatement`, and `ResultSet` with parameterized SQL, connection management, and transaction boundaries. The focus here is **roles, usage, limitations, and selection criteria** between `FilteredRowSet` and `JoinRowSet`, without treating them as full replacements for SQL.

After this lesson, you will be able to create RowSets via `RowSetProvider`, filter rows with `Predicate`, join datasets by match keys, identify cases where SQL `WHERE`/`JOIN` should be used instead of Java-side filtering/joining, and avoid mistaking offline data for automatically refreshed data.

## 2. Placing FilteredRowSet and JoinRowSet in the API Hierarchy

The related types belong to standard Java/JDBC:

```text
javax.sql.RowSet
  |
  +-- javax.sql.rowset.CachedRowSet
          |
          +-- javax.sql.rowset.WebRowSet
                  |
                  +-- javax.sql.rowset.FilteredRowSet
                  |
                  +-- javax.sql.rowset.JoinRowSet
```

This diagram highlights interface inheritance; concrete object creation is handled by the **RowSet provider**.

In modern Java, use the factory:

```java
import javax.sql.rowset.RowSetFactory;
import javax.sql.rowset.RowSetProvider;
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.FilteredRowSet;
import javax.sql.rowset.JoinRowSet;

RowSetFactory factory = RowSetProvider.newFactory();

CachedRowSet cached = factory.createCachedRowSet();
FilteredRowSet filtered = factory.createFilteredRowSet();
JoinRowSet joined = factory.createJoinRowSet();
```

This is an instantiation example; in real applications, **close the RowSets** after use, such as with `try-with-resources`. The `RowSetProvider` API lives in module `java.sql.rowset` when building Java applications with JPMS.

### 2.1. Quick Comparison of Three RowSet Types

| Interface | Primary Responsibility | Suitable Scenarios |
|---|---|---|
| `CachedRowSet` | Holds a set of rows/metadata in memory, usable after connection closes | Reading small snapshots, separating retrieval from processing |
| `FilteredRowSet` | Exposes/navigates rows satisfying a `Predicate` and applies the predicate during eligible update operations | Filtering **already-loaded** data in Java |
| `JoinRowSet` | Joins RowSets by match columns into a combined result | Combining small datasets already present on the Java side |

Two key points:

1. **"Offline" does not mean never connecting to the DB.** A RowSet can be populated from a `ResultSet` while `Connection` is open, then processed later after the connection closes.
2. **"Offline" does not mean automatic sync back to the DB.** If a RowSet supports edits, writing back still requires an appropriate synchronization mechanism, write permissions, key info, a connection, and conflict handling; calling `updateString(...)` or changing a filter does not alter the DB automatically.

## 3. Sample Dataset: Employees and Departments

For consistent examples, assume the database has two tables:

```sql
CREATE TABLE departments (
    id   BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE employees (
    id            BIGINT PRIMARY KEY,
    department_id BIGINT NOT NULL REFERENCES departments(id),
    full_name     VARCHAR(100) NOT NULL,
    status        VARCHAR(15) NOT NULL
);

INSERT INTO departments (id, name)
VALUES (7, 'Engineering'), (8, 'Sales');

INSERT INTO employees (id, department_id, full_name, status)
VALUES
    (101, 7, 'An',   'ACTIVE'),
    (102, 7, 'Bình', 'INACTIVE'),
    (103, 8, 'Chi',  'ACTIVE'),
    (104, 8, 'Dung', 'ACTIVE');
```

DDL and multi-row insert syntax here are illustrative; adjust as needed for drivers or DBMS dialects.

Consider two requirements:

- **Filter:** load employees in department 7, then display only those with `status = 'ACTIVE'`.
- **Join:** load employees in department 7 and department 7's info into two RowSets, then join them by `department_id` to get employee names alongside department name.

Expected outcomes:

| Operation | Visible Rows |
|---|---|
| Unfiltered department 7 employees | An (ACTIVE), Bình (INACTIVE) |
| `FilteredRowSet` with ACTIVE condition | An |
| `JoinRowSet` between dept 7 employees and dept 7, inner join | An — Engineering; Bình — Engineering |
| Inner join when department has no matching row | No corresponding row in joined result |

Filtering differs from joining: **filtering selects a subset of rows**, whereas **joining builds combined rows from multiple sources**.

## 4. Role of FilteredRowSet

### 4.1. What Is `Predicate`?

`FilteredRowSet` uses an implementation of `javax.sql.rowset.Predicate` to decide which rows satisfy the visibility condition. The interface has three methods:

```java
boolean evaluate(javax.sql.RowSet rowSet);
boolean evaluate(Object value, int column);
boolean evaluate(Object value, String columnName);
```

Practical meaning:

- **`evaluate(RowSet)`** checks the current row during RowSet filtering/navigation; it can read that row's columns via getters.
- **`evaluate(Object, int)`** and **`evaluate(Object, String)`** evaluate a value by column index or name during edit/insert operations as used by the implementation.
- The filter condition runs in **Java code**, not as a `WHERE` clause executed by the DB.

Because `Predicate` does not declare `throws SQLException`, decide clearly how to react if reading row data fails—for example, throwing an unchecked exception so the failure surfaces rather than silently marking every row invalid.

### 4.2. Writing a Predicate to Filter ACTIVE Employees

The query for our example retrieves four columns in exact order:

```sql
SELECT e.id            AS employee_id,
       e.full_name     AS full_name,
       e.status        AS status,
       e.department_id AS department_id
FROM employees e
WHERE e.department_id = ?
ORDER BY e.id
```

`status` is at column position 3. The following predicate filters for `ACTIVE`:

```java
import javax.sql.RowSet;
import javax.sql.rowset.Predicate;
import java.sql.SQLException;

public final class ActiveEmployeePredicate implements Predicate {
    private static final int STATUS_COLUMN_INDEX = 3;
    private static final String STATUS_COLUMN_NAME = "status";

    @Override
    public boolean evaluate(RowSet row) {
        try {
            return "ACTIVE".equals(row.getString(STATUS_COLUMN_NAME));
        } catch (SQLException failure) {
            throw new IllegalStateException(
                    "Unable to read status for RowSet filtering", failure);
        }
    }

    @Override
    public boolean evaluate(Object value, int column) {
        // Apply condition only to the status column.
        return column != STATUS_COLUMN_INDEX
                || "ACTIVE".equals(value);
    }

    @Override
    public boolean evaluate(Object value, String columnName) {
        return !STATUS_COLUMN_NAME.equalsIgnoreCase(columnName)
                || "ACTIVE".equals(value);
    }
}
```

**Why are all three overloads needed?** An implementation may check rows when moving the cursor and check column values during edit/insert operations. The example lets values for other columns pass while requiring column `status` to equal `ACTIVE` to satisfy the predicate. Hardcoding column index 3 creates **coupling to the SELECT column order**; if you reorder columns, update the code or design another mapping.

**Note:** `Predicate` is not a substitute for enforcing business data validation in the DB. Constraints on status values should reside in appropriate places (schema/validation/service) even when the application uses RowSets for temporary filtering.

### 4.3. Populate FilteredRowSet, Close JDBC, Then Filter

Java 17+ example using `DataSource`, parameterized SQL, and `ResultSet`:

```java
import javax.sql.DataSource;
import javax.sql.rowset.FilteredRowSet;
import javax.sql.rowset.RowSetProvider;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class EmployeeFilterService {
    public record Employee(
            long id,
            String fullName,
            String status
    ) {}

    private final DataSource dataSource;

    public EmployeeFilterService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Employee> findActiveInDepartment(long departmentId)
            throws SQLException {
        String sql = """
                SELECT e.id            AS employee_id,
                       e.full_name     AS full_name,
                       e.status        AS status,
                       e.department_id AS department_id
                FROM employees e
                WHERE e.department_id = ?
                ORDER BY e.id
                """;

        try (FilteredRowSet rowSet =
                     RowSetProvider.newFactory().createFilteredRowSet()) {

            // Fetch data via JDBC; populate copies rows into RowSet.
            try (Connection connection = dataSource.getConnection();
                 PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setLong(1, departmentId);

                try (ResultSet rs = ps.executeQuery()) {
                    rowSet.populate(rs);
                }
            }

            // JDBC resources are closed; filter on the RowSet.
            rowSet.setFilter(new ActiveEmployeePredicate());
            rowSet.beforeFirst();

            List<Employee> result = new ArrayList<>();
            while (rowSet.next()) {
                long id = rowSet.getLong("employee_id");
                if (rowSet.wasNull()) {
                    throw new SQLException("employee_id must not be NULL");
                }

                result.add(new Employee(
                        id,
                        rowSet.getString("full_name"),
                        rowSet.getString("status")
                ));
            }
            return List.copyOf(result);
        }
    }
}
```

Distinguish the three phases clearly:

1. **Query DB:** `PreparedStatement` and `ResultSet` are used while the connection is open, binding `department_id = ?` safely.
2. **Create snapshot:** `rowSet.populate(rs)` copies result data into the RowSet. Memory cost at this point depends on row count and column width.
3. **Filter offline:** after closing the connection, `rowSet.setFilter(...)` and `rowSet.next()` operate on the loaded rows without sending another `SELECT` to the DB in this example.

With the dataset from Section 3, calling `findActiveInDepartment(7)` returns a list containing only **An**. Bình's `INACTIVE` row is still data that was fetched from the DB, but it does not appear in the loop while the predicate is active.

### 4.4. Changing the Filter Does Not Delete Data

A populated RowSet can switch filters:

```java
rowSet.setFilter(new ActiveEmployeePredicate());
rowSet.beforeFirst();
while (rowSet.next()) {
    // Only ACTIVE rows are exposed in this pass.
}

// When clearing the filter, per supporting provider contract:
rowSet.setFilter(null);
rowSet.beforeFirst();
while (rowSet.next()) {
    // Iterate over loaded data without a filter.
}
```

This snippet assumes `rowSet` is an open `FilteredRowSet`. Data hidden by a predicate **is not deleted** from the offline copy. This differs from SQL `DELETE` or querying the DB with `WHERE status = 'ACTIVE'` from the start.

Therefore, **never use `FilteredRowSet` to enforce row-level security**. If a user is only allowed to read employees of a single tenant, tenant filtering and authorization must happen at the DB/API layer before data is loaded, rather than loading everything and merely hiding some rows with a predicate.

## 5. `FilteredRowSet` vs. SQL `WHERE`

| Criterion | SQL `WHERE` | `FilteredRowSet` |
|---|---|---|
| Where executed | Database | In Java, over existing RowSet data |
| Data transferred from DB | Only rows returned by SQL | Must still transfer all populated rows before filtering |
| DB index usage | DB can use indexes, optimizer, and statistics | Does not replace SQL index optimization |
| Filter condition | Based on SQL/dialect and bound parameters | Based on Java `Predicate` |
| Change filter without re-querying | Not automatic; usually requires new SQL | Can swap predicate on existing snapshot |
| Fresh DB updates | Re-querying reads current DB state | Does not see external updates without reloading |
| Data access control | Enforced at query/DB policy level | Not an authorization boundary |
| Large datasets | Usually better when filtering as early as possible | Can consume heavy memory and CPU if many rows were loaded |

**Prefer SQL `WHERE`** when filter criteria are known at query time, especially for millions of records or sensitive data. `FilteredRowSet` is helpful when a dataset is already loaded and the application needs multiple **local views** without making another round-trip to the DB.

The two approaches are not mutually exclusive. In our example, SQL `WHERE department_id = ?` narrows data by department, while the Java predicate selects `ACTIVE` rows within the **small loaded subset**.

## 6. Role of JoinRowSet

### 6.1. Combining Two Existing Datasets Without Issuing a New SQL JOIN

`JoinRowSet` lets you combine multiple RowSets based on columns designated as **match columns**. This is a Java-side join and suits small offline datasets.

Concept:

```text
Employee CachedRowSet                  Department CachedRowSet
+-------------+---------+              +---------------+-------------+
| employee_id | dept_id |              | department_id | dept_name   |
+-------------+---------+              +---------------+-------------+
| 101         | 7       |              | 7             | Engineering |
| 102         | 7       |              | 8             | Sales       |
+-------------+---------+              +---------------+-------------+
        |                                   |
        +------- match dept_id = department_id ----+
                                                    |
                                                    v
                                  JoinRowSet (inner join)
                                  101, Engineering
                                  102, Engineering
```

`JoinRowSet` provides methods such as:

- `addRowSet(RowSet rowSet)`: adds a RowSet whose match column has already been set.
- `addRowSet(RowSet rowSet, int columnIdx)` or `addRowSet(RowSet rowSet, String columnName)`: adds a RowSet with the specified match column.
- `setJoinType(int joinType)`: chooses a join type supported by the provider.
- `supportsJoinType(int joinType)`: checks whether a join type is supported.
- `getJoinType()`: queries the active join type.
- `getWhereClause()`: provides a textual description of the RowSet join condition; do not treat it as an SQL query to execute instead of joining.

Calling `addRowSet` is not equivalent to calling `Connection.prepareStatement("SELECT ... JOIN ...")`. It **does not replace SQL joins in the database**; source RowSets are usually already loaded into Java memory.

### 6.2. Match Columns Must Have Clear Relational Meaning

With our example schema:

- Employee side column: `employee_department_id`.
- Department side column: `department_id`.

Both columns have type `BIGINT` and represent the department key. Do not join two columns merely because they share a name if their meanings differ (for example, `employee_id` with `department_id`).

If one department has 10 employees, an inner join by department produces **10 rows**. If both sides contain duplicate match keys, the joined row count grows by matching pairs. For instance, with 2 rows on the left and 3 rows on the right sharing the same match key, a relational inner join can yield **6 rows** for that key; do not assume a 1-to-1 result.

When match keys are SQL `NULL` or differ in data type, behavior and compatibility must be tested with the actual provider and schema. In our example, keys are declared `NOT NULL` with matching types to avoid ambiguity.

## 7. Java Example: Joining Two `CachedRowSet`s by Department

### 7.1. Populating Two Snapshots While `Connection` Is Open

The example below intentionally separates the two queries and performs the join only after the connection closes. Both queries use the same `departmentId` parameter.

```java
import javax.sql.DataSource;
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.JoinRowSet;
import javax.sql.rowset.RowSetFactory;
import javax.sql.rowset.RowSetProvider;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OfflineEmployeeJoin {
    public record EmployeeDepartment(
            long employeeId,
            String employeeName,
            String departmentName
    ) {}

    private static final String EMPLOYEES_SQL = """
            SELECT e.id            AS employee_id,
                   e.full_name     AS employee_name,
                   e.department_id AS employee_department_id
            FROM employees e
            WHERE e.department_id = ?
            ORDER BY e.id
            """;

    private static final String DEPARTMENTS_SQL = """
            SELECT d.id   AS department_id,
                   d.name AS department_name
            FROM departments d
            WHERE d.id = ?
            """;

    private final DataSource dataSource;

    public OfflineEmployeeJoin(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<EmployeeDepartment> joinInMemory(long departmentId)
            throws SQLException {
        RowSetFactory factory = RowSetProvider.newFactory();

        try (CachedRowSet employees = factory.createCachedRowSet();
             CachedRowSet departments = factory.createCachedRowSet();
             JoinRowSet joined = factory.createJoinRowSet()) {

            // JDBC Connection/ResultSet needed only during populate().
            try (Connection connection = dataSource.getConnection()) {
                try (PreparedStatement ps =
                             connection.prepareStatement(EMPLOYEES_SQL)) {
                    ps.setLong(1, departmentId);
                    try (ResultSet rs = ps.executeQuery()) {
                        employees.populate(rs);
                    }
                }

                try (PreparedStatement ps =
                             connection.prepareStatement(DEPARTMENTS_SQL)) {
                    ps.setLong(1, departmentId);
                    try (ResultSet rs = ps.executeQuery()) {
                        departments.populate(rs);
                    }
                }
            }

            // From here Connection is closed; join uses loaded rows.
            employees.setMatchColumn("employee_department_id");
            departments.setMatchColumn("department_id");

            if (!joined.supportsJoinType(JoinRowSet.INNER_JOIN)) {
                throw new SQLException(
                        "RowSet provider does not support INNER_JOIN");
            }
            joined.setJoinType(JoinRowSet.INNER_JOIN);
            joined.addRowSet(employees);
            joined.addRowSet(departments);

            List<EmployeeDepartment> result = new ArrayList<>();
            joined.beforeFirst();

            while (joined.next()) {
                // Aliases help distinguish columns from the two sources.
                // Verify column metadata on the target provider.
                long employeeId = joined.getLong("employee_id");
                if (joined.wasNull()) {
                    throw new SQLException("Invalid employee_id");
                }

                result.add(new EmployeeDepartment(
                        employeeId,
                        joined.getString("employee_name"),
                        joined.getString("department_name")
                ));
            }
            return List.copyOf(result);
        }
    }
}
```

The example demonstrates **no `Connection` is used in the join step**. Each `CachedRowSet` already holds its required data and metadata. Results from `JoinRowSet` are mapped into Java records; the returned list is independent of the closed JDBC resources.

In some providers, column labels/names after a join may be handled differently, especially for duplicate key columns or aliased columns. Therefore, **do not assume post-join column positions or names are simply the concatenation of both sources**. Inspect `joined.getMetaData()` (`getColumnCount()`, `getColumnLabel(i)`, `getColumnName(i)`, and types), then lock down the contract with integration tests.

### 7.2. Expected Results and Meaning

With the dataset from Section 3:

```text
joinInMemory(7)
    -> EmployeeDepartment(101, "An",   "Engineering")
    -> EmployeeDepartment(102, "Bình", "Engineering")

joinInMemory(8)
    -> EmployeeDepartment(103, "Chi",  "Sales")
    -> EmployeeDepartment(104, "Dung", "Sales")
```

If the department set lacks the corresponding department, an **inner join** emits no rows for unmatched employees. That is join semantics, not a JDBC error condition.

A Java-side join does not automatically update when department data changes in the database after loading snapshots. To get fresh results, re-run the appropriate retrieval step or use an explicit synchronization mechanism.

### 7.3. Verifying Post-Join Columns via `ResultSetMetaData`

If you hit errors like "column not found" on an alias after joining, inspect metadata:

```java
import java.sql.ResultSetMetaData;

ResultSetMetaData meta = joined.getMetaData();
for (int i = 1; i <= meta.getColumnCount(); i++) {
    System.out.printf(
            "column=%d label=%s name=%s type=%d%n",
            i,
            meta.getColumnLabel(i),
            meta.getColumnName(i),
            meta.getColumnType(i)
    );
}
```

This snippet assumes `joined` is open. Place such inspection in tests/diagnostics rather than printing sensitive schema structures into public logs. Cases where multiple sources share column names, merge columns, or shift column order should use mappings verified against the actual RowSet provider.

## 8. Which JOIN Types Does `JoinRowSet` Support?

`JoinRowSet` defines join-type constants, including:

| Constant | Expected Relational Semantics |
|---|---|
| `JoinRowSet.INNER_JOIN` | Keeps only row pairs with matching keys |
| `JoinRowSet.LEFT_OUTER_JOIN` | Keeps unmatched left rows, filling NULL for right columns |
| `JoinRowSet.RIGHT_OUTER_JOIN` | Keeps unmatched right rows |
| `JoinRowSet.FULL_JOIN` | Keeps unmatched rows from both sides |
| `JoinRowSet.CROSS_JOIN` | Produces Cartesian-product pairs |

**Having a constant in the API does not prove an implementation supports that join type.** Many providers only genuinely support `INNER_JOIN`. Check with `supportsJoinType(type)` before calling `setJoinType(type)` and test against your actual provider.

Verification example:

```java
if (joined.supportsJoinType(JoinRowSet.LEFT_OUTER_JOIN)) {
    joined.setJoinType(JoinRowSet.LEFT_OUTER_JOIN);
    // Then build the join and verify unmatched rows.
} else {
    // Consider performing LEFT JOIN in SQL at the database.
}
```

If business logic **requires** preserving left rows without matching keys, do not write code assuming `LEFT_OUTER_JOIN` while ignoring unsupported cases. Simpler alternatives are usually SQL `LEFT JOIN` in the DB or a thoroughly tested custom join algorithm.

### 8.1. Practical Limitations of `JoinRowSet`

- Focuses on joining by **match columns**, not a full engine for arbitrary complex join predicates (ranges, inequalities, arbitrary multi-condition logic).
- Sources are already loaded into Java, so memory and processing time grow with row counts and key structure.
- With many matching pairs, the result can be larger than either source, requiring attention to row multiplication.
- `NULL` handling, column names, column order, and advanced features can differ across providers.
- Obtaining a joined result does not imply you can **safely write back to multiple base tables**; updating source tables normally requires dedicated repository/transaction logic.

## 9. SQL `JOIN` vs. `JoinRowSet`: Choosing Where to Process

If both tables reside in the same database and you only need the combined result once, SQL is usually simpler and more efficient:

```sql
SELECT e.id AS employee_id,
       e.full_name AS employee_name,
       d.name AS department_name
FROM employees e
JOIN departments d ON d.id = e.department_id
WHERE e.department_id = ?
ORDER BY e.id;
```

`PreparedStatement` binds `department_id` at the `?` placeholder. The database can use indexes and the optimizer to return only needed data instead of transferring two RowSets into the JVM and joining afterward.

| Criterion | SQL `JOIN` | `JoinRowSet` |
|---|---|---|
| Where processed | Database | Java application |
| Connection needed during join | Yes for the query; can close after retrieving results | No connection needed at join step if RowSets are already loaded |
| Optimization capability | Uses DB optimizer, indexes, and join algorithms | Depends on RowSet provider and in-memory data |
| Join capabilities | Per SQL dialect (`INNER`/`OUTER`/... and predicates) | Must check `supportsJoinType`; generally more limited |
| Data transferred | Can return only post-join and post-filter projection | Sources must be transferred/loaded before joining |
| External data changes | Re-querying reads current state | Loaded RowSets are snapshots and do not auto-refresh |
| Source data from existing results | May require re-querying or pushing data back to DB | Helpful when small RowSets already exist and re-querying is undesired |
| Access control | Can be enforced at DB via schema/policies | Should not be used as a read-permission boundary |

**Rule of thumb:** use `JoinRowSet` when the value lies in **reusing already-loaded data** or offline processing of small sets. If the goal is querying large multi-table data from a DB, prefer SQL `JOIN` with `WHERE` and proper projection.

Do not try to replace every SQL JOIN with `JoinRowSet` just to feel "less coupled to the DB". Schema, data types, and selection syntax still depend on SQL and the driver; moving joins into Java can significantly increase network and memory costs.

## 10. Combining `FilteredRowSet` and `JoinRowSet`

The two interfaces solve distinct tasks and can appear in the same pipeline:

```text
ResultSet (from SELECT with appropriate WHERE)
          |
          v
CachedRowSet / FilteredRowSet
          |
   setFilter(Predicate)
          |
          v
Matching rows in snapshot
          |
       match column <------ Department CachedRowSet
          |
          v
JoinRowSet
          |
          v
DTO for UI
```

For example, filter ACTIVE employees and then attach department names. Conceptually, `FilteredRowSet` is a RowSet and can be passed as an input to `JoinRowSet`; however, verify specifically how the provider applies the predicate during the join and manages match columns. If filtering is a mandatory output requirement, a more predictable approach is:

1. **Filter early in SQL** using `WHERE e.status = ?` and appropriate department/tenant conditions.
2. Populate only authorized and genuinely needed data.
3. Use `JoinRowSet` if those sources still need offline joining.

If you need to swap multiple filters in Java after producing a small joined result, you can also consider holding result rows in a `FilteredRowSet` and applying `Predicate`s over it. Still, check metadata, provider support, and copying cost.

**Do not treat a "FilteredRowSet -> JoinRowSet" chain as a self-optimizing virtual SQL query.** Filtering and joining happen over already-loaded data, so execution order affects memory, row counts, and column name resolution.

## 11. Connection Lifecycle, Stale Data, and Synchronization

### 11.1. Offline RowSets Do Not Update When the DB Changes

Consider this sequence:

```text
10:00:00  JDBC SELECT -> populate CachedRowSet/FilteredRowSet
10:00:01  Close Connection
10:01:00  Another transaction updates departments.name
10:02:00  JoinRowSet joins data saved at 10:00:00
```

The joined result uses the **stale department name from the snapshot**, not syncing automatically with the 10:01 transaction. If the business logic must see fresh data, design a refresh/repopulate step or a new query.

Even two RowSets populated by **two separate `SELECT` statements** on the same Connection do not automatically form a point-in-time consistent snapshot: isolation level and DB execution semantics determine that. If cross-table consistency is required, use an appropriate transaction/isolation level during loading.

### 11.2. `acceptChanges` and Sync Are Not Filter Features

`CachedRowSet` and its subinterfaces may support row edits and `acceptChanges(...)` to request synchronizing changes back to the data source via the provider's `SyncProvider`/writer mechanism. However:

- Simply creating a `FilteredRowSet`, editing a few fields, and calling `acceptChanges()` does not guarantee all records update cleanly. You may need command configuration, table name, key columns, DataSource/connection, and a compatible provider.
- If DB data changed since load, sync can hit **conflicts** and throw `SyncProviderException`, which must be read and resolved per contract.
- `JoinRowSet` combining multiple sources **is not an ORM repository** that automatically splits a joined-row update into valid UPDATEs across all base tables.
- When business logic must update multiple tables atomically, use `Connection` and explicit transactions in the repository layer instead of relying on uncontrolled side effects from an offline RowSet.

In this lesson's examples, both interfaces are used **for reading**. Neither calls `acceptChanges()` nor writes back to the DB, keeping focus on filtering and joining roles.

### 11.3. Resource Closing Responsibilities

In our examples:

| Resource | When to Close |
|---|---|
| `ResultSet` from JDBC | After `populate(...)` completes |
| `PreparedStatement` | After execution and data extraction |
| `Connection` | After populating the needed RowSets |
| `FilteredRowSet`/`CachedRowSet`/`JoinRowSet` | After navigating, filtering/joining, and mapping results |
| Created DTO/`List` | Usable after all JDBC resources are closed |

Closing the connection before using offline RowSets is the goal of the examples, yet **never close `ResultSet` while `populate(...)` is still running**. `populate(...)` may iterate through the entire result set, so on large tables it can keep the connection open for a noticeable time.

## 12. Performance, Memory, and Security Risks

### 12.1. Memory and Snapshot Size

If a `ResultSet` contains 500,000 rows with long string or BLOB columns, calling `populate` on all of it can consume huge amounts of RAM. Then:

- `FilteredRowSet` only changes the view; non-matching rows **were still loaded**.
- `JoinRowSet` can generate a joined result with more rows than the original sources.
- If code also builds a `List<DTO>`, another copy of the data may exist on the heap.
- Loaded rows are not freed simply by swapping predicates.

For large datasets, prefer limiting rows in SQL, selecting only needed columns, paginating, or processing `ResultSet` sequentially. For large relational analytics, SQL `JOIN` and the DB leverage indexes/optimizers unavailable to in-memory RowSets.

### 12.2. Sensitive Data and Access Control

Never use a `Predicate` to hide data the caller is unauthorized to see. Code may clear the filter, or debugging/serialization may accidentally inspect the loaded rows.

Tenant filters, ownership checks, publication statuses, and security policies must be enforced **before `populate`** or at the DB layer using mechanisms designed for authorization.

### 12.3. Concurrency and Lifecycle

A RowSet is stateful with a mutable cursor and potentially mutable filter. Never share the same `FilteredRowSet` or `JoinRowSet` across multiple threads calling `next()`, `setFilter(...)`, or adding sources concurrently without explicit synchronization. It is simpler to scope each RowSet to one processing flow and return immutable DTOs.

With a `Predicate` referencing continuously changing external state, filter results can become inconsistent across passes. Keep predicates simple, testable, and free of side effects inside `evaluate(...)`.

## 13. Common Errors and Fixes

| Situation | Cause | Fix |
|---|---|---|
| `FilteredRowSet` still shows unexpected rows | Wrong predicate or iterating before `setFilter` | Check `evaluate` logic and cursor position; call `beforeFirst()` before iterating |
| `evaluate(RowSet)` throws error | Missing column, RowSet not on valid row, type mismatch | Use right label/type; surface errors instead of silently ignoring |
| Reordering SELECT breaks value predicate | Hardcoded `status` column index changed with output schema | Use tested positional conventions or metadata |
| Believing filter freed rows from RAM | Filter only changes visibility of loaded rows | Filter earlier in SQL to cut transfer/memory |
| Using `FilteredRowSet` for authorization | Unauthorized data already reached Java | Enforce permissions in DB/API prior to loading |
| `JoinRowSet` does not know which column to join on | Match column not configured or wrong name | `setMatchColumn(...)` or `addRowSet(..., key)` per source |
| Join returns 0 rows | Mismatched keys, missing source rows, or inner join drops unmatched rows | Check keys, source data, and join type |
| Join multiplies row count | Match key is non-unique on one/both sides | Check cardinality; do not assume 1-to-1 |
| `LEFT_OUTER_JOIN` reports unsupported | Provider supports only certain join types | Check `supportsJoinType(...)` and fall back to SQL |
| `joined.getString("name")` reads wrong column | Sources share column names / metadata differs from expectations | Use distinct aliases and inspect post-join metadata |
| Offline result is stale | DB changed after `populate` | Refresh/repopulate or run a fresh SQL query |
| `acceptChanges()` hits conflict | Source data changed or writer config missing | Handle `SyncProviderException` and transactions properly |
| High memory usage | Populating too many rows and multiplying joined rows | Push filter/join to DB, cap data size |
| Closing JDBC too early | `ResultSet` closed before RowSet finished populating | Wait for `populate` to finish, then close |
| Reading RowSet after closing the RowSet itself | Resource lifecycle violation | Map to DTOs before exiting the `try` block |

When catching `SQLException`, preserve `SQLState`, driver error codes, and causes in internal logs without logging personal data, passwords, or sensitive query parameters. Distinguish SQL query errors, metadata errors, Java predicate errors, and RowSet sync errors.

## 14. Integration Testing

Test against the **target DB, driver, and RowSet provider**, not only mocks. At a minimum cover these cases:

| Test Case | Action | Expected Outcome |
|---|---|---|
| Load FilteredRowSet | Populate dept 7 employees then close Connection | RowSet still traverses loaded rows |
| Filter ACTIVE | `setFilter(new ActiveEmployeePredicate())` | Only An is visible in loop |
| Remove filter | `setFilter(null)` and iterate again | Both An and Bình appear, no lost rows |
| Empty result set | Populate FilteredRowSet from SQL returning 0 rows | `next()` returns `false`, getters not called |
| Predicate reads wrong column | Rename `status` alias or omit column from SELECT | Error surfaces clearly |
| Exact join | Both employees and departments have id 7 | An and Bình joined with Engineering |
| No matching department | One side lacks matching id | Inner join emits no unmatched rows |
| Mismatched match key types | One side returns `VARCHAR`, other `BIGINT` | Verify explicit error or exact behavior; do not assume implicit cast |
| Duplicate join keys | Multiple rows share key on both sides | Verify cardinality and no accidental business duplication |
| Other join type | Test `LEFT_OUTER_JOIN` if needed | Use only when `supportsJoinType` returns true and results match |
| Post-join metadata | Print column labels/names via `getMetaData()` | Mapper reads the exact needed columns |
| DB changes after populate | Rename department in DB after closing Connection | Old RowSet does not auto-refresh |
| Transaction during load | Two SELECTs under suitable isolation | Verify snapshot consistency if required by business |
| Large row counts | Load 100, 10,000, 100,000 rows | Measure heap, latency, populate and join speed |
| Sync back to DB | Edit RowSet in a separate example | Verify writer setup and conflict handling; do not confuse with filter |

### Practice Exercise

Build a department admin view using the sample dataset from Section 3:

1. Query department 7 employees via `PreparedStatement`, populate a `FilteredRowSet`, close the Connection, and count rows before and after applying the ACTIVE predicate.
2. Create another predicate filtering by **name containing a substring** (e.g., `"n"`), implement all `Predicate` overloads, and define `NULL` string handling if allowed by the schema.
3. Populate departments into a separate `CachedRowSet`, create a `JoinRowSet` with explicit match columns, and map the output into Java records.
4. Rename a department in the DB after creating the snapshots; prove the offline join uses the old data until reloaded.
5. Add a department with no employees, compare `INNER_JOIN` output against the requirement "keep all departments"; check `LEFT_OUTER_JOIN` support or write an SQL `LEFT JOIN`.
6. Measure duration and memory of **SQL WHERE + JOIN** versus **populate + FilteredRowSet + JoinRowSet** on a large dataset. Record rows transferred from the DB vs. rows remaining after filtering.
7. Add a test confirming filtering is not an authorization control: SQL must restrict data by permissions before rows may enter the RowSet.

## 15. Summary

- **`FilteredRowSet`** is a RowSet supporting a **`Predicate`** to filter the view of loaded rows, fitting small offline datasets that need filter changes in Java.
- **`JoinRowSet`** is a RowSet supporting combining data from other RowSets via **match columns**, helpful for datasets already in memory; verify **join types** supported by the provider.
- **SQL `WHERE`/`JOIN` is usually the better choice for large or unloaded datasets**, because the DB has an optimizer, indexes, and pre-transfer filtering.
- **Offline means working with a snapshot**, not auto-refreshing or auto-committing. Writing changes back to the DB requires separate mechanisms, conflict handling, and transaction boundaries.
- **Both interfaces require testing for metadata, memory overhead, RowSet lifecycle, and driver/provider behavior**. Java-side filtering or joining must never be treated as a security control, transaction replacement, or multi-table update guarantee.
