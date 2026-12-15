# Safe Specifications

## Learning objectives

After this lesson, you will be able to:

- Understand **Specification** in the Spring Data JPA ecosystem: describing query conditions as structured components instead of concatenating HQL/JPQL/SQL strings from input.
- Explain the exact boundary between **field**, **operator**, **value**, **combining logic**, and **authorization conditions** when designing dynamic filters.
- Use `Specification<T>`, the JPA Criteria API, and `JpaSpecificationExecutor` to build queries from **server-controlled** choices.
- Design field/operator allowlists, validate data types, limit condition counts, sorting, pagination, and handle `LIKE`, `IN`, `NULL`, and ranges.
- Recognize why using ORM/Specification **does not automatically prevent** all injection, authorization flaws, or overly expensive queries.
- Write tests verifying that filters reject arbitrary syntax, tenant policies always remain active, and externally sourced data is never elevated into commands.

This lesson belongs to the **ORM and HQL** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. Its direct scope is preventing injection in ORM/HQL/JPQL/SQL queries; examples primarily use **Java, Spring Data JPA, and the Jakarta Persistence Criteria API**. Principles regarding untrusted data also relate to NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, though each interpreter requires its own defenses.

## 1. What is a Specification and why is it needed?

A **Specification** is a way to encapsulate a query condition into a reusable component that can be combined with `AND`/`OR` logic and passed into JPA's query execution mechanism.

In Spring Data JPA, the interface typically has the conceptual shape:

~~~java
@FunctionalInterface
public interface Specification<T> {
    Predicate toPredicate(
        Root<T> root,
        CriteriaQuery<?> query,
        CriteriaBuilder criteriaBuilder
    );
}
~~~

This snippet shows the **core shape** for explanation; helper signatures/APIs may vary across Spring Data versions. With a `Specification<OrderEntity>`, the application expresses conditions via Criteria API nodes such as `cb.equal(...)` and `cb.greaterThanOrEqualTo(...)` instead of building a string:

~~~java
// UNSAFE if email is supplied by the client.
String hql =
    "from OrderEntity o where o.customerEmail = '" + email + "'";
~~~

A simple Specification:

~~~java
static Specification<OrderEntity> emailEquals(String email) {
    return (root, query, cb) ->
        cb.equal(root.get("customerEmail"), email);
}
~~~

In the second approach, the application **expresses the comparison structure** using the JPA API. The `email` value is not concatenated directly into HQL code.

A word of caution: Specification is not a certificate that "everything is safe." Inside a Specification, a developer can still select sensitive fields by mistake, permit unintended operators, omit tenant scoping, or use raw query paths elsewhere. Actual safety depends on **who controls the structure, how the JPA provider translates the query, and the enforced authorization policy**.

## 2. Trust boundaries in a dynamic ORM filter

Suppose a user searches for orders by status, value, and creation date. The client sends:

~~~json
{
  "status": "PAID",
  "minTotalCents": 100000,
  "createdBefore": "2026-11-01T00:00:00Z",
  "sort": "newest",
  "pageSize": 20
}
~~~

Separate the responsibilities:

| Component | Source or role | Protection measure |
| --- | --- | --- |
| `status` | Client-selected enum value | Validate enum, pass value as data |
| `minTotalCents` | Numeric condition value | Check type, range, precision |
| `createdBefore` | Temporal value | Parse explicit format, timezone, range |
| `sort` | `ORDER BY` structure selection | Allowlist sort keys → server-defined property |
| `pageSize` | Result budget | Cap max server-side, never trust UI limits |
| `tenantId` | Scope the user may view | Derived from authenticated/authorized context |
| `field/operator` (if client submits custom filters) | Can control query structure | Allowlist field/operator pairs, reject raw syntax |

~~~mermaid
flowchart TD
    C["Client: JSON, query, form"] --> V["Parse + validate contract"]
    V --> M["Map choices to server-managed fields/operators"]
    M --> S["Spring Data Specification + Criteria API"]
    A["Authentication / authorization"] --> T["Scope Specification by tenant / object"]
    T --> Q["Combine with AND onto business filters"]
    S --> Q
    Q --> R["JpaSpecificationExecutor + Sort/Pageable"]
    R --> D["JPA provider → SQL / database"]
~~~

The critical boundary is that **client data never becomes HQL/SQL source**, and **client-chosen filters can never disable authorization conditions**.

## 3. ORM/HQL injection can still happen

