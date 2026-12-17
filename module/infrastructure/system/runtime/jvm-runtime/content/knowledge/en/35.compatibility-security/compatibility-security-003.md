# Distinguishing Standard, Preview, Experimental, and Internal APIs

Not everything that compiles or runs on a JDK carries the same level of support and compatibility commitment. An API standardized in Java SE has a different contract from an API provided only by a single JDK vendor; a preview feature is released for feedback and may change; an incubator module is a proving ground for APIs/modules; an experimental VM option may change by implementation; and an internal API carries no compatibility commitment for applications.

When a JVM application accidentally depends on an unstable feature, upgrading the JDK can break builds, alter behavior, or prevent the application from starting. This lesson explains how to identify each category, how to enable preview/incubator/diagnostic options, how to detect internal dependencies, and a process for evaluating features before adopting them in production.

## 1. Why Must Support Levels Be Distinguished?

The JDK contains multiple layers of components: the Java language, Java SE APIs, the JVM implementation, tools, vendor extensions, and modules for development and runtime. They are not governed by a single lifecycle policy.

For example:

- `java.util.concurrent.ExecutorService` is a standardized Java SE API.
- A language feature released in preview status must be explicitly enabled at compile time and runtime; its syntax or semantics may change before becoming final.
- `jdk.incubator.vector` is an incubator module; its API may change or be removed across JDK releases.
- A HotSpot `-XX` experimental flag is an implementation option; it is not a standard Java API.
- `jdk.internal.misc.Unsafe` or a `sun.*` package is not an API applications should rely upon as a stable contract.

Without distinguishing these, a team may:

- Use a preview feature in production while forgetting `--enable-preview` at runtime.
- Use an incubator module without declaring the module or checking version compatibility.
- Rely on an experimental flag that only exists in one specific build.
- Call an internal API and hit `IllegalAccessError`, `InaccessibleObjectException`, or failures when upgrading the JDK.
- Mistake "public" or "present in Javadoc" for "part of Java SE and identically supported by every JDK".

## 2. Map of Support Levels

| Category | Meaning | Compatibility Commitment | How to Identify |
|---|---|---|---|
| Standard Java SE API / final language feature | Component defined in the corresponding Java SE specification or JLS/JVMS. | Backed by standard contracts and platform compatibility policies; can still be deprecated or evolved through the standard process. | Java SE API Specification, JLS, JVMS, and release docs. |
| JDK-specific supported API | API published and supported by a JDK/vendor, though not necessarily part of Java SE. | Subject to JDK/vendor docs and policy; not guaranteed portable to other vendors by default. | JDK API docs, module docs, and vendor support policy. |
| Preview feature | Language/VM/API feature released in preview status to gather feedback before finalization. | May change or be withdrawn; usually must be explicitly enabled and used only with the matching JDK release. | JEP in Preview status, compiler/runtime requiring `--enable-preview`. |
| Incubator module | Experimental module/API included in the JDK to gather feedback and evolve. | API/module may change or be removed; does not carry the same commitment as Java SE APIs. | Module name typically prefixed with `jdk.incubator`; incubator JEP and module docs. |
| Experimental VM option | Flag controlling an implementation/runtime feature, often not yet stabilized. | Depends on JVM implementation/build; may change or disappear without a Java SE compatibility contract. | `-XX` flag, `PrintFlagsFinal`, `UnlockExperimentalVMOptions`. |
| Diagnostic VM option | Flag for VM observation, analysis, or debugging. | Typically an implementation diagnostic tool; should not be treated as an application contract. | `UnlockDiagnosticVMOptions`, HotSpot diagnostics docs. |
| Internal API | Package/class/member not intended as a supported public API for applications. | No application compatibility commitment; may be encapsulated, changed, or removed. | `sun.*`, `jdk.internal.*`, and internal/vendor-specific packages. |
| Deprecated API | API that still exists but is marked as no longer recommended. | May still work currently; risk level depends on `forRemoval`, release notes, and policy. | `@Deprecated`, Javadoc `since`/`forRemoval`, `jdeprscan`. |

These categories are not mutually exclusive in every respect. An API can be JDK-specific and also deprecated; a preview feature can be a language feature or an API; a VM option can be both diagnostic and experimental depending on the implementation. Read the specific documentation rather than inferring from names alone.

## 3. Official APIs: Java SE and JDK-Specific

