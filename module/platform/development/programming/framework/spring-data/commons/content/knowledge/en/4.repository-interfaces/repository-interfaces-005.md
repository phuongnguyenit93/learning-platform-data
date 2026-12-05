# Generic Base Interfaces and @NoRepositoryBean

## 1. Why Does an Application Need a Base Repository?

An application often has many repositories with similar needs:

- Saving an aggregate.
- Reading by identifier.
- Checking existence.
- Converting a not-found case into a consistent error.
- Limiting the operations exposed to the business layer.

If each repository redeclares those contracts individually, signatures and conventions easily drift apart. A generic base interface lets you express the common part in one place, then let concrete repositories bind the domain type and ID type.

In the **SPRING_DATA_COMMONS** module, this is the bridge from built-in abstractions like `Repository` and `CrudRepository` to how an application organizes its repositories. It also lays the groundwork for extending queries, pagination, projections, and auditing, though it does not automatically implement every store-specific need.

Two questions must be answered separately:

1. Which interface is used only as an intermediate contract?
2. Which interface represents a concrete repository that needs a bean created?

`@NoRepositoryBean` addresses the classification in the first question. This annotation does not provide implementations for new methods.

## 2. Reading the Two Generic Parameters Correctly

A base contract might start as follows:

```java
import org.springframework.data.repository.Repository;

public interface ApplicationRepository<T, ID>
        extends Repository<T, ID> {
}
```

This is only the generic shape, not yet a complete declaration suitable for repository scanning. The next section adds the necessary annotation and methods.

| Parameter | Meaning | Example |
| --- | --- | --- |
| `T` | The aggregate or domain object type managed by the repository | `Customer`, `Product` |
| `ID` | The identifier type of that domain | `Long`, `UUID`, `String` |

Concrete repositories close the type parameters:

```text
ApplicationRepository<T, ID>
        |
        +-- CustomerRepository
        |      T  = Customer
        |      ID = Long
        |
        +-- ProductRepository
               T  = Product
               ID = UUID
```

`ID` is a data type, not a field name and not an identifier value. One domain using `Long` does not force every other domain to use `Long`.

The ID type must match the domain's actual mapping in the store. Declaring `ApplicationRepository<Customer, String>` does not convert a `Long` Customer identifier into a String.

The examples below assume the domain already has appropriate mapping and repository infrastructure. Commons generics and annotations do not configure connections or create mappings for a data store.

## 3. @NoRepositoryBean Marks an Intermediate Contract

### 3.1. Complete Declaration

```java
import java.util.Optional;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface ApplicationRepository<T, ID>
        extends Repository<T, ID> {

    <S extends T> S save(S entity);

    Optional<T> findById(ID id);

    boolean existsById(ID id);
}
```

The annotation belongs to package:

```java
org.springframework.data.repository.NoRepositoryBean
```

When Spring Data infrastructure scans repositories, this interface is excluded from the list of candidates for creating standalone repository beans.

The reason is that `ApplicationRepository<T, ID>` is not yet bound to a specific domain. It exists for other interfaces to inherit its contract.

### 3.2. What Does the Annotation Not Do?

`@NoRepositoryBean`:

- Does not generate implementations of `save`, `findById`, or custom methods.
- Does not enable repository scanning on its own.
- Does not replace JPA, MongoDB, or other store configuration.
- Does not stop child repositories from working.
- Does not configure transactions, access permissions, or read-only policies.
- Does not prevent all manual bean registration approaches in the Spring container.

Its meaning lies within Spring Data's repository detection process. Do not interpret the annotation as a global ban saying "there must never be an object implementing this interface."

### 3.3. Why Do Standard Methods Still Work?

The interface above extends the `Repository` marker interface and then exposes a subset of familiar CRUD signatures.

With a store that supports the corresponding repository, the infrastructure can route methods matching standard contracts to the store's repository implementation. For example, Spring Data JPA has its own base implementation for those operations.

What makes those methods work is the coordination between supported signatures and the store's repository infrastructure. `@NoRepositoryBean` merely excludes the intermediate interface from creating its own bean.

## 4. Concrete Repositories Bind Domain and ID

### 4.1. Two Repositories Sharing a Contract

