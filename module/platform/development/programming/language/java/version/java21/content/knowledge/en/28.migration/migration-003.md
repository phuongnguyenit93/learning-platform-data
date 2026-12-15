# Upgrading from Java 17 to Java 21 Through Verifiable Incremental Changes

Upgrading an application from Java 17 to Java 21 should be carried out as a controlled runtime change: run the existing application on JDK 21 before recompiling, check differences in charsets and libraries, resolve JVM warnings, and only then enable new Java 21 APIs or features. Most Java 17 applications can run on Java 21 without rewriting code, but build tools, bytecode manipulation libraries, agents, text-processing code, and certain concurrent code paths need verification.

This lesson focuses on standardized changes or observable behavioral changes during an upgrade. Features that are only in preview/incubator status in Java 21 are not considered a foundation for production migration.

## 1. Lock Down Scope and Establish a Baseline on Java 17

Before changing the JDK, record the state of the application running stably on Java 17:

- JDK version, operating system, CPU architecture, and memory/container limits.
- Launch command, all JVM flags, system properties, and environment variables.
- Maven/Gradle versions, compiler plugins, test plugins, IDEs, and packaging tools.
- Frameworks, libraries, JDBC drivers, HTTP clients, bytecode-processing libraries, and agents.
- Current test suite results, build time, startup time, throughput, p95/p99 latency, CPU, and heap.
- Inputs/outputs sensitive to encoding, locale, timezone, reflection, serialization, and native code.

Save these test results and metrics as a baseline for comparison. Without a baseline, it is very hard to distinguish errors caused by the JDK change from dependency, configuration, or test-data changes.

## 2. Run the Application on JDK 21 Before Recompiling

Oracle recommends trying to run the application on the target JDK first, then updating libraries, compiling, and analyzing dependencies iteratively. This separates runtime errors from source/compiler errors.

Verify which JDK is used in the terminal and running processes:

~~~shell
java --version
javac --version
jcmd -l
~~~

Point `JAVA_HOME` to JDK 21 in a test environment, update `PATH`, and run the exact artifact already released on Java 17:

~~~shell
java -jar application.jar
~~~

During this run, record:

- Does the JVM start up; are there new option or agent warnings?
- Do smoke tests and core business flows produce the same results?
- Do logs contain errors related to class loading, reflection, cryptographic providers, or native libraries?
- Do dates, currencies, text, files, or integration data change?
- Do startup time, memory, CPU, throughput, and latency differ significantly from the baseline?

If the JVM fails to start, inspect the options in the launch command before modifying code. If the application starts but tests fail, isolate them according to the change categories in the sections below.

## 3. Check the Default Charset Change Since JDK 18

An important runtime difference along the path from Java 17 to Java 21 comes from JEP 400: starting in JDK 18, UTF-8 is the default charset of Java SE across all operating systems. On JDK 17 and earlier, the default charset could depend on the environment—for example, Windows might use a code page like windows-1252 or windows-31j.

This can alter data when an application uses APIs that do not specify a charset:

- `FileReader` and `FileWriter`.
- `InputStreamReader` and `OutputStreamWriter` when no charset is passed.
- `new String(byte[])` and `String.getBytes()` without a charset argument.
- Certain constructors of `Scanner`, `Formatter`, and `PrintStream`.

Locate places that convert between bytes and strings or read/write files without specifying an encoding. For files and protocols specified as UTF-8, pass the charset directly to the API:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data.txt");

String content = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, content, StandardCharsets.UTF_8);

byte[] payload = content.getBytes(StandardCharsets.UTF_8);
String decoded = new String(payload, StandardCharsets.UTF_8);
~~~

Do not automatically convert every file to UTF-8. If an integration format requires another encoding, explicitly specify that format's encoding. In particular, check CSV files, data imported from legacy systems, file names, email bodies, and inter-service protocols.

You can check the actual default charset in both environments:

~~~java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset());
~~~

On JDK 21, the default output is UTF-8. `file.encoding=COMPAT` can be used during testing on JDK 18+ to emulate the environment-dependent behavior of JDK 17; this is only a comparison tool and should not become a way to avoid encoding checks in long-term configuration. Oracle's documentation describes the `UTF-8` and `COMPAT` values and how to check them in [Default Charset](https://docs.oracle.com/en/java/javase/21/intl/supported-encodings.html).

## 4. Compile with the Java 21 Toolchain and APIs

JDK 21 produces class files with major version 65. Bytecode-processing libraries such as ASM, Byte Buddy, coverage tools, mocking libraries, instrumentation, and obfuscators need versions that can read Java 21 class files. If the compiler builds the classes but a plugin or agent cannot read the bytecode, errors can appear during tests, packaging, or application startup.

