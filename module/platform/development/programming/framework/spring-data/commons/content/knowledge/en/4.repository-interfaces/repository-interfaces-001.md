# Repository<T, ID> and the Role of a Marker Interface

`Repository<T, ID>` is the root interface of the repository model in Spring Data Commons. It helps the infrastructure recognize a repository along with the domain type and identifier type that the repository manages.

The most important point: **`Repository` declares no CRUD methods**. Extending it does not automatically give your interface `save`, `findById`, or `deleteById`. Those capabilities only appear in the contract when you choose to extend another interface or declare suitable methods.

This lesson belongs to the **Repository Interfaces** chapter of the **SPRING_DATA_COMMONS** module. We focus on the meaning of a marker interface, how generics provide metadata, and how to build a repository contract with a clear scope.

## 1. Minimal Shape of Repository

Ignoring technical annotations, the interface declaration can be pictured as follows:

```java
public interface Repository<T, ID> {
}
```

The body has no methods. The two type parameters represent:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `T` | The domain object type managed by the repository | `Product`, `Order`, `Customer` |
| `ID` | The identifier type of the domain object | `Long`, `UUID`, `String` |

Example:

```java
import org.springframework.data.repository.Repository;

public interface ProductRepository
        extends Repository<Product, Long> {
}
```

The declaration above expresses that:

- This is an interface participating in Spring Data's repository model.
- The managed domain type is `Product`.
- The declared identifier type is `Long`.
- The interface does not yet expose any data operations.

It does not express which table products live in, how connections are created, the ID generation strategy, or which queries are allowed to execute.

## 2. What Does a Marker Interface Mark?

A marker interface is an interface that declares no methods, using its presence in a type hierarchy to express a characteristic that code or infrastructure can recognize.

With Spring Data, `Repository` marks an interface as a repository candidate according to the corresponding detection mechanism. The two generics also provide type information so the infrastructure can determine the management scope.

Compare:

```java
public interface ProductGateway {
}
```

and:

```java
import org.springframework.data.repository.Repository;

public interface ProductRepository
        extends Repository<Product, Long> {
}
```

Both are Java interfaces. However, only the second interface follows the repository marker convention in question. An ordinary interface named `ProductGateway` or ending with `Repository` does not automatically become a Spring Data repository merely by its name.

However, the marker is only part of the integration conditions. The interface must also be discovered within an appropriate configuration scope and managed by a storage module.

> A marker tells the infrastructure which model the interface belongs to. It does not itself supply all behaviors of that model.

## 3. Generics Help Describe the Contract and Provide Metadata

### 3.1. T Represents the Managed Domain Object

In:

```java
Repository<Product, Long>
```

`Product` is the domain type managed by the repository. Conventional derived queries are parsed based on the properties of the domain type and related mapping information.

You should not replace `Product` with `Object` just to use one repository for all data. That approach loses necessary type information and does not create a universal storage engine.

The domain type is also not a table name or collection name. Mapping it to the data store is the responsibility of the module and mapping configuration.

### 3.2. ID Represents the Identifier Type in the Contract

When a method taking an ID is declared according to this contract, callers work with the chosen ID type.

For example, if the interface exposes:

```java
Optional<Product> findById(Long id);
```

then passing a `String` does not match that Java signature.

However, generics do not themselves prove that the mapping is correct. If you declare `Long` on the repository while the object's actual identifier is mapped to a different type, the compiler will not necessarily detect the mismatch from the generic declaration alone.

Consistency must be maintained across:

1. The repository's domain type.
2. The ID type in the generics.
3. The mapped identifier property or structure.
4. The method signatures exposed by the application.

### 3.3. Metadata Can Still Be Inferred Through Intermediate Interfaces

Java has type erasure, but that does not mean the framework cannot read generic information in type hierarchy declarations.

Example:

```java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends Repository<T, ID> {
}
```

```java
public interface ProductRepository
        extends BaseRepository<Product, Long> {
}
```

The infrastructure can resolve the domain and ID types from the generic declarations of the concrete interface. It does not need to wait for a `Product` instance to be passed in to guess which type the repository manages.

Conversely, using a raw type such as `extends Repository` loses the necessary generic information and is not a sound way to build a multi-purpose repository.

## 4. Why Is an Empty Interface Still Useful?

An empty interface can be useful in three respects.

### 4.1. Creating a Unified Starting Point

