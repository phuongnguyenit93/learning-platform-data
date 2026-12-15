# Parameterized query — Specifying parameterized queries to keep data separate from SQL

## 1. Goal of the security requirement

A search feature receives a customer name and concatenates it into SQL. The development team adds a character check, then creates a `PreparedStatement` from the concatenated string and assumes the query is safe.

The problem lies in when data becomes syntax. If an input value was already concatenated into SQL text prior to preparing the statement, calling `prepareStatement` afterward cannot restore the lost boundary.

**Parameterized query** is the practice of keeping the query template and data values separate: the application defines the SQL structure, places parameter markers in value positions, and passes data via the driver or framework's binding API.

In the security requirements module, the goal must be specified as follows:

> Values influenced by untrusted sources must be passed into queries via an appropriate binding mechanism. Choices that alter SQL structure must be fixed or mapped from business options onto an application-owned set of structures.

This requirement applies to data from requests, imports, messages, other services, and stored data that is later reused. A data source residing in the database does not automatically make it a trusted SQL fragment.

OWASP clearly distinguishes value parameters from structural parts such as table names, column names, and sort directions. Reference [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet).

## 2. Boundary between SQL template and values

### 2.1. How string concatenation breaks the boundary

```java
// Unsafe: customerName has become part of the SQL text.
String sql =
        "SELECT id FROM customers WHERE customer_name = '"
        + customerName
        + "'";

PreparedStatement statement = connection.prepareStatement(sql);
```

The class name `PreparedStatement` is insufficient evidence. In the example, there is no parameter marker for `customerName`; the driver receives an SQL string already containing concatenated data.

Replacing `+` concatenation with string interpolation or templates does not alter this property if the result remains SQL text with embedded input.

### 2.2. Templates and data travel two separate paths

```java
String sql =
        "SELECT id FROM customers WHERE customer_name = ?";

try (PreparedStatement statement =
        connection.prepareStatement(sql)) {

    statement.setString(1, customerName);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            long customerId = rows.getLong("id");
            // Handle result per application permissions and business logic.
        }
    }
}
```

Here, the query template stays invariant as `customerName` changes. The driver receives the value via `setString` instead of the application manually adding quotes and escaping.

If a name is `O'Neil`, the apostrophe is data within the value, not a reason to alter the name or build a special SQL branch. A string shaped like an SQL expression must likewise stay in the role of data at the parameter position.

Detailed execution mechanics may vary across drivers and databases. Security requirements must verify the supported binding API, configuration, and execution path, without relying on guesses that every driver always creates the exact same server-side prepared statement object.

### 2.3. Parameter markers do not go inside SQL quotes

```sql
-- Correct: marker sits in a value position.
WHERE customer_name = ?

-- Wrong intent: this is a literal containing a question mark, not a bound value.
WHERE customer_name = '?'
```

Do not manually add quotes around parameter markers to “help SQL know it's a string.” Type and value are passed via the corresponding setter or bind API.

