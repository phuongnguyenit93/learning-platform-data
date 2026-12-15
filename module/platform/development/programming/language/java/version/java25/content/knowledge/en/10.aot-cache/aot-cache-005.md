# Selecting representative training loads for critical execution paths

HotSpot's **AOT cache** in Java 25 can reduce startup and warm-up times by preparing certain optimization data ahead of time from a training run. Cache quality depends heavily on **which execution paths the application actually traverses during the training phase**. Calling only the health endpoint once may leave the cache failing to reflect order creation, data queries, message processing, or branches heavily used when serving users.

This lesson belongs to the **AOT cache** chapter of the **Java 25** (`JAVA_VERSION_JAVA25`) track, titled **“Selecting representative training loads for critical execution paths”**. The content focuses on selecting scenarios, load weights, data, execution order, and verification criteria to confirm training is sufficiently representative before building the cache. Examples use the current JDK 25 AOT workflow, preferring the simplified syntax of **JEP 514** and distinguishing it from legacy AOT/CDS mechanisms or unnecessary preview/experimental features.

## 1. Which part of startup does the AOT cache solve?

A typical JVM must load classes, parse bytecode, link types, initialize runtime structures, and collect profiles when an application starts. Part of this work can be prepared ahead of time. The **AOT cache** is a container holding artifacts produced by ahead-of-time optimizations; in JDK 25, launcher documentation describes the cache as currently containing **Java classes and heap objects**. The cache reduces startup/warm-up work, yet **is not a native image, not a snapshot of the entire running application heap, and does not guarantee eliminating the JIT**.

The deployment workflow has three phases:

```mermaid
flowchart LR
    T["1. Training<br/>Run representative load"] --> C["AOT configuration<br/>statistics/metadata"]
    C --> A["2. Assembly<br/>Create .aot cache file"]
    A --> P["3. Production<br/>Boot with cache"]
    P --> M["Measure startup, warm-up,<br/>latency, and throughput"]
```

| Phase | What happens | Question to answer |
| --- | --- | --- |
| **Training** | JVM runs the app with the chosen workload and collects optimization info | Were the paths needing optimization exercised? |
| **Assembly** | JVM uses training data to create the AOT cache | Was the cache created successfully for the exact build/runtime? |
| **Production** | JVM starts and tries loading the cache | Is the cache compatible, used, and improving SLOs? |

**Training load** is not a load test to find peak capacity limits. The goal is letting the JVM observe **the right classes, objects, and critical processing paths** in a controlled run. Infinitely increasing requests/second does not mean a better cache.

## 2. Separating AOT cache, CDS, and AOT method profiling

These terms are related but should not be lumped together:

| Mechanism | Role | Keep in mind |
| --- | --- | --- |
| **CDS (Class Data Sharing)** | Shares pre-processed class data, reducing part of class-loading work | A predecessor foundation/concept to AOT cache; traditional CDS archives have their own workflow and limits |
| **AOT cache** (JEP 483, JEP 514) | Container for AOT artifacts; Java 25 offers more ergonomic CLI for training, assembly, and usage | Cache is tied to application, JDK release, OS, and CPU architecture |
| **AOT method profiling** (JEP 515) | Makes method-execution profiles from a prior run available as soon as the JVM starts so the JIT gets earlier info | A profiling improvement tied to AOT; must not be mistaken for compiling the app into a native executable |

JEP 514 simplifies cache creation commands for common use cases. JEP 515 improves availability of method profiles at startup. When planning training, always consult JDK 25 documentation and actual logs to see which artifacts are created/loaded in your configuration. Do not assume a cache file contains every kind of profile or pre-compiled machine code.

## 3. Start from product questions and operational data

Do not pick a training workload just from controller names or an endpoint list. First identify **which paths affect startup readiness, time-to-first-useful-request, and user experience**.

Example of an e-commerce application:

```text
Application startup
  -> load configuration
  -> initialize repositories / clients
  -> readiness

Critical request paths
  -> GET /catalog
  -> POST /orders
       -> validate cart
       -> check inventory
       -> persist order
       -> publish OrderCreated

Async/background paths
  -> consume OrderCreated
  -> generate invoice
  -> send notification
  -> scheduled reconciliation
```

