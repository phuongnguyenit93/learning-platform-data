# Migrating Legacy CRUD/Sorting Interfaces to the Current Hierarchy

## Objectives and Scope

An important change when moving from older Spring Data versions to the hierarchy introduced in Spring Data 3.0 is that sorting interfaces no longer implicitly extend CRUD interfaces as before.

An obvious consequence: a repository that only extends `PagingAndSortingRepository` may still have paging methods, but no longer exposes `save` or `findById` through that contract.

Spring Data Commons also provides `List`-returning variants for the corresponding method groups. Migration requires checking superinterfaces, variable types in services, custom implementations, and already-compiled consumers.

After this lesson, you will be able to:

- Identify CRUD/sorting assumptions from the legacy hierarchy.
- Combine interfaces that match the capabilities actually needed.
- Choose `Iterable` or `List` intentionally.
- Migrate generic base repositories and injected types.
- Distinguish compilation errors, library linkage errors, and repository configuration errors.
- Understand what extra checks are needed when a project uses AOT or native image.

This lesson focuses on API structure and contracts. It does not prescribe a specific latest version as a default target; projects should choose a compatible Spring Data and store module version set for their platform.

## 1. Core Hierarchy Change

In the hierarchy prior to Spring Data 3.0, the familiar model was:

```text
Repository<T, ID>
    |
CrudRepository<T, ID>
    |
PagingAndSortingRepository<T, ID>
```

Because of that, code extending `PagingAndSortingRepository` could normally use both CRUD and sorting/paging through inheritance.

In the hierarchy from Spring Data 3.0 onward, the two groups are separated:

```text
Repository<T, ID>
    |
    +-- CrudRepository<T, ID>
    |
    +-- PagingAndSortingRepository<T, ID>
```

To have both groups of capabilities, a concrete repository or application-defined base repository needs to combine both.

This change does not mean CRUD was removed from Spring Data. It makes the inheritance relationship explicit: having sorting does not automatically imply having CRUD.

## 2. Capability Matrix of Imperative Interfaces

| Interface | Standard CRUD | findAll(Sort) | findAll(Pageable) | Collection Type Characteristics |
|---|---|---|---|---|
| CrudRepository | Yes | Not from this interface | Not from this interface | Corresponding multi-element methods return Iterable |
| PagingAndSortingRepository | Not by default | Yes | Yes, returns Page | findAll(Sort) returns Iterable |
| ListCrudRepository | Yes | Not from this interface | Not from this interface | Multi-element CRUD methods are covariantly narrowed to List |
| ListPagingAndSortingRepository | Not by default | Yes | Yes, returns Page | findAll(Sort) returns List |

Key points to note:

- `ListCrudRepository` extends `CrudRepository`.
- `ListPagingAndSortingRepository` extends `PagingAndSortingRepository`.
- `ListPagingAndSortingRepository` does not automatically provide CRUD.
- `ListCrudRepository` does not automatically provide sorting/paging.
- The `Page` return type of `findAll(Pageable)` does not become `List` merely because a `List` variant is used.
- A `Page` can have a total, but that does not mean the sorting interface exposes a `count()` method like `CrudRepository`.

This table covers inherited APIs. Implementation generation and query support still belong to the store module and actual configuration.

## 3. Migrating a Legacy Repository to Explicit CRUD and Sorting Contracts

Common legacy declaration:

```java
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends PagingAndSortingRepository<Product, Long> {
}
```

If the application needs `save`, `findById`, `delete`, as well as pagination, it can be migrated to:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long>,
                PagingAndSortingRepository<Product, Long> {
}
```

After the change, the contract explicitly exposes both method groups:

```java
Product saved = products.save(draft);

var found = products.findById(saved.getId());

var sorted = products.findAll(
        Sort.by(Sort.Order.asc("id")));

var page = products.findAll(
        PageRequest.of(
                0,
                20,
                Sort.by(Sort.Order.asc("id"))));
```

The `Sort` and `PageRequest` imports belong to `org.springframework.data.domain`.

Combining two superinterfaces on a concrete repository does not mean creating two separate repository beans. It describes a single repository contract encompassing two capability groups for the module's factory to implement according to the corresponding configuration.

Do not create two repositories for the same domain just to regain CRUD and sorting when the application only needs one combined contract.

## 4. When to Choose the List Variants?

If the application wants the corresponding collection methods to return `List`:

```java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.ListPagingAndSortingRepository;

public interface ProductRepository
        extends ListCrudRepository<Product, Long>,
                ListPagingAndSortingRepository<Product, Long> {
}
```

Then you can write:

```java
List<Product> all = products.findAll();

