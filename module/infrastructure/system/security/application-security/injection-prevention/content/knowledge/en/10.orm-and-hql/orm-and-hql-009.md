# Stored entity filters: safely filtering persisted entities in ORMs and HQL

> **Chapter:** ORM and HQL  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Stored entity filters – filtering entities persisted in the database using HQL/JPQL parameters and Hibernate `@Filter`, while preventing injection, cross-tenant privilege escalation, and over-trusting previously stored data.

## Learning objectives

After completing this lesson, you will be able to:

1. Explain **stored entity filtering**: selecting a subset of persisted entities by status, tenant, owner, permissions, and business rules.
2. Distinguish **HQL/JPQL `WHERE`**, **Hibernate `@Filter`**, static filters, repository criteria, and post-load Java filtering.
3. Use **bind parameters** for values in HQL, whether values arrive from requests or from saved search configurations.
4. Understand Hibernate session filter limits: enabled/disabled state, `Session` scope, load-by-ID, associations, native SQL, caches, and bulk updates/deletes.
5. Design **tenant isolation** and **soft delete** to fail closed, verifying permissions independently rather than treating filters as proof of authorization.
6. Identify **second-order injection** when user-originated strings previously saved in the database are later concatenated into dynamic HQL/SQL.
7. Test result-set semantics, alternative access paths, and unintended side effects.

## 1. What is a stored entity filter?

In ORM applications, an **entity** is an object mapped to stored data, such as `Invoice`, `Order`, `Document`, or `Customer`. When the application only wants to read entities meeting specific criteria, it applies a **filter** at the query layer or inside ORM mechanisms.

Example `invoices` table:

| id | tenant_id | status | deleted_at | total_cents |
|---|---|---|---|---:|
| `inv-001` | `tenant-a` | `OPEN` | `NULL` | 100000 |
| `inv-002` | `tenant-a` | `PAID` | `NULL` | 250000 |
| `inv-003` | `tenant-b` | `OPEN` | `NULL` | 990000 |
| `inv-004` | `tenant-a` | `OPEN` | `2026-11-01` | 50000 |

Suppose a user in `tenant-a` may only see non-soft-deleted invoices with status `OPEN`. A valid filter must enforce **all together**:

```sql
WHERE tenant_id = :tenantId
  AND deleted_at IS NULL
  AND status = :status
```

The example should return only `inv-001`. Without the tenant condition, `inv-003` leaks; without the soft-delete condition, `inv-004` appears. If the backend takes `tenantId` straight from the request body without verifying authorization, the query remains unsafe even with all three clauses.

In an ORM, these conditions can be written in HQL/JPQL, via the Criteria API, or through a filter enabled on a `Session`. **No single mechanism automatically makes all data access safe across every code path.**

## 2. Why does this topic relate to injection?

HQL (Hibernate Query Language) and JPQL are **query languages** with their own syntax for selecting entities and properties. Although the ORM handles SQL mapping for the developer, an HQL string built by **concatenating untrusted data** still carries injection risk.

```java
// UNSAFE: field from request becomes part of HQL source.
String hql = "select i from Invoice i where i.reference = '"
           + requestReference + "'";
List<Invoice> invoices =
    session.createQuery(hql, Invoice.class).getResultList();
```

If `requestReference` contains characters meaningful to HQL, the parser can interpret the resulting string differently from the query the author intended. Using an ORM does not eliminate the hazard because **HQL is compiled into SQL to query the database**.

The fix:

```java
List<Invoice> invoices = session.createQuery(
        "select i from Invoice i " +
        "where i.reference = :reference and i.tenantId = :tenantId",
        Invoice.class
    )
    .setParameter("reference", requestReference)
    .setParameter("tenantId", verifiedTenantId)
    .getResultList();
```

Here, `reference` and `tenantId` after the colons are **bind parameter names**. Corresponding values pass through the `setParameter` API rather than being concatenated into HQL source.

**Security invariant:** changing the value of `requestReference` must never alter the HQL query structure chosen by the server.

Beyond injection, entity filtering also affects **authorization**. A parameterized query lacking tenant or owner constraints can still leak another user's data. These are two independent risks that must both be addressed.

## 3. Comparing entity-filtering mechanisms

