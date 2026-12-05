# Cost of exposeMetadata and Limits of Metadata Within an Invocation

## 1. The Problem in the Factory and Metadata Chapter

In Spring Data Commons, a repository factory composes the interface, backing implementation, and fragments into a repository proxy. A fragment reused across multiple repositories sometimes needs to know which method is currently being called to select the corresponding configuration. For instance, with the same export operation, `ProductRepository` uses configuration `products-v1`, whereas `CustomerRepository` uses configuration `customers-v2`.

`exposeMetadata` serves the need to access metadata of that invocation. Enabling this mechanism adds work along the proxy execution path; therefore, you must decide both **which repositories genuinely need it enabled** and **which code is allowed to depend on invocation context**. The factory's Javadoc describes exposure via `ThreadLocal` and the default value `false` to avoid extra interception. [RepositoryFactoryBeanSupport.setExposeMetadata](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryFactoryBeanSupport.html#setExposeMetadata(boolean)).

This lesson belongs to the `SPRING_DATA_COMMONS` module and focuses on shared abstractions. Metadata supports repository extensions; running queries, pagination, sorting, projections, Query by Example, and auditing must still be implemented by the corresponding data store. Enabling metadata is not a way to add missing features of a store.

After this lesson, learners should be able to explain the per-invocation cost, choose narrowly scoped enablement, and handle cases properly when work leaves the current repository invocation.

## 2. Distinguishing Structural Metadata From Invocation Context

The word "metadata" can refer to several different objects:

| Component | Question It Helps Answer | Appropriate Usage |
| --- | --- | --- |
| `RepositoryMetadata` | Which domain type, ID type, and interface does the repository manage? | Configuration, repository structure analysis |
| `RepositoryInformation` | Does a method belong to queries, base class, or extensions? | Integration with repository creation and routing |
| `RepositoryMethodContext` | Which repository method is currently being called in the active context? | Fragments or infrastructure needing per-call decisions |
| Store mapping metadata | How does the entity map to tables, collections, properties, or identifiers? | Using store-appropriate mapping abstractions |

`RepositoryMetadata` supplies info about the interface and managed types of the repository. `RepositoryInformation` extends that abstraction with info for classifying and locating target methods. These two objects describe structure, unlike the question "which invocation is happening right now?". [RepositoryMetadata](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMetadata.html), [RepositoryInformation](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryInformation.html).

For example, the fact that a repository manages `Product` is structural information. The fact that the current thread is executing `export(String)` on the repository is invocation information. A library that only needs the domain class to initialize an adapter should consider receiving the domain class via constructor or configuration before choosing dynamic context access.

Do not use the domain type to infer table or index names directly. Naming conventions, mapping annotations, and deployment configuration can yield names completely different from the class name. Similarly, a repository's domain type is not enough to determine the projection type returned by a specific method.

## 3. RepositoryMethodContext Access Contract

The access API typically looks like:

```java
import java.lang.reflect.Method;
import org.springframework.data.repository.core.RepositoryMethodContext;

RepositoryMethodContext context = RepositoryMethodContext.getContext();
Method invokedMethod = context.getMethod();
```

`getContext()` returns the context or throws `IllegalStateException` when no invocation metadata is found; it is not an API that returns `null` to indicate "no context." The `Method` object represents the method invoked on the repository interface, which may differ from the implementation method receiving the work after proxy routing. [RepositoryMethodContext](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMethodContext.html).

There are three checks to make when designing code that depends on context:

1. The repository is actually configured to expose metadata.
2. The call path passed through the repository proxy and entered the execution scope holding this context.
3. The read occurs within the current execution scope, before the context ends or is replaced by another call.

That an object is a Spring bean, inside a transaction, or handling an HTTP request does not substitute for the conditions above. A synchronous helper called by a fragment on the same thread can read the context, but when that helper is called from another path, that precondition no longer holds reliably. Passing arguments to helpers usually makes contracts clearer.

Examples in this lesson use `getMethod()` to stay focused on the invocation boundary. When needing additional repository metadata from the context, use accessors per the Javadoc of your actual dependency version; avoid mixing API signatures across release lines.

## 4. Where Does the Cost of exposeMetadata Come From?

Do not imagine `exposeMetadata` as merely a flag allowing you to read an already-present object without affecting the call path. When metadata is exposed, infrastructure must add interception and context management. The cost can be broken down into these groups:

| Work Group | Impact on Application |
| --- | --- |
| Passing through metadata-exposure infrastructure | Adds work to the call path of proxies using this mechanism |
| Setting up and tearing down thread-bound context | Adds operations around repository execution |
| Reading context in the fragment | Adds work at the metadata consumption point |
| Application-written reflection or annotation parsing | Can repeat on every call if placed on the hot path |
| Application-written key construction, string conversion, logging | Can cost more than retrieving the context itself |

