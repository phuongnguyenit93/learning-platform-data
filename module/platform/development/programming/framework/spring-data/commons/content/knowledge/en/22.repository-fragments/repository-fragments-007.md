# Dependency Injection and Fragment Bean Lifecycle

Repository fragments let you add a group of behaviors to a repository via a separate interface and implementation class. When that behavior needs custom queries, time lookup, configuration reading, or calls to another service, key questions arise: who creates the fragment, when are dependencies injected, and how is that instance shared?

In Spring Data Commons, a repository is assembled from composable parts. A fragment implementation class participates in this assembly as an object managed by the Spring infrastructure. Therefore, understanding dependency injection and bean lifecycle helps you write fragments that remain extensible and free of bugs caused by manual instantiation, shared mutable state, or running work at the wrong time.

## 1. Distinguishing the repository proxy, fragment, and dependencies

Consider the following design:

```java
public interface RecentCustomers {
    List<CustomerSummary> findRecentByRegion(String region, int limit);
}

public interface CustomerRepository
        extends CrudRepository<Customer, Long>, RecentCustomers {
}
```

There are three distinct objects or groups of objects to identify:

| Component | Role | Who manages it |
| --- | --- | --- |
| Repository proxy | Entry point typically called by services; combines CRUD, query methods, and fragments | Spring Data repository infrastructure |
| Fragment implementation | Executes the methods in `RecentCustomers` | Spring, via bean discovery or registration |
| Fragment dependencies | Provide time, configuration, persistence context, or other collaborators | Spring container and corresponding integrations |

When a service calls `customerRepository.findRecentByRegion(...)`, the repository infrastructure routes the call to the corresponding fragment. The service does not need to know the concrete implementation class.

```mermaid
flowchart LR
    S[CustomerService] --> R[CustomerRepository proxy]
    R --> B[Store CRUD implementation]
    R --> F[RecentCustomersImpl]
    F --> C[Clock]
    F --> P[CustomerLookupPolicy]
    F --> E[EntityManager provided by JPA]
```

In the diagram, CRUD and the fragment sit together behind the repository proxy, but that does not make them the same instance. One repository can compose multiple fragments; each fragment can have its own dependencies and lifecycle.

## 2. Conditions for dependency injection to work

Spring performs injection and bean management steps only on objects actually managed by the container.

Under the standard fragment mechanism:

1. The repository extends the fragment interface.
2. Spring Data locates the implementation according to implementation discovery configuration.
3. If needed, the infrastructure registers the implementation so the container creates a bean.
4. The container injects dependencies and executes bean initialization callbacks.
5. The repository uses that implementation in its composition.

The default postfix for implementations is `Impl`. Therefore, for the `RecentCustomers` interface, the typical class name is `RecentCustomersImpl`. Place the implementation within the package scope scanned by repository implementation discovery—usually the package containing the repository or a subpackage.

```text
com.example.customer
├── CustomerRepository.java
├── RecentCustomers.java
└── RecentCustomersImpl.java
```

If the project changes `repositoryImplementationPostfix`, the implementation name must match that configuration. Do not guess based on the repository name or rely on a standalone annotation.

For an implementation discovered by Spring Data via convention, adding `@Component` is not mandatory just to make constructor injection work. The container can still manage the bean registered by Spring Data.

By contrast, the following instantiation creates only a plain Java object:

```java
RecentCustomers fragment = new RecentCustomersImpl(policy, clock);
```

This line does not automatically execute `@PersistenceContext`, `@PostConstruct`, transaction advice, or other `BeanPostProcessor`s. An instance having the right type or class name does not mean it is Spring-managed.

## 3. Example: fragment finding recently updated customers

The example below uses a JPA repository to illustrate dependency injection. The fragment abstractions belong to Spring Data Commons; `EntityManager`, JPQL, and `@PersistenceContext` belong to the JPA integration.

Assume the application has configured a datasource, JPA, and scanning for repositories, entities, and configuration in the `com.example.customer` package. Each `public` type is placed in a Java file of the same name. The example uses the `jakarta.persistence` and `jakarta.annotation` namespaces and a Java version supporting `record`.

### 3.1. Entity and result type

```java
package com.example.customer;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.time.Instant;

@Entity
public class Customer {

    @Id
    private Long id;

    private String name;
    private String region;
    private Instant updatedAt;

    protected Customer() {
    }

    public Customer(
            Long id,
            String name,
            String region,
            Instant updatedAt) {
        this.id = id;
        this.name = name;
        this.region = region;
        this.updatedAt = updatedAt;
    }
}
```

