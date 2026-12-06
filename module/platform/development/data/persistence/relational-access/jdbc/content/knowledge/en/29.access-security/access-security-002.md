# Controlling Table Names, Column Names, and Sort Directions with an Allowlist

In **JDBC**, `PreparedStatement` is a vital tool for safely passing **data values** into SQL. For example, `WHERE tenant_id = ?` or `WHERE status = ?` lets the application use `setLong` and `setString` instead of concatenating input data into the SQL statement. However, there is an often-overlooked limitation: **you cannot use `?` in place of a table name, column name, `ASC`, or `DESC` keyword**.

This is a familiar challenge when designing reporting, search, and pagination APIs. A client may request to view `orders` or `invoices` data, sorted by `amount` or `createdAt`, ascending or descending. If the server concatenates these strings directly into the SQL statement, an invalid input can alter the query structure, leading to **SQL injection**, unintended queries, or exposure of unauthorized data.

The solution is to use an **allowlist**: map each valid business choice to a **fixed SQL fragment defined by the developer**, reject any other value, and continue binding **data values** with `PreparedStatement`. This approach is fundamentally different from "filtering a few dangerous characters" or quoting names and hoping the input is safe.

This lesson belongs to the **Access Security** chapter of the **JDBC** module, combining parameterized SQL, `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, tenant-based authorization, and large-query limits.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **SQL values** from **SQL identifiers** (tables, columns, aliases) and **syntax keywords** (such as `ASC`, `DESC`).
- Explain why `FROM ?`, `ORDER BY ?`, and `ORDER BY column ?` cannot replace controlling the SQL structure.
- Design allowlists for **table names**, **sortable columns**, and **sort directions** using fixed mapping enums/maps.
- Build a JDBC repository that validates API choices, uses parameterized queries, and bounds result sizes.
- Prevent a column valid for one table from being misused in a query against another table.
- Distinguish **allowing an identifier** from **permission to read/modify data** in that table.
- Write tests for valid inputs, unknown inputs, injection-intent strings, `NULL` data, stable ordering, and pagination limits.
- Know when to drop dynamic SQL entirely in favor of fixed queries that are easier to audit.

## 2. Why Doesn't `PreparedStatement` Solve All Dynamic SQL?

The following query is the correct way to use parameters:

~~~java
String sql = "SELECT order_id, amount "
           + "FROM orders WHERE status = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, requestedStatus);

    try (ResultSet rs = ps.executeQuery()) {
        // Iterate over filtered data.
    }
}
~~~

The value `requestedStatus` is passed as **data**, not as part of the SQL structure. Even if the user enters single quotes or strings that look like SQL statements, it must still be handled with **parameter value** semantics.

Conversely, the following forms do not express the requirement properly:

~~~sql
-- Wrong: ? is not a table name.
SELECT order_id FROM ? WHERE status = ?;

-- Wrong in intent: ? in ORDER BY is a value,
-- it does not become a dynamic column name.
SELECT order_id, amount FROM orders ORDER BY ?;

-- Wrong: ? does not represent an ASC/DESC keyword.
SELECT order_id, amount FROM orders ORDER BY amount ?;
~~~

A driver/DBMS may reject these SQL statements with a syntax error. With `ORDER BY ?`, some DBMSs interpret it as a **constant value expression** or raise an error, rather than turning the string `"amount"` into a column identifier. Therefore, binding input cannot select table names or SQL keywords.

### Three Categories of Elements to Distinguish

| Element | Examples | Can it be bound with `?`? | How to handle |
| --- | --- | --- | --- |
| **Values** | `tenant_id = 42`, `status = 'PAID'`, `LIMIT 50` if dialect supports | **Yes** | Use `setLong`, `setString`, `setInt`, etc. |
| **Identifiers** | `orders`, `invoices`, `amount`, `created_at` | **No** | Select from an allowlist mapped to fixed SQL |
| **Keywords/directions** | `ASC`, `DESC` | **No** | Select from a predefined enum/allowlist |
| **SQL expressions** | `LOWER(r.name)`, `r.amount * r.quantity` | Not as an identifier | Select the whole fixed expression owned by the server |
| **Other structure** | `JOIN`, schema names, `NULLS FIRST/LAST` | No | Use fixed queries or a dedicated audited allowlist |

An API URL may use business names like `createdAt`, while the actual SQL uses `r.created_at`. **Public names do not have to match physical column names**, and decoupling them reduces client coupling to the schema.

## 3. How SQL Injection Occurs Through Table/Column Names

Consider this string concatenation code:

~~~java
String sql = "SELECT order_id, amount FROM "
           + requestedTable
           + " ORDER BY "
           + requestedSortColumn
           + " "
           + requestedDirection;
~~~

This snippet has three client-controlled positions in the **SQL structure**. Even if a value filter is bound properly, the entire query remains dangerous if the table name, column, or sort direction is placed into SQL without an allowlist.

Certain inputs must be rejected completely:

| Request field | Illustrative value | Risk |
| --- | --- | --- |
| `table` | `"users"` when API only exposes `orders/invoices` | Querying outside the allowed dataset |
| `table` | `"orders JOIN users ON ..."` | Altering the `FROM` structure |
| `sort` | `"amount DESC, id"` | Injecting additional expressions or altering sort order |
| `sort` | `"CASE WHEN ... THEN ... END"` | Forcing the database to execute client-controlled expressions |
| `direction` | `"DESC NULLS LAST"` when API only supports ASC/DESC | Extending syntax outside the contract |
| `direction` | `"desc; ..."` | Indication of attempting to alter SQL statement sequence |

Depending on the driver, DBMS, and multi-statement support, a given payload may be rejected or have different consequences. **Do not rely on the driver blocking multiple statements** as a primary defense. Injection does not require `DROP TABLE`; merely altering `WHERE`, `JOIN`, or `ORDER BY` expressions can change returned data, query cost, or infer sensitive information.

### Trust Boundary Diagram

~~~mermaid
flowchart TD
    R["Request: table, sort, direction, filter"] --> V["Validate + map allowlist"]
    V -->|No match| X["Reject request / HTTP 400"]
    V -->|Valid| A["Fixed SQL table/column/direction"]
    A --> Q["Assemble query from fixed fragments"]
    R --> B["Filter values, limit"]
    B --> P["PreparedStatement.setXxx"]
    Q --> E["Execute JDBC"]
    P --> E
    E --> C["Check permissions + appropriate data"]
~~~

The diagram illustrates two distinct paths: **query structure** comes solely from the server-side allowlist, while **data values** go through binding. Permission checks must be applied before/during the query, not only when retrieving results.

## 4. What Is a True Allowlist?

An allowlist is not simply a regular expression like `[A-Za-z_]+`. Regex may filter out special characters yet still permit table/column names that are **syntactically valid but unauthorized**. For instance, `password_hash` is a column name consisting solely of letters and underscores, yet clearly should not be freely selectable by clients.

An allowlist should satisfy:

1. **A finite set of choices**, defined in code or protected, version-controlled configuration.
2. **Mapping from API values to trusted SQL fragments**. Never pass raw request input straight through after "sanitizing" it.
3. **Fail closed**: unknown, null, or unsupported strings are rejected or fall back to an **explicitly defined** default, never silently passing through an arbitrary column name.
4. **Scoped by query context**: the set of allowed columns depends on table, alias, permissions, and usage purpose.
5. **No leakage of sensitive information** in error messages or logs.
6. **Testable**: includes valid cases, invalid cases, and verification of the resulting SQL.

### Strategy Comparison

| Approach | Assessment |
| --- | --- |
| Concatenate `request.sort` directly into `ORDER BY` | **Unsafe** |
| Strip quotes and semicolons from input | Insufficient; many valid expressions remain possible |
| Use regex checking alphanumeric characters only | Useful as a secondary check, but **not a permission allowlist** |
| Quote user-supplied names | Prevents some syntax/escaping issues but does not verify allowed columns |
| Use an enum containing fixed SQL fragments | **Suitable**, easy to audit |
| Use a server-declared map `"createdAt" → "r.created_at"` | **Suitable**, especially when API and SQL names differ |
| Use fixed query templates per case | **Best when combinations are few**, minimal dynamic SQL |
| Fetch column names via `DatabaseMetaData` and allow any column | **Insufficient**: a column existing does not mean clients may use it |

## 5. Designing the API Contract Before Writing SQL

Suppose an internal reporting endpoint allows:

~~~text
GET /reports?dataset=orders&sort=createdAt&direction=desc&pageSize=50
~~~

Public contract:

| Parameter | Accepted values | Corresponding SQL fragment |
| --- | --- | --- |
| `dataset` | `orders` | `orders` |
| `dataset` | `invoices` | `invoices` |
| `sort` | `id` | `r.id` |
| `sort` | `createdAt` | `r.created_at` |
| `sort` | `amount` | `r.amount` |
| `direction` | `asc` | `ASC` |
| `direction` | `desc` | `DESC` |
| `pageSize` | Integer 1–100 | `LIMIT ?` with `setInt` |
| `tenantId` | Derived from auth context, never trusted from client | `WHERE r.tenant_id = ?` with `setLong` |

This example assumes **both tables share the columns** `id`, `tenant_id`, `created_at`, and `amount`, to clearly demonstrate controlling the three dynamic parts. In real applications, two tables may have different schemas and require **separate column allowlists per table** (Section 8).

An illustrative schema:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    amount DECIMAL(19, 2) NOT NULL
);

CREATE TABLE invoices (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    amount DECIMAL(19, 2) NOT NULL
);
~~~

`TIMESTAMP` in the example is a date-time without timezone information; the application must define its own date-time policy if an absolute instant is needed. The sorting rules in this lesson do not depend on converting `TIMESTAMP` to `Instant`.

## 6. Java Example: Enum Mapping to Fixed SQL

The example uses Java 8+, `DataSource`, and `LIMIT ?` SQL following the **PostgreSQL/MySQL** dialect. For other DBMSs, change the pagination syntax to match the dialect, while **the allowlist principle remains unchanged**.

### 6.1. DTO Read from the Database

~~~java
import java.math.BigDecimal;
import java.sql.Timestamp;
import java.time.LocalDateTime;

public final class ReportRow {
    private final long id;
    private final LocalDateTime createdAt;
    private final BigDecimal amount;

    public ReportRow(
            long id, LocalDateTime createdAt, BigDecimal amount) {
        this.id = id;
        this.createdAt = createdAt;
        this.amount = amount;
    }

    public long getId() {
        return id;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public BigDecimal getAmount() {
        return amount;
    }
}
~~~

The DTO contains no SQL fragments whatsoever. `LocalDateTime` represents the date-time value of the timezone-less `TIMESTAMP` column under this schema contract.

### 6.2. Repository with Three Separate Allowlists

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class SafeReportRepository {
    private final DataSource dataSource;

    public SafeReportRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    // Each constant holds a code-owned SQL identifier.
    private enum Dataset {
        ORDERS("orders"),
        INVOICES("invoices");

        final String tableSql;

        Dataset(String tableSql) {
            this.tableSql = tableSql;
        }

        static Dataset fromRequest(String input) {
            if ("orders".equals(input)) {
                return ORDERS;
            }
            if ("invoices".equals(input)) {
                return INVOICES;
            }
            throw new IllegalArgumentException(
                    "Unsupported dataset");
        }
    }

    private enum SortKey {
        ID("r.id"),
        CREATED_AT("r.created_at"),
        AMOUNT("r.amount");

        final String columnSql;

        SortKey(String columnSql) {
            this.columnSql = columnSql;
        }

        static SortKey fromRequest(String input) {
            if ("id".equals(input)) {
                return ID;
            }
            if ("createdAt".equals(input)) {
                return CREATED_AT;
            }
            if ("amount".equals(input)) {
                return AMOUNT;
            }
            throw new IllegalArgumentException(
                    "Unsupported sort field");
        }
    }

    private enum SortDirection {
        ASC("ASC"),
        DESC("DESC");

        final String sql;

        SortDirection(String sql) {
            this.sql = sql;
        }

        static SortDirection fromRequest(String input) {
            if ("asc".equals(input)) {
                return ASC;
            }
            if ("desc".equals(input)) {
                return DESC;
            }
            throw new IllegalArgumentException(
                    "Unsupported sort direction");
        }
    }

    public List<ReportRow> loadPage(
            String datasetInput,
            String sortInput,
            String directionInput,
            long authenticatedTenantId,
            int pageSize) throws SQLException {

        // Validate before constructing or executing SQL.
        Dataset dataset = Dataset.fromRequest(datasetInput);
        SortKey key = SortKey.fromRequest(sortInput);
        SortDirection direction =
                SortDirection.fromRequest(directionInput);

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                    "pageSize must be between 1 and 100");
        }
        if (authenticatedTenantId <= 0) {
            throw new IllegalArgumentException(
                    "Invalid tenant context");
        }

        // All dynamic fragments originate from fixed enums.
        // If sorting by id, no secondary tie-breaker is needed.
        String ordering = key == SortKey.ID
                ? key.columnSql + " " + direction.sql
                : key.columnSql + " " + direction.sql
                        + ", r.id ASC";

        // Only fixed SQL table/column/direction names are concatenated.
        // Tenant and page limit are always bound.
        String sql = "SELECT r.id, r.created_at, r.amount "
                   + "FROM " + dataset.tableSql + " r "
                   + "WHERE r.tenant_id = ? "
                   + "ORDER BY " + ordering + " "
                   + "LIMIT ?";

        try (Connection con = dataSource.getConnection();
             PreparedStatement ps = con.prepareStatement(sql)) {

            ps.setLong(1, authenticatedTenantId);
            ps.setInt(2, pageSize);
            ps.setQueryTimeout(10);

            List<ReportRow> rows = new ArrayList<>(pageSize);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    long id = rs.getLong("id");
                    if (rs.wasNull()) {
                        throw new SQLException(
                                "Required id cannot be NULL");
                    }

                    Timestamp timestamp =
                            rs.getTimestamp("created_at");
                    BigDecimal amount =
                            rs.getBigDecimal("amount");

                    if (timestamp == null || amount == null) {
                        throw new SQLException(
                                "Record missing required fields");
                    }

                    rows.add(new ReportRow(
                            id,
                            timestamp.toLocalDateTime(),
                            amount));
                }
            }

            return rows;
        }
    }
}
~~~

**Why does this approach control dynamic SQL?**

- The client only sends `datasetInput`, `sortInput`, and `directionInput` strings to **select** a constant. No line concatenates **raw** strings from the client into SQL.
- `Dataset.ORDERS.tableSql` and `Dataset.INVOICES.tableSql` are created from code-declared literals. Arbitrary table names like `"admin_users"` are not accepted.
- `SortKey` maps the API name `"createdAt"` to `"r.created_at"`. The client cannot inject an expression like `"r.created_at DESC, r.amount"`.
- `SortDirection` only has two keywords, `ASC` and `DESC`.
- `authenticatedTenantId` is a **value**, so it is bound via `ps.setLong(1, ...)`; `pageSize` is also validated and then bound via `setInt`.
- The query always selects **three code-defined columns** and returns at most 100 rows per page, preventing large result sets from being loaded just because a client sets an excessive limit.
- For columns with duplicate values, `r.id ASC` provides a stable secondary order. When sorting by ID, the unique ID alone suffices.

### 6.3. Example of Constructed SQL Output

Call:

~~~java
List<ReportRow> page = repository.loadPage(
        "orders",
        "amount",
        "desc",
        authenticatedTenantId,
        50);
~~~

Here `authenticatedTenantId` must be provided by the authentication/authorization layer, not taken arbitrarily from a modifiable query parameter. The constructed SQL:

~~~sql
SELECT r.id, r.created_at, r.amount
FROM orders r
WHERE r.tenant_id = ?
ORDER BY r.amount DESC, r.id ASC
LIMIT ?;
~~~

The two values in `WHERE` and `LIMIT` **remain `?` placeholders** until bound by the driver, never concatenated into strings before passing to `prepareStatement`.

If the client sends:

~~~text
dataset=orders
sort=amount DESC, id
direction=desc
~~~

`SortKey.fromRequest(...)` throws `IllegalArgumentException` **before the SQL statement is created**. There is no mechanism to "try to clean the input" and keep an unverified fragment.

### 6.4. Intentional Limitations of the Example

The example above is kept simple to focus on identifier security:

- `LIMIT ?` is PostgreSQL/MySQL syntax; SQL Server or Oracle requires an appropriate pagination query template. That fixed SQL must also be audited.
- The two illustrative tables share the same structure. With differing real-world schemas, do not share one sort column set if tables lack the corresponding columns.
- `LocalDateTime` from SQL `TIMESTAMP` does not carry offset/zone info; time-related business logic requires its own policy.
- `List<ReportRow>` works because **pageSize ≤ 100**. For exporting millions of records, use a JDBC cursor/stream or continued pagination instead of raising the limit.
- The example does not check which role may read `orders` and `invoices`. **That is a mandatory responsibility of the authorization layer** before calling the repository or a dedicated policy layer in the repository.

## 7. Access Control Differs from the SQL Allowlist

A client may select `dataset=orders`, which is **API-valid**, yet the current user may still **lack permission to read order reports**. The allowlist only confirms that a choice belongs to the set permitted in the SQL statement; it does not confirm the requester's permissions.

Distinguish three questions:

1. **Is the identifier valid?** Is `"orders"` in the set of names allowed to build SQL?
2. **Is the user allowed to perform this action?** Does the current role/permission allow reading order reports?
3. **Which rows belong to the user?** Which `tenant_id`, organization, or data scope needs to be filtered?

A proper flow:

~~~mermaid
flowchart TD
    A["Request + identity from authentication system"] --> B["Parse dataset/sort/direction allowlist"]
    B --> C{"Valid syntax?"}
    C -->|No| D["400 Bad Request"]
    C -->|Yes| E["Check role/permission"]
    E -->|Unauthorized| F["403 Forbidden"]
    E -->|Authorized| G["Get tenant/scopes from auth context"]
    G --> H["Bind scope with PreparedStatement"]
    H --> I["Execute, return permitted data"]
~~~

**Do not let the client specify `tenantId` and treat it as access permission.** If the request contains `tenantId=123` while the user belongs to tenant 456, binding `123` with `PreparedStatement` only prevents injection—it does not prevent **accessing another tenant's data** (IDOR/BOLA). The tenant or scope must be verified from server-side identity and authorization policy.

### Example Code Separating Authorization

~~~java
// Service-layer pseudocode, not framework-specific.
DatasetChoice choice = parseDataset(request.dataset);

if (!permissions.canReadReport(principal, choice)) {
    throw new AccessDeniedException();
}

long tenantId = principal.requireAuthorizedTenantId();

return repository.loadPage(
        choice.apiName(),
        request.sort,
        request.direction,
        tenantId,
        request.pageSize);
~~~

The types `DatasetChoice`, `permissions`, and `principal` are hypothetical application components, not part of JDBC. The intent is to show that **authorization must be completed before reading data**, rather than mixing access permissions into a "sanitize SQL" function.

In addition to application-level controls, apply **least privilege** in the database:

- The JDBC account only has the `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges actually needed for the business logic.
- Do not grant read access to tables containing passwords, tokens, or HR data to a reporting account that only needs orders.
- If the DBMS supports **row-level security (RLS)**, it can serve as an additional defense layer, but safely setting tenant identity with a connection pool must be verified.
- Separate admin/migration accounts from accounts used in normal requests.
- Do not let clients arbitrarily choose a schema or database connection.

