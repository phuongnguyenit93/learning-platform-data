# Replacing Old Preview APIs with Chosen Current API Contracts

When upgrading Java, you cannot simply swap the JDK and expect code using preview or incubator APIs to continue compiling and running. Preview APIs can change signatures, semantics, or be withdrawn; incubator APIs are delivered in separate modules and can also change or be removed. The safe migration path is to determine each JEP's lifecycle, select the appropriate final API for the target JDK, adapt semantics, update modules/dependencies, and re-verify on the exact deployment runtime.

The scope of this lesson is the upgrade process for Java 23–era improvements that remain relevant on JDK 27. Some APIs became final in JDKs newer than Java 23; some remain preview/incubator on JDK 27; some were withdrawn. Status is determined from JDK 27 documentation, not inferred from a JEP title or from the fact that a JEP was integrated into a JDK build.

## 1. Distinguishing JEP Lifecycle and API Status

A JEP (JDK Enhancement Proposal) describes a proposed change to the JDK. JEPs help track design, goals, and history, but reading only the title or status of a JEP is insufficient to conclude an API is stable. You must check both the release notes and API specification of the target JDK.

| Status | Meaning During Migration | How to Decide |
| --- | --- | --- |
| **Final / permanent** | Incorporated into stable Java SE or JDK APIs; the API may continue to evolve but is no longer preview/incubator | Use the final release's contract; compile against the target baseline and drop preview flags if no other preview remains |
| **Preview** | Fully implemented in a release for feedback, but subject to change or withdrawal | Use only when accepting risk; requires `--enable-preview` when compiling and running that exact release |
| **Incubator** | Experimental API typically placed in a `jdk.incubator.*` module; subject to change or removal | Requires adding the module at compile/run time; keep behind an internal boundary and prepare an alternative |
| **Withdrawn** | Proposal withdrawn, not shipped as a feature of the planned release | Remove that preview usage and redesign with a stable API or suitable library |
| **Deprecated / for removal** | API still exists but is recommended against or scheduled for removal | Migrate to the replacement API specified in documentation; do not confuse this status with preview |

A JEP may be delivered into a JDK while the feature remains preview. For instance, Structured Concurrency in JDK 27 is Seventh Preview; JEP 533 being in JDK 27 does not make that API final. Similarly, the Vector API in JDK 27 remains Twelfth Incubator.

## 2. Confirming Exact Status on JDK 27

Before modifying code, build an inventory table for each API in use. The following examples mark key milestones for features introduced or developed around Java 23:

| Feature | Relevant History | Status on JDK 27 | Migration Direction |
| --- | --- | --- | --- |
| Class-File API | Preview JDK 22 (JEP 457), Second Preview JDK 23 (JEP 466), Final JDK 24 (JEP 484) | Final, package `java.lang.classfile`, `Since: 24` | Move to final API; drop `--enable-preview` if no other preview remains |
| Stream Gatherers | Preview JDK 22 (JEP 461), Second Preview JDK 23 (JEP 473), Final JDK 24 (JEP 485) | Final, `java.util.stream.Gatherer` and `Gatherers`, `Since: 24` | Move to final API; drop preview flag if no other preview remains |
| Scoped Values | Preview rounds before Java 25; Final Java 25 (JEP 506) | Final, `java.lang.ScopedValue`, `Since: 25` | Use final API; re-evaluate semantics before replacing `ThreadLocal` |
| Foreign Function & Memory API | Incubator/preview rounds before Java 22; Final Java 22 (JEP 454) | Final, `java.lang.foreign`, `Since: 22` | Use `Arena`, `MemorySegment`, `Linker`; still grant native access for restricted methods |
| Structured Concurrency | Multiple previews; JDK 27 is Seventh Preview (JEP 533) | Still a preview API | Keep `--enable-preview` on exact JDK 27 or use stable `ExecutorService`/`CompletableFuture` |
| Vector API | Incubator across releases; JDK 27 is Twelfth Incubator (JEP 537) | Still incubator module `jdk.incubator.vector` | Keep module flag and isolate dependency, or use scalar Java/other solution |
| Primitive Types in Patterns | JDK 27 is Fifth Preview (JEP 532) | Still a preview language feature | Use only with JDK 27 preview flags; for stable code, write explicit wrapper/unboxing checks |
| Lazy Constants | JDK 27 is Third Preview (JEP 531) | Still a preview API | Use `static final` or initialization-on-demand holder if semantics fit |
| String Templates | Preview JDK 21 (JEP 430), Second Preview JDK 22 (JEP 459); planned Third Preview JDK 23 but withdrawn | Not included in JDK 23; no final String Template API on JDK 27 | Use concatenation/formatting for text; use parameterized APIs such as `PreparedStatement` for SQL |

