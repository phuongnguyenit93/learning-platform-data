# RepositoryComposition and RepositoryFragment Sets

A Spring Data repository can expose CRUD methods, query methods, and application-implemented methods on the same interface. These methods do not necessarily have executable bodies inside the same class.

`RepositoryFragment` describes a single contribution to the repository. `RepositoryComposition.RepositoryFragments` holds fragments in order. `RepositoryComposition` combines them with a method lookup mechanism and routes calls to the appropriate implementation.

In the **Proxies and Components** chapter of the `SPRING_DATA_COMMONS` module, understanding these three concepts helps you explain how repositories extend behavior, resolve overlapping methods, and distinguish composition from other handling branches of the repository proxy.

## 1. Three Concepts at Three Distinct Levels

| Component | Role |
| --- | --- |
| `RepositoryFragment<T>` | A contribution of method signatures, optionally backed by an implementation object |
| `RepositoryComposition.RepositoryFragments` | An ordered list of fragments |
| `RepositoryComposition` | Combines fragments with method lookup, argument conversion where appropriate, and invocation of the implementation |

Although often referred to briefly as a "fragment set", `RepositoryFragments` is not an unordered `Set`. Order is an essential part of this model.

You can picture it as:

```text
RepositoryComposition
├── RepositoryFragments
│   ├── fragment A
│   ├── fragment B
│   └── base implementation fragment
├── MethodLookup
└── argument conversion mechanism when needed
```

Composition is the object supporting method implementations. The repository proxy is the object the application typically receives from Spring and can also contain additional interceptors.

## 2. RepositoryFragment: Signatures and Implementation

A fragment can contribute metadata about the methods it provides. When a fragment has an implementation, that metadata is bound to a concrete executable object.

Application-level example:

```java
public interface ActiveCustomerLookup {

    java.util.List<Customer> loadActiveCustomers();
}
```

```java
public class ActiveCustomerLookupImpl
        implements ActiveCustomerLookup {

    @Override
    public java.util.List<Customer> loadActiveCustomers() {
        // Concrete data-access body will be shown in the hands-on section.
        throw new UnsupportedOperationException(
                "Illustrating interface and implementation shape only");
    }
}
```

The implementation above illustrates shape only and is not meant as the working implementation. Section 7 provides the data-access method body.

At the infrastructure level, an implemented fragment connects two roles:

- **Signature contributor:** the type contributing method signatures.
- **Implementation object:** the object that will receive routed calls.

The signature contributor can be an explicit interface or be derived from the implementation object. Thus, a fragment is not merely a standalone Java interface. [RepositoryFragment API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryFragment.html)

### 2.1. Implemented Fragment

You can create a fragment with an interface and an executable object:

```java
RepositoryFragment<LabelProvider> fragment =
        RepositoryFragment.implemented(
                LabelProvider.class,
                new PrimaryLabelProvider());
```

`LabelProvider` and its corresponding implementation are defined in full in the standalone example in Section 6.

Passing the interface explicitly makes the signature surface contributed by the fragment clear.

Another API form accepts the implementation object alone:

```java
RepositoryFragment<?> fragment =
        RepositoryFragment.implemented(implementation);
```

This is an API snippet with an existing `implementation` variable. You do not need to call both forms for the same contribution just to "make sure the framework notices it".

### 2.2. Structural Fragment

A structural fragment describes structure without an implementation object yet:

```java
RepositoryFragment<LabelProvider> structural =
        RepositoryFragment.structural(LabelProvider.class);

boolean hasImplementation =
        structural.getImplementation().isPresent();
```

In this example, `hasImplementation` is `false`. Structural fragments are useful for structural discovery and validation; they do not automatically carry business method bodies.

You can derive a new fragment with an attached implementation:

```java
RepositoryFragment<LabelProvider> implemented =
        structural.withImplementation(new PrimaryLabelProvider());
```

Do not interpret `structural(...)` as a mechanism that auto-generates algorithms for every method in the interface.

### 2.3. A Fragment Is a Value Object; Delegates Have Their Own Lifecycle

A fragment is not an entity persisted by the repository. The underlying implementation object may be a Spring bean or an object supplied by infrastructure.

