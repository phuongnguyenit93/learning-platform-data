# Combining CRUD with Sorting After the Hierarchy Change in Spring Data 3.0

Since Spring Data 3.0, `PagingAndSortingRepository` no longer extends `CrudRepository`. A repository extending only the sorting interface will no longer automatically have `save`, `findById`, `deleteById`, or the no-arg `findAll()`.

To use both CRUD and sorting/paging in Commons interfaces, explicitly combine the required contracts. If you want typical multi-element results to have type `List`, combine `ListCrudRepository` with `ListPagingAndSortingRepository`.

This lesson belongs to the **Repository Interfaces** chapter of the `SPRING_DATA_COMMONS` module. The goal is to read the hierarchy accurately, choose interfaces based on needs, and migrate older code to the 3.0+ structure while preserving the right domain type, ID type, and return types.

## 1. What Changed?

### 1.1. Before Spring Data 3.0

In the pre-3.0 hierarchy, the synchronous sorting branch went through CRUD:

```text
Repository<T, ID>
└── CrudRepository<T, ID>
    └── PagingAndSortingRepository<T, ID>
```

Consequently, an interface like the following could use both CRUD and paging/sorting through inheritance:

```java
public interface ProductRepository
        extends PagingAndSortingRepository<Product, Long> {
}
```

In older code, this declaration may have been used for both `save(product)` and `findAll(pageable)`.

### 1.2. From Spring Data 3.0 Onward

CRUD and paging/sorting became two separate branches:

```text
Repository<T, ID>
├── CrudRepository<T, ID>
│   └── ListCrudRepository<T, ID>
└── PagingAndSortingRepository<T, ID>
    └── ListPagingAndSortingRepository<T, ID>
```

