# Choosing a representative training workload for the application

## Objectives

After this lesson, you will be able to:

- Explain why an AOT cache requires a training run with a representative workload.
- Distinguish data about class loading/linking, method profiles, and object caching.
- Select scenarios, request ratios, data, and concurrency levels close to production.
- Design a safe training run for applications with side effects such as writing to databases, sending emails, or publishing messages.
- Choose between single-step cache creation and separating training from assembly.
- Verify whether the cache is compatible and loaded by the JVM in production.
- Measure startup, warmup, and resources to determine whether the training workload delivers real benefits.

## 1. What is the role of a training run?

HotSpot's AOT cache reduces part of the work the JVM must repeat when starting an application. The cache is built from observations collected during a prior application run. This run is called a **training run**.

During the training run, the application must actually execute the processing flows to be optimized. The JVM observes which classes are loaded/linked, which methods are executed, and which objects qualify for inclusion in the AOT cache. Afterward, the assembly step builds the cache so subsequent runs can use it.

Training is not static source-code analysis. If an endpoint or business branch never runs during training, the JVM cannot rely on that run to fully observe the classes and behavior of that branch.

For example, if training only starts an HTTP server and sends one health-check request, the cache may miss classes and methods used only when users log in, search, check out, or download reports. The application still runs correctly when production calls those features, but they may still incur class-loading and warmup costs as before.

## 2. Training observes three groups of behavior

Design the workload based on the goal of each data group.

| Group | What does the JVM observe? | Required workload |
|---|---|---|
| Class loading and linking | Which classes are loaded, initialized, and linked across processing flows. | Start the application and invoke features that need to be ready quickly. |
| Method execution profile | Which methods are called frequently, and which branches and receiver types appear during training. | Run common processing paths long enough at ratios close to production. |
| AOT object caching | Selected heap objects eligible to be saved and reused at startup. | Execute initialization steps that create shared, stable, and reusable objects. |

JEP 483 (JDK 24) introduced AOT class loading and linking. JEP 515 (JDK 25) added AOT method profiling so profiles collected during training can be used earlier when the application runs again. JEP 516 (JDK 26) extended AOT object caching to work with any HotSpot garbage collector, including ZGC.

Method profiles from training are a starting point for the JIT, not a fixed native compilation for every situation. In production, the JVM continues observing real behavior, profiling, and recompiling as needed. If the production workload differs significantly from training, the JIT can still adapt, though initial warmup benefits may be reduced.

An AOT cache is not a snapshot of business state. Do not use it to restore user sessions, transactions, request payloads, database contents, or runtime state that must vary across runs.

## 3. Characterizing the production workload before training

Do not start by picking an existing test suite. First, identify what the application actually does in its deployment environment.

Information can be gathered from:

- Access logs, API gateway metrics, or request metrics.
- Endpoint distribution and request ratios by feature.
- Concurrent user counts and peak load periods.
- Payload sizes, batch sizes, and data distributions.
- Post-startup initialization steps such as connection pooling, schema loading, router construction, or metadata loading.
- Consumers, schedulers, and background workers that become active right after the service is ready.
- Infrequent flows that still must be ready quickly, such as authentication or critical transaction processing.

Gather data over a window representative enough of the usage cycle. If the application has peak hours, settlement days, or scheduled batches, determine whether those flows belong in the warmup target.

Do not take a single anomalous day, a stress test, or a rare test scenario as representative of all of production. The training workload should reflect how the application normally runs after startup.

## 4. Distinguishing class coverage from hot method ratios

These two goals are related but not identical.

**Class loading coverage** requires key processing flows to execute at least once so the JVM observes the classes needed. For instance, if an application has login, search, and report-export endpoints, training should call all three if they fall within the startup-optimization scope.

**Method profiling** requires common processing paths to execute frequently enough for the JVM to recognize hot methods. Calling each endpoint once may load the classes, but is usually insufficient to accurately reflect the application's frequent behavior.

Therefore, combine:

1. A startup pass with production-like configuration.
2. Smoke requests to traverse critical processing paths.
3. A workload with request ratios and concurrency close to production.
4. Initialization steps or background tasks that genuinely need to run early after startup.

There is no need to run every test case in the test suite. Rare tests, test frameworks, mocking frameworks, and diagnostic tools can load many extra classes not used in production. Including them in training can bloat the cache and make it less focused.

## 5. Building a workload matrix

A workload matrix helps the team align on what needs to run during training. The example below only illustrates allocation; replace the percentages with metrics from your real application.