Oracle documents creating statements and supplying values via setters in [Using Prepared Statements](https://docs.oracle.com/javase/tutorial/jdbc/basics/prepared.html).

## 3. What parameterization protects and what it does not

| Issue | Does parameterization help solve it? | Additional control |
|---|---|---|
| String value interpreted as SQL | Yes, when bound properly and not re-interpreted at another layer | Inspect all sinks and downstream dynamic SQL |
| Caller selects arbitrary columns or sort directions | Not automatically solved | Map to fixed structures |
| Query missing tenant condition | No | Authorization and data scope |
| LIKE search has unintended wildcards | Does not alter wildcard semantics | Pattern policy and wildcard escaping if needed |
| Valid yet very expensive query | No | Input limits, pagination, timeouts, and query design |
| Over-privileged database account | No | Least privilege and role separation |
| Logs contain sensitive parameter values | No | Logging policy and driver/APM configuration |
| Data read back and concatenated into another query | Does not protect the second query | Re-bind on subsequent usage |
| Wrong transaction or out-of-scope update | No | Proper business conditions and transactions |

Do not issue a requirement saying “all queries use PreparedStatement so input validation is unnecessary.” Validation still checks whether values match expected type, length, range, and business meaning.

Conversely, a validated value must still be bound. The two controls govern two distinct boundaries: permitted data and keeping data from becoming SQL structure.

## 4. Parts that cannot become identifiers via binding

In ordinary queries, parameter markers represent **values**, not table names, column names, or SQL keywords.

The example below does not mean selecting a column by bound name:

```sql
SELECT ? FROM orders
```

Depending on the DBMS and context, this may return a constant value for every row or be invalid for the intended purpose. Similarly, `ORDER BY ?` is not a general mechanism for callers to submit sort column names.

An API with parameter `sort=createdNewest` should map that choice onto application-defined structures:

```text
createdNewest -> created_at DESC, id ASC
createdOldest -> created_at ASC, id ASC
amountHigh    -> amount DESC, id ASC
```

The application appends only the right-hand value from the mapping table, never the `sort` string sent by the client.

This illustrates that not every string concatenation during query construction implies injection. Concatenating fixed fragments owned by the application can be a valid implementation. Prove the provenance of fragments rather than simply searching code for `+`.

A regex for column names also fails to determine whether the caller may pick that column. A syntactically valid identifier can point to unauthorized data or an expression outside product functionality.

If dynamic identifiers are genuinely needed in a specialized administrative system, an authorization model, identifier allowlist, and database-specific identifier quoting mechanism are required. Never substitute value binding or string-literal escaping for identifier quoting.

## 5. Building a contract for an order lookup endpoint

Suppose an endpoint reads orders by tenant, status, and sort mode. The illustrative system uses PostgreSQL via JDBC with a schema having `tenant_id` as a UUID string, `status` as text, `amount` as numeric, and `id` as integer.

| Component | Permitted source | How placed in query |
|---|---|---|
| Tenant | Server authentication and authorization context | Bind as a value |
| Status | Business enum | Bind mapped value |
| Sort | One of the published API choices | Fixed SQL fragment in enum |
| Page size | Integer within 1..100 | Bind per supported PostgreSQL syntax |
| Table and column names | Application code | Fixed |
| Tenant condition | Query template | Always present, never an optional filter |
| Error values | Application error codes | Never concatenated into SQL or echoing raw payloads |

Thresholds and enum values are examples, not standards applicable to every system.

Tenant ID must not be read from a request field and labeled “authenticated tenant.” The server must establish which scope the caller belongs to and whether the operation is authorized.

Similarly, binding an `orderId` does not prove the caller may read that order. Queries still need scope conditions matching the permission model.

## 6. Java example: bind values, map structural parts

The snippet below illustrates a read query. Connections and transactions are owned by the caller layer; the method closes only the statement and result set it creates.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class OrderQueryExample {
    public enum OrderStatus {
        NEW, PAID, CANCELLED;

        public static OrderStatus fromApi(String value) {
            if (value == null) {
                throw new IllegalArgumentException("STATUS_REQUIRED");
            }

            return switch (value) {
                case "new" -> NEW;
                case "paid" -> PAID;
                case "cancelled" -> CANCELLED;
                default -> throw new IllegalArgumentException(
                        "STATUS_NOT_ALLOWED");
            };
        }
    }

    public enum SortOption {
        CREATED_NEWEST("created_at DESC, id ASC"),
        CREATED_OLDEST("created_at ASC, id ASC"),
        AMOUNT_HIGH("amount DESC, id ASC");

        private final String sql;

        SortOption(String sql) {
            this.sql = sql;
        }

        public static SortOption fromApi(String value) {
            if (value == null) {
                throw new IllegalArgumentException("SORT_REQUIRED");
            }

            return switch (value) {
                case "createdNewest" -> CREATED_NEWEST;
                case "createdOldest" -> CREATED_OLDEST;
                case "amountHigh" -> AMOUNT_HIGH;
                default -> throw new IllegalArgumentException(
                        "SORT_NOT_ALLOWED");
            };
        }
    }

    public record OrderSummary(
            long id,
            String status,
            BigDecimal amount) {
    }

    public static List<OrderSummary> list(
            Connection connection,
            UUID authenticatedTenantId,
            OrderStatus status,
            SortOption sort,
            int pageSize) throws SQLException {

        Objects.requireNonNull(connection);
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(status);
        Objects.requireNonNull(sort);

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("PAGE_SIZE_OUT_OF_RANGE");
        }

        String sql =
                "SELECT id, status, amount FROM orders "
                + "WHERE tenant_id = ? AND status = ? "
                + "ORDER BY " + sort.sql + " LIMIT ?";

        List<OrderSummary> result = new ArrayList<>();

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {

            // tenant_id in the illustrative schema is a string column.
            statement.setString(1, authenticatedTenantId.toString());
            statement.setString(2, status.name());
            statement.setInt(3, pageSize);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    result.add(new OrderSummary(
                            rows.getLong("id"),
                            rows.getString("status"),
                            rows.getBigDecimal("amount")));
                }
            }
        }

        return List.copyOf(result);
    }
}
```

Read the assumptions carefully:

- `authenticatedTenantId` must come from a trusted authorization path; the variable name alone creates no trust.
- `sort.sql` fragments can only be one of the three constants declared by the enum.
- Tenant, status, and page size values are all bound.
- Setters match the illustrative schema; if the tenant column is a native UUID type, use mappings suited to the actual database and driver.
- `LIMIT ?` syntax is used for the PostgreSQL example and should not be assumed verbatim for every database.
- The tenant condition is a mandatory template component, never disappearing when another filter is empty.

JDBC setters must be compatible with the SQL type at the parameter position. Parameter indices start at 1. See [Java PreparedStatement API](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html).

Capping returned rows does not equate to capping total execution cost. A query can still scan or sort substantial data before returning results. Timeouts, indexes, and query budgets are complementary requirements.

## 7. Common pitfalls when applying binding

### 7.1. IN lists are not a CSV string

```sql
WHERE id IN (?)
```

Binding `"10,20,30"` into one marker does not pass three numbers. It is a single typed value sent by the driver. Do not switch to CSV string concatenation to “fix” the issue.

One option is generating the number of markers from the **bounded element count**, then binding each element:

```java
// ids has been parsed into List<Long>, containing no nulls,
// with 1..100 elements; tenantId comes from an authorized context.
String markers = String.join(
        ",", java.util.Collections.nCopies(ids.size(), "?"));