The immutability of a fragment descriptor does not make a delegate holding mutable state thread-safe. If an implementation is a shared singleton, its state and dependencies must still be designed appropriately.

## 3. RepositoryFragments: Ordered List and Functional Updates

This class is a nested type:

```java
import org.springframework.data.repository.core.support
        .RepositoryComposition.RepositoryFragments;
```

Common operations:

| API | Meaning |
| --- | --- |
| `RepositoryFragments.empty()` | Creates an empty fragment list |
| `RepositoryFragments.of(fragmentA, fragmentB)` | Creates from fragments in the order passed |
| `RepositoryFragments.from(collection)` | Creates from a collection of fragments |
| `RepositoryFragments.just(implementationA, implementationB)` | Creates from implementation objects |
| `fragments.append(fragment)` | Creates a new list with the fragment appended |
| `fragments.size()` | Number of fragments in the list |

`append` returns a new object. The existing list is not mutated in place. [RepositoryComposition.RepositoryFragments API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryComposition.RepositoryFragments.html)

Example:

```java
RepositoryFragments original = RepositoryFragments.of(primary);

RepositoryFragments extended = original.append(secondary);

// In the example with one initial fragment:
// original.size() == 1
// extended.size() == 2
```

If you only write:

```java
original.append(secondary);
```

and continue using `original`, you have not used the returned extended list.

### 3.1. Input Collection Order Must Be Meaningful

If created from a collection without an order matching your intent, do not expect composition to infer business priority on its own.

When overlapping methods exist and contribution order matters, keep an explicitly ordered list and test conflict cases.

### 3.2. Number of Parent Interfaces Need Not Equal Number of Delegates

A repository may extend multiple interfaces. Do not mechanically assume each parent interface corresponds to exactly one independent implementation object or separate bean.

Module infrastructure may use a single base implementation for multiple contracts and contribute additional functional fragments according to supported capabilities.

## 4. RepositoryComposition: Finding Methods and Invoking Implementations

Composition holds fragments together with a method lookup strategy. When receiving an invoked method, it finds a matching method via `MethodLookup` and routes to the corresponding fragment.

The API also supports argument conversion between the repository signature and implementation signature when configured. [RepositoryComposition API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryComposition.html)

Conceptual flow:

```mermaid
flowchart LR
    A["Invoked method and arguments"] --> B["RepositoryComposition"]
    B --> C["MethodLookup inspects matching signatures"]
    C --> D["Selected fragment"]
    D --> E["Implementation object"]
    E --> F["Result or exception"]
```

### 4.1. More Than Just Method Names

Two methods with the same name can differ in parameters or participate in different generic contracts. Repository metadata and the lookup strategy allow the infrastructure to match signatures accurately.

For example, a generic repository's `save` method should not be modeled by a handwritten rule comparing only the string `"save"`.

Factories can configure lookup according to repository type. The standalone example in Section 6 uses simple signatures to focus on ordering, rather than simulating all generic or reactive repository matching.

### 4.2. Selecting an Implementation Does Not Run Every Fragment

When multiple fragments can supply a matching signature, ordering and the lookup strategy determine which one is selected.

Composition does not by default invoke fragment A, then B, then the base implementation for the same call. It does not automatically turn each fragment into a "before/after" step.

If a custom fragment handles `save`, there is no guarantee that the base `save` implementation will be invoked next after the custom method returns. Any additional delegation must be explicitly designed.

### 4.3. Creating New Instances When Configuring or Appending

Operations such as `append` or `withArgumentConverter` create a new composition with the corresponding configuration.

```java
RepositoryComposition original =
        RepositoryComposition.of(primary);

RepositoryComposition extended =
        original.append(secondary);
```

Use the return value of configuration operations. Do not assume the call modified a composition currently used elsewhere.

### 4.4. Argument Conversion Has Its Own Scope

Argument conversion in composition adapts method invocations when supported by the infrastructure. It does not replace entity/document mapping converters, does not automatically translate Java objects to SQL, and does not automatically guarantee any ID types can be converted interchangeably.

Composition also does not select datasources or collections on its own. Concrete execution still belongs to the module or custom implementation.

## 5. Ordering and Signature Conflicts

