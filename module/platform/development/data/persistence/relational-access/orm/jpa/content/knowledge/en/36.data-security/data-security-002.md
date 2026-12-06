# Controlling Dynamic Filter and Sort Fields with an Allowlist

In JPA applications, data-listing APIs often need to allow users to **filter** and **sort** flexibly:

```http
GET /api/orders?status=PAID&createdFrom=2026-01-01T00:00:00Z&sort=-createdAt,id&page=0&size=20
```

This seemingly simple feature can create vulnerabilities if the server takes field names or `ORDER BY` syntax directly from the request and concatenates them into JPQL/SQL, or passes all sort/filter parameters straight to JPA without restriction. The consequences are not limited to **SQL/JPQL injection**, but also **data leakage**, bypassing tenant filters, querying sensitive fields, creating expensive joins, and denial of service through overly complex queries.

The core solution is an **allowlist**: the server publishes a set of valid API field names, valid filter operators, data types, sort directions, and resource limits. Those names are **mapped to fixed JPA attributes or Criteria expressions defined by the server**, never used directly as query syntax fragments.

The lesson **“Controlling Dynamic Filter and Sort Fields with an Allowlist”** belongs to the **Data Security** chapter of the **Data Persistence Relational Access ORM JPA** module. It uses Jakarta Persistence, JPQL, Criteria API, and Spring Data JPA examples.

> **Principle:** Bind **values**; allowlist and explicitly map **query structures** such as field names, comparison operators, directions, joins, and expressions. At the same time, enforce **tenant/authorization** conditions controlled by the server so users cannot remove or override them.

---

## 1. The problem starts with a flexible query API

An API allows:

```http
GET /api/orders?filterField=status&filterValue=PAID&sortField=createdAt&sortDirection=desc
```

If a developer builds:

```java
String jpql =
    "select o from PurchaseOrder o " +
    "where o." + filterField + " = :value " +
    "order by o." + sortField + " " + sortDirection;

TypedQuery<PurchaseOrder> query =
    em.createQuery(jpql, PurchaseOrder.class);

query.setParameter("value", filterValue);
```

then only `filterValue` is bound. The three strings `filterField`, `sortField`, and `sortDirection` are inserted into the **JPQL structure**.

Problems:

- The request decides which attributes can be queried.
- The field name may not exist or may belong to a disallowed data area.
- Sort syntax can be turned into dangerous expressions/query fragments depending on how the query is constructed.
- Users can pick sensitive fields even if the API does not return those fields.
- Users can trigger queries with large joins or expensive ordering.

**Never use an uncontrolled part of the request as a JPQL/SQL identifier or expression.**

## 2. How do SQL injection and JPQL injection differ?

SQL injection occurs when external data is interpreted as SQL syntax. JPQL injection follows the same idea, but via JPA's entity query language.

Risk example:

```java
String sql =
    "select * from purchase_orders order by " + requestSort;

em.createNativeQuery(sql).getResultList();
```

This concatenates **query structure** from input.

JPQL is also dangerous if concatenated:

```java
String jpql =
    "select o from PurchaseOrder o order by o." + requestSort;
```

Using ORM/JPA does not make string concatenation safe. Even if a payload form is rejected by the provider parser, letting the client control query structure is an uncontrolled design.

## 3. Why doesn't `setParameter()` bind column names?

JPA parameters are for **values**, such as:

```java
TypedQuery<PurchaseOrder> q = em.createQuery(
    "select o from PurchaseOrder o where o.status = :status",
    PurchaseOrder.class
);
q.setParameter("status", OrderStatus.PAID);
```

But you cannot write:

```jpql
select o
from PurchaseOrder o
order by :columnName
```

and expect:

```java
query.setParameter("columnName", "createdAt");
```

to become:

```jpql
order by o.createdAt
```

A bind parameter represents a **value**, not an attribute name, identifier, direction, or JPQL fragment. Depending on the provider, that query form may be rejected or interpreted as sorting by a constant, **not sorting by the desired column**.

Therefore:

- Value `PAID` → bind.
- Timestamp value `Instant` → bind.
- Field `createdAt` → select from server allowlist.
- Operator `>=` → select from server-allowed enum set.
- Direction `ASC/DESC` → select from enum.
- Join to `customer` → must be a pre-designed path.

## 4. Allowlist vs. denylist

**Denylist:**

```java
if (!sort.contains(";")
        && !sort.contains("--")) {
    // Assumed safe.
}
```

is insufficient because:

- JPQL/SQL syntax has many forms.
- There are encoding/case/whitespace variations.
- A syntactically valid field name can still be a disallowed field.
- A framework-supported expression can be very expensive.
- An input with no “dangerous” characters can still point to `passwordHash`.

**Allowlist:**

```java
if (!ALLOWED_SORTS.containsKey(clientField)) {
    throw new BadRequestException(
        "Unsupported sort field"
    );
}
```

is preferred: only server-approved names are translated into query attributes.

Do not use identifier regexes like `[A-Za-z_][A-Za-z0-9_]*` as the sole safeguard. A regex only constrains **shape**, not the **permission and semantics** of a field.

## 5. A “field allowlist” must include access permissions

Just because a field exists on an entity does not mean clients should be allowed to filter/sort by it.

Suppose an entity has:

```text
PurchaseOrder
  id
  tenantId
  status
  totalAmount
  createdAt
  customerEmail
  paymentRiskScore
  internalFraudFlag
  deletedAt
```

Even if the API does not return `paymentRiskScore`, a client can use this field to guess the risk score via filtering:

```http
GET /api/orders?paymentRiskScoreMin=80
```

If the response includes counts or matching lists, sensitive information can be inferred.

**Permission to return a field in the response, permission to filter by a field, and permission to sort by a field are three distinct permissions.**

---

## 6. Design the API contract before writing Criteria

Example Order API permissions:

| Public field | Filter | Operators | Sort | Audience |
|---|---|---|---|---|
| `status` | Yes | `eq`, `in` | Maybe not | Tenant user |
| `createdAt` | Yes | `gte`, `lt` | Yes | Tenant user |
| `total` | Yes | `gte`, `lte` | Yes | Tenant user |
| `id` | Yes | `eq` | Yes | Tenant user |
| `customerName` | By permission | `contains` | By permission | Support role |
| `tenantId` | Not from client | Server-enforced equality | No | Infrastructure |
| `deletedAt` | Not from client | Server-enforced null check | No | Infrastructure |
| `paymentRiskScore` | No | — | No | Internal only |

Public field names **do not have to match** JPA properties. For example, clients use `total`, while the entity stores `totalAmount`.

By separating public names from persistence paths, the API can maintain a stable contract when the Java entity is refactored.

## 7. Separate filter and sort allowlists

Do not use a single field list and allow all operations on it.

For example, `notes` might be filterable for keyword containment, while sorting on a long text column is expensive. A computed field might be sortable, but should not allow arbitrary comparisons.

The design should include:

- `filterAllowedFields`.
- `filterAllowedOperators` per field.
- `sortAllowedFields`.
- Role/tenant scope for each capability.
- Query cost limits per field.
- Certain fields usable only when backed by an index or bounded time range.

**A field allowed for filtering is not automatically allowed for sorting.**

## 8. Request contract example

A simple syntax:

```http
GET /api/orders?status=PAID&createdFrom=2026-01-01T00:00:00Z&totalMin=100000&sort=-createdAt,id&page=0&size=25
```

Rules:

- `status`: one value from the public enum.
- `createdFrom`: valid ISO-8601 timestamp.
- `totalMin`: non-negative Decimal money amount, below a reasonable cap.
- `sort`: list of public names optionally prefixed with `-` for DESC.
- `page`: non-negative integer, capped.
- `size`: e.g., from 1 to 100.
- `tenantId`: **not accepted from the request**, taken from the authenticated principal.
- Reject unknown query keys.

Limit numbers are examples; production must tune them to data volume, indexes, and SLAs.

## 9. Do not let query params override mandatory conditions

A dangerous mistake:

```java
Map<String, String> filters = new HashMap<>();
filters.put("tenantId", authenticatedTenant);

filters.putAll(request.getParameterMap()); // Client overwrites tenantId?
```

Even though the `Map` types differ in a real API, the anti-pattern is clear: merging client params on top of mandatory filters.

A safe query must **build mandatory predicates on the server**, such as:

```java
Predicate tenantPredicate =
    cb.equal(root.get("tenantId"), identity.tenantId());

Predicate notDeleted =
    cb.isNull(root.get("deletedAt"));
```

