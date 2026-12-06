# Exact-Match Filtering, Range Filtering, and Combining Conditions

## 1. From collection queries to a data-filtering contract

In a REST API, a **collection resource** represents a set of resources of the same type, such as **/api/v1/orders** or **/api/v1/products**. Clients usually do not need to download the entire collection, and instead want to receive elements that satisfy business conditions:

- Orders with status **PAID**.
- Orders created **from the start of the month up to before the start of the next month**.
- Orders with a total amount **from 100,000 to 500,000 VND**.
- All of the above conditions must **hold simultaneously**, and the returned results are paginated.

The lesson **“Exact-Match Filtering, Range Filtering, and Combining Conditions”** belongs to the **Collection Queries** chapter of the **INTEGRATION_API_REST** module. Its goal is to build a REST API contract based on resources, URIs, HTTP methods, and status codes; then implement it in Java/Spring, describe it in OpenAPI, and test correctness, access control, and performance.

An illustrative request:

~~~http
GET /api/v1/orders?status=PAID&createdFrom=2026-11-01T00%3A00%3A00Z&createdBefore=2026-12-01T00%3A00%3A00Z&minTotal=100000&maxTotal=500000&page=0&size=20 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <access-token>
~~~

Contract meaning: return **at most 20 readable orders** belonging to the caller, with status PAID, a creation timestamp **greater than or equal to** 2026-11-01 00:00 UTC and **less than** 2026-12-01 00:00 UTC, and a total amount within the closed range from 100,000 to 500,000 VND. The monetary amounts and statuses used in this lesson are **illustrative assumptions**.

After this lesson, you should be able to:

1. Design parameters for **exact-match filtering** and explain data-type matching.
2. Choose **inclusive/exclusive bound** conventions for date-time, monetary amount, and quantity ranges.
3. Explicitly define how **AND**, **OR**, repeated values, absent parameters, and invalid parameters are combined and handled.
4. Organize stable pagination and sorting when underlying data changes.
5. Apply authorization filters inside queries, preventing cross-tenant access and SQL injection.
6. Implement controlled dynamic queries with **Spring MVC + Spring Data JPA Specifications**.
7. Describe the contract using **OpenAPI** and write tests verifying both data correctness and performance.

## 2. Starting from the collection URI and query parameters

A common design approach is to use **GET** against the same collection, with query parameters expressing the conditions:

| URI | Meaning |
| --- | --- |
| **GET /api/v1/orders** | List orders the caller has permission to view, using default pagination |
| **GET /api/v1/orders?status=PAID** | Filter orders whose status is exactly PAID |
| **GET /api/v1/orders?customerId=c-42** | Filter by customer c-42 within the scope the caller is permitted to access |
| **GET /api/v1/orders?minTotal=100000** | Total amount of 100,000 VND or more |
| **GET /api/v1/orders?createdFrom=...&createdBefore=...** | Filter by creation timestamp range |
| **GET /api/v1/orders?status=PAID&minTotal=100000** | Return only orders satisfying **both** conditions |
| **GET /api/v1/orders?page=0&size=20** | First page, at most 20 items |

All of these are collection **read** operations, suited for HTTP **GET**, without needing separate endpoints like **/orders/findPaidOrders** or using POST merely because there are many parameters.

### Why use query parameters?

- Filter conditions can be **optional**, composable, and easy to bookmark/share when the data is non-sensitive.
- The same collection has a consistent read contract, able to leverage caching, conditional GET, and monitoring.
- Clients do not need to know the SQL table structure or internal search implementation.

**Query parameters do not inherently carry standard filtering semantics.** The meanings of **status**, **createdFrom**, **minTotal**, delimiters, bounds, and combination rules are **a contract published by the API**. Do not assume every framework or server interprets them the same way.

Query values must be properly **percent-encoded**. For time zones with a plus sign such as **+07:00**, the **+** sign should be encoded as **%2B** when appearing in a query; many query parsers follow form-encoding conventions and treat an unencoded plus sign as a space.

## 3. Exact-match filtering: what is equality matching?

**Exact-match filtering** checks whether an attribute equals a given value after parsing and normalizing according to the API's rules.

Example:

~~~http
GET /api/v1/orders?status=PAID&customerId=c-42 HTTP/1.1
~~~

Under the contract being used, these two conditions mean:

~~~sql
WHERE status = 'PAID'
  AND customer_id = 'c-42'
~~~

In an actual query, **status** and **customerId** must be passed as **bind parameters**, never by concatenating request strings into SQL.

### Rules per data type

| Attribute type | Example | Decisions needed |
| --- | --- | --- |
| Enum | **status=PAID** | List of valid statuses, case sensitivity, behavior when value does not exist |
| ID | **customerId=c-42** | UUID/string format, whether caller is authorized to read this customer |
| Boolean | **isArchived=false** | Accept only true/false or also 1/0? Avoid ambiguity when parameter is absent |
| Business string | **country=VN** | Case-sensitive? Use standard code or display name? |
| External identifier | **externalRef=INV-2026-001** | Case sensitivity, leading/trailing whitespace, and Unicode handling |
| Null or unassigned | **assigneeState=UNASSIGNED** | Design a dedicated filter state instead of confusing a missing value with an empty string |

**Exact-match filtering** is not substring search. **name=an** does not implicitly match **An Bình**, **Lan**, or values with similar characters. If the API supports free-text search, design a separate parameter such as **q=...**, clearly specifying tokenization, diacritic handling, and ranking.