Gather evidence from authorized staging/production observability:

- **Frequency:** request rate per route, message rate per event type, scheduled job cadence.
- **Criticality:** SLOs, revenue flows, critical admin actions, recovery flows.
- **Latency:** p50/p95/p99 and time to readiness/first useful request.
- **Errors and alternative branches:** validation failure, cache miss, dependency timeout, retry, and fallback.
- **Startup load:** configuration, schema metadata, repository mappings, serializers, client initialization.
- **Conditionally loaded components:** feature flags, tenant configurations, optional plugins/modules.

JFR, application metrics, traces, and structured logs can help identify execution paths. Observational data is used to **build the inventory and weights**, not to copy real payloads or secrets into the training environment.

## 4. Cataloging critical paths

A **critical path** is a processing sequence that is meaningful operationally or for business logic. It may cross multiple classes, modules, dependencies, and conditional branches. Catalog them before writing training scripts:

| ID | Execution path | Frequency/priority | Why important? | Evidence needed |
| --- | --- | --- | --- | --- |
| P01 | Startup → readiness | Every startup | Impacts scaling/rollout time | App ready, background components initialized |
| P02 | Popular catalog reads | High | High-traffic request path | Controller/service/repository/serializer triggered |
| P03 | Successful order creation | High, high business impact | Primary critical path | Validation, inventory, persistence, event publish |
| P04 | Rejected order creation | Medium, key for reliability | Common error branch | Exception mapping, error response |
| P05 | Consumer handles OrderCreated | Per message rate | Async path following request | Deserializer, listener, transaction, handler |
| P06 | Slow or timed-out dependency | Lower but affects SLO | Needs fallback/retry coverage | Timeout, error branch, retry policy |
| P07 | Periodic reconciliation | Scheduled | May never appear in HTTP traffic | Scheduler and batch logic |
| P08 | Admin/report export | Low or periodic | May use distinct code paths | Query, mapping, streaming/export |

Not every path needs equal weight. A rare yet high-risk path (such as onboarding a new tenant or recovering messages) may warrant a dedicated training iteration so its classes and branches get activated.

### Pragmatic prioritization

| Group | Criteria | How to include in training |
| --- | --- | --- |
| **Must-cover** | Directly affects startup/readiness or core business flows | Mandatory in every training run |
| **High-value** | High frequency or significant impact on p95/p99 | Repeat according to expected load share |
| **Risk path** | Uncommon yet vital for recovery/failure/security | Trigger controlled execution at least once if possible |
| **Optional/cold** | Rare tasks, optional modules, admin | Include only if actually needing optimization or within budget |

**Code coverage does not equal AOT training coverage.** A test suite might touch many lines of code without creating workloads, object graphs, or execution distributions similar to production. Conversely, a training run does not replace unit/integration/security tests and does not prove business correctness.

## 5. Selecting load weights instead of calling each endpoint once

A representative workload should match the **real usage distribution** closely enough. If production has 70% catalog reads, 20% order creations, and 10% status lookups, training should not run each flow exactly once and treat all three as equally weighted.

Example workload mix for a training run:

| Scenario | Illustrative target share | Runs in 1,000 operations |
| --- | ---: | ---: |
| Catalog reads | 70% | 700 |
| Successful order creations | 20% | 200 |
| Status lookups | 8% | 80 |
| Controlled rejected orders | 1% | 10 |
| Dependency timeout/fallback | 1% | 10 |

These are **hypothetical numbers illustrating load splitting**, not recommended ratios for every application. Replace them with real measurements while keeping mandatory/risk paths running enough times to trigger relevant code.

If you want to express weight as a priority score, you can use:

\[
\text{priority(path)} =
\text{frequency} \times
\text{business impact} \times
\text{startup relevance}
\]

These coefficients are internal judgments, not a JVM formula. Use them to **order workload design**, rather than turning them into an unverified mathematical optimization target.

### Why not repeat a single request millions of times?