Then combine user-requested filters with AND. Never place `tenantId`/`deletedAt` into the allowlist as fields clients can modify.

---

## 10. Sample entity

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @Column(name = "customer_name")
    private String customerName;

    @Column(name = "payment_risk_score")
    private Integer paymentRiskScore;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Instant getCreatedAt() { return createdAt; }
}
```

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

This is a sample entity, not a full application. If filtering `customerName` from a Customer relation instead of a scalar column, the join must be explicitly defined in the Criteria layer with cardinality/performance evaluated; never let clients send arbitrary paths.

## 11. Separate DTOs from entities

Never bind an HTTP request directly into a JPA entity or `Path<?>`.

A request DTO:

```java
public record OrderSearchRequest(
    String status,
    String createdFrom,
    String totalMin,
    String sort,
    Integer page,
    Integer size
) {}
```

After parsing/validation, convert to a controlled type:

```java
public record ValidatedOrderSearch(
    OrderStatus status,
    Instant createdFrom,
    BigDecimal totalMin,
    List<SortTerm> sorts,
    int page,
    int size
) {}
```

```java
public record SortTerm(
    OrderSortField field,
    SortDirection direction
) {}
```

Do not let unvalidated `String` values flow deep into the query builder.

## 12. Field enum representing public names

```java
public enum OrderSortField {
    CREATED_AT("createdAt"),
    TOTAL("total"),
    ID("id");

    private final String publicName;

    OrderSortField(String publicName) {
        this.publicName = publicName;
    }

    public static OrderSortField fromPublicName(String input) {
        for (OrderSortField field : values()) {
            if (field.publicName.equals(input)) {
                return field;
            }
        }
        throw new IllegalArgumentException(
            "Unsupported sort field"
        );
    }
}
```

Public names are server constants. Users can only choose a member of the enum.

Never create an enum case like `ARBITRARY("...")` that accepts a raw expression from the request.

## 13. Direction enum

```java
public enum SortDirection {
    ASC, DESC;

    public static SortDirection parse(String input) {
        return switch (input) {
            case "asc" -> ASC;
            case "desc" -> DESC;
            default -> throw new IllegalArgumentException(
                "Unsupported sort direction"
            );
        };
    }
}
```

Only two values are allowed. Never concatenate a `sortDirection` string directly into `ORDER BY`.

Uppercase/lowercase can be accepted via controlled normalization, but arbitrary suffixes such as SQL fragments must be rejected.

## 14. Sort syntax using a minus prefix

Request:

```text
sort=-createdAt,id
```

Parser:

```java
static List<SortTerm> parseSort(String raw) {
    if (raw == null || raw.isBlank()) {
        return List.of(
            new SortTerm(
                OrderSortField.CREATED_AT,
                SortDirection.DESC
            )
        );
    }

    String[] parts = raw.split(",", -1);

    if (parts.length > 3) {
        throw new IllegalArgumentException(
            "Too many sort fields"
        );
    }

    List<SortTerm> result = new ArrayList<>();
    Set<OrderSortField> seen = new HashSet<>();

    for (String part : parts) {
        if (part.isEmpty()) {
            throw new IllegalArgumentException("Empty sort term");
        }

        boolean descending = part.startsWith("-");
        String publicField = descending
            ? part.substring(1)
            : part;

        OrderSortField field =
            OrderSortField.fromPublicName(publicField);

        if (!seen.add(field)) {
            throw new IllegalArgumentException(
                "Duplicate sort field"
            );
        }

        result.add(new SortTerm(
            field,
            descending
                ? SortDirection.DESC
                : SortDirection.ASC
        ));
    }
    return List.copyOf(result);
}
```

Add the required `java.util.*` imports. The parser has these properties:

- Caps the number of sort terms.
- Does not use raw fields to construct Criteria.
- Disallows duplicate fields.
- Disallows empty strings.
- Direction is determined by a small published grammar.
- Unknown names are rejected.

Depending on the API, `sort=createdAt:desc` can be used instead of `-`; what matters is a **small, explicit** grammar.

## 15. Do not default unknown sort to createdAt

An error-hiding pattern:

```java
OrderSortField safeField;
try {
    safeField = OrderSortField.fromPublicName(raw);
} catch (Exception ex) {
    safeField = OrderSortField.CREATED_AT;
}
```

While unlikely to create injection, this causes:

- Clients to think the server sorted by their requested field.
- Typos to go undetected.
- Monitoring to miss that clients are sending invalid fields.
- Pagination to behave unexpectedly.
- An unclear API contract.

You should **fail closed with 400 Bad Request** for unknown/unauthorized sort fields, unless the API explicitly defines a documented fallback.

## 16. Limits and sanitization mean different things

Necessary limits:

- Max length of `sort`.
- Max number of sort fields.
- Max filter count.
- Max IN-list size.
- Max page size/offset.
- Max string length and date range.
- Max nested depth if an AST is supported.

These limits reduce denial-of-service and make parsing predictable, but **do not replace the allowlist**. A very short identifier string can still point to a sensitive field if the server permits it.

---

## 17. Criteria API: query structure from constants

JPA `CriteriaBuilder` provides a way to build queries using expression objects rather than concatenating JPQL strings.

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

cq.select(root);
```

However, Criteria **does not automatically make every input safe**. Writing:

```java
root.get(untrustedField)
```

still lets the client decide which path is accessed. It can cause exceptions, query disallowed fields, or trigger unwanted joins/provider behaviors.

You must map from the allowlisted enum to **explicitly written expressions**.

## 18. Selecting the sort path from an enum

```java
static Path<?> sortPath(
        Root<PurchaseOrder> root,
        OrderSortField field) {

    return switch (field) {
        case CREATED_AT -> root.get("createdAt");
        case TOTAL      -> root.get("totalAmount");
        case ID         -> root.get("id");
    };
}
```

Here `"createdAt"`, `"totalAmount"`, and `"id"` are **constants in server code**, not from the query string.

Even though literal JPA property names appear in source, client injection risk is eliminated at the mapping step. If an entity field changes, the code is updated and integration tests catch broken mappings.

## 19. Building ORDER BY safely

```java
static List<Order> buildOrderBy(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        List<SortTerm> terms) {

    List<Order> orders = new ArrayList<>();

    for (SortTerm term : terms) {
        Path<?> path = sortPath(root, term.field());

        orders.add(
            term.direction() == SortDirection.ASC
                ? cb.asc(path)
                : cb.desc(path)
        );
    }

    if (terms.stream().noneMatch(
            t -> t.field() == OrderSortField.ID)) {
        orders.add(cb.asc(root.get("id")));
    }

    return orders;
}
```

Protections:

- `terms` have already been parsed/allowlisted.
- Raw property strings from the client are never passed to `root.get()`.
- Direction is an enum.
- An `id` tie-breaker is added when absent, making sorting more stable when many rows share the same `createdAt` or `totalAmount`.

If `id` is not unique within the table scope or there is a composite key, choose a tie-breaker that guarantees a unique order under the actual mapping.

## 20. Why is a tie-breaker needed?

Suppose 10,000 Orders share the same `createdAt` from a batch import, and the API sorts only by:

```sql
ORDER BY created_at DESC
```

The database is not obligated to maintain a fixed order among equal rows. When using `OFFSET/LIMIT`, pages can duplicate or skip items when query execution order shifts.

Adding:

```sql
ORDER BY created_at DESC, id ASC
```

establishes a total order when ID is unique.

**Note:** A stable tie-breaker does not prevent all pagination issues when data is inserted/deleted between page requests; snapshot consistency or keyset pagination requires separate consideration.

## 21. Multi-sort does not mean arbitrary expressions

The API can allow:

```text
sort=-createdAt,total,id
```

but only allowlisted terms.

Disallow:

```text
sort=lower(customerName)
sort=customer.orders.total
sort=someFunction(...)
```

unless the server explicitly defines **a public capability** mapped explicitly to an expression evaluated for security and performance.

An allowlist of JPA paths does not automatically allow arbitrary functions, joins, or subqueries suggested by the client.

---

## 22. Filter allowlist and corresponding operators

Order filter example:

| Public filter key | JPA field | Server-chosen operator | Type |
|---|---|---|---|
| `status` | `status` | equals | `OrderStatus` |
| `createdFrom` | `createdAt` | greater/equal | `Instant` |
| `createdBefore` | `createdAt` | less than | `Instant` |
| `totalMin` | `totalAmount` | greater/equal | `BigDecimal` |
| `totalMax` | `totalAmount` | less/equal | `BigDecimal` |
| `customerNameContains` | `customerName` | LIKE with escape | String |
| `id` | `id` | equals | Long |

Do not take an `operator` input and concatenate:

```java
"where o." + field + " " + operator + " :value"
```

Instead, each public filter key has fixed semantics or a dedicated, controlled enum set of operators.

## 23. Parse filter fields before building the query

An API can accept:

```java
Map<String, String> filters;
```

but only after:

1. Checking that HTTP parameter names belong to the allowlist.
2. Rejecting keys that appear multiple times if the API only accepts a single value.
3. Limiting count and length.
4. Distinguishing unknown filters from query controls such as `page`, `size`, and `sort`.
5. Parsing values into appropriate Java types.

Never use a `Map<String,Object>` from a JSON request directly as query expressions.

## 24. Reject unsupported fields

```java
private static final Set<String> FILTER_KEYS =
    Set.of(
        "status",
        "createdFrom",
        "createdBefore",
        "totalMin",
        "totalMax",
        "id"
    );

static void validateFilterNames(Set<String> names) {
    for (String name : names) {
        if (!FILTER_KEYS.contains(name)) {
            throw new IllegalArgumentException(
                "Unsupported filter"
            );
        }
    }
}
```

Do not use:

```java
if (requestField.startsWith("order.")) {
    return root.get(requestField.substring(6));
}
```

Because a prefix check still lets users choose arbitrary attributes after the prefix.

## 25. Parse enums safely

Status values should be parsed into an enum with clear rules:

```java
static OrderStatus parseStatus(String raw) {
    try {
        return OrderStatus.valueOf(raw);
    } catch (IllegalArgumentException ex) {
        throw new BadRequestException(
            "Unsupported order status"
        );
    }
}
```

Decide whether to allow case-insensitive input. If desired, normalize with `toUpperCase(Locale.ROOT)` before parsing; never send raw strings into concatenated JPQL.

Important: an `OrderStatus` enum value valid in Java may still **not be permitted for this user role**. For example, an internal status `UNDER_FRAUD_REVIEW` needs a separate capability or should remain non-public.

## 26. Parse timestamps

```java
static Instant parseInstant(String raw) {
    try {
        return Instant.parse(raw);
    } catch (DateTimeParseException ex) {
        throw new BadRequestException(
            "Invalid ISO-8601 timestamp"
        );
    }
}
```

Never concatenate raw time strings into JPQL/SQL; use parameter binding.

An API must standardize:

- UTC/offset support.
- Inclusive/exclusive range boundaries.
- Precision (millisecond/microsecond).
- Default timezone if local dates are accepted.
- Disallowing overly large ranges when querying large datasets.

Good timestamp filter example:

```text
createdAt >= from
AND createdAt < before
```

The half-open interval `[from, before)` reduces “23:59:59.999” bugs when database precision differs.

## 27. Parse monetary amounts

```java
static BigDecimal parseMoney(String raw) {
    try {
        BigDecimal money = new BigDecimal(raw);

        if (money.signum() < 0 || money.scale() > 2) {
            throw new BadRequestException(
                "Invalid amount"
            );
        }

        if (money.compareTo(
                new BigDecimal("1000000000000")) > 0) {
            throw new BadRequestException(
                "Amount out of range"
            );
        }

        return money;
    } catch (NumberFormatException ex) {
        throw new BadRequestException(
            "Invalid decimal amount"
        );
    }
}
```

Scale/maximum limits are illustrative and must match currency, schema, and domain policy. Do not use `double` when exact monetary comparisons are required.

If the API allows filtering by currency, amounts must include currency context or normalized data; comparing 100 USD and 100 VND on a currency-less field is a business logic error.

## 28. Validate filter ranges

A request may send:

```http
?createdFrom=2026-12-01T00:00:00Z&createdBefore=2026-01-01T00:00:00Z
```

`from` is after `before`. The server should return 400 rather than running an unexpectedly always-empty query that hides the client error.

```java
if (from != null && before != null
        && !from.isBefore(before)) {
    throw new BadRequestException(
        "createdFrom must precede createdBefore"
    );
}
```

A maximum range such as 90 days can be required for reporting endpoints with limited indexes. That limit is a **cost policy**, not SQL injection defense.

## 29. Build Criteria predicates only from known fields

Example:

```java
static List<Predicate> filters(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        ValidatedOrderSearch request,
        String authenticatedTenant) {

    List<Predicate> p = new ArrayList<>();

    // Two server-enforced conditions.
    p.add(cb.equal(
        root.get("tenantId"),
        authenticatedTenant
    ));
    p.add(cb.isNull(root.get("deletedAt")));

    if (request.status() != null) {
        p.add(cb.equal(
            root.get("status"),
            request.status()
        ));
    }

    if (request.createdFrom() != null) {
        p.add(cb.greaterThanOrEqualTo(
            root.<Instant>get("createdAt"),
            request.createdFrom()
        ));
    }

    if (request.totalMin() != null) {
        p.add(cb.greaterThanOrEqualTo(
            root.<BigDecimal>get("totalAmount"),
            request.totalMin()
        ));
    }

    return p;
}
```

This is a Criteria example with a typed request. All conditions are chosen by the server; only **values** come from the request, after parsing/validation.

Never pass unverified client property paths or operators into `root.get()`.

## 30. Complete query with filter and sort

```java
public List<PurchaseOrder> search(
        ValidatedOrderSearch request,
        String tenantId) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<PurchaseOrder> query =
        cb.createQuery(PurchaseOrder.class);

    Root<PurchaseOrder> root =
        query.from(PurchaseOrder.class);

    List<Predicate> predicates =
        filters(cb, root, request, tenantId);

    query.select(root);
    query.where(predicates.toArray(Predicate[]::new));
    query.orderBy(buildOrderBy(
        cb, root, request.sorts()
    ));

    TypedQuery<PurchaseOrder> typed =
        em.createQuery(query);

    int offset = Math.multiplyExact(
        request.page(), request.size()
    );

    return typed
        .setFirstResult(offset)
        .setMaxResults(request.size())
        .getResultList();
}
```

Assuming `request.page()/size()` are already bounded, `Math.multiplyExact` prevents integer overflow. Production still needs a maximum offset limit; do not allow pages in the millions simply because the multiplication did not overflow.

Returning entities directly is only appropriate when the API/service does not serialize sensitive fields; usually you should map to a role-appropriate **DTO projection**.

## 31. Count queries must build predicates on a new root

If the API returns total rows, a count query is needed:

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

List<Predicate> countPredicates =
    filters(cb, countRoot, request, tenantId);

countQuery.select(cb.count(countRoot));
countQuery.where(
    countPredicates.toArray(Predicate[]::new)
);

long total = em
    .createQuery(countQuery)
    .getSingleResult();
```

**Do not reuse `Predicate` objects bound to the first query's `root`** for another `CriteriaQuery`. Build fresh predicates based on `countRoot`.

When joins or `distinct` are present, count semantics must be designed separately; do not assume `count(root)` is accurate for every query with a to-many join.

---

## 32. Do not accept arbitrary nested property paths

Dangerous if the API allows:

```http
?sort=customer.account.owner.department.name
```

and the server does:

```java
String[] path = raw.split("\\.");
Path<?> p = root;

for (String segment : path) {
    p = p.get(segment);
}
```

Even without text fragment injection, this:

- Lets clients control association traversal.
- Can cause complex joins or ORM errors.
- Can access sensitive fields on other relations.
- Increases N+1/query cost and unexpected cardinality.
- Gives no authorization guarantee on related entities.

**Never let users pass arbitrary entity navigation paths.**

## 33. Allowing a specific nested field

If business logic needs sorting by customer name, define a public capability `customerName` and an explicit mapping:

```java
static Expression<String> customerNameSort(
        Root<PurchaseOrder> root) {

    Join<PurchaseOrder, Customer> customer =
        root.join("customer", JoinType.LEFT);

    return customer.get("displayName");
}
```

Here:

- Only the known `customer` association is joined.
- Only the known `displayName` is selected.
- The join type is chosen by the server.
- The server can check roles before allowing the sort.
- Indexes/query plans can be evaluated.

If the sample `PurchaseOrder` only has a scalar `customerName`, use `root.get("customerName")` instead of this snippet. The two examples show **two mapping alternatives**.

## 34. Authorization for related entities

A join to Customer must check:

- Does Customer belong to the same tenant?
- Does the relationship have a tenant invariant?
- Does the user have permission to view/sort by Customer?
- Are there private customer fields?
- Are there soft-deleted Customers to exclude?
- Are there policies applied in the Customer repository that are not automatically applied when joining from Order?

A syntactically allowlisted join is **not enough** if it bypasses the related entity's access-control policy.

## 35. To-many joins cause duplicate rows

For example, filtering Orders by `OrderLine.productCategory`:

```java
Join<PurchaseOrder, OrderLine> lines =
    root.join("lines", JoinType.INNER);