`Since:` tags in the JDK 27 API specification are helpful evidence for final APIs. For previews, consult the preview features page and release notes of the exact JDK; for incubators, check the module summary and `Incubating Feature` label. Never treat the status of an ad-hoc build or a different JDK as the GA release status.

## 3. Repeatable Migration Process

Follow this sequence for each API group. Do not change build flags before identifying which code actually depends on those flags.

### Step 1: Lock the Target JDK and Support Baseline

Record the JDK used to build, the JDK used to test, and the lowest runtime version the product must support. An API finalized in JDK 24 still cannot be used if the product must run on JDK 21. If multiple runtimes must be supported, choose APIs present in the lowest baseline or split implementations by runtime.

Check the active toolchain:

```bash
java -version
javac -version
mvn -version
```

With Gradle, check both the Gradle JVM and Java toolchain. The build tool, compiler, test worker, and application process may be using different JDKs.

### Step 2: Find Every Preview/Incubator Dependency

Search source code, module descriptors, build configurations, run scripts, container images, and deployment pipelines. Example search commands in a repository:

```bash
rg -n --glob "*.java" "StructuredTaskScope|ScopedValue|Gatherer|ClassFile|java\.lang\.foreign|jdk\.incubator\.vector|StringTemplate|LazyConstant" .
rg -n "enable-preview|add-modules|enable-native-access|jdk\.incubator|preview" -g "pom.xml" -g "build.gradle" -g "build.gradle.kts" -g "module-info.java" -g "Dockerfile" -g "*.sh" -g "*.ps1" .
```

Check dependencies and module descriptors as well. A library may use preview/incubator APIs even if application source does not import them directly. Use Maven/Gradle dependency trees and `jdeps` to inspect JAR dependencies:

```bash
jdeps --jdk-internals --multi-release 27 application.jar
jdeps --print-module-deps --multi-release 27 application.jar
```

`jdeps` is static analysis; it does not fully detect reflective calls, configuration, or dynamically constructed class names. Combine its output with source search, dependency trees, and runtime testing.

### Step 3: Confirm Lifecycle Using Official Documentation

For each API found:

1. Locate the original JEP and subsequent preview/incubator JEPs.
2. Open the JDK 27 Release Notes and Language/Library Updates sections to see whether the feature is present in the release.
3. Open the JDK 27 API specification; inspect the package, module, `PREVIEW`/`Incubating Feature` label, and `Since:` tag.
4. For withdrawn features, check the release notes where the feature was withdrawn; do not keep using old preview class files merely because a previous JDK compiled them.
5. Record the status in the **target JDK**, not only the status in the JDK where the code was originally written.

### Step 4: Choose One of Three Paths

- **Use the final API:** update imports, signatures, types, and error handling per the final API; then drop preview flags if no other preview remains.
- **Keep a preview/incubator API:** retain only with clear justification and acceptance of per-release upgrades. Isolate the API inside an internal module/package; do not let preview/incubator types leak into public APIs or long-lived serialized contracts.
- **Replace with another stable API:** reimplement the behavior using a finalized Java SE API or a library with a suitable compatibility policy. Do not assume a one-to-one replacement exists for every feature.

### Step 5: Migrate Semantics, Not Just Class Names

Read the new API contract carefully. Verify return types, exceptions, cancellation, ownership/lifetime, thread safety, processing order, parallelism, and new limits. Add tests for existing behavior before modifying code; after migration, use the same tests to confirm the new behavior meets requirements.

### Step 6: Update Module Flags and Dependencies

Distinguish three commonly confused flags:

| Flag | Purpose | When to Remove |
| --- | --- | --- |
| `--enable-preview` | Preview features of the exact release | Remove only when all sources and dependencies no longer use preview APIs/language features |
| `--add-modules jdk.incubator.*` | Incubator modules not resolved by default | Remove when no references to that module remain; if keeping incubator APIs, keep the flag at both compile and runtime |
| `--enable-native-access=...` | Permits modules to call restricted native methods, e.g., some FFM operations | Remove only when the module no longer performs restricted native access |