```java
import java.util.Optional;

public interface CustomerRepository
        extends ApplicationRepository<Customer, Long> {

    Optional<Customer> findByEmail(String email);
}
```

```java
import java.util.Optional;
import java.util.UUID;

public interface ProductRepository
        extends ApplicationRepository<Product, UUID> {

    Optional<Product> findBySku(String sku);
}
```

Assumptions:

- `Customer` has a `Long` identifier and a Java property `email`.
- `Product` has a `UUID` identifier and a Java property `sku`.
- The chosen store supports these query methods.
- Scanning configuration covers both concrete repositories.

Do not place `@NoRepositoryBean` on the two concrete interfaces if you want the infrastructure to create beans for them.

The annotation on the base interface does not exclude the entire child repository subtree. The infrastructure still examines each concrete repository, resolves its generics, and registers beans according to store configuration.

### 4.2. What Callers See

| Repository | Inherited methods | Own methods |
| --- | --- | --- |
| CustomerRepository | `save(Customer)` per generic contract, `findById(Long)`, `existsById(Long)` | `findByEmail(String)` |
| ProductRepository | `save(Product)` per generic contract, `findById(UUID)`, `existsById(UUID)` | `findBySku(String)` |

The inherited methods column describes usage for the concrete domain; the actual signature of `save` remains `<S extends T> S save(S entity)`.

`ApplicationRepository` itself has no `deleteById`, so callers using this contract are not provided a delete operation. This is a way to design a narrower API instead of inheriting full CRUD and reminding callers to avoid certain methods.

### 4.3. Injecting a Concrete Repository

```java
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer findCustomer(Long id) {
        return customers.findById(id)
                .orElseThrow(
                        () -> new IllegalArgumentException(
                                "Customer not found"
                        )
                );
    }
}
```

Injecting the concrete repository clearly expresses which domain the service works with. Injecting an overly broad base type or raw type when multiple repositories exist can make bean selection ambiguous.

Spring can use generic information in many dependency-resolution scenarios, but you should not omit concrete types and expect the framework to infer the domain from a variable name.

## 5. Choosing to Extend Full CRUD or Expose a Subset

### 5.1. Extending the Full Contract

If the application genuinely wants every base repository to have full CRUD:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface FullCrudRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

Child repositories receive saving, reading, counting, and the delete operations provided by the CRUD contract.

This is concise, but every inherited method becomes part of the public API. You cannot use a child interface to "un-inherit" a delete method already exposed on the parent interface.

### 5.2. Exposing a Narrow Contract

`ApplicationRepository` in the previous section only exposed save, lookup by ID, and existence check. A read-only variant might be:

```java
import java.util.Optional;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface LookupRepository<T, ID>
        extends Repository<T, ID> {

    Optional<T> findById(ID id);

    boolean existsById(ID id);
}
```

Concrete repository:

```java
public interface ProductLookupRepository
        extends LookupRepository<Product, java.util.UUID> {
}
```

This is a restriction on the Java contract, not a security mechanism or proof that data is strictly immutable. Database account write privileges, other APIs, and entity management mechanics still require separate design.

For example, a managed JPA entity can be mutated and persisted by dirty checking inside a suitable transaction. The absence of a `save` method on one interface is not enough to disable that mechanism.

### 5.3. Be Careful with Generic Signatures

When copying standard methods, keep the exact intended signature:

```java
<S extends T> S save(S entity);
```

`S` is a subtype of `T`, allowing the return type to preserve its relationship with the passed-in object type per the contract.

Do not arbitrarily alter signatures when extending an interface that already has a generic method with the same name. Due to Java's type erasure and overriding rules, a nearly identical declaration can cause conflicts instead of forming a valid overload.

Nor should you arbitrarily change `Optional<T> findById(ID id)` to another return type and assume the store will understand it the same way. Rely on the contract actually supported by your version and store.

## 6. Adding Shared Behavior with Default Methods

Behavior that can be written entirely in terms of methods already exposed by the contract is a good candidate for a default method.

For example, adding to `ApplicationRepository<T, ID>`:

```java
default T requireById(ID id) {
    if (id == null) {
        throw new IllegalArgumentException(
                "Identifier must not be null"
        );
    }

    return findById(id)
            .orElseThrow(
                    () -> new java.util.NoSuchElementException(
                            "Entity not found"
                    )
            );
}
```

The service can then call:

```java
Customer customer = customers.requireById(customerId);
```

### 6.1. What Is Reused?

- Input validation.
- Converting an empty result into a standardized error type.
- Behavior composition built on `findById`.

A default method already has a Java method body. The repository infrastructure can execute it without needing to derive a new query solely from the name `requireById`.

Inside the default method, the `findById` call still flows through the corresponding repository mechanism to read data. Handling the not-found case belongs to the application contract; accessing the data store is performed by the store.

### 6.2. No Need to Call existsById Before findById

A less suitable approach is:

```text
if existsById(id) is false then throw an error
then call findById(id) to retrieve the object
```

This can trigger two data-access operations and still does not eliminate the possibility of data changing between them.

If the need is to retrieve the object or report not found, calling `findById` directly and handling `Optional` is clearer.

### 6.3. Limits of Default Methods

A default method does not inject an `EntityManager`, `MongoTemplate`, or driver. Nor does it automatically create a transaction boundary covering all calls you combine inside it.

If the behavior needs to coordinate multiple aggregates, check inventory, publish events, or span multiple stores, consider a service and an appropriate transaction boundary.

For example, "create an order and deduct inventory" should not become a default method on every `ApplicationRepository<T, ID>` simply because Java lets you call multiple methods inside a method body.

## 7. Declaring a New Abstract Method Does Not Create an Implementation

Consider a change:

```java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface ArchivingRepository<T, ID>
        extends Repository<T, ID> {

    void archiveById(ID id);
}
```

The interface has `@NoRepositoryBean`, yet there is no storage logic for `archiveById`.

When a concrete repository inherits this method, the infrastructure still has to find a way to implement it. The annotation on the base interface does not instruct Spring Data to guess that "archive" means flipping a flag, moving tables, or soft-deleting.

If the method does not match a supported base method, has no default body, has no extended implementation, and has no valid declared query, the infrastructure may try to parse it as a query method and fail.

The exact error and when it surfaces depend on configuration, store, and repository initialization.

### 7.1. Choose the Mechanism by Behavior Type

| Behavior to add | Mechanism to consider |
| --- | --- |
| Composing logic from existing repository methods | Default method |
| Querying by properties supported by the store | Derived query or store-specific declared query |
| A group of custom queries for specific domains | Repository fragment |
| Changing base behavior across many repositories in a store | Custom base implementation and corresponding factory configuration |
| Business workflow coordinating multiple operations or aggregates | Service/domain service |

`@NoRepositoryBean` can appear on the base interface in these designs, but it does not replace the implementation mechanisms in the right column.

### 7.2. Example of a Domain-Specific Fragment Contract

```java
public interface CustomerStatusOperations {

    void deactivateCustomer(Long customerId);
}
```

```java
import java.util.Optional;

public interface CustomerRepository
        extends ApplicationRepository<Customer, Long>,
                CustomerStatusOperations {

    Optional<Customer> findByEmail(String email);
}
```

This design makes clear that the status operation belongs to `Customer`. You must still provide the fragment implementation and appropriate detection configuration; the two interfaces alone do not complete the customization.

By default convention, the fragment implementation can be named `CustomerStatusOperationsImpl`. The implementation contents depend on the store and the `Customer` model.

Do not put `deactivateCustomer` into a generic base for `Product` and every other domain just to save one declaration.

### 7.3. Custom Base Implementation Is a Different Step

With JPA, a custom base implementation typically extends the appropriate JPA base class, receives entity metadata and `EntityManager`, and is registered via the corresponding repository configuration.

For MongoDB, the implementation base and data-access components differ. Having the base interface in Commons does not turn an implementation using `EntityManager` into a shared implementation for every store.

Choose this path when you genuinely need a foundational change for a group of repositories. Do not build a custom factory just to add a default method that turns an `Optional` into an exception.

## 8. Inherited Query Methods Still Have Domain Constraints

### 8.1. A Base for Domains with an Active Status

