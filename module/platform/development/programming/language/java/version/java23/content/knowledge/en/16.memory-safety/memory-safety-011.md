# Auditing Dependencies Using Internal APIs and Choosing Replacements

A library may run fine on the current JDK while still depending on packages or classes intended solely for internal JDK implementation. Those dependencies can become module-encapsulated, restructured, or removed when upgrading the JDK. If a library in the dependency tree uses them, the application still carries the risk even when application source code does not call those APIs directly.

The safe workflow is to inventory dependencies, scan class files with JDK tools, inspect additional dynamic access paths, identify replacement APIs by intended purpose, and test on the target JDK. In particular, do not equate every package starting with `com.sun` with an internal API, and do not assume every API inside the `sun.misc` package has already been removed.

## 1. What Are JDK Internal APIs?

The JDK contains public APIs specified in Java SE, separately documented extended APIs, and many packages serving internal implementation only. The fact that a dependency can access a class at runtime does not mean that class is a supported API for applications.

| API Category | Characteristics | How to Handle |
|---|---|---|
| Java SE API | Specified and published in Java SE, e.g., `java.util`, `java.lang.invoke` | Prefer using |
| JDK-specific public API | Has Javadoc and is exported in a JDK module, though not part of Java SE | Use only when accepting dependency on a specific JDK |
| Internal JDK API | Unexported packages or implementation-only classes/methods, commonly under `jdk.internal.*` and some `sun.*` packages | Remove dependency and migrate to supported APIs |
| API deprecated for removal | May still exist but marked to be removed | Plan replacement before removal |
| Third-party API | Belongs to application libraries or frameworks, not the JDK | Check version, contract, and vendor support policy |

Do not draw conclusions solely from the package prefix. For example, `com.sun.net.httpserver` is a documented API in the `jdk.httpserver` module; it is not in the same category as internal implementation packages like `jdk.internal.*`. Check Javadoc, module descriptors, and `jdeps` output rather than applying a mechanical rule to every name starting with `com.sun`.

### Strong Encapsulation in Modern JDKs

Since Java 9, the Java Platform has been divided into modules. Packages not exported by a module cannot be accessed as ordinary APIs from other modules. JDK 16 switched to strong encapsulation by default; JDK 17 completed strong encapsulation of internal components under JEP 403.

Common consequences:

- Source code referencing internal packages directly may fail to compile.
- Reflection accessing non-public fields or methods in `java.*` packages can throw `InaccessibleObjectException`.
- Legacy libraries may run on one JDK version yet fail on a newer JDK.
- Some major internal APIs remain present for compatibility reasons, but their presence creates no stability commitment.

Depending on the situation, `--add-exports` allows target modules to access public types in the specified package; `--add-opens` allows reflection to access non-public members in that package. These are scoped access-opening mechanisms to support temporary migration. They do not turn internal APIs into supported APIs and do not prevent the JDK from changing or removing those APIs.

The `--illegal-access` option is obsolete and has no effect starting in JDK 17. Do not add this option to new runtime configurations.

## 2. Specifically for sun.misc.Unsafe: Still Present, but Memory-Access Methods Are Terminally Deprecated

`sun.misc.Unsafe` is a case requiring clear distinction. This package is not strongly encapsulated like other internal packages, so the `Unsafe` class can still be found on modern JDKs. However, many of its memory-access methods are unsupported APIs.

| Version | Change |
|---|---|
| Java 9 | VarHandle standardized under JEP 193 |
| Java 17 | JEP 403 completes default strong encapsulation for most JDK internals; `sun.misc.Unsafe` is an important exception |
| Java 22 | Foreign Function & Memory API standardized under JEP 454 |
| Java 23 | Memory-access methods of `sun.misc.Unsafe` terminally deprecated for removal under JEP 471 |
| Java 24 and later | JEP 498 emits a runtime warning on the first call to an `Unsafe` memory-access method |
| Java 27 | Memory-access methods may still exist in the JDK, but should not be used in new code; runtime warns by default |

On JDK 27, the runtime option `--sun-misc-unsafe-memory-access` supports four modes:

