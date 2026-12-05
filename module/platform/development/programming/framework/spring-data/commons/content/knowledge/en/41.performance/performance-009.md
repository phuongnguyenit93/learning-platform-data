# Measuring Repository Initialization, Parser, and Metadata Time

## Objectives and Scope

The startup time of a Spring Data application is not just the time to create repository proxies. It can also include class loading, configuration scanning, mapping initialization, store infrastructure creation, backend connections, and validating query methods.

When an application starts up slowly, the question "how long do repositories take?" must be broken down into concrete measurement scopes.

After this lesson, you can:

- Distinguish full application startup, repository initialization, and first invocation.
- Identify the role of the derived query parser and the different types of metadata.
- Choose observation tools suited to each scope.
- Design microbenchmarks for `PartTree` and `RepositoryMetadata`.
- Avoid mistaking warm caches, JIT compilation, or store access time for parser cost.
- Propose changes grounded in measurements rather than inferring from repository counts.

This lesson sits within Spring Data Commons. JPA or Spring Boot examples only illustrate integration; exact query-creation and mapping timing depend on the actual module, version, and configuration.

## 1. Separate Scopes Before Starting the Clock

| Scope | Measurement Question | Work That May Sit Inside Scope |
|---|---|---|
| Process startup | How long from OS process launch until the chosen milestone? | JVM startup, class loading, framework, store infrastructure |
| Application context | How long does context refresh take? | Bean creation, dependencies, callbacks, and context lifecycle work |
| Repository initialization | When is a configured group of repositories ready? | Factories, metadata, proxies, fragments, and query lookup |
| First use | How long does the first request using a repository take? | Deferred work, first query, connections, and I/O |
| Parser in isolation | How long does building a derived query model for a method name take? | `PartTree`, property path parsing, and predicate structure |
| Metadata in isolation | How long does inspecting an interface or domain model take? | Generic types, repository info, or mapping depending on metadata type |
| Steady state | What do subsequent calls cost? | Caches, JIT-compiled code, active connection pool |

Some scopes nest or can execute in parallel. Do not sum sub-timings mechanically and treat that sum as total startup.

For example:

```text
slow startup
    |
    +-- EntityManagerFactory takes long to initialize
    |
    +-- repository depends on EntityManagerFactory
```

A repository-creation span may include time spent waiting on dependencies. That does not prove the repository parser is consuming CPU throughout that entire interval.

## 2. Understand the Initialization Path Conceptually

A common path:

```text
Read configuration and scan repository interfaces
    |
Identify store module and domain types
    |
Initialize required store infrastructure
    |
Create repository factories, metadata, and related components
    |
Compose base implementation, fragments, and proxy
    |
Look up or prepare query methods per module strategy
    |
Repository is used
```

This is a model for asking questions, not a mandatory sequence for every implementation.

Some steps may:

- Run eagerly during context creation.
- Occur only when a bean is requested.
- Be deferred until a method is invoked.
- Reuse cached results.
- Run after store infrastructure is initialized asynchronously.

Therefore, observe the actual lifecycle of the application under measurement. Do not assume every derived query is re-parsed on every request, or that all metadata is created strictly once per process.

## 3. What Does the Parser Do and Not Do?

For derived queries:

```java
findByEmail
findByAddress_CityAndActiveTrueOrderByIdDesc
findTop20ByActiveTrueOrderByIdDesc
```

Commons provides abstractions to support method-name parsing, where `PartTree` represents structures such as:

- The query subject.
- Predicate parts and operators.
- Property paths.
- Limit or distinct information where syntax supports it.
- Static sorting in the method name.

The parser result is not the whole work of executing a query.

The store module still must translate that meaning into a backend-appropriate query, map parameters, and map result types.

```text
Method name
    -> PartTree model
    -> store module query
    -> driver/backend execution
    -> result mapping
```

Measuring `new PartTree(...)` does not measure:

- Spring context initialization.
- Building a complete repository proxy.
- Connection pool initialization.
- Generating SQL or backend queries for every module.
- Query execution.
- Projections, serialization, or output I/O.

