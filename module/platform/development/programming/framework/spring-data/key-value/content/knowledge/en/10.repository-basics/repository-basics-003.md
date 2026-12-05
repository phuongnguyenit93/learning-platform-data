# Role of CRUD and Paging Interfaces by Version

Spring Data Repository provides interfaces for applications to work with entities through a unified contract. **CrudRepository** defines basic create, read, update, and delete operations. **PagingAndSortingRepository** adds the ability to read data by pages and sort results. Starting in Spring Data 3.0, these two interfaces were decoupled: if a repository needs both CRUD and paging, extend both.

When using Spring Data KeyValue with the Map adapter, repositories let services work through interfaces instead of calling `KeyValueTemplate` directly. However, actual querying capabilities and paging performance still depend on the adapter in use.

## Objectives

After this lesson, you will be able to:

- Distinguish between `Repository`, `CrudRepository`, and `PagingAndSortingRepository`.
- Use basic CRUD operations through a repository.
- Understand the inheritance change between CRUD and paging starting from Spring Data 3.0.
- Choose the appropriate interface according to your Spring Data version.
- Read `Page` results and build paging and sorting requests.
- Recognize paging limitations when using an in-memory storage adapter.

## 1. Repository as a Data Access Contract

Spring Data provides interfaces at multiple levels of abstraction:

| Interface | Role |
|---|---|
| `Repository<T, ID>` | Root marker interface used to identify a repository and bind the entity type and ID type. |
| `CrudRepository<T, ID>` | Provides basic CRUD operations. |
| `PagingAndSortingRepository<T, ID>` | Provides paged read and sorting operations. |
| `ListCrudRepository<T, ID>` | CRUD variant returning `List` instead of `Iterable` for collection methods, available since Spring Data 3.0. |

`T` is the entity type managed by the repository; `ID` is the type of the identifier property. Example of `Product` using a `String` ID:

~~~java
public interface ProductRepository
        extends CrudRepository<Product, String> {
}
~~~

This interface describes the operational contract. Spring Data creates the implementation during application context startup through the configured repository infrastructure.

With Spring Data KeyValue using the Map adapter, the application needs to register Map repository scanning and provide the corresponding `KeyValueTemplate`. Example basic configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class MapRepositoryConfiguration {

    @Bean
    public KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
~~~

The package name in `basePackages` should point to the package containing the application's repositories. Entities still need appropriate metadata, such as `@Id` and `@KeySpace`, so the KeyValue infrastructure can determine the keyspace and ID.

## 2. Operations in CrudRepository

`CrudRepository<T, ID>` provides the standard CRUD contract:

| Method | Purpose |
|---|---|
| `save(entity)` | Saves an entity; the implementation decides how to insert or update based on entity state. |
| `saveAll(entities)` | Saves a collection of entities. |
| `findById(id)` | Finds a single entity by ID, returning `Optional`. |
| `existsById(id)` | Checks whether an entity exists for the given ID. |
| `findAll()` | Reads all entities. |
| `findAllById(ids)` | Reads entities whose IDs are in the provided collection. |
| `count()` | Counts entities. |
| `deleteById(id)` | Deletes by ID. |
| `delete(entity)` | Deletes the specified entity. |
| `deleteAll()` | Deletes all entities belonging to the repository. |

Example repository:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
~~~

Service using the repository:

~~~java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<Product> find(String id) {
        return products.findById(id);
    }

    public Product save(Product product) {
        return products.save(product);
    }

    public boolean exists(String id) {
        return products.existsById(id);
    }

    public void delete(String id) {
        products.deleteById(id);
    }
}
~~~

The service depends on the repository interface. Creating the implementation, invoking `KeyValueTemplate`, and delegating to the adapter are managed by Spring Data.

### How Does save Differ from insert?

`CrudRepository.save` is the entity persistence contract. The repository implementation may decide to use an insert or update operation based on its new-entity detection mechanism (`isNew`). Therefore, you should not treat `save` as an alias for `insert`.

In `KeyValueTemplate`, `insert` is meant for creating a new record and may throw an error if the key already exists. `update` is meant for updating a record according to the adapter contract. When using a repository, understand how the implementation detects new entities and chooses the corresponding save operation.

## 3. What Does PagingAndSortingRepository Add?

