# Reusing Generic Fragments Across Multiple Domain Types

In the **Repository fragments** chapter of **SPRING_DATA_COMMONS**, this lesson presents how to package a shared capability into a generic fragment and compose that capability into multiple repositories. The goal is to preserve the domain type at call sites, share the implementation where appropriate, and clearly delineate what depends on the storage technology.

The running example validates constraints of `Customer` and `Product` prior to an application-chosen write operation. The fragment only checks the object; the service decides when to invoke validation and when to save. This separation makes it easy to examine the generic contract, repository composition, and data access responsibilities independently.

## 1. Problem to solve

Suppose the application has two repositories:

- `CustomerRepository` manages customers.
- `ProductRepository` manages products.

Both need to validate objects using the same workflow: reject null inputs, run the validator, and fail if any violations exist. If each repository had its own separate implementation containing that entire workflow, changing error handling would require editing multiple places.

We want to design a capability with the following semantics:

~~~text
EntityChecks<Customer> → accepts and returns Customer or a valid subtype
EntityChecks<Product>  → accepts and returns Product or a valid subtype
~~~

The shared capability here is the **validation algorithm**, while the concrete constraints live on each domain type. There is no need to put each entity's field names, table names, or query statements into the fragment.

Before choosing a fragment, you should also consider a regular validation service. A fragment fits when the team wants to expose this capability directly on the repository API as an opt-in mechanism. If validation belongs only to a single business flow, placing it in a service may be simpler.

## 2. Generic contract and concrete repositories

A fragment consists of an interface representing the capability and an implementation fulfilling that capability. A concrete repository extends the fragment interface to gain the additional methods. One generic implementation can serve multiple repositories with different domain types. This is Spring Data's composition mechanism, described in [Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html).

In this lesson's design:

~~~mermaid
flowchart LR
    C[CustomerRepository] --> CB[CRUD for Customer]
    C --> CF[EntityChecks Customer]
    P[ProductRepository] --> PB[CRUD for Product]
    P --> PF[EntityChecks Product]
    CF --> I[EntityChecksImpl: shared code]
    PF --> I
    I --> V[Jakarta Validator]
~~~

The diagram illustrates sharing implementation code. It does not promise a specific number of bean instances or a mechanism generating a separate bean per generic type argument.

There are three layers of information to keep distinct:

| Component | Responsibility in the example |
| --- | --- |
| `EntityChecks<T>` | Defines a type-safe validation operation |
| `EntityChecksImpl<T>` | Executes the shared validation workflow |
| Concrete repository | Binds `T` to `Customer` or `Product` and selects the store repository type |

Writing `<T>` only opens up parameterization. The implementation must still have an algorithm that genuinely does not depend on specific domain type names.

## 3. Complete example: data validation fragment

### 3.1. Prerequisites to apply the example

The example uses APIs from the `jakarta.*` namespace, an application with JPA configured, and a compatible Bean Validation provider. The public classes below reside in separate Java files matching their class names.

Spring Data Commons provides the abstraction and repository composition mechanism; `JpaRepository` belongs to Spring Data JPA; `Validator` belongs to Jakarta Validation. Having only Commons on the classpath is not enough to run the entire example.

Illustrative package layout:

~~~text
com.acme.shop
├── config
│   └── ValidationConfiguration.java
├── domain
│   ├── Customer.java
│   └── Product.java
├── repository
│   ├── EntityChecks.java
│   ├── EntityChecksImpl.java
│   ├── CustomerRepository.java
│   └── ProductRepository.java
└── service
    └── CatalogRegistrationService.java
~~~

The application must scan entities in `com.acme.shop.domain`, scan repositories in `com.acme.shop.repository`, and have appropriate JPA, datasource, and transaction manager configuration. The layout above describes the code to add; it does not replace the application's storage configuration.

### 3.2. Declaring the fragment

~~~java
package com.acme.shop.repository;

public interface EntityChecks<T> {

    <S extends T> S checkForWrite(S candidate);
}
~~~

The method's contract:

- Null input is rejected.
- Objects violating constraints are rejected.
- Valid objects are returned as the exact same reference.
- The method does not write data and does not create copies.