This is an analytical model, not a guarantee that the framework always allocates a fixed number of objects or uses the exact same interceptor chain in every version. Actual cost depends on version, JVM, proxy configuration, and fragment logic.

For a synchronous call path, you can use this mental model:

```text
Total observed time
  ≈ proxy and related advice
  + metadata context management
  + fragment logic and metadata analysis
  + operations against store or external services
```

Enabling metadata on a repository is a proxy-configuration-level decision. It does not mean cost only appears at the exact `getContext()` line. Simply wrapping the read statement in an `if` check does not eliminate the infrastructure work already enabled.

There is no single percentage overhead across all projects. When store operations are slow, the proxy overhead may be hard to notice in total latency. For a fast-returning fragment, cache hit, or high call volume, the extra work becomes more noticeable. Both observations must be verified under realistic workloads rather than turned into claims of "always cheap" or "always causes major slowdown."

## 5. Enabling Metadata for the Right Repositories

### 5.1. Marker on the Fragment Implementation

When a fragment genuinely needs to read invocation context, its implementation can implement the `RepositoryMetadataAccess` marker:

```java
import org.springframework.data.repository.core.support.RepositoryMetadataAccess;

public class ProfiledExportImpl
        implements ProfiledExport, RepositoryMetadataAccess {
    // Full implementation is in section 6.
}
```

This marker expresses the need on the fragment implementation. Repository compositions containing that fragment will have metadata exposure enabled. Place the marker on the implementation, keeping the fragment's business interface focused on the behavior it provides. [RepositoryMetadataAccess](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryMetadataAccess.html).

The blast radius remains every repository proxy using that composition. If ten repositories share a fragment with the marker, include all ten repositories in your cost assessment; do not treat the marker as toggling only one line of code inside the fragment.

### 5.2. Conditional Factory Configuration

When enablement is managed at the configuration layer, you can use a `BeanPostProcessor` before the repository factory bean is initialized. The following example selects the exact repository interface in the illustrative scenario:

```java
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.repository.core.support.RepositoryFactoryBeanSupport;

@Configuration(proxyBeanMethods = false)
public class RepositoryMetadataConfiguration {

    @Bean
    static BeanPostProcessor productMetadataExposure() {
        return new BeanPostProcessor() {
            @Override
            public Object postProcessBeforeInitialization(
                    Object bean, String beanName) {

                if (bean instanceof RepositoryFactoryBeanSupport<?, ?, ?> factory
                        && ProductRepository.class.equals(factory.getObjectType())) {
                    factory.setExposeMetadata(true);
                }

                return bean;
            }
        };
    }
}
```

This is an alternative to declaring the need via the marker, not a mandatory step to add after the marker. The repository selection condition belongs to application design; the example uses exact interface equality to avoid accidentally widening scope.

Spring Data documentation also illustrates enabling the flag via a post-processor and notes that enabling it for all factories can be overly broad. Configuration must take effect during repository creation; do not treat the setter as a switch that can be toggled per request on a running proxy. [Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html).

## 6. Example: Fragment Selecting an Export Profile by Method

Suppose a system has an export backend that takes an export profile name and a filter. An annotation on the repository method picks the profile to use. This illustrates reading metadata in a fragment; the backend and `Product` mapping are supplied by the application.

Each `public` type below goes in its own Java file in a practice project. The snippets solely describe design and do not create extra files in this lesson.

### 6.1. Application Contract

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface ExportProfile {
    String value();
}
```

```java
public record ExportReceipt(String profile, String reference) {}
```

```java
public interface ExportBackend {
    ExportReceipt export(String profile, String filter);
}
```

```java
public interface ProfiledExport {
    ExportReceipt export(String filter);
}
```

`ExportBackend` needs an implementation registered as a bean. Profile names must be validated by the backend against allowed configurations; the annotation does not replace authorization checks or input filter validation.

### 6.2. Fragment Reading Context at the Start of the Invocation

```java
import java.lang.reflect.Method;
import org.springframework.data.repository.core.RepositoryMethodContext;
import org.springframework.data.repository.core.support.RepositoryMetadataAccess;

