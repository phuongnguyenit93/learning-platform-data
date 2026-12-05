# Applying Sort to Template, KeyValueQuery, and Repository

In the **SPRING_DATA_KEY_VALUE** module, Spring Data KeyValue allows sorting and paginating results when querying entities. `Sort` describes the ordering by one or more properties; `Pageable` describes the page to fetch, page size, and can also carry a `Sort`. These options can be passed into `KeyValueTemplate` together with `KeyValueQuery`, or used directly through a repository.

When using the Map adapter, keep in mind that data resides in process memory. Sorting by property typically requires scanning and comparing entities in the keyspace; pagination may be performed on the sorted result. Therefore, API support for `Sort` and `Pageable` does not mean the backend has indexes, physical pagination, or stable performance for large datasets.

## 1. Distinguishing Sort, Pageable, and Page

The three types serve different roles:

| Type | Role | Example |
|---|---|---|
| `Sort` | Describes ascending or descending order by property | `Sort.by("lastName")` |
| `Pageable` | Describes page number, page size, and ordering | `PageRequest.of(0, 20, sort)` |
| `Page<T>` | Contains page content along with metadata such as total elements and total pages | `Page<Customer>` |

`Sort` does not limit the number of results by itself. It only determines order. `Pageable` combines page position and page size, and can carry a `Sort`. `Page<T>` is the executed pagination result.

You can visualize the processing flow:

```mermaid
flowchart LR
    A[KeyValueQuery: filter condition] --> D[KeyValueTemplate or Repository]
    B[Sort: order] --> D
    C[Pageable: page + size + Sort] --> D
    D --> E[KeyValueAdapter]
    E --> F[Iterable or Page<Entity>]
```

## 2. Creating Sort with a Single Property

`Sort` belongs to Spring Data Commons. You can create ascending or descending order by entity property name:

```java
Sort ascending = Sort.by("lastName").ascending();
Sort descending = Sort.by("createdAt").descending();
```

Explicit syntax using `Sort.Direction`:

```java
Sort ascending = Sort.by(Sort.Direction.ASC, "lastName");
Sort descending = Sort.by(Sort.Direction.DESC, "createdAt");
```

The property name must correspond to the mapped property on the entity. If the entity has `createdAt`, use `createdAt`; do not arbitrarily use a SQL column name or the backend's physical key name.

Example entity:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String firstName;
    private String lastName;
    private Instant createdAt;

    // Constructors, getters, and setters
}
```

Sorting by `lastName` compares the `lastName` property of `Customer` objects, if the query engine/adapter supports that data type.

## 3. Sorting by Multiple Properties

Multiple `Sort.Order` instances can be combined. Declaration order determines priority: the first property is compared first; if two records are equal on that property, the system evaluates the next property.

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("firstName"),
        Sort.Order.asc("id")
);
```

In this example, data is sorted by last name, then first name, and finally by ID. ID is added as a secondary criterion to create a more stable order when multiple records share the same last and first name.

Ascending and descending directions can be combined:

```java
Sort sort = Sort.by(
        Sort.Order.asc("status"),
        Sort.Order.desc("createdAt")
);
```

Results are grouped by ascending `status`; within each group, newer records come first by descending `createdAt`.

## 4. Applying Sort to KeyValueTemplate and KeyValueQuery

`KeyValueQuery` describes filter criteria; `Sort` describes result order. These two parts can be passed separately when calling `KeyValueTemplate.find`.

Example finding active customers and sorting by last name, first name:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("firstName"),
        Sort.Order.asc("id")
);

Iterable<Customer> customers =
        keyValueTemplate.find(query, Customer.class, sort);
```

In the call above:

1. `query` restricts results to `Customer` instances with `status` equal to `ACTIVE`.
2. `Customer.class` identifies the target entity and keyspace metadata.
3. `sort` determines the order of entities matching the criteria.

If you need to read all entities of a type, you can use a query with no criteria as supported by the API of the version in use, or choose the repository `findAll(sort)` to clearly express the intent to read all with sorting.

## 5. Creating Pageable with PageRequest

`PageRequest` is an implementation of `Pageable`. Page numbers start at `0`; the first page is `0`, and the next page is `1`.

```java
Pageable firstPage = PageRequest.of(0, 20);
Pageable secondPage = PageRequest.of(1, 20);
```

The two objects above request the first 20 elements and the next 20 elements, respectively. You can attach a `Sort` directly in `PageRequest`:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
```