When a dataset is large, returning all entities with `findAll()` can consume excessive memory and time. `PagingAndSortingRepository<T, ID>` adds two access forms:

- `findAll(Sort sort)`: retrieves data in sorted order.
- `findAll(Pageable pageable)`: retrieves a single page of data.

Example repository declaration with paging:

~~~java
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductPagingRepository
        extends PagingAndSortingRepository<Product, String> {
}
~~~

In practice, this interface can be combined with `CrudRepository` to get both sets of capabilities, depending on the Spring Data version.

### Creating a Paging Request

`PageRequest` is an implementation of `Pageable`. Page numbers are zero-based:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Direction.ASC, "name")
);

Page<Product> page = repository.findAll(pageable);
~~~

The example above requests the first page, up to 20 products, sorted by the `name` property in ascending order.

- The first page has index `0`.
- The next page has index `1`.
- The page size is `20`.
- `Sort` specifies the property and sort direction.

### Reading Page Results

`Page<T>` contains the page content along with metadata about the entire result set:

~~~java
List<Product> content = page.getContent();

long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
int currentPage = page.getNumber();
int pageSize = page.getSize();

boolean hasNext = page.hasNext();
~~~

| Method | Meaning |
|---|---|
| `getContent()` | List of entities in the current page. |
| `getTotalElements()` | Total number of entities matching the query. |
| `getTotalPages()` | Total number of pages. |
| `getNumber()` | Current page index, starting from 0. |
| `getSize()` | Requested page size. |
| `getNumberOfElements()` | Actual number of elements in the current page. |
| `hasNext()` | Whether there is a next page. |
| `hasPrevious()` | Whether there is a previous page. |

If there is no data, `getContent()` returns an empty list. Do not assume the first page always contains a full page size of elements.

## 4. Key Change Starting in Spring Data 3.0

An important change to note when upgrading is the inheritance relationship between `PagingAndSortingRepository` and `CrudRepository`.

### Before Spring Data 3.0 (e.g., Spring Data 2.x)

`PagingAndSortingRepository` extended `CrudRepository`. Therefore, extending `PagingAndSortingRepository` alone gave a repository both CRUD and paging/sorting.

~~~java
// Spring Data 2.x
public interface ProductRepository
        extends PagingAndSortingRepository<Product, String> {
}
~~~

### From Spring Data 3.0 Onward

`PagingAndSortingRepository` no longer extends `CrudRepository`. The two interfaces are independent so applications can opt into only the capabilities they need.

If both CRUD and paging/sorting are required, declare both:

~~~java
// Spring Data 3.x+
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends CrudRepository<Product, String>,
                PagingAndSortingRepository<Product, String> {
}
~~~

If you only need paging and sorting, you can extend just `PagingAndSortingRepository`. If you only need CRUD, extend just `CrudRepository`.

### ListCrudRepository in Spring Data 3.0+

Spring Data 3.0 added `ListCrudRepository` for applications that want collection-returning methods to return `List` instead of `Iterable`.

~~~java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends ListCrudRepository<Product, String>,
                PagingAndSortingRepository<Product, String> {
}
~~~

`ListCrudRepository` provides CRUD with a `List` return type for collection operations. `PagingAndSortingRepository` still provides methods accepting `Pageable` and `Sort`. Combining them avoids manually converting `Iterable` to `List` for those CRUD methods.

### Interface Selection Table by Version

| Need | Spring Data 2.x | Spring Data 3.x and Later |
|---|---|---|
| CRUD only | `CrudRepository` | `CrudRepository` or `ListCrudRepository` |
| Paging/sorting only | `PagingAndSortingRepository` | `PagingAndSortingRepository` |
| CRUD + paging/sorting | `PagingAndSortingRepository` | Extend both `CrudRepository` and `PagingAndSortingRepository` |
| CRUD returning List + paging/sorting | Convert from `Iterable` manually if needed | `ListCrudRepository` + `PagingAndSortingRepository` |

Check the actual Spring Data Commons version in your project's dependency tree or dependency management. Do not infer exact APIs solely from the Java version or Spring Framework name.

## 5. Sorting Data with Sort

`Sort` represents result ordering. You can sort ascending or descending:

~~~java
import org.springframework.data.domain.Sort;

Sort ascending = Sort.by("name");

Sort descending = Sort.by(
    Sort.Order.desc("name")
);

