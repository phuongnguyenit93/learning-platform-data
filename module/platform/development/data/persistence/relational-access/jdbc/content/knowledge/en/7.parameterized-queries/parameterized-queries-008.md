# Building Optional Filter Conditions Without Concatenating Values Directly

In **JDBC (Java Database Connectivity)**, many search features let users choose **a subset of filters or none at all**. For example, an orders listing page might filter by status, minimum total, creation date, and customer name. The number of conditions varies per request, yet the application must still pass data into SQL safely.

The standard approach is to **dynamically assemble the SQL structure from developer-controlled SQL fragments**, while passing **all input values** through `PreparedStatement` `?` parameters. This is an essential boundary: the application may decide whether to include or omit a `WHERE` condition, but must never insert user values directly into the SQL string.

This lesson belongs to the **Parameterized Queries** chapter. After completing it, you will be able to implement queries with multiple optional conditions, keep parameter indices synchronized with the SQL, properly handle `null`, blank strings, `LIKE`, and `IN`, and design sorting and pagination without introducing SQL injection vulnerabilities.

## 1. The problem: search forms without a fixed set of filters

Suppose a relational database has an illustrative table:

~~~sql
CREATE TABLE orders (
    id            BIGINT PRIMARY KEY,
    tenant_id     BIGINT NOT NULL,
    customer_name VARCHAR(200) NOT NULL,
    status        VARCHAR(30) NOT NULL,
    total         DECIMAL(12, 2) NOT NULL,
    created_on    DATE NOT NULL
);
~~~

Requests may vary:

| Input | Desired SQL |
| --- | --- |
| No optional filters selected | Only return orders belonging to the current tenant |
| Status `PAID` selected | Append `AND status = ?` |
| Minimum total `100.00` selected | Append `AND total >= ?` |
| Both status and start date selected | Append **two** conditions to `WHERE` |
| Customer name keyword entered | Append `AND customer_name LIKE ?` with wildcard-escaped value |

The `tenant_id = ?` predicate is **mandatory** in this example. In a multi-tenant application, `tenantId` must come from a verified authentication and authorization context; never trust a `tenant_id` sent directly by the client.

Queries with one or several filters have different **SQL structural shapes**. Having multiple shapes does not compromise safety as long as the SQL fragments are constants defined by the developer and all **values** are bound via `PreparedStatement`.

## 2. The wrong way: concatenating data directly into WHERE

Dangerous pattern:

~~~java
String sql = "SELECT id FROM orders WHERE tenant_id = " + tenantId;

if (status != null) {
    sql += " AND status = '" + status + "'";
}
~~~

If `status` comes from a form, input containing quotes or SQL keywords can alter the query's syntax and meaning. Beyond **SQL injection** risk, manually adding quotes is prone to bugs with special characters, numbers, dates/times, and `NULL`.

Another **incorrect** approach is calling `PreparedStatement` after values have already been concatenated:

~~~java
// Unsafe: status has already been inserted directly into SQL structure.
String sql = "SELECT id FROM orders WHERE status = '" + status + "'";
PreparedStatement statement = connection.prepareStatement(sql);
~~~

`PreparedStatement` only separates data from structure if you **actually use `?` markers and setters**:

~~~java
String sql = "SELECT id FROM orders WHERE tenant_id = ? AND status = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, tenantId);
    statement.setString(2, status);
    // statement.executeQuery() ...
}
~~~

Even when `status` contains quotes, the driver treats it as a **data value**. The application does not need to insert quotes around string values and should never construct interpolated SQL strings to send to the DB.

## 3. The rule: dynamic structure, fixed value boundary

When building a query with optional conditions, follow three rules:

1. **The base SQL is a trusted constant.** For example: `SELECT ... FROM orders WHERE tenant_id = ?`.
2. **Only append constant SQL fragments chosen by application logic.** For example: `" AND status = ?"`, `" AND total >= ?"`. A user-supplied boolean or flag may decide *whether to add a condition*, but must never become arbitrary SQL text.
3. **Bind parameters in the exact left-to-right order of `?` markers.** JDBC markers are positional parameters starting at `1`; each `?` must receive a value with the right type.

~~~text
Input: status="PAID", minTotal=100, createdFrom=null
             │
             ▼
