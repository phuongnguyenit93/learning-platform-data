# Repository Invocation Metadata Cost and Scope of Enabling `exposeMetadata`

## 1. The Metadata Under Discussion Is Per-Invocation Metadata

In the **Performance** chapter of the **SPRING_DATA_COMMONS** module, `exposeMetadata` is an option for code that needs to know which repository and method are currently being invoked. It is not a master switch toggling all Spring Data metadata on or off.

For example, a fragment shared across multiple repositories might need to know:

- What the current repository interface is.
- What domain type the repository manages.
- Which method on the repository interface is executing.

That information is useful for a shared extension, yet making it available on the call path has a cost. The right approach is to identify where invocation metadata is genuinely needed, restrict which repositories enable it, and measure the associated cost.

There is no fixed number such as "enabling metadata always adds 5% overhead." The difference depends on version, proxy structure, JDK, workload, and the rest of the work inside each call.

API examples in this lesson are checked against **Spring Data Commons 3.5.0**; this feature has been available since the 3.4 line. When using a different version, verify the API and factory mechanism of that version.

## 2. Distinguish Metadata Layers

| Information Layer | Examples | Same as `exposeMetadata`? |
| --- | --- | --- |
| Repository interface metadata | Domain type, ID type, repository interface | No; this is structural repository information |
| Mapping metadata | `PersistentEntity`, properties, converters, relationships | No; required by each store's mapping |
| Query metadata | Query methods, parameters, result types | No; required by the module's query mechanism |
| Current invocation context | Which repository and which method are being called | This is the scope under discussion |
| Business metadata | Auditing actor, created/modified timestamps, entity state | Not automatically created or optimized by this flag |

`RepositoryMetadata` describes the repository interface, such as domain type and ID type. [RepositoryMetadata API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMetadata.html).

`MappingContext` manages `PersistentEntity`/`PersistentProperty` information for mapping. Turning off invocation exposure does not remove the need for those mapping structures. [MappingContext API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/context/MappingContext.html).

Therefore, do not expect `setExposeMetadata(false)` to stop derived queries, projections, or auditing from using the metadata they require. Nor should you enable this flag merely because a repository uses `Pageable`, `Sort`, or projections.

## 3. What Does `RepositoryMethodContext` Provide?

In the 3.5.0 API, code executing within a repository invocation with appropriate exposure can use:

~~~java
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.core.RepositoryMethodContext;

RepositoryMethodContext context = RepositoryMethodContext.getContext();
RepositoryMetadata repository = context.getMetadata();

Class<?> repositoryType = repository.getRepositoryInterface();
Class<?> domainType = repository.getDomainType();
String methodName = context.getMethod().getName();
~~~

`getMethod()` represents the method invoked on the repository interface, not necessarily the underlying fragment implementation method. `getContext()` requires a valid invocation context; if none exists, the API throws `IllegalStateException` instead of returning null. [RepositoryMethodContext API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMethodContext.html).

The accessor name in the code here is `getMetadata()`, matching the [Spring Data Commons 3.5.0 API source](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/repository/core/RepositoryMethodContext.java). Do not infer method names from a snippet belonging to a different version.

### 3.1. Context Is Not a Registry Usable Everywhere

Do not call `RepositoryMethodContext.getContext()` inside a bean constructor expecting to discover which repository will later use that bean. At constructor execution time, no corresponding repository invocation exists.

Similarly, a service that has finished calling a repository cannot continue using that context as long-lived request state.

The context belongs to an operation inside the managed invocation scope. If data is already known at initialization time, an explicit dependency or configuration is usually clearer than retrieving it from ambient context.

## 4. Where Is the Added Cost Incurred?

`setExposeMetadata` defaults to `false` to avoid unnecessary extra interception. It instructs the repository factory to make invocation metadata available via a `ThreadLocal` mechanism backing `RepositoryMethodContext`. [RepositoryFactoryBeanSupport API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryFactoryBeanSupport.html).

