# Compatibility Review, Native Access Configuration, and Deployment Documentation Before Production Use

## Lesson Scope

This lesson belongs to the **Practice and Migration** chapter of module **JAVA_VERSION_JAVA22**, focusing on bringing knowledge introduced in Java 22 that remains useful in modern Java into real operational environments.

A program that compiles on a developer's machine does not prove it uses the right runtime, loads native libraries cleanly, or can roll back safely if deployment fails. Before releasing, define the exact supported combination and collect verification evidence for that combination.

This lesson uses the permanent FFM API in `java.lang.foreign`, rather than revisiting old FFM preview or incubator rounds. Examples specific to modern runtimes are cross-referenced against **JDK 27 documentation as of 2026-11-25**. JDK 27 serves as the lesson's reference point, not a mandate that every system must adopt that version.

You will produce three deliverables:

1. A compatibility profile specifying JDK, dependencies, OS, architecture, and native libraries.
2. A launch configuration granting native access strictly where actually used.
3. Deployment documentation enabling operators to start, verify, stop, and roll back the application.

Procedures in this lesson are practical guidelines; pass/fail statuses for a specific system must be filled in from actual test runs.

## 1. Defining Compatibility Targets

The phrase “supports Java 22 and above” can hide many assumptions. Separate these dimensions:

| Compatibility Dimension | What Must Be Stated | Example Issue |
| --- | --- | --- |
| Source code | Language level and APIs used | Code calls an API finalized in a version newer than the baseline. |
| Bytecode | Compilation target and execution JDK | Runtime cannot read class files newer than itself. |
| Java dependencies | Versions of frameworks, drivers, agents, libraries | A bytecode agent does not yet support target JDK class file formats. |
| Feature status | Permanent, preview, or incubator | Enabling a flag does not turn an old preview API into the current API. |
| Native | Binary, function signatures, ABI, and OS library dependencies | Correct filename yet wrong architecture or missing OS library. |
| Runtime config | Module path, classpath, and JVM options | Flags present in IDE yet missing in the service process. |
| Behavior | Outputs, formatting, timeouts, error handling | Program starts yet output or error behavior shifts. |
| Resources | Heap, native memory, threads, and CPU | Heap remains flat while off-heap memory grows per request. |

The unit of deployment verification is a specific combination, such as:

```text
Java artifact + dependency set
+ JDK distribution and build
+ OS / architecture / C runtime
+ native binary set
+ launch configuration
```

Changing one piece of this combination can invalidate prior evidence. Release profiles should therefore be tied to artifact versions and configurations, not solely to source branch names.

### 1.1. Recording Compilation Baseline and Target Runtime Separately

- **Compilation baseline:** the minimum Java level the product's source and APIs must satisfy.
- **Deployment runtime:** the JDK actually executing inside the service or released image.

For instance, a component using only permanent FFM can set a Java 22 baseline while being verified on newer runtimes. If you add APIs finalized in Java 24 or 25, revisit the baseline.

Do not raise the baseline merely because a developer machine has a newer JDK installed. Conversely, do not claim continued support for an old baseline after adding newer APIs without a verified compatibility mechanism.

## 2. Reviewing Feature Status Before Locking Down Targets

Distinguish three groups:

| Group | Deployment Implication | Action Needed |
| --- | --- | --- |
| Permanent feature or API | Needs no preview flag just to use the feature | Verify introduction version, signatures, and actual dependencies. |
| Preview | Tied to a specific release; may change before finalization | Follow exact target JDK docs; re-evaluate source code on JDK upgrades. |
| Incubator | Experimental module with its own lifecycle | Verify module, APIs, and activation flags on each supported JDK. |

Examples for reading Java 22 material in a modern context:

- FFM has been permanent since Java 22; calling restricted methods still involves native access. “Permanent” and “granted native access” are separate properties.
- `Gatherer` has been permanent since Java 24. When extending code learned earlier as preview, check [current Gatherer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html).
- Class-File API package has been permanent since Java 24; see [java.lang.classfile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html).
- `ScopedValue` has been permanent since Java 25; see [ScopedValue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html).
- Vector API remains an incubator module in JDK 27 docs. If used, inspect `jdk.incubator.vector` separately rather than assuming it shares FFM's status. See [JDK 27 Vector API module](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).

These milestones guide baseline selection and reading the right APIs. This lesson does not ask you to preserve old preview variants for new deployments.