In the standard custom repository model, custom implementations are composed in relevant declaration order and take precedence over the base implementation and repository aspects.

This allows a custom fragment to provide a signature matching an existing method. It also makes ordering a behavior-affecting detail. [Spring Data Commons — Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html)

Example of two contracts with overlapping signatures:

```java
public interface PrimaryLabel {

    String label();
}
```

```java
public interface FallbackLabel {

    String label();
}
```

A repository can expose both if the Java signatures are compatible. However, a call to `label()` requires choosing a specific implementation.

### Points to Consider

| Situation | How to interpret |
| --- | --- |
| Two fragments provide the same matching signature | Ordering and lookup decide which one is selected |
| Custom fragment matches a base method | Can override base behavior via composition |
| Methods with same name but different parameters | Must match signatures, not just names |
| Both generic and concrete signatures exist | Factory metadata and lookup play a role |
| Delegate annotated with `@Primary` | That is a bean selection mechanism, not something that changes composition's method routing rules |

Do not rely solely on `@Order` annotations or component-scan order to infer all priority levels. Check how the factory builds composition in the configuration in use.

For behaviors not intended to override, naming methods by clear responsibility reduces conflicts. When an override is required, inspect both the selected implementation and any behaviors on the base execution path that might be replaced.

## 6. Standalone Example: Observing the Selected Fragment

The example below uses only the composition mechanism, without creating a Spring repository bean or accessing a database. Implementations are directly instantiated POJOs; they require no dependency injection.

```java
import java.lang.reflect.Method;

import org.springframework.data.repository.core.support.RepositoryComposition;
import org.springframework.data.repository.core.support.RepositoryComposition.RepositoryFragments;
import org.springframework.data.repository.core.support.RepositoryFragment;

public class CompositionDemo {

    public interface LabelProvider {
        String label();
    }

    public static final class PrimaryLabelProvider
            implements LabelProvider {

        @Override
        public String label() {
            return "primary";
        }
    }

    public static final class SecondaryLabelProvider
            implements LabelProvider {

        @Override
        public String label() {
            return "secondary";
        }
    }

    public static void main(String[] args) throws Throwable {
        RepositoryFragment<LabelProvider> primary =
                RepositoryFragment.implemented(
                        LabelProvider.class,
                        new PrimaryLabelProvider());

        RepositoryFragment<LabelProvider> secondary =
                RepositoryFragment.implemented(
                        LabelProvider.class,
                        new SecondaryLabelProvider());

        RepositoryFragments original =
                RepositoryFragments.of(primary);

        RepositoryFragments extended =
                original.append(secondary);

        RepositoryComposition composition =
                RepositoryComposition.of(extended);

        composition.validateImplementation();

        Method method = LabelProvider.class.getMethod("label");

        System.out.println("original size: " + original.size());
        System.out.println("extended size: " + extended.size());
        System.out.println(
                "selected: " + composition.invoke(method));

        RepositoryComposition reversed =
                RepositoryComposition.of(secondary, primary);

        System.out.println(
                "reversed: " + reversed.invoke(method));
    }
}
```

Expected output for this overlapping-signature example:

```text
original size: 1
extended size: 2
selected: primary
reversed: secondary
```

This is the expected output of the illustrative code, not a measured log from a run executed in this article.

### 6.1. What the Example Demonstrates About the Model

- `append` leaves the old collection unchanged and produces a new collection.
- Both fragments contribute the same simple `label()` signature.
- Changing the order of matching fragments changes which implementation is invoked in the example.
- There is no automatic step invoking both implementations and merging two result strings.

### 6.2. What the Example Does Not Create

`RepositoryComposition.of(...)` does not register a bean into Spring, does not scan `Impl`-suffixed names, and does not automatically apply transaction advice.

If you manually `new` an implementation with fields expecting Spring injection, those fields will not receive dependencies merely because the object was placed in a composition. Therefore, the delegates in the standalone example intentionally do not use `EntityManager` or templates.

### 6.3. Validation Has Finite Scope

`validateImplementation()` checks the implementation part of the composition per the infrastructure mechanism. It does not check database connectivity, business correctness, transactions, or query efficiency.