```java
import java.util.List;

import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface ActiveRepository<T, ID>
        extends ApplicationRepository<T, ID> {

    List<T> findByActiveTrue();
}
```

Concrete repositories can use:

```java
public interface CustomerRepository
        extends ActiveRepository<Customer, Long> {
}
```

```java
public interface ProductRepository
        extends ActiveRepository<Product, java.util.UUID> {
}
```

Assume both `Customer` and `Product` have a Java property `active` with matching meaning.

The compiler only sees the generic parameters. It does not check whether property names in a derived query exist on every type `T`.

The query infrastructure validates properties when processing each concrete repository. If `Product` only has `enabled` and not `active`, inheriting `findByActiveTrue` can cause an error.

### 8.2. @NoRepositoryBean Does Not Skip Validation of Inherited Methods

The `ActiveRepository` base does not get its own bean, yet its methods remain part of the contracts of `CustomerRepository` and `ProductRepository`.

Therefore:

- Not creating a bean for the base does not mean ignoring everything inside the base.
- Inherited query methods must still be valid for each concrete domain.
- Common filter conditions must still be supported by the store.
- Property names and business semantics must stay consistent across the applicable domain group.

If only some domains have `active`, use a dedicated base branch for that group instead of adding the method to the application-wide base.

### 8.3. Do Not Let Auditing Annotations Create False Expectations

A domain with `@CreatedDate` does not automatically gain an `active` property. A domain with auditing fields also does not automatically satisfy every time-based query you might want to put on a base.

If you create a base with `findByCreatedAtBefore`, every domain using that base must have a compatible `createdAt` property, valid mapping, and store support for the corresponding query.

Auditing configuration populating values and the ability to query a property are related but distinct concerns.

## 9. Multiple Layers of Intermediate Interfaces

An application can be organized into a capability tree:

```text
Repository<T, ID>
    |
    v
ApplicationRepository<T, ID>        @NoRepositoryBean
    |
    +-- ActiveRepository<T, ID>     @NoRepositoryBean
    |       |
    |       +-- CustomerRepository (T=Customer, ID=Long)
    |       |
    |       +-- ProductRepository (T=Product, ID=UUID)
    |
    +-- InvoiceRepository (T=Invoice, ID=Long)
```

In this tree:

- `ApplicationRepository` is the shared contract.
- `ActiveRepository` adds a requirement met only by domains that have an active status.
- `InvoiceRepository` is not forced to have `active`.
- Concrete interfaces close the generics and are bean-creation candidates when configured properly.

Explicitly annotate every application-defined intermediate interface with `@NoRepositoryBean`. Do not rely on assuming an annotation at an upper level automatically handles every level below it.

Even an intermediate interface that has already closed its generics can carry the annotation if you intentionally do not want it to become a standalone bean:

```java
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface CustomerContract
        extends ApplicationRepository<Customer, Long> {
}
```

The annotation expresses the interface's role in the design, not merely a "generics error fix." A concrete `CustomerRepository` can extend `CustomerContract` and still have a bean created when configured properly.

Do not create multiple layers if they merely rename things without adding capability or meaning. A short base with clear responsibilities is usually easier to use than a deep inheritance hierarchy.

## 10. Deliberately Composing Pagination and Sorting

A base can combine contracts:

```java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.PagingAndSortingRepository;

@NoRepositoryBean
public interface PagedApplicationRepository<T, ID>
        extends ApplicationRepository<T, ID>,
                PagingAndSortingRepository<T, ID> {
}
```

In API lines from 3.0 onward, do not assume the paging/sorting interface automatically extends full CRUD. Explicitly declaring the needed capabilities makes the contract easier to read.

In the example:

- Save and lookup by ID come from `ApplicationRepository`.
- Standard paging/sorting operations come from `PagingAndSortingRepository`.
- Domain-specific queries remain on concrete repositories.

For example, `ProductRepository` can additionally declare:

```java
org.springframework.data.domain.Page<Product> findByActiveTrue(
        org.springframework.data.domain.Pageable pageable
);
```

`Pageable` is the contract describing the request. The store module must support the query and return type in use.

Extending a paging base does not automatically make every custom method accept a `Pageable` parameter. You must still declare the appropriate signature for that method.

