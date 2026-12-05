# Declaring with @RepositoryDefinition

## Lesson Objectives

In Spring Data, an interface is usually recognized as a repository by extending `Repository<T, ID>` or a derived interface. Spring Data Commons also provides another way to declare it: placing the `@RepositoryDefinition` annotation on the interface and explicitly specifying the domain type and identifier type.

This declaration style is suitable when you want to describe a repository without introducing a Spring Data interface into that interface's own inheritance hierarchy. You can still selectively declare CRUD methods, declare derived queries, and use the capabilities supported by the storage module.

This lesson belongs to the **Repository Interfaces** chapter of the SPRING_DATA_COMMONS module. After this lesson, you will be able to:

- Declare `domainClass` and `idClass` accurately.
- Design a repository that exposes only the operations needed.
- Distinguish repository metadata from mapping and query execution mechanisms.
- Explain the differences between `@RepositoryDefinition`, `@Repository`, and extending `Repository`.
- Identify common pitfalls when combining the annotation with scanning, custom methods, and multiple storage modules.

## 1. Two Ways to Supply Repository Metadata

### 1.1. The Inheritance-Based Approach

An interface can extend Spring Data's marker interface:

~~~java
import org.springframework.data.repository.Repository;

public interface ProductLookupRepository
        extends Repository<Product, Long> {
}
~~~

The two type parameters tell the infrastructure that the repository manages `Product` with an ID of type `Long`.

`Repository` itself does not declare all CRUD methods. If you want those methods to appear in the API, you need to declare them or extend an interface that provides them, such as `CrudRepository`.

### 1.2. The RepositoryDefinition-Based Approach

Instead of extending `Repository`, you can declare:

~~~java
import org.springframework.data.repository.RepositoryDefinition;

@RepositoryDefinition(
    domainClass = Product.class,
    idClass = Long.class
)
public interface ProductLookupRepository {
}
~~~

The annotation provides the necessary metadata about the domain and ID. Here, the interface has no `extends Repository<...>` clause.

The two snippets above are alternative approaches for the same interface, not two files with the same name to be placed side by side in a project.

**Core point:** `@RepositoryDefinition` replaces specifying domain/ID metadata via the marker interface. The annotation does not automatically add methods you have not declared and does not by itself supply a data access engine.

## 2. Meaning of domainClass and idClass

| Attribute | Value in example | Meaning |
| --- | --- | --- |
| `domainClass` | `Product.class` | The domain type managed by the repository. |
| `idClass` | `Long.class` | The identifier type of that domain. |

Both attributes must be explicitly specified. They describe Java types, not table names, collection names, or bean names.

Example:

~~~java
@RepositoryDefinition(
    domainClass = Product.class,
    idClass = Long.class
)
public interface ProductLookupRepository {
    Optional<Product> findById(Long id);
}
~~~

To keep the declaration consistent, check all three parts:

1. The specified domain is `Product`.
2. The mapping of `Product` defines an ID of type `Long`.
3. The lookup-by-ID method takes a `Long` parameter and returns data matching `Product`.

The annotation does not create a compiler-level generic constraint across all these parts. If you change `idClass` to `String.class` while leaving the entity ID and method parameter as `Long`, the code may still pass Java syntax checks while the repository metadata is already inconsistent.

Do not expect a single error type to always appear immediately at startup when declaring the wrong type. Detection timing also depends on the module, the methods used, and initialization configuration.

### idClass Is Not an ID Generation Configuration

`idClass = Long.class` does not mean the ID is auto-incremented, nor does it mean Commons automatically generates IDs for objects.

With JPA, the ID generation mechanism is determined through mapping such as `@GeneratedValue`. With another module, the ID type and mechanism may differ.

The `idClass` attribute of `@RepositoryDefinition` also does not replace JPA's `@IdClass` annotation for composite identifiers. If the domain has a composite ID, you must configure the corresponding mapping and declare the exact ID type the repository actually uses.

## 3. Domain Example Used with JPA