HQL (Hibernate Query Language) and JPQL (Jakarta Persistence Query Language) are both **query languages**. ORMs translate them into SQL, yet if the application concatenates untrusted input into HQL/JPQL source, the data can still be interpreted as syntax by the parser.

### Dangerous string-concatenated HQL example

~~~java
// UNSAFE: email could be interpreted as HQL syntax.
String hql = "select o from OrderEntity o " +
             "where o.customerEmail = '" + email + "'";

List<OrderEntity> orders = entityManager
    .createQuery(hql, OrderEntity.class)
    .getResultList();
~~~

Data containing quotes or unusual HQL expressions can alter the condition's meaning. Passing a string to `createQuery` does not fix that string automatically.

### Same functionality using a named parameter

~~~java
List<OrderEntity> orders = entityManager
    .createQuery(
        "select o from OrderEntity o " +
        "where o.customerEmail = :email",
        OrderEntity.class
    )
    .setParameter("email", email)
    .getResultList();
~~~

The query structure is defined in code; `email` is a **bound value**.

For native SQL, the same rule applies: use the provider/driver binding APIs. Distinguish **JPQL/HQL named parameters** from native SQL parameterization mechanisms, as placeholder syntax support can differ across providers and drivers.

## 4. Design a narrow search contract before writing a Specification

Instead of letting the client send a raw Criteria tree or a `where` clause, first define a **business DTO**:

~~~java
// Java record, illustrated with Java supporting records.
public record OrderSearchRequest(
    String status,
    Long minTotalCents,
    String createdBefore,
    String sort,
    Integer pageSize
) {}
~~~

In this example:

- `status`: only `NEW`, `PAID`, `CANCELLED` allowed; may be omitted to skip filtering by status.
- `minTotalCents`: non-negative integer up to a business threshold; optional.
- `createdBefore`: strict UTC ISO-8601 timestamp string; optional.
- `sort`: `newest`, `oldest`, or `total_high`, never accepting arbitrary property names.
- `pageSize`: integer in range 1–100, capped server-side.

Valid JSON example:

~~~json
{
  "status": "PAID",
  "minTotalCents": 100000,
  "createdBefore": "2026-11-01T00:00:00Z",
  "sort": "newest",
  "pageSize": 20
}
~~~

Examples to reject:

~~~json
{
  "status": { "$ne": "CANCELLED" },
  "minTotalCents": "0 OR 1=1",
  "createdBefore": "not-a-date",
  "sort": "customer.secretField",
  "pageSize": 1000000
}
~~~

Syntactically valid JSON does not mean a valid contract. Enforce the contract via **server-side** validation (Bean Validation, schemas, or equivalent logic), alongside request byte-size limits at the gateway/parser.

The advantage of a narrow DTO is that the application avoids building a general-purpose query language merely to serve a few concrete filters.

## 5. Basic Specifications: server-built query structure

Suppose `OrderEntity` has these properties:

~~~java
// Entity sketch; table-mapping annotations omitted.
class OrderEntity {
    Long id;
    Long tenantId;
    OrderStatus status;
    Long totalCents;
    Instant createdAt;
    String customerEmail;
}

enum OrderStatus {
    NEW, PAID, CANCELLED
}
~~~

Use small Specification helpers with fixed fields and operators:

~~~java
import java.time.Instant;
import org.springframework.data.jpa.domain.Specification;

public final class OrderSpecifications {
    private OrderSpecifications() {}

    public static Specification<OrderEntity> inTenant(Long tenantId) {
        return (root, query, cb) ->
            cb.equal(root.get("tenantId"), tenantId);
    }

    public static Specification<OrderEntity> hasStatus(OrderStatus status) {
        return (root, query, cb) ->
            cb.equal(root.get("status"), status);
    }

    public static Specification<OrderEntity> minTotalCents(Long minCents) {
        return (root, query, cb) ->
            cb.greaterThanOrEqualTo(
                root.<Long>get("totalCents"), minCents
            );
    }

    public static Specification<OrderEntity> createdBefore(Instant limit) {
        return (root, query, cb) ->
            cb.lessThan(root.<Instant>get("createdAt"), limit);
    }
}
~~~

Notable points:

1. `root.get("status")`, `root.get("totalCents")`, and `root.get("createdAt")` are property names **chosen by the developer**.
2. `cb.equal`, `cb.greaterThanOrEqualTo`, and `cb.lessThan` are **server-defined operators**.
3. `status`, `minCents`, and `limit` are validated values.
4. `tenantId` must come from a server-verified authorization source; never take it from a client-editable request field.

