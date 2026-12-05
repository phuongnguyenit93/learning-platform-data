# CQL Parameter Binding and Controlling Dynamic Identifiers

In **Spring Data Cassandra**, data is read and written via `CassandraRepository`, `CassandraTemplate`, or directly using the Apache Cassandra Java Driver and CQL (*Cassandra Query Language*). A common mistake is concatenating user data into CQL strings to build queries: this both makes queries error-prone and can open the door to **CQL injection**. Even when values are safely bound, the application remains exposed if users can arbitrarily choose **table names, keyspaces, columns, sort directions, or filter structures**.

This lesson belongs to the **Security** chapter of the `SPRING_DATA_CASSANDRA` module and focuses on two techniques that must be used together:

1. **Parameter binding:** keeping input data separate from CQL syntax using placeholders and typed bound values.
2. **Controlling dynamic identifiers:** permitting selection only from application-defined table names, column names, and query templates, while verifying access permissions.

Because Cassandra is a distributed database, safe design also involves **partition keys**, query-driven tables, consistency levels, paging, and performance. A query free from injection can still be dangerous for authorization or cause heavy load if users can request arbitrary filtering.

After this lesson, you will be able to explain the limits of bind markers in CQL, use prepared statements in the Java Driver, structure safe queries in Spring Data Cassandra, build allowlists for dynamic identifiers, and write tests preventing cross-tenant access.

## 1. Distinguishing Bound Data from CQL Structure

Consider an API that looks up accounts by email. The following approach is **unsafe**:

```java
// WRONG example: do not use in applications.
String cql = "SELECT tenant_id, email, display_name " +
    "FROM users_by_tenant " +
    "WHERE tenant_id = " + tenantId +
    " AND email = '" + emailFromRequest + "'";

Row row = session.execute(cql).one();
```

If `emailFromRequest` contains quotes or CQL syntax characters, that value is injected directly into the command string. Depending on syntax and context, the statement may fail or change behavior unexpectedly. The danger **is not limited to "suspicious" strings**: an ordinary email containing an apostrophe can break the statement as well.

With a prepared statement, the command structure is sent separately and each value is bound with its data type:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement findByEmail = session.prepare(
    "SELECT tenant_id, email, display_name " +
    "FROM users_by_tenant " +
    "WHERE tenant_id = ? AND email = ?");

UUID tenantId = authenticatedTenantId;
String email = emailFromRequest;

Row row = session.execute(findByEmail.bind(tenantId, email)).one();
```

Here `?` marks the position of a **value**, not an arbitrary CQL fragment. The Driver encodes `UUID` and `String` into their typed representations at execution time; the contents of `email` are never re-parsed as operators or column names.

**Parameter binding prevents input from becoming query syntax.** It does not by itself verify whether the user is allowed to view the record, does not choose an efficient partition key, and does not prevent queries from intentionally returning excessive data.

### 1.1. What Can and Cannot Be Bound

| Component | Example | How to Handle |
| --- | --- | --- |
| Partition key value | `WHERE tenant_id = ?` | Bind `UUID` or matching CQL type |
| Clustering key value | `AND email = ?` | Bind typed value and validate business rules |
| Written value | `SET display_name = ?` | Bind, including strings with quotes and special characters |
| `LIMIT` value | `LIMIT ?` in supported CQL versions | Bind integer, while bounding valid range in application |
| Keyspace/table name | `FROM users_by_tenant` | **Cannot** bind as table name; select only from trusted allowlist |
| Column name | `SELECT display_name` or `ORDER BY created_at` | **Cannot** bind as column name; map display name to fixed column |
| Sort direction | `ASC` / `DESC` | Choose from a fixed set of options; verify valid clustering key |
| Statement clauses | `WHERE ...`, `ALLOW FILTERING`, `USING ...` | Choose fixed CQL templates; never concatenate user fragments |
| Consistency level, timeout, page size | Statement/Driver options | Set via API and app policy, never accept arbitrary syntax snippets |

A dangerous misconception:

```sql
-- INVALID: a bind marker cannot replace a table name.
SELECT * FROM ? WHERE tenant_id = ?;