SQL builder selects only predefined structural fragments
             │
             ├─ SQL: SELECT ... WHERE tenant_id = ?
             │          AND status = ?
             │          AND total >= ?
             │
             └─ Parameters:
                     1 → tenantId   (long)
                     2 → "PAID"     (String)
                     3 → 100.00     (BigDecimal)
             │
             ▼
PreparedStatement → Driver → Database
~~~

**Note:** An entire SQL fragment cannot be replaced by a data parameter. `?` markers are for **expression values**, not column names, table names, `AND`/`ASC`/`DESC` keywords, or the element count of `IN (...)`.

## 4. Complete example with PreparedStatement

The example below uses **Java 17+**, `DataSource`, and `record` types to pass criteria and results. Users may leave individual filters blank; the code only appends a condition when the corresponding value is meaningful.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderSearchRepository {

    public enum Sort {
        NEWEST_FIRST,
        OLDEST_FIRST
    }

    public record Filter(
            String status,
            BigDecimal minTotal,
            LocalDate createdFrom,
            String customerNameContains,
            Sort sort) {
    }

    public record OrderRow(
            long id,
            String status,
            BigDecimal total,
            LocalDate createdOn) {
    }

    private final DataSource dataSource;

    public OrderSearchRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<OrderRow> search(long tenantId, Filter filter)
            throws SQLException {

        Objects.requireNonNull(filter, "filter");
        if (tenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        boolean hasStatus =
                filter.status() != null && !filter.status().isBlank();

        boolean hasMinTotal = filter.minTotal() != null;
        boolean hasCreatedFrom = filter.createdFrom() != null;

        boolean hasName =
                filter.customerNameContains() != null
                && !filter.customerNameContains().isBlank();

        // Only constant structural fragments are appended to SQL.
        StringBuilder sql = new StringBuilder(
                "SELECT id, status, total, created_on " +
                "FROM orders WHERE tenant_id = ?");

        if (hasStatus) {
            sql.append(" AND status = ?");
        }
        if (hasMinTotal) {
            sql.append(" AND total >= ?");
        }
        if (hasCreatedFrom) {
            sql.append(" AND created_on >= ?");
        }
        if (hasName) {
            sql.append(" AND customer_name LIKE ? ESCAPE '!'");
        }

        // Choose between two predefined ORDER BY clauses.
        if (filter.sort() == Sort.OLDEST_FIRST) {
            sql.append(" ORDER BY created_on ASC, id ASC");
        } else {
            sql.append(" ORDER BY created_on DESC, id DESC");
        }

        List<OrderRow> result = new ArrayList<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql.toString())) {

            // Must match the exact order of conditions when building SQL.
            int index = 1;
            statement.setLong(index++, tenantId);

            if (hasStatus) {
                statement.setString(index++, filter.status().trim());
            }
            if (hasMinTotal) {
                statement.setBigDecimal(index++, filter.minTotal());
            }
            if (hasCreatedFrom) {
                statement.setDate(
                        index++, Date.valueOf(filter.createdFrom()));
            }
            if (hasName) {
                String literalTerm =
                        filter.customerNameContains().trim();
                String pattern =
                        "%" + escapeLike(literalTerm) + "%";
                statement.setString(index++, pattern);
            }

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    result.add(new OrderRow(
                            rows.getLong("id"),
                            rows.getString("status"),
                            rows.getBigDecimal("total"),
                            rows.getDate("created_on").toLocalDate()));
                }
            }
        }

        return result;
    }

    // '!' is the LIKE escape character in the SQL above.
    private static String escapeLike(String input) {
        return input.replace("!", "!!")
                    .replace("%", "!%")
                    .replace("_", "!_");
    }
}
~~~

*The `orders` table, `customer_name` column, `Sort` enum, and `Filter` record are illustrative. `LIKE ... ESCAPE '!'` is standard SQL, though actual support and nuances must be verified with your DBMS and driver. The example assumes `created_on` column values are non-null; if the schema permits nulls, check before calling `toLocalDate()`.*

Using the repository:

~~~java
OrderSearchRepository repository =
        new OrderSearchRepository(dataSource);

OrderSearchRepository.Filter filter =
        new OrderSearchRepository.Filter(
                "PAID",                             // status
                new java.math.BigDecimal("100.00"), // minTotal
                null,                               // no date filter
                "An_%",                             // find string containing An_%
                OrderSearchRepository.Sort.NEWEST_FIRST
        );