### 3.1 Java SE APIs

Java SE APIs are the APIs defined by Java Platform, Standard Edition. Related contracts reside in the Java SE API Specification, Java Language Specification (JLS), and Java Virtual Machine Specification (JVMS). Example:

```java
import java.time.Instant;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public final class StandardApiExample {
    public static CompletableFuture<List<String>> load() {
        return CompletableFuture.completedFuture(
                List.of(Instant.now().toString()));
    }
}
```

These APIs belong to Java SE and carry standardized contracts. That supports portability across Java SE-compliant implementations, though it does not mean every API stays immutable forever. APIs can be extended, deprecated, or evolved through the platform's compatibility process.

### 3.2 JDK-Specific Supported APIs

A JDK can provide documented APIs that sit outside the Java SE specification. Some serve administration, monitoring, or JDK-specific integration. They can be very useful, provided the application accepts that portability depends on the vendor/distribution and release.

For example, some APIs in `com.sun.management` are published in JDK documentation to expose management and monitoring information. Do not assume the entire `com.sun.*` namespace is internal, nor assume every `com.sun.*` class is a standard API. Check the Javadoc and module exports of the exact JDK.

### 3.3 "Public" Does Not Mean "Java SE Standard"

A class having the `public` modifier only describes Java language access control. It does not prove that the class belongs to the Java SE API or is committed to be supported across multiple vendors.

Similarly:

- A package inside an exported module does not necessarily belong to Java SE.
- Having Javadoc does not imply a Java SE specification contract.
- Being able to import/compile does not prove the API will exist in the next JDK.
- An API working on one vendor does not prove another vendor has the same implementation.

When evaluating a dependency, determine whether the API is a Java SE API, a JDK-specific supported API, or an internal API.

### 3.4 Verifying Whether an API Belongs to Java SE

Practical steps:

1. Check the Java SE API Specification for the target release.
2. Inspect the package/class in module documentation and the module graph.
3. Read Javadoc: API status, deprecation, incubator/preview notes, and vendor-specific caveats.
4. Check the JEP if the API was introduced via a feature process.
5. Build with `javac --release N` to constrain the compile-time API surface to the target Java SE release.

`--release` is a useful compile-time guardrail for Java SE API compatibility. It does not automatically detect all reflection, JNI, service loading, or runtime flags outside Java SE.

## 4. Preview Features

### 4.1 What Is a Preview Feature?

A preview feature is a language feature, JVM feature, or API released in a JDK release so the community can experiment and provide feedback before the feature is finalized. Preview lets users evaluate real-world design while signaling that the contract is not yet final.

A preview feature can:

- Change syntax or semantics in the next release.
- Change API shape, method signatures, or behavior.
- Be re-previewed with significant revisions.
- Become a final (standard) feature.
- Be discontinued and withdrawn from the JDK.

Exact status must be checked in the JEP and release notes. Do not assume a feature is still in preview solely because it was in preview in an earlier release.

### 4.2 Enabling Preview at Compile Time and Runtime

Illustrative example with a JDK release `N` that supports a preview feature:

```bash
javac --release N --enable-preview -d out src/com/example/App.java
java --enable-preview -cp out com.example.App
```

Or compiling for the current JDK:

```bash
javac --enable-preview -d out src/com/example/App.java
java --enable-preview -cp out com.example.App
```

`N` is the specific feature release of the compiler/runtime in use, not a literal string to leave in the command. Preview features are tied to their corresponding release; the compiler only permits preview features of the current release when used with the matching `--release`. Do not compile with preview on JDK N and assume running on JDK N+1 will be compatible.

### 4.3 Compile Time and Runtime Must Match Releases

A class file using a preview feature carries version/metadata markers so the JVM recognizes preview usage. The runtime must have preview enabled and match the release. If you forget `--enable-preview` at runtime, the JVM may reject the class file with a message requiring preview to be enabled.

Example pipeline:

```text
JDK N javac --enable-preview
          |
          v
       class files
          |
          v
JDK N java --enable-preview  -> supported preview execution

JDK N+1 java                 -> must not be assumed compatible
```

This is why preview features impose an operational constraint: compile jobs, tests, local development, container entrypoints, production launchers, and diagnostic environments must all keep releases and flags aligned.

### 4.4 Example of a Preview Lifecycle