- It can heavily skew profiles toward a single path.
- The cache may miss classes/objects of other modules or branches.
- Training drags on and consumes resources without improving representativeness.
- If the request has side effects, it can create junk data or trigger duplicate tasks.
- Artificial load can warm business caches or dependencies in ways unlike a production boot.

Pick a **small set of scenarios with sensible weights**, repeated enough to stabilize needed statistics with clear time/load bounds.

## 6. Covering startup, warm-up, and post-readiness paths

Do not pick only requests that happen after the application is already warm. A good workload typically has three layers:

```mermaid
flowchart TD
    A["Cold process start"] --> B["Startup path"]
    B --> C["Readiness checks"]
    C --> D["Warm-up workload"]
    D --> E["Steady-state mix"]
    E --> F["Important background / async paths"]
    F --> G["Stop training and assemble cache"]
```

| Phase | What to trigger | Purpose |
| --- | --- | --- |
| Cold start | Application bootstrap, configuration, DI, ORM/serializer metadata, client setup | Observe classes and objects needed at startup |
| Readiness | Health/readiness logic, mandatory dependency connections | Reflect when an instance is ready for traffic |
| Warm-up | Early requests along critical paths | Activate classes/objects absent during startup |
| Steady-state | Request/message mix near real distribution | Cover key processing flows under load |
| Background | Important scheduled jobs, consumers, async workers | Avoid missing code executing outside HTTP requests |

**Do not use a fake warm-up loop as a proxy for all traffic.** If a module only initializes upon receiving a message, training must publish a test message and let the consumer handle it. If a feature is only enabled for certain tenants, use fixtures representing that configuration.

### Note on cold caches and business caches

Training should generally reproduce the startup conditions you want to optimize. If the app uses Redis, local caches, or database buffer caches, explicitly note their state. A training run starting with already-warm business caches may skip important cache-miss paths; conversely, flushing caches mid-run can cause unrealistic load. You do not have to force every cache cold: choose states matching your target and real operations.

## 7. Covering data variants and processing branches

One endpoint can lead to different code paths depending on data. Training with a single fixture can miss important serializers, validators, mappers, or business branches.

Example for `POST /orders`:

| Variant | Why consider? | How to include in training |
| --- | --- | --- |
| Single-item order | Common path, small payload | Use frequently in traffic mix |
| Multi-item order | Collection/mapping and summation | Run several representative iterations |
| With discount code | Different pricing/tax branch | Use valid test coupons |
| Out-of-stock item | Rejection/compensation branch | Trigger a controlled number of times |
| New customer | May trigger profile initialization | Fresh fixture, no real PII |
| Existing customer | Different query/cache path | Use deterministic seeded data |
| Missing/invalid payload | Validation and error mapping | Intentionally send invalid requests |
| Dependency timeout | Retry/fallback/exception path | Stub dependency to avoid long waits or system damage |

You do not need every data combination. Pick variants activating **meaningful code branches**, guided by production telemetry, test coverage, and changes in the application release.

### Training data must be safe and reproducible

- Use synthetic or de-identified data; never pull raw payloads containing PII/credentials from production.
- Version and seed fixtures so training runs are reproducible.
- Isolate tenants, order IDs, and event IDs in test namespaces to avoid data collisions.
- Cap record counts and retention; clean up fixtures per test-environment procedures.
- Never put access tokens, private keys, passwords, session cookies, or secrets in training configs.

The goal is **realistic data distribution and structure**, without bringing real sensitive data into training.

## 8. Designing workloads for async, messaging, and scheduled jobs

A server application rarely handles only HTTP. If training runs only endpoints, consumer, serializer, retry handler, and scheduled job classes may remain untriggered.

| Workload type | Example | How to train |
| --- | --- | --- |
| Message consumer | `OrderCreated`, `PaymentAuthorized` | Publish test messages to sandbox broker and wait for handler completion |
| Async executor | Sending email, generating invoice, updating search index | Wait for task completion with timeout, verify worker actually ran |
| Scheduled job | Reconciliation, cleanup, daily report | Invoke supported entry points or configure short intervals in training profile |
| Retry/recovery | Transient dependency failure, message redelivery | Use stubs with bounded failure scripts; avoid infinite retry loops |
| Batch processing | Data import/export | Use batch fixtures with representative size and distribution |

