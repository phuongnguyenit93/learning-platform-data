# Controlling User-Selected Sort Fields and Directions

> **Chapter:** Data Safety  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding durable data storage, data models, schemas, queries, indexes, transactions, isolation, and concurrency control; designing safe persistence boundaries for Java, security, error handling, schema evolution, and performance optimization.

## Learning Objectives

After this lesson, learners can:

1. Explain why **column names, `ORDER BY` expressions, and `ASC`/`DESC` keywords** cannot be bound as SQL values using `PreparedStatement`.
2. Identify **SQL injection** and data-exposure risks through sorting features even when `WHERE` conditions are already parameterized.
3. Design **allowlists for sort fields and sort directions**, mapping public API names to fixed server-owned SQL expressions.
4. Implement safe queries using Java/Spring JDBC, as well as restrict properties for Spring Data `Sort` and JPA Criteria queries.
5. Preserve deterministic ordering during pagination, enforce tenant/access boundaries, and measure index costs when supporting multiple sort orders.

## 1. Scenario: An API Allowing Users to Choose Ordering

An order-listing API might receive:

```text
GET /orders?sortBy=createdAt&direction=desc&page=0&size=20
GET /orders?sortBy=totalAmount&direction=asc&page=0&size=20
```

In the UI, this is a routine feature: the user wants newest orders first or lowest order totals first. At the persistence layer, `sortBy` controls **SQL column names/expressions**, while `direction` controls **SQL syntax**.

An easy concatenation mistake:

```java
// UNSAFE: both strings originate from the client.
String sql = """
    SELECT o.id, o.created_at, o.total_amount
    FROM purchase_order o
    WHERE o.tenant_id = ?
    ORDER BY
    """ + sortBy + " " + direction;

// Even though tenantId is bound with ?, the ORDER BY clause is concatenated arbitrarily.
```

If `sortBy` or `direction` contains commas, function calls, SQL comments, conditional expressions, or other syntax, the executed statement no longer matches the application's design. An attacker does not even need stacked statements to cause harm: **an arbitrary SQL expression accepted inside `ORDER BY` can inflate query cost, alter sorting logic, or create an information-inference channel**.

**Principle:** clients choose from **options published by the API**; clients must never supply raw SQL field names, aliases, function names, expressions, or sort directions straight into the query.

### 1.1. Data Values vs. SQL Statement Structure

| Component | Should it be concatenated directly from client input? | How to handle |
| --- | --- | --- |
| `tenant_id`, `status`, filter timestamps | No | Bind via `?` or named parameters. |
| `LIMIT` and `OFFSET` | No | Validate numeric range, then bind as values. |
| Column names in `ORDER BY` | No | Pick a **fixed expression** from a server-side allowlist. |
| `ASC` / `DESC` | No | Parse into an enum and emit a single fixed token. |
| `NULLS FIRST` / `NULLS LAST` | No | Define a fixed policy or bounded enum. |
| Table names, schemas, aliases, collations, SQL functions | No | Owned entirely server-side; never accept arbitrary strings. |
| Public field names like `createdAt` | Acceptable as **input data** | Match against an allowlist and map to fixed SQL. |

Parameter binding works for **values**, such as `WHERE tenant_id = ?`. It does not turn a parameter into a SQL language token.

```sql
-- NOT how to dynamically choose a column name:
SELECT id, created_at
FROM purchase_order
ORDER BY ?;
```

A placeholder in expression position is treated as a **parameter value**, not replaced by a SQL column name. Binding the string `created_at` does not make the database interpret it as a reference to the `created_at` column. Depending on context and DBMS, the statement may be rejected or simply sort by a constant, failing to achieve the desired behavior.

## 2. Sample Data and Feature

Consider a multi-tenant system with a PostgreSQL orders table:

```sql
CREATE TABLE purchase_order (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    total_amount NUMERIC(18, 2) NOT NULL CHECK (total_amount >= 0),
    status TEXT NOT NULL CHECK (
        status IN ('NEW', 'PAID', 'CANCELLED')
    )
);

CREATE INDEX ix_po_tenant_created_id
ON purchase_order (tenant_id, created_at DESC, id DESC);
```

The API supports only **three public fields**:

| API name | Permitted server SQL expression | Default |
| --- | --- | --- |
| `createdAt` | `o.created_at` | `DESC` |
| `totalAmount` | `o.total_amount` | As requested, otherwise `DESC` |
| `id` | `o.id` | As requested, otherwise `DESC` |

Attributes such as `tenant_id`, internal tokens, sensitive data, or arbitrary expressions **are excluded from the allowlist**. If a field is not permitted to be displayed or sorted by the current role, do not include it in that role's allowlist.

Recommended API contract:

- `sortBy` accepts only `createdAt`, `totalAmount`, or `id`; missing parameter defaults to `createdAt`.
- `direction` accepts only `asc`/`desc`; missing parameter defaults to `desc`.
- Unknown values, extra characters, SQL expressions, or internal field names must be **explicitly rejected** (e.g., HTTP 400), never spliced into SQL.
- `page` and `size` must be integers within permitted bounds to avoid overflow and oversized queries.
- Every query retains tenant/access predicates regardless of which sort field is selected.

Do not silently fall back to `createdAt` for unknown strings: returning an apparently successful response for an invalid request hides integration bugs and makes testing and monitoring harder.

## 3. Primary Defense: Server-Side Allowlist and Mapping

An **allowlist** is a finite set of business-meaningful choices declared in server-controlled code or configuration.

```mermaid
flowchart TD
    U["sortBy/direction from request"] --> V["Parse and validate"]
    V --> Q{"In allowlist?"}
    Q -- "No" --> E["400 Bad Request"]
    Q -- "Yes" --> M["Map enum -> fixed SQL fragment"]
    M --> P["Assemble ORDER BY strictly from trusted fragments"]
    P --> B["Bind WHERE/LIMIT/OFFSET values"]
    B --> DB[("PostgreSQL")]
```

Benefits of **mapping**, rather than using client names directly:

1. The API exposes `createdAt` while SQL uses `o.created_at`. Table structures can change without forcing clients to send DB column names.
2. Only reviewed fields can be sorted on, preventing exposure of internal structure and private data.
3. Computed fields can be defined via **fixed expressions** controlled by developers rather than letting users supply expressions.
4. Direction and `NULL` handling are explicitly controlled, staying consistent with indexes and pagination.
5. Tests can verify the **entire finite set of choices** instead of trying to anticipate every possible injection syntax.

### 3.1. Enums for Field and Direction

Every SQL name inside the enum **must be a reviewed literal**, never a string constructed from request data:

```java
import java.util.Locale;

enum OrderSortField {
    CREATED_AT("createdAt", "o.created_at"),
    TOTAL_AMOUNT("totalAmount", "o.total_amount"),
    ID("id", "o.id");

    private final String apiName;
    private final String sqlExpression;

    OrderSortField(String apiName, String sqlExpression) {
        this.apiName = apiName;
        this.sqlExpression = sqlExpression;
    }

    String sqlExpression() {
        return sqlExpression;
    }

    static OrderSortField parse(String raw) {
        if (raw == null || raw.isEmpty()) {
            return CREATED_AT;
        }
        for (OrderSortField field : values()) {
            if (field.apiName.equals(raw)) {
                return field;
            }
        }
        throw new IllegalArgumentException("Unsupported sort field");
    }
}

enum OrderSortDirection {
    ASC("ASC"),
    DESC("DESC");

    private final String keyword;

    OrderSortDirection(String keyword) {
        this.keyword = keyword;
    }

    String keyword() {
        return keyword;
    }

    static OrderSortDirection parse(String raw) {
        if (raw == null || raw.isEmpty()) {
            return DESC;
        }
        return switch (raw.toLowerCase(Locale.ROOT)) {
            case "asc" -> ASC;
            case "desc" -> DESC;
            default -> throw new IllegalArgumentException(
                    "Unsupported sort direction");
        };
    }
}
```

Only `CREATED_AT`, `TOTAL_AMOUNT`, `ID`, and `ASC`/`DESC` can enter the SQL structure. Even if a client sends `created_at`, `o.created_at`, `createdAt DESC`, commas, or SQL expressions, `parse` rejects them because they do not match public names.

Case sensitivity, whitespace handling, and defaults are part of the **API contract**. For example, field names are case-sensitive while direction is case-insensitive; that policy can change if documented clearly while still using an allowlist. No security rule requires using a broad regex like `[a-zA-Z_]+` to accept any "identifier-looking" column name.

