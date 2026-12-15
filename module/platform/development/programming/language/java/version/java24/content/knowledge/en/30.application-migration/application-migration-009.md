# Staged Rollout, Metric Monitoring, and Rollback Preparation

> **Chapter:** Upgrading Applications to Java 24 · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 29/11/2026.  
> **Objective:** design an executable, safely reversible JVM upgrade plan: **inventory → baseline → test new runtime → compatibility testing → canary/blue-green deployment → monitor SLO and JVM metrics → promote or roll back**. Use Java 24 as the technical milestone because several major improvements began in that release; for **new production services in late 2026**, prioritize a **still-updated JDK**, such as **JDK 25 LTS**, or an organizationally approved target. **Non-LTS JDK 24 should not be picked as a long-term operational target** merely to adopt Java 24 capabilities.

## 1. Migration Mindset: Gated Rollout, Not Just Swapping `JAVA_HOME`

Moving from JDK 17/21 to JDK 24 or higher may require few source edits, yet runtime behavior and dependency layers can shift:

- **JVM startup and options:** removed/obsolete GC flags, `java.security.manager` can no longer be enabled, AOT/CDS/JIT artifacts may need regeneration.
- **Libraries and frameworks:** bytecode instrumentation, agents, ORMs, JSON libraries, JNI/FFM, native artifacts, and TLS providers may have changed compatibility.
- **Application:** date/time/number/locale formatting, serialization, reflection, concurrency, startup, or event ordering may shift.
- **Infrastructure:** JVM image, OS/libc/arch, CPU quotas, cgroup memory limits, health checks, certificates/truststores, and deployment environment.
- **Data:** if the same release alters DB schemas, message formats, or data signing/encryption, **downgrading the runtime does not automatically revert data state**.

**The Oracle Migration Guide recommends running the application on the new runtime before recompiling**, then iterating on dependency updates, compiling when needed, and analyzing with `jdeps`. This yields a rollback-friendly deployment principle:

> **Separate runtime upgrades from language/API, DB schema, and business-logic changes** in early phases. Limiting changed variables reveals where errors originate and keeps a clean path back to a known-stable release.

