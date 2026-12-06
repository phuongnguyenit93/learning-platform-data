# Preventing SQL Injection with Query Parameterization

A Java API looking up a customer by email can leak data if the application concatenates user-supplied strings directly into a SQL statement. Even if the developer intended to run a simple `SELECT`, input content can alter the `WHERE` condition, causing the database to parse **a different statement structure than the application intended**. This vulnerability is called **SQL injection**.

The foundational defense is **query parameterization**: defining the syntactic SQL structure **separately** from data values, then passing values through the binding API of JDBC, an ORM, or a data access library. Rather than trying to guess and strip every "dangerous" character manually, the application instructs the driver to handle the input strictly according to its data type.

This lesson belongs to the **Data Safety** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module helps learners understand durable persistence in Java applications—from data models, schemas, queries, and indexes to transactions, isolation, concurrency control, connectivity, schema evolution, security, backups, and performance. The examples use **JDBC `PreparedStatement`, Spring `JdbcTemplate`, JPA/Hibernate, and PostgreSQL**; injection-prevention principles apply more broadly, though placeholder syntax and what each element can bind vary across drivers and DBMSs.

## 1. Learning Objectives

After completing this lesson, learners can:

- Explain how **SQL injection** occurs when untrusted data is interpreted as **SQL syntax**.
- Rewrite string-concatenated SQL statements using **`PreparedStatement`** with placeholders and type-safe binding.
- Distinguish bindable elements such as **values in `WHERE`/`INSERT`/`UPDATE`/`LIMIT`** from structural elements such as **table names, column names, `ORDER BY`, and `ASC`/`DESC` directions**.
- Design dynamic queries using **allowlists**, generate bounded placeholder counts for **`IN`**, and properly escape wildcards for **`LIKE`**.
- Use parameters safely in **JPA JPQL/native queries, Spring `JdbcTemplate`, and `NamedParameterJdbcTemplate`** without assuming an ORM automatically makes dynamic SQL safe.
- Understand that parameterization **does not replace** tenant authorization checks, data validation, transactions, resource limits, least-privilege DB accounts, or secret management.
- Design SQL injection defenses and tests covering normal inputs, special inputs, and commonly overlooked paths.

## 2. SQL Injection Is Confusion Between Code and Data

In a persistence application, a SQL command typically has two parts:

1. **Program-determined structure:** `SELECT`, `FROM`, `JOIN`, `WHERE`, `ORDER BY`, operators, table/column names, and the number of predicates.
2. **Values supplied by users or external systems:** email, name, order code, search term, time ranges, and IDs.

For example, the intended statement is:

~~~sql
SELECT id, email
FROM customers
WHERE tenant_id = 10
  AND email = 'user@example.com';
~~~

If the application builds the SQL by splicing an email value inside single quotes, an email containing quotes or syntactic tokens can cause the database to interpret the spliced portion as **a fragment of SQL code** rather than a data value.

~~~text
Risk with string concatenation:
  SQL prefix + untrusted input + SQL suffix
               |
               v
        DB parser reads the entire string as SQL

With parameterization:
  Fixed SQL template --parse/prepare--> statement with fixed structure
  Input value ---------bind-----------> corresponding data value
~~~

**Untrusted data sources** are not limited to web forms. They include:

- HTTP headers, query parameters, path parameters, and JSON bodies.
- CSV, Excel, JSON, XML, or imported file contents.
- Events/messages arriving from other systems.
- Filenames, URL identifiers, or values loaded from caches.
- Data already stored in the DB that originally came from external users (**second-order injection**).
- Values from configuration or admin dashboards editable by users.

**A valid Java `String` type never proves the string is safe SQL syntax.** The security boundary must sit where data enters the command.

## 3. Vulnerable Example: String Concatenation for Customer Lookup

The following snippet is **unsafe** and shown solely to recognize the anti-pattern:

~~~java
String sql = "SELECT id, email FROM customers " +
        "WHERE tenant_id = " + tenantId +
        " AND email = '" + emailFromRequest + "'";

try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(sql)) {
    // Process results.
}
~~~

The danger lies in **`emailFromRequest`** being concatenated directly inside SQL quotes. Even a legitimate value with a single quote like **`O'Brien@example.com`** breaks syntax. Deliberately crafted values can alter the predicate logic.

Never assume that checking **`tenantId`** is numeric makes the whole SQL statement safe: if another parameter is concatenated, injection remains possible. Furthermore, tenant access restriction still depends on **`tenantId` coming from an authenticated identity**, not merely on being a number.

Variants with the same risk:

~~~java
// Unsafe: input injected into SQL clause.
String query = "SELECT * FROM orders WHERE status = '" + status + "'";

// Unsafe: client-supplied column name placed directly into syntax.
String sorted = "SELECT * FROM orders ORDER BY " + sortBy;

// Unsafe: concatenating a client-supplied CSV string of IDs into IN.
String queryIds = "SELECT * FROM orders WHERE id IN (" + idsCsv + ")";
~~~

**`PreparedStatement` protects only what is actually bound.** If code concatenates input into SQL before passing that string to `prepareStatement`, calling `prepareStatement` afterward **does not eliminate the vulnerability**.

## 4. The Right Approach: Static SQL and `PreparedStatement`

