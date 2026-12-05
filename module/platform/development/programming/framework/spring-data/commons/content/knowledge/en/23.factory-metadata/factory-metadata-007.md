# RepositoryFactoryCustomizer and Version-Specific Extension Hooks

## 1. The Problem: Intervening at the Right Point in Repository Creation

In Spring Data Commons, a repository is a shared abstraction; actual implementations are supplied by the data store module. When you want to record repository call durations, inventory query methods, or supply metadata to a fragment, you must determine two things: whether to intervene during repository creation or on each method invocation, and whether that API exists in the version you are using.

This lesson belongs to the **Factory and Metadata** chapter of the **SPRING_DATA_COMMONS** module. Its scope is repository infrastructure extension mechanics. Concepts like CRUD, derived queries, pagination, sorting, projections, query by example, and auditing still depend on the abstraction contract and the capabilities of each storage module.

A running scenario: an application has a repository for a book catalog and several internal repositories. We want to log call durations for the first group, preserve method return values and exceptions unchanged, and avoid attaching the hook outside the selected scope.

After this lesson, learners should be able to:

- Distinguish between the factory bean, repository factory, and repository proxy.
- Register a `RepositoryFactoryCustomizer` on the right factory bean prior to initialization.
- Choose hooks based on input data and the moment intervention is needed.
- Identify APIs by Commons version, especially the 2.4, 3.4, and 4.0 milestones.
- Restrict customization scope when multiple repositories or multiple data store types exist.

## 2. Three Objects With Similar Names but Different Responsibilities

| Component | Responsibility | Adjustment Example |
| --- | --- | --- |
| `RepositoryFactoryBeanSupport<T, S, ID>` | Integrates repository creation with Spring's bean lifecycle | Accept customizers, configure initialization |
| `RepositoryFactorySupport` | Repository creation infrastructure coordinating metadata, implementation, and proxy | Add listeners, proxy post-processors |
| Repository proxy | The object injected into the application for calling repositories | Run advice and dispatch calls to the corresponding handler |

`RepositoryFactoryCustomizer` receives the **repository factory**, not the repository proxy or an entity:

```java
void customize(RepositoryFactorySupport repositoryFactory);
```

This callback has existed since Spring Data Commons **2.4**. The callback configures the factory to affect subsequent repository creation; it is not itself a callback invoked on every `save` or every query. [RepositoryFactoryCustomizer Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryFactoryCustomizer.html)

Two additional operations must be distinguished:

```java
factoryBean.addRepositoryFactoryCustomizer(customizer);
```

This operation registers a callback on the **factory bean**.

```java
repositoryFactory.addRepositoryProxyPostProcessor(processor);
```

This operation registers a hook on the **repository factory**, typically done inside the callback above. The `addRepositoryFactoryCustomizer` method does not exist on `RepositoryFactorySupport`.

## 3. Lifecycle Determines Registration Timing

The flow below describes the relevant steps in `RepositoryFactoryBeanSupport` in Commons 3.5.6:

