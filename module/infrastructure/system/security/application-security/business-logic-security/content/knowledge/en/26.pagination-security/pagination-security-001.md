# Pagination ownership filter — Filtering ownership during pagination

## 1. Pagination must occur within the permitted dataset

In the **Pagination Security** chapter of Business Logic Security, a pagination ownership filter restricts the set of objects according to the caller's ownership or granted relationship before determining the page of data to return.

An endpoint that returns ten rows at a time is not inherently safer than an endpoint that returns the entire list. Without permission conditions, the caller can iterate through pages one by one to collect other people's orders. If the content is filtered but `totalElements` still counts the entire system, the API can still leak out-of-scope information.

In this module, the goal is to protect business rules: who can see which order, who has permission to act on that order, and which conditions must be checked when submitting for approval or changing prices. A paginated list is an object access path that needs protection just like a detail API; it is not a presentation layer sitting outside the authorization system.

After this lesson, learners can:

- Define the permitted dataset before applying pagination.
- Detect post-`LIMIT`/`OFFSET` permission filtering bugs and out-of-scope counting bugs.
- Write Spring Data JPA queries with the same permission conditions for both content and count.
- Protect continuation paths via cursors, caches, and detail-loading queries.
- Test both privacy and the ability to traverse the complete valid list.

## 2. Ownership is a business policy, not just a field from the client

### 2.1. Identify the ownership relationship accurately

An order may have `createdBy`, `ownerId`, `accountId`, and `tenantId`. They do not necessarily have the same meaning:

| Attribute | Possible meaning | What must not be inferred automatically |
| --- | --- | --- |
| `createdBy` | User who created the record | Always retains view permission after handoff |
| `ownerId` | Current responsible user | Has permission to perform all actions |
| `accountId` | Associated business account | Every tenant member is allowed to view |
| `tenantId` | Organizational boundary | Sufficient to replace intra-tenant permission checks |

This lesson uses a simple contract for `/me/orders`: an active caller in tenant T may only list non-soft-deleted orders whose `ownerId` is themselves within T. The identity and tenant are taken from the server-authenticated context.

This is an illustrative policy, not a requirement that every system must allow only owners to read. If sharing, approval assignment, or managerial permissions exist, model them as explicit permission branches. Do not replace them with a `showAll=true` field that the client toggles on its own.

### 2.2. Distinguish read permission from command execution permission

Someone who can view an order is not necessarily allowed to edit prices, submit for approval, or approve. The list of "viewable orders" must not be used directly as the set of "approvable orders". When a user selects an ID from a page and submits a command, the server still re-verifies the action, object, tenant, state, and version at write time.

[OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) emphasizes checking permission to perform an action on an object when the application uses an ID from the client. For lists, apply the same mindset to the objects that the query can return, rather than only protecting single-ID APIs.

## 3. Example: why is filtering after fetching a page wrong?

Suppose orders are sorted by creation time descending. The short IDs below are only used to illustrate order:

| Order | ID | Tenant | Owner | Status |
| --- | --- | --- | --- | --- |
| 1 | O-100 | A | Lan | PENDING |
| 2 | O-099 | B | Đức | PENDING |
| 3 | O-098 | A | Minh | PENDING |
| 4 | O-097 | A | Lan | DRAFT |
| 5 | O-096 | B | Đức | DRAFT |
| 6 | O-095 | A | Lan | PENDING |
| 7 | O-094 | A | Minh | PENDING |
| 8 | O-093 | A | Lan | DRAFT |

Lan belongs to tenant A. With a page size of 2 and no status filter, the `/me/orders` contract must give Lan:

```text
Page 0: O-100, O-097
Page 1: O-095, O-093
Total permitted elements: 4
```

The wrong approach:

```java
Page<Order> rawPage = repository.findAll(pageable);
List<Order> visible = rawPage.getContent().stream()
    .filter(order -> order.ownerId().equals(actor.id()))
    .toList();
```

The first global page only contains O-100 and O-099, so after filtering only O-100 remains. Subsequent pages may be incomplete or empty even though Lan still has orders further down. If the metadata of `rawPage` is kept, the total could be 8, leaking the count of other users' orders. The code snippet also fails to check the tenant.

Changing it to filter both tenant and owner after fetching a page still does not restore the intended pagination semantics. The problem is that `OFFSET` is counting within a broader set than the set the caller is permitted to browse.