Pattern matching for `switch` is a historical example of a feature previewed across earlier JDKs before becoming final in JDK 21. Its syntax and semantics were refined across preview rounds based on feedback.

Example syntax in the finalized version:

```java
static String describe(Object value) {
    return switch (value) {
        case Integer i -> "integer: " + i;
        case String s  -> "string: " + s;
        case null      -> "null";
        default        -> "other";
    };
}
```

The snippet above uses finalized syntax in JDKs that support pattern matching for `switch` as a standard feature; `--enable-preview` is not required just because the feature used to be in preview. When reading an older blog example, determine which release the example targeted and the feature's status in the release you are using.

### 4.5 Preview APIs

Some APIs can also be marked as preview. Read Javadoc and JEPs to know exactly which APIs are constrained. Do not guess from an unfamiliar package name or an internal annotation. Compiler/runtime tools and release documentation are the authoritative sources.

### 4.6 When to Use Preview Features?

Preview features are appropriate when:

- The team wants to experiment and contribute design feedback.
- A test suite provides sufficient coverage to catch behavioral changes.
- Compiler and runtime can be upgraded together.
- The team can replace the feature if the preview changes or is withdrawn.
- The experimental workload does not introduce uncontrolled production risk.

Do not include preview features in a public library committed to supporting multiple JDK releases without a clear versioning strategy. Consumers may not enable preview or may run a different JDK.

## 5. Incubator Modules

### 5.1 Incubator vs. Preview

Incubator modules are used to experiment with and refine non-final APIs/modules. They are commonly placed in the `jdk.incubator.*` namespace, though you should verify via module documentation and JEPs.

High-level differences:

| Aspect | Preview feature | Incubator module |
|---|---|---|
| Focus | Language/VM/API feature in preview status. | Incubating API/module. |
| Activation | Typically `--enable-preview` for the matching release. | Typically requires resolving the module via `--add-modules` or the module graph. |
| Release coupling | Preview is tied to a specific release. | API/module may change across releases; check module docs/JEP. |
| Namespace | Does not necessarily have a dedicated prefix. | Usually prefixed with `jdk.incubator`. |
| Commitment | Non-final, may change or be withdrawn. | Non-final, may change or be removed. |

The two mechanisms should not be conflated. An incubator module is not automatically enabled merely by passing `--enable-preview`.

### 5.2 Vector API Example

The Vector API is an example of an API developed as an incubator module in the JDK. Exact module names and status must be checked in the target release; the illustrative example below uses `jdk.incubator.vector` in releases providing that module.

Compiling and running on the classpath:

```bash
javac --add-modules jdk.incubator.vector -d out src/com/example/VectorDemo.java
java --add-modules jdk.incubator.vector -cp out com.example.VectorDemo
```

If using `module-info.java`, the application module can declare the dependency:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Then compile/run with an appropriate module path. Depending on the JDK release, the compiler/runtime may emit a warning that the module is incubating. That warning is a signal to record in builds and production readiness reviews.

### 5.3 Checking Whether a Module Exists

```bash
java --list-modules | grep incubator
java --describe-module jdk.incubator.vector
```

On Windows PowerShell:

```powershell
java --list-modules | Select-String incubator
java --describe-module jdk.incubator.vector
```

If the module is absent from the runtime image, check the JDK distribution and any custom runtime creation using `jlink`. A module may be omitted from an image if the build pipeline excluded it.

### 5.4 Managing Incubator Dependencies

If an application uses an incubator module:

- Pin the JDK release/build and verify module status on every upgrade.
- Explicitly document compile/runtime module flags or module descriptors.
- Place the dependency behind an abstraction layer to limit blast radius.
- Maintain an adapter or fallback implementation if the API changes.
- Run compatibility tests against candidate JDKs prior to rollout.
- Track the JEP for promotion, modification, or removal plans.

Do not expose incubator types directly in a library's public API if consumers cannot control the JDK release.

## 6. Experimental and Diagnostic VM Options

### 6.1 VM Options Are Not Java APIs

HotSpot provides many `-XX:` options to configure GC, JIT, memory, diagnostics, and implementation details. Some are broadly supported product options; others are diagnostic or experimental. These options control the VM implementation and are not part of the Java SE API contract.

Do not treat a `-XX` flag seen in a blog, benchmark script, or `PrintFlagsFinal` as a stable API. Verify against the exact JDK/vendor and record the option's classification and support status.

