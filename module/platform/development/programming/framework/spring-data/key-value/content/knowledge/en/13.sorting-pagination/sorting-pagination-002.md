# Choosing Ascending, Descending Directions and Secondary Keys for Stable Ordering

In `SPRING_DATA_KEY_VALUE`, we work with entities, keyspaces, `KeyValueTemplate`, and repositories to store key-value data, including the in-memory Map adapter. When a query returns multiple entities, the application needs to determine the display order and pagination order. Sorting by a single property such as price or name is often insufficient: multiple entities can share the same value. Without a secondary criterion, the order among equal entities can vary depending on how the adapter iterates over data. When results are split across multiple pages, this can cause an entity to appear on multiple pages or be skipped.

In Spring Data KeyValue, ordering can be described using `Sort`, `Pageable`, or the `OrderBy` part in a repository method name when supported by the query method and adapter. A stable order requires enough criteria to distinguish every entity in the result set. Typically, you choose a business property as the primary criterion and the unique ID within the keyspace as the secondary key.

## 1. Ascending and Descending Order

Spring Data represents sort directions using `Sort.Order`:

- `Sort.Order.asc("price")`: ascending price.
- `Sort.Order.desc("price")`: descending price.
- `Sort.Order.asc("name")`: ascending name according to the store's comparator.

The property name in `Sort` is the entity's Java property name, not the keyspace name or a relational database column name.

Example repository using `KeyValueRepository`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

`KeyValueRepository` provides the repository contract for key-value entities and inherits Spring Data's sorting and paging capabilities. You can request results in ascending price order:

```java
import org.springframework.data.domain.Sort;

Iterable<Product> products = repository.findAll(
        Sort.by(Sort.Order.asc("price"))
);
```

Or in descending price order:

```java
Iterable<Product> products = repository.findAll(
        Sort.by(Sort.Order.desc("price"))
);
```

Both examples above only specify ordering by `price`. If multiple products have the same price, their relative positions are not determined by this sort criterion.

## 2. Why Is a Secondary Key Needed?

Suppose we have the following products:

| ID | Name | Price |
|---|---|---:|
| `p-103` | Keyboard | 890.000 |
| `p-101` | Mouse | 350.000 |
| `p-102` | Webcam | 890.000 |
| `p-104` | Stand | 350.000 |

If you only sort by ascending price, the two products priced at `350.000` tie in order; the same applies to the two products priced at `890.000`. The adapter may return tied elements in different orders across queries or when the underlying storage structure changes.

Add ID as a secondary criterion:

```java
Sort sort = Sort.by(
        Sort.Order.asc("price"),
        Sort.Order.asc("id")
);

Iterable<Product> products = repository.findAll(sort);
```

The result has a deterministic order:

| Position | ID | Name | Price |
|---:|---|---|---:|
| 1 | `p-101` | Mouse | 350.000 |
| 2 | `p-104` | Stand | 350.000 |
| 3 | `p-102` | Webcam | 890.000 |
| 4 | `p-103` | Keyboard | 890.000 |

`price` is the primary criterion; `id` is only used when two products have the same price. Because IDs are unique within the `products` keyspace, two distinct entities no longer tie across all sort criteria.

This forms a **total order** over the entity set if the secondary key is truly unique and the compared values have deterministic comparison rules. If you use a non-unique property as the secondary key, tied groups may still remain; keep adding criteria until individual entities are distinguished.

## 3. Combining Multiple Sort Directions

Each `Sort.Order` has its own direction. You can sort price descending while sorting ID ascending:

```java
Sort sort = Sort.by(
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);

Iterable<Product> products = repository.findAll(sort);
```

Ordering is applied sequentially:

1. Higher prices come before lower prices.
2. When prices are equal, the smaller ID according to comparison order comes first.

Multiple criteria can be added:

```java
Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price"),
        Sort.Order.asc("name"),
        Sort.Order.asc("id")
);
```

In this example, products are grouped by ascending category; within each category, price is descending; if prices are equal, name is ascending; if names are still equal, ID determines the final order.

When constructing sort from request input, only allow properties that the application has explicitly exposed. Do not pass client-supplied strings directly into sort expressions without validation, because invalid properties can cause queries to fail and unintended APIs or internal fields could be exposed.

## 4. Declaring Fixed Order with OrderBy

If a query always needs the same order, you can declare `OrderBy` in the method name:

```java
import java.util.List;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByCategoryOrderByPriceAscIdAsc(String category);

    List<Product> findByCategoryOrderByPriceDescIdAsc(String category);
}
```

The first method sorts price ascending, then ID ascending. The second method sorts price descending, then ID ascending. Both use ID as the secondary key so results have a stable order on the same dataset.

Property names in `OrderBy` must match the entity. For example, `OrderByPriceDescIdAsc` references `price` and `id`; if you rename a property, you must update the method name as well.

`OrderBy` is suitable for queries with a fixed order where the method name remains readable. When clients can choose sort direction, use a `Sort` or `Pageable` parameter if supported by the query method and adapter. Do not create numerous nearly identical methods just to represent every possible sort combination.

## 5. Secondary Keys Must Be Stable and Unique

A good secondary criterion must satisfy two requirements:

- **Stable:** the value does not change across normal queries. ID is usually more suitable than display name or status.
- **Unique within the result scope:** two distinct entities do not share the same final secondary key value. For entities stored in a keyspace, ID is typically unique within that keyspace.

Do not use `hashCode()` as a secondary key. Hashes can collide and are not stable identifiers across application runs. Record creation timestamps can also collide if time resolution is insufficient. Even if you use multiple business properties as secondary criteria, still end with a unique ID.

If the ID is a string, ascending order is determined by the query engine/adapter's string comparison method. If you want an order with custom rules, such as case-insensitive code comparison or locale-based ordering, express and test the corresponding comparator; do not assume the default string order suits every language.

## 6. Handling Null Values

A property used for sorting may hold a `null` value. In that case, the position of null values depends on how the query engine or adapter handles them. If an explicit rule is needed, declare null handling on `Sort.Order` when supported by the API and adapter:

```java
Sort sort = Sort.by(
        Sort.Order.asc("name").nullsLast(),
        Sort.Order.asc("id")
);
```

In the example, null names are requested to be placed last; ID remains the secondary criterion. Whether `nullsLast()` is enforced can depend on the store module. Verify results on the actual adapter.

For data already loaded into a `List`, nulls can be controlled using a Java Comparator:

```java
products.sort(
        Comparator.comparing(
                Product::getName,
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
        ).thenComparing(Product::getId)
);
```

The snippet above applies when the service already holds the list in memory. If the dataset is large, loading all entities and sorting in the service can consume significant memory and time; prefer the adapter's sorting capability when it supports the required rules.

## 7. Combining Sort with Pageable

`Pageable` describes the page to retrieve and can carry a `Sort`. `PageRequest` is one way to create a `Pageable` object:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.desc("price"),
                Sort.Order.asc("id")
        )
);

