# Comparing Java 27 Changes Against Your Current Source Version

Upgrading an application to **Java 27** is not just changing `JAVA_HOME` or updating a number in a build file. What must be proven is: **do the source code, bytecode, libraries, runtime behavior, and operational procedures still meet the project's requirements?**

For example, a Java 21 application may run on JDK 27 without recompilation, yet still encounter issues with ORMs using deep reflection, removed startup flags, TLS, bytecode-reading agents, or differences in locale and performance. Conversely, an application compiled on JDK 27 cannot automatically run on a 21 runtime if it emits class files targeting 27.

This lesson belongs to the **Java 27 Upgrade and Compatibility** chapter of module **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge**. The task is **comparing Java 27 changes against your current source version**. The lesson does not assume the source baseline is always Java 8, 17, 21, or 25. Final features usable in Java 27 are distinguished from preview/incubator experiments and legacy mechanisms that should be eliminated rather than recommended for new adoption.

Learning objectives:

- Confirm the actual source version, build version, API level, and runtime.
- Distinguish source, binary, behavioral, and operational compatibility.
- Map changes from **baseline B** to Java 27 across all intermediate releases.
- Understand official JDK 27 additions and their stability levels.
- Use **`javac --release`**, **`jdeps`**, **`jdeprscan`**, and current JDK tools.
- Inspect dependencies, JVM flags, reflection, security, GC, locale, and native integration.
- Build a test matrix and evidence-based rollout/rollback process.

## 1. The Comparison Baseline Is Not Just `java -version`

A project often has multiple distinct Java version levels:

| Concept | Meaning | Illustrative Example |
|---|---|---|
| **Build JDK** | JDK running `javac` and build plugins | JDK 27 |
| **Source level** | Syntax/language features permitted | Java 21 |
| **API baseline** | Minimum Java SE APIs usable | Java SE 21 |
| **Class-file target** | Emitted bytecode level | Major version 65 |
| **Runtime JDK** | JVM and standard libraries at execution time | JDK 21 or JDK 27 |
| **Library baseline** | Minimum Java version promised by a library | Java 17 |
| **CI toolchain** | Actual Maven/Gradle/JDK in the pipeline | May differ from local machine |

For example: **compiling with JDK 27 using `--release 21`** is an intentional choice to keep shipping code that supports Java 21. To use APIs introduced only in Java 27, you must **raise the committed API and runtime floor** or build an explicit compatibility branching strategy.

Do not see JDK 27 in an IDE and conclude the application has completed migration.

## 2. Establish the Baseline Before Reading Release Notes

The baseline source of truth should be **verified project configuration and artifacts**, not developer memory.

Inventory the following:

1. **Minimum officially supported Java** advertised to users or internal services.
2. **JDK used to build and run production**, including update version and vendor.
3. **Maven/Gradle toolchains** along with compiler release/source/target settings.
4. **Runtime base images**, CPU architecture, OS, and container CPU/RAM limits.
5. **Dependency tree**, both direct and transitive.
6. **JVM options, Java agents, annotation processors, and JNI libraries**.
7. **Data formats** exchanged with databases and other services.
8. **Baseline metrics** for unit tests, integration tests, latency, GC, heap, and CPU.
9. **Rollback artifacts and environments**.

Example report:

| Attribute | Illustrative Value |
|---|---|
| Source/API baseline | 21 |
| Current build JDK | 21.0.x |
| Production runtime | 21.0.x |
| Trial target runtime | 27.x |
| Minimum runtime to retain | 21 |
| Post-migration plan | Keep API 21, switch runtime to 27 |
| Invariants that must not change | Public API, data formats, SLOs |

These numbers are **examples**, not the state of any specific project.

For multi-module repositories, confirm the baseline **per module**; avoid applying one blanket number if one module is a library supporting older Java while a backend service has moved to Java 27.

## 3. Java 27 and Release Milestones

**JDK 27 GA on 15/09/2026** corresponds to the **Java SE 27 / JSR 402** specification. It is a **feature release outside the standard LTS cadence**; production adoption also depends on your JDK vendor's support policy and organizational upgrade cycle.

Distinguish between:

- **Java SE 27 specification**: the language, standard API, and JVM contract.
- **JDK 27 implementation**: `javac`, `java`, JFR, GCs, runtime libraries, and tooling.
- **27.x updates**: bug fixes, security patches, timezone updates, and changes matching update policies.

When evaluating, use the **JDK 27 Release Notes** and **Oracle JDK Migration Guide 27** as primary sources, then cross-check release notes for **every intermediate release**.

**Do not confuse a feature present in Java 27 with a feature first added in Java 27.** For instance, virtual threads became final in Java 21, the FFM API became final in Java 22, and Markdown documentation comments arrived in Java 23.

## 4. Four Compatibility Layers That Must Be Verified

| Compatibility Type | Verification Question | Failure Example |
|---|---|---|
| **Source** | Does old source compile with the new compiler? | Syntax, keywords, removed APIs |
| **Binary** | Do prebuilt class files and JARs link with the new runtime? | `NoSuchMethodError`, `NoClassDefFoundError` |
| **Behavioral** | Do identical inputs yield correct behavior? | TLS, locale, timezone, serialization, concurrency |
| **Operational** | Do startup, builds, metrics, containers, and observability remain intact? | Removed JVM flags, unsupported agents, different GC |

**Source-compatible does not guarantee behavior-compatible.** For example, changing the default GC requires no Java source edits yet can alter CPU, pauses, and memory footprint.