| Value | Behavior |
|---|---|
| `allow` | Allows calls without emitting warnings |
| `warn` | Allows calls and emits at most one warning |
| `debug` | Allows calls, emits a warning and a stack trace |
| `deny` | Rejects each call with `UnsupportedOperationException` |

The default value is `warn`. In a test environment after updating libraries, you can run:

    java --sun-misc-unsafe-memory-access=debug -jar target/app.jar

For stricter verification in CI or staging, you can run:

    java --sun-misc-unsafe-memory-access=deny -jar target/app.jar

The `deny` mode can immediately expose unmigrated dependencies. Use it as an intentional check after preparing suitable library versions; do not use `allow` to silence warnings in long-term production configurations.

Note: the option above controls only the memory-access methods group of `sun.misc.Unsafe`. It does not replace auditing other JDK internals, reflection, or native code.

## 3. Listing Direct and Transitive Dependencies

Before searching for internal APIs, you need to know which libraries the application actually runs with. A transitive dependency can pull in legacy frameworks or bytecode libraries even if application source code does not declare them directly.

With Maven:

    mvn dependency:tree -Dscope=runtime

With Gradle:

    gradlew.bat dependencies --configuration runtimeClasspath

Cross-check the list with the JARs packaged in the deployment artifact. A dependency appearing only in test scope may not end up in the production runtime, yet still needs checking if it runs in the test pipeline or build tooling.

For each risky library:

1. Identify which dependency pulls the library into the graph.
2. Check the current version and the latest version supporting the target JDK.
3. Read release notes to see whether the vendor has replaced internal APIs.
4. Check whether the library is repackaged or shaded into another JAR.
5. Record the replacement version and test compatibility before upgrading.

Do not inspect artifact names alone. Two versions of the same library can use very different implementations.

## 4. Scanning Class Files with jdeps

`jdeps` is the Java Dependency Analysis Tool included with the JDK. It analyzes dependencies at the package or class level for `.class` files, class directories, and JARs. To find dependencies on JDK internal APIs, use `--jdk-internals` or its short form `-jdkinternals`.

Example on Windows, assuming the application has compiled classes in `target/classes` and runtime dependencies in `lib`:

    jdeps --jdk-internals --recursive --multi-release 27 --class-path "target/classes;lib/*" target/app.jar

On Linux or macOS, the class path separator is a colon:

    jdeps --jdk-internals --recursive --multi-release 27 --class-path "target/classes:lib/*" target/app.jar

Meaning of the options:

| Option | Effect |
|---|---|
| `--jdk-internals` | Finds references to JDK internal APIs |
| `--recursive` | Recursively traverses runtime dependencies |
| `--class-path` | Provides directories and JARs needed to resolve dependencies |
| `--multi-release 27` | Selects the appropriate content of multi-release JARs for JDK 27 |

If the project uses the module path, provide dependencies with `--module-path` instead of `--class-path`. For multi-release JARs, pick the exact target runtime version; if per-version entry analysis is unnecessary, `--multi-release` can be omitted.

`jdeps` analyzes the classes specified in the input and classpath. Provide full runtime dependencies for meaningful results; if JARs are missing, the tool may fail to resolve some classes. When `--recursive` is used, the tool continues traversing runtime dependencies.

### Reading Results and Finding the True Owner

When `jdeps` detects a reference:

1. Determine whether an application class or a third-party JAR class makes the reference.
2. If the reference comes from a JAR, use the dependency tree to find the parent library pulling it in.
3. Check whether the reference lies in an executed code path or only in an optional adapter.
4. Look for a newer version of the library that has migrated to public APIs.
5. If no replacement exists, evaluate switching libraries or isolating the dependency in a separate module.

Do not simply delete a reported JAR without understanding its role. That dependency may provide functionality the application still needs.

## 5. Limitations of jdeps

`jdeps` is a static analysis tool. It detects class-level references in bytecode but cannot exhaustively list every way a program accesses an internal API.

Cases that may be missed:

- Reflection with class or member names constructed from strings.
- `Class.forName(...)` or `MethodHandles` receiving dynamic names.
- XML, properties, or service metadata configurations containing class names.
- JNI or native libraries calling directly into code outside the JVM.
- Dependencies loaded only in a deployment plugin or profile absent from the scanned classpath.

