# Limiting Execution Time and Scope of User-Controlled Queries in JPA

In an application using **Jakarta Persistence (JPA)**, users can control queries through search boxes, filters, sorting choices, result pages, reports, and export functionality. This is a legitimate need, but if the application turns every input choice into an arbitrary query without control, a single request can read too much data, perform expensive JOINs, hold a database connection for too long, or retrieve data outside the permitted scope.

For example, an endpoint:

~~~text
GET /api/products?sort=price&page=0&size=1000000
~~~

if the service passes the `size` value directly into `setMaxResults()` without a bound, the application can materialize a huge number of entities, creating pressure on heap, database connections, and serialization. Another endpoint that allows passing arbitrary `entity`, `field`, or JOIN structures can even create overly complex queries or leak unauthorized data.

Even with:

~~~java
query.setHint(
    "jakarta.persistence.query.timeout",
    2000
);
~~~

a **timeout is not a complete security boundary**: the provider/driver may not apply it as expected; the database may still do a lot of work before timing out; and returned data can still exceed authorization if tenant/ACL predicates are missing. Similarly, a `setMaxResults(50)` only limits the **number of result rows**, not guaranteeing that the database only reads or sorts 50 rows.

To limit user-controlled queries, you must design simultaneously:

1. **Data scope limits**: tenant, owner, organization, role, status, and access permissions.
2. **Query structure limits**: fields/operators/joins/sort keys from an allowlist; do not accept arbitrary JPQL/SQL.
3. **Size limits**: page size, total pages/offset or cursor, exportable row count, filter length.
4. **Time limits**: query/statement/lock/transaction/API timeouts at appropriate layers.
5. **Concurrent resource limits**: rate limits, concurrency caps, connection pools, job quotas, and circuit breakers.
6. **Observability and testing**: query plans, index usage, latency, timeout/cancellation, cross-tenant data, and bad load scenarios.

The goal is to build an API that remains useful for users while **not giving clients unlimited control over database cost or data scope**.

---

## 1. Learning Objectives

After this lesson, the reader will be able to:

- Distinguish data that users are allowed to choose from conditions that the server **must** enforce.
- Design search/filter/sort APIs based on allowlists and typed parameter binding.
- Use `setMaxResults()`, pagination, keyset cursors, and DTO projections appropriately.
- Identify expensive requests such as deep OFFSET, leading wildcards, overly deep OR trees, and joining multiple collections.
- Understand the meaning and limits of `jakarta.persistence.query.timeout`.
- Distinguish query timeout from lock timeout, transaction timeout, JDBC/network timeout, and HTTP deadline.
- Choose transaction/read-only semantics without holding locks and connections across unnecessary work.
- Build export/report workflows with quotas, checkpoints, cancellation, and access permissions.
- Design monitoring and integration tests for both correctness and resource limits.

## 2. Why Is This a Data Security Topic?

An application may be free of SQL injection and still suffer from **resource exhaustion**.

Scenarios:

~~~text
Request A:
  size = 1_000_000
  -> creates huge number of entities/DTOs
  -> heap and GC spike

Request B:
  sort = unindexedTextField
  -> DB sorts a large dataset
  -> high CPU/temp disk usage

Request C:
  freeText = "%a%"
  -> full table/index scan depending on DB

Request D:
  freely passes tenantId = another tenant
  -> cross-tenant data leak

Request E:
  exports all rows and calls repeatedly
  -> exhausts pool connections and bandwidth
~~~

These issues can cause **denial of service (DoS)**, resource exhaustion, and confidentiality violations. They are not merely query tuning concerns.

### Distinguishing Three Types of Risk

| Category | Example | Defense Layer |
| --- | --- | --- |
| Out-of-scope access | Viewing another tenant's orders | Authorization, tenant predicates, RLS where appropriate |
| Overly complex queries | Hard nested OR/JOIN/sort | Query-shape allowlist, complexity budget |
| Resource-heavy queries | Large pages, table scans, timeouts | Row/byte/time/concurrency limits |

A secure system must address **all three**, not just sanitize strings.

## 3. Trusted and Untrusted Data Flows

~~~text
Client request (untrusted)
  |
  +-- search text
  +-- requested sort
  +-- page size / cursor
  +-- filter operators
  |
  v
Controller: parse + validate
  |
  v
Application service:
  +-- authenticated identity / permissions
  +-- server-enforced tenant/owner scope
  +-- allowed query shape
  +-- maximum complexity + row budget
  |
  v
Repository / Criteria API:
  +-- bound parameters
  +-- stable ordering
  +-- bounded result
  +-- timeout hint
  |
  v
Database:
  +-- indexes / constraints / DB permissions
  +-- statement timeout / workload controls
  |
  v
Response: bounded, authorized DTOs
~~~

**Clients may choose certain criteria within the framework defined by the server; clients must not define security boundaries themselves.**

For example, `tenantId` should come from the authenticated principal/session rather than trusting `request.getParameter("tenantId")` to establish authorization.

## 4. Distinguishing Limits: Scope, Size, and Time

| Limit Type | Question | Example |
| --- | --- | --- |
| Authorization scope | Who can see which rows? | `tenant_id = currentTenant` |
| Query shape | What can the client filter/sort by? | Only sku, category, createdAt |
| Page size | How many rows at most to return? | 50 or 100 |
| Scan/window bound | How deep can they look? | Cursor, max offset |
| Query cost | How many joins/filters? | Max 5 filters, 1 join |
| Query execution timeout | How long can a statement run? | E.g. 2 seconds |
| Lock timeout | How long to wait for a lock? | E.g. 250 ms |
| Transaction timeout | How long can a unit of work last? | E.g. 5 seconds |
| Request deadline | How soon must the API complete? | E.g. 3 seconds |
| Concurrency budget | How many heavy queries simultaneously? | 4 search exports |

The thresholds above are **illustrative numbers only**. Different applications have different SLAs, DB capacities, and workloads; load testing is needed to choose appropriate values.

## 5. Do Not Let Clients Send Raw JPQL/SQL Directly

A dangerous design:

~~~java
String jpql = request.getParameter("jpql");
return em.createQuery(jpql).getResultList();
~~~

Clients can directly affect query structure, entity paths, joins, or critical conditions.

Similarly:

~~~java
String sort = request.getParameter("sort");
String jpql = "SELECT p FROM Product p ORDER BY p." + sort;
~~~

without an allowlist, user input is controlling the **JPQL structure**.

### The Right Way

Define a restricted API contract:

~~~text
Allowed filters:
  skuPrefix        -> startsWith(String)
  categoryId       -> equals(Long)
  active           -> equals(Boolean)

Allowed sorts:
  createdAt
  sku

Forbidden:
  arbitrary JPQL strings
  arbitrary entity names
  nested property paths
  arbitrary SQL functions
~~~

The service translates those valid API names into typed Criteria expressions or reviewed query templates.

## 6. Parameter Binding Prevents Value Injection, Not Workload Abuse

Wrong:

~~~java
String jpql =
    "SELECT p FROM Product p WHERE p.sku = '" +
    sku + "'";
~~~

Right:

~~~java
List<Product> result = em.createQuery(
        "SELECT p FROM Product p WHERE p.sku = :sku",
        Product.class)
    .setParameter("sku", sku)
    .getResultList();
~~~

Binding handles **values** safely with proper types, but it does not solve:

- Whether the user has permission to view Product.
- How many rows can be returned.
- Whether the query JOINs too many tables.
- Whether the `sku` value is overly long.
- Whether a suitable index exists.
- Whether the request consumes 30 seconds of DB time.

### Identifiers Cannot Be Bound Like Values

A field name or `ORDER BY` direction must not be injected into JPQL via arbitrary string concatenation. Map from an **enum/allowlist** to Criteria attributes.

## 7. Allowlist Fields/Operators Instead of Blacklisting

Example allowlist:

~~~java
enum ProductFilter {
    SKU_PREFIX,
    CATEGORY_ID,
    ACTIVE
}

enum SortField {
    SKU,
    CREATED_AT
}
~~~

Do not accept:

~~~text
field=product.supplier.secretPricing.discountRules...
~~~

simply because that path can be resolved by JPA. Entity mapping is **technical metadata**, not a public API authorization contract.

### Why Are Blacklists Less Safe?

When a model gains a sensitive field or a new association, a blacklist can easily forget to add it. With an allowlist, new features do not automatically become queryable by clients until reviewed.

## 8. Constrain Filter Complexity

A request DSL might allow:

~~~json
{
  "and": [
    {"field": "status", "op": "eq", "value": "ACTIVE"},
    {"field": "skuPrefix", "op": "startsWith", "value": "BK"}
  ]
}
~~~

But it should not accept an unbounded nested condition tree:

~~~text
OR
  OR
    OR
      AND
        EXISTS
          ...
~~~

Limits can include:

- Maximum 5 filter nodes.
- Maximum 1 or 2 nesting levels.
- Maximum 20 values in `IN`.
- Maximum 1 reviewed JOIN.
- Only operators defined per field.
- Disallow user-supplied subquery/function expressions.

These are **policy examples** that should be adjusted to business needs. The purpose is to prevent clients from constructing queries of arbitrary complexity.