**Binary compatibility is also asymmetric:** a Java 21 class generally runs on a 27 runtime, whereas a class compiled for release 27 is not supported by a Java 21 JVM.

Capture separate evidence for each layer rather than applying a single "compatible" label.

## 5. Mapping Changes from Baseline B to 27

Process:

~~~text
Identify baseline B
      |
      v
List B+1, B+2, ..., 27
      |
      v
Read release notes and migration guide for each release
      |
      v
Classify: final / preview / removed / default changed
      |
      v
Cross-check code, dependencies, startup flags, and workloads
      |
      v
Run tests, triage risks, plan remediation
~~~

Examples:

- **Source 26 → 27**: inspect JDK 27 directly, plus the exact update release being deployed.
- **Source 25 → 27**: inspect changes in both JDK 26 and 27.
- **Source 21 → 27**: inspect 22, 23, 24, 25, 26, and 27.
- **Source 17 → 27**: additionally include changes from 18–21.
- **Source 8 → 27**: also account for JPMS since Java 9, strong encapsulation, and years of cumulative removals.

**Do not inspect only Java 27's nine JEPs if the project starts from an older release.**

Track findings in an issue tracker with fields such as: **release introduced**, **affected component**, **severity**, **trigger condition**, **remediation**, **verifying test**, **owner**, and **status**.

## 6. The Nine Official JEPs of JDK 27

Java 27 GA includes **9 notable JEPs**: four final changes, four preview features, and one incubator module.

| JEP | Change | Status in 27 | What to Check |
|---|---|---|---|
| **523** | G1 as the Default Collector in All Environments | Final | Default GC on resource-constrained hosts |
| **527** | Post-Quantum Hybrid Key Exchange for TLS 1.3 | Final | TLS handshakes, peers, and security policies |
| **531** | Lazy Constants | Third Preview | API still in preview; do not assume stability |
| **532** | Primitive Types in Patterns, instanceof, switch | Fifth Preview | Preview syntax, flags, and source compatibility |
| **533** | Structured Concurrency | Seventh Preview | Concurrency API still in preview |
| **534** | Compact Object Headers by Default | Final | Heap footprint and profiling |
| **536** | JFR In-Process Data Redaction | Final | Logging/recording of sensitive data |
| **537** | Vector API | Twelfth Incubator | Incubator module, risk of API changes |
| **538** | PEM Encodings of Cryptographic Objects | Third Preview | PEM processing API still in preview |

**Final** means the feature has been integrated into the platform/implementation at its corresponding official status. **Preview/incubator** features exist to gather feedback and may change in subsequent releases.

Several features went through multiple preview rounds before Java 27; if a system used a preview version in Java 25/26, re-verify **API signatures and behavior** on JDK 27.

## 7. Changes That Can Take Effect Immediately on Runtime Swap Alone

When running old binaries on JDK 27, pay special attention to:

- **JEP 523**: G1 is chosen as the default GC across all applicable environments.
- **JEP 534**: compact object headers are enabled by default in HotSpot on supported architectures.
- **JEP 527**: algorithm selection during TLS 1.3 negotiation may change.
- **JEP 536**: JFR redacts certain sensitive data in recordings under its default policy.

These changes can be observed **without using any Java 27 APIs in source code**.

For each item, answer:

1. Is it actually enabled by default on your target OS/JVM?
2. Does the application explicitly configure settings that override the default?
3. Which metrics or behaviors need before/after measurement?
4. Does it touch TLS, security policies, agents, or native code?
5. Is there a safe rollback path if the target release causes problems?

Do not automatically attribute every observed performance change to a JEP bug; establish a controlled baseline.

## 8. Preview/Incubator: Do Not Mix with Stable Migration

Java 27 preview features include primitive patterns, Lazy Constants, Structured Concurrency, and PEM Encoding APIs. The Vector API resides in an incubator module.

Example commands for **code that genuinely uses preview features**:

~~~text
javac --enable-preview --release 27 -d out PreviewExample.java
java --enable-preview -cp out PreviewExample
~~~

This is command syntax only and requires a suitable `PreviewExample.java` source file.

For the Vector API incubator, an explicit module flag may be needed:

~~~text
javac --add-modules jdk.incubator.vector -d out VectorExample.java
java --add-modules jdk.incubator.vector -cp out VectorExample
~~~

**`--enable-preview`** and **`--add-modules`** are not the same mechanism.

Limitations:

- Preview code can change signatures or semantics between releases.
- Enabling preview requires matching compiler and runtime flags for that release.
- Bytecode using preview features is not binary-portable across different JDK releases.
- Incubator modules are not considered stable APIs for long-term support contracts.

**Sensible strategy:** upgrade the runtime and prove existing code runs properly first; evaluate preview/incubator features in a separate research branch if needed.

## 9. Modern Features Finalized Before JDK 27

To avoid mislabeling, notable milestones include:

| Feature | Finalized In |
|---|---|
| Switch expressions | Java 14 |
| Records | Java 16 |
| Sealed classes | Java 17 |
| Virtual threads | Java 21 |
| Pattern matching for switch | Java 21 |
| Foreign Function & Memory API | Java 22 |
| Markdown documentation comments | Available since Java 23 |
| Module import declarations | Java 25 |
| Compact source files and instance main methods | Java 25 |

For example: if starting from Java 17, you might consider adopting virtual threads after upgrading. However, that is a **separate architecture/concurrency change**, not a prerequisite for running old binaries on Java 27.

If starting from Java 25, previously finalized features may already be in use, and the comparison focuses mainly on changes from **26 and 27**.