| Scenario | Illustrative share | Purpose | Representative data |
|---|---:|---|---|
| List and detail reads | 50% | Common path, data reads, and response serialization | List sizes, field counts, pagination |
| Search and filtering | 25% | Queries, validation, mapping, and result processing | Common filters, short/long queries |
| Writes or updates | 15% | Validation, transactions, and object graph updates | Valid payloads, common business states |
| Authentication and authorization | 8% | Security filters, token parsing, and authorization | Common roles, permissions, and token types |
| Reports or admin features | 2% | Less frequent path that still needs proper class loading | Representative data, report sizes |

Percentages in the table are not a default optimal configuration. If the real application receives 80% search requests, training must reflect that too.

Each scenario should record:

- Endpoint or entry point invoked.
- Call count and relative ratio.
- Input data size and distribution.
- Concurrency level.
- Dependencies exercised.
- Critical classes or modules that must be traversed.
- Potential side effects and how they are isolated.

For non-HTTP applications, replace endpoints with the corresponding message types, commands, scheduled jobs, batch partitions, or UI flows.

## 6. Choosing concurrency and training duration

Training does not have to simulate peak load. The goal is collecting representative behavior, especially common paths and hot methods.

When choosing concurrency, consider:

- Normal concurrent request count.
- Realistic worker counts and thread pools.
- Background tasks starting at the same time.
- Read/write request ratio.
- Flows sharing caches, pools, or locks.
- Behavior when dependencies respond slowly.

If production normally runs 20 concurrent requests while training runs only sequentially, profiles may not adequately reflect how the application executes. Conversely, if training runs thousands of concurrent requests when production rarely reaches that level, profiles may be skewed by an abnormal workload.

Training duration should be long enough for key flows to execute and frequent methods to have a chance to become hot methods. There is no fixed number of minutes suitable for all applications. Base it on:

- Startup and component initialization time.
- Number of processing iterations needed for method profiles to be meaningful.
- Stability of the request distribution.
- Cache build time and cost.
- Reproducibility of the workload in CI or staging.

Avoid extending training solely to produce a larger cache file. Long training runs can record rare flows or one-off tasks unrepresentative of regular activity. Prioritize the right workload over a long workload.

## 7. Training applications with side effects

A training run executes the real application. Consequently, it can send emails, write to databases, create orders, publish messages, update caches, or call external services.

Do not run training arbitrarily against production data. Choose one of these approaches:

- Use a staging environment with configuration, schema, and dependencies close to production.
- Use anonymized or synthetic data shaped similarly to production.
- Use dedicated accounts and namespaces so all changes can be deleted or reset.
- Isolate email, SMS, payments, message brokers, and external write APIs.
- If dependencies must be mocked, mock only at external boundaries and ensure critical application code paths still execute.

Mocks are not always better than real dependencies. A mocking framework can load extra classes and make the workload diverge from production. When possible, use a test environment with a compatible database or service to keep processing paths close to production without causing side effects on real data.

Pay special attention to non-idempotent operations. A training run may execute operations many times because the workload must repeat requests to gather profiles. Do not use real transaction IDs, submit real payments, or publish messages to production topics without isolation mechanisms.

## 8. HTTP service training example

Suppose the application is packaged in app.jar and has these endpoints:

- GET /health
- POST /login
- GET /orders
- GET /orders/{id}
- POST /orders
- GET /reports/monthly

A training run can be organized as follows:

1. Start the application with the exact JDK and JVM configuration intended for production.
2. Wait for the application to finish startup and readiness.
3. Call the health check to confirm the service is ready.
4. Call login across multiple representative roles.
5. Call order list and detail endpoints with varying data sizes.
6. Call order creation in a sandbox environment to exercise validation, transactions, and mapping.
7. Call reports with representative data if this is a feature to optimize.
8. Replay a workload with request ratios similar to production and appropriate concurrency.
9. Stop the application using graceful shutdown to complete training and build the cache.

Do not call the health endpoint thousands of times if it does not represent the real workload. Nor should you call only the health endpoint and conclude the cache covers business paths.

If the service has consumers, schedulers, or background workers, determine whether they start immediately upon application startup. Include them in training only if that behavior matches production and side effects are isolated.

## 9. Batch and message consumer training examples

### Batch application

For a batch application, a representative workload may include:

- Reading a dataset sized close to typical levels.
- Performing parsing, validation, and transformation.
- Writing results to a test destination.
- Handling several representative error records if that is an important processing path.

You do not necessarily have to run the entire production dataset. Pick a data sample containing all common record types and processing branches. If only a single simple record runs, classes and methods used only for other records may not be observed.

### Message consumer

For a consumer, send common message types in realistic proportions:

- Common valid messages.
- Messages with large payloads or many fields.
- Messages requiring dependency calls.
- Malformed messages if the error-handling branch is an important part of runtime.