More capable interfaces in Spring Data build upon the common repository model. As a result, modules have a consistent way to recognize and describe repositories.

```mermaid
flowchart TD
    A["Repository<T, ID>: marker and type information"]
    A --> B["CrudRepository<T, ID>: CRUD contract"]
    A --> C["PagingAndSortingRepository<T, ID>: paging and sorting contract"]
    A --> D["Interface with selectively declared methods"]
```

The diagram shows part of the interface relationships for learning the concepts, not the entire Spring Data hierarchy. In modern API lines, you should not assume the paging contract automatically includes the CRUD contract.

### 4.2. Allowing Selective Method Scope

If you only need to read data, you can choose to expose read methods without inheriting the entire set of methods from `CrudRepository`.

This helps a component's contract reflect its actual needs—for example, omitting `deleteAll` if the caller should not have the ability to invoke that operation.

A narrow interface does not replace authorization checks or business rules, but it helps restrict the operations present on the type provided to callers.

### 4.3. Laying the Foundation for Metadata and Infrastructure Extension

The repository factory and metadata components need to know which interfaces are managed, which domain types are involved, and how methods must be handled.

The marker is an entry point for that convention. Implementing CRUD, query parsing, projections, or auditing integration still requires the corresponding components; they do not live inside the empty body of the interface.

## 5. Extending Repository Does Not Mean Inheriting CRUD

Consider the interface:

```java
import org.springframework.data.repository.Repository;

public interface ProductRepository
        extends Repository<Product, Long> {
}
```

If a variable has type `ProductRepository`, the following calls do not yet exist in the contract:

```java
// These calls do not compile with the empty interface above:
//
// productRepository.findById(1L);
// productRepository.save(product);
// productRepository.deleteById(1L);
```

The reason is that the interface hierarchy has not declared those methods.

Even when the storage infrastructure has a base implementation with many methods, caller Java code remains constrained by the exposed type. You should not rely on casting to access capabilities outside the repository's contract.

There are two common ways to add operations:

| Approach | When appropriate |
| --- | --- |
| Extend an interface like `CrudRepository` | The caller genuinely needs that standard group of operations |
| Selectively declare suitable signatures on an interface extending `Repository` | You want to expose a smaller contract |

Example of choosing a full group:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductCrudRepository
        extends CrudRepository<Product, Long> {
}
```

This is a different contract from the original empty interface. The CRUD methods are present because they are inherited from `CrudRepository`.

## 6. Example Model for a Selective Repository

For a concrete example, the following section chooses Spring Data JPA as the execution module. `Product` has the following Jakarta Persistence mapping:

```java
package example.repository.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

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
```

The example focuses on the repository contract; the model does not present complete business validation rules.

The annotations above belong to JPA. They are used because JPA was chosen as the illustrative environment, not because Commons requires every domain type to have `@Entity`.

For the repository to be created and executed, the application needs the JPA module, a JPA provider, data configuration, and appropriate entity/repository discovery scope. Adding Commons alone does not satisfy those conditions.

## 7. Selecting Methods on Repository

A read-only contract can be:

```java
package example.repository.data;

import java.util.List;
import java.util.Optional;

import example.repository.domain.Product;

import org.springframework.data.repository.Repository;

public interface ProductLookupRepository
        extends Repository<Product, Long> {

    Optional<Product> findById(Long id);

    List<Product> findByActiveTrue();
}
```

The two methods have different execution paths:

| Method | Meaning in a suitable JPA environment |
| --- | --- |
| `findById(Long id)` | Identifier lookup signature matching the base repository contract |
| `findByActiveTrue()` | Query generated from the condition on the `active` property |

`findById` does not appear automatically from the marker. It is present because the interface declared the signature.

`findByActiveTrue` does not become a query merely by being a Java method. Its name, return type, and execution module must align with a supported query mechanism.

If you need to save products while still not wanting to expose full CRUD, you can build another contract:

```java
package example.repository.data;

import java.util.Optional;

import example.repository.domain.Product;

import org.springframework.data.repository.Repository;