String sql =
        "SELECT id FROM orders WHERE tenant_id = ? "
        + "AND id IN (" + markers + ")";

try (PreparedStatement statement =
        connection.prepareStatement(sql)) {

    statement.setString(1, tenantId.toString());

    for (int i = 0; i < ids.size(); i++) {
        statement.setLong(i + 2, ids.get(i));
    }

    // Execute and process ResultSet per method contract.
}
```

The fragment appended to SQL contains only program-generated markers, never ID values. Handle empty lists explicitly, such as returning an empty result per business logic; never drop the entire ID condition and accidentally broaden the query.

Some databases or frameworks support array binding or collection expansion. Use only per actual contract and configuration; do not assume every JDBC driver handles collections identically.

### 7.2. LIKE: syntactic safety is not enough for search semantics

If `"%"` is bound into a LIKE pattern, the value remains data, yet carries wildcard semantics. This is not necessarily SQL injection; it may be a search feature broader than intended.

If the product wants literal matching, define how wildcards are escaped. For instance, PostgreSQL using `!` as an explicitly chosen escape character:

```java
static String escapeLikeLiteral(String value) {
    return value
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
}
```

```java
String sql =
        "SELECT id FROM customers "
        + "WHERE tenant_id = ? "
        + "AND customer_name LIKE ? ESCAPE '!'";