If a method uses a declared query, named query, or custom fragment, the query-preparation path can differ from a derived query. Do not lump all query lookup costs into `PartTree` cost.

## 4. Metadata Is Not a Single Kind of Data

| Information Kind | Example Questions |
|---|---|
| `RepositoryMetadata` | What is the domain type? What is the ID type? Which repository interface is being described? |
| `RepositoryInformation` | Which methods belong to the repository and how do they relate to implementations? |
| Query method metadata | What are the return type, special parameters, projection, or method annotations? |
| Persistent entity/property metadata | Which properties does the domain have? How are ID, version, auditing, and mapping defined? |
| Store-specific metadata | Which table, collection, or storage mechanism is the entity bound to? |

These information layers are related but not interchangeable.

For example, obtaining `RepositoryMetadata` to learn `Customer` and `Long` is not equivalent to having built the entire JPA mapping for `Customer`.

Similarly, identifying an auditing property in mapping metadata does not mean the application has invoked the auditor, recorded a timestamp, or performed a save.

When reporting measurements, use specific enough labels:

```text
Time to build RepositoryMetadata for one interface
```

is more accurate than:

```text
Time to initialize all Spring Data metadata
```

## 5. Measuring a Startup Milestone in an Application

You can start with an explicit milestone in Spring Boot:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.ApplicationListener;

public class Application {

    public static void main(String[] args) {
        long startedAt = System.nanoTime();

        SpringApplication application =
                new SpringApplication(ApplicationConfiguration.class);

        application.addListeners(
                (ApplicationListener<ApplicationReadyEvent>) event -> {
                    long elapsed = System.nanoTime() - startedAt;

                    System.out.printf(
                            "startup.ready.ms=%.3f%n",
                            elapsed / 1_000_000.0);
                });

        application.run(args);
    }
}
```

This snippet assumes `ApplicationConfiguration` is an existing application configuration.

This measurement means:

> Time from that point in `main` until the listener receives `ApplicationReadyEvent`.

It does not include the full JVM launch time before entering `main`. Nor does it prove every lazy repository or every query path has been exercised.

When running an application with multiple contexts or events, ensure the listener records only the milestone belonging to the application under measurement.

Use `System.nanoTime()` to measure intervals within the same process. Do not subtract timestamps from multiple machines and assume that gives accurate processing duration.

### When an External Process Milestone Is Needed

A test harness can measure from process creation until readiness per contract is met. When doing so, document clearly:

- What defines readiness.
- Whether waiting on a backend or seed data is included.
- Whether container startup and image pull time are included.
- Whether any health-check request accidentally warms up repositories before readiness is recorded.

An external process milestone and `ApplicationReadyEvent` answer two different questions.

## 6. Observing Startup with `ApplicationStartup`

Spring Framework provides a mechanism to record startup steps. In Spring Boot, one option for capturing a timeline is `BufferingApplicationStartup`.

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

public class Application {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(ApplicationConfiguration.class);

        application.setApplicationStartup(
                new BufferingApplicationStartup(4096));

        application.run(args);
    }
}
```

The number 4096 is an illustrative buffer capacity. Choose a value suited to the application's step count and check whether events are dropped due to buffer limits.

If the application includes Spring Boot Actuator, its startup endpoint can be used when configured and accessed under the project's governance policy. Setting `ApplicationStartup` alone does not automatically enable observation endpoints.

When reading the timeline, distinguish:

- Steps creating repository beans.
- Steps creating repository dependencies.
- Wait time.
- Parent step duration versus child step duration.
- Overlapping steps due to parallel execution.

Step names and granularity depend on the version and instrumented components. Do not assume the timeline always has a separate step for every `PartTree` created.

A long step is only a starting point for investigation. To conclude CPU sits in the parser, you need supporting evidence such as stack profiles or an appropriately scoped benchmark.

## 7. Using JFR to Understand CPU, Allocation, and Wait Time

Java Flight Recorder can help distinguish:

- CPU actually spent parsing metadata.
- Class loading and initialization.
- Allocation and garbage collection.
- Lock or thread wait times.
- I/O activity captured by the recording.
- Integration with startup steps when using compatible instrumentation.

Spring offers `FlightRecorderApplicationStartup` for recording startup via JFR. This is a different `ApplicationStartup` option from the buffering example; choose and configure it according to measurement goals.

An illustrative command when the environment has a supporting JDK:

```text
java -XX:StartFlightRecording=filename=repository-startup.jfr,settings=profile,dumponexit=true -jar application.jar
```

This command only illustrates how to run a measurement session; this article does not include pre-recorded JFR results.

Ensure the recording starts early enough and ends after the milestones you wish to observe. A profile started only after the application is already ready will not reflect prior startup.

### Reading Profiles by Hypothesis

If a repository bean takes a long time yet stacks show most time spent waiting on connections or initializing the provider, optimizing derived query names is unlikely to address the main issue.

If allocations concentrate in type or property-path analysis, only then should you target metadata, caching, or the number of structures built.

Sampling profiles have resolution limits. A very short operation may be hard to observe individually; a microbenchmark fits that narrow question better.

## 8. Measure Bean Lookup and First Invocation Separately

In a measurement environment with context and store already configured, two milestones can be separated:

```java
long lookupStarted = System.nanoTime();

ApplicationCustomerRepository repository =
        context.getBean(ApplicationCustomerRepository.class);

long lookupNanos = System.nanoTime() - lookupStarted;

long firstCallStarted = System.nanoTime();

repository.findByEmail("benchmark@example.invalid");

long firstCallNanos = System.nanoTime() - firstCallStarted;
```

This snippet assumes:

- `context` is a context created under the configuration being measured.
- The repository has the matching query method.
- The test backend and data are controlled.
- Results and errors are checked rather than ignoring errors and treating them as success.

The two measurements do not cover the same scope:

| Milestone | May Include |
|---|---|
| `getBean` | Bean lookup, creating the bean if not yet created, or returning a proxy |
| First query | Deferred initialization, query preparation, connection acquisition, query execution, and mapping |

With a lazy proxy, `getBean` may return quickly without having triggered the entire target setup. Therefore, do not use `getBean` duration as proof that the repository is fully initialized.

The first call is also not an isolated parser measurement, because it includes I/O and many other layers.

Afterward, you can measure subsequent calls to the same query in steady state to see the cost shift from startup to the first request. Do not take "first minus subsequent" and call the entire difference "parser"; the difference can also come from JIT, caches, connections, and backend state.

## 9. Microbenchmarking `PartTree` and `RepositoryMetadata` with JMH

For short JVM operations, JMH helps manage warm-up, iterations, forks, and result consumption.

The following example requires JMH dependencies and annotation processing configured in the benchmark environment. This is illustrative code, not a build configuration or pre-run benchmark output.

```java
import java.util.List;
import java.util.Optional;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

import org.springframework.data.repository.Repository;
import org.springframework.data.repository.core.RepositoryMetadata;
import org.springframework.data.repository.core.support.AbstractRepositoryMetadata;
import org.springframework.data.repository.query.parser.PartTree;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class RepositoryPlanningBenchmark {

    @State(Scope.Thread)
    public static class ParserInput {

        @Param({
                "findByEmail",
                "findByAddress_CityAndActiveTrueOrderByIdDesc",
                "findTop20ByActiveTrueOrderByIdDesc"
        })
        public String methodName;
    }

    @Benchmark
    public PartTree buildPartTree(ParserInput input) {
        return new PartTree(input.methodName, Customer.class);
    }

    @Benchmark
    public RepositoryMetadata inspectRepositoryInterface() {
        return AbstractRepositoryMetadata.getMetadata(
                CustomerRepository.class);
    }

    public interface CustomerRepository
            extends Repository<Customer, Long> {

        Optional<Customer> findByEmail(String email);

        List<Customer>
                findByAddress_CityAndActiveTrueOrderByIdDesc(
                        String city);
    }

    public static class Customer {

        private Long id;
        private String email;
        private boolean active;
        private Address address;

        public Long getId() {
            return id;
        }

        public String getEmail() {
            return email;
        }

        public boolean isActive() {
            return active;
        }

        public Address getAddress() {
            return address;
        }
    }

    public static class Address {

        private String city;

        public String getCity() {
            return city;
        }
    }
}
```