For enums, input can be normalized to uppercase before matching, but **one clear convention** should be chosen. If the system only accepts **PAID**, a request with **status=paid** can return **400 Bad Request**. If both are accepted, the documentation must state the normalization rule clearly.

### Absent, empty, null, and invalid values

The following requests **do not necessarily have the same meaning**:

~~~text
GET /api/v1/orders
GET /api/v1/orders?status=
GET /api/v1/orders?status=null
GET /api/v1/orders?status=UNKNOWN
~~~

Recommended contract:

- **No status present**: **do not apply a status condition**.
- **status=**: return **400** if status does not allow empty values.
- **status=null**: return **400** if **null** is not a valid enum value; do not implicitly treat it as SQL NULL.
- **status=UNKNOWN**: return **400** along with information on accepted enum values, if not defined.
- For fields that can genuinely be NULL, provide an explicit parameter/enum value such as **assigneeState=UNASSIGNED** to avoid multiple interpretations.

Silently ignoring invalid filter values can return **more data than the client intended**, causing business logic bugs and potentially impacting security. Invalid inputs should be rejected according to the contract.

## 4. Range filtering: lower bounds, upper bounds, and equality

**Range filtering** selects items whose attribute lies within a numeric or time interval.

For total amount:

~~~http
GET /api/v1/orders?minTotal=100000&maxTotal=500000 HTTP/1.1
~~~

We choose a concrete contract:

- **minTotal** is an **inclusive** lower bound, equivalent to **total >= minTotal**.
- **maxTotal** is an **inclusive** upper bound, equivalent to **total <= maxTotal**.
- If only one bound is sent, only that bound is applied.
- If **minTotal > maxTotal**, return **400 Bad Request**.
- Because the example uses **VND**, both bounds must be compared in the **same currency unit**.

| total value | minTotal=100000, maxTotal=500000 | Result |
| ---: | --- | --- |
| 99,999 | Below lower bound | Excluded |
| 100,000 | Equal to lower bound | Included |
| 350,000 | Inside range | Included |
| 500,000 | Equal to upper bound | Included |
| 500,001 | Above upper bound | Excluded |

There is no mandatory rule that **min/max** must be inclusive. If an API chooses **lt/lte/gt/gte**, it must document them precisely, e.g., **price[gte]=100000&price[lt]=500000**, and not change bound semantics across endpoints.

### Monetary amounts and precision

If money has fractional parts, use **BigDecimal** or integers in minor units; avoid comparing money with **float/double** due to binary floating-point rounding errors. For datasets containing multiple currencies, never compare a single numeric bound across all currencies and treat results as equivalent: require **currency=VND**, group by currency, or convert according to an approved exchange-rate policy.

## 5. Time filtering: half-open intervals [from, before)

Using a **half-open interval** is a practical convention for timestamps:

~~~text
createdAt >= createdFrom
AND createdAt < createdBefore
~~~

Example fetching orders in November 2026 in UTC:

~~~http
GET /api/v1/orders?createdFrom=2026-11-01T00%3A00%3A00Z&createdBefore=2026-12-01T00%3A00%3A00Z HTTP/1.1
~~~

This is the interval **[2026-11-01T00:00:00Z, 2026-12-01T00:00:00Z)**.

| createdAt | Returned? | Reason |
| --- | --- | --- |
| 2026-10-31T23:59:59Z | No | Before lower bound |
| 2026-11-01T00:00:00Z | Yes | Equal to lower bound |
| 2026-11-30T23:59:59.999Z | Yes | Before upper bound |
| 2026-12-01T00:00:00Z | No | Equal to exclusive upper bound |

A half-open interval allows chaining two consecutive periods without **overlapping records at the boundary**, while avoiding having to guess database precision (milliseconds/microseconds/nanoseconds). For example, November ends at the exact instant December begins.

### Time-zone and date-type notes

- An **Instant** represents an absolute point in time; ISO 8601/RFC 3339 with **Z** or an offset specifies the instant unambiguously.
- A **LocalDate** like **2026-11-18** is only a calendar date and **does not implicitly specify** 00:00 UTC. If an API accepts **fromDate/toDate**, it must publish the business time zone and conversion rules to instants.
- “Today” for a user in Vietnam is not the same UTC date at all hours of the day.
- When business logic computes days in a time zone with daylight saving time (DST), a day is not always exactly 24 hours long. Converting **start of local day** and **start of next local day** to instants is more reliable than adding 24 hours to the start instant.
- For ISO timestamps with non-UTC offsets, the parser should normalize them to instants for comparison; do not compare them as character strings.

### Parameter naming

You do not have to use **createdFrom/createdBefore**, but parameter names should tell callers whether the upper bound is inclusive or exclusive.

| Naming style | Suggested meaning |
| --- | --- |
| **createdFrom** | Inclusive: createdAt >= timestamp |
| **createdBefore** | Exclusive: createdAt < timestamp |
| **createdUntil** | Potentially ambiguous; must state whether inclusive or not |
| **createdAt[gte]** | Inclusive lower bound |
| **createdAt[lt]** | Exclusive upper bound |

The case **createdFrom = createdBefore** should return an empty set or **400** depending on the contract. In this lesson we choose **400** because it is a meaningless empty interval for the monthly listing use case; document this clearly in OpenAPI so clients are not surprised.

## 6. Combining conditions with AND: this lesson's default rule

When a client sends multiple parameters **for different fields**, this API's convention is **AND**: each item must satisfy **every** provided condition.

~~~http
GET /api/v1/orders?status=PAID&customerId=c-42&minTotal=100000&createdFrom=2026-11-01T00%3A00%3A00Z HTTP/1.1
~~~