Page<Product> page = repository.findAll(pageable);
```

`PageRequest.of(0, 20, sort)` requests the first page, up to 20 entities, sorted by descending price and ascending ID. Page numbers start at `0`, not `1`; page size must be greater than `0`.

A `Page<Product>` provides the page content and metadata such as current page number, page size, total number of entities, and total number of pages. With a repository/adapter supporting `Pageable`, you can use this metadata to build list APIs.

```java
page.getContent();       // Products in the current page
page.getNumber();        // Page index, starting from 0
page.getSize();          // Requested page size
page.getTotalElements(); // Total number of matching entities
page.getTotalPages();    // Total number of pages
page.hasNext();          // Whether a next page exists
```

If you only need to know whether a next page exists without needing the total record count, `Slice<T>` may be a suitable choice when supported by the repository API and adapter. `Page<T>` typically requires total element count information; `Slice<T>` focuses on determining whether more data remains.

## 8. Why Sort Before Paginating?

Pagination slices a result set into multiple segments. To prevent segments from getting scrambled, the application must apply the same order before fetching each page.

For example, with 45 products and a page size of 10:

| Page | Page index | Position in sorted order |
|---|---:|---|
| 1 | 0 | 1–10 |
| 2 | 1 | 11–20 |
| 3 | 2 | 21–30 |
| 4 | 3 | 31–40 |
| 5 | 4 | 41–45 |

If the query only sorts by price and multiple entities share the same price at a page boundary, the order of tied entities can shift. An entity may move from the end of page 1 to the start of page 2 between two calls. A unique secondary key helps clearly pinpoint an entity's position in the dataset at query time.

Ordering must be applied at query time before pagination. If you fetch the first 10 entities and then sort those 10 entities in the service, you only sort a subset of the data; the result is not the first 10 entities in global order.

## 9. Stable Ordering Does Not Solve All Concurrent Changes

A unique secondary key produces a deterministic order when the dataset does not change. However, if data is added, deleted, or updated between two page requests, entities can still shift positions.

For example:

1. Client fetches page 0 with entities at positions 1–10.
2. A new entity is added and ranks before some existing entities in the sort order.
3. Client fetches page 1 using the old offset.
4. Some entities from the previous page may reappear, or an entity may be pushed to another page.

This is a limitation of offset-based pagination when data changes between reads. If you need to traverse a consistent snapshot, the application needs a snapshot/transaction mechanism suitable for the store. If you need to continuously paginate through frequently changing data, you can evaluate keyset/seek pagination: resend the values of the last sort criteria from the previous page to query elements after that marker. This approach requires query and adapter support for the corresponding comparison conditions.

With the in-memory Map adapter, data and queries typically reside in a single process. That alone does not automatically provide a consistent snapshot across multiple requests. Identify the consistency level the API requires and choose an appropriate pagination strategy.

## 10. Sorting in the Adapter or in the Service?

There are two common approaches:

| Approach | Suitable when | Notes |
|---|---|---|
| Pass `Sort`/`Pageable` to repository | Adapter supports sorting and paging for the query | Filtering, sorting, and slicing can be performed in the query layer |
| Convert results to `List`, use `Comparator`, and slice in service | Small datasets, learning examples, or adapter lacks suitable API | Must load the entire result set into memory before sorting |

With a Map-backed adapter, some filtering and sorting operations may execute in memory. Do not assume every KeyValue adapter has the same cost or supports all types of `Sort`, `Pageable`, and `null handling`. Verify via adapter documentation and integration tests on the real configuration.

Example of sorting in the service for a small dataset:

```java
List<Product> products = new ArrayList<>();
repository.findAll().forEach(products::add);

Comparator<Product> order = Comparator
        .comparingLong(Product::getPrice)
        .reversed()
        .thenComparing(Product::getId);

products.sort(order);
```

This comparator sorts price descending, then ID ascending. Even when implementation approaches differ, sort criteria should remain consistent across pages and across APIs returning the same list.

## 11. Common Mistakes

**Sorting only by a property with many duplicate values.** Price or name can repeat; add a unique ID as a secondary key to determine order among entities with the same primary value.

**Using a non-unique secondary key.** If the secondary key still has duplicates, the ordering is not yet a total order. Append a final criterion that is the unique ID within the keyspace.

**Unintentionally reversing all criteria.** Descending price with ascending ID are two separate requirements. Declare each `Sort.Order` with its respective direction instead of reversing the entire Comparator after combining multiple criteria.

**Sorting after fetching a page.** This only sorts the contents of a single page, not the global order. Sort first, then paginate.

**Relying on Map iteration order.** Maps do not guarantee business ordering. Always specify an explicit sort when results require deterministic order.

**Ignoring null handling.** Null properties can be ordered differently depending on the adapter. Define explicit null rules and verify support.

**Assuming a secondary key prevents all duplicate records across pages.** It stabilizes ordering on the same dataset; data changes between requests can still cause offsets to shift.

**Using client-sent sort properties without validation.** Only allow properties and sort directions from the application's public allowlist.

## 12. Process for Choosing a Stable Order

When designing a query with sorting and pagination, follow this sequence:

1. Choose a business property as the primary criterion, such as `price`, `createdAt`, or `name`.
2. Choose `ASC` or `DESC` direction for the primary criterion.
3. Determine whether the property can have duplicate values.
4. If duplicates are possible, add a stable secondary key, usually the unique ID in the keyspace.
5. Choose the direction for each secondary key; do not assume all criteria share the same direction.
6. Define how null values are handled if data can contain nulls.
7. Apply sorting before pagination and keep the order identical across requests.
8. Evaluate the impact when data changes between page fetches; consider snapshots or keyset pagination if needed.
9. Verify that `Sort`/`Pageable` and required operators are supported by the adapter.

Reliable sort results require both a primary criterion and a secondary key sufficient to distinguish entities. When ordering is established before pagination, list APIs become more predictable and suffer fewer duplicate or missing record bugs caused by tied entries.
