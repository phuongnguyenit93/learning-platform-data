# Distinguishing Source, Bytecode, Linking, and Runtime Behavioral Compatibility

A JDK upgrade can succeed at compilation yet still fail at startup, when the JVM loads dependencies, or when a specific business flow executes. The reason is that **source compatibility, bytecode format, binary linking, and runtime behavior are distinct layers**. Each layer requires its own verification approach.

This lesson belongs to the **Upgrade Impact** chapter of the **Java 25** (`JAVA_VERSION_JAVA25`) module, covering the topic **“Distinguishing Source, Bytecode, Linking, and Runtime Behavioral Compatibility”**. The content uses JDK 27 as the current runtime reference at the time of writing (27/11/2026), while explaining how to inspect Java 25 and earlier JDK projects. The focus is on pinpointing which layer a failure belongs to, choosing the right tools, and building a test matrix before rollout.

## 1. Four Compatibility Layers When Upgrading a JDK

| Layer | Core Question | When Errors Typically Appear |
| --- | --- | --- |
| **Source compatibility** | Does existing source code still compile with the new compiler? | Compile |
| **Bytecode compatibility** | Can the target JVM read and verify the `.class` files? | Class load/verify |
| **Linking compatibility** | Are the classes, methods, fields, modules, and providers referenced by bytecode still found and accessible? | Link/resolve or first invocation |
| **Behavioral compatibility** | Does running code preserve expected semantics, outputs, security, and operational characteristics? | Runtime/test/production |

Oracle's JDK 27 Release Notes use three categories: Source, Binary, and Behavioral compatibility. In upgrade practice, separating **bytecode format** from **binary linking** makes failures easier to localize: a class file may be readable by the JVM while a method it references has disappeared from a dependency. That is a linking error, not a bytecode format error.

```mermaid
flowchart TD
    A["Source code"] --> B["Compile with javac"]
    B --> C[".class bytecode"]
    C --> D["JVM loads and verifies"]
    D --> E["Resolve classes, methods, fields, modules"]
    E --> F["Execute application"]
    F --> G["Observed behavior and SLO"]
    B --> X["Source incompatibility"]
    D --> Y["Bytecode incompatibility"]
    E --> Z["Linkage incompatibility"]
    G --> W["Behavioral incompatibility"]
```

A project may pass one layer and fail at the next. For example, unchanged source and older class files can still be read by a new JVM, yet throw `NoSuchMethodError` at runtime because a library changed a method signature.

## 2. Source Compatibility: Does Existing Source Code Still Compile?

Source compatibility concerns whether the new compiler accepts existing source code. Affecting changes include:

- The language adds keywords or changes syntax rules.
- APIs are deprecated and then removed.
- Return types, overloads, generic signatures, or access modifiers in dependencies change.
- Annotation processors, compiler plugins, or build plugins are incompatible with the new JDK.
- Code depends on JDK-internal APIs or unexported packages.
- Code uses preview features from a different release.

### Use `--release` to Control Both Language and Target APIs

When using a newer JDK compiler to produce artifacts for an older release, prefer `--release`. This option constrains the language version, class-file target, and the set of Java/JDK APIs permitted for that release.

Example using the JDK 27 compiler to build a Java 25 artifact:

```bash
javac --release 25 \
  -d build/classes \
  src/main/java/com/example/App.java
```

Do not substitute `-source 25 -target 25` if your goal is API control. `-source` and `-target` alone do not restrict the entire platform API to the older release; code can accidentally reference APIs present only in the newer JDK and then fail when running on the target JDK.

Do not combine `--release` with `--source` or `--target`. Check `javac --help` for the compiler in use to see supported release targets.

### Passing Compilation Does Not Prove Passing Runtime

`--release 25` only checks source and compile-time APIs against Java 25. It does not prove that:

- Third-party dependencies are compatible with the target JDK runtime.
- Reflection, JNI, agents, or service loading work.
- Defaults for TLS, locale, charset, GC, and JVM options remain the same.
- The application meets throughput/latency targets in the real deployment environment.

Thus, compilation is a gate check, not the entire upgrade process.