| Mechanism | When useful? | Limitations to remember |
|---|---|---|
| HQL/JPQL with `WHERE` | Explicit conditions for a concrete operation | Developers must place conditions properly in every sensitive query. |
| JPA Criteria API | Typed assembly of conditions, many optional filters | Must still manage predicates and permissions; dynamic property paths require allowlists. |
| Hibernate `@Filter` | Conditions defined in mapping, enabled and parameterized per `Session` | Does not automatically apply to all access paths, sessions, or native queries; test per Hibernate version. |
| Static mapping filters | Fixed rules like excluding soft-deleted records | Unsuitable for per-request tenant variation without parameter support. |
| Database Row-Level Security (RLS) | Database-level data isolation layer when deployed properly | Requires accurate roles, transaction contexts, connection pools, and policies. |
| Java `List` filtering after querying | Display/calculations on an already authorized dataset | Not a security boundary if unauthorized data enters memory/caches/logs. |

An important rule is **filtering in the database as early as possible** for large or sensitive datasets, though that does not replace application-layer authorization checks.

### Desired processing flow

```mermaid
flowchart TD
    A["Request / saved search / job"] --> B["Parse, runtime validation"]
    B --> C["Authentication, user/tenant permissions"]
    C --> D["Select code-defined predicates"]
    D --> E["Bind values into HQL/Criteria"]
    E --> F["Query DB with scoped range"]
    F --> G["Check action permissions if needed"]
    G --> H["Return only permitted fields/records"]
```

With Hibernate filters, there is an extra step: **enabling the filter on the exact `Session` before querying**. If a service opens a different session or runs native SQL, equivalent constraints must be enforced on that path.

## 4. Basics: filtering stored entities in HQL with parameters

Suppose entity `Invoice` has Java properties `id`, `tenantId`, `status`, `deletedAt`, and `reference`. HQL uses **Java entity and property names**, which need not match SQL table/column names.

```java
String hql = """
    select i
    from Invoice i
    where i.tenantId = :tenantId
      and i.deletedAt is null
      and i.status = :status
    order by i.createdAt desc, i.id desc
    """;

List<Invoice> result = session.createQuery(hql, Invoice.class)
    .setParameter("tenantId", verifiedTenantId)
    .setParameter("status", InvoiceStatus.OPEN)
    .setMaxResults(50)
    .getResultList();
```

Security decisions:

- `verifiedTenantId` comes from the server's authentication/authorization context, never directly from a client-supplied field.
- `status` is an `enum` chosen or validated per the API contract.
- HQL source is pre-written with placeholders; no input strings are concatenated into the statement.
- `deletedAt is null` excludes soft-deleted records in this operation.
- `setMaxResults(50)` caps row count at the query API. For pagination, add limit rules and deterministic ordering.
- Queries still need per-invoice permission checks when business logic restricts by role/state/special access.

### Dynamic values vs. identifiers and query structure

Parameters like `:status` represent **values**. You cannot arbitrarily replace entity names or properties via bind parameters in the same way.

```java
// DO NOT let clients submit HQL fragments to pick sort columns.
String hql = "from Invoice i order by " + requestSort;
```

If clients must pick sorting, use an enum mapped to **fixed server-defined HQL fragments**, or use the Criteria API with property paths chosen from an allowlist.

```java
String orderBy = switch (sortMode) {
    case NEWEST -> "i.createdAt desc, i.id desc";
    case OLDEST -> "i.createdAt asc, i.id asc";
    case TOTAL  -> "i.totalCents asc, i.id asc";
};

String hql = "select i from Invoice i " +
    "where i.tenantId = :tenantId and i.deletedAt is null " +
    "order by " + orderBy;

List<Invoice> result = session.createQuery(hql, Invoice.class)
    .setParameter("tenantId", verifiedTenantId)
    .setMaxResults(50)
    .getResultList();
```

Here `sortMode` must be a validly parsed enum; every value of `orderBy` lives in source code. Never pass `requestSort` straight into HQL.

## 5. Hibernate `@Filter`: defining and enabling Session-scoped conditions

A **Hibernate filter** lets you declare a condition on an entity/collection mapping, then **enable the filter and supply parameters** within a `Session`. This helps when many queries share common predicates, such as tenant boundaries or accessible record subsets for a request.

> `@Filter` is a Hibernate ORM feature, **not a standard JPA annotation**. Exact APIs and applicability vary by version/provider; verify with tests on your actual version.

### 5.1. Defining a filter on an entity

Illustrative example with Hibernate ORM versions supporting `@FilterDef` and `@ParamDef`:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;
import java.util.UUID;

@Entity
@Table(name = "invoices")
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(name = "tenantId", type = String.class)
)
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
public class Invoice {
    @Id
    private UUID id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    private InvoiceStatus status;

