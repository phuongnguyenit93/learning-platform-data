# When Should You Customize a Factory Instead of Adding a Fragment?

Customizing a repository factory is needed when a requirement affects **how repositories are created and assembled**: choosing the backing implementation, processing metadata, installing proxy interception mechanisms, or changing the query creation strategy. If the requirement is primarily about adding a business operation, a repository fragment is usually the more appropriate extension point.

Between those two options lies an important middle layer: a **custom base repository**. If you only need to replace a shared implementation across multiple repositories and the module already provides configuration for choosing the base class, there is no need to write a custom factory yet.

This lesson belongs to the **Factory and Metadata** chapter of **SPRING_DATA_COMMONS**. The goal is to choose the right extension layer of the Spring Data abstraction while keeping CRUD, query, pagination, and projection capabilities working according to the store module's contract.

After this lesson, you will be able to:

- Distinguish between a fragment, base repository, factory, and factory bean.
- Identify whether a requirement changes business behavior or the repository creation mechanism.
- Explain the role of repository metadata during proxy assembly.
- Customize a factory hook while preserving the store's default configuration.
- Assess the blast radius and verification approach for a repository infrastructure change.

## 1. Viewing a Repository as an Assembled Object

A repository interface does not automatically get an implementation just because it declares `extends Repository`. Spring Data needs to read type information, choose an implementation, and create a proxy.

High-level diagram:

~~~text
Repository interface
        |
        | scan and register bean
        v
Module factory bean
        |
        | initialize/configure
        v
Repository factory
        |
        +--> read metadata
        +--> select backing implementation
        +--> compose fragments
        +--> create query method execution mechanism
        +--> configure proxy and interceptors
        |
        v
Repository proxy injected into the application
~~~

When a caller invokes a method, the proxy can dispatch to:

- The backing implementation, such as CRUD operations.
- An application-provided fragment.
- A query method implementation.
- A default method on the interface, according to the framework's support mechanism.

This is a responsibility diagram, not a fixed internal order across all versions. Assembly details and interceptor ordering must be verified in the module being used.

Therefore, ask first: **does the requirement belong to a method being called, or to the process of deciding how that method gets executed?**

## 2. Four Easily Confused Components

| Component | Primary Responsibility | Example |
|---|---|---|
| Repository fragment | Encapsulate a group of custom operations and their implementation | Generate customer reports |
| Base repository | Shared implementation for a set of repositories | Add JPA-specific operations or replace shared behavior |
| Repository factory | Create and configure repositories from metadata, implementations, and supporting components | Install a proxy hook by repository type |
| Repository factory bean | Bridge to the Spring container to create/configure the factory and provide repositories | Dedicated factory bean for a scan scope |

Examples of common types in a JPA application:

| Scope | Illustrative Type |
|---|---|
| Commons | `RepositoryFactorySupport` |
| Commons | `RepositoryFactoryBeanSupport` |
| JPA | `JpaRepositoryFactory` |
| JPA | `JpaRepositoryFactoryBean` |
| JPA | `SimpleJpaRepository` |

You should not replace a store's factory with a generic Commons factory while bypassing store integration. JPA, MongoDB, and other modules require their own execution and metadata components.

### 2.1. A "Factory" Is Not an Entity Creation Method

A repository factory creates the repository object and its dispatch mechanism. It is not the constructor of `Customer`, not the place where each new entity is created, and not a business-logic service.

Similarly, a factory bean in Spring is a component that provides the repository object to the container. It does not mean any arbitrary bean with a method named `createRepository`.

## 3. When Is a Fragment Enough?

Use a fragment when there is a clear method contract that can be implemented using existing store APIs.

Suitable examples:

- A report using custom joins, aggregates, or projections.
- A search operation requiring Querydsl, JPQL, or a template API.
- A group of operations specific to the customer subsystem.
- Behavior that can be selectively reused via a fragment interface.

Example contract:

~~~java
import java.time.Instant;
import java.util.List;

public interface CustomerReports {

    List<CustomerRevenue> summarizeRevenue(
        Instant fromInclusive,
        Instant toExclusive
    );
}
~~~

Repository composing the fragment:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long>,
                CustomerReports {
}
~~~