## 8. Column Lists Should Depend on the Table and Purpose

If `orders` and `invoices` have different schemas, a shared `SortKey` enum may be wrong. For example:

~~~text
orders:
  order_id
  created_at
  total_amount

invoices:
  invoice_id
  issued_at
  amount_due
  customer_email
~~~

You might want the API to allow:

| Dataset | Public sort key | Fixed SQL fragment |
| --- | --- | --- |
| `orders` | `id` | `r.order_id` |
| `orders` | `createdAt` | `r.created_at` |
| `orders` | `total` | `r.total_amount` |
| `invoices` | `id` | `r.invoice_id` |
| `invoices` | `issuedAt` | `r.issued_at` |
| `invoices` | `amount` | `r.amount_due` |

`customer_email` may exist in the table yet **not appear in the sort allowlist** for security, performance, or API contract reasons. A column exposed by DBMS metadata does not automatically become a client-usable choice.

An easily auditable option is selecting the allowlist per dataset:

~~~java
static String orderByColumn(String dataset, String sort) {
    if ("orders".equals(dataset)) {
        switch (sort) {
            case "id":        return "r.order_id";
            case "createdAt": return "r.created_at";
            case "total":     return "r.total_amount";
            default:
                throw new IllegalArgumentException(
                        "Unsupported sort key for orders");
        }
    }

    if ("invoices".equals(dataset)) {
        switch (sort) {
            case "id":       return "r.invoice_id";
            case "issuedAt": return "r.issued_at";
            case "amount":   return "r.amount_due";
            default:
                throw new IllegalArgumentException(
                        "Unsupported sort key for invoices");
        }
    }

    throw new IllegalArgumentException(
            "Unsupported dataset");
}
~~~

