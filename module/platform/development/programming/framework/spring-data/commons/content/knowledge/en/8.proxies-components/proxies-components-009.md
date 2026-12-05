# Boundaries Between Supported Extension APIs and Internal Implementation Details

## 1. The Problem to Solve

Spring Data repositories are typically consumed by applications through an interface. Spring Data creates the repository object, composes the required components, and routes method invocations to the appropriate handler. That composition makes a small tweak look temptingly easy: add advice, swap the factory, or use reflection to grab an object inside the proxy.

However, the fact that a technique works today does not prove the framework supports that technique as an extension point. If application code depends on proxy class names, private fields, or interceptor ordering, a library upgrade can break functionality even though the application's repository interface stays unchanged.

Within the scope of Spring Data Commons, this lesson focuses on choosing extension points for repositories and related components. Abstractions such as Repository, CRUD, queries, pagination, sorting, projections, and auditing have shared contracts, yet execution capabilities still depend on the data-store module. A hook existing in Commons does not automatically give every data store the same features.

After this lesson, you should be able to:

- Distinguish consumer APIs, extension SPIs, and internal implementation details.
- Choose a repository fragment, base interface, base implementation class, or factory according to actual need.
- Explain why `public`, `protected`, or seeing a bean is not enough to conclude a component is supported for a specific customization goal.
- Identify brittle proxy dependencies and replace them with testable contracts.

## 2. Three Concepts Often Conflated

### Consumer-Facing API

An API is the contract for application code calling into the framework. For repositories, that may be `Repository`, `CrudRepository`, `Pageable`, `Sort`, `Page`, `Slice`, or projection abstractions. Callers rely on their published behavior rather than concrete implementation objects.

For example, a service receives `CustomerRepository` via constructor and calls `findById`. The service does not need to know which proxy mechanism created the actual object.

### SPI and Supported Extension Points

An SPI is a contract for code called back by the framework. Repository fragments, auditor-providing contracts, and factory hooks documented for extension are examples in this group.

An extension point typically specifies all of the following together:

1. What kind of component you provide.
2. How the component is registered.
3. In what context the framework invokes the component.
4. Which invariants the implementer must uphold.

An interface declared in the application only becomes a repository fragment when discovered and composed through the corresponding repository composition mechanism. Having `public` methods on that interface is not enough to complete registration.

### Internal Implementation Details

Internal details are how the framework implements its contracts. Examples include the concrete interceptor list, delegate-holding fields, generated proxy class names, internal caches, and dispatch classes not published as customization points.

These details are helpful when reading source code or diagnosing errors. They do not implicitly become a sound foundation for writing business rules.

| Aspect | Consumer API | Extension SPI | Internal detail |
| --- | --- | --- | --- |
| Primary caller | Application code | Framework calling extension code | Framework components calling one another |
| Usage | Call per contract | Implement or register the proper hook | Observe to understand or diagnose |
| Need concrete implementation class? | Usually no | May need a designated base class | Often deeply coupled to current structure |
| Examples | `CrudRepository`, `Pageable` | Repository fragment, `AuditorAware` | Generated proxy class name, private fields |
| Compatibility basis | API contract of the version in use | Hook contract and integration module | Cannot be inferred from having worked once |

Both APIs and SPIs can evolve as the framework develops. "Supported" means you have a contract to check against, not that every upgrade is strictly binary-compatible without review.

## 3. Viewing a Repository as a Multi-Component Contract

The diagram below illustrates the dispatch concept only, without asserting interceptor ordering or internal class structure:

```mermaid
flowchart TD
    A[Service calls repository interface] --> B[Repository proxy]
    B --> C[Call-wrapping behavior]
    B --> D[Method dispatch]
    D --> E[Repository fragment]
    D --> F[Module-supported query execution]
    D --> G[Store base repository implementation]
    E --> H[Application adapter or client]
    F --> I[Data store]
    G --> I
    H --> I
```

A call may involve transactions, declared queries, result processing, or other components depending on configuration. Do not read the diagram as a guarantee that every repository has the exact same processing chain.

