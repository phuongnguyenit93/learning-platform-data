# Query Safety and the Role of the Data Access Layer

In an MVC application, the Controller receives requests, application services coordinate use cases, the Model protects business rules, and the data access layer interacts with the database. When requests contain search keywords, filters, identifiers, or sort fields, that data can directly influence the executed query. Concatenating user data into SQL or JPQL strings exposes the application to SQL injection, unauthorized data access, or information disclosure.

Safe querying requires multiple layers of defense: **parameterizing values**, controlling which structural parts of a query may vary, restricting database account privileges, scoping data by user or tenant, and returning only needed fields. The Data Access Layer (DAL) centralizes how data is read/written and hides persistence details; it supports security without replacing authentication, authorization, and business-rule checks in upper layers.

In MVC, Controllers must never assemble SQL strings from requests. The Controller translates requests into typed parameters or query objects; the application service defines scope and policy; and the repository/DAO executes queries via safe binding mechanisms. This structure makes queries easier to test and evolve while preventing input data from turning into executable syntax.

## 1. Data Flow from Request to Database

A task search feature might receive parameters from the browser such as keyword, status, current page, and sort field. Those values pass through several layers:

~~~mermaid
flowchart TD
    A["View: search form"] --> B["HTTP request"]
    B --> C["Controller: binding and input validation"]
    C --> D["Query DTO / Application Service"]
    D --> E["Repository / Data Access Layer"]
    E --> F["Parameterized query"]
    F --> G["Database"]
    G --> H["Scoped results"]
    H --> I["DTO / ViewModel"]
    I --> J["View or API response"]
~~~

Each layer has a clear responsibility:

- **View** collects search input and renders results. Values in the browser can always be tampered with.
- **Controller** binds query parameters, validates formats, and converts them to appropriate types.
- **Application service** applies the authenticated context, access policies, and use-case rules.
- **Repository/DAO** constructs the query, binds parameters, restricts data, and maps persistence results into types used by the application layer.
- **Database** executes queries under the connection account's privileges and configured constraints.

Never pass a raw SQL fragment sent by the client through the Controller to the repository for execution. Input contracts should express business intent, such as filter statuses or supported sort orders.

## 2. How Does SQL Injection Occur?

SQL injection occurs when untrusted data is concatenated into the structure of an SQL statement, causing the database to interpret part of that data as query syntax.

Example searching tasks by title:

~~~java
String sql =
    "SELECT id, title FROM task WHERE title = '" +
    request.title() + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

If the user enters a string containing quotes and SQL expressions, the concatenated string can alter the statement's meaning. A common illustrative payload is:

~~~text
' OR '1'='1
~~~

When concatenated directly, the input can make the `WHERE` condition always true or reshape the query structure. In severe cases, an attacker can read out-of-scope data, or modify/delete data if the database account holds sufficient privileges and the query permits it.

SQL injection is not limited to `SELECT` statements. It can affect `UPDATE`, `DELETE`, `INSERT`, reporting queries, admin filters, or native queries inside an ORM.

### 2.1. Why Isn't Input String Filtering Enough?

Approaches like stripping quotes, replacing a few characters, or checking for SQL keywords are unreliable:

- SQL syntax, escaping rules, and representations vary across database engines.
- Encoding or normalization mismatches can cause filters and databases to interpret strings differently.
- Legitimate values can contain quotes, hyphens, or special characters.
- Attackers can craft syntax not anticipated by custom filters.
- Hand-rolled filters often miss another query path.

Use parameterized queries or prepared statements to separate data from SQL syntax. Input validation remains necessary for domain rules, yet it never substitutes for parameter binding.

## 3. Parameterized Queries and Prepared Statements

Prepared statements let you define SQL structure with placeholders and pass values separately via binding APIs. The database or driver treats bound values strictly as data, never as query syntax.

~~~java
String sql = "SELECT id, title FROM task WHERE title = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, request.title());

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            // Read results
        }
    }
}
~~~