If you need a variant returning `List` instead of `Iterable`, check the corresponding interfaces in your exact version. Do not alter result types by casting without guarantees from the contract.

## 11. Commons-Based Bases and Store-Specific Bases

### 11.1. Base Using Common Contracts

`ApplicationRepository` extends Commons's `Repository`. It avoids direct dependencies on JPA or MongoDB in the base signature.

This benefits contract organization, though it does not prove every added method is portable across stores. Derived queries, projections, and return types must still be checked against the module's capabilities.

A shared contract should avoid introducing:

- `EntityManager` or JPA-only query types.
- Collection names or MongoDB APIs.
- Assumptions that every store has dirty checking.
- Assumptions that every save operation has identical write timing and transaction guarantees.

### 11.2. Base Intentionally Depending on JPA

If the application determines that a group of repositories needs full JPA capabilities, it can declare:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface JpaApplicationRepository<T, ID>
        extends JpaRepository<T, ID> {
}
```

The name and contract here clearly state the JPA scope. JPA-tied methods should not be described as universal capabilities across all stores.

In an application with multiple store modules, organize repositories, domain mappings, and scanning scopes clearly. A base extending only Commons may not provide enough signals for the infrastructure to distinguish stores in every situation.

`@NoRepositoryBean` does not decide whether a child repository belongs to JPA or MongoDB. That is the job of configuration and the corresponding store-detection mechanism.

### 11.3. Do Not Mix Blocking and Reactive Contracts

If you choose reactive repositories, design the base on reactive contracts and a store with a corresponding access path.

Do not place `Optional<T>` and synchronous read methods into a reactive base and use `block()` to make them look uniform. The two models have different execution contracts; generics only help organize data types, not erase that difference.

## 12. Common Errors and How to Read Their Causes

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Infrastructure tries to process a generic interface as a standalone repository | Base lacks `@NoRepositoryBean` or an intermediate interface is not clearly classified | Annotate the right intermediate interfaces |
| JPA reports unrecognized domain or not a managed type | Unclosed generics, wrong domain, or invalid mapping | Check generics and entity mapping; do not blindly add annotations |
| Cannot inject CustomerRepository | Concrete interface was excluded or sits outside scanning scope | Check annotations on the concrete repository and store configuration |
| Cannot execute `archiveById` | Declared abstract without an implementation mechanism | Choose an appropriate default method, fragment, query, or custom base |
| `active` property error on one child repository | Shared query method does not match that domain | Move the method to the right base branch or concrete repository |
| Multiple beans match the base type | Multiple concrete repositories implement the base interface | Inject by concrete repository or use explicit bean resolution |
| CRUD method signature conflict | Generic/return type declaration violates override rules | Keep the standard contract or redesign the API |
| Assumed repository was read-only, yet data still changed | Interface restriction was confused with system-wide write policy | Inspect transactions, dirty checking, access permissions, and other write paths |

Missing `@NoRepositoryBean` does not necessarily produce the exact same message across all stores. An interface might not even be scanned under a specific configuration, hiding the error.

Conversely, an invalid-domain error is not always caused by a missing annotation. A concrete repository declaring the wrong domain type or missing mapping can produce similar symptoms.

Always inspect the exact interface the infrastructure is processing and the root cause of the error.

## 13. Checking Beans Properly

### 13.1. No Standalone Bean Differs from No Bean of the Parent Type

With:

```text
ApplicationRepository<T, ID>       @NoRepositoryBean
    ├─ CustomerRepository
    └─ ProductRepository