From the application perspective, the important boundary is the interface and supported composition points. You do not need to access the proxy's target object to add a business operation if a repository fragment already solves the requirement.

Nor should you equate a repository proxy with Spring's entire proxy system. General AOP utilities can provide diagnostic info, yet they do not publish contracts for how a repository dispatches methods to fragments or query executors.

## 4. How to Determine Whether an Extension Point Is Supported

### 4.1. Start from the Version and Module in Use

A correct answer must be tied to Spring Data Commons and the actual data-store module, such as JPA or MongoDB. Documentation for one module does not replace the contract of another module.

When deciding to use a hook, consult the reference documentation and Javadoc for your project's exact version. Look for concrete guidance on registering custom implementations, replacing the repository base class, or customizing factory hooks. Also check deprecation notices and migration guides if present.

This lesson does not pin internal class names or a single factory setup across all versions. That is deliberate: real configuration must follow the contracts of the version and data store your application chose.

### 4.2. Evaluate by Intended Purpose

A type can be a public API for reading metadata without being a point intended for replacing execution. Being able to call a method does not mean you can subclass its declaring class or replace a framework-managed bean.

Valuable signals include:

- Documentation directly describes the customization scenario you need.
- There is a designated interface, base class, or hook for extenders.
- There is a clear registration mechanism and scope of impact.
- Javadoc specifies responsibilities, parameters, lifecycle, and usage preconditions.

Insufficient signals include:

- The IDE lets you import a class.
- A constructor or method has `public` or `protected` visibility.
- A community example uses reflection and produces the desired outcome.
- A test can fetch the bean or cast the object to an observed type.
- The package name contains `support` or `core`, or a class name starts with `Simple`.

You cannot infer internal-only status solely from a package name or class name. Conversely, a `public` class may still exist primarily to coordinate between framework components.

### 4.3. Distinguish Contracts from Implementation Coincidences

Suppose the goal is to ensure a repository can look up customers by email within the scope the current user is allowed to view. The contract that matters is inputs, outputs, and authorization rules. The name of the interceptor that handled the call is not part of the business requirement.

If a test passes only when the proxy class has a certain name, the test is guarding an implementation coincidence. If the test verifies an unauthorized user receives no data, it is guarding the required behavior.

## 5. Choosing an Extension Point from Concrete Requirements

| Requirement | Suitable approach to evaluate | What to verify |
| --- | --- | --- |
| Add an operation with its own name and contract | Repository fragment | Discovery, fragment composition, and execution adapter |
| Share a utility method built from existing repository methods | Base interface and default method | Expressibility using existing contracts |
| Change how a group of base operations executes across many repositories | Module-supported repository base class | Constructor, metadata, and module base-class configuration |
| Intervene in repository creation or configuration | Supported factory hook | Initialization order, scope of impact, and version contract |
| Identify who made a change for auditing | `AuditorAware` or reactive counterpart | Auditing enabled by the module and matching auditor type |
| Change returned data shape | Module-supported projection | Mapping and query capabilities of the data store |
| Simple queries by sample data | Query by Example when module supports it | Matcher limits, data types, and execution mechanics |
| Log or time an application operation | Service/decorator or AOP configured via public mechanisms | Measurement scope, transactions, and actual call path |

This table is a directional guide, not a claim that every data store supports every row. For example, Commons having pagination abstractions does not turn an arbitrary custom operation into a query with an accurate total element count.

Prefer the extension point closest to the requirement. A new search operation rarely requires replacing the factory for every repository in the application.

## 6. Example: Adding an Operation with a Repository Fragment

Suppose the application needs a `findVisibleByEmail` method. The "visible" rule is enforced by the application's data-access layer per user context. You want services to call a clear contract without knowing whether JPA, MongoDB, or another search engine lies underneath.

The example uses the minimal Java model below. Types live in separate files under package `com.example.customer`. This is contract-illustrating code; during integration, the model must carry identifier and storage mappings appropriate for the chosen module.