The rule to maintain is:

```text
Valid set = tenant condition
            AND object permission condition
            AND client's permitted business filters

Page = a slice in a stable ordering of the valid set
```

"Filtering before pagination" refers to the semantics of the result; it does not force the database to evaluate every expression in one exact physical order. The query planner can still choose an equivalent execution plan.

## 4. Placing the permission scope inside the query

### 4.1. Query for an own-orders-only contract

SQL example using bound parameters:

```sql
SELECT o.id, o.reference, o.status, o.created_at
FROM purchase_order o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.owner_id = :trusted_actor_id
  AND o.deleted = false
  AND (:requested_status IS NULL OR o.status = :requested_status)
ORDER BY o.created_at DESC, o.id DESC
LIMIT :page_size
OFFSET :offset;
```

`trusted_tenant_id` and `trusted_actor_id` are determined by the server. `requested_status` is an additional filter and must not replace or remove permission conditions. The size and offset parameters must also be validated before being sent to the database.

An order without an owner does not automatically become a public order. Under this contract, it does not belong to the caller's list. If the business requires public resources or an unassigned queue, a corresponding endpoint/policy is needed.

### 4.2. Client filters may only narrow the permitted scope

A query builder should keep two parts separate in responsibility:

```text
securityPredicate = tenant AND permissionForCurrentActor
businessPredicate = status AND timeRange AND allowedSearchTerms
finalPredicate = securityPredicate AND businessPredicate
```

Do not build `finalPredicate` by letting the client supply an expression that can override `ownerId` or append an `OR` outside the security scope.

Buggy example:

```sql
WHERE o.tenant_id = :tenant_id
  AND o.owner_id = :actor_id
   OR o.status = :status;
```

The status condition can expand the results outside both the owner and the tenant. Parentheses must accurately reflect the policy semantics, not merely make the SQL look easier to read.

### 4.3. When sharing or assignment is allowed

If the policy allows the owner or a user granted read permission, the expression can take the form:

```sql
WHERE o.tenant_id = :tenant_id
  AND o.deleted = false
  AND (
    o.owner_id = :actor_id
    OR EXISTS (
      SELECT 1
      FROM order_read_grant g
      WHERE g.tenant_id = o.tenant_id
        AND g.order_id = o.id
        AND g.actor_id = :actor_id
        AND g.revoked = false
    )
  )
```

This is a different policy from the own-orders-only `/me/orders` in the main example. If a grant has an expiration time, action type, or status condition, the query must express all of those conditions.

`EXISTS` prevents a single order from being multiplied into multiple rows when multiple grants match. If a join is used, ensure that both results and count accurately count orders, not the number of grant relationships. Arbitrarily adding `DISTINCT` only to the content query can still leave the count wrong.

## 5. Count, hasNext, and metadata also belong to the permission scope

### 5.1. Count must count the same valid set

For the example contract, the corresponding count is:

```sql
SELECT COUNT(*)
FROM purchase_order o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.owner_id = :trusted_actor_id
  AND o.deleted = false
  AND (:requested_status IS NULL OR o.status = :requested_status);
```

If Lan filters by PENDING, the result must be 2 in the fixture above. Do not use a tenant-wide or table-wide count and attach it to an owner-filtered page.

Parts that are easily forgotten include `totalPages`, totals by status, search facets, hidden item counts, total amounts, and last-page links. Under a contract listing only owned orders, they must also be computed over the permitted scope. A separate permission for aggregate reporting, if any, must be explicitly designed and exposed rather than accidentally appearing through personal list metadata.

### 5.2. Exact count can be omitted, but permission control cannot

If the UI only needs to know whether there is a next page, you can fetch up to `size + 1` rows from the **valid set**. Return at most `size` rows and use the extra row to determine `hasNext`.

Do not fetch an arbitrary extra row from the global set and use its existence to signal more data. Doing so can both leak out-of-scope objects and cause the caller to continue to pages that have no permitted data.

