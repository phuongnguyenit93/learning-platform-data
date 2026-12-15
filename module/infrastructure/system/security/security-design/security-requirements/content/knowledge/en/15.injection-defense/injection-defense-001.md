# SQL injection

## 1. SQL injection begins at the boundary between data and statement

A document search API receives a document title from the user. The developer wants to add that value to a `WHERE` condition, but concatenates it directly into the SQL string. When the input value contains characters that have meaning in the SQL language, the database can interpret part of the data as a condition or query structure.

**SQL injection** is a vulnerability that enables untrusted data to alter the syntax or logic of an SQL statement executed by the application.

The data source is not limited to UI input fields. It can come from query parameters, JSON, headers, imported files, message queues, partner systems, or a record already stored in the database. What determines the risk is how that data is used at the point where the statement is constructed.

In security requirements design, the goal should not be limited to “blocking strings with quotes.” An invariant must be established:

> Untrusted data must not become SQL syntax. Query structure is controlled by the application; dynamic values are passed using an appropriate binding mechanism.

This invariant must hold on every path to the database, including primary APIs, reports, background jobs, administrative functions, and stored procedures.

## 2. Minimal example: tenant condition bypassed

Suppose each document belongs to a tenant and a user is only allowed to search documents within their authenticated tenant. Here is an unsafe way to build the query:

~~~java
String sql =
        "SELECT id, title FROM document "
        + "WHERE tenant_id = " + authenticatedTenantId
        + " AND title = '" + requestedTitle + "'";
~~~

With a normal document title, the SQL string looks right. However, if `requestedTitle` is:

~~~text
x' OR '1'='1
~~~

The statement becomes:

~~~sql
SELECT id, title
FROM document
WHERE tenant_id = 42
  AND title = 'x' OR '1'='1'
~~~

Under standard SQL operator precedence, the expression above has the equivalent meaning:

~~~sql
WHERE (tenant_id = 42 AND title = 'x')
   OR ('1' = '1')
~~~

The always-true branch can cause the query to return documents outside tenant 42 if the database account and other control layers allow it.

This example does not require executing multiple statements, does not require a semicolon, and does not require opening another connection. Therefore, disabling multiple statements does not address the root cause of SQL injection.

Quotes in data can also be completely valid. A title like `O'Reilly guide` must be handled as ordinary data when required by business functionality. Forbidding quotes to mask string concatenation flaws both breaks functionality and fails to establish a provable security boundary.

The strings in this lesson are used solely for explanation and building verification criteria in an authorized environment, not as instructions for running queries against systems outside your scope of control.

## 3. From technical flaw to business risk

Impact depends on the query, database privileges, architecture, and data. Not every vulnerability carries every consequence, but the specification must examine the possibilities relevant to the system.

| Impact category | Example in the document platform | What needs protection |
|---|---|---|
| Loss of confidentiality | Reading another tenant's documents | Data partitioning and read permissions |
| Loss of integrity | Unauthorized modification of document status or metadata | Write permissions and business rules |
| Control bypass | Invalidating a check condition | Authentication/authorization flows |
| Loss of availability | Resource-intensive queries or data locking | Resource and operational limits |
| Schema disclosure | Error responses containing tables, columns, queries, or connection info | Error information surface |
| Incident blast radius | Runtime account holding broad administrative privileges | Scope of permissions on the connection account |

SQL injection differs from a pure authorization flaw. A properly bound query can still return another tenant's data if the application accepts `tenant_id` from the client without checking permissions. Conversely, having authorization checks in the controller cannot rescue a repository that lets input alter the statement.

Therefore, two independent conditions are required:

1. The statement preserves the boundary between code and data.
2. The statement and business flow access only resources the principal is authorized for.

## 4. Viewing through the source–sink flow

A useful analysis approach is tracing data from its source to the point of execution:

~~~mermaid
flowchart LR
    A[HTTP, file, queue, stored data] --> B[Parse and business validation]
    B --> C[Service resolves tenant and permissions]
    C --> D[Repository or query builder]
    D --> E[SQL template and parameter binding]
    E --> F[Driver and database]
~~~

**Source** is where data from outside the trust boundary enters the flow. **Sink** is the API or mechanism that causes SQL to be executed.

Sinks that must be controlled can include:

- `Statement.executeQuery` and similar execute methods.
- `Connection.prepareStatement` when the SQL string was already constructed using untrusted data.
- ORM native queries.
- JPQL/HQL built using string concatenation.
- Dynamic SQL inside stored procedures.
- Reporting tools that generate queries from configurations supplied by users or partners.

A string does not become trusted merely because it passed a validation function, was placed into an object, or was read from a database. You must examine whether it can still enter the syntax portion.

Infrequently used paths must also have owners: nightly exports, customer support utilities, and an internal administrative API may use the same data while constructing SQL differently.

## 5. Primary defense: parameterized query

A parameterized statement keeps SQL structure separate from dynamic values.

~~~sql
SELECT id, title
FROM document
WHERE tenant_id = ?
  AND title = ?
ORDER BY id
~~~

The application binds the tenant and title at the proper positions. A value containing quotes or the word `OR` is still processed as a value, not as a new SQL clause.

OWASP recommends using parameterized queries for dynamic data; unbindable structural parts such as column names or sort directions must be selected from a fixed mapping owned by the application. Manually escaping all input is error-prone and should not serve as the primary defense mechanism. [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html#primary-defenses)

Two points must be checked simultaneously:

- Which components make up the template string?
- Are untrusted values passed through the bind API, or were they already concatenated into the template beforehand?

The class name `PreparedStatement` does not guarantee safety if the SQL string passed in already contains directly concatenated input.

### A way PreparedStatement is still misused

~~~java
String sql =
        "SELECT id FROM document WHERE title = '" + requestedTitle + "'";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    // The SQL already contains input in its syntax portion before reaching here.
    statement.executeQuery();
}
~~~

Calling `prepareStatement` after string concatenation cannot restore a boundary that was already lost.