The implementation can be `CustomerReportsImpl`, discovered according to the application's fragment conventions and configuration. Inside it, you can use `EntityManager` or an appropriate query API to build the report.

This example assumes `CustomerRevenue` is the report's result type; you do not need to replace the factory just to add it.

### 3.1. A Complex Query Is Not Yet a Reason to Write a Factory

A query with multiple joins, GROUP BY, or a complex aggregation pipeline can still live inside a fragment. Query complexity does not equate to complexity in the repository creation mechanism.

If you can express the requirement as:

~~~text
When method X is called, use store API Y to return result Z.
~~~

then consider a fragment first.

### 3.2. A Fragment Can Intercept an Existing Method

Fragments are not only for new method names. With an appropriate interface structure and signature, the composition mechanism can allow a fragment to provide an implementation for a method already inherited by the repository.

Therefore, do not conclude "if I want to replace `save`, I definitely have to write a factory."

However, you must check dispatch precedence, generic signatures, and the scope of repositories composing that fragment. An override for a group of repositories differs from a backing implementation policy across an entire configuration scope.

### 3.3. A Fragment Does Not Automatically Control All Other Methods

If a fragment implements `summarizeRevenue`, it does not automatically wrap every call to `save`, `findById`, query methods, or other fragments.

Affecting invocations across the proxy requires an appropriate interception mechanism. Do not add a fragment and expect it to receive every repository invocation.

## 4. Base Repository: The Extension Layer to Consider Before a Factory

Suppose a JPA application needs a shared `refresh` operation across multiple repositories.

You can define a base interface:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface RefreshableRepository<T, ID>
        extends JpaRepository<T, ID> {

    void refresh(T entity);
}
~~~

`@NoRepositoryBean` indicates that this is a base interface, not a concrete repository for which a bean should be created directly.

Implementation:

~~~java
import jakarta.persistence.EntityManager;

import org.springframework.data.jpa.repository.support.JpaEntityInformation;
import org.springframework.data.jpa.repository.support.SimpleJpaRepository;
import org.springframework.transaction.annotation.Transactional;

public class RefreshableJpaRepository<T, ID>
        extends SimpleJpaRepository<T, ID>
        implements RefreshableRepository<T, ID> {

    private final EntityManager entityManager;

    public RefreshableJpaRepository(
            JpaEntityInformation<T, ?> entityInformation,
            EntityManager entityManager) {
        super(entityInformation, entityManager);
        this.entityManager = entityManager;
    }

    @Override
    @Transactional
    public void refresh(T entity) {
        entityManager.refresh(entity);
    }
}
~~~

The example chooses the `jakarta.persistence` stack. Projects using a different persistence stack need compatible dependencies and configuration.

JPA configuration:

~~~java
@Configuration
@EnableJpaRepositories(
    basePackages = "com.example.customer",
    repositoryBaseClass = RefreshableJpaRepository.class
)
public class CustomerRepositoryConfiguration {
}
~~~

Concrete repository:

~~~java
public interface CustomerRepository
        extends RefreshableRepository<Customer, Long> {
}
~~~

In this example, the module's default factory is still used. The configuration only changes the base class within the scan scope.

`refresh` has JPA semantics: the object must satisfy the persistence context's management conditions and the call must occur within an appropriate execution scope. It can reload state from the store. Do not treat this as a generic operation applicable unchanged to every data store.

Key design takeaway: if an existing configuration hook can already select the desired implementation, writing an additional factory may be unnecessary.

## 5. Cases That Truly Require Modifying the Factory

A factory is appropriate when the requirement lies in the repository assembly mechanism and simple configuration points are not enough.

### 5.1. Choosing Implementations Based on Per-Repository Metadata

A policy may need to read annotations or repository types to decide the base implementation.

If the entire scan scope only needs the same base class, `repositoryBaseClass` is usually sufficient. If the decision varies per repository and cannot be cleanly separated through configuration, a factory hook may be necessary.

Choosing the class must be paired with compatible target creation, constructors, and composition. Merely returning a different class name without ensuring the rest is compatible will not produce a valid repository.

### 5.2. Adding Components to the Proxy During Creation

An integration library might want to install an interceptor on created repositories while retrieving metadata such as the repository interface and domain type at assembly time.

This is a job for a proxy/factory hook, not a single fragment method.