### 6.2 Experimental Options

HotSpot may require unlocking experimental options via:

```bash
-XX:+UnlockExperimentalVMOptions
```

Only then can certain experimental flags supported by that build be used. Illustrative command structure:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+SomeExperimentalOption -jar app.jar
```

`SomeExperimentalOption` is solely a placeholder, not a real flag. The name, type, default value, and availability of an experimental flag depend on the JDK build. Never copy such commands into production without verification.

### 6.3 Diagnostic Options

Certain HotSpot diagnostic options require:

```bash
-XX:+UnlockDiagnosticVMOptions
```

Diagnostic options generally aid implementation observation and inspection. They can add overhead, produce large outputs, or alter measurable behavior. Do not enable a set of diagnostic flags only on the candidate while omitting them on the baseline.

### 6.4 Checking Whether a Flag Exists and Its Effective Value

```bash
java -XX:+PrintFlagsFinal -version
```

For a running process:

```bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
```

Filter the output by flag name in the shell. Read the type, value, and origin if provided. A flag may not appear because the build does not support it, the option was removed, or the command requires unlocking. Check `java -XX:+PrintFlagsFinal -version` on the exact executable rather than relying on output from another machine.

### 6.5 Experimental Flags Can Change Rapidly

An experimental flag can:

- Change name or value type.
- Change default value.
- Graduate to a product option.
- Be replaced by another option.
- Be removed without Java SE API-style compatibility promises.
- Exist only in a specific vendor build or platform.

If one must be used, record the JDK vendor/build, flag, effective value, rationale, owner, and removal plan. Do not leave experimental flags as unowned configuration.

### 6.6 Do Not Mistake Diagnostic Flags for Supported Production Interfaces

`jcmd`, JFR, and diagnostic flags are valuable for operations, yet command/event availability can still vary by JDK/vendor. If automation depends on a specific diagnostic command, test it across all target runtimes and include a fallback. Do not use internal VM flags as business control APIs.

## 7. JDK Internal APIs

### 7.1 What Is an Internal API?

Internal APIs are packages, classes, or members used for the JDK's own implementation or internal components, not published as stable application APIs. Namespaces that warrant caution include:

- `sun.*`
- `jdk.internal.*`
- Other internal packages not documented as supported APIs.
- Certain vendor-specific or implementation-specific packages.

Do not judge solely by prefix. The `com.sun.*` namespace contains some documented APIs; conversely, an API can be unstable even if its package name looks public. Check module exports, Javadoc, the Java SE specification, and vendor support policies.

### 7.2 Why Are Internal APIs Tempting?

Internal APIs sometimes offer:

- Low-level capabilities that lacked a public equivalent in older versions.
- Performance or direct access to runtime internals.
- Hooks for frameworks and agents.
- Workarounds for bugs or behaviors not yet supported by public APIs.

Short-term convenience can carry heavy upgrade costs: implementations can change, access can be blocked, or behavior can diverge across vendors.

### 7.3 Strong Encapsulation Since JPMS

Since Java 9, the module system has enforced module boundaries and package exports/opens. JEP 403 completed strong encapsulation of JDK internals in JDK 17. Code that previously used reflection against JDK internals may encounter:

- `IllegalAccessError` when accessing an unexported type or member.
- `InaccessibleObjectException` when deep reflection hits an unopened package.
- Module access warnings or errors depending on the release and access path.

The fact that code ran on an older JDK does not prove it used supported APIs. Encapsulation surfaces dependencies that were already fragile.

### 7.4 `--add-exports` and `--add-opens`

These two options are often used as temporary workarounds, but they have different semantics.

**`--add-exports`** exposes a source module's package to a target module so it can access public types/members in that package under module access rules:

```bash
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED -jar app.jar
```

**`--add-opens`** opens a package for deep reflection at runtime, permitting reflective access to non-public members under relevant conditions:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
```

`ALL-UNNAMED` applies to code in unnamed modules (such as the classpath). In modular applications, specify the exact target module instead of opening to all unnamed code.

These options do not turn an internal API into a supported API. They merely relax a module boundary for a specific launch; the dependency can still break when the implementation changes.

### 7.5 `--illegal-access` Is Not a Modern Solution

