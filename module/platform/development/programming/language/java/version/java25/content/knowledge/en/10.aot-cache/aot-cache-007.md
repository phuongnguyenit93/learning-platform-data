# Distinguishing data stored in the cache from runtime application state

A Java application can spend significant time during startup because the JVM has to load and link classes, initialize required structures, build frameworks, and collect profiles so the JIT can optimize hot methods. HotSpot's **Ahead-of-Time (AOT) cache** lets you reuse certain optimization results from a prior training run to reduce startup and warmup overhead on subsequent launches.

It is important to understand precisely what the cache stores. **An AOT cache is not a full copy of a running process and does not restore live business state.** It contains selected JVM artifacts, such as class data, certain heap objects eligible for archiving, and, with Java 25 enhancements, method execution profile data. Every production startup still launches a fresh JVM, constructs fresh application state, opens new connections, and loads business data from authoritative sources.

This lesson belongs to the **AOT cache** chapter of the **JAVA_VERSION_JAVA25** module. The content focuses on distinguishing **optimization artifacts stored in the cache** from **runtime application state**, how training/assembly/production work, how to apply this to plain Java and Spring Boot, and how to verify effectiveness without mistaking the cache for a database, session store, or heap snapshot.

> **Current scope:** The AOT cache was introduced in JDK 24 via JEP 483. Java 25 adds command-line ergonomics (JEP 514) and method profiling (JEP 515). For Java 25 and later, Spring documentation recommends the AOT cache when usable; this lesson does not use legacy CDS procedures as the primary guide.

## 1. Learning outcomes

After this lesson, you can:

1. Explain what an AOT cache is and that its primary goal is reducing JVM startup/warmup.
2. Distinguish class metadata, archived heap objects, and method execution profiles from business data of a running session.
3. Explain why an AOT cache does not restore sessions, transactions, in-flight requests, connection pools, or mutable process state.
4. Distinguish the JVM AOT cache from Spring AOT processing, CDS, and native image.
5. Describe the three phases—training, assembly, and production—and understand the Java 25 changes in JEP 514.
6. Create a cache with JVM option `AOTCacheOutput` and use it with `AOTCache`.
7. Choose an appropriate training workload so method profiles reflect how the application is used.
8. Understand why `spring.context.exit=onRefresh` fits startup-cache goals yet does not represent a business workflow.
9. Verify cache loading, check compatibility, and measure effectiveness with benchmarks.
10. Design a pipeline to rebuild the cache whenever the artifact, JDK, operating system, or CPU architecture changes.

## 2. What is an AOT cache?

An AOT cache is an **artifact container pre-built by the JVM for reuse on subsequent runs**. It helps the JVM skip part of the work normally repeated when launching the same application. Depending on the JDK version and enabled optimizations, the cache may contain:

- **Class-related artifacts:** class data already processed by the JVM to support faster loading/linking.
- **Selected archived heap objects:** objects chosen by the JVM and stored according to AOT cache rules.
- **Method execution profiles in Java 25+:** statistical data captured during a training run so the JIT receives information on method behavior earlier on the next JVM launch.

These are **optimization artifacts**, not the full state of a running program.

~~~mermaid
flowchart TD
    A["Training run<br/>Run app with workload"] --> B["AOT artifacts"]
    B --> C["Class data / metadata"]
    B --> D["Archived heap objects<br/>selected by the JVM"]
    B --> E["Method profiles<br/>Java 25+"]
    C --> F["AOT cache (.aot)"]
    D --> F
    E --> F
    F --> G["New JVM starts"]
    G --> H["Load eligible artifacts"]
    H --> I["Application builds fresh runtime state"]
    I --> J["Accept requests and process business logic"]
~~~

### 2.1. An AOT cache is not a process snapshot

A process snapshot in the usual sense might lead readers to assume that the entire heap, threads, file descriptors, sockets, transactions, and in-flight data will be restored. **Do not think of an AOT cache that way.**

The AOT cache does not promise to restore:

- HTTP requests in flight when training ended.
- User login sessions.
- Open transactions or transaction manager state.
- Active JDBC connections, sockets, HTTP clients, message brokers, or connection pools.
- Running threads, stack frames, or process execution schedules.
- Mutable business caches in the heap, such as shopping carts or recently queried user data.
- The latest data in databases, Redis, Kafka, or external systems.
- Tokens, secrets, or credentials from a production session.

These components must be initialized or reloaded per application design on **every fresh startup**.

### 2.2. Archived heap objects do not mean the entire heap is saved

The JVM can place certain eligible objects into an archive for reuse. This does not mean every object existing in the heap during the training run is written into the cache.

Distinguish between:

| Concept | Meaning |
|---|---|
| Archived heap objects | A subset of objects chosen by the JVM to assist startup optimization |
| Live application heap | Objects actually residing in the heap of a running JVM |
| Business state | Domain data such as orders, carts, login sessions, workflow states |
| Persistent state | Data stored in databases, object storage, message logs, or other storage systems |

For instance, a framework creating objects during training does not mean the entire Spring `ApplicationContext`, every singleton bean, and all runtime state are packaged as a ready-to-serve context in the cache. The cache can help the JVM handle certain artifacts faster; the application still executes startup/lifecycle per its design.

## 3. Three categories of data: cache, profiles, and runtime state

To avoid confusion, classify information by purpose and lifetime.

| Category | Example | Can be in AOT cache? | When created/loaded? |
|---|---|---|---|
| Class data/metadata | Loaded/linked classes, JVM-supporting metadata | Yes, within JVM-supported scope | Training/assembly, reused when new JVM starts |
| Archived heap objects | Selected objects eligible for archiving | Yes, per JVM rules | Created in training, reused from cache |
| Method profiles | Method execution statistics from prior workload | Java 25 adds support via AOT method profiling | Collected in training, supplied early to JIT on subsequent runs |
| Deployment configuration | Environment variables, JVM flags, config maps | Should not be treated as cached business state | Read from environment on every launch |
| Spring runtime state | Bean lifecycle, connection pools, scheduled tasks | Not a full restored snapshot | Constructed during new JVM startup |
| Request state | Request ID, authentication context, transaction | No | Created per request |
| Business data | Orders, accounts, inventory | No | Read/written via business data sources |
| Application cache | Redis query results, local caches with TTL | Not the AOT cache | Reloaded or rebuilt per application policy |
| Thread/process state | Thread stacks, sockets, file handles | Not the target of AOT cache | Created inside each process |

**Key point:** a method profile is statistical data about program behavior, not user data. Profiles can tell the JVM which methods are frequently called or which execution paths dominate; they do not contain business results returned by a method for a specific user.

## 4. AOT cache differs from Spring AOT, CDS, and native image

The term “AOT” appears across several Java technologies, but they solve different problems.

| Technology | Primary timing | Output | Role |
|---|---|---|---|
| **JVM AOT cache** | Training run before deployment or in pipeline | `.aot` cache file | Reuses JVM artifacts to improve startup/warmup |
| **Spring AOT processing** | Build time | Generated code/configuration for Spring apps | Prepares certain framework structures before running |
| **Class Data Sharing (CDS)** | Archive creation and runtime | Class data archive | Predecessor of AOT cache; with Java 25+, prefer AOT cache where supported |
| **GraalVM Native Image** | Build time | Native executable binary | Produces a native app with a build/runtime model and constraints distinct from traditional JVMs |

**Spring AOT is not the JVM AOT cache.** Spring AOT processing can generate code supporting Spring initialization. The JVM AOT cache, by contrast, is built from a JVM training run and enabled via a JVM option. Both techniques can work together if framework versions and packaging support them.

**Native Image is not a `.aot` file either.** A native-image application does not follow the normal JVM startup lifecycle and does not use HotSpot's AOT cache like a standard JVM process.

With Java 25, Spring Boot documentation recommends using the AOT cache instead of CDS when possible. Accordingly, the practical steps below use `AOTCacheOutput` and `AOTCache` rather than older CDS archive commands as the main workflow.

## 5. Training, assembly, and production

The AOT cache has three conceptual phases:

