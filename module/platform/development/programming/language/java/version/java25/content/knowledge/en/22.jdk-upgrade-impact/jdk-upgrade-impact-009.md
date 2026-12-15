# Classifying Upgrade Failures and Choosing Supported API, Tool, or Platform Replacements

## 1. Scope and Evaluation Principles

A JDK upgrade is not merely changing an installation path. An application may compile yet fail to link at runtime, start up successfully yet alter behavior, or remain functionally correct while exhibiting different latency and memory usage.

Within the **JAVA_VERSION_JAVA25** module, this lesson focuses on classifying failures and choosing supported replacements when upgrading from JDK 25 to newer releases.

**Version milestones used in this lesson:**

- JDK 25: released September 2025, serving as the baseline for API and runtime examples.
- JDK 26: removes the Applet API and `Thread.stop`; begins warning when deep reflection mutates `final` fields.
- JDK 27: released September 2026; continues warning on `final`-field mutation, removes built-in JVMCI, `VFORK` on Linux, and several launcher flags; G1 and compact object headers become HotSpot defaults.
- JDK `27.0.1.1`: update released 17/11/2026. In real deployments, pick your vendor's latest security update rather than pinning only to an initial feature release.

Oracle JDK, OpenJDK, and commercial distributions can differ in bundled components, flags, and update schedules. Check the release notes of your exact target vendor and build. This lesson uses Oracle/OpenJDK documentation as its technical reference.

**Core principle:** before replacing an API, determine whether the failure belongs to source compatibility, binary compatibility, behavioral compatibility, JVM configuration, security, or performance. An exception reveals a symptom, whereas the root cause often lies in a dependency, launcher, or execution environment.

## 2. Classifying Compatibility Failures

Java release notes distinguish three main compatibility categories:

| Category | Question to Answer | Common Symptoms |
|---|---|---|
| Source compatibility | Does current source compile with the new compiler? | `cannot find symbol`, `package does not exist`, removed API or missing module |
| Binary compatibility | Do compiled class files link against the new runtime and libraries? | `NoSuchMethodError`, `NoSuchFieldError`, `NoClassDefFoundError`, `AbstractMethodError` |
| Behavioral compatibility | Does the program still yield the same results and operational behavior? | Date/currency formatting changes, TLS handshake fails, HTTP routing differs, latency or heap shifts |

Beyond those three categories, separate three operational groups as well:

- **Launch/configuration:** the JVM fails to start because a flag was removed, renamed, or is no longer recognized.
- **Encapsulation/security:** reflection, native access, certificates, providers, or algorithm policies no longer permit old behavior.
- **Performance/observability:** default collector, object layout, JIT, GC logs, or monitoring counters changed.

### Do Not Confuse Class-File Errors with API Errors

`UnsupportedClassVersionError` usually means the runtime is too old to read class files compiled for a newer target. That is a bytecode version error, not proof that an API was removed.

`NoSuchMethodError` typically appears when a class file links to a method signature no longer present in the class loaded at runtime. Common causes are a dependency version mismatch between compile time and runtime, or a removed API.

`InaccessibleObjectException` usually indicates code attempting to access a member protected by strong encapsulation. Upgrading the JDK can expose a reflection dependency that existed previously.

## 3. Investigation Workflow Before Editing Code

Follow a repeatable workflow per baseline and per vendor:

1. Record JDK vendor, full version/build, OS, architecture, container image, JVM flags, and launch command.
2. Run the existing application on the target JDK before recompiling. Record warnings, startup errors, and behavioral differences.
3. Upgrade frameworks, build plugins, agents, and third-party libraries to versions supporting the target JDK.
4. Run `jdeps` to find dependencies on internal JDK APIs.
5. Run `jdeprscan` to find deprecated APIs, especially `forRemoval`.
6. Compile with the new compiler using an appropriate `--release`.
7. Run functional, integration, security, and performance tests on the exact target runtime.
8. Run canary or staging with a representative workload; compare latency, throughput, heap, GC, TLS, and errors.
9. Cut over production only with comparison results and a verified rollback plan.