## 10. Choosing a Path: Runtime First, Source Later

Migration can be split into two targets.

### A. Keep Old Source/Bytecode, Swap Runtime

~~~text
Java 21 source
   |
javac --release 21
   |
Java 21 compatible artifact
   |
java 27: verify binaries, dependencies, runtime behavior
~~~

Benefit: reduces the number of moving parts during initial testing, making runtime-induced issues easier to isolate.

### B. Use the New Toolchain and Raise Baseline Only When Needed

~~~text
JDK 27 compiler
   |
   +-- --release 21 -> Artifact still targets Java 21
   |
   +-- --release 27 -> Artifact requires Java 27
~~~

The second option unlocks final APIs/source features at level 27, but **raises the minimum Java requirement** if the artifact is distributed.

A library still promising Java 21 support **must not accidentally ship level-27 bytecode** merely because the build machine moved to JDK 27.

## 11. Using `javac --release` to Preserve Older Contracts

When building with JDK 27 while still supporting Java 21:

~~~text
javac --release 21 -encoding UTF-8 -d out src/Example.java
~~~

**`--release 21`** instructs `javac` to enforce the syntax rules, class-file target, and **public Java SE APIs corresponding to release 21**.

Using only:

~~~text
javac -source 21 -target 21 -d out src/Example.java
~~~

does not provide the same guarantee preventing source from accidentally referencing APIs present only in the newer build JDK.

Notes:

- **`--release`** cannot be combined with **`-source`/`-target`** in the same invocation.
- The releases supported by a `javac` binary are finite; check `javac --help` on the exact JDK.
- External libraries must still provide bytecode and APIs compatible with the older runtime.
- A successful build does not replace real testing on JDK 21 if support for that release is still promised.

**Not every plugin, annotation processor, or generated source automatically respects `--release`.** Inspect the final build outputs.

## 12. Class-File Version: Why Do Older Runtimes Reject New Binaries?

| Java release | Typical Major Version |
|---|---:|
| 8 | 52 |
| 11 | 55 |
| 17 | 61 |
| 21 | 65 |
| 25 | 69 |
| 26 | 70 |
| **27** | **71** |

A regular class compiled targeting Java 27 has **major version 71**. A Java 21 JVM cannot load class files at this version.

Common error:

~~~text
java.lang.UnsupportedClassVersionError
~~~

Inspect a class:

~~~text
javap -verbose -classpath build/classes com.example.Main
~~~

Check the **major version** line. For multi-release JARs, inspect classes per target runtime version.

**JAR filenames or toolchain settings are not conclusive proof** that every class inside matches the baseline; inspect actual artifacts when necessary.

## 13. Build and Runtime Matrix to Verify

Assuming a Java 21 baseline, a reasonable matrix is:

| Case | Artifact | Runtime | Purpose |
|---|---|---|---|
| Current baseline | Built for 21 | JDK 21 | Compare functionality and performance |
| Runtime migration | Old binary for 21 | JDK 27 | Evaluate runtime/dependency compatibility |
| New toolchain, old API | JDK 27 `--release 21` | JDK 21 | Preserve legacy support commitment |
| New toolchain, new runtime | JDK 27 `--release 21` | JDK 27 | Verify cross-build |
| Raise minimum Java | JDK 27 `--release 27` | JDK 27 | Actively target Java 27 |
| Separate preview | JDK 27 with `--enable-preview` | JDK 27 with `--enable-preview` | Experiment with preview features only |

Not every project needs all rows. A backend service running solely on runtime 27 may drop Java 21 testing once it commits to retiring that baseline. However, **a library still supporting Java 21 must retain real Java 21 testing**.

Add variables as needed: Windows/Linux, x64/ARM64, container CPU quotas, database drivers, TLS peers, and exact JDK update builds.

## 14. Maven: Compiler Release Differs from the JDK Running Maven

Example while still supporting Java 21:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
~~~

The release level need not match the JDK executing the build. If the team decides to raise minimum Java to 27, it can update to **27**, though that is a public API/binary support change that must be communicated.

When upgrading tooling, verify:

- **Maven** itself runs cleanly on JDK 27.
- **Maven Compiler Plugin** and toolchains select the intended `javac`.
- **Surefire/Failsafe** run tests on the JDK under verification.
- **Shade/assembly** and plugins that rewrite class files.
- **Annotation processors**, code generators, and generated sources.
- **Javadoc, code coverage, static analysis**, and plugins using `javac`/bytecode APIs.
- Maven Wrapper, CI images, and `JAVA_HOME`.

Basic commands:

~~~text
mvn -version
java -version
javac -version
~~~

The output identifies the environment, though it does not prove every plugin supports runtime 27.

**Do not pick a Maven or plugin version arbitrarily just because its name looks new.** Choose a version verified to support both the JDK and your project, then pin versions for reproducible builds.

## 15. Gradle: Toolchain and `options.release`

Example **`build.gradle` (Groovy DSL)**:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
~~~

Meaning:

- Toolchain selects **JDK 27** for compilation.
- The artifact still targets Java SE **21**.
- To raise the baseline to 27, change **`options.release = 27`**, run tests, and announce the new minimum runtime.

Check Gradle Wrapper:

~~~text
./gradlew --version
./gradlew clean test
~~~

On Windows, **`gradlew.bat`** can be used.

**Gradle running on JDK 27** and **Gradle using JDK 27 as a toolchain** are distinct requirements depending on Gradle version capabilities. For projects with Kotlin/Groovy/complex plugins, inspect release notes for both plugins and languages.