```java
package com.example.customer;

import java.util.UUID;

public final class Customer {
    private final UUID id;
    private final String email;

    public Customer(UUID id, String email) {
        this.id = id;
        this.email = email;
    }

    public UUID getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
```

The fragment declaration expresses only the operation to add:

```java
package com.example.customer;

import java.util.Optional;

public interface CustomerLookup {
    Optional<Customer> findVisibleByEmail(String email);
}
```

The gateway is an application-owned contract. It is responsible for querying under current view permissions; the concrete adapter will use the corresponding data store's API.

```java
package com.example.customer;

import java.util.Optional;

public interface CustomerLookupGateway {
    Optional<Customer> findVisibleByEmail(String email);
}
```

The fragment implementation depends on the gateway via constructor:

```java
package com.example.customer;

import java.util.Objects;
import java.util.Optional;

public class CustomerLookupImpl implements CustomerLookup {
    private final CustomerLookupGateway gateway;

    public CustomerLookupImpl(CustomerLookupGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    @Override
    public Optional<Customer> findVisibleByEmail(String email) {
        if (email == null || email.trim().isEmpty()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
        return gateway.findVisibleByEmail(email);
    }
}
```

The repository composes the lookup contract into its public interface:

```java
package com.example.customer;

import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

public interface CustomerRepository
        extends Repository<Customer, UUID>, CustomerLookup {

    Optional<Customer> findById(UUID id);
}
```

In configurations using the `Impl` suffix convention, `CustomerLookupImpl` binds to the `CustomerLookup` fragment interface. Place the class within the appropriate discovery scope or register it via the custom implementation mechanism supported by the module. If you change the suffix or have multiple identically named implementations, configure composition explicitly.

To run in a real application, you also need a bean implementing `CustomerLookupGateway`, module repository configuration, and `Customer` mapping. The example does not imply that merely declaring a gateway lets the framework automatically write queries or enforce authorization.

The extension point used here is repository composition. The gateway is an application design choice, not a built-in Spring Data SPI. This distinction clarifies who owns each contract.

What the example does not guarantee on its own:

- The fragment does not automatically grant permissions or isolate tenants; the adapter must enforce access rules properly.
- Custom methods do not by default carry all transaction settings of module-provided CRUD methods.
- Naming by convention does not replace scan configuration and handling multiple matching beans.
- Switching data stores still requires writing a corresponding adapter and verifying query expressiveness.

## 7. Base Interfaces, Default Methods, and Base Implementation Classes

These three options sit at different levels.

### 7.1. Base Interfaces Add Shared Contracts

If you need a "find or fail" operation across all CRUD repositories, you can express it using already-exposed methods:

```java
package com.example.shared;

import java.util.NoSuchElementException;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface RequiredEntityRepository<T, ID>
        extends CrudRepository<T, ID> {

    default T requireById(ID id) {
        return findById(id).orElseThrow(() ->
                new NoSuchElementException("Entity not found: " + id));
    }
}
```

`@NoRepositoryBean` indicates this is an intermediate interface, not a concrete repository for which a bean should be created directly. Concrete repositories extend this interface with concrete entity and identifier types.

`requireById` uses the `findById` contract; it does not need to inspect the proxy's target. The example intentionally extends `CrudRepository`, thus exposing the entire CRUD contract as well. If an application wants to restrict operations, design a repository interface matching that requirement.

Default methods fit logic expressible through existing methods. They do not automatically change how the data store saves, maps, or optimizes queries.

### 7.2. Base Implementation Classes Change Shared Execution Behavior

If you need to change how a base operation executes across many repositories, adding a default method alone may not solve it. In that case, look into the module's custom repository base class mechanism.

A base class typically must accept entity metadata and a data-store access object. Those parameters and constructors are part of the integration contract you must verify before subclassing.

A class name like `SimpleJpaRepository` does not by itself prove the class is a detail forbidden from extension. In Spring Data JPA, that class plays a role in the base-class customization mechanism described in the module's documentation. Yet that does not make it a universal base class for MongoDB repositories or other modules.