public interface ProductWriteRepository
        extends Repository<Product, Long> {

    Optional<Product> findById(Long id);

    <S extends Product> S save(S entity);
}
```

The `save` signature is chosen according to the corresponding CRUD contract. The method returns a type matching the saved object; callers should use the returned result when they need state supplied by the save process.

Do not infer that any arbitrary method name will be wired into the CRUD implementation. Renaming `save` to `persistProduct` while keeping the same parameter is not enough for the system to treat it as the same operation.

In addition, `List<Product>` can return a lot of data. As read volume grows, you should design appropriate limits or pagination rather than assuming "read-only" is inherently low-cost.

## 8. How Can a Repository Method Be Handled?

The marker does not require every method to be a derived query.

| Method type | How it gets an implementation |
| --- | --- |
| Signature matching a supported base operation | Infrastructure routes to the base implementation |
| Derived query method by name | Module parses and creates a query according to its capabilities |
| Method with an explicit query declaration | Module's query mechanism handles it |
| Default method | Java method body provides the logic |
| Method belonging to a custom fragment | Fragment implementation provides the behavior |

For example, you can add a default method to a read-only interface:

```java
public default Product requireById(Long id) {
    return findById(id)
        .orElseThrow(() ->
            new IllegalArgumentException("Product not found")
        );
}
```

The snippet above sits inside `ProductLookupRepository`, where `findById` already exists. It combines an exposed operation with handling for the not-found case.

The infrastructure does not need to interpret the name `requireById` as a new query because the default method already has a body to execute.

Conversely, if you only declare:

```java
void approveAllProducts();
```

without a valid implementation, fragment, or query mechanism, the marker cannot infer an algorithm for "approve all products." Depending on the processing mechanism and initialization timing, the application may encounter an error when the method is parsed or invoked.

## 9. @NoRepositoryBean for Shared Base Interfaces

Suppose multiple repositories need to expose a method to look up by identifier. You can create an intermediate interface:

```java
package example.repository.data;

import java.util.Optional;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface ReadOnlyRepository<T, ID>
        extends Repository<T, ID> {

    Optional<T> findById(ID id);
}
```

Concrete interface:

```java
package example.repository.data;

import example.repository.domain.Product;

public interface ProductReadOnlyRepository
        extends ReadOnlyRepository<Product, Long> {
}
```

Distinguish the roles of the two interfaces:

| Interface | Purpose |
| --- | --- |
| `ReadOnlyRepository<T, ID>` | Shared contract without a fixed domain type |
| `ProductReadOnlyRepository` | Concrete repository for `Product` and `Long` |

`@NoRepositoryBean` tells the infrastructure not to create a repository bean directly for that base interface. The concrete interface still needs to be discovered and configured according to the storage module.

This is not a database-level "write prohibition" annotation. The name `ReadOnlyRepository` and exposing only `findById` express a read contract; they do not automatically establish a read-only database account or transaction policy for other access paths.

Do not place `@NoRepositoryBean` on a concrete interface if you want the infrastructure to create a bean for that interface itself.

## 10. Repository and @Repository Are Two Different Concepts

Similar names easily confuse learners:

| Characteristic | `Repository<T, ID>` | `@Repository` |
| --- | --- | --- |
| Kind | Java interface | Spring stereotype annotation |
| Package | `org.springframework.data.repository` | `org.springframework.stereotype` |
| Has domain and ID generics | Yes | No |
| Primary role | Marks and describes a Spring Data repository contract | Marks a data access component in the Spring component model |
| Automatically supplies bodies for arbitrary interfaces | No | No |

For example, a hand-written data access class can carry `@Repository` and be registered via appropriate component scanning. The annotation is also involved in persistence exception translation when the corresponding infrastructure is present.

For a properly configured Spring Data interface, adding `@Repository` is normally unnecessary for the repository infrastructure to create a bean.

Conversely, putting `@Repository` on an arbitrary interface does not make regular component scanning auto-generate implementations for that interface's methods.

You need to be clear whether you are using Spring Data's repository registration mechanism or registering a hand-written implementation class.

## 11. @RepositoryDefinition Is Another Way to Describe a Contract

In cases where you do not want an interface to extend `Repository`, Spring Data provides the `@RepositoryDefinition` annotation to declare the domain and ID types:

```java
package example.repository.data;

import java.util.Optional;

import example.repository.domain.Product;

import org.springframework.data.repository.RepositoryDefinition;

@RepositoryDefinition(
    domainClass = Product.class,
    idClass = Long.class
)
public interface ProductLookupContract {