Sort byPriceThenName = Sort.by(
    Sort.Order.asc("price"),
    Sort.Order.asc("name")
);
~~~

You can pass `Sort` into the repository:

~~~java
Iterable<Product> productsByName =
    repository.findAll(Sort.by(Sort.Direction.ASC, "name"));
~~~

Property names in `Sort` must match entity properties accessible by the mapping/repository. For example, `name` is a property on `Product`; `product_name` is only valid if it is actually a mapped property supported by the repository.

When sorting by multiple properties, the declaration order in `Sort` determines precedence: first by the primary property, and on ties by the subsequent property.

## 6. Paging and Sorting with the Map Adapter

`MapKeyValueAdapter` stores data in memory. The repository abstraction can expose paging and sorting APIs, but you should not assume every adapter executes queries the same way or has the same performance.

With an in-memory store, the implementation may have to scan the dataset, sort it, and then slice out the page elements. Therefore:

- A small page size does not mean the adapter only reads that many elements.
- `Sort` may need to compare many values before producing the page.
- Creating a `Page` may require knowing the total count of matching elements.
- Cost depends on dataset size, how the adapter executes queries, and comparators/mapping.

In dedicated data stores, an adapter may push sorting and paging down to the storage engine. With the Map adapter, treat this as a way to practice the API and verify actual behavior, not as a guarantee of indexed-database performance.

### Example Service Returning Page

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final ProductRepository products;

    public ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    public Page<Product> findProducts(Pageable pageable) {
        return products.findAll(pageable);
    }
}
~~~

A controller or calling layer can construct a `Pageable` from `page`, `size`, and `sort` parameters. You should cap page size at the API boundary to prevent requests for overly large pages.

## 7. Common Mistakes When Using Repositories

**Assuming PagingAndSortingRepository always includes CRUD.** That was true under the old inheritance hierarchy, but is no longer true starting in Spring Data 3.0. When upgrading, add `CrudRepository` or `ListCrudRepository` if needed.

**Confusing Iterable and List.** `CrudRepository` returns `Iterable` for several collection operations. If code needs `List`, use `ListCrudRepository` in supported versions or convert explicitly.

**Using a 1-based page index.** `PageRequest` uses a 0-based index. If an API accepts 1-based page numbers, convert at the boundary and validate against zero or negative values.

**Not limiting page size.** Clients can request very large page sizes, increasing memory and processing time. Validate and enforce a maximum limit.

**Sorting by a non-existent property name.** Check entity property names and the adapter's mapping rules.

**Assuming paging is always efficient.** The Map adapter may have to scan or sort data in memory. Benchmark with the expected dataset size.

**Using CRUD save without understanding entity newness.** The repository implementation decides between insert and update based on new-entity detection. Ensure the ID and `isNew` rules align with your entity lifecycle.

## 8. Self-Check

1. Which groups of operations does `CrudRepository<T, ID>` provide?
2. Which two capabilities does `PagingAndSortingRepository` add?
3. Why must you extend both `CrudRepository` and `PagingAndSortingRepository` starting in Spring Data 3.0 if you want both CRUD and paging?
4. Does `PageRequest` start counting pages at 0 or 1?
5. How does `Page.getTotalElements()` differ from `Page.getNumberOfElements()`?
6. How does `ListCrudRepository` help compared to `CrudRepository`?
7. Why should you not assume `MapKeyValueAdapter` paginates at a cost comparable to an indexed database?

**Answer Hints:** CRUD includes create/read/update/delete; paging and sorting are the added capabilities; from 3.0 onward the two interfaces are independent; page indexes start at 0; `totalElements` is the total matching result count whereas `numberOfElements` is the element count on the current page; `ListCrudRepository` returns `List` for collection operations; the Map adapter may have to scan and sort data in memory.

## Conclusion

`CrudRepository` provides the foundational CRUD contract, while `PagingAndSortingRepository` adds paging and sorting. Before Spring Data 3.0, the paging repository extended CRUD; from 3.0 onward, the two interfaces are independent, so both must be combined when an application needs the full feature set. `ListCrudRepository` is an option that returns `List` for collection operations in newer versions. With Spring Data KeyValue, configure the repository infrastructure with the proper adapter and evaluate paging/sorting capabilities based on the storage implementation in use.