The deciding factor is the published extension purpose, not the class name or whether the class lives in a package containing `support`.

### 7.3. When Should Logic Stay in a Service?

If an operation coordinates multiple repositories, calls external services, or decides a business workflow, a service is usually a clearer boundary. Do not push all data-using logic into a repository base class simply because you can inherit from it.

For example, a workflow to "change email, send notification, and record verification request" involves more responsibilities than a data-access operation. Placing it in a repository factory widens blast radius and obscures execution lifecycle.

## 8. Factories and Proxy Hooks: Supported, Yet Scope Matters

Spring Data Commons provides components for building repositories, including `RepositoryFactorySupport` and `RepositoryFactoryBeanSupport`. Data-store modules build their repository creation machinery atop this foundation.

Their presence does not mean applications should instantiate a generic factory and replace all module configuration steps themselves. Metadata, type conversion, query lookup, and execution components must still be integrated properly.

| Component or mechanism | Role to understand | Extension limits |
| --- | --- | --- |
| `RepositoryFactorySupport` | Supports creating repositories and configuring related components | Only use or override hooks matching the version contract; do not bypass module requirements |
| `RepositoryFactoryBeanSupport` | Integrates repository creation with the bean lifecycle | Must preserve initialization, dependencies, and configuration steps performed by the module |
| `RepositoryProxyPostProcessor` | Contract for customizing proxy configuration during repository creation | Must be attached to the factory via supported extension paths and have its scope tested |
| Internal interceptors visible while debugging | One way the framework implements dispatch | Do not infer replacement rights, stable ordering, or inheritance contracts |

`RepositoryProxyPostProcessor` is an important example: not every proxy-related customization is internal meddling. A public hook may exist for that purpose. The boundary lies in how the hook is used and the assumptions attached to it.

If adding advice via a supported hook, still evaluate:

- Which methods the advice applies to, including query methods and fragments.
- Whether exceptions preserve their semantics or get converted into another type.
- Whether measured duration includes transactions, network access, or result consumption.
- Whether calling back into the repository from advice leads to infinite recursion.
- How the advice interacts with module configuration and other AOP mechanisms.

Do not infer execution order solely from the order of interceptors observed during a debug session. If ordering is a mandatory precondition of a feature, use the ordering mechanism published for that context and verify the actual call path. If no suitable contract exists, redesign the feature boundary.

## 9. Internal Dependencies to Recognize and Avoid

### 9.1. Inspecting Proxy Class Names to Make Business Decisions

The snippet below is an example of a brittle dependency:

```java
String runtimeType = repository.getClass().getName();
if (runtimeType.contains("$Proxy")) {
    // Choose a business branch based on how the proxy was generated.
}
```

Generated class names do not describe a repository's business capabilities. Configuration, runtime environment, or proxy-generation changes can flip that condition while data and repository contracts remain unchanged.

If a specific capability is needed, express it via an interface or an application component with a clear contract. Do not use runtime class names to infer permissions, query types, or transaction support.

### 9.2. Reflecting Into Private Fields or Dispatch Classes

A trick might locate a delegate-holding field and swap it with another object. This approach depends on field names, field types, class structure, and initialization timing. Every one of those factors can change independently of the repository API.

Even if reflection succeeds, swapping the delegate can bypass advice, conversions, or exception handling. Returning the right value in a simple test case does not prove the remaining properties are preserved.

Solutions should flow from intent: to add an operation, consider a fragment; to change shared behavior, consider a base class; to customize proxy creation, look for a supported factory hook.

### 9.3. Casting the Repository Proxy to an Implementation

An injected repository is an object fulfilling the repository contract, with no guarantee it is a direct instance of the fragment class or base class you wrote.

If a service needs to call `CustomerLookup`, have the repository interface extend that contract as in the earlier example. If the service needs a separate independent component, inject that component directly via its interface. Casting a proxy to `CustomerLookupImpl` usually indicates consumer boundaries are being confused with implementation structure.