## 9. Do Not Accept Arbitrarily Nested Association Paths

A filter:

~~~text
employee.department.company.region.country.name
~~~

can pull in many JOINs, unpredictable access paths, and data scope outside the API contract.

Instead of accepting full paths, expose public names:

~~~text
departmentCode = "ENG"
~~~

and let the server map it to **a reviewed query**.

### Limit JOIN Depth

If a query builder genuinely must be provided to internal admins, enforce max join depth, max association expansions, collection restrictions, and permission checks. Do not assume every attribute in the JPA Metamodel is "allowed to be searched".

## 10. Enforce Mandatory Tenant/Owner Predicates

Multi-tenant example:

~~~java
Long tenantId = currentPrincipal.tenantId();

TypedQuery<Product> q = em.createQuery(
    "SELECT p FROM Product p " +
    "WHERE p.tenantId = :tenantId " +
    "AND p.active = true",
    Product.class);

q.setParameter("tenantId", tenantId);
~~~

**The Tenant ID must come from the authenticated identity or server-trusted authorization context.** Do not accept an arbitrary `tenantId` from the client to establish access scope.

### What About Record-Level Permissions?

Tenant scope may not be enough. A user in the same tenant might only be allowed to view Products belonging to a certain location/department. Predicates may need to add `ownerId`, ACL joins, resource policies, or appropriate DB row-level security.

### Do Not Rely Only on Controller Filtering

If a repository path omits the tenant predicate, data can leak. Put security scope into reusable query specifications/service policies or DB-level RLS defense-in-depth, combined with integration tests.

## 11. Ensure Proper AND/OR Grouping

A critical logic bug:

~~~text
tenantId = currentTenant AND name LIKE 'A%'
OR categoryId = 10
~~~

Without parentheses, `OR categoryId = 10` can return rows belonging to other tenants.

### Correct Intent

~~~text
tenantId = currentTenant
AND (
  name LIKE 'A%'
  OR categoryId = 10
)
~~~

With Criteria API:

~~~java
Predicate tenant =
    cb.equal(root.get("tenantId"), trustedTenantId);

Predicate byName =
    cb.like(root.get("name"), prefixPattern);

Predicate byCategory =
    cb.equal(root.get("categoryId"), categoryId);

cq.where(
    cb.and(
        tenant,
        cb.or(byName, byCategory)
    )
);
~~~

The code illustrates predicate structure; optional filters and null params must be handled per contract. **Never allow a client to OR out of the server-enforced tenant scope.**

## 12. Layered Authorization Instead of a Single Filter

~~~text
API authentication
     |
     v
Service permission check
     |
     v
Mandatory tenant/owner predicates
     |
     v
Database permissions / RLS (if applicable)
~~~

Each layer addresses one part:

- Auth determines identity.
- Service checks actions like `product:read` or `product:export`.
- Query enforces row scope.
- DB permissions/RLS can reduce blast radius if code misses a `WHERE` clause.

### Caution with RLS

RLS has DB-specific semantics and must be set in the proper session/connection/transaction context, especially with connection pools. Do not assume that merely enabling RLS makes all SQL/native queries automatically safe if the session tenant context is misconfigured.

## 13. Query Result Size: setMaxResults()

JPA provides:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p ORDER BY p.id",
    Product.class);

query.setMaxResults(50);
~~~

Typically this retrieves at most 50 **root results** according to query semantics.

### But Do Not Confuse This with a Work Bound

To return 50 results ordered by:

~~~sql
ORDER BY unindexed_column
~~~

the database may still have to read/sort a very large set before taking 50 rows. A small `LIMIT` **does not guarantee small query CPU, disk I/O, sort memory, or scan cost**.

### Also Needed

- Appropriate indexes for filters/sorts.
- Restricted allowed sort keys.
- Bounded filter complexity.
- Statement timeout and concurrency budget.
- Query plan monitoring.

## 14. Page Size Must Be Validated Server-Side

Do not trust:

~~~java
int requestedSize =
    Integer.parseInt(request.getParameter("size"));

query.setMaxResults(requestedSize);
~~~

Because a client can send:

~~~text
size=1000000000
size=0
size=-1
size=2147483647
~~~

API design:

~~~java
static final int DEFAULT_PAGE_SIZE = 30;
static final int MAX_PAGE_SIZE = 100;

static int validatePageSize(Integer requested) {
    if (requested == null) {
        return DEFAULT_PAGE_SIZE;
    }

    if (requested < 1 || requested > MAX_PAGE_SIZE) {
        throw new BadRequestException(
            "size must be in range 1..100"
        );
    }

    return requested;
}
~~~

`BadRequestException` is an application-defined exception corresponding to HTTP 400 in the example.

### Reject or Clamp?

You can choose to reject so the client clearly sees the contract violation; clamping helps certain UX flows but easily masks abnormal requests. What matters is that **the server always enforces a hard maximum** and never passes through the client-proposed value as-is.

## 15. Pagination with OFFSET

Example:

~~~java
query.setFirstResult(pageNumber * pageSize);
query.setMaxResults(pageSize);
~~~

Risks:

- `pageNumber * pageSize` can overflow an `int`.
- Large `OFFSET` can force the DB to skip many rows.
- Under concurrent inserts/deletes, `OFFSET` easily duplicates or skips rows.
- `Page 1000000` can produce a very expensive query even for a small result.

### Validate Using `long` Before Casting

~~~java
static int validatedOffset(int page, int size) {
    if (page < 0) {
        throw new BadRequestException("negative page");
    }

    long offset = (long) page * size;
    long maxOffset = 10_000L;

    if (offset > maxOffset) {
        throw new BadRequestException(
            "Allowed page window exceeded"
        );
    }

    return Math.toIntExact(offset);
}
~~~

The threshold 10,000 is illustrative only. For large datasets, **cursor/keyset pagination** may be a better choice than deep `OFFSET`.

## 16. Keyset Pagination on a Stable Key

If Product has a `Long` ID with index/order support:

~~~java
TypedQuery<Product> q = em.createQuery(
    "SELECT p FROM Product p " +
    "WHERE p.tenantId = :tenantId " +
    "AND p.id > :afterId " +
    "ORDER BY p.id",
    Product.class);

q.setParameter("tenantId", trustedTenantId);
q.setParameter("afterId", afterId);
q.setMaxResults(size + 1);
~~~

`size + 1` indicates whether a next page may exist:

~~~text
requested size = 30
fetched rows = 31
return 30
hasNext = true
nextCursor = id of the 30th row
~~~

### Limitations

Keyset does not automatically solve scan cost if filters are poor or indexes do not match. Nor does it automatically create a consistent snapshot across multiple requests. If data changes, you need to consider cut-off/snapshot/version semantics.

## 17. Stable Sorting to Avoid Skipping/Duplicating Rows

Sorting by `createdAt` can have multiple rows with the same timestamp. If you only write:

~~~sql
ORDER BY created_at
~~~

the order among rows with equal values is unstable.

Usually you need:

~~~sql
ORDER BY created_at, id
~~~

The cursor holds both `createdAt` and `id`, with the corresponding keyset condition:

~~~text
createdAt > cursor.createdAt
OR (
  createdAt = cursor.createdAt
  AND id > cursor.id
)
~~~

When sorting descending or with mixed directions, the cursor predicate must be adjusted with the appropriate comparator and `NULL` ordering. Do not take an ID-only cursor and apply it to a non-ID sort order.

## 18. A Cursor Must Not Be Treated as an Access Permit

A client can alter:

~~~text
cursor=afterId:500000
~~~

If the server applies tenant/ACL predicates on every page, an arbitrary `afterId` only shifts the starting point and **cannot alter the authorization scope**.

### When Opaque/Signed Cursors Are Needed

A cursor can hold:

- Last sort values and unique tiebreaker.
- Filter hash/query version.
- Tenant/user context.
- Expiration.
- HMAC signature or encryption when confidentiality is needed.

Do not use a signed cursor in place of authorization. **Every subsequent page query must still re-apply tenant/ACL predicates**, regardless of whether the cursor signature is valid.

## 19. Data Time Range Limits

A reporting endpoint:

~~~text
GET /orders?from=2020-01-01&to=2026-12-31
~~~

could scan many years of data.

Policy design:

~~~text
Maximum window: 31 days
Allowed timezone: UTC-normalized instants
from < to
to <= now + allowedFutureWindow
No unlimited "all history" for regular search
~~~

The thresholds are examples; long historical reports can go through an authorized/quota-controlled export job rather than synchronous HTTP search.

### Use Half-Open Intervals

~~~text
createdAt >= fromInclusive
createdAt < toExclusive
~~~

Reduces ambiguity when handling millisecond/nanosecond precision and date boundaries.

## 20. Limiting Text Search and LIKE

An endpoint allowing arbitrary search:

~~~text
q=a
q=%a%
q=_____ 
~~~

can match many rows or trigger expensive scans.

Sample policy:

- Trim/normalize input per contract.
- Limit length, e.g., 2 to 64 characters.
- Only allow prefix search on indexed SKU where appropriate.
- Disallow arbitrary regex/leading wildcards.
- Escape `LIKE` wildcard characters if the user needs literal matching.