```java
package com.example.customer;

import java.time.Instant;

public record CustomerSummary(
        Long id,
        String name,
        Instant updatedAt) {
}
```

The JPQL in the example relies on entity field access. The result type is a DTO constructed explicitly via a constructor expression; the fragment method decides how data is mapped.

### 3.2. Fragment interface and repository

```java
package com.example.customer;

import java.util.List;

public interface RecentCustomers {

    List<CustomerSummary> findRecentByRegion(String region, int limit);
}
```

```java
package com.example.customer;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>, RecentCustomers {
}
```

`CrudRepository` is a shared abstraction. CRUD execution here is handled by the Spring Data JPA module. The method in `RecentCustomers` is executed by the fragment implementation rather than being derived solely from the method name.

### 3.3. Dependencies representing policy and time

```java
package com.example.customer;

import java.time.Duration;

public record CustomerLookupPolicy(
        int maxResults,
        Duration recentWindow) {

    public CustomerLookupPolicy {
        if (maxResults < 1) {
            throw new IllegalArgumentException("maxResults must be positive");
        }
        if (recentWindow == null
                || recentWindow.isZero()
                || recentWindow.isNegative()) {
            throw new IllegalArgumentException("recentWindow must be positive");
        }
    }
}
```

```java
package com.example.customer;

import java.time.Clock;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CustomerFragmentConfiguration {

    @Bean
    CustomerLookupPolicy customerLookupPolicy() {
        return new CustomerLookupPolicy(100, Duration.ofDays(30));
    }

    @Bean("repositoryClock")
    Clock repositoryClock() {
        return Clock.systemUTC();
    }
}
```

Extracting `Clock` into a dependency makes the time source explicit. The "recent" window is computed on each call, so it does not stay frozen at application startup time.

`CustomerLookupPolicy` is immutable configuration. The fragment can share this bean without needing per-request mutations.

### 3.4. Implementation receiving dependencies

```java
package com.example.customer;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.transaction.annotation.Transactional;

public class RecentCustomersImpl implements RecentCustomers {

    private final CustomerLookupPolicy policy;
    private final Clock clock;

    @PersistenceContext
    private EntityManager entityManager;

    public RecentCustomersImpl(
            CustomerLookupPolicy policy,
            @Qualifier("repositoryClock") Clock clock) {
        this.policy = policy;
        this.clock = clock;
    }

    @Override
    @Transactional(readOnly = true)
    public List<CustomerSummary> findRecentByRegion(
            String region,
            int limit) {

        if (region == null || region.isBlank()) {
            throw new IllegalArgumentException("region must not be blank");
        }
        if (limit < 1 || limit > policy.maxResults()) {
            throw new IllegalArgumentException(
                    "limit must be between 1 and " + policy.maxResults());
        }

        Instant cutoff = clock.instant().minus(policy.recentWindow());

        return entityManager.createQuery("""
                select new com.example.customer.CustomerSummary(
                    c.id, c.name, c.updatedAt)
                from Customer c
                where c.region = :region
                  and c.updatedAt >= :cutoff
                order by c.updatedAt desc, c.id asc
                """, CustomerSummary.class)
                .setParameter("region", region.trim())
                .setParameter("cutoff", cutoff)
                .setMaxResults(limit)
                .getResultList();
    }
}
```

Two injection mechanisms operate on the same bean:

- The constructor receives ordinary dependencies `CustomerLookupPolicy` and `Clock`.
- Persistence infrastructure processes `@PersistenceContext` to supply `EntityManager`.

In a class with a single constructor, Spring can use that constructor without `@Autowired`. `@Qualifier` designates the desired clock bean when the application has multiple `Clock` beans.

Do not access `entityManager` inside the constructor: that field is populated after the object has been constructed. Running the constructor does not mean all injection has finished.

Ordering by `updatedAt` and then `id` provides a clear tie-breaker when multiple customers share the same update timestamp. Limiting results in the example is a fragment rule; it does not turn the method into a full pagination API.

## 4. Choosing the right injection style

### Constructor injection for required dependencies

The constructor expresses the prerequisites needed to build a usable fragment:

```java
public RecentCustomersImpl(
        CustomerLookupPolicy policy,
        @Qualifier("repositoryClock") Clock clock) {
    this.policy = policy;
    this.clock = clock;
}
```

This offers practical benefits:

- Dependencies are declared in one central place.
- Fields can be `final`.
- Missing dependencies or unresolvable duplicate beans usually surface when Spring creates the bean.
- Pure logic using these dependencies is easy to invoke with substitute objects in tests.