1. **Training:** run the application so the JVM observes class loading/linking and collects relevant data from the workload.
2. **Assembly:** the JVM builds the cache file from collected artifacts and data.
3. **Production:** a new JVM loads the cache to reduce part of startup/warmup overhead.

~~~mermaid
sequenceDiagram
    participant CI as Build / CI
    participant T as Training JVM
    participant A as AOT Assembly
    participant P as Production JVM
    participant DB as Database

    CI->>T: Run artifact + representative workload
    T->>T: Load classes, initialize, and collect profiles
    T-->>A: End training
    A->>A: Build app.aot
    CI->>P: Deploy artifact + app.aot
    P->>P: Load AOT cache
    P->>DB: Open new connections
    P->>P: Construct fresh runtime state
    P-->>CI: Readiness / serve requests
~~~

### 5.1. Java 25 and JEP 514

**JEP 514 — Ahead-of-Time Command-Line Ergonomics** simplifies creating an AOT cache for common cases. In JDK 25, you can run:

~~~bash
java -XX:AOTCacheOutput=app.aot -cp app.jar com.example.Main
~~~

When the application finishes the training run, the JVM performs the assembly step to create the cache. Operators no longer always need to split record/create steps manually for normal use cases.

Several AOT modes remain available for specific control needs:

| Option | Meaning |
|---|---|
| `AOTCacheOutput=app.aot` | Runs training and produces cache output |
| `AOTCache=app.aot` | Loads cache when running the application |
| `AOTMode=auto` | Default mode; JVM decides automatically based on cache output or loadable cache |
| `AOTMode=off` | Disables AOT cache usage |
| `AOTMode=record` | Explicitly runs training phase |
| `AOTMode=create` | Builds cache from recorded AOT configuration |
| `AOTMode=on` | Requires loading the cache and fails fast if unable; suits compatibility checks better than production default |

In production, `auto` mode usually offers better fault tolerance: if the cache is incompatible, the JVM can continue running without the cache. This protects application availability even when optimization benefits are absent.

### 5.2. Java 25 and JEP 515: method profiles

**JEP 515 — Ahead-of-Time Method Profiling** makes method execution profiles from a previous run available earlier when the HotSpot JVM starts. The JIT can use those profile data to begin optimizing methods early rather than waiting to gather full profiles during the current run.

This creates an important distinction:

- Class data helps the JVM handle certain class-related tasks faster.
- Archived heap objects allow reusing selected objects.
- Method profiles help the JIT understand execution behavior observed during training.

Profiles are **statistical evidence of the training workload**, not a copy of execution results. If the training workload does not represent production, profiles may not help or may misrepresent common post-deployment execution paths.

## 6. Choosing a training workload: startup-only or production-like?

This decision directly shapes the artifact contents and expected benefits.

### 6.1. Training only up to application context refresh

With Spring Boot, you can run:

~~~bash
java -Djarmode=tools -jar my-app.jar extract --destination application
cd application
java -XX:AOTCacheOutput=app.aot -Dspring.context.exit=onRefresh -jar my-app.jar
~~~

Once the Spring `ApplicationContext` refreshes, the process exits. At this point, non-lazy singletons have been instantiated and `InitializingBean` callbacks have executed; lifecycle has not started and `ContextRefreshedEvent` has not been published.

This fits when the main goal is **optimizing startup and framework initialization**. However, it does not create a representative business workflow. Methods invoked only on live requests may never execute during training.

### 6.2. Training with a near-production workload

If you want to take advantage of Java 25 method profiles, run the application through part of a representative workload:

1. Start the application in training mode with `AOTCacheOutput=app.aot`.
2. Send synthetic requests or a controlled integration workload.
3. Cover common flows: data reads, validation, mapping, serialization, repository access, and genuinely important methods.
4. Stop the training process in a controlled way to finish cache creation.
5. Use the cache on the exact artifact/JDK/platform that built it.

You do not need to replay all production traffic. You need a workload representative of frequent, important flows.

**Do not use sensitive production data just to generate profiles.** Use anonymized test data, isolated environments, and mocks or sandboxes for side effects.

### 6.3. Comparing the two training approaches