For applications moving completely to Java 21, use `--release 21` so the compiler enforces language rules, bytecode, and Java SE APIs for the target release:

~~~shell
javac --release 21 -d out src/com/example/Main.java
~~~

With Maven, configure the release in the compiler plugin:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
~~~

With Gradle, select the JDK toolchain and release for Java compilation:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
~~~

If you must continue releasing artifacts that run on Java 17 during a transition period, you can build with the newer JDK but must keep `--release 17` and avoid using Java 21 APIs. Artifacts compiled with release 21 cannot run on Java 17.

Upgrade build plugins, test engines, frameworks, and bytecode libraries to versions supporting JDK 21 according to each vendor's compatibility matrix. Do not check only the compiler: test runners, coverage agents, mock makers, APM agents, and packaging plugins may also execute inside the JVM or parse class files.

## 5. Scan Dependencies for JDK Internals and Deprecated APIs

`jdeps` detects static dependencies on JDK internal APIs. Run it against the application artifact and libraries:

~~~shell
jdeps --jdk-internals --multi-release 21 application.jar
~~~

If the output reports `sun.*`, `com.sun.*`, or other internal packages, locate a supported replacement API and update the library owning that dependency. `jdeps` performs static analysis and does not fully detect accesses performed via reflection or dynamically constructed class names; integration tests on JDK 21 are still required.

Use `jdeprscan` to find deprecated Java SE APIs in class files or JARs:

~~~shell
jdeprscan application.jar
~~~

When errors or warnings appear, identify the class and library producing them before replacing them. Do not blindly add `--add-opens` or `--add-exports` everywhere just to make tests pass. These flags should only be used for specific packages and modules once you understand the dependency, have an upgrade plan, and control the risk.