Use dedicated topics, queues, or brokers. Do not replay production messages into a training consumer if processing could produce irreversible side effects.

## 10. Observing training with class logs and JFR

After designing the workload, verify that the application traversed the intended classes and methods.

### Tracking class loading

You can use:

~~~bash
java -verbose:class -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar
~~~

The output lets you observe classes loaded during training. Logs can be very large, so save them to a file and filter by the packages or feature groups to inspect.

Another option is JFR with class-loading events. JFR helps show when classes are loaded and which methods are sampled during training. Use JDK Mission Control or the corresponding JFR tooling to view Hot Methods and the Call Tree.

### Tracking hot methods

Method profiles are meaningful when common processing paths actually execute. Use JFR to see which methods consume significant CPU time or are called frequently. If an important method is missing, check:

- Did the workload invoke the right feature?
- Did the data take the expected branch?
- Was the training duration long enough?
- Did a feature-flag configuration disable that processing path?
- Did a mocked dependency bypass the code that needed to be observed?

JFR and class logs are diagnostic tools; recording JFR itself does not replace AOT training. Avoid heavy profiler configurations during final performance measurements because instrumentation can alter behavior and resource usage.

## 11. Creating the AOT cache after selecting the workload

### One-step approach: automatic training and assembly

JDK 26 supports creating the cache with a single command:

~~~bash
java -XX:AOTCacheOutput=app.aot -jar app.jar
~~~

In the default AOTMode=auto mode, when AOTCacheOutput is specified, the JVM switches to training mode. The application runs with the training workload. When the process exits, the JVM launches a second JVM to perform assembly and write app.aot.

Therefore, for a continuously running service, provide a controlled way to end the training run after the workload finishes. Do not leave the training process running indefinitely waiting for the cache to appear on its own.

The one-step approach is convenient, but the assembly JVM uses additional resources. Per Inside Java guidance, the assembly process can use a heap of the same size as the training heap; the environment needs to account for peak memory near double the configured heap. If the machine or container is RAM-constrained, cache creation may fail due to insufficient resources.

### Three-phase approach: separating training and assembly

If you need tighter resource control or want to run assembly on a larger machine, separate the two steps:

Training:

~~~bash
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar
~~~

Assembly:

~~~bash
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -cp app.jar
~~~

In the training step, run the application and representative workload, then terminate the process. The JVM writes observed data to app.aotconfig.

In the assembly step, the JVM reads the configuration file and produces app.aot. The application itself is not executed during the assembly phase.

You can run training on an instance with the same OS and CPU architecture as production, and then run assembly on a larger instance on the same platform. This is useful when the training machine has limited RAM but the workload needs to reflect the deployment environment.

### Production run

At deployment, point the JVM to the cache:

~~~bash
java -XX:AOTCache=app.aot -jar app.jar
~~~

In the default auto mode, the JVM tries to load the cache. If the cache is incompatible, the JVM continues running the application without using the cache. This is the right behavior for production because AOT cache is an optimization, not a requirement for correct operation.

When fail-fast verification is needed in a test environment, you can use:

~~~bash
java -XX:AOTMode=on -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
~~~

The on mode reports an error and stops if the cache cannot be loaded. Do not enable this mode blindly in production if the environment can inject unexpected JVM options or agents.

## 12. Compatibility conditions between training and production

An AOT cache is tied to a specific application and environment. Before creating the cache, confirm:

- Same JDK release; keep the same distribution and build across cache creation and usage.
- Same operating system and CPU architecture.
- Same application artifact and corresponding dependencies.
- Classpath, JARs, or module path declared consistently.
- JVM options affecting the AOT cache are compatible across training, assembly, and production.
- Agents or class-transforming tools do not alter class structures in a way the cache does not support.

An AOT cache is created for a specific application by classpath, -jar, or module path. When changing artifacts, adding or upgrading libraries, switching JDK releases, changing OS/CPU architecture, or modifying incompatible configuration, regenerate the cache.

For the classpath, prefer an explicit list of JARs rather than wildcards, directories, or nested JARs. The production classpath must include the components recorded during training. Preserve JAR timestamps across training/assembly if the build pipeline needs to reuse the same artifacts.

Some JVMTI agents or class transformations can render the cache unusable. If the JVM skips the cache, inspect the AOT logs rather than assuming the cache is still taking effect.

## 13. Relation to GC in JDK 26

JDK 26 includes JEP 516 – Ahead-of-Time Object Caching with Any GC. Before this change, object representation in the AOT cache was tied to specific garbage collectors and heap configurations. JDK 26 adds a GC-independent object cache format, allowing AOT object caching to work with any HotSpot collector, including ZGC.