try (PreparedStatement statement =
        connection.prepareStatement(sql)) {

    statement.setString(1, tenantId.toString());
    statement.setString(2, "%" + escapeLikeLiteral(term) + "%");

    // Execute per limits and search policy.
}
```

Concatenation inside the parameter value does not turn it into SQL. The result remains bound. The helper above handles LIKE semantics, not manually escaping literals for SQL concatenation.

Wildcard symbols and the ESCAPE mechanism are described in [PostgreSQL Pattern Matching](https://www.postgresql.org/docs/current/functions-matching.html). Literal vs. pattern matching policy must be chosen before writing helpers.

### 7.3. Null, missing filters, and empty strings are different cases

Binding SQL NULL to `column = ?` does not give it the same meaning as `column IS NULL`. SQL null rules must be reflected in the design.

If business logic requires filtering rows with null values, pick a fixed template branch using `IS NULL`. If an omitted field means omitting the filter, specify that separately. Never let null handling inadvertently drop tenant or permission conditions.

When binding nulls, use the API and SQL type appropriate for the driver, such as `setNull` with a defined SQL type. Do not concatenate the word `NULL` into SQL via string-based branching.

### 7.4. Batches and statement reuse

With batching, every value set must be properly bound for each item before adding to the batch. If a statement is reused and a parameter is left unset, stale values can cause incorrect business operations.

Do not share a mutable statement across concurrent requests or different tenants as an ad-hoc optimization. Statement lifecycle management and caching must align with the library and connection pool in use.

Binding correctness must align with transactions: whether a failing batch rolls back entirely or reports partial results is a separate business decision.

## 8. ORMs, query builders, and stored procedures

### 8.1. ORMs do not protect query strings manually assembled by the app

A framework with a bind API can still be misused:

```text
Wrong: build JPQL/HQL/SQL by concatenating user values into strings.
Right: application-owned templates passing values through the framework's bind API.
```

Query builders must be evaluated per API. A method for raw SQL or raw expressions can bypass boundaries preserved by standard typed methods.

Do not conclude “using an ORM means no injection.” Inventory raw queries, native queries, reporting queries, and dynamic filters.

### 8.2. Stored procedures safe outside may still be unsafe inside

An application might call a procedure with proper parameters, yet the procedure concatenates that value into dynamic SQL. That second interpretation remains a sink needing protection.

Specifications must cover SQL inside the procedure: data uses proper binding, while dynamic structures come from fixed sources or permitted mappings. Using `CallableStatement` in Java does not prove the procedure body is safe.

PostgreSQL distinguishes values passed via `USING` from identifiers requiring separate handling when executing dynamic SQL. Reference [PostgreSQL — Executing Dynamic Commands](https://www.postgresql.org/docs/current/plpgsql-statements.html#PLPGSQL-STATEMENTS-EXECUTING-DYN).

### 8.3. Stored data must still be bound when read back

A report name safely stored via a bound INSERT can still cause issues if a nightly job reads that name and concatenates it into another query.

Safety at initial storage does not become a permanent property of the string. Every time data crosses an SQL interpretation boundary, it must remain in the role of data.

## 9. Security requirements set and evidence

The IDs below are an illustrative project set. They must be linked to concrete repositories, procedures, endpoints, or jobs.

### PQ-01 — All dynamic values bound at sinks

Data values influenced by external sources must pass through bind APIs prior to query execution. Do not concatenate or interpolate values into SQL text.

**Evidence:** sink inventory; query templates and bind calls; inspection of data flows from requests, imports, and previously stored data.

### PQ-02 — Dynamic structures come solely from application-owned sources

Tables, columns, sort expressions, and structural fragments must be fixed or chosen from a finite application mapping. Fields outside the selection set must be rejected.

**Evidence:** enums or mappings; tests submitting out-of-set structures; observed query shapes.

### PQ-03 — No re-interpretation of data at downstream layers

Procedures, query builders, helpers, and downstream jobs must not turn bound parameters into SQL via uncontrolled string concatenation.

**Evidence:** inspection of procedure bodies and raw queries; store-then-reuse data tests.

### PQ-04 — Type-correct and complete parameter binding

Each query branch must match marker counts, order, types, and bound values. Nulls and empty lists must have defined behavior.

**Evidence:** tests for every filter branch, batches, nulls, numeric boundaries, and element counts.

### PQ-05 — Authorization kept independent of injection defense

Tenant scope or resource permission conditions must be properly enforced on all relevant queries. Binding an ID must never serve as evidence of access rights.

**Evidence:** multi-tenant fixtures; properly scoped read results and write effects; permission conditions never vanish when filters are empty.

### PQ-06 — No fallback to SQL concatenation on error

Binding, data-type, or driver configuration errors must not trigger a retry branch using concatenated queries. Errors must flow through the defined handling mechanism.

**Evidence:** fault injection for prepare/bind/execute failures; no fallback raw query containing payloads.

### PQ-07 — Bounding data and query work

Inputs must enforce appropriate limits on length, element count, value ranges, row counts, and query time or resources. Parameterization must not be used to skip these limits.

**Evidence:** tests with valid large queries, over-limit ID lists, pagination, and deployed limit settings.

### PQ-08 — Protecting data at the observability layer

SQL tracing, APM, driver logs, and error logs must not leak secrets or sensitive data via parameter values or rendered queries. Enabling debug mode must not violate this policy.

**Evidence:** inspection of logs and traces using synthetic data; verification of error paths and support configurations.

### PQ-09 — Verification on actual drivers and databases

Binding features and data types must be verified against supported combinations of drivers, databases, and deployment configurations. Changes affecting query generation or binding require compatibility tests.

**Evidence:** integration tests; configuration versions; results for Unicode, nulls, collections, and dynamic queries.

## 10. Designing tests that prove the boundary

### 10.1. Checking templates and bind calls

At the repository level, test doubles or controlled instrumentation can verify:

- SQL templates contain no interpolated input values.
- Parameters are bound at the exact positions and types.
- Sorts and structural fragments come only from fixed mappings.
- Every branch retains mandatory scope conditions.
- Errors do not open another raw execution path.

Do not merely assert that `prepareStatement` was called. The opening example called that method too while concatenating data into SQL.

### 10.2. Semantic integration testing

Use a test database with dummy data containing at least:

1. Two tenants with distinct data.
2. Values containing quotes and valid Unicode.
3. Values containing strings resembling SQL operators or comments.
4. Data for testing nulls and empty strings.
5. Values containing `%`, `_`, and the escape character for LIKE searches.
6. Empty, single-element, and maximum-limit ID lists.

Expected outcomes must be defined per business logic. For instance, searching for an SQL-shaped string must not expand to the entire table; yet if the database holds a record matching that exact string and the caller is authorized, returning that record is the right behavior.

Avoid a rule stating “all strings with quotes must be rejected.” That breaks valid data without proving binding works.

### 10.3. Verifying side effects, not just responses

For INSERT, UPDATE, or DELETE, verify that data actually mutated within permitted scope and transactions behaved properly. An error response is insufficient if the system already committed an update beforehand.

For read queries, verify returned row and column sets, not solely HTTP status codes. A query free of injection can still return another tenant's data due to missing permission conditions.

### 10.4. Distinguishing displayed queries from execution mechanics

Some tracing tools display SQL with rendered values for readability. That display format does not prove the application concatenated strings or skipped binding.

Conversely, a log printing a template with question marks does not prove real values were bound properly. Evidence must come from code paths, driver calls, or appropriate instrumentation, combined with integration tests.

Do not enable sensitive parameter logging in production solely to gather evidence. Dummy data and controlled test scopes generally suffice for verification.

## 11. Illustrative acceptance matrix

| Scenario | Expected outcome | Core evidence |
|---|---|---|
| Name `O'Neil` | Handled as data per contract | Bound value and exact result |
| String resembling SQL condition | Does not alter query shape or scope | Stable SQL template, accurate returned data |
| Out-of-mapping sort | Rejected prior to execution | No raw ORDER BY from caller |
| Another tenant's UUID | Does not expand privileges | Server context and multi-tenant fixture |
| IN with multiple IDs | One bind per element or proper collection API | Marker count and bind order |
| Empty IN | Finalized behavior, never drops filter | Empty result or error per contract |
| LIKE containing `%` or `_` | Matches chosen literal/pattern semantics | No confusion between SQL safety and search semantics |
| Null or missing field | Exact defined query branch | Permission conditions preserved |
| Stored-then-reused data | Still bound at downstream sink | No second-order concatenated query |
| Procedure with dynamic SQL | Values never become internal syntax | Procedure audit and integration tests |
| Driver or bind error | No fallback raw query | Observation of error path |
| Debug or trace enabled | No sensitive data leaked | Audited log/trace payloads |
| Valid yet oversized query | Capped per budget | Not relying on parameterization for resource control |