-- INVALID: a bind marker cannot replace a column name.
SELECT * FROM users_by_tenant WHERE ? = ?;
```

If a table, keyspace, or column must vary by business case, the application must **select the query structure first**, and then bind the values.

## 2. Prepared Statements in the Apache Cassandra Java Driver

The example uses the **Java Driver 4.x** API (`com.datastax.oss.driver.api...`). First create the table tailored to the specific query:

```sql
CREATE TABLE IF NOT EXISTS users_by_tenant (
    tenant_id uuid,
    email text,
    display_name text,
    PRIMARY KEY ((tenant_id), email)
);
```

In this design, `tenant_id` is the **partition key** and `email` is the **clustering key**. The query from Section 1 provides the full key condition without scanning the whole table. This is an illustrative table: in real production systems, evaluate data distribution, partition size, unique email requirements, and all query paths before finalizing the schema.

### 2.1. Preparing the Query Structure Once

```java
import java.util.Optional;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class TenantUserReader {
    private final CqlSession session;
    private final PreparedStatement findByEmail;

    public TenantUserReader(CqlSession session) {
        this.session = session;
        this.findByEmail = session.prepare(
            "SELECT tenant_id, email, display_name " +
            "FROM users_by_tenant " +
            "WHERE tenant_id = ? AND email = ?");
    }

    public Optional<String> findDisplayName(UUID authorizedTenantId,
                                             String email) {
        Row row = session.execute(
            findByEmail.bind(authorizedTenantId, email)).one();
        return row == null
            ? Optional.empty()
            : Optional.ofNullable(row.getString("display_name"));
    }
}
```

`PreparedStatement` represents a pre-prepared CQL structure; each invocation creates a `BoundStatement` with its own values. This pattern avoids string concatenation from input, preserves explicit data types, and allows the Driver/cluster to reuse prepared metadata. There is no need to call `session.prepare(...)` on every request when the CQL structure is fixed. When genuinely distinct queries exist, the set of prepared templates should remain finite and manageable.

**Lifecycle note:** `CqlSession` typically lives for the lifetime of the application. Do not create a new session on every API request; it manages connections and Driver resources. A `PreparedStatement` is tied to its session/setup; when changing sessions or schemas, ensure prepared queries are updated appropriately.

### 2.2. Binding the Right Type in the Right Position

```java
PreparedStatement updateName = session.prepare(
    "UPDATE users_by_tenant " +
    "SET display_name = ? " +
    "WHERE tenant_id = ? AND email = ?");

session.execute(updateName.bind(
    displayNameFromRequest,  // String: position 0
    authorizedTenantId,      // UUID: position 1
    emailFromRequest         // String: position 2
));
```

Wrong ordering can cause type errors or update the wrong record. For statements with many parameters, you can use `boundStatementBuilder()` with positions or named bind markers when supported by your CQL/Driver version and team conventions; marker names are still part of the CQL statement **controlled by the developer**.

Do not convert every input into a string via `toString()` and concatenate it into CQL. For `UUID`, `Instant`, integers, collections, and other types, bind using the matching type and validate data before calling the Driver. Distinguish `null` from `UNSET` in mutations: depending on CQL context, `null` may create a tombstone whereas `UNSET` skips updating the column. Neither state is a mechanism for sanitizing input or bypassing validation.

### 2.3. Parameterization Does Not Mean the Whole Query Is Authorized

A statement can still behave improperly even when every value is bound:

```java
// Syntax may be safe from injection, yet business logic remains unsafe
// if tenantId comes directly from the request body without authorization checks.
session.execute(findByEmail.bind(
    request.tenantId(), request.email()));
```

**The source of the tenant ID must be trusted**: for instance, derived from an authenticated principal and checked for object-level permissions. A prepared statement bound with someone else's tenant ID can still read another tenant's data if the application permits it.

## 3. Safe Queries in Spring Data Cassandra

In Spring Data Cassandra, many fixed queries can be declared directly on a repository or built with `CassandraTemplate`'s `Query`/`Criteria` API. The goal is to **pass data values as parameters**, while table/column names and query paths are fixed by code.

### 3.1. Repositories with Fixed CQL

Example interface for a `TenantUser` entity whose composite primary key maps accurately to `users_by_tenant`:

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface TenantUserRepository
        extends CassandraRepository<TenantUser, TenantUserKey> {

    @Query("""
        SELECT tenant_id, email, display_name
        FROM users_by_tenant
        WHERE tenant_id = ?0 AND email = ?1
        """)
    Optional<TenantUser> findOneInTenant(UUID tenantId, String email);
}
```

