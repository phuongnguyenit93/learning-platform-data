# Stable Ordering When Multiple Records Share the Same Value

An order list sorted by `createdAt DESC` can still change order among orders with the same creation timestamp. When adding pagination or result limits, that ambiguity can cause a caller to see a record twice or skip a record, even when no business rule changed the order.

In the **Sorting** chapter of **SPRING_DATA_COMMONS**, this lesson explains how to create a fully deterministic order using multiple keys, implement it with `Sort` and derived method names, and verify behavior when primary values collide. Distinguish this goal from creating a consistent snapshot while data is changing.

## 1. Sorting by one property may not determine the full order

Suppose three orders have the same creation timestamp:

| id | createdAt |
| --- | --- |
| `41` | `2026-11-25T10:00:00Z` |
| `42` | `2026-11-25T10:00:00Z` |
| `43` | `2026-11-25T10:00:00Z` |

The requirement:

```text
ORDER BY createdAt DESC
```

only states that orders with later timestamps must appear before orders with earlier timestamps. It does not say what relative order `41`, `42`, `43` must have.

All of the following results are consistent with that requirement:

```text
41, 42, 43
43, 41, 42
42, 43, 41
```

Do not rely on insertion order, current index structure, or results observed a few times to infer an undeclared contract. Changes to the execution plan, data access path, or store state can change the order within the tied group.

### What does "stable" mean in this lesson?

Here, the goal is **deterministic ordering on the same dataset and comparison rules**: every pair of distinct records can be distinguished by the chosen sort key set.

This concept differs from a "stable sort" of an in-memory algorithm. A stable algorithm preserves the input order of equal elements. If the input order from the store has no contract, preserving that order does not create a deterministic business order.

## 2. Adding a secondary key to distinguish equal values

A common approach is appending a unique identifier at the end of the key set:

```text
createdAt DESC, id DESC
```

How to read it:

1. Compare `createdAt`; larger timestamp comes first.
2. If `createdAt` is equal, compare `id`; larger identifier comes first.

With the table from the previous section, the determined result is:

```text
43, 42, 41
```

The secondary key does not replace the primary key. It is only used when preceding keys have not distinguished two records.

### Conditions for the key set to be sufficiently deterministic

Suppose the results under consideration are distinct entities and `id` is:

- Non-null on persisted entities.
- Unique within the result scope.
- Sortable by the store under its type and mapping.

Then, appending `id` as the final key avoids two distinct entities comparing equal across the entire key set.

The final key does not have to be named `id`. It can be a business key or a set of properties establishing uniqueness, as long as it matches the scope and comparison rules.

### Secondary key direction is a contract choice

Both orders below can break ties within a timestamp group:

```text
createdAt DESC, id DESC
createdAt DESC, id ASC
```

They choose different orders within the equal group. There is no rule that the secondary key must always share the same direction as the primary key. What is necessary is that the application picks one convention clearly and keeps it across pages or throughout the same traversal.

A larger id also does not by itself prove an entity was committed later or is more important. In the example, id simply distinguishes orders sharing the same `createdAt`.

## 3. Example model and dataset

Suppose `PurchaseOrder` has the Java properties:

| Property | Type | Role |
| --- | --- | --- |
| `id` | `Long` | Unique identifier |
| `tenantId` | `String` | Organization scope |
| `status` | `OrderStatus` | Order status |
| `createdAt` | `Instant` | Creation timestamp, assumed non-null |
| `total` | `BigDecimal` | Total amount |

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

The main synchronous examples use **Spring Data JPA** with appropriately mapped entities and infrastructure. `Sort`, `Pageable`, and method metadata are shared abstractions; execution still belongs to the specific module and store.

After filtering for one tenant and status `PAID`, we have the data:

| id | createdAt |
| --- | --- |
| `41` | `2026-11-25T10:00:00Z` |
| `42` | `2026-11-25T10:00:00Z` |
| `43` | `2026-11-25T10:00:00Z` |
| `44` | `2026-11-25T09:50:00Z` |
| `45` | `2026-11-25T09:50:00Z` |
| `46` | `2026-11-25T09:45:00Z` |

The order `createdAt DESC, id DESC` produces:

```text
43, 42, 41, 45, 44, 46
```

With a page size of `2`, on unchanging data:

| Page, zero-based index | id contents |
| --- | --- |
| `0` | `43, 42` |
| `1` | `41, 45` |
| `2` | `44, 46` |