Use the Wrapper and controlled build images so local machines and CI do not inadvertently run different tool versions.

## 16. Dependencies and Transitive Dependencies That Commonly Pose Risks

An application might not directly call internal JDK APIs, yet its libraries still do:

- ORM/JPA, serializers, reflection, and proxies.
- Server frameworks, dependency injection.
- HTTP clients, JDBC/database drivers, TLS providers.
- Logging/metrics/tracing, APM agents.
- Bytecode libraries, code instrumentation.
- JNI/native libraries.
- Test runners, mocking, assertion frameworks.
- Annotation processors and build plugins.

Build an assessment checklist:

| Component | What to Verify | Evidence |
|---|---|---|
| Framework | Release supporting JDK 27, no blocked internals | Vendor docs and integration tests |
| ORM/serializer | Final-field mutation, proxies, reflective access | Test entities, round-trips |
| JDBC driver | TLS, metadata, DB compatibility | Integration tests |
| Bytecode tool | Supports class-file major 71 | Compatibility release notes |
| APM/agent | JVM internals, tracing, and JFR | Staging tests |
| Native library | ABI/OS/CPU and native access rights | Smoke tests per environment |
| Build plugin | Compiler/tooling integration | Clean CI build |

Do not overlook **transitive dependencies**. An upgraded framework may still pull in an older parser or agent that does not understand Java 27.

**Do not fabricate "supported" library versions without verifying compatibility matrices.** For unmaintained dependencies, plan replacements rather than suppressing warnings indefinitely.

## 17. Using `jdeps` to Detect JDK Internals

**`jdeps`** is the JDK tool for analyzing module/package/class dependencies.

Example with a JAR:

~~~text
jdeps --summary app.jar
jdeps --jdk-internals app.jar
~~~

If dependency classpath entries are required:

~~~text
jdeps --jdk-internals --class-path "lib/*" app.jar
~~~

For multi-release JARs:

~~~text
jdeps --multi-release 27 --jdk-internals --class-path "lib/*" app.jar
~~~

**`--jdk-internals`** finds static references to internal JDK APIs. It is especially helpful when an older baseline uses **`sun.misc.Unsafe`** or classes outside the public Java SE contract.

Replacement directions depending on need:

- **`java.util.Base64`** instead of internal Base64 encoders.
- **`VarHandle`** for atomic/memory-ordering variable operations.
- **Foreign Function & Memory API** for modern native/off-heap memory.
- Other public APIs or actively maintained libraries.

**`jdeps` cannot see all reflection, `ServiceLoader`, native lookups, or dynamically constructed class names.** Do not conclude a system is clean solely because the tool prints no internal dependencies.

## 18. Using `jdeprscan` for Deprecated APIs

**`jdeprscan`** scans classes/JARs for calls to deprecated Java SE APIs:

~~~text
jdeprscan app.jar
jdeprscan --for-removal app.jar
~~~

If external dependencies are needed to resolve types:

~~~text
jdeprscan --class-path "lib/*" app.jar
~~~

Distinguish:

| Status | Meaning |
|---|---|
| **Deprecated** | May still exist, though not recommended for long-term reliance |
| **Deprecated for removal** | Scheduled for future removal; prioritize migration |
| **Removed** | Can cause compile/link/runtime errors in releases that dropped the API |

**`jdeprscan` does not replace third-party dependency scanners**: its primary scope is deprecated Java SE APIs.

When the tool reports missing classes, fix the classpath before evaluating results. Do not treat incomplete data as proof of zero errors.

## 19. Strong Encapsulation, Modules, and Deep Reflection

An older codebase may access internal JVM classes or fields via reflection. Since Java 9, the module system and the JDK's strong encapsulation make these patterns increasingly unsuitable.

A common error:

~~~text
java.lang.reflect.InaccessibleObjectException
~~~

Remediation order of priority:

1. Identify the library and stack trace triggering reflection.
2. Upgrade the library to a release compatible with the target runtime.
3. Use public APIs or supported extension points.
4. If genuinely unable to replace immediately, consider **`--add-opens`** or **`--add-exports`** narrowly scoped, with documented justification and a removal deadline.
5. Re-verify on runtime 27 and in CI.

**New designs must not rely on internal JDK access**, even when temporary flags allow it.

### Do Not Confuse `exports` and `opens`

- **`exports`** controls compile-time/runtime access to public types across module boundaries per the JPMS contract.
- **`opens`** grants deep reflective access into a package.

Choose the right mechanism and avoid over-exposing packages.

## 20. Final-Field Mutation Warnings from JDK 26 Still Require Attention in 27

When upgrading from Java 21/25 to 27, account for the change introduced in **intermediate release JDK 26**: the JVM warns when **deep reflection mutates final instance fields**.

Example of behavior requiring investigation:

~~~java
import java.lang.reflect.Field;

final class Config {
    final int retries = 3;
}

Field field = Config.class.getDeclaredField("retries");
field.setAccessible(true);
// Code attempts to assign to a final instance field via reflection.
~~~

The snippet above illustrates the risk, **not a recommended configuration pattern**.

To detect this in test environments:

~~~text
java --illegal-final-field-mutation=debug -jar app.jar
~~~

You can test readiness for future restrictions with:

~~~text
java --illegal-final-field-mutation=deny -jar app.jar
~~~

**`--enable-final-field-mutation`** can be used in a narrow scope when a library cannot yet be modified, though the long-term fix remains **upgrading or replacing the library performing deep reflection**.