`?0` and `?1` here are **Spring Data repository parameter placeholders**, handled by the framework when constructing the CQL statement. They do not mean "substitute arbitrary text fragments into the query." The table name `users_by_tenant` and column names stay fixed in the annotation. Entity mapping, composite keys, and parameter-to-query binding must be verified against your exact Spring Data Cassandra version.

Never interpolate table names into annotation strings from request values; query annotations describe static CQL managed by the framework.

### 3.2. `CassandraTemplate` with `Query` and `Criteria`

When building conditions via the Spring Data API, use fixed column names and pass values into `Criteria`:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public final class TenantUserLookup {
    private final CassandraTemplate template;

    public TenantUserLookup(CassandraTemplate template) {
        this.template = template;
    }

    public List<TenantUser> findOne(UUID authorizedTenantId,
                                    String emailFromRequest) {
        Query query = Query.query(
            Criteria.where("tenant_id").is(authorizedTenantId)
                .and("email").is(emailFromRequest)
        ).limit(1);

        return template.select(query, TenantUser.class);
    }
}
```

This follows modern Spring Data Cassandra API style; packages/methods can vary across versions, so adjust to your project dependencies. Inspect actual generated CQL in integration tests. When using `Criteria.where("email")`, `"email"` is a **code-fixed string**; never replace it with `Criteria.where(request.field())` without a strict allowlist and matching query design.

A useful rule of thumb: **for fixed query patterns, prefer the repository/Query API; for specialized CQL, use Driver prepared statements with bound data**. Whichever layer you choose, enforce authorization, result limits, and consistency levels.

## 4. Why Do Dynamic Identifiers Need Separate Controls?

Suppose an API lets users pick a dataset:

```http
GET /activities?dataset=recent
GET /activities?dataset=archive
```

A risky implementation takes the raw `dataset` parameter and concatenates it into the table name:

```java
// WRONG: external input becomes part of the CQL structure.
String cql = "SELECT * FROM " + request.getParameter("dataset")
    + " WHERE tenant_id = ?";
```

Even though the `tenant_id` filter is bound, the caller controls the `FROM ...` clause. A regex restricting characters does not turn a user-supplied table name into a business-approved choice.

### 4.1. Allowlist Mapping Business Choices to Physical Names

The solution is **mapping** a finite set of choices to **hardcoded table names**:

```java
public enum ActivityDataset {
    RECENT,
    ARCHIVE
}

private static String tableFor(ActivityDataset dataset) {
    return switch (dataset) {
        case RECENT -> "activities_recent_by_tenant";
        case ARCHIVE -> "activities_archive_by_tenant";
    };
}
```

The query is built using only the allowlisted name:

```java
String table = tableFor(dataset);
String cql =
    "SELECT tenant_id, activity_id, payload " +
    "FROM " + table + " WHERE tenant_id = ? AND activity_id = ?";

PreparedStatement prepared = session.prepare(cql);
Row row = session.execute(
    prepared.bind(authorizedTenantId, activityId)).one();