This is a concrete verifiable contract, rather than merely saying "results are sorted."

## 4. Combining Sort in the right priority order

### 4.1. One Sort with multiple Orders

```java
import org.springframework.data.domain.Sort;

Sort order = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));
```

Or combining with `and`:

```java
Sort order = Sort.by(Sort.Direction.DESC, "createdAt")
        .and(Sort.by(Sort.Direction.DESC, "id"));
```

The order of `Order` entries in the object is the priority order. Putting `id` first creates a different request:

```java
Sort order = Sort.by(Sort.Direction.DESC, "id")
        .and(Sort.by(Sort.Direction.DESC, "createdAt"));
```

Because id is already unique, the trailing `createdAt` key virtually loses any tie-breaking role among distinct entities. That is no longer a request prioritizing creation timestamp.

### 4.2. Sort is combined via the return value

The following pattern does not retain the secondary key as the author might think:

```java
Sort order = Sort.by(Sort.Direction.DESC, "createdAt");
order.and(Sort.by(Sort.Direction.DESC, "id"));
```

You must use the object returned from the combination:

```java
order = order.and(Sort.by(Sort.Direction.DESC, "id"));
```

Similarly, two independent assignments do not combine sorts:

```java
Sort order = Sort.by(Sort.Direction.DESC, "createdAt");
order = Sort.by(Sort.Direction.DESC, "id");
```

After this snippet, the variable only holds sort by id. The timestamp key was replaced.

### 4.3. When directions differ, write them explicitly

```java
Sort order = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id"));
```

This style saves readers from guessing whether a trailing direction change applies to the whole key set. Mixed directions are completely valid, provided every sort construction point and downstream query step follows the same convention.

## 5. Applying to repositories and Pageable

Repository example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByTenantIdAndStatus(
            String tenantId,
            OrderStatus status,
            Pageable pageable);
}
```

The caller passes the full key set via `Pageable`:

```java
import org.springframework.data.domain.PageRequest;

Sort order = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));

Page<PurchaseOrder> page = repository.findByTenantIdAndStatus(
        "tenant-a",
        OrderStatus.PAID,
        PageRequest.of(0, 2, order));
```

`Pageable` already contains sort. Do not design a method accepting both `Pageable` and a separate `Sort` parameter to jointly control query ordering under standard mechanisms.

Subsequent pages must preserve the same filters and sort. If the first page uses `createdAt DESC, id DESC` while the next page uses only `createdAt DESC`, the traversal no longer relies on the same ordering contract.

Names like `createdAt`, `id`, and `tenantId` here are mapped Java properties. Do not swap them for physical column names like `created_at` in the `Sort` of a standard JPA entity query.

## 6. Static ordering in method names

If a query always uses the same order, it can be expressed directly in a derived query:

```java
List<PurchaseOrder> findTop5ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId,
        OrderStatus status);
```

The name reads as:

```text
Filter tenantId and status
    -> prioritize larger createdAt
    -> on equal timestamp, prioritize larger id
    -> take at most 5 entities