Do not state that final-field mutation warnings first appeared in 27: they began in **JDK 26**. Java 27 is simply an environment where testing must continue.

## 21. Removed Features and Options in JDK 27

Alongside the nine JEPs, the JDK 27 release notes list several removals and default changes. Migration-relevant examples include:

| Change in 27 | Risk | Verification |
|---|---|---|
| Removal of **`-noclassgc`**, **`-noverify`**, **`-verifyremote`**, **`-Xverify:none`** | JVM startup fails if scripts pass removed options | Audit startup flags |
| Removal of **`ThreadPoolExecutor.finalize()`** | Code/libs relying on old lifecycle | Manage `ExecutorService` with explicit shutdown/close |
| Removal of **`VFORK`** launch mechanism on Linux | Custom process launchers may be impacted | `ProcessBuilder`/OS tests |
| Removal of **`java.locale.useOldISOCodes`** system property | Locale/mapping behavior no longer matches old flag | Locale tests and remove old property |
| Certain **JNDI LDAP standard environment properties** no longer set by default | LDAP integration may behave differently | Set configuration explicitly and test |
| Removal of **JVM Compiler Interface (JVMCI)** | Compilers/tooling using this interface may fail | Check vendor/runtime and dependencies |
| Removal of obsolete translation resources | i18n displays using legacy resources may change | Compare golden outputs |

**This is not an exhaustive list of all changes.** If starting from Java 17/21, also review removals from intervening releases. Specific JDK update release notes may also include important bug fixes and security changes.

Do not patch startup failures with another legacy flag without understanding what it does; prefer removing invalid configuration and re-testing.

## 22. Default G1 in All Environments: JEP 523

JDK 27 selects **Garbage-First (G1) GC** as the default across all applicable environments, replacing Serial GC previously chosen on certain resource-constrained environments.

Compare before and after on the same workload:

- GC pause distribution and p95/p99 latency.
- Successful throughput, CPU utilization, and CPU throttling.
- Heap used/committed, allocation rate, and native RSS.
- Memory footprint in low-RAM containers.
- Behavior during traffic spikes and soak tests.

Example enabling GC logs during diagnostics:

~~~text
java -Xlog:gc* -jar app.jar
~~~

**If an application already configures a collector explicitly**, the new default GC may not change the active collector. Verify the actual GC in use.

Do not choose a GC by intuition alone: effectiveness varies across CPU-bound services, small-memory footprints, high short-lived object allocation, or tail-latency-sensitive workloads.

## 23. Compact Object Headers by Default: JEP 534

JDK 27 enables **Compact Object Headers** by default in HotSpot on supported platforms. In qualifying 64-bit configurations, object header layout can shrink from the common 96 bits down to 64 bits per the JEP.

Outcomes may affect:

- Heap footprint and object density.
- Cache locality.
- Allocation and GC behavior.
- Latency/throughput for workloads with many small objects.
- Certain agents, profilers, or native tools dependent on JVM internals.

**Do not promise a fixed RAM savings percentage for every application.** Results depend on object layout, alignment, and real data.

How to evaluate:

1. Measure the old runtime baseline under identical load.
2. Measure JDK 27 with default settings.
3. Observe heap/GC/CPU/RSS.
4. Check native agents or specialized low-level tools.
5. Change configuration only with supporting evidence.

This is a HotSpot runtime change; individual Java classes do not need to be rewritten to use the new layout.

## 24. Hybrid Post-Quantum TLS 1.3: JEP 527

JDK 27 adds **hybrid key exchange** for TLS 1.3, combining traditional algorithms with post-quantum mechanisms. Applications using **`javax.net.ssl`/JSSE** can benefit when peers negotiate compatible algorithms.

Verify:

- TLS handshakes with actual production upstreams and downstreams.
- Support across proxies, load balancers, gateways, and network appliances.
- Certificates, truststores, keystores, and security providers.
- TLS policy/compliance and cipher/key-exchange selection.
- Handshake latency, CPU, and exchange message sizes.
- Older clients or servers rejecting certain configurations.

**Do not assume every JDK 27 connection automatically uses post-quantum hybrid.** Outcomes depend on both endpoints and configuration policies.

If a library uses its own OpenSSL/native TLS stack, test that stack independently rather than inferring behavior from JSSE.

## 25. JFR In-Process Data Redaction: JEP 536

JDK 27 adds redaction for **certain sensitive data** directly while producing JFR recordings. Per release notes, JFR applies a default policy handling **command-line arguments** and initial values of **environment variables/system properties**.

For performance monitoring systems:

- Verify whether recordings mask fields as expected.
- Update parsers/dashboards that depended on redacted values.
- Review recording access permissions, retention, and export destinations.
- Never place credentials in logs or custom JFR events without controls.
- Do not disable redaction just to fix a dashboard at the expense of data security.

**JFR redaction does not guarantee all secrets in every custom event are removed.** Applications must still manage sensitive data in logging and observability.

## 26. Locale, Timezone, and Data Formatting

When skipping across multiple releases, **CLDR data, timezone/tzdata, currency symbols, date/time formats**, and i18n defaults may change even when the source API remains identical.

Test the following cases:

- **`DateTimeFormatter`** with explicit locales and zones.
- Daylight saving time transitions and historical timezones.
- Currency/display names and number grouping/decimal separators.
- **`Collator`** or locale-sensitive string sorting.
- Inputs/outputs relying on default locale/timezone.
- The legacy **`java.locale.useOldISOCodes`** property no longer applies in JDK 27.
- Snapshot tests containing machine-formatted strings.