```

`RECENT` and `ARCHIVE` must be parsed from external input under explicit rules at the parser/endpoint; unsupported values must be rejected. Both tables must also share a schema compatible with the illustrative query. If each variant has its own CQL, prepare and reuse a **finite set of templates** rather than continuously preparing new structures from external text.

Here, string concatenation combines only **code-controlled constants**. Before letting a caller pick `ARCHIVE`, the application must still verify that caller is authorized to use the archive dataset. **Allowlists prevent arbitrary structure changes; authorization controls permission to use that structure.**

### 4.2. Do Not Rely on Identifier Escaping as the Sole Defense

CQL supports unquoted identifiers and double-quoted *quoted identifiers* with different case-sensitivity rules. However, adding quotes, escaping characters, or validating input with a regex like `[A-Za-z0-9_]+` **does not answer** whether the application authorizes access to that table name.

For instance, `system.local` or an internal table name might pass syntax checks, yet must never be placed into a query simply because it matches a regex. Prefer:

1. **Disallow identifier selection** if the use case only needs one table/column.
2. When options are needed, use a **fixed enum or map** from display names to physical identifiers.
3. If genuinely managing admin-created dynamic objects, separate the **privileged provisioning flow** from daily read/write APIs; maintain an approved object registry and verify permissions before use.

Builder APIs help produce valid CQL syntax, but **do not replace allowlists and authorization** if untrusted table/column names are fed into the builder.

## 5. Other Dynamic Elements: Sorting, Projections, Filters, and Limits

### 5.1. Sorting Must Fit the Clustering Model

Having a safe column name does not mean you can `ORDER BY` arbitrarily in Cassandra. `ORDER BY` is constrained by **partition keys and clustering columns**; Cassandra does not offer arbitrary sorting like a search engine.

Suppose a table serves user events within a tenant:

```sql
CREATE TABLE IF NOT EXISTS events_by_owner (
    tenant_id uuid,
    owner_id uuid,
    created_at timeuuid,
    payload text,
    PRIMARY KEY ((tenant_id, owner_id), created_at)
) WITH CLUSTERING ORDER BY (created_at DESC);
```

Because `created_at` is a clustering column, a fixed query template can let callers choose the scan direction within a partition:

```java
public enum SortDirection {
    NEWEST,
    OLDEST
}

private static String orderClause(SortDirection direction) {
    return switch (direction) {
        case NEWEST -> "DESC";
        case OLDEST -> "ASC";
    };
}

public PreparedStatement buildEventsStatement(
        CqlSession session, SortDirection direction) {
    String cql =
        "SELECT tenant_id, owner_id, created_at, payload " +
        "FROM events_by_owner " +
        "WHERE tenant_id = ? AND owner_id = ? " +
        "ORDER BY created_at " + orderClause(direction) + " LIMIT ?";
    return session.prepare(cql);
}
```

The `ASC`/`DESC` variants are chosen from an application-controlled enum. At execution time, bind `tenantId`, `ownerId`, and a validated `limit`. If a query omits the partition key or orders by an invalid column, Cassandra will reject it; **allowlists do not remove CQL and partition-model constraints**.

### 5.2. Row Limits and Pagination

Limits should be validated even when they can be bound:

```java
private static int checkedLimit(int requestedLimit) {
    if (requestedLimit < 1 || requestedLimit > 100) {
        throw new IllegalArgumentException(
            "limit must be between 1 and 100");
    }
    return requestedLimit;
}

int limit = checkedLimit(requestedLimit);
Row firstRow = session.execute(
    prepared.bind(authorizedTenantId, ownerId, limit)).one();
```

Here `LIMIT ?` is a bind marker **for a number**, not for CQL syntax. If the API returns a list, process `ResultSet` and paging appropriately rather than calling only `one()`; the snippet above only illustrates binding the limit.

Distinguish `LIMIT` from the Driver's `page size`: `LIMIT` caps the maximum rows CQL can return for the query, whereas page size throttles rows fetched per page while iterating results. A small page size alone does not stop a client from downloading the whole dataset if code iterates through every page. Client-supplied paging state must also be validated/scoped to the query and user context; it is **not a ticket** to read another tenant's data.

### 5.3. Filters and Projections

If an API accepts `sortBy=email`, `sortBy=createdAt`, `fields=...`, or `filter=...`, never concatenate those raw strings into `SELECT`, `WHERE`, or `ORDER BY`. Define **supported query shapes**:

| API Parameter | Appropriate Handling |
| --- | --- |
| `sort=recent` / `sort=oldest` | Map to two sort templates on valid clustering keys |
| `fields=summary` / `fields=detail` | Map to two fixed column lists |
| `filter=status` | Expose only when a table/query path supports it; bind the status value |
| `filter=anyColumn` | Reject when no designed query shape exists |
| `ALLOW FILTERING` from client parameter | Never let clients control this; evaluate queries and data cost independently |
| `limit=500000` | Reject or clamp to policy bounds per API contract |

**CQL injection and resource-exhaustion queries are two distinct risk classes.** A safely bound query can still scan huge partitions, traverse millions of tombstones, or page through excessive rows if an endpoint exposes too many options.

## 6. Protecting Multi-Tenant Data in a Distributed Model

In multi-tenant systems, **the tenant ID must be included in the key predicate per table design** and must come from an authenticated/authorized context. Filtering only by email, order ID, or an arbitrary ID without a tenant boundary can allow out-of-scope reads if the schema permits it.

```mermaid
flowchart LR
    A[HTTP Request] --> B[Authenticate token / session]
    B --> C[Verify tenant and operation permissions]
    C --> D[Select query shape from allowlist]
    D --> E[Bind authorized tenantId and data]
    E --> F[Java Driver / Spring Data Cassandra]
    F --> G[Correct tenant partition]