You can see the difference directly in source code: in 2.7.0, `PagingAndSortingRepository` extended `CrudRepository`; in 3.0.0, it extends `Repository`. [Source 2.7.0](https://github.com/spring-projects/spring-data-commons/blob/2.7.0/src/main/java/org/springframework/data/repository/PagingAndSortingRepository.java), [Source 3.0.0](https://github.com/spring-projects/spring-data-commons/blob/3.0.0/src/main/java/org/springframework/data/repository/PagingAndSortingRepository.java)

Adding `Sort` or `Pageable` to calls does not add CRUD to the hierarchy. To expose both groups of methods, the repository must extend or declare the appropriate contracts.

Commons documentation also notes this change for the corresponding reactive, RxJava, and coroutine sorting branches. [Spring Data Commons — Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html)

### 1.3. Quick Reference Diagram

In the following diagram, inheritance arrows point toward the parent interface; generic parameters are omitted for readability.

```mermaid
classDiagram
    Repository <|-- CrudRepository
    Repository <|-- PagingAndSortingRepository
    CrudRepository <|-- ListCrudRepository
    PagingAndSortingRepository <|-- ListPagingAndSortingRepository
    ListCrudRepository <|-- ProductRepository
    ListPagingAndSortingRepository <|-- ProductRepository
```

`ProductRepository` at the bottom combines both branches. It does not need two different domain types or two separate beans to perform both groups of operations.

## 2. Which Methods Does Each Interface Expose?

The table below examines inherited methods, before the application declares additional query methods.

| Method | Only `CrudRepository` | Only `PagingAndSortingRepository` | Combining both |
| --- | --- | --- | --- |
| `save(entity)` | Yes | No | Yes |
| `findById(id)` | Yes | No | Yes |
| `existsById(id)` | Yes | No | Yes |
| `deleteById(id)` | Yes | No | Yes |
| `count()` | Yes | No | Yes |
| `findAll()` | Yes, returns `Iterable<T>` | No | Yes |
| `findAll(Sort)` | No | Yes, returns `Iterable<T>` | Yes |
| `findAll(Pageable)` | No | Yes, returns `Page<T>` | Yes |

The two primary methods of `PagingAndSortingRepository` are:

```java
Iterable<T> findAll(org.springframework.data.domain.Sort sort);

org.springframework.data.domain.Page<T> findAll(
        org.springframework.data.domain.Pageable pageable);
```

The key point to remember is that `findAll()` and `findAll(Sort)` are two distinct overloads. Having the method taking `Sort` does not automatically create the no-arg method.

A repository can declare its own query methods taking `Sort` or `Pageable` as supported by the module. Therefore, the table does not mean every paginated query must extend `PagingAndSortingRepository`; the table describes the inherited base methods.

## 3. Basic Combination: CRUD and Paging/Sorting

With Spring Data Commons 3.0+, explicitly declare both interfaces:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long>,
                PagingAndSortingRepository<Product, Long> {
}
```

All of the following calls are in the contract:

```java
Product saved = products.save(product);

java.util.Optional<Product> found =
        products.findById(saved.getId());

Iterable<Product> all = products.findAll();

Iterable<Product> sorted = products.findAll(
        org.springframework.data.domain.Sort.by("name", "id"));

org.springframework.data.domain.Page<Product> firstPage =
        products.findAll(
                org.springframework.data.domain.PageRequest.of(0, 20));
```

The example assumes `products` is a `ProductRepository` bean, `product` is a valid domain object, and the storage module is configured. `Product` has properties `id` and `name` per the model in Section 5.

Both branches must bind the same `Product` and `Long`. Do not combine a branch managing `Product` with another branch managing a different domain type or ID type in the same interface.

Declaring multiple interfaces is contract composition. It does not require you to manually write the body of `save` or implement `findAll(Sort)` when the module already supplies those operations.

### When to Choose This Approach?

Suitable when existing code wants to preserve the `Iterable`-based return types of the traditional CRUD/sorting contracts while explicitly restoring the separated capability.

If callers routinely need `List`, choose the variants in the next section instead of casting results.

## 4. Combining the Two `List`-Returning Variants

Since 3.0, `ListCrudRepository` provides a CRUD variant returning `List` on the corresponding multi-element methods. This interface still extends `CrudRepository`. [ListCrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/ListCrudRepository.html)

`ListPagingAndSortingRepository` extends `PagingAndSortingRepository` and narrows the result type of `findAll(Sort)` to `List<T>`. [ListPagingAndSortingRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/ListPagingAndSortingRepository.html)

Combine them:

```java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.ListPagingAndSortingRepository;

public interface ProductRepository
        extends ListCrudRepository<Product, Long>,
                ListPagingAndSortingRepository<Product, Long> {
}
```

The `ProductRepository` declarations in this lesson are alternative options. Within one package, use only one declaration matching your chosen option.

### 4.1. Result Types After Combining

| Method | Result type |
| --- | --- |
| `save(product)` | Entity type per the generic signature of `save` |
| `findById(id)` | `Optional<Product>` |
| `findAll()` | `List<Product>` |
| `findAllById(ids)` | `List<Product>` |
| `saveAll(entities)` | `List<S>` with `S extends Product` |
| `findAll(sort)` | `List<Product>` |
| `findAll(pageable)` | `Page<Product>` |

Example:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

List<Product> all = products.findAll();

List<Product> sorted = products.findAll(
        Sort.by("name").ascending()
                .and(Sort.by("id").ascending()));

Page<Product> page = products.findAll(
        PageRequest.of(0, 20, Sort.by("id")));

List<Product> content = page.getContent();
```

`findAll(Pageable)` still returns `Page`. If you only need the page's list of items, call `getContent()` on the result; do not arbitrarily change the inherited method's return type to `List`.

### 4.2. `List` Does Not Mean Already Sorted

`ListCrudRepository.findAll()` returns a list, yet that signature specifies no ordering by any property.

To guarantee a specific order, use the method taking `Sort` or a `Pageable` carrying a sort. Do not rely on the order observed in a single database run.

`ListCrudRepository` also does not automatically add `findAll(Sort)`. That capability comes from the combined sorting branch.

### 4.3. Cross-Combining Is Possible, but Read Results Carefully

| Combined declaration | `findAll()` | `findAll(Sort)` |
| --- | --- | --- |
| `CrudRepository` + `PagingAndSortingRepository` | `Iterable<T>` | `Iterable<T>` |
| `ListCrudRepository` + `PagingAndSortingRepository` | `List<T>` | `Iterable<T>` |
| `CrudRepository` + `ListPagingAndSortingRepository` | `Iterable<T>` | `List<T>` |
| `ListCrudRepository` + `ListPagingAndSortingRepository` | `List<T>` | `List<T>` |

Each branch controls its own group of signatures. If the goal is to receive `List` from both corresponding overloads, choosing both `List` variants is easier to read.

There is no need to also write `CrudRepository` when already extending `ListCrudRepository` just to regain CRUD, because that inheritance relationship remains intact.

## 5. Hands-on Example with Domain and Service

To provide a concrete example, this section uses a JPA entity. Commons interfaces do not require every data store to use JPA annotations; implementation details must be adapted to your module.

Assume the project already includes Spring Data Commons 3.0+, a compatible Spring Data JPA, repository scanning, a datasource, and a transaction manager. Do not manually pin a separate Commons version if your platform BOM already manages the dependency versions.

### 5.1. `Product` Domain

```java
import java.math.BigDecimal;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;
    private BigDecimal price;
    private boolean active;

    protected Product() {
    }

    public Product(String name, BigDecimal price, boolean active) {
        this.name = name;
        this.price = price;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }
}
```

In the example, the repository chooses `<Product, Long>`. The names `name`, `price`, and `id` in sorts are properties of the Java model; do not substitute arbitrary SQL column names.

### 5.2. Repository for the Hands-on Example

```java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.ListPagingAndSortingRepository;

public interface ProductRepository
        extends ListCrudRepository<Product, Long>,
                ListPagingAndSortingRepository<Product, Long> {
}
```

This contract exposes write operations, lookup by ID, reading all, sorting, and paging.

### 5.3. Service Using Both Groups of Operations

```java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public Product create(String name, BigDecimal price) {
        return products.save(new Product(name, price, true));
    }

    @Transactional(readOnly = true)
    public List<Product> listByName() {
        Sort sort = Sort.by("name").ascending()
                .and(Sort.by("id").ascending());

        return products.findAll(sort);
    }

    @Transactional(readOnly = true)
    public Page<Product> pageByPrice(int pageNumber, int pageSize) {
        if (pageNumber < 0) {
            throw new IllegalArgumentException(
                    "pageNumber must be greater than or equal to 0");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                    "pageSize must be between 1 and 100");
        }

        Sort sort = Sort.by("price").ascending()
                .and(Sort.by("id").ascending());

        return products.findAll(
                PageRequest.of(pageNumber, pageSize, sort));
    }
}
```

The page size limit in the example is a service rule, not a fixed Commons limit. `PageRequest` indexes pages from 0, so `pageNumber = 0` is the first page.

The `id` criterion is added to keep ordering deterministic when multiple products share the same name or price. Even with explicit ordering, offset-based pagination can still shift when data changes between reads.

`listByName()` returns all data per the `findAll(Sort)` contract. Sorting does not automatically cap row count. For large listing screens, a paginated method better matches the need to fetch only a portion of results.

The transaction annotations here belong to the example's Spring/JPA integration. They are not an automatic consequence of adding a sorting interface.

## 6. Understanding `Sort`, `Pageable`, and Overloads Correctly

### 6.1. Sorting the Entire Result Set

```java
Sort sort = Sort.by("price").descending()
        .and(Sort.by("id").ascending());

List<Product> result = products.findAll(sort);
```

The call expresses ordering over the method's result set. The storage module translates this request into the corresponding mechanism; in JPA, the provider and database participate in execution.

It does not mean the application must load everything and call `List.sort(...)` itself. Nor does it mean every expression or property path is supported by every module.

### 6.2. Paging Can Already Carry Sorting

```java
PageRequest request = PageRequest.of(
        0,
        20,
        Sort.by("name").ascending()
                .and(Sort.by("id").ascending()));

Page<Product> result = products.findAll(request);
```

`Pageable` carries page number, page size, and sort. With this base overload, there is no need to invent a `findAll(pageable, sort)` call; that method is not provided by the two interfaces in the example.

`Page` carries page content and total metadata. Producing total metadata may require a count query; do not assume a single repository call generates only one database query. Some cases can infer the total from the results and skip the count query.

### 6.3. Do Not Pass `null` to Express "Unsorted"

Use values that express intent:

```java
List<Product> withoutRequestedOrder =
        products.findAll(Sort.unsorted());

Page<Product> withoutPaging =
        products.findAll(
                org.springframework.data.domain.Pageable.unpaged());
```

`Sort.unsorted()` means no specific ordering is requested. It does not guarantee results preserve a fixed order across calls.

`Pageable.unpaged()` does not bound results by page. Distinguish it from requesting a small first page.

A call like `findAll(null)` can also be ambiguous at compile time because `Sort` and `Pageable` are two distinct parameter types for the overloads.

### 6.4. Do Not Cast `Iterable` to `List` Based on One Run

If the contract only returns `Iterable<Product>`, caller code should not cast directly to `List<Product>` simply because an implementation was once observed returning a list.

Choose the `List` variant when that is the desired contract, or convert the result deliberately. The declared return type is the reliable basis for stable code.

## 7. Reference Types in Services Must Also Reflect Needs

A bean may implement the full `ProductRepository`, yet Java code only sees methods through the static type of the variable.

Example:

```java
org.springframework.data.repository
        .PagingAndSortingRepository<Product, Long> browseView = products;

browseView.findAll(Sort.by("id"));

// Not present on type browseView since Spring Data 3.0:
// browseView.save(product);
```

A `save` error in this situation is not resolved merely because the concrete repository already combines CRUD. The `browseView` variable still has a type that exposes only the sorting branch.

If the service genuinely needs writes and sorted reads, the constructor should accept the combined contract, such as `ProductRepository`.

If the service only needs to browse data, a narrow type can be an intentional design choice. Do not cast back just to call additional methods outside the chosen role.

Similarly, a variable typed as `CrudRepository<Product, Long>` does not see `findAll(Sort)` simply because the underlying bean also implements the sorting interface.

## 8. Creating a Base Repository to Reuse the Combination

When multiple domains need both CRUD and paging/sorting, you can create an intermediate interface:

```java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.ListPagingAndSortingRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface CrudAndSortingRepository<T, ID>
        extends ListCrudRepository<T, ID>,
                ListPagingAndSortingRepository<T, ID> {
}
```

Concrete repository binds the types:

```java
public interface ProductRepository
        extends CrudAndSortingRepository<Product, Long> {
}
```

`@NoRepositoryBean` is placed on the intermediate interface so the infrastructure does not try to create a repository bean for the unbound generics there. You do not need to write a custom implementation class just because you created a base interface.

Keep `ID` as a type parameter if the system has domains using `Long`, `UUID`, or composite keys. Only fix `Long` on the base repository when that is genuinely a convention across the entire domain group.

A base interface exposing full CRUD also exposes write and delete operations to child repositories. If a group of repositories only needs reads via specific queries, consider a narrower contract instead of extending everything just to get a pagination method.

## 9. Specialized Interfaces Like `JpaRepository` Already Combine Both

JPA applications can use:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long> {
}
```

In the JPA hierarchy from 3.0 onward, `JpaRepository` already combines `ListCrudRepository` and `ListPagingAndSortingRepository` while also providing other JPA capabilities. Thus, there is no need to re-add those two interfaces just to get CRUD alongside sorting. [JpaRepository 3.0.0 source](https://github.com/spring-projects/spring-data-jpa/blob/3.0.0/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/JpaRepository.java)

The choice depends on the contract you want to expose:

| Need | Declaration approach |
| --- | --- |
| Basic CRUD per Commons | `CrudRepository` or `ListCrudRepository` |
| Only base paging/sorting methods | Appropriate `PagingAndSortingRepository` branch |
| CRUD and paging/sorting per Commons | Combine both branches |
| Using JPA capabilities along with CRUD/paging/sorting | `JpaRepository` |
| Only a few business queries | Narrow contract with only needed methods |

Do not switch to `JpaRepository` if the application uses a different data store just to fix a missing `save` error. In that case, choose interfaces and modules appropriate to the technology.

Combining Commons interfaces also does not automatically determine whether a repository belongs to JPA, MongoDB, or another module. When multiple Spring Data modules are present, scanning configuration, domain mapping, and module-detection signals must remain unambiguous.

## 10. A Query Taking `Pageable` Does Not Require Extending the Entire Sorting Branch

Suppose a feature only needs to fetch active products by page. You can expose a narrow contract:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface ProductBrowseRepository
        extends Repository<Product, Long> {

    Page<Product> findByActiveTrue(Pageable pageable);
}
```

This example assumes the module supports the derived query and paginated return type. The `active` property comes from `Product` in the hands-on section.

The method takes `Pageable` because the query signature itself asks for it, not because the repository inherited `findAll(Pageable)`. This contract does not automatically expose `save` or `findAll(Sort)`.

Distinguish two questions:

- Which base CRUD/paging/sorting methods do you want to inherit?
- Which query methods with their own parameters and return types do you want to declare?

The 3.0 branch split directly concerns the first question. It does not remove the ability of query methods to accept special parameters supported by the module's mechanism.

Omitting write methods helps express the repository API's role. Application data access permissions still must be designed in the appropriate layers.

## 11. Reactive and Other Models

The explicit combination principle also applies to the corresponding pairs:

| Model | CRUD branch | Sorting branch |
| --- | --- | --- |
| Reactor | `ReactiveCrudRepository` | `ReactiveSortingRepository` |
| RxJava 3 | `RxJava3CrudRepository` | `RxJava3SortingRepository` |
| Kotlin coroutine | `CoroutineCrudRepository` | `CoroutineSortingRepository` |

Example Reactor base interface:

```java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import org.springframework.data.repository.reactive.ReactiveSortingRepository;

@NoRepositoryBean
public interface ReactiveCrudAndSortingRepository<T, ID>
        extends ReactiveCrudRepository<T, ID>,
                ReactiveSortingRepository<T, ID> {
}
```

Concrete repositories must bind the domain, ID, and use the corresponding reactive module. Renaming a JPA repository interface does not make its access path reactive.

`ReactiveSortingRepository` provides `Flux<T> findAll(Sort)`. It does not provide a base `findAll(Pageable)` overload returning `Page<T>` like the synchronous branch. Reactive pagination design must account for the specific query and module capabilities. [ReactiveSortingRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/reactive/ReactiveSortingRepository.html)

Do not combine a synchronous CRUD branch with a reactive sorting branch just to gather method names. You need a consistent execution model and return types.

## 12. Migrating Legacy Code to the 3.0+ Structure

### Step 1: Identify the Contracts Currently Used

Inspect repository declarations and base interfaces. Also inspect the types used by services, helpers, or injection configurations.

A child repository may already have been updated while a base interface or service parameter still carries only the sorting branch type.

### Step 2: List Actual Needs

| What caller code needs | Capability to expose |
| --- | --- |
| `save`, `deleteById` | CRUD |
| `findById` | CRUD or an explicitly declared lookup-by-ID method |
| `findAll()` | CRUD |
| `findAll(Sort)` | Sorting |
| `findAll(Pageable)` | Synchronous paging/sorting |
| `findByActiveTrue(Pageable)` | Declared query method supported by the module |

If legacy code used both groups, combining both branches is the direct fix.

### Step 3: Choose Desired Result Types

Keep `CrudRepository` + `PagingAndSortingRepository` if you want to continue with `Iterable` contracts. Choose the `List` variants if you want to expose corresponding list types.

Do not treat switching to `List` as an automatic query optimization. It changes the exposed result type without changing filtering, sorting, or data bounds.

### Step 4: Update Related Reference Types

Check constructors, fields, and method parameters in the calling layer. A variable typed solely as `PagingAndSortingRepository` still cannot see CRUD methods.

Do not add casts or raw types to mask missing-method errors; adjust the contract to match its actual role.

### Step 5: Verify in a Hands-on Project

Checklist when applying to a configured project:

- Caller code for CRUD and sorting compiles against the intended repository type.
- The repository bean is created by the expected storage module.
- A save and lookup-by-ID operation works with the chosen domain/ID.
- Sorting results match the requested properties.
- Page results have the expected content, size, and metadata for the test data.
- Data with duplicate sort values is covered with an appropriate secondary sort criterion.

This is a verification guide for learners applying the lesson, not a report that the examples were executed against a specific project.

## 13. Common Misconceptions

| Claim or error | Accurate understanding |
| --- | --- |
| "Having PagingAndSortingRepository always gives save" | From 3.0 onward, a matching CRUD contract must be added |
| "ListPagingAndSortingRepository already includes ListCrudRepository" | These two branches are separate |
| "Having ListCrudRepository makes findAll(Sort) available" | Requires the sorting branch or a separate declared method |
| "findAll() and findAll(Sort) belong to the same contract" | These are two overloads; each branch exposes its own group of methods |
| "A service variable with sorting type can still call save because the bean has it" | The compiler checks against the variable's static type |
| "Pageable already has a sort, yet Sort must also be passed to findAll" | The base overload takes only Pageable, which already holds sort |
| "Returning List means results are already sorted" | Specify an explicit sort request if deterministic order is needed |
| "Sorting means fetching only one page" | Sorting does not automatically limit element count |
| "Switching to JpaRepository fixes every data store" | Specialized interfaces must match the storage module |
| "Combining interfaces automatically enables auditing or projections" | Those features still require their own contracts, mappings, and integration |

If you encounter parameter mismatch errors with `Pageable` or `Sort`, check that imports belong to `org.springframework.data.domain`. Similarly named classes from other libraries do not replace Commons abstractions.

## 14. Reinforcement Exercises

### Scenario A: Losing `save` After an Upgrade

A repository extends only `PagingAndSortingRepository<Product, Long>`. Service code calls both `save` and `findAll(PageRequest.of(0, 20))`.

**How to fix:** add the matching CRUD branch or use a specialized interface that already combines both. If the service currently accepts the pure sorting type, adjust that type to reflect the write requirement.

### Scenario B: Wanting Both Overloads to Return `List`

The development team wants both `findAll()` and `findAll(Sort)` to return `List<Product>`.

**How to choose:** combine `ListCrudRepository` with `ListPagingAndSortingRepository`. `findAll(Pageable)` still returns `Page<Product>`.

### Scenario C: Repository Reading Only One Query

A screen only needs `findByActiveTrue(Pageable)` and does not need writes or full reads.

**How to choose:** declare the needed query method in a narrow contract with module support. You do not have to extend full CRUD just to use `Pageable` in this query.

### Scenario D: Reactive Sorting Needing Data Saves

A reactive repository extends only `ReactiveSortingRepository`, yet caller code needs `save`.

**How to choose:** combine `ReactiveCrudRepository` within the reactive model and proper module. Do not introduce synchronous `CrudRepository` just to get a save method.

When choosing interfaces from Spring Data 3.0 onward, examine each capability branch, result type, and caller reference type separately. Declaring the right CRUD part together with the sorting/paging part ensures the repository clearly exposes the operations your application genuinely needs.