A fixed payload set does not replace a sink and query-branch inventory. If reporting or import features use a different query path, they require separate evidence.

## 12. Common pitfalls when writing requirements

| Insufficient phrasing | What is missing | Clearer specification |
|---|---|---|
| “Use PreparedStatement” | Query may already concatenate input | Separate template from values and name bind API |
| “Input is escaped so concatenation is fine” | Escaping depends on type and dialect, error-prone | Binding for values, mapping for structure |
| “Use `?` for column names” | Markers do not become identifiers | Select fragments from fixed mapping |
| “ORM makes it safe” | Raw and string queries can still fail | Cover all sinks and raw APIs |
| “Stored procedure is called with parameters” | Procedure body may concatenate dynamic SQL | Inspect internal interpretation too |
| “No SQL injection so no ACL needed” | Queries can still read the wrong tenant | Require independent permission scope |
| “`%` is bound so it searches literally” | Wildcards still carry LIKE semantics | Finalize semantics and escape wildcards when needed |
| “Prepared queries are always faster” | Plans and performance depend on workload | Measure performance separately; do not infer from injection control |
| “Template logs with `?` are enough proof” | Does not prove execution path | Combine code path, binding, and integration |
| “All data in DB is trusted” | Data may have been user-created earlier | Re-bind at every sink |