Therefore, a result with zero warnings does not guarantee the system is completely free of JDK internals dependencies.

### Supplemental Audit in Source Code and Configurations

Search for reflection entry points and suspicious package names:

    rg -n "setAccessible|trySetAccessible|getDeclaredField|getDeclaredMethod|Class[.]forName|jdk[.]internal|sun[.]" src

Check additionally:

- Calls to `MethodHandles.privateLookupIn(...)`.
- JVM configurations containing `--add-opens`, `--add-exports`, `--patch-module`, or `--illegal-access`.
- Class names in properties files, XML, JSON, service loaders, and plugin descriptors.
- Code using JNI or loading native libraries.
- Runtime logs when running on the exact target JDK.

Not every use of reflection is a problem. Reflection on application classes or public APIs can be valid. The goal is to identify code accessing non-public members or internal JDK packages.

## 6. Using jdeprscan to Check APIs Deprecated for Removal

`jdeprscan` is a complementary tool to `jdeps`. It scans class files and JARs for deprecated Java SE APIs. With JDK 27, you can focus on APIs marked for removal:

    jdeprscan --for-removal --class-path "target/classes;lib/*" target/app.jar

On Linux/macOS, replace the class path separator with a colon.

Distinguishing the two tools:

| Tool | Detects |
|---|---|
| `jdeps --jdk-internals` | References to JDK internal APIs |
| `jdeprscan --for-removal` | Java SE APIs marked deprecated for removal |

`jdeprscan` does not report deprecated APIs belonging solely to third-party libraries and does not replace `jdeps`. The two tools answer different questions; run both during a JDK upgrade audit.

## 7. Choosing Replacement APIs by Intended Use

There is no single API replacing all `sun.*`, `jdk.internal.*`, or every `Unsafe` method. Identify the operation the dependency needs to perform and choose the corresponding public abstraction.

| Common Internal Usage | Supported Replacement API | Notes |
|---|---|---|
| Base64 encoding or decoding via `sun.misc.BASE64Encoder` / `BASE64Decoder` | `java.util.Base64` | Provides encoders/decoders for basic, URL-safe, and MIME |
| Accessing fields or array elements by offset and atomic operations | `VarHandle`, `AtomicInteger`, `AtomicLong`, `AtomicReference` | Prefer high-level atomic classes if sufficient |
| Volatile read/write, compare-and-set, or memory fences | `VarHandle` | Provides access modes such as `getVolatile`, `setRelease`, `compareAndSet`, and fence methods |
| Allocating and freeing native memory regions | `MemorySegment` and `Arena` | Arena manages lifetime and deallocation |
| Accessing structs, layouts, or mapped file memory | `MemoryLayout`, `MemorySegment`, `Arena` | Enforces bounds, alignment, and lifetime checks |
| Calling C functions or exchanging function pointers | FFM `Linker`, `FunctionDescriptor`, `MemorySegment` | Downcalls/upcalls are restricted methods, requiring native access |
| Parking or unparking threads via `Unsafe.park/unpark` | `LockSupport.park/unpark` | Use the public concurrency API |
| Defining classes dynamically | `ClassLoader.defineClass(...)` or `MethodHandles.Lookup.defineClass(...)` | Choose based on the target class loader and package |
| Cleaning up resources when objects are no longer referenced | `java.lang.ref.Cleaner` or `AutoCloseable` | Prefer explicit resource closing with try-with-resources |
| Reflecting into JDK implementation classes | Documented public APIs | No access-opening flag turns internal members into a stable contract |

If a library uses `Unsafe.allocateInstance(...)` to instantiate objects without running constructors, there is no single safe general replacement for all cases. Review the initialization model, factories, serialization framework, or change libraries. Do not replace it with reflection to bypass constructors without understanding object invariants.

`ClassLoader.defineClass(...)` is a protected method, typically used through a custom class loader. `MethodHandles.Lookup.defineClass(...)` defines a class in the same runtime package as the lookup class and still obeys Lookup access permissions. Choose the mechanism based on the class loader, package, and module of the generated class.