List<Product> selected = products.findAllById(
        List.of(1L, 2L, 3L));

List<Product> sorted = products.findAll(
        Sort.by(Sort.Order.asc("id")));

Page<Product> page = products.findAll(
        PageRequest.of(0, 20));
```

These lines illustrate the return types. For a query without a sort, do not assume an ordering for the `List`. Nor should `findAllById` be treated as guaranteeing preservation of input ID order unless the specific contract guarantees it.

### List Does Not Mean the Query Is Bounded

`findAll()` returning `List` can still load the entire result set. Switching from `Iterable` to `List` does not add paging, backpressure, or memory limits.

If the requirement is to read only part of the data, choose pagination, limiting, or scrolling methods supported by the store.

### Do Not Use Casting to Change the Contract

An error-prone approach:

```java
List<Product> result =
        (List<Product>) products.findAll();
```

If the static type only promises `Iterable`, the implementation is not required to return a `List` that can be cast that way.

You can choose `ListCrudRepository` when appropriate or convert intentionally:

```java
List<Product> result = new ArrayList<>();

products.findAll().forEach(result::add);
```

This conversion materializes data into memory and is not a solution for an overly large dataset.

## 5. Also Update Dependency Types in Services

Simply adding `CrudRepository` to `ProductRepository` is not enough if a service still declares its field using the sorting interface.

For example:

```java
private final PagingAndSortingRepository<Product, Long> products;
```

Through that static type, the code is not allowed to call `save` under the separated inheritance hierarchy, even though the concrete bean may implement more interfaces.

The usually appropriate approach is to depend on the concrete repository:

```java
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(Product draft) {
        return products.save(draft);
    }
}
```

If there is a shared generic service, define a generic contract that includes the exact capabilities needed.

Do not cast a `PagingAndSortingRepository` to `CrudRepository` at every call site to avoid updating the type. Casting hides the service's true requirement and can cause runtime errors with another implementation.

Likewise, do not scatter `save` adapter methods across every service just to keep a dependency type that is no longer appropriate.

## 6. Migrating Generic Base Repositories

Legacy-style base repository:

```java
@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends PagingAndSortingRepository<T, ID> {
}
```

If consumers previously relied on indirectly inherited CRUD, add it explicitly:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.PagingAndSortingRepository;

@NoRepositoryBean
public interface CrudSortingRepository<T, ID>
        extends CrudRepository<T, ID>,
                PagingAndSortingRepository<T, ID> {
}
```

Concrete repository:

```java
public interface ProductRepository
        extends CrudSortingRepository<Product, Long> {
}
```

If `List` is desired for the entire corresponding contract:

```java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.ListPagingAndSortingRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface ListCrudSortingRepository<T, ID>
        extends ListCrudRepository<T, ID>,
                ListPagingAndSortingRepository<T, ID> {
}
```

These two base interfaces represent two contract options. A project does not have to maintain both.

`@NoRepositoryBean` indicates that the generic base interface is not a target for standalone bean creation. Do not place it on a concrete repository that needs to be injected just to suppress scanning errors.

Every generic layer must also preserve `T` and `ID` properly. Switching to raw types to bypass compilation errors strips metadata needed by the framework.

## 7. Do Not Add Write Capabilities When the Application Only Needs Reads

Separating CRUD and sorting gives an opportunity to review contracts rather than always combining everything.

If a component only needs to:

- Read a page.
- Read a sorted list.

then an interface exposing only sorting/paging can be a valid choice.

If a few other methods are selectively needed, you can define a read contract suitable for the store's routing capabilities:

```java
import java.util.Optional;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.PagingAndSortingRepository;

@NoRepositoryBean
public interface ReadRepository<T, ID>
        extends PagingAndSortingRepository<T, ID> {

    Optional<T> findById(ID id);
}
```

This snippet expresses the intent not to expose all write CRUD methods. The store module must support executing the declared signature.

The name `ReadRepository` does not automatically configure a read-only database, `readOnly` transactions, or authorization. It is Java-level API control.

During migration, decide which consumers actually need `save`/`delete` and which only need reads, instead of adding `CrudRepository` everywhere out of habit.

## 8. Store-Specific Interfaces May Already Combine Capabilities

A store module may provide repository interfaces that include multiple capabilities.