The Criteria API is a way to **express structured queries**, avoiding manual HQL string concatenation. JPA providers typically represent values using bind parameters when generating SQL, though exact literal/binding details can vary by provider and configuration. **Inspect the actual generated SQL and bound values** if you need to prove a specific query path meets security requirements; do not rely solely on the API name.

### Should you use the JPA static metamodel?

If the project generates a metamodel, use properties like `OrderEntity_.status` instead of the string `"status"` where supported:

~~~java
return (root, query, cb) ->
    cb.equal(root.get(OrderEntity_.status), status);
~~~

The metamodel reduces property-name typos and helps refactoring, yet **does not replace** authorization checks or restricting which fields may be filtered.

## 6. Combining Specifications and preserving tenant policy

A Specification-enabled repository is typically declared as:

~~~java
public interface OrderRepository
    extends JpaRepository<OrderEntity, Long>,
            JpaSpecificationExecutor<OrderEntity> {
}
~~~

In the service layer, create the mandatory scope from the verified identity, then combine business conditions with `AND`:

~~~java
Specification<OrderEntity> spec =
    OrderSpecifications.inTenant(authenticatedTenantId);

if (parsedStatus != null) {
    spec = spec.and(OrderSpecifications.hasStatus(parsedStatus));
}

if (minTotalCents != null) {
    spec = spec.and(OrderSpecifications.minTotalCents(minTotalCents));
}

if (parsedBefore != null) {
    spec = spec.and(OrderSpecifications.createdBefore(parsedBefore));
}

Page<OrderEntity> page =
    orderRepository.findAll(spec, pageable);
~~~

Crucially, the tenant scope **is always applied**, even when the user supplies no filters. In multi-role products, policies may be richer (tenant, owner, ACLs, team sharing, order type); design scoping to match business rules.

### OR mistakes that weaken authorization conditions

Suppose the goal is finding orders with status `PAID` or `NEW` **within the current tenant**.

Logically sound composition:

~~~java
Specification<OrderEntity> statusEither =
    OrderSpecifications.hasStatus(OrderStatus.PAID)
        .or(OrderSpecifications.hasStatus(OrderStatus.NEW));

Specification<OrderEntity> scoped =
    OrderSpecifications.inTenant(authenticatedTenantId)
        .and(statusEither);
~~~

Logically equivalent query:

~~~sql
WHERE tenant_id = :tenantId
  AND (status = :paid OR status = :new)
~~~

An incorrect structure:

~~~sql
WHERE tenant_id = :tenantId AND status = :paid
   OR status = :new
~~~

Due to SQL operator precedence, the `OR status = :new` branch can select records **outside the tenant**. Specifications do not prevent developers from combining authorization conditions in the wrong order; cross-tenant tests are mandatory.

**Never let client-supplied filters decide whether the authorization scope is added.** Even if a filter is saved in the database, reused in a background job, or suggested by an AI model, the authorization scope must be established at execution time.

## 7. Data validation before building Specifications

Correct formatting is neither proof of authorization nor proof of query safety. Validation defines **which values are valid for the feature**, while Specifications ensure query intent is expressed through controlled structure.

~~~java
private static OrderStatus parseStatus(String raw) {
    if (raw == null) return null;

    // Never turn an unfamiliar string into another property/operator.
    return switch (raw) {
        case "NEW" -> OrderStatus.NEW;
        case "PAID" -> OrderStatus.PAID;
        case "CANCELLED" -> OrderStatus.CANCELLED;
        default -> throw new IllegalArgumentException("Invalid status");
    };
}

private static Long parseMinCents(Long value) {
    if (value == null) return null;
    if (value < 0 || value > 1_000_000_000_000L) {
        throw new IllegalArgumentException("Invalid amount");
    }
    return value;
}

private static Instant parseCreatedBefore(String raw) {
    if (raw == null) return null;
    try {
        return Instant.parse(raw);
    } catch (DateTimeParseException ex) {
        throw new IllegalArgumentException("Invalid timestamp");
    }
}
~~~

In a real API, return appropriate request-error responses so conversion errors do not turn into `500`s. Timestamp format restrictions can be stricter (e.g., mandatory UTC) per contract; `Instant.parse` accepts formats supported by the Java API rather than deciding business rules on its own.

**Do not blindly convert all inputs via `toString()`.** Objects or arrays where scalars are expected can carry surprising values when coerced.

## 8. Sorting and pagination: also dynamic structure

A frequent flaw in ORM APIs is letting the client pick arbitrary sort properties:

~~~java
// Prone to policy violations if clients can pick any property.
Sort sort = Sort.by(request.sort());
~~~

Depending on the framework and API, `Sort.by` typically resolves property paths via ORM mechanisms rather than necessarily causing direct SQL injection. However, letting clients choose arbitrary properties creates risks of **querying sensitive fields, traversing associations, runtime errors, or expensive queries**. And if escape hatches like raw/unsafe sort expressions are used, controlled syntax becomes even more critical.

### Mapping selection keys to server-approved properties

~~~java
private static Sort parseSort(String key) {
    if (key == null) {
        throw new IllegalArgumentException("Missing sort");
    }
    return switch (key) {
        case "newest" ->
            Sort.by(Sort.Order.desc("createdAt"), Sort.Order.asc("id"));
        case "oldest" ->
            Sort.by(Sort.Order.asc("createdAt"), Sort.Order.asc("id"));
        case "total_high" ->
            Sort.by(Sort.Order.desc("totalCents"), Sort.Order.asc("id"));
        default ->
            throw new IllegalArgumentException("Invalid sort");
    };
}

private static Pageable parsePageable(OrderSearchRequest req) {
    Integer size = req.pageSize();
    if (size == null || size < 1 || size > 100) {
        throw new IllegalArgumentException("Invalid pageSize");
    }
    return PageRequest.of(0, size, parseSort(req.sort()));
}
~~~

Keys `newest`/`oldest`/`total_high` belong to the public API contract; properties like `createdAt` stay in server code. Adding secondary key `id` gives stable ordering when multiple rows share the same timestamp or total.

Do not assume pagination is free: count queries, large offsets, or sorting across complex associations can be costly. Bound page indices, max results, timeouts, and consider cursor pagination for large data volumes.

### Watch out for raw/unsafe sort

Some ORMs or query APIs allow passing raw sort expressions (such as `JpaSort.unsafe` in versions that support it). Only use these paths with **source-controlled expressions**, never forwarding raw client strings.

## 9. Advanced filters: avoid an arbitrary query AST

Some applications want clients to send structures like:

~~~json
{
  "filters": [
    { "field": "status", "operator": "eq", "value": "PAID" },
    { "field": "totalCents", "operator": "gte", "value": 100000 }
  ]
}
~~~

Structured JSON does not automatically make values trustworthy. Build a **field/operator/value allowlist matrix**:

| Public field | JPA property | Type | Permitted operators |
| --- | --- | --- | --- |
| `status` | `status` | Enum `OrderStatus` | `eq`, `in` |
| `totalCents` | `totalCents` | Non-negative Long | `gte`, `lte` |
| `createdAt` | `createdAt` | Instant | `before`, `after` |
| `customerEmail` | `customerEmail` | String | `eq`, `contains` |
| `tenantId` | Not freely selectable | Derived from authentication | **No client operators** |
| `internalNote` | Not public | N/A | **No operators** |

Then map **(field, operator) pairs** to concrete Specifications rather than passing raw field/operator strings into `root.get(rawField)` or raw queries.

Pseudocode example:

~~~java
return switch (term.field() + ":" + term.operator()) {
    case "status:eq" ->
        OrderSpecifications.hasStatus(parseStatusValue(term.value()));
    case "totalCents:gte" ->
        OrderSpecifications.minTotalCents(parseLongValue(term.value()));
    case "createdAt:before" ->
        OrderSpecifications.createdBefore(parseInstantValue(term.value()));
    default ->
        throw new InvalidFilterException("Unsupported field/operator");
};
~~~

`parseStatusValue`, `parseLongValue`, and `parseInstantValue` are JSON-validation helpers that must distinguish scalars/arrays/objects and bound types, lengths, and domains. This is **contract pseudocode**, not a complete runnable endpoint without defining those helpers and exceptions.

**Do not build an arbitrary query language** if the product only needs three or four filters. Each new operator expands the query surface, testing burden, and risk of misconfigured permissions.

## 10. Common operators in Specifications

### 10.1. Equality: `eq`

~~~java
static Specification<OrderEntity> hasStatus(OrderStatus status) {
    return (root, query, cb) ->
        cb.equal(root.get("status"), status);
}
~~~

Use an enum or finite-value type for `status`. If a client sends a field name or HQL snippet to express a condition, reject it unless permitted by contract.

### 10.2. Ranges: `gte`, `lte`, `before`, `after`