Stable APIs in `java.base`, such as `java.lang.classfile`, `java.lang.foreign`, `java.lang.ScopedValue`, and `java.util.stream.Gatherer`, do not need `--add-modules` or `requires java.base`; every named module reads `java.base` by default. However, FFM may still require `--enable-native-access` because native access is a separate requirement.

### Step 7: Build, Test, and Verify on the Target Runtime

Compile with `--release` matching the baseline so the compiler does not accidentally permit APIs newer than the runtime. Run tests on the exact target JDK, then inspect JARs, the module graph, warning logs, and preview class files. With previews, compiler and runtime must use the same release; never enable the flag on only one side.

## 4. Migrating APIs That Became Final

### 4.1 Class-File API: JDK 23 Preview to JDK 24+ Final

The Class-File API was previewed in JDK 22 and JDK 23; JEP 484 finalized the API in JDK 24. On JDK 27, package `java.lang.classfile` belongs to `java.base` and has `Since: 24`.

If a project is using the JDK 23 preview Class-File API:

- Update code to the JDK 24+ final signatures; do not retain sources or class files compiled against the old preview.
- Remove `--enable-preview` if no other preview features remain.
- Remove ASM/Byte Buddy or other bytecode dependencies only when the project has migrated all corresponding use cases and no other module needs them.
- Do not add `requires java.lang.classfile`; the package is in module `java.base`.

Example reading a class file with the final API:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class InspectClass {
    public static void main(String[] args) throws IOException {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        System.out.println(model.thisClass().asInternalName());
        model.methods().forEach(method ->
                System.out.println(method.methodName().stringValue()));
    }
}
```

The final API has its own technical caveats: models are inflated lazily, so malformed class-file errors may appear only when calling accessors; models may not be thread-safe due to lazy parsing. Migration does not remove the need to validate input files.

### 4.2 Stream Gatherers: JDK 23 Preview to JDK 24+ Final

Stream Gatherers was previewed in JDK 22 and second-previewed in JDK 23; JEP 485 finalized the API in JDK 24. On JDK 27, `Gatherer` and `Gatherers` are final APIs in `java.util.stream`.

Example using `windowFixed`:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<List<Integer>> batches = List.of(1, 2, 3, 4, 5, 6, 7)
        .stream()
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[1, 2, 3], [4, 5, 6], [7]]
```

When migrating from preview, review signature and generic type changes on custom gatherers. For parallel gatherers, verify that the `combiner` truly merges partition states; otherwise, use only a sequential gatherer. Do not convert a pipeline that depends on order or side effects to parallel merely because `Gatherer` supports a combiner.

The final API resides in `java.base`; no preview flag or module flag is needed.

### 4.3 Scoped Values: Preview to Java 25+ Final

Scoped Values went through multiple preview rounds before JEP 506 finalized the API in Java 25. On JDK 27, `java.lang.ScopedValue` is a final API with `Since: 25`.

Example passing request context down the call stack:

```java
import java.lang.ScopedValue;

final class RequestContext {
    static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

    static void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(() -> service());
    }

    static void service() {
        System.out.println("request=" + REQUEST_ID.get());
    }
}
```

When migrating from preview, use the final API and remove `--enable-preview` if no other preview remains. Do not mechanically replace every `ThreadLocal` with `ScopedValue`:

- `ScopedValue` fits one-way, immutable data transmission within a dynamic scope.
- `ThreadLocal` still has legitimate uses when mutable per-thread state is required or existing APIs demand it.
- A `ScopedValue` binding ends when the execution scope finishes, even if an exception occurs; there is no `remove()` operation as in `ThreadLocal`.
- When sharing values with child threads, values should be immutable or have all access synchronized.

`ScopedValue` becoming final does not make Structured Concurrency final as well. On JDK 27, Scoped Values is final while `StructuredTaskScope` remains preview; the two APIs have separate lifecycles.

### 4.4 Foreign Function & Memory API: Final Since Java 22, but Native Access Still Requires Permission

JEP 454 finalized the Foreign Function & Memory API in Java 22. On JDK 27, package `java.lang.foreign` belongs to `java.base`; primary APIs include `Arena`, `MemorySegment`, `MemoryLayout`, `FunctionDescriptor`, `Linker`, and `SymbolLookup`.