| Criterion | `spring.context.exit=onRefresh` | Production-like workload |
|---|---|---|
| Primary goal | Optimize startup/context initialization | Startup and method profiling |
| Application context | Stops after refresh | Can continue handling requests |
| Business methods | May remain uninvoked | Invoked by workload |
| Method profiles | May yield little useful data | Can reflect real flows better |
| Training duration | Shorter | Longer |
| Side-effect risk | Lower if startup is controlled | Requires controlling data and write operations |
| When suitable | Apps mostly needing lower startup cost | Apps with substantial warmup/method hot paths |

There is no single best training method for every application. Choose based on SLOs and real workloads, then measure effectiveness.

## 7. Plain Java example: creating and using an AOT cache

Suppose the application is packaged as `app.jar` with entry point `com.example.Main`.

### 7.1. Training and creating the cache

~~~bash
java -XX:AOTCacheOutput=app.aot -cp app.jar com.example.Main
~~~

The application must execute the workload you want the JVM to observe and then exit. If the program just prints a single line and exits, a cache may still be built, yet method profiles will not represent an application with rich business flows.

### 7.2. Production using the cache

~~~bash
java -XX:AOTCache=app.aot -cp app.jar com.example.Main
~~~

The application launches in a new JVM. The JVM loads the cache if compatible, then proceeds to initialize normal runtime state.

### 7.3. What happens to runtime state?

Suppose `Main` creates an object tracking processed request counts:

~~~java
public class RequestCounter {
    private long count;

    public void increment() {
        count++;
    }

    public long value() {
        return count;
    }
}
~~~

The training run processes 100 simulated requests and exits. The production run does not automatically start with `count` equal to 100. A fresh JVM initializes objects and their state per application logic. If request counts must persist across restarts, store them in a database or suitable storage system.

This is a concrete illustration distinguishing **profiles of how the program executes** from **business values produced by the program**.

## 8. Spring Boot example: caching startup and fresh runtime state

Spring Boot can create an AOT cache on an extracted application. This helps the classpath and JAR layout better fit AOT cache requirements.

### 8.1. Extract executable JAR

~~~bash
java -Djarmode=tools -jar my-app.jar extract --destination application
cd application
~~~

Use a Spring Boot version supporting JAR tools mode and AOT cache. With an extracted application, production must also run from the matching generated layout.

### 8.2. Create a startup cache

~~~bash
java -XX:AOTCacheOutput=app.aot -Dspring.context.exit=onRefresh -jar my-app.jar
~~~

This is a straightforward way to record the startup path and exit after context refresh. The `app.aot` file can be packaged alongside the matching deployment artifact.

### 8.3. Run the application with the cache

~~~bash
java -XX:AOTCache=app.aot -jar my-app.jar
~~~

The application still needs to:

- Read runtime configuration from environment/configuration providers.
- Connect to databases and message brokers.
- Create connection pools and runtime clients.
- Construct bean lifecycles, scheduled tasks, and listeners.
- Load business data through repositories/services.
- Initialize application caches per their own policies.

The AOT cache can reduce JVM startup costs; it does not replace these steps.

### 8.4. If method profiles are needed for Spring Boot

With Java 25+, Spring Framework notes that the AOT cache can include method profiling information. If you want to leverage JEP 515, training must execute part of a near-production workload. In that case, do not use `spring.context.exit=onRefresh` to stop immediately after refresh.

A general workflow:

~~~bash
# Run from the extracted application directory.
java -XX:AOTCacheOutput=app.aot -jar my-app.jar
~~~

While the training process is running, send synthetic traffic through representative business paths. Then stop the process via a configured graceful shutdown mechanism so the JVM finishes training/assembly. Never use real data or allow training runs to send emails, process payments, create orders, or publish messages to production systems.

**Note:** the configuration above is only a workflow skeleton. How workloads and graceful shutdown are triggered must fit your application, Spring Boot version, container orchestration, and service side effects.

## 9. Which data must still be created fresh on startup?

A typical Spring Boot system may contain these kinds of state:

| Component | What must a fresh startup do? | Does AOT cache replace it? |
|---|---|---|
| Class metadata | Load from cache when compatible or process missing parts | Can assist partially |
| Spring bean definitions/init | Build application context per current config | Does not fully replace |
| Database pool | Open fresh connections | No |
| HTTP client/sockets | Create clients and connect at runtime | No |
| Redis local cache | Reload or allow cache miss to fetch data | No |
| Session store | Read from session store if architecture persists sessions | No |
| Transactions | Create transactions for new operations | No |
| Request context | Create from incoming request | No |
| Authentication principal | Re-authenticate per security flow | No |
| Feature flags/config | Read from current config source | No |
| Method profiles | Can load from training profiles | Yes, within JVM-supported scope |
| Order data | Read from database or business system | No |

For example: the cache holds profiles for `OrderService.calculateTotal()`, called heavily during training. When production starts, the JVM can use that profile to optimize the method earlier. Yet customer order lists still must be queried from the business data source.

## 10. Cache and application state consistency

The AOT cache must be treated as an **artifact bound to a build/deployment**, not a store for state updated per request.

### 10.1. Changing runtime configuration

Suppose an application has two environments:

- Staging uses a test database endpoint.
- Production uses the real database endpoint.

The AOT cache must never be used to store endpoints or credentials. Each process reads its configuration from the environment or secret manager. If an archived object might hold environment-dependent details, check compatibility and design training to avoid embedding sensitive data in the artifact.

### 10.2. Database changes after training

A training run may read sample data. When production runs, the database may already hold newer records. The AOT cache does not hold a database snapshot and must not be used to return stale data instead of querying repositories.

### 10.3. Singleton state in Spring

Spring singleton beans are created inside the `ApplicationContext` of a single process. The AOT cache does not promise to restore the entire singleton object graph with mutable training state. Beans and dependencies must be constructed according to the new JVM's lifecycle. If a singleton holds business state, review stateless design or move state to an appropriate store.

### 10.4. Old method profiles are not old results

Method profiles are statistical information, not return values from methods. If a method previously processed data A and now processes data B, old profiles do not make the JVM return result A. However, major workload shifts can make profiles less representative, affecting JIT optimization quality; retrain on the new workload when needed.

## 11. Compatibility and AOT cache lifecycle

An AOT cache depends on the environment that created it. Per JDK and Spring Framework documentation, note:

- **Application artifact/classpath:** cache is tied to the application and how classpath/module path are set up.
- **JDK release/build:** changing JDK can make the cache incompatible.
- **OS and CPU architecture:** cache is built for a specific platform.
- **JVM/JDK build and classpath:** use the same JVM implementation/build; classpath should be expressed as JARs or a JAR list, avoiding directories and wildcards in the cached classpath portion.
- **JAR files and classpath order:** when using Spring Boot extracted layout, preserve JARs, timestamps, and classpath order between training and production. If extra libraries or directories are appended at the end of the classpath, those additions are not cached.
- **JAR timestamps:** do not alter timestamps in ways that break compatibility.
- **JVM options and agents:** some options/agents intervening in class loading can make the cache unusable.

### 11.1. When must the cache be rebuilt?

| Change | Action |
|---|---|
| New JAR build or dependency change | Build a new cache |
| JDK version/build change | Build a new cache |
| OS image or CPU architecture change | Build a new cache |
| Layout/extracted classpath change | Build a new cache and re-verify |
| JVM options affecting compatibility change | Verify; rebuild if needed |
| Business data in database changes | No cache rebuild needed merely for data changes |
| User sessions/requests change | No cache rebuild needed |
| Ordinary runtime configuration changes | Read config at runtime; evaluate separately if it changes artifacts/classpath or archived objects |

Do not reuse a cache from a prior build simply because the filename is still `app.aot`. The filename does not prove the cache remains compatible with the current artifact.

### 11.2. What if the cache is incompatible?

With `AOTMode=auto`, the JVM can skip an incompatible cache and keep running without optimizations. With strict cache-loading modes, the JVM can report an error and exit.

In production, ensure the application still starts correctly if the cache is not used. The cache is a performance optimization; business correctness must never depend on successful cache loading.

## 12. Checking whether the cache is being used

Do not infer usage merely from `.aot` file existence. Inspect logs and measurements.

