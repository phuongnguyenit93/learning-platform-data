# Multi-property Ordering and Combining Sort

## Lesson Objectives

A query result often requires multiple sorting criteria: group by product category, prioritize higher prices within each category, and then use name and identifier to distinguish tied elements. Spring Data Commons represents that requirement using a `Sort` containing `Sort.Order` instances in priority order.

After this lesson, you will be able to:

- Read multi-property ordering using the left-to-right priority principle.
- Create `Sort` instances with mixed ascending/descending directions.
- Combine `Sort` instances while preserving the intended priority policy.
- Distinguish between appending criteria, choosing defaults, and overriding criteria.
- Handle duplicate properties, add secondary tie-breaker keys, and apply sorting to paginated queries.

Examples use the Commons abstraction. Whether a store supports sorting on a given property, expression, or query type must still be confirmed with the specific storage module.

## 1. A Sort is an ordered list of criteria

Suppose the product domain has the following properties:

```text
Product
├── id: Long
├── tenantId: String
├── category: String
├── price: BigDecimal
├── name: String
├── updatedAt: Instant
└── active: boolean
```

The screen requirement:

```text
category ascending
    ↓ if category is equal
price descending
    ↓ if price is also equal
name ascending
    ↓ if name is also equal
id ascending
```

Each criterion is used only when preceding criteria have not distinguished two elements. This is lexicographical comparison, not summing property scores or independently re-sorting multiple times.

You can write the intent as:

```text
(category ASC, price DESC, name ASC, id ASC)
```

For a relational store with appropriate mapping, this intent may be translated into a multi-expression `ORDER BY` clause. For a document store, the module builds the appropriate backend sort structure. `Sort` describes the requirement; it does not execute sorting via a Java comparator.

## 2. Data example: the first criterion always takes priority

Illustrative data:

| id | category | price | name |
| --- | --- | --- | --- |
| 101 | BOOK | 100 | Java |
| 102 | BOOK | 120 | Spring |
| 103 | BOOK | 120 | Data |
| 104 | BOOK | 120 | Data |
| 201 | TOOL | 90 | IDE |
| 202 | TOOL | 150 | Profiler |
| 203 | TOOL | 150 | Debugger |

Assume strings compare in the illustrative order `BOOK` before `TOOL`, and `Data` before `Spring`. Applying:

```text
category ASC, price DESC, name ASC, id ASC
```

yields:

| Position | id | category | price | name | Primary reason |
| --- | --- | --- | --- | --- | --- |
| 1 | 103 | BOOK | 120 | Data | Within BOOK, price 120 comes before 100; Data before Spring |
| 2 | 104 | BOOK | 120 | Data | Tied on first three criteria with 103, so compare id |
| 3 | 102 | BOOK | 120 | Spring | Same category and price, name comes after Data |
| 4 | 101 | BOOK | 100 | Java | Lower price than remaining BOOK products |
| 5 | 203 | TOOL | 150 | Debugger | After all BOOKs; within TOOL, price 150 is prioritized |
| 6 | 202 | TOOL | 150 | Profiler | Same price as 203, name comes after Debugger |
| 7 | 201 | TOOL | 90 | IDE | Lower price within the TOOL group |

The TOOL product priced at 150 does not jump ahead of the BOOK product priced at 100, because category is the primary criterion. If you want price to decide first, `price` must be placed before `category`.

Collation rules, case sensitivity, and null values can make actual string ordering differ from the example. Distinguish the criterion priority principle from the backend's value comparison rules.

## 3. Creating Sort with multiple properties

### 3.1. Using the same direction for multiple properties

```java
import org.springframework.data.domain.Sort;

Sort alphabetical = Sort.by("category", "name", "id");
```

Properties in this form default to ascending direction:

```text
category ASC, name ASC, id ASC
```

When you want the same descending direction:

```java
Sort newest = Sort.by(
        Sort.Direction.DESC,
        "updatedAt",
        "id"
);
```