Oracle recommends trying to run the application on the new JDK before recompiling, while also updating libraries, compiling if needed, and running `jdeps`. An application merely starting up is insufficient to declare an upgrade safe.

## 4. Using JDK Tools to Locate Root Causes

### 4.1. Confirming Exact Runtime and Compiler

```bash
java -version
javac -version
java -XshowSettings:properties -version
```

Record `java.home`, `java.version`, `java.vendor`, `os.arch`, and JVM arguments. In CI, check the JDKs used for compile, test, packaging, and production launchers; those stages may use different JDKs.

### 4.2. Finding Internal JDK APIs with `jdeps`

```bash
jdeps --multi-release 27 --jdk-internals --recursive application.jar
```

Run the same command on framework and internal library JARs. Output highlights static dependencies on internal APIs and sometimes suggests replacement APIs.

`jdeps` is static analysis. It does not fully detect reflection access, dynamically loaded class names, XML configs, or class names read from external strings. Combine runtime tests, logs, and configuration audits.

### 4.3. Finding APIs Deprecated for Removal with `jdeprscan`

```bash
jdeprscan --release 27 -l --for-removal application.jar
```

This command builds a list of APIs marked for removal in the target release. Re-run after upgrading dependencies to see whether newer libraries still reference any flagged APIs.

### 4.4. Inspecting Class Files and JARs

```bash
javap -verbose -classpath application.jar com.example.Main
jar --validate --file application.jar
```

`javap -verbose` prints major versions and class-file details. `jar --validate` checks JAR structural issues such as duplicate entry names, unusual paths, and header consistency.

### 4.5. Using Logs and JFR When Failures Appear Only at Runtime

```bash
java -Xlog:class+load=info,exceptions=info -jar application.jar
```

When suspecting monitor contention or `final`-field mutations, use JFR to capture corresponding events. You do not need trace-level logging on everything for long periods; choose tags per hypothesis and keep recordings short enough to compare.

## 5. Removed APIs or Behaviors: Choosing Functional Replacements

The table below summarizes practical changes across JDK 25–27. Legacy API/flag names appear only to identify sites requiring fixes.

| Signal in Code or Logs | Status on New JDK | Supported Replacement Direction |
|---|---|---|
| `Socket` constructor using `stream=false` to create a datagram socket | Throws `IllegalArgumentException` from JDK 25 | Use `java.net.DatagramSocket` for UDP |
| `java.applet.*`, `javax.swing.JApplet` | Applet API removed in JDK 26 | Migrate UI to a web app or standalone desktop app |
| `Thread.stop` | Removed in JDK 26 | Use cooperative cancellation: interrupts, cancellation flags, and status checks in tasks |
| `ThreadPoolExecutor.finalize` | Removed in JDK 27 | Manage executor lifecycle explicitly via `shutdown`, `awaitTermination`, or `ExecutorService` in try-with-resources |
| `sun.misc.Unsafe` memory-access methods | Deprecated for removal | Use `VarHandle` for typed field/array and memory operations; use Foreign Function & Memory API for native/off-heap memory |
| `sun.rt._sync*` counters | Removed in JDK 25 | Use corresponding JFR monitor events |
| PerfData periodic sampling | Removed in JDK 25 | Use JFR or JMX/MXBeans for observability data |
| `jdk.lang.Process.launchMechanism=VFORK` on Linux | Deprecated in JDK 25, removed in JDK 27 | Use default `POSIX_SPAWN`; if a specific compatibility reason exists, test `FORK` |
| Built-in JVMCI/Graal JIT in Oracle JDK | JVMCI and related flags removed in JDK 27 | Use HotSpot's default C2 compiler or choose a GraalVM distribution explicitly supporting the target JDK |
| `UseCompressedClassPointers` | Deprecated in JDK 25, obsolete in JDK 27 | Remove flag; HotSpot JDK 27 always uses compressed class pointers |
| `noverify`, `Xverify:none` | Removed in JDK 27 | Do not disable bytecode verification; fix invalid bytecode or dependencies |
| `verifyremote` | Removed in JDK 27 | If that specific mode is genuinely needed, use `Xverify:remote` |
| `noclassgc` | Removed in JDK 27 | Use `Xnoclassgc` if a proven operational requirement exists; normally keep default class unloading |