```

An Order with 3 matching Lines will produce 3 SQL join rows. Pagination/count results can be duplicated or skewed.

Consider:

- `criteria.distinct(true)`, though it has trade-offs.
- `EXISTS` subquery to check match existence instead of multiplying roots.
- Count distinct where appropriate.
- Avoiding to-many fetch joins with OFFSET/LIMIT without understanding provider behavior.
- Indexing join/filter columns.

**An allowlisted nested filter field may still need a separate query strategy to preserve pagination semantics.**

## 36. Choose EXISTS for multi-valued relationships

Intent: “Orders that have at least one Line in category X”.

```java
Subquery<Long> sub =
    query.subquery(Long.class);

Root<OrderLine> line =
    sub.from(OrderLine.class);

sub.select(line.get("id"));

sub.where(
    cb.equal(
        line.get("order").get("id"),
        root.get("id")
    ),
    cb.equal(
        line.get("category"),
        allowedCategory
    )
);

predicates.add(cb.exists(sub));
```

`allowedCategory` is a parsed/bound value. Property names are constants. Real mappings for `OrderLine.order/category` are required.

`EXISTS` typically avoids duplicating root rows caused by to-many joins. Actual performance must be checked with indexes and execution plans.

---

## 37. LIKE is a separate boundary

A keyword contains filter is often written as:

```java
cb.like(
    root.get("customerName"),
    "%" + keyword + "%"
);
```

If `keyword` contains `%` or `_`, those characters are SQL LIKE wildcards. This is not necessarily SQL injection, yet it can make the filter **broader than intended** and consume resources.

Decide:

- Does the API allow wildcards or only **literal substrings**?
- Is there a min/max keyword length?
- Is there a limit on `contains` over large tables?
- Is an index/full-text search alternative available?

If the API promises “search literal string”, escape LIKE wildcard characters.

## 38. Escaping LIKE characters

Helper example:

```java
static String escapeLikeLiteral(String input) {
    return input
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_");
}
```

Then Criteria:

```java
String pattern =
    "%" + escapeLikeLiteral(keyword) + "%";

Predicate nameMatches = cb.like(
    root.get("customerName"),
    pattern,
    '\\'
);
```

Here `'\\'` follows Java syntax in the code block: the backslash literal char is written as `'\\'` in source. In practice, ensure the JPA provider/DB dialect supports the escape character and test with `%`, `_`, and `\\`.

If using a parameterized query, bind `pattern` as a value. LIKE escaping addresses **wildcard semantics**; parameter binding addresses **query injection**; the allowlist determines **which fields can be searched**.

## 39. Case-insensitive filters have their own cost

You can write:

```java
Predicate p = cb.like(
    cb.lower(root.get("customerName")),
    "%" + escapeLikeLiteral(
        keyword.toLowerCase(Locale.ROOT)
    ) + "%",
    '\\'
);
```

However:

- Lowercasing/collation has locale and Unicode issues.
- A function on a column can prevent normal index usage.
- DB-specific collation/citext/function indexes may fit better.
- Do not let clients choose arbitrary functions.
- Keyword length/contains query cost still needs limits.

A public filter `customerNameContains` should map to an implementation whose performance has been measured, not a raw user expression.

## 40. Empty strings, NULL, and SQL 3-valued logic

```jpql
where o.customerName = :name
```

with `name = null` does not mean `IS NULL` under standard SQL semantics.

If the API supports null filtering, expose an explicit capability:

```text
customerNameIsNull=true
```

mapped to:

```java
cb.isNull(root.get("customerName"))
```

Do not use a client operator `=null` or concatenate `IS NULL` arbitrarily into the query.

Also decide whether an empty string means “no filter”, a literal empty value, or an invalid request; avoid parsers silently dropping important security conditions.

## 41. IN-lists need a maximum element count

If the API allows:

```http
GET /api/orders?statusIn=NEW,PAID
```

the server parses into a safe enum list:

```java
List<OrderStatus> statuses =
    parseAllowedStatuses(rawStatuses);

if (statuses.isEmpty() || statuses.size() > 5) {
    throw new BadRequestException(
        "Invalid status list size"
    );
}

predicates.add(root.get("status").in(statuses));
```

Do not concatenate:

```java
"where status in (" + rawStatuses + ")"
```

Pass collection values via Criteria/query binding and cap the count to prevent bloated queries.

Also define empty-list semantics: return empty results or 400; never accidentally drop the filter and return **all** data.

## 42. Comparison operators should match field types

A flexible expression API might allow:

```json
{
  "filters": [
    {"field": "total", "op": "gte", "value": "100000"},
    {"field": "status", "op": "eq", "value": "PAID"}
  ]
}
```

Do not allow arbitrary `op`. Allowlist per field:

```text
total:
  eq, gte, lte

createdAt:
  gte, lt

status:
  eq, in

customerName:
  contains
```

A `gt` on an enum or `contains` on `BigDecimal` should not be coerced automatically.

## 43. Operator enum

```java
public enum FilterOperator {
    EQ, IN, GTE, LTE, LT, CONTAINS
}
```

Each `FilterField` defines its allowed operator set. When building Criteria, use `switch(field, operator)` or a **server-initialized** handler registry, never turning raw operation strings into expressions.

Do not expose specialized SQL operators such as regexp or user-defined functions unless security, complexity, and indexing have been evaluated.

## 44. Filter ASTs must have depth limits

If the API accepts:

```json
{
  "or": [
    {"and": [
      {"field": "status", "op": "eq", "value": "NEW"},
      {"field": "total", "op": "gte", "value": "100"}
    ]},
    {"field": "status", "op": "eq", "value": "PAID"}
  ]
}
```

do not allow unbounded nested AND/OR trees.

Require:

- Max AST depth.
- Max total nodes/conditions.
- Max OR branches.
- Max IN-list elements.
- Max string lengths.
- Max joins/subqueries.
- Operator whitelist per field.
- Mandatory tenant/access predicates outside the entire user expression.

Safe composition example:

```text
WHERE tenant_id = :trustedTenant
  AND deleted_at IS NULL
  AND (userAllowedExpression)
```

Never let a user expression `OR true` its way out of the tenant guard.

## 45. Incorrect OR grouping can leak tenants

Logic anti-pattern:

```sql
WHERE tenant_id = :tenant
  AND status = 'PAID'
  OR status = 'NEW'
```

Because `AND` has higher precedence than `OR`, the result can include **all tenants with status NEW**.

Right:

```sql
WHERE tenant_id = :tenant
  AND (status = 'PAID' OR status = 'NEW')
```

In the Criteria API:

```java
Predicate userChoice = cb.or(
    cb.equal(root.get("status"), OrderStatus.PAID),
    cb.equal(root.get("status"), OrderStatus.NEW)
);

Predicate secure = cb.and(
    cb.equal(root.get("tenantId"), trustedTenant),
    cb.isNull(root.get("deletedAt")),
    userChoice
);
```

Separating **mandatory security predicates** from the user-supplied AST reduces precedence bugs.

## 46. Do not let clients pass raw JPQL/WHERE

Some “generic search APIs” accept:

```json
{"where": "status = 'PAID' OR 1=1"}
```

or:

```json
{"orderBy": "createdAt DESC"}
```

and concatenate them directly into JPQL.

This creates a wide injection surface, is hard to audit, and lacks a capability model. Do not build public APIs where “the client sends a SQL/JPQL fragment”.

Replace it with a **small DSL with typed fields/operators/values**; the server owns all query syntax.

---

## 47. Sorting by computed expressions

Valid need:

```text
sort=customerNameNormalized
```

The server can define:

```java
Expression<String> normalized =
    cb.lower(root.get("customerName"));