All `return` statements are **fixed literals**. There is no branch like:

~~~java
return "r." + sort; // Do not do this with request input.
~~~

With many datasets, information can be organized in immutable enums/maps holding **pre-declared fragments**, but you still must validate the **(dataset, sort) pair** rather than validating them separately and combining incompatible pairs.

### Aliased Columns, JOINs, and Computed Expressions

In complex queries:

~~~sql
SELECT o.order_id, c.display_name,
       o.quantity * o.unit_price AS order_total
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.tenant_id = ?
ORDER BY o.order_id ASC;
~~~

A sort allowlist might map:

~~~text
"id"       -> "o.order_id"
"customer" -> "c.display_name"
"total"    -> "o.quantity * o.unit_price"
~~~

If sorting by the `total` expression is desired, that expression must be **defined intact on the server**; never accept `"quantity * unit_price"` from the client and concatenate it into SQL. At the same time, control computation cost and the risk of sensitive data being inferred from sort order.

Distinguish **identifiers** from **expressions** when quoting: wrapping an expression like `LOWER(name)` in quotes does not make it a valid expression. Using explicit fixed fragments is easier to control.

## 9. Sort Direction, NULLS FIRST/LAST, and Collation

`ASC` and `DESC` are SQL keywords, not data. The safe way is to map exactly those two options:

~~~java
static String sortDirectionSql(String input) {
    if ("asc".equals(input)) {
        return "ASC";
    }
    if ("desc".equals(input)) {
        return "DESC";
    }
    throw new IllegalArgumentException("Invalid direction");
}
~~~

Depending on product requirements, a default may be supported:

~~~java
String direction = requestDirection == null
        ? "asc"
        : requestDirection;
~~~

However, this must be a **published rule**. Do not silently turn every invalid string into `ASC`, which hides input errors or anomalous behavior.

### Multi-Column Sorting

An API may require sorting by multiple fields. Do not accept a free-form string:

~~~text
sort=created_at DESC, amount ASC
~~~

Instead, use a **structured** list of `(field, direction)` pairs, cap the number of items, and check the allowlist for **each pair**. Then join those **controlled** fragments with a fixed comma.

Pseudocode example:

~~~java
List<String> clauses = new ArrayList<>();

for (SortSpec spec : requestedSorts) {
    SortKey key = SortKey.fromRequest(spec.field());
    SortDirection dir =
            SortDirection.fromRequest(spec.direction());

    clauses.add(key.columnSql + " " + dir.sql);
}

if (clauses.size() > 3) {
    throw new IllegalArgumentException(
            "Supports at most 3 sort keys");
}

String orderBy = String.join(", ", clauses);
~~~

