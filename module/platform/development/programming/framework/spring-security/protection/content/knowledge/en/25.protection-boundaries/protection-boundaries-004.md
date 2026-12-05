# SQL Injection and Parameterized Queries at the Data Layer

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security protects HTTP requests and browsers via authentication, authorization, CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. Yet once a request clears the security filters and enters a repository, **Spring Security does not automatically turn application-constructed SQL into safe queries**.

This lesson belongs to the **Protection Boundaries** chapter and focuses on **SQL injection (SQLi)** and separating **developer-controlled SQL syntax** from **user-supplied data values**. The core defense is **parameterized queries**, implemented via JDBC `PreparedStatement`, Spring `JdbcTemplate` / `NamedParameterJdbcTemplate`, Spring Data JPA/JPA `Query`, and R2DBC `DatabaseClient`. The lesson also covers parts that *cannot be bound as values*—such as table names, column names, and `ORDER BY` directions—as well as preventing cross-tenant data access even after SQLi is eliminated.

For example, a request:

```text
GET /invoices?tenantId=10&q=report&sort=NEWEST
Cookie: JSESSIONID=...
```

may be completely valid over HTTP, with a user holding `ROLE_ANALYST` and an active session. Yet if the repository concatenates `q` directly into SQL, the query itself can change meaning. Conversely, if the SQL is properly parameterized yet lacks a tenant/owner condition, the user can still read another customer's invoices. **SQLi prevention and business authorization are two independent requirements.**

Examples use Java 17+, Spring Boot 3.x, and Spring Security 6.x, showing both **Servlet/Spring MVC** and **Reactive/WebFlux** models. SQL examples use syntax compatible with PostgreSQL and many common RDBMSs; verify `LIKE`, `LIMIT`, data types, and driver behavior when switching dialects. This is a guide to writing and testing, **not for launching a live project or database**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain SQL injection as a **boundary violation between data and query syntax**, not merely "a user entering a single quote."
- Distinguish what Spring Security protects at the HTTP boundary from the responsibilities of controllers, services, ORMs, repositories, and databases.
- Use `PreparedStatement` / bind parameters so inputs remain **values**, even when containing quotes, whitespace, SQL keywords, or Unicode.
- Use `NamedParameterJdbcTemplate` with named parameters, check data types, and separate read and write queries.
- Explain why placeholders **cannot substitute for table/column names, keywords, or whole SQL clauses**; use allowlists for query variants.
- Write safe literal `LIKE` conditions, distinguishing SQLi prevention from escaping `%` and `_` wildcards.
- Control `IN` lists, empty lists, `NULL`, pagination, and dynamic SQL cases.
- Use Spring Data JPA `@Query`, `EntityManager.setParameter`, Criteria API, and R2DBC `DatabaseClient.bind` in their proper contexts.
- Scope data to owners/tenants at the query layer rather than trusting client-declared tenant identities.
- Write repository tests proving injection immunity and HTTP tests confirming authentication, authorization, and CSRF still work.
- Apply least-privilege database credentials, error handling, and log redaction as defense-in-depth layers.

## 2. Where Does SQL Injection Cross a Boundary?

SQL has its own syntax: `SELECT`, `WHERE`, the `OR` operator, literals, and comments. If a program builds SQL by **concatenating untrusted input into the command string**, the database may parse part of that input as SQL syntax rather than data.

### 2.1. Request Flow and Two Distinct Security Decisions

```mermaid
flowchart TD
    A["Browser / HTTP client"] --> B["Spring Security filter chain"]
    B --> C{"Valid CSRF/authn/URL role?"}
    C -- "No" --> X["401/403/redirect, business logic does not run"]
    C -- "Yes" --> D["Controller receives q, tenantId, sort"]
    D --> E["Service validates + determines data scope"]
    E --> F["Repository builds static SQL + binds values"]
    F --> G["Database parses statement and executes"]
    G --> H["Returns only records in permitted tenant"]
    E -. "Never concatenate input into SQL syntax" .-> F
```

Spring Security knows who the user is and which routes are accessible. Yet it **does not inspect SQL statements sent by a JDBC driver to the database**. Preventing SQLi requires parameterization and constrained dynamic SQL at the data layer; preventing IDOR/BOLA requires scoping records to the authorized actor/tenant in the service/repository.

### 2.2. Three Scenarios to Distinguish

| Request | HTTP Security | SQL Statement | Required Guarantee |
| --- | --- | --- | --- |
| Unauthenticated user calls auth-required route | Rejected before controller | Does not run | No unintended business DB access. |
| Authorized user searches with SQL-like text | Permitted by policy | **Bound as data** | Does not alter query structure. |
| User with `ANALYST` role queries another tenant's invoices | Role check may pass | Query enforces **tenant/owner constraint** | No unauthorized records leaked even though SQLi is prevented. |

**Key point:** An SQL query free of SQL injection can still cause **broken access control** if `WHERE tenant_id = :tenantId` uses a client-chosen value without verifying access. Conversely, a query with an owner filter that unsafely concatenates `q` can still have its logic altered by input.

## 3. Comparing Concatenated SQL vs. Parameterized SQL

### 3.1. Anti-Pattern: Mixing Data into Syntax

Consider an invoice title search feature:

```java
// DO NOT USE: illustrates an injection vulnerability.
String sql =
        "SELECT id, title FROM invoices " +
        "WHERE tenant_id = " + tenantId +
        " AND title LIKE '%" + searchText + "%'";

jdbcTemplate.query(sql, rowMapper);
```

Client-supplied `tenantId` and `searchText` become **part of the SQL command**. If `searchText` contains quotes, operators, or syntax-control characters, the query can fail or execute unintended logic.

**Never "fix" this by stripping single quotes, blocklisting `OR`/`UNION`/`DROP`, or filtering `;`.** Those approaches miss edge cases, vary across database dialects, and corrupt legitimate text input.

### 3.2. Right Approach: Fixed SQL Structure, Values via Parameters

```java
String sql = """
    SELECT id, title
    FROM invoices
    WHERE tenant_id = ?
      AND title = ?
    """;

jdbcTemplate.query(
        sql,
        (rs, index) -> new InvoiceSummary(
                rs.getLong("id"), rs.getString("title")),
        tenantId,
        searchText
);
```

`?` is a parameter marker. Drivers bind values separately from query syntax so input cannot become a new `WHERE` clause. This query checks **exact title matches**. When substring search is needed, build a **bound pattern value** and escape wildcards per business semantics (Section 8).

### 3.3. What Prepared Statements Protect

With a fixed SQL command structure:

- The SQL parser receives operators, keywords, and identifiers defined by the program.
- Parameter markers represent **values**, never arbitrary SQL code.
- Input such as `' OR '1'='1` stays a plain comparison string rather than turning into an `OR` clause in `WHERE`.
- Data types can be specified explicitly (`setLong`, `setString`, `setBigDecimal`, `bindNull`, etc.).
- The DB still enforces only the **authorization/data scope** included in the query; a prepared statement does not add `tenant_id` on its own.

Depending on the DB and driver, the library may prepare the statement on the server or emulate binding at the protocol/driver layer, yet the **programming contract** stays the same: separate query structure from parameter values. Never assume a driver always uses server-side prepared statements for every query and version.

### 3.4. A String with Placeholders Is Not Automatically Safe

Still **wrong**:

```java
String sql =
        "SELECT * FROM invoices WHERE title = '" +
        searchText +
        "' AND tenant_id = ?";

jdbcTemplate.query(sql, rowMapper, tenantId);
```

There is a placeholder for `tenantId`, yet `searchText` is still concatenated into syntax. Bind **every untrusted bindable value**, not just some of them.

Likewise, **calling `Connection.prepareStatement(sql)` after concatenating input into `sql` does not remove the bug**. Building the SQL string beforehand already let data cross the syntax boundary.

## 4. Plain JDBC: `PreparedStatement` and Data Typing