In the 3.5.0 mechanism, the call path can be visualized as:

~~~text
Caller
    -> repository proxy
    -> exposure advice
       - prepare context for current method
       - bind context to thread scope
    -> advice/query/fragment to execute
    -> restore previous context when leaving the call
    -> return result or propagate exception
~~~

The 3.5.0 factory code adds advice for metadata and invocation exposure; the interceptor sets the context and restores the previous context in a `finally` block. This is an implementation detail of the surveyed version, not a fixed contract on allocation counts or nanosecond timing. [RepositoryFactorySupport 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/repository/core/support/RepositoryFactorySupport.java).

Cost categories to consider:

| Category | What to Measure |
| --- | --- |
| Dispatch/interception | Extra work in the advice chain |
| Context binding | Reading, setting, and restoring invocation state |
| Actual allocations | Objects surviving JIT optimization and allocated bytes |
| Metadata-consuming logic | Registry lookups, reading annotations, selecting converters, or building descriptors |
| Additional observability | Logging, metrics, or tracing added by the extension itself |

Exposure cost and application metadata-processing cost are two different parts. If a fragment both reads the context and logs extensively, the measured difference cannot be attributed entirely to the exposure flag.

### 4.1. Do Not Confuse This with Re-Analyzing the Entire Repository Every Time

Exposure does not mean every call re-scans all entities, re-parses all generic types, and recreates all query methods from scratch.

Conversely, Spring Data already having structural repository metadata does not make per-call context-binding overhead disappear. These are two separate stages to distinguish when measuring startup versus steady state.

### 4.2. Call Volume Determines Impact

You can use an estimation model:

~~~text
Added CPU time per second
    ≈ sum over repository i:
      calls/sec to i × added CPU time/call

Added allocation per second
    ≈ sum over repository i:
      calls/sec to i × added allocated bytes/call
~~~

This is an analytical model, not measured data. It helps identify when a very high-frequency repository warrants separate scrutiny, even if the per-call increment is small.

End-to-end request latency also includes database, network, transaction, mapping, and business code. A small CPU increase on the proxy path does not translate directly into the same percentage increase in p99 latency.

## 5. Enable via Fragment Marker When the Fragment Actually Needs Context

One way to declare the requirement is having the **fragment implementation** implement `RepositoryMetadataAccess`.

~~~java
public record InvocationSummary(
    Class<?> repositoryType,
    Class<?> domainType,
    String methodName
) {
}
~~~

~~~java
public interface InvocationInspection {
    InvocationSummary describeInvocation();
}
~~~

~~~java
import org.springframework.data.repository.core.RepositoryMethodContext;
import org.springframework.data.repository.core.support.RepositoryMetadataAccess;

public class InvocationInspectionImpl
        implements InvocationInspection, RepositoryMetadataAccess {

    @Override
    public InvocationSummary describeInvocation() {
        RepositoryMethodContext context =
            RepositoryMethodContext.getContext();

        return new InvocationSummary(
            context.getMetadata().getRepositoryInterface(),
            context.getMetadata().getDomainType(),
            context.getMethod().getName()
        );
    }
}
~~~

An application repository can compose this fragment:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface CatalogRepository
        extends CrudRepository<CatalogItem, Long>,
                InvocationInspection {
}
~~~

Here, `CatalogItem` is an application domain type requiring mapping suitable for the actual store module. The illustrative snippets are placed in separate Java files when implemented; the fragment must sit within proper repository discovery/wiring scope.

The marker expresses the metadata requirement on the implementation. It does not require a configuration method on the business interface. By design, the marker applies to the repository composition containing that fragment; place it on the implementation rather than the fragment interface. [RepositoryMetadataAccess API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryMetadataAccess.html).

### 5.1. The Effective Scope Is the Repository Proxy

Suppose:

~~~text
CatalogRepository -> InvocationInspectionImpl has marker
StockRepository   -> no fragment needing metadata
OrderRepository   -> no fragment needing metadata
~~~

With other configuration not expanding exposure:

- `CatalogRepository` has exposure enabled because its composition includes a requesting fragment.
- `StockRepository` and `OrderRepository` are not automatically enabled merely by sharing the same application context.
- Regular methods passing through `CatalogRepository`'s advice chain also pay the corresponding exposure work.

Do not interpret the marker as "only the `describeInvocation` method pays metadata overhead." It causes the repository proxy to be configured with exposure; the scope is narrowed at the repository level, not a per-method filter.

If the fragment is attached to a base interface inherited by hundreds of repositories, the scope may be wider than intended. Inspect the composition of actual repositories.

## 6. Selectively Enable with a `BeanPostProcessor`

When application policy wants to target a specific group of repositories, `exposeMetadata` can be set on the factory bean before initialization.

This is an **alternative** to letting the fragment marker dictate scope; there is no need to stack both if they serve the same requirement.

Example using an application-defined marker:

~~~java
public interface NeedsInvocationMetadata {
}
~~~

This marker is an application repository-group tag, not Spring Data's `RepositoryMetadataAccess`. A repository interface in the target group can declare:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface CatalogRepository
        extends CrudRepository<CatalogItem, Long>,
                InvocationInspection,
                NeedsInvocationMetadata {
}
~~~

In this approach, the fragment implementation may implement only `InvocationInspection`; enabling is handled by the following configuration:

~~~java
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.repository.core.support.RepositoryFactoryBeanSupport;

@Configuration(proxyBeanMethods = false)
public class InvocationMetadataConfiguration {

    @Bean
    static BeanPostProcessor selectedRepositoryMetadataExposure() {
        return new BeanPostProcessor() {

            @Override
            public Object postProcessBeforeInitialization(
                    Object bean, String beanName) {

                if (bean instanceof RepositoryFactoryBeanSupport<?, ?, ?>
                        factoryBean) {

                    Class<?> repositoryType = factoryBean.getObjectType();

                    if (repositoryType != null
                            && NeedsInvocationMetadata.class
                                .isAssignableFrom(repositoryType)) {
                        factoryBean.setExposeMetadata(true);
                    }
                }

                return bean;
            }
        };
    }
}
~~~

The selection check uses the repository interface, not whatever class name the proxy object happens to have. `getObjectType()` on the 3.5.0 factory bean returns the repository interface; setting the flag must happen before the factory builds the proxy. [RepositoryFactoryBeanSupport 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/repository/core/support/RepositoryFactoryBeanSupport.java).

The configuration returns the bean unchanged and enables only the selected group. It does not force `false` on all other factories, because those factories might already need exposure from another extension.

### 6.1. Why Not Copy a Post-Processor That Enables It for Every Repository?

A condition checking only:

~~~java
if (bean instanceof RepositoryFactoryBeanSupport<?, ?, ?> factoryBean) {
    factoryBean.setExposeMetadata(true);
}
~~~

will enable it for every matching factory bean passing through the post-processor. In an application with multiple Spring Data modules, that can cover many repository groups.

The Spring Data documentation also notes limiting it by use case rather than copying a global-enable configuration. [Repository metadata exposure guide](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html).

If only one repository group needs an extension relying on method context, the remaining groups gain no direct benefit from this exposure. A shared library in particular must avoid silently widening the scope.

### 6.2. This Is a Proxy-Creation-Time Configuration

Do not treat `setExposeMetadata` as a per-request hot toggle. Once a proxy has been created, flipping the flag on a factory object does not automatically rebuild the existing proxy's advice chain.

Choose the policy during initialization and test the resulting configuration. To change scope between deployment versions, update the composition or corresponding repository-creation configuration.

## 7. A `false` Flag Does Not Override a Marker-Driven Requirement