`SortSpec` and the enums are application-defined components. In real use, **check the size limit before the loop** to avoid processing an oversized input list; define a policy for duplicate keys, and add a unique key to keep pagination ordering stable.

### `NULLS FIRST`, `NULLS LAST`, and `COLLATE`

Elements such as `NULLS FIRST`, `NULLS LAST`, collation names, or expression sort directions are also **SQL syntax**. If choices truly need to be exposed, create a **separate** allowlist:

~~~text
nullOrder = first -> "NULLS FIRST"
nullOrder = last  -> "NULLS LAST"
~~~

However, not every DBMS supports the same syntax or default `NULL` ordering. If the product requires identical results across multiple databases, separate query templates or fixed expressions per dialect are needed.

Never concatenate a client-supplied collation name into `ORDER BY ... COLLATE ...`. Collation can affect sort/index behavior and compatibility; only permit a small set of tested collations if needed.

## 10. Stable Sorting and Safe Pagination

A query with `ORDER BY amount DESC` can have multiple rows with the same `amount`. Using `LIMIT`/`OFFSET` without a tie-breaker key leaves the order of tied rows unstable, causing duplicates or skipped rows when the client pages through results.

In the repository example:

~~~sql
ORDER BY r.amount DESC, r.id ASC
LIMIT ?;
~~~

`r.id` is a unique key, creating a **total** ordering for the returned dataset. When sorting by `r.id`, no extra tie-breaker is needed.

### Limit and Offset Are Values, Not Identifiers

If the dialect supports:

~~~sql
LIMIT ? OFFSET ?;
~~~

they can be bound:

~~~java
ps.setInt(1, pageSize);
ps.setLong(2, offset);
~~~