However, if the requirement is simply standard logging or metrics, the application's existing AOP or observation mechanisms may already be enough. A factory is not a mandatory choice for every cross-cutting behavior.

### 5.3. Changing How Query Methods Are Created and Resolved

An infrastructure extension may need to integrate a custom query mechanism, participate in the query lookup strategy, or participate in repository query creation.

This case involves how a method on an interface is turned into an executable object. It differs from writing a manual query inside a fragment.

This is an area with deep dependencies on SPIs and the store module. If there are only a few special queries, a fragment or declared query usually has a smaller scope.

### 5.4. Integrating Repository Mechanics for a Store or Infrastructure Library

When developing an adapter or repository library, you may need to coordinate metadata, targets, composition, and execution components at the system level.

Consumers of this extension point are typically infrastructure code. Business logic such as "total customer revenue" should still live in a business method or fragment, even when the underlying infrastructure has a custom factory.

## 6. What Metadata Is Used at Creation Time?

Two abstractions need to be distinguished:

| Type | Typical Information |
|---|---|
| `RepositoryMetadata` | Repository interface, domain type, identifier type, and information related to the repository contract |
| `RepositoryInformation` | Adds backing implementation info, method classification, or method mappings for execution |

This metadata helps answer:

~~~text
Which domain type does this repository manage?
What is the ID type?
Which concrete repository interface is this?
Is a method handled by the base implementation or another execution path?
~~~

It is not the data of a single record and not the schema of the entire database.

In JPA, `JpaEntityInformation` is a different abstraction serving entity metadata for the module, such as identifier info and new-entity detection. Do not confuse repository metadata with entity information just because both contain the word "information."

### 6.1. Structural Metadata Is Not Per-Request Context

A factory is typically configured when the repository is initialized. It does not re-run in full for every service call.

Therefore, decisions that depend on the current user, tenant, or parameters should not be permanently captured into a repository at initialization time.

For example, if an interceptor needs a context that changes per call, it must look up that context at invocation time using an appropriate design. Reading a value at startup and holding onto it forever does not create dynamic behavior.

Nor should you share mutable query-condition accumulator objects inside the factory across multiple requests.

### 6.2. Metadata Does Not Guarantee All Execution Paths Are Equivalent

A repository can combine CRUD, derived queries, declared queries, default methods, and fragments.

Replacing the base class does not necessarily replace every query method. Adding an interceptor does not necessarily produce the desired ordering with transaction advice. Intervening in query lookup does not necessarily affect methods implemented by a fragment.

Each hook must be evaluated against the categories of methods it actually affects.

## 7. Example: Configuring the Proxy via the Module-Created Factory

The following example illustrates a library that wants to attach repository interface information to invocation timing measurements.

The goal is to learn how to use a factory hook. In an application that only needs simple timing, evaluate built-in observability mechanisms before choosing this level of customization.

### 7.1. Custom Factory Bean

~~~java
import jakarta.persistence.EntityManager;

import org.aopalliance.intercept.MethodInterceptor;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.data.jpa.repository.support.JpaRepositoryFactoryBean;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.core.support.RepositoryFactorySupport;

public class TimedJpaRepositoryFactoryBean<
        R extends Repository<T, ID>, T, ID>
        extends JpaRepositoryFactoryBean<R, T, ID> {

    private static final Logger log =
        LoggerFactory.getLogger(TimedJpaRepositoryFactoryBean.class);

    public TimedJpaRepositoryFactoryBean(
            Class<? extends R> repositoryInterface) {
        super(repositoryInterface);
    }

    @Override
    protected RepositoryFactorySupport createRepositoryFactory(
            EntityManager entityManager) {

        RepositoryFactorySupport factory =
            super.createRepositoryFactory(entityManager);

        factory.addRepositoryProxyPostProcessor(
            (proxyFactory, repositoryInformation) -> {

                String repositoryName = repositoryInformation
                    .getRepositoryInterface()
                    .getName();

                proxyFactory.addAdvice(
                    (MethodInterceptor) invocation -> {

                        if (invocation.getMethod()
                                .getDeclaringClass() == Object.class) {
                            return invocation.proceed();
                        }

                        long startedAt = System.nanoTime();

                        try {
                            return invocation.proceed();
                        } finally {
                            long elapsedNanos =
                                System.nanoTime() - startedAt;

                            log.debug(
                                "repository={} method={} elapsedNanos={}",
                                repositoryName,
                                invocation.getMethod().getName(),
                                elapsedNanos
                            );
                        }
                    }
                );
            }
        );

        return factory;
    }
}
~~~