The `--illegal-access` option was used during the transition period to govern certain legacy reflective accesses. Since JDK 17, strong encapsulation is enforced and this option no longer restores broad access as before. Do not rely on `--illegal-access=permit` to open all internal packages on modern JDKs.

If an application requires `--add-opens`, document the dependency, target module/package, scope, owner, and tracking issue for replacement. The goal is to remove the workaround once the library is updated.

### 7.6 Internal APIs and Native/Unsafe Access

Low-level APIs such as `sun.misc.Unsafe`, `jdk.internal.misc.Unsafe`, or internal native hooks should not be treated as stable contracts. Some use cases have public replacements in newer JDKs, such as `VarHandle`, the Foreign Function & Memory API, or standard concurrency/memory APIs. Select replacements based on the exact use case and target release.

Do not swap one internal API for another merely because the name looks similar. Compare semantics, memory ordering, lifetime, alignment, safety, and compatibility.

## 8. Deprecated APIs Are Not Preview or Internal APIs

`@Deprecated` marks an API as no longer recommended. It may still be a public Java SE API or a JDK-specific API. Deprecation does not automatically mean the API has been removed.

Example:

```java
@Deprecated(since = "21", forRemoval = true)
public void oldOperation() {
    // legacy behavior
}
```

Details to read:

- `since`: the release in which deprecation began.
- `forRemoval`: whether removal is planned under the current declaration.
- Javadoc replacement: which API is recommended instead.
- Release notes / JEP: history and related changes.

Deprecated APIs may continue functioning in the current release while accumulating migration debt. Plan replacements, test equivalent behavior, and track compile/test warnings.

## 9. Tools for Identifying Unstable Dependencies

### 9.1 `jdeps --jdk-internals`

`jdeps` analyzes dependencies at the class, package, and module levels. To find references to JDK internal APIs:

```bash
jdeps --jdk-internals app.jar
```

The output can identify the dependent class, the internal API, and the owning module. `jdeps` primarily performs static dependency analysis; it may miss class names constructed from strings, dynamic reflection, JNI lookups, or runtime-generated bytecode.

### 9.2 `jdeprscan`

To find usages of deprecated APIs:

```bash
jdeprscan app.jar
```

You can specify a target release using the tool's supported option:

```bash
jdeprscan --release 21 app.jar
```

Check `jdeprscan --help` for the JDK in use, as supported releases and options depend on the tool version. Findings should be triaged: a deprecated API may remain supported in the current runtime but requires a migration plan.

### 9.3 `javap` and `jar`

`javap` inspects class files, bytecode, descriptors, and access flags:

```bash
javap -classpath app.jar -p -c com.example.SomeClass
javap -classpath app.jar -v com.example.SomeClass
```

`jar` can display module descriptors:

```bash
jar --describe-module --file app.jar
```

These tools help inspect actual artifacts, though they do not independently determine the complete contract/support status of every dependency.

### 9.4 Checking Compile-Time APIs with `--release`

When building code targeting a specific Java SE release:

```bash
javac --release 17 -d out src/com/example/App.java
```

`--release 17` restricts the language, API, and platform target to match Java SE 17 and emits class files compatible with that target release per compiler support. It helps catch accidental usage of Java SE APIs newer than the target release.

It does not guarantee:

- Third-party dependencies avoid internal APIs.
- Reflection or JNI only accesses APIs present in the target.
- Runtime flags are compatible.
- Vendor-specific APIs exist across all vendors.
- Identical behavior across all JDK implementations.

### 9.5 Scanning Dependency Graphs and Source

Combine:

- `jdeps` on application JARs and dependency JARs.
- `jdeprscan` on artifacts.
- Static analysis/grep for `sun.`, `jdk.internal.`, `setAccessible`, `MethodHandles`, `Unsafe`, `Class.forName`, and native loading.
- Dependency inventory/SBOM to pinpoint responsible libraries.
- Runtime tests to catch reflective/dynamic access invisible to static scans.

Do not treat grep alone as sufficient proof. A package name in a comment or string literal is not necessarily a dependency; conversely, a dynamically built class name absent from source text can still be a real runtime dependency.

## 10. Compatibility Impacts

### 10.1 Source Compatibility

Source compatibility asks whether source code compiles with a new compiler/release. Preview syntax, removed APIs, or language changes can break source compilation.

### 10.2 Binary Compatibility