Some APIs have no one-to-one replacement. For instance, applets must be redesigned at the UI architecture and distribution level. Do not seek a Java plugin emulator to prolong a platform-retired model.

## 6. Example: Fixing `Socket` Usage for UDP

Starting in JDK 25, the two `java.net.Socket` constructors taking a `stream` parameter no longer allow creating datagram sockets when `stream` is `false`. Use the abstraction matching the protocol:

```java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;

public class UdpSender {
    public static void send(byte[] payload, String host, int port)
            throws Exception {
        InetAddress address = InetAddress.getByName(host);

        try (DatagramSocket socket = new DatagramSocket()) {
            DatagramPacket packet =
                new DatagramPacket(payload, payload.length, address, port);
            socket.send(packet);
        }
    }
}
```

`DatagramSocket` models UDP with an explicit resource lifecycle. Verify timeouts, packet sizes, DNS, firewalls, and packet loss/duplication handling per application protocol requirements.

## 7. Internal APIs, Strong Encapsulation, and Reflection

Since JDK 17, strong encapsulation prevents default access to many JDK internals. When a library uses reflection to access a private field or method of the JDK, failures can surface as `InaccessibleObjectException` or `IllegalAccessError`.

How to handle:

1. Run `jdeps --jdk-internals` to find static dependencies.
2. Inspect stack traces to pinpoint the library performing reflection.
3. Upgrade the library to a version supporting module encapsulation and the target JDK.
4. If your own code accesses internal APIs, replace them with supported public APIs or SPIs.
5. Use `--add-opens` only as a transitional measure scoped to specific modules/packages while upgrading dependencies.

Do not use `--illegal-access` as a solution. That option has been obsolete since JDK 17 and does not restore relaxed encapsulation.

### Replacing `Unsafe` Memory Access by Purpose

Not all `Unsafe` operations map to the same replacement:

| Purpose | Supported API |
|---|---|
| Typed field, array element, or variable access | `VarHandle` |
| Atomic updates and memory ordering | `VarHandle` or `java.util.concurrent.atomic` classes |
| Accessing native/off-heap memory | Foreign Function & Memory API (`Arena`, `MemorySegment`, `Linker`) |
| Calling native functions | Foreign Function & Memory API, or JNI when project compatibility requires it |

Example allocating native memory with managed lifetime:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