### 3.2. Why "Filtering Dangerous Characters" Is Insufficient

A blacklist stripping single quotes, semicolons, or `--` still does not turn input into an **authorized field name**:

- `ORDER BY` accepts expressions, function names, operators, and many constructs beyond bare identifiers.
- Syntax variants, whitespace, encodings, and driver/DBMS differences can bypass blacklists.
- A **syntactically valid** SQL column name may still be unauthorized to access or prohibitively expensive to sort on.

**Identifier escaping/quoting** is necessary when a server genuinely must handle dynamic object names in a dedicated admin feature; it **does not replace** deciding whether the client is permitted to choose that object. For application sorting, an API-to-SQL allowlist is clearer and easier to test.

## 4. Spring JDBC: Assemble Trusted Fragments, Bind All Values

Example repository using `NamedParameterJdbcTemplate`. Both SQL fields and direction come from the enums in Section 3, while `tenantId`, `limit`, and `offset` remain bound:

```java
import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

record OrderView(
        long id, OffsetDateTime createdAt, BigDecimal totalAmount) {}

@Repository
public class OrderReadRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public OrderReadRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<OrderView> list(
            long tenantId,
            String rawSortBy,
            String rawDirection,
            int page,
            int size) {

        if (tenantId <= 0 || page < 0 || page > 500 || size < 1 || size > 100) {
            throw new IllegalArgumentException("Invalid paging parameters");
        }

        OrderSortField field = OrderSortField.parse(rawSortBy);
        OrderSortDirection direction =
                OrderSortDirection.parse(rawDirection);

        // These tokens come strictly from server-owned enums.
        String orderBy =
                field.sqlExpression() + " " + direction.keyword();

        // Guarantee deterministic ordering across ties.
        if (field != OrderSortField.ID) {
            orderBy += ", o.id " + direction.keyword();
        }

        String sql = """
            SELECT o.id, o.created_at, o.total_amount
            FROM purchase_order o
            WHERE o.tenant_id = :tenantId
            ORDER BY
            """ + orderBy + """

            LIMIT :pageSize OFFSET :offset
            """;

        long offset = (long) page * size;
        MapSqlParameterSource args = new MapSqlParameterSource()
                .addValue("tenantId", tenantId)
                .addValue("pageSize", size)
                .addValue("offset", offset);

        return jdbc.query(sql, args,
            (rs, rowNum) -> new OrderView(
                rs.getLong("id"),
                rs.getObject("created_at", OffsetDateTime.class),
                rs.getBigDecimal("total_amount")));
    }
}
```

Key parts:

- `OrderSortField.parse` **never returns raw input**; it returns only an enum with fixed fragments.
- `OrderSortDirection.parse` permits only `ASC` or `DESC`, never `NULLS FIRST` or arbitrary client expressions.
- `tenantId` and paging numbers are **values**, so they bind as named parameters. The query remains tenant-scoped.
- `ORDER BY ..., o.id ...` adds a unique tie-breaker so rows with identical `created_at` or `total_amount` sort deterministically. When already sorting by `id`, do not append it twice.
- Page and size are bounded; `offset` uses `long` to avoid `int` multiplication overflow. The `page <= 500` limit is an illustrative policy and does not by itself ensure deep offsets are fast.
- `OffsetDateTime` requires a compatible PostgreSQL/JDBC driver; verify actual mapping via integration tests.

**Authorization:** this example assumes `tenantId` is a trusted value from the service's authentication context. Never take `tenantId` from a query string and let clients view another tenant's data.

**Source code note:** Java text blocks require proper line-break syntax; the `sql` string above preserves a newline between `ORDER BY` and the column name. Never concatenate raw `sortBy`/`direction` anywhere else in the flow.

### 4.1. Resulting SQL for Valid and Invalid Choices

| API input | Actual `ORDER BY` generated |
| --- | --- |
| `sortBy=createdAt&direction=desc` | `ORDER BY o.created_at DESC, o.id DESC` |
| `sortBy=createdAt&direction=asc` | `ORDER BY o.created_at ASC, o.id ASC` |
| `sortBy=totalAmount&direction=asc` | `ORDER BY o.total_amount ASC, o.id ASC` |
| `sortBy=id&direction=desc` | `ORDER BY o.id DESC` |
| `sortBy=created_at` | Rejected; internal DB column names are not accepted. |
| `sortBy=createdAt%20DESC` | Rejected; client expressions are not parsed. |
| `direction=DESC%20NULLS%20LAST` | Rejected; direction is no longer one of the two allowed values. |

