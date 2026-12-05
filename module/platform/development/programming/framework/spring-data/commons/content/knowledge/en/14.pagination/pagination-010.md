# Computing Count from the Same Filter and Implementation-Dependent Optimizations

## 1. Count Must Answer the Same Question as Page Data

A page may contain the exact orders a user is allowed to view and still carry wrong metadata. For instance, the data query filters by tenant and status, whereas the count query omits the tenant condition. Content looks right, yet total elements and total pages no longer describe the same dataset.

This issue is not solved by making the count run fast. Before optimizing, confirm that count is counting the right object, the right scope, and the right filter semantics.

In Spring Data Commons, `Page<T>` expresses page content along with total information. Commons does not dictate that every data store must generate the same SQL statement or always execute exactly two queries. The repository module, provider, and data store decide how content is fetched, counts are generated, and optimizations are applied.

This lesson focuses on two requirements that go together:

- Keep the data query and count sharing the same contract over the result set.
- Only apply optimizations when the implementation's assumptions actually hold.

The Criteria and JPQL implementation snippets belong to Spring Data JPA and Jakarta Persistence. They illustrate general principles, not code usable verbatim for MongoDB, JDBC, or every other repository.

## 2. Modeling the Set to Count Before Writing Queries

Suppose the set of valid orders after all filter conditions is S:

```text
S       = matching result units before pagination
content = a slice of S after applying ordering, offset, and size
total   = number of result units in S
```

In an example returning orders, the unit is a distinct order. If the query returns groups by status, the unit may be a group. If the query returns line items, the unit is a line item.

`content.size()` only tells the number of elements on the current page. It does not equal total on its own. A 20-element page can belong to a filter matching 20, 21, or millions of elements.

### 2.1. "Same Filter" Includes More Than UI Search Fields

| Condition group | Examples that must stay consistent |
| --- | --- |
| Data scope | Tenant, customer, organization, or permitted viewing scope |
| Lifecycle state | Soft-deleted or not, published or not |
| User criteria | Order status, time range, minimum total |
| Value semantics | Null, empty set, case sensitivity, data normalization |
| Relationship conditions | At least one matching line item, required association |
| Aggregation conditions | Group, having, or group-selection rules |
| Result unit semantics | Distinct entity, distinct value, or joined row |

A count that omits soft-delete filtering or treats an empty status set as "unfiltered" is wrong even if it keeps tenant and date range.

### 2.2. Same Semantics Does Not Mean Identical Full Query

Count queries usually do not need to load entities, fetch graphs, or apply ordering used only for page display. You can replace the select expression with an appropriate aggregate and drop components that do not affect the set being counted.

However, dropping parts must be justified semantically. A join that serves both filtering and data loading must not be removed just because the count query does not need to return properties from that association.

In this lesson, total is understood as the number of matching results before pagination. If a limit or top selection is separately part of the business requirement, redefine S per that contract before deciding which parts can be omitted.

## 3. JPA Example Declaring Count with the Same Scope

Suppose `PurchaseOrder` is a JPA entity with `id`, `tenantId`, `status`, `deleted`, `createdAt`, and `total`. Tenant is derived from a trusted access context, not by blindly trusting a user-submitted identifier.

A simple query by tenant and status can be declared as:

```java
@Query(
    value = "select o from PurchaseOrder o "
          + "where o.tenantId = :tenantId "
          + "and o.deleted = false "
          + "and o.status = :status",
    countQuery = "select count(o) from PurchaseOrder o "
          + "where o.tenantId = :tenantId "
          + "and o.deleted = false "
          + "and o.status = :status"
)
Page<PurchaseOrder> findVisibleOrders(
        @Param("tenantId") Long tenantId,
        @Param("status") OrderStatus status,
        Pageable pageable);
```

This is a method inside an appropriate JPA repository. Types used include `org.springframework.data.jpa.repository.Query`, `org.springframework.data.repository.query.Param`, `org.springframework.data.domain.Page`, and `org.springframework.data.domain.Pageable`.

In this root example without row-multiplying joins, `count(o)` counts matching orders. Both the data query and count preserve the same three mandatory conditions.

Providing `countQuery` specifies the count expression used when needed. It does not mean every call necessarily runs a separate count regardless of valid module optimizations.

### 3.1. When Does Duplicating Conditions Become Dangerous?