public class NativeBuffer {
    public static void useBuffer() {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment buffer = arena.allocate(1024);
            buffer.fill((byte) 0);
            // Use buffer within the arena scope.
        }
    }
}
```

`Arena` manages memory segment lifetime; once the arena closes, the segment can no longer be accessed. With `VarHandle`, select the right access modes and memory ordering for synchronization needs. Do not replace an `Unsafe` call with a `VarHandle` solely based on method name without checking semantics.

## 8. Preparing for Restrictions on Mutating `final` Fields via Deep Reflection

Starting in JDK 26, the JVM warns when code uses deep reflection to mutate `final` instance fields. JDK 27 continues emitting this warning. A future release is planned to deny such mutations by default.

The source usually lies in serializers, dependency injection frameworks, mocking libraries, object mappers, or frameworks attempting to write directly to `final` fields.

### Locating the Mutating Library

Run in a test environment:

```bash
java --illegal-final-field-mutation=debug -jar application.jar
```

Or enable JFR and read the event:

```bash
jfr print --events jdk.FinalFieldMutation recording.jfr
```

The event includes the class declaring the field, field name, thread, and stack trace to trace the library performing the mutation.

### Future-Proofing with `deny` Mode

```bash
java --illegal-final-field-mutation=deny -jar application.jar
```

If the application fails, upgrade or replace the mutating library and review object construction via constructors, factories, builders, or official framework APIs.

`--enable-final-field-mutation` can be granted temporarily to specifically identified modules if a dependency cannot yet be replaced. This is a transitional exception, not a target configuration. Do not enable `ALL-UNNAMED` across the entire classpath merely to silence warnings.

## 9. Replacing Removed Monitoring Counters with JFR and JMX

JDK 25 removed PerfData periodic sampling and legacy monitor counters in the `sun.rt._sync*` namespace. Tools reading PerfData files directly or relying on these internal counters must be updated.

### Replacing Monitor Counters

| Removed Counter | Replacement JFR Event |
|---|---|
| `_sync_ContendedLockAttempts` | `jdk.JavaMonitorEnter` |
| `_sync_Parks` | `jdk.JavaMonitorWait` |
| `_sync_Notifications` | `jdk.JavaMonitorNotify` |
| `_sync_Inflations` | `jdk.JavaMonitorInflate` |
| `_sync_Deflations` | `jdk.JavaMonitorDeflate` |
| `_sync_MonExtant` | `jdk.JavaMonitorStatistics` |
| `_sync_FutileWakeups` | No designated replacement |

For heap usage and management data, use JMX/MXBeans or JFR instead of reading PerfData directly. JFR suits time-ordered event analysis and stack traces; MXBeans suit current-state metrics and periodic polling.

Do not assume every legacy counter has an equivalent metric. When a counter has no replacement, clarify the actual operational question being asked and design an application-level metric or alternative instrumentation.

## 10. Fixing Obsolete JVM Flags and Logging

### 10.1. `VFORK` on Linux

JDK 25 deprecated `VFORK`; JDK 27 removes this mechanism. Remove the old launch mechanism setting and use default `POSIX_SPAWN`. Choose `FORK` only if a tested compatibility reason exists.

### 10.2. JVMCI/Graal JIT

JDK 27 removes built-in HotSpot JVMCI in Oracle JDK, related JVMCI/Graal modules, and flags containing `JVMCI`, including `UseGraalJIT`.

If an application depended on Graal JIT:

- Re-evaluate performance with HotSpot's default C2 compiler.
- If the Graal compiler is mandatory, pick a GraalVM distribution explicitly supporting your target baseline JDK; check the vendor's release calendar and support lifecycle. As of 27/11/2026, the GraalVM release calendar lists the 25.x feature line; do not assume it is a drop-in runtime replacement for JDK 27.
- Do not assume a `jdk.graal.compiler` module can be carried from an older JDK into JDK 27.

### 10.3. Launcher Options

| Legacy Flag | Action |
|---|---|
| `noverify`, `Xverify:none` | Remove; no replacement |
| `verifyremote` | Use `Xverify:remote` if this mode is genuinely needed |
| `noclassgc` | Use `Xnoclassgc` if keeping classes unloaded is proven necessary |

Do not disable the verifier to mask bytecode errors. If an agent or bytecode generator produces invalid classes, update the agent/generator rather than disabling verification.

### 10.4. Migrating to Unified Logging

JDK 27 removes several legacy tracing flags long superseded by Unified Logging:

| Legacy Tracing Flag | Supported Configuration |
|---|---|
| `TraceClassLoading` | `-Xlog:class+load=info` |
| `TraceClassUnloading` | `-Xlog:class+unload=info` |
| `TraceExceptions` | `-Xlog:exceptions=info` |
| `Xloggc:gc.log` | `-Xlog:gc:file=gc.log` |

Example rotating GC log configuration:

```bash
java '-Xlog:gc*=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M' -jar application.jar
```

If legacy parsers read custom GC log formats, update the parsers for Unified Logging tags and decorators; do not just swap the flag while keeping old format assumptions.

## 11. Behavioral Changes: Locale, Charset, and Timezone

An application may throw no exceptions yet return different strings or timestamps than before.

### Default Charset

Since JDK 18, UTF-8 is the default charset across all operating systems. Applications upgrading from JDK 17 or earlier may read/write files differently if they previously relied on the host code page.

Specify the charset when a protocol or file format requires a particular encoding:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

byte[] bytes = Files.readAllBytes(Path.of("input.txt"));
String content = new String(bytes, StandardCharsets.UTF_8);
```