To make how metadata and mapping work together concrete, the hands-on section uses Spring Data JPA. Assume the project already has the JPA dependency, a datasource, and compatible versions. Each public class below is placed in a file of the same name.

File `domain/Product.java`:

~~~java
package com.example.catalog.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "catalog_product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private boolean active;

    protected Product() {
    }

    public Product(String name, boolean active) {
        this.name = name;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

The annotations imported from `jakarta.persistence` belong to JPA. They describe the entity, table, columns, and identifier in this example.

`@RepositoryDefinition` is placed on the repository interface; it does not replace `@Entity` on the domain. If you only declare repository metadata without valid mapping for the technology in use, the repository may still fail to work.

In a typical JPA/H2 example, an IDENTITY strategy as shown above can be used. When choosing another database or module, select an appropriate mapping and ID strategy; do not infer them from the repository annotation.

## 4. Exposing an API with Read-Only Operations

File `repository/ProductLookupRepository.java`:

~~~java
package com.example.catalog.repository;

import com.example.catalog.domain.Product;
import java.util.Optional;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.RepositoryDefinition;

@RepositoryDefinition(
    domainClass = Product.class,
    idClass = Long.class
)
public interface ProductLookupRepository {

    Optional<Product> findById(Long id);

    boolean existsById(Long id);

    Page<Product> findByActiveTrue(Pageable pageable);
}
~~~

This interface has three methods and does not inherit the full CRUD API:

| Method | Interpretation |
| --- | --- |
| `findById(Long)` | Looks up a product by identifier; uses the matching CRUD method contract. |
| `existsById(Long)` | Checks existence by identifier; uses the matching CRUD method contract. |
| `findByActiveTrue(Pageable)` | Query derived from the method name, with a pagination request. |

Callers can look up products and retrieve pages of active products. Callers cannot invoke `save`, `deleteById`, or `deleteAll` through the `ProductLookupRepository` type because they do not appear in the declared API.

This is **API restriction at the Java type level**. It does not itself establish a system-wide write-prohibition policy. Another component can still write data through another repository, `EntityManager`, a template, or a database connection it is permitted to use.

Nor should you infer that returned entities become immutable merely because the repository only exposes read operations. Entity management state and the effects of mutating it still depend on the technology and transaction boundaries.

## 5. How Are These Methods Executed?

The annotation does not require developers to manually implement every method. The module's repository infrastructure determines which processing category each method belongs to.

~~~mermaid
flowchart TD
    A["Interface with RepositoryDefinition"] --> B["Domain and ID metadata"]
    B --> C["Storage module repository factory"]
    C --> D["Contract-matching CRUD method"]
    C --> E["Query method"]
    C --> F["Custom behavior with implementation"]
    D --> G["Module's base implementation"]
    E --> H["Create or look up query via module's mechanism"]
    F --> I["Registered custom implementation"]
~~~

The diagram illustrates the main responsibility groups, not every interceptor or internal processing step.

### 5.1. Selectively Declared CRUD Methods

When a method is declared matching the CRUD contract provided by the module, the infrastructure can route calls to the module's base implementation.

For example, declaring:

~~~java
Optional<Product> findById(Long id);
~~~

does not need a `ProductLookupRepositoryImpl` class just to re-implement the lookup-by-ID operation.

When copying CRUD methods, the most predictable practice is to keep signatures aligned with the Spring Data contract in use. Do not rename the method or invent an arbitrary return type and assume the factory will recognize the same operation.

Some compatible return types are supported by the repository mechanism, depending on the specific method and module. The fact that Java lets you declare a method does not guarantee the infrastructure can execute it as intended.

### 5.2. Derived Queries Are Still Derived Queries

The method:

~~~java
Page<Product> findByActiveTrue(Pageable pageable);
~~~

expresses a condition that the `active` property equals `true`. In the example, `active` exists on the entity, and `Pageable` is the parameter controlling pagination.

Commons provides shared infrastructure such as method parsing and pagination types. The JPA module is responsible for building the query according to JPA mapping. When moving to another data store, confirm that the module supports the corresponding query and pagination forms.

`@RepositoryDefinition` does not expand a module's set of query operators and does not make a method with a misspelled property name valid.

### 5.3. An Arbitrary Business Method Without an Implementation

Suppose you add:

~~~java
void rebuildCatalogIndex();
~~~

Placing `@RepositoryDefinition` does not automatically generate an algorithm to rebuild the catalog index.

If a method is not recognized as a base operation, has no valid declared query, and has no custom implementation, the repository may fail during creation or method resolution. Error reporting timing may be deferred depending on initialization configuration.

For custom behavior, use a mechanism such as a repository fragment and provide the corresponding implementation. For declared queries, use the annotation or query mechanism of the right module; for example, JPA's `@Query` is not a universal query annotation for every data store.

## 6. Injecting the Repository into a Service

File `ProductCatalogService.java`:

~~~java
package com.example.catalog;

import com.example.catalog.domain.Product;
import com.example.catalog.repository.ProductLookupRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalogService {

    private final ProductLookupRepository repository;

    public ProductCatalogService(ProductLookupRepository repository) {
        this.repository = repository;
    }

    public Product requireProduct(Long id) {
        return repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                "Product not found: " + id
            ));
    }

    public Page<Product> findActiveProducts(int page, int size) {
        Pageable request = PageRequest.of(
            page,
            size,
            Sort.by("name").ascending()
                .and(Sort.by("id").ascending())
        );

        return repository.findByActiveTrue(request);
    }
}
~~~