    @Column(name = "deleted_at")
    private java.time.Instant deletedAt;

    // Other fields, constructors, and getters...
}
```

Here:

- `tenantScope` is a **fixed filter name** defined by the developer.
- `condition = "tenant_id = :tenantId"` is a **SQL condition fragment** per Hibernate filter mapping, using SQL column name `tenant_id`; it is not a standalone HQL query.
- `:tenantId` is a placeholder; the tenant value is passed separately via the filter API.
- `@FilterDef` declares the filter and its parameter, and does not mean the filter is active on every session.
- This filter currently expresses only **tenant scope**, not excluding soft-deleted records. When both are required, declare the appropriate conditions/policies or always include business predicates in queries.

**Never** build `condition` strings from requests or database records. Filter conditions must remain application-controlled structure; only **parameter values** may vary.

### 5.2. Enabling the filter on the right Session

```java
import org.hibernate.Session;

public List<Invoice> listOpenInvoices(
    Session session,
    String verifiedTenantId
) {
    session.enableFilter("tenantScope")
           .setParameter("tenantId", verifiedTenantId);

    return session.createQuery(
            "select i from Invoice i " +
            "where i.status = :status and i.deletedAt is null " +
            "order by i.id",
            Invoice.class
        )
        .setParameter("status", InvoiceStatus.OPEN)
        .setMaxResults(50)
        .getResultList();
}
```

By enabling the filter before querying, entity queries covered by Hibernate filters are constrained by this tenant configuration.

**Never infer that a filter guarantees all entity accesses are protected.** Behavior can depend on Hibernate version and access path: `find`/load-by-ID, proxies, associations, collections, native SQL, bulk updates/deletes, entities already loaded in the persistence context, and caches.

### 5.3. Session lifecycle: enabling, disabling, and preventing context leaks

A filter is bound to a **specific `Session`**. If a later request uses another session, the filter does not carry over; conversely, if a task reuses a session improperly, filter state can linger or change unexpectedly.

In request/transaction-scoped architectures:

1. Verify identity and determine which tenant the user is authorized for.
2. Open/acquire a session scoped intentionally to the unit of work.
3. **Enable the tenant filter and supply parameters** before relevant query operations.
4. Execute data operations, authorization checks, and transactions.
5. Close/clean up session and transaction scope properly.

When **temporarily enabling** a filter on a session shared across multiple operations, ensure state is restored:

```java
session.enableFilter("tenantScope")
       .setParameter("tenantId", verifiedTenantId);

try {
    return session.createQuery(
            "from Invoice i where i.deletedAt is null",
            Invoice.class
        )
        .setMaxResults(50)
        .getResultList();
} finally {
    session.disableFilter("tenantScope");
}
```

This illustrates controlled filter scoping, **not a pattern that solves every multi-tenant use case**. When a filter is mandatory for data protection, a session where arbitrary code can call `disableFilter` is an architectural hazard. Prefer encapsulating session/query creation in a layer that repositories cannot arbitrarily disable, and use DB RLS or dedicated multi-tenancy mechanisms when stronger isolation is needed.

**Never share a single session globally across multiple threads or requests.** A `Session` is tied to a unit of work and carries no thread-safe contract for arbitrary sharing.

## 6. Limits: access paths that can bypass filters

A critical design mistake is assuming `@Filter` is an absolute authorization barrier for all operations. Audit every access path in practice.

| Path | Risk or item to verify |
|---|---|
| Standard HQL/JPQL queries | Is the filter enabled on the right session, with the right tenant parameter and condition mapping? |
| `EntityManager.find` / `Session.get` / load-by-ID | Some versions/configs handle these differently from entity queries; **never assume filters apply by default**. |
| Lazy-loaded associations/collections | May have separate mappings/filters; check relationship loading and initialization. |
| Entities already in persistence context | May be returned from the identity map without re-running SQL; do not rely on late-enabled filters to revoke access. |
| Second-level cache or query cache | Inspect cache keys/filter conditions and cache policy; never assume every object fetch runs a WHERE clause. |
| Native SQL via Hibernate/JDBC | May ignore Hibernate entity filters; enforce explicit safe predicates independently. |
| Bulk `UPDATE` / `DELETE` via HQL or native SQL | Do not rely on filters without verification; use explicit tenant/object predicates. |
| Async jobs or services opening new sessions | Pass tenant/authorization context through a trusted mechanism and re-enable controls properly. |
| Exports, counts, aggregates, audit queries | Easy to leak data via statistics even when list pages apply filters. |

**Core takeaway:** Hibernate filters can reduce repeated query predicates, yet **never replace object-level authorization** or database-level data isolation.

### 6.1. Looking up a single entity by ID: prefer explicit predicates

For `GET /invoices/{id}`, enforce tenant alongside ID:

```java
public Invoice loadInvoiceForTenant(
    Session session,
    UUID invoiceId,
    String verifiedTenantId
) {
    return session.createQuery(
            "select i from Invoice i " +
            "where i.id = :id " +
            "and i.tenantId = :tenantId " +
            "and i.deletedAt is null",
            Invoice.class
        )
        .setParameter("id", invoiceId)
        .setParameter("tenantId", verifiedTenantId)
        .getResultStream()
        .findFirst()
        .orElseThrow(() -> new EntityNotFoundException("Invoice not found"));
}
```

This makes the scope condition **explicitly visible in the query**, regardless of filter state. Still, if business rules state "only the invoice creator or finance role may view it," the tenant condition alone is **not enough**. Enforce resource-level permissions as appropriate.

In some systems, returning `404 Not Found` for out-of-scope objects helps avoid leaking existence; align this with your API policy.

### 6.2. Bulk updates/deletes: place boundaries inside the statement

```java
int affected = session.createMutationQuery(
        "update Invoice i " +
        "set i.status = :nextStatus " +
        "where i.id = :id " +
        "and i.tenantId = :tenantId " +
        "and i.deletedAt is null"
    )
    .setParameter("nextStatus", InvoiceStatus.PAID)
    .setParameter("id", invoiceId)
    .setParameter("tenantId", verifiedTenantId)
    .executeUpdate();
