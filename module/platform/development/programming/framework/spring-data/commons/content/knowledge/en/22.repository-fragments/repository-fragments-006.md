# Intentionally Overriding Base Method Behavior

In the **Repository fragments** chapter of Spring Data Commons, overriding base method behavior means selectively replacing part of the contract the repository already provides, such as `save`. The goal is to add an explicit policy while preserving CRUD semantics and repository usage.

Spring Data Commons provides the repository model and fragment composition mechanism. Actual persistence operations are handled by the data store module. Therefore, a fragment can express a shared policy, while the concrete persistence implementation for JPA, MongoDB, or another store must match the corresponding module.

After this lesson, you will be able to:

- Recognize when to override a base method instead of adding a new method.
- Declare a fragment with a compatible signature and understand implementation selection order.
- Implement a pre-save policy without calling back into the very repository being extended.
- Identify write paths that the fragment does not automatically cover, especially batch operations and JPA dirty checking.

## 1. "Overriding" here means replacing the component handling the call

Consider a repository with the save contract from `CrudRepository`:

```java
<S extends T> S save(S entity);
```

In an ordinary repository, the storage module's base implementation handles this call. When you add a fragment that also provides a matching method, Spring Data can route the call to the fragment's implementation.

This differs from writing a Java subclass and calling `super.save(entity)`: the repository the application uses is a proxy assembled from multiple components. A fragment does not automatically have a parent object on which to call `super`.

| Extension approach | Meaning | Typical scope |
| --- | --- | --- |
| Adding `saveWithValidation(...)` | Creates a new API; the old `save(...)` can still be called separately | A specific operation with its own name and inputs |
| Fragment implementing `save(...)` | Replaces the handler for the base method on repositories composing the fragment | One or a selected group of repositories |
| Changing the repository base class | Replaces the base implementation via the module's repository factory configuration | Many repositories sharing one configuration |
| Callback or entity listener | Runs at a stage of the entity lifecycle per the storage module | Operations that actually pass through that lifecycle |
| Transactional service | Coordinates multiple repositories and multiple business steps | A complete use case |

A scope selection rule of thumb: if only `ProductRepository` needs a custom policy for `save`, a fragment is worth considering. If every repository in a system needs the same foundational behavior, evaluate a custom base class. If an operation needs to write multiple aggregates and then publish business events, a service is usually a better place to coordinate.

## 2. Precedence order in composition

The repository can be visualized as follows:

```mermaid
flowchart TD
    A[Application calls ProductRepository.save] --> B[Repository proxy]
    B --> C[Fragment with matching save method]
    C --> D[Policy check]
    D --> E[Module-specific save implementation]
    E --> F[Data store]
```

Custom fragments have higher precedence than the base implementation and repository aspects when a method matches. This is the mechanism that enables intentional overriding.

When multiple custom fragments provide the same method, the order of fragment declarations on the repository interface determines conflict resolution. Do not use that ordering as an implicit mechanism to chain multiple independent policies.

Example of a conflicting structure:

```java
interface ProductRepository extends
        JpaRepository<Product, Long>,
        ValidatedProductSave,
        AnotherProductSave {
}
```

If two fragments both handle the same `save` signature, do not assume both implementations will execute sequentially. Create a single fragment coordinating the required steps, or separate them into differently named APIs. Selecting one implementation does not equate to forming an interceptor chain.

### 2.1. There is no automatic "run the next fragment" mechanism

Inside a fragment, the following call is dangerous:

```java
// Pattern to avoid: the main repository points back to the current composition.
return productRepository.save(entity);
```

If `productRepository` is the proxy composing this fragment, the call can route right back into the currently executing method and cause recursion. Injecting the main repository into its own fragment can also create a circular dependency right at bean initialization.

The fragment must have an explicitly designed execution path down to the storage layer: a dedicated collaborator, a controlled delegation to a base implementation, or a module-appropriate storage API. Do not treat the main repository proxy as a "default implementation" to call back into.

## 3. Preserving the base method contract

For `save`, the signature to preserve is:

```java
<S extends T> S save(S entity);
```

There are two important points:

1. `S` represents the specific entity type passed in and returned. If the fragment declares a different signature, it may become an overload or cause type conflicts rather than replacing the base method properly.
2. The return value is the result of the save operation. Do not blindly return the input argument if the storage layer returns a different instance.