**Do not simply publish messages and end training immediately.** Confirm the consumer received them and reached the intended code paths. Track via correlation IDs/test markers; wait for queue drain or completion signals with timeouts.

With external message brokers, training needs:

1. Dedicated broker/namespace for the training environment.
2. Dedicated consumer group or subscription to avoid interfering with real consumers.
3. Stable test message IDs and partitions/keys for reproducibility.
4. Verification that retry/dead-letter behavior does not loop endlessly.
5. Ending training only after mandatory flows finish processing.

Do not generate training load by publishing messages to production topics. Never let listeners send real emails, process payments, or create external transactions during a training run without sandboxes/stubs and deduplication safeguards.

## 9. Protecting against side effects and ensuring training idempotency

Training runs the **real application**, so any side effects in code can execute. Actions like payments, emails/SMS, shipment creation, audit logging, event publishing, or data deletion must be controlled.

| Side effect | Safeguard for training environment |
| --- | --- |
| Payment/refund | Payment sandbox or mock provider; use test merchant |
| Email/SMS/push | Mail sink, fake gateway, or intentional outbound blocking |
| Order/transaction creation | Dedicated test database, isolated data namespace, cleanup |
| Event publishing | Sandbox broker, test topic, test consumer |
| Partner API calls | Stub server or authorized sandbox endpoint |
| Webhooks | Mock endpoint, never real customer URLs |
| Data deletion/sync | Isolated fixtures, dry-run, or test database |
| Audit/logging | Redaction and short retention, free of secrets/PII |

Training workloads should be **idempotent** or resettable. If a command is re-sent during script retries, it must not create extra charges, send real notifications, or delete real data. This is a workload safety requirement, not a feature provided by the AOT cache.

### Distinguishing the training profile from production

You can use the same artifact and application config structure, yet dependency endpoints, credentials, and data must be **corresponding sandbox versions**. Document required differences so you know which components the cache was trained against. Do not accidentally build a cache from a classpath or feature-flag set different from the intended production deployment.

## 10. Writing a weighted training script

A scenario plan should be structured for easy review:

```yaml
training:
  application: "shop-service"
  build: "build-id-or-commit"
  jdk: "25.0.x+vendor-build"
  platform: "linux-x86_64"
  dataSet: "shop-training-fixtures-v3"
  phases:
    startup:
      enabled: true
    warmup:
      - path: "catalog.list"
        weight: 70
      - path: "orders.create.success"
        weight: 20
      - path: "orders.status.read"
        weight: 8
      - path: "orders.create.validation-failure"
        weight: 1
      - path: "orders.create.dependency-timeout"
        weight: 1
    asynchronous:
      - path: "notifications.consume-order-created"
        required: true
      - path: "invoice.generate"
        required: true
  safety:
    externalPayments: "sandbox"
    email: "sink"
    brokerNamespace: "aot-training"
    dataIsSynthetic: true
```

This is a **plan template**, not a config file read directly by the JVM. The `weight` field is interpreted by your script/load generator; the JVM does not read this YAML. Separating the workload plan from AOT flags lets reviewers see **which paths run, why they run, and what side effects exist**.

Each scenario should declare:

- **Precondition:** data state, tenant, feature flag, dependencies.
- **Action:** request/message/job to trigger.
- **Expected completion:** response, handler completion, or test status.
- **Weight/repetition:** intended share or iteration count.
- **Timeout:** wait limit for sync/async paths.
- **Side effects:** where data is written, messages sent, or external services called.
- **Evidence:** log markers, traces, counters, or test results confirming execution.

## 11. Measuring representativeness: sufficient paths and proper weights

After a training run, verify **which scenarios actually completed** instead of merely checking that the script ran.

### Workload coverage matrix