The name `checkForWrite` describes the application's intended usage. It is not a special name automatically invoked by Spring Data when executing `save`.

### 3.3. Writing the shared implementation

~~~java
package com.acme.shop.repository;

import java.util.Objects;
import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;

public class EntityChecksImpl<T> implements EntityChecks<T> {

    private final Validator validator;

    public EntityChecksImpl(Validator validator) {
        this.validator = Objects.requireNonNull(validator, "validator");
    }

    @Override
    public <S extends T> S checkForWrite(S candidate) {
        Objects.requireNonNull(candidate, "candidate");

        Set<ConstraintViolation<S>> violations =
                validator.validate(candidate);

        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }

        return candidate;
    }
}
~~~

The implementation does not need to know `Customer` or `Product`. The validator reads the constraints of the passed-in object itself.

There is no `EntityManager`, `MongoTemplate`, or I/O operation performed directly by the fragment. However, if the application writes a custom constraint validator that queries the database, you must account for that validator's cost and transaction boundaries. This example only uses local property constraints.

Per-call data resides in local variables. Do not store `candidate`, the violation set, or the current domain type in fields, because the implementation may be used concurrently across multiple calls.

### 3.4. Providing the Validator

If the application does not already have a `jakarta.validation.Validator` bean, you can configure:

~~~java
package com.acme.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.validation.beanvalidation.LocalValidatorFactoryBean;

@Configuration
public class ValidationConfiguration {

    @Bean
    public LocalValidatorFactoryBean validator() {
        return new LocalValidatorFactoryBean();
    }
}
~~~

`LocalValidatorFactoryBean` integrates Bean Validation into Spring and can be injected as `jakarta.validation.Validator`. A compatible provider is required on the classpath. If the application already supplies a suitable bean, reuse that bean instead of adding duplicate configuration. See [Spring Framework Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html).

The example calls `validator.validate(candidate)` directly using the default constraint group. It does not need `@Validated` to trigger this call and does not automatically validate every parameter of every repository method.

### 3.5. Two domain types with different constraints

Customer entity:

~~~java
package com.acme.shop.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.NotBlank;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    @NotBlank
    private String displayName;

    protected Customer() {
    }

    public Customer(String displayName) {
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }
}
~~~

Product entity:

~~~java
package com.acme.shop.domain;

import java.math.BigDecimal;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    @NotBlank
    private String sku;

    @NotNull
    @Positive
    private BigDecimal price;

    protected Product() {
    }

    public Product(String sku, BigDecimal price) {
        this.sku = sku;
        this.price = price;
    }

    public Long getId() {
        return id;
    }
}
~~~

Constraints are placed on fields, so the example does not need getters for every property for the validator to access them. The customer name constraint and product price constraints differ, yet they do not change the algorithm inside `EntityChecksImpl`.

This only checks an individual object's state. It does not prove SKU uniqueness or that data has not been concurrently modified by another transaction.

### 3.6. Composing the same fragment into two repositories

~~~java
package com.acme.shop.repository;

import com.acme.shop.domain.Customer;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long>, EntityChecks<Customer> {
}
~~~

~~~java
package com.acme.shop.repository;

import com.acme.shop.domain.Product;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long>, EntityChecks<Product> {
}
~~~

Both repositories share the fragment source, yet the allowed argument types differ:

~~~java
Customer checkedCustomer =
        customers.checkForWrite(new Customer("Lan"));

Product checkedProduct =
        products.checkForWrite(
                new Product("BOOK-001", new BigDecimal("120000"))
        );

// Does not compile if uncommented:
// customers.checkForWrite(new Product("BOOK-002", BigDecimal.TEN));
~~~

The call snippet assumes `customers` and `products` have been injected with their corresponding repositories.

Declaring the exact domain type on the repository catches mistakes at compile time. Do not replace `EntityChecks<Customer>` with the raw type `EntityChecks`, because raw types weaken this guarantee.

### 3.7. Calling validation and save in a service

~~~java
package com.acme.shop.service;

import java.math.BigDecimal;

