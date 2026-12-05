# Testing Stable Ordering, Pagination, and Total Element Count

A paginated query is only reliable when three parts are tested together: **result ordering**, **page boundaries**, and **total matching element count**. A list with the right item count whose order shifts between calls can still cause the UI to duplicate or skip records. Similarly, the first page might be correct while the total count is computed from the page's element count instead of the full result set.

With Spring Data KeyValue, you can use `KeyValueQuery` to carry criteria, `Sort`, offset, and the number of rows to return; `KeyValueOperations.find` fetches the page content, while `count` counts entities matching the criteria. When using the Map adapter, verify ordering explicitly using a `Sort` because Map iteration order is not a guaranteed business order.

## Three Contracts to Verify

| Contract | Question to Answer | How to Verify |
|---|---|---|
| Stable ordering | Do the same data and sort yield the same order? | Sort by business criterion plus a unique tie-breaker |
| Pagination | Do offset/limit return the exact slice of the sorted list? | Test each page, boundaries, and duplicates/gaps |
| Total count | Does count count all entities matching the condition? | Compare count against the full result set, not page size |

These tests should use an intentional dataset containing duplicate sort values, data not matching the criteria, and a total element count not divisible by page size. A simple fixture can catch many common bugs.

## Why Is a Tie-Breaker Necessary?

Suppose the application sorts products by creation timestamp ascending. Two products may be created in the same time unit and share the same `createdAt` value. If sorting only by this property, the comparator treats both products as equal; their relative order can depend on insertion order or implementation details.

Add a unique ID as a secondary criterion:

~~~java
Sort sort = Sort.by(
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);
~~~

The first criterion establishes the business order. The ID is only used to break ties when `createdAt` values are equal. If IDs are unique within the keyspace, combining both criteria produces a total ordering over the entities in the dataset.

Do not rely on `HashMap` iteration order as a tie-breaker. `HashMap` makes no ordering guarantees; `LinkedHashMap` preserves insertion order by default, while `TreeMap` sorts by key. Those traits do not replace business sorting on entity properties.

## Suitable Fixture for Testing