The intent is:

```text
updatedAt DESC, id DESC
```

The order of property strings in the call is the priority order, not an unordered set.

### 3.2. Using individual directions for each property

```java
Sort catalog = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price"),
        Sort.Order.asc("name"),
        Sort.Order.asc("id")
);
```

This form directly expresses mixed ascending/descending requirements. Each `Order` holds the property, direction, and related metadata for that criterion.

If the criteria are built as a `List<Sort.Order>`, you can use the corresponding `Sort.by(listOfOrders)` overload. The input list must still match the desired priority order.

### 3.3. Property names belong to the domain model

In the example, `updatedAt` is a domain property name. Even if JPA maps it to column `updated_at`, callers of `Sort` normally still use the domain property according to the module's contract.

Do not substitute column names, SQL strings, or backend expressions and expect every store to understand them. Nested paths, aliases, and sort expressions follow rules specific to each module and query type.

## 4. Combining with `.and()` appends criteria

You can break ordering into named parts:

```java
Sort grouping = Sort.by(Sort.Order.asc("category"));

Sort ranking = Sort.by(
        Sort.Order.desc("price"),
        Sort.Order.asc("name")
);

Sort tieBreaker = Sort.by(Sort.Order.asc("id"));

Sort finalSort = grouping.and(ranking).and(tieBreaker);
```

The resulting meaning is:

```text
category ASC, price DESC, name ASC, id ASC
```

`.and()` appends the argument's criteria after the existing criteria. It does not give both groups equal priority, nor does it ask the store to choose which group is more important.

### 4.1. Combination is not commutative

```java
Sort first = grouping.and(ranking);
Sort second = ranking.and(grouping);
```

These are two different requests:

| Expression | Order |
| --- | --- |
| `grouping.and(ranking)` | `category ASC, price DESC, name ASC` |
| `ranking.and(grouping)` | `price DESC, name ASC, category ASC` |

In the second expression, any difference in price decides before category is considered. You cannot swap two `Sort` instances simply because they contain the same set of properties.

### 4.2. You can group while keeping concatenation order

As long as criterion order is preserved, parenthesization for grouping does not change the intent:

```java
Sort a = grouping.and(ranking).and(tieBreaker);
Sort b = grouping.and(ranking.and(tieBreaker));
```

What to verify is the order of concatenated elements, not whether there are more variables or parentheses.

## 5. Sort is immutable: keep the return value

Operations that create or adjust a `Sort` return a value representing the new order; do not use them as in-place mutation commands.

An easy mistake:

```java
Sort sort = Sort.by("category");
sort.and(Sort.by(Sort.Order.desc("price")));

// sort still only represents category ASC.
```

Correct usage:

```java
Sort sort = Sort.by("category");
sort = sort.and(Sort.by(Sort.Order.desc("price")));
```

Or produce the final result in one expression:

```java
Sort sort = Sort.by("category")
        .and(Sort.by(Sort.Order.desc("price")));
```

Immutability allows parts like `grouping` and `tieBreaker` to be reused without a caller silently altering their contents. However, you must retain or return the new `Sort` for the new request to take effect.

### 5.1. `.ascending()` and `.descending()` affect the entire Sort

```java
Sort mixed = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price")
);

Sort allDescending = mixed.descending();
```

`allDescending` means:

```text
category DESC, price DESC
```

It does not change only the last property's direction, nor does it invert each direction of a mixed order. If you want to keep differing directions, intentionally create or adjust the corresponding `Order` objects.

Direction and hints like null handling are separate metadata. Do not assume changing direction automatically redesigns the entire null-placement or string-comparison policy.

## 6. `Sort.unsorted()` and choosing defaults

`Sort.unsorted()` expresses that no sorting criteria are requested through that object.

```java
Sort noPreference = Sort.unsorted();

Sort byName = noPreference.and(Sort.by("name"));
```