Processing flow:

~~~mermaid
flowchart TD
    A[Orders collection of current tenant] --> B[Filter status = PAID]
    B --> C[Filter customerId = c-42]
    C --> D[Filter total >= 100000]
    D --> E[Filter createdAt >= createdFrom]
    E --> F[Stable sorting]
    F --> G[Pagination and return response]
~~~

Corresponding logical expression:

~~~text
tenantId = authorizedTenant
AND status = PAID
AND customerId = c-42
AND total >= 100000
AND createdAt >= 2026-11-01T00:00:00Z
~~~

**The tenant/ownership condition is a mandatory server-side security constraint**, even if the client does not send a tenant filter. It cannot be overridden by arbitrary query parameters.

### Same result when changing parameter order?

If the contract treats conditions as **independent AND predicates**, the following two URIs represent the same logical condition:

~~~text
/orders?status=PAID&minTotal=100000
/orders?minTotal=100000&status=PAID
~~~

Query parameter order should not affect evaluation results. However, the URIs are different strings, so caches, URL signatures, and logs may treat them differently if not canonicalized; clients should use a URI builder rather than concatenating strings manually.

## 7. OR, multiple values for one attribute, and condition groups

AND is straightforward when filtering across different fields, but sometimes users need **status is PAID or SHIPPED**.

One design approach is repeating the **same parameter**:

~~~http
GET /api/v1/orders?status=PAID&status=SHIPPED HTTP/1.1
~~~

The API **must explicitly define** that:

- Repeated **status** values are interpreted as **IN (PAID, SHIPPED)**, i.e., **OR within the same field**.
- Different field groups are still combined with **AND**.
- Duplicate values such as **status=PAID&status=PAID** are deduplicated if the contract allows it.
- Do not ambiguously mix **status=PAID,SHIPPED** and repeated parameters unless support for both is explicitly published.
- Cap the number of elements, e.g., at most 10 statuses if business rules allow.

Expression:

~~~text
(status = PAID OR status = SHIPPED)
AND customerId = c-42
AND createdAt >= createdFrom
AND createdAt < createdBefore
~~~

**Do not infer** that two values across two different fields are also OR. For example, **status=PAID&customerId=c-42** is normally AND under this contract.

### More complex OR logic

If you need:

~~~text
(status = PAID AND total >= 100000)
OR (status = PENDING AND customerId = c-42)
~~~

Flat query parameters struggle to express parenthesized groups and operator precedence clearly. Options include:

1. Creating predefined business views/filters such as **view=MY_ACTIONABLE_ORDERS**.
2. Defining a filter syntax with a strict grammar, allowlist, and documentation.
3. For very complex queries, creating a search resource or query task using **POST /order-searches** or a similar endpoint, and returning results via an appropriate URI.

POST for queries is not the default choice for GET collections; use it only when the problem requires a rich request body, hits URI limits, needs parameter confidentiality, or needs to persist a search job. If using POST, clearly document caching, idempotency, and pagination.

## 8. Handling empty, repeated, and unknown parameters

A solid filtering contract defines clear behavior for abnormal inputs:

| Request | Recommended behavior in this lesson |
| --- | --- |
| **GET /orders** | No optional filters applied; still enforce authorization scope and pagination |
| **?status=PAID** | Exact filter on PAID |
| **?status=** | **400 Bad Request** because enum value is empty |
| **?status=PAID&status=SHIPPED** | OR on status, if the endpoint supports multi-value |
| **?status=PAID&status=UNKNOWN** | **400**, do not ignore UNKNOWN and return PAID |
| **?minTotal=500000&maxTotal=100000** | **400** because numeric range is invalid |
| **?createdFrom=2026-12-01T00:00:00Z&createdBefore=2026-11-01T00:00:00Z** | **400** because bounds are inverted |
| **?minTotal=abc** | **400** due to invalid numeric type |
| **?createdFrom=not-a-date** | **400** due to invalid date-time format |
| **?page=-1** or **?size=100000** | **400** per paging bounds |
| **?secretField=anything** | **400** for unsupported parameter, if strict mode is chosen |

In this lesson we choose **strict validation** for unknown parameters to catch client typos. Some frameworks ignore unknown query parameters by default; achieving strict mode requires implementing validation checks or appropriate API gateway rules. Whether you choose strict or ignore, document and test it; **never claim strict behavior if the implementation does not enforce it**.

Another convention to decide is repeated singleton parameters: for example, **minTotal=100000&minTotal=200000**. Returning **400** avoids inconsistent "first-wins/last-wins" parser behavior across layers. This differs from **status**, which is published as multi-value.

## 9. Pagination and sorting after filtering

A collection can contain millions of records. Filtering does not replace pagination; the server must limit response size and provide a stable ordering.

Example:

~~~http
GET /api/v1/orders?status=PAID&createdFrom=2026-11-01T00%3A00%3A00Z&page=0&size=20 HTTP/1.1
~~~

An illustrative response contract:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
~~~

~~~json
{
  "items": [
    {
      "id": "ord-105",
      "status": "PAID",
      "total": 145000,
      "currency": "VND",
      "createdAt": "2026-11-15T08:12:30Z"
    }
  ],
  "page": 0,
  "size": 20,
  "totalItems": 93,
  "sort": ["createdAt,desc", "id,desc"]
}
~~~

This is an **example API response format**, not the default JSON output of every Spring Data version. Returning **totalItems** may require the backend to run an expensive count query. For very large datasets, you can choose a response with only **hasNext/nextCursor** without committing to a total count.