In logs, record the parsed `sortField=CREATED_AT`/`direction=DESC` for observability; if logging invalid raw input is necessary, cap length and strip sensitive data/control characters per logging policy.

## 5. Spring Data and JPA: Do Not Turn Arbitrary Property Names into Query Access

### 5.1. Spring Data `Sort.by`

Spring Data commonly allows:

```java
Sort sort = Sort.by(
    Sort.Direction.DESC,
    "createdAt"
);
```

This API is helpful when the property is **chosen and verified by the application**. However, never write:

```java
// AVOID: letting users pick property paths without an allowlist.
Sort sort = Sort.by(userProvidedProperty);
```

The issue goes beyond raw SQL-style string injection. Depending on module and query path, Spring Data/JPA performs property path checks, yet letting clients pick freely can target unpublished fields, nested associations, sensitive attributes, or expensive joins. Moreover, certain mechanisms explicitly permit unsafe sort expressions—such as `JpaSort.unsafe`—which **must never receive raw user input**.

Apply the allowlist before building Spring Data `Sort`:

```java
import org.springframework.data.domain.Sort;

public final class SafeSpringSort {
    private SafeSpringSort() {}

    public static Sort fromApi(String sortBy, String direction) {
        OrderSortField field = OrderSortField.parse(sortBy);
        OrderSortDirection dir = OrderSortDirection.parse(direction);

        // ENTITY property names, not SQL column names.
        String property = switch (field) {
            case CREATED_AT -> "createdAt";
            case TOTAL_AMOUNT -> "totalAmount";
            case ID -> "id";
        };

        Sort.Direction springDir = (dir == OrderSortDirection.ASC)
                ? Sort.Direction.ASC
                : Sort.Direction.DESC;

        Sort primary = Sort.by(springDir, property);
        return field == OrderSortField.ID
                ? primary
                : primary.and(Sort.by(springDir, "id"));
    }
}
```

In JPA, `createdAt`/`totalAmount` must be **mapped entity property names**, distinct from `created_at`/`total_amount` in SQL. If entity mappings change, update the **server-managed mapping table** rather than accepting free-form attribute names from clients.

### 5.2. JPA Criteria When Typed Expressions Are Needed

With JPA Criteria API, the server can select a `Path` via enum instead of concatenating SQL strings:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Expression;
import jakarta.persistence.criteria.Root;

// Inside a service/repository method with a valid EntityManager.
OrderSortField field = OrderSortField.parse(rawSortBy);
OrderSortDirection direction = OrderSortDirection.parse(rawDirection);

CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq = cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Expression<?> sortExpr = switch (field) {
    case CREATED_AT -> order.get("createdAt");
    case TOTAL_AMOUNT -> order.get("totalAmount");
    case ID -> order.get("id");
};

cq.select(order)
  .where(cb.equal(order.get("tenantId"), authorizedTenantId));

jakarta.persistence.criteria.Order primary =
        (direction == OrderSortDirection.ASC)
            ? cb.asc(sortExpr)
            : cb.desc(sortExpr);
jakarta.persistence.criteria.Order tieBreak =
        (direction == OrderSortDirection.ASC)
            ? cb.asc(order.get("id"))
            : cb.desc(order.get("id"));

if (field == OrderSortField.ID) {
    cq.orderBy(primary);
} else {
    cq.orderBy(primary, tieBreak);
}

List<PurchaseOrder> page =
    entityManager.createQuery(cq)
        .setFirstResult(offset)
        .setMaxResults(pageSize)
        .getResultList();