Order order = cb.asc(normalized);
```

If this is a **public enum sort option**, it is far safer than letting clients enter `lower(customerName)`.

Evaluate:

- DB index/collation.
- NULL ordering.
- Portability across providers/dialects.
- Whether the field carries sensitive signals.
- Whether stable ordering is preserved when values tie.

## 48. Public aliases are not JPQL expressions

For example, the public name `total` can point to `totalAmount` or a server-defined calculated expression. Refactoring the database column later does not force changing the API name.

Do not let clients send underlying SQL column names like `total_amount` just because the table has that column. JPA property names and database column names belong to different layers.

**An explicit mapping layer is where permissions, stability, and portability are managed.**

## 49. Null ordering needs an explicit policy

A sort field can be NULL:

```text
customerName = null
```

Null placement in `ASC/DESC` depends on the DB/dialect or configuration.

If the API requires consistency:

- Define `NULLS FIRST/LAST` in the contract.
- Use a Criteria CASE expression or provider-supported null handling when needed.
- Ensure a unique tie-breaker.
- Write integration tests against the target database.

Never accept raw `NULLS LAST` from the client and concatenate it into SQL. If clients should choose null ordering, use a separate bounded enum allowlist.

## 50. Collation, locale, and stability

Sorting user names can differ across:

- Case-sensitive vs. case-insensitive collation.
- Accent-sensitive vs. accent-insensitive.
- Unicode normalization.
- DBMS and locale.
- Postgres/MySQL/SQL Server.

If the API guarantees Vietnamese ordering, appropriate collation/indexes may be needed rather than calling `lower()` on every database. Clients must not arbitrarily specify a collation name unless it is allowlisted and evaluated.

## 51. Every sort must consider query cost

An indexed field like `createdAt` is usually easier to paginate than an expression `lower(longText)`.

When exposing a sort field, review:

- Does an index support WHERE + ORDER BY?
- Does sorting on a function need a functional index?
- Cardinality and NULL distribution?
- Does OFFSET/LIMIT require sorting the whole table?
- Does a join path multiply rows?
- Does relative ordering leak information?

**The allowlist is both a security policy and a resource policy.**

---

## 52. Spring Data Sort is not an allowlist

Spring Data provides:

```java
Sort sort = Sort.by(
    Sort.Order.desc("createdAt")
);
```

This is fine when the property name is a server constant.

Dangerous when:

```java
Sort sort = Sort.by(rawClientProperty);
```

or:

```java
Pageable pageable = PageRequest.of(
    page, size, Sort.by(requestSort)
);
```

when `requestSort` has not passed through an allowlist. Spring may validate property paths in some contexts, yet **does not decide which fields a user is allowed to use**. A validation framework does not replace an access-control policy.

## 53. Mapping public names to Spring Sort

```java
private static final Map<String, String> SORT_FIELDS =
    Map.of(
        "createdAt", "createdAt",
        "total", "totalAmount",
        "id", "id"
    );

static Sort safeSort(List<SortTermInput> inputs) {
    if (inputs.size() > 3) {
        throw new BadRequestException("Too many sorts");
    }

    List<Sort.Order> orders = new ArrayList<>();
    Set<String> seen = new HashSet<>();

    for (SortTermInput input : inputs) {
        String property = SORT_FIELDS.get(input.field());

        if (property == null || !seen.add(property)) {
            throw new BadRequestException(
                "Unsupported/duplicate sort field"
            );
        }

        Sort.Direction direction =
            switch (input.direction()) {
                case "asc" -> Sort.Direction.ASC;
                case "desc" -> Sort.Direction.DESC;
                default -> throw new BadRequestException(
                    "Invalid sort direction"
                );
            };

        orders.add(new Sort.Order(direction, property));
    }

    if (!seen.contains("id")) {
        orders.add(Sort.Order.asc("id"));
    }

    return Sort.by(orders);
}
```

`SortTermInput` is the request DTO, while `SORT_FIELDS` is declared by the server. Every property string passed into `Sort.Order` comes from a **constant map**, never verbatim input.

## 54. Pageable must bound page size

```java
int page = Math.max(0, requestPage);
int size = Math.min(
    Math.max(requestSize, 1),
    100
);

Pageable pageable = PageRequest.of(
    page, size, safeSort(sortTerms)
);
```

The snippet above illustrates bounding, yet **clamping negative values to 0 can hide invalid requests**. Secure/consistent APIs generally return 400 for `page < 0`, `size <= 0`, or `size > MAX`, unless the contract explicitly documents clamping.

Extremely large page numbers can still cause expensive OFFSETs. Enforce a max offset or use keyset pagination.

## 55. `JpaSort.unsafe` must be avoided on public input

Spring Data JPA offers expression-based sorting helpers such as `JpaSort.unsafe(...)`.

They exist for cases where a developer **intentionally** uses a controlled expression, not as a way for clients to send arbitrary SQL/JPQL functions.

Never write:

```java
JpaSort.unsafe(untrustedRequestSort)
```

because it bypasses property-path validation. If an unsafe expression is truly needed, it must be a **server-chosen constant** corresponding to a reviewed enum value.

## 56. Spring Data Specification does not grant authorization automatically

A pattern:

```java
Specification<PurchaseOrder> spec =
    (root, query, cb) -> cb.and(
        cb.equal(
            root.get("tenantId"),
            trustedTenant
        ),
        cb.isNull(root.get("deletedAt")),
        cb.equal(
            root.get("status"),
            validatedStatus
        )
    );