```mermaid
flowchart TD
    A["Spring creates and configures factory bean"]
    B["Pre-initialization BeanPostProcessor: register customizer"]
    C["afterPropertiesSet creates repository factory"]
    D["Apply factory bean settings onto factory"]
    E["Invoke registered RepositoryFactoryCustomizers"]
    F["Prepare metadata, fragments, and repository creation capabilities"]
    G["Create repository in eager or lazy mode"]
    H["Run proxy post-processors during proxy construction"]
    I["Application invokes repository: corresponding advice and listeners run"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

In this version, the factory bean applies configurations such as query lookup strategy and repository base class before invoking customizers. Only afterward does it prepare metadata, fragments, and the lazy repository value; if lazy is not configured, the repository is retrieved immediately during initialization. This describes a specific version, not a guarantee that all internal details remain immutable across release lines. [RepositoryFactoryBeanSupport 3.5.6 Source](https://github.com/spring-projects/spring-data-commons/blob/3.5.6/src/main/java/org/springframework/data/repository/core/support/RepositoryFactoryBeanSupport.java)

Three consequences follow from this flow:

1. Registering a customizer in `postProcessBeforeInitialization` of the factory bean is the right timing.
2. Registering in `postProcessAfterInitialization` usually misses the customizer invocation during `afterPropertiesSet`.
3. Lazy configuration does not mean you can register callbacks arbitrarily after initialization: when customizers run and when the proxy is built are two separate milestones.

`BeanPostProcessor` has callbacks before and after initialization methods, including `InitializingBean.afterPropertiesSet()`. When declaring a processor via `@Bean`, use a `static` method, return the processor type, and minimize dependencies to avoid pulling business beans into early initialization phases. [Spring Framework: Container Extension Points](https://docs.spring.io/spring-framework/reference/core/beans/factory-extension.html)

## 4. Reading Hooks by Spring Data Commons Version

Versions in the table are **Spring Data Commons** versions, not Spring Boot versions, Spring Framework versions, or release train names. The main examples in this lesson use APIs present in Commons 3.5.x and Java 17 syntax. The rows below indicate when APIs appeared, not a recommendation to pick an old version for new projects.

| Commons Milestone | Related API or Change | Implementation Consequence |
| --- | --- | --- |
| Before 2.4 | No `RepositoryFactoryCustomizer` yet | Cannot copy the callback registration approach in this lesson directly |
| Since 2.4 | `RepositoryFactoryCustomizer` and `addRepositoryFactoryCustomizer(...)` | Can attach callbacks before repository creation |
| Since 2.4 | `RepositoryMethodInvocationListener` | Listener receives info after execution of infrastructure-tracked methods |
| Since 3.4 | `setExposeMetadata(boolean)`, `RepositoryMethodContext`, `RepositoryMetadataAccess` | Mechanism to expose metadata of the ongoing invocation |
| Since 3.4 | New APIs using `EvaluationContextProvider` and `ValueExpressionDelegate` | Must check overloads when customizing expression handling or query lookup |
| Since 4.0 | `setRepositoryFragmentsFunction(...)` on factory bean | Additional fragment configuration point not present in 3.5.x |

Customizer and metadata milestones are documented in [Factory Bean 3.5.6 Javadoc](https://docs.spring.io/spring-data/commons/docs/3.5.6/api/org/springframework/data/repository/core/support/RepositoryFactoryBeanSupport.html). The listener milestone is documented in [RepositoryMethodInvocationListener Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryMethodInvocationListener.html). The fragments function milestone is documented in [4.x Factory Bean Javadoc](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/core/support/RepositoryFactoryBeanSupport.html#setRepositoryFragmentsFunction(org.springframework.data.repository.core.support.RepositoryFactoryBeanSupport.RepositoryFragmentsFunction)).

In Commons 3.5.6, the query lookup overload accepting `QueryMethodEvaluationContextProvider` was marked deprecated since 3.4 in favor of the overload accepting `ValueExpressionDelegate`. This change is especially important when subclassing the factory: having the same method name does not mean the same signature or execution path. [RepositoryFactorySupport 3.5.6 Javadoc](https://docs.spring.io/spring-data/commons/docs/3.5.6/api/org/springframework/data/repository/core/support/RepositoryFactorySupport.html)

When reading an online example, verify package, parameter types, `public/protected` visibility, `Since` tags, and deprecation warnings for your exact version. A `protected` method on the factory does not become callable from a customizer lambda simply because you hold a reference to the factory.

## 5. Choosing Hooks by Goal

| Goal | Appropriate Extension Point | Distinction to Note |
| --- | --- | --- |
| Configure factory before repository creation | `RepositoryFactoryCustomizer` | Infrastructure setup; does not handle individual requests directly |
| Add advice to the proxy being built | `RepositoryProxyPostProcessor` | Receives `ProxyFactory` alongside `RepositoryInformation` |
| Receive notification when a query object is created | `QueryCreationListener` | Tied to the query object lifecycle |
| Receive info after executing tracked query/fragment methods | `RepositoryMethodInvocationListener` | Tied to method execution, not synonymous with number of statements sent to the database |
| Add business behavior to a repository | Repository fragment | Has an explicit method contract and implementation |
| Change shared backing implementation | Store-compatible repository base class | Affects how methods are classified and routed |
| Deeply change how repositories are created | Store module's own factory bean/factory | Must maintain version-dependent SPI contracts |

`RepositoryProxyPostProcessor.postProcess(ProxyFactory, RepositoryInformation)` is a callback during proxy creation. It allows adding interceptors to the proxy factory before the proxy is created. [RepositoryProxyPostProcessor Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryProxyPostProcessor.html)

One customizer can register multiple hooks, yet each hook retains its own semantics. For example, the customizer runs once when configuring the factory; advice it installs can run many times afterward.

## 6. Example: Timing Only Annotated Repositories

### 6.1. Conventions of the Example

Assume the application already has a data store's Spring Data module, repository configuration, and mapping for a `Book` entity. The code below only adds call-observation infrastructure. Each public type goes in a same-named Java file when a learner adds the example to an application.

Create an annotation dedicated to the repository group to observe:

```java
package example.repositorysupport;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface TraceRepositoryCalls {
}
```

Place the annotation directly on the concrete repository interface:

```java
package example.catalog;

