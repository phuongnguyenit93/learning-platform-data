# Handling Multiple Result Sets When Supported by Driver and Database Engine

A single JDBC execution can return multiple row sets. For example, a stored procedure returns a list of departments first, followed by a list of employees. MyBatis has mechanisms for mapping those result sets, though usability still depends on the statement, database engine, and actual JDBC driver.

What matters is keeping the contract clear: how many row sets there are, in what order they appear, what columns each set has, and whether sets are returned independently or joined into an object graph.

## 1. Distinguishing Possible Result Types

| Result Form | Meaning | Handling to Consider |
|---|---|---|
| One multi-row `ResultSet` | One row set from one query | Ordinary `resultType` or `resultMap` |
| Multiple consecutive `ResultSet`s | One execution returns multiple row sets | Multiple result maps or `resultSets` mechanism for linking |
| Update count | Rows affected by a write command | Not a row set to map into entities |
| Single OUT parameter | Value returned through a parameter | Appropriate `mode=OUT` parameter mapping |
| Cursor OUT parameter | Parameter returning a cursor per driver/vendor | Corresponding cursor/OUT mapping, not automatically like consecutive result sets |

Do not put `resultSets` on an OUT parameter and treat the two mechanisms as one. Nor treat an update count appearing between results as an empty entity list.

## 2. Example Contract: Departments and Employees

We use two row sets:

```text
Result set 1: departments
    department_id | department_name

Result set 2: employees
    employee_id | employee_name | department_id
```

The same data can be represented in two ways in Java:

- Two independent lists: a list of departments and a list of employees.
- A list of departments, each with an employee collection linked by `department_id`.

The two approaches have different configuration and result shapes. Choose based on caller needs, not merely because one takes fewer lines of XML.

## 3. Illustrative SQL Server Stored Procedure

T-SQL example:

```sql
CREATE PROCEDURE dbo.load_department_report
    @active BIT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT department_id, department_name
    FROM department
    WHERE is_active = @active
    ORDER BY department_id;

    SELECT e.employee_id, e.employee_name, e.department_id
    FROM employee e
    JOIN department d ON d.department_id = e.department_id
    WHERE d.is_active = @active
    ORDER BY e.department_id, e.employee_id;
END;
```

The procedure always emits two SELECTs in that order, even when one set has no rows. `SET NOCOUNT ON` reduces unnecessary row-count notices in multi-step procedures.

This is SQL Server syntax, not a shared procedure definition for PostgreSQL, MySQL, and Oracle. Those environments need their own syntax and result-return contracts.

A procedure containing multiple SELECTs also does not mean every driver exposes results through the exact same API. Verify the JDBC path the application uses.

## 4. First Approach: Mapping into Independent Lists

Suppose there are two JavaBeans:

```text
DepartmentRow
    Long id
    String name

EmployeeRow
    Long id
    String name
    Long departmentId
```

The classes have accessors and constructors suitable for MyBatis mapping. You can declare:

```xml
<mapper namespace="example.report.DepartmentReportMapper">

    <resultMap id="departmentMap" type="example.report.DepartmentRow">
        <id property="id" column="department_id"/>
        <result property="name" column="department_name"/>
    </resultMap>

    <resultMap id="employeeMap" type="example.report.EmployeeRow">
        <id property="id" column="employee_id"/>
        <result property="name" column="employee_name"/>
        <result property="departmentId" column="department_id"/>
    </resultMap>

    <select id="loadIndependent"
            statementType="CALLABLE"
            resultMap="departmentMap,employeeMap">
        {call dbo.load_department_report(#{active,mode=IN,jdbcType=BIT})}
    </select>

</mapper>
```

Mapper:

```java
public interface DepartmentReportMapper {
    List<?> loadIndependent(@Param("active") boolean active);
}
```

With a two-result-set contract and two result maps processed successfully, the outer result holds the corresponding lists: the first element is the list of `DepartmentRow`, and the second is the list of `EmployeeRow`.

MyBatis has a flattening rule when only a single result list is collected. Therefore, do not assume every execution—including when a procedure returns the wrong number of row sets—has the same two-level nested structure.

At the persistence layer, validate the shape and convert to a strongly typed report DTO instead of letting services in multiple places call `get(0)`/`get(1)` with unchecked casts.