import com.acme.shop.domain.Customer;
import com.acme.shop.domain.Product;
import com.acme.shop.repository.CustomerRepository;
import com.acme.shop.repository.ProductRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CatalogRegistrationService {

    private final CustomerRepository customers;
    private final ProductRepository products;

    public CatalogRegistrationService(
            CustomerRepository customers,
            ProductRepository products) {
        this.customers = customers;
        this.products = products;
    }

    @Transactional
    public Customer registerCustomer(String displayName) {
        Customer candidate = new Customer(displayName);
        Customer checked = customers.checkForWrite(candidate);
        return customers.save(checked);
    }

    @Transactional
    public Product registerProduct(String sku, BigDecimal price) {
        Product candidate = new Product(sku, price);
        Product checked = products.checkForWrite(candidate);
        return products.save(checked);
    }
}
~~~

Transaction boundaries are placed on the service to encompass the business workflow. The validation fragment in this example does not need to open its own transaction.

With `registerProduct("BOOK-001", new BigDecimal("-1"))`, validation fails before the service reaches `save`. With valid data, the service persists the object and returns the result of `save`.

Calling validation explicitly does not disable validation that the JPA provider may trigger on lifecycle events. You should also avoid running duplicate validations if the application does not specifically need fail-fast early error detection.

## 4. Why use both T and S?

Compare the two signatures:

~~~java
T checkForWrite(T candidate);
~~~

~~~java
<S extends T> S checkForWrite(S candidate);
~~~

`T` is the domain type bound by the repository to the fragment. `S` is the specific type of the object at a given call site, constrained so that `S` must be within `T`.

Example illustrating Java generics only:

~~~java
class Item {
}

class SpecialItem extends Item {
}

void inspect(EntityChecks<Item> checks, SpecialItem item) {
    SpecialItem checked = checks.checkForWrite(item);
}
~~~

If the method returned `T`, the result type here would only be `Item`. With `<S extends T>`, the result preserves the `SpecialItem` type.

The generic signature also creates an obligation for the implementation: the method must genuinely return a type compatible with `S`. The main example returns the exact passed-in reference, satisfying this without any cast.

An implementation that takes `candidate`, creates an object of a different domain type, and casts it to `S` breaks the contract. Adding `@SuppressWarnings("unchecked")` does not fix a design flaw.

Preserving a subtype in Java does not prove the subtype is properly mapped in the data store. If you want to persist subtypes with JPA, you still need an appropriate inheritance mapping design.

## 5. When do you need an ID type parameter?

The current fragment only accepts an object, so it does not need to know the primary key type. Adding `ID` right now would lengthen the API without expressing any useful additional constraint.

When a capability genuinely operates on identifiers, the contract may need two type parameters:

~~~java
public interface ExistingEntityChecks<T, ID> {

    void checkExisting(ID id);
}
~~~

Type binding examples:

~~~text
ExistingEntityChecks<Customer, Long>
ExistingEntityChecks<Document, String>
~~~

This is only a contract illustration. It has no implementation yet and is not composed into the main example's repositories.

To implement `checkExisting`, the implementation needs a data-loading mechanism. Generics do not supply that mechanism. You must determine the concrete storage adapter or API, the runtime domain type, and the behavior when the object is not found.

Do not inject the repository being constructed itself into the fragment and call back into that repository by default. That design easily creates circular dependencies; if the method called back happens to be the very method the fragment is replacing, there is also a risk of recursion.

## 6. When the algorithm requires a domain capability

Not every fragment fits an unbounded `T`. For example, an archive-marking capability needs the object to provide corresponding behavior:

~~~java
import java.time.Instant;

public interface Archivable {

    void markArchived(Instant at);
}
~~~

~~~java
import java.time.Instant;

public interface ArchiveMarker<T extends Archivable> {

    <S extends T> S markForArchive(S aggregate, Instant at);
}
~~~

The pure domain execution logic can be designed as follows:

~~~java
import java.time.Instant;
import java.util.Objects;

public class ArchiveMarkerImpl<T extends Archivable>
        implements ArchiveMarker<T> {

    @Override
    public <S extends T> S markForArchive(S aggregate, Instant at) {
        Objects.requireNonNull(aggregate, "aggregate");
        Objects.requireNonNull(at, "at");

        aggregate.markArchived(at);
        return aggregate;
    }
}
~~~