For text protocols, config files, and cross-system files, specify charsets explicitly rather than relying on host defaults.

### Locale and Date/Currency Formatting

CLDR is Java's default locale data source. CLDR versions change across JDK releases; JDK 25 uses CLDR 47, while JDK 27 uses CLDR 48.2. Date, number, currency formatting, country names, or parsing may change.

The `java.locale.useOldISOCodes` property has had no effect since JDK 25 and is removed in JDK 27. If integration data still uses legacy ISO language codes for Hebrew, Indonesian, or Yiddish, update data to the current codes `he`, `id`, and `yi`; do not keep the old property in launchers.

When outputs represent business data, pass an explicit `Locale` and use formatters with defined patterns:

```java
import java.text.NumberFormat;
import java.util.Locale;

NumberFormat format =
    NumberFormat.getCurrencyInstance(Locale.forLanguageTag("vi-VN"));
```

Do not assert on locale-dependent formatted strings as if they were stable storage formats. For machine-readable data, use standardized formats; for display, test against the target locale.

### Timezone Database

The JDK bundles IANA timezone data, which updates across releases. JDK 25, JDK 27, and JDK 27 updates can bundle different timezone database versions.

Test business logic sensitive to daylight saving time, timezone history, transition dates, and local midnight. Use region-named `ZoneId` values instead of fixed offsets when logic is tied to geographic time zones.

## 12. Networking and Security Changes Requiring Testing

### Built-in HTTP Server

In JDK 27, `com.sun.net.httpserver.HttpServer` changes context path matching from string-prefix to path-prefix. For instance, context `/foo` matches `/foo`, `/foo/`, and `/foo/bar`, yet no longer matches `/foobar`.

If the application uses `HttpServer`, test adjacent routes, trailing slashes, and routes with similar prefix segments. Do not rely on old string-prefix behavior for routing or access control.

### TLS, Truststores, and Crypto Providers

JDK releases can update TLS algorithms, security properties, CA certificates, and provider implementations.

Key cases to test:

- JDK 25 removed several expired or discontinued root certificates from `cacerts`.
- Several `SunPKCS11` PBE `SecretKeyFactory` implementations were removed in JDK 25 due to key encoding inconsistencies with `SunJCE`.
- JDK 27 adds hybrid post-quantum key exchange for TLS 1.3 in JSSE; test with proxies, load balancers, and TLS peers in the environment.

When handshakes or HSM operations fail, collect TLS handshake diagnostics, provider names, algorithms, and certificate chains. Update truststores or providers per current security requirements. Do not re-add expired CAs or weaken `disabledAlgorithms` merely to keep old connections running.

## 13. Default Changes That Can Affect Performance

JDK 27 changes several HotSpot defaults:

- G1 becomes the default garbage collector in all environments.
- Compact object headers are enabled by default.
- `UseCompressedClassPointers` becomes obsolete; class pointers are always compressed in objects.

These changes can affect heap footprint, pauses, throughput, native agents, profilers, and heap analysis tools. An application may stay functionally correct yet exhibit different performance characteristics.

Verification workflow:

1. Capture baseline latency, throughput, allocation rate, heap committed/used, and GC pauses on the older JDK.
2. Run the same workload on the new JDK with runtime defaults.
3. Compare CPU, GC, memory, safepoints, and p95/p99 latency.
4. Confirm native agents/JVMTI/profilers do not depend on internal object layout.
5. Tune collector or object-header options only with reproducible data.

Do not treat object header layouts or internal offsets as an application contract. If native code must access objects, use JNI/FFM and supported APIs instead of assuming heap structure.

## 14. Build, Bytecode, and Preview/Incubator Errors