### Parameter Binding Does Not Automatically Escape LIKE Wildcards

`%` and `_` remain meaningful wildcards in SQL `LIKE` even when bound as parameters. If the semantics are literal prefix, escape properly according to the dialect/JPA query.

## 21. CriteriaBuilder.like with an Escape Character

Example helper for a `LIKE` literal prefix:

~~~java
static String escapeLikeLiteral(String value) {
    return value
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_");
}
~~~

Usage:

~~~java
String pattern =
    escapeLikeLiteral(skuPrefix) + "%";

Predicate bySku = cb.like(
    root.<String>get("sku"),
    pattern,
    '\\'
);
~~~

This is a Java example using backslash as the escape character and the Criteria API overload supporting `char escapeChar`. Verify SQL/driver/collation behavior on the real DBMS, especially when applying case-insensitive matching or vendor functions.

**Important:** escaping `LIKE` and binding parameters protect syntax/semantics, but **do not automatically create an index** or limit how many rows match.

## 22. Avoid Exposing Unbounded Full-Text Search via LIKE

Patterns like:

~~~sql
WHERE description LIKE '%word%'
~~~

typically struggle to use a B-tree index the way equality or a left-anchored prefix search does (depending on DB collation/index strategy).

When searching inside long descriptions is required:

- Consider a full-text index/search engine appropriate to scale.
- Restrict query length/terms.
- Forbid or bound expensive backtracking regexes.
- Apply pagination and server-enforced authorization filters.
- Benchmark worst-case queries.

Do not turn a single text box into a gateway for arbitrary user-invented SQL expressions.

## 23. Limit the Number of Values in IN

Input:

~~~text
GET /products?ids=1,2,3,...100000
~~~

can generate too many parameters, plan compilation overhead, or exceed DB/driver limits.

Example policy:

~~~java
if (ids.isEmpty() || ids.size() > 100) {
    throw new BadRequestException(
        "ids must have 1..100 values");
}
~~~

Also check:

- Whether IDs have the right type.
- Whether duplicates are removed.
- Whether the user has permission for each ID.
- Whether a batch endpoint or separately managed temp table should be used.

**An `IN` limit is a query-shape bound**, not a substitute for checking ownership/tenant on the records.

## 24. Limit JOIN, GROUP BY, and Aggregation

User-configurable queries might contain:

~~~text
group by category, brand, day, region, ...
count(distinct ...)
join products -> orders -> lines -> customers ...
sort aggregate descending
~~~

For standard APIs:

- Provide only a predefined set of reports.
- Limit group dimensions.
- Use summary/materialized views or pre-aggregation for heavy reports.
- Disallow arbitrary cross joins, recursive paths, or full-dataset distincts.
- Consider running reports on a background queue rather than in an HTTP request.

A `setMaxResults(50)` on a `GROUP BY` query can still require the DB to aggregate many rows **before returning 50 groups**.

## 25. COUNT Queries Also Have Cost

To return:

~~~text
totalElements = 2_346_000
totalPages = 23_460
~~~

the service may execute a `COUNT(*)` over the filtered dataset.

With complex filters/joins, counting can be as expensive as or more expensive than fetching one page.

### When Is Total Count Unnecessary?

A UI that only needs Next can use `size+1` results and return `hasNext`. In Spring Data, `Slice` is an abstraction that can be useful when total count is unnecessary, whereas `Page` often needs to compute the total in certain situations.

**Do not assume every request must include an exact total count.** If the business requires it, include the count in the query budget and measure it separately.

## 26. A Row-Limited Query Can Still Load a Large Graph

Example:

~~~java
List<Order> orders = em.createQuery(
        "SELECT o FROM Order o " +
        "JOIN FETCH o.lines",
        Order.class)
    .setMaxResults(50)
    .getResultList();
~~~

With a to-many fetch join and pagination, some providers may need in-memory pagination or have different semantics/performance constraints; the result can pull in a huge number of `OrderLine` instances.

### Design Approach

1. Query a page of Order IDs with a tenant filter and stable order.
2. Fetch the needed data for those exact IDs in a second query.
3. Or use a DTO projection/aggregation without materializing the full graph.

Measure SQL and heap; do not assume `setMaxResults(50)` means "at most 50 Java objects".

## 27. Prefer DTO/Scalar Projections for Read-Only Endpoints

Entity result:

~~~java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p",
        Product.class)
    .setMaxResults(50)
    .getResultList();
~~~

DTO:

~~~java
List<ProductRow> rows = em.createQuery(
        "SELECT NEW com.example.api.ProductRow(" +
        "p.id, p.sku, p.name, p.price) " +
        "FROM Product p",
        ProductRow.class)
    .setMaxResults(50)
    .getResultList();
~~~

DTOs reduce the risk of a JSON serializer traversing LAZY associations of a managed entity and can reduce memory/dirty-tracking overhead.

**DTOs do not replace authorization**: SQL projecting fewer fields can still read the wrong tenant if `WHERE` is missing.

## 28. Do Not Return Entity Graphs Directly from the API

If a JSON serializer accesses:

~~~text
Product
 -> Category
 -> Supplier
 -> SupplierContracts
 -> ...
~~~

it can cause N+1 queries, cycles, sensitive data exposure, and large response sizes even if the initial query was limited to 50 Products.

### Appropriate Approach

- Use response DTOs.
- Restrict exposed fields/relations.
- Choose explicit fetch plans.
- Avoid Open EntityManager in View as a substitute for domain/API design.
- Apply a response byte budget if supported by the system.

**Limiting rows at the repository is insufficient if response serialization accesses additional uncontrolled associations.**

## 29. Time Limits: Distinguish Multiple Layers

A request can spend time at:

~~~text
HTTP ingress/rate-limit
   |
   +-- Queue/cpu parse/validation
   |
   +-- Acquire DB connection
   |
   +-- Transaction begin
   |
   +-- Prepare/execute SQL
   |      |
   |      +-- Lock wait
   |      +-- CPU/IO/network
   |
   +-- Materialize entities/DTOs
   |
   +-- Serialize response
   |
HTTP response
~~~

A **query timeout** typically controls only part of SQL/JPA operation time and does not automatically limit connection pool wait time, total Java processing, or response streaming.

## 30. JPA Query Timeout Hint

JPA defines the standard hint:

~~~java
TypedQuery<ProductRow> query = em.createQuery(
    "SELECT NEW com.example.api.ProductRow(" +
    "p.id, p.sku, p.name, p.price) " +
    "FROM Product p WHERE p.tenantId = :tenantId",
    ProductRow.class);

query.setParameter("tenantId", tenantId);
query.setMaxResults(50);

query.setHint(
    "jakarta.persistence.query.timeout",
    2000
); // 2,000 milliseconds
~~~

Meaning: a **request/hint** for the maximum query execution time, expressed in **milliseconds** according to the Jakarta Persistence hint convention.

### Important: The Provider Might Not Support It

Standard timeout query hints do not guarantee a **hard deadline** strictly enforced across every provider/driver/DBMS. A provider may ignore an unsupported hint or map it to the closest available mechanism.

Do not conclude a query will definitely stop at exactly 2,000 ms without verifying end-to-end.

## 31. How to Verify That Query Timeout Takes Effect

In an integration environment:

1. Configure the provider and database identically to production.
2. Intentionally set a small query timeout.
3. Run a guaranteed-slow test query using an appropriate DB-specific fixture/test helper.
4. Observe actual elapsed time, exceptions, and DB session state.
5. Confirm that the JDBC/DB statement was actually canceled or bounded.
6. Check transaction rollback/cancellation aftermath.
7. Repeat with the deployed driver/provider version.

### Do Not Use Sleep or Heavy Queries in Production to Test

Timeout tests can consume CPU/lock resources. Use an isolated test database with time and session limits.

### Do Not Rely on `query.getHints()` as Sufficient Proof

The API accepting or returning a hint in metadata **does not prove** the database enforced the deadline as intended.

## 32. Query Timeout Differs from JDBC Statement Timeout

JDBC has:

~~~java
Statement statement = connection.createStatement();
statement.setQueryTimeout(2); // Units in seconds.
~~~

While the JPA standard hint uses:

~~~java
query.setHint(
    "jakarta.persistence.query.timeout",
    2000
); // Units in milliseconds.
~~~

### Why Is This Easily Confused?

The two APIs use different units. Providers may map the JPA timeout to JDBC mechanisms, but conversion/granularity depends on the implementation.

### Do Not Manipulate Underlying JDBC Statements Arbitrarily Beneath JPA

If the JPA provider creates `PreparedStatement`s itself, the application should not mix raw JDBC `Statement` lifecycles to force timeouts on another `Query` object unless there is explicitly supported integration.

## 33. Query Timeout Differs from Lock Timeout

JPA has the hint:

~~~java
query.setHint(
    "jakarta.persistence.lock.timeout",
    250
);
~~~

This hint relates to **waiting to acquire a pessimistic lock** on appropriate operations, not bounding total `SELECT`/`UPDATE` runtime.

### Lock Example

~~~java
Product p = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of(
        "jakarta.persistence.lock.timeout",
        250
    )
);
~~~