// tenantId comes from a verified authentication context.
List<OrderSearchRepository.OrderRow> orders =
        repository.search(tenantId, filter);
~~~

For the inputs above, the generated SQL is:

~~~sql
SELECT id, status, total, created_on
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND total >= ?
  AND customer_name LIKE ? ESCAPE '!'
ORDER BY created_on DESC, id DESC
~~~

Values are bound in exact order:

| Position | Setter | Data |
| --- | --- | --- |
| `1` | `setLong(1, ...)` | `tenantId` |
| `2` | `setString(2, ...)` | `"PAID"` |
| `3` | `setBigDecimal(3, ...)` | `100.00` |
| `4` | `setString(4, ...)` | `"%An!_!%%"` |

At position 4, `!_` and `!%` represent literal `_` and `%` characters, while the leading and trailing `%` are wildcards intentionally added by the application to perform a **contains** search. Users cannot inject new wildcards through `customerNameContains` because the code escapes them.

This example shows that **two code blocks must stay synchronized**: the order of appending `AND ... ?` when constructing SQL and the order of calling `setXxx(index++, ...)` when binding. Each condition is checked using the same `has...` boolean variable to reduce the chance of index mismatch.

## 5. Choosing how to represent "no filter"

For an optional filter, **not provided** and **SQL NULL** have different meanings.

For instance, a status search system may establish these conventions:

| Input from Application | Intended Meaning | How to Handle |
| --- | --- | --- |
| `status == null` | No status filter requested | Do not append `AND status = ?` |
| `status.isBlank()` | User left search box blank | Omit condition, if that is the UX convention |
| `status = "PAID"` | Return only PAID orders | Append `AND status = ?` and bind string |
| "Unassigned status" (separate flag) | Only rows with `status IS NULL` | Append constant fragment `AND status IS NULL` |
| Match exact empty string `""` | Only rows with empty string | Bind `""`, if DB distinguishes empty string from NULL |

**Do not conflate all cases.** For example, `status = NULL` in SQL is not the right way to match null values: equality `=` with `NULL` evaluates to logical `UNKNOWN`, so `IS NULL` is needed.

If an API must distinguish *no filter*, *filter for NULL*, and *filter by value*, use an explicit criteria type such as a filter-mode enum paired with a value:

~~~java
enum NoteFilterMode {
    ANY,       // append no condition
    IS_NULL,   // append AND note IS NULL
    EQUALS     // append AND note = ? and bind value
}
~~~

Do not let Java `null` simultaneously mean "no filter" and "match SQL NULL" in the same API.

## 6. LIKE conditions: parameters prevent injection, but do not auto-escape wildcards

When users search for customer names containing a keyword, a common predicate is:

~~~sql
AND customer_name LIKE ?
~~~

The bound value might be `"%An%"` to match strings containing `An`. `PreparedStatement` prevents data from breaking SQL syntax, yet **`%` and `_` inside a `LIKE` value retain their wildcard meaning in SQL**. If the business requirement is literal matching, wildcards must be escaped using your DB's syntax.

Example with escape character `!`:

~~~java
private static String escapeLike(String value) {
    return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
}

String sql = "SELECT id FROM orders " +
             "WHERE customer_name LIKE ? ESCAPE '!'";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    String userText = "Nguyen_50%";
    statement.setString(1, "%" + escapeLike(userText) + "%");

    try (ResultSet rows = statement.executeQuery()) {
        // Read rows whose name literally contains "Nguyen_50%".
    }
}
~~~

**Distinguish two goals:**

- Users **are allowed to enter wildcards** as a search syntax: bind the value safely and document the supported wildcard rules.
- Users search for **literal characters**: escape wildcards and the escape character itself as shown above.

`LIKE` often depends on database collation, case sensitivity, Vietnamese diacritics, and Unicode rules. Also watch performance: patterns starting with `%` typically cannot use a standard B-tree index the way prefix patterns do. For large text searches, consider appropriate indexes or search engines.

## 7. Optional lists with IN: one question mark per value

The SQL clause:

~~~sql
WHERE status IN (?, ?, ?)
~~~