```

`Top5` is only the limit. `OrderByCreatedAtDescIdDesc` is what determines which group of five entities is prioritized.

If there is only `findTop5By...` without appropriate ordering, do not assume the results are the five newest orders. If there is only `OrderByCreatedAtDesc` without a secondary key, positions within a timestamp-tie group remain underspecified.

### Static and dynamic ordering can combine

With Spring Data JPA derived queries, static sort can precede dynamic sort when both sources are combined. Therefore, do not statically declare `OrderByIdDesc` and expect a dynamic `Sort` on `createdAt` to make timestamp the primary priority.

If the caller needs to decide the entire order, a method without a static `OrderBy` is usually easier to manage. If intentionally combining them, clearly verify priority order and the case where a property appears in both sources.

This is a detail to verify per module; Commons does not force every query declaration source into a single override rule.

## 7. Why missing a secondary key can break pagination

Suppose data does not change, yet the query only sorts by `createdAt DESC`.

One fetch of the first page might observe a valid order:

```text
41, 42, 43, 44, 45, 46
```

Page `0`, size `2`, returns `41, 42`.

A subsequent fetch of the next page might observe a different order that is still valid for the same primary key:

```text
42, 43, 41, 45, 44, 46
```

Page `1` skips the first two positions and returns `41, 45`. The caller has seen `41` again.

The problem does not have to come from newly inserted data. Two independent queries were never instructed to agree on ordering within the tied group.

If the full sort is `createdAt DESC, id DESC`, the same dataset and comparison rules will yield the same logical order. This is why a secondary key matters even on static data.

The same issue also affects `First`/`Top` limits, picking representative entities, table rendering, and chunked exports. Checking only the total count of matching entities will not catch a traversal that repeats or misses items.

## 8. Deterministic ordering does not create a snapshot when data changes

Continuing with the full key set `createdAt DESC, id DESC`:

```text
43, 42, 41, 45, 44, 46
```

The caller reads the first page `43, 42`. Then an order `47` is inserted with the same creation timestamp as `43`:

```text
47, 43, 42, 41, 45, 44, 46
```

The next page at offset `2` returns `42, 41`. Entity `42` reappears even though each query had a complete ordering.

Three problems must be distinguished:

| Problem | Mechanism to consider |
| --- | --- |
| Distinguishing entities equal on the primary key | Secondary key or unique key set |
| Resuming from a cursor instead of skipped position count | Seek/keyset/scrolling if supported by the module |
| Seeing a single version of data across multiple reads | Transactions, snapshots, cutoff markers, or store-appropriate consistency mechanisms |

Adding id solves the first problem. It does not by itself fully solve the latter two.

### Mutable keys must be evaluated separately

If traversing by `updatedAt`, every entity update can shift its position. Even keyset pagination must evaluate cases where an entity crosses the already-read boundary.

`createdAt` is often convenient if truly immutable under the domain contract, though that immutability must not be assumed by default for every mapping. Auditing infrastructure can supply timestamps; it does not automatically make timestamps unique or create snapshots.

Increasing timestamp precision also does not replace a secondary key: multiple operations can share the same value, and the store may persist with lower precision than the initial Java object.

## 9. A complete key set is the foundation for keyset scrolling

If the module and query type support keyset scrolling, the continuation position must match the entire key set.

Example descending sort:

```text
createdAt DESC, id DESC
```

After the marker `(lastCreatedAt, lastId)`, the logical continuation condition is:

```sql
createdAt < :lastCreatedAt
or (createdAt = :lastCreatedAt and id < :lastId)
```

Tenant and status predicates must still be combined properly outside this group. This is a conceptual model for understanding key-tuple comparison, not a SQL statement to copy verbatim into every store.

If the order changes to `createdAt DESC, id ASC`, the id comparison within the equal-timestamp group must change accordingly. Do not reuse a cursor created under a different order.

### The cursor must retain sufficient information

A cursor containing only id cannot represent the `(createdAt, id)` key set on its own. The module must be able to extract the values needed to continue accurately.

If using projections directly, ensure the keys serving keyset scrolling are present in the result as required by the module. For JPA keyset scrolling, non-null conditions on sort properties must also be satisfied.

Keyset is not itself a snapshot. If an already-read entity has its key edited to move behind the marker, or an unread entity moves ahead of the marker, a traversal can still be affected. Choose a consistency level suited to the specific feed, export, or processing job.

## 10. Choosing the secondary key by scope and result unit

### 10.1. Unique within a tenant vs. globally unique

Suppose `localNumber` is only unique within one tenant. When a query fixes a single tenant, it can be a suitable final key if other conditions are met.

If a query returns multiple tenants, `localNumber` alone can collide. You need a sufficiently distinct key set, such as combining `tenantId` and `localNumber`, or using an appropriate global identifier.

With composite ids, sort path names must follow the actual mapping, such as properties inside an embedded id. Do not assume every module accepts the same path syntax.

### 10.2. Root entity identifier may not be unique for joined rows

One order has multiple line items. If a query returns joined rows, multiple results share the same `order.id`.

In that case adding `order.id` is not enough to distinguish every row. Determine the unit the API is returning:

- If returning individual orders, design the query and deduplication/pagination around the root entity unit.
- If returning individual line items, the final key may need the line-item identifier or an equivalent key set.
- If returning aggregated groups, you need a key set distinguishing result groups.

Do not add `distinct` as a universal fix without first identifying which entity, row, or group is being sorted and counted.

### 10.3. The key must actually be sortable in the store

A unique key in the domain model does not guarantee every backend or query type allows sorting by that key. Verify data types, mappings, indexes, and module capabilities.

In particular, a backend cursor or a search engine score field does not automatically become a Commons sort property with identical semantics across all stores. The ordering contract must fit the actual API in use.

## 11. Nulls, collation, and comparison rules

### 11.1. Null ordering must be understood clearly

If the primary key allows nulls, decide whether nulls come first or last in the display contract and verify the store can enforce that requirement.

Commons provides a way to express hints such as:

```java
Sort order = Sort.by(
        Sort.Order.desc("createdAt").nullsLast(),
        Sort.Order.desc("id"));
