# RepositoryFactoryBeanSupport and Spring FactoryBean Integration

## 1. The Problem: How Does an Interface Become a Usable Bean?

In the **Factory and Metadata** chapter of the **SPRING_DATA_COMMONS** module, the key point to understand is how Spring Data connects a repository definition to the Spring bean lifecycle. Applications typically only declare an interface, then inject that interface into a service. For calls such as `findById(...)` or `findByEmail(...)` to work, the infrastructure must determine the domain type, select the backing implementation, compose fragments, and create a proxy.

Consider the following declaration:

~~~java
package example.customer;

import java.util.Optional;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, Long> {
    Optional<Customer> findByEmail(String email);
}
~~~

Assume `Customer` is a domain type validly mapped for the data store in use. The interface above has no constructor for Spring to invoke and contains no Java implementation for `findByEmail`. A regular bean created by instantiating a class will not solve this problem.

`RepositoryFactoryBeanSupport` is the base class that enables repository infrastructure to participate in Spring's `FactoryBean` mechanism. It receives configuration, creates an appropriate `RepositoryFactorySupport`, and provides the repository proxy under the repository's bean name.

After this lesson, you should be able to do four things:

- Distinguish between the Spring container, factory bean, repository factory, and repository proxy.
- Explain the initialization process, type resolution capability, and impact of lazy initialization.
- Choose the right extension point when needing to change how repositories are created.
- Read metadata to diagnose configuration while respecting the limitations of each datastore.

The general mechanism belongs to Spring Data Commons. Concrete integration examples use Spring Data JPA to show how a store implements this bridge. Snippets using `EntityManager` require the JPA module; adding `spring-data-commons` alone is not enough to run them. API names in the examples are referenced against Spring Data 3.4; when using another line, verify the corresponding signatures.

## 2. Four Objects to Distinguish

| Component | Responsibility | Example |
|---|---|---|
| `BeanFactory` or `ApplicationContext` | Manages bean definitions, dependencies, and lifecycle | Application container |
| `RepositoryFactoryBeanSupport` and subclasses | Adapts repository creation to Spring's bean contract | `JpaRepositoryFactoryBean` |
| `RepositoryFactorySupport` and subclasses | Processes metadata, implementations, fragments, and builds proxies | `JpaRepositoryFactory` |
| Repository proxy | The object that services invoke through the repository interface | An object implementing `CustomerRepository` |

The names `FactoryBean` and `BeanFactory` are easy to confuse:

- `BeanFactory` is the container that retrieves and manages multiple beans.
- `FactoryBean<T>` is the contract for an infrastructure bean providing a product of type `T`.
- A `@Bean` method is a way to register a bean. It does not automatically turn its return type into a `FactoryBean`.

If a `@Bean` method returns an object implementing `FactoryBean`, the container still applies `FactoryBean`'s special semantics to that bean.

Responsibility diagram:

~~~mermaid
flowchart TD
    A["ApplicationContext"] --> B["Factory bean for CustomerRepository"]
    B --> C["Repository factory for the datastore"]
    C --> D["Metadata + backing implementation + fragments"]
    D --> E["Repository proxy: CustomerRepository"]
    A -->|"injects product"| F["CustomerService"]
    F -->|"invokes method"| E
~~~

In the diagram, the factory bean is not the object that the business layer calls to perform CRUD. The business layer works with its product.

## 3. FactoryBean Contract: Product, Type, and Singleton

`FactoryBean<T>` has three core methods:

| Method | Meaning |
|---|---|
| `getObject()` | Returns the product provided by the factory |
| `getObjectType()` | Reports the product type so the container can identify the bean by type |
| `isSingleton()` | Reports whether the product is shared as a single singleton reference |