import example.repositorysupport.TraceRepositoryCalls;
import org.springframework.data.repository.CrudRepository;

@TraceRepositoryCalls
public interface BookRepository extends CrudRepository<Book, Long> {
}
```

`Book` is a domain type already mapped per the application's storage module. The example does not define a universal entity for all data stores. The created annotation also does not enable repository scanning; it merely acts as a selection condition for the processor below.

### 6.2. Customizer Installing Advice

```java
package example.repositorysupport;

import org.aopalliance.intercept.MethodInterceptor;
import org.springframework.data.repository.core.support.RepositoryFactoryCustomizer;
import org.springframework.data.repository.core.support.RepositoryFactorySupport;

public final class RepositoryLatencyCustomizer
        implements RepositoryFactoryCustomizer {

    private static final System.Logger LOG =
            System.getLogger(RepositoryLatencyCustomizer.class.getName());

    @Override
    public void customize(RepositoryFactorySupport factory) {
        factory.addRepositoryProxyPostProcessor((proxyFactory, information) -> {
            String repositoryName =
                    information.getRepositoryInterface().getName();

            MethodInterceptor timingAdvice = invocation -> {
                if (invocation.getMethod().getDeclaringClass() == Object.class
                        || !LOG.isLoggable(System.Logger.Level.DEBUG)) {
                    return invocation.proceed();
                }

                long startedAt = System.nanoTime();

                try {
                    return invocation.proceed();
                } finally {
                    long elapsedNanos = System.nanoTime() - startedAt;

                    try {
                        LOG.log(
                                System.Logger.Level.DEBUG,
                                "{0}#{1}: {2} ns",
                                repositoryName,
                                invocation.getMethod().getName(),
                                elapsedNanos);
                    } catch (RuntimeException loggingFailure) {
                        // Logging failures do not alter the business result or exception.
                    }
                }
            };

            proxyFactory.addAdvice(timingAdvice);
        });
    }
}
```

The advice calls `proceed()` exactly once per branch. When the method returns, the result is preserved; when the method throws, the exception propagates. Timing uses `System.nanoTime()` because the goal is elapsed duration, not wall-clock calendar time.

`RepositoryInformation` received during proxy assembly provides info about the repository and method classification. The example uses the repository interface from metadata for identification, avoiding guessing from generated proxy class names. [RepositoryInformation Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryInformation.html)

This is a measurement at the boundary of the added advice. The value includes work inside the handler chain wrapped by the advice, not an isolated measurement of database statement execution time. The example only logs repository name, method name, and duration; it does not log query arguments or results.

### 6.3. Binding the Customizer to the Factory Bean Before Initialization

```java
package example.repositorysupport;