## 3. Bytecode Compatibility: Can the JVM Read `.class` Files?

The compiler translates source into class files following the format defined in the JVM Specification. A class file contains `major_version` and `minor_version`.

Common milestones:

| Java release | Class-file major version |
| --- | ---: |
| Java 8 | 52 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Newer JVMs can generally read non-preview bytecode from older releases. The reverse is not true: an older JVM cannot load a class file with a `major_version` newer than it supports.

For example, a dependency built with JDK 27 has major version 71. If the application runs on JDK 25, the JVM can report:

```text
java.lang.UnsupportedClassVersionError:
  ... class file version 71.0,
  this runtime only recognizes class file versions up to 69.0
```

This error does not mean the source code is wrong. The runtime is trying to load bytecode newer than the JVM can handle.

### Checking Class-File Version

Use `javap -verbose` to inspect a class file:

```bash
javap -verbose \
  -classpath build/libs/app.jar \
  com.example.App
```

In the output, look for `major version` and `minor version`. Run this on key dependencies whenever you suspect a JAR was built with a higher JDK than the runtime.

### Preview Bytecode Is a Special Case

Class files using preview features have `minor_version` equal to **65535**. This kind of class file is tied to the exact Java release that produced it and can only be loaded when preview is enabled on that exact release.

For example:

- Preview class files produced by JDK 25 do not become reusable bytecode for JDK 27 simply by adding `--enable-preview`.
- When moving to a new release, recompile the source against the corresponding preview API/language feature or remove the dependency on preview.
- Do not confuse preview features with incubator modules. Incubator modules are resolved via module options such as `--add-modules`; preview features use `--enable-preview`.

For artifacts used long-term in production, avoid preview dependencies unless you plan to upgrade and recompile on every release.

## 4. Linking Compatibility: Bytecode References Something That No Longer Exists

After the JVM reads and verifies a class file, it must resolve symbolic references to classes, interfaces, methods, fields, and modules. A binary compiled earlier can still fail to link against a new set of dependencies.

Common breaking changes:

- Removing a class or method referenced by older bytecode.
- Changing a method from instance to static or vice versa.
- Changing a class to an interface or vice versa.
- Changing access levels or module exports.
- Replacing a dependency with a version that does not preserve the API the application compiled against.
- Runtime failing to find a provider declared in service configuration.

### Common Linkage Errors

| Exception/Error | Common Meaning | Where to Check |
| --- | --- | --- |
| `NoClassDefFoundError` | The JVM needs a class but cannot define/load it; can also occur after an earlier class initialization failure | Classpath/module path, dependency packaging, class initialization |
| `NoSuchMethodError` | Bytecode references a method no longer present in the loaded class | Library version, method descriptor, dependency mediation |
| `NoSuchFieldError` | Referenced field is no longer present in the runtime class | Library version, field name/type |
| `AbstractMethodError` | Runtime object does not provide an implementation for an abstract method needed by the caller | Interface/base class and implementation JAR |
| `IncompatibleClassChangeError` | Class/interface or static/instance relationship no longer matches the bytecode | API changes and mismatched JAR versions |
| `IllegalAccessError` | Bytecode no longer has permission to access the class/member at runtime | Access modifiers, module exports, module graph |
| `VerifyError` | Bytecode fails the JVM verifier | Bytecode generator, compiler, instrumentation/agent |
| `ServiceConfigurationError` | `ServiceLoader` cannot load or instantiate a configured provider | `META-INF/services`, `provides`/`uses`, module path |

`ClassNotFoundException` differs from `NoClassDefFoundError`: it is usually thrown by explicit class-loading APIs such as `Class.forName`, whereas `NoClassDefFoundError` is a `LinkageError` thrown when the JVM cannot define a required class during linking/execution.

### Dependency Version Mismatch Example

Suppose an application compiled against a library:

```java
package com.acme.billing;

public class InvoiceFormatter {
    public String format(long invoiceId) {
        return "INV-" + invoiceId;
    }
}
```

The application's bytecode records a call to `format(long)`. If at deployment time the dependency is replaced with a version that only has `format(String)`, the application source was not necessarily recompiled; yet when invoking the old method, the JVM can throw `NoSuchMethodError`.