In JDBC, use **`?`** as value placeholders, then call **`setXxx`** methods:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CustomerLookup {
    private final DataSource dataSource;

    public CustomerLookup(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record Customer(long id, String email) {}

    public Customer findByEmail(long tenantId, String email)
            throws SQLException {
        String sql = """
            SELECT id, email
            FROM customers
            WHERE tenant_id = ?
              AND email = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement st = connection.prepareStatement(sql)) {
            st.setLong(1, tenantId);
            st.setString(2, email);

            try (ResultSet rs = st.executeQuery()) {
                if (!rs.next()) {
                    return null;
                }
                return new Customer(
                        rs.getLong("id"),
                        rs.getString("email"));
            }
        }
    }
}
~~~

Key takeaways:

1. **The SQL template never changes based on email content.** The first placeholder corresponds to `tenantId`; the second corresponds to `email`.
2. **`st.setString(2, email)`** passes `email` as a string value, even if it contains quotes, semicolons, or SQL keywords.
3. **Parameter indexes in `PreparedStatement` start at 1**, not 0.
4. **`try-with-resources`** closes the `ResultSet`, `PreparedStatement`, and logical `Connection`; with a pool, closing returns the connection to the pool as managed.
5. This example shows lookup only. In a real application, `tenantId` must come from the **identity/authorization context**, and `email` must undergo appropriate business validation.

### 4.1. Why Special Input Does Not Become SQL

Suppose a client sends an email value such as:

~~~text
' OR '1'='1
~~~

When passed via **`setString`** into a placeholder, this remains **a single string value** compared against the `email` column. The driver/DBMS never treats the quotes and operators inside that value as a new `OR` clause in the SQL statement.

Parameterization separates **syntactic structure** from **values**; that—not merely blocking single quotes—is the core mechanism against SQL injection.

## 5. Binding Must Use the Right Position and Type

`PreparedStatement` supports typed parameter binding:

~~~java
String sql = """
    INSERT INTO orders
        (tenant_id, customer_id, total_amount, created_at, note)
    VALUES (?, ?, ?, ?, ?)
    """;

try (PreparedStatement st = connection.prepareStatement(sql)) {
    st.setLong(1, tenantId);
    st.setLong(2, customerId);
    st.setBigDecimal(3, totalAmount);
    st.setObject(4, createdAt);

    if (note == null) {
        st.setNull(5, java.sql.Types.VARCHAR);
    } else {
        st.setString(5, note);
    }
    st.executeUpdate();
}
~~~

This example assumes **`createdAt`** is a driver-supported Java time type such as **`LocalDateTime`** matching the SQL column; in real applications, clarify timezone semantics and column types such as **`timestamp`/`timestamptz`**.

Benefits of typed binding:

- No manual single-quote wrapping for strings or formatting timestamps into SQL literals.
- Fewer bugs from locale settings, decimal separators, Unicode, and escape characters.
- **`BigDecimal`** represents decimal monetary values far more appropriately than `float`/`double` (while still managing scale and currency).
- **`setNull(index, sqlType)`** expresses typed NULLs clearly when needed; remember **`WHERE col = NULL`** does not match NULL—use **`IS NULL`** or a dedicated condition.
- Enables prepared statement/plan reuse depending on driver and DBMS, though performance is not the primary security rationale.

**Parameter binding does not replace data validation.** Negative quantities, out-of-range amounts, invalid dates, or wrong tenant IDs can all bind safely against injection yet be **business-invalid**.

## 6. `PreparedStatement` Protects Values, Not Entire SQL Syntax

A **`?`** placeholder generally represents a **value expression** where SQL/driver grammar permits. It cannot arbitrarily replace SQL keywords or identifiers.

| Position | Can bind a value? | Notes |
| --- | --- | --- |
| **`WHERE email = ?`** | Yes | Standard and correct usage |
| **`WHERE created_at >= ?`** | Yes | Bind appropriate date/time type |
| **`INSERT ... VALUES (?, ?)`** | Yes | One placeholder per value |
| **`UPDATE ... SET status = ?`** | Yes | Status value is bound |
| **`LIMIT ? OFFSET ?`** | Yes on standard PostgreSQL/JDBC | Still bound row count and offset limits |
| **`ORDER BY ?`** to choose column name | **Not the right approach** | `?` is a value, not an identifier |
| **`FROM ?`** to choose table | No | Table names are SQL structure |
| **`SELECT ?`** to choose column name | No | Returns a literal value, not the target column |
| **`ASC`/`DESC` via `?`** | No | These are syntactic keywords |
| **Schema names, operators, JOIN directions** | Never arbitrarily | Must be chosen by program logic from an approved list |
| **`IN (?)`** passing **`"1,2,3"`** | Not for multiple IDs | One placeholder is one scalar value, not a SQL list |

An anti-pattern that only looks parameterized:

~~~java
// Does NOT sort by a user-chosen column:
String sql = "SELECT id, created_at FROM orders ORDER BY ?";
st.setString(1, "created_at");
~~~

The database interprets the placeholder as a **literal value**, not the column **`created_at`**. Depending on the DBMS, the statement may fail or sort by a constant expression instead of performing the intended dynamic sort.

**General rule:** bind **values**; **SQL structure** must be selected under strict program control.

## 7. Dynamic `ORDER BY`: Select from an Allowlist

Suppose an API allows sorting orders by **`created_at`** or **`total_amount`**, ascending or descending. Do not write:

~~~java
// Unsafe when sortField/sortDirection originate from the request:
String sql = "SELECT id, total_amount FROM orders ORDER BY "
        + sortField + " " + sortDirection;
~~~

Instead, map validated options to **fixed SQL fragments owned by the code**:

~~~java
public enum OrderSortField {
    CREATED_AT, TOTAL_AMOUNT
}

public enum SortDirection {
    ASC, DESC
}

public static String orderQuery(
        OrderSortField field, SortDirection direction) {
    String column = switch (field) {
        case CREATED_AT -> "created_at";
        case TOTAL_AMOUNT -> "total_amount";
    };
    String order = switch (direction) {
        case ASC -> "ASC";
        case DESC -> "DESC";
    };

    return """
        SELECT id, created_at, total_amount
        FROM orders
        WHERE tenant_id = ?
        ORDER BY %s %s, id ASC
        LIMIT ?
        """.formatted(column, order);
}
~~~

Here **`formatted(column, order)`** uses only **hardcoded** strings returned from enum/switch mappings, **never free-form client strings**. Values like **`tenant_id`** and **`LIMIT`** remain bound placeholders.

Additionally:

- Parse requests into enums and **reject unknown values**; never pass raw request strings through a default branch.
- Add secondary tie-breaker **`id`** for deterministic ordering when rows share the same sort key.
- Inspect indexes/query plans when supporting multiple sort options.
- Cap page sizes to prevent resource abuse.
- If the API allows sorting across joined tables, every JOIN/column choice must also come from a predefined set.

**Allowlists beat blacklists.** Instead of trying to enumerate every dangerous sequence like quotes, semicolons, comments, or SQL keywords, accept only the specific designed business choices.

## 8. Dynamic Table, Schema, and Column Names

A multi-tenant system may select per-tenant schemas or partitioned tables in the application layer. This is sensitive because **table/schema names cannot be bound as ordinary SQL values**:

~~~java
// Unsafe if tableName comes directly from input:
String sql = "SELECT count(*) FROM " + tableName;
~~~

A safer approach uses an **application-controlled mapping**:

~~~java
enum ReportSource {
    ORDERS, REFUNDS
}

static String tableFor(ReportSource source) {
    return switch (source) {
        case ORDERS -> "orders";
        case REFUNDS -> "refunds";
    };
}

String sql = "SELECT count(*) FROM " + tableFor(source)
        + " WHERE tenant_id = ?";
~~~

Notes:

1. **`source`** must be an enum parsed/validated from user selection.
2. Table names must come from trusted code/config, never built simply by concatenating an arbitrary tenant name.
3. **Quoting identifiers** according to DBMS rules is a separate concern; even with an identifier-quoting helper, the app must verify the caller is authorized to select that data source. Quoting does not make an arbitrary table authorized for the user to read.
4. For schema-per-tenant, use a verified tenant → schema mapping, DB privileges, and safe session state resets if using **`search_path`** with a connection pool.
5. Selecting the wrong table is still **broken access control** even when no SQL injection occurs.

## 9. `IN` Queries with Variable Element Counts

Suppose clients may query up to 100 order IDs:

~~~text
ids = [101, 205, 309]
~~~

The wrong approach concatenates input strings into:

~~~sql
SELECT id FROM orders WHERE id IN (101,205,309);
~~~

with contents taken directly from untrusted request data. The right JDBC approach generates **`?` placeholders** matching the **validated element count**, then binds each value:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

public static List<Long> findIds(
        Connection connection, long tenantId, List<Long> ids)
        throws SQLException {

    if (ids == null || ids.isEmpty()) {
        return List.of();
    }
    if (ids.size() > 100 || ids.stream().anyMatch(
            id -> id == null || id <= 0)) {
        throw new IllegalArgumentException("Invalid ID list");
    }

    String placeholders = String.join(
            ", ", Collections.nCopies(ids.size(), "?"));
    String sql = """
        SELECT id
        FROM orders
        WHERE tenant_id = ?
          AND id IN (%s)
        """.formatted(placeholders);

    try (PreparedStatement st = connection.prepareStatement(sql)) {
        st.setLong(1, tenantId);
        for (int i = 0; i < ids.size(); i++) {
            st.setLong(i + 2, ids.get(i));
        }
        try (ResultSet rs = st.executeQuery()) {
            List<Long> found = new java.util.ArrayList<>();
            while (rs.next()) {
                found.add(rs.getLong(1));
            }
            return found;
        }
    }
}
~~~

This code constructs only **`?`** and commas from a **bounded list size**. No ID is ever concatenated directly into SQL. Note that the example does not preserve input order or deduplicate IDs per business policy.

**Empty lists** must be handled explicitly because **`IN ()`** is invalid SQL in many DBMSs; in the example, an empty list returns an empty result without querying.

### 9.1. PostgreSQL Array Binding

In PostgreSQL, an array parameter can represent multiple elements:

~~~sql
SELECT id
FROM orders
WHERE tenant_id = ?
  AND id = ANY (?);
~~~

JDBC example:

~~~java
java.sql.Array array = connection.createArrayOf(
        "int8", ids.toArray(new Long[0]));
try {
    try (PreparedStatement st = connection.prepareStatement(
            "SELECT id FROM orders WHERE tenant_id = ? AND id = ANY (?)")) {
        st.setLong(1, tenantId);
        st.setArray(2, array);
        try (ResultSet rs = st.executeQuery()) {
            while (rs.next()) {
                // Read returned IDs.
            }
        }
    }
} finally {
    array.free();
}
~~~

Element type names, array size caps, and query plan behavior must be verified on the real driver/DBMS. **An array parameter is still bound data**; never fall back to splicing a raw CSV string to "simplify" it.

## 10. `LIKE`: Parameterization Prevents Injection but Not Wildcards

For name search:

~~~sql
SELECT id, display_name
FROM customers
WHERE tenant_id = ?
  AND display_name ILIKE ?;
~~~

A bound string is safe regarding **SQL syntax**, yet **`%`** and **`_`** inside `LIKE`/`ILIKE` still act as **pattern wildcards**, not literal characters. If the product requires literal matching of user-typed text, escape wildcards according to DBMS rules.

PostgreSQL example using **`!`** as the escape character:

~~~java
static String escapeLikeLiteral(String input) {
    return input
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
}

String sql = """
    SELECT id, display_name
    FROM customers
    WHERE tenant_id = ?
      AND display_name ILIKE ? ESCAPE '!'
    """;

try (PreparedStatement st = connection.prepareStatement(sql)) {
    st.setLong(1, tenantId);
    st.setString(2, "%" + escapeLikeLiteral(term) + "%");
    try (ResultSet rs = st.executeQuery()) {
        // Process each match.
    }
}
~~~

Distinguish clearly:

- **Binding `term`** defends against **SQL injection**.
- **Escaping `%`/`_`/`!`** protects **literal search semantics** from unintended wildcards.
- **Length caps, quotas, page size limits, and indexing** protect **resources/performance**; a leading-`%` `LIKE` query can scan huge datasets without an appropriate indexing strategy.

Avoid "stripping all special characters", since valid names, addresses, Unicode strings, and emails legitimately contain them. The goal is **context-correct handling**, not mangling data.

## 11. Optional Predicates and Dynamic Filters

An order-search API may accept optional **`status`**, **`fromTime`**, and **`toTime`** filters. SQL can be assembled by appending **static condition fragments** owned by the code, then binding values:

~~~java
StringBuilder sql = new StringBuilder("""
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = ?
    """);

List<Object> params = new java.util.ArrayList<>();
params.add(tenantId);

if (status != null) {
    sql.append(" AND status = ?");
    params.add(status);
}
if (fromTime != null) {
    sql.append(" AND created_at >= ?");
    params.add(fromTime);
}
if (toTime != null) {
    sql.append(" AND created_at < ?");
    params.add(toTime);
}
sql.append(" ORDER BY created_at DESC, id DESC LIMIT ?");
params.add(pageSize);

try (PreparedStatement st = connection.prepareStatement(sql.toString())) {
    for (int i = 0; i < params.size(); i++) {
        st.setObject(i + 1, params.get(i));
    }
    try (ResultSet rs = st.executeQuery()) {
        // Process results.
    }
}
~~~

**Why is this different from unsafe string concatenation?** Every appended string is **fixed syntax** chosen by the program; zero `status`/`fromTime`/`toTime` values are concatenated into SQL. They pass strictly through **`setObject`**.

In production:

- Bound **`pageSize`** to a finite range, e.g., `1..100`, before binding.
- Specify SQL/Java types per parameter, using **`setString`**, typed **`setObject`**, or explicit mappers to avoid unwanted type inference.
- Validate time logic **`fromTime <= toTime`** and timezones.
- Inspect **`EXPLAIN`** and indexes: different filter combinations can produce very different query plans.
- Always keep mandatory tenant/authorization conditions in **fixed structure**, never letting clients toggle security filters on or off.

A single SQL statement using **`(? IS NULL OR col = ?)`** for optional branches can also be safe if bound properly, but its query plan and index impact must be measured; do not pick it merely for fewer lines of code.

## 12. `UPDATE`, `DELETE`, and Write Statements Must Also Be Parameterized

SQL injection is not restricted to `SELECT`. Write statements can be even more dangerous because they mutate state.

~~~java
String sql = """
    UPDATE orders
    SET status = ?
    WHERE tenant_id = ?
      AND id = ?
      AND status = ?
    """;

try (PreparedStatement st = connection.prepareStatement(sql)) {
    st.setString(1, "CANCELED");
    st.setLong(2, tenantId);
    st.setLong(3, orderId);
    st.setString(4, "NEW");
    int changed = st.executeUpdate();
    if (changed != 1) {
        throw new IllegalStateException(
                "Order not found or invalid status");
    }
}
~~~

The **`tenant_id`** and **`status = NEW`** predicates enforce scope and state-transition rules; they are separate from injection defense. Even when every parameter is safely bound, an `UPDATE` **missing a `WHERE` clause** will still overwrite every row due to a **logic bug**.

For `DELETE`, permit deletion only by authorized identifiers, considering soft-delete or auditing when required by the domain:

~~~sql
DELETE FROM draft_orders
WHERE tenant_id = ?
  AND id = ?
  AND status = 'DRAFT';
~~~

**Do not choose between syntactic security and business correctness**: both are required. Any statement mutating rows should verify the affected row count, transaction boundary, and rollback handling when results diverge from expectations.

## 13. Spring `JdbcTemplate`: Passing Parameters Separately from SQL

**`JdbcTemplate`** reduces boilerplate around `PreparedStatement` and `ResultSet`. Example DAO:

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderSearchDao {
    private final JdbcTemplate jdbc;

    public OrderSearchDao(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record Summary(long id, String status) {}

    public List<Summary> byStatus(long tenantId, String status) {
        return jdbc.query(
            """
            SELECT id, status
            FROM orders
            WHERE tenant_id = ? AND status = ?
            ORDER BY id DESC
            LIMIT 50
            """,
            (rs, rowNum) -> new Summary(
                rs.getLong("id"), rs.getString("status")),
            tenantId, status);
    }
}
~~~

Here **`tenantId`** and **`status`** pass through `JdbcTemplate`'s parameter binding. However, the library **does not sanitize** dynamic SQL built improperly by the application:

~~~java
// Still unsafe if sortField comes directly from input:
String sql = "SELECT id FROM orders ORDER BY " + sortField;
jdbc.query(sql, rowMapper);
~~~

Parameters must actually be bound—merely using a library named "Jdbc" is not enough.

## 14. `NamedParameterJdbcTemplate` and Parameter Lists

When SQL has many parameters, names can be clearer than numeric positions:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public List<Long> findOrders(
        NamedParameterJdbcTemplate jdbc,
        long tenantId,
        List<Long> ids) {
    if (ids == null || ids.isEmpty()) {
        return List.of();
    }
    if (ids.size() > 100) {
        throw new IllegalArgumentException("Too many IDs");
    }
    return jdbc.query(
        """
        SELECT id
        FROM orders
        WHERE tenant_id = :tenantId
          AND id IN (:ids)
        """,
        Map.of("tenantId", tenantId, "ids", ids),
        (rs, rowNum) -> rs.getLong(1));
}
~~~

**`NamedParameterJdbcTemplate`** expands collections into corresponding JDBC placeholders for `IN`. You must still validate element types/nulls/ranges, cap list sizes, and handle empty lists intentionally.

Note that **`:tenantId`** and **`:ids`** are **value** parameters; they are not syntax for passing table names or unvalidated `ORDER BY` clauses.

When an application uses multiple DataSources and transaction managers, ensure `JdbcTemplate` participates in the **correct transaction**, which is an **atomicity/lifecycle** concern distinct from injection.

## 15. JPA/Hibernate: JPQL Can Also Be Injected

Using an ORM does not automatically eliminate injection. A **JPQL/HQL** query concatenating input directly into query syntax remains dangerous:

~~~java
// UNSAFE:
String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = '"
        + statusFromRequest + "'";

entityManager.createQuery(jpql, PurchaseOrder.class)
        .getResultList();
~~~

The right approach:

~~~java
String jpql = """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
      AND o.status = :status
    ORDER BY o.id DESC
    """;

List<PurchaseOrder> orders = entityManager
        .createQuery(jpql, PurchaseOrder.class)
        .setParameter("tenantId", tenantId)
        .setParameter("status", status)
        .setMaxResults(50)
        .getResultList();
~~~

This assumes **`PurchaseOrder`** is a mapped entity and **`status`** matches the entity attribute type. If `status` is an enum, parse input into an **allowed enum** per business rules rather than passing arbitrary strings.

JPA also offers the **Criteria API** to construct predicates and order expressions with a typed API. It helps with dynamic queries, yet vulnerabilities can still occur if developers pass raw request strings straight into uncontrolled path names or concatenate native SQL.

### 15.1. ORM Native Queries Must Also Bind Parameters

~~~java
Object result = entityManager.createNativeQuery(
        """
        SELECT count(*)
        FROM orders
        WHERE tenant_id = ?1
          AND status = ?2
        """)
    .setParameter(1, tenantId)
    .setParameter(2, status)
    .getSingleResult();
~~~

**`?1`** and **`?2`** are JPA positional parameters here; check provider syntax when using specialized native SQL constructs. Never concatenate raw input into the SQL string before calling **`createNativeQuery`**.

### 15.2. Do Not Assume Absolute Guarantees from an ORM

An ORM handles mapping and helps with binding, yet:

- Concatenated native SQL remains injectable.
- Extension methods accepting raw SQL fragments, dynamic column names, or dynamic HQL must be controlled.
- Misconfigured mapping annotations, tenant filters, or interceptors can leak data **unrelated to injection**.
- Lazy loading, N+1 queries, and unbounded queries cause performance issues even without injection.
- ORMs do not replace optimistic locking, constraints, and business transactions.

## 16. Login, Account Lookup, and Authorization Checks

A severe mistake is splicing email and password into a SQL condition. Beyond injection risk, storing plaintext passwords introduces another major hazard.

Instead, applications typically **look up the account with a bound value**, retrieve the **password hash**, and verify it outside SQL using a dedicated password-hashing library:

~~~java
String sql = """
    SELECT id, password_hash, enabled
    FROM app_users
    WHERE email = ?
    """;

try (PreparedStatement st = connection.prepareStatement(sql)) {
    st.setString(1, emailFromLogin);
    try (ResultSet rs = st.executeQuery()) {
        if (!rs.next()) {
            // Handle failed authentication per policy.
        } else {
            String storedHash = rs.getString("password_hash");
            // Invoke configured password verifier to check password.
        }
    }
}
~~~

This snippet illustrates a **safe lookup query**, not a complete authentication flow: dedicated password hashing, brute-force protection, timing/error message handling, sessions, MFA where needed, and secret protection are also required.

**Parameterization only prevents input from being interpreted as SQL syntax.** It does not verify that a user is allowed to log in or view data.

## 17. Tenant Isolation: Proper Binding Can Still Leak Data

Consider a multi-tenant system. This SQL query uses binding safely:

~~~sql
SELECT id, total_amount
FROM orders
WHERE tenant_id = ?
  AND id = ?;
~~~

Yet if **`tenant_id`** comes directly from a client-supplied query parameter, a user can request another tenant's ID. That bug is **broken access control / IDOR**, not SQL injection.

A secure design combines:

1. **Deriving `tenantId` from the authenticated identity/session** and verifying the user is authorized for that tenant.
2. Always including tenant predicates in relevant `SELECT`/`UPDATE`/`DELETE` statements.
3. Checking **resource-level** permissions rather than trusting `tenantId` alone.
4. Using least-privilege DB accounts and considering **Row-Level Security (RLS)** when architecturally appropriate.
5. If using session variables for RLS with a connection pool, ensuring **transaction-scoped setup/reset** so tenant state never leaks across requests.
6. Testing that requests using valid resource IDs of another tenant are still rejected, even when every SQL query uses placeholders.

For instance, a parameterized query **missing `WHERE tenant_id`** can leak other tenants' rows due to a **query design bug**. SQL injection defense and authorization defense are **both required simultaneously**.

## 18. Second-Order Injection: Stored Data Can Still Be Dangerous

A common misconception is thinking "data already inside the database" can safely be concatenated into SQL. Consider:

1. A user registers an account with a specially crafted display name.
2. The application saves it using `PreparedStatement`, so the initial `INSERT` is safe.
3. An overnight batch job reads the string from the DB and builds dynamic SQL via string concatenation.
4. The database parses that stored data as SQL syntax in the later step.

~~~java
// First write may be safe.
saveDisplayNameUsingPreparedStatement(input);

// Later processing is still vulnerable if stored value is concatenated into SQL.
String sql = "SELECT id FROM customers WHERE display_name = '"
        + storedDisplayName + "'";
~~~

This is **second-order SQL injection**. Untrusted data does not become trusted merely by passing through storage once.

All data-access paths—**HTTP requests, event consumers, import/export jobs, migrations, reports, internal scripts**—must uphold the same boundary between **static syntax and bound values**.

## 19. Stored Procedures, Query Builders, and Escaping Are Not Magic

Many tools help organize SQL, yet safety depends on **how values are passed**:

| Technique | When can it be safe? | When is it still dangerous? |
| --- | --- | --- |
| **JDBC `PreparedStatement`** | Code controls SQL structure; inputs bound strictly as values | Concatenating input into SQL before `prepare` |
| **Spring `JdbcTemplate`** | Using JDBC parameters in query/update | Concatenating unvalidated sort fields/tables into SQL |
| **JPA/Hibernate JPQL** | Using `setParameter` or Criteria parameters | Splicing input into JPQL/HQL/raw SQL |
| **Stored procedures** | Procedure uses typed parameters without uncontrolled dynamic SQL | Procedure concatenates inputs and calls `EXECUTE` |
| **Query builders/DSLs** | Typed value APIs and structural allowlists | Using raw fragments or unsafe literal interpolation |
| **Manual escaping** | Only as a verified last resort for special cases | Missing context, encoding, DBMS mode, or type differences |

**Manual escaping** is not recommended as a primary defense for general values. Escaping rules differ across strings, `LIKE` patterns, identifiers, JSON paths, regexes, binary data, and DBMSs. A custom **`sanitizeSql(String)`** helper cannot reliably replace context-aware binding.

**`PreparedStatement` does not necessarily mean the server creates and keeps a compiled plan on first call.** Drivers/DBMSs vary in protocol and plan caching. The security guarantee here is that **values are never spliced into SQL syntax**, not a performance promise about server-side prepared statements.

## 20. Controlled Dynamic SQL: Design APIs Instead of Accepting SQL Fragments

A requirement like **"let users submit arbitrary `WHERE` conditions"** is a major design red flag. Never expose an API like:

~~~text
GET /reports?where=...
GET /orders?sortExpression=...
~~~

and splice that raw string into SQL. Replace it with a **bounded data contract**:

~~~text
GET /orders?status=PAID&sort=createdAt&direction=desc&pageSize=50
~~~

The application handles it by:

1. Parsing **`status`** into a valid enum set.
2. Parsing **`sort`** into a code-defined column choice.
3. Parsing **`direction`** into valid `ASC`/`DESC`.
4. Checking **`pageSize`** within allowed bounds.
5. Building the query from **fixed SQL fragments**.
6. Binding **`status`, `tenantId`, and `pageSize`** as values.
7. Enforcing **authorization** in the service and tenant constraints in the query.

If a product truly needs a flexible filter language, design a **dedicated AST/DSL with a parser and allowlists for fields, operators, depth, cost, and predicate counts**, then compile it to parameterized SQL. Never treat a "regex-validated" string as a safe SQL filter language.

## 21. Transactions, Constraints, and Parameter Binding Are Three Different Layers

A loyalty-points transfer involves two writes:

~~~text
BEGIN
  UPDATE rewards deduct points from account A
  UPDATE rewards add points to account B
COMMIT
~~~

Even if each `UPDATE` uses placeholders, the application prevents injection on **values** yet can still fail if:

- The first `UPDATE` commits alone while the second fails.
- Points go negative or exceed balance without a guard condition.
- Two concurrent transactions cause a lost update.
- The client retries after a timeout and transfers points twice.

Therefore, layers must work together:

| Layer | Responsibility |
| --- | --- |
| **Parameter binding** | Prevents input from becoming SQL syntax |
| **Validation** | Ensures inputs satisfy business rules |
| **Authorization/tenant scope** | Caller is permitted to access and modify the target resource |
| **Database constraints** | `UNIQUE`, `CHECK`, `NOT NULL`, `FOREIGN KEY` enforce DB invariants |
| **Transactions** | Multiple SQL statements commit or roll back together |
| **Concurrency control** | Conditional updates, versions, locking, or suitable isolation |
| **Idempotency** | Retries do not duplicate business side effects |
| **Least privilege** | Limits blast radius if another layer fails |

Never equate "uses `PreparedStatement`" with "the entire persistence layer is secure".

## 22. Least Database Privileges and Connection Protection

Even with every query parameterized, persistence still needs **defense in depth**:

- **Dedicated DB accounts** for apps and jobs as needed; never serve HTTP requests as superuser.
- Grant only **`SELECT`/`INSERT`/`UPDATE`/`DELETE`** on required tables and schemas; separate DDL/migration privileges.
- Use **TLS/server verification** per security policy, rather than enabling encryption while skipping cert/hostname checks.
- Protect credentials via a secret manager or suitable infrastructure; avoid hardcoding and never log JDBC URLs containing passwords.
- Restrict DB network access via network controls, infrastructure permissions, and auditing.
- Configure **statement timeouts, lock timeouts, pool acquisition timeouts, and resource limits** per workload to curb expensive queries; timeouts do not replace injection defense.
- Never grant application accounts read-all access "for debugging convenience".
- Separate credentials for **read replicas** or reporting when they have distinct purposes and privilege boundaries.

Least privilege cannot fix injection bugs by itself, but it limits impact if unsafe SQL concatenation or an authorization flaw still slips in somewhere.

## 23. Safe SQL Logging and Error Observability

During debugging, teams are often tempted to log full SQL statements with parameter values. However, emails, tokens, card data, addresses, or personal info can leak into logs.

Better to record:

- **Operation names/query template IDs**, without raw bound values.
- **Latency, row counts, SQLSTATE, exception types, pool wait times**.
- **Correlation IDs**, and authenticated tenant IDs per log access policy.
- **Rates of query timeouts, unique violations, syntax errors, and authorization denials**.
- **Alerts** if any code path still uses raw `Statement` concatenation or uncontrolled native SQL.

In PostgreSQL, **syntax errors** can reveal broken dynamic queries, yet they **do not prove an injection attempt occurred or did not succeed**. Conversely, valid injected SQL clauses can succeed without any syntax error. Combine code reviews, security tests, and telemetry.

When capturing values is truly needed for investigation, apply **masking, sampling, retention, and strict access control**. Never leave full SQL parameter logging on by default in production.

## 24. Testing SQL Injection Defenses

The goal of testing is not just proving a special string causes a query error. **You must prove input cannot alter command structure or expand access scope.**

A test matrix:

| Input | Expectation with parameterized queries |
| --- | --- |
| Normal email | Matches the right record |
| **`O'Brien@example.com`** | No syntax error; matches the literal string |
| String **`' OR '1'='1`** | Treated as a scalar comparison value; never returns the whole table |
| String with **`;`** or comment markers | Cannot stack or inject SQL statements |
| Unicode and Vietnamese diacritics | Handled with proper types, collation, and validation |
| `LIKE` term with **`%`/`_`** | Escaped if business rules require literal matching |
| Empty **`IN`** list | Returns empty result or clear validation error without invalid `IN ()` |
| Oversized **`IN`** list | Bounded by API to prevent resource abuse |
| Sort field outside allowlist | Rejected, never concatenated into `ORDER BY` |
| Another tenant's ID | Never returns cross-tenant resources even with valid binding |
| Stored DB string processed by a job | Never concatenated directly into SQL in subsequent runs |

### 24.1. JDBC Testing Example on a Real Database

The JUnit pseudocode below illustrates the idea without tying to one specific fixture setup:

~~~java
@Test
void specialEmailMustRemainAValue() throws Exception {
    String unusual = "O'Brien@example.com";
    long tenantId = 10L;

    // Arrange: insert fixture via PreparedStatement.
    seedCustomerUsingBoundParameters(tenantId, unusual);

    // Act: repository also uses PreparedStatement.
    CustomerLookup.Customer customer =
            repository.findByEmail(tenantId, unusual);

    // Assert: query does not break syntax and returns the exact record.
    assertNotNull(customer);
    assertEquals(unusual, customer.email());
}
~~~

For tests using SQL-like input strings, verify the repository **returns no extra rows**, respects tenant scope, and triggers no unintended side effects. Helpers like **`seedCustomerUsingBoundParameters`**, **`repository`**, and assertions must be provided by the real test fixture.

Other essential tests:

1. Test **JDBC `PreparedStatement`** binding order and types.
2. Test **`JdbcTemplate`/`NamedParameterJdbcTemplate`** with optional filters and `IN` lists.
3. Test **JPA JPQL and native queries**, not only simple repository methods.
4. Test **dynamic `ORDER BY`** allowlists with unexpected input.
5. Test **batch imports/consumers**, since untrusted inputs arrive via files and messages too.
6. Test **second-order injection** where stored data feeds later queries/reports.
7. Test **tenant isolation** separately: Tenant A cannot view or alter Tenant B's data.
8. Test **DB privileges** using a production-like application account, not running every test as superuser.

## 25. Code Review and Static Analysis: Spotting Risky Paths

When reviewing Java code, inspect every SQL construction site:

~~~text
DriverManager / Connection.createStatement
Connection.prepareStatement
JdbcTemplate.query/update
NamedParameterJdbcTemplate
EntityManager.createQuery/createNativeQuery
Hibernate createQuery/createNativeQuery
Query DSL / raw SQL fragment helpers
Migration / admin scripts / report builders
~~~

Trace the data flow:

~~~text
Untrusted data source
           |
           v
String transformed / stored / read back
           |
           v
String concatenation / String.format / text block interpolation
           |
           v
SQL/JPQL execution API
~~~

**Not every string concatenation is a vulnerability.** Appending **`" AND status = ?"`** adds a fixed SQL fragment; concatenating **`statusFromRequest`** as syntax is what creates the risk. Static analysis helps locate input sources and SQL sinks, while context review distinguishes fixed structure from data.

Short code-review checklist:

- Are all **values** from HTTP, files, events, or stored data passed via parameter binding?
- Are all dynamic **identifiers/keywords/operators** mapped through code-owned allowlists?
- Are there any **`Statement.execute(sql)`** calls using concatenated SQL?
- Are custom "`escapeSql`" helpers used instead of `PreparedStatement`?
- Were **`LIKE`, `IN`, `ORDER BY`, JSON/path, `LIMIT`**, or dynamic reporting queries overlooked?
- Do ORM **native SQL** calls or stored procedures build dynamic SQL internally?
- Are tenant/resource authorization, least DB privileges, and reasonable timeouts in place?
- Are tests running against the real target database engine and version?

## 26. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Splicing email/status inside quotes in `WHERE` | Input can alter SQL syntax | **`WHERE col = ?`** and **`setString`** |
| Calling `prepareStatement` after concatenating input | Placeholders cannot protect concatenated parts | Append only static fragments; bind all values |
| Using **`ORDER BY ?`** to pick a column | Placeholder is not an identifier | Enum/allowlist mapped to fixed column names |
| Concatenating IDs into **`IN (...)`** | Injectable, type-unsafe, unbounded | Generate placeholders for bounded size or bind SQL array |
| Assuming `LIKE` binding treats **`%`/`_`** literally | Matches broader results than intended | Escape wildcards contextually alongside binding |
| Sanitizing only single quotes | Misses encodings and other contexts | `PreparedStatement` and allowlists |
| Assuming ORM means skipping native SQL review | JPQL/HQL/native SQL remain injectable | `setParameter`/typed Criteria and fragment audits |
| Trusting data read from the DB as safe | Second-order injection | Re-bind parameters in every new query |
| Letting clients freely submit `tenantId` | Data leaks without injection | Authorization context and tenant scope |
| Binding properly but `UPDATE` lacks `WHERE` | Overwrites many rows due to logic bug | Business conditions, row count checks, transactions |
| Running apps with a DB superuser account | Amplifies blast radius on failure | Least privilege, separate migration account |
| Logging SQL with tokens/passwords | Leaks secrets into logs | Redaction, query template IDs, log access control |
| Letting clients submit full SQL filter strings | Turns API into a syntax execution interface | Bounded DSL, parser/allowlist, cost limits |
| Skipping tests with Unicode/quotes | Breaks valid data or syntax | Test special inputs against real DB |

## 27. Practice Exercises

### Exercise 1. Spot the Unsafe Code

~~~java
String sql = "SELECT id FROM accounts WHERE username = '"
        + username + "'";
~~~

What is wrong? Rewrite it using JDBC.

**Hint:** The SQL concatenates `username` directly. Use **`SELECT id FROM accounts WHERE username = ?`** and **`PreparedStatement.setString(1, username)`**.

### Exercise 2. Strings with Quotes

A customer has the surname **`O'Brien`**. If a lookup form uses parameter binding, will this value break SQL syntax because of the quote?

**Hint:** No. When passed via **`setString`**, the quote stays inside the string value. Do not manually add SQL escape quotes to customer names.

### Exercise 3. Dynamic Sort

An API accepts **`sort=createdAt`** or **`sort=amount`**, plus **`direction=asc/desc`**. Why not use **`ORDER BY ? ?`**?

**Hint:** Placeholders cannot substitute for column names or sort directions. Parse into enums, map to hardcoded SQL fragments, and bind filter values separately.

### Exercise 4. ID Lists

An API receives **`ids=[1,2,3]`** and queries PostgreSQL via JDBC. Can you pass a single **`setString(1, "1,2,3")`** to **`IN (?)`** to match all three IDs?

**Hint:** No. One placeholder represents one scalar value. Generate three placeholders **`IN (?, ?, ?)`** and bind each ID, or use a **PostgreSQL array** with **`ANY (?)`**.

### Exercise 5. `LIKE` and Wildcards

A user enters **`100%`** expecting to search for the literal percent sign. If **`ILIKE ?`** already binds the term, is anything else needed?

**Hint:** Yes, if product requirements call for literal matching. **`%`** remains a `LIKE` wildcard; escape pattern characters and the escape character itself. This is a search-semantics issue separate from injection.

### Exercise 6. JPA Is Not Immune

An **`EntityManager.createQuery(...)`** call builds JPQL by concatenating **`statusFromRequest`**. Does Hibernate automatically protect the query?

**Hint:** No. Use **`:status`** with **`setParameter`**, or the Criteria API. ORMs do not neutralize untrusted input injected into query syntax.

### Exercise 7. Parameterized SQL Still Leaking Data

A query uses **`WHERE tenant_id = ?`** yet the service binds a `tenantId` taken from an unchecked client header. Is it safe?

**Hint:** Safer against SQL injection, yet **unsafe regarding authorization**. Tenant must come from/be verified against the caller's authenticated identity and permissions, along with resource checks.

### Exercise 8. Second-Order Injection

A string was safely saved via `PreparedStatement` last week. Today's batch job reads it and concatenates it into a reporting SQL string. Why is there still risk?

**Hint:** Stored data does not become trusted. The batch job turned a stored value into SQL syntax in the new query; it must bind parameters again.

### Exercise 9. Least Database Privileges

All read/write APIs use `PreparedStatement`. Should the DB connection account receive permission to create/drop the whole schema to simplify operations?

**Hint:** No. SQL injection prevention does not stop every code bug or credential leak. Use an account with only required permissions and a separate migration account.

### Exercise 10. Targeted Testing

You send a test string containing quotes through an API and the query returns no error. Does that prove the API is free of injection?

**Hint:** Not enough. Verify returned row scope, tenant authorization, SQL structure, sort/`IN`/`LIKE`/native query branches, second-order cases, and other execution paths. Testing inputs matters, yet reviewing data flows and bindings matters more.

### Exercise 11. Transactions

Two `UPDATE` statements both bind placeholders safely against injection, yet the first commits while the second fails. What risk occurred?

**Hint:** Incorrect **transaction boundary/atomicity**, not SQL injection. Group business steps into one transaction and handle rollbacks properly.

### Exercise 12. Arbitrary Query Builders

The product team wants complex search filters. Should you accept a full SQL `WHERE` clause from the browser and "strip single quotes" before running it?

**Hint:** No. Design a structured filter contract with field/operator allowlists, depth/complexity caps, and map it into bound predicates; never accept free-form SQL from clients.

## 28. Project Checklist for Java Persistence

1. **Input sources:** mark every value arriving from HTTP, files, messages, caches, and databases that users can influence.
2. **Static queries:** `SELECT`/`UPDATE`/`DELETE`/`INSERT` use placeholders for all untrusted values.
3. **Typed binding:** `setLong`, `setString`, `setBigDecimal`, `setObject`/`setNull` with exact types—never splice formatted dates/money.
4. **Dynamic SQL:** all identifiers, `ORDER BY`, directions, and operators come from code-owned allowlists.
5. **`LIKE`:** bind terms and escape pattern wildcards if literal semantics are required.
6. **`IN`:** arrays/lists generate placeholders for a bounded count or use driver-supported array parameters.
7. **ORM:** inspect JPQL/HQL/native SQL and any extensions accepting raw fragments.
8. **Authorization:** tenant ID from auth context, resource-level authorization, least-privilege DB user.
9. **Transactions:** writes enforce atomicity, concurrency control, and idempotency independently of injection prevention.
10. **Resources:** cap page sizes, timeouts, condition counts, ID counts, and request rates.
11. **Logging:** never print credentials/tokens/sensitive payloads; use correlation IDs and appropriate error codes.
12. **Testing:** strings with quotes, SQL-like inputs, Unicode, `LIKE` wildcards, unknown sorts, empty/huge `IN` lists, cross-tenant, and second-order cases.
13. **Review:** search for string concatenation, `format`, and interpolation near SQL execution across all persistence libraries.
14. **Environment:** test with compatible real database/driver versions; never treat mock JDBC as proof of parser or type behavior.

## 29. Summary

**SQL injection occurs when an untrusted value enters a position the database interprets as command syntax.** The strongest defense for values is **query parameterization**: keep SQL structure controlled by code and pass values through **`PreparedStatement`/`JdbcTemplate`/JPA parameters**. For elements that **cannot be bound**—table names, column names, sort directions, or operators—use **allowlists** rather than arbitrary concatenation or custom character filters.

A secure persistence application requires coordinated layers: **validation, authorization/tenant isolation, transactions, constraints, concurrency control, idempotency, least DB privileges, and safe logging**. When every input flow, application query, batch job, and ORM path honors the boundary between **syntax and data**, Java systems can handle complex inputs without turning them into unintended commands.