### 12.1. Enable AOT logging

~~~bash
java -XX:AOTCache=app.aot -XX:AOTMode=auto -Xlog:aot -jar my-app.jar
~~~

Read the logs to learn whether the JVM loaded the cache, skipped it, or detected a mismatch. If the cache is unused, check the cause in logs instead of assuming the application is being optimized.

### 12.2. Check class loading

You can log class loading:

~~~bash
java -XX:AOTCache=app.aot -Xlog:class+load:file=class-load.log -jar my-app.jar
~~~

Classes loaded from the cache can appear with a source like `shared objects file`. This is a verification signal, not proof that the entire application is cached.

### 12.3. Cross-check three sources

| Source | Question |
|---|---|
| `.aot` file and build metadata | Which artifact/JDK/platform built the cache? |
| JVM logs (`-Xlog:aot`, class loading) | Did the JVM load the cache and use artifacts? |
| Metrics/startup benchmarks | Did the cache produce measurable benefits? |

If the cache file exists yet the JVM skips it due to mismatch, file size says nothing about effectiveness. If the JVM loads the cache yet startup does not improve, the main cost may lie in networking, databases, remote config, or application initialization logic.

## 13. Benchmarking: measuring effectiveness without confusing it with application state

A useful benchmark compares **the same artifact, same workload, and same runtime conditions**.

### 13.1. Metrics to measure

| Metric | Meaning |
|---|---|
| Process startup time | From process launch to chosen measurement milestone |
| Application readiness | Point when the service is truly ready for traffic |
| Time to first request | Time to process the first request |
| Warmup throughput | Throughput during the initial phase |
| Steady-state throughput | Throughput once the system stabilizes |
| P95/P99 latency | Tail latency before/after warmup |
| RSS/heap | Memory footprint |
| Training duration | Cost of building the cache |
| Cache artifact size | Size to package and distribute |

### 13.2. Designing the comparison

Run multiple iterations following the exact same procedure:

1. Build a fixed artifact.
2. Create the AOT cache from a representative workload.
3. Run an uncached baseline with the same JDK, heap limits, GC, and container limits.
4. Re-run with the AOT cache.
5. Measure startup, readiness, first request, warmup throughput, and P95/P99.
6. Repeat enough times to reduce noise from OS page cache, CPU scheduling, and background load.
7. Explicitly record whether the JVM loaded the cache successfully.

Do not compare a baseline on one JDK against a cache on another JDK and conclude the difference comes from the AOT cache. Nor compare a cold-boot first run with a subsequent run when the OS filesystem cache is already warm while ignoring that factor.

### 13.3. When does the AOT cache not help much?

- Startup cost is mostly waiting on a database or remote service.
- Training workload did not cover key methods.
- Artifacts change so frequently that caches are constantly invalidated.
- Startup time is already very short.
- The service runs for a long time and most cost lies in steady-state workload.
- Cache fails to load due to differing JDK, classpath, OS/CPU, or JVM options.

The AOT cache does not guarantee a fixed speedup percentage. Value must be measured on the real system.

## 14. Safety when running training

A training run actually **executes the application**. Therefore, it can trigger initializers, listeners, schedulers, or startup logic with side effects. Never treat training as a read-only file operation.

Before running training:

- Use an isolated environment and suitable test data.
- Block sending emails/SMS, processing payments, publishing messages, or calling production systems.
- Use test databases/schemas or mock adapters.
- Check whether bean initialization calls remote services before the application lifecycle starts.
- Never write secrets/tokens/credentials into cache files, logs, or training artifacts.
- Restrict permissions of the user creating caches and control `.aot` distribution.
- Do not run training in production unless side effects are strictly controlled.

With Spring Boot, remote connections may occur early in startup before the Spring lifecycle starts. Use a dedicated training configuration to prevent unintended interactions with external systems.