### Use `--release` to Pin the API Target

When the compiler is newer than the deployment runtime, use `--release` to pin language level, class-file target, and Java SE APIs:

```bash
javac --release 25 -d out src/com/example/*.java
```

In Maven/Gradle, configure toolchains/compiler release consistently across compile, test, and packaging. Do not set only `sourceCompatibility` while forgetting runtime target or dependency bytecode.

### Checking Class-File Versions

If `UnsupportedClassVersionError` occurs:

1. Check the actual runtime with `java -version`.
2. Check which JDK the compiler/build tool used.
3. Inspect major version with `javap -verbose`.
4. Recompile with the proper `--release` or upgrade the runtime to a supported baseline.
5. Check every dependency JAR, agent, and plugin for class files newer than the runtime.

### Preview and Incubator Features Are Not Stable APIs

Preview class files are bound to the release in which they were compiled; do not assume preview class files from JDK 25 run on JDK 26/27. Incubator modules can also change APIs or be removed between releases.

For production applications and shared libraries, prefer final APIs. If a project experiments with preview/incubator features, pin the exact JDK, compile/run with matching flags, isolate the dependency, and plan to remove or update it upon release upgrades. Do not enable `--enable-preview` globally to fix compatibility errors.

## 15. Example: Replacing `Thread.stop` with Cooperative Cancellation

When a task must stop, use interruption and let code exit cleanly:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class WorkerExample {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                 Executors.newSingleThreadExecutor()) {
            Future<?> task = executor.submit(() -> {
                while (!Thread.currentThread().isInterrupted()) {
                    doOneUnitOfWork();
                }
            });

            // When cancellation is needed:
            task.cancel(true);
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    private static void doOneUnitOfWork() {
        // Execute one unit of work that can terminate safely.
    }
}
```

In production code, handle `InterruptedException` by restoring interrupt status when needed and releasing resources in `finally` or try-with-resources. Tasks must check interruption at safe points; do not assume the JVM can forcibly kill arbitrary code while keeping invariants intact.

## 16. Example: Replacing Finalization with Explicit Lifecycle Management

For resources such as files, sockets, database connections, or native memory, use `AutoCloseable` and try-with-resources:

```java
public final class DataSession implements AutoCloseable {
    private boolean closed;

    public void execute() {
        if (closed) {
            throw new IllegalStateException("Session is closed");
        }
        // Perform work.
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            // Release resources explicitly.
        }
    }
}