With only a few fixed conditions, two expressions may still be easy to compare. Once optional filters, visibility rules, or joins are added, editing one expression while forgetting the other becomes prone to happen.

For example, data adds `createdAt < :createdBefore` while count still uses an inclusive upper bound; an order right on the boundary can make the two parts differ. Both queries succeed, so the bug does not necessarily show up as an exception.

For dynamic queries, share predicate-building rules or use an appropriate module abstraction. The goal is reducing two independent definitions for the same contract, not forcing every query into the same string.

## 4. Designing Filters with Clear Semantics

The next example searches orders under these rules:

| Criterion | Semantics |
| --- | --- |
| Tenant | Required for both data and count |
| Soft delete | Accept only `deleted = false` |
| `statuses == null` | Add no status condition |
| Empty `statuses` | No status accepted, empty result set |
| `createdFrom` | Inclusive lower bound |
| `createdBefore` | Exclusive upper bound |
| `minTotal` | Minimum total amount when present |

The Java examples below use Java 17 or higher. The entity has corresponding properties: `id` and `tenantId` as `Long`, `status` as `OrderStatus`, `createdAt` as `Instant`, `total` as `BigDecimal`, `deleted` as `boolean`. Entity mapping and JPA integration are application prerequisites, not automatically generated from these snippets alone.

```java
package com.example.orders;

public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

Criteria object:

```java
package com.example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public record OrderFilter(
        Long tenantId,
        Set<OrderStatus> statuses,
        Instant createdFrom,
        Instant createdBefore,
        BigDecimal minTotal) {

    public OrderFilter {
        Objects.requireNonNull(tenantId, "tenantId");
        statuses = statuses == null ? null : Set.copyOf(statuses);

        if (createdFrom != null && createdBefore != null
                && !createdFrom.isBefore(createdBefore)) {
            throw new IllegalArgumentException("Invalid time range");
        }
        if (minTotal != null && minTotal.signum() < 0) {
            throw new IllegalArgumentException("minTotal must be non-negative");
        }
    }
}
```

Copying the status set keeps criteria stable within scope; `Set.copyOf` also rejects null elements. Distinct semantics between `null` and empty sets are preserved per the stated contract.

If a filter uses a reference timestamp like "up to request start time", capture that timestamp once and pass the same value to both queries. Passing the same timestamp keeps conditions consistent, though it does not freeze the entire DB state.

## 5. Share Predicate-Building Rules, Not Query Objects

The Criteria API creates objects bound to the query and root being built. Do not take a `Predicate` built for the data query and attach that exact object to a count query with a different root.

Share a predicate-building function and call it again for each root:

```java
package com.example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;

final class OrderPredicates {
    private OrderPredicates() {
    }

    static List<Predicate> build(
            OrderFilter filter,
            CriteriaBuilder cb,
            Root<PurchaseOrder> order) {

        List<Predicate> result = new ArrayList<>();
        result.add(cb.equal(order.get("tenantId"), filter.tenantId()));
        result.add(cb.isFalse(order.<Boolean>get("deleted")));

        if (filter.statuses() != null) {
            if (filter.statuses().isEmpty()) {
                result.add(cb.disjunction());
            } else {
                result.add(order.get("status").in(filter.statuses()));
            }
        }
        if (filter.createdFrom() != null) {
            result.add(cb.greaterThanOrEqualTo(
                    order.<Instant>get("createdAt"), filter.createdFrom()));
        }
        if (filter.createdBefore() != null) {
            result.add(cb.lessThan(
                    order.<Instant>get("createdAt"), filter.createdBefore()));
        }
        if (filter.minTotal() != null) {
            result.add(cb.greaterThanOrEqualTo(
                    order.<BigDecimal>get("total"), filter.minTotal()));
        }
        return result;
    }
}
```

For an empty status set, `cb.disjunction()` expresses a false condition; when combined with other conditions via AND, the matching set is empty in both queries.

The function adds no fetches, sorting, or pagination. It keeps the responsibility of defining membership conditions for the result set. Each call creates fresh `Predicate` instances for the passed root.

Property names remain strings that must be maintained alongside the entity. If the project uses the static metamodel, property references can be updated per that setup. Reusing filter rules does not automatically make all property names compile-time safe.

## 6. Components Count Can Change vs. Must Preserve

| Component in data query | When building count |
| --- | --- |
| Tenant and visibility scope | Keep the exact same scope |
| Soft delete | Keep the exact same condition |
| Time, status, amount predicates | Keep the exact same semantics and parameter values |
| Display-only ordering | Usually unnecessary in count of the whole filter |
| Page offset and size | Do not use them to truncate the total to count |
| Fetch purely for graph loading | Consider dropping if proven not to alter the matching set |
| Join serving a filter | Must not be dropped if it changes existence conditions |
| Distinct by result unit | Preserve corresponding distinct semantics when counting |
| Group and having | Determine whether count counts groups or input objects |

There is no rule "count is the data query without select and order by" that holds for every structure. It may hold for a simple root query, yet fails for joins, groups, or queries selecting by rank.

### 6.1. Distinguishing Row Count, Value Count, and Entity Count

- `count` over joined rows can exceed the number of orders.
- `count` over a nullable property can skip null values per aggregate semantics.
- Counting distinct order identifiers differs from counting line items of those orders.
- Counting groups answers a different question than counting entities before grouping.

If one order has three line items matching the filter and the data query returns that order once, total must reflect one order, not three joined rows.

In a simple model with a `Long` key, an appropriate query might need `count(distinct o.id)`. However, the exact expression still depends on the result unit and query structure. Do not use `count distinct` to mask a broken join or an un-designed group count.

## 7. Fragment Using the Same Predicate Builder for Data and Count

Fragment interface:

```java
package com.example.orders;