public class ProfiledExportImpl
        implements ProfiledExport, RepositoryMetadataAccess {

    private final ExportBackend backend;

    public ProfiledExportImpl(ExportBackend backend) {
        this.backend = backend;
    }

    @Override
    public ExportReceipt export(String filter) {
        Method method = RepositoryMethodContext.getContext().getMethod();
        ExportProfile annotation = method.getAnnotation(ExportProfile.class);

        if (annotation == null || annotation.value().isBlank()) {
            throw new IllegalStateException(
                    "Missing @ExportProfile on " + method.toGenericString());
        }

        String profile = annotation.value();
        return backend.export(profile, filter);
    }
}
```

After extracting the `profile` string, the fragment passes that value down to the backend. The backend does not need to know about `RepositoryMethodContext`, so it can be called and tested independently with normal arguments.

The example uses `getAnnotation()` directly and intentionally requires the annotation to sit directly on the invoked method. It does not implement composed annotation search, meta-annotations, or searching across parent interfaces. If your product needs those rules, design them explicitly rather than assuming simple reflection covers them.

### 6.3. Repository Declaring Configured Method

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long>, ProfiledExport {

    @Override
    @ExportProfile("products-v1")
    ExportReceipt export(String filter);
}
```

Place `ProfiledExportImpl` where the application's fragment discovery mechanism expects it, following the fragment name plus `Impl` suffix convention. The application needs the store's Spring Data module to build `ProductRepository`, valid mapping for `Product`, and an `ExportBackend` bean.

When a service invokes `productRepository.export("active=true")` through the configured repository proxy, the fragment reads the profile from the interface method and forwards to the backend. If you instantiate `new ProfiledExportImpl(backend)` and call it directly from a standalone test thread, the marker does not automatically create a proxy or context for that object.

If each implementation is always bound to a single fixed profile, a constructor accepting `String profile` can be simpler than this entire mechanism. Dynamic metadata shows its value when the same implementation must vary behavior based on the actual repository method.

## 7. Time and Thread Boundaries

### 7.1. Invocation Context Is Not Request Context

You can visualize a synchronous call as:

```text
Service
  -> repository proxy with exposeMetadata
     -> establish context for invocation
        -> fragment reads metadata
        -> synchronous helper or backend receives extracted parameters
     -> tear down invocation context
  <- result returns to Service
```

This is a conceptual diagram; it does not depict absolute ordering among all transaction advice, security advice, and custom interceptors.

Do not let a controller or service read the context after the repository has returned:

```java
ExportReceipt receipt = productRepository.export("active=true");

// Violates contract: the export call has already ended here.
RepositoryMethodContext.getContext();
```

On an outermost call without another enclosing repository context, this read no longer has `export`'s context. Inside a nested repository call, an observed context might belong to the outer scope instead. Therefore, never use it to retroactively inspect an already-completed operation.

### 7.2. Work Dispatched to an Executor

The code below places the context read inside work that may run on another thread and after the proxy has returned:

```java
executor.execute(() -> {
    RepositoryMethodContext context = RepositoryMethodContext.getContext();
    // There is no contract for automatically propagating context from the repository-calling thread.
});
```

Instead, extract the needed data while still inside the fragment and pass it explicitly:

```java
// These lines run inside the fragment, within the current repository invocation.
Method method = RepositoryMethodContext.getContext().getMethod();
ExportProfile annotation = method.getAnnotation(ExportProfile.class);
if (annotation == null) {
    throw new IllegalStateException("Export profile is required");
}

String profile = annotation.value();
String submittedFilter = filter;
executor.execute(() -> backend.export(profile, submittedFilter));
```

`executor`, `backend`, and `filter` here are dependencies or parameters of the fragment. The snippet illustrates data passing and does not include task-acceptance, error-handling, and result-delivery contracts for an async export API.

Do not manually copy internal `ThreadLocal` state or hold onto the context object to fake a repository call on a worker thread. Pick a small DTO containing only the necessary data. If async work needs transactions, access permissions, or user info, each of those needs requires its own contract; the `profile` string does not carry them.

### 7.3. Reactive and Deferred Execution

A method returning `Mono`, `Flux`, `Stream`, or a callback can finish constructing the return handle before actual work runs. Creating a pipeline inside a repository call does not prove downstream callbacks still hold context.

Example to avoid relying on:

```java
return Mono.defer(() -> {
    Method method = RepositoryMethodContext.getContext().getMethod();
    return reactiveBackend.export(method.getName(), filter);
});
```

If the version and call path in use allow reading context in the synchronous part of the fragment, read it there and capture the needed values before building callbacks. Do not assume Reactor Context, reactive transactions, or scheduler switches automatically propagate `RepositoryMethodContext`. When the design cannot guarantee a synchronous read point, receiving configuration via parameters or dependencies is a cleaner option.

## 8. Things Invocation Metadata Does Not Provide

| Goal | Why exposeMetadata Is Not Enough | Resolution Direction |
| --- | --- | --- |
| Get arguments being passed to the method | `RepositoryMethodContext` provides no argument list API | Use fragment parameters or design a dedicated interceptor |
| Get SQL or compiled query | Interface/method info is not an execution plan | Use store observability and APIs |
| Determine table, collection, or index name | Repository metadata and mapping serve different roles | Use mapping metadata or explicit configuration |
| Enable derived queries or Query by Example on any store | Metadata does not build a query executor | Check abstractions and storage module support |
| Determine tenant or auditing actor | Method metadata does not represent runtime identity | Use appropriate tenant/security and auditing contracts |
| Guarantee transactions or locking | Exposing metadata only supports reading invocation metadata | Configure transactions and locking per store |