Example allocating native memory with an explicit lifetime:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeMemoryExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(10 * ValueLayout.JAVA_INT.byteSize());

            for (int i = 0; i < 10; i++) {
                segment.setAtIndex(ValueLayout.JAVA_INT, i, i);
            }

            System.out.println(segment.getAtIndex(ValueLayout.JAVA_INT, 9));
        } // Arena closes and native memory is freed.
    }
}
```

When calling native functions or loading native libraries, restricted methods may require native access. Example calling `strlen` on Linux/x64:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

public class NativeCallExample {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();
        SymbolLookup libc = linker.defaultLookup();
        MethodHandle strlen = linker.downcallHandle(
                libc.findOrThrow("strlen"),
                FunctionDescriptor.of(
                        ValueLayout.JAVA_LONG,
                        ValueLayout.ADDRESS));

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment text = arena.allocateFrom("Hello");
            long length = (long) strlen.invokeExact(text);
            System.out.println(length);
        }
    }
}
```

The example uses `JAVA_LONG` for `size_t` on Linux/x64; when writing cross-platform code, obtain canonical ABI layouts from `linker.canonicalLayouts()` instead of assuming C types have identical sizes across all operating systems.

Running code on the classpath requires granting native access to the unnamed module:

```bash
java --enable-native-access=ALL-UNNAMED NativeCallExample
```

For named modules, use the actual module name, e.g., `--enable-native-access=com.example.app`. This is not a preview flag and **must not be deleted merely because FFM is final**. Restricted methods may throw `IllegalCallerException` if the calling module has not been granted native access. FFM is a stable API, yet native calls remain unsafe if the ABI description is wrong or memory segment lifetimes are mismanaged; this can cause crashes or memory corruption.

## 5. APIs Still Preview/Incubator on JDK 27

Not every new feature has a final release yet. If targeting JDK 27, decide explicitly whether to retain preview/incubator in an experimental boundary or migrate to a stable implementation.

### 5.1 Structured Concurrency: Still Seventh Preview in JDK 27

JEP 533 delivers Structured Concurrency in JDK 27 in Seventh Preview status. The `StructuredTaskScope` API remains marked preview in the JDK 27 preview API list. Do not treat it as stable simply because it has gone through many preview rounds.

If experimenting with the JDK 27 API, you must use the JDK 27 compiler and runtime:

```bash
javac --enable-preview --release 27 -d out src/App.java
java --enable-preview -cp out App
```

If the application needs a stable contract, `ExecutorService` and `Future` can be used. This is not a one-to-one replacement: the application must manage cancellation, result gathering, timeouts, and exception propagation itself.

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

record User(String id) { }
record Order(String id) { }
record Dashboard(User user, List<Order> orders) { }

static Dashboard loadDashboard(String id)
        throws InterruptedException, ExecutionException {
    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<User> user = executor.submit(() -> findUser(id));
        Future<List<Order>> orders = executor.submit(() -> findOrders(id));

        try {
            return new Dashboard(user.get(), orders.get());
        } catch (InterruptedException | ExecutionException failure) {
            user.cancel(true);
            orders.cancel(true);
            throw failure;
        }
    }
}
```

`newVirtualThreadPerTaskExecutor()` has been a final API since Java 21. `ExecutorService` closes via try-with-resources; when one task fails, the example explicitly cancels remaining tasks. Tasks must respond to interruption to stop promptly. If the application requires fail-fast policies, timeouts, and join semantics like Structured Concurrency, write dedicated tests for each case; do not assume the executor automatically provides the same contract.

### 5.2 Vector API: Incubator Module, Not Preview

In JDK 27, the Vector API continues as Twelfth Incubator under JEP 537 and resides in module `jdk.incubator.vector`. The module summary explicitly states this is an incubating feature that may be removed in a future release.

If continuing to experiment with the Vector API, add the module at both compile and run time:

```bash
javac --add-modules jdk.incubator.vector -d out src/VectorKernel.java
java --add-modules jdk.incubator.vector -cp out VectorKernel
```

With a named module, declare:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

`--enable-preview` is not needed merely for using the Vector API; incubator module and preview feature are two distinct statuses. If a long-term stable API is required, there is currently no equivalent final Vector API in Java SE 27. You can write scalar Java loops for the JIT to auto-vectorize, or choose a library/native implementation with appropriate compatibility guarantees. If retaining the Vector API, keep `jdk.incubator.vector` types internal to the implementation and do not expose them in public APIs.

### 5.3 Primitive Types in Patterns: Still Preview in JDK 27

Primitive Types in Patterns, `instanceof`, and `switch` is in Fifth Preview in JDK 27 under JEP 532. If code uses preview primitive patterns, you cannot drop `--enable-preview` and expect that source to become stable Java.

When stable code is needed, use explicit wrapper checks and unboxing:

```java
static String describe(Object value) {
    if (value instanceof Integer number) {
        int primitive = number;
        return "int=" + primitive;
    }
    if (value instanceof Long number) {
        long primitive = number;
        return "long=" + primitive;
    }
    return "other";
}
```

If the data already has a primitive type, use `switch` over primitive variables with current stable syntax. If the data is `Object`, checking `Integer`, `Long`, `Double`, and unboxing must reflect exact business rules; do not silently introduce numeric conversions or narrowing conversions that the prior preview pattern did not perform.

### 5.4 Lazy Constants: Preview, No One-to-One Replacement

Lazy Constants is in Third Preview in JDK 27 under JEP 531. If lazy initialization with a stable API is needed, consider the initialization-on-demand holder idiom:

```java
final class ExpensiveConfig {
    private ExpensiveConfig() { }