```

Suppose a request body contains `tenantId`. Never use that value directly as the query's partition key:

```java
// Do not do this: the caller can substitute any tenantId.
UUID tenantId = request.tenantId();

// Principle: authenticate/authorize at the application layer before binding.
UUID authorizedTenantId = accessContext.currentTenantId();
authorizeRead(accessContext, authorizedTenantId, requestedUserId);

session.execute(
    findByEmail.bind(authorizedTenantId, requestedEmail));
```

`accessContext` and `authorizeRead(...)` are illustrative application-layer APIs, not built-in Spring Data Cassandra classes. For users authorized across multiple tenants, you may accept a tenant selected in the request **after verifying membership/role**. The essential rule is that the partition key used to access data must fall within the authorized scope.

### 6.1. Where Is Authorization Enforced?

| Layer | Responsibility |
| --- | --- |
| API authentication | Identify a trusted caller/principal |
| Service authorization | Verify tenant, data type, action, and allowed object |
| Query shape + binding | Keep queries to designed templates with properly typed values |
| Cassandra roles/grants | Restrict the database connection account to authorized keyspaces/tables |
| TLS and secret management | Protect transport and credentials; never hardcode passwords in source |
| Audit, logs, metrics | Record operations and errors appropriately without leaking payloads or sensitive data |

Prepared statements **do not replace** Cassandra roles/permissions or service-layer tenant checks. The application's database account should hold **least privilege** on only the needed keyspaces/tables. An overly privileged account amplifies the blast radius of application bugs.

### 6.2. Tenant ID in the Partition Key Is Data Design, Not Authentication

Cassandra does not infer the HTTP user's identity from `tenant_id` in CQL. Even when every partition key starts with the tenant ID, if code reads that ID from untrusted input, users can still select someone else's partition. Conversely, if the service authenticates properly yet the table lacks the needed query path, adding `ALLOW FILTERING` is neither a sustainable operational nor security fix.

Systems with varied tenant sizes must also control **partition size**, data per query, pagination, and query-specific tables. Time buckets or composite keys may be required, while every query path must preserve tenant authorization checks.

## 7. Common Mistakes and How to Fix Them

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Concatenating `email` into CQL with single quotes | Input becomes query syntax | Use `WHERE email = ?` and bind `String` |
| Using `String.format`/templates for values | Still string concatenation; does not separate data from syntax | Use repository parameters or bound statements |
| Binding values while concatenating `request.table` | Caller controls dynamic identifier | Use a code-defined enum/map allowlist of table names |
| Letting users pick arbitrary column names | Can query out-of-scope columns or invalid query paths | Map UI fields to allowed columns and check permissions |
| Validating names with regex alone | Valid syntax does not imply authorization | Check allowlist membership + authorization |
| Reading `tenantId` straight from the request | Bound query can still read another tenant | Derive tenant from security context or authorize chosen tenant |
| Using `ALLOW FILTERING` for arbitrary filters | Can increase scans, latency, and cluster load | Design query-specific tables and limit filter capabilities |
| Preparing fresh CQL for every arbitrary option | Fragments query shapes, adds prepare overhead, hurts observability | Use finite templates and reuse prepared statements |
| Logging raw CQL with bound values | Leaks tokens, emails, PII, or sensitive payloads | Log operation ID, outcome, error category; redact values |
| Giving runtime account broad schema/DDL rights | Code bugs can alter/drop schemas or broaden access | Grant runtime only needed rights; isolate DDL in migrations |

### 7.1. Protecting Error Details

When Cassandra returns syntax, permission, or timeout errors, never send stack traces containing CQL statements or bound values to clients. At the API boundary, return a stable error code and correlation ID; in controlled internal logs, record category, operation name, timing, and appropriate driver node/trace IDs. **Do not hide errors from operations**, yet never put raw credentials or sensitive parameters into telemetry.

### 7.2. Never Blindly Retry Write Requests

A `WriteTimeoutException` does not confirm data was not written; retrying can cause duplicate side effects. Parameter binding protects query syntax, but **does not make updates idempotent**. For writes, design proper idempotency keys/business conditions and bounded retries; handle counters, list appends, and external service integrations with special care.

## 8. Security Testing for Binding and Dynamic Identifiers

Unit tests verify allowlist and authorization logic; integration tests against real Cassandra verify CQL binds properly and returns rows only from authorized partitions. You can use **JUnit 5 + Testcontainers Cassandra** for integration testing—there is no need to reproduce injection against production.

### 8.1. Recommended Test Cases

| Case | Input / Condition | Expected Result |
| --- | --- | --- |
| Value containing quotes | Email `o'hara@example.com` | Treated as literal data; does not break CQL |
| Syntax-like value | String `x' OR '1'='1` | Does not alter `WHERE` structure or read other rows |
| Allowlisted table | `dataset=recent` | Queries only the mapped table |
| Arbitrary table name | `dataset=system.local` | Rejected at validation before sending CQL |
| Arbitrary column name | `sortBy=tenant_id` when only `created_at` is supported | Rejected, never concatenated into `ORDER BY` |
| Out-of-bounds limit | `limit=100000` | Returns validation error or enforces configured cap |
| Cross-tenant attempt | Tenant A sends body containing tenant B | Does not read B's data; authorization blocks before query |
| Missing partition key in pattern | Free-form filter lacking a query shape | Rejected rather than issuing a broad scan |
| Insufficient credential grants | Runtime role attempts out-of-scope table | Cassandra rejects per grants |