A structural fragment without an attached executable object must be completed within the appropriate model before expecting business methods to run.

## 7. Repository Example Composing Two Custom Fragments

This section moves from the standalone mechanism to a repository created by Spring Data. The example uses JPA for concrete data access; JPA annotations are not a universal requirement for every store.

It assumes a datasource, `EntityManagerFactory`, transaction manager, and appropriate repository scanning. Types live in the same repository/domain package or within a scope discoverable by configuration.

### 7.1. Domain

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String email;
    private boolean active;

    protected Customer() {
    }

    public Customer(String email, boolean active) {
        this.email = email;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public boolean isActive() {
        return active;
    }
}
```

### 7.2. Two Fragment Contracts

```java
import java.util.List;

public interface ActiveCustomerLookup {

    List<Customer> loadActiveCustomers();
}
```

```java
public interface CustomerStatistics {

    long countActiveCustomers();
}
```

These are ordinary functional interfaces. They do not need to extend `Repository` to serve as fragments composed into a concrete repository.

### 7.3. JPA Implementations

```java
import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

public class ActiveCustomerLookupImpl
        implements ActiveCustomerLookup {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    public List<Customer> loadActiveCustomers() {
        return entityManager.createQuery(
                "select c from Customer c "
                        + "where c.active = true order by c.id",
                Customer.class
        ).getResultList();
    }
}
```

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

public class CustomerStatisticsImpl
        implements CustomerStatistics {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    public long countActiveCustomers() {
        return entityManager.createQuery(
                "select count(c) from Customer c "
                        + "where c.active = true",
                Long.class
        ).getSingleResult();
    }
}
```

Implementation names follow the fragments: `ActiveCustomerLookupImpl` and `CustomerStatisticsImpl` with the default `Impl` suffix. Place them in a discovery scope matching the repository configuration.

These implementations must be created/managed by Spring infrastructure to resolve dependencies such as `@PersistenceContext`. Do not instantiate them with `new` in a service and expect an `EntityManager` to be injected.

### 7.4. Repository Aggregating the Contracts

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                ActiveCustomerLookup,
                CustomerStatistics {

    List<Customer> findByEmail(String email);

    default boolean hasActiveCustomers() {
        return countActiveCustomers() > 0;
    }
}
```

The repository exposes multiple kinds of methods:

| Method | Expected execution path |
| --- | --- |
| `save(customer)` | Module base implementation unless overridden by a custom fragment |
| `findById(id)` | Base identifier operation |
| `loadActiveCustomers()` | `ActiveCustomerLookupImpl` |
| `countActiveCustomers()` | `CustomerStatisticsImpl` |
| `findByEmail(email)` | Module query method mechanism |
| `hasActiveCustomers()` | Default method, which then invokes the statistics method on the repository |

The custom portion in the example does not need to rewrite CRUD. The CRUD portion also does not need to know the JPQL details of the two fragments.

### 7.5. Using from a Service

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class CustomerReportService {

    private final CustomerRepository customers;

    public CustomerReportService(CustomerRepository customers) {
        this.customers = customers;
    }

    public List<Customer> activeCustomers() {
        return customers.loadActiveCustomers();
    }

    public long activeCount() {
        return customers.countActiveCustomers();
    }
}
```

The example places the read transaction boundary on the JPA service and assumes calls pass through the appropriate bean proxy. Composition itself does not create this boundary.

MongoDB, JDBC, or other store implementations can use their corresponding template/API for the same behavior-contribution idea. Mapping, transactions, and query capabilities must be verified per module.

## 8. Where Does Composition Sit in the Repository Proxy?

Not every repository method is handled by looking up a custom fragment.

In a Commons proxy-creation path at milestone 3.5.0, the factory composes the target implementation into the composition, creates the proxy, and attaches interceptors for default methods, query methods, and implementation methods. [RepositoryFactorySupport 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/repository/core/support/RepositoryFactorySupport.java)

You can picture it by responsibility:

```mermaid
flowchart TD
    A["Caller"] --> B["Repository proxy"]
    B --> C["Default method when applicable"]
    B --> D["Query method execution"]
    B --> E["Implementation method execution"]
    E --> F["RepositoryComposition"]
    F --> G["Custom fragment"]
    F --> H["Module functional fragment"]
    F --> I["Base implementation"]
    G --> J["Implementation API or dependencies"]
    H --> J
    I --> J
```