The constructor should assign dependencies and perform simple local checks. It should not run queries, call repositories, or perform a data sync batch.

### Setter injection for intentional extension points

Setters fit when a dependency can genuinely be swapped or has a clear default. A mandatory business dependency should not be turned into an "optional" one merely by ignoring injection failures.

If a collaborator is optional by design, express that with `Optional<T>` or `ObjectProvider<T>` at the injection point, along with explicit behavior when the bean is absent.

`ObjectProvider<T>` can also serve to fetch an object at the time of use, though it should not be used to mask a circular dependency graph.

### Store integration injection

`@PersistenceContext` in the example carries JPA semantics, including selecting a persistence unit when multiple persistence units exist. Do not mechanically replace this annotation with `@Qualifier`: the two mechanisms solve different problems.

Other stores use different collaborators, such as that module's template or operations interface. How beans, transaction managers, and connection resources are resolved depends on the store integration.

## 5. Implementation discovery and manual bean registration

The simplest approach is letting Spring Data discover `RecentCustomersImpl` and inject dependencies already present in the context.

When you need to construct the implementation yourself via a factory method, you can register a bean under the name expected by fragment discovery:

```java
@Bean("recentCustomersImpl")
RecentCustomersImpl recentCustomersImpl(
        CustomerLookupPolicy policy,
        @Qualifier("repositoryClock") Clock clock) {
    return new RecentCustomersImpl(policy, clock);
}
```

This is an alternative when you need control over instance creation. The factory method above belongs to a scanned `@Configuration` class; the policy and clock beans must still exist.

Under the default convention in the example, the bean name is `recentCustomersImpl`. When Spring Data identifies the implementation and sees a matching bean already declared, it can use that bean instead of creating a default bean definition itself.

Even though the factory method calls `new`, the object returned from `@Bean` still passes through Spring's bean lifecycle. Therefore, `@PersistenceContext` and post-processing steps still get applied. This differs from an object created with `new` and held in a local variable outside the container.

When customizing bean names, implementation postfixes, or having multiple implementations with the same simple name in different packages, keep discovery configuration and bean names consistent. Do not simultaneously declare multiple bean creation paths for the same implementation without a clear reason.

`@Primary` and `@Qualifier` primarily resolve dependency selection among beans of the same type. They do not replace the requirement to match the right fragment interface with the implementation used by the repository.

## 6. Lifecycle of a fragment bean

A useful high-level model is:

```text
Discover implementation or locate declared bean
    ↓
Resolve constructor dependencies
    ↓
Invoke constructor
    ↓
Inject properties/fields and process container-aware callbacks
    ↓
Pre-initialization post-processing, including @PostConstruct
    ↓
Other initialization callbacks if present
    ↓
Post-initialization post-processing, potentially returning an AOP proxy
    ↓
Place the managed implementation into repository composition
    ↓
Serve multiple calls
    ↓
Destruction callbacks on context shutdown, if scope supports them
```

This is a general bean sequence, not a guarantee that every bean across the entire application initializes in a fixed global order. Lazy beans, dependencies, and repository bootstrap mechanisms can affect instantiation timing.

### `@PostConstruct`: local initialization after injection

This callback fits validating configuration or preparing small data structures that do not require going through repositories or transaction proxies.

```java
import jakarta.annotation.PostConstruct;

@PostConstruct
void initialize() {
    // Validate relationships among configuration values,
    // or prepare immutable internal data.
}
```

Do not treat `@PostConstruct` as proof that the entire application is ready to serve traffic. Another fragment, repository, or external infrastructure component may not yet be in the desired state.

Putting `@Transactional` on this callback itself does not guarantee the callback runs through a transaction proxy like an external business call. Startup work requiring a transaction should be placed in a separate component and invoked through a managed bean at an appropriate point in the application lifecycle.

Do not capture dynamic query timestamps and store them permanently in the callback:

```java
// Design causing incorrect "last 30 days" semantics:
// cutoff = clock.instant().minus(policy.recentWindow());
// store cutoff in a field and reuse it across all queries.
```

Compute `cutoff` inside the business method as in the main example.

### `@PreDestroy`: only release resources owned by the fragment

Destruction callbacks are useful if the fragment itself created and owns a closeable resource. For normally managed singletons, callbacks run when the container shuts down cleanly.

Do not close a shared `EntityManager`, datasource, template, or client supplied by the container merely because the fragment is being destroyed. The component owning the resource is responsible for closing it.