Injecting and calling the repository is fundamentally no different from a repository declared via inheritance. The caller depends on the application interface; Spring Data provides the repository bean if the configuration and metadata are valid.

`PageRequest` uses a 0-based page index and requires a positive page size. Sorting by name then ID helps distinguish products with the same name; maintaining stable results while data changes also depends on query characteristics and the data store.

You do not need to add `@Repository` to the interface just for constructor injection to work. The critical requirement is that the interface is detected and registered by the appropriate module's repository infrastructure.

## 7. Conditions for the Interface to Be Registered as a Bean

### 7.1. A Concrete Storage Module Must Be Present

Having only the `spring-data-commons` dependency to import `@RepositoryDefinition` does not create a repository accessing JPA, MongoDB, or any database.

For the example to work with JPA, you need:

- The Spring Data JPA module and related JPA components.
- A datasource along with appropriate persistence configuration.
- Valid entity mapping.
- Repository detection configuration covering the declared interface.

An appropriate Spring Boot starter usually provides the dependencies and auto-configuration. The repository annotation does not replace those requirements.

### 7.2. The Repository Must Be Within Scanning Scope

A package structure compatible with typical Boot configuration:

~~~text
com.example.catalog
    CatalogApplication
    ProductCatalogService
    domain
        Product
    repository
        ProductLookupRepository
~~~

The application class can declare:

~~~java
package com.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
~~~

When the repository sits outside the default scope or the application requires explicit configuration, you can configure JPA repository scanning, for example:

~~~java
package com.example.catalog;

import com.example.catalog.repository.ProductLookupRepository;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
    basePackageClasses = ProductLookupRepository.class
)
public class JpaRepositoryConfiguration {
}
~~~

This is an example of explicit repository configuration when needed; it is not mandatory in every Boot application that is already properly auto-configured.

`basePackageClasses` specifies the package used as the anchor for repository scanning. It does not replace entity scanning configuration or create a datasource. If entities also sit outside the default scope, configure entity scanning accordingly.

### 7.3. Do Not Use a Stereotype Instead of a Repository Definition

An interface annotated only with `@Repository` does not automatically receive a Spring Data repository implementation. Regular component scanning does not automatically implement abstract methods of an arbitrary interface.

This differs from Spring Data recognizing a repository candidate, reading domain/ID metadata, and creating a proxy via the module's factory.

## 8. If You Need to Add Write Operations

You can deliberately add write methods to the interface, or create a separate interface dedicated to write needs.

Example of a write repository:

~~~java
package com.example.catalog.repository;

import com.example.catalog.domain.Product;
import org.springframework.data.repository.RepositoryDefinition;