In JDBC, `PreparedStatement` is the foundational tool. Illustrative example checking whether an invoice exists for a tenant:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class RawJdbcInvoiceDao {
    private final DataSource dataSource;

    public RawJdbcInvoiceDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean existsInTenant(long invoiceId, long tenantId)
            throws Exception {
        String sql = """
                SELECT 1
                FROM invoices
                WHERE id = ? AND tenant_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, invoiceId);
            statement.setLong(2, tenantId);

            try (ResultSet rows = statement.executeQuery()) {
                return rows.next();
            }
        }
    }
}
```

Key points:

- `setLong(1, invoiceId)` binds position **one**; JDBC indices are 1-based.
- `setLong(2, tenantId)` binds position two rather than concatenating into `WHERE`.
- `try-with-resources` closes statement, result set, and connection; real Spring apps usually prefer `JdbcTemplate` to avoid manual connection management and integrate cleanly with transactions.
- `throws Exception` only shortens the example; production code should classify DB errors and never return SQL stack traces to HTTP clients.
- The tenant argument here must come from service-level verification or actor scoping; letting the client pick arbitrary tenants still leaves an authorization flaw.

### 4.1. Typing and NULL

Never convert null into the literal string `"NULL"` or concatenate `IS NULL` from input. In JDBC:

```java
import java.sql.Types;

// If parameter 3 is a nullable VARCHAR value:
if (note == null) {
    statement.setNull(3, Types.VARCHAR);
} else {
    statement.setString(3, note);
}
```

In SQL, `column = NULL` does not have the same semantics as `column IS NULL`. When filtering for null vs. non-null, **choose among fixed query templates** per business rule while continuing to bind values. Never let users inject `IS NULL` or `OR...` clauses into query text.

### 4.2. Batch Statements and Updates Must Also Bind

Prepared statements do not protect only `SELECT`:

```java
String sql = """
    UPDATE invoices
    SET title = ?
    WHERE id = ? AND tenant_id = ?
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, newTitle);
    ps.setLong(2, invoiceId);
    ps.setLong(3, tenantId);

    int updated = ps.executeUpdate();
    // Verify updated == 1, ownership, and concurrency policy.
}
```

For batch inserts/updates, bind **each row and each parameter**. Never merge multiple `INSERT` statements containing raw values into one long SQL string for performance.

## 5. Data Model for the Spring JDBC Example

To clarify the difference between **SQLi prevention** and **cross-tenant isolation**, consider an invoice system with two tables (illustrative DDL compatible with common RDBMSs; adjust identity/sequences/indexes/precision for production):

```sql
CREATE TABLE tenant_memberships (
    tenant_id BIGINT NOT NULL,
    username VARCHAR(120) NOT NULL,
    PRIMARY KEY (tenant_id, username)
);

CREATE TABLE invoices (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    total DECIMAL(12, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX idx_invoices_tenant_created
    ON invoices (tenant_id, created_at);
```

Business rules:

- Authenticated users with `ROLE_ANALYST` may search invoices.
- Users may view only invoices belonging to tenants where a **`tenant_memberships` record** proves membership.
- Clients may pass `tenantId` as a UI selection, yet **a client-sent `tenantId` is never proof of authorization**.
- `q` is a search keyword for `title`, capped at 100 characters.
- `sort` may only be `NEWEST` or `AMOUNT_ASC`.
- `limit` must be between 1 and 100 to avoid unbounded queries and responses.
- Search is a read-only HTTP **GET** with no side effects; default CSRF does not require a token on GET, yet SQL must still be parameterized and authorized.

Production systems may use immutable actor IDs instead of usernames; usernames keep this example readable. Membership must come from server-controlled data, never from a query parameter like `member=true`.

### 5.1. Separation of Responsibilities

| Component | Responsibility |
| --- | --- |
| Spring Security | Verifies principal and role for endpoint access; enforces session/headers/CSRF policy. |
| Controller | Parses typed parameters from URLs; never builds SQL strings. |
| Service | Validates lengths, limits, and business rules; calls repository. |
| Repository | Uses **bind parameters**, allowlisted SQL fragments, and membership-scoped queries. |
| Database | Parses/executes queries, enforces constraints, indexes, and DB account permissions. |
| Infrastructure | TLS/ingress limits, secret management, monitoring, query budgets, and log redaction. |

**No single layer replaces all the others.**


## 6. Spring JDBC: Complete Parameterized Search Example

Use Spring JDBC's `NamedParameterJdbcTemplate` to write auditable SQL with named parameters. The repository below still supports changing **sort order**, selecting strictly among **fixed SQL fragments in source code**.

Servlet example dependencies:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-jdbc'

runtimeOnly 'org.postgresql:postgresql'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
testRuntimeOnly 'com.h2database:h2'
```

PostgreSQL and H2 here represent **separate choices for different environments**. Do not configure both JDBC URLs simultaneously as one shared database; production needs real migrations, connection pooling, credentials, and transaction setup.

### 6.1. Data Types and Fixed Sort Options

```java
import java.math.BigDecimal;
import java.time.LocalDateTime;

public record InvoiceRow(
        long id,
        String title,
        BigDecimal total,
        LocalDateTime createdAt) {
}

public enum InvoiceSort {
    NEWEST,
    AMOUNT_ASC
}
```

`InvoiceSort` is an enum, not a client-supplied SQL snippet. In Spring MVC, a `sort` value outside the enum yields **400 Bad Request** during parameter binding.

### 6.2. Repository: Scope by Membership and Bind Every Value

```java
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class InvoiceSearchRepository {

    private final NamedParameterJdbcTemplate jdbc;

    public InvoiceSearchRepository(
            NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<InvoiceRow> search(
            long tenantId, String actor,
            String q, InvoiceSort sort, int limit) {

        // Select only from developer-defined SQL fragments.
        String orderBy = switch (sort) {
            case NEWEST ->
                    "i.created_at DESC, i.id DESC";
            case AMOUNT_ASC ->
                    "i.total ASC, i.id ASC";
        };

        String sql = """
                SELECT i.id, i.title, i.total, i.created_at
                FROM invoices i
                WHERE i.tenant_id = :tenantId
                  AND EXISTS (
                      SELECT 1
                      FROM tenant_memberships m
                      WHERE m.tenant_id = i.tenant_id
                        AND m.username = :actor
                  )
                  AND LOWER(i.title)
                      LIKE LOWER(:pattern) ESCAPE '!'
                ORDER BY
                """ + orderBy + "\nLIMIT :maxRows";

        MapSqlParameterSource parameters =
                new MapSqlParameterSource()
                        .addValue("tenantId", tenantId)
                        .addValue("actor", actor)
                        .addValue("pattern", containsLiteral(q))
                        .addValue("maxRows", limit);

        return jdbc.query(sql, parameters, (rs, index) ->
                new InvoiceRow(
                        rs.getLong("id"),
                        rs.getString("title"),
                        rs.getBigDecimal("total"),
                        rs.getTimestamp("created_at")
                                .toLocalDateTime()
                ));
    }

    private static String containsLiteral(String raw) {
        // Choose ! as the LIKE ESCAPE character.
        String escaped = raw
                .replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
        return "%" + escaped + "%";
    }
}
```

Boundary analysis:

- `:tenantId`, `:actor`, `:pattern`, and `:maxRows` are all **bound values**.
- The `EXISTS` clause ensures the actor holds membership in that tenant. Passing `tenantId=202` in the URL does not make the user a member of tenant 202.
- `ORDER BY` cannot take `:sortColumn` as an SQL identifier, so code concatenates only the **switch-selected static fragment**.
- `containsLiteral(...)` handles `LIKE` semantics so `%` and `_` typed by the user are treated as **literal characters**, not wildcards expanding search scope.
- `LIMIT :maxRows` is a bound integer validated by the service; whether `LIMIT` supports bind parameters depends on the SQL dialect/driver, so verify your target dialect.
- Trailing `i.id` keeps ordering deterministic when invoices share timestamps or totals.

**Never take `actor` from a `username` query parameter or self-declared header.** The controller must take it from the Spring Security-authenticated principal; in production you may use an immutable user ID rather than username.

### 6.3. Service: Enforce Bounds Required by the Repository

```java
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class InvoiceSearchService {

    private final InvoiceSearchRepository repository;

    public InvoiceSearchService(
            InvoiceSearchRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<InvoiceRow> search(
            long tenantId, String actor,
            String rawQuery, InvoiceSort sort, int limit) {

        if (tenantId <= 0 || actor == null || actor.isBlank()
                || rawQuery == null || rawQuery.length() > 100
                || sort == null || limit < 1 || limit > 100) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid filter");
        }

        return repository.search(
                tenantId, actor, rawQuery.strip(), sort, limit);
    }
}
```

Validating lengths, sort choices, and row limits provides **additional safeguards**; they **do not replace bind parameters**. Strings containing SQL punctuation can still be valid search terms; they just must be handled as text, not syntax.

`@Transactional(readOnly = true)` declares transaction intent and may allow optimizations depending on the transaction manager/DB, yet **does not guarantee the DB user has only `SELECT` privileges** or replace SQLi prevention.

### 6.4. Spring Security Protects the Route, Controller Never Concatenates SQL

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class InvoiceHttpSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET, "/invoices")
                            .hasRole("ANALYST")
                        .anyRequest().denyAll())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

```java
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InvoiceController {

    private final InvoiceSearchService service;

    public InvoiceController(InvoiceSearchService service) {
        this.service = service;
    }

    @GetMapping(value = "/invoices",
            produces = MediaType.APPLICATION_JSON_VALUE)
    List<InvoiceRow> search(
            @RequestParam long tenantId,
            @RequestParam(defaultValue = "") String q,
            @RequestParam(defaultValue = "NEWEST")
                    InvoiceSort sort,
            @RequestParam(defaultValue = "25") int limit,
            Authentication authentication) {

        return service.search(
                tenantId,
                authentication.getName(),
                q, sort, limit);
    }
}
```

`GET /invoices` only queries data without writing. Spring Security does not require a CSRF token on GET by default; **that certainly does not mean query parameters may be concatenated into SQL**. Route authentication/roles and repository bind parameters + tenant membership are two independent layers.

**Integration check:** `anyRequest().denyAll()` intentionally blocks other routes in this sample; health endpoints, static assets, and custom login pages need explicit rules rather than blindly copying the demo chain.