A reflective `Method` can tell you parameter declarations, but declarations differ from call-time argument values. Similarly, a name like `findByStatus` hints at derived query intent but does not let you infer exact query details, pagination, projection, or fetch strategy.

If you need to distinguish two overloaded methods, method name alone is insufficient. If the same fragment interface is composed into multiple repositories, the `Method`'s declaring class may also not suffice as a key identifying the concrete repository. Design caches or labels around the exact dimensions you need to distinguish.

## 9. Caching and Shared State

Suppose reflective annotation lookup shows up in a performance profile. You can consider caching stable configuration results rather than re-parsing on every call. However, distinguish:

- **Candidates to consider caching:** validated profiles, immutable descriptors, structural method analysis results.
- **Must not store as shared state:** current context, user parameters, current tenant, or sensitive per-call data.

Do not assign `RepositoryMethodContext.getContext()` to a field on a singleton fragment for reuse. That field could be overwritten concurrently by multiple threads or point to a finished invocation. Use local variables and pass extracted values down to subsequent layers.

Cache keys must reflect all inputs that produce the result. For annotations directly on `Method`, lookup results may depend solely on the method. If rules also depend on the concrete repository or store-level config, include those factors in the key design or scope caches appropriately. When dynamic configuration changes occur, define an invalidation/refresh policy as well.

Caching optimizes application-added parsing; it does not eliminate proxy-level metadata exposure overhead. Do not add caching merely because "reflection seems slow" before seeing it as a meaningful optimization target.

## 10. Evaluating Cost in a Real Project

To evaluate metadata exposure specifically, compare two configurations with an identical call path that does not need to read context: one with exposure off and one with exposure on. Then evaluate the entire fragment feature, including reading context and parsing annotations.

Do not disable metadata on a fragment that requires calling `getContext()` and use the resulting failure as a baseline measurement. Both branches must execute the functional behavior being compared.

A measurement plan can include:

1. Select a representative repository and operation, keeping JVM, data, and concurrency constant.
2. Measure a lightweight call path with a stub backend to observe proxy-level overhead.
3. Re-measure against the real store to understand impact on production-like workloads.
4. Observe throughput, percentile latency, CPU, and allocations rather than average time alone.
5. Separate logging and extraneous work from the measurement, or ensure they are equivalent across both branches.

This is practical guidance, not a benchmark result. You cannot deduce a fixed nanosecond count or percentage regression for a project merely from the presence of a `ThreadLocal`.

## 11. Precondition-Based Troubleshooting

| Symptom | What to Check First |
| --- | --- |
| `getContext()` throws `IllegalStateException` inside fragment | Is the marker on the actually composed implementation; was the factory configured before repository creation? |
| Calling repository works, calling implementation directly fails | Does the direct path bypass the proxy and invocation context? |
| Works synchronously, fails inside executor or callback | Did the read happen after leaving invocation scope or on another thread? |
| Cannot find `@ExportProfile` | Is the annotation directly on the invoked interface method, and does it have runtime retention? |
| Unrelated repositories also pay the cost | Did the post-processor target all factories, or was the marked fragment used more broadly than intended? |
| Export uses wrong profile with multiple repositories | Was metadata stored in a shared field or keyed without the repository? |

Do not catch every `IllegalStateException` and silently fall back to a default profile. If metadata is mandatory, missing context or configuration must fail clearly; if optional, design a context-independent path with explicitly documented behavior.

For the example in section 6, a subsequent integration verification suite can test: calling through the proxy reads the right profile; missing annotation reports an error; calling the fragment directly outside context reports an error; the backend receives the exact profile string without needing to read context. These scenarios verify usage contracts, not performance evaluation.

## 12. Rules of Thumb for Adoption

Choose constructors or static configuration when information is known upfront and does not vary per call. Choose the marker on a fragment when metadata needs belong to that fragment; use conditional factory configuration when the application needs to govern enablement scope at the infrastructure layer.

During repository execution, read context at the needed point and convert it into small, well-defined data. Keep backends and downstream processing dependent on explicit parameters. For async, reactive, or deferred results, design explicit data handoff instead of relying on incidental thread-bound context.

The decision to enable `exposeMetadata` should be tied to a concrete repository extension need, a well-defined proxy scope, and an appropriate verification plan. That way the application leverages Spring Data Commons metadata while preserving invocation boundaries and each data store's distinct capabilities.