| Group | In plan? | Executed? | Completed? | Notes |
| --- | --- | --- | --- | --- |
| Startup/readiness | Not evaluated | Not measured | Not measured | No evidence yet |
| Read catalog | Not evaluated | Not measured | Not measured | No evidence yet |
| Create order success | Not evaluated | Not measured | Not measured | No evidence yet |
| Validation failure | Not evaluated | Not measured | Not measured | No evidence yet |
| Dependency fallback | Not evaluated | Not measured | Not measured | No evidence yet |
| Message consumer | Not evaluated | Not measured | Not measured | No evidence yet |
| Background/scheduled | Not evaluated | Not measured | Not measured | No evidence yet |

Do not mark **PASS** merely because an HTTP client got status 200. For async flows, verify the listener ran; for batches, verify batch completion; for retries, confirm the intended branch executed.

### Metrics to record

- Run counts per path and actual shares vs. target.
- Completion, timeout, and unexpected error rates across scenarios.
- Categories of classes/modules/serializers/clients activated (using appropriate observability tools).
- Training duration, CPU, heap, and volume of test data generated.
- Build ID, JDK vendor/build, OS/CPU, classpath/module path, and feature flags.

Coverage is **supporting evidence**; there is no universal class-percentage threshold guaranteeing an optimal cache. Prioritize critical-path coverage and consistency across training runs.

## 12. Proper AOT cache workflow with JDK 25

### Concise workflow for common cases (JEP 514)

For an application launched from a JAR, start training with:

```bash
java -XX:AOTCacheOutput=shop.aot -jar shop.jar
```

When `-XX:AOTCacheOutput` is specified and `AOTMode` is not overridden, default `auto` mode switches to **record**. The JVM runs the application to gather training data. With cache output set, the JVM launches a second JVM process for the **assembly** phase after recording ends.

To end training in a controlled way while the application is still running:

```bash
jcmd -l
jcmd <pid> AOT.end_recording
```

Replace `<pid>` with the training JVM's PID. `AOT.end_recording` stops recording and saves results to the file specified by `-XX:AOTCacheOutput` (and/or `-XX:AOTConfiguration`). Run `jcmd` on the same machine under a user/group authorized to control the process. Check assembly process logs and the generated cache file.

Then run production with the cache:

```bash
java -XX:AOTMode=auto -XX:AOTCache=shop.aot -jar shop.jar
```

In `auto`, the JVM tries loading the cache; if incompatible, it can continue without the cache. This mode fits production when the application must keep operating even if the cache cannot be used.

### Split configuration and assembly workflow when separate control is needed

If you want to store the training configuration separately and build the cache in an independent step:

```bash
# 1. Training: run workload, keep PID to control shutdown.
java -XX:AOTMode=record \
     -XX:AOTConfiguration=shop.aotconfig \
     -jar shop.jar

# 2. End training, write configuration file.
jcmd <pid> AOT.end_recording

# 3. Assembly: JVM builds cache from config without running app.
java -XX:AOTMode=create \
     -XX:AOTConfiguration=shop.aotconfig \
     -XX:AOTCache=shop.aot \
     -jar shop.jar

# 4. Production: use the cache.
java -XX:AOTMode=auto \
     -XX:AOTCache=shop.aot \
     -jar shop.jar
```

In the `create` phase, the application **is not executed**; the JVM reads the configuration file and writes artifacts to the cache. Use split phases only when pipeline/process control requires it; for common cases, `-XX:AOTCacheOutput` reduces steps.

### When to use `AOTMode=on`?

`on` is **fail-fast** mode: if the cache cannot load, the JVM errors and exits. Useful in CI/staging to catch mismatches; not the best default when production must keep serving requests. You can use `-XX:AOTMode=auto -Xlog:aot` to see why a cache is or isn't used.

## 13. Compatibility requirements and rebuilding the cache

Oracle JDK 25 documents that an AOT cache depends on the combination of:

1. **Application**: classpath, JARs, or module path.
2. **JDK release**: a cache built by one release is not assumed to work on another.
3. **OS and CPU architecture**.

If any component changes, **rebuild the cache**. Additionally, certain JVM options/agents can make a cache incompatible.