This is an important point when narrowing scope.

In the factory mechanism under examination, exposure can come from two sources:

~~~text
exposeMetadata flag is enabled
    OR
composition contains a fragment implementation requiring metadata
~~~

Therefore:

| Explicit Flag | Has Fragment Implementing `RepositoryMetadataAccess` | Exposure Outcome |
| --- | --- | --- |
| `false` | No | Not enabled by these two mechanisms |
| `true` | No | Enabled |
| `false` | Yes | Enabled |
| `true` | Yes | Enabled |

The Factory API documents both the flag mechanism and the composition marker mechanism. Do not treat `false` as an absolute override suppressing fragment requirements. [RepositoryFactorySupport API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryFactorySupport.html).

If a repository should no longer need exposure, locate the source of the requirement:

- Which post-processor enabled the flag?
- Does the repository inherit a fragment requiring the marker?
- Is a shared library contributing a fragment to the composition?
- Is another factory configuration changing the policy?

Merely adding `setExposeMetadata(false)` elsewhere may fail to achieve the goal while making configuration harder to follow.

### 7.1. Markers Should Not Spread Unintentionally Across All Base Repositories

Suppose only a search module needs context, yet the team adds the metadata-requiring fragment to a shared base interface:

~~~text
BaseBusinessRepository
    -> SearchDiagnostics requiring metadata
        -> ProductRepository
        -> OrderRepository
        -> StockRepository
        -> ...
~~~

Now every repository in the hierarchy may fall under exposure scope, even though most do not use diagnostics.

Consider splitting the base interface or attaching the fragment only to the group that genuinely needs it. Splitting must preserve the business API and be checked by actual composition, not merely package names.

If a repository's workload mixes high-frequency CRUD with a rarely used extension, you can evaluate a separate collaborator structure for the extension. Do not split repositories automatically just to dodge an unmeasured cost; weigh wiring, transactions, and design readability.

## 8. Preserve Proper Context Scoping During Nested Calls

Context is bound to the current execution thread in the examined mechanism. When entering a nested call and returning, restoring the previous context is necessary. [RepositoryMethodContextHolder API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMethodContextHolder.html).

Example:

~~~text
Repository A currently holds context A
    -> calls Repository B with exposure
       -> inside B, sees context B
    -> returns to A
       -> continues seeing context A
    -> exits outermost call
       -> does not retain context A for subsequent work
~~~

Do not manually set or clear the framework holder in business code to "reduce cost." Clearing in the wrong place can break the enclosing call's context.

### 8.1. A Read That Does Not Throw Does Not Prove You See the Right Repository

There is an easy-to-miss scenario: A with exposure calls B without exposure on the same thread. If B reads ambient context without having its own guaranteed scope, it may encounter the context still active from A.

Therefore, do not use the rule "if `getContext` does not throw, it must be the current repository's metadata." When building an extension, verify expected repository/method identity in nested cases.

For configurations without exposure enabled, the API provides no consistent context-access guarantee. Do not rely on an accidentally succeeding test to omit declaring the requirement.

### 8.2. Do Not Store Invocation Context in a Singleton Field

Avoid designs like:

~~~java
// Per-invocation state should not become a shared bean field.
private RepositoryMethodContext lastInvocation;
~~~

Two concurrent calls may belong to two different repositories. A shared field both corrupts identity and unnecessarily extends data lifetime.

If data must be passed onward, create an immutable snapshot containing strictly the needed values, such as repository interface, domain type, and `Method` or method name. That snapshot must travel with the corresponding work.

## 9. Reactive, Coroutines, and Asynchronous Boundaries

ThreadLocal-based exposure is not a guarantee of context propagation across every scheduler, executor, or suspend/resume point. A common bug is reading context too late:

~~~java
import org.springframework.data.repository.core.RepositoryMethodContext;
import reactor.core.publisher.Mono;