### Ordering must have a tie-breaker key

**ORDER BY created_at DESC** can be non-deterministic when multiple orders share the same timestamp. Use a unique key as a tie-breaker:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

Filters, sorting, and paging must be applied on the **same authorized dataset**. Never fetch a page first and then filter/remove unauthorized records: users could receive under-filled pages, an inaccurate totalItems count, or even leak record counts of another tenant.

### Offset and keyset pagination

- **Offset pagination:** **page=0&size=20**, simple, but deep pages can be slow; when records are inserted or deleted between reads, duplicates or skipped items can occur.
- **Cursor/keyset pagination:** the client sends a cursor containing the **createdAt** and **id** of the last item from the previous page; suited for large datasets and sequential traversal. For example, with descending sort, the next-page condition is **createdAt < lastCreatedAt OR (createdAt = lastCreatedAt AND id < lastId)**.
- Cursors must be validated, have a contract-defined lifetime, and be **bound to the filter + sort + authorization scope**; do not accept a modified cursor to bypass tenant scope.

When data changes continuously, neither keyset nor offset inherently provides a **consistent snapshot across multiple pages**. If an exact point-in-time report is required, design a snapshot token, as-of query, or dedicated export mechanism.

## 10. Filter security: authorization belongs in the query

A serious vulnerability is letting clients specify **tenantId** and trusting that value:

~~~text
GET /api/v1/orders?tenantId=other-company
~~~

If an API allows callers to specify a tenant, it must **verify authorization** for that tenant; typically, the tenant ID comes from the authenticated session/token or authorization context, never trusting a client-supplied query parameter.

### Applying security predicates before pagination

Multi-tenant system example:

~~~sql
SELECT id, status, total, created_at
FROM orders
WHERE tenant_id = :authorized_tenant
  AND status = :status
  AND created_at >= :created_from
  AND created_at < :created_before
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

**authorized_tenant** must come from the server-verified principal or permissions. Other query parameters are parsed and validated client inputs, safely bound into SQL.

Access restrictions may also include **owner_id**, **project membership**, resource-level permissions, or row-level security policies. Do not enforce authorization by loading all records and **filtering in Java**: besides high cost, it easily leaks total counts, ordering, or sensitive data.

### SQL injection and filter injection

Mistake:

~~~java
String sql = "SELECT * FROM orders WHERE status = '" + userStatus + "'";
~~~

A request containing quotes and operators can alter the SQL query. Use **bind parameters, JPA Criteria API/Specification, or prepared statements**.

Even when values are bound, never allow clients to pass arbitrary **sort** column names or expressions into a query builder. Use an **allowlist** for filterable and sortable fields. A parameter like **sort=internalProfit** must not be permitted just because that field exists on the entity.

### Keep secrets out of query strings

Query strings commonly appear in access logs, browser history, analytics, and proxy telemetry. Do not place passwords, access tokens, sensitive information, or personal identifiers in filters unless necessary. For sensitive filters, enforce log redaction policies and consider a dedicated query contract.

## 11. SQL design: expressing conditions with proper data types

When all parameters are present, an illustrative SQL query can be written as:

~~~sql
SELECT id, customer_id, status, total, currency, created_at
FROM orders
WHERE tenant_id = :authorized_tenant
  AND status = :status
  AND customer_id = :customer_id
  AND total >= :min_total
  AND total <= :max_total
  AND created_at >= :created_from
  AND created_at < :created_before
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

The values **:status**, **:min_total**, and **:created_from** are bind parameters; their types must be compatible with the DB schema.

In real applications, many filters are optional. There are two common approaches:

1. **Conditionally add predicates** in Criteria API, QueryDSL, Specification, or a dynamically built SQL query with bind parameters.
2. Use the pattern **(:status IS NULL OR status = :status)**; simple, though on some databases/execution plans it can degrade index selection and query optimization.

When there are many filters and large tables, approach (1) usually yields more specific predicates and easier optimization. Always inspect with **EXPLAIN/EXPLAIN ANALYZE** or the DB engine's tooling on representative data; do not draw conclusions merely from lines of code.

### Indexing by query pattern

For tenant, status, and creation timestamp filters, one candidate index to test is:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

This index **is not guaranteed to be optimal for every query**. If status is omitted or a total range has high selectivity, the planner may pick another index. Column order and index needs depend on data statistics, cardinality, tenant distribution, query frequency, write overhead, and the database engine.

Guidelines:

- Measure the **selectivity** of each filter; for instance, status PAID covering 90% of rows may filter poorly.
- Prioritize indexes that support tenant/ownership constraints and common sort orders.
- Avoid creating an index for every filter combination: it increases write, storage, and maintenance costs.
- Enforce limits on **size**, pagination depth, and execution timeouts to reduce the risk of overly heavy queries.
- If users need complex analytics, consider an appropriate read model, search index, or data warehouse instead of endlessly extending an OLTP endpoint.

## 12. Java/Spring: defining the query contract

Examples use **Spring Boot 3.x, Java 17+, and Spring Data JPA**. Assume entity **OrderEntity** has fields: **id**, **tenantId**, **customerId**, **status**, **total** (BigDecimal), **currency**, and **createdAt** (Instant). Because the exercise uses VND, total bounds are expressed in VND.

### 12.1. Filter and result DTOs

~~~java
public enum OrderStatus {
    PENDING, PAID, SHIPPED, CANCELLED
}

public record OrderFilter(
        OrderStatus status,
        String customerId,
        Instant createdFrom,
        Instant createdBefore,
        BigDecimal minTotal,
        BigDecimal maxTotal
) {}

