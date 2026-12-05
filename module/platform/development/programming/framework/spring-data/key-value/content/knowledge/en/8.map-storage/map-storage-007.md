# Map Iteration Order and Result Determinism

A Map is a key–value storage structure. However, the `Map` interface does not mandate a single iteration order across all implementations. When Spring Data KeyValue uses a Map-based adapter, result ordering can depend on the underlying Map implementation, how the query engine retrieves values, and whether data changes during iteration.

Therefore, an application should not treat the element order returned by a query as a business order unless an explicit sorting contract exists. To make result ordering repeatable, define sort criteria and add a unique secondary tie-breaker to distinguish elements with equal sort values.

## Maps Do Not Have a Single Default Iteration Order

The `Map` interface defines the relationship between keys and values, while iteration order depends on the implementation. Common implementations behave differently:

| Implementation | Typical Iteration Behavior | Should It Be Used as Business Order? |
|---|---|---|
| `HashMap` | No specific ordering guarantee | No |
| `LinkedHashMap` | Preserves insertion order by default; configurable for access-order | Only when insertion/access order is genuinely a requirement |
| `TreeMap` | Iterates by key order based on natural ordering or a comparator | Only when key order matches the requirement |
| `ConcurrentHashMap` | No ordering guarantee; iterator is weakly consistent | No |

For example, the same dataset can be stored using different implementations:

```java
Map<String, String> hashMap = new HashMap<>();
hashMap.put("c", "C");
hashMap.put("a", "A");
hashMap.put("b", "B");

Map<String, String> insertionOrder = new LinkedHashMap<>();
insertionOrder.put("c", "C");
insertionOrder.put("a", "A");
insertionOrder.put("b", "B");

Map<String, String> keyOrder = new TreeMap<>();
keyOrder.put("c", "C");
keyOrder.put("a", "A");
keyOrder.put("b", "B");
```

With a default `LinkedHashMap`, iteration follows insertion order: `c`, `a`, `b`. With a `TreeMap` using natural string ordering, the order is `a`, `b`, `c`. With `HashMap`, there is no promise that the order will match insertion order, sorted order, or remain consistent across runs.

You should not rely on the order observed when running a `HashMap` test. Map size, hash distribution, resizing, JDK version, or data changes can alter the iteration order. A result that happens to stay stable across a few runs does not constitute an API contract.

## LinkedHashMap and TreeMap Have Different Meanings

By default, `LinkedHashMap` maintains insertion order. Updating the value of an existing key normally keeps the entry in its original insertion position. If an entry is removed and reinserted, it appears at the end. Thus, this order reflects insertion history into the map according to the implementation, not necessarily the most recent update time or the business timestamp of the record.

`LinkedHashMap` can also be constructed in access-order mode. In that mode, accessing an entry can change the iteration order. That usage typically serves policies like LRU and is unsuitable if the application expects a fixed-order list while reading data.

`TreeMap` sorts by key, not by properties of the value. If the key is a product code, results follow product code order; that does not mean products are sorted by price, creation time, or priority. The key comparator must be consistent and keys must be comparable under the chosen rule.

## MapKeyValueAdapter and Result Ordering

`MapKeyValueAdapter` stores data under a keyspace-and-key model using a Map structure. From this, you know the adapter operates on the values within a keyspace, but you should not infer that query APIs always return items in insertion order or key order.

The observed result order depends at least on:

1. The Map implementation used by the adapter for the keyspace.
2. How the adapter supplies values to the query engine.
3. Whether the query engine applies a sort condition.
4. Whether data is added, modified, or deleted during reads.

If the adapter version or configuration allows supplying a custom backing Map, ordering may change according to the supplied implementation. If the adapter uses its default Map, read the contract and source code of the exact version before relying on implementation details. Do not generalize a single run's order into a blanket guarantee of Spring Data KeyValue.

Map iteration order is also not synonymous with domain query order. The query engine may filter values before returning results; without a supported and explicitly applied sort criterion, the remaining order is not a guaranteed business order.

## Iteration Order, Sort Order, and Result Determinism Are Three Different Concepts

- **Iteration order:** the order a Map implementation produces when iterating over entries or values.
- **Sort order:** the order defined by one or more comparison criteria.
- **Deterministic result order:** the same dataset and the same sort criteria produce the same result order.

A collection might iterate in the same order on one run and change order on the next. Conversely, a list sorted by explicit criteria produces repeatable results as long as the dataset and sort values do not change.

Ordering determinism also differs from snapshot consistency. A sorted list does not by itself guarantee all elements were read at a single point in time. If data changes during a query or between result pages, the order may still obey the comparator while the set of elements changes.

## Sorting by Business Properties

Suppose a product entity has `id`, `name`, `price`, and `createdAt` properties. If the UI needs to show the newest products first, the criterion must be based on `createdAt`, not on Map iteration order.

After retrieving the product list, you can sort explicitly:

```java
List<Product> products = loadProducts();

products.sort(
        Comparator.comparing(Product::getCreatedAt)
                .reversed()
                .thenComparing(Product::getId)
);
```

In this example, descending `createdAt` is the primary criterion; ascending `id` is the secondary criterion to distinguish products created at the same timestamp. If you sort only by `createdAt`, multiple products sharing a timestamp may retain differing input orders. Adding a unique secondary key gives the result a total order.

If the sort property can be `null`, define where null values should go:

```java
Comparator<Product> byCreatedAt =
        Comparator.comparing(
                Product::getCreatedAt,
                Comparator.nullsLast(Comparator.naturalOrder())
        ).thenComparing(Product::getId);

products.sort(byCreatedAt);
```