The diagram does not represent the exact order of every advisor/interceptor across all versions.

### 8.1. Derived Queries Do Not Need an `Impl` Class per Method

`findByEmail` in the example can be recognized and executed as a query method. It does not require a `FindByEmailImpl` class.

`QueryExecutorMethodInterceptor` has a mechanism for handling methods classified as queries. When a call does not belong to that query branch, it can proceed to other execution components. [QueryExecutorMethodInterceptor 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/repository/core/support/QueryExecutorMethodInterceptor.java)

Do not treat `RepositoryComposition` as a method-name parser that automatically generates all JPQL, SQL, or document queries.

### 8.2. Missing a Fragment Can Surface Errors in Another Branch

If a custom implementation is not discovered, the method may no longer be classified as originally intended. The infrastructure may try to handle it as a query method and report a property or query-creation error.

Therefore, hitting a parser error on a method intended to be custom does not mean you only need to rename the method. Check whether the fragment was actually composed.

### 8.3. Default Methods Have Their Own Handling Path

`hasActiveCustomers` has a Java body on the interface. When that body invokes `countActiveCustomers` through the repository, the statistics method is handled per the corresponding repository contract.

Do not infer that every default method is a standalone fragment implementation. Nor should you equate a repository default method call with an internal self-invocation on a service target in every AOP model.

## 9. Overriding Base Methods and Proxy Self-Invocation Risks

A custom fragment can provide a signature matching a base method, for example:

```java
public interface ValidatedSave<T> {

    <S extends T> S save(S entity);
}
```

If a repository combines that fragment with CRUD and has a matching implementation, the custom method can replace the base save path according to composition precedence.

You must clearly determine:

- Does the custom method only validate or is it also responsible for saving?
- Which object performs the final save operation?
- Is new-entity detection preserved properly?
- Which path do auditing, callbacks, and optimistic locking still run through?
- What scope does the transaction cover?

Do not inject the same repository back into the overriding implementation and invoke `save` expecting it to "fall through to base". The call may re-enter the custom path, causing a loop or dependency issues.

To delegate, use a dedicated access layer or a properly designed customization mechanism. When the goal is to change base behavior across multiple repositories, customizing the base repository is another option to evaluate per module.

## 10. Composition Immutability and Safety When Shared

The API describes composition as immutable and thread-safe. That applies to the object organizing lookups and its fragments, not an automatic guarantee for every business implementation.

For example, a singleton fragment should not hold state like:

```java
// Do not use this mutable field to remember per-request context
// in a shared singleton implementation:
// private Long currentCustomerId;
```

Two concurrent calls may need to process different customers. Per-call state should be passed via parameters or a properly designed context mechanism.

If the same fragment is reused across multiple repositories, do not assume the implementation object automatically knows which repository just invoked it. Per-call metadata, if needed, must be supported and configured properly; do not create a shared field to remember the "current repository".

Likewise, a thread-safe composition does not make an arbitrary storage dependency safe to share. Use resources in the way supported by the module and framework.

## 11. Observing the Fragment Set During Diagnosis

When holding a composition in a standalone example or inside an appropriate extension point, you can inspect the fragments:

```java
for (RepositoryFragment<?> fragment : composition.getFragments()) {
    System.out.println(
            "signature contributor: "
                    + fragment.getSignatureContributor().getName());

    System.out.println(
            "implementation: "
                    + fragment.getImplementation()
                            .map(value -> value.getClass().getName())
                            .orElse("<structural>"));
}
```

This snippet helps answer which fragments contribute signatures and which implementations are attached. It does not by itself confirm which one wins for a specific method; you must examine lookup and that invocation.

Do not assume every internal composition is registered as a Spring bean so you can call `context.getBean(RepositoryComposition.class)`. When you need to inspect a factory's actual composition, use a debugger, logs, or an extension point appropriate for the version/module.

### Questions to Follow in Order