### 6.5. A Safe Query Still Needs Performance and Data Minimization

Even a parameterized query can perform poorly if:

- `LIKE '%text%'` cannot use standard B-tree indexes in many databases.
- Pagination or cursors are missing.
- Input patterns scan millions of rows.
- Searches/joins lack appropriate indexes.
- Responses return excessive columns or unnecessary fields.

Enforce query budgets, proper indexes, dedicated search services when needed, and column projection. Never equate "we used `PreparedStatement`" with immunity to **DoS or over-exposure**.

## 7. Dynamic SQL: Placeholders Cannot Replace Identifiers or Keywords

A common mistake is trying to bind something that is **syntax**, not a **value**:

```java
// Does not work as expected: a placeholder represents a value,
// not an SQL column name.
String sql = "SELECT * FROM invoices ORDER BY ?";
jdbcTemplate.query(sql, rowMapper, userSortColumn);
```

Depending on the database, `ORDER BY ?` is either rejected or treated as a **constant value**, failing to sort by the user-selected column. Never fix this by concatenating `userSortColumn` directly into SQL.

### 7.1. Allowlist Column Names and Sort Directions

For example, the user selects `sort=TOTAL` and `direction=DESC`:

```java
public enum SortField {
    CREATED_AT,
    TOTAL
}

public enum SortDirection {
    ASC,
    DESC
}

static String trustedOrderBy(
        SortField field, SortDirection direction) {

    String column = switch (field) {
        case CREATED_AT -> "i.created_at";
        case TOTAL -> "i.total";
    };

    String dir = switch (direction) {
        case ASC -> "ASC";
        case DESC -> "DESC";
    };

    return column + " " + dir + ", i.id ASC";
}
```

This is **controlled SQL concatenation**: every string that can ever appear is a static constant defined in source code. The controller maps request strings to enums, rejecting invalid values before reaching SQL.

**Never do this:**

```java
// DO NOT USE:
String sql = "SELECT ... ORDER BY " + request.getParameter("sort");
```

Nor should you use a naive regex like "allow only alphanumeric/underscore" and assume every valid column name is safe to expose: a real column name could still be sensitive or inappropriate for sorting.

### 7.2. Table Names, Schemas, JSON Keys, and SQL Clauses

Parameter markers cannot represent:

- Table names and schema names.
- Column names or `SELECT` projections.
- SQL keywords like `ASC`/`DESC`.
- Function names, operators, or full `WHERE` / `JOIN` expressions.
- `LIMIT :value` if a specific database/dialect does not support binding in that clause.

When query structure truly must vary, use an **allowlist** mapping business choices to a small set of developer-authored **query templates**, or use a query builder / Criteria API safely.

Multiple tables per tenant is **not the default recommendation**; if an application uses schema-per-tenant, identifier construction needs strict quoting/validation and isolated DB privileges. Never concatenate an HTTP `tenantId` into a schema name like `"tenant_" + tenantId` and mistake it for authorization.

### 7.3. SQL Templates and Query Builders Can Still Be Unsafe

A query-building library does not guarantee safety if you pass it a **raw SQL fragment** from user input. APIs accepting literal/raw strings, custom expressions, or native queries require dedicated review.

Distinguish clearly:

- **Bound value:** `where(title.eq(userText))` or `setParameter("title", userText)` via the builder's binding API.
- **Raw expression:** `where("title = '" + userText + "'")` if the library accepts raw SQL text.

The library name does not override the data-vs-syntax boundary.

## 8. LIKE, IN, NULL, and Pagination: Proper Binding Does Not Guarantee Correct Semantics

### 8.1. `LIKE` Injection Prevention vs. Wildcard Escaping

In SQL:

```sql
WHERE title LIKE :pattern ESCAPE '!'
```

Binding `pattern` via a prepared statement **prevents it from becoming SQL syntax**. However, `%` and `_` act as **wildcards** in `LIKE`. If a user searches literally for `50%`, binding `"%50%%"` matches far more than literal substring matches.

That is why `containsLiteral` in Section 6 transforms:

| User Input | Escaped for `LIKE ... ESCAPE '!'` | Bound Pattern |
| --- | --- | --- |
| `hello` | `hello` | `%hello%` |
| `50%` | `50!%` | `%50!%%` |
| `a_b` | `a!_b` | `%a!_b%` |
| `hello!` | `hello!!` | `%hello!!%` |

Here, `!` is a program-chosen escape character, not user-supplied. `ESCAPE '!'` is supported by many DBs, though dialect and collation rules must be verified; case-insensitive matching via `LOWER` also has locale and index implications.

**If the UI intentionally gives users wildcard search**, design an explicit search grammar and cost limits rather than exposing `LIKE` wildcards accidentally.

### 8.2. `IN` Lists with `NamedParameterJdbcTemplate`

Spring's `NamedParameterJdbcTemplate` expands collection parameters for `IN` where supported:

```java
import java.util.List;
import java.util.Map;

public List<Long> findExistingIds(
        long tenantId, List<Long> ids) {

    if (ids == null || ids.isEmpty()) {
        return List.of(); // Avoid non-portable SQL IN ().
    }
    if (ids.size() > 100) {
        throw new IllegalArgumentException("Too many IDs");
    }

    String sql = """
            SELECT id
            FROM invoices
            WHERE tenant_id = :tenantId
              AND id IN (:ids)
            """;

    return jdbc.queryForList(
            sql,
            Map.of("tenantId", tenantId, "ids", ids),
            Long.class);
}
```

This method sits in a repository with a `jdbc` field. It illustrates value binding and empty-list handling, **without membership checks yet**. In multi-tenant apps, add actor/membership scoping as in Section 6 rather than treating a caller-supplied `tenantId` as authorization.

For large lists, use batching, chunking, or temporary tables per driver/database limits and cost controls. Never concatenate `ids.join(",")` into raw SQL syntax.

### 8.3. NULL and Dynamic Operators

An optional filter query can be built from a few **fixed clauses** driven by booleans/enums while still binding values. For example, optional date filtering:

```java
String sql = """
        SELECT id, title FROM invoices
        WHERE tenant_id = :tenantId
        """;

if (fromDate != null) {
    sql += " AND created_at >= :fromDate";
    params.addValue("fromDate", fromDate);
}
```

The concatenation here adds only **developer-written SQL strings**, never placing `fromDate` into syntax. A query builder or Criteria API scales better when many optional predicates exist and avoids fragile string assembly.

### 8.4. Pagination and Stable Ordering

`LIMIT`/`OFFSET` or cursor pagination must enforce validated bounds. Huge `OFFSET` values can still create expensive queries even when bound properly. For rapidly changing datasets, keyset pagination improves performance and consistency, though cursors must still be scoped to the tenant/actor and signed or context-bound when needed.

SQLi prevention does not replace **rate limiting, query timeouts, and row-count caps**.


## 9. Spring Data JPA and Hibernate: ORMs Are Not Immune to SQL Injection

JPA/Hibernate translates JPQL, Criteria API, and derived queries into SQL, yet **application code can still build unsafe dynamic queries** if it concatenates input into JPQL/native SQL or uses raw-expression APIs.

### 9.1. `@Query` with Named Parameters

Suppose `InvoiceEntity` is a JPA entity with `tenantId` and `title`. Repository:

```java
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface InvoiceJpaRepository
        extends JpaRepository<InvoiceEntity, Long> {

    @Query("""
            SELECT i
            FROM InvoiceEntity i
            WHERE i.tenantId = :tenantId
              AND i.title = :title
            """)
    List<InvoiceEntity> findExactTitle(
            @Param("tenantId") long tenantId,
            @Param("title") String title);
}
```

`:title` is a **value parameter**, not turned into JPQL syntax. However, this query only filters by `tenantId` and **does not yet check that the actor belongs to the tenant**. The service must verify membership from trusted data, or the query must incorporate that relationship per your domain model.

Derived query methods like `findByTenantIdAndTitle` are likewise translated by Spring Data/JPA into parameterized queries, yet the method name **does not add owner authorization** if business scoping is missing.

### 9.2. `EntityManager` and `setParameter`

```java
import jakarta.persistence.EntityManager;
import java.util.List;

public class InvoiceEntitySearch {

    private final EntityManager em;

    public InvoiceEntitySearch(EntityManager em) {
        this.em = em;
    }

    public List<InvoiceEntity> exact(
            long tenantId, String userTitle) {

        return em.createQuery("""
                SELECT i
                FROM InvoiceEntity i
                WHERE i.tenantId = :tenantId
                  AND i.title = :title
                """, InvoiceEntity.class)
                .setParameter("tenantId", tenantId)
                .setParameter("title", userTitle)
                .getResultList();
    }
}
```

Never do this:

```java
// DO NOT USE: concatenating input directly into JPQL.
String jpql = "SELECT i FROM InvoiceEntity i "
        + "WHERE i.title = '" + userTitle + "'";

em.createQuery(jpql, InvoiceEntity.class).getResultList();
```

JPQL differs from SQL in syntax, yet remains a **query language with syntax**. The same separation of structure and data applies.