This is why you must inspect the **actual packaged dependency graph**, not just look at `pom.xml` or `build.gradle`.

## 5. Distinguishing Bytecode Errors from Linking Errors

| Symptom | Bytecode Format | Linking |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Usually a class file newer than the JVM | Not a missing-method error |
| `VerifyError` | JVM cannot verify bytecode | May be caused by a bytecode generator/agent producing invalid bytecode |
| `NoSuchMethodError` | Class file was already read | Symbolic method reference could not be resolved |
| `NoSuchFieldError` | Class file was already read | Field reference could not be resolved |
| `IllegalAccessError` | Class file was already read | Runtime access permission is no longer valid |

When an error occurs, do not rush to change `--release`, increase heap, or add module flags. Identify which class was loaded, from which JAR, with which major version, and which method/field descriptor is being resolved.

An investigation approach:

1. Capture the full exception and stack trace.
2. Identify the failing class and the classloader/module loading it.
3. Inspect the actual JAR version inside the image/package.
4. Use `javap -verbose` to inspect bytecode and method references when needed.
5. Compare the compile-time dependency API with the runtime dependency API.
6. Check classpath, module path, service providers, and bytecode-transforming agents.

## 6. Inspecting Dependencies and JDK-Internal APIs

The JDK has supported public APIs and internal packages meant for implementation. Dependencies on internal APIs may run in one release but be blocked, changed, or removed in another.

### Using `jdeps`

Find references to JDK-internal APIs:

```bash
jdeps --jdk-internals \
  --class-path "lib/*" \
  build/libs/app.jar
```

For multi-release JARs, specify the release to analyze:

```bash
jdeps --multi-release 27 \
  --jdk-internals \
  build/libs/app.jar
```

`jdeps` analyzes static dependencies from class files. It is useful for finding internal packages/classes directly referenced by bytecode, but it does not fully see:

- Reflection constructing class/method names from strings.
- JNI/native code accessing internal structures.
- Service providers present only in runtime configuration.
- Plugins loaded dynamically from external directories.
- Call paths generated by frameworks or bytecode instrumentation.

Therefore, zero warnings does not mean the application is completely free of dependencies on JDK implementation details.

### Using `jdeprscan`

Scan for deprecated Java SE APIs referenced in JARs/classes:

```bash
jdeprscan build/libs/app.jar
jdeprscan --for-removal build/libs/app.jar
```

`jdeprscan` focuses on deprecated APIs belonging to Java SE. It does not report deprecated APIs in third-party libraries. Depending on the tool version, `jdeprscan`'s `--release` supports only a set of historical releases listed in `jdeprscan --help`; do not pass `--release 27` if the tool does not support that value.

Combine both tools:

- `jdeps`: find internal dependencies and module/package relationships.
- `jdeprscan`: find usage of deprecated Java SE APIs, especially APIs deprecated for removal.
- Unit/integration tests: verify reflection, native calls, service loading, and branches undetectable by static analysis.

## 7. Strong Encapsulation and Module Access

Since JDK 17, JDK-internal packages are strongly encapsulated. Reflection accessing private fields/methods of `java.*` packages without the module being opened can throw `InaccessibleObjectException`. Passing compilation does not guarantee reflection passes at runtime.

Points to remember:

- `--illegal-access` has been obsolete since JDK 17 and is no longer a way to open all JDK internals.
- `--add-exports` grants access to public types in an exported package to the target module.
- `--add-opens` opens a package for deep reflection to the target module.
- Both options are scoped workarounds; they do not turn JDK-internal APIs into stable compatibility contracts.

Example opening a package to code on the classpath:

```bash
java \
  --add-opens java.base/java.lang=ALL-UNNAMED \
  -jar app.jar
```

Use such options only after identifying which library needs access, which package needs opening, and why. The long-term fix is to upgrade/replace the library or switch to a supported public API. Do not maintain a broad list of `--add-opens` as a default configuration across every environment.

## 8. Preview Features, Incubator Modules, and Binary Deployment

These three dependency categories have different deployment requirements:

| Category | Example | Conditions |
| --- | --- | --- |
| Standard API | `java.util`, `java.net.http` | API supported by Java SE per release |
| Preview feature | Structured Concurrency in current releases | Compile and run with `--enable-preview` on the exact JDK release |
| Incubator module | Vector API in `jdk.incubator.vector` | Resolve module with `--add-modules` or `requires`; API may change |

If a public library exposes preview/incubator types in method signatures, consumers of the library must share the same JDK constraints. Avoid exposing these types in public APIs if the library is meant to run across multiple releases.

When upgrading a JDK:

1. Inventory preview/incubator dependencies in source and dependency JARs.
2. Confirm whether the API still exists and how its signatures changed in the target release.
3. Recompile with the exact target JDK if using preview features.
4. Inspect compile flags, runtime flags, and the module graph inside containers/images.
5. Do not treat preview bytecode from an earlier release as a reusable artifact for a new release.

## 9. Behavioral Compatibility: Code Runs, Yet Results May Differ

Behavioral compatibility relates to observable semantics and results at runtime. Changes can come from:

- Default charset, locale, timezone, and CLDR/IANA data.
- TLS protocols, cipher suites, certificate validation, and security properties.
- Default garbage collector, heap ergonomics, JIT, and object layout.
- Reflection rules, final-field mutation, and native access.
- Service provider defaults, module resolution, and classloaders.
- Deprecated or removed JVM options.
- Differences across vendor distributions, OS, architecture, and container limits.

An application may require no source changes and still behave differently when reading files, formatting currency, validating TLS, selecting a GC, or recording diagnostic data.

## 10. Examples of Behavioral Changes Across JDKs

The following examples remain practically relevant for applications upgrading from older JDKs to current JDKs:

| Change | Release | Risks to Check |
| --- | --- | --- |
| UTF-8 becomes the default charset of Java SE APIs | JDK 18 | File/import/export relying on default encoding may read/write differently on Windows or legacy locale environments |
| Strong encapsulation by default | JDK 17 | Frameworks using deep reflection into JDK internals may fail |
| Security Manager permanently disabled | JDK 24 | Applications cannot enable/install Security Manager as before; policies relying on it no longer apply |
| G1 is the default GC in all HotSpot environments | JDK 27 | Constrained environments that previously selected Serial GC may have a different throughput/latency/memory profile |
| Compact Object Headers on by default | JDK 27 | Heap footprint and layout change; agents/native code relying on internal headers must be verified |
| JFR redacts certain command-line arguments, initial environment variables, and system properties | JDK 27 | Diagnostic recordings may no longer show these values; do not rely on JFR to store secrets |
| Warnings when deep reflection mutates final fields | JDK 27 | Serialization/mock/injection libraries relying on mutating final fields need upgrading before future restrictions |
| LDAP provider no longer sets three default JNDI factory properties automatically | JDK 27 | Applications relying on provider-set factory control/object/state must declare configuration explicitly |

Not every application is affected by every change. Select the items relevant to your actual APIs, configuration, and environment.

### Example: Default Charset

On JDK 17 and earlier, the default charset could depend on the OS/locale. Starting in JDK 18, Java SE APIs default to UTF-8.

Risky code:

```java
// Encoding depends on the runtime's default charset.
try (var reader = new java.io.FileReader("legacy-data.txt")) {
    // ...
}
```

If the file was created with a specific encoding, specify the charset explicitly:

```java
try (var reader = java.nio.file.Files.newBufferedReader(
        java.nio.file.Path.of("legacy-data.txt"),
        java.nio.charset.Charset.forName("windows-1252"))) {
    // ...
}
```

`windows-1252` is only an example. Choose the charset matching the file/service contract; do not hard-code encodings based on a developer machine.

### Example: Default GC Change in JDK 27

JDK 27 selects G1 as the default collector in all HotSpot environments. Some heavily resource-constrained environments previously selected Serial GC. Applications that explicitly pass `-XX:+UseSerialGC` or `-XX:+UseG1GC` will not have their collector changed by the new default.

When upgrading the JDK, compare:

- Throughput and p95/p99 latency.
- GC pauses, allocation rate, and heap occupancy.
- Native memory and RSS inside containers.
- Startup time and behavior under low CPU/memory quotas.

Do not choose a GC based solely on its name or microbenchmark results. Run a representative workload and select the collector according to SLOs.

## 11. Security Is Also Part of Behavioral Compatibility

A newer JDK may reject protocols, certificates, key sizes, or algorithms that older environments still accepted. These are usually intentional changes to raise the security bar.

Check:

- TLS protocols and cipher suites negotiated by client/server.
- Certificate chains, validity, hostname verification, and truststores.
- Security properties such as `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, and `jdk.crypto.disabledAlgorithms`.
- Installed providers and provider order.
- Key sizes, signature algorithms, and certificate algorithms still accepted.
- Mutual TLS, LDAP, Kerberos, XML signatures, and other authentication integrations.

On Oracle JDK 27, current TLS information can be inspected with:

```bash
java -XshowSettings:security:tls -version
keytool -showinfo -tls
```

Supported protocols/cipher suites vary by JDK vendor, security properties, and providers. Do not lower security levels or re-enable weak algorithms merely to make old tests pass. If a partner still uses insecure algorithms, coordinate upgrades on both sides or design a time-bounded, approved transition.

### Security Manager Is No Longer a Runtime Barrier

Since JDK 24, Security Manager has been permanently disabled. Applications cannot enable it at startup or install a custom Security Manager at runtime. If an older application relied on policy files/permission checks to isolate plugins, redesign isolation using process/container boundaries, OS permissions, network policies, secret isolation, and appropriate API gateways. Do not retain `-Djava.security.manager` flags in new startup scripts.

## 12. Checking Removed/Deprecated APIs and JVM Options

Some issues do not appear when compiling source because they reside in startup scripts, build plugins, agents, or runtime libraries.

Check:

- JVM options that have been removed or have no effect.
- APIs deprecated for removal that dependencies still call.
- Whether tools/compilers/annotation processors support the new JDK.
- Whether Java agents, native libraries, and profilers have compatible builds.
- Whether Docker base images and JRE/JDK runtime images contain all required modules/resources.

For example, JDK 27 removes legacy bytecode verification flags such as `-noverify`, `-verifyremote`, and `-Xverify:none`. If deployment scripts still include them, the JVM may fail to start. Do not retain verifier-disabling flags to bypass bytecode errors; fix the bytecode generator/agent causing the issue.

Read the release notes for **every JDK release between source and target**. When upgrading from JDK 17 to JDK 27, changes in JDK 18, 21, 24, 25, 26, and 27 can all have an impact, even if the application skips intermediate releases.

## 13. Layered Analysis Process

| Step | Question | Tools/Evidence |
| --- | --- | --- |
| 1. Lock environment | Which JDK vendor/build is building/running? | `java -version`, `javac -version`, image digest, JVM flags |
| 2. Source | Do code and annotation processors still compile? | Target compiler, `--release`, compile warnings/errors |
| 3. Bytecode | Do class files have compatible major/minor versions? | `javap -verbose`, dependency inventory |
| 4. Linking | Does the runtime resolve all classes/methods/fields/modules/providers? | Full stack traces, classpath/module path, `jdeps`, dependency tree |
| 5. Runtime behavior | Are business results, security, and performance preserved? | Unit/integration/contract tests, TLS tests, locale/charset tests, JFR/GC metrics |
| 6. Deployment | Are runtime image, flags, agents, and native libraries correct? | Container smoke test, startup logs, platform matrix |
| 7. Rollout | Does canary meet SLOs? | Error rate, throughput, p95/p99, heap/GC, rollback signal |

### Collecting a Baseline Before Changing the JDK

Save metrics under identical workload conditions:

- Build ID, dependency lock/graph, and JDK vendor/build.
- JVM flags, GC, heap, CPU/memory limits, and OS/architecture.
- Startup-to-ready time, throughput, p50/p95/p99, and error rate.
- Heap used/committed, RSS, allocation rate, GC count/pauses.
- Contract test results for file encoding, locale, timezone, TLS, and persistence.
- Warnings/deprecation output, startup options, and class-loading diagnostics.

Do not use metrics from two different workloads to conclude whether the new JDK is faster or slower.

## 14. Practical Pre- and Post-Upgrade Verification Commands

### Identifying the Running JDK

```bash
java -version
javac -version
java -XshowSettings:properties -version
```

Record vendor, runtime version, `java.home`, `file.encoding`, `native.encoding`, `user.language`, `user.country`, and `user.timezone` where relevant.

### Checking Target API/Bytecode

```bash
javac --release 25 -d build/classes src/main/java/com/example/App.java
javap -verbose -classpath build/libs/app.jar com.example.App
```

`--release 25` is an example when an artifact needs Java 25 compatibility. For another target, choose the release matching the minimum runtime the product commits to support.

### Analyzing Dependencies

```bash
jdeps --jdk-internals --class-path "lib/*" build/libs/app.jar
jdeprscan build/libs/app.jar
jdeprscan --for-removal build/libs/app.jar
jar --describe-module --file build/libs/app.jar
```

On Windows, the separator for multiple paths in a classpath is a semicolon. Use `jdeps --help`, `jdeprscan --help`, and `jar --help` from the exact JDK to inspect supported options.

### Trial Runtime Execution Before Recompiling

Oracle recommends trying to run the application on the new JDK before modifying source code. This helps separate runtime/dependency issues from issues introduced by newly edited source code.

```bash
java -jar build/libs/app.jar
```

Record startup warnings, obsolete VM options, linkage errors, and test behavior. Then upgrade libraries/build plugins, run static analysis, and recompile with the appropriate `--release`.

## 15. Designing a JDK Upgrade Test Matrix

Do not test only one laptop configuration. Applications typically run across multiple runtimes, OSes, and containers.

| Test Dimension | Cases to Include |
| --- | --- |
| JDK | Current runtime, target JDK, and supported vendor distributions |
| Build | New compiler with `--release` target; build plugins/annotation processors |
| Packaging | Classpath, module path, shaded JAR, multi-release JAR, runtime image |
| OS/architecture | Linux/Windows/macOS; x64/ARM64 if supported |
| Container | CPU quota, memory limit, read-only filesystem, non-root user |
| Security | TLS/mTLS, truststore, certificates, key providers, LDAP/Kerberos |
| Data | Charset, locale, timezone, serialization, database driver |
| Runtime | GC, JIT, agents, JNI, reflection, classloader, service loader |
| Workload | Startup, steady-state, peak load, batch, background jobs, failure/retry |

### Test Suites by Compatibility Layer

| Test Group | Example Tests |
| --- | --- |
| Source | Compile all source with the target compiler or `--release` |
| Bytecode | Verify major/minor versions of the application and dependencies |
| Linking | Run with final dependency graph; verify classes/methods/fields/modules/providers |
| Behavior | Contract tests, golden files, timezone/locale/charset, TLS, and business invariants |
| Performance | Same workload, same CPU quota; compare throughput, latency, GC, and RSS |
| Operations | Startup scripts, health checks, shutdown, logging, JFR, monitoring, and rollback |

Tests must cover rare paths: error paths, retries, plugin loading, legacy serialization, scheduled jobs, and historical data processing. These are often where behavioral changes appear only after running for a while.

## 16. Practical Exercise: Evaluating `shop-service` Upgrade from JDK 25 to JDK 27

### Context

`shop-service` is currently built and run on JDK 25. The team wants to move the runtime to JDK 27 to adopt current improvements. The application uses an HTTP client, JDBC, LDAP integration, JSON serialization, scheduled jobs, and a Java agent for performance monitoring.

### Tasks

1. **Establish baseline:** record JDK vendor/build, JVM flags, dependency graph, OS/container limits, throughput, p95/p99, error rate, heap/GC, and RSS.
2. **Check source:** build with JDK 27; if Java 25 support is still needed, use `--release 25` and check source/processor warnings.
3. **Check bytecode:** inspect major/minor versions of the app, agent, and all dependencies; look for preview classes tied to JDK 25.
4. **Check linking:** run with the final dependency graph; resolve `NoSuchMethodError`, `NoClassDefFoundError`, `IllegalAccessError`, and service provider failures.
5. **Analyze internals/deprecations:** run `jdeps --jdk-internals`, `jdeprscan`, and `jdeprscan --for-removal`; audit reflection/native integrations.
6. **Check behavior:** test charset, locale, timezone, JSON/file import-export, JDBC, LDAP factory properties, TLS/mTLS, and certificate validation.
7. **Check runtime changes:** measure default G1, default compact headers, final-field mutation warnings, and JFR redaction on JDK 27.
8. **Check startup options:** remove removed JVM flags; confirm the agent/profiler and container entrypoint support JDK 27.
9. **Run integration/performance tests:** use the same dataset, workload, CPU/memory limits, and dependency state as the baseline.
10. **Canary:** deploy a subset of JDK 27 instances; monitor startup, errors, latency, heap/GC, TLS, and business metrics.
11. **Rollout decision:** expand once compatibility gates and SLOs pass; if errors occur, roll back to a known-good image/JDK/dependency pair.
12. **Handover:** document each incompatibility, root cause, fix, test evidence, and tracking owner.

### Report Template

| Item | JDK 25 | JDK 27 | Result |
| --- | --- | --- | --- |
| JDK vendor/build | Not recorded | Not recorded | Not tested |
| Compiler/`--release` | Not recorded | Not recorded | Not tested |
| Class-file major/minor | Not measured | Not measured | Not tested |
| Deprecated/internal APIs | Not scanned | Not scanned | Not tested |
| Dependency/linkage errors | Not measured | Not measured | Not tested |
| Reflection/agents/native | Not checked | Not checked | Not tested |
| Charset/locale/timezone | Not measured | Not measured | Not tested |
| TLS/LDAP/security | Not measured | Not measured | Not tested |
| Startup-to-ready | Not measured | Not measured | Not tested |
| Throughput/p95/p99 | Not measured | Not measured | Not tested |
| Heap/GC/RSS | Not measured | Not measured | Not tested |
| Error rate/business invariants | Not measured | Not measured | Not tested |

Do not fill in fabricated numbers. Record the exact JDK build, image digest, workload manifest, command line, and test reports so others can reproduce the results.

### Completion Criteria

- Can explain how source, bytecode, linking, and behavioral compatibility differ.
- Can distinguish `UnsupportedClassVersionError` from linkage errors.
- Uses `--release` for the right target and inspects class-file versions.
- Understands the limitations of `jdeps` and `jdeprscan`.
- Identifies the impact of strong encapsulation, preview/incubator features, and removed JVM options.
- Verifies runtime/security changes relevant to the application.
- Has a baseline, test matrix, canary criteria, and rollback pair.

## References

- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): migration workflow, compatibility issues, removed APIs, and tools.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): source, binary, behavioral, and runtime changes per release.
- [Oracle JDK 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): running the application before recompiling, updating dependencies, `--release`, `jdeps`.
- [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): semantics of `--release`, `--source`, `--target`, and preview compilation.
- [Oracle JDK 27 — The jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): dependency analysis and JDK-internal APIs.
- [Oracle JDK 27 — The jdeprscan Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): scanning deprecated Java SE APIs and analysis limits.
- [Java Virtual Machine Specification, Java SE 27 — Class File Format](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html): major/minor version and preview class file loading rules.
- [Java Language Specification, Java SE 27 — Binary Compatibility](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-13.html): binary compatibility and API changes that can cause linkage errors.
- [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): G1, compact headers, JFR, and final-field mutation changes.
- [Oracle JDK 25 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html): impact from JDK 24 and migration guidance.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change since JDK 18.

**Conclusion:** A JDK upgrade is only considered compatible when **source compiles, bytecode is loaded by the JVM, all symbolic references link successfully, and runtime behavior continues to meet requirements**. Use `--release`, `javap`, `jdeps`, and `jdeprscan` to catch static issues; use integration, contract, security, and performance tests to uncover runtime changes. Read release notes across every JDK milestone, address dependencies and JVM options before rollout, and run a canary against SLOs. Passing compilation is the first step; runtime evidence is what determines whether an upgrade is safe.