What this means for workload selection:

- If production uses ZGC for low-latency requirements, AOT cache can still be used.
- If production uses G1 or another collector, still measure startup and warmup on the target collector.
- Do not switch GCs solely to make the cache compatible.
- Use a GC configuration close to production during training to more accurately evaluate deployment behavior, even though JEP 516 broadened object cache compatibility.

The AOT cache can use a GC-specific object format for fast memory mapping or a GC-agnostic/streamable format to materialize objects for the running GC. The streamable format can require extra CPU at startup; let the JVM pick the default first, and only force advanced options after benchmarks prove a benefit.

## 14. Evaluating whether training is representative

You cannot confirm a good workload merely because the .aot file was created. Evaluate using two kinds of evidence.

**Coverage evidence:**

- Important startup classes appear in class-loading logs or JFR.
- Endpoints, message types, and background tasks within the optimization scope were executed.
- Key methods appear in profiles as expected.
- Not many classes from test frameworks, mocks, or diagnostic tools unnecessary in production are present.

**Performance evidence:**

- Compare startup-to-ready between uncached and cached runs.
- Measure warmup to target throughput/latency thresholds.
- Measure multiple times with the exact same artifact, JDK, CPU, RAM, and JVM options.
- Test both cold start and warm start if the environment differs in filesystem page cache state.
- Track CPU, heap, RSS, and assembly time.
- Verify the JVM actually loads the cache via AOT logs.

Do not measure only time to `main`. For servers, the key milestone is when readiness signals that the application can accept requests. If AOT makes startup faster yet the first request remains slow because methods were not profiled, add workload coverage for that path.

## 15. Common workload selection mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Running only health checks | Cache lacks classes and methods of business flows | Invoke key endpoints and features |
| Running the entire test suite | Loads many test/mock classes unused in production | Pick targeted smoke and integration scenarios |
| Using request ratios unlike production | Method profiles skew away from real runtime | Use real metrics/logs to allocate workload |
| Training too short | Hot methods are not observed sufficiently | Increase duration in a controlled way, check JFR |
| Training with peak stress tests | Profiles can be dominated by abnormal load | Use typical workloads and add high-load scenarios only if truly important |
| Running on production data with side effects | Transactions, emails, or messages generated repeatedly | Use staging/sandbox and safe data |
| Changing artifacts after training | Cache no longer matches the application | Regenerate the cache from the exact release artifact |
| Looking only at `.aot` file presence | Cache may be incompatible or skipped by the JVM | Use AOT logs and verify the production run |
| Enforcing AOTMode=on everywhere | Application may fail to start when cache cannot be used | Use auto in production, on for fail-fast checks |

## 16. Pre-release cache checklist

- [ ] Workload built from real usage data or a validated production model.
- [ ] Startup paths and critical features executed.
- [ ] Request ratios, data sizes, and concurrency levels are appropriate.
- [ ] Side effects isolated; no production data or accounts used to generate test transactions.
- [ ] No excess loading of test frameworks, mocking frameworks, or tools not run in production.
- [ ] Class loading and method profiles verified via logs/JFR.
- [ ] Training and production use the same JDK release, OS, and CPU architecture.
- [ ] Artifacts and classpath/module path kept consistent.
- [ ] Sufficient memory accounted for during the assembly phase.
- [ ] Verified via AOT logs that the JVM actually loads the cache.
- [ ] Benchmarked startup-to-ready, warmup, CPU, and memory against an uncached baseline.
- [ ] Process in place to regenerate the cache when builds or dependencies change.

## Conclusion

The training run determines which classes, method profiles, and objects can be prepared for the AOT cache. A good workload must reflect both the startup path and real features, with request ratios, data, and concurrency close to production. Running only a health check is usually insufficient; running the entire test suite or an unrepresentative stress test can also make the cache unfocused. Use a metrics-based workload matrix, isolate side effects, inspect class loading and hot methods with JFR, and then confirm the cache loads and improves startup/warmup in the actual deployment environment. JDK 26 supports AOT object caching with any GC under JEP 516; the AOT cache remains an optimization dependent on the application, JDK, and platform, so it must be regenerated whenever those factors change.

## References

- [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483)
- [JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514)
- [JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515)
- [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
- [The java Command – JDK 26, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations – Inside Java](https://inside.java/2026/01/09/run-aot-cache/)
- [Performance Improvements in JDK 26 – Inside Java](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
- [AOT Caching: Netflix's Practice vs OpenJDK's Theory – Inside Java Podcast](https://inside.java/podcast/70/)