    private static class Holder {
        static final ExpensiveConfig INSTANCE = load();
    }

    static ExpensiveConfig get() {
        return Holder.INSTANCE;
    }

    private static ExpensiveConfig load() {
        return new ExpensiveConfig();
    }
}
```

Class initialization is synchronized by the JVM and occurs only when the holder is first used. This is a lazy singleton via class initialization, not an identical contract to Lazy Constants; in particular, consider static initializer failures and the inability to reset the value after initialization.

### 5.5 String Templates: Withdrawn from JDK 23

String Templates was previewed in Java 21 and second-previewed in Java 22. A third preview was planned for Java 23, but it was withdrawn following feedback and design discussions; JDK 23 did not ship this feature. Do not continue using `STR`, `StringTemplate`, or `Processor` from old preview class files.

For display text, use concatenation, `String.formatted()`, or `String.format()`:

```java
String message = "Hello, %s. You have %d messages.".formatted(name, count);
```

For SQL, do not replace a template processor with string concatenation. Use parameterized queries to separate data from statements:

```java
String sql = "SELECT name FROM users WHERE id = ?";
try (var statement = connection.prepareStatement(sql)) {
    statement.setLong(1, userId);
    try (var result = statement.executeQuery()) {
        // Read results.
    }
}
```

For JSON, HTML, shell commands, or content with specific escaping rules, choose dedicated libraries/encoders. String concatenation only joins text; it does not provide context-safe escaping.

## 6. Updating Build Configuration

### 6.1 Maven: Enable Preview Only When Preview Is Still Actually Used

If the project still uses JDK 27 preview features, configure both the compiler and test JVM to enable preview:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <release>27</release>
        <compilerArgs>
            <arg>--enable-preview</arg>
        </compilerArgs>
    </configuration>
</plugin>

<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>--enable-preview</argLine>
    </configuration>
</plugin>
```

Once everything is migrated to final APIs, remove `--enable-preview` from the compiler and every test/runtime task. Do not remove the flag from the compiler while forgetting Surefire/Failsafe or the production launch command; likewise, do not keep the flag merely because an unrelated module still has legacy configuration.

### 6.2 Maven: Incubator Modules and Native Access

If still using the incubating Vector API on the classpath, add the module to the compiler and test JVM:

```xml
<compilerArgs>
    <arg>--add-modules</arg>
    <arg>jdk.incubator.vector</arg>
</compilerArgs>
```

```xml
<argLine>--add-modules=jdk.incubator.vector</argLine>
```

If preview, incubator, and native access coexist, merge the necessary flags into the appropriate process instead of overwriting `argLine` from another plugin. For FFM, use `--enable-native-access=ALL-UNNAMED` for classpath code or the module name for named modules.

### 6.3 Gradle: Preview Features

Example with Gradle Groovy DSL while still using JDK 27 preview:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 27
    options.compilerArgs += ['--enable-preview']
}