### 8.2. Unit Test for Allowlists

The illustration below assumes the endpoint only accepts `recent` or `archive`:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DatasetParserTest {

    private static ActivityDataset parseDataset(String raw) {
        return switch (raw) {
            case "recent" -> ActivityDataset.RECENT;
            case "archive" -> ActivityDataset.ARCHIVE;
            default -> throw new IllegalArgumentException(
                "unsupported dataset");
        };
    }

    @Test
    void acceptsOnlySupportedDatasetValues() {
        assertEquals(ActivityDataset.RECENT,
            parseDataset("recent"));
        assertEquals(ActivityDataset.ARCHIVE,
            parseDataset("archive"));
        assertThrows(IllegalArgumentException.class,
            () -> parseDataset("system.local"));
        assertThrows(IllegalArgumentException.class,
            () -> parseDataset("recent; DROP TABLE users_by_tenant"));
    }
}
```

In real applications, the parser must handle `null`/missing values per API contract, and the service layer must also verify **the caller is authorized to use the selected dataset**. This unit test only proves name classification, not access rights or real CQL execution.

### 8.3. Integration Test for Values with Special Characters

Example using `users_by_tenant` in a test keyspace with a Testcontainers `CqlSession`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.Test;

@Test
void treatsSuspiciousLookingEmailAsPlainValue() {
    UUID tenant = UUID.randomUUID();
    String input = "x' OR '1'='1";

    PreparedStatement insert = session.prepare(
        "INSERT INTO users_by_tenant " +
        "(tenant_id, email, display_name) VALUES (?, ?, ?)");
    session.execute(insert.bind(tenant, input, "Exact match"));

    PreparedStatement select = session.prepare(
        "SELECT email, display_name FROM users_by_tenant " +
        "WHERE tenant_id = ? AND email = ?");
    Row row = session.execute(select.bind(tenant, input)).one();

    assertNotNull(row);
    assertEquals(input, row.getString("email"));
    assertEquals("Exact match", row.getString("display_name"));
}
```