For example, in the corresponding Spring Data JPA hierarchy, `JpaRepository` combines `List`-based CRUD and sorting contracts along with other JPA capabilities.

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long> {
}
```

If a project already uses `JpaRepository`, do not assume every repository loses CRUD when upgrading the Commons hierarchy.

However, do not switch a MongoDB, JDBC, or reactive repository to `JpaRepository` just to make `save` appear. That changes store dependencies and execution infrastructure, not a store-neutral fix.

When choosing a module-specific interface, check:

- Which store manages the domain.
- Whether the application intentionally depends on store-specific APIs.
- Whether multiple repository groups coexist on the classpath.
- Which beans package scanning and factories are creating.
- Whether the extra capabilities genuinely need to be exposed.

A Commons abstraction remains useful if the application wants to limit store coupling. However, it does not make all characteristics of different stores equivalent by itself.

## 9. Reactive and Coroutine Repositories Must Also Combine the Right Interface Family

Separating sorting from CRUD does not apply only to imperative `PagingAndSortingRepository`.

In the respective families, inspect interfaces such as:

- `ReactiveCrudRepository` and `ReactiveSortingRepository`.
- `RxJava3CrudRepository` and `RxJava3SortingRepository`.
- `CoroutineCrudRepository` and `CoroutineSortingRepository`.

Reactive example:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import org.springframework.data.repository.reactive.ReactiveSortingRepository;

public interface ReactiveProductRepository
        extends ReactiveCrudRepository<Product, String>,
                ReactiveSortingRepository<Product, String> {
}
```

Coroutine example:

```kotlin
import org.springframework.data.repository.kotlin.CoroutineCrudRepository
import org.springframework.data.repository.kotlin.CoroutineSortingRepository

interface CoroutineProductRepository :
    CoroutineCrudRepository<Product, String>,
    CoroutineSortingRepository<Product, String>
```

These examples assume the store module supports the chosen repository model.

Do not mix imperative `CrudRepository` with `ReactiveCrudRepository` just to get extra methods. Signatures can conflict, and combining interfaces does not turn blocking I/O into non-blocking I/O.

Nor should you assume a reactive sorting interface automatically provides `findAll(Pageable)` or `Page` like the imperative interface. Use the module's actual API and pagination capabilities.

If the client needs a total count with a reactive pipeline, that is also a separate query design and total-count contract; adding a superinterface does not generate all of that behavior on its own.

## 10. Check Return Signatures When Custom Implementations Exist

An interface returning `List` is a stronger contract than `Iterable`.

If a class directly implements the interface, changing the superinterface may require updating signatures.

For example, a legacy signature:

```java
public Iterable<Product> findAll() {
    // custom implementation
}
```

does not automatically satisfy a new contract requiring:

```java
public List<Product> findAll() {
    // appropriate implementation
}
```

Similarly, `saveAll` has its own generics:

```java
<S extends Product> List<S> saveAll(
        Iterable<S> entities)
```

Do not replace it with a non-generic method such as `List<Product> saveAll(Iterable<Product>)` and assume every override relationship remains valid. Name clashes or contract violations may occur.

Check:

- Custom repository base classes.
- Repository fragments.
- Hand-written test fakes or adapters.
- Interfaces exposed by an internal library.
- Method references from generic code.
- Default methods calling inherited methods.

If the implementation already uses `List` as the return type, the change may be smaller, yet routing and types across all consumers still need checking.

A newly re-declared method must also be recognized by the framework as a base operation or a custom method with an implementation, rather than accidentally being processed as a derived query.

## 11. Distinguishing Compilation Errors from Runtime Linkage Errors

### Compilation Errors

For example:

```text
Method save not found on type
PagingAndSortingRepository<Product, Long>
```

The first thing to check is the contract of the static type and the inheritance relationship.

You do not need to modify entity mapping to solve the compiler not seeing a method.

### Runtime Linkage Errors

Symptoms such as `NoSuchMethodError` or `AbstractMethodError` can indicate:

- Consumers were compiled against a different hierarchy or signature.
- Runtime is loading an incompatible library version.
- A custom implementation does not satisfy the new contract yet.
- Stale artifacts or overlapping dependencies exist in the application.

Do not fix this by adding an arbitrary version of Spring Data Commons to the classpath.

Align the versions of Commons, store modules, Spring Framework, and the corresponding dependency management platform. After changing APIs, consumer modules and related artifacts must be rebuilt according to the project workflow.

### Repository Creation Errors

If the compiler sees the method yet the context fails, read the cause along a different track:

- Unable to determine the domain type.
- A base repository is being instantiated standalone.
- The domain is not managed by the store.
- A query method lacks a valid execution path.
- Fragment or factory configuration is incorrect.

Adding both CRUD and sorting does not fix those configuration errors automatically.

## 12. What Interface Changes Do Not Automatically Change