```

`PurchaseOrder` is an illustrative entity with properties `id`, `tenantId`, `createdAt`, and `totalAmount`; `authorizedTenantId`, `offset`, and `pageSize` must be validated/bounded beforehand. This example uses JPA Criteria to express query intent with a typed API rather than building `SQL ORDER BY` from client strings.

**Do not confuse Criteria API with automatic authorization:** omitting `tenantId` or letting clients select a sensitive path still violates security requirements. Allowlists and scope checks remain mandatory even when a framework guards against some forms of SQL syntax injection.

## 6. Stable Sorting and Pagination

### 6.1. Why Is a Unique Tie-Breaker Needed?

Suppose three orders share `total_amount = 150000`. A query writes only:

```sql
ORDER BY total_amount DESC
LIMIT 2 OFFSET 0;
```

SQL makes no ordering guarantee among rows with equal `total_amount`. The next page with `OFFSET 2` can return duplicates or skip rows if tie ordering shifts between executions, even when data has not changed.

Adding the unique key `id` produces a **total order** across a given result set:

```sql
SELECT id, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 7
ORDER BY total_amount DESC, id DESC
LIMIT 20 OFFSET 20;
```

Note: a tie-breaker stabilizes paging when the **dataset is static**. If orders are inserted, deleted, or change sort values between two requests, `OFFSET` can still shift positions. For large datasets, consider **keyset/seek pagination**, snapshots, or watermarks depending on API consistency guarantees.

### 6.2. Keyset Pagination for a Specific Choice

When sorting by `createdAt DESC, id DESC`, the cursor stores both fields:

```sql
SELECT id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = :tenantId
  AND (created_at, id) < (:cursorTime, :cursorId)
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

For the matching `ASC` order, the condition switches to `(created_at, id) > (:cursorTime, :cursorId)`. **Never accept `<` or `>` strings from clients**; code selects a fixed branch from the direction enum. Cursor values remain bound, and cursor types/formats must be validated beforehand.

When allowing sorting by `totalAmount` or multiple fields, keyset logic must match the **exact verified fields, directions, and tie-breaker order**. Cursors should bind to the tenant, filters, and sort contract version, and can be signed/validated to detect tampering. If keyset is not yet supported for a field, the API can cap deep pages or use only verified pagination mechanisms.

### 6.3. `NULL`, Collations, and Special Values

Consider `ORDER BY last_reviewed_at ASC` with `NULL` rows. PostgreSQL's default `NULL` placement depends on direction; if business logic requires consistency, the app must specify `NULLS FIRST` or `NULLS LAST` explicitly as **reviewed fixed fragments**.

Never let clients pass raw `NULLS FIRST` strings or `COLLATE` names into SQL. For text sorting, collations affect both sort order and index usability; standardize comparison rules, Unicode/casing semantics, and matching index types. For monetary data, use `NUMERIC`/`BigDecimal` rather than sorting prices as strings.

## 7. Restricting Sort Features to Protect Data and Performance

A field may be syntactically valid yet unsafe to expose for free-form sorting:

- **Sensitive information:** internal credit-risk scores, investigation flags, or private attributes can be inferred from ranking positions even when the column is omitted from `SELECT`.
- **Multi-table relations:** sorting by attributes on related tables can force expensive `JOIN`s, multiply rows, or break pagination semantics.
- **Unbounded expressions:** sorting by client-supplied expressions can spike CPU or access unexpected data.
- **Arbitrary multi-column lists:** an unbounded `sort=a,b,c,...` list makes query execution and index combinations hard to govern.

When multi-criteria sorting is needed, define a contract such as:

```text
createdAt:desc,totalAmount:asc
```

After parsing, **each `field:direction` pair** must pass the allowlist and a **maximum criteria limit**, never calling `split(",")` and splicing raw unverified strings. Handle duplicate fields, tie-breakers, and tenant predicates in a documented order.

Cap `size` and `page`, and never add a new sort field without measuring SQL/plans on realistic data. Without a matching index, `ORDER BY` may sort huge row sets just to return `LIMIT 20`.

### 7.1. Indexes Must Match Both Filtering and Ordering

To fetch the 20 most recent orders for a tenant:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = 7
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

The index `(tenant_id, created_at DESC, id DESC)` from Section 2 can satisfy both tenant filtering and ordered scanning without a large sort step. Supporting `ORDER BY total_amount` may require a different plan or dedicated index if the workload warrants it.