Destruction callbacks are also not a business safety mechanism on abrupt process termination. Do not rely on them to perform last-chance critical data saves.

## 7. Default scope and shared state

Ordinary fragment beans have `singleton` scope: one instance per bean definition within a Spring container. This does not mean one instance across the entire JVM, or a fresh instance per request, per query, or per repository call.

Consequently, concurrent calls can enter the same fragment simultaneously.

| Safe to hold in fields | Keep in local variables or parameters |
| --- | --- |
| Immutable dependencies, immutable policies, thread-safe `Clock` | Region being queried, tenant of the current call |
| Framework-designed shared templates or proxies | Result list being constructed |
| Immutable structures prepared during initialization | Query object holding parameters of a single call |
| Caches with explicit concurrency design and partitioning rules | Counters, buffers, or mutable entities lacking proper synchronization |

Buggy example:

```java
// Do not use these fields to hold data for the current call.
private String currentRegion;
private List<CustomerSummary> currentResults;
```

Two requests can overwrite each other's `currentRegion`. For values like tenant or access rights, this bug can also leak one user's data into another user's context.

In the main example, `region`, `cutoff`, and the query are all method-local data. The fragment accumulates no business state across calls.

### Why can `EntityManager` be injected into a singleton?

A real `EntityManager` is not an object to share arbitrarily across threads. In standard Spring JPA configuration, `@PersistenceContext` with a transaction-scoped persistence context supplies a managed reference—typically a shared proxy—that routes to the persistence context bound to the current call.

Do not infer from this that every `EntityManager` is safe for sharing. An instance manually created from `EntityManagerFactory`, an extended persistence context, or a resource with a different lifecycle must be evaluated under its own management rules.

Nor should you carry a query or persistence context across to another thread. Mechanisms binding resources and transactions to execution threads must be integrated properly.

### Does switching to `prototype` create a new fragment per call?

Not automatically. When a prototype dependency is resolved and held by a long-lived component, lookup typically happens only at injection time or when that component is created.

Repository composition can continue holding onto the fragment object it received. Therefore, adding `@Scope("prototype")` is not the default answer to "each call needs its own state."

Spring also does not fully manage destruction callbacks for prototypes once handed over to consumers. The simplest approach for a fragment is keeping it stateless and using local variables for per-call data.

If you genuinely need a shorter scope, you must explicitly design the lookup mechanism or scoped proxy, where it is used, and resource release responsibility. Do not assume an HTTP request scope always exists in batch jobs or message consumers.

## 8. Transactions and AOP when calling fragments

Receiving dependency injection does not mean every method automatically has a transaction.

In the main example, `@Transactional(readOnly = true)` expresses the transaction requirement of the query method. Transaction infrastructure and an appropriate transaction manager must still be configured. The `readOnly` attribute primarily expresses intent and can enable optimizations; it is not a security barrier preventing every write across all datastores.

Default transactions on a CRUD implementation do not automatically become a blanket rule for every custom method in every fragment.

An application may choose to place transaction boundaries on a service:

```java
package com.example.customer;

import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerReportService {

    private final CustomerRepository customers;

    public CustomerReportService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional(readOnly = true)
    public List<CustomerSummary> reportFor(String region) {
        return customers.findRecentByRegion(region, 20);
    }
}
```

This boundary is useful when one use case calls multiple repositories. With default `REQUIRED` propagation, inner calls typically join the existing transaction; the annotation on the fragment does not create an independent transaction on its own.

Three points to remember about calls:

1. Calling through the injected repository is the normal path allowing repository infrastructure and corresponding advice to participate.
2. Calling a manually constructed implementation outside Spring lacks managed-bean guarantees.
3. In standard proxy-based AOP, `this.otherMethod()` inside the same object does not exit and re-enter the proxy, so it does not trigger separate advice on the method called that way.

Therefore, if a step genuinely needs an independent transaction, design the boundary through an appropriate collaborating bean. Moving annotations around while keeping internal self-calls will not solve the problem.

## 9. Avoiding circular dependencies between the repository and its own fragment

A common cycle is:

```text
CustomerRepository
    → RecentCustomersImpl
        → CustomerRepository
```

It occurs when the implementation expects the very repository that needs that fragment in order to finish construction:

```java
// Prone to creating a cycle during repository initialization:
// RecentCustomersImpl(CustomerRepository customers, ...) { ... }
```

Design should be separated by responsibility:

- The fragment uses store operations or templates to perform custom persistence work.
- The service coordinates multiple behaviors and calls the repository after beans have been created.
- Shared calculation logic or policies reside in an independent collaborator.
- If another repository is needed, inspect the dependency graph to ensure it does not loop back to the current fragment.