The intent of `byName` is `name ASC`. Combining with a `Sort` that has no criteria adds no new priority level.

`unsorted` does not instruct the backend to shuffle randomly, nor does it guarantee a stable natural order. If the query also has static ordering or another mechanism, an unsorted object does not automatically remove those parts.

### 6.1. Defaulting when the caller has not chosen an order

```java
Sort defaults = Sort.by(
        Sort.Order.desc("updatedAt"),
        Sort.Order.asc("id")
);

Sort selected = requested.isSorted() ? requested : defaults;
```

Here `requested` is assumed non-null. When the caller has chosen an order, use that selection; when not chosen, use the default.

This differs from:

```java
Sort selected = defaults.and(requested);
```

The second expression always puts `updatedAt` and `id` first. Because `id` already distinguishes products within the query scope, criteria appended afterwards by the caller may never have a chance to affect the outcome.

### 6.2. Default vs. secondary key are two distinct policies

| Policy | How to express the concept |
| --- | --- |
| Use default only when there is no selection | Choose `requested` or `defaults` |
| Always group by category first, then apply selection | `grouping.and(requested)` |
| Prioritize selection, then distinguish remaining ties | `requested.and(tieBreaker)` |

Before calling `.and()`, know whether you are appending mandatory criteria, caller-selected criteria, or a fallback replacement. Clear variable names help avoid mixing up these three purposes.

## 7. Duplicate properties are not automatically overridden

Consider:

```java
Sort defaults = Sort.by(Sort.Order.asc("price"));
Sort requested = Sort.by(Sort.Order.desc("price"));

Sort combined = defaults.and(requested);
```

Do not interpret `combined` as "price descending because the later configuration overrides the earlier one." `Sort.and()` appends criteria; it is not a map update by property name.

The represented intent can contain:

```text
price ASC, price DESC
```

With the same standard comparison expression, the later criterion cannot reverse the decision made by the earlier one. A store may have its own handling or restrictions for duplicate criteria; do not rely on that to implement override rules.

### 7.1. Choose a conflict policy upfront

The application can choose one of these policies:

- Reject duplicate properties so requests remain unambiguous.
- Keep the first occurrence.
- Keep the later configuration, while clearly specifying which priority position it takes.
- Restrict caller-selectable properties so they do not conflict with mandatory criteria.

This is an application policy. Commons does not automatically decide that UI selections always override defaults.

When normalizing, preserve the full `Order` metadata if you want to retain direction, ignore-case, and null handling. Converting all criteria to a list of property names and calling `Sort.by(names)` loses mixed directions and chosen metadata.

## 8. Example of normalizing Sort at the application boundary

Illustrative policy:

1. Accept a known set of properties.
2. If no selection is provided, use `updatedAt DESC`.
3. Reject duplicate properties.
4. Add `id ASC` when `id` is not yet present, to distinguish tied elements.
5. Preserve the priority and metadata of valid criteria.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.data.domain.Sort;

final class ProductSortPolicy {

    private static final Set<String> ALLOWED = Set.of(
            "category", "price", "name", "updatedAt", "id");

    private ProductSortPolicy() {
    }