**Do not create an index for every possible sort combination** merely because the API offers options: indexes increase storage, write amplification, WAL volume, and maintenance cost. Inspect `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment, measuring p95/p99 latency, row counts, and sort memory before deciding.

`EXPLAIN ANALYZE` **actually executes the query**; be careful with write statements or functions with side effects. Read-only queries like the one above are safer to analyze yet can still consume substantial resources.

## 8. Separating Injection Prevention from Authentication and Authorization

Even with an allowlisted `ORDER BY`, a query remains unsafe if `WHERE` uses string concatenation or omits access checks:

```java
// WRONG: safe sorting cannot rescue concatenated filter conditions.
String unsafeWhere =
    "WHERE o.tenant_id = " + userSuppliedTenantId;
```

Sound design:

1. Controller parses `sortBy`/`direction` and bounds pagination.
2. Service retrieves **tenant and permissions** from the authenticated principal, never trusting client-asserted tenants.
3. Service passes the verified sort enum or validated DTO to the repository.
4. Repository uses fixed SQL/Criteria for data scope and binds all `WHERE` values.
5. Database enforces constraints and privileges; use Row-Level Security if appropriate for the multi-tenant model.
6. API returns only authorized fields without leaking details via errors, logs, or avoidable timing channels.

```mermaid
flowchart LR
    A["HTTP input"] --> B["Validate sort, pagination"]
    B --> C["Authorize tenant/role"]
    C --> D["Repository with selected sort"]
    D --> E["Fixed SQL fragments + bound values"]
    E --> F[("Database")]
```

**Defense in depth:** the application's DB user should hold least privilege; services enforce query limits, timeouts, and safe logging; request-layer `IllegalArgumentException`s map to input errors instead of leaking SQL stack traces externally.

## 9. Common Mistakes

| Mistake | Cause / risk | Right approach |
| --- | --- | --- |
| Concatenating `ORDER BY ` + `sortBy` | Client controls SQL structure. | Map `sortBy` via allowlist to fixed server tokens. |
| Using `ORDER BY ?` to bind a column name | Placeholders represent values, not identifiers. | Select columns via enum or Criteria API. |
| Concatenating client `ASC`/`DESC` directly | Client can inject syntax outside contract. | Enum containing only `ASC` and `DESC`. |
| Regex allowing letters and underscores | Syntactically valid names need not be permitted. | Allowlist public names and field permissions. |
| Escaping identifiers and assuming authorization | Escaping does not govern which fields are exposed. | Verify permissions, allowlists, and review expressions. |
| Passing raw properties to Spring Data `Sort` | Can allow sorting by unintended fields/paths. | Parse API field and map to fixed entity properties. |
| Passing user input to `JpaSort.unsafe(userInput)` | Permits arbitrary expressions in sort clauses. | Never pass untrusted content into unsafe sort APIs. |
| Sorting solely on a non-unique column | Multi-page results become unstable. | Add a unique tie-breaker; consider keyset/snapshots. |
| Allowing sorting on all fields because it is "read-only" | Leaks attributes, causes heavy sorts, widens attack surface. | Expose a purposeful field set per use case/role. |
| Bounding `sortBy` while ignoring `page`/`size` | Queries return huge row counts or expensive deep offsets. | Validate limit/offset/cursor and measure performance. |
| Refactoring sort while dropping `tenant_id` filter | Unauthorized cross-tenant data access. | Keep authentication, authorization, and mandatory predicates. |
| Letting the API accept DB column names directly | Couples clients to schema and leaks internal structure. | Expose stable public names mapped server-side. |

## 10. Security and Correctness Testing

**Test the valid selection set first:** check generated SQL for `createdAt`, `totalAmount`, and `id` in both `asc` and `desc`. For each field, include at least two rows with tied values and verify `id` breaks ties properly.

Then test invalid inputs:

| Input | Expectation |
| --- | --- |
| `sortBy=createdAt`, `direction=DESC` | Valid under case-insensitive direction policy. |
| `sortBy=created_at` | Rejected because it is not a public name in the allowlist. |
| `sortBy=createdAt DESC` | Rejected; no extra expressions allowed. |
| `sortBy=createdAt,price` | Rejected if API allows only a single field. |
| `sortBy=(SELECT 1)` | Rejected, string never enters SQL. |
| `sortBy=internalRiskScore` | Rejected if unpublished/unauthorized. |
| `direction=descending` | Rejected; does not match enum. |
| `direction=desc NULLS LAST` | Rejected; clients cannot supply SQL fragments. |
| `size=0` or `size=1000000` | Rejected for exceeding row-count bounds. |
| `page=-1` or out-of-range integer | Rejected, invalid paging values never reach the DB. |
| Tenant A queries Tenant B's ID/orders | Returns zero Tenant B data even when sort is valid. |

### 10.1. Integration Testing with PostgreSQL

1. Insert sample data for two tenants, including orders with identical `created_at` and identical `total_amount`.
2. Verify results are actually sorted in the API-requested order, not merely that HTTP 200 returned.
3. Supply unexpected sort inputs and confirm the API returns an input error; no SQL contains the raw invalid input.
4. Enable parameterized SQL logging in the test environment and verify `WHERE tenant_id` and `LIMIT`/`OFFSET` are bound.
5. Verify JPA `Sort`/Criteria actually reference the intended properties and never touch unauthorized fields.
6. Test concurrent inserts/updates during pagination; confirm offset limitations and cursor/snapshot behavior under stronger consistency requirements.
7. Measure `EXPLAIN`/latency for each permitted field; adjust the allowlist if an option creates unacceptable load.

Security tests are not merely "send a string with a quote and see if it crashes". A sound design provides **structural proof**: every dynamic SQL piece comes from reviewed enums/constants, while request data only enters parsing or parameter binding.

## 11. Hands-On Lab: Building a Safe Order-Listing API

**Context:** An API must support sorting by creation time, total amount, and ID. Users belong to specific tenants, and large lists need pagination. The team wants to prevent SQL injection while still letting users choose ascending or descending order.

**Tasks:**

1. Create the `purchase_order` table from Section 2 and seed rows for at least two tenants.
2. Write two allowlist enums: `OrderSortField` and `OrderSortDirection`. Neither enum may accept SQL expressions from clients as fields.
3. Implement a Spring JDBC repository with `NamedParameterJdbcTemplate`: build `ORDER BY` strictly from enums and bind `tenantId`, `limit`, and `offset`.
4. Add the `id` tie-breaker for deterministic ordering when orders share sort values.
5. Supply `tenantId` from the service's authentication context, checking roles if any field is restricted to specific user groups.
6. Write unit tests covering every valid field/direction pair plus inputs outside the allowlist. Verify generated SQL never contains unverified user strings.
7. Port the sort logic to Spring Data `Sort` or JPA Criteria, proving public-to-entity-property mapping preserves the allowlist.
8. Run `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment to evaluate `createdAt` and `totalAmount` sorts. Explain index costs and deep-pagination limits.
9. Test tied values, rows inserted/deleted between two requests, and a cursor mismatched with the current sort field.