### 9.3. Criteria API: Safe for Values When Used Properly

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;
import java.util.List;

public class InvoiceCriteriaSearch {

    private final EntityManager em;

    public InvoiceCriteriaSearch(EntityManager em) {
        this.em = em;
    }

    public List<InvoiceEntity> find(
            long tenantId, String title) {

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<InvoiceEntity> query =
                cb.createQuery(InvoiceEntity.class);
        Root<InvoiceEntity> invoice =
                query.from(InvoiceEntity.class);

        query.select(invoice).where(
                cb.equal(invoice.get("tenantId"), tenantId),
                cb.equal(invoice.get("title"), title));

        return em.createQuery(query).getResultList();
    }
}
```

`invoice.get("tenantId")` and `invoice.get("title")` are **hardcoded property names written by the developer**. If an API allows user-selected fields or sorting, map an enum/allowlist to those properties. Never accept arbitrary client property names assuming every entity field is safe to query or sort by.

### 9.4. Derived Methods, Pageable, and Sort

Spring Data `Pageable` helps limit result counts, yet:

- You must still cap `pageSize`, page index, or cursor to prevent oversized queries.
- Allow only **publicly approved sort fields** in the API; never let users reference sensitive fields or SQL expressions.
- Be especially careful with APIs intentionally permitting raw/unsafe expressions, such as certain uses of `JpaSort.unsafe(...)`: never pass HTTP input into them.
- In multi-tenant queries, actor/tenant scoping belongs in the repository/service, not inside `PageRequest`.

Example building a `Sort` from an allowlisted choice:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Sort safeSort = switch (sortOption) {
    case NEWEST ->
            Sort.by("createdAt").descending();
    case AMOUNT_ASC ->
            Sort.by("total").ascending();
};

var pageRequest = PageRequest.of(
        Math.max(0, pageIndex),
        Math.min(requestedSize, 100),
        safeSort);
```

This assumes `sortOption` is a validated enum, `requestedSize` is guaranteed **greater than 0** before constructing `PageRequest`, and `pageIndex` is bounded appropriately. It illustrates sort mapping, not full pagination validation.

### 9.5. Native Queries in ORMs Are Not Automatically Safer Than JDBC

JPA supports native SQL:

```java
em.createNativeQuery("""
        SELECT id, title
        FROM invoices
        WHERE tenant_id = :tenantId
          AND title = :title
        """)
        .setParameter("tenantId", tenantId)
        .setParameter("title", userTitle)
        .getResultList();
```

This is safe for **bound values**. Yet `createNativeQuery("... " + userInput)` still introduces SQLi. With native queries, `LIMIT`, `ILIKE`, JSON operators, array parameters, and escaping depend on dialect/driver, requiring integration tests against the real or compatible database.

### 9.6. SpEL, Query Fragments, and Dynamic Projections

Spring Data includes expression and advanced dynamic query features. Never let HTTP input control **entire query expression fragments**. Passing parameters through framework binding APIs is fundamentally different from evaluating a string and splicing it into JPQL.

Review carefully:

- Anywhere SQL/JPQL is built with string concatenation or interpolation.
- Methods using native queries with dynamic clauses.
- APIs allowing literal/raw expressions.
- Code building `ORDER BY`, `GROUP BY`, projections, or table names.
- Query generators backed by custom JSON filter DSLs.

Never rely on class names like `Repository`, `EntityManager`, or `QueryDSL` to assume code is safe if user data can still reach SQL syntax.

## 10. Stored Procedures, Database Functions, and Server-Side Dynamic SQL

Calling a stored procedure with bind parameters **does not guarantee the procedure is safe internally**. Inside the database, a procedure can still construct dynamic SQL by concatenating input values.

Illustrative anti-pattern pseudocode:

```sql
-- Illustrates an UNSAFE pattern:
-- procedure receives a filter string and concatenates it into query text.
-- dynamic_sql := 'SELECT ... WHERE title = ''' || user_title || '''';
-- EXECUTE dynamic_sql;
```

Even if Java invokes the procedure via `CallableStatement` and binds `user_title`, if the procedure splices that value into internal SQL text, the data/syntax boundary is still broken.

Fixes:

- Prefer static SQL inside procedures, and use bind variables for any dynamic statements.
- For unavoidably dynamic identifiers, use an allowlist and dialect-appropriate identifier quoting.
- Avoid overly broad execution privileges on procedures; audit owner/schema/role settings.
- Audit database code too: triggers, functions, migration scripts, and legacy procedures, not just Java code.

**Stored procedures are not an automatic SQLi shield**, nor do they replace least-privilege database accounts.

## 11. Spring WebFlux/R2DBC: Same Binding Rules

A Reactive app using Spring WebFlux accesses relational databases via **R2DBC** instead of JDBC. The API differs, yet the invariant stays identical: **fixed SQL structure, bound values; never build SQL from arbitrary input**.

### 11.1. Dependencies for a Separate WebFlux App

```groovy
implementation 'org.springframework.boot:spring-boot-starter-webflux'
implementation 'org.springframework.boot:spring-boot-starter-security'
implementation 'org.springframework.boot:spring-boot-starter-data-r2dbc'

runtimeOnly 'org.postgresql:r2dbc-postgresql'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

This is a **separate WebFlux/R2DBC application**; do not run the synchronous Servlet `DataSource`/`JdbcTemplate` example on the Reactor event loop and assume non-blocking DB I/O.

### 11.2. Reactive Repository with `DatabaseClient.sql(...).bind(...)`

```java
import java.math.BigDecimal;
import java.time.LocalDateTime;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.stereotype.Repository;
import reactor.core.publisher.Flux;

@Repository
public class ReactiveInvoiceRepository {

    private final DatabaseClient databaseClient;

    public ReactiveInvoiceRepository(
            DatabaseClient databaseClient) {
        this.databaseClient = databaseClient;
    }

    public Flux<InvoiceRow> findForActor(
            long tenantId, String actor, String q, int limit) {

        String pattern = "%" + q
                .replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_") + "%";

        return databaseClient.sql("""
                SELECT i.id, i.title, i.total, i.created_at
                FROM invoices i
                WHERE i.tenant_id = :tenantId
                  AND EXISTS (
                      SELECT 1
                      FROM tenant_memberships m
                      WHERE m.tenant_id = i.tenant_id
                        AND m.username = :actor
                  )
                  AND LOWER(i.title)
                      LIKE LOWER(:pattern) ESCAPE '!'
                ORDER BY i.created_at DESC, i.id DESC
                LIMIT :maxRows
                """)
                .bind("tenantId", tenantId)
                .bind("actor", actor)
                .bind("pattern", pattern)
                .bind("maxRows", limit)
                .map((row, metadata) -> new InvoiceRow(
                        row.get("id", Long.class),
                        row.get("title", String.class),
                        row.get("total", BigDecimal.class),
                        row.get("created_at", LocalDateTime.class)
                ))
                .all();
    }
}
```

`.bind(...)` passes values via the database binding API. `DatabaseClient` supports named parameters through Spring R2DBC under default configuration, while underlying drivers may translate to native markers (`$1`, `?`, etc.). Verify driver behavior for specialized SQL.

`row.get(...)` can return nulls or driver-specific types; demo columns are `NOT NULL`, yet production mappers must be tested against the real database. Most R2DBC drivers map `BIGINT` to `Long`, though you should verify rather than assume across drivers.

### 11.3. Binding vs. Concatenated SQL in Reactive

Safe with bound value:

```java
databaseClient.sql("""
        SELECT id FROM invoices
        WHERE title = :title
        """)
        .bind("title", userTitle);
```

Unsafe if input is concatenated into the query string:

```java
// DO NOT USE.
databaseClient.sql(
        "SELECT id FROM invoices WHERE title = '" +
        userTitle + "'");
```

Switching from JDBC to R2DBC **does not automatically fix SQL injection**. Only proper query construction preserves the data/syntax boundary.

### 11.4. Reactive HTTP Security Does Not Replace Repository Policy

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveInvoiceHttpSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.GET,
                                "/reactive/invoices")
                            .hasRole("ANALYST")
                        .anyExchange().denyAll())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

Controller consumes Reactive `Principal` and runs service-level validation:

```java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.security.Principal;

@RestController
public class ReactiveInvoiceController {

    private final ReactiveInvoiceRepository repository;