Even if a user enters strings resembling SQL syntax, they are bound as a value for the `title` condition. The query structure remains unchanged.

Parameterized queries prevent SQL injection through **data values**. They do not solve every data-access concern by themselves: you still need access control, tenant scoping, result limits, safe dynamic clauses, and restriction of unauthorized operations.

### 3.1. Named Parameters Improve Query Readability

Instead of positional `?` placeholders, you can use named parameters:

~~~java
String sql = """
    SELECT id, title, status
    FROM task
    WHERE tenant_id = :tenantId
      AND status = :status
      AND title LIKE :pattern
    ORDER BY created_at DESC
    """;

MapSqlParameterSource parameters = new MapSqlParameterSource()
    .addValue("tenantId", tenantId)
    .addValue("status", status.name())
    .addValue("pattern", pattern);

List<TaskRow> rows = namedParameterJdbcTemplate.query(
    sql,
    parameters,
    (result, rowNumber) -> new TaskRow(
        result.getObject("id", UUID.class),
        result.getString("title"),
        result.getString("status")
    )
);
~~~

Spring JDBC's `NamedParameterJdbcTemplate` translates named parameters into JDBC-driver placeholders and binds values accordingly. Parameter names make queries easier to read, especially with multiple conditions.

Variables `tenantId`, `status`, and `pattern` in the example must originate from validated binding and trusted context. `tenantId` should come from the authenticated principal or tenant context rather than trusting a raw client-declared value as an authorization claim.

### 3.2. Values Are Bound; SQL Structure Is Not

Placeholders represent a data value such as a string, number, date, or UUID. They cannot represent a table name, column name, `ASC`/`DESC` keyword, or an SQL condition fragment.

The following does not work as intended:

~~~java
String sql = "SELECT * FROM task ORDER BY ?";
~~~

The `?` parameter is interpreted as a literal value, not a column name. The database may sort by an identical constant for every row or reject it depending on driver and dialect. Never assume binding a column name turns it into an SQL identifier.

For variable query structure, use an allowlist or a type-safe query builder API. Never concatenate client-provided strings directly into SQL.

## 4. Controlling Dynamic Sorting and Filtering

Listing features often let users choose a sort column and ascending/descending direction. Because identifiers cannot be bound as values, map the user's choice to a predefined set of columns.

~~~java
private static final Map<String, String> SORT_COLUMNS = Map.of(
    "created", "created_at",
    "title", "title",
    "status", "status"
);

String requestedSort = request.sort();
String column = SORT_COLUMNS.get(requestedSort);

if (column == null) {
    throw new InvalidQueryParameterException("Invalid sort field");
}

String direction = request.descending() ? "DESC" : "ASC";

String sql = """
    SELECT id, title, status
    FROM task
    WHERE tenant_id = ?
    ORDER BY %s %s
    LIMIT ? OFFSET ?
    """.formatted(column, direction);

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setObject(1, tenantId);
    statement.setInt(2, limit);
    statement.setLong(3, offset);

    try (ResultSet result = statement.executeQuery()) {
        // Map result rows
    }
}
~~~

In this example, `column` can only hold values from an application-controlled constant map; `direction` can only be `ASC` or `DESC` chosen via a boolean. Values `tenantId`, `limit`, and `offset` are bound with `PreparedStatement`. Never pass `request.sort()` or an arbitrary direction string into `formatted()`.

Another option is using an enum:

~~~java
enum TaskSort {
    CREATED,
    TITLE,
    STATUS
}
~~~

The Controller converts the query parameter into a validated enum. The repository maps each enum value to a fixed identifier. This clarifies the API contract and minimizes free-form string handling.

### 4.1. Pagination Limits

Page numbers and page sizes are also untrusted data. Verify that:
- `page` is non-negative.
- `size` is greater than `0`.
- `size` does not exceed a reasonable upper bound.
- offset calculations cannot overflow.
- paginated queries use a deterministic sort order, often adding a unique tie-breaker key.