### 9.4. Calling the Target Directly to Bypass Wrapping Behavior

Grabbing the target and calling it directly can bypass behavior configured on the proxy. If the goal is to change transactions or permissions, configure those mechanisms properly at the appropriate boundary.

A proxy-inspection tool may be used in technical diagnostics. Do not turn that diagnostic action into a regular business call path without a clear contract.

## 10. Shared Contracts Do Not Erase Differences Between Data Stores

Spring Data Commons shares abstractions; data-store modules decide how to realize them. Separate three questions:

1. Does Commons have a type or interface expressing the requirement?
2. Does the current module support that requirement?
3. Do the application's specific configuration and queries satisfy the desired behavior?

Examples:

- `Pageable` expresses a pagination request, yet a custom fragment must actually apply limits, sorting, and appropriate data fetching.
- `Page` expresses both page contents and total element count. Never fabricate the total count from the size of the list just read when no calculation basis exists.
- Projections must be mapped properly by the module; do not rely on projection proxy class names or use reflection to grab an underlying object.
- Query by Example has module-specific expressiveness and execution limits; it is not equivalent to an arbitrary query language.
- Auditing requires module support configuration, entity metadata, and an appropriate auditor source.

`AuditorAware<T>` is the contract for supplying the auditor in an appropriate context. Swapping internal interceptors yourself to populate `createdBy` mixes auditing responsibilities with repository dispatch structure. However, merely declaring `AuditorAware` is also insufficient for auditing to work automatically if the remaining integration steps are not completed.

In particular, do not assume every way of writing data passes through the same repository path. Native queries, bulk operations, or direct client calls can behave differently regarding callbacks and auditing. When requirements must cover those paths, verify the actual contract of each write path.

## 11. Properties to Preserve When Adding an Extension

### Transactions and Exceptions

Fragments or advice do not automatically receive every desired transaction setting. Define transaction boundaries at services, custom methods, or module-supported configurations. Do not infer behavior merely because a method name starts with `save` or sits on a repository interface.

Exceptions are also part of the contract. If advice catches every error and returns `Optional.empty()`, the application may mistake infrastructure failures for missing data. That alteration can cause greater harm than the proxy customization itself.

### Return Types and Execution Semantics

Do not change `Optional`, collections, pagination types, or async types just to fit a custom-written interceptor. Method contracts must be respected end to end from service to adapter.

With reactive repositories, creating a publisher and executing upon subscription happen at two different times. Advice measuring only method call time may be measuring publisher assembly time. A fragment calling blocking APIs does not become non-blocking merely by wrapping the result in a reactive type.

### Authorization and Tenancy

A fragment having a tenant condition does not prove every other CRUD or query method is scoped by tenant. If a policy must apply to all data access, design and verify full coverage.

Do not rely on unpublished interceptor ordering to guarantee "permission checks always happen before the query runs". Security requirements must be expressed through mechanisms with matching contracts.

### Initialization, Dependencies, and Lifecycle

A custom factory or base class can create a dependency cycle if it requires a service that in turn injects the very repository being created. Keep infrastructure component dependencies clear and avoid pulling entire business workflows into repository initialization.

Nor should you assume all nested calls pass through the same interceptor chain. Invocation style, proxy type, and object boundaries affect behavior; verify the exact call path your application uses.

## 12. Verifying Behavior Without Locking Down Implementation

After implementing an extension in a real project, verification should focus on public contracts and integration configuration.

| What to protect | Meaningful verification | Brittle verification |
| --- | --- | --- |
| Fragment composed properly | Boot context with real repository config, call through repository interface | Only `new`-ing the fragment class and concluding composition works |
| Correct results | Check returned data for both matching and empty cases | Checking the query executor class name |
| View permission rules | Use data and contexts with differing permissions | Only verifying an advice was invoked |
| Required transactions | Observe commit or rollback behavior appropriate for the module | Looking for an interceptor with a familiar name |
| Upgrade compatibility | Re-run integration cases through APIs and check contract changes | Asserting `$Proxy` names or interceptor positions |
| Auditing | Inspect audit metadata after supported write paths | Only verifying the auditor bean exists |