For instance, in JPA, the `merge` branch can return a managed instance distinct from the passed-in object. The fragment must return the delegate's result so the caller continues working with the right instance.

The following changes must be viewed as contract changes and evaluated separately:

- Returning `null` on invalid data even though the method is expected to return the saved entity.
- Skipping the write operation without making that explicit to the caller.
- Swallowing a persistence error and returning the input as if it had succeeded.
- Turning `save` into a workflow with unexpected side effects, such as automatically sending an email on every update.
- Using a projection type as the return result of base `save`. Projections shape read results; they do not change the entity persistence contract.

"Intentional" means the new behavior has specific justification, boundaries, and verification criteria, not merely making a different method run first.

## 4. Example: checking a product policy before saving

### 4.1. Scope of the example

Requirement: every direct call to `ProductRepository.save(...)` must reject products with a blank SKU or negative price before performing the save.

The example uses **Spring Data JPA with Jakarta Persistence**, one persistence unit, and repository scanning covering the `com.example.catalog` package. This illustrates composing a Commons fragment with JPA's save implementation; it is not an implementation that transfers verbatim to every data store.

This policy validates inputs to the `save` API. It is not yet considered a guardrail for every data update path. The next section highlights the remaining paths.

### 4.2. Illustrative entity

File `Product.java`:

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

import java.math.BigDecimal;