```

In Hibernate versions supporting `createMutationQuery`, `affected` is the updated row count. Before allowing the transition to `PAID`, code must also verify permissions, current state, and business validity; the prior status condition can be placed directly in the update statement to prevent race conditions.

Bulk mutations can bypass entity lifecycle callbacks/auditing or leave entities already loaded in the persistence context stale. Verify cache synchronization and transaction behavior per ORM/version.

**Never** treat `session.enableFilter("tenantScope")` as a reason to omit `tenantId` from a bulk update without clear evidence from your Hibernate version and runtime tests.

## 7. Soft delete: another kind of stored entity filter

**Soft delete** marks records as business-deleted instead of physically deleting them, using a `deleted_at` timestamp or `deleted` boolean.

```sql
SELECT id, status
FROM invoices
WHERE tenant_id = :tenantId
  AND deleted_at IS NULL;
```

One Hibernate approach is static mapping conditions or ORM-version-specific soft-delete features. Options like `@Where` in older versions or `@SQLRestriction` in newer versions support static filtering, though **behavior/configuration depends on version**, and mixing mechanisms without tests should be avoided.

Key distinctions:

- `deleted_at IS NULL` is typically a **fixed rule** across normal user read paths.
- `tenant_id = :tenantId` is a **request-context rule** and normally requires a parameter.
- Administrators may need to view deleted records, yet that should be **a separate API/permission**, rather than letting arbitrary users disable the soft-delete filter.

If using `@Filter` for soft deletes, consider cases where the filter is unenabled, disabled, or bypassed by another query. For hard invariants like "never expose soft-deleted data outside admin flows," enforce controls at the data/access-path layer and test specifically.

### Soft delete is not access control

An invoice with `deleted_at = NULL` can still belong to another tenant. Conversely, an invoice in the right tenant that has been soft-deleted may be forbidden on standard read APIs.

Thus, the two conditions are **distinct invariants**; never substitute one for the other.

## 8. Stored filter configurations and second-order injection

The lesson title **Stored entity filter** also connects to a common business pattern: **persisting filter configurations** or "saved searches" in the database for later re-execution.

Suppose a user saves:

```json
{
  "name": "Invoices needing action",
  "statuses": ["OPEN", "OVERDUE"],
  "minTotalCents": 100000,
  "sort": "newest"
}
```

This configuration may be fetched in a background job or future login. **Data residing in the database does not automatically become trusted.** If the application takes a user-saved `whereClause` string and concatenates it into HQL later, that creates **second-order injection**: untrusted input is stored first, then reaches a query interpreter later.

### Unsafe pattern

```java
// Data stored in the DB does not mean trusted code.
String storedWhere = savedSearch.getWhereExpression();

String hql = "select i from Invoice i where " + storedWhere;
List<Invoice> result =
    session.createQuery(hql, Invoice.class).getResultList();