### JDBC example with binding

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class DocumentRepository {
    private final DataSource dataSource;

    public DocumentRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record DocumentSummary(long id, String title) {
    }

    public List<DocumentSummary> findByTitle(
            long authorizedTenantId,
            String requestedTitle
    ) throws SQLException {
        Objects.requireNonNull(requestedTitle, "requestedTitle");

        String sql = """
                SELECT id, title
                FROM document
                WHERE tenant_id = ?
                  AND title = ?
                ORDER BY id
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, authorizedTenantId);
            statement.setString(2, requestedTitle);

            try (ResultSet resultSet = statement.executeQuery()) {
                List<DocumentSummary> result = new ArrayList<>();
                while (resultSet.next()) {
                    result.add(new DocumentSummary(
                            resultSet.getLong("id"),
                            resultSet.getString("title")
                    ));
                }
                return List.copyOf(result);
            }
        }
    }
}
~~~

In this example:

- The SQL template does not depend on the contents of `requestedTitle`.
- `setLong` and `setString` pass values using the corresponding types.
- The tenant is a scope already established by the authentication/authorization layer; a method parameter does not by itself prove the caller has permission to choose that tenant.
- JDBC resources are closed via try-with-resources.
- Pagination, result caps, and timeouts still need to be designed according to the endpoint's operational requirements.

JDBC specifies `PreparedStatement` and typed setters for parameters. Type selection must be compatible with the actual SQL type and driver configuration. [Java PreparedStatement](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html)

There is no need to promise that every driver sends the same wire protocol format or always uses the same execution plan. The security requirement is to use the proper binding mechanism supported by the driver, with a template not influenced by input outside controlled structural branches.

## 6. Parts that cannot be replaced with a question mark

Parameter binding is primarily for **values**. Do not use placeholders to let users arbitrarily choose keywords, table names, or an SQL expression fragment.

The following example does not mean “sort by the column sent by the client”:

~~~sql
SELECT id, title
FROM document
WHERE tenant_id = ?
ORDER BY ?
~~~

Depending on the database, this may cause an error or sort by a constant value/expression; it is not a general-purpose identifier binding mechanism.

Parts that must be distinguished:

| Dynamic component | Design approach |
|---|---|
| Search name or value | Bind via parameter |
| Tenant ID, resource ID | Bind and check permission scope |
| Sort column name | Map from a finite set of choices to fixed column names |
| `ASC` / `DESC` | Enum or fixed mapping |
| Table name by report type | Fixed mapping and permission check to use the report type |
| `IN` list | Placeholder per value or supported collection mechanism |
| Filter condition | Typed filter model and allowed set of operators |
| Raw `WHERE` or raw SQL | Do not accept as ordinary business API data |

### Mapping for sorting

Suppose the API only allows sorting by ID or creation time:

~~~java
enum DocumentSort {
    ID_ASC("id ASC"),
    CREATED_DESC("created_at DESC, id DESC");

    private final String sqlFragment;

    DocumentSort(String sqlFragment) {
        this.sqlFragment = sqlFragment;
    }

    String sqlFragment() {
        return sqlFragment;
    }

    static DocumentSort fromApi(String value) {
        return switch (value) {
            case "id_asc" -> ID_ASC;
            case "created_desc" -> CREATED_DESC;
            default -> throw new IllegalArgumentException("Unsupported sort");
        };
    }
}
~~~

The repository can append the fragment from the enum to the template; search data remains bound:

~~~java
String sql = """
        SELECT id, title
        FROM document
        WHERE tenant_id = ?
          AND title = ?
        ORDER BY
        """ + sort.sqlFragment();
~~~

The `sort.sqlFragment()` string is a constant owned by the application, not a raw value from the request. The parsing flow must handle missing/null values per contract before entering the enum.

A regex allowing `[A-Za-z_]+` does not replace this mapping: it can block syntax characters yet still let the client choose a column the endpoint is not authorized to access. A syntactically valid identifier does not equate to permission to use it.

Quoting identifiers with a database function also does not automatically restrict users to selecting only business-permitted tables/columns. Structural control and authorization control must coexist.

## 7. IN, LIKE, and dynamic filters

### IN lists

Do not directly concatenate a CSV string from the client:

~~~java
// Unsafe if requestedIds is a raw string from the request.
String sql = "SELECT id FROM document WHERE id IN (" + requestedIds + ")";
~~~

One option is to parse into a typed list, cap the element count, and generate the corresponding number of placeholders. The value contents must not be used to build the SQL string.

~~~text
List [11, 27, 35]
    -> SQL fragment: IN (?, ?, ?)
    -> bind 11, 27, 35 in order
~~~

You must specify empty lists, duplicate values, invalid numeric types, and maximum element count. For the illustrative API, a maximum of 100 IDs can be chosen; the actual number must fit driver/database limits and operational needs.

Placeholders are generated from the **bounded element count**, not by “filtering dangerous characters” in CSV.

Some stacks support collection binding or SQL arrays. Choose the mechanism appropriate to the library and deployed database; do not assume every JDBC API expands a single parameter into multiple `IN` elements.

### LIKE

Binding must still be used for pattern matching:

~~~java
String sql = """
        SELECT id, title
        FROM document
        WHERE tenant_id = ?
          AND title LIKE ?
        """;

statement.setLong(1, authorizedTenantId);
statement.setString(2, "%" + searchTerm + "%");
~~~

Concatenating `"%"` into a **parameter value** differs from concatenating input into the SQL string. However, `%` and `_` have wildcard semantics in `LIKE`. If business logic requires literal matching, wildcards must be escaped according to rules and an `ESCAPE` clause appropriate to the dialect; this handles pattern semantics, not manually escaping quotes to build SQL.

Do not place a placeholder inside a string literal:

~~~sql
-- Not the way to bind a term for a contains search:
WHERE title LIKE '%?%'
~~~

### Filters and logical expressions

If the API supports combining filters, they should be parsed into a typed structure:

~~~text
field = status
operator = equals
value = PUBLISHED
~~~

The server maps field and operator to a finite set; only value is bound. Do not accept raw `WHERE` expressions and attempt to validate them with a forbidden keyword list.

Condition grouping must also be preserved properly:

~~~sql
WHERE tenant_id = ?
  AND (status = ? OR status = ?)
~~~

A query without injection can still leak data if the builder omits parentheses and lets `OR` escape the tenant scope. Query logic correctness is a separate requirement that must be verified.

## 8. ORMs and query languages are not inherently immune

ORMs help organize data access, yet still expose points that accept query strings. If input is concatenated into JPQL/HQL or native SQL, code–data boundary flaws can arise at that layer.

Unsafe example:

~~~java
String jpql =
        "SELECT d FROM DocumentEntity d WHERE d.title = '"
        + requestedTitle + "'";

entityManager.createQuery(jpql, DocumentEntity.class).getResultList();
~~~

Using named parameters:

~~~java
List<DocumentEntity> documents = entityManager
        .createQuery("""
                SELECT d
                FROM DocumentEntity d
                WHERE d.tenantId = :tenantId
                  AND d.title = :title
                ORDER BY d.id
                """, DocumentEntity.class)
        .setParameter("tenantId", authorizedTenantId)
        .setParameter("title", requestedTitle)
        .getResultList();
~~~

The entity and property names in the example are assumptions of the application model. `setParameter` passes a value for a query parameter; it does not make a JPQL string with concatenated input safe. Jakarta Persistence provides APIs to create queries and bind parameters to implement this separation. [Jakarta EntityManager](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html), [Jakarta Query](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/Query.html)

When using Criteria API or query builders:

- Verify values pass through APIs representing values/parameters.
- Dynamic fields must be mapped to properties permitted by the server.
- Do not pass raw SQL fragments from requests through an API named `expression` or `raw`.
- Native queries require the same standard as JDBC.
- If the framework accepts a sort object from the client, inspect the mechanism converting properties into expressions rather than assuming every configuration is safe.

OWASP provides parameterization examples for JDBC and JPA/Hibernate. Specific mechanisms depend on the stack, but the common principle is that values are passed separately from query content. [OWASP Query Parameterization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html)

An auto-generated framework repository method may be safe for values, while an adjacent custom native query method is unsafe. The unit of evaluation is each query construction and execution path, not the label “the project uses an ORM.”

## 9. Stored procedures: a safe call is not enough

A parameterized call to a stored procedure protects the boundary at that call site:

~~~java
try (var statement = connection.prepareCall(
        "{call find_document_by_title(?, ?)}")) {
    statement.setLong(1, authorizedTenantId);
    statement.setString(2, requestedTitle);
    statement.execute();
}
~~~

However, inside the procedure, input values can still be concatenated into dynamic SQL. In that case, the outer call was bound properly, yet the inner sink still receives data as syntax.

Requirements must cover:

1. Procedure calls use binding.
2. Procedures prefer static SQL with procedure parameters.
3. If dynamic SQL is genuinely needed, internal values continue to be bound using the database's mechanism.
4. Dynamic identifiers are selected from a fixed mapping, not merely quoted to allow access to arbitrary objects.
5. Execution privileges and effective privileges of the procedure are explicitly defined.

You must consider whether a procedure runs with invoker rights or owner rights depending on the database. A highly privileged procedure can substantially amplify impact when constructing unsafe SQL.

Broad administrative roles should not be granted to the application account just to “call procedures conveniently.” The specification must list permitted procedures and required target objects.

## 10. Second-order SQL injection: stored data is still data

A flaw might not manifest immediately when input is received:

~~~text
Step 1: User submits a name or report configuration.
Step 2: Application stores the data via a parameterized INSERT.
Step 3: Background job reads the data back.
Step 4: Job concatenates the data into SQL to generate a report.
Step 5: Database interprets that data as syntax.
~~~

Step 2 being safe does not make step 4 safe. This pattern is commonly called **second-order SQL injection**: data is stored first and only becomes a risk when used in another query later.

For example, a configuration table has a column `saved_filter_value`. This column holds data; it must not automatically become a `WHERE` fragment simply because it is “already in the database.”

Sources easily overlooked:

| Stored source | Downstream sink to control |
|---|---|
| Display name or document title | Report queries built via concatenation |
| Imported CSV file | Reconciliation job reading back and building SQL |
| Configuration from partner system | Export query builder |
| Values entered by administrator | Stored procedures or support tools |
| Message queue persisted for retry | Worker rebuilding query on reprocessing |

If the product genuinely features a capability for authorized users to write SQL, that is a separate capability with its own trust model and execution scope. It should not be disguised as a regular filter field sharing the business application's database account.

Injection defense requirements must be verified at **every use of data at a sink**, not only when data first passes through an API.

## 11. Where do input validation, escaping, and WAFs fit?

### Validation as a supplementary layer

Validation helps determine whether data makes sense for business logic:

- Resource ID has a valid type and range.
- Page size is within limits.
- Document title does not exceed the chosen length.
- Sort key belongs to the enum.
- Filter operator is within the supported set.

However, validation does not replace binding for valid text. A valid name containing a quote should not require a special string-concatenation exception.

Parsing an ID into a `long` can eliminate many invalid representations for that field, but it does not allow the whole system to drop parameterization or skip authorization checks on the ID.

### Manual quote escaping

A function like `replace("'", "''")` is not a general-purpose solution for every SQL context. It depends on dialect, encoding, and context; meanwhile identifiers, numbers, expressions, and downstream dynamic SQL are not addressed by a string-literal helper.

If code escapes a value and then binds it, data may be stored incorrectly because the escape sequence is treated as literal content. Mechanisms must not be mixed out of habit without identifying the statement construction point.

### WAFs and keyword filters

A WAF can contribute to detecting or temporarily mitigating certain attack patterns during remediation, but it does not prove that query construction is safe.

Blocklists for `SELECT`, `UNION`, `OR`, quotes, or semicolons can:

- Block legitimate data.
- Miss other contexts or representations.
- Fail to apply to background jobs, imports, or stored data.
- Create a false sense of resolution while the sink still concatenates strings.

The primary requirement must sit at the point of execution: properly bound values, structure from trusted mappings, and appropriate database privileges.

### Disabling multiple statements

This can be a hardening option depending on the driver/stack, but a single `SELECT` whose logic is altered can still leak data. Do not use this setting as sole evidence for SQL injection defense requirements.

## 12. Database privileges and blast-radius limitation

Preventing injection at the sink is the primary goal. At the same time, database privileges must limit impact if a path is missed.

For the illustrative document platform:

- A service that only searches documents does not need schema modification rights.
- Migration roles are separated from runtime roles.
- Read/write permissions are restricted to objects and operations the application truly needs.
- Reporting functions do not default to using an administrative account.
- Database access to the filesystem, extensions, OS tasks, or outbound connections is controlled per deployment requirements.
- Connection secrets are provisioned and managed for the specific workload.

Read-only permission can still allow broad data leakage if it reads across all tenants. Therefore, “read-only” does not equate to “safe from injection.”

Similarly, a read-only flag in a connection API should not be treated as the sole authorization boundary. Actual privileges enforced by the database must be verified.

### Multi-tenancy

Tenant predicates in the application, views, row-level policies, or other suitable mechanisms can be used. For each approach, you need to know:

- Where does tenant context come from?
- Who can modify that context?
- Which privileges can bypass the policy?
- Can the connection pool leave context over from a previous request?
- Do background jobs and reports go through the same mechanism?

Do not claim that having row-level security eliminates the need for parameterization. It is an access-limiting mechanism that must be independently configured and verified.

### Resource limits

Query timeouts, maximum page sizes, and limits on filter elements can reduce resource exhaustion risks. They do not replace preserving statement structure.

A properly bound query can still be too expensive, while an injected query does not need to run long to leak data. The two requirement types must be tracked separately.

## 13. Error handling and observability

When a query fails, the response to the client must not contain raw SQL, internal table/column names, stack traces, connection URLs, or credentials.

An illustrative response:

~~~json
{
  "code": "DATA_ACCESS_FAILURE",
  "message": "Unable to process request.",
  "requestId": "req-7c81"
}
~~~

Validation errors can use their own appropriate codes and messages. Do not turn every error into a success response or return “no data” to mask operational failures.

Internally, the following can be logged:

- Request/trace ID.
- Operation name or query template ID.
- Executing service and component.
- Error classification sufficient for investigation.
- Processing duration and failure status.
- Tenant/principal ID subject to log access controls and data policy.

Do not log every parameter or fully interpolated SQL by default. Titles, addresses, identifiers, and secrets may appear in parameters. APM/driver logging tools must also be configured properly, not just the application logger.

Logged data must be handled according to the log format so input containing newlines or control characters does not forge entries.

Alerts on spikes in syntax errors can be useful, but “seeing no SQL errors” does not prove there is no injection. A query with altered logic can be completely valid and return normal results.

## 14. Writing verifiable requirements

Saying “the system prevents SQL injection” is not enough to hand over to an implementation team. Scope and evidence must be stated.

| ID | Sample requirement | Expected evidence |
|---|---|---|
| SQLI-01 | Every untrusted value entering SQL/JPQL/HQL is bound via supported APIs | Source–sink review and query samples across every data access path |
| SQLI-02 | No raw input is concatenated into the template before prepare | Inspection of template construction sites, not just execute call sites |
| SQLI-03 | Dynamic identifiers, sort directions, and operators come from fixed mappings | Mapping review and rejected choice cases |
| SQLI-04 | Every document query applies an authenticated tenant/resource scope | Cases with same input across two tenants and unauthorized ID cases |
| SQLI-05 | Native queries, stored procedures, and background jobs meet the same binding standard | Sink inventory including infrequently invoked paths |
| SQLI-06 | Stored values are not reintroduced into SQL as syntax | Store-then-use cases in reporting/export |
| SQLI-07 | Runtime role holds no administrative or unapproved excess privileges | Grant inspection and operations denied by the database |
| SQLI-08 | Responses do not expose raw SQL, stack traces, or credentials | Database error cases in a verification environment |
| SQLI-09 | Logging/tracing complies with parameter masking policy | Inspection of logs across application, driver, and APM |
| SQLI-10 | Every new or modified query path has evidence preserving the code–data boundary | Reviews and regression cases tied to query paths |
| SQLI-11 | ID/filter lists enforce type, size, and empty-input behavior | Empty, over-limit, wrong-type, and multi-element cases |
| SQLI-12 | Tests check not just status codes but returned data and side effects | Comparison of row sets, tenants, permissions, and data mutations |

A requirement can be written more completely as follows:

> For document search and corresponding export functionality, title and filter values must be passed via binding. Sort keys are mapped from the published selection set to fixed fragments. Results must contain only documents within the authenticated principal's tenant and permission scope, even when input contains SQL-significant characters or was previously stored.

The evidence items in the table are a design verification plan. They are not a conclusion that a specific system or lesson content has undergone QA.

## 15. Designing safe and meaningful verification cases

Production data is not needed to verify a repository. Synthetic fixtures can be created:

~~~text
Tenant A:
  document 11: "O'Reilly guide"
  document 12: "Quarterly report"

Tenant B:
  document 91: "Internal plan"
~~~

All content is dummy data. Use an authorized test environment, limit scope, and ensure a way to observe data before and after.

### 15.1. Valid data containing quotes

**Given:** tenant A has a document titled `O'Reilly guide`.

**When:** an authorized user in tenant A searches for the exact title.

**Then:** the system finds the exact document without syntax errors and without requiring the client to manually escape quotes.

This case detects “forbid quotes” defenses that break legitimate functionality.

### 15.2. Strings resembling SQL expressions

**Given:** the fixture has no document titled `x' OR '1'='1`.

**When:** the client sends that exact string as the search value.

**Then:** it is handled as a literal title per contract; it does not become an always-true condition and does not return tenant B data.

Do not check only HTTP 200. A vulnerable implementation can also return 200 with excessive data.

### 15.3. Sort structure outside mapping

**Given:** the API permits only `id_asc` and `created_desc`.

**When:** the client sends a different sort value.

**Then:** the API rejects it per contract before that value is appended to SQL. There is no fallback branch using a raw string to “support flexibility.”

### 15.4. Second-order path

**Given:** a value containing quotes and SQL-like text is legitimately stored as data.

**When:** an export job reads that value back and executes a query.

**Then:** the value remains bound; it does not alter query structure, expand data scope, or mutate unintended records.

### 15.5. Bound parameter but broken authorization

**Given:** the resource ID query is properly bound.

**When:** a tenant A user requests ID 91 belonging to tenant B.

**Then:** tenant B's document is not returned. This case confirms that parameterization and authorization are enforced simultaneously.

### 15.6. Stored procedure or native query

**Given:** the API invokes a parameterized procedure/native query.

**When:** input flows through both the outer call and the internal SQL.

**Then:** verify that all sinks preserve binding; do not treat a safe outer call as sufficient evidence for the internal logic.

### 15.7. Database privileges

**Given:** the runtime role of the search function.

**When:** permissions are checked against the catalog of permitted and prohibited operations.

**Then:** excess privileges are denied by the database. Verification should use non-destructive checks in a prepared environment rather than attempting to delete real data.

### 15.8. Lists, patterns, and OR conditions

Dedicated cases are needed for:

- `IN` with an empty list and exceeding element count.
- `LIKE` with wildcard characters when the contract requires literal matching.
- `OR` filters not escaping the tenant predicate.
- Two statuses or multiple filter branches combined with proper parentheses.
- Pagination not dropping permission conditions in another query branch.

Expected outcomes must include the result dataset and business effects, not merely that the statement “ran without error.”

## 16. Evaluating evidence across multiple layers

No single tool proves every path is safe.

| Evidence type | Helps confirm | Limitation |
|---|---|---|
| Source–sink review | Where values enter, whether templates concatenate input | Can miss dynamically generated code or procedures |
| Unit/regression for builder | Correct mapping and grouping logic | Does not replace verification against real driver/database |
| Integration test | Binding and permissions work on the deployed stack | Covers only tested fixtures and paths |
| SAST | Detects some string concatenation flows or dangerous APIs | Has false positives/negatives |
| Dynamic testing | Detects anomalous behavior from APIs | Hard to cover all background jobs and second-order paths |
| Grant inspection | Limits database role impact | Does not prove query construction is safe |
| Log/trace observation | Supports investigation and incident detection | Absence of alerts does not mean absence of flaws |

A convincing conclusion typically connects three things: a query path inventory, evidence preserving the code–data boundary, and access-scope test results.

Do not require “no quotes in SQL logs” for acceptance. Valid data containing quotes may still appear in logs rendered by observability tools; what matters is whether it was bound as a value or concatenated into syntax.

## 17. When an unsafe query path is discovered

A remediation plan may include:

1. Identify all sources and every related sink, including export, batch, and stored data paths.
2. Move values to binding; replace structural parts with mappings or a typed query model.
3. Verify tenant/resource scope and grouping logic in the new query.
4. Verify the runtime role and remove excess privileges per privilege management processes.
5. Add regression cases for the specific root cause and legitimate data easily blocked by mistake.
6. Verify responses and logging do not leak additional data.
7. Assess the scope of data that may have been accessed or modified based on operational evidence.

If a WAF or temporary feature disablement is used to reduce exposure during remediation, establish an owner and removal criteria. Do not treat a newly added filter pattern as proof of completed remediation at the sink.

Query changes must also preserve valid behavior: Unicode, quotes, null fields, and supported filters. A patch that causes every query to fail is not a safe outcome ready for production.

## 18. Assumptions to avoid

| Assumption | Problem |
|---|---|
| “Using PreparedStatement makes it safe” | Template may already concatenate input before prepare |
| “Only admins enter it so it's trusted” | Admin privilege does not turn data into permitted syntax |
| “Data from the database is clean” | Can cause second-order injection |
| “Using an ORM means no SQL injection” | JPQL/HQL/native queries still have concatenation points |
| “Stored procedures are always safe” | Internals may construct unbound dynamic SQL |
| “Blocking quotes is enough” | Context-dependent, easily bypassed, and blocks valid data |
| “Disabling multiple statements is enough” | A single statement can still have its logic altered |
| “Identifier matches regex so it's fine to use” | Valid syntax does not equate to permission to select that object |
| “Read-only role carries no risk” | Can still read data beyond authorized scope |
| “No SQL errors means no injection” | An altered statement can be completely valid |
| “Binding tenant ID provides authorization” | A client-chosen tenant may still be unauthorized |
| “Only synchronous APIs need testing” | Batch, reports, imports, and retries may have different sinks |

## 19. Applied exercise

Design a document search feature with the following inputs:

~~~json
{
  "title": "O'Reilly guide",
  "status": ["DRAFT", "PUBLISHED"],
  "sort": "created_desc",
  "documentIds": [11, 12]
}
~~~

Create a specification answering these questions:

1. Where do tenant and principal come from, and who can select the search scope?
2. Which values are bound and which structures come strictly from mappings?
3. How are empty `IN` lists, multiple elements, and `OR` filters handled?
4. Do quotes and valid Unicode in title work properly?
5. Does an export job reusing stored input preserve the same boundary?
6. Which database permissions does the runtime role need?
7. What evidence confirms no other tenant's data is returned and query logic is unaltered?

A good specification for SQL injection enables implementers to identify data sources, execution points, permitted query structures, and verification methods. Only when data stays in data positions, structure is controlled by the application, and access rights are enforced independently can SQL injection defense requirements be clearly implemented and verified.