public record OrderView(
        String id,
        OrderStatus status,
        BigDecimal total,
        String currency,
        Instant createdAt
) {}

public record OrderPageResponse(
        List<OrderView> items,
        int page,
        int size,
        long totalItems
) {}
~~~

**OrderFilter** does not contain a client-supplied tenantId. The security scope will be derived from authentication and passed independently into the query layer.

### 12.2. Controller validating types and ranges

~~~java
@RestController
@RequestMapping("/api/v1/orders")
@Validated
public class OrderQueryController {

    private final OrderQueryService service;
    private final TenantAccess tenantAccess;

    public OrderQueryController(
            OrderQueryService service,
            TenantAccess tenantAccess) {
        this.service = service;
        this.tenantAccess = tenantAccess;
    }

    @GetMapping
    public OrderPageResponse list(
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(required = false) String customerId,
            @RequestParam(required = false)
                @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
                Instant createdFrom,
            @RequestParam(required = false)
                @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
                Instant createdBefore,
            @RequestParam(required = false) BigDecimal minTotal,
            @RequestParam(required = false) BigDecimal maxTotal,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
            Authentication authentication) {

        if (createdFrom != null && createdBefore != null
                && !createdFrom.isBefore(createdBefore)) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "createdFrom must be before createdBefore");
        }

        if (minTotal != null && minTotal.signum() < 0
                || maxTotal != null && maxTotal.signum() < 0
                || minTotal != null && maxTotal != null
                    && minTotal.compareTo(maxTotal) > 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Invalid total range");
        }

        String tenantId = tenantAccess.authorizedTenantId(authentication);
        OrderFilter filter = new OrderFilter(
                status, customerId, createdFrom, createdBefore,
                minTotal, maxTotal);

        return service.find(tenantId, filter, page, size);
    }
}
~~~

Imports for MVC, Validation, BigDecimal, Instant, and Security are omitted to focus on the contract. **TenantAccess** is an application-implemented component: it returns only the tenant the principal is authorized to access, never blindly taking tenantId from the request. If an account is authorized for multiple tenants, an explicit tenant-selection contract and membership check are required.

This code illustrates **a single exact status**, combined with AND across other fields. To support **multiple statuses with OR**, extend the contract and controller to accept a repeated-value list with dedicated validation. **Strict rejection of unknown/duplicated singleton parameters** from Section 8 must also be added explicitly, because Spring MVC does not enforce that strict policy by default.

**Validation note:** In production, validate that **customerId** is non-blank and matches length/format rules; constrain BigDecimal precision and scale; and standardize error responses when enum/Instant parsing fails. When using @Min/@Max on controller parameters, ensure method validation support is enabled for your Spring version.

### 12.3. Repository and Specifications building dynamic predicates

~~~java
public interface OrderRepository extends
        JpaRepository<OrderEntity, UUID>,
        JpaSpecificationExecutor<OrderEntity> {
}
~~~

Service example:

~~~java
@Service
public class OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderPageResponse find(
            String tenantId, OrderFilter f, int page, int size) {

        Specification<OrderEntity> spec = (root, query, cb) ->
                cb.equal(root.get("tenantId"), tenantId);

        if (f.status() != null) {
            spec = spec.and((root, query, cb) ->
                    cb.equal(root.get("status"), f.status()));
        }
        if (f.customerId() != null) {
            spec = spec.and((root, query, cb) ->
                    cb.equal(root.get("customerId"), f.customerId()));
        }
        if (f.createdFrom() != null) {
            spec = spec.and((root, query, cb) ->
                    cb.greaterThanOrEqualTo(
                        root.<Instant>get("createdAt"),
                        f.createdFrom()));
        }
        if (f.createdBefore() != null) {
            spec = spec.and((root, query, cb) ->
                    cb.lessThan(
                        root.<Instant>get("createdAt"),
                        f.createdBefore()));
        }
        if (f.minTotal() != null) {
            spec = spec.and((root, query, cb) ->
                    cb.greaterThanOrEqualTo(
                        root.<BigDecimal>get("total"), f.minTotal()));
        }
        if (f.maxTotal() != null) {
            spec = spec.and((root, query, cb) ->
                    cb.lessThanOrEqualTo(
                        root.<BigDecimal>get("total"), f.maxTotal()));
        }

        Sort order = Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id"));

        Page<OrderEntity> found = repository.findAll(
                spec, PageRequest.of(page, size, order));

        List<OrderView> items = found.getContent().stream()
                .map(entity -> new OrderView(
                        entity.getId().toString(),
                        entity.getStatus(),
                        entity.getTotal(),
                        entity.getCurrency(),
                        entity.getCreatedAt()))
                .toList();

        return new OrderPageResponse(
                items, page, size, found.getTotalElements());
    }
}
~~~

This predicate composition illustrates two invariants:

1. **tenantId is attached before all optional filters**, as it is a server-enforced authorization condition.
2. Each new filter is joined with **AND**; from here on, both code and OpenAPI must preserve that exact semantics.

This is instructional code; you must add imports, actual entity/repository definitions, **validation**, a **Problem Details** handler, security configuration, and integration tests before running. At high volumes, the **COUNT** query executed by `Page` can be costly; consider `Slice` or a cursor. If the API supports multiple statuses, use **root.get("status").in(statuses)** with a parsed, bounded list, avoiding raw string SQL construction.

## 13. Response design and error handling

When a filter request is valid but **matches no results**, the normal response is **200 OK with an empty list**, not 404:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "items": [],
  "page": 0,
  "size": 20,
  "totalItems": 0
}
~~~