But input must be validated:

- `pageSize` has min/max bounds (for example, 1–100).
- `offset` is non-negative, avoiding integer overflow when computing `pageIndex * pageSize`.
- Cap the page count or define a strategy for large offsets.
- Do not treat `LIMIT ?` as a "cheap query guarantee": an unindexed sort query can still perform heavy work on the server.

For large datasets, key-based **keyset pagination** is often more efficient than offset. However, when sorting by `amount DESC, id ASC`, the seek condition must match **both keys and both directions**; you cannot simply use `WHERE id > ?` as when sorting solely by ID. With nullable columns or mixed sort directions, seek logic must be carefully designed and tested per DBMS.

### Cross-Page Ordering Does Not Imply a Consistent Snapshot

Even with total ordering, rows can be inserted, deleted, or updated between the client fetching page 1 and page 2. If the requirement is a "point-in-time frozen report," consider transaction isolation/snapshots or storing frozen results. An allowlist protects **SQL structure**; it does not solve consistency over time.

## 11. Approaches That Seem Safe But Are Still Wrong

### 11.1. Character-Only Regex Checks

~~~java
if (sort.matches("[A-Za-z_][A-Za-z0-9_]*")) {
    sql += " ORDER BY " + sort;
}
~~~

Regex blocks many SQL injection patterns yet still permits any valid column name, including internal columns. **There is no exact list of permitted columns.**

### 11.2. Escaping Identifiers Without Permission Checks

~~~java
// Assume quoteIdentifier performs dialect-correct escaping.
sql += " ORDER BY " + quoteIdentifier(userColumn);
~~~

Quoting can prevent the string from being parsed into multiple SQL tokens, but it does not check whether `userColumn` is allowed for sorting. Names like `salary`, `internal_score`, or `password_hash` are still syntactically valid.

### 11.3. Relying on `DatabaseMetaData.getColumns`

`DatabaseMetaData` can be used for **schema discovery** in internal admin tools, but do not assume every column name returned by metadata is safe for public APIs. Database schemas may contain sensitive columns, unnecessary columns, or columns expensive to sort on.

### 11.4. Using `ORDER BY ?` Expecting the Driver to Turn It into a Column Name

~~~java
PreparedStatement ps = con.prepareStatement(
        "SELECT id, amount FROM orders ORDER BY ?");
ps.setString(1, "amount");
~~~

`?` is a **value**, not the SQL fragment `amount`. The SQL statement may be rejected or sort by a constant, failing to fulfill the intended behavior.

### 11.5. Mapping API Names to SQL via String Concatenation

~~~java
String sqlColumn = "r." + request.getSort();
~~~

Having the `r.` prefix does not make the rest safe. You need a mapping from a **valid API key** to an **entire fixed fragment**, such as `"createdAt" → "r.created_at"`.

### 11.6. Controlling Sort Only While Ignoring Table or Schema

~~~java
String safeSort = allowedSort.get(inputSort);
String sql = "SELECT * FROM " + inputTable
           + " ORDER BY " + safeSort;
~~~

Even though `safeSort` is controlled, `inputTable` remains a dangerous dynamic SQL point. Handle **every request-controlled position in the SQL structure**, not just one.

### 11.7. Joining an Unbounded List from the Request

~~~java
String orderBy = String.join(",", request.getSortFields());
~~~

There is no item count limit, no validation per field-direction pair, and raw values still enter SQL. If multi-sort is needed, define a contract for maximum keys and pass **each key** through the allowlist.

## 12. Validation, Error Handling, and Logging

In web applications, invalid dataset/sort/direction choices are typically mapped to **HTTP 400 Bad Request**. Users lacking permission to access a dataset may receive **403 Forbidden** per policy; the two error types should not be conflated.

| Error type | Example | Appropriate handling |
| --- | --- | --- |
| `dataset` not in allowlist | `"internal_users"` | Reject before constructing SQL |
| `sort` unsupported for dataset | `"salary"` | Return input validation error; do not guess similar column names |
| `direction` outside `asc/desc` | `"desc nulls last"` | Reject or use a separately defined API option |
| User lacks permission to view `invoices` | Valid dataset but insufficient role | Enforce authorization, do not query |
| Unauthenticated tenant | Client supplies `tenantId` | Do not trust client `tenantId`; require identity/scopes |
| `SQLException` from DB | Schema change, missing SQL privilege, connection error | Return controlled server error, investigate internally |
| Too many sort keys/pageSize | `pageSize=1000000` | Bound inputs to prevent resource abuse |

Avoid returning constructed SQL or raw `SQLException.getMessage()` to clients. Client-facing error messages should only describe **unsupported parameters** and may list **publicly allowed options** if aligned with API policy.

For logging:

- Log a fixed query identifier, such as `report.list.v1`.
- Log the validated enum choice; do not log raw untrusted payloads that may contain control characters.
- Log the trace ID and error category; do not log sensitive `WHERE` values or returned data.
- Do not log SQL with expanded parameters if the driver might embed sensitive data in `PreparedStatement.toString()`.
- Do not use arbitrary sort/dataset inputs as metric labels, as this easily increases cardinality.