    public ReactiveInvoiceController(
            ReactiveInvoiceRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/reactive/invoices")
    Flux<InvoiceRow> search(
            @RequestParam long tenantId,
            @RequestParam(defaultValue = "") String q,
            @RequestParam(defaultValue = "25") int limit,
            Mono<Principal> principal) {

        if (tenantId <= 0 || q.length() > 100
                || limit < 1 || limit > 100) {
            return Flux.error(new IllegalArgumentException(
                    "Invalid filter"));
        }

        return principal.flatMapMany(actor ->
                repository.findForActor(
                        tenantId, actor.getName(), q.strip(), limit));
    }
}
```

This Reactive example focuses on binding and principal handling; production code should map validation errors to **HTTP 400** via `ResponseStatusException` or an exception handler rather than letting `IllegalArgumentException` default to 500.

`Mono<Principal>` is resolved inside the pipeline without calling `block()`. Data access uses non-blocking R2DBC; production systems should also configure query timeouts, backpressure, and pool/concurrency limits.

### 11.5. NULL in R2DBC

To bind `NULL`, the API provides typed `bindNull`:

```java
var spec = databaseClient.sql("""
        UPDATE invoices SET note = :note
        WHERE id = :id
        """).bind("id", invoiceId);

if (note == null) {
    spec = spec.bindNull("note", String.class);
} else {
    spec = spec.bind("note", note);
}
```

This illustrates binding a nullable column (the initial `invoices` table did not define `note`). To run it, add the column and **include tenant/actor conditions** before executing the update. The snippet prevents nulls from being concatenated as SQL literals, yet is not a complete authorized write operation.

## 12. Comparing Servlet JDBC and Reactive R2DBC

| Concern | JDBC / Spring MVC | R2DBC / WebFlux |
| --- | --- | --- |
| Binding values | `PreparedStatement.setXxx`, `JdbcTemplate`, `NamedParameterJdbcTemplate` | `DatabaseClient.bind` / `bindNull`, R2DBC `Statement.bind` |
| Query execution | Synchronous, runs JDBC on request/worker thread | Returns Publisher; executes inside reactive pipeline |
| SQLi risk | Concatenating input into query/JPQL/native SQL | Concatenating input into `DatabaseClient.sql(...)` |
| Dynamic `ORDER BY` | Enum + trusted fragments | Same: enum + trusted fragments |
| Tenant/owner | Join/`EXISTS` or service/repository policy | Same, using reactive queries/authorization |
| HTTP security | `HttpSecurity` / `SecurityFilterChain` | `ServerHttpSecurity` / `SecurityWebFilterChain` |
| CSRF | `CsrfFilter` (Servlet) | `CsrfWebFilter` (Reactive) |
| DB transactions | `@Transactional` + JDBC/JPA manager | Reactive transaction manager; never mix sync manager into reactive flows |
| Tests | Repository integration, MockMvc | R2DBC integration, WebTestClient |

**Identical invariant:** **Input must never construct SQL syntax**, and queries must scope data to the principal/tenant/owner allowed by business policy.


## 13. Protecting Write Operations: Parameterization + Authorization + Transactions

Another critical mistake is getting read queries right while **UPDATE/DELETE** takes an ID straight from HTTP without scoping:

```java
// SQLi does not happen here because id is bound,
// yet IDOR/BOLA still occurs without owner/tenant checks.
jdbc.update(
        "DELETE FROM invoices WHERE id = :id",
        Map.of("id", invoiceId));
```

This query is parameterized **properly against SQLi**, yet a user can change `invoiceId` to affect someone else's record.

### 13.1. Scope Inside the Same UPDATE Statement

Using `tenant_memberships` from Section 5, an example title update:

```java
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class InvoiceWriteRepository {

    private final NamedParameterJdbcTemplate jdbc;

    public InvoiceWriteRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public int renameForActor(
            long id, long tenantId,
            String actor, String newTitle) {

        String sql = """
                UPDATE invoices
                SET title = :title
                WHERE id = :id
                  AND tenant_id = :tenantId
                  AND EXISTS (
                      SELECT 1 FROM tenant_memberships m
                      WHERE m.tenant_id = :tenantId
                        AND m.username = :actor
                  )
                """;

        return jdbc.update(sql, Map.of(
                "id", id,
                "tenantId", tenantId,
                "actor", actor,
                "title", newTitle));
    }
}
```

**Two distinct guarantees:**

- `:title` is bound so input cannot escape into SQL syntax.
- `WHERE id = :id AND tenant_id = :tenantId AND EXISTS (...)` restricts updated rows to memberships of the **authenticated actor**, never trusting URL inputs blindly.

The controller must take `actor` from the principal, and the service must validate the title, limit its length, inspect `updated`, and handle auditing/transactions. `updated == 0` may mean nonexistent ID or missing permission—return 404 per contract to avoid leaking record existence, and never treat `0 rows affected` as success.

### 13.2. Transactions and Optimistic Locking

When concurrent requests update the same record, splitting "SELECT owner → check → UPDATE" into disconnected steps introduces **race conditions**. In many systems, putting owner/tenant/version into the **UPDATE predicate** and checking affected rows is simpler and more consistent.

With a `version` column:

```sql
UPDATE invoices
SET title = :title,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND version = :expectedVersion;
```

This optimistic-locking pattern **still needs membership checks**: add actor/tenant authorization as in Section 13.1. Title, ID, and expected version are all bound. If the update affects 0 rows, return the contract-defined response (e.g., 404 for not found/unauthorized, 409 for version conflict).

SQL injection prevention does not replace transactions, optimistic locking, or idempotency.

### 13.3. HTTP CSRF on POST/PATCH/DELETE Must Still Run

For browser cookie-session apps, renaming should use POST/PATCH/PUT per API contract, carrying a valid CSRF token when policy requires. Spring MVC example:

```java
@PostMapping("/invoices/{id}/rename")
ResponseEntity<Void> rename(@PathVariable long id,
                            @RequestParam long tenantId,
                            @RequestParam String title,
                            Authentication authentication) {
    service.renameOwned(
            id, tenantId,
            authentication.getName(), title);
    return ResponseEntity.noContent().build();
}
```

This is an **additional controller snippet**: running it requires `service.renameOwned` with validation/transactions and adding POST route authorization rules; it is not part of the search-only `InvoiceSearchService` demo.

Here, **four layers** work together:

1. CSRF: browser request carries a valid token.
2. Authentication / URL authorization: user is allowed to invoke this route type.
3. Domain authorization: record belongs to a tenant/owner accessible to the user.
4. SQL parameterization + DB constraints: input cannot become SQL syntax, and updates maintain valid state.

Passing one layer never excuses skipping the others.

## 14. Database Credentials and the Principle of Least Privilege

Prepared statements are the primary defense against SQLi, while **database least privilege** limits blast radius if another query bug slips through or credentials leak.

### 14.1. Separate Accounts by Responsibility

| Account Type | Permitted Privileges | Privileges to Deny by Default |
| --- | --- | --- |
| Runtime read-only / reporting | `SELECT` on required tables/views | `DROP`, `ALTER`, user creation, grants, access to out-of-scope sensitive tables. |
| Runtime read/write | Scoped `SELECT/INSERT/UPDATE/DELETE` for business logic | DDL, superuser, arbitrary schema edits, reading unrelated data. |
| Migration / deployment | DDL needed for migrations during controlled deploys | Never use as the app's runtime credentials. |
| Monitoring | Minimal DB observability privileges | No unnecessary reading of customer data. |
| Backup / restore | Privileges required for backup workflows | Never share credentials with the web application. |

A Spring Boot app should never run as a **DB superuser** just to avoid permission errors. Store credentials in a secret manager, rotate them, use TLS to the DB where appropriate, and restrict network access to the database.

### 14.2. Row-Level Security Helps, Yet Does Not Replace Application Policy

Some databases (such as PostgreSQL) support **Row-Level Security (RLS)**. For multi-tenancy, RLS provides defense in depth when carefully designed and tested.

However, RLS requires:

- Setting tenant identity in the DB from a **trusted source**, never raw client headers or queries.
- Managing connection pooling, session-context resets, and transaction boundaries carefully.
- Avoiding DB roles that bypass RLS policies if enforcement is expected.
- Testing `SELECT`, `UPDATE`, `DELETE`, bulk operations, views, and functions.
- Updating policies whenever tenant/owner rules evolve.

RLS **does not fix SQL injection** in dynamic SQL, does not replace CSRF, and does not understand business states beyond its declared rules.

### 14.3. Never Expose SQL Errors or Bind Parameters in Logs

Database errors can leak schema, table, constraint, and query details. For HTTP APIs:

- Return appropriate status codes (4xx for validation/business conflicts, 5xx for unexpected DB failures).
- Never send raw exception messages, full SQL statements, stack traces, or connection strings to clients.
- Log correlation IDs, error categories, and normalized routes; restrict log access.
- Watch out for JDBC/Hibernate/R2DBC `TRACE` logging: many configs log **bound values** such as emails, account numbers, or tokens.
- Never log full HTTP queries, bodies, or `Authorization` headers "to investigate SQL injection" if they hold sensitive data.

**Do not confuse safe logging with using input as SQL literals.** Auditing query shapes and bind metadata can be useful, yet data minimization still applies.

## 15. Repository Testing: Prove Input Stays Data

This is the most crucial test suite for SQLi: **actually execute the parameterized repository**, rather than mocking the service and asserting 200. A passing HTTP test can hide a broken query when the repository is mocked.

### 15.1. JDBC Slice Test with H2

Assume the test module includes `spring-boot-starter-jdbc` and `com.h2database:h2` in test scope. `@JdbcTest` initializes a JDBC slice context typically backed by an embedded database, and `@Import` registers the repository.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.Timestamp;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

@JdbcTest
@Import(InvoiceSearchRepository.class)
class InvoiceSearchRepositoryTests {

    @Autowired JdbcTemplate jdbc;
    @Autowired InvoiceSearchRepository repository;

    @BeforeEach
    void seed() {
        jdbc.execute("""
                CREATE TABLE IF NOT EXISTS tenant_memberships (
                    tenant_id BIGINT NOT NULL,
                    username VARCHAR(120) NOT NULL,
                    PRIMARY KEY (tenant_id, username)
                )
                """);

        jdbc.execute("""
                CREATE TABLE IF NOT EXISTS invoices (
                    id BIGINT PRIMARY KEY,
                    tenant_id BIGINT NOT NULL,
                    title VARCHAR(200) NOT NULL,
                    total DECIMAL(12,2) NOT NULL,
                    created_at TIMESTAMP NOT NULL
                )
                """);

        jdbc.update("DELETE FROM invoices");
        jdbc.update("DELETE FROM tenant_memberships");

        jdbc.update("""
                INSERT INTO tenant_memberships(tenant_id, username)
                VALUES (?, ?)
                """, 10L, "alice");

        jdbc.update("""
                INSERT INTO tenant_memberships(tenant_id, username)
                VALUES (?, ?)
                """, 20L, "bob");

        jdbc.update("""
                INSERT INTO invoices
                    (id, tenant_id, title, total, created_at)
                VALUES (?, ?, ?, ?, ?)
                """, 1L, 10L, "Quarterly report",
                new java.math.BigDecimal("150.00"),
                Timestamp.valueOf("2026-01-02 00:00:00"));

        jdbc.update("""
                INSERT INTO invoices
                    (id, tenant_id, title, total, created_at)
                VALUES (?, ?, ?, ?, ?)
                """, 2L, 20L, "Quarterly report",
                new java.math.BigDecimal("250.00"),
                Timestamp.valueOf("2026-01-03 00:00:00"));

        jdbc.update("""
                INSERT INTO invoices
                    (id, tenant_id, title, total, created_at)
                VALUES (?, ?, ?, ?, ?)
                """, 3L, 10L, "Discount 50%",
                new java.math.BigDecimal("50.00"),
                Timestamp.valueOf("2026-01-04 00:00:00"));
    }

    @Test
    void quotedSqlLikeTextCannotAlterQueryStructure() {
        String suspicious = "' OR '1'='1";

        var result = repository.search(
                10L, "alice", suspicious, InvoiceSort.NEWEST, 25);

        assertTrue(result.isEmpty());
    }

    @Test
    void actorCannotReadAnotherTenantsRows() {
        var aliceLookingAtBob = repository.search(
                20L, "alice", "", InvoiceSort.NEWEST, 25);

        assertTrue(aliceLookingAtBob.isEmpty());

        var bobLookingAtBob = repository.search(
                20L, "bob", "", InvoiceSort.NEWEST, 25);

        assertEquals(List.of(2L),
                bobLookingAtBob.stream()
                        .map(InvoiceRow::id).toList());
    }

    @Test
    void percentAndUnderscoreCanBeLiteralSearchText() {
        var percent = repository.search(
                10L, "alice", "50%",
                InvoiceSort.NEWEST, 25);

        assertEquals(List.of(3L),
                percent.stream().map(InvoiceRow::id).toList());

        var underscore = repository.search(
                10L, "alice", "50_",
                InvoiceSort.NEWEST, 25);

        assertTrue(underscore.isEmpty());
    }

    @Test
    void sortChoiceCannotExpandScope() {
        var result = repository.search(
                10L, "alice", "", InvoiceSort.AMOUNT_ASC, 25);

        assertEquals(List.of(3L, 1L),
                result.stream().map(InvoiceRow::id).toList());
    }
}
```

**These tests verify several invariants at once:**

- SQL-syntax-like input is treated strictly as search text.
- One user cannot pass another user's `tenantId` to read their records.
- `%` and `_` are escaped for literal search semantics.
- Sort enums affect ordering only, never tenant scope.

For production confidence, also run **integration tests against your exact deployment dialect and driver**, such as PostgreSQL in an isolated test environment. H2 does not guarantee identical syntax, collations, index behavior, SQL modes, or error handling as PostgreSQL, Oracle, MySQL, or SQL Server.

### 15.2. Tests Should Fail If Repository Scope Is Broken

A useful regression check: if `EXISTS tenant_memberships` is accidentally removed from the repository, `actorCannotReadAnotherTenantsRows()` must fail. If `containsLiteral` is accidentally dropped, `percentAndUnderscoreCanBeLiteralSearchText` catches unintended wildcard expansion.

Name tests after **security invariants** rather than generic names like `queryRuns`. You do not need to attack a live production database to verify these invariants.

### 15.3. Additional Cases to Cover

| Category | Input | Assertion |
| --- | --- | --- |
| Single quotes / comment-like strings | Strings with `'`, `--`, whitespace | Does not alter query structure; matches as literal text. |
| Percent / underscore | `100%`, `a_b` | If literal search is required, wildcards do not expand scope. |
| Unicode strings | Vietnamese text, emoji, combining marks | No encoding corruption or policy-violating truncation. |
| Empty query | `q=""` | Results stay scoped to tenant and max limit; no full-table dump. |
| Another tenant ID | User A passes tenant B | Zero rows from B; no information disclosed. |
| Unknown sort | Value outside enum | HTTP 400 / validation failure, never concatenated into SQL. |
| Negative or huge limit | `limit=-1` or huge number | Rejected by service before running query. |
| Empty `IN` list | `[]` | Does not generate non-portable `IN ()`; returns empty per contract. |
| Large `IN` list | Thousands of IDs | Capped/chunked without exhausting bind parameters. |
| DML owner | Update ID in another tenant | 0 rows affected; data untouched. |
| Null value | Nullable field | Uses typed `bindNull`/`setNull` with expected outcome. |
| SQL error | Invalid schema / connection failure | Never returns raw SQL or stack trace to client. |
| Database role | Runtime account | Cannot run DDL or read out-of-scope sensitive tables. |

Never conclude the whole system is free of SQLi from a single test string; audit all query entry points and raw SQL APIs.

## 16. HTTP Testing: Passing Security Does Not Prove SQL Safety

Spring MVC tests can confirm:

- `ROLE_VIEWER` cannot access `GET /invoices`.
- `ROLE_ANALYST` can call the route.
- Query strings from HTTP reach the service **unchanged as data, never turned into SQL in the controller**.
- Invalid enum or limit inputs return validation errors.

However, if the service or repository is mocked, tests verify only the **HTTP contract**. Proof of SQLi immunity must come from the repository integration tests in Section 15.

### 16.1. MockMvc Slice for the Controller

On Spring Boot 3.4+ / Spring Framework 6.2+, you can use `@MockitoBean` (on earlier versions, use the mock bean annotation supported by your project):

```java
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(InvoiceController.class)
@Import(InvoiceHttpSecurityConfig.class)
class InvoiceHttpBoundaryTests {

    @Autowired MockMvc mvc;
    @MockitoBean InvoiceSearchService service;

    @Test
    void analystPassesIdentityAndSearchTextAsData()
            throws Exception {
        String q = "' OR '1'='1";
        when(service.search(10L, "alice", q,
                InvoiceSort.NEWEST, 25))
                .thenReturn(List.of());

        mvc.perform(get("/invoices")
                        .with(user("alice").roles("ANALYST"))
                        .param("tenantId", "10")
                        .param("q", q))
                .andExpect(status().isOk());

        verify(service).search(
                10L, "alice", q, InvoiceSort.NEWEST, 25);
    }

    @Test
    void viewerCannotCallSearchEvenWithAValidQuery()
            throws Exception {
        mvc.perform(get("/invoices")
                        .with(user("viewer").roles("VIEWER"))
                        .param("tenantId", "10"))
                .andExpect(status().isForbidden());

        verifyNoInteractions(service);
    }

    @Test
    void invalidSortIsBadRequest() throws Exception {
        mvc.perform(get("/invoices")
                        .with(user("alice").roles("ANALYST"))
                        .param("tenantId", "10")
                        .param("sort", "RAW_SQL_TEXT"))
                .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }
}
```

The first test verifies the controller passes the raw keyword unmodified as **data** without manipulating SQL itself. It does not prove the repository implementation is safe: pair it with `InvoiceSearchRepositoryTests`.

In Spring Boot 3.4+, `@MockitoBean` is recommended in place of the older `@MockBean`; if your app is on Boot 3.2/3.3, use the matching annotation/version instead of copying nonexistent imports.

### 16.2. GET Needs No CSRF by Default, POST Still Does

`GET /invoices` is read-only. If you add title renaming via `POST /invoices/{id}/rename`, enforce:

- CSRF token for browser sessions per default policy.
- Role-appropriate route authorization.
- Domain scope and state checks.
- Updates using bound values.

Never change a mutating POST to GET just to "avoid CSRF 403." SQL parameterization does not replace CSRF, and CSRF does not replace parameterization.

### 16.3. When Are End-to-End Tests with a Real Database Needed?

If the app uses native SQL, JSON operators, database-specific stored procedures, `ILIKE`, array binds, schema-per-tenant, or RLS, add dialect-accurate integration tests (e.g., Testcontainers) beyond H2.

For WebFlux/R2DBC, use `@DataR2dbcTest` and an R2DBC test driver while also testing against the target database. Keep three concerns separate:

1. **DB integration:** queries actually bind properly and scope by tenant.
2. **Reactive HTTP test:** `SecurityWebFilterChain` enforces auth and roles properly.
3. **Browser test:** CORS, cookies, sessions, and proxies work properly with the frontend.

A single test rarely covers all of those boundaries.


## 17. WebFlux: Testing Security Boundaries Separately from R2DBC Repositories

In Reactive apps, `WebTestClient` verifies roles and routes, yet mocking the repository **does not prove SQL binds safely**. That remains the job of a separate database integration test.

### 17.1. WebTestClient with `mockUser`

This example uses Spring Boot 3.4+ / Spring Framework 6.2+ and Spring Security Test in a separate WebFlux app with `ReactiveInvoiceController` and `ReactiveInvoiceHttpSecurity` from Section 11:

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Flux;

@WebFluxTest(ReactiveInvoiceController.class)
@Import(ReactiveInvoiceHttpSecurity.class)
class ReactiveInvoiceHttpBoundaryTests {