Refer to [jdeps](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html), [jdeprscan](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeprscan.html), and the guide [Preparing for Migration](https://docs.oracle.com/en/java/javase/21/migrate/preparing-migration.html).

## 6. Inspect Agents and Dynamic Loading Warnings in Java 21

JEP 451 changes agent diagnostic behavior: when a Java agent or JVM TI agent is dynamically loaded into a running JVM, HotSpot on JDK 21 prints a warning. Agents loaded at JVM startup using `-javaagent` or `-agentlib` do not produce this warning.

This situation can appear in:

- Test frameworks or mocking frameworks using instrumentation.
- APMs, profilers, debuggers, and observability tools.
- Libraries that attach to the JVM to install an agent.

When you see the warning, find the component calling the Attach API or loading the agent dynamically. If the agent is required on every run, prefer configuring it at startup:

~~~shell
java -javaagent:agent.jar -jar application.jar
~~~

If an administrative tool genuinely needs to load an agent after the JVM starts, `-XX:+EnableDynamicAgentLoading` is a HotSpot opt-in option to allow that behavior and suppress the corresponding warning. Enable it only after identifying the tool and purpose. You can use `-Djdk.instrument.traceUsage` to trace instrumentation API call sites during investigation.

Do not immediately treat this warning as an application bug; identify which agent produces it and verify that the agent supports JDK 21. Documentation: [JEP 451](https://openjdk.org/jeps/451) and [JDK 21 Release Notes](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html).

## 7. Adopt Finalized Java 21 Features

Java 21 includes language features that are finalized and can be used without enabling preview:

### Record patterns

Record patterns allow checking a record type and extracting its components in the same expression:

~~~java
record Point(int x, int y) {}

static int manhattanDistance(Object value) {
    if (value instanceof Point(int x, int y)) {
        return Math.abs(x) + Math.abs(y);
    }
    return 0;
}
~~~

This can make code handling DTOs or record-based data models more concise. Before refactoring, preserve all existing null checks, type checks, and error branches of the current logic.

### Pattern matching for switch

Switch can select branches by type and bind variables, and supports switch expressions:

~~~java
static String describe(Object value) {
    return switch (value) {
        case null -> "null";
        case Integer number -> "integer: " + number;
        case String text -> "text: " + text;
        default -> "other";
    };
}
~~~

With a sealed hierarchy, the compiler can verify switch exhaustiveness. When a new subtype is added, switches that need updating are caught at compile time. Verify `null` and `default` branches against the business contract; do not add a `default` branch mechanically if you want the compiler to warn when the hierarchy changes.

Both features are finalized in Java 21 under [JEP 440](https://openjdk.org/jeps/440) and [JEP 441](https://openjdk.org/jeps/441). `--enable-preview` is not required to use them.

## 8. Check the Impact of Sequenced Collections

Java 21 adds `SequencedCollection`, `SequencedSet`, and `SequencedMap` to explicitly represent encounter order and provide a unified API for first/last elements and reversed views.

Example:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> steps = new ArrayList<>(
        List.of("validate", "process", "publish")
);

String first = steps.getFirst();
String last = steps.getLast();
List<String> reverseView = steps.reversed();

System.out.println(first);
System.out.println(last);
System.out.println(reverseView);
~~~

`reversed()` returns a reverse-ordered view, not an independent copy. For mutable collections, operations through the view write through to the backing collection. Add/remove operations at both ends are optional; unmodifiable collections or unsupported implementations may throw `UnsupportedOperationException`.

In particular, inspect custom classes implementing `List`, `Set`, `SortedSet`, `Map`, or `SortedMap`. The new interfaces add default methods such as `getFirst()`, `getLast()`, `reversed()`, `addFirst()`, and `removeLast()`. Methods with the same names in custom classes may unintentionally become overrides, causing signature conflicts or altered dispatch behavior. Recompile all sources, inspect public APIs of internal libraries, and run iteration-order tests.

These interfaces are a Java Collections Framework API change under [JEP 431](https://openjdk.org/jeps/431). Oracle's documentation includes [Sequenced Collections](https://docs.oracle.com/en/java/javase/21/core/creating-sequenced-collections-sets-and-maps.html).

## 9. Evaluate Virtual Threads as an Option, Not a Mandatory Step

Virtual threads are finalized in Java 21. They suit workloads with many concurrent tasks that spend most of their time waiting on I/O, helping keep blocking code easy to read:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var first = executor.submit(() -> callServiceA());
    var second = executor.submit(() -> callServiceB());

    Result a = first.get();
    Result b = second.get();
}
~~~

When piloting adoption:

- Create one virtual thread per task; do not pool virtual threads for reuse.
- Use a `Semaphore`, connection pool, or rate limiter to bound genuinely scarce resources.
- Audit `ThreadLocal`s caching heavy objects because each virtual thread may create its own copy.
- Measure throughput, latency, heap, and waiting task counts using representative workloads.
- Keep bounded platform-thread executors for CPU-bound tasks if parallelism needs to be constrained by CPU cores.

On the Java 21 runtime, blocking inside a `synchronized` block or native method can pin a virtual thread to its carrier thread and affect scalability. Measure with JFR and inspect monitor-holding regions before changing synchronization. Do not replace every `synchronized` with `ReentrantLock` without identifying the protected invariants.

Pinning behavior depends on the runtime version: JDK 24 changed monitor pinning under JEP 491. If the application later runs on a newer JDK, evaluate against the actual runtime's documentation rather than blindly applying conclusions specific to Java 21. See [Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) and [JEP 444](https://openjdk.org/jeps/444).

## 10. Check ZGC Changes If the Application Requires Low Latency

There is no need to change the garbage collector simply because of upgrading to Java 21. G1 remains the default on typical HotSpot configurations; keep the current collector as the baseline and measure before switching.

If a workload requires low pause times and benchmarks show ZGC is suitable, Java 21 enables Generational ZGC with:

~~~shell
java -XX:+UseZGC -XX:+ZGenerational -Xmx4g -jar application.jar
~~~

This activation syntax is specific to Java 21. Generational ZGC takes advantage of object age differences to collect the Young Generation more frequently. Monitor allocation rate, live set, heap headroom, GC CPU, allocation stalls, and p95/p99 latency.

Distinguish the configuration by runtime:

| Runtime | How to Select ZGC |
|---|---|
| Java 21 | `-XX:+UseZGC -XX:+ZGenerational` |
| JDK 23 | Generational mode is the default when ZGC is selected |
| JDK 24 and later | ZGC has only generational mode; do not pass `-XX:+ZGenerational` as the option was removed |

Do not copy Java 21 flags to newer JDKs without checking. Documentation: [JEP 439](https://openjdk.org/jeps/439), [JEP 474](https://openjdk.org/jeps/474), [JEP 490](https://openjdk.org/jeps/490), and [ZGC Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html).

## 11. Evaluate New APIs Based on Application Needs

You do not need to rewrite all code to use new APIs. Adopt them only when there are clear use cases and appropriate tests:

| API / Change | Migration Impact | How to Verify |
|---|---|---|
| `HttpClient` implements `AutoCloseable` | Client lifecycle can be managed via try-with-resources or a lifecycle owner | Verify shutdown waits for in-flight requests and response bodies are closed |
| `javax.crypto.KEM` | Standard KEM API in JCA; the standard Java 21 algorithm is DHKEM | Verify providers, keys/curves, and two-party interoperability |
| Sequenced Collections | Unified first/last/reversed API | Verify encounter order and custom collection implementations |
| Virtual threads | Thread-per-task model for I/O-bound workloads | Benchmark and check resource limits |

For KEM, do not assume the algorithm is present in every provider or every JDK distribution. Java 21 defines the name DHKEM; Oracle JDK 21 provides an implementation in SunJCE for documented keys/curves. General-purpose applications should request the algorithm via JCA without hardcoding a provider unless deployment policy requires it. Refer to [KEM API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html) and [JEP 452](https://openjdk.org/jeps/452).

## 12. Check Libraries, Agents, and Deployment Environments

Beyond application code, list all components running inside the same JVM:

- Web frameworks, DI, ORM, and validation.
- JDBC drivers, database pools, HTTP clients, and messaging clients.
- Logging, metrics, tracing, profilers, and APM agents.
- Bytecode enhancement, mocking, coverage, and test runners.
- JNI/JNA, native libraries, TLS providers, and security providers.
- Container images, base OS, architecture, and memory limits.

Confirm the vendor publishes JDK 21 support for the exact version in use. Pay special attention to bytecode-generating or -transforming libraries, agents, and reflection-based frameworks. Testing on JDK 21 does not replace testing native libraries on the actual OS and CPU architecture.

## 13. Run the Test Suite Layer by Layer

After the artifact runs on JDK 21:

1. Run unit tests and integration tests using the exact JDK 21 runtime.
2. Run encoding tests with UTF-8 data and required integration encodings.
3. Run date, time, currency, locale, and timezone tests with production locales.
4. Run serialization, reflection, classpath/module path, service loading, and resource lookup tests.
5. Run database, transaction, connection pool, HTTP/TLS, and messaging tests.
6. Check dynamic agent warnings, JVM flags, and startup logs.
7. Run smoke tests on containers or hosts matching production architecture and resource limits.
8. Run load tests to compare startup, throughput, p95/p99 latency, CPU, heap, and GC against the Java 17 baseline.

If results differ, change one variable at a time. Do not change the JDK, framework, database driver, and garbage collector simultaneously, as root-cause analysis becomes difficult.

## 14. Rollback-Ready Deployment Process

A safe rollout should define verification gates:

| Stage | Criteria to Proceed |
|---|---|
| Local/CI with JDK 21 | Compilation, unit tests, and static analysis succeed |
| Integration environment | Encoding, database, HTTP, agents, and native integrations work properly |
| Staging with representative load | Latency, throughput, CPU, memory, and GC are within thresholds |
| Canary | Error rate and p95/p99 do not exceed rollback thresholds |
| Expand rollout | No new errors or degradation trends over time |

Retain the Java 17 artifact and old deployment configuration throughout the rollout so rollback remains possible. Monitor both JVM logs and business metrics; a successful application startup alone is not enough to declare the migration complete.

## 15. Final Checklist

- [ ] Record the Java 17 baseline and full list of JVM flags/dependencies/agents.
- [ ] Run the existing artifact on JDK 21 before recompiling.
- [ ] Verify UTF-8 default charset and specify charsets explicitly at file/protocol boundaries.
- [ ] Update build tools, compiler plugins, test runners, and libraries to support class-file version 65.
- [ ] Use `--release 21` when the release target is Java 21.
- [ ] Run `jdeps --jdk-internals` and `jdeprscan` on the artifact.
- [ ] Address dynamic agent warnings per JEP 451.
- [ ] Verify custom collection implementations against new default methods.
- [ ] Enable virtual threads only after measuring the workload and resource limits.
- [ ] Keep the current GC configuration as a baseline; benchmark before switching to ZGC.
- [ ] Test new APIs such as KEM or `HttpClient` lifecycle only when the application needs them.
- [ ] Run unit, integration, smoke, and load tests in a production-like environment.
- [ ] Compare metrics against the baseline and prepare rollback during rollout.

Upgrading from Java 17 to Java 21 succeeds when the artifact runs properly on the new runtime, builds and libraries are compatible, data does not change unexpectedly, and metrics remain within agreed thresholds. Java 21 features like record patterns, switch patterns, sequenced collections, and virtual threads are opportunities to improve code once the migration foundation is stable; there is no need to adopt all of them in a single upgrade.

## References

- [Oracle JDK 21 Migration Guide](https://docs.oracle.com/en/java/javase/21/migrate/)
- [Preparing for Migration](https://docs.oracle.com/en/java/javase/21/migrate/preparing-migration.html)
- [JDK 21 Significant Changes](https://docs.oracle.com/en/java/javase/21/migrate/significant-changes-jdk-release.html)
- [Java Language Changes for Java 21](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html)
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400)
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440)
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [JEP 452 — Key Encapsulation Mechanism API](https://openjdk.org/jeps/452)