**404 Not Found** is appropriate when a **specific resource URI** does not exist, such as **GET /orders/ord-404**, not because a filtered collection has zero matching items.

| Scenario | Appropriate HTTP status | Guidance |
| --- | --- | --- |
| Valid filter with results | **200 OK** | List + pagination metadata |
| Valid filter with empty set | **200 OK** | `items` is an empty array |
| Wrong type, unknown enum, inverted range, size out of bounds | **400 Bad Request** | Report parameter name and constraint |
| Unauthenticated | **401 Unauthorized** | Follow authentication scheme |
| No permission to view collection/tenant | **403 Forbidden** or 404 per concealment policy | Do not leak data or total count of another tenant |
| Rate limited | **429 Too Many Requests** | May include Retry-After |
| Overloaded or dependency temporarily down | **503 Service Unavailable** | May include Retry-After; do not treat as filter error |
| Query exceeds application limits | **400** with limit description or contract-defined error | Do not return generic 500 when actively rejecting |

### Problem Details for filter errors

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.com/problems/invalid-filter",
  "title": "Invalid filter",
  "status": 400,
  "detail": "createdFrom must be before createdBefore",
  "invalidParams": [
    {
      "name": "createdBefore",
      "reason": "Upper bound must be greater than createdFrom"
    }
  ]
}
~~~

**Problem Details (RFC 9457)** provides a consistent error structure; **invalidParams** in the example is an **API-defined extension**, not a mandatory standard field. Avoid returning stack traces, SQL, or internal details.

## 14. Describing filters, types, and bounds accurately in OpenAPI

Condensed OpenAPI 3.1 example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Collection API
  version: 1.0.0
paths:
  /api/v1/orders:
    get:
      summary: List orders with filtering and pagination
      description: >
        Filters across different fields are combined with AND.
        createdFrom is inclusive; createdBefore is exclusive.
        minTotal and maxTotal are both inclusive; amounts are in VND.
        Results include only orders the caller is permitted to view.
      parameters:
        - in: query
          name: status
          description: Exact status (single value)
          schema:
            type: string
            enum: [PENDING, PAID, SHIPPED, CANCELLED]
        - in: query
          name: customerId
          description: Exact customer ID within authorized scope
          schema: { type: string, maxLength: 80 }
        - in: query
          name: createdFrom
          description: Inclusive lower-bound timestamp
          schema: { type: string, format: date-time }
        - in: query
          name: createdBefore
          description: Exclusive upper-bound timestamp
          schema: { type: string, format: date-time }
        - in: query
          name: minTotal
          description: Inclusive lower-bound amount in VND
          schema: { type: number, minimum: 0 }
        - in: query
          name: maxTotal
          description: Inclusive upper-bound amount in VND
          schema: { type: number, minimum: 0 }
        - in: query
          name: page
          schema: { type: integer, minimum: 0, default: 0 }
        - in: query
          name: size
          schema: { type: integer, minimum: 1, maximum: 100, default: 20 }
      responses:
        '200':
          description: List matching filters, possibly empty
          content:
            application/json:
              schema:
                type: object
                required: [items, page, size, totalItems]
                properties:
                  items:
                    type: array
                    items:
                      type: object
                      required: [id, status, total, currency, createdAt]
                      properties:
                        id: { type: string }
                        status: { type: string }
                        total: { type: number }
                        currency: { type: string }
                        createdAt: { type: string, format: date-time }
                  page: { type: integer }
                  size: { type: integer }
                  totalItems: { type: integer, format: int64 }
        '400':
          description: Invalid filter or pagination
          content:
            application/problem+json:
              schema: { type: object }
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
~~~

The table in Section 7 mentions **multi-value status** as an extension option, whereas **the OpenAPI above intentionally supports only a single status**, matching the Java example in Section 12. When adding multi-value support, update controller, parser, validation, tests, and OpenAPI together. In OpenAPI, an array parameter can use **style: form, explode: true** to represent **status=PAID&status=SHIPPED**.

Beyond the schema, real-world API documentation should specify **URI examples**, filter length limits, cacheability, unknown parameter policy, and authentication requirements. Never let the docs claim OR filtering while the code reads only a single value.

## 15. Testing the API: data, ranges, combinations, and authorization

### 15.1. Preparing a small dataset with sufficient boundary cases

Suppose the server serves tenant T1 and has the following orders:

| ID | Tenant | Status | Total (VND) | CreatedAt UTC |
| --- | --- | --- | ---: | --- |
| o-01 | T1 | PAID | 100,000 | 2026-11-01T00:00:00Z |
| o-02 | T1 | PAID | 300,000 | 2026-11-18T12:00:00Z |
| o-03 | T1 | PENDING | 300,000 | 2026-11-20T07:00:00Z |
| o-04 | T1 | PAID | 500,000 | 2026-11-30T23:59:59Z |
| o-05 | T1 | PAID | 500,001 | 2026-11-28T05:00:00Z |
| o-06 | T1 | PAID | 400,000 | 2026-12-01T00:00:00Z |
| o-07 | T2 | PAID | 200,000 | 2026-11-18T12:00:00Z |

For the request:

~~~text
GET /api/v1/orders
    ?status=PAID
    &createdFrom=2026-11-01T00:00:00Z
    &createdBefore=2026-12-01T00:00:00Z
    &minTotal=100000
    &maxTotal=500000
~~~