Binary compatibility asks whether compiled class files link and run on a new runtime/library. Changes to method descriptors, class hierarchies, or access rules can cause `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError`, `IllegalAccessError`, or `UnsupportedClassVersionError`.

### 10.3 Behavioral Compatibility

A program can compile and link cleanly yet behave differently due to changes in semantics, defaults, timing, ordering, exceptions, charsets, locales, security policies, or concurrency behavior.

### 10.4 Module/Reflection Compatibility

JPMS encapsulation can cause reflection into internal packages to fail even when source code is unchanged. `--add-opens` may temporarily restore access, but does not solve long-term compatibility.

### 10.5 Operational Compatibility

Preview runtime flags, incubator modules, experimental GC options, or diagnostic commands can couple startup scripts, container images, and production launchers to a specific release. Test the entire deployment path, not just unit tests.

### 10.6 Native Compatibility

JNI/native libraries depend on ABI, OS, architecture, and JDK implementation. Changing the JDK/vendor can alter native loading, symbol resolution, or runtime assumptions. Test on the exact target OS and architecture.

## 11. Process for Evaluating a Non-Final Feature

1. **Identify the feature category:** preview, incubator, experimental flag, diagnostic option, or internal API.
2. **Read the JEP/documentation for the exact release:** verify status, goals, limitations, and migration notes.
3. **Define the trial scope:** which modules/services use it and whether any public APIs are affected.
4. **Pin the JDK:** vendor, version, build, and architecture.
5. **Enable the proper mechanism:** `--enable-preview`, `--add-modules`, unlock option, or scoped temporary module access as required.
6. **Build an adapter boundary:** prevent unstable types from leaking across public interfaces.
7. **Write tests:** compile, unit, integration, compatibility, serialization, and performance tests.
8. **Run on the target release:** check compiler/runtime flags, container images, and launch scripts.
9. **Document risks and owner:** who is responsible for upgrades, replacement, or rollback.
10. **Review periodically:** check JEP status and release notes on every JDK upgrade.
11. **Retire before support ends:** migrate to the final API or an alternative implementation.

## 12. Strategies for Isolating Unstable Dependencies

### 12.1 Adapter/Facade

If a component requires an incubator API or JDK-specific API, wrap it behind an internal interface:

```java
public interface VectorMath {
    float dotProduct(float[] left, float[] right);
}
```

One implementation can use the incubator Vector API; another can use scalar Java SE code. The rest of the application depends only on the stable interface.

### 12.2 Multi-Release JARs or Module-Specific Implementations

For libraries supporting multiple JDKs, multi-release JARs or separate build artifacts can select implementations based on the runtime release. Test class loading and packaging thoroughly so consumers do not accidentally load incompatible class files.

### 12.3 Feature Flags and Fallbacks

Experimental features can be enabled for canary or non-critical workloads. Fallbacks must be genuinely independent; if both paths depend on the same internal API, a feature flag does not create a compatibility boundary.

### 12.4 Do Not Expose Preview Types in Public Contracts

If a public method accepts or returns a type from a preview/incubator API, every consumer is pulled into that release/flag constraint. Prefer Java SE types or library domain types at boundaries, converting inside the adapter.

## 13. Practical Example: Evaluating a Dependency Before a JDK Upgrade

Suppose a serialization library works on an older JDK but emits module access warnings or errors on a newer JDK.

### Step 1: Identify the Error

Possible messages:

```text
IllegalAccessError
InaccessibleObjectException
WARNING: ... uses internal proprietary API
```

Each has a different cause. `IllegalAccessError` typically points to access/linkage; `InaccessibleObjectException` typically occurs when deep reflection is blocked by module encapsulation; internal API warnings indicate an unstable dependency.

### Step 2: Locate the Dependency

```bash
jdeps --jdk-internals application.jar
jdeps --jdk-internals library.jar
jdeprscan application.jar
```

If the dependency is loaded dynamically, run integration tests with appropriate logging/tracing and inspect runtime stack traces.

### Step 3: Find a Replacement

- Check whether a newer library release removes internal API usage.
- Look for an equivalent Java SE API.
- Check release notes and migration guides.
- If no replacement exists, evaluate whether to accept the dependency/vendor lock or replace the library.

### Step 4: Controlled Temporary Workaround

If `--add-opens` is unavoidable:

- Open only the necessary package.
- Open only to the specific target module if possible.
- Record the tracking issue, owner, and removal deadline.
- Perform a security review since opening packages weakens encapsulation.
- Avoid using `ALL-UNNAMED` more broadly than necessary when avoidable.