has **three parameter markers**, each taking **one value**. You cannot write `WHERE status IN (?)`, bind `"PAID,SHIPPED"`, and expect JDBC to interpret it as two elements; that is just **one** string value.

When the user-selected element count varies, dynamically generate the **number of markers**, never concatenating list values:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import javax.sql.DataSource;

public static List<Long> findIdsByStatuses(
        DataSource dataSource, long tenantId, List<String> statuses)
        throws SQLException {

    // Convention of this API: [] means no statuses selected,
    // so no rows can match.
    if (statuses == null || statuses.isEmpty()) {
        return List.of();
    }

    for (String status : statuses) {
        if (status == null || status.isBlank()) {
            throw new IllegalArgumentException("Invalid status");
        }
    }

    String placeholders =
            String.join(", ", Collections.nCopies(statuses.size(), "?"));

    String sql = "SELECT id FROM orders " +
                 "WHERE tenant_id = ? AND status IN (" +
                 placeholders + ")";

    List<Long> result = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        int index = 1;
        statement.setLong(index++, tenantId);
        for (String status : statuses) {
            statement.setString(index++, status);
        }

        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                result.add(rows.getLong(1));
            }
        }
    }

    return result;
}
~~~

Here, `Collections.nCopies(statuses.size(), "?")` only generates program-controlled markers; **none of the status content is concatenated into SQL**.

For empty lists, define clear semantics. If `[]` means "do not filter by status", **omit the `IN` condition**. If `[]` means "zero values selected so nothing matches", return an empty list immediately as shown above or use a code-generated always-false clause. Never generate `IN ()`, as it is not portable SQL across databases.

Very long lists can hit DB/driver marker limits and make queries hard to optimize. When handling thousands of values, consider batching, temporary tables, array parameters, or a DB-specific approach after measuring.

## 8. Dynamic sorting: column names and ASC/DESC require an allowlist

`?` markers are solely for **values**, and cannot replace column names or keywords:

~~~sql
-- Wrong idea: do not use ? to replace column names or ASC/DESC.
ORDER BY ? ?
~~~

If the first parameter is `"created_on"`, the DB may treat it as **a string constant** in the sort expression rather than a column name. Map the user's selection to **a constant SQL fragment in an allowlist**:

~~~java
String orderBy;

switch (requestedSort) {
    case "oldest":
        orderBy = "created_on ASC, id ASC";
        break;
    case "total-high":
        orderBy = "total DESC, id DESC";
        break;
    default:
        orderBy = "created_on DESC, id DESC";
}

sql.append(" ORDER BY ").append(orderBy);
~~~

`requestedSort` is an external option name, but it is **only used to select** a fixed SQL fragment. Never concatenate directly:

~~~java
// Dangerous: external input can turn into SQL syntax.
sql.append(" ORDER BY ").append(requestedSort);
~~~

Similarly, if users can choose a filter field, table name, or operator, use an enum/allowlist to map to predefined structures instead of binding column names with `?` or interpolating raw strings.

## 9. Parameterized pagination: normalizing limits and ordering

Search queries can match millions of rows. One way to limit rows is pagination. With **PostgreSQL, MySQL, and other DBs supporting this syntax**, you can use:

~~~sql
SELECT id, status
FROM orders
WHERE tenant_id = ?
ORDER BY created_on DESC, id DESC
LIMIT ? OFFSET ?
~~~

Example:

~~~java
int requestedSize = 25;
int pageIndex = 2;  // Third page if 0-based paging.

if (pageIndex < 0) {
    throw new IllegalArgumentException("Invalid pageIndex");
}

int pageSize = Math.min(100, Math.max(1, requestedSize));
int offset = Math.multiplyExact(pageIndex, pageSize);

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, tenantId);
    statement.setInt(2, pageSize);
    statement.setInt(3, offset);
    // executeQuery(), read ResultSet, and close resources.
}
~~~

In this example, `sql` is a pre-built SQL string with three `?` marks, and `connection` is open. `Math.multiplyExact` catches integer overflow when computing the offset; in production applications, also cap the maximum page number or switch to cursor/keyset pagination for large datasets.

**Pagination syntax is not fully portable.** SQL Server, Oracle, and others may use `OFFSET ... FETCH`, `TOP`, or custom syntax; parameter binding support for `LIMIT/OFFSET` also depends on the driver. Avoid concatenating user-supplied numbers directly into SQL just to work around those limits; use syntax suited to your DB and bind parameters wherever supported.