```

Then:

```java
repository.findAll(spec, pageable);
```

If `validatedStatus` is already parsed and `pageable` uses a safe Sort, the pattern can be appropriate.

However, `Specification` does not automatically:

- Check authorization.
- Check user field allowlists.
- Limit nested joins.
- Prevent query complexity.
- Protect count queries from duplicate rows.

**`Specification` is a code-structuring tool, not a security policy.**

## 57. Avoid repository APIs accepting raw Sort from controllers

A service interface prone to misuse:

```java
Page<PurchaseOrder> search(
    Map<String, Object> filters,
    Sort userProvidedSort
);
```

if any controller can build a `Sort` from the request before validation.

Better:

```java
Page<OrderView> search(
    ValidatedOrderSearch request,
    AuthenticatedIdentity actor
);
```

The application service receives a **typed validated capability request**, then builds the JPA query. Return `OrderView` DTOs according to permissions instead of full entities.

## 58. Static JPA metamodel reduces refactoring errors

If the project generates the static metamodel, Criteria can use:

```java
root.get(PurchaseOrder_.createdAt)
```

instead of:

```java
root.get("createdAt")
```

Benefits:

- Reduces property name typos.
- Catches mapping errors early at compile time.
- Preserves type information.
- Combined with an enum allowlist, the mapping is clear.

However, the generated metamodel **does not replace an allowlist**. Users are not permitted to select every attribute just because it exists in `PurchaseOrder_`.

---

## 59. Role-based permissions

Suppose:

- CUSTOMER can filter/sort by `createdAt`, `status`, `total`.
- SUPPORT can additionally filter by `customerName` after scope checks.
- RISK_ANALYST can use certain risk fields, but only on a dedicated endpoint.

Do not put all fields into a global map and hope controllers won't expose them.

Capabilities can be modeled as:

```java
record SortCapability(
    OrderSortField field,
    Set<Role> roles
) {}
```

When parsing:

```java
if (!capability.roles().contains(actor.role())) {
    throw new ForbiddenSearchFieldException();
}
```

Tenant/record-level authorization must also be checked. A role alone is not necessarily sufficient.

## 60. Filter fields can leak data even when not returned

Suppose the response only contains:

```json
{"orderId":100,"status":"NEW"}
```

But the API allows filtering `paymentRiskScore > 80`. The client tests thresholds and observes how many records match, inferring the internal field.

Even allowing sorting by risk score can reveal relative rankings among Orders.

Therefore, security reviews of filter/sort fields must consider **inference attacks**, not only whether the response DTO hides the field.

## 61. Response counts also need authorization

If a query accepts:

```http
GET /api/orders?customerEmailContains=example.com
```

and returns:

```json
{"totalElements":12345}
```

the total count can reveal information about a sensitive dataset.

Tenant/ownership filters must apply to both the **data query and count query**. If policy requires hiding exact counts, omit exact counts or use an appropriate endpoint.

Never build a count query without tenant conditions just because “it only counts, without returning records”.

## 62. Mandatory security filters must also be in exports

Common bugs:

- Search API applies `tenantId`.
- CSV export API calls a different repository without `tenantId`.
- Frontend merely hides a field while backend still accepts sort/filter.
- Background report runs a query with pagination parameters without auth scoping.

In multi-tenant systems, every read entrypoint (list, count, export, admin, batch preview) needs consistent enforcement.

Ideally, a central policy/criteria builder **that APIs cannot disable** is paired with DB RLS when required by the threat model.

## 63. Clients must not control tenant attributes

Keep these keys out of the public allowlist unless the caller is authorized:

```text
tenantId
ownerId
deletedAt
isInternal
permissionMask
accessScope
```

Even if the client sends a value matching the current session, the server must not treat the request value as authoritative.

If admins are allowed to filter across tenants, build an **admin-specific capability** with explicit authorization/auditing rather than opening it to all users.

## 64. Soft delete is a mandatory predicate

When an entity has `deletedAt`:

```java
cb.isNull(root.get("deletedAt"))
```

must be applied if the API only returns active records.

Do not let clients send:

```http
?deletedAtIsNull=false
```

and disable the visibility policy, unless the endpoint and role are explicitly designed for “include deleted”.

ORM filters/provider-specific soft-delete annotations can help, but direct JPQL/native SQL and some join paths still require verification.

## 65. Database Row-Level Security is an extra layer

A DBMS supporting RLS can restrict rows by tenant/user/session context directly at the database.

RLS helps when many code paths exist, with important caveats:

- Database roles and session variables must be set safely.
- Connection pooling must reset context properly.
- Admin/migration roles may bypass RLS.
- JPA Criteria still needs filter/sort allowlists to limit fields and query cost.
- Test multi-tenancy with connection reuse.

**RLS does not replace API allowlists**, because RLS protects rows, not necessarily expressions or query resource consumption.

---

## 66. Do not turn arbitrary JSON property names into entity paths

A REST endpoint like:

```json
{
  "sort": [
    {"field": "createdAt", "dir": "desc"}
  ],
  "filters": {
    "status": "PAID"
  }
}
```

can be reasonable if the parser validates schema and allowlists.

However, never deserialize an object map and loop:

```java
for (String field : filters.keySet()) {
    predicates.add(cb.equal(
        root.get(field),
        filters.get(field)
    ));
}
```

Field names must go through **validation + mapping** before query construction.

## 67. Computed or JSONB fields need separate review

If an entity stores JSONB metadata and the API allows filtering:

```text
metadata.someUserSelectedKey
```

dynamic paths can complicate query complexity and policy enforcement.

You can define known public keys:

```text
deliveryCity
salesChannel
```

and map them to server-generated expressions with named parameters. Do not let clients supply arbitrary JSON paths or SQL function names, unless a sandboxed DSL with dedicated protections has been designed and tested.

## 68. Do not use reflection to expose all fields

An anti-pattern:

```java
for (Field field : PurchaseOrder.class.getDeclaredFields()) {
    allowed.add(field.getName());
}
```

When a developer adds `fraudScore` or `internalReviewReason` to the entity, the API accidentally publishes a new capability.

An allowlist should be **intentionally reviewed**, not auto-expanded whenever the entity schema changes.

Documentation can be generated from the allowlist, rather than generating the allowlist from the whole model without security classification.

## 69. Fail closed when adding new fields

When an entity adds a property:

```java
private String internalInvestigationNote;
```

that field is **not automatically filterable/sortable** because it is absent from the enum/mapping.

That is a good “fail closed” property. To expose it, the developer must:

1. Assess sensitivity.
2. Pick a public name.
3. Define roles/tenants.
4. Evaluate query cost/indexes.
5. Add parser/mapping.
6. Write tests and API docs.

## 70. Version API sort fields

If public field `total` used to map to `totalAmount` and later changes to `totalAfterDiscount`, even though the request name stays the same, **the sort semantics changed**.

Consider:

- API versioning.
- Backward compatibility.
- Old clients using old keys.
- Deprecation strategy.
- Whether pagination cursors remain valid.
- Field usage metrics.

An allowlist is both a security boundary and a public API contract.

---

## 71. Pagination and resource limits

Even when field/direction are valid:

```http
GET /api/orders?sort=-createdAt&page=99999999&size=10000
```

can make the query use a huge OFFSET.

Require:

- Min/max size.
- Max page/offset.
- Max total sort terms.
- Max filter count.
- Statement/transaction timeout.
- Rate limits.
- Query-specific indexes.
- Keyset/cursor pagination for deep browsing.

An allowlist alone does not protect the system from expensive queries.

## 72. Keyset pagination

With sort:

```sql
ORDER BY created_at DESC, id DESC
```

the next page can use a cursor from the last row:

```sql
WHERE tenant_id = :trustedTenant
  AND (
      created_at < :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND id < :lastId
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT :size;
```

This is illustrative SQL for keyset pagination. If the public API allows mixed ASC/DESC across multiple fields, the cursor predicate must be built accurately for each direction, NULL semantics, and tie-breaker.

Cursors must be validated and can be signed/HMAC-protected if you want to prevent clients from altering internal state; **cursors do not replace authorization and tenant filtering**.

## 73. Cursors must bind to the filter/sort contract

If page 1 uses:

```text
status=PAID
sort=-createdAt,id
```

and page 2 receives the old cursor on a request with:

```text
status=NEW
sort=total
```

then the cursor boundary is no longer interpreted accurately.

You can bind into the cursor:

- API version.
- Canonical filter fingerprint.
- Sort field/direction list.
- Last ordered values.
- Tenant scope.
- Expiry.

The server must verify the cursor matches the current request; never trust a cursor's self-declared tenant or role.

## 74. Do not fetch-join to-many arbitrarily when paginating

A `JOIN FETCH o.lines` query with pagination can create duplicate root rows or in-memory pagination depending on the provider. With dynamic `ORDER BY`, the problem gets even trickier.

A pragmatic pattern:

1. Query filtered/sorted/paginated IDs.
2. Load the entities/DTOs needed for display by that ID list.
3. Restore the exact order in the response layer when needed.

Tenant/authorization must be enforced in both steps. Consider transaction snapshots if strong consistency between the two reads is required.

## 75. Count queries can become bottlenecks

`select count(...)` on queries with many joins/filters can cost more than the data query.

Some APIs only need:

- `hasNext`.
- One page of data + 1 row.
- Approximate count.
- Asynchronous analytics endpoint.

Returning an exact total count is not mandatory if security, latency, or product requirements do not demand it. But if `totalElements` is exposed, it must match the scope and consistency contract.

## 76. Query timeouts are a last line of defense

You can configure a provider-appropriate query timeout hint/DB statement timeout:

```java
typedQuery.setHint(
    "jakarta.persistence.query.timeout",
    2000
);
```

Idea: limit execution time (value is usually in milliseconds per JPA hint semantics; actual behavior depends on provider/DB).

Timeouts do not replace:

- Allowlists.
- Indexes.
- Rate limits.
- Max predicates/IN-lists.
- Resource pools.
- Proper cancellation/rollback handling.

A timed-out query can affect transaction state; handle the error as an appropriate persistence operation failure.

---

## 77. Error contract: 400, 403, 422

A reference policy:

| Scenario | Possible response |
|---|---|
| Unknown filter field | 400 Bad Request |
| Unknown sort field | 400 Bad Request |
| Direction other than asc/desc | 400 Bad Request |
| Invalid Instant/BigDecimal format | 400 Bad Request |
| Too many filters/sort terms | 400 Bad Request or 422 per API |
| Field exists but role is not allowed | 403 Forbidden or generic 400 to avoid field enumeration |
| Page size exceeds limit | 400 or clamp if API documents it |
| Resource outside tenant | Return per authorization/not-found policy |

Never expose stack traces, JPQL strings, or database column details in client errors.

## 78. Error responses must not leak internal schema

Example:

```json
{
  "type": "https://example.invalid/problems/invalid-query",
  "title": "Invalid query parameter",
  "status": 400,
  "detail": "Unsupported sort field",
  "parameter": "sort"
}
```

Avoid:

```text
Unknown property PurchaseOrder.internalFraudScore
Did you mean paymentRiskScore?
```

because it can leak internal schemas/fields. API docs can list **the authorized public fields**.

## 79. Fail closed does not mean automatically returning 500

A client field not in the allowlist is a **predictable validation error**, not an internal server error.

Translate it into 400/appropriate response at the boundary. Logging can record a bounded/escaped field name for debugging, while avoiding echoing raw attacker-controlled strings into logs unnormalized.

If a constant mapping in code breaks after a refactor, that is a **server programming/configuration error** requiring internal diagnostics and integration tests.

## 80. Safe logging

Log:

```json
{
  "endpoint": "SearchOrders",
  "tenantScope": "acme",
  "filterFields": ["status", "createdAt"],
  "sortFields": ["createdAt", "id"],
  "pageSize": 25,
  "durationMs": 18,
  "resultCount": 25
}
```

Do not log full query params if they contain email/phone/PII or control characters. Use bounded lengths and structured fields to avoid log injection.

Metrics can track unknown-field rejection rates, slow queries, and expensive filters to refine allowlist/index policies.

---

## 81. Test 1: allowed sort

Request:

```http
GET /api/orders?sort=-createdAt,id
```

Expected:

- Parser produces `CREATED_AT DESC, ID ASC`.
- Criteria expression uses known JPA properties.
- No raw expression from the request.
- Orders with the same `createdAt` are tie-broken by ID.
- Response remains tenant-scoped.

## 82. Test 2: unknown sort field

```http
GET /api/orders?sort=internalFraudFlag
```

Expect 400/forbidden per policy; do not query the internal field and do not build `ORDER BY` from the raw string.

Even if the real entity has a field with that name, the test must reject it because it is **outside the allowlist**.

## 83. Test 3: structural characters in sort

Example:

```http
GET /api/orders?sort=createdAt%20desc
```

If the API grammar only supports `-createdAt` or `createdAt`, input `createdAt desc` must be rejected. Do not “clean up” the string and concatenate the rest.

Also test:

- Consecutive commas.
- Blank terms.
- Duplicate fields.
- Unknown directions.
- Too many terms.
- Overly long strings.
- Dot path traversal.

## 84. Test 4: filtering unknown fields

```http
GET /api/orders?paymentRiskScoreMin=80
```

Expect rejection or non-acceptance of this capability; do not run the query and do not return counts for sensitive fields.

If an admin role is allowed to use it, test the **admin endpoint + authority + tenant scope** separately, not just a hidden frontend control.

## 85. Test 5: tenant predicate cannot be overridden

A tenant A user sends:

```http
GET /api/orders?tenantId=B&status=PAID
```

Expect rejection because `tenantId` is not in the public filter set; the query must never use tenant B from the client.

Use an A/B seeded DB to verify zero records from B appear in data, counts, or exports.

## 86. Test 6: OR grouping

Requirement:

```text
tenant=A AND (status=NEW OR status=PAID)
```

Test with tenant B dataset having statuses NEW and PAID.

Expect zero data from B. If the Criteria AST accidentally generates:

```text
(tenant=A AND status=NEW) OR status=PAID
```

the test must catch the leak.

## 87. Test 7: LIKE literal wildcards

Keyword:

```text
50%_sale
```

If the API promises literal contains, results match only strings actually containing the percent and underscore characters, not treating them as wildcards.

Also test backslash, Unicode, empty strings, and max length; verify actual SQL dialect/escape behavior.

## 88. Test 8: range/timezone

Requests:

```http
?createdFrom=2026-01-01T00:00:00Z&createdBefore=2026-02-01T00:00:00Z
```

Verify:

- Inclusive lower, exclusive upper.
- Accurate boundaries at DB precision.
- Missing timezone rejected if contract requires `Instant`.
- `from >= before` rejected.
- Overly large ranges rejected if policy exists.

## 89. Test 9: duplicate query parameters

```http
GET /api/orders?status=NEW&status=PAID
```

If the API only allows a single `status`, reject instead of letting the framework arbitrarily pick first/last. If multi-value is allowed, define explicit semantics and a dedicated parser with max count.

## 90. Test 10: SQL injection as a value

Filter value input containing SQL/JPQL special characters, e.g., apostrophes or backslashes.

Expected:

- Query is still built from Criteria constants.
- Value is bound/literal-safe per the API.
- `WHERE` structure is unchanged.
- No out-of-tenant data leaks.
- No parser error from concatenated input.

No complex attack payload is needed; the test just proves **data stays data**.

## 91. Test 11: undeclared nested path

```http
GET /api/orders?sort=customer.account.owner.name
```

Expect rejection; do not create association traversal automatically. If `customerName` is allowlisted, the server uses the corresponding fixed mapping.

## 92. Test 12: join cardinality and pagination

With a to-many relation:

- Order#1 has 3 matching Lines.
- Order#2 has 1 matching Line.

Filtering “has Line in category X” must return **2 Orders**, not 4 duplicate rows. Counts and paging must follow Order identity, not raw join row counts.

Use `EXISTS` or an appropriate distinct strategy, tested on the target DB.

## 93. Test 13: sort stability

Seed multiple Orders with the same `createdAt`, request `sort=-createdAt`.

Expect an ID tie-breaker to be added. Repeating the query against the same snapshot yields stable results. If concurrent inserts/deletes happen, evaluate keyset/snapshot semantics separately.

## 94. Test 14: resource limits

Test:

- `size=1000000`.
- `page=99999999`.
- 50 sort terms.
- Very long IN-list.
- Keyword of thousands of characters.
- AST depth beyond limit.
- Many OR branches.

Expect the server to reject before querying the DB or apply a safe policy; never let a request consume unbounded resources.

## 95. Test 15: field capabilities by role

CUSTOMER requests sorting by `customerName` or a risk field; SUPPORT requests the same field within the allowed tenant scope.

Expected:

- Role restrictions are enforced on the backend/service.
- Data and counts do not leak beyond permissions.
- No other endpoint such as export bypasses the policy.
- No reliance on the frontend hiding options.

## 96. Test 16: Spring Data direct Sort bypass

Call repository integration with `safeSort(...)` and the same endpoint where raw property injection was attempted earlier.

Expect production code paths **not to accept `Sort` directly from the HTTP binder**, and helpers to pass only constant-mapped properties into `Sort.Order`.

Do not only unit-test `OrderSortField.fromPublicName()`; test end-to-end request → service → SQL on a real DB.

---

## 97. Common mistakes table

| Symptom | Cause | Fix |
|---|---|---|
| Sort injection | Concatenating raw sort string into JPQL/SQL | Enum allowlist + Criteria expression |
| `setParameter("field", ...)` does not sort | Parameters are not identifiers | Map fixed paths |
| Users filter sensitive fields | Exposing all entity fields | Field-level capability allowlist |
| Adding an entity field exposes it in API | Reflection auto-generates allowlist | Fixed, explicitly reviewed list |
| Out-of-allowlist field silently ignored | Fallback/silent ignore | 400 fail closed |
| Query picks wrong column | Public/API name clashes with unstable SQL field | Map public → JPA path |
| Filter value with apostrophe breaks JPQL | Concatenating value into query | Parameter binding |
| LIKE search for `%` returns all records | Wildcards not escaped | Escape LIKE + size limit |
| `customerName` sort causes slow queries | Lower/function/join lacks index | Review plan/index/capability |
| Unknown nested path causes big join | `root.get(userPath)` | Fixed join handlers |
| Count returns total across other tenants | Omitting tenant in count query | Shared mandatory predicates |
| `OR` escapes tenant guard | Wrong grouping | `AND(tenant, userExpression)` |
| Soft-deleted rows appear | `deletedAt` predicate missing | Server-enforced visibility |
| Multi-sort unstable | No unique tie-breaker | Add ID tie-break |
| Pagination duplicates/skips rows | Equal sort values/concurrent changes | Stable order, cursor/snapshot |
| Query results have duplicates | To-many join | `EXISTS`/distinct/count design |
| Too many query filters | No cost budget | Max conditions/depth/IN/size |
| `JpaSort.unsafe(raw)` creates risk | Raw expression from client | Server constants only |
| Unknown status enum causes 500 | Unhandled parse | Validation 400 |
| Invalid date range | No `from`/`before` check | Typed range validation |
| Overly powerful free-form JSON query | Unbounded public raw WHERE/AST | Restricted typed DSL |
| 403 field policy only in UI | Backend lacks role check | Authorization in service |
| RLS active yet filter still expensive | RLS only protects rows | Allowlist + query limits |
| Exact count leaks information | Field/aggregate inference | Scope counts and roles |
| Dynamic identifier regex still leaks fields | Regex only checks shape | Semantic allowlist |
| Query code hard to refactor | String field names scattered | Central mapping/static metamodel |
| Export bypasses tenant | Entry points do not share policy | Test/search/export scopes |
| L2/cache returns wrong data | Cache keys lack tenant/filter | Cache namespace + invalidation |
| Cursor reused with different sort | Cursor not bound to query contract | Cursor fingerprint validation |
| Null ordering differs by DB | No null policy | Explicit mapping/dialect test |
| Query timeout throws exception | Heavy query/unhandled timeout | Limits/index/rollback policy |

---

## 98. Exercise 1: why doesn't binding sort work?

A developer tries:

```jpql
select o from PurchaseOrder o order by :field
```

and binds `field="createdAt"`.

**Answer:** A parameter is a value, not interpreted as a JPA attribute path. Choose an expression from an allowlist and use a fixed Criteria/JPA structure.

## 99. Exercise 2: is a field-name regex enough?

An API accepts any field matching `[A-Za-z_]+`.

**Answer:** No. `paymentRiskScore` completely matches the regex yet may be sensitive data. Use a capability/role-based allowlist.

## 100. Exercise 3: tenant OR precedence

Query:

```sql
WHERE tenant_id = :tenant AND status = 'NEW'
   OR status = 'PAID'
```

**Answer:** Can return PAID rows from other tenants. Use `tenant_id = :tenant AND (status=NEW OR status=PAID)` and test cross-tenant.

## 101. Exercise 4: sorting by an internal status

`riskScore` is absent from the Order DTO, but clients can sort by it.

**Answer:** Relative ordering can leak information. Never allow sorting/filtering on sensitive fields just because the response omits them.

## 102. Exercise 5: LIKE special characters

A user searches for literal `50%_sale`, but the server uses `LIKE '%50%_sale%'`.

**Answer:** `%` and `_` are wildcards. Escape literal LIKE characters and bind the pattern; verify dialect/escape.

## 103. Exercise 6: unknown sort silently ignored

Request `sort=cretaedAt` has a typo; the server quietly uses `id` without reporting an error.

**Answer:** It may not cause injection, yet makes the contract ambiguous and pagination unexpected. Return a validation error per API policy.

## 104. Exercise 7: raw JpaSort.unsafe

A controller calls `JpaSort.unsafe(request.getSort())`.

**Answer:** Unsuitable for untrusted input. Unsafe expressions must only be built from reviewed server constants, never client strings.

## 105. Exercise 8: count query missing tenant

The data query has `tenantId`; the count query does not.

**Answer:** Counts leak information and pagination metadata is wrong. Count queries must rebuild the same mandatory security predicates on a new root.

## 106. Exercise 9: to-many join

Order#1 has 3 matching Lines, Order#2 has 1. The join query returns 4 rows.

**Answer:** The query must count/paginate by Orders, not join rows. Use `EXISTS` or an appropriate distinct/count strategy.

## 107. Exercise 10: deep pagination

Request `page=10000000&size=100` even though sort/filters are allowlisted.

**Answer:** Still carries high query cost risk. Limit offset/page and consider keyset pagination.

## 108. Exercise 11: adding a new entity field

A developer adds `internalComment` to the entity. Its name automatically appears in filter options due to reflection.

**Answer:** That risks exposing unintended capabilities. Allowlists must be actively reviewed and updated.

## 109. Exercise 12: cursor from an old sort

A client uses a cursor from `sort=-createdAt` for `sort=total`.

**Answer:** Must not be treated as the same continuation. Cursors must bind to query/sort fingerprints and scope, or return invalid cursor.

---

## 110. Implementation checklist

**API design:**

- Is there a clear list of public filter names?
- Does each field have its own operators/types/limits?
- Is the sort field list independent of the filter field list?
- Are public names decoupled from JPA/SQL properties?
- Is direction/multi-sort grammar defined?
- Are unknown/unauthorized fields rejected?
- Are role-level field capabilities and tenant ownership enforced?

**Query protection:**

- Are values properly bound/typed?
- Do all fields/paths/expressions come from server-defined constants?
- Is raw request text never concatenated into JPQL/SQL/ORDER BY?
- Are mandatory tenant/soft-delete predicates ANDed outside user expressions?
- Do data/count/export queries share the same security scope?
- Are nested joins/collection filters reviewed for cardinality?
- Are LIKE wildcards escaped per contract?
- Are NULL, enum, date/time, and Decimal parsed properly?

**Stability and performance:**

- Is there a unique tie-breaker?
- Are there max sort terms/filter count/IN-list/size/page limits?
- Is AST depth limited if nested AND/OR is supported?
- Do indexes support allowlisted fields?
- Have count queries and fetch-join pagination been reviewed?
- Are query timeouts/rate limits/slow-query telemetry in place?
- Are cursors bound to filter/sort/tenant fingerprints?

**Testing:**

- Are unknown fields, sensitive fields, and nested paths rejected?
- Does the same input produce stable sorting?
- Do cross-tenant data/count/export queries never leak?
- Is OR grouping accurate?
- Are wildcards/Unicode/NULL/ranges tested?
- Are concurrent inserts and deep pages tested?
- Do to-many join queries avoid duplicate rows?
- Are role changes/permission revocations enforced?
- Do Spring Sort/JpaSort.unsafe paths not bypass validation?
- Do tests run against a real database/dialect?

## 111. Decision flowchart

```mermaid
flowchart TD
    A[HTTP filter/sort request] --> B[Parse restricted grammar]
    B --> C{Names in allowlist?}
    C -->|No| X[400 / reject]
    C -->|Yes| D{Field capability allowed for role?}
    D -->|No| Y[403 or policy error]
    D -->|Yes| E[Parse typed values and operators]
    E --> F{Ranges/limits valid?}
    F -->|No| X
    F -->|Yes| G[Resolve field enum to fixed JPA expressions]
    G --> H[AND mandatory tenant/visibility predicates]
    H --> I[Build safe ORDER BY + unique tie-break]
    I --> J[Apply bounded pagination]
    J --> K[Execute query]
    K --> L[Map authorized DTO]
    L --> M[Return result]
```

Note: real-world security also depends on authentication/authorization systems, database roles, soft-delete policies, encryption, and data controls at other entrypoints. The allowlist is **one important layer**, not the entire security model.

## 112. Summary

In ORM/JPA, a search API can be flexible without giving clients arbitrary control over query structure.

Core distinction:

```java
// Right: bind value
cb.equal(root.get("status"), validatedStatus);

// Wrong: pass client field directly into path
root.get(untrustedField);

// Right: pick field from server enum/mapping
sortPath(root, validatedSortField);
```

Principles to remember:

1. **Parameter binding protects values; it does not bind identifiers or ORDER BY expressions.**
2. **Allowlist fields instead of using denylists or syntactic regexes**; a syntactically valid field is not necessarily authorized to query.
3. **Separate filter allowlists and sort allowlists**, along with operators, types, and roles.
4. **Map public names to fixed JPA paths/Criteria expressions**; never pass raw request input to `root.get()`, JPQL concatenation, or `JpaSort.unsafe`.
5. **Tenant/authorization/soft-delete predicates must be server-controlled**, properly ANDed with user filters, and applied across data/count/export.
6. **Do not expose sensitive fields via filtering, sorting, or counts** even if the response DTO hides the field.
7. **Nested paths and joins must be pre-defined capabilities**, with permission, cardinality, and query plan controls.
8. **LIKE escaping differs from query parameter binding**; both are needed when an API searches literal substrings.
9. **Typed parsing for enums, Instant, Decimal, null, and ranges** prevents ambiguous queries and mapping bugs.
10. **Stable sorting requires a unique tie-breaker**; deep pagination also requires max offset or keyset.
11. **Limit complexity**: filter count, sort count, size, IN-list, AST depth, query timeouts, and rate limits.
12. **Spring Data Sort/Pageable/Specification do not enforce security allowlists automatically**; those objects must be built from validated capabilities.
13. **Adding an entity field must not automatically open a new capability**; allowlists require deliberate review.
14. **Integration tests must verify both security and semantics**, especially cross-tenant access, OR grouping, LIKE, counts, and pagination.

Good design does not require sacrificing user flexibility. It moves the authority to decide **which fields, which comparisons, which sort orders, and which data scopes are allowed** onto the server. When every query structure originates from trusted allowlists and policies, JPA can provide dynamic filtering and sorting without turning the API into a door for clients to control JPQL/SQL or access unauthorized data.