In a full test suite, create the schema beforehand, isolate the test keyspace from production, and use fresh keys per test case. To prove **no cross-tenant reads**, seed the same email in two different tenants and verify each read returns only data belonging to the service-authorized tenant.

### 8.4. Testing Spring Data Mappings

When code uses `@Query`, `CassandraTemplate`, or custom repositories, integration tests should call **the exact application methods**, not only the Driver directly. Verify:

1. Queries with an `email` containing quotes still match the right record.
2. Methods never omit `tenant_id` from query conditions.
3. Query paths select only authorized tables/columns.
4. Data from other tenants never leaks even with matching emails/secondary IDs.
5. Page sizes, limits, and filter shapes fit partition design.
6. Invalid inputs are blocked **before reaching Cassandra**.

## 9. Implementation Flow for APIs with Dynamic Options

A safe workflow can be visualized as follows:

```mermaid
flowchart TD
    A[Request: filter, sort, dataset, limit] --> B[Authenticate caller]
    B --> C[Verify tenant/role and resource]
    C --> D{Dataset/sort/filter in allowlist?}
    D -- No --> R[Return validation error]
    D -- Yes --> E[Select fixed CQL template]
    E --> F[Validate partition key, limit, paging]
    F --> G[Bind typed values]
    G --> H[Execute via Spring Data or Java Driver]
    H --> I[Observe latency, errors, and return result]
```

These steps apply to order search APIs, per-user event feeds, tenant reports, and business dashboards. However, not every feature needs "dynamic CQL": most APIs should use **explicit query paths matching pre-designed tables**, making them easier to secure, measure, optimize, and tune for consistency levels.

### Pre-Code-Review Checklist

1. All values from users, message brokers, or external sources pass through **bind markers/typed APIs**, never concatenated directly into CQL.
2. Every dynamic table, keyspace, column, and sort direction comes from a **code-controlled allowlist**.
3. `WHERE` clauses align with designed **partition/clustering keys**; no free-form filters or `ALLOW FILTERING` driven by external input.
4. Tenant/resource IDs are authenticated and authorized before binding; queries never trust client-asserted IDs alone.
5. Limits and pagination are bounded so full partitions are not loaded unintentionally.
6. Prepared statements are reused across a finite set of templates; `CqlSession` lifecycle is managed.
7. Runtime roles hold least privilege; connections/secrets follow system security policy.
8. Logs and metrics omit sensitive bound values; timeouts and data errors are classified cleanly.
9. Tests cover strings with quotes/special characters, disallowed identifier choices, and cross-tenant attempts.

## 10. Self-Check Questions

1. Why does `WHERE email = ?` protect the email value while `FROM ?` cannot replace a table name?
2. If every value is bound, why is concatenating `request.table` into CQL still risky?
3. Can a table allowlist replace the authorization step? Give an example where a user is forbidden from viewing the archive.
4. Why is validating `[A-Za-z0-9_]+` insufficient to accept a keyspace or column name from a client?
5. If a tenant ID is bound yet taken straight from the request body, how can a user cross data boundaries?
6. Under what conditions does `ORDER BY created_at ASC/DESC` fit Cassandra's data model?
7. Why can an injection-safe query still overload the cluster if arbitrary filters or paging are allowed?
8. What should an integration test verify to prove a CQL-like string is stored and read back purely as **data**?
9. Do prepared statements guarantee a timed-out write is safe to retry?
10. Why must you verify both repository results and tenant permissions when testing multi-tenant applications?

**Remember:** Use **parameter binding** to keep *values* separate from *CQL syntax*. Use **allowlists and fixed query shapes** to control *dynamic identifiers/structures*. Finally, use **tenant authorization**, minimal database permissions, and query limits to ensure users access only authorized data along query paths suited to Apache Cassandra.