| Aspect | Cannot Be Inferred Solely from Superinterfaces |
|---|---|
| Transactions | Whether save, delete, and multiple repositories share the same transaction |
| Mapping | Whether the domain belongs to the right persistence unit or collection |
| Query support | Whether the store supports all desired return types and query methods |
| Performance | Whether List, Page, or Slice fits the workload |
| Ordering | Whether List has a deterministic order when the query does not request a sort |
| Auditing | Whether auditing infrastructure is enabled and the write path goes through it |
| Metadata | Whether generics, projections, and ID types are described properly |
| Multiple stores | Whether repositories are assigned to the right factories and resources |

In particular, `ListCrudRepository` does not turn `saveAll` into a single bulk command or guarantee one transaction across stores.

Likewise, adding `PagingAndSortingRepository` does not automatically make `count` cheaper or avoid deep offsets.

During a version upgrade, changes to namespaces, JDK baselines, drivers, or framework configuration are related but separate tasks. Do not conclude that fixing superinterfaces completes the entire platform upgrade.

## 13. Regression Testing According to Exposed Capabilities

An appropriate test suite needs to verify the operations consumers actually use:

- CRUD is inherited properly.
- `findAll(Sort)` applies the right ordering.
- `findAll(Pageable)` returns the right content and metadata.
- `List`-returning methods have the expected signatures.
- Custom methods and fragments still route properly.
- The context creates the real repository successfully.

The following example uses the option where `ProductRepository` extends `ListCrudRepository` and `ListPagingAndSortingRepository`.

Minimal entity:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "product_record")
public class Product {

    @Id
    private Long id;

    private String name;

    protected Product() {
    }