import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.repository.core.support.RepositoryFactoryBeanSupport;
import org.springframework.data.repository.core.support.RepositoryFactoryCustomizer;

@Configuration(proxyBeanMethods = false)
public class RepositoryHookConfiguration {

    @Bean
    public static BeanPostProcessor repositoryHookBinder() {
        RepositoryFactoryCustomizer customizer =
                new RepositoryLatencyCustomizer();

        return new BeanPostProcessor() {
            @Override
            public Object postProcessBeforeInitialization(
                    Object bean, String beanName) {

                if (!(bean instanceof RepositoryFactoryBeanSupport<?, ?, ?>
                        factoryBean)) {
                    return bean;
                }

                Class<?> repositoryType = factoryBean.getObjectType();

                if (repositoryType != null
                        && repositoryType.isAnnotationPresent(
                                TraceRepositoryCalls.class)) {
                    factoryBean.addRepositoryFactoryCustomizer(customizer);
                }

                return bean;
            }
        };
    }
}
```

The configuration must be component-scanned or imported into the application context creating the repositories. The processor operates on the **factory bean**. It only reads the product type via `getObjectType()`, without calling `getObject()` to force eager repository creation.

The `isAnnotationPresent` check in the example targets directly applied annotations. If you want to support composed annotations or search across the entire interface hierarchy, design and verify a dedicated search rule.

Simply declaring a `RepositoryFactoryCustomizer` bean is not enough for Commons to automatically apply the callback to all repository factory beans. An explicit binding step like `addRepositoryFactoryCustomizer` above is required. Commons documentation recommends explicitly selecting which factory beans to apply to, especially when there are multiple repositories or multiple Spring Data modules. [Spring Data Commons: Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html)

In the example, the customizer is instantiated directly inside the processor because it has no business dependencies. If you later need to integrate a registry or external service, consider the early initialization lifecycle rather than injecting another repository directly into the processor.

### 6.4. Expected Output

With an appropriate DEBUG log level and a call passing through the proxy, the log may look like:

```text
example.catalog.BookRepository#findById: 428500 ns
```

The number merely illustrates format, not a benchmark result. Unannotated repositories will not receive this advice. For repositories with overloaded methods, the method name in the example does not fully disambiguate signatures; parameter types can be added to the identifier when needed.

Do not store the start timestamp in a field on the customizer: a customizer can be reused across multiple factories and advice can run concurrently. Local variables per invocation keep calls from overwriting each other's timing data.

## 7. Query Creation and Method Invocation Are Two Different Event Types

### 7.1. When You Need to Inventory Query Objects

`QueryCreationListener<T extends RepositoryQuery>` receives an `onCreation(T query)` callback right after a query object is created. A simple listener can log the query method name:

```java
package example.repositorysupport;

import org.springframework.data.repository.core.support.QueryCreationListener;
import org.springframework.data.repository.query.RepositoryQuery;