Spring Data distinguishes between `Page`, which has total metadata, and `Slice`, which primarily serves to indicate whether a next slice exists. See [Spring Data JPA — Paging, Iterating Large Results, Sorting & Limiting](https://docs.spring.io/spring-data/jpa/reference/repositories/query-methods-details.html#repositories.special-parameters). Whichever type is chosen, the permission predicate must still be correct.

### 5.3. Data consistency differs from policy consistency

Content and count may be fetched using two queries. When data changes concurrently, the total may drift slightly from the content even though both apply the exact same policy correctly.

For example, PostgreSQL in Read Committed may use different snapshots for statements within the same transaction. This is a characteristic to consider when defining the response contract, per [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

If the count is required to match the page at the exact same snapshot, design the appropriate transaction/isolation or query. `@Transactional(readOnly = true)` does not automatically turn every configuration into a single unified snapshot. Conversely, a count missing the owner condition is a permission bug and cannot be explained away by concurrent data changes.

## 6. Java illustration with Spring Data JPA

The example below uses Java with support for records and text blocks. The `PurchaseOrder` entity has the attributes `tenantId`, `ownerId`, `deleted`, `status`, `createdAt`, `id`, and `reference`. Domain types, authentication, and exceptions must be implemented according to the application.

The DTO contains only fields permitted to be displayed:

```java
package com.example.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderSummary(
    UUID id,
    String reference,
    OrderStatus status,
    Instant createdAt
) {}
```

The repository queries both data and count within the same scope:

```java
public interface OwnedOrderQuery extends Repository<PurchaseOrder, UUID> {
    @Query(
        value = """
            select new com.example.orders.OrderSummary(
                o.id, o.reference, o.status, o.createdAt)
            from PurchaseOrder o
            where o.tenantId = :tenantId
              and o.ownerId = :actorId
              and o.deleted = false
              and (:state is null or o.status = :state)
            """,
        countQuery = """
            select count(o)
            from PurchaseOrder o
            where o.tenantId = :tenantId
              and o.ownerId = :actorId
              and o.deleted = false
              and (:state is null or o.status = :state)
            """
    )
    Page<OrderSummary> findOwned(
        @Param("tenantId") UUID tenantId,
        @Param("actorId") UUID actorId,
        @Param("state") OrderStatus state,
        Pageable pageable
    );
}
```

Spring Data JPA supports declaring queries with `@Query`, including providing a count query for pagination. The official documentation is at [Spring Data JPA — JPA Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

The service establishes the scope and pagination bounds on the server side:

```java
@Service
public class MyOrderService {
    private final CurrentActor currentActor;
    private final OwnedOrderQuery queries;

    public MyOrderService(CurrentActor currentActor, OwnedOrderQuery queries) {
        this.currentActor = currentActor;
        this.queries = queries;
    }

    @Transactional(readOnly = true)
    public Page<OrderSummary> list(OrderStatus state, int page, int size) {
        Actor actor = currentActor.requireActiveTenantActor();
        actor.requireCapability("ORDER_LIST_OWN");

        if (page < 0 || page > 1_000 || size < 1 || size > 100) {
            throw new InvalidPaginationException();
        }

        Pageable safePage = PageRequest.of(
            page,
            size,
            Sort.by(Sort.Direction.DESC, "createdAt", "id")
        );
        return queries.findOwned(actor.tenantId(), actor.id(), state, safePage);
    }
}
```

Key points to maintain when applying the example:

- The service does not accept an arbitrary `actorId` or `tenantId` from the query string to replace the authenticated identity.
- `requireActiveTenantActor` must verify the account and active permission in the selected tenant. Missing context must be rejected, not fall back to a query without a permission predicate.
- The page number and size limits here are illustrative choices. The application needs to choose levels appropriate for query cost and UX.
- The sort is fixed by the server. If the client is allowed to choose the sort, map from a set of permitted fields; do not concatenate SQL expressions or allow access to arbitrary sensitive fields.
- The repository is an internal component of the service; do not expose it directly as an endpoint bypassing the step of building trusted context.
- Projections help avoid serializing entities with lazy relationships or unnecessary sensitive fields. Permission to read a row does not automatically grant permission to read every field of that row.
- Do not replace a validated `Pageable` with `Pageable.unpaged()` when parsing fails. Input errors need a clear outcome, not an expansion of the returned data volume.

If the policy is extended to owner or shared users, the content predicate, count, and all detail-loading paths must be updated synchronously. Scope construction should be centralized in a testable component to reduce the risk of them drifting apart.

## 7. Stable ordering, offset, and cursor

### 7.1. Add a tie-breaker key when sort values collide

`ORDER BY created_at DESC` does not uniquely determine order if multiple orders have the same creation time. Add a unique key such as `id` as a tie-breaker:

```sql
ORDER BY o.created_at DESC, o.id DESC
```

PostgreSQL notes that `LIMIT`/`OFFSET` requires a predictable ordering and that large offsets can incur work processing the skipped rows. See [PostgreSQL — LIMIT and OFFSET](https://www.postgresql.org/docs/18/queries-limit.html).

Stable ordering helps test completeness and avoid duplicates due to ties, but it does not automatically protect ownership. A very stably sorted query can still return other people's data if the permission predicate is missing.

### 7.2. Keyset must still apply ownership on every request

With a non-null pair of keys `created_at` and `id`, both descending, the continuation condition can be:

```sql
AND (
  o.created_at < :last_created_at
  OR (o.created_at = :last_created_at AND o.id < :last_id)
)
ORDER BY o.created_at DESC, o.id DESC
LIMIT :size_plus_one;
```

This clause is combined via `AND` into a query that already includes the tenant, owner, and business filters. Do not use a cursor to go straight to a table-wide query lacking permissions.

If there is an extra row, the next cursor points from the last row **returned to the client**, rather than using the extra row as the anchor and accidentally skipping it. For different data types, nulls, or sort directions, the comparison expression must also change accordingly.

In this lesson's contract, `totalElements`, if present, is the total of the permitted set after business filters, not the remaining count after the cursor anchor. Clearly define this difference so a semantically incorrect count is not attached to the response.

### 7.3. A continuation token is not an authorization credential

Google AIP-158 describes a page token as used only to indicate the continuation position, not to grant access to resources; requests carrying a token must still undergo permission checks. See [AIP-158 — Pagination](https://google.aip.dev/158).

In the application's design, a server-side cursor record or token should bind to the elements that must stay fixed, for example:

```text
endpoint / list type
tenant and actor or corresponding access scope
normalized filters and sort order
continuation anchor
token format version and expiration
policy epoch if the revocation mechanism uses it
```

This is a design choice to prevent misusing cursors across contexts, not a claim that every API must have these exact fields.

A token can be a random reference to server-side state or a structure protected by a library-implemented cryptographic mechanism. Plain Base64 neither prevents tampering nor hides content. Signatures/MACs protect integrity but do not make the payload secret; avoid putting sensitive information in parts the client can read.

Even with a valid token, the next query still applies current permissions according to the contract. Do not accept `ownerId` inside the token and use it in place of the current actor without verification. Lan's token must not turn Minh's request into a request carrying Lan's permissions.

## 8. Ownership changing between pages

Suppose Lan reads the first page and then an unread order is handed over to Minh. In a list model based on current permissions, the next-page request must not return that order to Lan just because the cursor was created before the handoff.

There are three issues to separate:

| Issue | Example | How to define the contract |
| --- | --- | --- |
| Permission change | Order changes owner or grant is revoked | Evaluate current permissions or an explicitly designed permission snapshot mechanism |
| Dataset change | New order added, old order deleted | Allow page drift or provide a data snapshot |
| Sort key change | Updating a field currently used as the anchor | Choose a stable key or accept/manage duplicates and omissions per the contract |

Keyset reduces some offset-shift issues, but does not automatically create an immutable snapshot for the entire traversal. Conversely, an ID-list snapshot does not by default freeze read permissions for those IDs forever.

If the product needs to export a report at a point in time, separately define permission to create the snapshot, permission to download content, and how permission revocation is handled. Do not hold a database transaction open across multiple user interactions merely to keep a list static without considering cost and lifecycle.

Data that a user already legitimately downloaded before revocation cannot be "revoked from memory" simply by changing a cursor. What needs protection are new responses and new accesses according to system policy.

## 9. Do not let caches, subqueries, and relationships lose scope

### 9.1. Cache pages with the right context

A cache using only keys like `orders:page:0` or `tenant:A:page:0` can serve Lan's page to Minh. The key must reflect the factors that alter the permitted set and returned projection: tenant, actor/permission scope, filters, sort, page position, and necessary policy version.

Including the actor in the key still does not solve the case where that actor's own permissions were just revoked. An invalidation, versioning, or permission re-evaluation mechanism is needed per system requirements. An unexpired TTL does not by itself authorize continuing to serve data past the revocation point promised by the product.

Check both internal caches and gateway caches if present. Do not test only the cache-miss path, because common bugs appear on subsequent reads after another actor has warmed the cache.

### 9.2. Paginating IDs then loading entities must preserve permissions

Some systems fetch a page of IDs first and then query details with `WHERE id IN (...)`. The selected ID set must be a valid set, and the detail-loading step must preserve the scope and corresponding policy.

This is especially important when permissions can change between the two steps or the ID source is an eventually consistent search index. Do not treat an ID coming from an index/cache as proof of permission. If the final step filters out objects due to recently changed permissions, handle metadata and continuation according to the contract without leaking hidden counts or info.

For policies that can only be evaluated at an external service, it may be necessary to scan candidates in batches to collect enough valid objects. That design needs its own scan budget, progress cursor, and metadata semantics. Do not fetch one page of candidates, filter in Java, and pretend it is a full page of the permitted set.

### 9.3. Child relationships and parent paths still require checks

For `/accounts/{accountId}/orders`, check permission for the account in the path and constrain the order to belong to that exact account, within the permitted tenant. The `accountId` field must not remove tenant or membership conditions.

When serializing order rows, related data such as internal notes, supplier quotes, or payment accounts also need corresponding read policies. Filtering the order table's owner does not automatically grant read permission to every joined or fetched relationship.

### 9.4. Row-level security is a supporting layer

If using PostgreSQL RLS, check the actual connection role and applied policies. Table owners, superusers, or roles with RLS bypass privileges can produce unexpected results; the documentation describes these cases in [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/18/ddl-rowsecurity.html).

If passing tenant/actor via connection state, manage lifecycle properly when the connection pool reuses connections. Do not let the previous request's context affect the next request. RLS also does not replace cache design or write-API permission decisions.

## 10. Performance must not be traded for dropping permission filters

A properly indexed query usually makes applying ownership before pagination inexpensive. For the owner-only contract and sort above, consider indexing by tenant, owner, timestamp, and ID; soft-delete conditions also affect index selection.

PostgreSQL example to illustrate design direction:

```sql
CREATE INDEX ix_order_owned_page
ON purchase_order (tenant_id, owner_id, created_at DESC, id DESC)
WHERE deleted = false;
```

Indexes must be evaluated against real data, filters, and query plans. An index is not an authorization policy: a SQL statement missing owner remains unprotected even if the index includes owner.

Operational limits to set include page size, maximum offset if using offset, supported sorts/filters, query timeout, and usage per actor/tenant. Exact count over a large set can be expensive; `Slice` or cursor can be chosen while keeping the right scope.

Do not fix a slow query by dropping the permission predicate, switching to `findAll()` and filtering partially in memory, or letting `size=0` mean "return all" without a separate contract and permission.

## 11. Testing ownership across the entire traversal

### 11.1. The oracle must be independent of the query under test

Use a fixture with at least two tenants, two owners in the same tenant, interleaved data along the sort order, multiple records sharing the same creation timestamp, and multiple statuses. The correct ID set must be known from the fixture data, not computed using the very policy/query function under test.

With the static data from the example, Lan's oracle is:

```text
No status filter:
  ID set = {O-100, O-097, O-095, O-093}
  totalElements = 4
  size = 2 → two non-empty pages, no duplicate IDs

PENDING filter:
  ID set = {O-100, O-095}
  totalElements = 2
```

Checking only "every present row belongs to Lan" is insufficient. An implementation returning an empty array for every request also satisfies that assertion. Completeness of the permitted set under static data conditions must also be verified.

### 11.2. Test harness for traversing all pages

JUnit/AssertJ structural example; `client` and `fixture` are test harnesses that must be implemented against the real application:

```java
@Test
void traversesExactlyTheOwnedOrders() {
    Fixture fx = fixture.interleavedOwnersAndTenants();
    Set<UUID> expected = fx.lanOwnedOrderIds();
    Set<UUID> seen = new HashSet<>();
    int pageNumber = 0;
    OrderPage page;

    do {
        page = client.listMyOrders(fx.lanSession(), pageNumber, 2);
        assertThat(page.totalElements()).isEqualTo(expected.size());
        assertThat(page.items()).hasSizeLessThanOrEqualTo(2);

        for (OrderSummary row : page.items()) {
            assertThat(expected).contains(row.id());
            assertThat(seen.add(row.id())).isTrue();
        }
        pageNumber++;
        assertThat(pageNumber).isLessThan(10);
    } while (page.hasNext());

    assertThat(seen).containsExactlyInAnyOrderElementsOf(expected);
}
```

The loop bound helps the test catch an incorrect `hasNext` or a non-advancing cursor. With a deterministic fixture, add assertions for the expected order and size of each page to catch incomplete pages caused by post-filtering.

The harness must go through real authentication, service, and persistence layers as appropriate for the test goal. A mock repository pre-configured to return the right data does not prove the ownership query is correct. The `Fixture` and `OrderPage` records are illustrative types only; they are not built-in JUnit or Spring APIs.

### 11.3. Attack and regression matrix

| Case | Request or data modification | Oracle |
| --- | --- | --- |
| Change owner | Send Minh's `ownerId` to personal API | Does not expand to Minh's orders; handles out-of-contract field clearly |
| Change tenant | Select a tenant where Lan is not a member | Rejected, no fallback to broad query |
| Interleaved tenants and owners | Place forbidden rows at start, middle, end of global page | Pages of the valid set remain complete |
| Status filter | PENDING, DRAFT, omitted state | Content, total, and hasNext share the same scope |
| Metadata | Add many orders to another tenant | Personal content and metadata do not disclose that change |
| Ties | Multiple orders with the same createdAt | Stable ordering, no duplicates or missing rows on static fixture |
| Swap cursor | Use Lan's token for Minh | Does not receive data under Lan's permissions |
| Tamper token | Modify anchor, filter, or token payload | Invalid token handled per contract; permission predicate not bypassed |
| Revoke permission | Change owner after first page then request next | Does not return out-of-permission objects under the chosen model |
| Cache hit | Lan reads then Minh calls the same URL | Does not receive Lan's page or metadata |
| Two-step detail load | Permission changes between ID fetch and hydration | Does not leak fields of lost-permission objects per contract |
| Boundary parameters | Negative page, oversized size, unsupported sort | Bounded/rejected, never converted to unpaged |
| Shared relationship | Two valid grants for the same order | Single order is not multiplied into two items or two count entries |
| Read state | Traverse all pages and retry GET | Does not submit for approval, lock prices, reserve stock, or emit business commands |

For the metadata case, compare meaningful components in the contract: returned IDs, totals, and whether there is a next page. Do not assert strict string equality on two tokens if tokens carry different nonces or issuance times. Do not conclude all timing inference channels are eliminated from a single case of adding out-of-tenant data.

For permission revocation or race cases, coordinate the point of change with a controlled test harness. Assertions about exact totals and no missing rows must run on static fixtures or contract-compliant snapshots; do not mix them with mutating-data tests without defining the observation point.

## 12. Connection to downstream business commands behind the list

Suppose the UI displays an "Approve all results" button after filtering the list. The following conditions still need protection:

1. The viewable list may be broader than the approvable scope.
2. Permissions and statuses may change after the page is loaded.
3. A cursor only describes a read position, not a write-authorization manifest.
4. The client can inject IDs that never appeared in the UI.
5. Current prices, approver, and version must be resolved or re-verified at the write command.

If the server creates a selection manifest for a bulk operation, the manifest must bind the actor, tenant, action, and a meaningful selection set. Upon execution, re-apply policy per the chosen permission model and protect per-object/group-wide invariants. Do not use a personal pagination query as sole proof that an approval command is authorized.

## 13. Practice exercise

A system has the following processing logic:

```text
1. Receive ownerId, page, and size from the query string.
2. Call findAll(pageable).
3. Filter content by ownerId in Java.
4. Keep totalElements from the initial result.
5. Cache using key tenantId + page + size.
6. When a cursor is present, skip the permission check because the token was server-generated.
```

Redesign this for the contract "users only view orders currently belonging to them in the active tenant":

- Identify the trusted source of actor and tenant, and how client-sent `ownerId` should be handled.
- Write predicates that are semantically shared for content and count, with an optional status filter.
- Choose a uniquely ordered sort and appropriate page/size bounds.
- Design the cache key and reaction mechanism when owner changes or permissions are revoked.
- Design a cursor that does not replace authorization and does not leak sensitive data.
- Create an interleaved fixture to prove no unauthorized data appears, no valid data is missing, and no out-of-scope total is leaked.

A proper ownership filter keeps content, metadata, and all continuation paths operating strictly within the authorized object set, while never turning read results into permission to execute business commands.