The example uses a `Product` entity with ID, creation timestamp, and status:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private long createdAt;
    private boolean active;

    protected Product() {
    }

    public Product(String id, long createdAt, boolean active) {
        this.id = id;
        this.createdAt = createdAt;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public long getCreatedAt() {
        return createdAt;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

The test data is chosen to include two products with the same creation timestamp, one inactive product, and a total active count not divisible by page size:

| ID | createdAt | active | Matches active criteria? |
|---|---:|---|---|
| P-03 | 20 | true | Yes |
| P-02 | 10 | true | Yes |
| P-01 | 10 | true | Yes |
| P-04 | 5 | false | No |

With sort `createdAt ASC, id ASC`, the full matching list must be `P-01, P-02, P-03`. With a page size of 2, the first page contains P-01 and P-02; the second page contains only P-03; the total matching count remains 3.

## Test Configuration with MapKeyValueAdapter

A test can create a fresh adapter and template before each case. That way, data from a previous test never leaks into the next test:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueAdapter adapter = new MapKeyValueAdapter(
        ConcurrentHashMap.class,
        new PredicateQueryEngine(new PathSortAccessor())
);

KeyValueOperations operations = new KeyValueTemplate(adapter);
~~~

Here `ConcurrentHashMap` is the backing Map, `PredicateQueryEngine` evaluates Java `Predicate` instances, and `PathSortAccessor` builds comparators from property paths. These components must be compatible with the criteria and sort types sent by the tests.

The Map adapter is suitable for testing mapping logic, criteria, ordering, and pagination within a single process. These results do not prove that another backend has identical sorting, paging, transactions, or data durability.

## JUnit Example Testing Sort, Pages, and Count

The test below initializes a fresh store for each test, loads the fixture, and checks ordering and total count:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Predicate;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.data.map.MapKeyValueAdapter;

class ProductQueryPaginationTest {

    private KeyValueOperations operations;

    private final Sort stableSort = Sort.by(
            Sort.Order.asc("createdAt"),
            Sort.Order.asc("id")
    );

    @BeforeEach
    void setUp() {
        KeyValueAdapter adapter = new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new PredicateQueryEngine(new PathSortAccessor())
        );
        operations = new KeyValueTemplate(adapter);

        operations.insert(new Product("P-03", 20, true), "products", "P-03");
        operations.insert(new Product("P-02", 10, true), "products", "P-02");
        operations.insert(new Product("P-01", 10, true), "products", "P-01");
        operations.insert(new Product("P-04", 5, false), "products", "P-04");
    }

    @Test
    void returnsStableOrderAcrossRepeatedQueries() {
        List<String> first = ids(findPage(0, 10));
        List<String> second = ids(findPage(0, 10));

        assertEquals(List.of("P-01", "P-02", "P-03"), first);
        assertEquals(first, second);
    }

    @Test
    void splitsSortedResultsIntoNonOverlappingPages() {
        List<String> firstPage = ids(findPage(0, 2));
        List<String> secondPage = ids(findPage(2, 2));

        assertEquals(List.of("P-01", "P-02"), firstPage);
        assertEquals(List.of("P-03"), secondPage);
    }

    @Test
    void countReturnsAllMatchingRowsRatherThanCurrentPageSize() {
        Predicate<Product> active = Product::isActive;
        KeyValueQuery<Predicate<Product>> pageQuery = query(active, 0, 2);

        assertEquals(2, ids(operations.find(pageQuery, Product.class)).size());
        assertEquals(3, operations.count(pageQuery, Product.class));
    }

    @Test
    void pageBeyondEndIsEmptyButTotalCountRemainsUnchanged() {
        Predicate<Product> active = Product::isActive;
        KeyValueQuery<Predicate<Product>> pageQuery = query(active, 3, 2);

        assertEquals(List.of(), ids(operations.find(pageQuery, Product.class)));
        assertEquals(3, operations.count(pageQuery, Product.class));
    }

    private List<Product> findPage(long offset, int rows) {
        List<Product> result = new ArrayList<>();
        operations.find(
                query(Product::isActive, offset, rows),
                Product.class
        ).forEach(result::add);
        return result;
    }

    private KeyValueQuery<Predicate<Product>> query(
            Predicate<Product> criteria,
            long offset,
            int rows
    ) {
        KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(criteria);
        query.setSort(stableSort);
        query.setOffset(offset);
        query.setRows(rows);
        return query;
    }

    private List<String> ids(Iterable<Product> products) {
        List<String> result = new ArrayList<>();
        products.forEach(product -> result.add(product.getId()));
        return result;
    }
}
~~~

The test demonstrates these contracts:

- Two queries with the same data and sort yield the same order.
- The ID tie-breaker deterministically orders two products with the same `createdAt`.
- Combined pages form the exact sorted list with no duplicates and no missing elements.
- `count(query, Product.class)` returns the total entities matching criteria, not the number of entities on the page.
- An offset beyond the result count returns an empty page, while count retains the total matching count.

Because `KeyValueOperations.find` returns `Iterable`, the helper converts results to a list using `forEach` instead of assuming Iterable has a `stream()` method. If compiling the test on an older Java version, `List.of` can be replaced with `Arrays.asList`.

## Counting Total Elements and Building a Page

`KeyValueOperations.find(query, type)` returns the entities on the page. `KeyValueOperations.count(query, type)` counts entities matching criteria in the keyspace. In the query engine contract, the count operation takes criteria and keyspace; it does not take sort, offset, or rows. Therefore, count is the total number of matching elements, independent of page size.

If the application API needs to return a Spring Data `Page<T>`, the service can combine page content with count:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public Page<Product> findActive(Pageable pageable) {
    Predicate<Product> criteria = Product::isActive;

    Sort sort = pageable.getSort().and(
            Sort.by(Sort.Order.asc("id"))
    );

    KeyValueQuery<Predicate<Product>> pageQuery =
            new KeyValueQuery<>(criteria);
    pageQuery.setSort(sort);
    pageQuery.setOffset(pageable.getOffset());
    pageQuery.setRows(pageable.getPageSize());

    List<Product> content = new ArrayList<>();
    operations.find(pageQuery, Product.class).forEach(content::add);

    long total = operations.count(
            new KeyValueQuery<>(criteria),
            Product.class
    );

    return new PageImpl<>(content, pageable, total);
}
~~~

This example illustrates how to combine the two results. In a real application, define an allowlisted sort policy and ensure ID is appended as a tie-breaker exactly once. If sort comes from a client, only accept allowlisted properties. Also validate page size and offset to prevent oversized queries.

The `find` and `count` calls are two separate operations. When data changes between the two calls, the page content and total count may reflect two different states. `PageImpl` does not automatically create a transaction or snapshot for the adapter.

## Distinguishing Stable Ordering from Consistent Snapshots

Total ordering resolves order ambiguity when the dataset is unchanged. It does not lock data and does not guarantee pages are read at the exact same point in time.

For example:

1. The first page fetches offset 0, size 2 and returns P-01, P-02.
2. A new entity P-00 is inserted at the start of the ordering.
3. The second page fetches offset 2, size 2 and may return P-02, P-03.

P-02 appears on both pages because entity positions shifted. A record deleted before the offset can likewise cause a record to be skipped. This is an inherent property of offset pagination over a mutating dataset.

If business rules require multiple pages to reflect a single snapshot, the backend must provide an appropriate transaction/snapshot or the application must pin a fixed data watermark. With a backend supporting cursor/keyset pagination, you can resume from the last sort key pair such as `(createdAt, id)`; the query engine must execute the corresponding cursor condition. The Map adapter does not automatically provide durable snapshots across multiple requests.

## Edge Cases to Test

| Case | Expected Result |
|---|---|
| No entity matches criteria | Empty page, count equals 0 |
| Page size equals 1 | Each page has at most one entity |
| Offset equals total element count | Empty page, count unchanged |
| Offset greater than total count | Empty page, no out-of-bounds errors |
| Total count not divisible by page size | Last page has fewer elements |
| Multiple entities share the same sort key | Tie-breaker determines order |
| No sort specified | Do not assert a specific Map order |
| Sort property has null value | Result follows accessor/backend null policy |
| Data mutates between two pages | Test and document offset pagination limits |
| Data mutates between find and count | Accept snapshot skew or use backend snapshot support |

In particular, never write tests expecting `HashMap` ordering when a query has no Sort. In that case, tests should only check element sets, such as comparing ID sets, or add an explicit sort if ordering is part of the contract.

## Testing with Repositories and Real Adapters

Tests using `KeyValueOperations` directly verify queries, the sort accessor, and the adapter. If the application exposes repositories, add integration tests for the repository proxy and query methods in use:

- Confirm the repository uses the right keyspace and adapter.
- Confirm query methods accepting `Sort` or `Pageable` are configured properly.
- Confirm the query creator builds criteria compatible with the query engine.
- Confirm the sort accessor is invoked through the repository path.
- Confirm the count for the query method applies the same filter criteria as content.

Do not assume every Map repository supports every form of `Page<T>` or `Pageable` just because `KeyValueQuery` has offset and rows. Check the query method signatures and capabilities of your Spring Data KeyValue version.

When replacing the Map adapter with another backend, keep the key contract tests but re-run them on the real adapter. Backends may differ in collation, null ordering, native sorting, snapshots, transactions, and count computation.

## Checklist Before Releasing Paginated Queries

1. Criteria filter the exact dataset meant to be displayed.
2. Sort has business criteria plus a unique tie-breaker.
3. Repeated tests of the same query on the same fixture yield the same order.
4. Offset and rows return the exact slice of the sorted list.
5. Adjacent pages have no duplicates or gaps when data is unchanged.
6. The last page and pages past the end are handled properly.
7. Count reflects the entire matching set, not page size.
8. Find and count use identical criteria.
9. Limitations when data changes between requests are documented.
10. Integration tests run on the real deployment adapter/backend.

## Conclusion

Pagination testing must verify ordering, individual page content, and total count together. Use a sort with a unique tie-breaker to establish total ordering; use offset/rows to slice results; use `count(query, type)` to count all elements matching criteria. With the Map adapter, do not rely on Map iteration order and do not confuse page size with consistent snapshots. Test duplicate sort keys, the last page, out-of-range offsets, and data mutations between calls on the real adapter.