### Step 5: Test and Roll Out

Run tests on the exact target JDK, staging, canary, and production-like workloads. Check startup, serialization compatibility, performance, logs, and warnings. Remove the workaround once the updated library no longer needs it.

## 14. Practical Example: Preview Features in a Build Pipeline

A team tests a preview feature on JDK release `N`.

```bash
# Compile with the exact JDK N
javac --release N --enable-preview -d out src/com/example/PreviewDemo.java

# Test/run with the exact JDK N and preview enabled
java --enable-preview -cp out com.example.PreviewDemo
```

The pipeline must verify:

- Maven/Gradle compiler options enable preview for the matching release.
- Test JVMs also enable preview.
- Local IDEs/compilers use the same feature release.
- Container runtimes use the matching JDK release.
- Production launchers do not accidentally omit the flag.
- Dependencies/public APIs do not unexpectedly force preview onto consumers.

When upgrading from JDK N to N+1, do not just swap the base image. Read the feature's JEP: did syntax/API change, has it finalized or been withdrawn, and must source code be updated and `--enable-preview` removed?

## 15. Practical Example: Experimental HotSpot Flag

Suppose a GC experiment needs an experimental option on a specific HotSpot build.

Safe procedure:

1. Run `java -XX:+PrintFlagsFinal -version` to confirm the option exists and inspect its value.
2. Read the documentation/release notes for that exact build.
3. Determine whether `-XX:+UnlockExperimentalVMOptions` is required.
4. Capture `VM.command_line` and `VM.flags` from a live process.
5. Run a baseline without the flag and a candidate with the flag under identical conditions.
6. Collect GC logs, JFR, throughput, latency, CPU, and memory.
7. Re-test on the next JDK patch/build to assess option durability.
8. If the flag disappears or semantics change, halt rollout and switch to a supported configuration.

Do not attach an experimental flag to every service based on a single favorable benchmark. Require an owner, scope, compatibility plan, and rollback.

## 16. Production Dependency Policy

A practical policy can classify dependencies as follows:

| Classification | Suggested Production Policy | Checks on JDK Upgrade |
|---|---|---|
| Standard Java SE API | Accepted per JDK support lifecycle. | Compile/test with `--release`, compatibility suite, and release notes. |
| JDK-specific supported API | Conditionally accepted when vendor/runtime is pinned. | Check vendor docs, modules, and fallbacks. |
| Preview feature | Use only with explicit exception/owner and pinned release. | Revalidate JEP status; compile/run with matching release. |
| Incubator module | Limit scope with adapters and a migration plan. | Verify module presence, API changes, and warnings. |
| Experimental VM flag | Use only for workloads with an owner, evidence, and rollback. | Verify flag/default/semantics on new builds. |
| Diagnostic option | Use per operational need; measure overhead. | Verify command/event support and automation fallbacks. |
| Internal API | Avoid in application/library contracts; exceptions require review. | Scan with `jdeps`, migrate, and test module access. |
| Deprecated API | Maintain migration backlog; prioritize `forRemoval=true`. | `jdeprscan`, compiler warnings, and replacement tests. |

Policy must balance portability with engineering needs. A system tied to a single vendor may accept JDK-specific APIs after reviewing the support contract; a widely distributed library should favor Java SE APIs and avoid pulling consumers into preview or internal dependencies.

## 17. Checklist for Reviewing a Dependency or Feature

### Identification

- [ ] Is this a Java SE API, JDK-specific API, preview, incubator, experimental, diagnostic, internal, or deprecated item?
- [ ] Is there an official JEP or documentation describing its status?
- [ ] Which release/build does it belong to, and which flags/modules are required?
- [ ] Is the API exported/documented and supported by the target vendor?

### Compatibility

- [ ] Has source compatibility been checked?
- [ ] Have binary/class-file versions and linkage been checked?
- [ ] Have behavioral/serialization/reflection compatibility been checked?
- [ ] Are runtime flags, module options, and container launchers aligned?
- [ ] Are there native/JNI or architecture-specific dependencies?

### Operations and Maintenance