Pagination limits reduce load and prevent clients from requesting massive datasets. They do not replace authorization; paginated queries must still be scoped by user or tenant.

## 5. LIKE Searches and Wildcard Characters

Using parameter binding for `LIKE` prevents search input from breaking out of the parameter value. However, `%` and `_` still act as `LIKE` wildcards. While not SQL injection, this can make searches broader than intended.

Example:

~~~sql
WHERE title LIKE :pattern
~~~

If `pattern` is `%report%`, the database matches titles containing `report`. If a user enters a lone `%`, it can match a huge number of records.

When literal string matching is required, escape wildcard characters according to database rules and specify an escape character. For example, using `!` as the escape character:

~~~java
String escaped = input
    .replace("!", "!!")
    .replace("%", "!%")
    .replace("_", "!_");

String pattern = "%" + escaped + "%";
~~~

~~~sql
WHERE title LIKE :pattern ESCAPE '!'
~~~

Replacement order matters: escape the escape character first, then escape `%` and `_`. Collation, case sensitivity, and Unicode behavior also depend on the database. If the application intends to let users supply wildcards explicitly, document the search syntax clearly instead of accidentally enabling arbitrary control characters.

## 6. Query Safety with JPA and Hibernate

ORMs simplify working with entities and query objects, yet not every way of writing ORM queries is automatically safe. JPQL, Criteria API, and Spring Data repositories support parameter binding; native queries or string-concatenated queries remain vulnerable to SQL injection.

### 6.1. Spring Data Derived Queries

Spring Data JPA can derive queries from method names:

~~~java
public interface TaskRepository extends JpaRepository<Task, UUID> {
    List<Task> findByTenantIdAndStatus(
        UUID tenantId,
        TaskStatus status
    );
}
~~~

Spring Data constructs queries from entity properties and binds parameters. This suits straightforward, readable queries with clear contracts.

### 6.2. JPQL with Named Parameters

For more complex queries, declare JPQL:

~~~java
@Query("""
    select t
    from Task t
    where t.tenantId = :tenantId
      and t.status = :status
      and lower(t.title) like lower(:pattern)
    """)
List<Task> search(
    @Param("tenantId") UUID tenantId,
    @Param("status") TaskStatus status,
    @Param("pattern") String pattern
);
~~~

JPQL references Java entities and properties rather than physical table/column names. Named parameters bind values safely. `tenantId` must still originate from an authenticated context; parameter binding protects syntax only and does not decide which tenant a user may view.

### 6.3. Native Queries Require Careful Review

Native queries are useful when database-specific features or query tuning are needed. Use placeholders and parameter binding just as in JDBC. Never construct queries by concatenating request strings.

~~~java
@Query(
    value = """
        SELECT *
        FROM task
        WHERE tenant_id = :tenantId
          AND status = :status
        """,
    nativeQuery = true
)
List<Task> findForTenant(
    @Param("tenantId") UUID tenantId,
    @Param("status") String status
);
~~~

Table names, columns, and SQL clauses in the annotation are application-controlled source code. Values `tenantId` and `status` are bound. If a native query has dynamic structure, that part must come from an allowlist or safe query builder.

### 6.4. EntityManager and setParameter

When using `EntityManager`:

~~~java
TypedQuery<Task> query = entityManager.createQuery(
    "select t from Task t where t.tenantId = :tenantId and t.status = :status",
    Task.class
);

query.setParameter("tenantId", tenantId);
query.setParameter("status", status);

List<Task> tasks = query.getResultList();
~~~

Use `setParameter` for values instead of string concatenation. For dynamic queries, use the Criteria API to build typed predicates structurally. The Criteria API reduces string concatenation risk, yet it does not enforce authorization or tenant scope automatically if the author forgets to add those predicates.

### 6.5. Never Concatenate JPQL/SQL from Input

Unsafe example:

~~~java
String jpql =
    "select t from Task t where t.title like '%" +
    request.keyword() + "%'";

entityManager.createQuery(jpql, Task.class).getResultList();
~~~