public final class QueryInventoryListener
        implements QueryCreationListener<RepositoryQuery> {

    private static final System.Logger LOG =
            System.getLogger(QueryInventoryListener.class.getName());

    @Override
    public void onCreation(RepositoryQuery query) {
        LOG.log(
                System.Logger.Level.DEBUG,
                "Created repository query: {0}",
                query.getQueryMethod().getName());
    }
}
```

Inside a customizer already bound to the factory bean:

```java
factory.addQueryCreationListener(new QueryInventoryListener());
```

This inventories query object creation, not a counter of database queries executed. [QueryCreationListener Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/QueryCreationListener.html)

A single query object can serve many invocations. Methods with backing implementations such as many CRUD operations also do not necessarily become `RepositoryQuery` instances via the same path. Therefore, do not use this callback count to infer `save` call counts, rows read, or statements executed.

### 7.2. When You Need Post-Method-Execution Observation

`RepositoryMethodInvocationListener` provides post-execution events with invocation details and timing. It can be registered via `factory.addInvocationListener(listener)`.

Factory infrastructure documents this listener for query methods and fragment methods. Do not assume it covers every call path such as `Object.toString()`, all default methods, or all driver operations. Observation scope must match the method types in use. [addInvocationListener Javadoc](https://docs.spring.io/spring-data/commons/docs/3.5.6/api/org/springframework/data/repository/core/support/RepositoryFactorySupport.html#addInvocationListener(org.springframework.data.repository.core.support.RepositoryMethodInvocationListener))

An easily misunderstood case: a method returning a page of data may issue an extra count query at the store layer. A repository method event does not supply enough information to conclude there was exactly one database statement. If the goal is observing driver statements, place an appropriate observer at that layer.

## 8. Static Metadata vs. Current Invocation Metadata

### 8.1. Metadata During Proxy Creation

`RepositoryInformation` is suited for learning the repository interface, base class, and how infrastructure classifies methods during repository creation. It helps decide which repositories receive advice or which method groups to process.

You do not need to enable invocation metadata just to read the repository name from the `information` argument in a proxy post-processor.

### 8.2. Metadata During Method Execution

Since Commons 3.4, you can enable exposing current metadata on the factory:

```java
RepositoryFactoryCustomizer metadataCustomizer =
        factory -> factory.setExposeMetadata(true);
```

This callback also needs to be bound to the selected factory beans. Exposing metadata adds interception overhead; it is not a mandatory setting for all repositories.

Inside an execution invoked through the repository proxy with a valid context:

```java
import org.springframework.data.repository.core.RepositoryMethodContext;

RepositoryMethodContext context = RepositoryMethodContext.getContext();