In JPA, lock timeout is a provider/DB-supported hint; effectiveness, precision, and fallbacks vary. Test on a real DB.

### Timeouts Can Still Happen Inside a Transaction

Under heavy database lock contention, the operation may throw `LockTimeoutException` or `PessimisticLockException` depending on transaction failure scope. Do not confuse this with `TransactionRequiredException` caused by missing a transaction in the first place.

## 34. Transaction Timeout Differs from Query Timeout

In Spring:

~~~java
@Transactional(
    readOnly = true,
    timeout = 5
)
public ProductPage search(...) {
    // ...
}
~~~

`timeout = 5` is typically interpreted in **seconds** in the Spring transaction annotation. It describes the timeout for a new transaction created by the appropriate transaction interceptor/manager.

### Limitations

- The method must actually be processed by the Spring transaction interceptor.
- A method joining an existing transaction usually does not reset the outer transaction's deadline.
- The manager/provider/driver determines how the deadline is applied to SQL.
- Transaction timeout does not automatically impose a hard timeout on the entire HTTP request/serialization.

**Do not use `@Transactional(timeout=5)` as proof that every query will definitely terminate after 5 seconds.**

## 35. Query, Transaction, Lock, and HTTP Deadlines: Comparison Table

| Mechanism | Typically Applies To | Does Not Automatically Guarantee |
| --- | --- | --- |
| JPA `jakarta.persistence.query.timeout` | SQL query execution hint | Hard API/request deadline |
| JPA `jakarta.persistence.lock.timeout` | Lock acquisition/wait hint | Total query execution bound |
| JDBC `Statement.setQueryTimeout` | Statement execution | Connection pool wait/serialization |
| Spring `@Transactional(timeout=...)` | Transaction policy | Canceling all threads/calls at the exact mark |
| DB statement timeout | Statement at database | Total web request deadline |
| Connection acquisition timeout | Waiting for connection pool | SQL execution duration |
| HTTP gateway timeout | Request/response lifecycle | DB statement stops automatically |
| Background job timeout | Job processing budget | Automatic query rollback without integration |

Timeouts are **multiple distinct rings of protection**. Define an overall deadline along with sub-budgets rather than thinking a single config value protects the entire system.

## 36. A Timed-Out Query Does Not Mean the DB Stopped Immediately

Depending on provider/driver/database:

- The cancel command may be sent asynchronously.
- The database may only check cancellation at a checkpoint.
- The network/socket may already have failed, leaving session state unknown.
- The transaction may be marked rollback-only or fail per DB semantics.
- Resource cleanup still needs to occur.

### How to Handle

1. Do not blindly reuse a failed transaction.
2. Let the transaction manager roll back/close resources per contract.
3. Return a controlled error without exposing internal SQL/schema.
4. Record metrics on the cause/cancellation outcome.
5. Retry only in a new transaction if the operation is designed to be idempotent and the error is transient.

**A timeout exception does not guarantee whether data did or did not commit across all scenarios.** For write transactions, unknown commit outcomes must be handled properly.

## 37. Database-Level Statement Timeout: Next Ring of Defense

Beyond JPA hints, DBMSs often provide workload control mechanisms, such as limiting statement/session/role duration in some databases.

### Benefits

- Does not depend solely on an application query hint.
- Can apply to all SQL from an app database role.
- Helps prevent runaway queries when the provider fails to cancel as expected.

### Configuration Risks

- Too low a timeout breaks migration/maintenance queries.
- Session-scoped settings can leak across pooled connections if not reset.
- Transaction-scoped settings have DB-specific semantics.
- Application roles and maintenance roles have different needs.
- Statement timeout does not limit response row counts/network bytes.

Coordinate with the DBA/platform team to configure based on the **actual DBMS/version**, rather than assuming a single SQL command is portable across all databases.

## 38. Example Timeout Budget for HTTP Search

Suppose a search endpoint SLA is:

~~~text
HTTP overall budget:       3,000 ms
Connection acquisition:     300 ms
DB statement budget:       1,500 ms
Lock wait budget:            250 ms
App mapping/serialization:   500 ms
Safety margin:               650 ms
~~~

These numbers are illustrative only. Sub-budgets may overlap and are not necessarily strictly additive due to actual execution mechanics.

### Do Not Let Any Layer Set a Deadline Larger Than Remaining Time

If a request has already spent 2.5 seconds in a queue, starting a query allowed 10 seconds does not fit a 3-second SLA. Advanced designs propagate **remaining deadline** across application tiers and pick appropriate timeouts, alongside separate database guardrails.

## 39. Timeouts Do Not Replace Concurrency Limits

Suppose a query runs at most 2 seconds, yet 1,000 users send heavy requests simultaneously:

~~~text
1,000 queries × up to 2 seconds
-> connection pool/CPU/IO can still be overwhelmed
~~~

You also need:

- Rate limits per user/tenant/API key.
- In-flight concurrency caps.
- Bounded request queues with backpressure.
- Separate quotas for exports/reports.
- Maximum page size and byte budgets.
- Fair scheduling for multi-tenant workloads.

### Do Not Let One Tenant Monopolize the Entire Pool

One tenant can issue many heavy queries and degrade other tenants. Per-tenant or workload-class quotas help protect shared availability.

## 40. Timeouts and Read-Only Transactions

In Spring:

~~~java
@Transactional(
    readOnly = true,
    timeout = 5
)
public ProductPage search(
        ProductSearchRequest request) {
    // ...
}
~~~

A read-only hint can help the transaction manager/provider optimize certain reads, but it:

- Does not replace tenant/ACL predicates.
- Does not strictly forbid every write across all DBs/providers.
- Does not automatically bound page size.
- Does not guarantee a DB-enforced statement timeout.
- Does not create indexes or fix query plans.

**Read-only, timeout, and authorization are three separate responsibilities.**

## 41. Long Transaction Durations Are Dangerous with Locking

A read-only search endpoint typically does not need pessimistic locking. Adding:

~~~java
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
~~~

can hold locks and cause contention with writers. Any lock mode other than `NONE` carries transaction requirements and concurrency implications.

### When Must You Lock?

For a "read then reserve inventory" use case, locking can be part of an atomic operation and must sit inside an appropriate transaction. For public search/reporting, pessimistic locking should generally not be used just "to be safer".

**Do not turn a search endpoint into a long-running lock-holding transaction.**

## 42. Domain Example for a Bounded Search API

Suppose we have the entity:

~~~java
@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    private Category category;

    protected Product() {}
}
~~~

`Category` is an entity with a corresponding ID; there is no need to materialize the entire relationship when search only returns a few Product fields.

Allowed API:

~~~text
skuPrefix: optional String 2..32
pageSize: int 1..100
afterId: optional positive Long

Response fields:
  id, sku, name, price
~~~

Do not expose arbitrary SQL, entity names, field paths, arbitrary JOINs, or a public `tenantId` parameter.

## 43. Request/Response DTOs

~~~java
public record ProductSearchRequest(
    String skuPrefix,
    int pageSize,
    Long afterId
) {}

public record ProductRow(
    Long id,
    String sku,
    String name,
    BigDecimal price
) {}

public record ProductPage(
    List<ProductRow> items,
    Long nextAfterId
) {}
~~~

In the example, the cursor advances by ascending ID. `nextAfterId == null` means no next page was detected at the time of the query.

A production API can use an opaque, signed cursor with filter hash/tenant/expiry, yet even with a signature, the query must still re-apply authorization on every request.

## 44. AuthorizationService Resolves a Trusted Tenant

~~~java
public interface AuthorizationService {
    Long requireCurrentTenantWithPermission(
        String permission);
}
~~~

The implementation retrieves the tenant from a server-trusted security principal/session and rejects requests lacking permission. **Never take a client-supplied `tenantId`** to scope the query.

If cross-tenant admin export is needed, it requires dedicated permission and auditing.

## 45. Criteria API: Scope, Cursor, Page Size, and Timeout

Spring example:

~~~java
@Service
public class ProductSearchService {

    private static final int MAX_PAGE_SIZE = 100;
    private static final int QUERY_TIMEOUT_MS = 1500;

    @PersistenceContext
    private EntityManager em;

    private final AuthorizationService authorization;

    public ProductSearchService(
            AuthorizationService authorization) {
        this.authorization = authorization;
    }

    @Transactional(readOnly = true, timeout = 5)
    public ProductPage search(ProductSearchRequest request) {

        if (request.pageSize() < 1
                || request.pageSize() > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                "pageSize must be in range 1..100");
        }

        if (request.afterId() != null
                && request.afterId() < 0) {
            throw new IllegalArgumentException(
                "Invalid afterId");
        }

        Long tenantId =
            authorization.requireCurrentTenantWithPermission(
                "product:read");

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<ProductRow> cq =
            cb.createQuery(ProductRow.class);

        Root<Product> root = cq.from(Product.class);
        List<Predicate> predicates = new ArrayList<>();

        // Mandatory authorization scope.
        predicates.add(
            cb.equal(root.<Long>get("tenantId"), tenantId)
        );

        predicates.add(
            cb.isTrue(root.<Boolean>get("active"))
        );