## 8. VarHandle Instead of Low-Level Field and Array Operations

VarHandle has been standardized since Java 9 under JEP 193. It provides a typed reference to an instance field, static field, array element, or modeled data region. Access modes include plain, volatile, acquire/release, and atomic updates.

For example, replacing an operation like `Unsafe.getAndAddInt(object, offset, delta)` with VarHandle:

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class Counter {
        private int value;

        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup().findVarHandle(
                        Counter.class,
                        "value",
                        int.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        int incrementAndGet() {
            return (int) VALUE.getAndAdd(this, 1) + 1;
        }

        boolean compareAndSet(int expected, int update) {
            return VALUE.compareAndSet(this, expected, update);
        }
    }

The Lookup here is performed inside the Counter class itself, so it has permission to access that class's private field. VarHandle preserves data types and checks access modes; there is no need to calculate field offsets manually.

If only a simple atomic counter or reference is needed, consider `AtomicInteger`, `AtomicLong`, or `AtomicReference` first. VarHandle is better suited when you need control over memory ordering or direct field/array access.

Do not arbitrarily mix access modes with different memory semantics. For example, `getAcquire` and `setRelease` have a different ordering contract than `getVolatile` and `setVolatile`; choose according to the Java Memory Model and the actual synchronization algorithm.

## 9. Foreign Function & Memory API Instead of Managing Native Memory with Unsafe

The Foreign Function & Memory API (FFM) has been standardized since Java 22 under JEP 454. The API resides in `java.lang.foreign` of `java.base`, needing no incubator module or preview flag on JDK 22 and later.

Main abstractions:

| Type | Role |
|---|---|
| `MemorySegment` | Represents a contiguous memory region on-heap or off-heap |
| `Arena` | Manages lifecycle and deallocation of native memory |
| `MemoryLayout` | Describes size, alignment, and data structures |
| `ValueLayout` | Describes primitive values such as int, long, float, and double |
| `Linker` | Connects Java with foreign functions per platform ABI |
| `FunctionDescriptor` | Describes parameter types and return type of a native function |

Example allocating native memory, writing, and reading integers:

    import java.lang.foreign.Arena;
    import java.lang.foreign.MemorySegment;
    import java.lang.foreign.ValueLayout;

    public class NativeMemoryExample {
        public static void main(String[] args) {
            try (Arena arena = Arena.ofConfined()) {
                MemorySegment memory = arena.allocate(
                        2L * Integer.BYTES,
                        Integer.BYTES);

                memory.set(ValueLayout.JAVA_INT, 0, 123);
                memory.set(ValueLayout.JAVA_INT, Integer.BYTES, 456);

                int first = memory.get(ValueLayout.JAVA_INT, 0);
                int second = memory.get(
                        ValueLayout.JAVA_INT,
                        Integer.BYTES);

                System.out.println(first + second); // 579
            }
        }
    }

When the try block exits, the Arena closes and the memory is freed. MemorySegments tied to that arena can no longer be accessed after the scope expires. This mechanism manages lifetimes more explicitly than calling allocateMemory/freeMemory manually.

MemorySegment has spatial bounds and temporal bounds. Out-of-bounds access or access after the arena closes is detected. A confined arena restricts access to the owning thread; a shared arena is for sharing segments across multiple threads.

### Calling Native Functions with Linker

If a dependency uses native function pointers or JNI to call C functions, the FFM Linker can provide downcall handles and upcall stubs matching the ABI. When using restricted methods such as `Linker.downcallHandle(...)` or `Linker.upcallStub(...)`, the module must be granted native access.

Example for an application running on the classpath:

    java --enable-native-access=ALL-UNNAMED -jar target/app.jar

In modular applications, grant native access only to modules that genuinely need it rather than opening it for the entire classpath. Verify the exact function descriptor, calling convention, layout, and pointer lifetimes. Enabling native access does not mean the native call itself is safe; a wrong descriptor can still corrupt memory or crash the JVM.

## 10. Reflection and MethodHandles: Do Not Use Module-Opening Flags as an API

Some legacy dependencies use `setAccessible(true)` to read private fields or call internal methods in the JDK. Before adding `--add-opens`, search for a public API serving the same purpose.

For example:

- Use `java.lang.management` instead of HotSpot implementation classes when only standardized JVM management information is needed.
- Use JCA/JCE such as `java.security` and `javax.crypto` instead of calling provider implementation classes directly.
- Use `MethodHandles.Lookup` or `VarHandle` for members belonging to application classes that the caller has permission to access.
- Use public logging, file, network, or process APIs instead of internal JDK helpers.

`MethodHandles.privateLookupIn(...)` still obeys module access permissions. It is not a way to bypass strong encapsulation. If a module does not open a package to the caller, the lookup operation will fail rather than granting arbitrary access.

For frameworks that need to access application classes, module configuration can intentionally export or open application packages to the framework. This differs from opening internal JDK packages.

## 11. Distinguishing Workarounds from Complete Migration

Module flags can help legacy libraries run temporarily:

    --add-exports java.management/sun.management=ALL-UNNAMED
    --add-opens java.base/java.lang=ALL-UNNAMED

The two examples above only illustrate syntax, not configurations to copy into every application. They widen access to specific packages and increase dependence on JDK structure.

| Mechanism | When to Use | Limitations |
|---|---|---|
| `--add-exports` | Temporarily permit access to public types in unexported packages | Does not make internal APIs stable |
| `--add-opens` | Temporarily permit reflection into non-public members | Does not solve API changes or removals |
| `--sun-misc-unsafe-memory-access=debug` | Locate call sites of Unsafe memory-access methods | Covers only the corresponding Unsafe method group |
| `--sun-misc-unsafe-memory-access=deny` | Verify no code paths still call that method group | Can cause application failures if dependencies have not migrated |
| Upgrade dependency version | Use a library release that migrated to public APIs | Must check behavioral changes and binary compatibility |

If a workaround must be kept during a transition period:

1. Open only the exact module/package and target module needed.
2. Document which dependency and version require that permission.
3. Set a removal deadline and tracking issue.
4. Run tests against the latest JDK in CI.
5. Do not add `--illegal-access`; that option has had no effect since JDK 17.

## 12. Recommended Migration Workflow

### Step 1: Choose the Target JDK

Specify the production JDK, the minimum JDK supported by libraries, and the versions to test. JDK 27 currently provides tools and documentation for auditing; if the product must still run on an older LTS JDK, check whether the replacement API exists in that version.

### Step 2: Collect the Dependency Graph

Export the Maven or Gradle runtime dependency tree. Save the list of actually deployed JARs, including plugins and shaded libraries.

### Step 3: Scan with jdeps

Run `jdeps --jdk-internals` on the application artifact, supplying the full classpath or module path. For multi-release JARs, select the matching version. Record the referencing class and the artifact owning it.

### Step 4: Scan APIs Deprecated for Removal

Run `jdeprscan --for-removal` to detect Java SE APIs marked for removal. Classify these results separately from JDK internal APIs results.

### Step 5: Audit Dynamic Access

Search for `setAccessible`, `trySetAccessible`, `getDeclaredField`, `getDeclaredMethod`, `Class.forName`, and package names `sun.*` and `jdk.internal.*` across source, resources, plugin descriptors, and configs. Inspect logs when running tests on the target JDK.

### Step 6: Choose Replacements by Semantics

- Field/array/atomic access: prefer high-level atomic APIs; if fine-grained control is needed, use VarHandle.
- Native/off-heap memory: use MemorySegment, Arena, and MemoryLayout.
- Native functions: use FFM Linker and enable native access for required modules.
- Reflection into the JDK: find a public API or upgrade the framework.
- Utilities with Java SE replacements: use standard APIs like Base64.
- No direct replacement: change design or replace the dependency.

### Step 7: Upgrade Dependencies Before Patching Yourself

If a third-party library uses internal APIs, prioritize upgrading to a version supporting the target JDK. If no newer version exists, contact the vendor, pick an alternative library, or isolate the functionality in a narrowly scoped adapter.

Do not fork a large library just to patch one line of Unsafe if a newer release already resolves the issue. Conversely, do not upgrade dependencies without reading release notes and testing compatibility.

### Step 8: Test on the New JDK

Compile with the new compiler and use `--release` to specify the target Java SE API explicitly:

    javac --release 27 -d out @sources.txt

`--release` controls the Java SE APIs that source code is allowed to reference. It does not scan reflection, does not analyze all binary dependencies, and does not replace `jdeps`.

Run integration tests on both the production JDK and the latest JDK. In CI/staging, you can additionally run with:

    java --sun-misc-unsafe-memory-access=deny -jar target/app.jar

If using FFM restricted methods, configure native access intentionally and test native paths as well.

### Step 9: Remove Workarounds

Once dependencies have been replaced and tests pass:

- Remove `--add-opens` and `--add-exports` flags that are no longer needed.
- Remove legacy `--illegal-access` options.
- Do not use `--sun-misc-unsafe-memory-access=allow` to suppress warnings.
- Keep jdeps and jdeprscan reports in the periodic JDK upgrade process.

## 13. Audit Completion Criteria

| Criterion | Evidence |
|---|---|
| Dependency graph inventoried | Maven/Gradle runtime dependency report |
| No remaining known JDK internals references | `jdeps --jdk-internals` report addressed |
| APIs deprecated for removal evaluated | `jdeprscan --for-removal` report |
| Reflection and dynamic loading audited | Source/config review results and runtime tests |
| Unsafe memory access addressed | Tested on JDK 27 with debug or deny mode after migration |
| Replacements preserve semantics | Unit/integration tests and benchmarks when performance is required |
| No leftover unnecessary module-opening workarounds | Post-migration JVM flags list |
| Dependencies support target JDK | Vendor release notes and compatibility matrix |

Do not judge a migration solely by whether the application starts successfully. An infrequently executed branch, optional plugin, or error-handling path may still invoke an internal API. Combine static scanning with testing across real functionality.

## 14. Pitfalls to Avoid

- Assuming `sun.*` or `com.sun.*` packages all share the same support status.
- Assuming `sun.misc.Unsafe` was removed from JDK 23; its memory-access methods are terminally deprecated, and JDK 24+ runtimes emit warnings when called.
- Scanning only source code while ignoring transitive JAR dependencies.
- Treating an empty `jdeps` result as proof there is no reflection or dynamic access.
- Using `--add-opens` or `--add-exports` as permanent solutions.
- Using `--illegal-access` on JDK 17 and later.
- Replacing all Unsafe usage with FFM even when the actual operation only needs VarHandle or AtomicInteger.
- Using FFM while ignoring Arena lifetimes, alignment, bounds, and restricted methods.
- Choosing a replacement API merely because its name looks similar without preserving the old code's memory ordering, atomicity, or semantics.

## 15. References

1. [JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — default strong encapsulation since JDK 17.
2. [JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — status of Unsafe memory-access methods since JDK 23.
3. [JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — runtime warnings starting in JDK 24.
4. [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — VarHandle stable since Java 9.
5. [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API stable since Java 22.
6. [Oracle JDK 27 Migration Guide — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html) — workflow for upgrading dependencies, compiling, and running jdeps.
7. [Oracle JDK 27 Migration Guide — Strong Encapsulation and Unsafe](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — restrictions on accessing JDK internals and plan for removing Unsafe methods.
8. [Oracle JDK 27 — jdeps command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — `--jdk-internals`, classpath/module path, recursive scan, and multi-release JARs.
9. [Oracle JDK 27 — jdeprscan command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html) — scanning deprecated Java SE APIs.
10. [Oracle Java SE 27 — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, atomic updates, and memory fences.
11. [Oracle Java SE 27 — Arena API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) and [MemorySegment API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — managing native memory with lifetimes and bounds.
12. [Oracle Java SE 27 — Linker API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html) — downcalls/upcalls and function descriptors.
13. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) — native access and restricted FFM methods.
14. [Oracle Java SE 27 — Base64 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Base64.html) — Java SE encoder/decoder replacing internal Base64 helpers.