```

A null-handling hint is not a promise that every module, provider, or native query supports it identically. The main example in this lesson assumes `createdAt` is non-null to focus on tie-breaking.

A unique id key can distinguish entities within the null-value group if the store has suitable ordering and mapping. Yet that does not remove non-null constraints of a specific keyset mechanism.

### 11.2. Distinct values can still compare equal

When sorting strings, collation may treat differing letter cases or diacritics as equivalent at some comparison level. Therefore, do not look at distinct source values alone and conclude they are distinct enough under the store's comparator.

For example, case-insensitive name sorting still needs a secondary key to break ties between two customers considered equal by name. A unique numeric identifier usually keeps examples clear, though specific capabilities still depend on the store.

If a backend and Java use different comparison rules, re-sorting contents in Java can produce a different order. Do not rely on two different comparators for two parts of the same pagination pass without an explicit design.

## 12. Normalizing sort at a common boundary

If multiple endpoints allow choosing sort, you can centralize the secondary-key policy to reduce callers combining keys inconsistently.

Illustrative Java function, receiving a `Sort` whose properties and directions were already validated by the application layer:

```java
static Sort withIdTieBreaker(Sort requested) {
    if (requested.isUnsorted()) {
        return Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id"));
    }

    if (requested.getOrderFor("id") != null) {
        return requested;
    }

    return requested.and(Sort.by(Sort.Direction.DESC, "id"));
}
```

This function relies on assuming id is unique within the result unit. If the caller already requested sorting by id at some position, the key set can already distinguish entities, so the example does not re-add id in another direction.

This is not a normalizer usable unchanged for every domain. With composite keys, joins, or aggregated groups, the policy must differ. If an API only supports a few business orders, you can map directly:

| API choice | Internal key set |
| --- | --- |
| Newest | `createdAt DESC, id DESC` |
| Oldest | `createdAt ASC, id ASC` |
| Highest amount | `total DESC, id DESC` |

What matters is that the same choice always generates the exact same complete key set, and subsequent queries do not drop the secondary key.

## 13. Indexes and execution cost

Adding a secondary key clarifies the contract, yet also changes the query's sorting requirements. An index that supports only part of the filters or key set may force the store to perform extra sort work.

With a pattern filtering `tenantId`, `status` then sorting `createdAt`, `id`, evaluate indexes against the entire query shape on the actual DBMS. Key directions, data distribution, and index-order utilization vary by backend.

Do not treat this as a reason to drop the secondary key just to get a seemingly faster plan on small data. First keep the result contract accurate, then evaluate the execution plan and design appropriate access paths.

Similarly, `Top5` or a small page size does not guarantee the store only reads five rows. It may need to filter/sort a large set or process joins before producing final contents.

No generic Commons index hint or annotation automatically proves a query is optimized simply because the key set is sufficiently deterministic.

## 14. Testing ordering when duplicate values exist

### 14.1. Fixtures must actually create ties

A test containing only distinct timestamps cannot verify the role of id. Create multiple entities with the same primary key value, in large enough numbers for the tied group to cross page or limit boundaries.

Timestamp values expected to be equal should remain equal after saving and reading at the store's precision. Do not rely solely on nanosecond differences on Java objects if the database rounds or truncates precision.

### 14.2. Verify ordering, not just the set of ids

With the illustrative data, the full query expects:

```text
43, 42, 41, 45, 44, 46
```

An assertion that only compares a `Set` of ids will pass even if the order is completely wrong. Verify the ordered sequence or ordering properties per the contract.

Illustrative JUnit assertion after fetching results from a fixture with the table's ids:

```java
List<Long> actualIds = result.stream()
        .map(PurchaseOrder::getId)
        .toList();