The comparator must reflect business rules. For example, prices should be compared with an appropriate numeric type such as `BigDecimal`, timestamps need a defined time zone or normalized time type, and strings need case-sensitivity and locale rules if they affect results.

If the query API or backend supports query-level sorting, prefer using that capability when appropriate to avoid loading and sorting large datasets in the application. However, verify that the adapter actually supports the requested sort property and direction. Without such support, application-side sorting is only appropriate when the number of loaded records stays within an acceptable bound.

## Sorting Before Pagination

Pagination requires a deterministic order. If an application takes an unsorted result set and slices it into pages, the same record can appear on different pages across calls.

General process:

1. Define the business sort criteria.
2. Add a unique secondary criterion, usually the ID.
3. Apply the sort order.
4. Select the elements for the page to return.

Example:

```java
List<Product> ordered = loadProducts();
ordered.sort(
        Comparator.comparing(Product::getCreatedAt)
                .thenComparing(Product::getId)
);

int from = Math.min(page * size, ordered.size());
int to = Math.min(from + size, ordered.size());
List<Product> pageItems = ordered.subList(from, to);
```

This example illustrates the processing order; real code must validate non-negative `page` and `size`, avoid integer overflow when computing indices, and choose a pagination representation suited to the application API. Loading everything and sorting in memory may be unsuitable for large datasets.

Even with a total order, offset pagination can still shift results when new data is inserted or deleted between two calls. For frequently changing data streams, consider cursor/keyset pagination based on the last sort value tuple, such as `(createdAt, id)`. For pages to reflect the exact same dataset, the system also needs snapshots, watermarks, or a consistent boundary rule.

## Concurrent Updates During Iteration

Standard Maps such as `HashMap` and `LinkedHashMap` do not support concurrent modification by multiple threads without proper synchronization. Iterating over a map while modifying its structure from another thread can cause unexpected behavior or `ConcurrentModificationException`. The fail-fast mechanism is only meant to detect certain structural modifications; it is not a synchronization guarantee or conflict-handling mechanism.

`ConcurrentHashMap` handles concurrent access better, but its iterator is weakly consistent: it may observe some updates occurring during iteration and does not represent an immutable point-in-time snapshot. Nor does it promise iteration order.

Therefore, separate two requirements:

- Avoiding structural errors under multi-threaded access: choose an appropriate data structure and synchronization mechanism.
- Obtaining a stable snapshot query result: use a snapshot/transaction mechanism or a read design suited to the backend.

Simply using a thread-safe Map does not automatically satisfy all ordering, snapshot, or business consistency requirements.

## Common Misconceptions

| Misconception | Reality |
|---|---|
| Maps always iterate in insertion order | Only some implementations such as default `LinkedHashMap` behave this way |
| `HashMap` preserves order because test runs return the same order | `HashMap` provides no iteration-order guarantee |
| `TreeMap` sorts values | `TreeMap` sorts by key or key comparator |
| `ConcurrentHashMap` has a stable order | Iterators provide no order guarantee and may observe concurrent updates |
| Repository returns a list so order is deterministic | The returned collection type does not create sort criteria by itself |
| Sorting by one property always produces a unique order | Elements with equal sort values can still swap places; a tie-breaker is needed |
| Deterministic sort means a stable snapshot | Deterministic ordering does not guarantee the dataset did not change between reads |
| In-memory Map adapter preserves data after restart | Iteration order and durability are independent concerns; Map data remains tied to process lifetime |

## Testing Ordering and Determinism

When ordering affects an API or UI, write tests against the expected sort contract rather than expecting an incidental Map order.

A useful test suite should cover:

1. Creating multiple items in an insertion order that differs from the business order.
2. Creating two items with the same primary sort value but different IDs.
3. Updating the value of an existing key.
4. Removing and reinserting a key if the application uses `LinkedHashMap` and relies on insertion order.
5. Adding data during iteration if the system has concurrent access.
6. Re-running queries multiple times and asserting order by comparator, not by Map order.
7. Checking pages when new data is added or deleted between two page fetches.

If the application relies on `LinkedHashMap` insertion order, explicitly test updates, removals, and reinsertions. If using `TreeMap`, test the comparator and keys that compare equal under the comparator. If using `ConcurrentHashMap`, do not write tests requiring a specific iterator order.

## Selection Guide

| Need | Approach |
|---|---|
| Only need to store and look up by key | Use an appropriate Map without depending on iteration order |
| Need to preserve insertion order | Use `LinkedHashMap` if the adapter allows configuring that Map and its semantics satisfy business rules |
| Need to iterate in key order | Use `TreeMap` with an explicit comparator if the key type and adapter support it |
| Need concurrent access | Choose a thread-safe Map and define snapshot policy separately |
| Need sorting by entity properties | Use query/backend sorting if supported, or sort the retrieved list with a comparator |
| Need stable pagination | Use a total sort with a tie-breaker; consider cursors and snapshots when data changes |

With Spring Data KeyValue, treat the Map as a key–value storage mechanism and verify the adapter's actual implementation. If product requirements depend on ordering, make ordering an explicit sort criterion at the query or application layer rather than relying on internal iteration order.

## Conclusion

Maps have no universal iteration order. `HashMap` and `ConcurrentHashMap` make no ordering guarantees, `LinkedHashMap` preserves insertion order under its default configuration, and `TreeMap` sorts by key. `MapKeyValueAdapter` should not be assumed to guarantee business ordering unless the adapter and query engine provide an explicit sort contract. To achieve repeatable results, sort by business attributes, add the ID as a tie-breaker, handle nulls explicitly, and distinguish deterministic ordering from data snapshots. This is especially important when results are paginated or read alongside concurrent updates.