```

If `storedWhere` came from a user or partner, the application let data dictate **HQL syntax**. Validating at save time or Base64-encoding does not guarantee every subsequently executed expression is valid or authorized.

### Safer design pattern: storing schema-bound data

```java
// DTO example: data contains no HQL syntax.
record SavedInvoiceFilter(
    Set<InvoiceStatus> statuses,
    Long minTotalCents,
    SortMode sort
) {}
```

At execution time:

1. Re-parse and revalidate the saved configuration against the current schema version.
2. Verify ownership of the saved search and permissions of the currently executing user.
3. Map `sort` to a **fixed** set of query structures.
4. Use parameter binding for `statuses` and `minTotalCents`.
5. Always apply tenant/soft-delete/object-permission predicates server-side.

Never let clients submit raw HQL/SQL text in a field merely because it will be persisted in the database before execution.

## 9. HQL for saved filters: binding collections and fixed sort choices

Suppose `statuses` holds one to three allowlisted enums; `minTotalCents` is a bounded non-negative number; `sort` is `NEWEST` or `TOTAL_ASC`.

```java
String orderBy = switch (filter.sort()) {
    case NEWEST -> "i.createdAt desc, i.id desc";
    case TOTAL_ASC -> "i.totalCents asc, i.id asc";
};

String hql = "select i from Invoice i " +
    "where i.tenantId = :tenantId " +
    "and i.deletedAt is null " +
    "and i.status in :statuses " +
    "and i.totalCents >= :minTotal " +
    "order by " + orderBy;

List<Invoice> result = session.createQuery(hql, Invoice.class)
    .setParameter("tenantId", verifiedTenantId)
    .setParameterList("statuses", filter.statuses())
    .setParameter("minTotal", filter.minTotalCents())
    .setMaxResults(50)
    .getResultList();
```

Here, `filter` must already be validated, `filter.statuses()` non-empty containing valid enums, and `filter.minTotalCents()` non-null. The example uses Hibernate's `setParameterList`; API details may differ with plain JPA `TypedQuery`.

If the filter allows **omitting `minTotalCents`**, build the optional condition from **fixed HQL fragments** rather than binding `null` into `>=` and expecting correct behavior. If `statuses` can be empty, specify whether that means "no results" or "do not filter by status"; never generate ambiguous `IN ()` expressions.

**Do not rely on stored `sort` to permit arbitrary expressions.** A saved-search record might be modified via another API or date from an older version; its choices must still pass an allowlist at runtime.

## 10. Criteria API: building dynamic conditions without concatenating input into HQL

The Criteria API builds predicates using objects instead of assembling HQL strings. Illustrative Jakarta Persistence example:

```java
import jakarta.persistence.criteria.*;