import org.springframework.data.domain.Page;

public interface OrderSearch {
    Page<PurchaseOrder> search(OrderFilter filter, int page, int size);
}
```

Illustrative implementation using Commons' `PageableExecutionUtils` utility in versions with the corresponding API:

```java
package com.example.orders;

import java.util.List;
import java.util.Objects;

import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.support.PageableExecutionUtils;
import org.springframework.transaction.annotation.Transactional;

public class OrderSearchImpl implements OrderSearch {
    private final EntityManager entityManager;

    public OrderSearchImpl(EntityManager entityManager) {
        this.entityManager = Objects.requireNonNull(entityManager);
    }

    @Override
    @Transactional(readOnly = true)
    public Page<PurchaseOrder> search(OrderFilter filter, int page, int size) {
        Objects.requireNonNull(filter, "filter");
        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "page must be non-negative; size must be in [1, 100]");
        }

        Pageable pageable = PageRequest.of(page, size, Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")));
        long offset = pageable.getOffset();
        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "Offset exceeds JPA API limit in this example");
        }

        CriteriaBuilder cb = entityManager.getCriteriaBuilder();
        CriteriaQuery<PurchaseOrder> dataQuery =
                cb.createQuery(PurchaseOrder.class);
        Root<PurchaseOrder> dataRoot = dataQuery.from(PurchaseOrder.class);
        List<Predicate> dataPredicates =
                OrderPredicates.build(filter, cb, dataRoot);

        dataQuery.select(dataRoot)
                .where(dataPredicates.toArray(new Predicate[0]))
                .orderBy(
                        cb.desc(dataRoot.get("createdAt")),
                        cb.desc(dataRoot.get("id")));

        List<PurchaseOrder> content = entityManager.createQuery(dataQuery)
                .setFirstResult((int) offset)
                .setMaxResults(size)
                .getResultList();

        return PageableExecutionUtils.getPage(
                content, pageable, () -> executeCount(filter));
    }

    private long executeCount(OrderFilter filter) {
        CriteriaBuilder cb = entityManager.getCriteriaBuilder();
        CriteriaQuery<Long> countQuery = cb.createQuery(Long.class);
        Root<PurchaseOrder> countRoot = countQuery.from(PurchaseOrder.class);
        List<Predicate> countPredicates =
                OrderPredicates.build(filter, cb, countRoot);

        countQuery.select(cb.count(countRoot))
                .where(countPredicates.toArray(new Predicate[0]));

        return entityManager.createQuery(countQuery).getSingleResult();
    }
}
```

Repository composing the fragment:

```java
package com.example.orders;