The domain classes in the benchmark only serve Commons type/property inspection. They are not configured as entities for any store.

### What Does This Measurement Answer?

`buildPartTree` measures repeatedly constructing `PartTree` for a method name and domain type under benchmark conditions.

`inspectRepositoryInterface` measures retrieving `RepositoryMetadata` via the API invoked in the benchmark. It does not create a full repository implementation or proxy.

Results are returned for the JMH harness to consume. Do not discard the result into an unused variable and run a manual loop timed by hand.

### Why Use Separate State for the Parser?

The method name list affects only the parser benchmark. The metadata benchmark is not repeated across unrelated parameter combinations, making results easier to interpret.

All query names point to real properties. A typo that throws an exception should not be mixed into measurements of the successful parse path.

## 10. A Warmed Benchmark Is Not Cold Startup

In the JMH example:

- Classes have already been referenced during execution.
- JIT has had time to optimize.
- Caches related to types or properties may already be warm.
- The same set of method names is reused repeatedly.

Therefore, the result does not represent the full cost of encountering a domain type for the first time in a fresh JVM.

You can distinguish:

| Experiment | Target |
|---|---|
| Repeatedly building `PartTree` for the same type | Steady-state repeated cost |
| Re-fetching metadata from cached infrastructure | Lookup cost within that cache's scope |
| Launching the application in a fresh process each run | JVM and application startup up to the chosen milestone |
| First repository call after readiness | Cost the first client may pay |
| Many distinct domains/methods | Impact of model size and diversity |

A fresh process provides better conditions for studying fresh JVM state, though OS, filesystem, and backend caches may still be warm.

Creating a new classloader also does not clear all JVM or backend caches automatically. It adds classloader overhead and lifecycle issues, so it should not be treated as an automatic cold-startup simulator.

If using JMH single-shot mode or changing warm-up, explicitly document what the harness still prepares before measurement. Do not rename results "cold startup" merely because warm-up was removed.

## 11. Measure Mapping Metadata in the Actual Store Context

`RepositoryMetadata` does not replace persistent entity metadata.

To examine mapping, use the actual mapping context of the module under measurement and determine:

1. Was the domain already registered or initialized beforehand?
2. Is retrieving entity metadata a fresh creation or a repeat lookup?
3. Did the mapping context pre-initialize all domains earlier?
4. Are any callbacks or store infrastructure running at the same time?
5. Is a deferred dependency being triggered by the measurement itself?

Example of two different scopes:

```text
A. Context refresh already initialized mapping.
   Then measure getPersistentEntity.
   -> mostly observes the path retrieving existing information.

B. Measure the stage where mapping context first receives a domain.
   -> may include introspection and building the property model.
```

Do not report A as if you had measured B.

With JPA, building the provider's metamodel also lives inside JPA infrastructure. Do not assume `EntityManagerFactory` creation time equals Commons metadata time.

With auditing, projections, or custom conversions, metadata may incur additional processing needs. Compare realistic models rather than benchmarking one tiny POJO and extrapolating to all domains.

## 12. Bootstrap Modes Can Shift Cost to Another Milestone

Some modules offer ways to control when repositories are initialized. In Spring Data JPA, you may encounter `DEFAULT`, `LAZY`, and `DEFERRED` modes.

Illustrative JPA configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.repository.config.BootstrapMode;

@Configuration
@EnableJpaRepositories(
        basePackages = "example.customer.persistence",
        bootstrapMode = BootstrapMode.DEFERRED)