Unit tests for `CustomerLookupImpl` can verify rejecting blank emails and delegating calls to the gateway. They do not prove Spring Data discovered the fragment. That must be verified at the integration level with a real repository proxy.

Similarly, an integration test covering one method does not prove all read and write paths enforce tenant policies. Verification scope must match the feature's promised scope.

## 13. Scenario: Replacing a Brittle Customization

A team wants to record customer search latency. The first version grabs the proxy object, finds an internal field holding the query executor, and wraps that object. After an upgrade, the field is renamed and the application fails to start.

You can address it with the following steps:

1. Define the exact measurement needed: service operation duration, repository method duration, or query completion duration.
2. Choose an appropriate public boundary. If application operation latency is needed, a decorator or service may suffice. If repository-level behavior is needed, evaluate AOP or supported proxy hooks for that configuration.
3. Remove all access to private fields and dispatch class names.
4. Specify how success, exceptions, lazy results, or reactive flows (if any) are handled.
5. Verify calls through the interface used by the application and the corresponding data-store environment.
6. Document the measurement scope alongside framework dependencies to watch during upgrades.

You cannot choose the right hook from the keyword "measure query" alone. A call returning a stream or publisher may not have finished reading data when the repository method returns. Measurement design must match the result lifecycle.

## 14. Decision Checklist Before Introducing an Extension

You can use this sequence of questions when evaluating a customization:

1. **What behavior needs to be added?** State inputs, outputs, errors, and applicability scope in concrete business or infrastructure terms.
2. **Can an existing contract solve it?** Check fragments, base interfaces, queries, projections, auditing, or service classes before choosing a factory.
3. **Does the extension point belong to Commons or the data-store module?** Note explicitly where the contract and required execution capability come from.
4. **Does your version's documentation describe this purpose?** Distinguish permission to call an API from permission to override or replace a component.
5. **Does it depend on generated class names, private fields, or implicit ordering?** If so, eliminate that assumption or narrow the feature.
6. **Are registration and lifecycle clear?** Check scanning, required beans, the active factory, and initialization steps.
7. **Are secondary contracts preserved?** Check transactions, exceptions, return types, authorization, and reactive semantics.
8. **Can behavior be proven through public interfaces?** If it can only be proven by inspecting internal structures, the design is too deeply coupled.

Even relying intentionally on a single factory hook creates maintenance work. Centralize that dependency in a small infrastructure component, document why it is used, and avoid letting business services directly import unnecessary implementation types.

## 15. Self-Assessment Exercises

### Scenario A: Importing a `public` Class

A developer finds a dispatch class in dependency sources and wants to subclass it to alter query handling. The IDE reports no access error.

List the missing evidence needed to conclude this is a supported extension point. Consider intended purpose, override contracts, registration method, and fit with the data-store module.

### Scenario B: Adding a Search Operation

The application needs `findVisibleByEmail` with custom view permissions. There are two proposals: a repository fragment versus reflection swapping the query executor's delegate.

Choose the design direction, identify which component owns the query, and list what to verify when calling through the repository proxy. Explain why a fragment does not automatically guarantee every other method shares the same view-permission restriction.

### Scenario C: Reusing a Base Class Across Two Data Stores

A project already has a custom base class for JPA repositories and wants to reuse that exact class for MongoDB because both depend on Commons.

Separate the shareable contract part from the data-store-bound implementation part. Identify factors such as metadata, data-access objects, and transaction behavior that must be re-evaluated.

### Scenario D: Upgrade Changes the Proxy

After an upgrade, the repository's runtime class name changes. Integration cases for data, transactions, and fragments still pass, yet a test comparing the proxy name fails.

Identify which tests protect essential behavior, which test locks down implementation structure, and how to adjust the test to reflect the contract the application actually relies on.