Using an ORM does not make string concatenation safe. Replace it with named parameters and normalized pattern values matching search semantics.

## 7. Role of the Data Access Layer

The Data Access Layer forms the boundary between the application and storage mechanisms. It is commonly organized as repositories, DAOs, or persistence adapters.

A well-designed DAL handles:

- Encapsulating SQL, JPQL, Criteria, or query details.
- Binding values via safe mechanisms.
- Enforcing result limits, sorting, and pagination per contract.
- Mapping rows or entities into objects needed by the application.
- Hiding database details so persistence changes minimally impact upper layers.
- Translating persistence failures into meaningful application errors.
- Enforcing tenant or ownership predicates in queries when appropriate.
- Providing a focused seam for testing queries and performance.

The DAL should not absorb all business rules. For instance, deciding whether a task may move from `OPEN` to `DONE` belongs in the Model or use case; the repository persists state after rules pass.

Nor should the repository be viewed as the sole layer responsible for authorization. A syntactically safe query can still return data a user has no right to see if tenant or access predicates are missing.

### 7.1. Repositories Express Intent, Not Arbitrary SQL

A clear interface:

~~~java
public interface TaskRepository {
    Optional<Task> findVisibleTask(
        UUID taskId,
        UUID tenantId
    );

    Page<TaskSummary> search(
        UUID tenantId,
        TaskSearchCriteria criteria,
        Pageable pageable
    );
}
~~~

The interface communicates that queries are tenant-scoped and return needed summaries. The application service calls meaningful methods instead of passing arbitrary SQL strings.

Avoid APIs shaped like:

~~~java
List<Map<String, Object>> execute(String sql);
~~~

allowing Controllers to forward raw query strings. That breaks architectural boundaries and makes controlling parameters, permissions, and data contracts nearly impossible.

### 7.2. Returning Only the Necessary Data

A repository does not always need to return full entities. For list screens, use projections or DTOs holding only IDs, titles, statuses, and timestamps needed for display. This shrinks data transfer across layers, prevents unintended lazy-relation traversal, and lowers the risk of exposing internal fields.

Projection example:

~~~java
public record TaskSummary(
    UUID id,
    String title,
    TaskStatus status
) {}
~~~

The query selects only required columns. The response DTO can then map from `TaskSummary` without exposing internal entity fields.

## 8. Parameter Binding Does Not Replace Authorization

A query can be completely free of SQL injection yet still violate access permissions.

Example:

~~~sql
SELECT id, title
FROM task
WHERE id = ?
~~~

This query binds the ID safely, yet if a user swaps the ID in the request to another user's task and the server omits permission checks, the application still suffers from insecure direct object access (IDOR/BOLA).

Distinguish clearly:

- **Authentication:** who does the request belong to?
- **Authorization:** what actions may that person perform on which resources?
- **Parameter binding:** can request data be interpreted as query syntax?
- **Data scoping:** is the queried dataset restricted to the right user, organization, or tenant?

These are separate controls. An application needs all layers suited to its data model.

### 8.1. Checking Permissions on the Resource

One approach loads the resource and then invokes an authorization policy:

~~~java
public TaskDetails getTask(UUID taskId, AppPrincipal principal) {
    Task task = taskRepository.findById(taskId)
        .orElseThrow(TaskNotFoundException::new);

    taskAuthorization.requireCanView(principal, task);

    return taskMapper.toDetails(task);
}
~~~

This is explicit when policies are complex and require the domain object. However, if querying globally by ID before checking, ensure responses do not disclose the existence of out-of-scope resources contrary to security policy.

### 8.2. Scoping Queries by Tenant or User

Another approach places tenant or owner constraints directly in the query predicate:

~~~java
Optional<Task> findByIdAndTenantId(
    UUID taskId,
    UUID tenantId
);
~~~

The application service obtains `tenantId` from the authenticated principal or context and passes it to the repository. Never take `tenantId` from a query parameter and trust it as the permitted boundary.