In the example code, `IllegalArgumentException` from the allowlist can be translated to HTTP 400 at the controller layer. `SQLException` must be handled at the database error layer, not converted into an "invalid sort" message that hides the real error.

## 13. Database Least Privilege and Query Controls

An allowlist is an application-layer safeguard, not a replacement for proper DBMS permissions.

For instance, a JDBC account used by a reporting screen should:

1. Have only `SELECT` privileges on the required tables/views.
2. Lack `CREATE`/`ALTER`/`DROP` privileges or read access to sensitive system tables unless required.
3. Have permissions scoped appropriately to the schema/tenant and environment separation.
4. Use views exposing only permitted columns when supported by the DBMS and architecture.
5. Lack permission to execute dangerous routines unrelated to reporting.
6. Have appropriate resource/timeout limits so large sort queries cannot affect the entire system.

Some DBMSs support column-level privileges or row-level security, though behavior and configuration differ. When sharing one DB account across multiple tenants via a connection pool, explicitly design **how tenant identity is safely passed to the DB**, rather than relying on a session variable prone to cross-request reuse bugs.

### Performance Is Also Part of Access Security

Sorting by a column may be business-valid yet very expensive without an index, especially on large tables. Therefore, sort allowlists should weigh **cost**, not just data sensitivity.

For example:

~~~sql
SELECT r.id, r.created_at, r.amount
FROM orders r
WHERE r.tenant_id = ?
ORDER BY r.created_at DESC, r.id ASC
LIMIT ?;
~~~

Appropriate indexes covering `tenant_id` and the sort order may be required depending on the DBMS. Avoid allowing sorts on heavy expressions or long text columns just because they exist in the schema.

Inspect `EXPLAIN`/execution plans for actually permitted sort combinations on large datasets. `LIMIT` bounds the number of rows **returned**, not necessarily the number of rows the database must read or sort beforehand.

## 14. Testing the Allowlist

Test at two layers:

- **Unit tests**: verify mapping from API strings to enums/fragments; unknown inputs are rejected before statement creation.
- **Integration tests**: run queries through real JDBC and verify the right table, columns, direction, tenant restriction, row count, and DBMS behavior.

### Test Matrix

| Case | Input | Expected outcome |
| --- | --- | --- |
| Valid dataset | `orders`, `invoices` | Generates query with the exact fixed table |
| Different letter casing in dataset | `Orders` | Reject if contract is case-sensitive |
| Dataset with whitespace | `" orders "` | Reject or normalize **before allowlist** per contract |
| Out-of-list dataset | `users` | Does not execute SQL |
| Dataset with `JOIN` fragment | `orders JOIN users ...` | Does not execute SQL |
| Valid column | `id`, `createdAt`, `amount` | Selects exact fragment |
| Column with spaces/expression | `amount DESC, id` | Reject |
| Column belonging to another table | `issuedAt` for `orders` | Reject in per-dataset mapping |
| Valid direction | `asc`, `desc` | SQL contains only `ASC` or `DESC` |
| Unknown direction | `descending` | Reject |
| Direction with extra syntax | `desc nulls last` | Reject if contract does not support it |
| `WHERE` value with single quote | Text containing `'` | Still passed via `setString`, does not alter SQL |
| Zero / negative page size | `0`, `-1` | Reject |
| Excessive page size | `1000000` | Reject |
| Unauthorized to view dataset | Valid dataset, insufficient role | Returns no data |
| Different tenant | Tenant A user requests tenant B | Cannot access tenant B rows |
| Multiple rows with same sort value | Equal `amount` | Tie-broken by ID |
| Schema column change | Rename/drop column | Integration test catches failing query, update mapping cleanly |

### Sample Test Verifying Fail-Closed Behavior

~~~java
// Pseudocode assertions: replace with JUnit in the project.
assertThrows(IllegalArgumentException.class,
        () -> repository.loadPage(
                "users", "id", "asc", 42L, 20));

assertThrows(IllegalArgumentException.class,
        () -> repository.loadPage(
                "orders", "amount DESC, id", "asc", 42L, 20));

assertThrows(IllegalArgumentException.class,
        () -> repository.loadPage(
                "orders", "id", "desc nulls last", 42L, 20));

assertThrows(IllegalArgumentException.class,
        () -> repository.loadPage(
                "orders", "id", "asc", 42L, 5000));
~~~

The `assertThrows` examples are illustrative test API calls; import from JUnit or your project's test framework. **Injection testing should not depend on the database executing destructive payloads.** The right goal is proving that inputs outside the allowlist are rejected **before SQL is built/executed**, and valid inputs only emit fixed fragments.

To test this cleanly, you can extract a query-fragment builder function and unit-test pure mappings, then run JDBC integration tests to verify data and permissions. Never log queries containing user payloads in production.

## 15. Design Decisions to Specify Explicitly

### Should Column Names Be Allowed Directly from Requests?

Yes, if **those exact names** are in a carefully designed allowlist. However, it is usually better to use stable API names (`createdAt`, `total`) mapped to actual SQL, allowing schema changes without forcing clients to update payloads.

### Should Uppercase Be Automatically Converted to Lowercase?