    static Sort normalize(Sort requested) {
        Objects.requireNonNull(requested, "requested");

        Sort selected = requested.isSorted()
                ? requested
                : Sort.by(Sort.Order.desc("updatedAt"));

        Map<String, Sort.Order> orders = new LinkedHashMap<>();

        for (Sort.Order order : selected) {
            String property = order.getProperty();

            if (!ALLOWED.contains(property)) {
                throw new IllegalArgumentException(
                        "Unsupported sort property: " + property);
            }

            if (orders.putIfAbsent(property, order) != null) {
                throw new IllegalArgumentException(
                        "Duplicate sort property: " + property);
            }
        }

        orders.putIfAbsent("id", Sort.Order.asc("id"));

        return Sort.by(new ArrayList<>(orders.values()));
    }
}
```

`LinkedHashMap` preserves insertion order, so valid `Order` instances retain their priority. The final `putIfAbsent` only adds `id` when it is not already present.

If the caller explicitly places `id` first, this policy preserves that choice. Once `id` is unique within the result scope, subsequent criteria usually cannot differentiate anything further. If the product requires `id` to always be only the final secondary key, define and implement a different policy.

The allowed list is an example of an API contract, not a mandatory list of Spring Data properties. When an external API uses names like `newest` or `price`, map them to domain properties before constructing `Sort`.

The method above normalizes ordering. It does not check whether the backend supports every hint inside `Order`; that still depends on the module and query type.

## 9. Secondary keys make ordering deterministic during pagination

Suppose ten products have the same `updatedAt`. Using only:

```text
updatedAt DESC
```

leaves the order among those ten products unspecified. The backend is not required to return the same ordering among them on every execution.

Adding a property that is unique within the query scope:

```text
updatedAt DESC, id ASC
```

determines the order among elements with equal timestamps.

### 9.1. The secondary key must be sufficiently distinct within the result scope

If a query is already scoped to one tenant and `id` is unique within a tenant, `id` can suffice as a secondary key. If a query spans multiple tenants and `id` is only unique per tenant, you need a sufficiently distinct key combination, such as including the tenant in the appropriate key part.

Not every domain uses a field named `id`. Choose the property or combination of properties according to the actual identity model.

### 9.2. Deterministic ordering does not create a data snapshot

Even with a unique secondary key, newly inserted, deleted, or modified data whose sort values change between two reads can still affect offset pagination.

`Sort` defines how to compare data visible during a single read. It does not maintain a snapshot across multiple requests, lock data, or turn offset pagination into keyset scrolling.

If you need special consistency or performance, choose the appropriate pagination/scroll strategy and store transaction capabilities. A secondary key remains an important part of ordering, but it does not solve all concurrency issues.

## 10. Using with repositories and Pageable

Repository example, when supported by the store:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.Repository;

interface ProductRepository extends Repository<Product, Long> {

    List<Product> findByTenantIdAndActiveTrue(
            String tenantId, Sort sort);

    Page<Product> findByTenantIdAndActiveTrue(
            String tenantId, Pageable pageable);
}
```

Fetching a list:

```java
Sort requested = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price")
);

Sort sort = ProductSortPolicy.normalize(requested);

List<Product> products = repository.findByTenantIdAndActiveTrue(
        tenantId, sort);
```

With the illustrative policy, the final order is:

```text
category ASC, price DESC, id ASC
```

Fetching a page:

```java
import org.springframework.data.domain.PageRequest;

PageRequest pageable = PageRequest.of(0, 20, sort);

Page<Product> page = repository.findByTenantIdAndActiveTrue(
        tenantId, pageable);
```

Page index starts at `0`; page size is `20`. `Pageable` already carries sort information, so do not add a separate `Sort` parameter to the same method to repeat that order.

`tenantId` and `active` are query predicates. `Sort` does not filter tenants, does not replace authorization checks, and does not change the scope of readable data.

### Static ordering and dynamic ordering

If a derived query name already has `OrderBy...`, or a declared query has its own ordering, check the combination rules of the module in use. Do not assume passing a `Sort` will remove or override existing ordering.

For dynamic requirements, centralizing priority policy in one place is usually easier to read than scattering criteria across method names, services, and input parameters without establishing the final order.

## 11. Direction, null handling, and ignore-case belong to each Order

An `Order` can carry additional requests:

```java
Sort sort = Sort.by(
        Sort.Order.asc("name").ignoreCase().nullsLast(),
        Sort.Order.desc("updatedAt"),
        Sort.Order.asc("id")
);
```

Metadata does not automatically apply uniformly to every property:

- Ignore-case and nulls-last in the example attach to `name`.
- `updatedAt` keeps its descending direction and its own settings.
- `id` is the final ascending criterion.