Sources: [Oracle JDK 24 — Preparing for Migration](https://docs.oracle.com/en/java/javase/24/migrate/preparing-migration.html), [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html).

### 1.1. Choosing Target Releases Based on Real Lifecycle

| Milestone | Status in late 11/2026 | How to apply |
| --- | --- | --- |
| **JDK 21 LTS** | Likely the current stable application baseline | Keep old image/artifact as fallback while maintained |
| **JDK 24** (03/2025) | Milestone introducing JEP 491, 484, 485, 483, 472, 486, and ML-KEM/ML-DSA; **non-LTS** | Use to understand compatibility/feature origin; do not default as new production target |
| **JDK 25 LTS** (09/2025) | LTS target after Java 24, includes standard APIs from 24 plus new additions | Strong choice for services needing long-term updates |
| **JDK 26** (03/2026) | Non-LTS, adds final-field mutation warnings | Test separately if on the upgrade path |
| **JDK 27** (09/2026) | Latest GA release as of 29/11/2026, **non-LTS** | Evaluate if newer features are needed while accepting a shorter upgrade cadence |
| **JDK 28** | Not yet GA as of 29/11/2026 | Do not describe future changes as already shipped in JDK 27 |

**LTS does not mean "updated forever".** Support and patching depend on vendor, service tier, update version, and end-of-life dates. Every release plan must record the **exact JDK vendor/build/update** and security-fix pipeline. Never plan rollback to an **unmaintained end-of-life runtime** as a permanent posture; if a temporary revert is unavoidable, enforce a risk closure deadline and a forward-patching plan.

Sources: [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html).

## 2. Separating Two Axes: Swapping Runtime vs. Changing Code/Features

Most rollback pain stems from changing **too many axes in a single deployment**. Separate them:

| Axis | Example change | Simple rollback possible? |
| --- | --- | --- |
| **A — JVM runtime only** | Run **identical application bytecode artifact** on JDK 25 instead of JDK 21 | **Conditional**: old artifact stays compatible, behavior/configs/state unchanged |
| **B — Dependencies** | Upgrade framework, JDBC/Netty/serialization lib, or Java agent | **Conditional**: artifact and protocols remain backward-compatible |
| **C — Java language/API** | Start using JDK 24 Stream Gatherers/Class-File API in built code | **Cannot** run directly on JDK 21; requires old build or separate rollback profile |
| **D — JVM performance options** | Enable AOT cache, compact object headers, swap GC | Flags/images can be reversed, yet **require isolated measurement** |
| **E — Persistent state** | DB migration, queue event schema, data encryption key format | May be **irreversible**, requiring expand/contract or safe data recovery plans |
| **F — Infrastructure/network** | TLS policies, base image, libc, CPU/memory requests, service routing | System-dependent; keep old bootable configuration ready |

### 2.1. Three Phases That Keep Rollback Straightforward

**Phase 1 — "Runtime swap"**: keep application bytecode and most dependencies unchanged, swap only the JVM image/update, and launch with equivalent settings. Replace only JVM flags that became invalid. **Do not alter schemas or adopt new APIs.**

**Phase 2 — "Dependency modernization"**: upgrade libraries that fail or lack new-JDK support while limiting business changes, rounding out test coverage and observability.

**Phase 3 — "Feature adoption"**: once operationally stable, adopt Java 24+ features incrementally in code with benchmarks. Each feature gets its own rollout; once newer classfiles/APIs enter the build, **downgrading the JVM to 21 may no longer run that artifact**.

```mermaid
flowchart LR
    A["Baseline: old JDK + app v1 + schema S1"] --> B["Canary: new JDK + app v1 + S1"]
    B --> C{"SLO & compatibility PASS?"}
    C -- "No" --> R["Roll back old runtime/image"]
    C -- "Yes" --> D["Upgrade dependencies with tests"]
    D --> E["Adopt Java 24+ APIs"]
    E --> F["Independent data/protocol migrations"]
    F --> G["Each step has its own gate + rollback"]
```

**Do not apply a single "rollback" label to all six axes.** Know whether you are rolling back **traffic**, **application image**, **JVM flags**, **database schemas**, **message contracts**, or **feature flags** — each has distinct mechanics and reversibility.

## 3. Recording Inventory and Change Metadata Before Deploying

At minimum, maintain a **migration record** like:

| Field | What to record | Illustrative sample |
| --- | --- | --- |
| Service, owner, on-call | Service name and go/no-go decision makers | `orders-api / platform + product SRE` |
| Source build | Commit/tag, JAR digest, SBOM/dependency lock | `git sha-... / sha256:...` |
| Runtime **before/after** | Vendor, exact `java -version` output, base image digest | `JDK 21.0.x → 25.0.x` |
| Java compile target | `--release`, classfile level, library bytecode minimum | `--release 21` during runtime-only step |
| Runtime launch | `java` path, flags, GC, Xmx/Xms, TLS policies, agents | `-XX:+UseG1GC`, `-Xmx1g` |
| Platform | OS/arch, libc, container, CPU/RAM quotas | `linux/amd64 2 vCPU 2GiB` |
| State dependencies | DB schema, broker consumers/producers, Redis cache, file formats | `schema S1; messages v2` |
| Baseline metrics | Throughput, errors, p95/p99, GC, CPU, RSS, startup | Timestamped report |
| Canary gate | Numeric thresholds and minimum sample counts | `p99 <= 1.2 × baseline`, absolute caps |
| Rollback artifact | Old image/digest, manifests, configs, cache policies | Image verified pullable and bootable |
| Decision rights | Who approves rollout, who can pause/roll back | `on-call + release owner` |
| Evidence | CI, JFR, GC logs, traces, DB checks, dashboard links | Stored in access-controlled system |

**Never store passwords, tokens, or private keys in migration records/logs.** Reference secret managers and record only **non-secret key IDs/certificate metadata** when needed.

### 3.1. Four Foundational Test Categories

1. **Static/compatibility:** Java bytecode level, deprecated/internal APIs, JNI native paths, removed flags, frameworks.
2. **Functional:** business workflows, JSON/serialization, JDBC transactions, authentication, TLS/certs, message formats.
3. **Nonfunctional:** startup/cold start, steady-state CPU/RSS/GC/latency, load bursts, leaks, container OOM, graceful shutdown.
4. **Operational/rollback:** deployment routing, readiness/liveness, graceful drain, schema coexistence, image/config restoration, and canary teardown.

**Never let operations discover Java 24+ source changes at rollback time**: compile targets and old-JDK runnability must be verified when designing the pipeline.

## 4. Java 24–27 Changes to Put in the Risk Register

Not every feature needs to be enabled; however, **changed defaults or new warnings** can affect an app even when it does not intentionally adopt Java 24 APIs.

| Milestone | Change to understand | Related tests |
| --- | --- | --- |
| **JDK 24 — JEP 486** | **Security Manager permanently disabled**; `-Djava.security.manager=allow/default` fails startup | Remove old flags/policies; confirm plugin/sandbox isolation moved to OS/process security |
| **JDK 24 — JEP 472** | JNI/FFM **native access warnings**, preparing tighter permissions | Scan `jnativescan`; test `--illegal-native-access=deny` and grant narrowly by module |
| **JDK 24 — JEP 498** | `sun.misc.Unsafe` memory-access methods warn; unsupported API | Upgrade dependencies, replace with VarHandle/FFM where appropriate |
| **JDK 24 — JEP 491** | Virtual threads no longer pin on `synchronized` in the old way | Measure scheduler, JFR `VirtualThreadPinned` (native/VM frames still pin); avoid gratuitous lock rewrites |
| **JDK 24 — JEP 490** | ZGC **non-generational mode removed** | Remove old flags and inspect GC logs |
| **JDK 24 — JEP 450** | Compact object headers **experimental** when opted in | Do not copy JDK 24 experimental flags across every release |
| **JDK 25 — JEP 519** | Compact object headers become a product feature yet remain non-default | A/B heap/RSS specifically on JDK 25 |
| **JDK 27 — JEP 534** | **Compact object headers enabled by default** on supported 64-bit HotSpot | Measure footprint, agents/JNI/Unsafe/JOL, class-count limits, and compatibility |
| **JDK 24 — JEP 483** | AOT Class Loading & Linking accelerates startup via app/runtime-specific archives | Regenerate AOT/CDS artifacts per image/JAR/flags; do not reuse stale caches |
| **JDK 24 — JEP 485, 484** | **Stream Gatherers / Class-File API are standard** | Adopt in code only after officially raising minimum runtime |
| **JDK 24 — JEP 478** | KDF API **preview in JDK 24** | Do not carry JDK 24 preview binaries across releases |
| **JDK 25 — JEP 510** | KDF API **finalized** | Use standard `javax.crypto.KDF` from JDK 25; test providers |
| **JDK 24 — JEP 496/497** | ML-KEM/ML-DSA via JCA | Test providers, trust, handshake/certs/interop if used |
| **JDK 26 — JEP 500** | Warnings on deep reflection mutating `final` fields, default `warn` in JDK 27 too | Update serialization/ORM/agents; test `--illegal-final-field-mutation=deny` |
| **JDK 27 — JEP 536** | JFR adds data redaction before events leave the JVM | Verify recording settings and policies; **keep access/retention controls** |

**Important:** This is a **risk discovery** matrix, not a recommendation to turn on every feature simultaneously. For example, on JDK 27, default compact object headers and JIT/GC improvements can alter memory footprint even with an unchanged app JAR; to explain metrics accurately, record **exact runtime flags**, not just JDK names.

**Preview/incubator** features in JDK 24 may change state or API signatures in subsequent releases. Do not try to run a JDK 24 preview binary on JDK 25/27 with `--enable-preview`. When non-standard features are needed, open a **separate versioned migration track**, rather than mixing them into a runtime-only canary.

Sources: [Oracle — Significant Changes JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Oracle — Significant Changes JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html), [Oracle — Significant Changes JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html), [Oracle — Final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html).

## 5. Baselines and Metric Gates Before Canary

**All thresholds below are gate-design examples, not mandatory SLA standards.** Substitute your service's real SLOs, resources, traffic, and statistics.

### 5.1. Recording Contextual Baselines

Capture at least **one steady post-warmup window**, one **high-load** window, and one **cold start/scale-up** check. For services with diurnal traffic cycles, baseline across multiple load tiers so you never compare a "9 AM canary" against "3 AM production".

| Group | Metrics to collect | Proper interpretation |
| --- | --- | --- |
| **Availability** | Successful requests / total eligible requests; 5xx and timeouts | Separate server errors from client cancellations, keeping classification uniform |
| **Latency** | Request p50/p95/p99 and max; p99 per critical route | Use histograms/traces; never take the **mean of per-pod p99s** as service p99 |
| **Throughput** | **Successful completed rps**, offered/requested rps, and concurrency | If actual throughput drops despite steady load-generator pressure → bottleneck exists |
| **GC** | STW pause p95/p99/max, total STW, GC cycles, allocation rate, Full/Degenerated | Do not add concurrent GC duration as STW |
| **Memory** | Live heap after GC, heap committed, process RSS, cgroup `memory.current`/peak, OOM | Low heap used does not imply low RSS/cgroup usage |
| **CPU** | Process CPU, node CPU, GC CPU if available, cgroup throttling | CPU % depends on quota/vCPU; record the denominator |
| **Threads & locks** | Thread count, virtual-thread scheduler backlog, monitor contention, DB connection waits | Many `WAITING` virtual threads are not automatically a bug |
| **Runtime** | Cold-start-to-ready, restart rate, readiness failures, JIT warm-up | Separate startup SLOs from steady state |
| **Dependencies** | DB latency/pool saturation, network errors, external API failures, queue lag | Isolate dependency outages from JVM bugs |
| **Security/correctness** | Failed authz, TLS handshakes, cert chain errors, signature/provider errors, data mismatches | **Never accept** a security regression even with great perf |
| **Cost** | RAM/CPU requests per pod, required replica count, storage/log volume | Optimize throughput/SLO/cost ratio, not raw RAM alone |

**Core formulas** (measured over the same window):

```text
availability = successful_eligible_requests / eligible_requests
error_rate   = failed_eligible_requests     / eligible_requests
actual_rps   = successful_completions       / wall_window_seconds
STW_fraction = total_nonoverlapping_STW_ms  / window_elapsed_ms
```

`STW_fraction` is not total **GC overhead**, since G1/ZGC/Shenandoah perform concurrent work or non-STW phases. When measuring request p99, use **aligned histogram buckets or raw spans**; never mathematically average per-pod p99 values.

### 5.2. Sample Gates for a Critical Endpoint

| Canary gate | Sample condition (customizable) | On breach |
| --- | --- | --- |
| **HTTP 5xx/timeout** | No higher than baseline + **0.2 percentage points** and within hard SLO | **Roll back/pause immediately** once data suffices or clear errors occur |
| **HTTP p99** | Within **1.20 × baseline p99**, and within hard SLO `300ms` | Pause, compare traffic mix and dependencies |
| **Completed rps** | At equal offered load, drop no more than **5%** | Investigate CPU/GC/pools, consider rollback |
| **Memory headroom** | `memory.current` stable below **80% cgroup limit** at test load | Pause; if approaching OOM, roll back |
| **GC max pause** | No Full GC causing SLO-breaching spikes | Inspect heap/GC; roll back based on actual impact |
| **Restarts/OOM** | **Zero** OOMKills or abnormal JVM restarts | **Roll back immediately**, preserving evidence safely |
| **Data/security** | **Zero** data corruption, authz bypass, or TLS downgrades | **Cut traffic / roll back immediately** |
| **Native/Unsafe warnings** | No new unowned/unmitigated warnings | Block promotion, update dependency/config |
| **Statistical confidence** | Sufficient request volume and duration for per-route p99 | Do not auto-promote an under-sampled canary |

All numbers — **0.2pp, 1.20×, 5%, 80%, 300ms** — are **design examples**, not benchmark results of this lesson. A 1% canary seeing 30 requests over 5 minutes **is insufficient** to validate HTTP p99; extend the window, raise controlled test traffic, or use synthetic loads and proper confidence intervals.

**Good gate design has two tiers:** **hard SLOs** (must never break) and **comparison against a control group** (to avoid misattributing shared downstream/global incidents). Define gate duration, sample sizes, consecutive breach counts, and **immediate hard-stops requiring no statistical wait** such as data corruption, security bypass, or JVM startup failure.

### 5.3. A "Good Canary" Compares Identical Workload Mixes

- Compare **the same endpoints/routes, query distributions, payload sizes, and auth paths**; never compare a canary receiving health checks against a stable pod handling heavy transactions.
- Keep CPU/Memory limits, per-replica concurrency, and GC flags equivalent when measuring **pure runtime impact**.
- Sticky sessions or long-lived gRPC/WebSocket connections can make **traffic weight ≠ actual request share**. Measure actual flow.
- For async consumers, monitor **queue lag, message redelivery, and exactly-once/idempotency assumptions** beyond HTTP metrics.
- Never ramp traffic just because CPU/RSS improved if **request p99, correctness, or written data** degraded.

## 6. Preparing Builds and Keeping the Ability to Revert to Old Java

### 6.1. Runtime First, Recompile Later

Oracle advises **running the program on the new JDK before recompiling**. Keep the existing application JAR during the runtime-only phase if compatible with the target JDK; Java code using official APIs generally enjoys strong compatibility, though never as an absolute guarantee.

```bash
# Inspect terminal/build agent JDK:
java -version
javac -version

# Inspect packaged artifact:
jar --describe-module --file app.jar

# Analyze JDK internal usage on the target JDK:
jdeps --jdk-internals --multi-release 25 --class-path "lib/*" app.jar

# Scan Java SE APIs deprecated-for-removal:
jdeprscan --release 25 --for-removal --class-path "lib/*" app.jar

# Inventory JNI/FFM in compiled code:
jnativescan --class-path "app.jar:lib/*" --release 25 --print-native-access
```

These commands are **Linux/macOS JDK 25 examples**, requiring valid JAR/dependency paths. **Windows uses `;` as classpath separator**; verify each tool's syntax via `--help`. `jar --describe-module` describes modules without certifying full compatibility. `jdeps` is a static analyzer that can miss reflectively loaded classes; `jdeprscan` locates deprecated Java SE APIs; `jnativescan` finds restricted native operations/declarations without proving **all code paths ran**.

Add runtime smoke/integration tests because **JNI/Unsafe warnings or reflection failures may trigger only when rare features run**.

### 6.2. Compilation Target Is Not the Runtime JDK

If building on JDK 25 while still needing **rollback to JVM 21**, target API/classfile level 21 initially:

```bash
# Example pure Java app with Java 21-compatible source:
javac --release 21 -d out src/com/example/Main.java
```

`--release 21` restricts the compiler to **Java 21** public APIs and classfile level; it **does not** magically add Java 24/25 APIs to a Java 21 runtime. Transitive dependencies may still ship newer bytecode or API calls, so always test **on a real JVM 21**, not solely on JDK 25.

Maven example for the **runtime-only** phase:

```xml
<properties>
    <!-- Output remains runnable on Java 21 if dependencies are compatible. -->
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Gradle Kotlin DSL example:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

Once the **new runtime is stable** and the organization retires the JDK 21 fallback, raise `--release` to 25 before using 24/25-only APIs. If source uses only Java 24 APIs, `--release 24` works, yet non-LTS JDK 24 **should not be a long-term rollback runtime**.

### 6.3. Guarding Against `UnsupportedClassVersionError` Before Rollback

A JAR containing classfiles compiled for Java 25 **cannot load** on Java 21 or 24, throwing `UnsupportedClassVersionError`. This is a **bytecode execution constraint**, unfixable with `-Djava.*` or `--add-opens`.

Options when preserving rollback to an older JDK:

- Retain the **known-good old artifact** built for the old JDK, along with SBOM/digest and launch config; on rollback, deploy **that old artifact**, not the new JAR.
- Or maintain a tested **dual-build** keeping code/dependencies compatible with the older target (only when genuinely needed and supported).
- If persistent data moved to a new format, running the old JAR alone **is insufficient**; a backward-compatible data plan is required.

**Java 24 preview** (`--enable-preview` and preview classfiles) is not a mechanism for cross-JDK binaries. Preview binaries run only on their matching release; source must be updated and recompiled when upgrading versions.

## 7. Layered Pre-Production Testing

### 7.1. Layer 1 — Launch and Compatibility Gate

Run the **same application artifact** sequentially on baseline JDK and target JDK in a test environment:

```bash
java -version
java -Xlog:help

java -Xms512m -Xmx512m \
  -Xlog:gc*=info,safepoint=info:file=vm-migration.log:time,uptime,pid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

**Mandatory checks:** clean startup, accurate readiness; zero `Unrecognized VM option`, `UnsupportedClassVersionError`, `NoSuchMethodError`, `InaccessibleObjectException`, `IllegalCallerException`, `UnsatisfiedLinkError`, or TLS initialization failures. On error, trace the **exact JDK/agent/lib/module/flag**, rather than slapping on broad `--add-opens=ALL-UNNAMED` to hide symptoms.

### 7.2. Layer 2 — Functional & Integration Gate

- **Auth/TLS/crypto:** verify truststore/keystore, CA chain, cipher suites, JWT/signatures, mTLS, and certificate revocation per policy.
- **Database:** transactions, time zones, JDBC driver, connection pool, batching/streaming, transaction rollback, and schema compatibility.
- **Serialization:** JSON/CBOR/Protobuf/Java serialization if used, field ordering, UTF-8 Unicode, locale/CLDR, data formats, and message consumers.
- **Native/libs:** JNI/FFM/JNA/JavaCPP, OS loader deps, `jnativescan`; trigger lazy-loaded first calls on every OS/arch.
- **Concurrency:** virtual threads, locks, deadlocks, memory visibility, thread-local contexts, interrupts/timeouts, graceful cancellation, and scheduler pressure.
- **Observability:** Java agents, tracing, metrics exporters, structured logging/JFR, GC parsers, actuator endpoints, and error handlers.
- **Failure paths:** DB outage, broker backlog, TLS handshake failure, packet loss, OOM pressure, OS signals, and restarts.

Do not stop at unit tests. Whenever an application uses networks, certs, DBs, or native libraries, **integration/E2E tests on the final runtime image** are mandatory gates.

### 7.3. Layer 3 — Future-Compatibility Gate

In **JDK 24–27**, ungranted native access emits **warnings** by default, yet strict mode can be tested:

```text
java --illegal-native-access=deny \
     --enable-native-access=com.example.nativebridge \
     -jar app.jar
```

**Note:** the example uses `-jar`, placing app code in the **unnamed module**; `com.example.nativebridge` only takes effect if that real module is resolved. For non-modular classpath JNI bridges, `ALL-UNNAMED` may be temporarily needed with security review, or the bridge can move onto the module path. Never copy this snippet blindly without verifying real module names.

Starting in **JDK 26**, if deep reflection mutates `final` fields:

```text
java --illegal-final-field-mutation=deny -jar app.jar
```

`deny` catches future incompatibilities early; it can cause the app **not to run**, so execute it in CI/staging first. `--illegal-native-access=deny` does not substitute for `--illegal-final-field-mutation=deny`; they enforce **two independent behaviors**. Never enable `allow` to silence warnings and claim readiness.

Sources: [Oracle JDK 27 — Native Access Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html), [Oracle JDK 27 — Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html).

## 8. Choosing a Rollout Strategy: Canary, Blue-Green, or Rolling?

| Strategy | How it works | Strengths | Risks to manage |
| --- | --- | --- | --- |
| **Canary / weighted routing** | Routes 1%, 5%, 25%... traffic to target JVM while baseline serves majority | **Contemporaneous** comparison and early traffic halt | Unrepresentative if user/sticky sessions/request mix differ |
| **Blue-green** | Runs two full pod/VM fleets, shifting traffic from blue to green | Fast traffic-layer cutover/rollback | Double resource cost; state/DB must stay compatible |
| **Rolling update** | Replaces pods/instances incrementally within surge/unavailable budgets | Simple orchestration integration, low idle capacity | Long mixed-version window; slow rollback if old images are evicted |
| **Shadow traffic** | Mirrors requests to target for observation (no user response returned) | Tests read/compute paths before live user traffic | Strictly prevent **write side effects/double payments** without isolation |
| **Feature-flag rollout** | Decouples new API/logic enablement from runtime deployment | Reduces per-feature blast radius | **Cannot** revert JVM startup, JNI, GC, or new bytecode failures |
| **Dark launch / synthetic** | Exercises target JVM with synthetic/read-only load | Early evidence with minimal user impact | Never fully mirrors live traffic distributions |

**Recommendation for JVM upgrades:** canary or blue-green with **baseline JVM kept warm**, **instantaneous routing revert**, and **revision-tagged metrics comparison**. For batch workers/queue consumers lacking HTTP routing, roll out by **partition, consumer group, or shard** with clear ownership and requeue/idempotency support.

### 8.1. Sample Deployment Stages

| Gate | Traffic to new runtime | Objective | Promotion criteria |
| --- | ---: | --- | --- |
| **G0 — preflight** | **0%** | Image/digest ready, rollback rehearsed, dashboards, schema compatibility | All critical tests PASS, on-call staffed |
| **G1 — synthetic/internal** | Test traffic only | Cold startup, TLS/certs, DB, native first use, probes | Zero correctness/security errors |
| **G2 — initial canary** | **1%** (example) | Early detection of rare/startup/GC/warmup errors | Sufficient requests and latency/error metrics |
| **G3 — expanded canary** | **5% → 25%** | CPU/RSS/GC under rising load, queue & DB effects | SLO/relative gates PASS at each tier |
| **G4 — controlled majority** | **50%** | Verify capacity, blast radius, and mixed-version coexistence | No resource regression, adequate soak duration |
| **G5 — full traffic** | **100%** | Drain traffic off stable while keeping rollback artifact ready | Post-cutover monitoring, hard SLOs healthy |
| **G6 — closeout** | 100% + stability window | Review and close migration | Report filed, old resources retired on schedule |

**Percentages 1/5/25/50/100% are illustrative only.** For low-volume services, 1% generates too few samples for p99; lengthen gates or inject controlled synthetic traffic. Services with strict latency SLOs may require **hours or multiple traffic cycles** per step; never auto-promote purely on a timer without evidence.

**Never equate traffic percentage with replica percentage.** Load balancers, session affinity, request durations, long-lived gRPC connections, and consumer partition assignments can skew actual work significantly. Dashboards must display **actual requests/sec per deployment revision**.

## 9. Monitoring JVM and Application Behavior Through Each Canary Step

A canary is safe only when dashboards **separate old revision from new revision** over the exact same time window. Do not wait for user complaints before turning on metrics.

### 9.1. Logging JVM Identity to Avoid Image and Build Confusion

Log **non-sensitive identity details** at startup, including runtime version/vendor, service build ID, key JVM flags, GC, and container revision. Optionally expose via internal status endpoints or startup logs:

```java
import java.lang.management.ManagementFactory;
import java.time.Instant;

public final class RuntimeIdentity {
    public static void main(String[] args) {
        System.out.println("startup=" + Instant.now());
        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.vendor=" + System.getProperty("java.vendor"));
        System.out.println("java.vm.name=" + System.getProperty("java.vm.name"));
        System.out.println("runtime.version=" + Runtime.version());
        System.out.println("availableProcessors="
                + Runtime.getRuntime().availableProcessors());
        System.out.println("uptimeMs="
                + ManagementFactory.getRuntimeMXBean().getUptime());
        // Commit, image digest, and environment should be injected from the pipeline
        // via controlled metadata, never taken from user input.
    }
}
```

**Never dump full `VM.system_properties` to public logs:** they can leak DB configs, credentials, or sensitive paths. Protect JFR and dump files similarly. `availableProcessors` may reflect cgroup quotas; for fair comparisons, also record external CPU requests/limits.

### 9.2. JVM Unified Logging for GC and Safepoints

Use identical format and retention for **baseline** and **canary**:

```bash
java \
  -Xms512m -Xmx512m \
  -Xlog:gc*=info,safepoint=info:file=/var/log/app/jvm.log:time,uptime,pid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Example uses POSIX shell; Windows PowerShell requires a single line or PowerShell line continuation. Verify `java -Xlog:help` on the target build for supported tags/levels. Do not carry Java 8 `-XX:+PrintGCDetails`/`-Xloggc` flags into new setups; Unified Logging is the supported mechanism.

**Reading and comparing:**

- **GC pauses**: count of STW pauses, p95/p99/max, total STW over identical duration; avoid double-counting sub-phases.
- **Concurrent work**: track duration and CPU cost separately without folding into stop-the-world totals.
- **Heap/live set**: after-GC occupancy, committed heap, allocation rate, Full GC or Degenerated GC.
- **Safepoints**: time-to-safepoint and operation time; not every safepoint is GC.
- **GC algorithm**: verify via startup log/`VM.flags`, avoiding comparing baseline G1 against new Shenandoah when isolating a JVM version bump.

**JDK 27's default compact object headers** can shift heap occupancy; **never explain RSS changes from GC logs alone**. Measure RSS/cgroup and CPU/throughput concurrently, accounting for native memory and metaspace.

### 9.3. JFR for Comparing CPU, Locks, Allocations, and Virtual Threads

Enable bounded recording:

```bash
java \
  -XX:StartFlightRecording=filename=/var/log/app/runtime.jfr,settings=default,dumponexit=true,maxsize=256M \
  -jar app.jar
```

While running with attach permissions:

```text
jcmd <PID> VM.version
jcmd <PID> VM.command_line
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
jcmd <PID> Thread.dump_to_file -format=json /var/tmp/canary-threads.json
jcmd <PID> JFR.check
jcmd <PID> JFR.start name=migration-incident settings=profile duration=2m filename=/var/tmp/incident.jfr
jcmd <PID> JFR.dump name=migration-incident filename=/var/tmp/incident-snapshot.jfr
```

`JFR.dump` works only while the recording still exists/hasn't been cleared; with `duration=2m`, the recording may finish before `dump` runs. Verify with `JFR.check` and inspect `incident.jfr`. **File paths are written by the target JVM process**, which may sit inside a container separate from the host.

Quick inspection:

```text
jfr summary incident.jfr
jfr print --events jdk.GCPhasePause,jdk.GarbageCollection incident.jfr
jfr print --events jdk.ExecutionSample,jdk.ThreadCPULoad incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark incident.jfr
jfr print --events jdk.SocketRead,jdk.FileRead incident.jfr
jfr print --events jdk.VirtualThreadPinned incident.jfr
```

If an event is absent, check `.jfc` settings/thresholds and `jfr metadata`; **never conclude an issue cannot happen** solely because a recording lacks that event. JDK 27 strengthens JFR redaction (JEP 536), yet **ACLs, retention, and artifact controls remain essential**.

### 9.4. Correlating Along a Single Timeline

```text
2026-11-29T09:00:00+07:00  rollout G2 1% started
2026-11-29T09:02:10+07:00  canary actual_rps: 80; stable actual_rps: 7,900
2026-11-29T09:03:20+07:00  canary p99=480ms, stable p99=180ms
2026-11-29T09:03:21+07:00  GC pause max 6ms, CPU throttling spiked
2026-11-29T09:03:22+07:00  JFR: ThreadPark + DB pool waits increased
2026-11-29T09:03:25+07:00  Gate FAIL → halt traffic ramp, investigate
```

**Data is purely hypothetical.** A `6 ms GC pause` does not explain 480 ms requests; **CPU throttling and DB pool waits** are stronger suspects. In postmortems, clearly label *observed*, *hypothesis*, and *verified* instead of claiming causation from timestamp proximity alone.

Sources: [Oracle JDK 27 — jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle JDK 27 — jfr](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html), [Oracle JDK 27 — Java launcher and Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 10. Decision Gates: Promote, Hold, or Roll Back?

Every rollout step needs an **explicit authority/mechanism to halt and roll back**, not just a red dashboard alert. Define three outcomes:

- **PASS / Promote:** all hard gates pass, sufficient samples, correctness verified, latency, throughput, CPU, and memory healthy.
- **HOLD / Investigate:** canary traffic too low, an anomalous metric lacks conclusive evidence, or a shared global/downstream incident is underway. **Do not increase traffic** during HOLD.
- **FAIL / Rollback:** clear hard-SLO breach, restarts/OOMs, data/security failures, startup/readiness failures, or statistically confident regressions.

### 10.1. Illustrative Rules — Not Native Kubernetes CRDs

Teams can document gate policies in YAML inside release records (this is **strictly an illustrative operational contract**, **not a CRD to apply directly to a cluster**):

```yaml
migration:
  target: "jdk25-lts-runtime-v1"
  control: "jdk21-stable-runtime-v1"
  service: "orders-api"
  owner: "platform-and-service-oncall"
  baseline_window: "30m, same day/time/load class"
  rollout:
    stages_percent: [0, 1, 5, 25, 50, 100]
    require_actual_request_coverage: true
    require_minimum_observations_for_p99: true
  gates:
    http_5xx_added_percentage_points_max: 0.2
    p99_relative_to_control_max: 1.20
    p99_absolute_ms_max: 300
    throughput_drop_fraction_max: 0.05
    cgroup_memory_limit_fraction_max: 0.80
    oom_killed_max: 0
    data_inconsistency_max: 0
    authz_bypass_max: 0
    startup_failures_max: 0
  insufficient_data: "hold"
  critical_gate_failure: "rollback"
  rollback:
    traffic_target: "jdk21-stable-runtime-v1"
    artifact_digest: "approved-and-verified-image-digest"
    data_contract: "S1-compatible"
```

Numbers and version names in this YAML are **examples**, not benchmark results. `p99_relative_to_control_max=1.20` applies to p99 across **equivalent request/route classes** and windows; hard SLOs still override relative ratios.

**p99 statistics require adequate sample size.** With only dozens of requests, a single outlier swings p99 wildly. Set `minimum_observations` from service volume and confidence targets. Crucially, never average per-instance p99 values; aggregate **compatible histogram buckets** or raw events rigorously.

### 10.2. Three Severity Tiers and Responses

| Tier | Examples | Response |
| --- | --- | --- |
| **STOP immediately** | Data corruption, auth bypass, wrong transaction outcomes, OOMKilled, crash loops, sharp error spikes | Cut new traffic to canary, execute planned rollback, preserve data/logs |
| **HOLD and investigate** | Slight p99 bump still under hard SLO, sparse canary traffic, CPU rise possibly from warm-up | Keep traffic weight fixed, gather JFR/GC/OS diagnostics |
| **Conditional PASS** | Metrics pass, representative request mix, adequate samples, no unaddressed new warnings | Advance traffic one tier and **re-evaluate** |

**Never wait for 10,000 requests once data corruption or a security bypass is observed.** Conversely, do not roll back a healthy JVM release merely because the **entire service** suffers a shared database outage; separate canary faults from shared incidents via the control group, while still honoring hard-stops on safety risks.

## 11. Preparing Rollback Before the Canary Receives a Single Request

**A viable rollback is a tested capability**, not a line in a doc saying "we can redeploy the old image".

### 11.1. Four Rollback Layers That Must Be Defined Separately

| Layer | How it is reverted | Must prove before rollout |
| --- | --- | --- |
| **L1 — traffic routing** | Load balancer/service mesh/ingress shifts requests back to stable revision | Weights shift rapidly; sticky sessions/long-lived connections drain cleanly |
| **L2 — runtime & artifact** | Redeploy exact old **image digest/JAR+JDK+flags**, never pulling `latest` | Image exists, registry reachable, startup/readiness succeeds |
| **L3 — feature/config** | Toggle feature flag off, adjust VM flags, TLS/provider settings, disable optional path | When flag takes effect; whether a **JVM restart** is required |
| **L4 — state & protocol** | Expand/contract, dual-schema readers, backfill/compensation | **Cannot** assume DB migrations have safe down-migrations |

**Never treat "rollback = re-run previous deployment" as valid** if schemas, payloads, or crypto formats evolved. A system can revert to JDK 21 yet **fail to read records written by the Java 25 service** in a new serialized form.

### 11.2. Prerequisites Before Opening G2 (Live Canary)

- **Stable deployment is running** or can be rehydrated with the exact image/digest, not garbage-collected from the registry.
- Retained the old **application JAR, toolchain/JDK image, configs, env references, certs/truststores, Java agents, and launch flags**.
- Executed a **rollback rehearsal** in staging against current DB/broker schemas, including cold starts.
- Traffic-switching control plane has an independent path from the canary (do not let a controller break on the same new JVM).
- For databases, maintain clear **snapshot/backup policies**, recognizing backups do not replace compatibility plans or recover every transaction losslessly.
- **Expected RTO and target RPO** are system requirements verified in drills, **never fabricated as 0**.
- Published **owners/on-call**, execution commands/mechanisms, and go/no-go criteria.
- Established communication channels and audit trails for traffic reduction, rollback, and incident closure.

### 11.3. Controlled Rollback Sequence

```mermaid
flowchart TD
    A["Gate FAIL or data/security risk"] --> B["Freeze rollout, disable auto-promotion"]
    B --> C["Shift new traffic back to stable revision"]
    C --> D["Drain in-flight, handle queues/idempotency"]
    D --> E["Verify stable has sufficient capacity"]
    E --> F{"Can stable read/write current schema & messages?"}
    F -- "Yes" --> G["Keep stable, roll back canary image/config"]
    F -- "No" --> H["Do not downgrade blindly: activate forward-fix / compatibility plan"]
    G --> I["Verify SLOs, correctness, error queues"]
    H --> I
    I --> J["Preserve evidence and write postmortem"]
```

**Principle:** Data/security failures may require **halting write traffic** or disabling a workflow rather than merely flipping traffic. You may need data reconciliation, a forward schema fix, or an approved backup restore. Never automatically run a "down migration" that drops newly written data.

### 11.4. Graceful Drain Matters as Much as Traffic Switching

In-flight requests on the canary may still be **writing to the DB or emitting events** when the load balancer stops sending new requests. During rollback:

1. Stop sending **new requests** to the canary via readiness/routing.
2. Allow **in-flight requests** to finish within an appropriate timeout, or handle controlled retries/idempotency.
3. For async consumers, revoke partition assignments and commit offsets/acks cleanly per protocol to avoid "read once, processed twice".
4. Confirm the **stable revision** has sufficient replicas/capacity; if previously scaled down, scale it up before cutting traffic back.
5. Monitor transactions and queues after cutover, not just HTTP dashboards.

**Never let a rollback drop or lose a committed transaction.** Where external side effects exist (payments, emails, file writes, external APIs), maintain matching reconciliation/compensation mechanisms.

## 12. Databases, Messages, and Persistent State: The Hardest Rollback Bottleneck

### 12.1. Expand–Migrate–Contract Instead of Destructive Schema Edits Alongside JVM Upgrades

Suppose the old app uses `full_name` while the new app uses `given_name` and `family_name`.

**Do not** simultaneously upgrade the JDK and drop `full_name`; upon rollback, the old app will fail SQL queries.

**Safer approach:**

1. **Expand:** add new columns via **non-breaking** schema migration; keep old fields.
2. **Dual compatibility:** update the app to read both old and new formats; if dual-writing, keep writes idempotent and resolve ordering/conflicts.
3. **Backfill:** migrate historical data with checkpoints, monitoring lag and reconciling counts.
4. **Runtime canary:** test the new JVM while both old and new apps read/write compatible schemas.
5. **Promote:** shift traffic through gates and verify data integrity.
6. **Contract:** drop old columns/schemas **only after the rollback window closes** and data sign-off is complete.

```text
S1: full_name
  |
  +-- expand: full_name + given_name + family_name
  |                (old and new versions coexist)
  |
  +-- backfill + consistency checks
  |
  +-- target JVM canary, old JVM still compatible
  |
  +-- contract S2 only after rollback window closes
```

Not every DB migration can be safely rolled back. `DROP COLUMN`, changing encodings, encrypting data with new keys/formats, incompatible event schemas, or altered semantics can render **old binaries unable to read data**. Projects need explicit **recovery/forward-fix** plans for such cases.

### 12.2. Async Messages and Rolling Deployments

While old and new versions run concurrently:

- **New producers** must not emit messages **old consumers** cannot read, unless versioned topics/queues and consumer migration plans are in place.
- **New consumers** must handle older in-flight backlog messages, including redeliveries, retries, and dead-letter queues.
- Maintain explicit **wire-format versioning**, unknown-field tolerance, event IDs, and idempotency keys.
- With Kafka partition assignments or queue worker pools, **canary replica %** does not equal message share. Measure partition ownership/lag and actual processed records.
- During rollback, do not rewind offsets blindly to "replay from start" if side effects are non-idempotent.

### 12.3. Key Formats and Cryptography

If a JDK upgrade also alters TLS providers, truststores, key derivation, ML-KEM/ML-DSA, or encryption formats, rollback can hit **interop mismatches**. Prepare:

- Versioning for key schedules, ciphers, signature algorithms, Key IDs, and certificate chains.
- Compatibility to **decrypt/verify old data** and **handle newly written data** if the stable revision takes over after rollback.
- TLS server/client interoperability across both revisions without weakening security policy.
- KMS/HSM permissions and certificate validity independent of binary rollbacks.

A rollback **must never automatically weaken TLS protections or skip certificate validation** just to restore availability.

## 13. Rehearsing Rollback Before Release Day

A **rollback drill** should use production-equivalent infrastructure:

| Case | Fault injected in staging | Expected outcome |
| --- | --- | --- |
| **JVM fails to start** | A removed VM flag on the target image | Startup gate blocks deploy; stable keeps traffic |
| **Incompatible classfile** | Put new artifact onto old JVM in drill | Catches `UnsupportedClassVersionError` **before** a real rollback needs it |
| **JNI/FFM denied** | Test `--illegal-native-access=deny` without grant | CI/integration FAIL, identifies caller module |
| **TLS/provider incompatibility** | Client restricted by matching cipher/CA | Readiness/integration FAIL, stable unaffected |
| **Memory pressure** | Set heap/cgroup limits too tight in staging | Autoscale/restart, memory/OOM gates trigger rollback |
| **Latency SLO** | Controlled synthetic load/latency injection | Gate HOLD/FAIL and traffic switch engage |
| **Mixed-version DB schema** | Both versions reading/writing expanded schema | Zero data loss, zero SQL errors, rollback reads cleanly |
| **Message replay** | Retry/redelivery after consumer cutover | Idempotency, offsets, and DLQs verified |
| **Traffic drain** | Long-lived sessions or in-flight requests | Zero dropped transactions or duplicate side effects |
| **Missing registry/image** | Pull exact stable digest in staging | Verified stored copy and artifact recovery plan |

**Never intentionally disrupt production** just to test rollback; stage controlled scenarios or use pre-approved chaos testing. Measure **detection → decision → stop new traffic → stable recovery → SLO stabilization** to learn your real RTO.

### 13.1. Concise Incident Runbook Template

```text
MIGRATION INCIDENT — orders-api
1. Record timestamp, old/new revisions, blast radius.
2. Freeze rollout/auto-promotion; open incident channel.
3. Check hard-stops (data integrity, security, OOM, restarts, SLO).
4. Route new traffic to STABLE; drain connections/consumers.
5. If stable lacks capacity: scale per pre-planned runbook before/during switch.
6. Never run destructive DB down migrations automatically.
7. Verify old revision reads current schema/message formats.
8. Collect bounded JFR/GC/app metrics, protecting sensitive data.
9. Monitor latency, successful rps, errors, OOM, DB/queue lag post-switch.
10. Decide to hold rollback or forward-fix; log owner/decision/evidence.
```

Where **stable is no longer compatible with persisted data**, pause at evaluation and execute the **prepared forward-fix**; never assume "traffic switched" means the incident is over.

## 14. Distinguishing Rollback, Forward-Fix, and Failover

| Action | When to use | Watch out for |
| --- | --- | --- |
| **Rollback runtime/application** | New JVM triggers bugs while old binary still matches data and protocols | Old JDK must still receive security updates; exact image must pull/boot |
| **Rollback traffic only** | Healthy stable cluster with capacity; new release failing | Connections and in-flight work must drain; state doesn't vanish |
| **Feature flag OFF** | Bug isolated to one feature while JVM is healthy | Does not fix bytecode incompatibility or VM startup errors |
| **Forward-fix** | Data/schema moved past revert point and a fast target patch exists | Needs risk control, tests, and approval; avoid reckless hotfixes |
| **Failover to another region** | Zone/region or infrastructure outage | Not equivalent to downgrading the JVM; check data sync/consistency |
| **Data restore** | Data corruption requiring backup recovery | RPO may be nonzero; requires reconciliation and explicit sign-off |
| **Suspend writes/read-only mode** | High integrity risk | Needs clear semantics for users and downstream jobs |

**Security risk during rollback:** an older JDK may lack patches present in the new JDK. When reverting to that runtime, operations must **assess exposure**, set a deadline to upgrade forward again, or pick a vendor-patched update of the old line. "Rollback succeeded" does not mean "all risks are gone".

## 15. Traps When Reading JDK Upgrade Numbers

| Observation | Misleading interpretation | How to verify |
| --- | --- | --- |
| Canary p99 looks poor right after deploy | "New JDK is always slower" | Separate warm-up/JIT/AOT/CDS; track cold-start SLOs independently |
| Canary HTTP p99 from 20 requests | "Enough data to judge p99" | Increase sample count, inspect latency histograms and confidence |
| G1 pauses drop yet throughput drops | "GC is definitely better overall" | Measure concurrent GC CPU, allocation/heap/RSS, actual completed rps |
| Heap used drops on JDK 27 | "Memory problems solved" | Measure RSS, cgroup memory, metaspace/native allocations; default compact headers |
| RSS rises while GC logs look clean | "Definitely a heap leak" | Distinguish committed heap, JIT code cache, thread stacks, native memory |
| 10,000 virtual threads `WAITING` | "Threads are deadlocked" | Check queue depth, I/O, scheduler, p99, and `VirtualThreadPinned` |
| Canary has fewer errors than control | "Canary JDK is healthier" | Compare matching routes/loads; control may have hit a separate downstream glitch |
| `--illegal-native-access` warning appears | "Adding `ALL-UNNAMED` fixes it cleanly" | Inventory native modules, grant least privilege, test `deny` |
| G1 vs. ZGC across revisions | "Performance shifted due to JDK version" | Hold GC and flags constant or isolate in separate benchmarks |
| Canary fails a business test | "Just give it more memory" | Check correctness/protocols; never tune JVM flags without evidence |
| Deploy succeeds yet rollback test fails | "Just swap the image back" | Check schemas/messages, key formats, and old artifact availability |
| JFR recording shows no pinning events | "Pinning never happens anywhere" | Check thresholds/event settings and native/VM frame code paths |
| Pods restart after cutover | "Kubernetes self-healed fine" | Investigate root JVM crashes, OOMs, readiness, data side effects, and SLOs |
| Blue-green flips in seconds | "RTO = a few seconds" | Include drain, stable startup, schema compatibility, and DB recovery |

**Never compare CPU % under differing CPU quotas**, nor memory under differing container limits. Reports must state **which variables were locked**, unavoidable differences, and confidence levels.

## 16. Continuous Alerting During the Post-Cutover Window

Even after `G5=100%`, do not immediately delete stable images or rollback artifacts. Maintain an operational **stability window** — spanning one or more peak traffic cycles — with alerts on:

1. **Critical:** data reconciliation mismatches, unauthorized access/security failures, lost transactions, OOMKilled, crash loops, unhandled fatal JVM errors.
2. **SLO:** per-route HTTP p99/p95, successful throughput, 5xx/timeouts, queue latency/lag, database availability.
3. **JVM:** GC pause p99/max, total STW, Full/Degenerated events, after-GC heap occupancy, CPU, cgroup RSS, code cache if relevant.
4. **Dependencies:** pool saturation, retry storms, throttling, circuit-breaker opens, TLS handshake/cert failures.
5. **Runtime drift:** mismatched vendor/JDK patch, image digest, missing JVM flags, agent versions, unsupported native libraries.
6. **Security posture:** unaddressed `Unsafe`/JNI/final-field warnings, disabled algorithms/providers differing from baseline, security advisories.

**A successful change must demonstrate:** request SLOs did not regress, resources stay within budget, correctness holds, and **the rollback path stays viable throughout the committed window**. Never close out a migration after a single `200 OK` health check.

### 16.1. Final Migration Comparison Report

| Measure | Stable JVM | Target JVM | Conclusion |
| --- | --- | --- | --- |
| Java vendor/build/image digest | … | … | State exact configuration |
| Actual successful rps | … | … | Identical offered load? |
| p95/p99 request latency | … | … | By critical route |
| Error/timeout rates | … | … | Measured concurrently |
| Cold start to ready | … | … | Separate warm-up |
| GC p99/max STW | … | … | Do not add concurrent phases |
| After-GC heap / RSS / cgroup peak | … | … | Equivalent limits and inputs |
| CPU/throttling | … | … | Equal quotas |
| Restarts/OOM/crashes | … | … | Zero regressions introduced |
| TLS/auth/data integrity tests | … | … | Hard gate |
| JNI/Unsafe/final-field warnings | … | … | Owned/mitigated |
| Rollback drill RTO/RPO | … | … | Measured in staging |
| Final go/no-go | … | … | Approved by whom, when |

**Never replace ellipses with guessed numbers.** Data must carry timestamps, dashboard/test run IDs, configuration descriptions, and confidence levels. Without a baseline, conclude only "no errors observed at tested load" — **never** claim "30% faster".

## 17. End-to-End Checklist from Preparation to Closeout

### Before Swapping the JVM
- [ ] Picked a **vendor-updated** target JDK, not defaulting to non-LTS JDK 24 in late 2026.
- [ ] Separated runtime, dependencies, source features, flags, data schemas, and infrastructure into distinct change axes.
- [ ] Recorded exact JDK vendor/build/update, image digest, app commit/JAR digest, and launch flags.
- [ ] Recorded compile target `--release`, ensuring stable/canary run compatible artifacts.
- [ ] Tested the **existing JAR on the new JVM before recompiling**, per the Oracle Migration Guide.
- [ ] Upgraded and tested dependencies/agents/native binaries; scanned with `jdeps`, `jdeprscan`, `jnativescan`.
- [ ] Reviewed relevant JEPs/runtime warnings: Security Manager, JNI/FFM, `Unsafe`, final fields, GC/compact headers.
- [ ] Tested TLS/PKIX, database/JDBC, message compatibility, timezones/CLDR, auth, virtual threads, and graceful shutdown.
- [ ] Baselined app SLOs + JVM/OS/resource metrics under identical workloads.
- [ ] Locked hard-stop, hold, pass gates, and minimum sample counts **before starting canary**.
- [ ] Retained stable deployment/image alongside a **rehearsed** rollback procedure.
- [ ] Confirmed DB/message schemas work across the **mixed-version window**, or documented a forward-fix/risk waiver.

### During Rollout
- [ ] Started with synthetic/internal traffic, then small canary tiers stepping up gradually.
- [ ] Dashboards separate revisions, actual traffic, routes, and session mixes.
- [ ] Monitored request p99/throughput/errors, GC, heap/RSS, CPU/throttling, DB/queues, and security.
- [ ] Compared against a **concurrent control group** and isolated shared infrastructure outages.
- [ ] Refused promotion on insufficient samples or unowned warnings/mismatches.
- [ ] On hard-stop: froze rollout, shifted traffic, drained connections, and verified recovery.
- [ ] Avoided running destructive DB down migrations merely to match an image rollback.

### After Full Cutover
- [ ] Maintained a stability window across full load cycles with clear alerts and on-call ownership.
- [ ] Retained stable images, backups, key/schema metadata, and fallback paths until the rollback window closed.
- [ ] Audited JFR/logs/traces against sensitive-data and retention policies.
- [ ] Ran business-result/data-reconciliation regressions, not just JVM performance checks.
- [ ] Evaluated real gains in **SLOs, capacity, cost, and safety**, not single isolated benchmarks.
- [ ] Adopted Java 24+ APIs/features only under separate feature rollouts after the runtime stabilized.
- [ ] Completed postmortem/decision logs: changes made, evidence, gates, decisions, rollback drills, and lessons learned.
- [ ] Scheduled **ongoing JDK security patch updates** and re-checked the risk register on every major bump.

## 18. Review Questions

**1. Why run the old app on the new JDK before recompiling?** Because it isolates the fewest variables, separating runtime compatibility from source/bytecode/dependency changes, matching Oracle's guidance.

**2. Should Java 24 be the long-term production target in late 2026 just to use Stream Gatherers or Class-File API?** Not by default. Java 24 is non-LTS; those standard APIs remain supported in JDK 25 LTS, so pick a runtime that still receives updates.

**3. If compiling with JDK 25 using `--release 21`, is rollback to Java 21 guaranteed?** Not necessarily. Dependencies, runtime behavior, native libraries, and data formats may still be incompatible. Test on the actual Java 21 runtime/artifact.

**4. Why can't per-pod p99 values be averaged to compute service p99?** Percentiles do not combine additively or via arithmetic means. Aggregate using compatible histogram bucket schemas or raw request durations.

**5. If CPU looks great yet HTTP p99 breaches a hard SLO, may the canary promote?** No. SLOs and business correctness outweigh any single favorable JVM metric.

**6. When should rollback happen immediately without waiting for more samples?** On data corruption, security bypasses, severe JVM crashes/restarts, OOMKilled, or clear transaction errors.

**7. Why shouldn't rollback drop newly added DB columns to match the old schema?** It can destroy data written by the new version or break concurrent instances. Use expand/contract and compatibility plans; apply destructive cleanups only after the rollback window closes.

**8. Can a feature flag replace a JVM rollback if startup fails with `Unrecognized VM option`?** No. Feature flags govern running code paths; you must restore the runtime/image/flags.

**9. Upgrading JDK 21 to JDK 27 while simultaneously enabling compact object headers and switching G1 to ZGC — can gains be attributed to JDK 27?** No. Multiple variables changed; run isolated GC/flag A/B tests or state the attribution limits clearly.

**10. Does a JNI warning on JDK 25 mean the app is immediately blocked?** Not by default. JDK 24–27 default to `warn` for ungranted native access, though `deny` mode should be tested early to prepare for future defaults while granting least-privilege per-module access.

**11. After shifting 100% traffic, can the old image be deleted right away?** No, wait until the approved stability/rollback window ends and ensure artifacts and data compatibility remain intact for rollback.

**12. Why measure both offered rps and completed rps?** To catch cases where a canary performs less actual work even when completed-request latency looks good or clients are dropping/timing out.

**13. Are JFR and GC logs sufficient to prove a migration caused no business regression?** No. Functional/E2E tests, data reconciliation, authn/authz, message contracts, and application traces are still required.

**14. If the old stable JDK no longer receives security patches yet the canary fails, what is the proper decision?** Assess exposure and choose a bounded temporary rollback with compensating controls, a forward-fix, or a patched build of the older line; never accept an unmaintained runtime as a permanent fixture.

## 19. Applicable Official References

1. [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/index.html): milestone changes introduced with Java 24.
2. [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): latest migration guidance as of 29/11/2026.
3. [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): **run before recompile**, update third-party libraries, inspect dependencies, and iterate on fixes.
4. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): Stream Gatherers, Class-File API, AOT, virtual threads, JNI/FFM restrictions, Security Manager, ZGC, `Unsafe`.
5. [Oracle JDK 26 — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): final-field mutation warnings, AOT/GC differences.
6. [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): default compact object headers, JFR and runtime changes.
7. [Oracle JDK 27 — Migrating from JDK 8 to Later Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): flags/GC, charset/locale, internal APIs, native code, and deprecated mechanisms.
8. [Oracle JDK 27 — Preparing for Final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html): `--illegal-final-field-mutation=deny` and inventory methodology.
9. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): compiler `--release` interactions and JVM launch flags, `-Xlog`, JFR, CDS/AOT/GC.
10. [Oracle JDK 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): VM identity, heap, thread dumps, JFR commands.
11. [Oracle JDK 27 — The jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): summary, print, view, metadata of JFR recordings.
12. [Oracle JDK 27 — The jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): analyzing modules/dependencies/JDK internal APIs.
13. [Oracle JDK 27 — The jdeprscan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): bytecode deprecation inventory.
14. [Oracle JDK 27 — The jnativescan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): scanning JNI/FFM and modules needing native access.
15. [Oracle JDK 27 — Virtual Threads Guide](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) and [JEP 491](https://openjdk.org/jeps/491): observing virtual-thread pinning on JDK 24+.
16. [JEP 486](https://openjdk.org/jeps/486), [JEP 472](https://openjdk.org/jeps/472), [JEP 498](https://openjdk.org/jeps/498), [JEP 500](https://openjdk.org/jeps/500): integrity/compatibility changes requiring tests.
17. [JEP 450](https://openjdk.org/jeps/450), [JEP 519](https://openjdk.org/jeps/519), [JEP 534](https://openjdk.org/jeps/534): progression of compact object headers JDK 24 → 25 → 27.
18. [JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483): impact on startup and artifacts used for JVM deployment.
19. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): choosing release/vendor support policies matching service lifecycle.

> **Remember:** A successful migration is never just an app running under a new `java -version` command. **Upgrade the runtime separately, keep compatible fallbacks, test on the final image, measure SLOs and JVM metrics by revision, ramp traffic through explicit gates, and rehearse rollback before taking live traffic.** While Java 24 marks when several key capabilities arrived, in late 2026 prioritize a **still-updated JDK like Java 25 LTS** for stable operations; adopt new APIs/preview/performance flags only with dedicated tests and independent failure handling.