    @Autowired ApplicationContext context;
    @MockitoBean ReactiveInvoiceRepository repository;

    private WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void analystCanSearchUsingBoundDataContract() {
        when(repository.findForActor(
                10L, "alice", "report", 25))
                .thenReturn(Flux.just(
                        new InvoiceRow(
                                1L, "Quarterly report",
                                new BigDecimal("150.00"),
                                LocalDateTime.of(2026, 1, 2, 0, 0))));

        client.mutateWith(mockUser("alice").roles("ANALYST"))
                .get()
                .uri("/reactive/invoices?tenantId=10&q=report")
                .accept(MediaType.APPLICATION_JSON)
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$[0].title")
                    .isEqualTo("Quarterly report");

        verify(repository).findForActor(
                10L, "alice", "report", 25);
    }

    @Test
    void viewerCannotSearch() {
        client.mutateWith(mockUser("viewer").roles("VIEWER"))
                .get()
                .uri("/reactive/invoices?tenantId=10")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(repository);
    }
}
```

`mockUser` and `springSecurity()` fit a **WebTestClient bound to the application context**. When testing over HTTP against a live server on a random port, authenticate through real HTTP flows rather than assuming mock mutators alter out-of-process sessions/cookies.

### 17.2. What Reactive Repository Integration Tests Should Verify

With R2DBC, use a dialect-compatible test database, seed two tenants, and actually subscribe to the Publisher:

```java
// Illustrative assertion snippet, run after seeding data:
StepVerifier.create(
        repository.findForActor(
                20L, "alice", "", 25))
        .verifyComplete(); // Emits no tenant 20 rows for alice.

StepVerifier.create(
        repository.findForActor(
                20L, "bob", "", 25))
        .assertNext(row ->
                assertEquals(2L, row.id()))
        .verifyComplete();
```

To run this, configure an R2DBC test driver/fixture, `reactor-test` (typically pulled in by `spring-boot-starter-test`), `StepVerifier`, JUnit, and seeded tables in the test database. This snippet shows the **invariants to assert**, not a standalone runnable test class without setup.

Never call `Flux.blockFirst()` inside a WebFlux controller or service to make tests convenient; in tests that need blocking assertions, use `StepVerifier` at the test layer while keeping runtime code reactive.

## 18. Boundaries with CSRF, CORS, CSP, HSTS, Firewall, and Sessions

SQL injection lives at the **data query layer**. Spring Security and browser controls remain essential, yet address different concerns.

| Control | What It Can Do | What It Does Not Do Automatically |
| --- | --- | --- |
| Authentication | Verifies user/service identity | Does not turn concatenated SQL strings into bound parameters. |
| URL/method authorization | Blocks unauthorized roles before controller runs | Does not add owner/tenant `WHERE` predicates to every query. |
| CSRF | Blocks forged unsafe browser requests with cookie sessions | Does not stop SQLi in GETs or POSTs that pass CSRF. |
| CORS | Governs browser cross-origin reads and preflights per allowlist | Does not validate/sanitize SQL or replace authentication. |
| Security headers / CSP | Restricts certain browser behaviors, scripts, and framing | Does not fix backend SQL built via string concatenation. |
| HSTS / HTTPS | Protects transport between browser and origin per policy | Does not separate data from SQL syntax. |
| HTTP firewall | Mitigates certain malformed URLs/paths/methods before authorization | Does not parse all query strings, JSON, or forms to strip SQL fragments. |
| Session management | Maintains authenticated context and fixation protection as configured | Does not determine row-level permissions for individual records. |
| Method security | Applies annotations/custom authorization at service layer | Does not infer database tenant rules unless explicitly defined. |
| Database privileges / RLS | Limits DB blast radius and row visibility if properly configured | Does not replace full parameterization or input validation. |

### 18.1. GET Requests Without CSRF Tokens Can Still Carry SQLi Input

This misconception is especially common:

```text
GET /invoices?q=USER_INPUT
      |
      v
Default CSRF: GET needs no token
      |
      v
Authentication/authorization: user holds required role
      |
      v
Repository: MUST use bind parameters
```

Default CSRF skips GET because GET must be **read-only**; that does not make `q` trusted data. Every request parameter requires validation and parameterization regardless of HTTP method.

### 18.2. Never Rely on HTTP Firewall or Regex "SQL Keyword Filtering" as Primary Defense

`StrictHttpFirewall` primarily governs URL/method normalization and blocks unusual request shapes per policy. It is not designed to block every SQL payload inside search fields or JSON bodies.

Blocklists like "forbid quotes, semicolons, `SELECT`, `OR`" are incomplete, break legitimate search inputs, and never substitute for query binding. A web application firewall at ingress can act as defense in depth, yet **is never proof that SQL injection has been eliminated**.

### 18.3. XSS and SQLi Are Also Distinct Bugs

XSS happens when data enters an **HTML/JavaScript parser** as code; SQLi happens when data enters an **SQL parser** as syntax. The same database value can require **both**:

- When searching: use bind parameters to prevent SQLi.
- When displaying results: use HTML output encoding (`th:text` / `textContent`), or an HTML sanitizer when rich text is intentionally allowed.

Never HTML-escape `q` and concatenate it into SQL hoping that protects you; HTML encoding is not SQL parameterization. Conversely, results from a parameterized query **are not automatically safe to pass to `innerHTML`**.

## 19. Troubleshooting Common Issues

| Symptom | Likely Cause | How to Verify and Fix |
| --- | --- | --- |
| Input containing `'` causes an SQL error | Query concatenates input into SQL literals | Inspect query construction; switch to bound parameters. |
| One route returns 403, yet SQLi scanner flags another | Authorization covers one path; another query still concatenates | Audit all entry points, not just one HTTP status. |
| GET search has SQLi despite CSRF enabled | GET requires no token by default; repository is still broken | Fix queries in DAO/JPA/R2DBC; do not force CSRF on GET to mask SQLi. |
| `PreparedStatement` is used, yet injection still occurs | Query string already concatenated raw input before `prepareStatement` | Audit query building and bind every value. |
| `ORDER BY ?` fails to sort correctly | Placeholder represents a value, not an identifier | Map enums/allowlists to trusted SQL fragments. |
| Sort parameter injects raw SQL | `userSort` concatenated directly into clause | Map enum options; reject raw expression strings. |
| `LIKE` returns too many rows when `q` has `%` | Wildcards unescaped for business semantics | Bind pattern, escape wildcards, and use dialect-compatible `ESCAPE`. |
| `IN ()` throws a syntax error | Empty input collection | Return empty result or select a separate query template. |
| Named parameter `:x` rejected in native query | Driver/provider/dialect uses different placeholder syntax | Check Spring/JPA binding API and dialect; never concatenate values as a workaround. |
| Changing `tenantId` exposes other tenants' data | Query filters only by client-chosen tenant ID | Enforce actor membership/tenant in SQL and add cross-tenant tests. |
| `SELECT` is properly scoped, yet `UPDATE` touches wrong ID | DML lacks owner/tenant predicate | Scope `UPDATE`/`DELETE` to actor and inspect rows affected. |
| Raw SQL error returned to client | Exception handler exposes query/schema | Return safe generic errors; log internally with redaction. |
| Dashboard stalls on `q=""` | Unbounded query or leading-wildcard full scan | Enforce limits, indexes/query budgets, pagination, and rate limiting. |
| H2 tests pass while production PostgreSQL fails | Differences in dialect, collation, types, RLS, or native SQL | Add integration tests against target DB and driver. |
| WebFlux still has SQLi | `DatabaseClient.sql` receives concatenated input | Switch to `bind`/`bindNull` and test the real R2DBC repository. |
| WebFlux blocks the event loop | Blocking JDBC called inside a reactive handler | Switch to R2DBC or dispatch unavoidable blocking work onto an appropriate scheduler. |
| User has valid role yet accesses forbidden record | Role authorizes the route, not the owner | Add service/repository object-level authorization. |
| Passwords/tokens appear in logs alongside bind values | Overly broad SQL/bind `TRACE` or request logging | Reduce log level, redact sensitive fields, control retention. |

Never accept "the SQL query was sanitized" in place of investigation. Trace **which input**, **where it enters**, **where SQL structure comes from**, **which API binds parameter values**, and **whether tenant/owner scoping is enforced in the query**.

## 20. Pre-Production Checklist

### 20.1. Query Layer

- [ ] No raw input concatenated into `SELECT`, `WHERE`, `JOIN`, `ORDER BY`, `INSERT`, `UPDATE`, or `DELETE`.
- [ ] JDBC uses `PreparedStatement` or Spring JDBC named parameters for all values.
- [ ] JPA/JPQL/native queries use `@Param`/`setParameter`; any raw expressions are reviewed explicitly.
- [ ] R2DBC uses `DatabaseClient.bind`/`bindNull`, never splicing values into SQL strings.
- [ ] Dynamic identifiers, fields, sorts, and SQL clauses use allowlists or developer-defined query templates.
- [ ] `LIKE` wildcard semantics are intentional; literal `%`/`_` are escaped when needed.
- [ ] `IN` lists handle empty and oversized inputs; max rows/limits and pagination are bounded.
- [ ] SQL exceptions never return raw queries, schemas, secrets, or connection strings to clients.

### 20.2. Data Authorization and Domain Rules

- [ ] Controllers obtain actor/tenant from **authentication + server-side membership**, never trusting client-sent headers or bodies.
- [ ] All sensitive queries enforce owner/tenant predicates or equivalent tested authorization.
- [ ] `UPDATE`/`DELETE` scope records by owner/tenant and verify affected row counts.
- [ ] Multi-tenant runtime queries never connect as a DB superuser.
- [ ] RLS (if used) is tested with real connection pools and runtime DB roles.
- [ ] Transactions, optimistic locking, and idempotency are designed for write operations.
- [ ] Responses expose only fields the user needs and is authorized to read.

### 20.3. HTTP, Reactive, and Infrastructure

- [ ] Spring Security filter chains cover all routes, denying undeclared sensitive routes by default.
- [ ] Unsafe browser requests keep CSRF enabled per threat model; mutating POSTs are never switched to GET.
- [ ] CORS, CSP, HSTS, HTTP firewall, and sessions are configured properly without treating them as SQLi prevention.
- [ ] Runtime DB credentials are separate from migration/admin credentials and follow least privilege.
- [ ] Connection pools, query timeouts, request sizes, concurrency, and rate limits match production load.
- [ ] Logs and query traces exclude credentials, session tokens, sensitive payloads, and excessive bind values.
- [ ] WebFlux data paths use Reactive drivers or explicitly scheduled blocking boundaries.

### 20.4. Testing Evidence

- [ ] Repository integration tests verify SQL-syntax-like inputs stay data.
- [ ] Tests cover literal `LIKE` wildcards, sort allowlists, empty `IN` lists, and invalid limits.
- [ ] Tests verify User A cannot read or modify Tenant B's records.
- [ ] Route authorization and DML CSRF tests run independently rather than being conflated with SQLi tests.
- [ ] Coverage includes JPA, native SQL, stored procedure, and R2DBC paths wherever present.
- [ ] Regression tests run against the target database dialect, not only embedded databases.
- [ ] Tests verify updates affect zero rows when unauthorized or on version mismatch.
- [ ] Query latency, failures, and potential data leakage in logs/errors are monitored.

## 21. Practice Exercise: Investigating and Fixing Multi-Tenant Invoice Search

**Context:** An application exposes `GET /invoices?tenantId=...&q=...&sort=...`. Users need `ROLE_ANALYST`, yet legacy code concatenates `q` and `sort` into SQL. Another team reports that users can supply an arbitrary organization's tenant ID, and searches slow to a crawl when `%` is entered.

### 21.1. Tasks

1. **Map the boundaries:** browser → `SecurityFilterChain` → controller → service → repository → database; indicate where CSRF, authentication, URL authorization, and SQL parameterization apply.
2. **Identify flaws:** locate every place where `q`, `tenantId`, or `sort` is concatenated into an SQL string; distinguish values from identifiers.
3. **Replace `q` with a bind parameter** via `NamedParameterJdbcTemplate` while keeping SQL structure fixed.
4. **Implement literal search:** escape `%`, `_`, and the escape character for `LIKE ... ESCAPE '!'`; test with data containing percent signs.
5. **Define a sort enum:** `NEWEST` and `AMOUNT_ASC`; build the SQL fragment from a `switch` and reject all other values.
6. **Enforce tenant scoping:** query membership using the Spring Security-authenticated principal rather than trusting `tenantId` alone.
7. **Bound inputs:** cap search queries at 100 chars and results at 1–100 rows; manage pagination and latency.
8. **Test the database:** seed Alice and Bob in separate tenants, submit SQL-syntax-like queries, and verify results stay strictly within bounds.
9. **Test HTTP:** users without `ROLE_ANALYST` get 403; authorized users succeed on GET; verify controller passes search text unchanged as data rather than SQL syntax.
10. **Add a write operation:** implement renaming via POST/PATCH with CSRF + role + owner checks, bound `UPDATE` parameters, and tenant predicates in the same SQL statement.
11. **Extend to JPA:** implement the same search with `@Query`/`setParameter` and allowlisted `Sort`.
12. **Extend to WebFlux:** implement R2DBC `DatabaseClient.bind`, `WebTestClient` role tests, and R2DBC repository integration tests.
13. **Production readiness:** least-privilege runtime DB role, query timeouts, logs redacting sensitive bind values, and tests on the target dialect.

### 21.2. Evaluation Matrix

| Case | Passing Result |
| --- | --- |
| Keyword with quotes / SQL operators | Bound as data; query structure unchanged. |
| Keyword with `%` or `_` | Literal match if UI specifies literal search; no unintended wildcard expansion. |
| Sort outside enum | Rejected before reaching `ORDER BY`. |
| User Alice requests Bob's tenant | Cannot read Bob's records. |
| User `VIEWER` calls search | Rejected by authorization. |
| User `ANALYST` calls valid search | Returns only invoices for permitted tenants, within row limits. |
| POST rename missing CSRF | Blocked before write per default policy. |
| POST rename with token, wrong tenant | Leaves unauthorized record unchanged. |
| R2DBC search | Uses `bind`, no string concatenation; emits only in-scope rows. |
| SQL error occurs | Response discloses no schema, query, or connection string. |
| Runtime database role | Holds no unnecessary DDL or admin privileges. |

**Passing criteria:** you can clearly explain the boundaries between **HTTP security**, **query parameterization**, **business authorization**, and **DB least privilege**, and verify each boundary with its own tests.

## 22. Summary

Five key principles to remember:

1. **SQLi comes from mixing data with SQL syntax.** Fix it with bind parameters and typed query APIs, never keyword blocklists or manual string escaping.
2. **Bind every value.** `PreparedStatement`, Spring JDBC, JPA, and R2DBC provide dedicated binding APIs; calling a "prepare" API after concatenating input into SQL is still broken.
3. **Dynamic SQL syntax requires allowlists.** Column names, tables, `ORDER BY`, and clauses cannot be bound as values; allow only choices predefined in code.
4. **An injection-safe query is not automatically authorized.** Tenant and owner scoping must be designed and tested at the data layer even when users are authenticated and hold roles.
5. **Defense in depth.** Spring Security handles CSRF, CORS, headers, firewall, sessions, and authorization at the HTTP boundary; services/repositories handle validation and query scope; the database and infrastructure enforce least privilege, transactions, limits, and monitoring.

A practical review question for every query is: **"Can any byte from HTTP input or external data become SQL syntax, or does every single input enter only bound value positions?"** Then ask: **"Is this user genuinely allowed to read or modify every row that SQL returns?"**

## References

- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): prepared statements, identifier allowlists, and least privilege.
- [OWASP — Query Parameterization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html): parameterized queries across languages and database frameworks.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): object-level access control and least privilege.
- [Spring Framework — JDBC Core](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html): `JdbcTemplate`, `NamedParameterJdbcTemplate`, binding, and query execution.
- [Spring Framework — JDBC Parameter Handling](https://docs.spring.io/spring-framework/reference/data-access/jdbc/parameter-handling.html): named parameters, collection parameters, and JDBC typing.
- [Spring Framework — R2DBC Core](https://docs.spring.io/spring-framework/reference/data-access/r2dbc.html): `DatabaseClient`, named parameters, and Reactive data access.
- [Spring Data JPA — Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html): derived queries, `@Query`, named parameters, `Sort`, and native SQL.
- [Jakarta Persistence — Query API](https://jakarta.ee/specifications/persistence/): `EntityManager`, `Query.setParameter`, and Criteria API.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers and role authorization.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): unsafe HTTP requests, CSRF protection, and session integration.
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and reactive authorization.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and token handling.
- [Spring Security — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): testing CSRF at the HTTP boundary.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): RLS as defense in depth for multi-tenancy.
- [PostgreSQL — SQL PREPARE](https://www.postgresql.org/docs/current/sql-prepare.html): prepared statements in PostgreSQL.