**Self-Assessment Questions**

1. Why does binding `sortBy` into `ORDER BY ?` with `PreparedStatement` fail to select a column name?
2. What is the difference between validating with a "valid identifier" regex and mapping through an allowlist?
3. Why must `ASC`/`DESC` be controlled explicitly even though there are only two keywords?
4. In the SQL example, how does `o.created_at` differ from `createdAt` at the API and in a JPA entity?
5. If Spring Data `Sort` already validates property paths, why is an allowlist still needed from a security/business standpoint?
6. Why must `JpaSort.unsafe` never receive client input?
7. Why add `id` to `ORDER BY total_amount`? Does that fully solve issues when data changes between pages?
8. When using keyset pagination for `createdAt DESC`, what components must the cursor contain, and how does the comparison change for `ASC`?
9. What risk can a field absent from `SELECT` still pose if clients are allowed to sort by it?
10. Why are `size`/`page` limits and tenant predicates still mandatory even when `ORDER BY` is completely safe?

## Takeaways

**Data parameterization is necessary yet insufficient for user-selectable ordering.** Field names, SQL expressions, and `ASC`/`DESC` directions are **statement structure**, not values replaceable directly by placeholders. Never concatenate raw input into `ORDER BY`; parse it into an **allowlist** choice and map it to server-controlled fixed SQL fragments or entity properties/Criteria.

In Java applications, combine allowlists with parameter binding, pagination limits, deterministic tie-breakers, tenant boundaries, and access control. Measure execution cost for every permitted field and test both anomalous inputs and tied data. A sound design stops SQL injection, keeps the API stable, and protects performance and data consistency.