// Do not assume the supplier runs inside the same repository call scope.
Mono<RepositoryMethodContext> delayed =
    Mono.fromSupplier(RepositoryMethodContext::getContext);
~~~

A publisher may be subscribed to after the repository method has returned or on a different thread. Having a reactive transaction context does not mean `RepositoryMethodContext` is automatically propagated the same way.

A clearer approach is extracting the needed values **while inside a valid scope**, then passing a snapshot:

~~~java
import org.springframework.data.repository.core.RepositoryMethodContext;
import reactor.core.publisher.Mono;

public Mono<InvocationSummary> describeReactiveInvocation() {
    RepositoryMethodContext current =
        RepositoryMethodContext.getContext();

    InvocationSummary snapshot = new InvocationSummary(
        current.getMetadata().getRepositoryInterface(),
        current.getMetadata().getDomainType(),
        current.getMethod().getName()
    );

    return Mono.just(snapshot);
}
~~~

This method illustrates an implementation piece intended to be called within a valid repository context. It does not enable exposure on its own and is not a complete reactive repository setup.

If actual work must run asynchronously, pass the snapshot as an argument or via an explicitly designed application context mechanism. Do not keep the entire holder as a global variable, and do not call the ambient context API again from a callback simply because the callback was created inside a fragment.

With coroutines, also check when context is read when suspension or dispatcher switches occur. The `suspend` keyword does not create a new ThreadLocal guarantee for this extension.

## 10. Isolate the Exposure Overhead with a Narrow Benchmark

There are two distinct measurement questions:

1. How much does the exposure configuration change the proxy call path when there is no store I/O?
2. How does changing exposure scope affect a real workload?

The first fits a controlled microbenchmark. The second requires an application benchmark against the corresponding store and load.