@RepositoryDefinition(
    domainClass = Product.class,
    idClass = Long.class
)
public interface ProductCommandRepository {

    <S extends Product> S save(S entity);

    void deleteById(Long id);
}
~~~

The generic signature of `save` retains the familiar expression of the CRUD contract: accepting a compatible subtype and returning that type.

This repository exposes only the declared methods. The annotation does not automatically add `findAll`, `count`, or `saveAll`.

Read and write repositories can both manage the same domain if the application's configuration allows, though such separation is an API design choice. You do not have to split them merely because you chose `@RepositoryDefinition`.

With `save`, you should still use the returned object when you need post-save state. With JPA, transaction boundaries and `persist`/`merge` mechanics still play the same role as when using a repository extending `CrudRepository`. Changing how the repository is declared does not change the nature of the save operation.

## 9. Comparing Declaration Options

| Option | How domain/ID is supplied | Methods appearing in API | Points to consider |
| --- | --- | --- | --- |
| `extends Repository<Product, Long>` | Via the parent interface's generic parameters. | Methods declared by you or another parent interface. | Suitable if accepting Spring Data's marker interface in the inheritance hierarchy. |
| `@RepositoryDefinition` | Via `domainClass` and `idClass`. | Methods declared by you or application parent interfaces. | No need to extend the marker, though still uses a Spring Data annotation. |
| `extends CrudRepository<Product, Long>` | Via generic parameters. | Comes with that interface's CRUD method set. | Convenient when you want to expose the corresponding CRUD set. |
| `extends JpaRepository<Product, Long>` | Via Spring Data JPA's interface hierarchy. | Has the API provided by the JPA interface hierarchy. | Tied to the JPA module and its capabilities. |
| Placing only `@Repository` on an arbitrary interface | Does not supply Spring Data repository metadata this way. | Does not auto-generate implementations for abstract methods. | Does not replace the marker interface or `@RepositoryDefinition`. |

Two easily overlooked points:

- Choosing `@RepositoryDefinition` does not make the interface completely independent of Spring Data, because the annotation still comes from Commons.
- Selective APIs are not exclusive to the annotation. You can also just extend `Repository` and selectively declare the methods you need.

### Difference When Using Generic Bounds in Application Code

If an application utility requires a type parameter to extend `Repository<?, ?>`, an interface using only `@RepositoryDefinition` does not satisfy that generic bound at the Java declaration level.

An annotation does not alter a type's inheritance relationships. Therefore, consider utilities, base interfaces, or architectural conventions of the project before choosing the declaration style.

Evaluate based on the interface type your application code uses, not on implementation details or auxiliary interfaces a runtime proxy might carry.

## 10. Reusing Contracts Across Multiple Domains

The `domainClass` and `idClass` attributes accept class literals. You cannot declare a generic annotation using `T.class` or `ID.class` so that it adapts automatically per domain.

One option is to let a shared interface contain only generic signatures:

~~~java
package com.example.catalog.repository;

import java.util.Optional;

public interface LookupOperations<T, ID> {

    Optional<T> findById(ID id);

    boolean existsById(ID id);
}
~~~

Then the concrete interface declares metadata and extends that contract:

~~~java
package com.example.catalog.repository;

import com.example.catalog.domain.Product;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.RepositoryDefinition;

@RepositoryDefinition(
    domainClass = Product.class,
    idClass = Long.class
)
public interface ProductLookupRepository
        extends LookupOperations<Product, Long> {

    Page<Product> findByActiveTrue(Pageable pageable);
}
~~~

This is an alternative variant to the `ProductLookupRepository` declared earlier. Methods inherited from `LookupOperations` remain part of the repository's API; the annotation does not hide them.

Here, `LookupOperations` neither extends `Repository` nor carries `@RepositoryDefinition`, so it is not designed as a standalone repository candidate under normal discovery mechanisms.

If instead you build a base repository extending `Repository<T, ID>`, the `@NoRepositoryBean` annotation is typically used to prevent the infrastructure from creating a bean for a base interface not yet bound to a concrete domain. `@NoRepositoryBean` serves a different purpose from `@RepositoryDefinition`: one excludes a base interface from repository bean creation, while the other supplies metadata for a repository.