Example using an explicit machine-to-machine timestamp standard:

~~~java
import java.time.Instant;
import java.time.format.DateTimeFormatter;

String stored = DateTimeFormatter.ISO_INSTANT.format(Instant.now());
~~~

For user-facing display, specify **`Locale`** and **`ZoneId`** explicitly per requirements, rather than relying on host defaults without a clear contract.

Do not persist human-oriented display formats as wire protocols when stability across versions is required.

## 27. JNI, FFM, JVM Agents, and Bytecode Instrumentation

Applications invoking native code or JVM instrumentation tools must inspect dedicated compatibility layers:

| Component | Risk | Required Evidence |
|---|---|---|
| **JNI** | Native ABI, OS/CPU, or library version | Smoke/integration tests on the target image |
| **Foreign Function & Memory (FFM)** | Native access policy, layouts, pointer lifecycle | Tests using final FFM APIs with proper flags |
| **APM/profiler agent** | JVM internals, events, or attach behavior differences | Compatibility list and staging tests |
| **Bytecode transformer** | Lack of support for class-file major version 71 | Upgrade ASM/Byte Buddy/corresponding tools |
| **ORM/serializer** | Deep reflection, constructor/final-field restrictions | Data round-trips and diagnostics |
| **Native TLS provider** | Bypassing default JSSE | Separate TLS integration tests |

**The FFM API has been final since Java 22**, making it the current choice for native/off-heap operations. However, replacing JNI with FFM during the same runtime upgrade can substantially expand scope. Treat it as a separate modernization project with benchmarks and ABI tests.

**`sun.misc.Unsafe`** and JDK-internal memory manipulation mechanisms should not be used for new APIs. Prefer **`VarHandle`**, FFM, or standard Java SE APIs appropriate to the task.

## 28. Very Old Source Systems: Do Not Restore Legacy Mechanisms

For baselines from Java 8/11/17, some components may **already have been removed before JDK 27**:

- The Java Security Manager has been disabled/removed as a practical sandbox mechanism in recent releases.
- Java EE/CORBA modules formerly bundled with JDK 8 are absent in modern Java SE.
- Certain legacy JVM flags, launcher tools, and internal APIs no longer exist.
- Legacy locale sources have been replaced by CLDR data.
- Reflective access patterns permitted in older JDKs are no longer allowed by default.
- Certain finalization mechanisms have been deprecated for removal and must not anchor new cleanup logic.

**New designs must not depend on the Security Manager, applets, unsupported JDK internals, or finalization.** For sandboxing, resource management, native memory, or security policies, use currently supported mechanisms.

The crux of the comparison is identifying **the first release where a change appeared**. Never call every error encountered when running Java 27 a "Java 27-specific breaking change."

## 29. Checking JVM Flags, Startup Scripts, and Containers

Many issues occur before the application accepts a single request.

Inventory all places where JVM options are configured:

- **`JAVA_TOOL_OPTIONS`**, **`JDK_JAVA_OPTIONS`**, launcher scripts.
- Dockerfiles, `ENTRYPOINT`, Kubernetes manifests, Helm charts, system services.
- Application servers and JVM option files.
- **`-javaagent`** and native agents.
- GC, logging, memory limits, CPU quotas.
- TLS/truststores and security properties.
- Gradle/Maven daemon JVM settings.

Environment verification commands:

~~~text
java -version
javac -version
java -XshowSettings:vm -version
~~~

In authorized diagnostic environments, inspect the flags of a running JVM with:

~~~text
jcmd <PID> VM.flags
~~~

Replace **`<PID>`** with the real process ID. Diagnostic commands may require appropriate privileges, and outputs must be handled according to security policies.

If the JVM rejects a startup option:

1. Locate the exact configuration source adding that option.
2. Cross-check the removed/deprecated options section of the relevant release.
3. Remove it or replace it with a currently supported option with clear intent.
4. Re-run smoke tests and compare metrics.

**Do not copy all old flags into JDK 27 without evaluating each flag individually.**

## 30. Behavioral Testing: A Green Build Is Not Enough

A migration strategy should include:

1. **Unit tests**: outputs and error handling.
2. **Integration tests**: databases, HTTP, queues, caches, filesystems.
3. **Serialization tests**: JSON, XML, and binary formats in use.
4. **Security/TLS tests**: authentication, certificates, truststores, providers.
5. **Reflection/ORM tests**: mapping, proxies, final-field warnings.
6. **Concurrency tests**: task cancellation, executor lifecycle, timeouts.
7. **Internationalization tests**: `Locale`, `ZoneId`, DST, currencies.
8. **Performance tests**: p95/p99 latency, successful throughput, CPU, heap, GC, RSS.
9. **Startup/deployment tests**: JVM flags, container probes, resources.
10. **Rollback tests**: old app/config can be restored when needed.

Keep data and execution conditions **as close to the baseline as possible**:

- Same request mix, payload sizes, and test data.
- Same topology/instance count, CPU quota, and RAM limit.
- Same retries/timeouts/rate limits.
- Same cache warm-up and dependency connections.
- Change only one intentional variable group at a time.

If runtime, ORM, framework major version, and database schema change together, isolating the root cause of an incident becomes difficult.

### Which Tests Are Easily Missed?

- Most requests succeed, yet tail p99 slows down.
- Background work fails to terminate during shutdown.
- Locale tests run only on developer laptops.
- Framework reflection triggers only on a rare code path.
- Native agents are not loaded in the test environment.
- A dependency fails on ARM64 architecture even though x64 works fine.