A deterministic sort with a secondary key like `id` prevents records sharing the same `created_on` from sorting nondeterministically. When data changes between page requests, `OFFSET` can still skip or duplicate rows; this is a pagination consistency issue that `PreparedStatement` alone cannot solve.

## 10. Static WHERE with nullable filters: when should you consider it?

Instead of adding/removing SQL clauses, you can keep a single static SQL statement:

~~~sql
SELECT id, status
FROM orders
WHERE tenant_id = ?
  AND (? IS NULL OR status = ?)
  AND (? IS NULL OR total >= ?)
~~~

The idea: if the status parameter is absent, allow any status; if present, apply the comparison. However, each filter **requires two markers** here and you must bind both:

~~~java
// Illustrating binding only: SQL has 5 ? marks.
statement.setLong(1, tenantId);

if (status == null) {
    statement.setNull(2, java.sql.Types.VARCHAR);
    statement.setNull(3, java.sql.Types.VARCHAR);
} else {
    statement.setString(2, status);
    statement.setString(3, status);
}

if (minTotal == null) {
    statement.setNull(4, java.sql.Types.DECIMAL);
    statement.setNull(5, java.sql.Types.DECIMAL);
} else {
    statement.setBigDecimal(4, minTotal);
    statement.setBigDecimal(5, minTotal);
}
~~~

This approach has several practical limitations:

- Some drivers/DBs struggle to infer the type of a marker in `? IS NULL`; check typed binding and compatible syntax.
- `OR` clauses can produce worse execution plans than SQL containing only the active filters, especially on indexed columns and large datasets.
- You still must distinguish "no filter" from "match rows with SQL NULL".

Therefore, **assembling only the needed conditions and binding accordingly** is generally easier to understand and optimize for forms with many optional filters. The `? IS NULL OR ...` pattern can still work when you have tested its performance and compatibility on your target DB.

## 11. Keeping SQL structure and parameter lists synchronized

When there are many conditions, a common mistake is appending `AND ... ?` and **forgetting to bind** or binding at the wrong index:

~~~java
// SQL has 3 markers:
String sql = "SELECT id FROM orders " +
             "WHERE tenant_id = ? AND status = ? AND total >= ?";

// Wrong: status value is bound into tenant_id's position.
// statement.setString(1, status);
~~~

JDBC numbers parameters from **1**, in the order markers appear in SQL. Do not use index 0, and do not hardcode a fixed index for each filter if preceding conditions can be skipped.

Two common management patterns:

- **Same boolean flags in both phases:** the code in Section 4 uses `hasStatus`, `hasMinTotal`, `hasCreatedFrom`, and `hasName` both when building SQL and when binding, with `int index = 1` and `index++`.
- **Bundle condition fragment and binding action:** for systems with many complex conditions, create a condition object pairing a fixed SQL fragment with a typed parameter-binding function; after building SQL, iterate the same list of conditions to bind. If using a query builder/ORM library, let it manage markers and indices.

`ParameterMetaData` can inspect parameters on some drivers, but do not assume every driver supports full metadata prior to execution; reading the constructed SQL and testing filter combinations remains essential.

Any new filter must be updated **in both the SQL construction and the value binding**, and should have tests both standalone and combined with other filters.

## 12. Key points on performance and consistency

`PreparedStatement` separates values from syntax and may allow the driver/DB to reuse execution plans. However, **each combination of conditions produces a different SQL structure**, so they will not necessarily share a single prepared plan. That is normal behavior; do not sacrifice query plans just to force every request into a single SQL string.

Other factors to monitor:

| Factor | Risk | Mitigation |
| --- | --- | --- |
| Many `OR` predicates wrapping unused filters | Harder to optimize or reduced index efficiency | Consider appending only actually needed conditions |
| `LIKE '%...%'` | Often requires broad row scans | Use appropriate indexes or search tools |
| Overly long `IN` lists | Exceeds marker limits, complex SQL | Cap element count, consider DB-specific solutions |
| Missing deterministic `ORDER BY` | Inconsistent pagination | Sort by columns yielding a deterministic order |
| Omitting access-control filter | Returns unauthorized data | Keep mandatory security predicates outside optional logic |
| Data changes between two queries | `COUNT(*)` and page rows may disagree | Choose appropriate transaction/isolation or UX |