    Optional<Product> findById(Long id);
}
```

This is an alternative way to describe a repository. It still requires:

- Being discovered by the appropriate module's repository mechanism.
- Having valid mapping and storage configuration.
- Declaring methods that have a supported execution path.

There is no need to use both this annotation and the marker interface simultaneously just to repeat the same information.

You should also distinguish `@RepositoryDefinition` from `@Repository`: the first describes a repository contract for Spring Data, whereas the second is a Spring Framework stereotype.

## 12. From Marker to an Executable Repository Bean

You can picture the process by the following responsibilities:

```mermaid
flowchart TD
    A["Interface extending Repository<Product, Long>"]
    B["Repository detection configuration"]
    C["Read metadata and classify methods"]
    D["Storage module factory"]
    E["Provided repository proxy or implementation"]
    F["Operations on the data store"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
```

This is a responsibility model for understanding the process, not a guarantee that every step happens exactly once or at the same time in every configuration.

Commons provides the shared abstractions and infrastructure. Modules such as Spring Data JPA or Spring Data MongoDB supply the integration to execute on a specific technology.

From this, three levels can be distinguished:

1. **Compilable Java:** the interface and referenced types are on the compile classpath.
2. **Registered repository:** the interface is recognized, bound to the appropriate module, and created as a bean.
3. **Correctly executing operations:** queries, mappings, connections, data, and required conditions all align.

The marker primarily participates in describing and recognizing the contract. It does not by itself prove all three levels succeed.

### When Multiple Repository Modules Are Present

`Repository` and `CrudRepository` are generic contracts. Extending them alone may not be enough to determine which module an interface belongs to in an application with multiple Spring Data modules.

The application may need to use module-specific interfaces, appropriate mappings, or explicit package-scope configuration. If a domain type carries multiple kinds of mappings, disambiguation needs even more careful attention.

This is an intentional limitation of the common marker: it describes the repository role without choosing a storage technology on the application's behalf.

## 13. What Does the Marker Not Guarantee?

| Decision needed | Why it cannot be inferred from the marker |
| --- | --- |
| Set of CRUD methods | The root interface does not declare those methods |
| Data store type | The marker is shared across multiple modules |
| ID generation and mapping | Depends on the model and storage technology |
| Transaction scope | Depends on configuration and the actual implementation |
| Data access permissions | Generics do not carry complete user or tenant policies |
| Business rules | The marker does not know cancellation or state-transition rules |
| Query performance | Does not describe indexes, execution plans, or data size |
| Active projection, QBE, or auditing support | Requires corresponding contracts, integration, and module support |

For example, having `Repository<Order, Long>` is not enough to conclude a shipped order is allowed to be deleted. Having `Repository<Customer, UUID>` is also not enough to allow a user to read any customer by ID.

Keeping this boundary clear helps you use the common abstraction without attributing guarantees to it that it does not provide.

## 14. Contract Identification Exercise

Consider three independent declarations:

```java
interface A extends Repository<Product, Long> {
}
```

```java
interface B extends Repository<Product, Long> {
    Optional<Product> findById(Long id);
}
```

```java
interface C extends CrudRepository<Product, Long> {
}
```

Assume types are imported properly and the storage environment is configured appropriately.

### Question 1: Which interface exposes findById?

- `A` does not expose it.
- `B` exposes it directly.
- `C` receives the method via the extended CRUD contract.

### Question 2: Which interface exposes save?

Among the three declarations above, `C` exposes it via `CrudRepository`. `A` and `B` do not have a `save` method in their contracts.

### Question 3: Is A meaningless because it has no methods yet?

No. It still describes a repository type and domain/ID information, though it does not yet provide data operations to callers. In a real application, you should identify why the contract is kept empty or add appropriate methods.

### Question 4: Is Commons alone enough for B and C to access data?

No. Commons provides the shared types and infrastructure; an executable repository still requires the corresponding module and configuration.

### Question 5: If you only need to look up a product by ID, which option expresses the narrowest contract among the three?

`B` expresses exactly one lookup-by-ID operation. `C` is more appropriate when the caller genuinely needs the full CRUD group. `A` does not yet meet the need to call a lookup method.

## 15. Key Takeaways

`Repository<T, ID>` is a marker interface carrying generic information about the domain type and identifier. It establishes a common starting point for Spring Data Commons's repository model while allowing applications to choose method scope rather than defaulting to full CRUD.

Distinguish **marking a repository**, **exposing methods**, and **providing an implementation**. The marker serves the first role; the interface hierarchy or declarations determine the second; the storage module and properly configured infrastructure fulfill the third.