Points to note:

- The factory bean still extends `JpaRepositoryFactoryBean`.
- It calls `super.createRepositoryFactory(...)` to preserve how the module creates and configures the factory.
- The hook is added before the repository proxy is created.
- Repository metadata is used to build information attached to the proxy.
- The interceptor calls `invocation.proceed()` and returns the original result.
- The `finally` block records elapsed time whether the call succeeds or throws an exception.

This is a form of **factory customization**, even without writing a subclass of `JpaRepositoryFactory`. Not every requirement requires replacing the entire factory class.

If you rewrite the factory from scratch, the implementer must personally ensure all module configurations that were previously set up. Keeping the factory created by the superclass reduces the machinery you have to recreate in this example.

### 7.2. Registration in Repository Configuration

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
    basePackages = "com.example.customer",
    repositoryFactoryBeanClass = TimedJpaRepositoryFactoryBean.class
)
public class CustomerRepositoryConfiguration {
}
~~~

Modify the existing scan configuration for the desired scope. Do not add multiple configurations scanning the same area just to toggle individual options.

If you also need the custom base class from the previous section, the configuration attributes can be considered together in one repository configuration, provided the implementation and constructors are compatible. The examples in this lesson are illustrative choices, not a requirement to create two configuration beans both scanning `com.example.customer`.

### 7.3. What Does This Measurement Measure?

It measures the duration the call spends passing through the point where the interceptor is installed.

It is not automatically equal to:

- Pure SQL execution time.
- The commit time of the entire service transaction.
- The time for the caller to finish consuming a `Stream`.
- Asynchronous processing time after the method has returned.

Ordering with other advice also needs to be confirmed. This example does not label the measurement as "database time," because it lacks evidence at the store query level.

If a method returns a stream, results may be consumed after the interceptor has exited. Stream closing logic and resource scoping remain the responsibility of the consuming read path.

## 8. When Do You Actually Need to Subclass the Factory?

If a public hook on the existing factory already solves the requirement, creating a new factory class may not be necessary.

Subclassing the factory becomes more necessary when you must change an internal decision exposed via a protected hook, such as how the base class is chosen or how query execution components are created.

When doing so, there are usually three parts:

~~~text
Custom factory bean
    |
    | creates
    v
Extended store factory
    |
    | uses appropriate hooks
    v
Repository assembled according to the new policy
~~~

Do not copy a version's factory implementation and maintain it as application code if you only need to change one hook. Keep the defaults and extend at a point with a clear contract.

Protected methods and constructors are version/module-dependent SPIs. Before applying them, verify the exact signature and responsibility of the hook in the dependency you are using.

If your version provides an official callback or customizer that fully meets the requirement, that is also an option to consider before increasing coupling through subclassing.

## 9. Requirement-Based Decision Table

| Practical Requirement | Extension Point to Consider First | When Is a Factory Needed? |
|---|---|---|
| Add a Customer-specific report | Fragment | When you also need to change assembly or execution mechanics at the infrastructure level |
| Write a multi-join, aggregate query | Fragment with store query API | Query complexity alone is not enough |
| Add a shared method for multiple repositories | Reusable fragment or base repository | When implementation selection/instantiation cannot be expressed via built-in configuration |
| Change shared CRUD behavior within a scope | Base repository or appropriate module mechanism | When dynamic decisions based on structural metadata are needed |
| Record invocations on repositories | AOP, observation, or proxy hook | When integration needs configuration at repository creation time using corresponding metadata |
| Choose different targets by repository type | Scan/base class configuration if separable | When the policy genuinely needs a factory hook |
| Create a custom query method mechanism | Module SPI | When you must participate in query creation/resolution |
| Add auditing for entities | Module auditing mechanism | Standard auditing does not require replacing the repository factory |
| Change sorting or pagination of a query | Repository contract, fragment, or query API | When there are additional infrastructure requirements beyond those APIs |

A useful self-check:

> If you strip away the specific business requirement, is this customization still a policy about how repositories are created?

