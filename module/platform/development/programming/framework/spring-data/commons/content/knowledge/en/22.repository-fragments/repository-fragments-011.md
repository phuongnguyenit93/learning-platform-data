# Distinguishing the Fragment Model from the Legacy Single Repository-Named Implementation Style

In the **Repository fragments** chapter of Spring Data Commons, there is an easily overlooked distinction: a `ProductRepositoryImpl` class tied to the main repository under the legacy convention does not have the same design role as a `ProductSearchImpl` class implementing a `ProductSearch` fragment.

Both approaches can use the `Impl` postfix. The distinction lies in **which interface owns the extension contract, which name the implementation is recognized under, and how the repository is composed**. Understanding this helps you read legacy code, avoid misnaming classes, and migrate to the fragment model while keeping application behavior under control.

This lesson sits within Spring Data Commons: the repository and composition mechanisms shared across modules. Concrete data access examples use Spring Data JPA; parts relying on `EntityManager` must be replaced with the appropriate mechanism if using MongoDB or another data store.

## 1. Four components to name accurately

Before comparing, separate the roles clearly:

| Component | Role | Example |
| --- | --- | --- |
| Main repository interface | API used by the application; combines CRUD, queries, and extensions | `ProductRepository` |
| Fragment interface | Declares a group of extension methods with a clear responsibility | `ProductSearch` |
| Fragment implementation | Provides execution logic for the fragment contract | `ProductSearchImpl` |
| Module's base implementation | Executes foundational repository methods for the data store | `SimpleJpaRepository` in JPA |

`ProductRepository` is typically supplied by Spring Data as a proxy. A class with the `Impl` postfix is not automatically the object implementing that entire proxy's contract.

For instance, a `ProductSearchImpl` may implement only a single search method. CRUD methods such as `findById` and `deleteById` are still handled by other components in the composition.

The same point applies when reading the legacy model: a `ProductRepositoryImpl` providing custom extensions is not necessarily a Java class implementing every method of `JpaRepository`.

## 2. Legacy model: looking up one implementation by the main repository's name

Consider a project with the following three types:

```text
ProductRepository
ProductRepositoryCustom
ProductRepositoryImpl
```

The main repository extends the extension interface:

```java
package com.example.catalog;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository extends
        JpaRepository<Product, Long>,
        ProductRepositoryCustom {
}
```

The custom interface gathers methods not already satisfied by base CRUD:

```java
package com.example.catalog;

import java.util.List;

public interface ProductRepositoryCustom {

    List<Product> searchVisibleInCategory(String category, int limit);

    long countVisibleProducts();
}
```

The implementation is named after the **main repository name**:

```java
package com.example.catalog;

import java.util.List;

public class ProductRepositoryImpl implements ProductRepositoryCustom {

    private final ProductQueries queries;

    public ProductRepositoryImpl(ProductQueries queries) {
        this.queries = queries;
    }

    @Override
    public List<Product> searchVisibleInCategory(
            String category, int limit) {
        return queries.searchVisibleInCategory(category, limit);
    }

    @Override
    public long countVisibleProducts() {
        return queries.countVisibleProducts();
    }
}
```

`ProductQueries` is the data-access collaborator used in the example and implemented in Section 5. Using a collaborator lets us observe changes in composition wiring without simultaneously changing the queries.

In the legacy convention, the notable naming pair is:

```text
ProductRepository      → ProductRepositoryImpl
main repository          custom implementation named after the repository
```

The implementation class can still implement a separate interface such as `ProductRepositoryCustom`. The hallmark of the legacy model in this case is that the name `ProductRepositoryImpl` is derived from the main repository rather than from the `ProductRepositoryCustom` interface.

This style often leads to a single dumping ground for every repository extension. As requirements grow, the same class easily accumulates searches, statistics, special updates, and operations sharing no cohesive responsibility.

That is an issue of extension boundaries and composability, not a claim that every class named `*RepositoryImpl` is wrong or unable to run.

## 3. Fragment model: the repository composes extension contracts

In the fragment model, each behavior group has its own interface and corresponding implementation:

```text
ProductSearch       → ProductSearchImpl
ProductStatistics   → ProductStatisticsImpl
```

The main repository declares the composition of both capabilities via interface inheritance:

```java
package com.example.catalog;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository extends
        JpaRepository<Product, Long>,
        ProductSearch,
        ProductStatistics {
}
```

You can visualize the organization as follows:

```mermaid
flowchart TD
    A[Application uses ProductRepository] --> B[Repository proxy]
    B --> C[Base CRUD methods]
    B --> D[ProductSearchImpl]
    B --> E[ProductStatisticsImpl]
    D --> F[ProductQueries]
    E --> F
    C --> G[JPA base implementation]
```