### 2.1. Do Not Carry Old Preview Bytecode Forward to Newer JDKs

Enabling `--enable-preview` on a newer JDK does not permit running preview class files from previous releases. The JVM specifies that preview-dependent class files load only on the exact matching release with preview enabled. See [JVMS: class file version and preview](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.1).

When upgrading an application that previously used preview:

1. Identify parts currently depending on preview.
2. Migrate source to APIs or syntax supported by the target JDK.
3. Recompile the application and affected components.
4. Re-verify behavior, especially if signatures or API contracts changed.
5. Remove preview flags if the migrated application no longer needs them.

Do not leave flags in deployment configs just because a past exercise used them.

## 3. Inventorying Toolchains and Dependencies

### 3.1. Identifying the Exact Java Processes

Record the compiler and launcher versions used in the pipeline:

```text
java --version
javac --version
```

Beyond major version, record vendor, full build string, and where the runtime comes from. Then verify each real process:

| Process | Details to Confirm |
| --- | --- |
| CI compiler | JDK and compilation target. |
| Test JVM | JDK plus flags needed by test suites. |
| Build tool JVM | Whether the JDK is supported by the build tool. |
| Deployed application process | Actual runtime and launcher configuration. |

These processes can differ. A flag passed to the build process does not automatically apply to the application JVM or a forked test JVM.

Oracle's migration guide likewise emphasizes reviewing tools, libraries, and program behavior when changing JDKs. See [Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html).

### 3.2. Using --release for Its Intended Purpose

For code using only permanent features and APIs present in Java 22, for example:

```text
javac --release 22 -d out src/com/example/report/Main.java
```

`--release` enforces language level, target class file version, and platform APIs supplied by the compiler for that release, within the set of releases the compiler supports. It does not certify third-party dependencies or C binary compatibility.

If code uses `Gatherer` finalized in 24, passing `--release 22` does not backport that API to 22. Incubator APIs must likewise be evaluated against the exact JDK and module in use.