1. Does the invoked method actually exist on the repository interface?
2. Is it classified as a default, query, base, or custom method?
3. Was the desired fragment discovered and composed in?
4. Does the fragment have an implementation object supplied with its dependencies?
5. Does the signature match under the lookup strategy?
6. Does another fragment or base method share an overlapping signature?
7. Does the chosen execution path have the required resources and transactions?

Do not draw conclusions from the proxy class name or merely from the repository bean existing.

## 12. Common Pitfalls

| Symptom | What to inspect |
| --- | --- |
| Custom method reported as a query with invalid property | Fragment interface, implementation, and discovery rules |
| Implementation has a `null` `EntityManager` field | Is the object managed and properly injected by Spring? |
| Method routes to a different fragment than expected | Ordering, overlapping signatures, and lookup strategy |
| Called append, yet active fragment count did not change | Did you retain the newly returned object? |
| Structural fragment cannot execute | No matching implementation has been supplied for that structure |
| Overrode save, yet no data is persisted | Custom method replaced the behavior without proper save delegation |
| Overridden save recurses infinitely | Is it calling back into the same method on the same repository proxy? |
| Standalone composition works, yet real repository fails | Also check discovery, metadata, proxy, DI, and store |
| Query method assumed to require its own fragment | Distinguish query execution from implementation composition |
| Shared fragment mixes context data across calls | Check mutable state and implementation lifecycle |

Regarding naming conventions, the fragment model bases implementation names on the fragment interface. Putting all custom methods into a class named after the repository plus `Impl` is the historical model; when encountering such code, verify which mechanism the project and version support before modifying it.

## 13. How to Verify When Applying to a Project

### 13.1. Verify the Pure Java Mechanism

Use the `LabelProvider` example to confirm:

- The old list remains unchanged after `append`.
- The new list contains fragments in the desired order.
- With matching overlapping signatures, the expected implementation is selected.
- No implementation is automatically called as a follow-up step unless delegation is designed.

This tests the composition mechanism, not the Spring container or database.

### 13.2. Verify a Real Repository Proxy

In a configured context:

- Obtain `CustomerRepository` from Spring.
- Prepare fixtures containing active and inactive customers in the test store.
- Call `loadActiveCustomers` and verify data matches the fragment's criteria.
- Call `countActiveCustomers` and verify the result against the controlled fixture.
- Call a CRUD method and a derived query to distinguish branches.
- If an override exists, create a scenario that distinguishes the custom implementation from the base implementation.

Do not test only the custom implementation by calling it directly and treat that as proof the repository proxy composed it properly.

### 13.3. Verify Accompanying Behaviors Separately

If a fragment performs writes, add tests for transactions, callbacks, auditing, and versioning per module.

If relying on generics or argument conversion, use data and signatures that expose type differences rather than testing only a zero-argument method.

These items are practical guidelines. This article does not claim the examples were executed in a specific application context.

## 14. Reinforcement Exercises

### Scenario A: append called, yet composition lacks the new fragment

The code calls `composition.append(fragment)` and keeps using the old variable.

**Explanation:** `append` returns a new composition. You must use the return value.

### Scenario B: two implementations handle the same signature

The team expects both to run in sequence to validate and then save.

**Explanation:** composition selects the matching implementation to execute; it does not automatically turn fragments into a before/after chain. Design explicit delegation or use an appropriate advice mechanism for that goal.

### Scenario C: instantiating a JPA fragment with `new`

The implementation is added to composition, yet `EntityManager` is never injected.

**Explanation:** building a composition does not automatically run dependency injection lifecycles. You need an implementation supplied with its dependencies under the proper management model.

### Scenario D: assuming a structural fragment already has method bodies

A structural fragment is treated as evidence that business behavior is ready.

**Explanation:** structure and implementation are separate. You must complete the executable part and verify the call path.

### Scenario E: custom method fails with a name-derivation error

The method is intended to invoke a fragment, yet the framework reports no matching property exists.

**Resolution:** check discovery and composition before renaming the query. The implementation may not have been composed into the repository as intended.

`RepositoryFragment` contributes individual slices of contracts and implementations; `RepositoryFragments` keeps them ordered; `RepositoryComposition` selects and invokes the matching execution target. Keeping these three roles clear lets you extend repositories while maintaining control over ordering, delegation scope, and store-specific behavior.