~~~java
static Specification<OrderEntity> maxTotalCents(Long maxCents) {
    return (root, query, cb) ->
        cb.lessThanOrEqualTo(
            root.<Long>get("totalCents"), maxCents
        );
}

static Specification<OrderEntity> createdAfter(Instant since) {
    return (root, query, cb) ->
        cb.greaterThan(root.<Instant>get("createdAt"), since);
}
~~~

For time ranges, define clearly whether bounds are **inclusive**. For monetary amounts, prefer integers in minor units or appropriate decimal types rather than floating-point comparisons for financial values.

### 10.3. Membership: `IN`

~~~java
static Specification<OrderEntity> statusIn(Set<OrderStatus> statuses) {
    return (root, query, cb) -> root.get("status").in(statuses);
}
~~~

Before building the Specification, verify:

- The set contains between 1 and a documented maximum number of items, such as 3.
- Every item belongs to the supported enum.
- No nested objects are accepted where scalars are expected.
- Empty arrays have **explicit** semantics: in this example invalid input, never silently turning into an unbounded query.
- The query always preserves authorization scope regardless of the `IN` filter.

The JPA provider builds the membership expression, yet you must verify how the real provider binds collections and respect database parameter/item limits.

### 10.4. Literal substring matching with LIKE

`LIKE` carries wildcard semantics: `%` matches any sequence, `_` matches a single character. Even bound data can **widen the search scope** if users supply wildcards. This differs from data altering SQL **syntax**.

Example using `!` as the escape character:

~~~java
private static String escapeLikeLiteral(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

static Specification<OrderEntity> emailContainsLiteral(String keyword) {
    String pattern = "%" +
        escapeLikeLiteral(keyword.toLowerCase(Locale.ROOT)) +
        "%";

    return (root, query, cb) ->
        cb.like(
            cb.lower(root.<String>get("customerEmail")),
            pattern,
            '!'
        );
}
~~~

This example relies on the `CriteriaBuilder.like` overload supporting an escape character; verify exact behavior against your JPA provider and database. The contract should bound `keyword` length and specify case and accent sensitivity. For complex search, consider dedicated full-text search.

### 10.5. NULL and `IS NULL`

SQL uses three-valued logic; `field = NULL` is not the same as `field IS NULL`. If business logic allows filtering unset fields:

~~~java
static Specification<OrderEntity> emailIsNull() {
    return (root, query, cb) ->
        cb.isNull(root.get("customerEmail"));
}
~~~

Permit `isNull` on specific **fields**. Never let clients pass raw `"IS NULL"` strings as operators, and distinguish JSON `null` from the string `"null"` or an omitted field.

## 11. Joins, collections, and access control

A Specification can filter across associations:

~~~java
static Specification<OrderEntity> customerNameEquals(String name) {
    return (root, query, cb) -> {
        Join<OrderEntity, CustomerEntity> customer =
            root.join("customer", JoinType.INNER);
        return cb.equal(customer.get("name"), name);
    };
}
~~~

Joins carry their own risks:

- **Never let clients pass arbitrary relation paths** such as `customer.account.organization.secret`. A path can expose unauthorized fields or trigger very expensive queries.
- Which associations may be joined must be decided by the **API contract** and authorization policy.
- For one-to-many associations, joins can duplicate root rows; `distinct` or a different query design may be required. This affects pagination and counts.
- Fetch joins and pagination interact subtly; do not add fetch joins inside every Specification without evaluating them.
- Tenant scope must properly constrain both the root entity and joined data per policy.

Inspect the actual generated queries, SQL plans, and returned data accuracy. A Specification that looks structurally valid yet joins the wrong table or drops tenant bounds remains a serious defect.

## 12. Distinguishing injection from authorization failures in ORMs

Consider this Criteria query:

~~~java
static Specification<OrderEntity> byId(Long id) {
    return (root, query, cb) -> cb.equal(root.get("id"), id);
}
~~~

This condition may contain no SQL injection, yet if user A can choose user B's order `id`, the API suffers from **broken object-level authorization (BOLA/IDOR)**.

A corresponding authorization condition:

~~~java
static Specification<OrderEntity> ownedBy(Long userId) {
    return (root, query, cb) ->
        cb.equal(root.get("ownerId"), userId);
}
~~~

Then combine both conditions **together**:

~~~java
Specification<OrderEntity> spec =
    byId(requestedOrderId)
      .and(ownedBy(authenticatedUserId));
~~~

In multi-tenant systems, `inTenant(authenticatedTenantId)` may also be needed. Policies vary by product; never treat a single `tenantId` predicate as sufficient for all permission models.

**Separate three questions:**

| Question | Control category |
| --- | --- |
| Does the input have the right type and business domain? | Input validation |
| Can the input become client-controlled HQL/SQL syntax? | Structured query + parameter binding |
| Is the caller authorized to read/modify that record? | Action- and object-level authorization |

All three are necessary and address three different problems.

## 13. Specifications do not automatically protect write operations

Many Specification examples use `findAll`, yet systems also perform bulk updates and deletes. Never assume "the search API is properly scoped, so `update`/`delete` paths are safe too."

For example, deleting cancelled orders requires:

1. Verifying the principal has **delete permission** at the appropriate level (distinct from read permission).
2. Constraining **tenant, status, and target set** in the effective delete condition.
3. Defining behavior when out-of-scope records appear: reject entirely or process partially.
4. Using parameterized HQL/JPQL or the matching Criteria API for values, never concatenating IDs/statuses into query text.
5. Enforcing row limits, transactions, optimistic locking/auditing, and side-effect checks.

If using bulk updates/deletes, understand JPA's distinct behavior regarding the persistence context, entity callbacks, cascades, and version checks instead of assuming `save(entity)` semantics. Specifications merely express predicates; **they do not enforce data-modification policies automatically**.

## 14. Data origin issues: admins, databases, queues, and AI

Do not treat only standard user forms as untrusted sources:

- **Admins** hold operational authority, yet values they enter, import, or copy must still be treated as data when passed into HQL/SQL.
- **Database records** may have been entered long ago; when read back to build a new query, they are not automatically safe for string concatenation.
- **Queues and workers** may forward client filters; workers must enforce protection at execution time.
- **AI-generated filters** are proposals that may be wrong or subject to prompt injection; never grant arbitrary field/operator access just because model-generated JSON looks well-formed.

Stored data example:

~~~text
Client request
  → save filter name using safe ORM
  → scheduler reads filter configuration
  → concatenates filter text into HQL
  → second-order injection vulnerability may appear
~~~

The defense is **storing an allowlisted DTO/AST**, revalidating it at execution time, and building Specifications from permitted nodes. If legacy configurations exist, apply an appropriate versioning/schema migration policy. Every execution must check permissions in the task's context rather than assuming the request that created the configuration holds eternal authority.

## 15. Common mistakes with ORM/Specifications

| Anti-pattern | Issue | Remediation |
| --- | --- | --- |
| `"where o.email = '" + email + "'"` | Dangerous HQL string concatenation | `:email` + `setParameter` or Criteria/Specification |
| Native SQL concatenating input after repository calls | ORM cannot fix an already concatenated SQL string | Bind native query/driver parameters |
| Client picks raw `field`/`operator` | Can control structure, access out-of-contract fields | Allowlist field/operator pairs |
| `root.get(request.field())` for any property | Can bypass field policies or cause traversal/performance issues | Map public keys to server-specified properties |
| Unbounded `Sort.by(request.sort())` | Can hit unexposed properties or heavy queries | Allowlist sort options and page sizes |
| Raw/unsafe sort from client | Dynamic expression may be interpreted as syntax | Use only server-owned expression fragments |
| `scope.or(userFilter)` | Filter can widen beyond authorization scope | `scope.and(userFilter)` with proper parentheses |
| Executing raw JSON filter object directly | Object may carry unintended query semantics | Narrow DTO, translate to permitted Specs |
| Auto-joining every client-named relation | Can leak data and make queries very expensive | Fix filterable/readable associations |
| Assuming Specifications always bind every literal | Provider/config differences can exist | Inspect generated SQL, pass values via proper APIs |
| No limit on count/offset/page | Valid queries can still cause overload | Page size, timeouts, quotas, indexes |
| Assuming delete is safe because read query is safe | Permissions and side effects differ | Check action permissions on executing queries |

Read code at **the actual execution target**, not merely API names or annotations. If `createQuery(untrustedString)` still sits at the end, the injection risk remains.

## 16. A complete structured search service

The code below illustrates the end-to-end path; entity classes, repositories, exceptions, and authentication components must be defined per project.

~~~java
public Page<OrderEntity> searchOrders(
    OrderSearchRequest request,
    AuthenticatedPrincipal principal
) {
    if (!principal.hasPermission("orders:read")) {
        throw new AccessDeniedException("orders:read required");
    }

    OrderStatus status = parseStatus(request.status());
    Long minTotal = parseMinCents(request.minTotalCents());
    Instant before = parseCreatedBefore(request.createdBefore());
    Pageable pageable = parsePageable(request);

    // tenantId comes from the authorization context, not the request.
    Long tenantId = principal.getTenantId();

    Specification<OrderEntity> spec =
        OrderSpecifications.inTenant(tenantId);

    if (status != null) {
        spec = spec.and(OrderSpecifications.hasStatus(status));
    }
    if (minTotal != null) {
        spec = spec.and(OrderSpecifications.minTotalCents(minTotal));
    }
    if (before != null) {
        spec = spec.and(OrderSpecifications.createdBefore(before));
    }

    return orderRepository.findAll(spec, pageable);
}
~~~

### What has been fixed?

| Position | Who decides? | Reason |
| --- | --- | --- |
| Entity and filterable properties | Server | Never accepts arbitrary raw entity/table/property paths |
| `equal/gte/lessThan` operators | Server | Never accepts raw HQL/SQL operators |
| Status/amount/date values | Client, post-validation | Passed to Criteria API strictly as data |
| Tenant scope | Authenticated principal + policy | Mandatory, client cannot disable it |
| Sort and page size | Client picks valid keys; server maps | Bounds queries and property set |
| Execution | JPA provider/repository | Enforces result caps, quotas, timeouts per system |

In real systems, return DTOs or authorization-appropriate projections rather than blindly serializing full entities with sensitive associations. Lazy-relation serialization and reference cycles can cause additional performance or data-exposure issues even when query predicates are correct.

## 17. Testing safe Specifications

Tests should split into two tracks: **whether input can alter the query** and **data access permissions**. Test environments need fixtures across at least two tenants, users with different roles, and multiple order statuses.

### 17.1. Case matrix

| Group | Input | Expectation |
| --- | --- | --- |
| Valid status | `PAID` | Only PAID orders in scope |
| Invalid status | Unknown string, object instead of string | Request rejected |
| Boundary amount | -1, 0, max, max+1 | Behavior matches contract |
| Invalid timestamp | Non-existent date, wrong timezone rules | Rejected |
| Invalid sort | Property absent from allowlist | Rejected before querying |
| Oversized page size | 1000 when max=100 | Rejected or clamped per explicit contract |
| HQL-like input | String with quotes, operators, or comments in text fields | Never becomes query syntax |
| Advanced filter | `field=internalNote`, `op=raw` | Not permitted |
| Combining logic | Status OR while tenant remains mandatory | Never returns other tenant's records |
| Joins | Filter permitted and unpermitted associations | Opens no path to out-of-contract fields |
| Stored data | Filter from DB/queue re-executed | Revalidated |
| Authorization | Tenant A user requests tenant B order | Cannot read/modify unauthorized data |
| Resources | Many filters, long keyword, deep pagination | Cost bounded, timeouts/quotas applied |

### 17.2. Unit testing Specification helpers

~~~java
// JUnit 5 example using fixture data in a repository test.
// Can use @DataJpaTest and a test DB matching production dialect.
@Test
void scopedSpecificationDoesNotReturnOtherTenant() {
    Long tenantA = 10L;

    Specification<OrderEntity> spec =
        OrderSpecifications.inTenant(tenantA)
            .and(OrderSpecifications.hasStatus(OrderStatus.PAID));

    List<OrderEntity> result = orderRepository.findAll(spec);

    assertThat(result).allMatch(
        order -> order.getTenantId().equals(tenantA)
            && order.getStatus() == OrderStatus.PAID
    );
}
~~~

This test needs fixtures containing another tenant's data, not an empty database. Using a compatible database or dialect catches differences in `LIKE`, `NULL`, temporal types, and generated SQL.

### 17.3. Testing HQL binding

~~~java
@Test
void hqlValueRemainsData() {
    String unusualEmail = "' OR 1=1 --";

    List<OrderEntity> result = entityManager.createQuery(
            "select o from OrderEntity o where o.customerEmail = :email",
            OrderEntity.class
        )
        .setParameter("email", unusualEmail)
        .getResultList();

    // With fixtures lacking an email equal to that exact string,
    // the query must not expand to "all records".
    assertThat(result).isEmpty();
}
~~~

With the same payload, also test the Criteria/Specification path on allowed text fields if the real API supports email search. Do not check only result counts; observe how the driver/provider builds SQL and binds values where possible.

### 17.4. Independent authorization tests

Keep valid typed inputs and identical query logic, varying only the principal:

1. Users without `orders:read` must be denied.
2. Tenant A cannot view tenant B's orders.
3. Users with read permission but without delete permission cannot invoke delete actions.
4. When input includes `OR` or ID lists, authorization conditions still apply to **every branch**.
5. No side effects occur when a request is denied.

SQL injection tests and authorization tests must have dedicated cases, plus combined cases to detect when query-structure bugs weaken authorization scope.

## 18. Code review checklist

- [ ] Clients submit DTOs/filters with explicit contracts, never raw HQL/JPQL/native SQL.
- [ ] Specifications use **server-managed** properties and operators, never passing raw fields/operators to queries.
- [ ] Values are validated and passed via Criteria/binding per provider API; never concatenated into query source.
- [ ] Call sites for `createQuery`, `createNativeQuery`, raw SQL, string interpolation, and unsafe sorts are audited.
- [ ] `AND/OR` logic uses proper parentheses; tenant/owner scope cannot be overridden by a user-filter branch.
- [ ] Sort field names, sort directions, page size, page index, and filter count are bounded.
- [ ] `IN`, range, `LIKE`, and `NULL` have defined semantics and boundary tests.
- [ ] Joins and association traversals follow only allowed sets; pagination/counts suffer no unintended row multiplication.
- [ ] Permissions are checked by **principal, action, object, tenant**, never trusting self-declared roles/tenants in requests.
- [ ] Both read queries and write/delete operations have dedicated permission checks.
- [ ] Queries enforce resource limits, least-privilege DB roles, and logging/auditing without sensitive data leaks.
- [ ] Integration tests include at least two tenants' data and inspect real SQL/provider behavior as needed.
- [ ] Data from DB, queues, files, or AI is revalidated before building new queries.
- [ ] Any output rendered to HTML or used in templates/AI has **context-specific defenses**, not relying on Specifications.

## 19. Practice scenarios

**Scenario A — Using Specifications while letting the client pick properties.** An API calls `root.get(request.field())` without validating the field. Is this definitely SQL injection?

**Analysis:** Not necessarily SQL injection like concatenating raw HQL, because the Criteria provider typically resolves property paths against entity metadata. Still, the design can allow filtering on unexposed fields, cause runtime errors, or inflate query costs. Allowlist permitted fields and associations.

**Scenario B — Concatenated HQL still exists.** A service uses Spring Data JPA for most features, yet a special report calls `createQuery("from OrderEntity where status = '" + status + "'")`. Does injection risk remain?

**Analysis:** Yes. An ORM does not protect an HQL string already concatenated from client data. Use named parameters/Criteria API and validate the status enum.

**Scenario C — Scope condition combined with OR.** A Specification combines `inTenant(A).or(hasStatus(PAID))`. Why is this dangerous?

**Analysis:** The query can match all PAID orders, including those outside tenant A, because `OR` widens the scope. Authorization scope must combine via `AND` with the bounded business condition group.

**Scenario D — Unrecognized sort string.** A client passes an internal relation property name to the search endpoint. The ORM rejects it with an exception. Is that sufficient defense?

**Analysis:** No. The API must define a sort allowlist, return controlled request errors, and cap complexity; never treat runtime exceptions as a valid access-control policy.

**Scenario E — Bound query returns the entire entity.** A controller serializes the raw `OrderEntity`, which links to sensitive customer data. Can it be considered safe because the Specification has tenant scope?

**Analysis:** No. Control returned fields, relation serialization, and object-level permissions. Injection prevention does not replace data-exposure prevention.

**Scenario F — AI generates a filter.** A chatbot outputs JSON `{"field":"internalNote","operator":"contains","value":"secret"}`. Can it go straight into a Specification?

**Analysis:** No. Model-generated output is an untrusted source for authorization policies and query structure. Validate against the server's field/operator/value contract, limit tool privileges, and restrict data scope.

## 20. Key takeaways

- **Safe Specifications** mean building query conditions from **application-controlled structured components**, never concatenating untrusted data into HQL/SQL source.
- **Fields/operators** require business allowlists; **values** require validation and passing via Criteria/binding. Using an ORM does not exempt you from evaluating the actual SQL.
- Always combine **tenant/owner scope with AND** onto user filter conditions; faulty `OR`s and joins can leak data without SQL injection.
- `LIKE`, `IN`, `NULL`, date ranges, sorting, and pagination each need explicit contracts; bounding query cost is part of layered defense.
- **Authentication, authorization, least privilege, and integration testing** are distinct from injection prevention, yet must work together.
- Data from admins, DBs, queues, or AI must remain strictly **data** at subsequent query executions, never turning into syntax.