public List<Invoice> search(
    Session session,
    String verifiedTenantId,
    InvoiceStatus requestedStatus
) {
    CriteriaBuilder cb = session.getCriteriaBuilder();
    CriteriaQuery<Invoice> cq =
        cb.createQuery(Invoice.class);
    Root<Invoice> invoice = cq.from(Invoice.class);

    Predicate tenantScope =
        cb.equal(invoice.get("tenantId"), verifiedTenantId);
    Predicate notDeleted =
        cb.isNull(invoice.get("deletedAt"));
    Predicate status =
        cb.equal(invoice.get("status"), requestedStatus);

    cq.select(invoice)
      .where(cb.and(tenantScope, notDeleted, status))
      .orderBy(
          cb.desc(invoice.get("createdAt")),
          cb.desc(invoice.get("id"))
      );

    return session.createQuery(cq)
        .setMaxResults(50)
        .getResultList();
}
```

Here, the ORM provider translates predicate values into database-safe queries. Still, **the Criteria API does not automatically enforce authorization**; code must determine allowed tenants and statuses.

If the application lets clients supply property names directly:

```java
// Never use client-supplied property names directly
// without an allowlist and type/permission contract.
Path<?> path = invoice.get(requestedFieldName);
```

Even without classic HQL concatenation bugs, letting clients pick any field can leak data, trigger costly queries, or break business rules. Map request enums to fixed entity `Path`s and allow only meaningful filters/sorts.

## 11. Tenant isolation: filtering data does not equal authorization

A tenant filter should only be one layer reducing the chance of omitting conditions in queries. Design **sound tenant isolation**:

- Identity and active tenant come from a verified session/token or a tenant-selection step that checks membership.
- Permissions for **action types** like `invoice:read` or `invoice:approve` are checked independently of whether the resource shares the same tenant.
- Permissions for **individual objects** may require checking owner, department, status, role, or other policies.
- Internal tasks and batch jobs must carry a **service identity** and explicit scope; never assume services may bypass all filters.
- Native SQL, reporting/analytics, exports, caches, and background jobs must all adhere to isolation policies, not just standard repository code.

### Defense in depth with Row-Level Security

Some systems use **Row-Level Security** in PostgreSQL or schema/database-per-tenant isolation for stronger guarantees. With RLS:

- The application DB role must be subject to the defined policies; verify no roles have RLS bypass privileges.
- Tenant context must be set cleanly **within the transaction/connection scope**, never leaking across requests in a connection pool.
- Queries/updates must still bind parameters to prevent SQL injection.
- Direct SQL access paths must be tested, not only Hibernate filters.

RLS can catch a repository that forgot a tenant predicate, yet misconfigured policies, roles, or connection contexts also create vulnerabilities. **Never treat a technology name as proof of security.**

## 12. Performance and filter correctness

A syntactically valid filter can still cause operational damage:

1. **N+1 queries:** querying a list of entities and lazy-loading associations per row can fire many queries. When filtering across associations, inspect the actual SQL.
2. **Indexes:** tenant/status/deletedAt conditions and sort orders should be measured on representative data; add appropriate indexes.
3. **Pagination:** `setMaxResults` does not make a query cheap if joins/aggregates/sorts are heavy. `ORDER BY` needs a tie-breaker for stable ordering.
4. **Count queries:** endpoints returning `totalCount` must count over the exact same tenant/soft-delete scope as the list; otherwise counts leak statistics or break pagination.
5. **Fetch joins and pagination:** collection fetch joins can cause ORMs to paginate unexpectedly; inspect actual SQL and framework warnings.
6. **Caching:** if caches are shared across tenants or lack scope keys, test to prevent leaking objects/collections loaded in another context.
7. **Auditing/logging:** even when responses are filtered, never log or emit events containing out-of-scope entities.
8. **Query timeouts/quotas:** filters do not replace resource bounds, especially for fuzzy searches, exports, or large datasets.

If an API returns `Page<Invoice>`, both the items query and the total-count query must share **the exact same scope conditions**. Never filter `items` in memory after fetching while keeping a system-wide `totalCount`.

## 13. Complete endpoint design example

Suppose `GET /api/invoices?status=OPEN&sort=newest` returns invoices for the current tenant, excluding soft-deleted records.

### Contract

| Value | Source | Control |
|---|---|---|
| `tenantId` | Server-verified identity/context | Verify tenant membership and access scope. |
| `status` | Client query string | Enum like `OPEN`, `PAID`, `OVERDUE`; check if role may read that status. |
| `sort` | Client query string | Only `newest` or `total_asc`, mapped to fixed HQL. |
| `limit` | Server or validated client integer | Integer in range, e.g. 1–50. |
| `deletedAt` | Entity column | Server-enforced soft-delete condition. |

### Illustrative HQL code

```java
public List<Invoice> listInvoices(
    Session session,
    String verifiedTenantId,
    InvoiceStatus status,
    SortMode sort,
    int limit
) {
    if (verifiedTenantId == null || verifiedTenantId.isBlank()) {
        throw new IllegalArgumentException("Missing verified tenant");
    }
    if (limit < 1 || limit > 50) {
        throw new IllegalArgumentException("Invalid limit");
    }

    String order = switch (sort) {
        case NEWEST -> "i.createdAt desc, i.id desc";
        case TOTAL_ASC -> "i.totalCents asc, i.id asc";
    };

    String hql = "select i from Invoice i " +
        "where i.tenantId = :tenantId " +
        "and i.deletedAt is null " +
        "and i.status = :status " +
        "order by " + order;

    return session.createQuery(hql, Invoice.class)
        .setParameter("tenantId", verifiedTenantId)
        .setParameter("status", status)
        .setMaxResults(limit)
        .getResultList();
}
```

This code puts the tenant condition directly in HQL, so it does not depend on whether `@Filter` was enabled. It does not by itself check `invoice:read` or per-invoice permissions; middleware/service layers remain responsible for those checks. `status` must already be a validated enum before calling this method.

**Why still learn `@Filter`?** In systems with many repositories, a session filter reduces repeated predicates and human oversight. Yet explicit queries on high-security APIs, paired with data policies and tests, often yield easier-to-audit boundaries. The choice depends on architecture and deployed Hibernate version semantics.

## 14. Common mistakes

### 14.1. Enabling a filter on one session, querying on another

A service enables `tenantScope` on session A, yet the repository opens session B. Queries on B lack A's enabled filter. Avoid implicit sessions with unclear lifecycles; confirm the exact session/transaction used by repositories.

### 14.2. Forgetting to enable the filter on an endpoint

If a filter is off by default, a code path querying before enabling can read wider than intended. For mandatory security bounds, design to **fail closed** when tenant context is missing and include explicit predicates/guards at access points.

### 14.3. Loading entities by ID and trusting the filter

Load-by-ID, caches, and persistence contexts have different semantics from standard queries in certain configs/versions. Never claim "enabling `@Filter` = all `find(id)` calls are safe." Use explicit tenant/ownership predicates or APIs with verified guarantees tested on the real runtime.

### 14.4. Letting administrators disable all filters without controls

Someone managing catalogs may not be authorized to view every tenant's data. Cross-scope operations need dedicated APIs, roles, auditing, and confirmation mechanisms; avoid letting arbitrary code turn off isolation layers.

### 14.5. Stored data concatenated into HQL

`savedSearch.getWhereExpression()`, `entity.getSortColumn()`, or `storedRule.getQuery()` may have originated from earlier user input. Concatenating them directly into HQL creates a **second-order injection** path. Store structured configs; construct queries in code and bind values.

### 14.6. Filtering a `List` in Java after loading all entities

`findAll()` followed by `stream().filter(i -> sameTenant(i))` is not tenant isolation. Unauthorized data enters application memory, risking logging, caching, counting, or exposure in other tasks. Filter inside the database/query and enforce permissions.

### 14.7. Trusting the ORM to automatically stop all SQL injection

`createNativeQuery`, concatenated HQL text, `raw` expressions, and stored procedures building dynamic SQL can still harbor injection. Review **where values enter query syntax** rather than stopping at the word "ORM."

### 14.8. Omitting soft-delete or authorization checks during updates

Invoice lists may hide soft-deleted records, yet an update-by-ID command omits `deletedAt`, `tenantId`, or current status. As a result, the API can mutate records that should not be accessible. Enforce proper conditions in mutations and guard transactions.

## 15. Testing stored entity filters

Tests must cover **in-scope data, out-of-scope data, and alternative access paths**.

| Case | Setup or request | Expectation |
|---|---|---|
| Valid entity | Tenant A reads non-deleted invoice A | Returns accurate status/permission results. |
| Cross-tenant | Tenant A knows tenant B's invoice ID | Cannot retrieve B's data. |
| Filter not enabled | Repository uses unenabled session | Leaks no data if tenant scope is mandatory. |
| Wrong filter parameter | `tenantId` unset or invalid | Fails closed, never reads another tenant. |
| Load-by-ID | `find/get(id)` or reference access | Leaks no out-of-scope entity; test exact Hibernate version. |
| Lazy associations | Load invoice details and line items | Associations expose no unauthorized records. |
| Persistence context | Entity loaded before filter enabled/changed | Never treat late filter enabling as revoking access. |
| Second-level cache | Same ID/scope across tenants or sessions | Leaks no out-of-scope entities or collections. |
| Native SQL | Report calling JDBC/Hibernate native query | Has dedicated tenant/permission conditions and bound params. |
| Bulk mutation | Update/delete invoice by ID | Modifies no other-tenant/deleted records; checks affected rows. |
| Soft delete | Record with `deletedAt != null` | Absent from standard read APIs. |
| Saved search | Filter saved from old version or another user | Revalidates schema and permissions; never runs raw HQL. |
| HQL-like string | `reference` contains quotes/special chars | Bound as data, never alters query structure. |
| Non-allowlisted sort | Client submits arbitrary property or HQL fragment | Rejected, never used in `ORDER BY`. |
| Count/pagination | List properly scoped, total count broad | Total count obeys same scope; leaks no stats. |
| Async/background job | Worker opens its own session | Tenant/service scope verified and enforced. |
| Action permissions | User can view but not approve | Cannot update state despite reading entity. |

### Designing a two-tenant integration test

1. Seed test data for tenants A and B, each with active invoices, soft-deleted invoices, and varied statuses.
2. Call the list endpoint as identity A; verify no invoice B appears in **items** or **totalCount**.
3. Call the detail API with B's ID as identity A; inspect both response and logs/events, not just HTTP status.
4. Test `Session.find`, native queries, association queries, and bulk updates directly if the codebase has those paths.
5. Test connection/session reuse across the application lifecycle to avoid leaking filters or tenant context between requests.
6. Save a filter with special characters, reload, and execute it; confirm values are bound and never become HQL syntax.
7. Inspect DB state and side effects: rejected mutations leave records untouched before returning errors.
8. If using RLS, test the application role's DB privileges and behavior when tenant context is unset.

### Testing real queries and bindings

In test environments, collect **SQL text or HQL source** and bound parameter metadata (without logging secrets) to verify:

- Sensitive read queries all carry tenant/ownership predicates or proven RLS.
- Values from requests and saved configurations remain in parameters, absent from query syntax.
- Filter conditions hold across the deployed Hibernate version and access APIs.
- No client-controlled `ORDER BY`, `WHERE` fragments, or property names exist.

Unit testing a repository method is helpful, yet **integration tests on real Hibernate and a real database** confirm filter, join, cache, and mutation behavior.

## 16. Practice exercise: multi-tenant invoice management page

An application using Hibernate configures:

```java
session.enableFilter("tenantScope")
       .setParameter("tenantId", currentTenantId);