assertEquals(List.of(43L, 42L, 41L, 45L, 44L, 46L), actualIds);
```

If ids are auto-generated by the store, do not hardcode fixed values like the table. Build fixtures and expected results from the actual persisted identifiers, while keeping clear which groups must tie on the primary key.

### 14.3. Verify page boundaries

On unchanging data, fetch pages sequentially and confirm:

- Each page's contents match the chosen key set.
- Groups sharing the same timestamp split across pages properly by id.
- Concatenating page contents neither duplicates nor omits matching entities.
- Entities outside the tenant/status do not appear.
- Sort in subsequent requests still includes the secondary key.

If the query returns a `Page`, total count must still be checked against filters; a correct total does not by itself prove correct ordering.

### 14.4. Do not expect queries missing a secondary key to always fail visibly

A database may happen to return the same order for a tied group across many runs. Therefore, tests should not require a query missing id to "definitely reorder" in order to prove the issue.

The goal of the test is to verify that the contract with a secondary key produces the right result on a tie-inducing fixture. The fact that an under-specified query has not manifested a bug in a test environment does not make it a guaranteed order.

If the application has requirements around concurrent inserts/updates, add dedicated scenarios to test the chosen consistency model. Do not use results on static fixtures to claim pagination is always duplicate-free under all conditions.

## 15. Common mistakes and how to fix them

| Symptom | Possible cause | Fix direction |
| --- | --- | --- |
| Orders with identical timestamps swap places | Sorting only by `createdAt` | Add a sufficiently distinct key, keeping priority right |
| Called `and` yet query still lacks id | Discarded returned Sort object | Combine and assign/return the complete Sort |
| Newest order is not first | Id accidentally became the first key | Place business keys first, secondary key after |
| Pagination duplicates despite id | Data changed between reads or sort was not preserved | Separate snapshot, offset, and tie-breaker concerns |
| TopN picks differently within tied group | Missing full sort before limit | Add appropriate OrderBy or Sort |
| Id cannot distinguish all rows | Query returns joined rows or id is only locally unique | Identify result unit and properly scoped key set |
| Cursor fails to resume properly | Missing key, sort changed, or key mutated | Align key tuple with the module's scrolling mechanism |
| Null ordering not as requested | Store does not support hint as expected | Verify module/provider capability and null contract |
| Test passes yet does not verify ties | Fixture only has distinct primary key values | Add colliding data and suitable page boundaries |
| Only comparing a Set of ids | Assertion ignores ordering | Assert an ordered sequence |

## 16. Analytical exercises

### Exercise 1: Completing newest-first sort

A method currently accepts:

```java
Sort.by(Sort.Direction.DESC, "createdAt")
```

In the domain, multiple entities share the same `createdAt`, and id is numeric, unique, and non-null after persistence. State a clear tie-breaking convention.

**Hint:** append `id DESC` to get `createdAt DESC, id DESC`, or choose another id direction if required by the application contract. What must be verified is that the entire key set is preserved on every call.

### Exercise 2: Two pages on changing data

The caller reads `43, 42`, then entity `47` is inserted ahead of them. The next offset page returns `42` again.

**Analysis:** the secondary key can still be correct; this is a positional shift caused by changing data. Evaluate offset, keyset, and snapshot requirements rather than removing the secondary key or randomly flipping sort directions.

### Exercise 3: A key only unique within a tenant

Each tenant has `localNumber` starting from the same numeric range. A report returns data across multiple tenants, sorted by `createdAt DESC, localNumber DESC`.

**Analysis:** two entities in two different tenants can share the same timestamp and localNumber. Add keys sufficiently distinct across the entire result, such as tenantId alongside localNumber in the right positions, or a global id.

### Exercise 4: Root id on joined results

One order has three line items. The query returns three rows, all having the same `orderId`; the author appends `orderId` as the final key.

**Analysis:** orderId is not unique for a line-item result unit. Either include the line-item key, or change the query so it truly returns one result per order as the product requires.

### Exercise 5: Testing the right claim

A check compares a set of ids on data that only has distinct timestamps, then concludes the tie-breaker works properly.

**Analysis:** the test has no ties and also ignores ordering. Create a fixture with multiple equal primary values, then assert sequence order and page boundaries against the complete key set.

## 17. Key points to remember

- A single sort key may only establish order between groups, without defining order within tied groups.
- A secondary key unique within the proper scope and result unit makes the key set fully deterministic on unchanging data.
- The order of `Sort.Order` instances is the priority order; combination operations must retain the return value and avoid displacing initial business keys.
- Derived query names, dynamic Sort, and Pageable must express a consistent ordering contract together.
- Deterministic ordering, keyset scrolling, and snapshots are related but distinct problems; adding id does not automatically resolve all concurrent modifications.
- Nulls, collation, projections, joins, indexes, and store capabilities can all affect execution and verification of the key set.