When using `Pageable`, there is no need to pass a separate `Sort` if ordering is already inside the pageable. When an API overload accepts `Pageable`, that object carries sort information along with page number and size.

## 6. Paginating with KeyValueTemplate

The template can accept `KeyValueQuery`, the entity class, and `Pageable` to return `Page<T>`:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("id")
);
Pageable pageable = PageRequest.of(0, 20, sort);

Page<Customer> page =
        keyValueTemplate.find(query, Customer.class, pageable);
```

You can read the page content and metadata:

```java
List<Customer> content = page.getContent();
long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
boolean hasNext = page.hasNext();
boolean hasPrevious = page.hasPrevious();
```

`Page<T>` contains the list of elements for the current page along with total element/page counts. To compute this metadata, the infrastructure may need to execute an additional count operation. Actual cost depends on the adapter and query engine.

## 7. Applying Sort and Pageable via Repository

Spring Data KeyValue repositories support sorting and pagination operations inherited from the corresponding repository infrastructure. With a concrete repository:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Sort all customers:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("firstName"),
        Sort.Order.asc("id")
);

Iterable<Customer> customers = customerRepository.findAll(sort);
```

Paginate all customers:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("lastName"), Sort.Order.asc("id"))
);

Page<Customer> page = customerRepository.findAll(pageable);
```

Repositories are suitable when operations are tied solely to the declared entity. Template is useful when you need to combine `KeyValueQuery` criteria with sorting or paging at the query level.

## 8. Combining Querying, Sorting, and Pagination in a Service

A service should accept search inputs, validate them, and then construct the query and pageable. For example:

```java
@Service
public class CustomerSearchService {

    private final KeyValueTemplate keyValueTemplate;

    public CustomerSearchService(KeyValueTemplate keyValueTemplate) {
        this.keyValueTemplate = keyValueTemplate;
    }

    public Page<Customer> findActiveCustomers(int pageNumber, int pageSize) {
        int safePage = Math.max(pageNumber, 0);
        int safeSize = Math.min(Math.max(pageSize, 1), 100);

        Criteria criteria = Criteria.where("status").is("ACTIVE");
        KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

        Sort sort = Sort.by(
                Sort.Order.asc("lastName"),
                Sort.Order.asc("firstName"),
                Sort.Order.asc("id")
        );
        Pageable pageable = PageRequest.of(safePage, safeSize, sort);

        return keyValueTemplate.find(query, Customer.class, pageable);
    }
}
```

Limiting `pageSize` prevents clients from requesting an excessively large page. In production applications, choose a limit suited to data volume and memory budget.

## 9. Stable Ordering and Secondary Criteria

If you sort only by a non-unique property, multiple records may share the same value. For instance, multiple customers have `lastName = "Nguyen"`. In that case, the order among records with the same last name is undefined without a secondary criterion.

Add a stable and unique property, usually the ID:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("id")
);
```

This is especially important when paginating. If records have the same sort values and the backend returns them in a non-deterministic order, a record may appear on different pages across calls. A unique secondary criterion makes ordering deterministic when data does not change.

Sort does not guarantee a consistent snapshot during concurrent writes. If a record is added, deleted, or has its sort property modified between two page reads, offset pagination can still cause records to shift between pages. For reports requiring an exact snapshot, you need a data snapshotting mechanism or a backend with appropriate transactions/snapshots.

## 10. Sort and Pageable Cost with the Map Adapter

The Map adapter stores data in memory and does not automatically create indexes for properties used in `Sort`. When sorting by a field, the adapter may need to retrieve entities in the keyspace, compare values, and produce a sorted result in memory.

With (n) elements, a general-purpose sort typically costs around (O(n \log n)), in addition to data reading and mapping costs. Offset-based pagination may still have to process most or all of the result set before selecting a page, depending on the implementation.

Notable consequences:

- Sorting by an unindexed property can be slow when the keyspace is large.
- Page metadata may require counting the total number of records.
- Pages with large offsets can be more expensive than the first page.
- Creating a `Page` does not mean data is loaded from the Map in small batches.
- Multiple concurrent pagination requests can simultaneously consume CPU and heap for sorting.

For small and bounded data, this approach is convenient for demos, internal tools, or temporary data. For large datasets, benchmark on real volumes and consider a backend supporting efficient indexing, sorting, and pagination.

## 11. Sort Properties and Data Types

Sorted properties must have values comparable according to rules supported by the adapter. Common types include numbers, strings, booleans, enums, or dates/times, though exact comparison behavior depends on mapping and the query engine.

Some notes:

- Strings are usually compared lexicographically; do not assume case is ignored automatically or a desired locale is applied.
- Dates and times should use a consistent type and clear timezone convention.
- Null values may be placed first/last or handled differently depending on the adapter; do not assume every backend respects every null-handling hint.
- Avoid sorting by custom objects without a supported comparator or comparison rule.
- Use entity property names and verify nested properties if sorting by a path like `address.city`.

## 12. Validating Sort Input from APIs

Do not convert a client-sent field string directly into `Sort` without validation. Use a whitelist of allowed sort properties:

```java
private static final Set<String> ALLOWED_SORT_FIELDS =
        Set.of("lastName", "firstName", "createdAt", "id");

Sort buildSort(String requestedField, boolean descending) {
    if (!ALLOWED_SORT_FIELDS.contains(requestedField)) {
        throw new IllegalArgumentException("Unsupported sort field");
    }

    Sort.Direction direction = descending
            ? Sort.Direction.DESC
            : Sort.Direction.ASC;

    return Sort.by(direction, requestedField).and(Sort.by("id"));
}
```

A whitelist ensures the API only permits sorting on properties that have been designed and tested. At the same time, limit page size and the number of sort criteria to avoid requests causing unnecessary processing cost.

For multi-tenant data, tenant conditions must be applied in the query before sorting and pagination. Do not fetch a global page and then filter by tenant on the client or after pagination, as that can leak data and produce underfilled pages.

## 13. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Sort order is not as expected | Wrong property name or data type lacks expected comparison rules | Check mapping and field type |
| Records with identical sort values swap positions | Sort lacks a unique secondary criterion | Add ID as a tie-breaker |
| First page is right, later pages duplicate/miss records | Data changed between calls or unstable order | Use deterministic sort; choose an appropriate mechanism if snapshots are needed |
| Page slows down as data grows | Sorting/counting/offset runs in memory or lacks indexes | Measure cost and consider another backend |
| Client requests an overly large page size | Pagination parameters are unbounded | Validate and enforce a maximum page size |
| Template does not return expected results | Wrong query, entity class, or template/adapter | Check criteria, keyspace, and adapter |
| Nulls or strings appear in unexpected order | Comparison semantics depend on adapter | Normalize data and test against the real backend |

## 14. Selection and Testing Workflow

When adding sorting or pagination to a query flow, follow these steps:

1. Identify the entity set to query and filter criteria using `KeyValueQuery` or a repository method.
2. Choose sort properties that have business meaning and are supported by the adapter.
3. Add a unique secondary criterion for stable ordering.
4. Choose `Sort` if only ordering is needed; choose `Pageable` if both page and page size are needed.
5. Use `KeyValueTemplate.find(query, type, sort/pageable)` or `repository.findAll(sort/pageable)` depending on operation scope.
6. Validate page number, page size, and the sort field whitelist at the API/service layer.
7. Test ordering, page boundaries, empty pages, the last page, duplicate sort keys, and special data types.
8. Measure performance with a keyspace size close to production.

`Sort` defines the order, `Pageable` defines the slice of data to retrieve, and `Page` provides both content and metadata. Applying them via Template lets you combine `KeyValueQuery` criteria with ordering and paging; applying them via a repository keeps business code cleaner when operating on a single entity. With the Map adapter, keep data scale and in-memory sorting cost under control; as requirements grow, choose a backend with suitable sorting and pagination capabilities.