    public Product(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Illustrative test with JPA:

```java
import java.util.List;

import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("repository-test")
@Transactional
class ProductRepositoryMigrationTest {

    @Autowired
    ProductRepository products;

    @Autowired
    EntityManager entityManager;

    @BeforeEach
    void prepare() {
        products.deleteAll();

        products.saveAll(List.of(
                new Product(3L, "Mouse"),
                new Product(1L, "Cable"),
                new Product(2L, "Hub")));

        entityManager.flush();
        entityManager.clear();
    }

    @Test
    void crudMethodsRemainAvailable() {
        Product saved = products.save(
                new Product(99L, "Temporary"));

        entityManager.flush();
        entityManager.clear();

        assertThat(products.findById(saved.getId()))
                .hasValueSatisfying(product ->
                        assertThat(product.getName())
                                .isEqualTo("Temporary"));

        products.deleteById(saved.getId());
        entityManager.flush();
        entityManager.clear();

        assertThat(products.findById(saved.getId())).isEmpty();
    }

    @Test
    void sortedReadHasTheListContract() {
        List<Product> sorted = products.findAll(
                Sort.by(Sort.Order.asc("id")));

        assertThat(sorted)
                .extracting(Product::getId)
                .containsExactly(1L, 2L, 3L);
    }

    @Test
    void pageableReadKeepsItsPageContract() {
        Page<Product> page = products.findAll(
                PageRequest.of(
                        1,
                        2,
                        Sort.by(Sort.Order.asc("id"))));

        assertThat(page.getContent())
                .extracting(Product::getId)
                .containsExactly(3L);

        assertThat(page.getNumber()).isEqualTo(1);
        assertThat(page.getSize()).isEqualTo(2);
        assertThat(page.getNumberOfElements()).isEqualTo(1);
        assertThat(page.getTotalElements()).isEqualTo(3);
        assertThat(page.getTotalPages()).isEqualTo(2);
    }

    @Test
    void unsortedReadDoesNotInventAnOrder() {
        List<Product> all = products.findAll();

        assertThat(all)
                .extracting(Product::getId)
                .containsExactlyInAnyOrder(1L, 2L, 3L);
    }
}
```

The examples assume the `repository-test` profile uses a dedicated test database, entity and repository scanning are configured properly, the schema matches, and data is isolated.

Do not run the fixture cleanup on real application data. With another store, use the corresponding setup and assertion mechanisms instead of `EntityManager`.

Mocked repositories cannot verify proxy creation, method routing, and query execution by the module. They remain useful for service tests, but do not replace this integration test group.

## 14. Impact on Internal Libraries and Compiled Code

Repository interfaces may be exposed from a shared module. When changing superinterfaces or return types, inspect consumers outside that module as well.

For example:

```text
Persistence module:
    ProductRepository

Application module:
    ProductService calls save and findAll

Integration module:
    adapter or fake implements part of the contract
```

If only persistence is updated while application or adapter remains from an older artifact, the application may compile or link inconsistently.

Questions to resolve:

- Which contracts are exposed outside the module?
- Which consumers depended on `CrudRepository` through legacy inheritance?
- Are there legacy method references or generic bounds?
- Are there implementations returning `Iterable` that must switch to `List`?
- Have all related artifacts been built from the same dependency set?

If compatibility must be maintained temporarily, use an intentional intermediate application contract or adapter. Do not arbitrarily mix two Commons generations to preserve both API shapes.

## 15. AOT and Native Image Need Accurate Metadata from Configuration

Changing the hierarchy affects the method set, generic metadata, and proxy types processed by repository infrastructure.

In projects using AOT:

- Concrete repositories need explicit generics.
- Base interfaces need proper roles, typically annotated with `@NoRepositoryBean` if not instantiated standalone.
- Custom methods must have valid execution paths.
- Stores and dependencies must be compatible.
- Artifacts generated from older configurations must be regenerated according to the project build workflow.

Do not edit generated sources directly or add runtime hints as a workaround for an interface missing `CrudRepository`. Hints do not add a method that does not exist in the Java contract.

Nor should you assume a JVM integration test fully validates a native image. If native is the deployment target, test the native artifact across the project's critical functional scope.

Combining interfaces properly is the foundation for accurate metadata; it does not by itself guarantee that every dynamic feature or custom implementation is AOT-supported.

## 16. A Controllable Migration Process

You can proceed in this order:

1. Select a compatible target version set for the entire platform.
2. List repositories currently extending only a sorting interface.
3. Identify where consumers use CRUD via legacy inheritance.
4. Decide whether to keep `Iterable` or adopt `List` variants.
5. Update base interfaces and concrete repositories.
6. Update injected types, generic bounds, and related adapters.
7. Check custom base classes, fragments, and fakes.
8. Rebuild consumers against the same dependency set.
9. Boot a real context and verify CRUD, sorting, and paging.
10. If using AOT/native, regenerate and verify the corresponding artifacts.

You do not need to change every repository to the broadest superinterface. The goal is for each repository to expose the exact capabilities the application needs and the store supports.

If new errors appear, classify them by compile, linkage, bootstrap, or query execution before fixing. A message at a different stage usually calls for a different hypothesis.

## 17. Common Migration Mistakes

| Mistake | Resolution |
|---|---|
| Keeping only PagingAndSortingRepository while still calling save | Combine CRUD if the contract needs it, and update consumer types |
| Using ListPagingAndSortingRepository expecting CRUD | Combine ListCrudRepository or an appropriate contract |
| Using ListCrudRepository expecting findAll(Pageable) | Combine sorting/paging interface if needed |
| Fixing ProductRepository while service still declares the sorting type | Update the dependency type |
| Casting Iterable to List | Choose the List contract or convert intentionally |
| Keeping a return type too broad in a custom implementation | Update the signature to satisfy the new contract |
| Placing NoRepositoryBean on a concrete repository | Keep the annotation at the base layer not instantiated standalone |
| Switching every store to JpaRepository | Choose the right interface family for the store |
| Mixing Commons and store modules from different generations | Align dependencies to a compatible platform set |
| Editing generated AOT sources to add methods | Fix the source contract and regenerate via the build process |
| Using raw types to silence compiler errors | Keep full generics and fix the underlying cause |
| Assuming List automatically has stable ordering | Request Sort when ordering is part of the contract |

## 18. Practice Exercise

Given a legacy repository currently relying on sorting inheriting CRUD:

1. Record the methods services are calling.
2. Draw the hierarchy before and after separating CRUD/sorting.
3. Migrate the repository to the appropriate combined contract.
4. Find a consumer declaring `PagingAndSortingRepository` and update its dependency requirement.
5. Choose the `List` variants if the application needs `List` types.
6. Check whether a custom method or fake is affected by signature changes.
7. Write an integration test verifying `save`, `findById`, sorting, and paging.
8. Verify an unsorted query without imposing an implicit order.
9. For a reactive or coroutine project, pick the right two interfaces from the same family.
10. Describe what extra steps are required when the repository is exposed via a library or processed by AOT.

The goal is to explain the capabilities of each interface and what consumers rely on, rather than just editing one line so code stops reporting errors.

## 19. Key Takeaways

In the hierarchy from Spring Data 3.0 onward, sorting and CRUD are separated contracts. To have both, combine them explicitly or use a module interface that provides the needed combination.

The `List` variants change the collection return type of the corresponding methods, without adding CRUD to sorting, adding paging to CRUD, or bounding the amount of loaded data.

A complete migration updates base repositories, consumer types, custom implementations, dependency sets, and artifacts compiled or generated from metadata. Testing against a real store confirms that the new contract is fulfilled properly.