        if (request.afterId() != null) {
            predicates.add(
                cb.greaterThan(
                    root.<Long>get("id"),
                    request.afterId()
                )
            );
        }

        if (request.skuPrefix() != null) {
            String prefix = request.skuPrefix().trim();

            if (prefix.length() < 2
                    || prefix.length() > 32) {
                throw new IllegalArgumentException(
                    "skuPrefix must be 2..32 characters long");
            }

            predicates.add(
                cb.like(
                    root.<String>get("sku"),
                    escapeLikeLiteral(prefix) + "%",
                    '\\'
                )
            );
        }

        cq.select(
            cb.construct(
                ProductRow.class,
                root.get("id"),
                root.get("sku"),
                root.get("name"),
                root.get("price")
            )
        );

        cq.where(
            cb.and(predicates.toArray(Predicate[]::new))
        );
        cq.orderBy(cb.asc(root.get("id")));

        TypedQuery<ProductRow> query =
            em.createQuery(cq);

        query.setMaxResults(request.pageSize() + 1);
        query.setHint(
            "jakarta.persistence.query.timeout",
            QUERY_TIMEOUT_MS
        );

        List<ProductRow> fetched =
            query.getResultList();

        int count = Math.min(
            request.pageSize(),
            fetched.size()
        );

        List<ProductRow> items = List.copyOf(
            fetched.subList(0, count)
        );

        boolean hasNext =
            fetched.size() > request.pageSize();

        Long next = hasNext
            ? items.get(items.size() - 1).id()
            : null;

        return new ProductPage(items, next);
    }

    private static String escapeLikeLiteral(
            String value) {
        return value
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_");
    }
}
~~~

The code illustrates using imports from Jakarta Persistence Criteria, Spring Transaction/Service, Java collections, and the defined entity/DTOs. The controller must parse/validate input per the HTTP contract, then invoke the managed service through the Spring proxy.

### Defenses Present in the Example

- Tenant ID comes from the authorization service.
- `active` is a server-defined predicate.
- The user only chooses an optional prefix and cursor within defined bounds.
- The prefix is validated/escaped; the query uses Criteria.
- The query fetches at most `pageSize + 1` DTOs.
- Ordering is stable by ID.
- The JPA query-timeout hint is paired with a read-only transaction.

### Things the Example Does Not Guarantee on Its Own

- Good database index/query plan.
- Provider and JDBC driver enforcing the timeout accurately.
- Fine-grained per-Product permissions beyond tenant.
- Signed cursors or cross-request snapshot consistency.
- Response byte budgets and rate/concurrency limits.
- Monitoring and exception translation.

That is why repository code must be combined with API/database-level controls.

## 46. Dynamic Sorting: Map an Enum Instead of Concatenating JPQL

~~~java
public enum ProductSort {
    SKU,
    CREATED_AT
}
~~~

With Criteria:

~~~java
Path<?> path = switch (sort) {
    case SKU -> root.get("sku");
    case CREATED_AT -> root.get("createdAt");
};

cq.orderBy(
    cb.asc(path),
    cb.asc(root.get("id"))
);
~~~

The client selects from an allowlisted enum rather than sending arbitrary field paths. When sorting by `sku, id`, the cursor must contain both `sku` and `id`:

~~~text
sku > cursorSku
OR (sku = cursorSku AND id > cursorId)
~~~

If sorting by `createdAt`/descending, use the appropriate comparator/predicate. **Never use `afterId` alone with a sort order that is not based on `id`.**

## 47. Sorts/Filters Require Matching Indexes

For tenant-scoped search, a composite index might include tenant, active, and sort key columns, though optimal column order depends on selectivity, query predicates, and the database engine.

Use `EXPLAIN` or `EXPLAIN ANALYZE` on a representative dataset to observe:

- Rows scanned/returned.
- Full scans and sorts.
- Temporary tables/disk spills.
- Index usage.
- Lock waits.
- Estimated versus actual rows.

`LIMIT 50` and statement timeouts are supplementary bounds; they do not replace good query/index design.

## 48. Do Not Let Clients Choose Arbitrary Fetch Graphs

An endpoint:

~~~text
GET /orders?include=lines,customer,payments,events,logs
~~~

can unintentionally materialize a massive graph or even expose sensitive fields.

Support only reviewed response shapes:

~~~text
OrderListItem
OrderDetails
OrderFinancialSummary (permission required)
~~~

Each shape has its own DTO, query/fetch plan, authorization, and row/byte budgets. An API supporting dynamic includes must restrict association depth, collection fan-out, and combinations.

## 49. GraphQL and Query DSLs Also Need a Complexity Budget

If the application exposes a DSL/filter tree:

~~~text
deep nesting
many aliases
multiple collection expansions
expensive aggregate/regex operators
unbounded OR branches
~~~

then enforce:

- Maximum query depth.
- Maximum filter nodes.
- Maximum selected fields.
- Maximum JOIN/collection expansions.
- Per-field authorization.
- Result size/deadline budgets.
- Rate/concurrency limits.

The JPA Metamodel can confirm a field exists, **not prove that the field is allowed for public querying**.

## 50. Row Limits and Response Byte Limits

`setMaxResults(100)` can still return huge byte counts if each row contains a CLOB, large JSON, base64 data, or nested collections.

In addition to a row maximum, consider:

- Projecting only needed columns.
- Excluding BLOBs/CLOBs on list endpoints.
- Maximum response bytes.
- Separating file/media download endpoints with authorization.
- Streaming with backpressure.

**Row count and byte count are two distinct cost units.**

## 51. Continuous Pagination Can Still Cause Load

A bot can request page size 50 yet iterate through 100,000 pages continuously. Limiting each page is still insufficient.

You can set:

- Max cursor lifetime.
- Per-user search request quota.
- Per-tenant query budget.
- Maximum accessible window for synchronous APIs.
- Separate export workflows when the full dataset is needed.

A signed or encrypted cursor only partially protects cursor integrity/confidentiality; it does not replace authorization, query complexity limits, or rate limiting.

## 52. Large Data Exports Should Have a Dedicated Workflow

Instead of:

~~~text
GET /api/orders/export?all=true
~~~

which holds an HTTP request and DB connection for a very long time, use:

~~~text
POST /exports
  -> authenticate + authorize
  -> validate filters and quotas
  -> create ExportJob(PENDING)
  -> return jobId

Background worker:
  -> acquire quota
  -> fetch bounded chunks
  -> write output incrementally
  -> checkpoint progress
  -> mark COMPLETE/FAILED/CANCELED

GET /exports/{jobId}
  -> check owner and tenant

GET /exports/{jobId}/download
  -> authorize again, limited retention
~~~

### Background Does Not Mean Unbounded

Jobs still need max rows, bytes, runtime, concurrent workers, queue length, cancellation, and cleanup. Do not turn a synchronous DoS into an **unbounded job queue**.

## 53. Admission Control per User and Tenant

Illustrative policy:

~~~text
Regular search:
  20 requests/minute/user
  100 requests/minute/tenant

Heavy report:
  2 concurrent jobs/tenant
  5 queued jobs/tenant

Export:
  max rows: 1,000,000/job
  max bytes: 500 MiB/job
~~~

These numbers are not mandatory standards; evaluate them based on SLA/capacity and user base. Use distributed quota storage/admission control when running across multiple instances rather than a per-node in-memory `HashMap`.

### Ensuring Fairness

Per-user quotas prevent a single account from abusing the system; per-tenant quotas prevent one organization from consuming the entire pool/database capacity of other organizations.

## 54. Backpressure and Bounded Work Queues

An unbounded queue fails to protect the system when reports/exports arrive too quickly.

~~~text
Incoming requests
       |
       v
 Admission control
   /        \
Quota OK   Quota exhausted
   |         |
   v         v
Bounded     Reject/defer
queue       with clear retry policy
   |
   v
Limited workers
   |
   v
Bounded queries
~~~

Bound:

- Number of queued jobs.
- Number of concurrently running jobs.
- Time spent waiting in the queue.
- Runtime per job.
- Retries and idempotency.
- Rows/bytes exported.

If a worker is canceled, release resources and avoid leaving DB statements/cursors consuming capacity unexpectedly.

## 55. The Connection Pool Is a Shared Resource

A heavy query can occupy a JDBC connection. Many concurrent queries will force other requests to wait for connections, or even time out at the pool.

### Monitor

- Pool active, idle, and pending acquisition counts.
- Connection acquisition latency.
- DB query duration.
- Transaction duration.
- Lock waits, blocking sessions.
- Canceled statements and session cleanup.

An HTTP timeout does not mean the database stops the query immediately. Tie cancellation semantics and pool/resource lifecycles to DB-specific safeguards.

## 56. Do Not Hold a Transaction Across Long External Calls

Example:

~~~text
BEGIN TRANSACTION
   Read 5,000 Orders
   Call external analytics API (20 seconds)
   Write export metadata
COMMIT
~~~

The transaction may hold connections, locks, or snapshot resources for far too long.

### Better Approach

Separate report state transitions:

~~~text
TX1: create ExportJob(PENDING), commit

Background worker:
  query bounded chunks
  write to object storage

TX2: mark ExportJob(COMPLETE), commit
~~~