See [javac: compiling for other releases](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

### 3.3. Analyzing JDK Dependencies and Deprecated APIs

Filenames below are illustrative; when running on real artifacts, supply all dependencies.

```text
jdeps --multi-release 27 --recursive --jdk-internals --class-path "lib/native-bridge.jar" report-app.jar
```

This command flags internal JDK dependencies. `--multi-release 27` picks the matching branch when inspecting multi-release JARs; it is not a bytecode conversion flag.

```text
jdeprscan --for-removal --class-path "lib/native-bridge.jar" report-app.jar
```

The second command finds Java SE APIs marked deprecated for removal. `jdeprscan` does not replace deprecation checks for third-party libraries.

If dependent classes are missing, supply the missing classpath and re-run. Never declare “no issues” from a scan that still reports unresolved dependency errors.

See [jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) and [jdeprscan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html).

### 3.4. Finding Native-Using Components on Modern JDKs

JDK 27 provides the `jnativescan` tool:

```text
jnativescan --release 27 --module-path modules --add-modules com.example.report
```

To print the list of modules to review:

```text
jnativescan --release 27 --module-path modules --add-modules com.example.report --print-native-access
```

Example for a JAR on the classpath:

```text
jnativescan --release 27 --class-path report-app.jar --print-native-access
```

The tool finds references to restricted methods and `native` method declarations. The target release should match the intended runtime. These commands belong to the modern JDK toolset under discussion, not a requirement that JDK 22 ships them. See [jnativescan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html).

Output is input for review, not a list to blindly grant permissions to without inspection. With plugins, reflection, custom classloaders, or nested JAR packaging, ensure analysis covers how the app actually runs.

Static scanning and runtime testing complement each other: static tools see only analyzable references, while tests exercise only executed paths.

## 4. Understanding Native Access Precisely

### 4.1. Which Operations Require Native Access?

In FFM, operations such as loading a library via `SymbolLookup.libraryLookup`, creating downcalls, creating upcalls, or reinterpreting segment sizes can be restricted.

Allocating and reading/writing a segment via normal APIs does not mean every operation requires native access. Check the exact methods called rather than granting permission merely upon seeing an import of `java.lang.foreign`. See [Java 22 restricted methods list](https://docs.oracle.com/en/java/javase/22/docs/api/restricted-list.html).

On modern JDKs, also inventory dependencies using JNI. Starting in JDK 24, warnings and restrictions were aligned more consistently across JNI and FFM. A library using JNI transitively can still require native access configuration for the application. See [native access changes from JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html).

### 4.2. Granting to the Module Performing the Operation

Suppose an application is structured as:

```text
com.example.report
        |
        v
com.example.nativebridge
        |
        v
FFM restricted methods
        |
        v
libcodec.so / codec.dll / libcodec.dylib
```

If code inside `com.example.nativebridge` directly invokes restricted calls, that module must receive native access. Granting it only to the module containing `main` does not propagate permission to dependencies.

For JNI, locate both where the native library is loaded and where `native` methods are declared, rather than looking only at high-level library call sites.

Sections below use `com.example.report` and `com.example.nativebridge` as illustrative module names.

### 4.3. Flags That Solve Different Problems

| Setting | Purpose |
| --- | --- |
| `--enable-native-access=...` | Permits the specified modules to perform native access. |
| `--enable-preview` | Permits using preview features of the exact matching release. |
| `--add-modules=...` | Adds modules to the set of resolved root modules. |
| `--add-opens=...` | Opens packages for deep reflection within the specified scope. |
| `-Djava.library.path=...` | Supplies a search path for library-loading mechanisms that consult this property. |

Never substitute one flag for another. Permanent FFM does not need `--enable-preview` just for making native calls. Setting `java.library.path` also does not grant native access permission.

A valid path alone does not prove a library will load: the binary must also match the OS, architecture, and native dependencies.

## 5. Launcher Configuration for Classpath and Module Path

### 5.1. Applications Running on the Classpath

Example executable JAR with an appropriate manifest and dependencies:

```text
java --enable-native-access=ALL-UNNAMED -jar report-app.jar
```

`ALL-UNNAMED` applies to all code on the classpath, not a single JAR among them. Document this broad scope clearly in deployment docs.

JVM options must precede `-jar`, the main class name, or `--module`. Placed after the JAR name, the string becomes an application argument rather than a JVM option.

### 5.2. Applications Running on the Module Path

Suppose directory `modules` contains the application's modules:

```text
java --enable-native-access=com.example.nativebridge --module-path modules --module com.example.report/com.example.report.Main
```

If multiple modules directly invoke native operations:

```text
--enable-native-access=com.example.nativebridge,com.vendor.codec
```

Never pass a package name, DLL filename, or Maven artifact name in place of a module name.

Inspect a JAR's module name with:

```text
jar --describe-module --file modules/native-bridge.jar
```

A JAR on the module path may be an explicit module or an automatic module; derive the name from actual inspection and packaging. See [jar --describe-module](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html).

A JAR containing `module-info.class` placed on the classpath behaves as a non-modular JAR. Hence, a module descriptor inside the package is not enough to determine runtime module identity. See [JAR File Specification: Modular JAR files](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html#modular-jar-files).

### 5.3. Executable JAR Manifest

A JAR launched with `java -jar` can declare the attribute:

```text
Enable-Native-Access: ALL-UNNAMED
```

The supported value here is `ALL-UNNAMED`; this attribute does not accept arbitrary lists of module names. Do not assume a manifest attribute inside an arbitrary library JAR on the classpath grants permission to that library by itself.

See [JAR manifest: Enable-Native-Access](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html#main-attributes).

Record explicitly whether permission is configured via manifest or launcher flags. When troubleshooting, inspect both rather than reading only one startup script.

### 5.4. Avoid Scattering Flags Into Shared Environments

Options can be passed via `JDK_JAVA_OPTIONS`, yet the `java` launcher reads that environment variable and child processes can inherit it. If used, scope it tightly to the service's configuration and document its value in the deployment profile.

Maintaining a single source of truth for launch settings avoids mismatches such as:

- IDE grants permission, while the deployed service does not.
- CI machine has an environment variable causing tests to pass unexpectedly.
- A new script is updated, while a service wrapper keeps old settings.

Syntax and argument handling by the launcher are specified in [the java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 6. Verifying Native Access Policy on the Target Runtime

### 6.1. Do Not Treat Warnings as Proof of Proper Configuration

According to JDK 27 documentation at this lesson's reference date:

| Mode | Behavior When a Module Lacks Native Access |
| --- | --- |
| `warn` | Permits the operation and emits a runtime warning; still documented as the default in JDK 27. |
| `deny` | Rejects unauthorized native access operations with `IllegalCallerException`. |

This lesson uses `deny` to verify configuration explicitly. Never treat silencing warnings as a readiness criterion. See [JDK 27 Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html).

With a JDK 27 runtime, a modular verification command is:

```text
java --illegal-native-access=deny --enable-native-access=com.example.nativebridge --module-path modules --module com.example.report/com.example.report.Main
```

With the classpath:

```text
java --illegal-native-access=deny --enable-native-access=ALL-UNNAMED -jar report-app.jar
```

`--illegal-native-access` appeared in JDK 24 and is not an option on JDK 22. If a product supports both older baselines and newer runtimes, tailor launcher configs per runtime version. Do not push newer JDK flags into all profiles and tolerate “unrecognized option” errors.

When changing JDK versions, re-check option availability and defaults. Release profiles should record the exact policy used rather than guessing future release defaults.

### 6.2. Exercising the Real Native Path

An application might load its native library only on the first request. In that case, starting cleanly with `deny` does not prove native configuration works.

Verification tests should deliberately trigger:

1. Loading the required library.
2. Looking up mandatory symbols.
3. Creating bindings matching signatures.
4. Calling a small operation with known input and output.
5. Exercising error paths or associated resource cleanup.

If optional native plugins or features exist, clarify which branches are enabled in release configs and test them.

Do not let silent automatic fallbacks mask failures. If falling back to Java is permitted, observe and log the active mode; if native is mandatory, readiness checks must report not ready.

### 6.3. Checking Permissions Inside the Bridge Component

`Module.isNativeAccessEnabled()` was added in Java 22. A startup check can live directly inside the bridge component:

```java
package com.example.nativebridge;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class NativeBootstrap {
    private NativeBootstrap() {}

    public static Path checkedLibraryPath(String configuredPath)
            throws IOException {
        Module module = NativeBootstrap.class.getModule();

        if (!module.isNativeAccessEnabled()) {
            String target = module.isNamed()
                    ? module.getName()
                    : "ALL-UNNAMED";

            throw new IllegalStateException(
                    "Native access is required; start with "
                    + "--enable-native-access=" + target);
        }

        Path path = Path.of(configuredPath);
        if (!path.isAbsolute()) {
            throw new IllegalArgumentException(
                    "Native library path must be absolute");
        }

        Path realPath = path.toRealPath();
        if (!Files.isRegularFile(realPath)) {
            throw new IllegalArgumentException(
                    "Native library path is not a regular file");
        }
        return realPath;
    }
}
```

This is an application fail-fast policy check, not complete library-loading code. It catches missing permissions even when the current runtime would otherwise allow execution with a warning.

Inspecting the bridge class's module verifies the exact component intended to invoke restricted methods. Having module permission and an existing file path does not yet verify ABI, native dependencies, or function signatures—those still require subsequent checks. See [Module.isNativeAccessEnabled](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/Module.html#isNativeAccessEnabled()).

## 7. Reviewing Native Binaries and Memory Lifetimes

### 7.1. Native Compatibility Profile

Record at least these details for each packaged binary:

| Item | Details to Confirm |
| --- | --- |
| Binary identity | Name, version, build origin, and checksum. |
| Platform | OS, architecture, C runtime, and related system requirements. |
| Native dependencies | Dependent shared libraries needed in the runtime environment. |
| ABI | Calling convention, C types, struct layout, padding, and alignment. |
| Symbols | Exported function names and library versioning rules. |
| Java signatures | Matching `FunctionDescriptor` and `MethodHandle` types. |
| Error contract | Return codes, output parameters, or other library-documented error reporting. |

The Linker relies on the ABI to construct calls. Types like C `long` or `size_t` should never be mapped via a one-size-fits-all assumption across platforms. `Linker.canonicalLayouts()` provides standard ABI layouts. See [Linker](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html).

A matching symbol name does not prove a matching descriptor. Never take one call succeeding by luck as signature verification.

### 7.2. Documenting Ownership and Lifetimes

For every pointer crossing the Java/native boundary, answer:

- Who allocates and who frees?
- Where does buffer size come from?
- Does native code use the pointer only during the call or retain it?
- Which threads may access it?
- During shutdown, what guarantees native code has stopped using it?

`Arena.ofConfined()` restricts access to the owning thread. `Arena.ofShared()` allows multi-threaded access, yet sharing an arena does not automatically provide application-level data synchronization. See [Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html).

When callbacks exist, stop or unregister them per library contract and wait until native code stops invoking them before freeing stubs and associated memory.

For libraries loaded via `SymbolLookup.libraryLookup(..., arena)`, the arena also governs lookup and library lifetimes. That scope must encompass all invocations using those symbols. See [SymbolLookup](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SymbolLookup.html).

### 7.3. Monitoring Off-Heap Memory

FFM can allocate off-heap memory. Consequently, measuring heap alone cannot capture total process resource usage. See [MemorySegment: heap and native segments](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html).

Under repeated load tests, monitor:

- Total process memory and its trend over many processing cycles.
- Active native operations and their buffer sizes.
- Cleanup behavior across success, failure, and cancellation paths.
- Shutdown time and any unfinished operations.

Set limits and targets strictly from measurements on the target configuration. For example, a native-using service must budget memory for buffers and native libraries alongside configured Java heap.

## 8. Testing Deployment Artifacts in a Representative Environment

Do not stop at tests run inside an IDE. Test the exact JAR, module set, or runtime image slated for release.

### 8.1. Purposeful Test Matrix

| Group | What to Verify | Evidence to Save |
| --- | --- | --- |
| Startup | Correct runtime, options, and complete dependencies | Build identification logs and chosen configuration. |
| Business logic | Representative inputs, boundaries, malformed inputs | Outputs and comparison criteria. |
| Native access | Real native branch with explicit permissions | Permitted modules and outcome under selected policy. |
| ABI and library | Load, symbol lookup, known-output call | Exact binary used and invocation output. |
| Lifecycle | Success, failure, timeout, cancellation, and shutdown | Cleanup order and remaining in-flight work. |
| Performance | Throughput, latency, and resources under load | Measurement setup, load level, and acceptance thresholds. |
| Deployment | Run via actual launcher or service wrapper | Versioned command or service definition. |
| Rollback | Revert to a defined prior bundle | Rollback outcome and data constraints. |

Avoid multiplying every combination mechanically. Define actually supported environments, pick tests matching what changed, and explicitly list unverified combinations.

### 8.2. For Vector API or Numerical Workloads

If the product includes vector kernels, evaluate results and performance on actual target CPUs. Follow the species, tail-handling path, and numerical tolerance specified for the kernel.

Do not extrapolate a benchmark from a developer laptop to all deployment hosts. When scalar fallbacks exist, test both correctness and reporting of which path is active.

This belongs to the computational contract. Native access does not grant SIMD support, nor does it replace required incubator module configuration.

### 8.3. For Runtime Images or Containers

Custom runtimes must include every module required by the application config, including service providers or branches triggered only in production. Test the exact produced image.

`jlink` assembles modules and dependencies into a runtime image; the publisher takes responsibility for keeping that image updated. See [jlink](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html).

For application-distributed native libraries, ensure:

- Binaries and native dependencies exist in the image or deployment path.
- Image, JVM, and binary architectures match.
- Environment C runtime satisfies binary requirements.
- Service account has read permissions on required files.
- Start and stop behavior remains correct under the process manager.

Application native files must be inventoried separately; a Java module list alone does not account for them.

## 9. Writing Actionable Deployment Documentation

Good documentation enables someone else to reproduce deployment from the release bundle. Every item must have a concrete source; avoid vague instructions like “install a newer Java” or “add necessary flags”.

### 9.1. Minimum Sections of a Deployment Profile

| Section | Contents |
| --- | --- |
| Release identity | Version, artifact checksums, configs, and native binaries. |
| Supported environment | Tested JDK vendor/build, OS, architecture, and native requirements. |
| File layout | Locations of JARs/modules, native libraries, configs, and logs. |
| Startup procedure | Exact launcher command or service unit configuration. |
| Native access grants | Permitted modules, rationale, and where declared. |
| Readiness verification | Readiness criteria and a small probe checking the native path. |
| Monitoring | Native/fallback mode, errors, latency, and resource metrics to watch. |
| Shutdown | Stop accepting work, wait for in-flight work, and release resources. |
| Rollback | Prior bundle versions, sequence, and data compatibility constraints. |
| Troubleshooting | Symptoms, data to gather, and owning contacts. |

### 9.2. Example Argument File for a JDK 27 Runtime

Assuming a modularized release lives under `/opt/report`, configuration can use `runtime-jdk27.args`:

```text
--illegal-native-access=deny
--enable-native-access=com.example.nativebridge
-Dnative.codec.path=/opt/report/native/libcodec.so
--module-path
/opt/report/modules
--module
com.example.report/com.example.report.Main
```

Launch by referencing the argument file:

```text
java @/opt/report/config/runtime-jdk27.args
```

`native.codec.path` is an application-defined property in this example that the app itself must read. The JVM does not load a library merely because that property is set.

On Windows, when passing an `@`-prefixed argument in PowerShell, quote it:

```powershell
java '@C:/apps/report/config/runtime-jdk27.args'
```

Paths inside the argument file must be adapted to Windows paths, such as `C:/apps/report/modules` and `C:/apps/report/native/codec.dll`. Use proper quoting if paths contain spaces.

This profile is for JDK 27. If supporting another runtime, create a verified profile for that runtime rather than copying all flags verbatim.

### 9.3. Profile Template to Fill with Actual Results

```text
RELEASE_ID:
JAVA_ARTIFACTS_AND_CHECKSUMS:
NATIVE_ARTIFACTS_AND_CHECKSUMS:
CONFIGURATION_REVISION:

COMPILE_BASELINE:
RUNTIME_VENDOR_AND_FULL_VERSION:
SUPPORTED_OS_AND_ARCHITECTURE:
NATIVE_RUNTIME_REQUIREMENTS:

LAUNCHER_OR_SERVICE_CONFIGURATION:
NATIVE_ACCESS_TARGETS_AND_REASONS:
PREVIEW_OR_INCUBATOR_REQUIREMENTS_IF_ANY:

READINESS_CHECK:
EXPECTED_RESULT:
VALIDATION_EVIDENCE:

RESOURCE_LIMITS_AND_ACCEPTANCE_CRITERIA:
SHUTDOWN_PROCEDURE:
ROLLBACK_BUNDLE:
DATA_COMPATIBILITY_FOR_ROLLBACK:
OPERATIONS_OWNER:
```

For non-applicable fields, state not applicable and why. For untested items, record that status along with remaining work. Never turn an empty field into an implicit assumption.

## 10. Preparing Rollback Alongside Deployment

An upgrade may change JDK, Java dependencies, native binaries, and launch configuration together. Rolling back only the JAR file can leave an unverified combination behind.

The rollback bundle should specify:

```text
Previous Java artifact
+ matching dependencies
+ runtime or image previously used
+ matching native binaries
+ matching launch configuration
```

Before permitting rollback, inspect data created or modified by the new version. If the old version cannot read new formats, prepare a data handling plan or block simple rollback.

A typical shutdown sequence for a service using native code:

1. Stop accepting new work.
2. Wait for or cancel active work per policy.
3. Confirm native code has stopped accessing buffers and callbacks.
4. Release resources and libraries according to ownership rules.
5. Stop the process and start the target version bundle.
6. Run readiness and a small business verification check.

Exact steps depend on the library and application. Interrupting or cancelling a Java task does not by itself guarantee an underlying native call has terminated.

Choose phased rollouts and abort criteria based on meaningful signals: output errors, native errors, latency, rising total process memory, or failed readiness. Operators must know thresholds and next actions before release.

## 11. Sign-Off Conditions Before Production Use

Mark a combination ready only when every question is answered with evidence:

| Question | Sign-Off Condition |
| --- | --- |
| Do we know exactly what will run? | Artifacts, dependencies, runtime, and configs are uniquely identified. |
| Does code still rely on old API variants? | Uses APIs fit for target JDK; any preview/incubator usage is documented. |
| Who needs native access? | Modules performing operations are identified and configured accordingly. |
| Does config actually reach the app process? | Tested via the deployment launcher or service wrapper. |
| Has the native branch been executed? | Verified load, symbol lookup, and deterministic call output. |
| Are ABI and lifetimes clearly contracted? | Signatures, sizes, ownership, threading, and release order are mapped. |
| Do outputs and resources meet targets? | Acceptance criteria and test results exist on supported environments. |
| Can others operate it? | Startup, readiness, error monitoring, and shutdown docs exist. |
| Can we roll back? | Rollback bundle and data-compatibility assessment are ready. |

If an item fails to meet criteria, record specifics: the issue, affected combination, current evidence, owner, and remaining work. For instance, “verified on Linux x64; ARM64 binary not yet verified” defines scope clearly, unlike a vague “cross-platform supported”.

The purpose of deployment documentation is to make support scope, configuration, and operational procedures verifiable on every release.