Parameterization is a critical syntactic-safety mechanism, not a label that can be stamped on an entire application from a single repository layer. Requirements should define scope and exceptions to be addressed with concrete evidence.

## 13. Applied exercise

An endpoint receives `customerName`, `sort`, `ids`, and `tenantId`. The backend uses PreparedStatement yet concatenates customerName and sort into SQL. The ID list is turned into CSV. A reporting job calls a stored procedure containing dynamic SQL.

Write a replacement specification:

1. Identify which fields are values and which are structural choices.
2. Select a trusted tenant source and permission conditions to retain in the query.
3. Design binding for customerName and the ID list.
4. State behavior for empty lists, nulls, and out-of-bounds values.
5. Create a finite sort mapping and rejection behavior for out-of-set choices.
6. Describe what must be inspected inside the stored procedure.
7. Write test cases for valid data containing quotes and Unicode.
8. Define evidence for second-order injection and error fallbacks.
9. Identify which data must never appear in SQL traces or logs.

The result must link each requirement to query templates, bind slots, and evidence. Do not stop at swapping a Statement class for a class named PreparedStatement.

## 14. References

- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet): boundary between SQL values and structure.
- [Oracle — Using Prepared Statements](https://docs.oracle.com/javase/tutorial/jdbc/basics/prepared.html): JDBC prepared statement usage patterns.
- [Java PreparedStatement API](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): binding and parameter types.
- [PostgreSQL — PREPARE](https://www.postgresql.org/docs/current/sql-prepare.html): parameters and server-side prepared statement objects.
- [PostgreSQL — Pattern Matching](https://www.postgresql.org/docs/current/functions-matching.html): LIKE semantics and escape characters.
- [PostgreSQL — Executing Dynamic Commands](https://www.postgresql.org/docs/current/plpgsql-statements.html#PLPGSQL-STATEMENTS-EXECUTING-DYN): dynamic SQL inside procedures.

A parameterized query requirement achieves sufficient clarity when it defines the SQL owned by the application, bound data, and places where data could be re-interpreted. Evidence must show that boundary holds across actual query branches while permission scopes and resource limits remain enforced.