Class<?> domainType = context.getMetadata().getDomainType();
String methodName = context.getMethod().getName();
```

The snippet above belongs **inside the body of an executing method**, not as a class-level declaration. `getContext()` can throw `IllegalStateException` if no context exists or the repository is not configured to expose metadata. Do not call it at startup inside `customize(...)`, because no application repository invocation is active there. [RepositoryMethodContext Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMethodContext.html)

A narrower option is having a **fragment implementation** that needs metadata implement the `RepositoryMetadataAccess` marker. This marker was introduced in 3.4 and targets fragment implementations in repository composition; fragment interfaces typically do not need to extend the marker. [RepositoryMetadataAccess Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryMetadataAccess.html)

Current metadata is supplied via the factory infrastructure's ThreadLocal mechanism. Do not assume it automatically follows an async task, another executor, or a reactive chain after thread switching. If you need to pass information to other work, extract the needed values within the valid scope and pass them explicitly.

## 9. Limits Around Stores, Reactive, and Advice Ordering

### 9.1. Commons Hooks Do Not Add Query Capabilities to a Store

A factory can create repositories supporting shared abstractions while executing on top of the storage module. Adding advice does not make a store support a missing derived query keyword, pagination feature, projection, query by example, or auditing.

For example, advice can log calls to `save`; auditing configuration still requires the module's auditing infrastructure. An observation advice also does not replace query or fragment implementations.

Do not force every factory to a JPA class simply because the current project uses JPA. If the goal genuinely needs store-specific APIs, restrict both the repository selection condition and the supported factory type, and separate that dependency from Commons logic.

### 9.2. Measuring Returning a Publisher Differs From Measuring Task Completion

In the timing advice example, `finally` runs when `invocation.proceed()` returns or throws. For synchronous methods returning a processed value, that is the call duration at the advice boundary.

For methods returning `Mono`, `Flux`, a future, or a similar deferred type, the advice may only measure creating and returning the handle representing the work. Completion, error, and cancellation of the work can happen later.

Therefore, if using the example with a reactive repository, label this metric as method return time. Measuring up to the terminal signal requires publisher-aware observation mechanics and testing completion, error, cancellation, multiple subscriptions, and zero subscriptions. Shared hooks do not erase this execution-model difference.

### 9.3. Registration Order Is Part of the Design

Two customizers both adding listeners can cause an event to be recorded twice. Two customizers calling setters on the same property can create order-dependent configuration.

Do not assume adding `@Order` to a customizer bean automatically orders all callbacks: this example registers an instance directly with `addRepositoryFactoryCustomizer`. When multiple callbacks exist, organize the binding step in one place and make ordering explicit.

Similarly, the position of timing advice in the advisor chain determines what work gets measured. Do not infer from a repository-level measurement that it always includes transaction commit time or aspects outside that proxy.

## 10. When a Dedicated Factory Is Needed Instead of a Customizer

Customizers are suitable when the factory's public API already provides an appropriate attachment point. If you need deep changes to how target repositories are created or how query lookup strategies are selected that public APIs do not expose, a dedicated factory or factory bean may be needed.

In that case, clarify:

1. Does the dedicated factory bean preserve the storage module's configurations and integrations?
2. Does the new factory keep metadata, base class, and fragments consistent?
3. Do overridden methods have the exact signatures of the target version?
4. Does the module's repository configuration mechanism actually select the new factory bean?
5. Does changing the backing implementation cause any method to be classified differently?

Do not use reflection to invoke an internal method merely to keep an example working on an incompatible version. The deeper the SPI dependency, the higher the upgrade maintenance cost.

In an application with multiple data stores, a fragment with a clear contract is usually easier to scope than a factory replacing the entire repository creation pipeline. Choosing the smallest extension level that solves the requirement helps maintainers clearly see where behavior lives.

## 11. Common Errors and How to Identify Them

| Symptom | Cause to Check | Resolution Direction |
| --- | --- | --- |
| Customizer bean exists but callback never runs | Not bound to the factory bean | Check the `addRepositoryFactoryCustomizer` step |
| Hook registered but has no effect | Registered after `afterPropertiesSet` ran | Move binding step before initialization |
| No timing logs visible | DEBUG not enabled or repository failed filter condition | Check log level and annotation on concrete interface |
| Unintended repository also gets the hook | Selection condition too broad | Explicitly filter annotation, interface group, or store factory |
| One call produces two identical log records | Hook attached multiple times | Check registration paths and imported configurations |
| Fails to compile after version upgrade | Wrong overload, deprecated API, or non-existent API | Read Javadoc for the exact resolved dependency |
| `RepositoryMethodContext.getContext()` throws error | No invocation context or metadata exposure not enabled | Read context inside a suitably configured proxy call path |
| Reactive timing is near zero | Measuring publisher return time | Move measurement point to the execution lifecycle to observe |
| Processor creates dependency cycle | Injecting repository or services too early | Minimize processor dependencies and separate business logic |
| Query listener does not reflect CRUD | Confusing query object creation with method execution | Pick listener or advice matching the actual target |

## 12. Practice and Self-Check Criteria

In an application with working repositories, you can practice in order:

1. Add the example's annotation and customizer, then bind them via the processor.
2. Pick two valid repositories and annotate only one of them.
3. Enable DEBUG for `RepositoryLatencyCustomizer`'s logger.
4. Invoke one method that returns normally and one method that throws an error.
5. Verify the hook applies only to the selected repository and calls preserve original return values or exceptions.
6. If using a query creation listener, distinguish query creation logs from logs across multiple executions.
7. If using metadata, compare a call through the proxy with calling the implementation object directly.
8. If using lazy mode, separately record when the customizer runs vs. when the proxy is built.
9. If the module supports reactive repositories, distinguish publisher return time from task completion time.

These steps are practice guidance for learners; this article does not claim to have executed a sample application or benchmark.

What you should be able to explain is: **which callback is registered on which object, when it runs, which repositories it applies to, which version's API it relies on, and which slice of work it observes**. That is the foundation for extending repositories while respecting the contracts of Spring Data Commons and the active data store module.