JMH is a tool built for JVM benchmarking. It does not turn a misguided workload into a representative application, yet it supports setting up measurements far better than a naive timing loop. [OpenJDK JMH project](https://github.com/openjdk/jmh).

### 10.1. A Core Benchmark Without Database Access

The following example uses Spring Data Commons 3.5.0 APIs and JMH. It creates a repository proxy with a simple target to observe the increment from enabling exposure.

The target does not read context, does not implement `RepositoryMetadataAccess`, and does not access a store. Thus, the two cases differ only by the factory flag configuration.

~~~java
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

import org.springframework.data.repository.Repository;
import org.springframework.data.repository.core.EntityInformation;
import org.springframework.data.repository.core.RepositoryInformation;
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.core.support.RepositoryFactorySupport;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(3)
public class MetadataExposureBenchmark {

    @Param({"false", "true"})
    public boolean exposeMetadata;

    private BenchRepository repository;
    private int input;

    @Setup(Level.Trial)
    public void setup() {
        BenchFactory factory = new BenchFactory();
        factory.setBeanClassLoader(
            MetadataExposureBenchmark.class.getClassLoader()
        );
        factory.setExposeMetadata(exposeMetadata);

        repository = factory.getRepository(BenchRepository.class);
    }

    @Benchmark
    public int repositoryCall() {
        return repository.touch(++input);
    }

    public record BenchEntity(Long id) {
    }

    public interface BenchRepository
            extends Repository<BenchEntity, Long> {
        int touch(int value);
    }

    public static class BenchTarget {
        public int touch(int value) {
            return value + 1;
        }
    }

    private static class BenchFactory
            extends RepositoryFactorySupport {

        @Override
        public <T, ID> EntityInformation<T, ID> getEntityInformation(
                Class<T> domainClass) {
            throw new UnsupportedOperationException(
                "This benchmark does not use persistence"
            );
        }

        @Override
        protected Object getTargetRepository(
                RepositoryInformation information) {
            return new BenchTarget();
        }

        @Override
        protected Class<?> getRepositoryBaseClass(
                RepositoryMetadata metadata) {
            return BenchTarget.class;
        }
    }
}
~~~

This is a benchmark fixture, not a factory for production repositories. It intentionally has only a simple target method and provides no persistence functionality.

Configure JMH dependencies and annotation processing before running. This article does not include pre-run benchmark numbers.

### 10.2. What Does This Benchmark Measure and Not Measure?

| Measured by Design | Not Measured Automatically |
| --- | --- |
| Proxy-path difference when flag is false/true on the fixture | Database, network, and driver latency |
| Warmed-up runtime cost of a simple target | Full application context startup |
| Actual allocations if collected with an appropriate profiler | Fixed object sizes across all JDKs |
| Combined effect of the altered advice chain | An isolated `ThreadLocal` operation in a different environment |
| A baseline for version/configuration comparison | Production end-to-end p99 or throughput |

Do not attach a marker-bearing fragment to both cases and then assume `@Param false` is an exposure-off baseline. Per the table in Section 7, both may still have exposure enabled.

Similarly, do not let the false case's target read context and throw exceptions while true runs normally. At that point the two workloads are no longer equivalent.

### 10.3. Avoid Basic Measurement Pitfalls

- Create the factory and proxy in setup rather than per operation when measuring steady state.
- Keep the same target, inputs, and call path for both configurations.
- Return or consume results to curb dead-code elimination.
- Warm up before the measurement collection phase.
- Use multiple forks and inspect run-to-run variance.
- Separate profiler-attached runs from the baseline when the profiler adds significant noise.
- Do not enable per-call logging in one configuration and disable it in the other.

Consuming results and the impact of JVM optimizations are illustrated in the [JMH dead-code elimination sample](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java); how forks help isolate JVM profile interference is explained in the [JMH forking sample](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_12_Forking.java).

A difference smaller than measurement noise is not enough to claim an improvement. Nor should you conclude that because a microbenchmark shows no clear gap, every high-frequency workload is unaffected.

## 11. Measure Impact in a Real Workload

After the narrow benchmark, test the same workload on the target application configuration.

A useful comparison is:

| Configuration | Repositories with Context-Needing Extension | Remaining Repositories |
| --- | --- | --- |
| Selectively enabled | Enabled | Keep default if no other need |
| Globally enabled | Enabled | Enabled |

These two configurations preserve extension functionality while varying exposure scope. This is a more meaningful comparison than turning everything off and letting the context-needing extension fail.

If you want a "no exposure anywhere" case, use a workload that does not need context or one migrated to an explicit parameter-passing design with equivalent functionality. A fast run obtained by skipping work is not an equivalent optimization.

### 11.1. Metrics Worth Recording

| Metric | Question Supported |
| --- | --- |
| Call count per repository | Which scope is impacted most? |
| CPU and allocation per operation | Is there increased JVM-side cost? |
| Throughput at identical load | How much work does the system handle? |
| P50/P95/P99 latency | How does request latency change? |
| Query count and store time | Do both cases perform the same persistence work? |
| Error/timeout rate | Is performance traded off against errors or missing results? |
| GC and memory | Does higher allocation bring collection pressure? |

Repository call counts are not identical to store query counts. A method returning `Page` may require extra counting work; a fragment call may perform multiple operations. Record the two quantities separately rather than substituting one for the other.

For reactive/coroutine tasks, measure through the actual work-completion point. Measuring only `Mono`/`Flux`/`Flow` creation omits store execution and mapping that occur afterward.

### 11.2. Keep Comparison Conditions Stable

Control factors that can overshadow what is being measured:

- Same dataset, parameter distribution, and mix of repository call types.
- Same schema/indexes and query plans within reasonable bounds.
- Same cache state or an explicit warm-up policy.
- Same connection pool, concurrency, and load level.
- Same logging/tracing level and non-exposure interceptors.
- Same return types, consumed item counts, and business logic.

If the "selective" configuration also shrinks page size or drops a count query, the difference is no longer the isolated impact of metadata exposure.

In I/O-dominated workloads, proxy differences may be hard to observe in latency. Even then you can inspect CPU/allocation at sufficient load, while not attributing every small shift to exposure without supporting measurement data.

### 11.3. Interpret Results in Practical Terms

A measurement report should state:

~~~text
Spring Data/JDK version:
Scope of repositories enabled:
Enabling source: marker or factory configuration:
Workload and dataset:
Concurrency level:
Warm-up and measurement window:
Latency/throughput/error:
CPU and allocation:
Variance across runs:
Conclusion within measured scope:
~~~

This is information needed for interpretation, not a requirement to create an extra config file in the application.

Do not convert microbenchmark nanoseconds directly into a request improvement percentage. Nor should you treat results on an I/O-free target as evidence of query duration or database capacity.

## 12. Reduce Metadata Demand Instead of Only Trying to Flip Flags Off

Sometimes the better solution is making the extension rely less on ambient context.

### 12.1. Pass Fixed Information via Dependencies

If a collaborator works only with `CatalogItem`, the domain type is already known by design. There is no need to query context every call just to rediscover that class.

You can pass the domain type or target configuration via constructor, or bind a dedicated collaborator per repository. If doing so, wire instances with proper scoping; do not assume Spring automatically creates a separate bean per generic argument merely because a constructor accepts `Class<T>`.

This is a trade-off between generality and explicitness. An extension genuinely reused across many repositories may still need context; do not sacrifice reusability just to avoid a negligible cost.

### 12.2. Separate Structural Info from Per-Call Changing Data

| Data Kind | Handling Possibility |
| --- | --- |
| Repository interface, domain type, `Method` | Can serve as keys for structural analysis |
| Result of parsing fixed annotations | Can be cached if semantics do not change |
| Tenant, actor, locale, query parameters | Must travel with the current call |
| Target index/collection changing at runtime | Do not cache by domain class alone if key is incomplete |
| Dynamic projection type passed via argument | Do not infer from `Method` alone when dependent on arguments |

A cache keyed only by domain type can be wrong if two repositories share a domain type yet differ in store, target, or dispatch policy. Choose cache keys covering every factor that affects the result.

Do not hold onto a `RepositoryMethodContext` read on the first call and reuse it across all subsequent calls. Cache only structural analysis results with well-defined scope.

### 12.3. Lookup Caching Does Not Eliminate Exposure Cost

If an extension caches annotation-analysis results, application-side processing can drop. Yet the proxy still performs the exposure work as long as the configuration remains enabled.

Therefore, measure separately:

~~~text
Cost of enabling context on proxy
    +
Cost of reading info from context
    +
Cost of application processing/caching info
~~~

Do not label the sum of all three parts "ThreadLocal cost" and optimize in the wrong place.

### 12.4. Domain Class Does Not Automatically Give Exact Resource Names

A fragment may use domain type as a key to pick a search index, collection, or table. However, class names do not automatically equal physical resource names across all modules.

If an extension needs target names, use a registry or store-appropriate mapping configuration. Avoid taking the simple class name and lowercasing it as a global rule without verification.

`exposeMetadata` only supplies invocation information to extensions. It does not guarantee correct routing, create indexes, or replace each datastore's mapping rules.

## 13. Verify Correct Configuration Before Interpreting Performance

You do not need a benchmark to spot an improperly scoped configuration. Before measuring, have appropriate functional checks in place:

| Scenario | What to Observe |
| --- | --- |
| Fragment with marker | Context inside the fragment describes the right repository and method |
| Repository selected via app marker/BPP | Only the selected group receives the corresponding explicit policy |
| Repository not needing context | CRUD/query functions remain intact |
| Two repositories sharing a fragment | Each call receives its own repository/domain |
| Nested calls | Outer call's context is restored after inner call |
| Fragment throws exception | Context does not leak into subsequent work |
| Code running after leaving proxy | Does not rely on context of an already-finished call |
| Reactive/executor callback | Does not assume ambient context propagates automatically across boundaries |
| Same domain across two store groups | Registry/cache does not mix target configurations |

When verifying a method, check proper identity/signature rather than name alone. Overloaded repository methods can share a name while differing in parameters.

A test calling `new InvocationInspectionImpl().describeInvocation()` directly will bypass the repository proxy. Its lack of context does not prove the repository marker is misconfigured; the test bypassed the very infrastructure under verification.

Similarly, testing a helper directly with a pre-built `InvocationSummary` can verify helper logic, but does not verify exposure on the repository proxy.

### 13.1. Do Not Let a Global Test Configuration Mask Bugs

If tests use a post-processor enabling exposure for all repositories, the extension may pass even when production forgot to declare the marker or selection condition.

Therefore, scope-verification tests must apply the policy matching deployment, rather than silently adding a broader configuration to make failures go away.

If a performance baseline declares the flag `false` while the composition contains a marker, fix the fixture before reading measurements. Never doctor numbers or label a baseline "off" when the actual call path still had it enabled.

## 14. Common Mistakes When Optimizing `exposeMetadata`

| Symptom or Decision | Issue to Examine | How to Handle |
| --- | --- | --- |
| Enabled for every factory in a shared library | Scope exceeds extension's use case | Target compositions or repository groups with the need |
| Flag turned off yet proxy still exposes | Marker or another config still requests it | Identify all enabling sources |
| Assuming only fragment methods pay the cost | Exposure is installed on the proxy | Evaluate the entire workload passing through that proxy |
| `getContext` fails in constructor | No repository invocation exists yet | Use explicit dependencies at initialization |
| `getContext` works intermittently in callbacks | Reading out of scope or across thread switches | Capture valid snapshot and pass with work |
| B's context describes A | Ambient context from enclosing call | Check B's scope and context identity |
| Enabling metadata to fix slow queries | Flag does not alter query plans | Measure queries, indexes, mapping, and round trips separately |
| `false`/`true` benchmarks look identical | Both may be enabled via marker | Check fixture composition |
| `true` benchmark slow due to logging | Multiple factors changed at once | Keep workloads equivalent; isolate extension logic |
| Storing context in a singleton field | Per-call state becomes shared | Use local variables/snapshots per task |

Do not use metadata optimization as an excuse to drop necessary abstractions like projections, pagination, or auditing. Separate which cost genuinely belongs to exposure and which belongs to required application work.

If the main bottleneck is an expensive count query or loading too many entities, changing exposure scope does not replace solving that bottleneck. Conversely, slow queries do not justify enabling an unnecessary interceptor on every repository.

## 15. Self-Check Questions

1. How does `exposeMetadata` differ from mapping metadata and query metadata?
2. Why does the `false` default not mean Spring Data needs no metadata to run repositories?
3. Where should `RepositoryMetadataAccess` be placed, and what is its actual enabling scope?
4. Why can a CRUD method that never reads context still pay exposure overhead on an enabled proxy?
5. Does `setExposeMetadata(false)` turn off a requirement created by a fragment marker?
6. Why does a post-processor need repository selection conditions instead of checking only the factory bean type?
7. What does a `getContext` call that succeeds without throwing during nested calls fail to prove?
8. When returning `Mono`/`Flux` or switching dispatchers, why must context-reading timing be re-evaluated?
9. Which benchmark helps isolate proxy-path overhead from store I/O, and what does it not prove?
10. Which enabling sources must a non-exposure baseline verify?
11. When is caching by domain class insufficient for an extension?
12. Which factors must be held equivalent when comparing selective versus global enabling scope?

The decision to enable `exposeMetadata` should come from an extension's actual need, bounded by repository composition or an explicit factory selection policy. Measuring the proxy path and realistic workloads separately, while preserving context lifecycle, allows evaluating cost without breaking repository functionality.