- [ ] Is there an adapter/facade limiting dependency scope?
- [ ] Is there a fallback or replacement plan if the feature changes or is withdrawn?
- [ ] Are an owner, tracking issue, and review deadline recorded?
- [ ] Are tests run on the candidate JDK/vendor/build?
- [ ] Can temporary workarounds/flags be removed when the library updates?

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A `public` class means a Java SE API. | `public` is an access modifier; check the specification and support status. |
| Having Javadoc means the API is stable across all vendors. | JDK-specific APIs can be documented without belonging to Java SE. |
| Preview only needs to be enabled at compile time. | Both compile time and runtime must enable preview matching the release. |
| Preview class files from JDK N run on JDK N+1. | Do not assume this; preview is tied to a specific release. |
| Incubator modules and preview features are the same thing. | They have distinct mechanisms and activation flags. |
| `--enable-preview` enables all incubator modules. | Incubator modules typically must be resolved via module options/descriptors. |
| Experimental flags are part of the Java API. | They are VM implementation options, not Java SE contracts. |
| Diagnostic options are always safe for production benchmarks. | They can introduce overhead and build-dependent behavior. |
| `sun.*` and `com.sun.*` are always internal. | Inspect each package/API; some `com.sun.*` APIs are supported, others are not. |
| `--add-opens` turns an internal API into a supported API. | It only relaxes module access and creates no compatibility guarantee. |
| `--illegal-access=permit` re-opens everything on modern JDKs. | That legacy transition mechanism is no longer a solution on modern JDKs. |
| Deprecated means already removed. | Deprecated APIs may still exist; `forRemoval` and release notes indicate risk. |
| `jdeps` catches all dynamic reflection. | Static dependency analysis misses dynamic class names and runtime access. |
| `--release` guarantees all dependencies are portable. | It primarily constrains compile-time Java SE API targets, not all runtime/dynamic dependencies. |

## 19. Key Takeaways

- Java SE APIs are standardized in Java SE/JLS/JVMS; JDK-specific supported APIs may be documented yet are not necessarily portable across vendors.
- Being `public`, having Javadoc, or compiling successfully does not prove an API belongs to Java SE or carries a compatibility guarantee.
- Preview features are non-final, may change or be withdrawn, and require `--enable-preview` at both compile time and runtime on the matching release.
- Incubator modules are experimental APIs/modules; they typically require `--add-modules` or module dependencies and are distinct from preview features.
- Experimental/diagnostic VM options are implementation-specific; verify them on the exact JDK build and do not treat them as application contracts.
- Internal APIs such as many `sun.*`/`jdk.internal.*` packages carry no application compatibility guarantee; evaluate each package rather than relying solely on prefixes.
- JPMS strong encapsulation exposes internal dependencies; `--add-exports` and `--add-opens` are access workarounds, not conversions to supported APIs.
- `--illegal-access` is not a mechanism for broadly opening access on modern JDKs.
- Deprecated APIs may remain functional; inspect `since`, `forRemoval`, Javadoc, and migration notes.
- Use `jdeps --jdk-internals`, `jdeprscan`, `javap`, `jar --describe-module`, and `javac --release` to uncover part of the dependency surface; supplement with runtime tests for reflection, JNI, and dynamic loading.
- Isolate unstable features behind adapters, pin JDKs, document owners/rollbacks, and re-evaluate on every upgrade.

When evaluating a feature, first determine whether it belongs to the Java SE contract, a JDK-specific API, preview, incubator, an experimental option, or an internal API. Next, verify its release, activation mechanism, compatibility surface, and replacement options. Only adopt non-final dependencies in production when their scope is isolated, the runtime is pinned, an owner is assigned, and a migration path exists. For internal APIs, prefer public replacements rather than relying on module-opening flags as a long-term commitment.

## 20. References

- [Java SE Specifications](https://docs.oracle.com/javase/specs/) — Java Language Specification, JVM Specification, and Java SE API Specification.
- [JEP 12: Preview Features](https://openjdk.org/jeps/12) — preview feature model.
- [JEP 11: Incubator Modules](https://openjdk.org/jeps/11) — incubator module model.
- [JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — strong encapsulation in JDK 17.
- [JEP 261: Module System](https://openjdk.org/jeps/261) — JPMS, exports, opens, and module options.
- [jdeps tool documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html) — dependency and JDK internals analysis.
- [jdeprscan tool documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeprscan.html) — detecting deprecated APIs.
- [javac tool documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html) — `--release` and `--enable-preview`.