### 4.1. A Typed List Validation Helper

```java
public static <T> List<T> requireRows(Object value, Class<T> rowType) {
    if (!(value instanceof List<?>)) {
        throw new IllegalStateException("Result is not a list");
    }

    List<?> rawRows = (List<?>) value;
    List<T> rows = new ArrayList<>(rawRows.size());
    for (Object rawRow : rawRows) {
        rows.add(rowType.cast(rawRow));
    }
    return rows;
}
```

After verifying the number of result sets per contract:

```java
List<?> result = mapper.loadIndependent(true);
if (result.size() != 2) {
    throw new IllegalStateException("Report must contain two result sets");
}

List<DepartmentRow> departments =
        requireRows(result.get(0), DepartmentRow.class);
List<EmployeeRow> employees =
        requireRows(result.get(1), EmployeeRow.class);
```

This check protects the Java side against an unexpected shape; it does not replace testing the procedure contract. Two empty sets must still be returned in the designed order and count.

## 5. Second Approach: Linking Child Result Set into a Collection

If you want to return a list of departments with their employees, use a `Department` model with `id`, `name`, and `List<EmployeeRow> employees`.

```xml
<resultMap id="departmentWithEmployees" type="example.report.Department">
    <id property="id" column="department_id"/>
    <result property="name" column="department_name"/>

    <collection property="employees"
                ofType="example.report.EmployeeRow"
                resultSet="employees"
                column="department_id"
                foreignColumn="department_id">
        <id property="id" column="employee_id"/>
        <result property="name" column="employee_name"/>
        <result property="departmentId" column="department_id"/>
    </collection>
</resultMap>

<select id="loadDepartments"
        statementType="CALLABLE"
        resultSets="departments,employees"
        resultMap="departmentWithEmployees">
    {call dbo.load_department_report(#{active,mode=IN,jdbcType=BIT})}
</select>
```

The mapper can return:

```java
List<Department> loadDepartments(@Param("active") boolean active);
```

This is an alternative approach for the same procedure, not a requirement to add `employeeMap` to the top-level result map list of this statement.

### 5.1. Meaning of Names and Columns

| Configuration | Role |
|---|---|
| `resultSets="departments,employees"` | Assigns logical names to result sets in the order returned |
| `resultSet="employees"` on collection | Specifies that collection data comes from the second logical set |
| `column="department_id"` | Key on the department row used for linking |
| `foreignColumn="department_id"` | Key on the employee row referencing the department |
| `<id>` elements | Help determine object identity during mapping |

The name `employees` is a logical name used by MyBatis, not a database requirement to name that result set. The actual order is still supplied by the procedure and driver.

If the child result set references a department missing from the parent set, it does not automatically fabricate a complete department in business terms. SQL must ensure relationships and data scope match the intended contract.

## 6. Linking Keys and Column Shapes Must Be Stable

Both sets must agree on the meaning of `department_id`. Do not let the parent set use one business key while the child set returns a different code that merely happens to share the column name.

Use clear column aliases if actual SELECTs JOIN multiple tables. Generic names like `id` and `name` in multiple places can make mapping hard to read or point to the wrong column.

For composite keys, design linking completely per the MyBatis mapping capabilities in use, without omitting a required component and treating the remaining key as unique.

If the procedure changes SELECT order or prepends a diagnostic SELECT, logical names and result-map lists can drift out of alignment. Changes to the result-set contract should be managed like changes to a data API.

## 7. Update Counts Can Appear Between Row Sets

A procedure may both write data and SELECT. At the JDBC layer, the result stream can interleave update counts with result sets.

```text
Result 1: update count
Result 2: departments result set
Result 3: update count
Result 4: employees result set
```

JDBC provides APIs such as `getResultSet`, `getUpdateCount`, and `getMoreResults` to step through results. MyBatis handles result streams as supported by the driver, yet that does not turn an update count into a result map.

In environments like SQL Server, keeping procedures free of unnecessary notices and side results makes the contract easier to control. Even so, test with the real driver and procedure, especially when triggers or nested operations can affect the result stream.

## 8. Key Differences Across Database Engines