## 11. Applications Using Multiple Storage Modules

`@RepositoryDefinition` specifies domain and ID, but has no attribute to select "JPA", "MongoDB", or a datasource name. The annotation does not decide the data store for a repository on its own.

When multiple Spring Data modules are configured together, ensure each interface is managed by the right module. Relevant factors include:

- Scanning scope of each repository configuration.
- Domain mapping markers per storage technology.
- Module-specific interfaces if using the inheritance approach.
- Corresponding persistence and transaction manager configuration when the application has multiple data sources.

An interface using only `@RepositoryDefinition` does not provide a module cue via inheritance the way an interface directly extending `JpaRepository` does. The infrastructure may need to rely further on mappings and scanning configuration.

For example, a domain carrying `@Entity` is a cue related to JPA, but do not treat a domain annotation as the complete answer for every multi-module setup. When a domain carries mapping markers for multiple technologies or scanning regions overlap, make configuration explicit rather than expecting Commons to guess intent.

Query capabilities, projections, Query by Example, or auditing also continue to depend on each module's support level and integration. `@RepositoryDefinition` does not automatically enable those features.

## 12. Common Errors

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Cannot import `RepositoryDefinition`. | Dependencies do not bring Commons onto the compile classpath or dependency alignment is wrong. | Check module dependencies and version management. |
| Cannot inject the repository. | Missing storage module, outside scanning scope, or invalid metadata. | Check repository creation configuration and specific packages. |
| Repository lacks `save` method when writing a service. | The interface neither declares nor inherits that method. | Add the right contract if the API needs writes, or use an appropriate write repository. |
| Query creation error for a business method. | The method is not a matching CRUD operation and lacks a query or custom implementation. | Design a valid derived query or provide the corresponding implementation mechanism. |
| Lookup-by-ID method hits a type error. | `idClass`, ID mapping, and method signature are inconsistent. | Reconcile all three instead of changing only the method parameter. |
| Multiple modules compete for one repository. | Overlapping scanning scopes or ambiguous module detection signals. | Separate repository regions and configure modules explicitly. |
| Write methods were removed, yet data is still modified elsewhere. | Restricting an interface is not a system-wide write restriction. | Inspect which component performs writes and the actual transaction boundaries. |

Specific error messages may vary across modules and versions. Read the root cause and check each component's responsibility rather than assuming the annotation causes every repository error.

## 13. Practice Exercise

Design an order lookup repository for domain `Order` with ID `Long`, meeting these requirements:

1. Can find an order by ID.
2. Can check whether an order exists.
3. Does not expose delete APIs.
4. Does not extend a Spring Data interface.

A declaration meeting the requirements looks like:

~~~java
import java.util.Optional;
import org.springframework.data.repository.RepositoryDefinition;

@RepositoryDefinition(
    domainClass = Order.class,
    idClass = Long.class
)
public interface OrderLookupRepository {

    Optional<Order> findById(Long id);

    boolean existsById(Long id);
}
~~~

`Order` is the exercise domain and must have mapping corresponding to your chosen storage module.

Analyze the following changes yourself:

| Change | Consequence to recognize |
| --- | --- |
| Add `void deleteById(Long id)`. | The Java API now exposes a delete operation; the annotation does not prevent it. |
| Change only `idClass` to `String.class`. | Metadata becomes inconsistent if the domain ID is still `Long`. |
| Add `void exportReport()` without an implementation. | The annotation does not generate report-exporting behavior. |
| Move the interface outside the scanning scope. | The repository may no longer be registered as a bean. |
| Switch from JPA to another data store. | The API intent can stay, but mapping, module, ID, and execution support must be re-evaluated. |

The criteria for a sound declaration are consistent domain/ID metadata, an API reflecting actual needs, a storage module able to recognize the repository, and a proper execution mechanism for every method. Once these are clear, `@RepositoryDefinition` becomes a deliberate repository declaration option within Spring Data's shared abstraction model.