Tenant predicates in queries reduce the chance of forgetting a filter on an endpoint. Still, access rules can be richer than tenant membership—such as shared resources or project-level roles. In those cases, pair an authorization policy with queries that reflect that policy consistently.

### 8.3. Defense in Depth

You can combine:
- Method security or permission checks in the application service.
- Tenant/owner-scoped queries.
- Database constraints or row-level security where appropriate.
- Least-privilege database accounts.
- Tests for cross-tenant access and role-based access.

Database row-level security can serve as an extra layer, though session variables/tenant context and connection pooling must be managed carefully. If pooled connections are reused without resetting or clearing tenant context properly, cross-tenant data leaks remain possible.

## 9. Least Privilege for Database Accounts

The application should connect to the database using an account granted only necessary privileges. For instance, a read-only reporting service can use an account restricted to `SELECT` on required views or tables. Routine runtime accounts should not hold user-creation, schema-altering, or database-admin privileges unless needed.

Least privilege limits blast radius if a query is ever exploited:
- Separate runtime accounts from migration/schema-owner accounts.
- Grant `SELECT`/`INSERT`/`UPDATE`/`DELETE` only on necessary tables.
- Restrict access to schemas and stored procedures.
- Never use admin accounts in application runtime.
- Manage credentials via a secret manager or secure configuration mechanism.
- Rotate credentials according to operational policy.

Parameter binding remains the primary defense against query injection; least privilege limits impact if another flaw exists. Both controls complement each other.

## 10. Are Stored Procedures and Query Builders Always Safe?

Stored procedures do not automatically stop SQL injection. If a procedure builds dynamic SQL by concatenating inputs inside the procedure body, the risk remains. Use procedure parameters and safe dynamic-statement binding supported by the database engine.

Query builders or Criteria APIs likewise do not guarantee safety everywhere. If a library allows raw SQL fragments or the application concatenates arbitrary identifiers, dangerous queries can still be produced.

Evaluate how data enters the final executed query rather than relying solely on the name of a technology.

## 11. Injection Beyond SQL

If the application uses NoSQL databases or search engines, the same principle applies: never let user data become unintended query structure.

For example, with MongoDB, never accept an arbitrary raw filter object from the client and forward it straight to the database. Payloads can inject operators like `$ne` or `$where` if the API permits them. Bind defined input fields into a typed query builder, validate types, and allow only application-supported operators.

For LDAP, shell commands, or search query languages, likewise use parameterized APIs or context-specific escaping. Every query language has distinct rules; SQL escaping cannot substitute for LDAP or shell escaping.

## 12. Query Logging and Error Messages

When a query fails, never return raw SQL, table names, schema details, or database messages to the client. Those details help attackers infer architecture and locate weaknesses.

Internal logs should:
- Include correlation IDs to link requests and persistence failures.
- Record operation type or repository method name rather than dumping full data unnecessarily.
- Never log passwords, tokens, session cookies, or unnecessary personal data.
- Handle bound parameters cautiously when they may hold sensitive information.
- Distinguish expected constraint violations from connectivity or unexpected errors.
- Restrict access permissions and retention windows for logs.

Never display "SQL syntax error near..." on a web page. Users only need to know the operation failed and how to proceed if applicable. Operations teams need technical diagnostics inside access-controlled logs.

## 13. Testing Query Safety

Service unit tests can confirm `tenantId` is taken from the principal and forwarded to the repository. However, verifying real queries bind properly and match dialect behavior requires integration tests against a database compatible with deployment.

Cases to test:

- Strings with quotes, hyphens, and SQL-like payloads are treated strictly as data.
- `%` and `_` in searches behave according to intended wildcard semantics.
- Sort fields accept only allowlisted values.
- Sort directions permit only application-defined `ASC` or `DESC`.
- `page` and `size` are bounded; unbounded queries cannot be requested.
- Unauthorized requests cannot read resources by swapping IDs.
- Tenant A users cannot receive tenant B records.
- Projections omit password hashes, tokens, or internal fields.
- Constraint errors map to safe responses without exposing SQL.
- Queries have appropriate indexes and execution plans on realistic data.