The diagram depicts responsibilities, not interceptor ordering or transaction execution timing.

### 3.1. First fragment interface

File `ProductSearch.java`:

```java
package com.example.catalog;

import java.util.List;

public interface ProductSearch {

    List<Product> searchVisibleInCategory(String category, int limit);
}
```

File `ProductSearchImpl.java`:

```java
package com.example.catalog;

import java.util.List;

public class ProductSearchImpl implements ProductSearch {

    private final ProductQueries queries;

    public ProductSearchImpl(ProductQueries queries) {
        this.queries = queries;
    }

    @Override
    public List<Product> searchVisibleInCategory(
            String category, int limit) {
        return queries.searchVisibleInCategory(category, limit);
    }
}
```

### 3.2. Second fragment interface

File `ProductStatistics.java`:

```java
package com.example.catalog;

public interface ProductStatistics {

    long countVisibleProducts();
}
```

File `ProductStatisticsImpl.java`:

```java
package com.example.catalog;

public class ProductStatisticsImpl implements ProductStatistics {

    private final ProductQueries queries;

    public ProductStatisticsImpl(ProductQueries queries) {
        this.queries = queries;
    }

    @Override
    public long countVisibleProducts() {
        return queries.countVisibleProducts();
    }
}
```

The key shift is that `ProductRepository` no longer needs a custom class named `ProductRepositoryImpl`. It is composed from the fragments extended by the repository interface.

A single fragment is enough to use the new model. You do not need at least two fragments, nor should you split one class just to inflate class count.

## 4. Comparison table and identification rules

| Criterion | Legacy single repository-named implementation | Fragment model |
| --- | --- | --- |
| Anchor of naming convention | Main repository interface | Fragment interface |
| Example naming pair | `ProductRepository` and `ProductRepositoryImpl` | `ProductSearch` and `ProductSearchImpl` |
| Unit of extension organization | One custom implementation tied to the repository | One or more composed fragment contracts |
| How responsibilities are expressed | Usually grouped under one aggregate custom interface | Each fragment can hold its own distinct responsibility |
| Reuse | Easily coupled tightly to the original repository | Can be recomposed when contract and implementation fit |
| Adding new capabilities | Often added to the existing custom block | Add or reuse the corresponding fragment |
| Replacing base implementation for the entire repository | Not the default purpose | Not automatically performed here either |
| Strategy for new code | Needs recognition for maintenance and controlled migration | Prefer when custom repository composition is needed |

### 4.1. The `Custom` postfix does not determine the model

The structure below can still be organized according to the fragment model:

```text
ProductRepository extends ProductRepositoryCustom
ProductRepositoryCustomImpl implements ProductRepositoryCustom
```

The implementation is named after the extension interface `ProductRepositoryCustom`, so having `Custom` in the interface name does not automatically make it the legacy model.

Conversely, renaming the interface from `ProductRepositoryCustom` to `ProductSearch` while keeping the implementation named `ProductRepositoryImpl` fails to clarify the fragment model under the new naming pair.

Check all of the following together:

1. Which extension interfaces does the main repository extend?
2. Which interface does the implementation implement?
3. From which interface is the implementation's name derived?
4. Is there configuration or a manually declared bean altering discovery?

### 4.2. `Impl` is a conventional postfix, not a Java keyword

Under the default convention, a fragment implementation is named after the fragment interface name plus `Impl`. If configuration changed the postfix, class names must be interpreted according to the actual configuration.

Do not guess the model from a single class name appearing in search results. A manually declared bean or custom scanning configuration can wire things differently from default assumptions.

### 4.3. Extending an interface does not mean subclassing the implementation

When you write:

```java
public interface ProductRepository extends
        JpaRepository<Product, Long>, ProductSearch {
}
```

you declare the `ProductSearch` contract as part of the repository API. You are not asking `ProductRepository` to become a subclass of `ProductSearchImpl`.

Spring Data composes implementations at runtime. Therefore, the interface compiling successfully does not prove the fragment was properly recognized at application startup.

## 5. Concrete data access in the example

This section uses JPA with Jakarta Persistence. Assume the entity, helper, and repository reside within the application's entity scanning, component scanning, and repository scanning scopes, and that the application has one configured persistence unit.

The two repository versions in Sections 2 and 3 are **mutually exclusive states during migration**. Do not put both `ProductRepository` declarations into the same program.

### 5.1. Minimal entity

File `Product.java`:

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String category;

    private boolean visible;

    protected Product() {
    }

    public Product(String category, boolean visible) {
        this.category = category;
        this.visible = visible;
    }

    public Long getId() {
        return id;
    }

    public String getCategory() {
        return category;
    }

    public boolean isVisible() {
        return visible;
    }
}
```

### 5.2. Collaborator preserved across migration

File `ProductQueries.java`:

```java
package com.example.catalog;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Repository
@Transactional(readOnly = true)
public class ProductQueries {