@Entity
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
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

    public String getSku() {
        return sku;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
```

The entity is kept minimal to observe the fragment. In a real domain model, constructors or state-mutating methods can also protect product invariants.

### 4.3. Declaring the fragment interface

File `ValidatedProductSave.java`:

```java
package com.example.catalog;

public interface ValidatedProductSave {

    <S extends Product> S save(S entity);
}
```

This fragment does not extend `CrudRepository`. It only declares the slice of behavior participating in composition. The bound `S extends Product` is compatible with the `save` method of a repository managing `Product`.

### 4.4. Implementing the fragment with an explicit delegation path

File `ValidatedProductSaveImpl.java`:

```java
package com.example.catalog;

import jakarta.persistence.EntityManager;
import org.springframework.data.jpa.repository.support.SimpleJpaRepository;
import org.springframework.transaction.annotation.Transactional;

import java.util.Objects;

public class ValidatedProductSaveImpl implements ValidatedProductSave {

    private final SimpleJpaRepository<Product, Long> delegate;

    public ValidatedProductSaveImpl(EntityManager entityManager) {
        this.delegate = new SimpleJpaRepository<>(
                Product.class, entityManager);
    }

    @Override
    @Transactional
    public <S extends Product> S save(S entity) {
        Objects.requireNonNull(entity, "product must not be null");

        if (entity.getSku() == null || entity.getSku().isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }

        if (entity.getPrice() == null
                || entity.getPrice().signum() < 0) {
            throw new IllegalArgumentException(
                    "price must be present and non-negative");
        }

        return delegate.save(entity);
    }
}
```

The name `ValidatedProductSaveImpl` combines the **fragment interface name** with the default `Impl` implementation postfix. Place the implementation within the scope recognized by the repository configuration's fragment discovery mechanism. If you changed the postfix or have multiple bean candidates, configure accordingly; do not rely on merely having similar names.

In a typical single persistence unit setup, Spring can supply the matching `EntityManager` to the constructor. With multiple persistence units, selecting the right `EntityManager` must be configured explicitly, such as via a manually declared implementation bean and the appropriate persistence unit selection mechanism.

Notable points in the implementation:

- Preconditions are checked before calling the delegate.
- `SimpleJpaRepository` is the base implementation of **JPA**, not part of Commons' store-neutral contract.
- `@Transactional` establishes a transaction boundary for the fragment method when invoked through Spring's proxy infrastructure. An outer service transaction, if present, still governs the effective transaction according to propagation and active configuration.
- A delegate instantiated with `new` is not a separate proxy bean. Do not rely on transaction annotations on the delegate itself to open a transaction for this direct call.
- `return delegate.save(entity)` preserves the actual save result, including the instance returned by the `merge` branch.
- `ProductRepository` is neither injected into nor called back from the fragment.

This is a scoped delegation approach for this lesson: one entity type, one persistence unit, and one method. A manually instantiated `SimpleJpaRepository` does not automatically inherit every customization, call metadata, and internal configuration that the repository factory attaches to the proxy's base implementation. If you need to preserve those advanced configurations, design a suitable collaborator or consider a custom repository base class via JPA's factory.

### 4.5. Composing the fragment into the repository

File `ProductRepository.java`:

```java
package com.example.catalog;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository extends
        JpaRepository<Product, Long>,
        ValidatedProductSave {
}
```

The application continues calling the familiar API:

```java
Product saved = productRepository.save(
        new Product("BOOK-001", new BigDecimal("125000")));
```

The following call is rejected in the fragment:

```java
productRepository.save(
        new Product("BOOK-002", new BigDecimal("-1")));
```

In this example, `IllegalArgumentException` is thrown before the delegate executes `save`. Do not turn that error into a fake success result. The API or service layer can map the error per application conventions.

## 5. Overriding `save` does not cover every write path

A common mistake is inferring that because `save` was replaced, every operation that ultimately persists an entity will run the fragment. Composition intercepts calls passing through the proxy; internal calls within the base implementation do not automatically pass back through that proxy again.

| Execution path | Automatically covered by the fragment's `save` policy? | What to clarify |
| --- | --- | --- |
| Calling `productRepository.save(product)` via proxy | Yes, when the fragment is composed and selected properly | Verify wiring and signature |
| Calling `saveAll(products)` | Cannot be inferred from having overridden `save` | Inspect the module's implementation; may need its own override |
| Calling JPA's `saveAndFlush(product)` | Not guaranteed by default | The base method may call `save` internally on the same object |
| Modifying a JPA-managed entity and committing | Does not need to go through repository `save` | Dirty checking can write changes directly |
| Bulk updates via update statements | Not a `save` call path | Evaluate the update query API separately |
| Writing via `EntityManager`, templates, drivers, or raw SQL | Does not pass through this repository fragment | Must enforce policies on the corresponding write path |
| Persisting related entities via JPA cascade | Not individual calls through the related entity's repository | Evaluate each entity's lifecycle and constraints |

For example, in the JPA implementation, `saveAll` can loop and call `save` on the base implementation object itself. That internal call does not go back out to the proxy to re-select the fragment. Similarly, do not treat the name `saveAndFlush` as a guarantee that the `save` fragment's policy will execute.

If the business requirement is "every persisted product must have a non-negative price," intercepting only `ProductRepository.save` is not enough. You must combine appropriate layers of protection such as domain model invariants, lifecycle validation/callbacks configured for the active flow, database constraints, and control over direct update paths.

The `NOT NULL` constraint in the example only protects against null values; it does not by itself express a non-negative price or a non-whitespace-only SKU. Conditions must be expressed properly at each layer relied upon to safeguard data.

## 6. If you need to extend coverage to `saveAll`

First decide the exact contract of the batch operation:

- Reject the whole batch as soon as one invalid item is detected, or return per-item results?
- Validate all inputs before starting writes, or validate and write item by item?
- Should the entire operation run within one transaction?
- Can side effects outside the data store be rolled back?

If you choose an all-or-nothing persistence contract and the repository uses `ListCrudRepository` or a module where `saveAll` returns `List`, the fragment signature must be compatible:

```java
<S extends Product> List<S> saveAll(Iterable<S> entities);
```

For contracts based only on `CrudRepository`, the base return type is `Iterable<S>`. Do not copy signatures mechanically without checking the interfaces actually extended by your repository.

A sensible structure is to extract the policy check into a collaborator, read the `Iterable` input in a single pass into a list, validate all elements, and then delegate persistence inside an appropriate transaction. Materializing inputs must also be weighed against memory usage when data volume is large.

Do not implement `saveAll` by calling `productRepository.save` from within the fragment itself just to "reuse" logic, because that brings the main repository proxy back into a dependency cycle. You can reuse a validation helper or collaborator called by both methods.

In addition, transactions only protect resources that actually participate in the transaction. An already sent email or successful HTTP call is not automatically undone when a database transaction rolls back.

## 7. Transactions, persistence timing, and metadata

### 7.1. `save` does not equal commit

With JPA, returning successfully from `save` does not guarantee all SQL statements have executed and the transaction has committed. Constraint errors can surface at flush or commit time.

Therefore, the fragment should not mark an activity as "successfully committed" immediately after the delegate returns. If you need to emit notifications only after commit, use transaction synchronization or post-commit event handling aligned with application requirements.

### 7.2. The outer transaction still determines actual behavior

If a service has already opened a transaction and calls the repository inside it, the fragment typically joins the existing transaction according to configured propagation. An annotation on the fragment does not automatically convert an outer read-only transaction into a new writable transaction.

Write methods must be invoked in the proper transaction context. Do not use overriding `save` to mask unclear transaction boundaries in services.

### 7.3. Do not infer new entity status solely from ID

An error-prone implementation looks like this:

```java
// Assumption too narrow for a general-purpose save mechanism.
if (entity.getId() == null) {
    entityManager.persist(entity);
} else {
    entityManager.merge(entity);
}
```

Spring Data JPA determines whether an entity is new based on metadata, version properties, or contracts like `Persistable`, depending on the model. An entity using an assigned ID can still be a new entity.

The main example uses `SimpleJpaRepository` to avoid rewriting the `persist`/`merge` branch based on a single ID assumption. When changing the delegation approach, preserve state detection rules and return value semantics.

### 7.4. Overriding does not mean every feature is automatically preserved

Auditing, optimistic locking, entity callbacks, and metadata attached to repository methods each have module-specific integration points. A call path through low-level storage APIs is not automatically equivalent to calling through a factory-configured repository.

For example, a native update can bypass auditing based on the entity lifecycle. A fragment calling a driver directly does not automatically inherit every behavior the previous repository implementation provided.

When adding a policy, explicitly list which features must continue working: new-entity detection, versioning, auditing, transactions, and related metadata configurations. If using JPA, test with JPA scenarios; if using MongoDB or another store, verify on that module.

## 8. Avoid turning fragments into large business orchestration classes

A fragment fits behavior tightly tied to the selected repository's data access contract. It becomes hard to control if a single `save` call also tries to:

1. Load and mutate several other aggregates.
2. Call an external payment service.
3. Send notifications.
4. Transition business workflow state.

Those steps have different requirements for transactions, retries, and idempotency. Move orchestration into a use-case-named service, such as `publishProduct`, while keeping the fragment's responsibility small and clear.

Likewise, if the goal is merely caller convenience—such as reading a sorted page of results or returning a projection—evaluate existing query abstractions. There is no need to override `save` to solve a data-reading requirement.

## 9. Verifying behavior during integration

To verify that the fragment is actually selected, you need a test that goes through the Spring-created repository. Directly instantiating `new ValidatedProductSaveImpl(...)` only tests the implementation body; it does not verify composition, fragment discovery, or proxy-based transactions.

Scenarios that should be covered during integration testing:

| Scenario | Outcome to observe |
| --- | --- |
| Save a product with a valid SKU and price >= 0 | Operation is delegated and returns the save result |
| Save a product with a blank SKU | Policy error raised before calling save |
| Save a product with negative or null price | Policy error raised; not silently ignored |
| Update a detached entity in JPA | Caller receives the actual instance returned by save |
| Call the batch save method | Behavior matches the declared `saveAll` contract, not inferred from `save` |
| Service transaction present | Participates and rolls back with the actual transaction |
| Using version or auditing | Required features continue working on the chosen write path |
| Adding another fragment with an overlapping method | Conflict detected; policy is not accidentally altered |

A rejected-policy test should observe data state after the relevant transaction has ended or within an appropriate read context. Simply seeing an exception does not prove every write path is protected.

If the implementation is not invoked, check in order: whether the repository extends the fragment interface, whether the signature is compatible, whether the implementation name and postfix match configuration, whether the implementation falls within discovery scope, and whether the call actually goes through the repository proxy.

## 10. Practice exercise

Given `ProductRepository` with the `save` validation fragment from the example above, design changes for three requirements:

1. Only the product repository needs this policy, while other repositories keep their current contracts.
2. `saveAll` must validate the entire list before beginning writes and fail the whole batch if any product is invalid.
3. The database must always reject negative prices, even when an administrative tool writes directly.

Solution direction:

- The first requirement aligns with composing a dedicated fragment into `ProductRepository`.
- The second requirement needs its own `saveAll` contract, input validation, and clear transaction boundaries; do not override only `save` and expect internal calls to route back through the fragment.
- The third requirement needs an appropriate database constraint. The fragment can provide early errors for the application, but it cannot control an external write tool.

When evaluating an option, describe precisely: **which method has its behavior replaced, which calls go through the fragment, which operations are delegated, and what still needs to be guaranteed at another layer**. That is the foundation for extending a repository while keeping its contract understandable and trustworthy to callers.