import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long>, OrderSearch {
}
```

The example requires a mapped entity, properly integrated `EntityManager`, transaction management, and matching fragment detection configuration. Under the `Impl` suffix configuration, the name `OrderSearchImpl` binds to the `OrderSearch` interface; naming alone does not replace module configuration.

### 7.1. Intentionally Preserved Points

- The data query and count receive the same `OrderFilter`.
- Each query has its own `Root` and `Predicate` instances.
- Tenant, soft delete, and all dynamic filters are built through the same rule.
- Count does not receive page offset and size.
- Count does not load entities or add display sorting.
- The sample query uses only the root, so `count(countRoot)` matches the order unit.

If a row-multiplying join is added to the filter rules, both the data query and count expression must be re-evaluated. Sharing a predicate function does not by itself prove `select` and `count` still share the same result unit.

The offset limit in the example stems from the JPA pagination API accepting an `int`. It is not a general limit imposed by Commons `Page`. Deep-page access must be designed around data store capabilities rather than casting a large offset and losing precision.

## 8. LongSupplier Enables Deferring Count, Not Making Count Cheap by Itself

The utility's key invocation has the form:

```java
PageableExecutionUtils.getPage(content, pageable, () -> executeCount(filter));
```

The last argument is a `LongSupplier`: how to fetch the total when the utility needs it. The lambda does not run count just by being created.

The utility can avoid invoking the supplier when conditions allow deducing total from content and `Pageable`. Specific optimization branches must be checked against the version in use. Do not assume every query method across every module uses this exact utility or strategy.

Conversely, the snippet below already ran count beforehand:

```java
long total = executeCount(filter);
Page<PurchaseOrder> result = PageableExecutionUtils.getPage(
        content, pageable, () -> total);