| Environment | What to Determine |
|---|---|
| SQL Server | Procedures can return multiple row sets; watch update counts, SELECT order, and driver |
| MySQL | Procedures with multiple SELECTs can return multiple results under appropriate Connector/J mechanisms |
| PostgreSQL | Functions returning one row set, procedures, and cursor usage have distinct contracts; do not assume SQL Server equivalence |
| Oracle | Many APIs use OUT `REF CURSOR` or version/driver-specific result mechanisms |

For MySQL, an option allowing multiple SQL statements concatenated in a single string and calling a stored procedure returning multiple row sets are two distinct things. Do not turn on a multi-query setting just because you see two SELECTs inside a procedure body without verifying what the driver actually needs.

For Oracle, OUT cursors usually require `mode=OUT`, `jdbcType=CURSOR` parameter mappings and corresponding result maps. That is a different configuration path from `resultSets="departments,employees"` in the consecutive-result-sets example.

To support multiple vendors, use statements by `databaseId` or a separate persistence layer for differing contracts. Do not force every cursor and result-set style into the same `{call ...}` snippet when return shapes differ.

## 9. Transactions and Read Timing

A single procedure call does not automatically guarantee two SELECTs reflect the same snapshot in every environment. That also depends on transactions, isolation levels, and procedure logic.

If departments and employees must be consistent as of a specific snapshot, design the database transaction and read mechanism per requirements. Do not deduce that "one round trip" equals "one frozen snapshot."

If the procedure also writes data, describe and coordinate write effects properly with the MyBatis session/transaction. A statement declared to receive result sets can still modify data; MyBatis versions supporting metadata like `affectData` must be configured in line with the statement contract.

Do not cache results from a procedure with write effects as though it were a pure SELECT. Caching, flushing, and write-effect flags must be verified along the actual call path.

## 10. Memory and Resource Lifecycle

Mapping multiple result sets into lists still holds all those objects in memory. Reducing JDBC round trips does not automatically reduce heap usage.

With collection linking, MyBatis also maintains state to locate parent objects and attach child rows. If datasets are large, consider scoping the data, batch reading, or designing a different query interface.

Do not assume `Cursor` is a way to return multiple consecutive lists or a streaming solution for every multi-result-set mapping style. API and driver capabilities must be evaluated separately.

Consuming and closing resources must still stay within a valid session/connection scope. In Spring, let MyBatis-Spring manage sessions per transaction; do not retain an object tied to a closed ResultSet for later use.

## 11. When to Use Multiple Result Sets?

This approach can be useful when related datasets must be retrieved in one call, a procedure is an existing data contract, or you want to avoid duplicating parent data across a wide JOIN.

However, it creates coupling to result-set ordering, driver behavior, and procedure logic. For two small independent queries or data needing separate pagination, two clear Mappers can be easier to maintain than a confusing multi-level API.

If you choose to use it, wrap results into a report DTO or a clearly structured model at the persistence boundary. Do not let nested `List<?>` structures leak across business layers.

## 12. Verifying the Contract in a Representative Environment

| Scenario | What to Confirm |
|---|---|
| Both sets have data | Right order, object types, and mapped columns |
| First set empty, second has rows | Result shape and relational semantics remain valid |
| Child set empty | Departments still return per contract; collection has expected state |
| Interleaved update counts | Driver/MyBatis advances to the right row sets |
| Procedure adds or drops a SELECT | Contract change is caught instead of silently returning bad data |
| Child key misses parent | SQL/mapping behaves as designed without mis-attaching |
| Two different vendors | Right result-set/cursor mechanism on each execution path |
| Large dataset | Heap, connection hold time, and total latency are acceptable |

Tests must go through the real procedure, JDBC driver, and Mapper. Mocking the Mapper to return two prebuilt lists only tests the consumer layer, not how the driver exposes multiple result sets.

If the test environment uses a different database than deployment, a passing test does not prove identical support for procedures, OUT cursors, or update-count streams.

## 13. Implementation Principles

Define the count, order, and schema of row sets upfront, then pick independent mapping or collection linking as appropriate. Keep logical `resultSets` names aligned with the procedure contract and distinguish them from OUT cursors and update counts.

Finally, verify on the target driver and database engine while measuring memory and transaction lifecycles. MyBatis can map multiple results in a single execution, but the data-return contract must be designed and maintained explicitly.