```

The development team assumes every entity is now safe. However:

- The list endpoint uses HQL and returns invoices for the right tenant.
- The detail endpoint uses `session.find(Invoice.class, id)`.
- A report uses `createNativeQuery` and concatenates conditions from a saved filter.
- A sync job invokes a bulk update by ID without a tenant condition.
- An admin dashboard displays the system-wide invoice count to tenant users.

**Questions:**

1. Which paths can bypass the enabled filter mechanism, and why?
2. At which step does the saved filter introduce injection risk?
3. How should tenant checks be designed for load-by-ID and bulk updates?
4. Can the system-wide invoice count be used as `totalCount` for a tenant page?
5. If the filter is enabled properly, yet a user in the same tenant lacks approval permission, what must the approve endpoint check?
6. Which tests should be added before concluding tenant isolation is enforced?

**Solution hints:** do not assume filters cover `find`/caches, native SQL, bulk mutations, or other sessions; use explicit tenant/authorization predicates and verify at runtime. Saved filters must store schema-bound data and bind parameters rather than running raw expressions from the database. Total counts must also enforce tenant and soft-delete conditions. Approval permissions require separate checks; test across multiple tenants, soft deletes, associations, caches, bulk ops, async paths, counts, and action permissions.

## 17. Code review checklist

- [ ] Entity filtering has a clear contract: tenant, owner, status, soft delete, and business permissions.
- [ ] Inputs, including saved searches, are parsed/validated against the current schema.
- [ ] HQL/JPQL uses named bind parameters; no raw values are concatenated into HQL source.
- [ ] Entity names, properties, operators, and sorts are selected solely from allowlists/fixed mappings.
- [ ] If using Hibernate `@Filter`, `@FilterDef`, conditions, parameters, and `Session` lifecycle are verified.
- [ ] Mandatory filters are enabled on the exact session before querying; missing identity/tenant fails closed.
- [ ] `find/get` by ID, lazy associations/collections, persistence context, second-level cache, and query cache are audited.
- [ ] Native SQL, bulk updates/deletes, reporting, exports, and jobs have dedicated tenant/authorization policies.
- [ ] Soft deletes are not omitted in detail, update, count, or association queries.
- [ ] Action/resource authentication and authorization are not replaced by filters.
- [ ] The system never loads unauthorized records into memory before filtering in Java.
- [ ] Saved filters store only structured choices, never arbitrary HQL/SQL for execution.
- [ ] Queries enforce size limits, deterministic ordering, identically scoped counts, timeouts, and appropriate indexes.
- [ ] Tests cover at least two tenants, differing roles, caches, fresh sessions, jobs, and mutations.
- [ ] If RLS is present, application roles, transaction contexts, and connection pools are audited against bypasses or tenant leaks.

## Key takeaways

**Stored entity filters help applications query only persisted entities matching context and business rules.** In Hibernate/HQL, filtering can be implemented via explicit queries, Criteria API, or `Session`-scoped `@Filter`. However, **entity filtering does not automatically equal authorization**; `@Filter` cannot be assumed to cover every load/query/mutation path, and previously saved database records can still become **second-order injection** inputs. Keep HQL syntax server-managed, bind values, verify tenant/owner/action permissions, handle soft deletes consistently, and test on real Hibernate and database instances.