```

What is expected:

- No standalone repository is created just for `ApplicationRepository`.
- A bean exists for `CustomerRepository` if its configuration is valid.
- A bean exists for `ProductRepository` if its configuration is valid.

However, both concrete beans are objects implementing `ApplicationRepository`.

Therefore, calling:

```java
context.getBeansOfType(ApplicationRepository.class);
```

can return the concrete repositories. A non-empty result does not prove `@NoRepositoryBean` failed.

The annotation does not ask to strip Java inheritance relationships from the proxy.

### 13.2. Do Not Rely Solely on a Bean Name

By default convention, bean names are usually related to the repository interface name. However, applications can configure different naming rules.

When verifying, inspect the repository interface the bean represents and the corresponding registration metadata, rather than simply checking a string name and jumping to a conclusion.

Do not remove or alter `@NoRepositoryBean` just because a concrete bean is returned when querying by the base type.

## 14. Hands-on Exercise: One Base, Two Concrete Repositories

The snippets in previous sections illustrated different options. In this exercise, choose one final structure per interface; do not declare multiple versions with the same name.

### Step 1: Prepare Domains and Store

Choose a configured store and two domains:

| Domain | ID | Property for querying |
| --- | --- | --- |
| Customer | Long | `email` |
| Product | UUID | `sku` |

Set up mapping and identifier strategies per the store. If using application-assigned UUIDs, check the new-entity detection mechanism; do not assume every store handles pre-populated IDs identically.

### Step 2: Declare ApplicationRepository

Use a base exposing three methods:

```java
<S extends T> S save(S entity);

java.util.Optional<T> findById(ID id);

boolean existsById(ID id);
```

The base extends `Repository<T, ID>`, carries `@NoRepositoryBean`, and adds the `requireById` default method shown earlier.

### Step 3: Close Generics

`CustomerRepository` extends `ApplicationRepository<Customer, Long>` and declares `findByEmail`.

`ProductRepository` extends `ApplicationRepository<Product, UUID>` and declares `findBySku`.

Do not place `@NoRepositoryBean` on these two interfaces.

### Step 4: Verify Technical Outcomes

After the context initializes:

1. Both `CustomerRepository` and `ProductRepository` can be injected by their concrete types.
2. Each domain can be saved and read back via its properly typed ID.
3. `findByEmail` and `findBySku` return expected data matching fixtures.
4. `requireById` returns the object when present and throws the specified error type when absent.
5. No standalone repository is created for the generic base.
6. Looking up beans by `ApplicationRepository` can still see the concrete repositories.

Use only a non-null, non-existent ID for the "not found" scenario. Passing `null` is handled by the default method's own rule and is not evidence of an empty data query.

### Step 5: Check Contract Boundaries

Observe that the base declares no delete operations. Services using this contract do not get `deleteById` exposed out of the box.

Next, explain verbally what would change if the base extended `CrudRepository`: the entire CRUD method group would be inherited, including delete operations.

You do not need to add a delete method just to finish the exercise. The goal is to recognize how choosing the parent interface shapes the API surface.

## 15. Self-Check Questions

**Why does a generic base usually need @NoRepositoryBean?**

Because it is an intermediate contract, typically not yet bound to a concrete domain. The annotation excludes it from the list of candidates for creating standalone repository beans.

**If a concrete repository extends an annotated base, is it excluded too?**

Not automatically from that inheritance relationship alone. Concrete repositories are evaluated by the infrastructure according to their own declarations and configuration. Do not put the annotation on a concrete repository if you want a bean created for it.

**Can the annotation be used to make a new abstract method work automatically?**

No. The method still needs an execution mechanism: a supported base method, valid derived query, declared query, default method, fragment, or custom implementation.

**Is a derived query placed on a base validated against concrete domains?**

Yes. It becomes part of each child repository's contract and must be valid for the domain properties as well as store capabilities.

**Does a lookup repository without save guarantee data cannot be modified?**

No. It restricts the exposed API, whereas transactions, entity management mechanics, data store privileges, and other access paths are separate concerns.

**If getBeansOfType returns beans implementing the base, is the annotation wrong?**

No. Concrete repositories still implement the parent interface. What is excluded is a standalone repository bean for the annotated interface, not every bean assignable to that type.

## 16. Design Principles to Keep

A good base repository has a small contract, clear generic types, and behaviors that are genuinely shared.

Use `@NoRepositoryBean` to denote intermediate interfaces; close `T` and `ID` on concrete repositories; use default methods for simple composed logic; choose fragments or store-specific implementations when additional data-access mechanics are needed.

When adding derived queries, pagination, projections, metadata, or auditing to a base branch, verify that every domain in that branch satisfies those assumptions. Shared parts should make contracts clearer while keeping each store's limits and responsibilities explicit.