tasks.withType(Test).configureEach {
    jvmArgs '--enable-preview'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--enable-preview'
}
```

When migrating to final APIs, remove the lines adding `--enable-preview` and keep `options.release` at the required support baseline. If incubator modules or FFM native access remain, configure `--add-modules` or `--enable-native-access` separately for the corresponding compiler/runtime tasks.

### 6.4 Updating `module-info.java` and Dependencies

When replacing an incubator API with a final API in `java.base`, remove `requires jdk.incubator...` if the module no longer uses it. If retaining the Vector API, keep `requires jdk.incubator.vector;`. Do not add `requires` for `java.lang.foreign`, `java.lang.classfile`, `java.lang.ScopedValue`, or `java.util.stream` because they belong to `java.base`.

Remove external dependencies only after checking all sources, the module graph, service providers, reflection/configuration, and submodules. A dependency may still be used for other functionality even though the preview API portion was replaced.

## 7. Removing Old Flags Properly

After migrating code, audit every flag:

```bash
rg -n "enable-preview|add-modules|enable-native-access|add-exports|add-opens" .
```

Rules:

- Remove `--enable-preview` from compiler, test, dev run, container, and production commands only when no preview feature remains in code or dependencies.
- Remove `--add-modules jdk.incubator.vector` and `requires jdk.incubator.vector` only when no references to that module remain.
- Keep `--enable-native-access` if a module still calls restricted FFM native methods; a final API does not automatically grant native access.
- Do not use `--add-exports` or `--add-opens` as a substitute for stable APIs. They open access to packages/modules and create implementation dependencies that are hard to upgrade.
- Do not remove flags solely because current source lacks imports; check dependency JARs, service loaders, reflection, and startup scripts.

## 8. Verifying Class Files and Compatibility on the Target JDK

Preview class files are bound to the release that compiled them. The JVM Specification states that class files using preview features have minor version `65535`; they are only loaded with the exact Java release that the preview belongs to. Enabling `--enable-preview` on a newer JDK does not make old preview class files compatible.

Inspect bytecode with `javap`:

```bash
javap -verbose -classpath target/classes com.example.MyClass
```

If a class file has minor version `65535`, verify whether it intentionally uses that exact JDK's preview. After migration, recompile all source with the target compiler; do not keep preview class files produced by an old pipeline.

Build stable code for the target release:

```bash
javac --release 27 -d out src/com/example/App.java
java -cp out com.example.App
```

If the product must run on Java 25, use `--release 25` and use only APIs present in Java 25. For example, final Scoped Values from Java 25 can be used on this baseline; final Class-File API and Gatherers from Java 24 can also be used; final FFM from Java 22 can also be used. If you select an API introduced in Java 27, you cannot claim compatibility with a 25 runtime merely because code compiled successfully on JDK 27.

After building:

1. Run unit/integration tests on the exact target JDK and on the lowest supported JDK.
2. Run smoke tests in a module path/classpath environment close to production.
3. Run `jdeps --jdk-internals` to detect JDK internal API dependencies; replace with supported APIs where available.
4. Run `jdeprscan --release 27` on JARs to review deprecated APIs needing migration.
5. Check startup logs for warnings about preview, incubator, native access, obsolete VM options, or module resolution.
6. Verify actual behavior, not just that the application starts successfully.

## 9. Testing Semantics After Migration

APIs addressing the same need may have different contracts. Choose tests matching the properties of the replaced API:

| Migration Group | What to Test |
| --- | --- |
| Class-File API | Class/field/method metadata, attributes, bytecode transformations, verifier, class-file version, and target class loader |
| Stream Gatherers | Encounter order, state, finisher, short-circuiting, parallel combiner, and final window size |
| Scoped Values | Nested bindings, exceptions when scope ends, thread inheritance, and value immutability/synchronization |
| FFM | ABI, layout, alignment, pointer lifetime, arena close, native access permission, native errors, and resource handling |
| Structured Concurrency to ExecutorService | Sibling cancellation on error, interrupts, timeouts, exception propagation, unresponsive tasks, and shutdown |
| Vector API to scalar/library | Numerical precision, overflow, NaN, infinity, performance on target CPUs, and boundary data sizes |
| String Templates to formatting | Locale, escaping, null handling, number/date formatting, and context-appropriate SQL injection/XSS prevention |
| Primitive Patterns to wrapper checks | Boxing/unboxing, null, accepted wrapper types, widening/narrowing, and branch ordering |
| Lazy Constants to holder/static final | Initialization timing, thread safety, initialization exceptions, and value lifetime |

In particular, test failure paths. A migration may preserve success results while changing exception types, when exceptions are thrown, cancellation, or cleanup. Such changes often cause operational failures even while happy-path unit tests remain green.

## 10. Common Migration Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Assuming a delivered JEP means a final API | Source still requires preview flags or incubator modules | Check release notes, preview lists, and API specifications |
| Removing `--enable-preview` only from the `java` command | Compiler/test workers remain inconsistent or fail to build | Update compile, test, dev run, and production run together |
| Keeping old preview class files | Target JVM refuses to load because preview bytecode is tied to old release | Recompile everything with the target JDK |
| Confusing incubator with preview | Wrong flags enabled; module not resolved | Use `--add-modules`/`requires` for incubators |
| Deleting native access flags after FFM becomes final | `IllegalCallerException` when calling restricted methods | Keep `--enable-native-access` for modules needing permission |
| Changing APIs without adapting semantics | Broken cancellation, lifetime, ordering, or error handling | Write contract tests before and after migration |
| Using a final API newer than the runtime baseline | `NoSuchMethodError`, `NoClassDefFoundError`, or fails to compile for release | Choose `--release` matching the lowest supported runtime |
| Deleting a dependency just because one import disappeared | Other modules or service loaders still need the dependency | Inspect the dependency graph and all modules |
| Treating `String.formatted()` as a safe SQL template | Risk of SQL injection | Use `PreparedStatement` and bind parameters |
| Assuming scalar loops are always slower than Vector API | Complex optimization without measured benefit | Benchmark on target hardware; JIT may auto-vectorize |

## 11. Pre-Release Migration Checklist

- [ ] Locked build JDK, lowest runtime, and CI toolchain.
- [ ] Inventoried preview/incubator APIs across source, dependencies, module descriptors, and startup scripts.
- [ ] Checked JEP lifecycles along with target JDK release notes and API specification.
- [ ] Classified every API as final, preview, incubator, withdrawn, or deprecated.
- [ ] Selected final APIs or documented explicit rationale for continuing preview/incubator usage.
- [ ] Migrated semantics and updated exception/cancellation/resource lifetimes.
- [ ] Updated `--release`, `--enable-preview`, `--add-modules`, `requires`, and dependencies.
- [ ] Retained `--enable-native-access` where FFM still calls restricted methods.
- [ ] Recompiled all sources; no old-release preview class files remain.
- [ ] Ran tests on target JDK and lowest supported runtime.
- [ ] Ran `jdeps`/`jdeprscan` and reviewed startup warnings.
- [ ] Verified module graph, service loading, reflection, and deployment configuration.
- [ ] Recorded migration decisions and baseline JDK/API versions.

## References

- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): process for running on a new JDK, updating third-party libraries, compiling, and using `jdeps`.
- [Preparing for Migration — JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): `--release`, checking libraries, and finding JDK internal APIs.
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): preview lifecycle, enabling at compile/runtime, and possibility of change or withdrawal.
- [JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): Primitive Types in Patterns, Lazy Constants, and Structured Concurrency remaining preview in JDK 27.
- [JDK 27 Preview API List](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html): list of preview APIs in Java SE 27.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484): Class-File API final in Java 24.
- [Class-File API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): final `java.lang.classfile` API for reading/writing/transforming class files.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): Stream Gatherers final in Java 24.
- [Gatherer — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): final Gatherer contract since Java 24.
- [Gatherers — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html): built-in gatherers and window/fold/scan/mapConcurrent behavior.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506): Scoped Values final in Java 25.
- [ScopedValue — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): final API, dynamic scope, binding, and inheritance.
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API final in Java 22.
- [Foreign Function & Memory API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/package-summary.html): Arena, MemorySegment, Linker, and SymbolLookup.
- [Linker — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html): restricted methods and native access requirements.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): preview status of Structured Concurrency in JDK 27.
- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): incubator status of Vector API in JDK 27.
- [Vector API module — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html): `jdk.incubator.vector` module and incubator warning.
- [JDK 27 Java Language Changes](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): preview, permanent, and withdrawn history of language features.
- [JDK 23 Significant Changes](https://docs.oracle.com/en/java/javase/23/migrate/significant-changes-jdk-release.html): records String Templates withdrawn from JDK 23.
- [JVM Specification — Preview Features](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-1.html): preview class files tied to major/minor version of the corresponding release.
- [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, `--enable-preview`, and module options.
- [The java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--enable-preview`, `--add-modules`, and `--enable-native-access`.