This is an independent design option, not a required piece to run the `EntityChecks` example.

Only domain types implementing `Archivable` can use `ArchiveMarker<T>`. Rules such as "once archived, the timestamp cannot be changed" can live inside the domain's `markArchived` method.

The operation above only mutates the object in memory. How changes are persisted to the data store must be defined separately. Do not assume every store has dirty checking or a `save` operation with identical semantics.

An upper bound `T extends Archivable` fits when all participating types genuinely share that capability. If only a few fields happen to have matching names with different behaviors, reflection by field name usually hides differences rather than forming a useful abstraction.

## 7. T does not automatically become Class<T> at runtime

The `EntityChecks` implementation does not need the domain class because it already receives the object to validate. The requirement changes if a fragment must construct queries without an entity instance in hand.

The following snippet is invalid:

~~~java
// Does not compile:
// Class<T> domainType = T.class;
~~~

Java applies type erasure; a type parameter does not produce a separate runtime class for each parameterization. See [Oracle Type Erasure](https://docs.oracle.com/javase/tutorial/java/generics/erasure.html).

Design consequences:

- Do not assume `new GenericFragment<Customer>()` automatically passes `Customer.class` to the constructor.
- Changing the constructor to `GenericFragmentImpl(Class<T> type)` is not enough; you must configure how that value is supplied.
- `candidate.getClass()` reveals the runtime class of the current object, which may be a proxy class; it is not a general-purpose solution for knowing the repository's domain type.
- Do not overwrite a `currentDomainType` field per request and reuse that field for subsequent queries.

Type information can be provided via explicit configuration or repository metadata. With the `RepositoryMethodContext` API, call metadata must be enabled before use; it is not available by default. Refer to the metadata section in [Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html).

Even when `Customer.class` is known, the fragment still does not know the actual table name, collection name, property mapping rules, or query capabilities of the store. Do not take the lowercase class name and treat it as a universal mapping rule across all systems.

## 8. Registering the implementation and troubleshooting composition errors

Under the default convention, the `EntityChecks` interface pairs with the `EntityChecksImpl` implementation; the class must be within the implementation discovery scope. The example places them in the same package as the repositories. Constructors are used to inject dependencies like normal beans. See [configuring custom implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html).

Within the scope of this example, keep registration simple: one matching implementation, one clear `Validator`, and the same configured repository package.

When startup errors occur, check against concrete facts:

| Symptom | What to check in this design |
| --- | --- |
| `checkForWrite` is treated as a query method | Does the repository extend the fragment, and is the implementation composed |
| Cannot find `Validator` bean | Are a compatible validation provider and bean present |
| Multiple dependencies of the same type exist | Which bean is selected, and is a qualifier needed |
| Works on one repository but fails on another | Do the scan scopes of each repository configuration match expectations |
| Domain type of the call is not checked | Is a raw type or cast stripping generic type information |
| Constraint does not appear in results | Is the constraint on the right property and in the right validation group |

If you move the fragment into a separate library, do not assume merely adding the JAR wires it automatically. You will need to design and verify extension registration according to your application's Spring Data version.

## 9. Pure fragments and generic base repositories serve different roles

`EntityChecks<T>` is a pure capability interface; it does not extend `Repository`. Therefore, there is no need to add `@NoRepositoryBean` just because it has a generic type parameter.

If you want multiple repositories to inherit both CRUD and validation capability together, you can create an intermediate interface:

~~~java
package com.acme.shop.repository;

import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface CheckedRepository<T, ID>
        extends CrudRepository<T, ID>, EntityChecks<T> {
}
~~~

`@NoRepositoryBean` prevents Spring Data from creating a repository directly from an intermediate interface whose type parameters remain open. It does not supply an implementation for `checkForWrite`. See [Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html).

This is an API organization choice, not a requirement to run the initial example. Concrete repositories can still extend `JpaRepository` and `EntityChecks` directly.

In an application with multiple store modules, you must clarify which module owns each repository using store-specific interfaces, domain mappings, or appropriate scan scopes. A base interface extending only `CrudRepository` does not automatically solve every case of distinguishing JPA from MongoDB. Disambiguation rules are described in [configuring multiple Spring Data modules](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html).

## 10. Distinguishing reuse by domain type vs. by data store

Two questions must be answered independently:

1. Can the algorithm be used for multiple domain types?
2. Can the implementation be used with another storage technology?

| Design | Sharing scope | Remaining conditions |
| --- | --- | --- |
| Object constraint checking like the main example | Multiple domain types | Same validation infrastructure and error contract |
| Marking objects via `Archivable` | Types that have that capability | An appropriate data persistence flow |
| Fragment calling `EntityManager` | Multiple JPA entities if the algorithm fits | Valid JPA configuration, transactions, and mappings |
| Fragment calling `MongoTemplate` | Multiple documents if the algorithm fits | Valid MongoDB mapping rules and operations |
| Fragment querying fixed field names | Only domains satisfying that premise | Premise must be documented and verified |

Do not use an `EntityManager`-based implementation for a MongoDB repository merely by swapping `T`. Similarly, a blocking fragment does not become reactive when composed into a reactive repository. Reactive flows require compatible return contracts, execution timing, and dependencies.

APIs such as pagination, sorting, projections, or Query by Example should only appear in a fragment when that capability genuinely needs them. Adding `Pageable` to a signature does not automatically generate a total count algorithm or guarantee the data store supports every query style.

For auditing, you also need to distinguish manually setting values on objects from infrastructure that automatically records creator, modifier, and timestamps. The data-checking example does not replace each module's auditing configuration.

## 11. Do not unintentionally alter the write contract

In the main example:

~~~java
customers.checkForWrite(customer);
customers.save(customer);
~~~

These are two separate calls. Another caller can still invoke `save` directly without going through `checkForWrite`. Thus this fragment offers an opt-in capability, not a mandatory policy enforcement mechanism across all write paths.

If business requirements dictate that every write must be validated, you must examine all write paths: `save`, `saveAll`, bulk updates, templates, direct SQL, and data import jobs. Enforcing it in a single method does not cover all of them.

When considering replacing `save` with a fragment, design separately for:

- How to execute the actual write without calling back in a loop into the overridden `save`.
- Semantics for new objects, existing objects, and objects detached from the persistence context.
- Returned result type, transactions, events, and failure behavior.
- Write paths that remain outside the interception scope.

Do not write a raw `INSERT` statement yourself and assume it is equivalent to all semantics of `save`. Nor should you combine unrelated business rules into one fragment just to reduce the number of classes.

If two fragments declare a method with the same signature, clarify responsibilities and call dispatch before composing them. Using distinct capability names usually keeps contracts easier to read and verify.

## 12. Scenarios to verify when applying

The scenarios below form a verification plan for learners, not test execution results bundled with this lesson:

| Scenario | Expectation to verify |
| --- | --- |
| Valid Customer called via repository | Returns the exact object; no save operation triggered by the fragment |
| Product with negative price | Throws `ConstraintViolationException` |
| Null input | Rejected immediately at the fragment boundary |
| Passing Product to `EntityChecks<Customer>` | Rejected by the compiler |
| Calling both repositories in the same application context | Both route calls to the right fragment |
| Calling `save` directly | Do not mistake it as an automatic call to `checkForWrite` |
| Multiple concurrent calls | No sharing of candidate data or violation state via fields |

Testing the implementation as a plain Java object only proves the class's algorithm. To prove that the implementation name, scan scope, and repository composition are correct, an integration test calling through the repository beans is required.

When inspecting constraints via the violation set, assert on the expected property and violation type rather than depending on `Set` element order or full localized messages.

## 13. Extended practice exercise

Add a `Supplier` domain type with a required supplier code and an email with an appropriate constraint. Then:

1. Create a concrete repository extending `EntityChecks<Supplier>`.
2. Keep the source of `EntityChecksImpl` unchanged.
3. Write a service flow that validates and then saves a supplier.
4. Confirm that supplier constraints do not alter how customer and product validation behave.
5. Document the rules that must still be enforced by the database or business layer, such as unique codes and permission to create suppliers.

The outcome of the exercise is a reusable validation capability with a clear contract. When adding a new domain type, you only declare constraints and compose the interface—reusing the truly shared logic while preserving each domain's and data store's responsibilities.