This contract lets Spring register a component that creates complex objects while still allowing consumers to receive the created object via dependency injection. See [Spring Framework's FactoryBean mechanism](https://docs.spring.io/spring-framework/reference/core/beans/factory-extension.html).

### 3.1. Same Bean Name, Two Ways to Access

Suppose the registered bean name is `customerRepository`:

~~~java
CustomerRepository repository =
        context.getBean("customerRepository", CustomerRepository.class);

Object factoryBean =
        context.getBean("&customerRepository");
~~~

The first call retrieves the repository product. The second call retrieves the factory bean itself. The `&` character is a prefix asking the container to return the factory instead of the product; it is not a character to add to the bean name during registration.

You can verify the roles with the following diagnostic snippet in an initialized context:

~~~java
import org.springframework.beans.factory.FactoryBean;

Object product = context.getBean("customerRepository");
Object creator = context.getBean("&customerRepository");

System.out.println(product instanceof CustomerRepository); // true
System.out.println(creator instanceof FactoryBean<?>);     // true
System.out.println(product == creator);                    // false
~~~

Default names can change when a naming strategy is configured. When using this example, substitute the actual bean name in your application.

### 3.2. getObjectType Is Not the Proxy's getClass

For `RepositoryFactoryBeanSupport`, the product type is identified by the repository interface passed to the constructor. For example, the advertised type is `CustomerRepository.class`, while the runtime class of the product may be a proxy class.

Therefore:

~~~java
Class<?> advertisedType = context.getType("customerRepository");

System.out.println(
        advertisedType != null
                && CustomerRepository.class.isAssignableFrom(advertisedType)
);
~~~

Identifying a bean by type should not require running queries or calling business methods. When writing an infrastructure factory, avoid creating the product inside `getObjectType()` just to call `getClass()`. Spring may query the type early, before the factory completes initialization callbacks. The type contract and early invocation possibility are described in [FactoryBean Javadoc](https://docs.spring.io/spring-framework/docs/6.1.12/javadoc-api/org/springframework/beans/factory/FactoryBean.html).

### 3.3. A Singleton Proxy Does Not Mean Singleton Data

`RepositoryFactoryBeanSupport` advertises a singleton product. Two lookups of the same repository in the same standard context receive the same reference:

~~~java
CustomerRepository first =
        context.getBean("customerRepository", CustomerRepository.class);
CustomerRepository second =
        context.getBean("customerRepository", CustomerRepository.class);

System.out.println(first == second); // true
~~~

That does not mean loaded entities exist as only one instance application-wide, that query results are always cached, or that every request shares one transaction.

The factory's bean scope and the product's singleton nature are two separate concepts. Additionally, custom fragments with shared mutable state must still be designed appropriately when multiple threads call the repository concurrently.

## 4. Shape of RepositoryFactoryBeanSupport

The base class has three generic type parameters:

~~~java
RepositoryFactoryBeanSupport<T extends Repository<S, ID>, S, ID>
~~~

| Parameter | Represents | With Customer Example |
|---|---|---|
| `T` | Repository interface type | `CustomerRepository` |
| `S` | Entity/domain type | `Customer` |
| `ID` | Identifier type | `Long` |

Key hook points include:

- Constructor accepting `Class<? extends T>` of the repository.
- `createRepositoryFactory()` implemented by subclasses to supply the store's factory.
- `afterPropertiesSet()` prepares infrastructure after Spring supplies configuration.
- Setters receive options for base class, fragments, query lookup, and lazy initialization.
- Metadata methods supply repository and domain information.

This is an abstract class, so an application cannot register it as a complete factory and expect automatic database access. With generic subclasses, preserve the order repository, domain, identifier as in the base class contract; swapping the order can cause incorrect type inference. See [RepositoryFactoryBeanSupport Javadoc](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/repository/core/support/RepositoryFactoryBeanSupport.html).

A helpful mental model: `Class<CustomerRepository>` answers "what contract should the product conform to," while `RepositoryFactorySupport` answers "what mechanism should create that product for this store."

## 5. Lifecycle From Registration to Injection

### 5.1. Registering Definitions

A store's repository-enabling mechanism finds matching interfaces within the configured scope and registers bean definitions for the corresponding factory bean. In JPA, `@EnableJpaRepositories` is a common configuration entry point.

This is Spring Data's repository scanning process. Adding `@Repository` to an interface and running only standard component scanning does not replace the store's repository infrastructure configuration.

### 5.2. Spring Initializes the Factory Bean

The container instantiates the factory bean with the repository interface, provides dependencies, and invokes relevant callbacks. The base class participates in contracts such as `BeanFactoryAware`, `BeanClassLoaderAware`, `EnvironmentAware`, `ApplicationEventPublisherAware`, and `InitializingBean`.

Practical implications:

- The factory can access container infrastructure components.
- Proxies need to be created with the appropriate class loader.
- Environment configuration and event publishing can be passed to the repository mechanism.
- Repository preparation happens in initialization lifecycle callbacks rather than the constructor.

The constructor should set up minimal state. Creating the repository or running queries directly in the constructor risks encountering unready dependencies.

### 5.3. Preparing the Repository Factory and Product

In the referenced implementation line, `afterPropertiesSet()` performs the following groups of tasks:

1. Creates the repository factory for the store.
2. Passes configuration, Spring context, and repository options to the factory.
3. Applies customizers before creating the repository.
4. Prepares metadata and fragment composition.
5. Prepares a lazy-capable product holder.
6. Initializes the proxy eagerly if lazy mode is not enabled for the repository.

When a mapping context is present, the domain type is also fed into mapping discovery. This is metadata preparation; full auditing mechanics still require the corresponding store configuration.

Simplified lifecycle diagram:

~~~mermaid
sequenceDiagram
    participant C as Spring container
    participant B as Repository factory bean
    participant F as Repository factory
    participant S as Service
    C->>B: Constructor(repositoryInterface)
    C->>B: Supply config and Aware callbacks
    C->>B: afterPropertiesSet()
    B->>F: Create and configure factory
    B->>F: Prepare metadata and fragments
    opt Eager proxy initialization
        B->>F: getRepository(...)
        F-->>B: Repository proxy
    end
    C->>B: getObject()
    opt Proxy not yet created
        B->>F: getRepository(...)
        F-->>B: Repository proxy
    end
    B-->>C: Repository product
    C-->>S: Inject repository
~~~

The diagram omits many bean post-processing details to focus on the bridge's responsibilities. Lazy holder mechanics, customizers, and mapping preparation appear in [RepositoryFactoryBeanSupport 3.4 source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.4.x/src/main/java/org/springframework/data/repository/core/support/RepositoryFactoryBeanSupport.java).

### 5.4. Instantiating With new Does Not Run the Full Lifecycle

The following snippet is not equivalent to retrieving a repository from Spring:

~~~java
var factoryBean =
        new JpaRepositoryFactoryBean<CustomerRepository, Customer, Long>(
                CustomerRepository.class
        );

// Infrastructure not supplied and full lifecycle has not run.
// Do not call factoryBean.getObject() here.
~~~

If the factory is managed by Spring, do not manually invoke `afterPropertiesSet()` again. If managing a factory manually at the infrastructure level, the author is responsible for supplying dependencies and initialization order; that lies outside normal business-layer usage.


## 6. Lazy Initialization: Ask Which Layer Is Being Deferred

Lazy initialization can appear at multiple layers:

| Layer | Object or Work Deferred |
|---|---|
| Spring bean definition | Bean instantiation per container policy |
| Dependency injected via lazy proxy | Resolving the target dependency until used |
| `setLazyInit(true)` on repository factory bean | Creating the repository proxy inside the factory bean |
| Store bootstrap mode | How store infrastructure coordinates repository initialization during bootstrap |

`setLazyInit(true)` does not mean the factory bean skips `afterPropertiesSet()`. Nor does it mean store metadata and dependencies are all skipped at startup.

An easily misunderstood scenario:

1. The factory bean is configured to create the repository proxy lazily.
2. A singleton service is still created eagerly.
3. The container needs the repository product to inject into the service constructor.
4. The container invokes `getObject()`, causing the proxy to be created right at that step.

Therefore, to explain initialization timing, you must examine both repository configuration and how dependencies are requested. Do not infer from a single setter alone that the proxy is only created on the first query execution.

In JPA, `bootstrapMode` is also an option on `@EnableJpaRepositories`. It should be evaluated in the store's startup configuration; do not equate it with manually calling a lazy setter. These registration options are listed in [EnableJpaRepositories Javadoc](https://docs.spring.io/spring-data/jpa/docs/3.4.x/api/org/springframework/data/jpa/repository/config/EnableJpaRepositories.html).

### 6.1. Lazy Changes When Errors Surface

Suppose there is a method:

~~~java
Optional<Customer> findByEmali(String email);
~~~

If `Customer` only has an `email` property, `Emali` does not match the intended property. When the store parses derived query names, the error may surface at repository creation time, or later if repository/query creation is deferred under a specific configuration.

Not all query errors are caught at proxy creation time. For example, table permissions or connection failures may only surface when actually operating against the database.

An application with lazy repositories can finish bootstrapping without proving all queries are valid or all data sources are reachable. When deciding initialization policy, weigh bootstrap time, error detection timing, and first-use latency.

## 7. Configuration Groups Flowing Through the Factory Bean

The following table helps identify which configurations belong to repository creation:

| Configuration Point | Purpose | Question to Answer Before Using |
|---|---|---|
| `setRepositoryBaseClass(...)` | Choose backing implementation for repositories | Which constructors can the store use to instantiate this class? |
| `setRepositoryFragments(...)` | Supply composition of additional implementations | Which methods are handled by fragments? |
| `setQueryLookupStrategyKey(...)` | Choose strategy for finding or creating queries | To what extent does the store support that strategy? |
| `setNamedQueries(...)` | Supply source of named queries | Do names and syntax follow store conventions? |
| `addRepositoryFactoryCustomizer(...)` | Configure repository factory before product creation | Can the requirement be solved with a customizer instead of rewriting the factory? |
| `setLazyInit(...)` | Choose eager or deferred proxy creation inside factory bean | Do consumers require the product right at bootstrap? |

These are infrastructure intake points. In normal applications, developers configure them via annotations or store mechanisms rather than fetching the factory bean and calling setters after the context is running.

### 7.1. Configuration Must Arrive Before Product Creation

The following example illustrates an inappropriate approach:

~~~java
var creator = context.getBean(
        "&customerRepository",
        RepositoryFactoryBeanSupport.class
);

// The product may already be created and cached by this point.
creator.setRepositoryBaseClass(MyCustomerRepositoryBase.class);
~~~

Setters are not a mechanism for rebuilding an existing proxy. Changing configuration fields after product creation completes does not guarantee consumers receive the new behavior.

When shared configuration is needed, supply it during factory bean registration or initialization. For JPA configuration, choosing `repositoryBaseClass` or `repositoryFactoryBeanClass` directly on `@EnableJpaRepositories` usually makes intent clearer.

### 7.2. Choosing the Extension Layer by Requirement

| Requirement | Extension Point to Consider First |
|---|---|
| Add specialized search operations for a group of repositories | Repository fragment |
| Change shared backing CRUD implementation behavior | Store-compatible repository base class |
| Add advice to created proxies | Repository factory customizer and proxy post-processor |
| Customize factory creation or supply infrastructure dependencies to repositories | Store factory bean |
| Implement support for a new type of data store | Repository factory and new store's mapping/query system |

Do not rewrite an entire factory bean just to add a business method. Conversely, if you need to alter how the factory is built and supply infrastructure components, a single fragment cannot solve the entire requirement.

## 8. Metadata: Read From the Factory Instead of Guessing From Proxy Class Names

`RepositoryFactoryBeanSupport` also acts as a `RepositoryFactoryInformation<S, ID>`. This allows infrastructure components to access repository and entity information. Main groups include:

| API | Kind of Information |
|---|---|
| `getRepositoryInformation()` | Repository interface, domain, ID, and implementation-related info |
| `getEntityInformation()` | How infrastructure identifies entities and identifiers |
| `getPersistentEntity()` | Domain mapping metadata via mapping context |
| `getQueryMethods()` | Query methods recognized by the repository factory |

These groups are defined in the [RepositoryFactoryInformation contract](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/repository/core/support/RepositoryFactoryInformation.html).

### 8.1. Reading Metadata After Context Readiness

The diagnostic snippet below runs in an application with repositories enabled and a known bean name:

~~~java
import org.springframework.context.ApplicationContext;
import org.springframework.data.repository.core.RepositoryInformation;
import org.springframework.data.repository.core.support.RepositoryFactoryInformation;

public final class RepositoryDiagnostics {

    private RepositoryDiagnostics() {
    }

    public static void describe(
            ApplicationContext context,
            String repositoryBeanName
    ) {
        Object creator = context.getBean("&" + repositoryBeanName);

        if (!(creator instanceof RepositoryFactoryInformation<?, ?> info)) {
            throw new IllegalArgumentException(
                    "Bean does not provide repository metadata: "
                            + repositoryBeanName
            );
        }

        RepositoryInformation repository = info.getRepositoryInformation();

        System.out.println(
                "Repository: " + repository.getRepositoryInterface().getName()
        );
        System.out.println(
                "Domain: " + repository.getDomainType().getName()
        );
        System.out.println(
                "ID: " + repository.getIdType().getName()
        );
    }
}
~~~

Example invocation:

~~~java
RepositoryDiagnostics.describe(context, "customerRepository");
~~~

Expected output for the stated example:

~~~text
Repository: example.customer.CustomerRepository
Domain: example.customer.Customer
ID: java.lang.Long
~~~

The snippet uses `instanceof` pattern matching, suited for Java 17 and above. Checking through the metadata interface keeps diagnostic tools less coupled to a specific factory bean.

### 8.2. Limitations to Understand

**Mapping metadata is conditional.** Do not assume every configuration has a `MappingContext`. With the referenced base class, calling `getPersistentEntity()` without a context can fail. A multi-store tool must know each configuration's capabilities before using this API.

**Query metadata depends on initialization stage.** If proxies/queries have not been built due to lazy initialization, the list recorded by the factory may not reflect the post-full-initialization state. Do not use an early empty list read to conclude a repository has no query methods.

**Structural metadata differs from current invocation metadata.** Information like domain type can be read for diagnostics. Exposing the context of the currently executing repository method is a separate mechanism that may require configuration and interception overhead. Do not enable it application-wide just to print the domain type at startup.

**Metadata does not grant extra capabilities to the store.** Knowing the domain type, query methods, or return parameters does not mean every store supports the same projections, query-by-example, pagination, or query styles.

Nor should runtime class names like `$Proxy...` be used as business identifier keys or a domain-detection mechanism. Such names reflect how proxies are generated and can vary across environments.

## 9. Concrete Integration With JPA

### 9.1. Inheritance Chain Adding Store Capabilities

In the JPA example, the class hierarchy involved is:

~~~text
RepositoryFactoryBeanSupport
        ↓
TransactionalRepositoryFactoryBeanSupport
        ↓
JpaRepositoryFactoryBean
~~~

`TransactionalRepositoryFactoryBeanSupport` adds the transaction configuration step for proxies. In this class, `createRepositoryFactory()` is `final`, delegating to `doCreateRepositoryFactory()` and applying transaction infrastructure.

This directly affects how you extend it: do not try to override the no-arg `createRepositoryFactory()` when extending this hierarchy. Choose the appropriate hook of the store class. See [TransactionalRepositoryFactoryBeanSupport Javadoc](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/org/springframework/data/repository/core/support/TransactionalRepositoryFactoryBeanSupport.html).

For `JpaRepositoryFactoryBean`, `EntityManager` is a store dependency. The class provides the `createRepositoryFactory(EntityManager)` hook to create the JPA repository factory. This method differs from the base class's no-arg `createRepositoryFactory()`. See [JpaRepositoryFactoryBean Javadoc](https://docs.spring.io/spring-data/jpa/docs/3.4.x/api/org/springframework/data/jpa/repository/support/JpaRepositoryFactoryBean.html).

Directly extending `RepositoryFactoryBeanSupport` and returning an arbitrary factory does not automatically bring along JPA's transaction, mapping, and query integrations.

### 9.2. Example: Adding Timing Logging via a Custom Factory Bean

Suppose you want to observe processing duration of JPA repository calls within a defined scan scope. You can extend the JPA factory bean, then register a customizer to add advice to the proxy.

This code is an infrastructure extension example, not an isolated measurement of SQL execution time. The measured duration wraps the invocation observed by the advice.

~~~java
package example.infrastructure;

import java.util.logging.Level;
import java.util.logging.Logger;

import org.aopalliance.intercept.MethodInterceptor;
import org.springframework.data.jpa.repository.support.JpaRepositoryFactoryBean;
import org.springframework.data.repository.Repository;

public class ObservedJpaRepositoryFactoryBean<
        T extends Repository<S, ID>, S, ID>
        extends JpaRepositoryFactoryBean<T, S, ID> {

    private static final Logger LOGGER =
            Logger.getLogger(ObservedJpaRepositoryFactoryBean.class.getName());

    public ObservedJpaRepositoryFactoryBean(
            Class<? extends T> repositoryInterface
    ) {
        super(repositoryInterface);

        addRepositoryFactoryCustomizer(factory ->
                factory.addRepositoryProxyPostProcessor(
                        (proxyFactory, repositoryInformation) ->
                                proxyFactory.addAdvice(
                                        (MethodInterceptor) invocation -> {
                                            long started = System.nanoTime();

                                            try {
                                                return invocation.proceed();
                                            } finally {
                                                long elapsed =
                                                        System.nanoTime() - started;

                                                LOGGER.log(
                                                        Level.FINE,
                                                        "repository={0}, method={1}, elapsedNs={2}",
                                                        new Object[] {
                                                            repositoryInformation
                                                                    .getRepositoryInterface()
                                                                    .getSimpleName(),
                                                            invocation.getMethod()
                                                                    .getName(),
                                                            elapsed
                                                        }
                                                );
                                            }
                                        }
                                )
                )
        );
    }
}
~~~

Notable points in the example:

- The constructor preserves the contract accepting the repository interface.
- Generic order remains repository, domain, ID.
- The customizer is registered before the product creation lifecycle.
- The advice always invokes `invocation.proceed()` and preserves the return value or exception.
- Timing variables are local to each call; no shared mutable field across threads is used.
- The example logs repository name, method, and duration; no business arguments need to be logged.

To see `FINE`-level logs, the application must configure the corresponding logger and handler. When a repository has reactive methods, measuring around `proceed()` usually measures only publisher creation time; measuring execution and completion requires observability tools at the subscription lifecycle. Therefore, do not carry this example directly over as a reactive query timing measurement.


### 9.3. Registering the Factory Bean for the Right Repository Scope

In a JPA application with a valid `EntityManagerFactory` and transaction manager:

~~~java
package example.configuration;

import example.customer.CustomerRepository;
import example.infrastructure.ObservedJpaRepositoryFactoryBean;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
        basePackageClasses = CustomerRepository.class,
        repositoryFactoryBeanClass = ObservedJpaRepositoryFactoryBean.class
)
public class CustomerRepositoryConfiguration {
}
~~~

`basePackageClasses` uses the package containing the specified type as the scan scope. This configuration applies the selected factory bean to repositories in that scope, not solely to the marker interface.

Prerequisites for the example:

- Compatible Spring Data JPA and JPA provider dependencies.
- `Customer` registered in the corresponding persistence unit.
- Configured datasource, entity manager factory, and transaction manager.
- The configuration above included in the application context.
- No other scanning configuration concurrently re-registering the same repository.

A minimal entity to pair with the interface from the start of the lesson:

~~~java
package example.customer;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String email;

    protected Customer() {
    }

    public Customer(String email) {
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
~~~

Schema creation and sample data depend on the practice application's database configuration. `findByEmail` returning `Optional<Customer>` assumes the query produces at most one result; if business rules require unique emails, enforce the corresponding data constraint.

Services still inject the interface as usual:

~~~java
package example.customer;

import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Optional<Customer> findByEmail(String email) {
        return customers.findByEmail(email);
    }
}
~~~

The service does not need to know which customized factory bean created the repository. As a result, changing proxy creation mechanics does not force business code to depend on infrastructure classes.

### 9.4. Why Does the Example Not Override getObject?

The requirement is to add advice during proxy construction. Registering a customizer addresses that requirement directly while keeping the base class's product preparation steps intact.

Overriding `getObject()` manually to create a new repository on every call easily breaks singleton expectations, skips fragment composition, or produces a product inconsistent with prepared metadata. When you truly need to replace the JPA repository factory, use the store's hook and preserve the dependencies and configurations the store requires.

## 10. Boundary Between Commons and Individual Datastores

`RepositoryFactoryBeanSupport` provides a common integration framework. That framework does not pre-implement every storage operation or query language.

| Requirement in Commons Module | Role of Common Framework | Part Store Must Implement |
|---|---|---|
| CRUD | Repository model and proxy creation pipeline | How to read, save, delete, and detect new entities |
| Derived query | Query lookup configuration entry point | Property interpretation and store-specific query generation |
| Pagination, sorting | Common input and output abstractions | How queries, limits, and counts are executed |
| Projection | Infrastructure to describe and build contract results | Store's data selection and result mapping capabilities |
| Query by example | Contract and example description data | Matchers and operations supported by the store |
| Auditing | Related abstractions and mapping metadata | Activation configuration, callbacks, and storage integration |

This table describes responsibility boundaries; it does not claim every store supports every row completely. For example, changing the factory bean does not turn a store lacking query-by-example into one with a full implementation of it. Similarly, adding a domain to a mapping context does not automatically populate audit timestamp fields.

In a multi-store application, establish clear scan boundaries, pick appropriate interfaces and metadata, and assign the right factory bean to each group. Sharing the same domain class or repository name is not proof that two infrastructures are directly interchangeable.

Transactions must also be evaluated per store. The presence of the `FactoryBean` bridge does not guarantee that a call spanning multiple data sources shares one transaction.

## 11. Layer-Based Troubleshooting

| Symptom | Layer to Check First | Resolution Direction |
|---|---|---|
| Cannot inject `CustomerRepository` | Repository registration | Check store config, scan packages, and repository interface |
| Fetching `&customerRepository` and casting to `CustomerRepository` fails | Bean access | Fetch the name without `&` when needing the product |
| Factory lacks `EntityManager` | JPA dependencies | Check persistence unit and store infrastructure config |
| Custom factory bean is not used | Scan scope configuration | Verify `repositoryFactoryBeanClass` on the right registration config |
| Overriding `createRepositoryFactory()` reported invalid | Inheritance chain | Check `final` methods and hooks meant for the store class |
| Reading `PersistentEntity` fails | Mapping metadata | Confirm a mapping context supports the domain in use |
| Modifying setter after bootstrap has no effect | Configuration timing | Move configuration before repository proxy creation |
| Property name error when creating query | Query and domain metadata | Cross-check method name against mapped properties |
| Two beans of same type cause ambiguity | Identity and dependency injection | Check duplicate scans, bean names, and store qualifiers |

Distinguish bean creation errors from query execution errors. An outer message like `BeanCreationException` only tells you bean initialization failed; the root cause reveals whether it was a missing dependency, bad metadata, or an uncreatable query.

Concise diagnostic flow:

1. Verify the bean name and confirm whether you are retrieving the product or the factory.
2. Verify the factory bean belongs to the right store and scan scope.
3. Read repository, domain, and ID information after an appropriate initialization point.
4. Match the root cause against dependencies, mapping, or queries.
5. Check lazy policy to explain why the error appeared at bootstrap vs. at usage time.

Do not "fix" errors by adding arbitrary annotations or switching factories at random. For example, a query property-name error requires fixing the model or query method, not changing `getObject()` semantics.

## 12. Observing Behavior in a Practice Application

After adding the example into a configured JPA application, you can directly observe the following:

- Fetching `customerRepository` yields an object assignable to `CustomerRepository`.
- Fetching `&customerRepository` yields `ObservedJpaRepositoryFactoryBean`.
- Fetching the product of the same bean twice in the same context returns the same reference.
- The factory's `getObjectType()` reports the repository interface.
- Metadata accurately describes domain `Customer` and ID type `Long`.
- When an appropriate log level is enabled, repository calls pass through the registered advice.

These are observations of the integration mechanism. They do not yet prove all queries are right, transactions are right, or every data path is fully handled.

When extending further, start from the concrete requirement: for adding business operations, look at fragments; for changing backing implementations, look at base classes; for adjusting proxy creation, look at factory customizers; for changing how the repository factory is built, look at the store factory bean's hook. This selection keeps configuration close to the responsibility being changed and helps evaluate blast radius before applying it to many repositories.