If a search feature counts total rows and fetches a page using two separate SQL queries, results can diverge when another transaction modifies data between reads. Binding JDBC parameters properly does not solve this; when a consistent snapshot is needed, design the transaction and isolation level accordingly.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Concatenating `" AND status = '" + userStatus + "'"` | Risks SQL injection or quote syntax errors | Append `" AND status = ?"` and bind via `setString` |
| Calling `prepareStatement` after interpolating input | Not protected against injection | Keep values out of SQL, use real `?` markers |
| Hardcoding `setString(2, ...)` when earlier condition is optional | Wrong parameter index or missing marker | Use `index++` matching SQL order |
| Using `column = ?` to match `NULL` | `= NULL` comparison does not behave as intended | Build a separate `IS NULL` condition |
| Binding `"A,B"` to one `?` in `IN (?)` | DB sees one string, not a list | Generate the exact marker count and bind each element |
| Concatenating `ORDER BY` string from request | Allows unexpected syntax changes | Pick `ORDER BY` fragment from an allowlist/enum |
| Assuming `LIKE ?` treats `%` and `_` as literals | Search results broader than intended | Escape wildcards when literal matching is required |
| Generating `IN ()` for an empty list | Syntax error or non-portable behavior | Define empty-list semantics clearly, then skip/return empty |
| Treating tenant filter as optional | Cross-user/cross-tenant data leak | Always enforce mandatory authorization predicates |
| Returning `ResultSet` after `Connection` closes | Cannot iterate results validly | Map rows inside `try-with-resources` |

## 14. Practice exercises

**Exercise 1.** The user leaves status blank, but enters minimum total `250.00`. In the repository from Section 4, how many markers does the SQL have before `ORDER BY`?

**Answer:** Two markers: `tenant_id = ?` and `total >= ?`. Binding order is `tenantId` (position 1), `minTotal` (position 2).

**Exercise 2.** The user enters keyword `50%_OFF` and expects literal matching. Can you bind `"%50%_OFF%"` without escaping?

**Answer:** No, if the application does not want the user controlling wildcards. With escape character `!`, the bound pattern is `"%50!%!_OFF%"`; the SQL must include the matching `ESCAPE '!'`.

**Exercise 3.** One filter searches for orders with `note IS NULL`, while another ignores `note`. Is using a single Java variable `note == null` for both meanings a good design?

**Answer:** No. Use explicit filter modes such as `ANY`, `IS_NULL`, and `EQUALS`, and emit the right SQL condition. `= NULL` is not equivalent to `IS NULL`.

**Exercise 4.** You want to filter status by the list `["PAID", "SHIPPED", "CANCELLED"]`. How many markers are needed inside `IN`?

**Answer:** Three: `IN (?, ?, ?)`; bind each element with a `setString` call. A single string `"PAID,SHIPPED,CANCELLED"` bound to one question mark does not replace a list.

**Exercise 5.** A client sends `requestedSort = "created_on; DROP TABLE orders"`. How do you prevent inserting this text into SQL?

**Answer:** Never concatenate `requestedSort` directly. Only map allowed options to constant `ORDER BY` fragments, and reject or fall back to a default for unlisted values.

**Exercise 6.** Why shouldn't `tenant_id` be treated as an optional filter the way `status` is?

**Answer:** `status` is a search convenience; `tenant_id` is a data scope the application must enforce. Dropping the tenant condition when empty could return data the caller is not authorized to access.

## 15. Takeaway

In JDBC, **`PreparedStatement` only protects data passed through parameter markers**. For optional search conditions, assemble **constant SQL fragments** based on validated criteria, then bind **all input values** at positions `1, 2, 3, ...` in matching order. Use `IS NULL` when searching for SQL NULL; handle `LIKE` and `IN` according to desired semantics; pick column names and `ORDER BY` via an allowlist; bound pagination; and keep authorization predicates unconditionally enforced.

A practical pattern to remember is: **determine criteria → build SQL using only trusted fragments → create PreparedStatement → bind in exact order and type → executeQuery → iterate ResultSet inside try-with-resources**. This limits SQL injection while keeping filter logic clear and easy to audit as conditions grow.