Search integration test example:

~~~java
@Test
void searchTreatsSqlLikeInputAsData() {
    String input = "' OR '1'='1";
    String expectedTitle = "Task title: " + input;
    taskRepository.save(Task.create(expectedTitle, tenantAId));

    List<TaskRow> results = taskRepository.searchByTitle(
        tenantAId,
        input
    );

    assertThat(results)
        .extracting(TaskRow::title)
        .containsExactly(expectedTitle);
}
~~~

This test assumes `tenantAId` fixtures are isolated per test case. It verifies payload-like input is treated as a search value and returns only the literal match instead of broadening the `WHERE` condition.

Tenant isolation test:

~~~java
@Test
void repositoryDoesNotReturnAnotherTenantsTask() {
    Task task = taskRepository.save(
        Task.create("Tenant B internal", tenantBId)
    );

    Optional<Task> result =
        taskRepository.findByIdAndTenantId(task.getId(), tenantAId);

    assertThat(result).isEmpty();
}
~~~

Run these tests against a real database or Testcontainers when verifying SQL, constraints, and dialect behavior. Mocking repositories cannot prove SQL queries are properly parameterized.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating request strings into SQL/JPQL | SQL injection | Use prepared statements and parameter binding |
| Thinking placeholders work for column names | Broken query or unsafe identifier concatenation | Use allowlists for identifiers |
| Filtering only quotes or SQL keywords | Can be bypassed and corrupts valid data | Separate data from syntax via binding |
| Assuming ORM makes native queries safe | String-built native SQL still allows injection | Parameterize all queries, including native ones |
| Accepting raw filter objects from clients | Clients can inject operators or query clauses | Map requests to controlled query criteria |
| Binding IDs safely without authorization checks | IDOR/BOLA and cross-tenant access | Enforce authorization and data scoping |
| Trusting client-supplied `tenantId` | Can query another tenant's data | Obtain tenant context from verified identity |
| Returning full entities on every screen | Leaks sensitive fields and over-fetches | Use minimal projections/DTOs |
| Using admin database accounts | Magnifies impact if exploited | Apply least privilege |
| Logging full SQL and sensitive parameters | Leaks data via logs | Log selectively and mask sensitive values |

## 15. Process for Designing a Safe Query

When adding a data read or write feature, follow these steps:

1. Identify the use case and what data the user is permitted to access.
2. Design a request DTO or query criteria with explicit data types.
3. Obtain user/tenant context from server-side authenticated sources.
4. Include ownership or tenant conditions in the query when appropriate.
5. Write fixed SQL/JPQL and bind all values with parameters.
6. If query structure varies, use enums, allowlists, or typed query builders.
7. Cap page size, result counts, and supported filters.
8. Select only columns needed for the use case.
9. Use a least-privilege database account.
10. Test injection, cross-tenant access, role permissions, and performance against a suitable database.

If a query needs many dynamic predicates, build structured query criteria rather than passing SQL strings. If query logic reflects complex authorization rules, coordinate with the application service or authorization policy so all invocation paths enforce the same policy.

## 16. Key Takeaways

Safe querying begins with separating data values from query structure. JDBC `PreparedStatement`, Spring JDBC named parameters, JPQL parameter binding, and the Criteria API prevent input data from being interpreted as syntax. Identifiers and sort directions cannot be bound as values; map them through allowlists.

The data access layer encapsulates queries, parameter binding, mapping, and data limits. It does not replace authentication or authorization. A query free of SQL injection can still return someone else's data if tenant scope or resource permission checks are absent.

Obtain identity and tenant from verified context, return only required data, connect with a least-privilege database account, keep raw client queries out of the DAL, and never expose SQL in responses. Combine unit tests with integration tests on an appropriate database to verify syntax, access control, and runtime behavior.

A Data Access Layer with clear boundaries lets an MVC application govern queries consistently, lowers injection risks, and prevents presentation layers from accidentally dictating how the database is accessed.