| Change | Action |
| --- | --- |
| JDK 25 build/security update or moving JDK 25 to another JDK | Rebuild and test cache against target JDK |
| JAR, dependency version, or classpath change | Rebuild cache |
| Module path/module graph change | Rebuild and verify resolution |
| OS or CPU architecture change | Build a separate cache for that platform |
| JVM flags/agent affecting class loading/instrumentation change | Verify compatibility; rebuild on mismatch |
| Runtime config changes without touching artifact/classpath | Evaluate impact; do not assume cache remains optimal |

**Do not share one `shop.aot` file across all containers, architectures, and build versions.** Bind the cache to build ID/JDK/platform, version its filename, and store alongside artifact provenance.

The cache is an optional optimization. If it fails to load, the program must still work functionally without cache. Avoid deployment setups that depend on an AOT cache always existing just to boot successfully.

## 14. Evaluating whether the cache actually improves critical paths

Good training does not automatically mean faster production. Compare **same artifact, same environment, and same workload** between:

- **Baseline:** run JDK 25 without specifying a cache.
- **Candidate:** run the same JDK/app with the cache created from the chosen workload.

Measure at least:

| Metric | How to measure | Why needed |
| --- | --- | --- |
| Process start → readiness | Timestamp from start to readiness | Reflects scaling/rollout speed |
| Time-to-first-useful-request | Time until first business request meets SLO | Distinguishes readiness from real service capability |
| Initial request latency | p50/p95 and retry counts | AOT can affect warm-up |
| Warm-up duration | Time until latency/throughput stabilize | Evaluates post-startup gains |
| Throughput and p95/p99 | Same concurrency, dataset, request mix | Ensures faster startup doesn't hurt steady-state |
| CPU/heap/GC | Measure in the same time window | Detects overhead costs |
| Cache load result | `-Xlog:aot` logs | Verifies JVM actually used cache |

Procedure:

1. Run warm-up/measurement in repeatable scripts, separating cold starts from warm OS/page-cache runs if needed.
2. Keep container limits, CPU quotas, heap, environment variables, dependency versions, and database/broker states identical.
3. Run multiple baseline/candidate rounds, alternating or interleaving order to reduce environmental drift.
4. Record p50/p95/p99, medians across runs, and variance; never conclude from one run.
5. Verify the cache loaded successfully. A “candidate” run whose logs report no cache used is not an AOT measurement.
6. Set minimum gain thresholds relative to cache build/storage/distribution costs; if SLOs don't improve, consider dropping the step.

Do not look solely at total startup time. If the app becomes ready sooner yet initial requests remain slow, the training mix may need to emphasize those request paths. If the cache speeds startup while hurting steady-state p99, find the root cause before rolling out.

## 15. Common training design mistakes

### Running only health checks

Health endpoints may never touch repositories, serializers, business logic, consumers, or key dependencies. Include meaningful critical paths instead of treating readiness as a complete workload.

### Running only one happy path

Validation, fallbacks, timeouts, retries, and varied data can trigger different classes/branches. Pick key branches by frequency and risk rather than every combination.

### Running synthetic loads unlike production

A tight loop over a single record can produce skewed profiles. Use a reasonable data mix and concurrency, document differences from real traffic, and validate with an independent workload.

### Training without waiting for async completion

Scripts exiting right after publishing a message can miss handlers. Wait for completion/queue drain with a timeout and verify via test markers.

### Training causing real side effects

Hitting real payment/email/webhook services during training can create duplicate transactions or leak bad data. Use sandboxes, sinks, stubs, and idempotent fixtures.

### Building cache from a different build

Training on one commit while deploying a newer artifact can render the cache incompatible or unrepresentative. Build the cache from the exact deployable artifact and record provenance.

### Failing to verify cache loading

If production `auto` mode falls back to uncached execution, the app still runs. Without checking `-Xlog:aot`, teams might assume the cache is active when it isn't.

### Treating AOT training as tests or benchmarks

Training only gathers optimization data. You still need unit/integration/contract/security tests, load tests, and independent performance measurements.

## 16. Hands-on lab: building a training mix for an e-commerce app

### Context

A Java 25 application `shop-service` provides:

- `GET /catalog` to read product data.
- `POST /orders` to create orders, check inventory, and publish events.
- Consumer `OrderCreated` to generate invoices and send notifications.
- Periodic job `reconcilePayments`.

The goal is to build an AOT cache for the exact deployable image/build, reducing startup and warm-up without triggering real payments or notifications.

### Tasks

1. **Gather evidence:** extract route/message shares, latencies, errors, and SLOs from authorized telemetry.
2. **Build critical-path inventory:** classify startup, catalog, create-order success, validation failure, consumer, reconciliation, and dependency fallback.
3. **Design workload mix:** assign weights matching traffic; add minimum iterations for critical risk paths.
4. **Prepare fixtures:** synthetic products, inventory, tenants, and orders; keep seeds for reproducibility.
5. **Isolate side effects:** payment sandbox, email sink, dedicated broker namespace, and test database.
6. **Write training scenarios:** precondition, action, expected completion, weight, timeout, and evidence per path.
7. **Run training:** use JDK 25 and `-XX:AOTCacheOutput`, triggering startup/warm-up/steady-state/async workloads; end with `jcmd <pid> AOT.end_recording` when needed.
8. **Verify assembly:** check cache file, logs, and build/JDK/platform metadata.
9. **Run candidate:** enable `-XX:AOTCache` in `AOTMode=auto`, verify `-Xlog:aot` confirms cache load.
10. **A/B benchmark:** compare startup, readiness, first request, warm-up, throughput, p95/p99, CPU, and memory under identical conditions.
11. **Evaluate coverage gaps:** if a critical path is missing or results fluctuate, refine the workload and rebuild the cache.
12. **Handover:** store manifest, workload plan, build provenance, cache artifact, and comparison report.

### Report template

| Item | Actual value | Status |
| --- | --- | --- |
| JDK vendor/build | Not measured | Not checked |
| App build/classpath | Not recorded | Not checked |
| OS/CPU/container | Not recorded | Not checked |
| Mandatory critical paths | Not listed | Not checked |
| Workload mix and data seed | Not listed | Not checked |
| Side effects isolated | Not verified | Not checked |
| Path completion rate | Not measured | Not checked |
| AOT cache artifact | Not created | Not checked |
| Cache loaded in candidate | Not verified | Not checked |
| Startup/readiness/first-request | Not measured | Not checked |
| Warm-up/throughput/p95/p99 | Not measured | Not checked |
| CPU/heap/GC | Not measured | Not checked |

Do not fill in hypothetical numbers in the report. Training is considered sufficient only with evidence that mandatory critical paths ran, async tasks completed, side effects were isolated, and the cache was built from the exact target artifact/runtime.

### Completion criteria

Learners complete the lab when they can:

- Explain why a training workload must represent **key shares and branches**, not just one endpoint.
- Produce a critical-path inventory, workload mix, synthetic data, and reproducible completion conditions.
- Ensure training sends no real transactions, pollutes no production data, and triggers no duplicate side effects.
- Create and use a cache with the JDK 25 workflow and verify cache compatibility/loading.
- Measure baseline/candidate on the same workload and make decisions backed by startup, warm-up, and SLO data.

## References

- [JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483): AOT cache foundation, training, and consistency across runs.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplified syntax for the AOT cache workflow in Java 25.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method-execution profiles available at JVM startup.
- [Oracle JDK 25 — The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): training/assembly/production phases, `AOTMode`, `AOTCacheOutput`, `AOTConfiguration`, and compatibility.
- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `AOT.end_recording` to finish training.
- [Oracle JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): summary of JDK 25 changes, JEP 514, and JEP 515.

**Conclusion:** An AOT cache only adds value when training activates **the paths that actually matter**. Select workloads from telemetry and SLOs, balance request/message weights, cover startup/warm-up/async and risk branches, use synthetic data, isolate side effects, and confirm completion. Then build the cache from the exact build/JDK/platform, verify the JVM loads the cache, and run A/B benchmarks under identical conditions. A reproducible, evidence-backed training plan optimizes startup/warm-up without trading away correctness or operational safety.