public class CustomerRepositoryConfiguration {
}
```

Place this configuration in appropriate JPA infrastructure without adding a duplicate scan overlapping an existing configuration.

Semantics to examine:

| Mode or Initialization Approach | What to Observe |
|---|---|
| Eager initialization under default config | How much work happens before the chosen startup milestone? |
| Lazy | Which work is shifted to first use? |
| JPA `DEFERRED` | How is initialization coordinated with the context/JPA infrastructure lifecycle? |

JPA `DEFERRED` does not simply skip all checks until an arbitrary request; it ties repository initialization to an appropriate lifecycle phase so initialization/validation completes during startup.

Details and interactions with other configurations must be verified in the project's module and version.

When comparing, measure at least:

- The startup milestone.
- When repositories are actually initialized.
- First use.
- When configuration errors are detected.

Shorter startup coupled with a slower first request may be cost shifting, not cost elimination.

Application-wide global lazy initialization and repository bootstrap mode are also not the same mechanism.

## 13. Design Experiments to Isolate Causes

Changing one factor at a time makes results explainable.

| Factor | Intentional Comparison |
|---|---|
| Repository count | Same domain/query style, increasing the number of interfaces actually created |
| Query method count | Keep store infrastructure stable, varying the number of methods to prepare |
| Method name structure | Simple property, nested property, multiple predicates, static sort |
| Domain model | Small domain versus model with many properties and relationships |
| Fragments | With or without corresponding custom implementations |
| Query lookup | Derived query versus declared query in the same appropriate scope |
| Caching | First retrieval versus repeat retrieval in the same context |
| Bootstrap | Same data config, changing initialization timing |
| Environment | Keep JDK, resources, and backend consistent across samples |

A longer method name does not automatically prove time grows linearly with character count. Property paths, domain types, lookup, and caching also matter.

Using a declared query does not automatically guarantee faster startup than a derived query. The module or provider may validate declared queries and perform different work.

If generating synthetic interfaces or classes for an experiment, explicitly state they are test models, not a measured production workload.

## 14. Control the Environment and Measurement Noise

Minimum details to keep constant or record:

- JDK and JVM mode.
- Spring Data, Spring Framework, and store module versions.
- Counts of repositories, domains, and query methods.
- Scan configuration.
- Bootstrap or lazy configuration.
- Backend and its data state.
- CPU, memory limits, and competing activity.
- Enabled observability mechanisms.
- Start and end boundaries of each measurement.

Common sources of noise:

| Noise Source | How It Can Skew Interpretation |
|---|---|
| Downloading dependencies or pulling images on first run | Mistakenly counted as application time |
| DNS, TLS, and connection pool setup | Mistakenly attributed to parser or metadata |
| Schema creation/migration | Attributed to repositories because it occurs before repositories become ready |
| JIT and class loading | Makes first execution differ greatly from subsequent runs |
| Backend and OS caches | Means a "fresh process" is still not cold across every layer |
| Debugger or verbose logging | Adds time and alters distributions |
| Profiling or instrumentation | Carries overhead that must be understood when comparing |
| Reused test context | Hides initialization cost the test thinks it is measuring |

Do not loop fetching the same bean from the same context to conclude how long creating a new repository takes. After the first creation, that operation may merely be looking up an existing bean.

## 15. Read Measurements and Report Limits Accurately

Do not report only the smallest number from a single run.

For process startup, run multiple independent executions and present distributions or appropriate statistical summaries. For JMH, keep per-fork results, error margins, and measurement units.

A report template may include:

| Field | What to Record |
|---|---|
| Objective | Full application startup or a specific Commons operation |
| Scope | Start/end boundaries or benchmarked APIs |
| Conditions | Versions, configuration, and workload |
| State | Fresh process, fresh context, or warm cache |
| Results | Measurements, units, sample count, and variance |
| Analysis | Evidence for the dominant cost component |
| Limitations | What the measurement cannot verify |

Example of accurate phrasing:

> This benchmark measures repeated `PartTree` construction across three method names with the same domain type after warm-up. It does not measure repository proxy creation or application startup.

Do not take a tiny microbenchmark, multiply by method count, and claim that is total startup time. In real applications, caching, shared dependencies, class loading, and parallel activity make such multiplication wrong.

Similarly, a change of a few percent that falls within run-to-run variance is not enough to conclude an improvement.

## 16. Optimize After Identifying the Dominant Cost

Some directions to evaluate based on evidence:

| Observed Result | Direction to Evaluate |
|---|---|
| Overly broad scanning or creating unused repositories | Narrow scan scope and remove unneeded registrations |
| Store infrastructure or migrations dominate | Investigate those areas rather than tweaking only the parser |
| Eager repository initialization dominates on non-urgent paths | Evaluate bootstrap/lazy modes alongside first-request and error-detection timing |
| Large-model mapping dominates | Inspect domain count, extended metadata, and what scope is genuinely needed |
| Unexpected repeated property/type inspection | Review object lifecycles and use of existing infrastructure |
| Duplicated work across multiple contexts | Determine which contexts truly need the same repository group |

A generic base repository that is not a standalone repository may need to be marked or organized properly via the framework's mechanism, such as using `@NoRepositoryBean` when appropriate. Do not attach that annotation to real repositories just to lower startup numbers and accidentally lose needed beans.

Do not add an unbounded static cache holding `Class` or metadata instances solely to boost microbenchmarks. Doing so can cause classloader, lifecycle, memory, and configuration-correctness issues.

AOT or native images can also shift some work to build time. When comparing, explicitly state the execution model and measurement boundaries; do not claim all cost disappeared simply because it no longer appears at the same runtime milestone.

## 17. Conclusions Easy to Get Wrong

| Conclusion | Why It Lacks Sufficient Basis |
|---|---|
| Repository bean takes long, so `PartTree` is slow | Time may lie in dependencies or I/O waits |
| `getBean` is very fast, so repository is fully initialized | It may have returned only a lazy proxy |
| First query is slower, so the gap is the parser | Also includes JIT, connections, backend, and mapping |
| Creating `RepositoryMetadata` equals creating all mapping | Two different metadata scopes |
| Post-warmup JMH equals cold startup | Cache and JVM conditions differ |
| Switching to lazy eliminated the cost | May have shifted cost to the first request |
| Summing all startup steps gives total startup | Steps can nest or overlap |
| One faster run means it is optimized | Ignores variance and environmental conditions |
| Declared queries always initialize faster than derived queries | Store query lookup and validation carry their own cost |
| Measuring the parser measures query performance | The parser does not execute against the backend |

A sound conclusion must match the measurement scope and have evidence from the right processing layer.

## 18. Practice Exercise

With a Spring Data application having an isolated test configuration:

1. Define the startup milestone to measure and state whether JVM startup is included.
2. Collect the context-creation timeline and key repository dependencies.
3. Measure bean lookup and first query as two separate scopes.
4. Run a `PartTree` microbenchmark with single properties and nested properties.
5. Measure `RepositoryMetadata` separately without bundling store mapping.
6. Compare initial metadata access against repeat retrieval in the same lifecycle.
7. If the module supports bootstrap modes, measure both readiness and first use when changing modes.
8. Inspect profiles to separate CPU, allocations, and wait time.
9. Record sample counts, variance, and cache conditions.
10. Propose one change targeting only the cost component backed by evidence.

The snippets and tools in this lesson support measurement design. This lesson does not claim to have executed benchmarks or provide actual performance numbers for a specific project.

## 19. Key Things to Master

Measuring repository startup must begin with a clear scope. Creating the context, creating proxies, parsing derived queries, building metadata, and making the first backend call are distinct pieces of work.

Timelines and JFR help narrow down costs in real applications. JMH fits narrow JVM operations such as constructing `PartTree` or obtaining `RepositoryMetadata` under controlled conditions.

Report accurately what was measured, distinguish fresh state from warm state, and check where cost moves when changing bootstrap behavior. Optimization is meaningful when it improves the milestone the application and users actually care about.