Yes, if specified by the contract, e.g., both `ASC` and `asc` are accepted. Normalization must happen before allowlist lookup and **must not broaden the value set beyond design**. Use locale-independent normalization (such as `Locale.ROOT`) when handling case; or simply accept only lowercase literals as in the example.

### Should Clients Be Allowed to Arbitrarily Choose Schema/Table?

For typical application APIs, **no**. If building a controlled administrative tool, you still need authorization, schema restrictions, dialect-aware identifier quoting, audit logging, and DB account protection. Validating identifier names is only one part, not a replacement for permissions.

### Should Every Identifier Be Validated Using Metadata?

Metadata is useful to verify **whether the deployed schema matches the contract** or for administrative tools. It **does not decide** which tables/columns are valid for users. Allowlists must still be driven by authorization and API design.

### What If There Are Many Very Different Report Types?

It may be better to write **multiple fixed SQL statements**, one repository/query template per report type. When combinations are finite and modest in number, static SQL is typically easier to read, test, and tune than a generic query assembler. Do not build a "dynamic SQL builder" just to save a few lines of code.

## 16. Practice Exercises

### Exercise 1 — Spot Remaining SQL Injection

Code snippet:

~~~java
String sql = "SELECT id FROM " + request.table
           + " WHERE tenant_id = ? ORDER BY ?";

PreparedStatement ps = connection.prepareStatement(sql);
ps.setLong(1, authorizedTenantId);
ps.setString(2, request.sort);
~~~

**Question:** How many issues exist? Which parts does `?` protect and which parts does it not protect?

**Hint:** `request.table` is concatenated directly so it is dangerous; `ORDER BY ?` does not substitute a column name, usually acting as a value or error; `authorizedTenantId` is the one suitable value for binding. Table/column allowlists are needed.

### Exercise 2 — Write an Allowlist for Two Tables with Different Schemas

Given `orders(order_id, created_at, total_amount)` and `invoices(invoice_id, issued_at, amount_due)`. Which column must API `sort=id` use for each dataset? If a client sends `sort=issuedAt` for `orders`, what should the system do?

**Hint:** Map by `(dataset, sort)` pair; `orders` uses `order_id`, `invoices` uses `invoice_id`. `issuedAt` on `orders` must be rejected unless a corresponding conversion contract exists.

### Exercise 3 — Direction and Extended Syntax

Why doesn't `setString(1, "DESC")` replace the `DESC` keyword in `ORDER BY amount ?`? If the API wants to add `NULLS LAST`, how would you control it?

**Hint:** `?` represents a value, not a keyword. Create a separate enum/allowlist for the `NULL` policy and check syntax per DBMS.

### Exercise 4 — Tenant-Based Authorization

An API uses `PreparedStatement` and allows `dataset=orders`, but takes `tenant_id` directly from a query parameter. Why can it still expose another tenant's data? Where must the tenant come from?

**Hint:** Parameter binding only prevents injection, not proving data ownership. Tenant/scopes must come from server-side identity and policy.

### Exercise 5 — Pagination Limits

A client requests `pageSize=1000000` and `sort=amount`. Even though `amount` is valid, what two performance risks can appear? How would you bound page size and design indexes?

**Hint:** Returning too many rows increases memory/bandwidth usage; sorting can consume heavy DB resources. Bound `pageSize`, inspect query plans, and add indexes matching tenant/sort.

### Exercise 6 — Fail-Closed Testing

Design tests verifying that the strings `"users"`, `"amount DESC, id"`, `"descending"`, and `null` can never be used directly as SQL fragments. How do mapping-layer tests differ from tests against a real database?

**Hint:** Unit tests verify rejection before SQL; integration tests verify valid queries, schema, ordering, tenant filtering, and permissions on a real driver/DBMS.

---

## 17. Pre-Production Checklist

- [ ] I distinguish **parameter values** from **SQL identifiers/keywords**.
- [ ] `?` is never used to attempt binding table names, column names, or `ASC/DESC`.
- [ ] Every request-influenced SQL fragment comes from a **fixed allowlist**.
- [ ] Raw table/column/direction strings from requests are never concatenated into SQL.
- [ ] Column allowlists are restricted per dataset, alias, expression, and purpose.
- [ ] `WHERE`, tenant, and limit/offset values are bound via `PreparedStatement` where the dialect supports it.
- [ ] Valid datasets still undergo **role/tenant authorization**.
- [ ] The DB account has least privilege; sensitive data is omitted from queried columns unless needed.
- [ ] `pageSize` and sort key counts are bounded, with a unique tie-breaker in ordering.
- [ ] Performance of sort combinations and indexes has been checked on large datasets.
- [ ] Unknown inputs are rejected fail-closed; never "sanitized" into new fragments.
- [ ] Logs and error responses do not expose internal SQL or sensitive values.
- [ ] Allowlists, injection inputs, permissions, and results have been tested on the real DBMS/driver.

**Rule to remember:** `PreparedStatement` protects **data values**, whereas **table names, column names, and keywords like `ASC/DESC`** must be chosen from a **server-controlled allowlist**. Concatenate only fixed SQL fragments, keep binding all values with `?`, and always check access permissions independently of the allowlist. Proper JDBC security is not "sanitizing strings and concatenating SQL," but **preventing untrusted data from dictating query structure**.