    @PersistenceContext
    private EntityManager entityManager;

    public List<Product> searchVisibleInCategory(
            String category, int limit) {
        if (category == null || category.isBlank()) {
            throw new IllegalArgumentException(
                    "category must not be blank");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                    "limit must be between 1 and 100");
        }

        return entityManager.createQuery(
                        "select p from Product p "
                                + "where p.visible = true "
                                + "and p.category = :category "
                                + "order by p.id desc",
                        Product.class)
                .setParameter("category", category)
                .setMaxResults(limit)
                .getResultList();
    }

    public long countVisibleProducts() {
        return entityManager.createQuery(
                        "select count(p) from Product p "
                                + "where p.visible = true",
                        Long.class)
                .getSingleResult();
    }
}
```

This helper is a Spring data-access bean, not a fragment just because it sits near the repository. It is not extended as an interface by `ProductRepository`; fragment implementations call it as an ordinary dependency.

Transactions are declared on the helper bean. When fragments are created by Spring and invoke the proxied helper, helper methods receive transaction behavior per Spring configuration. An outer service transaction can still govern the effective transaction according to propagation.

Queries are kept simple to focus on the extension model. In a real application, evaluate derived queries, `Pageable`, `Sort`, or projections if they already express the requirement fully. You do not need a custom fragment for every short query.

The `limit` parameter here only caps result count. It is not a pagination contract like `Page`; it provides no total record count and no built-in page navigation.

## 6. Step-by-step migration

### Step 1: Inventory existing contracts

In the example, the two current custom methods are:

```text
searchVisibleInCategory(String, int) → List<Product>
countVisibleProducts()               → long
```

Document input semantics, thrown exceptions, result ordering, size limits, and transactions. A structural migration does not need to alter those behaviors at the same time.

Also distinguish:

- Methods handled by custom implementations.
- Derived queries parsed by Spring Data.
- Methods with declared queries.
- Base CRUD methods.

Without clearly separating execution sources, you could accidentally move a method that the infrastructure is already handling.

### Step 2: Split contracts by responsibility

In the example:

```text
Search product list     → ProductSearch
Counts and statistics   → ProductStatistics
```

Not every method has to become its own fragment. Methods sharing the same purpose, dependencies, and reasons to change can stay together in one interface.

### Step 3: Create implementations per fragment interface

Move handling into the pairs:

```text
ProductSearch       + ProductSearchImpl
ProductStatistics   + ProductStatisticsImpl
```

Keep the `ProductQueries` collaborator unchanged in the example to reduce the number of behaviors changing at once. For legacy code querying directly, you can move the corresponding logic as-is into each fragment before performing a separate refactor.

### Step 4: Update the main repository's inheritance list

Change from:

```java
JpaRepository<Product, Long>, ProductRepositoryCustom
```

to:

```java
JpaRepository<Product, Long>, ProductSearch, ProductStatistics
```

Code that depends only on `ProductRepository` and calls the two old methods can keep its call sites unchanged because the methods are still inherited from the new fragments.

However, if other code directly injects or references `ProductRepositoryCustom`, deleting the old interface can break compatibility there. Check references to the old type rather than looking only at the main repository's signatures.

### Step 5: Remove the remaining legacy wiring

After migrating all methods, clean up the `ProductRepositoryImpl` class and old bean configuration so they no longer participate unintentionally. If part of that class's logic is still needed, relocate the remaining responsibility to its chosen target before deleting.

Do not leave both the old implementation and a new fragment providing the same method and expect Spring to always pick your intended one. Compatibility mechanics, composition order, or bean configuration can make behavior hard to reason about.

Likewise, a `ProductRepositoryImpl` class intended merely as a helper can accidentally match the legacy convention in environments that still support that mechanism. Name helpers after their actual role, such as `ProductQueries`.

### Step 6: Verify through the Spring-created repository

Run integration tests using the real `ProductRepository` bean to observe:

- The application context initializes.
- The search method returns the expected visible products in the expected order.
- Input limits and legacy error behavior are preserved.
- The statistics method preserves its semantics.
- Base CRUD methods continue to work.
- No unintended dependencies on old bean names or implementations remain.

A unit test instantiating `new ProductSearchImpl(...)` is useful for internal logic, yet it does not prove Spring Data composed the right fragment into the repository proxy.

## 7. Conditional reusability

The fragment model allows one extension interface to be composed into multiple repositories. That does not mean every implementation works for every entity type or every data store.

For example, `ProductSearch` above is tied to `Product`, and `ProductQueries` queries the `Product` JPA entity. You cannot simply have a `CustomerRepository` extend that interface and treat it as a general-purpose search mechanism for customers.

To reuse more broadly, design an appropriately typed contract, such as a generic interface, while addressing how the implementation knows:

- The domain type managed by the repository.
- The ID type or required mapping metadata.
- The data access API matching the storage module.
- The corresponding persistence unit or template when multiple data sources exist.

Those metadata requirements need concrete support from the active configuration and module. Conventionally named classes do not automatically supply complete metadata to an arbitrary generic implementation.

For MongoDB, the fragment contract and composition approach remain valid, yet the `EntityManager`-based helper in this lesson must be replaced with a suitable implementation. Commons unifies abstractions; it does not turn JPQL into a universal language across every store.

## 8. Method conflicts and overriding base behavior

If two fragments share the same method, composition must resolve which implementation owns that method. Custom fragments take precedence over the base implementation and repository aspects; fragment declaration order resolves conflicts among custom fragments.

Do not misinterpret this as "every fragment with a matching method name will run." Composition does not automatically become a business pipeline.

Example needing design clarification:

```java
interface ProductRepository extends
        JpaRepository<Product, Long>,
        CheckedProductSave,
        LoggedProductSave {
}
```

If both fragments supply the same `save` signature, explicitly define which implementation handles it and how the two policies coordinate. You can use one fragment coordinating collaborators instead of relying on inheritance order to form an implicit processing chain.

When migrating legacy code that customized `save` into a fragment, preserve the exact generic contract of the base method:

```java
<S extends Product> S save(S entity);
```

A similar-looking method may become an overload or introduce type conflicts. At the same time, the fragment must not inject and call back into `ProductRepository.save` of the composition itself to reach the "default implementation"; doing so can cause circular dependencies or recursion.

## 9. Common misconceptions

### "Just rename `ProductRepositoryImpl` to `ProductSearchImpl`"

Not enough. The main repository must declare the right fragment interface, the implementation must fulfill the matching contract, and naming plus discovery scope must fit configuration. If multiple methods remain in the old class, decide which fragment each belongs to.

### "A class with `@Repository` automatically becomes a fragment"

`@Repository` is a Spring stereotype. It does not by itself declare that every method in the class will be attached to a repository proxy. Fragments still require the corresponding contract and composition mechanism.

In the example, `ProductQueries` carries this annotation yet serves only as a collaborator. `ProductSearchImpl` is wired via the fragment contract and implementation convention.

### "You have to implement all of `JpaRepository` inside the `Impl` class"

No. A fragment only implements its own extension interface. Forcing a class to rewrite all CRUD methods usually signals confusion between a fragment and a custom base class or a fully hand-rolled repository.

### "Putting everything in `ProductRepositoryCustomImpl` is always wrong"

You cannot conclude solely from the name or class count. The pair `ProductRepositoryCustom` and `ProductRepositoryCustomImpl` can form a valid fragment. The design question is whether its methods share a cohesive responsibility and whether composition is clear.

### "Splitting fragments automatically speeds up queries"

Separating contracts and implementations changes code structure. It does not automatically add indexes, alter execution plans, reduce query count, or change fetch strategies. Performance still depends on the specific queries and data store.

### "Matching the naming convention is enough to run"

Both package placement and matching discovery configuration are needed. If the implementation is not wired, a method may be evaluated as a derived query method and cause a repository creation failure instead of invoking custom code. That is a signal to check wiring, not a reason to randomly rename methods.

## 10. Identification exercises

For each structure below, identify the model and what should be checked.

| Structure | Assessment |
| --- | --- |
| `OrderRepository` extends `OrderRepositoryCustom`; handler class is `OrderRepositoryImpl` | Hallmark of the legacy repository-named custom implementation style |
| `OrderRepository` extends `OrderLookup`; handler class is `OrderLookupImpl` | Fragment structure following the default convention |
| `OrderRepository` extends `OrderRepositoryCustom`; handler class is `OrderRepositoryCustomImpl` | Can be a valid fragment; the word `Custom` does not decide the model |
| `OrderLookupImpl` exists, yet `OrderRepository` does not extend `OrderLookup` | Cannot conclude the lookup capability is exposed on the repository |
| `OrderLookupImpl` has only one method | Can still be a fragment; method count is not an identification criterion |
| Two implementation candidates exist for the same contract | Must explicitly resolve bean selection and discovery, not rely on accidental naming |

A useful self-check when reading code is writing down two pairings:

```text
Which contracts does the main repository extend?
Which implementation executes each custom contract?
```

If the answer is merely "there is a class with the repository name plus `Impl`," you have only spotted a sign of the legacy convention. Once each extension contract is explicitly declared, implemented, and composed, you have a solid basis for understanding the repository under the fragment model and controlling the migration.