After proper percent-encoding and authenticating the caller in T1, the result set must contain **o-01, o-02, o-04**, ordered by **createdAt DESC, id DESC** as **o-04, o-02, o-01**. The remaining records are excluded due to status, amount range, timestamp bounds, or tenant.

### 15.2. Recommended test matrix

| Test | Outcome to prove |
| --- | --- |
| Exact status=PAID | Returns only status PAID, not PENDING |
| Exact customerId | Returns only the authorized customer ID |
| minTotal=maxTotal=100000 | Returns records with total exactly 100,000 when using inclusive bounds |
| total below min and above max | Accurately excluded |
| createdAt equal to createdFrom | Included |
| createdAt equal to createdBefore | Excluded |
| createdFrom >= createdBefore | 400 per this lesson's contract |
| minTotal > maxTotal | 400, does not return everything |
| status=UNKNOWN or minTotal=abc | 400 with error identifying the parameter |
| No filters | 200 with default pagination within tenant |
| Valid filter, no matches | 200 with empty items |
| Combining status + date + amount | Exact **intersection** of condition sets |
| Records with identical timestamps on page boundary | Deterministic ordering via id tie-breaker |
| T2 has records matching all other filters | T1 cannot read T2's data or total count |
| Unknown query parameter or repeated singleton | Properly rejected if API commits to strict mode |
| Multi-value status filter | Test only when contract, controller, and OpenAPI support multi-value |
| Data changes during pagination | Behavior matches contract; do not promise snapshot if none is provided |
| Query on large dataset | Latency, rows scanned, and resource usage stay within SLO |

### 15.3. MockMvc example focusing on condition intersection