If the business requires a consistent snapshot across chunks, design an explicit isolation/cut-off/export snapshot strategy. Mechanically splitting transactions without considering consistency is wrong.

## 57. Handling QueryTimeoutException

JPA may throw `QueryTimeoutException` on query timeout with semantics where the transaction is not marked globally for rollback, or the provider may wrap a different exception.

### Do Not Confuse Timeout with Empty Results

Wrong:

~~~java
try {
    return query.getResultList();
} catch (PersistenceException ex) {
    return List.of();
}
~~~

A timed-out query **does not mean the database has no matching rows**. Returning an empty list can mislead the client into thinking the search succeeded with zero results.

### The Right Way

- Classify the exception and cause chain.
- Let the transaction owner roll back/clean up according to actual state.
- Return an explicit, controlled error.
- Record timeout metrics without exposing sensitive SQL/bind values.
- Retry only when transient and within budget.

## 58. LockTimeoutException and PessimisticLockException

If an endpoint attempts to acquire a pessimistic lock:

~~~java
em.find(
    Product.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

you may encounter:

| Exception | Handling Direction |
| --- | --- |
| `LockTimeoutException` | Lock wait timeout per operation/DB semantics |
| `PessimisticLockException` | Lock acquisition failed; transaction effects must be checked |
| `TransactionRequiredException` | Operation requires a transaction, but none is active |

Do not lump them all together as "query too slow". Having a transaction but failing to acquire a lock is a different concurrency problem from missing a transaction or doing a full-table scan.

## 59. Timeouts and Transaction State

After cancellation:

- The database may have canceled the statement.
- The transaction may be rollback-only or require rollback, depending on provider/DB.
- The connection/session may need cleanup.
- For a write request, the commit outcome may be unknown if the connection drops.

### Do Not Continue on a Failed Transaction

Do not catch an exception and run further queries on the same persistence context/transaction if the provider/database has marked it invalid/rollback-only.

### For Retried Write Operations

Retry only in a **new transaction** using an idempotency key, and verify the outcome when commit state is ambiguous. Never create duplicate orders/payments just because the client saw a timeout.

## 60. Mapping Errors to HTTP Responses

An API may adopt a policy such as:

| Condition | Typically Appropriate HTTP Status |
| --- | --- |
| Invalid input, oversized request, unsupported filter | 400 |
| Unauthenticated | 401 |
| Authenticated but unauthorized | 403 |
| Rate limit/tenant quota exceeded | 429 |
| DB/dependency temporarily unavailable | 503 |
| Gateway timeout | 504 |
| Unexpected server error | 500 |

These are **API design suggestions**, not mandatory JPA exception → HTTP status mappings. Actual choices depend on the request pipeline and which layer failed.

### Error Payload

Should contain:

~~~json
{
  "code": "SEARCH_LIMIT_EXCEEDED",
  "message": "Maximum page size is 100.",
  "requestId": "trace-id"
}
~~~

Never return raw SQL, stack traces, schema names, unauthorized tenant IDs, or database connection details to the client.

## 61. Retry Storms After Timeouts

A loop:

~~~text
Query timeout
  -> Client retries immediately
  -> Query timeout
  -> Client retries immediately
  -> ...
~~~

can overload the database even further.

### Recommended Policy

- Never retry invalid-input or quota-exceeded errors.
- Limit retries to transient failures.
- Use backoff and jitter.
- Send `Retry-After` when appropriate.
- Enforce a global retry budget.
- Use caching or degradation strategies for infrequently changing data.

Retries also consume quota; do not let many clients multiply queries from a normal endpoint into millions of statements.

## 62. Track Query Fingerprints Instead of Sensitive Data

Log:

~~~text
traceId
operation=product.search
queryTemplateId=product_search_v1
tenantHash/tenantInternalId per policy
pageSize
numberOfFilters
rowsReturned
durationMs
timeoutCategory
status
~~~

Do not log full search text, emails, personal identifiers, raw bind values, or SQL containing secrets unless authorized with appropriate protections.

### Why Use Query Fingerprints?

Allows tracking which query shapes slow down the DB without storing full user input.

### Dedicated Metrics for Exports

Add active/queued jobs, rows written, bytes, retries, checkpoint age, cancellation count, and maximum runtime.

## 63. Key Monitoring Metrics

| Metric | Signal |
| --- | --- |
| Search latency p95/p99 | High tail latency |
| JDBC execution time | Database/query cost |
| Timeouts per query template | Queries exceeding budget |
| Rows scanned/returned ratio | Ineffective filters/indexes |
| Response size bytes | Not just row counts |
| Active DB connections | Pool saturation |
| Connection acquire wait | Backpressure |
| Lock waits | Transaction contention |
| Requests rejected by policy | Clients exceeding limits |
| Per-tenant queries/second | Fairness |
| Export queued/running | Heavy workload |
| DB CPU/temp IO | Sort/hash/aggregation cost |
| JVM heap/GC | Entity/DTO materialization pressure |

Group by endpoint and query template; avoid embedding user input directly into high-cardinality metric labels.

## 64. Query Plan Regression When Mappings or Indexes Change

A query that used to be fast can slow down after:

- Adding `JOIN FETCH`/associations to a mapping.
- Rapid data growth.
- Index/schema changes.
- Database statistics changes.
- Changing predicates from equality to leading wildcards.
- Enabling dynamic sorting on a new column.

### Prevention

Maintain a suite of slow-query/query-plan benchmarks in staging with representative data and workload distributions.

Combine:

- `EXPLAIN` plans.
- Query latency budgets.
- Connection/lock metrics.
- Load tests under equivalent concurrency.

Timeout thresholds only cut off symptoms; **query plan optimization** addresses part of the root cause.

## 65. Distinguish List Permissions from Export Permissions

A user allowed to view 30 Products per page **does not implicitly have permission to download the entire catalog**.

Policies can separate:

~~~text
product:read
product:search
product:export
product:report:financial
~~~

Each operation has its own:

- Authorized scope.
- Allowed filters/sorts.
- Size/time/concurrency budgets.
- Audit policy.
- Response field visibility.

Never bypass page limits just because a client sends `isAdmin=true`.

## 66. Exports Must Re-Check Permissions at File Download

Even when job creation was authorized, at download time verify:

- The downloader is the job owner or holds equivalent permission.
- The job belongs to the appropriate tenant.
- The file has not expired/been revoked.
- Signed links have an appropriate TTL if using pre-signed URLs.
- Data retention and audit rules.

Do not place files at guessable URLs and allow unauthenticated downloads. Limiting queries does not end when the DB query finishes; **data output** must also be protected.

## 67. RLS and Pooled Connections

If using database row-level security (RLS) based on session/transaction variables, set the trusted tenant context in the proper scope:

~~~text
Acquire connection
  -> set trusted tenant context
  -> execute scoped query
  -> clear/reset context
  -> return connection to pool
~~~

If you forget to reset session context, reused connections can carry an old tenant setting, causing confidentiality failures.

This is a DB/provider-specific integration requiring integration tests on a real connection pool. Never assume a JPA tenant predicate automatically fixes an RLS session bug.

## 68. Security Bugs from Improper OR Grouping

Suppose the intent is:

~~~text
tenant_id = currentTenant
AND (
  sku LIKE 'BK%'
  OR category_id = 10
)
~~~

A buggy implementation:

~~~text
tenant_id = currentTenant
AND sku LIKE 'BK%'
OR category_id = 10
~~~

can return another tenant's Product if the category condition matches.

### Mandatory Integration Test

Create a fixture:

~~~text
Tenant A:
  Product A1 (sku BK-1)

Tenant B:
  Product B1 (category 10)
~~~

Invoke search as Tenant A with both filters/OR, asserting that **B1 is never returned**.

This demonstrates why authorization predicates must be placed **outside every user-controlled OR**.

## 69. Integration Test: Page Size Must Not Exceed Max

Test controller/service:

~~~java
@Test
void pageSizeMustBeBounded() {
    ProductSearchRequest invalid =
        new ProductSearchRequest("BK", 1000, null);

    assertThrows(
        IllegalArgumentException.class,
        () -> productSearchService.search(invalid)
    );
}
~~~

An HTTP test should verify the response status/error code per policy, not merely a Java exception.

### Boundary Values

Test:

~~~text
size = -1
size = 0
size = 1
size = 100
size = 101
size = Integer.MAX_VALUE
~~~

Do not test only one invalid value.

## 70. Integration Test: Cross-Tenant Access

Fixture:

~~~text
Tenant A:
  Product A1
  Product A2

Tenant B:
  Product B1
  Product B2
~~~

Run search with Tenant A principal and verify all `ProductRow`s belong to A per fixture expectations.

Additional tests:

- Client modifies cursor/`afterId`.
- Client sends fields/tenant IDs outside the contract.
- Client alters OR filters to attempt a bypass.
- Pagination page 2 does not leak tenant B.
- Cross-tenant export/job download is rejected.

Do not test `WHERE tenantId` only on a single repository method; test the full API path, especially dynamic filters.

## 71. Integration Test: LIKE Escaping

Create Products:

~~~text
SKU: BK-100
SKU: BK%REAL
SKU: BK_REAL
~~~

If the user searches for literal prefix `BK%`, only SKUs containing a literal percent character should match per policy, without turning percent into a wildcard matching every `BK` prefix.

Cases:

- `%`.
- `_`.
- Backslash.
- Unicode.
- Case-folding/collation.
- Blank/too-long prefix.

Test on the real DBMS because SQL `LIKE` escaping/collation differs across dialects.

## 72. Integration Test: Query Timeout

In an isolated test database:

1. Create/pick a slow-query fixture with known processing duration.
2. Set `jakarta.persistence.query.timeout` to a low value.
3. Measure actual elapsed time.
4. Record the exception class/cause.
5. Check statement cancellation outcome.
6. Verify connection/transaction cleanup.
7. Afterward, run a simple query to confirm the pool/DB remains healthy.

### What Not to Do

Do not send expensive cross joins or intentionally hold locks in production to test timeouts.

**Provider support must be measured**, not merely asserting `getHints()` returns 2000.

## 73. Integration Test: Lock Timeout Differs from Statement Timeout

Use two real transactions:

~~~text
TX1:
  lock Product #10
  hold the lock briefly in a controlled manner

TX2:
  attempt to lock Product #10 with lock timeout
  observe exception and wait duration
~~~

Verify exception type/transaction effects per provider/database. Do not confuse the outcome with statement execution timeout or a missing transaction.

### Cleanup

In `finally`, roll back or commit via the proper owner and release connections so a hanging lock does not break subsequent tests.

## 74. Integration Test: Deep OFFSET and Query Plan

Create a sufficiently large dataset (in a test environment) and compare:

~~~text
OFFSET 0 + LIMIT 50
OFFSET 100000 + LIMIT 50
KEYSET id > lastId + LIMIT 50
~~~

Measure:

- SQL elapsed time.
- Rows scanned.
- Sort work.
- Index usage.

Do not assume keyset is always faster: if filters/sorts/indexes do not match, it can still be slow. Query policies still require timeouts and result bounds.

## 75. Integration Test: Multiple Concurrent Expensive Requests

Simulate multiple users/tenants simultaneously sending:

~~~text
100 concurrent search requests
each pageSize <= 100
some filters expensive
~~~

Verify:

- Whether rate limiting/admission control triggers.
- Whether the pool retains some capacity for other requests.
- p95 latency and timeout rate.
- No unbounded queues exist.
- Rejected requests return 429/appropriate responses.
- No data leaks across tenants.

This is availability testing complementing correctness tests.

## 76. Slow-Query Diagnostic Flowchart

~~~text
Search request is slow
         |
         v
Does input violate contract?
    /           \
  Yes            No
   |              |
   v              v
Reject 400    Authorized scope correct?
                       |
                       v
              Good query shape/index?
                  /          \
                 No          Yes
                 |            |
                 v            v
             Optimize     DB locks/pool?
             query plan    /        \
                         Yes         No
                          |           |
                          v           v
                     Fix locking  Measure DB/serialization
                                      |
                                      v
                            Check timeout enforcement,
                            row/byte limits/concurrency
~~~

**Do not simply raise the query timeout** when the database is slow due to a missing index or poor query shape. Increasing the timeout can hold connections even longer and worsen availability incidents.

## 77. Safeguard Comparison Matrix

| Measure | What Does It Prevent? | What Does It Not Solve? |
| --- | --- | --- |
| Parameter binding | Value-based injection | Arbitrary query shape, large scans |
| Field/operator allowlist | Unreviewed query expressions | Tenant leaks if `WHERE` is missing |
| Mandatory tenant predicate | Cross-tenant rows | Overly slow queries |
| ACL/ownership checks | Record-level access | Request concurrency overload |
| `setMaxResults()` | Number of root results | Sort/scan cost, graph size |
| Max offset | Deep `OFFSET` abuse | Expensive first page |
| Keyset cursor | Deep paging efficiency with proper index | Authorization, snapshot consistency |
| Filter length/complexity limits | Oversized filter trees | DB lock contention |
| DTO projection | Materialization/serializer graph | SQL scan/aggregation cost |
| Query timeout hint | One SQL timing layer | Absolute hard deadline |
| DB statement timeout | Server-side statement runtime | Total HTTP response bytes |
| Lock timeout | Lock wait | Full query execution |
| Transaction timeout | Transaction lifetime policy | Query shape authorization |
| Rate/concurrency caps | Multi-request resource exhaustion | Root cause of an individual slow query |
| Export job quota | Heavy workload scheduling | Data authorization if missing |
| RLS | Defense-in-depth row filtering | Bad context setup/pool leaks |
| Observability | Bottleneck detection | Fixing data/queries automatically |

## 78. Practical Exercises

### Exercise 1 — Scope and Authorization

A client sends `tenantId=42` on a search endpoint. Should this value be used directly to establish data-viewing authorization?

**Hint:** No. Tenant scope must come from a trusted identity or authorization logic; even an admin choosing a tenant still requires a permission check.

### Exercise 2 — Query Shape

Why should you not accept an arbitrary JPQL string from a URL and call `em.createQuery(jpql)`?

**Hint:** The client controls entity paths, joins, predicates, and query complexity; risks include injection, DoS, and out-of-scope access.

### Exercise 3 — Parameter Binding

Which risk category does `setParameter("sku", value)` solve, and which does it not?

**Hint:** Protects values and typing; does not inherently limit row count, field selection, tenant authorization, or query cost.

### Exercise 4 — ORDER BY

A user sends `sort=secretSupplierContract`. This field exists on the entity but is not in the public API allowlist. Should it be accepted?

**Hint:** No. A JPA-mapped attribute does not mean the client is authorized to query it.

### Exercise 5 — Page Size

Design validation for `pageSize` strictly in the range `1..100`. Test the values -1, 0, 1, 100, and 101.

**Hint:** Reject or clamp according to policy, but never execute with an arbitrary size exceeding the hard maximum.

### Exercise 6 — LIMIT

Why does `setMaxResults(50)` not guarantee the database reads only 50 rows?

**Hint:** `ORDER BY`, `WHERE`, `GROUP BY`, `JOIN`, and aggregations may have to process a large set before `LIMIT`.

### Exercise 7 — OFFSET

Why must `setFirstResult(page * size)` check for integer overflow?

**Hint:** `int` multiplication can overflow; use `long` and a max-offset policy before casting.

### Exercise 8 — Deep Pagination

A client sends `page=500000` and `size=50`. Name two ways to protect against this.

**Hint:** Max offset/page window, keyset pagination, or a dedicated export workflow.

### Exercise 9 — Cursor

Does a valid cursor signed by the server automatically prove the user is permitted to access any Product?

**Hint:** No. Authorization/tenant predicates must be re-applied on every page.

### Exercise 10 — Stable Ordering

If sorting by `createdAt` and many rows share the same timestamp, what must the cursor also include?

**Hint:** A unique tiebreaker such as `id` and a suitable lexicographic predicate.

### Exercise 11 — Cursor Filter Changes

A user changes filters between two requests while reusing the cursor from the previous query. How should this be handled?

**Hint:** Bind the cursor to a filter hash/query version or reject mismatched cursors.

### Exercise 12 — LIKE Wildcard

If a user searches for the literal `BK%`, should it go directly into a `LIKE` prefix without escaping?

**Hint:** No, if the semantics are a literal prefix; `%` is a wildcard.

### Exercise 13 — Leading Wildcard

Why can `LIKE '%abc%'` often be more expensive than `LIKE 'abc%'`?

**Hint:** Standard B-tree index usage differs; verify with `EXPLAIN` on the real DBMS.

### Exercise 14 — IN Clause

A user sends 200,000 IDs in one request. What limits are needed?

**Hint:** Max elements/bytes; consider batch endpoints and still check permissions on each ID.

### Exercise 15 — AND/OR

Compare the two conditions:

~~~text
tenant = A AND name = X OR category = Y

tenant = A AND (name = X OR category = Y)
~~~

Why can the first condition leak data?

**Hint:** Precedence leaves the `OR` branch no longer constrained by the tenant.

### Exercise 16 — Time Window

An endpoint only allows the last 31 days of data, yet the client requests 6 years. What should happen?

**Hint:** Return a validation error or route to a separately authorized and quota-controlled report/export.

### Exercise 17 — GROUP BY

Why can a result with only 10 groups still be a very expensive query?

**Hint:** The DB may have to scan/aggregate huge numbers of rows before returning those groups.

### Exercise 18 — COUNT

A UI only needs a Next button. Must every search run an exact `COUNT`?

**Hint:** No; `size+1`/`Slice`/`hasNext` can be used if the API contract allows it.

### Exercise 19 — Fetch Graph

Why does `setMaxResults(50)` on a `JOIN FETCH Order.lines` query not guarantee only 50 managed Java objects?

**Hint:** Each Order can have many OrderLines; providers may also have pagination caveats.

### Exercise 20 — DTO Projection

Why can returning DTOs reduce L1 cache and serialization pressure when only `id`, `sku`, and `price` are needed?

**Hint:** Avoids creating/traversing unnecessary managed entity graphs.

### Exercise 21 — Query Timeout

Which standard JPA hint sets the query execution timeout, and what is its typical unit?

**Hint:** `jakarta.persistence.query.timeout`, milliseconds.

### Exercise 22 — JDBC Timeout

Do `Statement.setQueryTimeout(2)` and JPA query timeout `2000` use the same unit?

**Hint:** No; JDBC uses seconds, while the JPA hint uses milliseconds.

### Exercise 23 — Provider Support

`query.getHints()` returns timeout `2000`. Does that prove the DB cancels every query at exactly 2 seconds?

**Hint:** Not yet; integration testing with the actual provider/driver/DBMS is required.

### Exercise 24 — Lock Timeout

Do `jakarta.persistence.lock.timeout` and `jakarta.persistence.query.timeout` serve the same purpose?

**Hint:** No; lock acquisition vs. query execution.

### Exercise 25 — Spring Transaction

Does `@Transactional(timeout=5)` necessarily reset the outer transaction's deadline when a method joins an existing transaction?

**Hint:** No; the transaction owner/propagation/manager governs that.

### Exercise 26 — HTTP Timeout

Does a gateway returning 504 prove the database statement stopped immediately?

**Hint:** No; cancellation and SQL timeouts require separate integration.

### Exercise 27 — Transaction After Timeout

The provider reports a timeout during a write transaction. Should you proceed to flush and commit anyway?

**Hint:** No; inspect rollback/transaction state, clean up, and check outcome.

### Exercise 28 — Rate Limit

A query is capped at 2 seconds, yet 1,000 users send requests simultaneously. Why can DoS still occur?

**Hint:** CPU, connection pool, and concurrency budgets are finite.

### Exercise 29 — Per-Tenant Quota

Why is a per-user rate limit insufficient in multi-tenant SaaS?

**Hint:** A single tenant can have hundreds of users collectively exhausting resources needed by other tenants.

### Exercise 30 — Export

Why should exporting millions of rows not always run on a synchronous HTTP `GET`?

**Hint:** Connection/HTTP deadlines, heap, and cancellation; background jobs with quotas/checkpoints/cleanup fit better for many workloads.

### Exercise 31 — Download Permission

If creating an export job was already authorized, must the download link still check permissions?

**Hint:** Yes, it needs owner/tenant permission, TTL, retention, and appropriate auditing.

### Exercise 32 — Retrying

A search repeatedly times out due to a missing index. Will immediately retrying 10 times from the client solve it?

**Hint:** No; risk of a retry storm—fix the query/index or apply admission control.

### Exercise 33 — RLS

A pooled DB connection retains a tenant session variable from an older request. What is the risk?

**Hint:** Accessing the wrong tenant; session context must be managed/reset in the proper scope.

### Exercise 34 — Query Monitoring

Name at least six metrics for detecting search abuse.

**Hint:** p99 latency, timeouts, rows scanned/returned, bytes, active connections, pool wait, per-tenant QPS, export queue.

### Exercise 35 — Query Plan

When a search takes 12 seconds despite `LIMIT 50`, what should you check before simply raising the timeout?

**Hint:** `EXPLAIN`, index/selectivity, sorts, JOINs, count queries, lock waits, and database load.

### Exercise 36 — Complexity

An internal query builder allows 1,000 `OR` nodes and infinite nested associations. Propose hard limits.

**Hint:** Max nodes, depth, joins, `IN` elements, execution deadline, result rows, and concurrency.

### Exercise 37 — Error Handling

Why should you not catch every `PersistenceException` and return an empty list?

**Hint:** Timeouts, DB failures, or permission errors do not mean zero matching results.

### Exercise 38 — Security Test

Design a two-tenant fixture to test that an `OR` condition does not bypass the tenant filter.

**Hint:** Tenant B has a Product matching the second `OR` branch; searching as Tenant A must never return that Product.

### Exercise 39 — Performance Test

Compare deep `OFFSET` and keyset on the same dataset/index; which metrics help evaluate them?

**Hint:** Rows scanned, query latency, sorts, `EXPLAIN` plan, memory, and timeout rate.

### Exercise 40 — Comprehensive Design

Design a multi-tenant Orders search API with date/status/customer filters, max 100 rows/page, one-year data export for admins, and a 3-second deadline. Describe input policy, authorization, pagination, timeout layers, quotas, auditing, integration tests, and cleanup.

**Hint:** Trusted tenant/ACL, allowlisted filters/sorts, half-open time window, indexed keyset, DTO/Slice, JPA/DB guardrails, export queue, and per-tenant quotas.

## 79. Checklist for a New Endpoint

Before shipping a search endpoint to production, answer:

- How is the caller authenticated, and which action permission do they hold?
- Is tenant/owner/ACL scope **server-enforced** across every query path?
- Have query field/operator/sort allowlists been reviewed?
- Are input size, `IN` length, `OR` nesting, `JOIN` depth, and time windows bounded?
- Do page size, max offset, or cursor contracts have hard bounds?
- Does ordering include a unique tiebreaker?
- Could sensitive or large fields be unintentionally fetched/serialized?
- Can DTO projections be used instead of managed entities?
- Are hidden count/aggregation queries inflating cost?
- Does the database have indexes/plans matching the allowed query shapes?
- Are query timeout, lock timeout, and transaction timeout separately configured/tested?
- Does DB statement timeout actually work with the current provider/driver?
- Are rate/concurrency limits and bounded queues in place?
- Do background exports have quotas, ownership checks, and lifecycle/cancellation handling?
- Are timeouts/errors reported accurately without leaking SQL/secrets?
- Are metrics and worst-case query integration/load tests present?

This checklist supports **endpoint design**; it does not replace periodic evaluation against actual data, user behavior, and deployment environments.

## 80. Quick Reference Table

| Topic | Principle |
| --- | --- |
| User-selected filters | Only allowlisted fields/operators |
| User-provided SQL/JPQL | Never execute arbitrarily |
| Parameter binding | Protects values; does not replace query budgets |
| Tenant scope | Derived from trusted identity |
| ACL/owner scope | Enforced in queries per permission |
| AND/OR | Server predicate must wrap every branch |
| Page size | Hard maximum on the server |
| `setMaxResults()` | Bounds returned results, not scan/sort work |
| Deep `OFFSET` | Max offset or keyset |
| Keyset | Requires stable sort and unique tiebreaker |
| Cursor | Can be signed/expired; never replaces authorization |
| LIKE | Parameter binding does not escape literal wildcards |
| IN | Max elements/parameters |
| JOIN/OR depth | Bounded query shape |
| Date range | Max window, half-open bounds |
| GROUP BY/COUNT | Can scan many rows before `LIMIT` |
| Entity graph | Can load many extra associations |
| DTO projection | Avoids unnecessary managed graphs |
| Query timeout hint | `jakarta.persistence.query.timeout`, milliseconds |
| Lock timeout hint | `jakarta.persistence.lock.timeout`, milliseconds |
| JDBC Statement timeout | `setQueryTimeout(seconds)` |
| Transaction timeout | Transaction-level deadline/policy |
| HTTP timeout | Does not automatically cancel database SQL |
| Provider timeout support | Must be verified in practice |
| DB statement timeout | Additional layer of protection |
| Cancellation | May be best-effort; requires cleanup |
| Timeout exception | Does not mean an empty result |
| Rate limit | Prevents multi-request abuse |
| Concurrency cap | Protects pool/DB capacity |
| Heavy export | Job with quota/checkpoint/cancel |
| RLS | Defense-in-depth with proper session context |
| Audit | Log operation metrics; never leak secrets |
| Retry | Only transient failures, with a budget |
| Query plan | `EXPLAIN` on representative data |
| Business goal | Authorized, bounded, and available |

## Conclusion

**Limiting the execution time and scope of user-controlled queries combines security, API design, and database resource governance.** A safe endpoint never executes arbitrary JPQL/SQL from the client, never takes tenant/ACL scope from unverified parameters, and never allows users unbounded choices of fields, joins, operators, sorting, page sizes, or data time ranges.

In JPA, `setMaxResults()`, the Criteria API, parameter binding, DTO projections, and `jakarta.persistence.query.timeout` are useful tools, yet **each solves a different piece**. `setMaxResults(50)` does not guarantee the database processes only 50 rows; the Criteria API does not check authorization by itself; parameter binding does not bound query cost; and a query timeout hint is neither an absolute hard deadline nor the sole DoS defense. Lock timeouts, transaction timeouts, DB statement timeouts, and HTTP deadlines each have distinct scopes and must be designed cohesively.

For large datasets, prefer **stable keyset pagination, DTO projections, and indexed queries**, cap filter complexity, and isolate heavy reports inside export jobs equipped with quotas, checkpoints, cancellation, and auditing. Per-user/tenant quotas and connection-pool admission controls protect availability under concurrent querying. Every result page and exported file must properly re-apply access permissions, even when cursors are signed.

A sustainable implementation approach is to **define a clear server-side query policy, enforce authorization before and inside every query, apply row/time/concurrency budgets across layers, verify with query plans and production-like tests, and handle timeouts/cleanup without corrupting data**. A good query not only returns the right results, but also **returns only authorized data within a cost the system can sustain fairly**.