If the answer is no, it probably belongs in a fragment, service, or another domain/store mechanism.

If the answer is yes, continue checking whether existing configuration or hooks suffice before writing a subclass.

## 10. How Does the Blast Radius Differ?

### 10.1. Fragments Have Repository-Composition Scope

A repository that does not inherit a fragment does not automatically acquire that fragment's contract.

A fragment can be reused across multiple repositories, but composition must be deliberate. With generic fragments, ensure the implementation receives appropriate metadata or store components according to the mechanism supported by your version.

Do not infer generic types with a few naive reflection calls and assume it works across all interface inheritance chains. Spring Data already provides metadata abstractions for infrastructure purposes.

### 10.2. Base Classes Have Configuration Scope

`repositoryBaseClass` can affect all repositories within that configuration scope, which is broader than a fragment composed into a single interface.

Setting a base class does not automatically add methods to every interface at compile time. For callers to invoke `refresh`, a concrete repository must still extend an interface declaring the method, such as `RefreshableRepository` in the example.

The implementation and public contract must match.

### 10.3. Factory Customization Affects the Creation of an Entire Group of Proxies

A bug in the factory can prevent many repositories from initializing or alter how multiple method groups execute.

Therefore, scan scope and factory bean configuration are part of the design, not minor details.

In applications with multiple modules or multiple persistence units, you must determine which repositories use which factory and which store components get injected. A JPA factory configuration does not automatically apply to MongoDB repositories.

### 10.4. Do Not Put Specific Business Logic Into Proxy Initialization

Suppose only Customer needs revenue calculation; the factory should not know details of `CustomerRevenue`, report ranges, and order statuses.

Placing them in a fragment keeps the contract close to the business domain and easy to test independently. The factory should only know infrastructure policies genuinely needed for repository assembly.

## 11. Common Design Mistakes

### 11.1. Writing a Factory Just to Add One Method

An operation like `summarizeRevenue` does not require changing how every repository is created. Putting it in the factory couples infrastructure to business details and makes the scope of change larger than the added contract.

### 11.2. Writing a Factory Just to Replace a Fixed Base Class

If module configuration already provides `repositoryBaseClass`, use that extension point when appropriate.

A new factory that merely returns the same fixed base class may just be duplicating an existing configuration mechanism.

### 11.3. Replacing a Store Factory With Incomplete Assembly Code

A module's factory coordinates many parts such as metadata, query strategies, composition, and integration configurations.

An implementation that creates a target manually and builds a bare-bones proxy may run a few methods while breaking other repository capabilities.

Prefer preserving the store's implementation and extending a hook with clear responsibilities.

### 11.4. Selecting Methods Too Simplistically by Name

An interceptor or dispatch mechanism should not simply check:

~~~text
methodName == "save"
~~~

and assume it has accurately identified all signatures, generic types, overloads, or call paths.

Framework metadata and method mappings exist to handle these differences. If writing custom infrastructure mechanics, you must verify where a method is actually mapped.

### 11.5. Assuming a Custom Base Class Covers Every Query

Methods derived from names or declared queries have their own execution paths. They do not automatically pass through a method you just overrode in the base class.

Similarly, a fragment can affect dispatch precedence. Observe each category of methods when assessing the scope of a change.

### 11.6. Creating a New Repository on Every Service Call

Manually instantiating factories and repositories in the service layer can bypass container configurations the application relies on.

In a typical Spring Data application, register repositories using the module's configuration mechanism and inject the created repository. Manual creation belongs to specialized infrastructure contexts and requires a complete contract for supporting components.

### 11.7. Measuring Time and Drawing Conclusions About Queries

A proxy interceptor measures the invocation. If a query returns a lazy object or stream, actual work may continue after that point.

To measure SQL, cursors, or transaction time, observe the corresponding layer directly. A factory hook does not automatically supply that evidence.

## 12. Verifying Changes at the Factory Layer

A factory change needs to test more execution paths than a single fragment method.

Example integration test scenarios:

| Group | What to Verify |
|---|---|
| Initialization | Repositories are created with the expected factory bean and store components |
| CRUD | Inherited operations still route to the right implementation |
| Derived query | Name-derived methods still resolve properly |
| Declared query | Query creation and execution mechanisms still work |
| Fragment | Custom methods are still discovered and dispatched properly |
| Default method | Supported call paths still operate per contract |
| Generic base interface | Domain type and ID type are resolved accurately |
| Transaction | Boundaries, exceptions, and advice are not unintentionally altered |
| Special return types | Projections, pages, or streams preserve their respective contracts |
| Configuration scope | Repositories outside the target scope retain their own configuration |

Not every application needs all of the groups above. Choose the groups that the actual configuration uses.

For the timing interceptor example, also verify:

- Return values are not modified.
- Original exceptions are still propagated.
- Interceptors are not registered multiple times.
- Metadata attaches the correct repository interface.
- Logs do not mislead you about the scope of time being measured.
- Streams still have resource-closing mechanics on the consuming path.

### 12.1. Successful Initialization Does Not Prove Enough

Some errors occur when the repository is created; others only surface when calling specific methods, depending on bootstrap mode and query creation.

Therefore, checking that "the Spring context started" is not enough to conclude all dispatch paths are correct. You must invoke the types of methods the change could affect.

### 12.2. Keep Tests Contract-Based Rather Than Coupled to Internal Structure

Verify observable results, exceptions, dispatch, and transactions.

If tests rely only on proxy class names or an internal ordering that is not part of the contract, they may break across version upgrades without reflecting an actual functional bug.

When a hook requires a specific ordering relative to other advice, document that explicitly as an integration requirement and verify it through corresponding behavior.

## 13. Layer-Appropriate Troubleshooting

| Symptom | Where to Check First |
|---|---|
| Cannot call new method at compile time | Does the public interface declare/inherit the method? |
| Fragment is not used | Composed interface, implementation name, and package discovery |
| New base class has no effect | Configuration scope and `repositoryBaseClass` attribute |
| Cannot instantiate base implementation | Are the constructors required by the store factory compatible? |
| Custom factory bean fails to initialize | Constructor accepting repository interface and registration configuration |
| A repository is registered multiple times | Overlapping scan scopes |
| CRUD works but query methods fail | Query lookup, metadata, and preserved module configuration |
| Wrong domain/ID metadata | Generic interfaces, resolvers, and how custom code reads metadata |
| Advice does not cover as expected | Hook location, interceptor ordering, and dispatch paths |
| Another store is unintentionally affected | Module configuration separation and scan scopes |

Starting at the right layer avoids editing business queries when the actual error lies in the repository creation mechanism.

## 14. Practice Exercise: Choosing the Extension Point

For each requirement, pick the smallest option that fully satisfies it and explain the blast radius:

1. Add a revenue report solely for Customer.
2. Add `refresh` to a group of JPA repositories.
3. Attach repository interface info to an interceptor installed during proxy creation.
4. Use two base implementations depending on an annotation on each repository.
5. Add a derived query to find by email.
6. Replace the query method creation mechanism to integrate a custom query language.
7. Enable auditing using the module's standard capability.
8. Read the current tenant for every data call.

Analysis hints:

- Requirement 1 typically belongs to a fragment.
- Requirement 2 can use a base repository or a reusable fragment depending on the design.
- Requirement 3 can use a proxy hook if it is an integration contract; standard logging may have simpler configuration options.
- Requirement 4 requires checking whether configurations can be split, before considering a metadata-driven factory.
- Requirement 5 belongs to the query method contract.
- Requirement 6 may genuinely require an SPI/factory.
- Requirement 7 should start with the store's auditing mechanism.
- Requirement 8 is runtime context; do not capture a value at startup and use it as the context for every request.

Create a decision table for an application scenario:

| Question | Answer |
|---|---|
| What contract needs to be added or changed? | State the specific behavior |
| Which repositories are affected? | One, a group, or the entire configuration scope |
| Is a fragment expressive enough? | Yes/No and why |
| Is a base class or built-in configuration enough? | Yes/No and why |
| Which metadata/hook is actually needed? | State the exact responsibility |
| Which execution paths must be verified? | CRUD, queries, fragments, transactions... |
| Which module/version dependencies exist? | Record actual configuration |

Choosing the right extension point keeps logic where responsibility is clear: fragments for specific operations, base repositories for shared implementations, and factories for repository creation mechanics. Only escalate customization level when the requirement truly exceeds the capabilities of the current layer.