try (DataSession session = new DataSession()) {
    session.execute();
}
```

`Cleaner` is appropriate only as a last-resort safety net when a resource might be forgotten; it does not replace deterministic resource closing. For executors, call `shutdown` and await termination or use `ExecutorService` in try-with-resources on supporting JDKs.

## 17. Upgrade Error Matrix and First Actions

| Symptom | Priority Error Group | First Check | Remediation Direction |
|---|---|---|---|
| `cannot find symbol` | Source/API | Release notes, compile classpath, module graph | Replace removed API or upgrade dependency |
| `NoSuchMethodError` | Binary/linkage | Dependency tree and loaded class | Align compile/runtime versions, rebuild |
| `UnsupportedClassVersionError` | Bytecode target | `java -version`, `javap -verbose` | Use `--release` or upgrade runtime |
| `InaccessibleObjectException` | Encapsulation | Stack trace, reflecting library | Upgrade/replace library; scope package opens temporarily only |
| `IllegalArgumentException` creating UDP | Behavioral/API | `Socket` constructor with `stream=false` | Use `DatagramSocket` |
| JVM fails to start, `Unrecognized VM option` | Launcher/config | JVM arguments in scripts/containers | Remove or switch to current option |
| `final`-field mutation warning | Reflection/security | `--illegal-final-field-mutation=debug`, JFR | Upgrade/replace library, test deny |
| GC/monitor dashboards lose metrics | Observability | PerfData reader, `sun.rt._sync*` | Migrate to JFR/JMX/MXBeans |
| Date/currency parse or format differs | Behavioral/locale | Locale, CLDR, timezone data | Pass explicit `Locale`/`ZoneId`/format, update tests |
| TLS/HSM handshake fails | Security/provider | Certificate chain, provider, algorithm | Update truststore/provider and test peer |
| p99/heap/CPU shifts | Performance/defaults | GC, object headers, JIT, CPU quota | Compare identical workloads, measure before tuning |

## 18. Testing and Rollout Plan

A migration can be divided into verification gates:

### Gate 1 — Static

- `jdeps --jdk-internals` has no unresolved internal dependencies lacking a remediation plan.
- `jdeprscan --for-removal` findings are triaged with owners and deadlines.
- JARs, module descriptors, agents, and JVM flags are inventoried.
- No preview class files remain outside JDK-pinned experimental projects.

### Gate 2 — Startup and Linking

- Application starts on the target JDK.
- No unaddressed warnings remain for obsolete options, internal reflection, or `final`-field mutation.
- Service loaders, JNI/FFM, agents, and frameworks load cleanly.
- Test runners and production launchers use the same controlled flag set.

### Gate 3 — Behavior and Security

- Test HTTP routes, locale, charset, timezone, serialization, and boundary inputs.
- Test TLS handshakes, trust chains, HSM/providers, and certificate rotation.
- Test cancellation, resource cleanup, reflection, and module access.
- Test API integrations with external peers/agents.

### Gate 4 — Performance and Operations

- Compare p50/p95/p99 latency, throughput, CPU, heap, GC, and startup.
- Capture JFR to inspect CPU, allocations, locks, and threads.
- Verify dashboards/alerts after migrating monitoring off internal counters.
- Canary before expanding; retain previous artifacts and JDK for rollback within the approved window.

## 19. Pre-Sign-Off Upgrade Checklist

- [ ] Recorded vendor, full JDK version/build, OS, architecture, and container image.
- [ ] Categorized issues across source, binary, behavioral, launch, security, and performance.
- [ ] Ran the application on the target JDK before recompiling.
- [ ] Updated frameworks, build tools, agents, and dependencies.
- [ ] Ran `jdeps --jdk-internals` on the application and relevant libraries.
- [ ] Ran `jdeprscan --release 27 -l --for-removal`.
- [ ] Used `--release` and verified the class-file target.
- [ ] Removed internal JDK API dependencies and unsupported reflection.
- [ ] Replaced removed APIs/flags with supported alternatives.
- [ ] Resolved `final`-field mutations and tested in `deny` mode.
- [ ] Migrated monitoring to JFR/JMX where PerfData or internal counters no longer apply.
- [ ] Tested locale, charset, timezone, TLS, providers, and HTTP routing.
- [ ] Re-measured G1, compact object headers, heap, and latency on representative workloads.
- [ ] Confirmed the target vendor runtime and update release remain supported.
- [ ] Prepared canary, rollback plan, and rollout halt criteria.

### Official References

1. [Oracle JDK Migration Guide, Release 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html)
2. [Oracle JDK Migration Guide — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html)
3. [Oracle JDK Migration Guide — Removed APIs](https://docs.oracle.com/en/java/javase/27/migrate/removed-apis.html)
4. [Oracle JDK Migration Guide — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html)
5. [Oracle JDK Migration Guide — Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/27/migrate/preparing-final-field-mutation-restrictions.html)
6. [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
7. [Consolidated JDK 27 Release Notes and Update History](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
8. [Oracle JDK 26 Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
9. [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html)
10. [Oracle Java SE 27 — The java Command and Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
11. [Oracle Java SE 27 — The jdeps Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html)
12. [Oracle Java SE 27 — The jdeprscan Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html)
13. [Oracle Java SE 27 — Internationalization Guide](https://docs.oracle.com/en/java/javase/27/intl/index.html)
14. [Oracle Java SE 27 — Deprecated API List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html)
15. [GraalVM Release Calendar](https://www.graalvm.org/release-calendar/)