~~~java
@Test
void filtersByExactStatusAndInclusiveExclusiveRange() throws Exception {
    mockMvc.perform(get("/api/v1/orders")
            .param("status", "PAID")
            .param("createdFrom", "2026-11-01T00:00:00Z")
            .param("createdBefore", "2026-12-01T00:00:00Z")
            .param("minTotal", "100000")
            .param("maxTotal", "500000")
            .param("page", "0")
            .param("size", "20"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.items.length()").value(3))
        .andExpect(jsonPath("$.items[0].id").value("o-04"))
        .andExpect(jsonPath("$.items[1].id").value("o-02"))
        .andExpect(jsonPath("$.items[2].id").value("o-01"));
}
~~~

The example assumes the fixture data above is loaded and the caller is **authenticated as tenant T1**. In a real Spring Security project, attach an appropriate test principal/token; never disable authorization to make tests pass.

Add negative tests:

~~~java
@Test
void rejectsReversedDateRange() throws Exception {
    mockMvc.perform(get("/api/v1/orders")
            .param("createdFrom", "2026-12-01T00:00:00Z")
            .param("createdBefore", "2026-11-01T00:00:00Z"))
        .andExpect(status().isBadRequest());
}

@Test
void returnsEmptyPageForValidFilterWithNoMatches() throws Exception {
    mockMvc.perform(get("/api/v1/orders")
            .param("status", "CANCELLED"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.items").isArray())
        .andExpect(jsonPath("$.items.length()").value(0));
}
~~~

These tests are contract examples and require imports and real fixtures. To prove multi-tenant isolation, run integration tests against a real database or compatible DB container, verifying both **items** content and **totalItems**; unit tests of the controller alone cannot catch a query missing the tenant condition.

## 16. Performance, caching, and observability in production

### 16.1. Filters can generate heavy load

A request with size 100 does not mean the database reads only 100 rows. A query may scan millions of records to find matching rows. On large datasets, monitor:

- **p95/p99 latency** by filter group.
- Rows scanned, execution plans, index usage, slow queries.
- Database CPU/IO utilization, memory sorts, lock contention, connection pool saturation.
- Deep page access counts, page sizes, count query frequency.
- Client request volume and retry frequency.

Enforce size caps, rate limits, and timeouts; block overly expensive filter or sort combinations if they violate SLOs. For systems requiring full-text search, multi-field analytics, or complex aggregations, consider offloading to a read model or search engine to avoid overloading the transactional database.

### 16.2. Caching filter results

GET is generally cacheable as an HTTP method, but **whether to cache** depends on the data and authorization model. Order collections contain private information: choose **Cache-Control: private** or **no-store** depending on sensitivity and application requirements. The response example in Section 9 uses **private, no-store** to illustrate not storing results.

If filter results are cached on the backend, the cache key must at minimum account for:

- Normalized filters: status, time/numeric bounds, customerId.
- Page/cursor and sort.
- Tenant, authorization scope, and any parameters affecting the representation.
- Data version or invalidation rules when orders change.

**Never share a cache entry between two tenants** just because the filter URL matches. ETags and conditional GET for a collection must reflect **the representation for the query and authorization scope**, never using a single resource's ETag as a validator for arbitrary search results.

### 16.3. Safe logging

You can log **filter parameter names**, result cardinality, query duration, and correlation IDs; mask or hash sensitive values per policy. Avoid dumping full queries containing personal data into public logs. Metrics carrying raw customerId or search strings as labels cause **high cardinality**, driving up costs and degrading monitoring quality.

## 17. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not defining AND/OR | Clients misinterpret result sets | Publish that different fields use AND, and multi-value on the same field uses OR if supported |
| Ambiguous bound names | Duplicate or missing records at boundaries | Use inclusive `createdFrom`, exclusive `createdBefore` |
| Comparing timestamps as strings | Time-zone/offset and ordering bugs | Parse to `Instant`, compare using temporal types |
| Using float for money | Comparison boundary errors | Use `BigDecimal`/minor units, specify currency |
| Ignoring invalid enums/parameters | Returns unintended extra results | Validate and consistently return 400 |
| Returning 404 on empty results | Clients think the collection does not exist | Return 200 with empty `items` |
| Filtering after pagination | Under-filled pages, wrong totals, data leaks | Apply authorization/business filters before sorting/pagination in the DB |
| Letting caller supply tenantId unchecked | Cross-tenant access | Derive tenant scope from verified principal |
| Concatenating user input into SQL | SQL injection | Bind parameters, Specifications/Criteria |
| Arbitrary column sorting | Leaks fields, uncontrollable queries | Allowlist sort fields and bound queries |
| Sorting only by timestamp | Unstable pages on timestamp ties | Add a unique tie-breaker |
| Never inspecting execution plans | Queries slow down as data grows | Index with measurement, load tests, and monitoring |
| Sharing caches of private results | Cross-user data exposure | Scope cache keys by permission/tenant or disable caching |
| OpenAPI states multi-value, code accepts singleton | Client/server mismatch | Keep parser, docs, and contract tests in sync |

## 18. Practice exercise: querying store products

An e-commerce API has the collection **GET /api/v1/products** with data:

- **id**, **category**, **brand**, **status** (ACTIVE/INACTIVE).
- **price** in VND, **createdAt** as a UTC timestamp.
- **stockQuantity**, **merchantId**; products are visible only when the user has access within that business scope.
- Millions of products, continuously added and updated.

Client requirement: filter ACTIVE products across two different categories, priced from **50,000 to 300,000 VND**, created in November 2026, sorted newest first, 25 products per page. A merchant admin user may only view items belonging to their authorized merchant.

### Tasks

1. **Design the URI:** choose query parameter names for category, status, minPrice, maxPrice, createdFrom, createdBefore, page/size. Publish AND/OR semantics and URL encoding rules.
2. **Define boundaries:** state whether products priced at exactly 50,000/300,000 and `createdAt` at exactly Nov 1 or Dec 1 are included; explain why a half-open time interval is chosen.
3. **Build a truth table:** at least eight products, including exact boundary prices/timestamps, other statuses, another merchant, and a product outside the categories; list the returned ID set.
4. **Design errors:** behavior for minPrice > maxPrice, malformed datetime, unknown status, repeated category, size > 100, and unknown parameters.
5. **Write parameterized SQL:** ensure merchant authorization filter is applied before sorting/pagination; propose an index for the common query pattern.
6. **Write a Spring controller/service:** use DTOs, validation, Specifications or Criteria API, and `PageRequest` with deterministic sorting.
7. **Write OpenAPI:** describe enums, inclusive/exclusive bounds, multi-value category, max size, empty 200 response, and 400 Problem Details.
8. **Write tests:** exact match, range boundaries, AND/OR, tenant/merchant isolation, pagination, unknown fields, and load tests on a representative dataset.
9. **Analyze performance:** choose offset or cursor based on needs; check count queries, indexes, caching, and data mutations between pages.

**Deliverables:** URI and filter contract, verification truth table, logical condition diagram, Java/Spring code, OpenAPI spec, test cases, and security/performance analysis.

### Self-assessment criteria

A strong solution preserves these invariants:

- **Semantically accurate filtering:** exact match never silently turns into full-text search; numeric/time bounds have explicit rules; all fields combine accurately via AND/OR.
- **Properly scoped filtering:** all results and total counts include only resources the caller is authorized to see; sensitive data never leaks via cache or errors.
- **Stable filtering:** deterministic sorting by unique key, reasonable page size, and data-mutation handling consistent with the contract.
- **Verifiable filtering:** OpenAPI, code, error responses, and tests share the exact same semantics, backed by performance evidence.

## 19. Checklist before publishing a collection filtering endpoint

| Question | Passes only when |
| --- | --- |
| Is each query parameter's meaning agreed upon? | Field, type, enum, and normalization rules are known |
| Is exact match distinguished from text search? | The contract is unambiguous |
| Do numeric/time ranges have clear bounds? | `>=`, `>`, `<=`, or `<` is explicit for each parameter |
| Is the time zone for date filters specified? | ISO instant/offset or business time zone is published |
| Are AND/OR rules explicit? | Combination examples and multi-value grouping are documented |
| Are null, absent, empty, and wrong-type inputs handled? | Consistent results/errors and tests exist |
| Are authorization conditions embedded in the query? | No data or counts leak from other tenants/merchants |
| Is the query builder safe? | Bind parameters, allowlisted filter/sort fields |
| Is sorting deterministic? | Unique-key tie-breaker is present |
| Are page size, offset/cursor bounded? | Unbounded downloads or arbitrary scans are impossible |
| Do responses and errors have a clear contract? | 200 with list (possibly empty), 400 Problem Details on invalid filters |
| Does OpenAPI match the code? | Schemas, field names, types, bounds, and multi-value are tested |
| Have load and indexes been measured? | EXPLAIN/load tests run on representative data |
| Are caching and telemetry controlled? | No data leaks, no high-cardinality metrics |

## 20. Conclusion

**Collection filtering** is a core part of a REST API contract. A well-designed GET endpoint must clearly answer: **which fields support exact match, which ranges are inclusive or exclusive, how conditions combine via AND/OR, which resources the caller is allowed to see, and how pagination order is guaranteed**.

An effective design workflow is **define filter semantics → choose types and bounds → enforce authorization → build safe predicates → sort and paginate deterministically → document in OpenAPI → test boundaries and performance**. When both contract and implementation follow those rules, clients get explainable results while servers run queries safely even as data continues to grow.