Null handling is a hint to the datastore; support levels may vary or be restricted by query type. Ignore-case also requires suitable property types and store capabilities. `Sort` does not automatically normalize all data or remove Vietnamese diacritics.

If pagination policy relies on a nullable property or special collation, also verify data near page boundaries. Adding `id` does not automatically make string comparison rules identical across two backends.

## 12. Performance and scenarios to verify

Multi-property ordering can affect indexes, sort stages, and the amount of data the backend needs to process. A useful index usually needs to be evaluated alongside filter predicates, priority order, and property directions, depending on store capabilities.

You cannot conclude a query is fast just because `Sort` is one line of code. Nor should you create indexes for every sort combination before knowing the critical query paths.

Helpful data cases:

| Scenario | What to verify |
| --- | --- |
| Different first criterion, later criterion looks more favorable | First criterion still decides |
| Equal on first criterion | Second criterion is applied in the right direction |
| Equal on all business criteria | Secondary key distinguishes elements |
| Property appears twice | Normalization policy handles it properly |
| Caller chose no order | Fallback is selected, not appended with wrong priority |
| Caller chose an order | Default criteria do not accidentally take primary position |
| Null values or differing letter cases exist | Backend behavior matches the contract |
| Data sits near a boundary between two pages | Ordering among tied elements is well-defined |
| Data changes between reads | Separately evaluate consistency limits of the pagination approach |

These checks focus on ordering semantics. Whether the parser or repository accepts property names is only part of the contract.

## 13. Self-check exercises

### Exercise 1: Left-to-right priority

With `category ASC, price DESC`, does a TOOL product priced at 150 definitely appear before a BOOK product priced at 100?

**Answer hint:** No. When categories differ, the category criterion decides first. Price is only used when categories are equal.

### Exercise 2: Is appending an override?

```java
Sort sort = Sort.by(Sort.Order.asc("price"))
        .and(Sort.by(Sort.Order.desc("price")));
```

Should the result be treated as `price DESC` because the later criterion is newer?

**Answer hint:** No. `.and()` appends criteria; it does not override by property. The application needs an explicit conflict policy.

### Exercise 3: Ignoring the return value

```java
Sort sort = Sort.by("name");
sort.and(Sort.by("id"));
```

Does the `sort` variable now include `id`?

**Answer hint:** Not yet. You must keep the return value, such as `sort = sort.and(Sort.by("id"))`.

### Exercise 4: Default and user selection

The default is `updatedAt DESC, id ASC`; the user chooses `price ASC`. If the goal is to prioritize the user's choice and only use the default when no selection exists, should you use `defaults.and(requested)`?

**Answer hint:** No. Choose `requested` when it has criteria, otherwise choose `defaults`. Then append the secondary key according to policy and avoid duplicate properties.

### Exercise 5: Mixed ordering

A `Sort` is `category ASC, price DESC`. Does calling `.descending()` produce `category DESC, price ASC`?

**Answer hint:** No. `.descending()` sets descending direction for all criteria, so the result is `category DESC, price DESC`.

### Exercise 6: Secondary keys and changing data

A unique `id` has been added after `updatedAt`. Can you conclude every paginated request will see the same snapshot even if products are updated?

**Answer hint:** No. A secondary key defines ordering among elements with equal values. Snapshots and concurrent changes belong to the store's transaction/pagination contract.

## Key Takeaways

- `Sort` holds a prioritized list of criteria: leftmost criteria are evaluated first.
- `.and()` appends ordering and returns a Sort value; it does not override properties or mutate objects in place.
- Choosing a fallback, appending mandatory criteria, and adding a secondary key are three distinct policies to keep separate.
- Preserve `Order` instances when directions and metadata must be retained; handle duplicate properties at the application policy layer.
- A unique secondary key makes ordering deterministic, while performance, null handling, and cross-page consistency still depend on the store and query method.