## 15. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `.aot` file exists yet startup is not faster | Cache not loaded or bottleneck in remote I/O | Check `-Xlog:aot`, startup traces, and readiness |
| JVM skips cache | Different JDK, artifact, OS/CPU, or JVM options | Rebuild cache on the exact deployment target |
| Class-loading cache works yet method warmup doesn't improve | Training didn't run a representative workload | Create a training run capturing method profiles |
| Used `spring.context.exit=onRefresh` yet method profiles add little value | Training stopped before business workflows | Send synthetic traffic before stopping training |
| Spring Boot cache has no effect | Using unextracted executable JAR or incompatible layout | Use extracted application layout per Boot docs |
| Runtime still queries database | AOT cache does not store database state | Keep repositories and databases as business data sources |
| Sessions disappear after restart | Sessions are not AOT cache state | Use a session store/persistence if required |
| Cache works on build machine yet fails on runtime host | Different OS/CPU/JDK or classpath | Build cache for the exact target platform |
| Training run creates real orders | Startup/workload has side effects | Isolate adapters, data, and external endpoints |
| Production uses wrong config after enabling cache | Mistaking objects/archive for runtime config | Read environment-specific config on every run |
| Cache goes stale after new release | Cache not bound to artifact version | Build cache as part of each release pipeline |
| P99 increases when enabling cache | Unrepresentative profiles or another bottleneck | Re-benchmark and check JIT/GC/I/O metrics |

## 16. AOT cache deployment pipeline for Java 25

A pipeline can be organized as follows:

~~~mermaid
flowchart TD
    A["Build application artifact"] --> B["Lock target JDK, OS/CPU"]
    B --> C["Extract package if required by framework"]
    C --> D["Train in isolated environment"]
    D --> E["Run startup + representative workload"]
    E --> F["Assemble app.aot"]
    F --> G["Verify cache compatibility"]
    G --> H["Package artifact + cache"]
    H --> I["Deploy canary"]
    I --> J["Check startup, readiness, latency"]
    J --> K{"SLOs and correctness met?"}
    K -- "Yes" --> L["Rollout"]
    K -- "No" --> M["Rollback artifact/runtime"]
~~~

### 16.1. Binding the cache to build identity

Record metadata alongside releases:

| Metadata | Purpose |
|---|---|
| Application version/digest | Identifies the artifact that produced the cache |
| JDK vendor, version, build | Identifies the runtime |
| OS image digest | Identifies the platform |
| CPU architecture | Identifies target architecture |
| Classpath/dependency list | Identifies JAR set and order |
| Training workload version | Knows which scenario captured profiles |
| Cache creation timestamp | Tracks cache age |
| Benchmark result | Decides whether to keep using it |

Do not modify cache files after creation. When releasing a new artifact, create its matching cache and deploy them as a pair.

### 16.2. A failing cache must never break business functionality

In production, prefer configuring the app to run uncached if the cache cannot be used, where deployment policy permits. Then emit an alert and investigate. Use fail-fast mode only when verifying compatibility in tests/canaries or when operational procedures explicitly require it.

## 17. Real-world scenario: an order-processing service

Suppose a Spring Boot service has the flow:

1. Receive `POST /orders`.
2. Validate request.
3. Read product prices and inventory.
4. Calculate total amount.
5. Write order to database.
6. Publish event to message broker.

During training, simulated requests can run so the JVM observes class loading and method execution profiles for steps 2–6.

When production boots with the cache:

- The JVM can load class artifacts and method profiles from the cache.
- Spring still builds `ApplicationContext` and beans from runtime configuration.
- Database pools and message broker connections open fresh.
- Live requests are re-validated.
- Product prices and inventory are read from current data sources.
- New orders are written inside new transactions.
- Events are published according to live operations.

**No order from training is restored as a production order merely because the AOT cache loaded.** If training accidentally wrote a real order, that was a side effect of running the application in training; the AOT cache is not what stored or restored that data. Therefore, isolate side effects before training.

## 18. Hands-on exercises

**Exercise 1 — Classifying data:** List 15 components of a Spring Boot application and label each as class artifact, archived heap object, method profile, or runtime business state. Explain easily confused cases.

**Exercise 2 — AOT cache is not a snapshot:** Write a program that increments an in-memory counter during a training run. Re-run with the same AOT cache and explain why the counter does not automatically retain the prior process's value.