Select scenarios based on code paths and configurations **that actually exist in production**.

## 31. A Java Example Runnable from Baseline 17 to Probe the Runtime

This example uses only APIs available since Java 17. When executed on different runtimes, it prints **JVM, GC, heap, and CPU count** details to verify the actual environment.

Save the illustrative example as **`UpgradeProbe.java`**:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.util.List;

public final class UpgradeProbe {
    private UpgradeProbe() {}

    public static void main(String[] args) {
        Runtime.Version version = Runtime.version();

        System.out.println("javaFeature=" + version.feature());
        System.out.println(
                "runtimeVersion=" +
                System.getProperty("java.runtime.version"));
        System.out.println(
                "vmName=" + System.getProperty("java.vm.name"));
        System.out.println(
                "classVersion=" +
                System.getProperty("java.class.version"));

        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();

        for (GarbageCollectorMXBean collector : collectors) {
            System.out.println("gc=" + collector.getName());
        }

        MemoryMXBean memoryBean =
                ManagementFactory.getMemoryMXBean();

        MemoryUsage heap = memoryBean.getHeapMemoryUsage();

        System.out.println("heapUsedBytes=" + heap.getUsed());
        System.out.println("heapMaxBytes=" + heap.getMax());
        System.out.println(
                "availableProcessors=" +
                Runtime.getRuntime().availableProcessors());
    }
}
~~~

Compile with JDK 27 while keeping the Java 17 level:

~~~text
javac --release 17 -encoding UTF-8 -d out UpgradeProbe.java
~~~

Run the exact same artifact on both the baseline runtime and runtime 27:

~~~text
java -cp out UpgradeProbe
~~~

Output depends on the environment and execution time; **do not hardcode heap/CPU values as expected constants**. On JDK 27, **`javaFeature`** is typically 27; the list of collectors depends on actual GC configuration.

### What Does This Example Help With?

- Confirming which JVM is executing.
- Observing baseline vs. target runtime characteristics.
- Recording collector and memory hints for comparison.

### What Does This Example NOT Prove?

- Does not prove all dependencies are compatible.
- Does not measure end-to-end latency or TLS.
- Does not exercise every reflection path or JNI library.
- Does not inspect all class files inside an application artifact.
- Does not replace full integration/performance tests.

Treat this as a **runtime probe**, not an automated migration certification tool.

## 32. Practical Workflow: From Java 21 to Java 27

Suppose a production application is on Java 21 and wants to retain Java 21 as its minimum during the initial phase.

### Step 1 — Capture the Baseline

Record:

~~~text
java -version
mvn -version
~~~

Collect build configs, test reports, dependency trees, GC/latency/throughput baselines, and container configurations.

### Step 2 — Run the Old Binary on Runtime 27

Use the existing artifact:

~~~text
java -jar app.jar
~~~

Run on staging with runtime 27; monitor startup warnings, flags, reflection, TLS, database/driver behavior, outputs, and performance.

### Step 3 — Inventory Static Risks

~~~text
jdeps --jdk-internals app.jar
jdeprscan --for-removal app.jar
~~~

If the tools report missing types, supply the proper classpath/module path. Do not treat static output as sufficient for dynamic reflection.

### Step 4 — Build with JDK 27, Keeping API Baseline 21

~~~text
javac --release 21 -d out src/Example.java
~~~

Illustrative command. Real projects should use the appropriate Maven/Gradle compiler plugin. Test the new build on **both runtime 21 and 27** if backward support for both remains committed.

### Step 5 — Decide Whether to Raise Minimum Java to 27

To adopt final Java 27 APIs, weigh the benefits, announce the new minimum JDK, and update CI/test matrices and product release notes. Preview/incubator features should be evaluated separately.

### Step 6 — Canary and Rollback

Deploy to a small slice, comparing success rate, p95/p99, CPU, heap/GC/RSS, and runtime errors against the baseline group. Expand only after passing acceptance criteria.

If the upgrade includes schema or data format changes, rollback must be designed for **data as well**, not just swapping the JDK.

## 33. Migration Acceptance Criteria

An illustrative matrix:

| Category | Conditions to Verify |
|---|---|
| **Startup** | No removed-option errors; service health checks pass |
| **Source/binary** | Compiles at target release; no class version mismatches |
| **Dependencies** | Frameworks, agents, drivers, and native libraries verified |
| **Functional** | Unit/integration/contract tests pass |
| **Security** | TLS/auth/certificates/permissions operate correctly |
| **Diagnostics** | Final-field/native/reflection warnings resolved |
| **Performance** | p95/p99 and successful throughput meet SLOs |
| **Memory** | Heap, GC, and native RSS within budget |
| **Observability** | Logs/JFR/metrics/traces complete without leaking secrets |
| **Rollback** | Verified path to revert |

Each project needs concrete thresholds and scenarios. No single CPU or p99 number fits every Java application.

## 34. Diagnostic Table for Common Errors