```

Even if the utility skips invoking the supplier, the count cost was already incurred to compute `total`. The lambda merely returns a precomputed number.

### 8.1. Deferring Does Not Mean Running in Parallel

`LongSupplier` in the example is a synchronous function invoked when the utility needs the value. It does not spawn a background task, does not run in parallel with the data query, and does not open a new transaction.

If another implementation chooses asynchronous counting or reads from another source, that is a separate design. Keep access context, data scope, and corresponding consistency contracts safe.

### 8.2. The Utility Does Not Analyze Your Query

The utility receives `content`, `Pageable`, and how to obtain total. It does not know whether the query has joins, post-limit deduplication, or Java-side element filtering.

Therefore, it cannot automatically fix:

- A count missing a tenant condition.
- A data query using different conditions than the supplier.
- A `content` list filtered after the query.
- Data sliced or regrouped into a different unit before constructing `Page`.

Metadata optimizations are only valid when the input `content` meets the algorithm's assumptions and relates properly to `Pageable`.

## 9. When Can Total Be Deduced from Content?

Consider the case where the query truly paginates a result set of the right unit, without improper post-limit filtering or deduplication. Some algorithmic deductions are:

| Situation | Information that can be deduced |
| --- | --- |
| First page has fewer elements than size | Can know the entire matching set was fetched in that read |
| Subsequent page is non-empty yet shorter than size | Can know the end lies at offset plus element count |
| Page fills size | Cannot tell from content alone whether rows follow |
| Subsequent page is empty | Cannot tell on its own whether total is 0, offset, or how much below offset |
| Fetched full matching set under unpaged contract | Content size can reflect total if genuinely no hidden limit exists |

For example, offset 60 and tail content of 7 elements can give total 67 when pagination premises hold. Yet offset 60 and empty content does not allow concluding total is 60: the entire set might only have 12 elements.

This explains deduction conditions, not a guarantee of branch ordering across every implementation. Rely on the utility's contract and behavior in the integrated version.

### 9.1. Fewer Entities Than Size Does Not Always Prove We Are at the End

If the query or result processing merges multiple SQL rows into the same entity after limiting, the number of entities received can be less than size even though matching data remains behind.

Similarly, if you fetch a page and then filter visibility or drop items in Java, short content is not proof the query hit the end.

Never apply the deduction "shorter than size means total is known" before confirming the limit applies cleanly to the desired result unit. Filters determining which elements may be returned belong at the query boundary or appropriate data design.

### 9.2. Do Not Load All Data Just to Avoid a Count

If an implementation loads all of S into memory and uses `size()` to get total, the number may be accurate for the loaded set, yet the cost can far exceed fetching one page and running a reasonable count.

"Total already in memory" is only useful when that data already had to be loaded by contract. It is not a default excuse to abandon real pagination.

## 10. Which Layer Does Optimization Belong To?

| Layer | Responsibility or optimization capability | What must not be assumed |
| --- | --- | --- |
| Page abstraction | Carries content and total metadata | Verifying the count query is accurate on its own |
| Pageable | Describes requested data slice and ordering | Computing total on its own |
| Page-building utility | Can deduce total when qualifying conditions hold | Understanding the full query and transformed data |
| Spring Data module | Chooses execution strategy, generates or uses count query | Every module generates the same query shape |
| Provider or data store client | Maps, translates, or executes queries | Every query structure is optimized identically |
| Database engine | Chooses execution plan based on query, indexes, stats | Count is always cheap or always scans full table |
| Application | Caches, separate statistics, chooses Page vs. Slice | Stale metadata automatically equals current total |

A simple root query may have count deduced smoothly. Native queries, complex projections, groups, or specialized constructs may require explicit declaration or custom implementation depending on module and version.

When upgrading versions, changing providers, or switching data stores, executed query counts or statement shapes may change while the observable contract must hold. Avoid writing business logic tied to internal class names or a specific optimization branch observed while debugging.

## 11. Cost-Reduction Approaches and Their Trade-offs

### 11.1. Making the Count Query Leaner

Consider dropping unnecessary data-loading clauses, using a unit-accurate count expression, avoiding joins that do not filter, and checking indexes against actual predicates.

Every change must preserve set S. Removing a join that previously enforced existence of a relationship can make count faster yet wrong.

Indexes and execution plans must be evaluated on representative data. There is no single universal index making every count fast, nor can you conclude count always requires a full physical table scan.

### 11.2. Do Not Request Total If Callers Do Not Need It

If the UI only needs content and whether more follows, `Slice` can fit better than `Page`. There is then no mandatory contract requiring a total on every call.

However, changing the variable type from `Page` to `Slice` after a `Page` query already ran does not eliminate count. Choose an appropriate query path or implementation, and adjust the API if it previously exposed a total.

### 11.3. Cached Totals or Statistics Need Explicit Scope and Freshness

If caching is used, the key must cover all factors defining the result set: tenant, filters, visibility rules, and relevant states. Caching only by order status while omitting tenant breaks the contract.

Besides the key, define update, invalidation, and acceptable staleness policies. A total from an earlier time does not automatically equal a count against current data.

If using an estimate or statistics not synchronous with content, describe it via metadata with an explicit name and meaning. Do not put an estimate into `total` where consumers treat it as an exact count for the same read scope.

### 11.4. Fewer Statements Do Not Automatically Mean Less Work

An implementation can combine content and total using specialized store query mechanisms, such as aggregations or window functions. Reducing round-trips does not make computing the total free.

You must still consider rows scanned, sorting cost, returned payload, and how empty-page metadata is handled when no rows match. That is a store-dependent option, not a guarantee of Commons `Page`.

## 12. Same Filter Differs from Same Snapshot

### 12.1. Two Independent Requirements

Using the same filter ensures both queries ask the same question about the matching set. Sharing a snapshot ensures they observe a consistent data state under the chosen read contract.

Even when predicates are completely identical, an order inserted or changing status between the data query and count can still cause the two parts to reflect different timestamps.

The read-only transaction annotation in the example does not automatically guarantee every DB and isolation level provides the same snapshot across all statements. Check transaction configuration, read sources, and store characteristics when this requirement matters.

### 12.2. Changing the Count Source Also Changes the Read Contract

If page content comes from a live source while count comes from a cache or lagged replica, identical predicates are still insufficient. Clarify which data state each source reflects.

Similarly, using a fixed timestamp in filters only fixes comparison against that timestamp. It does not prevent a matching record from being inserted after the first query ran.

### 12.3. Metadata Does Not Replace Re-Reading When Needed

Total serves the pagination and summary contract of that read. It does not guarantee a specific order still exists or still qualifies when the user takes the next action.

If deciding a business mutation, still enforce that operation's conditions and consistency mechanisms. Do not rely on a previous page's total to infer the current state of individual records.

## 13. Verifying Filters and the Actual Count Path

A verification dataset should include records that easily expose forgotten conditions. For example, filter is tenant 1, status `PAID`, time range from start of January to before start of February, minimum total 100.

Boundary timestamps in the table are interpreted as 00:00 UTC on the indicated date:

| Order | Tenant | Status | Deleted | CreatedAt | Total | Matches? |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 | PAID | false | 01-01 | 100 | Yes |
| 2 | 1 | PAID | false | 01-02 | 100 | No, exact upper bound excluded |
| 3 | 2 | PAID | false | 15-01 | 100 | No, different tenant |
| 4 | 1 | PAID | true | 15-01 | 100 | No, soft-deleted |
| 5 | 1 | NEW | false | 15-01 | 100 | No, different status |
| 6 | 1 | PAID | false | 15-01 | 90 | No, below amount threshold |

Data in the table belongs to a single illustrative year; dates are written day-month. Under those conditions, expected total is 1.

### 13.1. A Page with the Right Total Does Not Prove the Count Query Is Right

If the first page has only one element when size is 20, an optimization path may deduce total and skip calling the supplier. In that case, getting total 1 does not prove the count query executes accurately.

Include verification cases that traverse paths actually computing total via count, or test the count execution part separately per design. Observing actual queries helps distinguish the deduction branch from the counting branch.

Do not turn this into a rigid assertion that every `Page` must always run two queries. The goal is verifying both count correctness and optimization validity, without locking implementations to a fixed statement count in all cases.

### 13.2. Scenario Matrix to Cover

| Case | Verification goal |
| --- | --- |
| Each condition excludes exactly one record | Data and count do not diverge on predicates |
| Null statuses | Both interpret as adding no status filter |
| Empty statuses | Both interpret as an empty result set |
| Equal to time and amount bounds | Preserve exact inclusive/exclusive boundaries |
| Short first page | Accurate total deduction when premises hold |
| Full-size page | Total determination path does not rely solely on page size |
| Empty subsequent page | Do not arbitrarily set total to offset or 0 |
| Join with multiple rows per entity | Count matches the exact result unit |
| Group and having | Count matches the number of groups to paginate |
| Content filtered after query | Catch invalid total deductions |
| Cache or separate count source | Scope and staleness match the contract |
| Data changes between two queries | Behavior matches chosen consistency level |

A mock repository returning a canned `Page` only tests how the service consumes that `Page`. It does not prove count queries, Criteria, mapping, or execution plans are correct.

## 14. Workflow for Optimizing a Pagination Path

1. **Explicitly define set S and result unit.** Clarify whether total is order count, row count, distinct value count, or group count.
2. **List all membership conditions.** Include tenant, visibility permissions, soft delete, and null/empty-set semantics.
3. **Keep a single filter-rule definition when possible.** Build fresh `Predicate` instances per query or use the module's equivalent abstraction.
4. **Verify count before measuring speed.** A fast but wrong count is not a solution.
5. **Check whether count actually ran.** Do not benchmark a case that always skips count and generalize to all pages.
6. **Separate content, total, and mapping costs.** Deep offsets or N+1 may be the real bottleneck elsewhere.
7. **Choose optimizations by implementation capability.** Custom count, supplier, indexes, `Slice`, statistics, or caching all have applicability conditions.
8. **Document information and consistency trade-offs.** Do not turn estimates into exact totals or alter filter scope for lower latency.
9. **Keep contract-based tests across upgrades.** Query shapes may change, while result sets and metadata must retain accurate semantics.

## 15. Self-Assessment Scenarios

### A. Right Content, Another Tenant's Total

The data query filters by tenant and status. Count only filters by status. Users see the right orders, yet total page count is abnormally huge.

Identify the violated contract, test data exposing the bug, and why fixing metadata only in the UI is insufficient.

### B. Reusing Raw Predicate Objects

A fragment builds `Predicate` objects for the data query's root and reuses those exact objects in a count query with a different root.

Explain why rule-building functions should be shared instead of query-bound Criteria objects. State which parts of the queries still must be designed separately.

### C. Supplier Provided Yet Count Still Runs Every Time

The author computes `long total = executeCount(filter)` and passes `() -> total` to the `Page`-building utility.

Point out when the cost was incurred and how to pass the counting behavior rather than a precomputed value.

### D. Fewer Entities Than Size Due to Deduplication

A query with a join returns multiple rows per entity, and then results are collapsed into fewer entities than size. A helper deduces the last page was reached.

Identify the broken premise and how to re-examine pagination unit, limits, and count.

### E. Tests Never Actually Ran Count

The test dataset only has two records and size is 20. `Page` always reports the right total, yet in production with multiple pages the count fails.

Explain how an optimization path masked the untested code. Propose cases to add without locking every version to an assumption of always running two queries.

### F. Same Predicates Yet Count Switched to Cache

Content is read from live data while count comes from a cache keyed by tenant and status, yet the filter also includes time range and total amount.

List the missing elements in the cache key or contract. Distinguish fixing the key from addressing staleness and consistency of the total.