**Exercise 3 — Training and production:** Build a cache for a simple Java application with `AOTCacheOutput`. Then run with `AOTCache`. Inspect logs to confirm cache usage.

**Exercise 4 — Spring Boot startup cache:** Extract an executable JAR, create a cache with `spring.context.exit=onRefresh`, re-run with the cache, and measure readiness time.

**Exercise 5 — Method profiles:** Create a workload with a frequently called method, train with simulated traffic, and build a cache. Compare warmup against a startup-only cache. Do not claim results without measuring.

**Exercise 6 — Distinguishing Spring AOT:** Locate Spring AOT-generated code in build output and the `.aot` file created by the JVM. Explain why the two artifacts have different lifecycles.

**Exercise 7 — Cache mismatch:** Try using a cache with a different artifact/JDK/platform in a test environment. Read the logs and explain why the JVM might skip the cache.

**Exercise 8 — Side effects:** List bean initializers, schedulers, listeners, and outbound clients that might execute during training. Design profiles/configuration so they do not affect production systems.

**Exercise 9 — Benchmark:** Compare cold startup, readiness, first request, warmup throughput, P95/P99, and RSS between baseline and cache. Repeat multiple times and record build/JDK/platform.

**Exercise 10 — Release pipeline:** Design a step creating caches per application digest and target platform; list the conditions requiring cache regeneration after each release.

## 19. Completion checklist

- [ ] Explain that the AOT cache is a JVM optimization artifact, not a process snapshot.
- [ ] Distinguish class metadata, archived heap objects, and method profiles.
- [ ] Understand that Java 25 method profiles are statistical data, not business data.
- [ ] Do not expect the cache to restore sessions, transactions, sockets, connection pools, or in-flight requests.
- [ ] Distinguish JVM AOT cache from Spring AOT processing and native image.
- [ ] Understand that the AOT cache was introduced via JEP 483 and improved in Java 25 by JEP 514/515.
- [ ] Know `AOTCacheOutput` and `AOTCache`.
- [ ] Distinguish startup-only training from production-like workload training.
- [ ] Understand the limits of `spring.context.exit=onRefresh`.
- [ ] Use the extracted application layout when required by Spring Boot workflows.
- [ ] Build caches compatible with artifact, JDK, OS, and CPU architecture.
- [ ] Verify classpath, JAR timestamps, JVM options, and agents.
- [ ] Verify cache via `-Xlog:aot` and class-loading logs.
- [ ] Benchmark startup, readiness, warmup, latency, and memory.
- [ ] Isolate database writes, messaging, email, and other side effects during training.
- [ ] Bind the cache to build identity and rebuild when release/platform changes.
- [ ] Ensure the application remains correct when the AOT cache is not loaded.

## Official references

- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache and pre-prepared JVM artifacts.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplifies training and cache creation commands in JDK 25.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): making method execution profiles from a prior run available at JVM startup.
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): describes JEP 514 and JEP 515 in Java 25.
- [Oracle JDK 25 — java command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): options `AOTCacheOutput`, `AOTCache`, `AOTMode`, and compatibility rules.
- [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): training, method profiling in Java 25+, classpath, and cache checks.
- [Spring Boot — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html): extracting executable JARs, training runs, and production runs.
- [Spring Boot — AOT Cache How-to](https://docs.spring.io/spring-boot/how-to/aot-cache.html): packaging caches with Buildpacks and Dockerfiles.

## Conclusion

**The AOT cache stores optimization results the JVM can reuse; it does not store the entire running application state.** In Java 25, the cache can help the JVM leverage class artifacts, archived heap objects, and method profiles from a training run. Yet each production JVM must still build fresh runtime state: read configuration, initialize frameworks, open connections, authenticate requests, and load business data from storage sources.

To use the AOT cache properly, choose training workloads matching your goal. `spring.context.exit=onRefresh` fits startup-focused targets; production-like workloads are needed when method profiles should reflect real flows. Then bind the cache to the exact artifact/JDK/platform, verify via logs and benchmarks, and control side effects during training. **By separating JVM optimization artifacts from business state, you can leverage the AOT cache while preserving the proper lifecycle and consistency of modern Java applications.**