`@Lazy` or deferred lookup can alter when a dependency is resolved, but it does not eliminate logical cycles on its own. If a fragment method calls back into the exact method the repository routes to that fragment, the program can still recurse infinitely.

Do not call repositories from constructors or initialization callbacks to "test the connection" or "warm up" the fragment. Those calls easily pull the entire bean graph into initialization before it is complete.

## 10. Applying the right capabilities for each store

Spring Data Commons provides the repository model and composition; it does not unify the data access APIs or execution models of all stores.

| Context | Typical suitable dependencies | What to consider |
| --- | --- | --- |
| Imperative JPA | `EntityManager`, managed JPA collaborators | Persistence context, transaction manager, lazy loading |
| Imperative MongoDB | `MongoOperations` or corresponding template | Mapping, database configuration, and system transaction support |
| JDBC | Operations, templates, or corresponding aggregate operations | SQL, aggregate mapping, and datasource transactions |
| Reactive store | Module's corresponding reactive operations | Publishers, subscriber context, and reactive transactions |

Do not copy `@PersistenceContext` into a MongoDB or JDBC fragment. Likewise, do not assume JPQL constructor expressions apply to another store.

In a reactive fragment, avoid introducing blocking operations into a reactive chain or calling `.block()` just to reuse an imperative snippet. Reactive transaction contexts are tied to reactive execution models, so you cannot rely on the thread assumptions of the JPA example.

A reactive singleton bean can also serve multiple subscriptions. Do not store the tenant, current user, or per-subscription data in mutable fields. If a dependency or value must be resolved per subscription, design resolution at execution time in a way compatible with reactive contexts.

## 11. Diagnosing errors by stage

| Symptom | What to inspect | How to address |
| --- | --- | --- |
| Spring tries to derive a query for a fragment method or reports missing property | Interface is not paired with implementation; wrong name, postfix, or discovery scope | Check repository extends fragment interface and discovery configuration |
| No matching bean available for constructor injection | Dependency not registered or configuration outside scan scope | Check bean definitions, profiles, and dependency scan scope |
| Multiple beans of the same type exist | Dependency lacks an explicit selection criterion | Use `@Qualifier`, or `@Primary` if it is a sensible application-wide default |
| `EntityManager` is `null` on the invoked instance | Manually instantiated object, incomplete injection, or unconfigured JPA infrastructure | Identify the exact instance used by the repository and bean creation path |
| Circular dependency error at startup | Fragment accepts the repository containing itself or a dependency leading back | Move orchestration to a service, reduce backward dependencies |
| Transaction annotation does not take effect as expected | Direct call outside container, self-invocation, or wrong transaction manager | Check proxy call path and transaction configuration |
| Random wrong results under increased load | Mutable fields holding per-request data | Move data to local variables or explicitly designed concurrent structures |
| The "recent" time window does not advance | Cutoff timestamp computed once at startup | Inject `Clock` and compute the cutoff on each execution |

These symptoms are not absolute conclusions. For example, a method-name parsing error can stem from multiple different configurations. Identify which stage failed: fragment discovery, bean creation, repository composition, or business execution.

You can verify wiring with a small repository integration test during development: retrieve the repository from the Spring context, call the fragment method, and observe the configured dependencies. Merely instantiating the implementation with `new` in a unit test cannot verify fragment discovery, JPA injection, or transaction advice.

## 12. Reinforcement exercises

Building on the example, make the following changes in a configured JPA application:

1. Add a second `Clock` and observe the role of `@Qualifier("repositoryClock")`. Confirm the fragment still uses the intended time source.
2. Provide a `Clock.fixed(...)` in test configuration to sharpen the 30-day window boundary. Create records before and after the cutoff, then query via the repository.
3. Run two calls with two different regions. Verify the implementation stores only dependencies in fields, never the current region or results.
4. Put the reporting use case into a transactional service and identify which transaction manager governs JPA.
5. Sketch the dependency graph before adding a repository to a fragment's constructor. If the path loops back to the original repository, extract a collaborator before proceeding.

The goal is to be able to explain: how the container creates the fragment, which dependencies are injected via constructor, which dependencies come from persistence integration, when the bean finishes initialization, and which data lives only for a single call.

A well-designed fragment accepts explicit collaborators, keeps shared state minimal, and performs persistence using the capabilities of the store in use. That way, repositories can extend behavior while services continue working through Spring Data's stable abstraction.