| Symptom | Likely Investigation Area | Remediation |
|---|---|---|
| **`UnsupportedClassVersionError`** | Class compiled for a newer Java than runtime | Check major version, `--release` |
| **`NoClassDefFoundError`** | Missing class/module/dependency | Check dependency tree and classpath |
| **`NoSuchMethodError`** | Binary mismatch between library versions | Align versions/artifacts |
| **`IllegalAccessError`** | Access permissions/module boundaries | Check exports and public APIs |
| **`InaccessibleObjectException`** | Deep reflection disallowed | Upgrade framework, reduce internal access |
| JVM rejects startup flag | Removed option | Audit configs, drop legacy option |
| Final-field mutation warning | ORM/serializer/agent mutates final field via reflection | Debug/JFR, upgrade dependency |
| TLS handshake error | Incompatible provider, certificates, or peer | Run security integration tests |
| Locale/timezone output differs | CLDR/tzdata/default locale changed | Explicit `Locale`/`ZoneId`, golden tests |
| p99 or GC changes | GC defaults, object headers, workload/config | GC logs/JFR, controlled tests |
| Instrumentation fails | Bytecode agent lacks classfile 71 support | Upgrade agent/bytecode tool |
| RSS grows, heap stable | Native/off-heap/process memory | NMT/OS/container metrics |
| CI differs from local | Different JDK, plugin, or image | Lock toolchain and build environment |

**Correlation does not prove causation.** An error appearing right after migration may come from a dependency, OS, data, or accompanying configuration change.

## 35. Anti-Patterns to Avoid

- Changing **JDK, framework major version, database schema, and concurrency architecture simultaneously** without a baseline.
- Building with JDK 27 and accidentally shipping 27 bytecode for a library that still supports Java 17/21.
- Disabling warnings or broadly opening JDK internal packages to hide reflection issues.
- Using preview APIs in production without version controls.
- Running only unit tests and declaring the system compatible.
- Measuring only throughput while ignoring tail latency and error rate.
- Neglecting Java agents, annotation processors, or native libraries.
- Assuming every change since Java 17 is unique to Java 27.
- Skipping locale/timezone or TLS measurements in real environments.
- Lacking a rollback plan when updating runtimes or data formats.
- Raising the minimum Java requirement without notifying library users.

Effective migrations typically **change little at once, collect before/after evidence, and have safe stop mechanisms**.

## 36. Checklist for Comparing Your Source Java to Java 27

- [ ] Confirmed source/API baseline, build JDK, runtime JDK, and vendor.
- [ ] Inventoried all intermediate releases between baseline and Java 27.
- [ ] Read JDK 27 Release Notes, Migration Guide, and intermediate release notes.
- [ ] Separated source/binary/behavioral/operational compatibility.
- [ ] Decided whether to retain the older minimum Java version.
- [ ] Used `javac --release` matching committed APIs/bytecode.
- [ ] Tested artifacts on every still-supported runtime.
- [ ] Checked classfile major versions and multi-release JARs as needed.
- [ ] Confirmed Maven/Gradle, compiler plugins, test runners, and CI toolchains.
- [ ] Inventoried both direct and transitive dependencies.
- [ ] Ran `jdeps --jdk-internals` and evaluated dynamic reflection.
- [ ] Ran `jdeprscan`, prioritizing deprecated-for-removal items.
- [ ] Checked final-field mutation warnings from ORMs/serializers.
- [ ] Removed or replaced eliminated JVM startup flags.
- [ ] Measured GC/compact-header impacts on latency and memory.
- [ ] Tested TLS 1.3, security providers, and certificates.
- [ ] Evaluated JFR redaction/observability and sensitive data handling.
- [ ] Tested i18n/timezone, serialization, and data contracts.
- [ ] Confirmed native libraries, agents, and bytecode tooling support 27.
- [ ] Ensured preview/incubator features are not enabled accidentally in production.
- [ ] Executed functional/integration/performance/soak and recovery tests.
- [ ] Established canary rollout, acceptance criteria, and rollback.
- [ ] Updated product release notes and minimum supported Java version.
- [ ] Recorded evidence, owners, and results for every item.

## 37. Official Reference Documentation

Recommended sources when evaluating Java 27:

- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): JEPs, features, removals, and behavioral changes of JDK 27.
- [JDK 27 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): GA and update releases of the 27 line.
- [Oracle JDK Migration Guide — Release 27](https://docs.oracle.com/en/java/javase/27/migrate/): migration guidance and compatibility notes.
- [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): notable changes in 27.
- [Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): running old binaries, updating dependencies, `javac`, and `jdeps`.
- [Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html): components removed across Java releases.
- [Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html): warnings, debugging, and reducing deep reflection reliance.
- [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, `--enable-preview`, and compilation.
- [The jdeps Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): dependencies and JDK internals.
- [The jdeprscan Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): deprecated Java SE API usage.
- [Preview Features — Java 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): preview rules.
- [OpenJDK JEP Index](https://openjdk.org/jeps/0): checking JEPs and proposal lifecycles.

When deploying, read the **release notes for the exact JDK update build** entering production, not only the JDK 27 GA release notes.

## Conclusion

Comparing Java 27 changes must begin from **your project's actual source version and published compatibility contracts**. The three layers — **source, binary, and behavioral compatibility** — together with operational readiness determine whether an application is ready to upgrade.

JDK 27 brings notable changes such as **G1 as default GC in all environments**, **Compact Object Headers by default**, **hybrid post-quantum key exchange for TLS 1.3**, and **JFR in-process data redaction**. Preview/incubator features in 27 must be adopted intentionally and never mistaken for final APIs. If starting before Java 26, intermediate changes must also be accounted for, including final-field mutation warnings and previously removed APIs and flags.

A sustainable workflow is **confirm baseline → run old binaries on runtime 27 → inventory dependencies and JDK internals → build with the right `--release` → test functionality, security, and performance → canary and rollback**. Only when each stage has corresponding evidence can a team state the application is **Java 27 compatible**, rather than merely "built with JDK 27."
