# jdeps and Finding Internal API Dependencies in Java

## 1. What is jdeps used for?

`jdeps` is the Java class dependency analyzer tool provided in the JDK. The tool reads `.class` files, directories containing classes, or JARs to determine the classes/packages/modules that a program references. An important use case is finding dependencies on **JDK internal APIs** — APIs belonging to the internal implementation of the JDK that have no stability guarantees like Java SE APIs.

Core command:

```bash
jdeps --jdk-internals path/to/application.jar
```

`--jdk-internals` asks jdeps to find class-level dependencies on JDK internal APIs. The output typically shows which class references which internal API and which JDK module contains that API. The tool can also suggest replacements when a corresponding mapping is known.

`jdeps` is useful when upgrading the JDK, auditing third-party libraries, preparing an application for the module system/strong encapsulation, or adding compatibility checks to CI. It is a **static dependency analyzer**: it reads relationships in bytecode rather than running the application to observe every execution path. Thus its output is an important part of verification, not a replacement for runtime tests.

This article belongs to the parent topic **“JVM and Tools”**, with the specific topic **“jdeps and finding internal API dependencies”**. The content focuses on options still supported in modern JDKs, how to scan applications and libraries, static analysis limitations, handling findings, and currently recommended API replacements.

### Learning objectives

1. Understand what JDK internal APIs are and why depending on them carries risk.
2. Distinguish Java SE APIs, supported JDK-specific APIs, and internal implementation APIs.
3. Use `jdeps --jdk-internals` to find internal dependencies.
4. Scan classes, class directories, JARs, and applications with dependencies.
5. Understand the role of class path, module path, recursive analysis, and multi-release JARs.
6. Read outputs, target modules, and suggested replacements.
7. Know what jdeps does not detect, especially reflection and dynamically constructed class names.
8. Understand strong encapsulation since JDK 17 and why `--illegal-access` is no longer a fix.
9. Distinguish `--add-exports` from `--add-opens` when temporary workarounds must be maintained.
10. Replace internal APIs with standard APIs such as `VarHandle` or the Foreign Function & Memory API when appropriate.
11. Invoke jdeps from the command line or via `ToolProvider`.
12. Integrate reports into build/CI without misinterpreting exit codes.

## 2. JDK internal APIs and why you should find them

Java provides APIs defined in Java SE, such as `java.lang`, `java.util`, `java.nio`, and `java.time`. The contracts of these APIs are specified and maintained according to platform compatibility rules.

The JDK also needs classes/methods to implement the JVM, class loading, garbage collection, compiler, networking, reflection, and memory management. Some classes live in packages like `jdk.internal.*`, `sun.*`, or implementation-specific packages. These APIs are generally **not a public supported contract** for applications.

A program may compile and run on a specific JDK while referencing an internal API. That does not mean the API will exist in the next JDK, keep the same signature/semantics, remain exported to application modules, or have the same implementation across vendors.

### 2.1. Three groups of APIs to distinguish

| Group | Examples | Meaning |
| --- | --- | --- |
| Java SE API | `java.util.Base64`, `java.lang.invoke.VarHandle` | Standard API with a public specification |
| Documented JDK-specific API | Certain extension APIs provided by the JDK | Use only within the commitments of their documentation |
| JDK internal API | `jdk.internal.*`, many `sun.*` APIs | Depends on implementation details; subject to change or restriction |

Do not classify APIs solely by package prefix. There are packages named `com.sun.*` that are documented and supported for specific purposes; do not conclude every package with that prefix is internal. Rely on analysis results, API documentation, and the export/support status of the specific JDK.

### 2.2. Why do internal dependencies break easily when upgrading the JDK?

The JDK can change its internals without preserving compatibility for applications using internal APIs. When upgrading the JDK, you may encounter:

- Compile errors because a package is no longer exported.
- Linkage errors such as `NoClassDefFoundError` or `NoSuchMethodError`.
- `IllegalAccessError` when a module is not permitted to access a type/member.
- `InaccessibleObjectException` when reflection tries to access an unopened private member.
- Different runtime behavior across vendors or versions.
- Deprecation/removal warnings for APIs that were once widely used.

**An application using only public Java SE APIs has better compatibility prospects** than an application relying on JDK internal details.

### 2.3. An API still being accessible does not mean it is supported

An important example is `sun.misc.Unsafe`. This class still exists in modern JDKs, and the `sun.misc` package is not strongly encapsulated like many other internal packages. However, the memory-access methods of `Unsafe` are unsupported APIs, were deprecated for removal in JDK 23, and emit runtime warnings when called from JDK 24 onward. The JDK 26 migration guide recommends migrating to standard APIs such as `VarHandle` and the Foreign Function & Memory API.

Therefore, `jdeps` can report a dependency even when the code still compiles. The report states that the application depends on an internal API; it does not necessarily assert that the API is already blocked in the current version.

## 3. What does jdeps analyze?

`jdeps` reads bytecode and constructs a dependency graph. Inputs can be:

- A `.class` file.
- A directory containing class files.
- A JAR.
- A class specified by fully qualified name within a class path context.
- A module or set of modules according to module analysis options.

The tool can display dependencies at multiple levels: package-level, class-level, archive-level, and module-level. `--jdk-internals` focuses on **class-level dependencies on JDK internal APIs**.

### 3.1. Analyzing bytecode, not source code

An uncompiled `.java` file is not a normal input to jdeps. Workflow:

```text
Java source (.java)
       |
       v
javac
       |
       v
.class files / JAR
       |
       v
jdeps --jdk-internals
       |
       v
Dependency report
```

Run the build before analyzing. If the application has multiple source sets, generated classes, or modules, ensure the scanned artifact contains the exact bytecode to be released.

### 3.2. Indirect dependencies from libraries

An application might not import an internal API itself, yet a library in its runtime dependency graph uses it. When scanning, dependency JARs needed for analysis/resolution must be placed on the class path or module path.

```text
application.jar
  +-- logging-library.jar
  +-- bytecode-library.jar
  +-- database-driver.jar
          |
          +-- references JDK internal API
```

If you only scan an isolated class without supplying the actual dependency set, results may lack context. Analyze the application artifact together with the dependencies actually deployed.

### 3.3. Do not confuse jdeps with other tools

| Tool | Primary purpose |
| --- | --- |
| `jdeps` | Analyze class/package/module dependencies and find JDK internal APIs |
| `jdeprscan` | Scan for usage of deprecated APIs |
| `javap` | Disassemble/inspect class files, signatures, and bytecode |
| `jlink` | Create a custom runtime image from required modules |
| `javac` | Compile Java source into class files |

An API can be public yet deprecated; `jdeprscan` is better suited to find that case. An API can be non-deprecated yet still internal; `jdeps --jdk-internals` is suited to find that case. Both checks complement each other.

## 4. Core command: --jdk-internals

Syntax:

```bash
jdeps --jdk-internals path/to/application.jar
```

There is a short alias `-jdkinternals`, though the long name `--jdk-internals` should be used in new scripts for clear intent.

`--jdk-internals` finds class-level dependencies on JDK internal APIs. According to current jdeps documentation, by default it analyzes classes specified via input files and `--class-path`, unless `-include` restricts the class set.

For a single class:

```bash
jdeps --jdk-internals build/classes/com/example/UnsafeConsumer.class
```

For a class directory:

```bash
jdeps --jdk-internals build/classes
```

For a JAR:

```bash
jdeps --jdk-internals build/libs/application.jar
```

Run it on the deployable artifact. If the report shows an internal API, identify the source class, target JDK module, and library owning that class.

### 4.1. Sample output

```text
sample.jar -> jdk.unsupported
   demo.UnsafeConsumer -> sun.misc.Unsafe JDK internal API (jdk.unsupported)

Warning: JDK internal APIs are unsupported and private to JDK implementation
that are subject to be removed or changed incompatibly and could break your application.
```

Wording and suggested replacements can vary across JDK versions. Read the entire report, not just a single summary line.

### 4.2. Output breakdown

| Component | Meaning |
| --- | --- |
| `sample.jar` | Archive containing the class being analyzed |
| `jdk.unsupported` | JDK module containing the reported dependency |
| `demo.UnsafeConsumer` | Class in the application/library holding the reference |
| `sun.misc.Unsafe` | Referenced internal API |
| `JDK internal API` | jdeps classifies the dependency as internal |

When multiple classes depend on the same API, the report may contain many lines. Trace back to the owner of each class to know whether the issue lies in internal source code or an external dependency.

### 4.3. Suggested Replacement is a hint, not an auto-fix

Some internal APIs have mappings to known replacements. jdeps may print a suggestion table. This is a starting point for looking up documentation, not an automatic fix. An internal API may be used for multiple purposes; understand the actual operation before replacing it.

## 5. Useful options when scanning applications

### 5.1. Class path

`--class-path` (aliases `-cp`/`-classpath`) specifies where jdeps searches for class files and dependency JARs.

```bash
jdeps --jdk-internals --class-path "lib/*" build/libs/application.jar
```

On Windows, the separator for multiple path entries is `;`; on Linux/macOS, it is `:`.

```bash
# Linux / macOS
jdeps --jdk-internals --class-path "lib/a.jar:lib/b.jar" app.jar
```

```powershell
# Windows PowerShell
jdeps --jdk-internals --class-path "lib/a.jar;lib/b.jar" app.jar
```

Use the exact dependency set of the deployment environment. If an important JAR is missing, results may report missing dependencies or fail to reflect the full graph the application actually runs with.

### 5.2. Module path

Modular applications use the module path:

```bash
jdeps --jdk-internals --module-path mods --add-modules com.example.app app.jar
```

- `--module-path` specifies where to locate modules.
- `--add-modules` adds modules to the root set for analysis.
- `--module` specifies the root module in module analysis.
- `--system` allows specifying the system module path of a different Java home when needed.

Class path and module path are two different resolution mechanisms. Do not place all dependency JARs on the class path if the application actually deploys them as named modules.

### 5.3. Recursive analysis

`--recursive` (alias `-R`) instructs jdeps to follow runtime dependencies recursively:

```bash
jdeps --jdk-internals --recursive --class-path "lib/*" app.jar
```

When wanting to analyze a broader dependency graph, ensure the class path/module path includes the relevant artifacts. Recursive analysis cannot automatically discover libraries outside the provided dependency universe.

### 5.4. Multi-release JAR

A multi-release JAR can contain different class implementations under `META-INF/versions/N`. When analyzing such a JAR, specify the Java version to inspect:

```bash
jdeps --jdk-internals --multi-release 17 library.jar
```

`--multi-release` takes a version integer of 9 or higher, or `base`. Choose the version matching the runtime target. If a library supports multiple runtimes, inspect the versions the project declares it supports rather than only inspecting base entries.

### 5.5. Analyzing public API signatures only

`--api-only` restricts analysis to API signatures, such as field types, parameter types, return types, and checked exception types of public/protected members in public classes:

```bash
jdeps --jdk-internals --api-only library.jar
```

This mode is useful for checking whether a library exposes an internal type in its public API. However, it is **not a full scan**: internal APIs used inside method bodies or implementation details may not appear. When checking all code, run `--jdk-internals` without `--api-only`.

### 5.6. Showing general class-level dependencies

If you need to inspect general class dependencies, not just internal APIs:

```bash
jdeps -verbose:class -filter:none application.jar
```

`-verbose:class` shows class-level dependencies. `-filter:none` disables default filters for dependencies within the same archive/package. This is a different mode from `--jdk-internals`.

### 5.7. Other module graph options

| Option | Effect |
| --- | --- |
| `--list-deps` | Lists module dependencies and package names of JDK internal APIs if present |
| `--list-reduced-deps` | Lists module dependencies after removing inferred read edges |
| `--print-module-deps` | Prints comma-separated module list, usable for `jlink --add-modules` |
| `--check` | Analyzes dependency/readability graph of specified modules |
| `--dot-output dir` | Exports dependency graph in DOT format |
| `--missing-deps` | Finds missing dependencies |

These options serve general dependency/module graph analysis. Do not confuse them with `--jdk-internals`; each option answers a different question.

## 6. Reading results and prioritizing remediation

Not every finding carries the same risk. Classify by:

1. Which internal API is used?
2. Which class references it?
3. Does that class belong to the application or a third-party library?
4. Is the API used in a public/protected signature or only in the implementation?
5. Is the API still present in the target JDK?
6. Is the package/module exported/opened in the target runtime?
7. Is there a standard replacement matching the exact semantics?
8. Are there runtime-only paths that jdeps cannot see?

### 6.1. Finding the owner of a dependency

If the report indicates `vendor-library.jar -> sun.internal.SomeType`, locate the specific library class and identify the dependency version. Often the best solution is upgrading to a version that removed the internal API or switching to an actively maintained library alternative.

If the class belongs to the application's source code, find the import/reference in source, fix it directly, and add a regression test.

### 6.2. Prioritizing by impact scope

| Priority | Situation | Action |
| --- | --- | --- |
| High | Internal API removed or inaccessible in target JDK | Replace/upgrade before release |
| High | Internal API appears in public library signature | Remove from public contract |
| High | Deep reflection blocked by strong encapsulation | Upgrade library or move to a supported extension point |
| Medium | API still accessible but unsupported/deprecated for removal | Plan migration and test target releases |
| Medium | Indirect dependency from third-party JAR | Upgrade version or replace library |
| Needs verification | Finding may be a documented JDK-specific extension | Read docs and confirm support status |

A finding still needs attention even if the application currently runs. Do not wait until the API is deleted to start migration.

## 7. What limitations does jdeps have?

### 7.1. Reflection is not fully detected

Example:

```java
Class<?> type = Class.forName("sun.misc.Unsafe");
```

A class name string does not necessarily create a static class dependency like a direct type reference. Oracle's migration guide notes that jdeps is a static analysis tool and does not warn when code uses reflection to invoke internal APIs.

Cases that can be missed:

- `Class.forName` with String class names.
- Reflection via `Method`/`Field` and member names constructed at runtime.
- Package/class names read from configuration or a database.
- Bytecode generated or transformed after jdeps runs.
- Native/JNI code accessing JVM implementation details.
- Classes loaded from plugins or directories absent from input/classpath/module path.

### 7.2. Does not replace runtime tests

After running jdeps, you still need to:

- Run integration tests on the target JDK.
- Exercise startup, shutdown, serialization, reflection, and framework initialization code paths.
- Check for `InaccessibleObjectException`, `IllegalAccessError`, and linkage errors.
- Check plugins, agents, instrumentation, and runtime dependencies.
- Verify the real environment uses the same driver/library versions as the test environment.

### 7.3. Not a security scanner

`jdeps` does not audit all security vulnerabilities, evaluate cryptographic strength, or detect every deserialization, SQL injection, or dependency vulnerability risk. It focuses on bytecode and module dependency relationships.

### 7.4. Cannot scan dependencies not provided

If a JAR only appears in a container image or plugin directory and is not supplied in input/classpath/module path, jdeps cannot analyze classes inside that JAR. Build an inventory of runtime artifacts from packaging/deployment configuration to ensure coverage.

### 7.5. Output depends on the JDK version running jdeps

The internal API list, module graph, and API status change across JDKs. Run jdeps from the JDK your application targets or use the exact target JDK in your migration pipeline. Record `jdeps --version` in reports so results are reproducible.

## 8. Strong encapsulation in modern JDKs

The Java module system was introduced in JDK 9. Encapsulation was tightened across releases. Starting with **JDK 17**, the JDK strongly encapsulates internal elements; reflective access to non-public fields/methods in `java.*` packages is no longer permitted by default and can throw `InaccessibleObjectException`.

### 8.1. --illegal-access is obsolete

`--illegal-access` was a transitional option in JDK 9–16 to control illegal reflective access. In JDK 17, this option is **obsolete and no longer opens access**; using it only produces a warning and does not fix errors.

Do not use as a solution:

```bash
java --illegal-access=permit -jar application.jar
```

Instead, remove internal dependencies, or if a compatibility workaround is truly needed, export/open only the exact required packages for a limited time.

### 8.2. --add-exports is for accessing public types/members

Syntax:

```bash
java --add-exports source.module/package=target.module -jar application.jar
```

Example for a classpath application:

```bash
java --add-exports java.management/sun.management=ALL-UNNAMED -jar application.jar
```

`--add-exports` allows the target module to access public types/members of the specified package in the source module. It can also be used at compile time. This is explicitly scoped access, but it **does not turn an internal API into a supported API**.

### 8.3. --add-opens is for deep reflection

Syntax:

```bash
java --add-opens source.module/package=target.module -jar application.jar
```

Example:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar application.jar
```

`--add-opens` opens a package for deep reflection into non-public members at runtime. It is not the same as `--add-exports` and does not replace compile-time exports.

Specify only the exact package/target that a dependency actually needs. Avoid opening broad sets of packages to `ALL-UNNAMED` without a clear reason.

### 8.4. Workarounds are no substitute for migration

If `--add-exports` or `--add-opens` must be used to keep an old dependency working:

1. Document which library/version needs the access.
2. Identify the exact module/package and target module.
3. Grant only minimal permissions.
4. Track library versions that include a fix.
5. Remove the flag once the dependency is upgraded.
6. Run tests on the new JDK without workarounds to confirm migration.

Do not make flags permanent configuration just to hide jdeps findings.

## 9. Replacing internal APIs with standard APIs

There is no single replacement for every internal API. Choose based on the actual operation.

### 9.1. Memory access and atomic field access

`sun.misc.Unsafe` has memory-access methods historically used for offset-based access, atomic operations, and low-level memory manipulation. Modern standard alternatives include:

- `java.lang.invoke.VarHandle` for variable, field, array element access, and atomic/volatile access modes.
- `java.util.concurrent.atomic` for atomic variables/data structures with matching semantics.
- Foreign Function & Memory API for native/off-heap memory on JDK 22+.

Example using `VarHandle` for a volatile int field:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class Counter {
    private volatile int value;
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    Counter.class, "value", int.class);
        } catch (ReflectiveOperationException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    public int incrementAndGet() {
        return (int) VALUE.getAndAdd(this, 1) + 1;
    }
}
```

This is a Java 17+ example using standard APIs. Do not copy offset/unsafe logic verbatim into VarHandle without checking memory ordering, alignment, atomicity, and concurrency semantics.

### 9.2. Native/off-heap memory

The Foreign Function & Memory API was standardized in JDK 22. Modern concepts include `Arena`, `MemorySegment`, and `ValueLayout`. The API provides scope/lifetime and bounds for memory segments, reducing risks of manual pointer arithmetic.

Minimal example on JDK 22+:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class MemorySegmentDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment =
                    arena.allocate(ValueLayout.JAVA_INT);
            segment.set(ValueLayout.JAVA_INT, 0, 42);
            int value = segment.get(ValueLayout.JAVA_INT, 0);
            System.out.println("value=" + value);
        }
    }
}
```

Compile/run with JDK 22+:

```bash
javac MemorySegmentDemo.java
java MemorySegmentDemo
```

Stdout:

```text
value=42
```

The example illustrates allocation inside a native memory arena. The Foreign Function & Memory API is not an automatic drop-in replacement for every use of Unsafe; you must align layout, lifetime, alignment, access scope, and FFI requirements.

### 9.3. Choosing a replacement by purpose

When jdeps reports an internal API, look for a replacement by purpose: encoding, networking, reflection, concurrency, memory, file access, or class-file processing. Choose Java SE APIs or actively maintained libraries with public contracts.

Do not blindly swap every `sun.*` package for a `java.*` package with a similar name. Understand actual behavior, error handling, and performance requirements.

## 10. Migration workflow based on jdeps

A practical workflow:

1. **Build the artifact** exactly as the release will be shipped.
2. **Inventory runtime dependencies**: application JAR, library JARs, module path, plugins, and shaded/fat JARs.
3. **Run jdeps --jdk-internals** with complete dependency paths.
4. **Archive the report** along with JDK version and build identifier.
5. **Triage findings** by owner, API, module, and risk level.
6. **Upgrade third-party libraries** first if fixed versions exist.
7. **Replace references in source** with supported APIs if the dependency is application-owned.
8. **Re-run jdeps** on the new artifact.
9. **Run runtime tests** on the target JDK, especially code paths using reflection/plugins/native code.
10. **Remove add-exports/add-opens workarounds** once no longer needed.
11. **Add the check to CI** to catch new internal dependencies before release.

### 10.1. Scanning application and library artifacts

```bash
jdeps --jdk-internals --class-path "lib/*" build/application.jar
jdeps --jdk-internals --recursive --class-path "lib/*" build/application.jar
```

The first command analyzes the input and specified class path. The second expands traversal across runtime dependencies. Depending on the project, add module path, multi-release version, or plugin directories.

### 10.2. Reporting separately on a library's public API

If publishing a library for third-party consumption, inspect public/protected signatures:

```bash
jdeps --jdk-internals --api-only build/libs/library.jar
```

Findings in API signatures are especially important because they expose internal types in the contract consumers see. This is a supplementary check; still run a full scan to locate internal APIs in implementations.

### 10.3. Exit code 0 does not mean a clean report

In the JDK 24.0.2 test for this article, jdeps found `sun.misc.Unsafe` yet exited with `exitCode=0`. That means the analysis command executed successfully; it **does not mean the report has no findings**.

CI must inspect report contents per project policy. You can archive the report as an artifact, compare against a reviewed allowlist, or use a separate script step to decide whether to block the build. Do not check jdeps's exit code alone.

### 10.4. Managing a controlled allowlist

If an internal dependency cannot be replaced immediately, an allowlist entry should document:

- Artifact name and version.
- Reported class and internal API.
- Responsible owner.
- Reason for existence and risk acceptance level.
- Currently supported JDK version.
- Plan and criteria for removing the exception.

Do not allow overly broad package wildcard entries in allowlists. A new finding in the same package could be a different dependency needing review.

## 11. Complete Java 17+ program: invoking jdeps via ToolProvider

Besides the command line, the JDK provides `ToolProvider` to invoke certain JDK tools from Java. Module `jdk.jdeps` provides the tool provider named `jdeps`.

The example below has two source files:

- `demo/UnsafeConsumer.java`: a test class intentionally referencing a JDK internal API so jdeps produces a finding.
- `JdepsRunner.java`: locates ToolProvider, invokes `jdeps --jdk-internals`, and prints the report.

**Only the UnsafeConsumer class is an analysis specimen.** Do not use `Unsafe` in production applications.

### 11.1. File demo/UnsafeConsumer.java

```java
package demo;

public final class UnsafeConsumer {
    public static String referencedClassName() {
        return sun.misc.Unsafe.class.getName();
    }
}
```

The code intentionally references `sun.misc.Unsafe`. When compiled with a modern JDK, the compiler may warn that this is a proprietary internal API. Calling `Unsafe.class.getName()` merely creates a static type reference for jdeps to detect; no memory-access methods are invoked.

### 11.2. File JdepsRunner.java

```java
import java.io.PrintWriter;
import java.io.StringWriter;
import java.util.spi.ToolProvider;

public class JdepsRunner {
    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Pass one class or JAR path");
        }

        ToolProvider jdeps = ToolProvider.findFirst("jdeps")
                .orElseThrow(() -> new IllegalStateException(
                        "The jdeps tool is not present in this JDK"));

        StringWriter buffer = new StringWriter();

        int exitCode = jdeps.run(
                new PrintWriter(buffer, true),
                new PrintWriter(System.err, true),
                "--jdk-internals",
                args[0]);

        System.out.print(buffer);
        System.out.println("jdepsExitCode=" + exitCode);

        if (exitCode != 0) {
            System.exit(exitCode);
        }
    }
}
```

`ToolProvider.findFirst("jdeps")` locates the tool provider. `ToolProvider.run` takes output/error writers followed by command-line-style arguments. The return value is the tool's exit code.

The `jdeps` ToolProvider API has been provided via module `jdk.jdeps` since JDK 9. This example runs on JDK 17+ with the tool module present.

### 11.3. Compiling and packaging the JAR

From the directory containing `src`:

```bash
javac -d out src/demo/UnsafeConsumer.java
javac -d out src/JdepsRunner.java
jar --create --file out/sample.jar -C out demo
```

The compiler may print a warning similar to:

```text
UnsafeConsumer.java:4: warning: Unsafe is internal proprietary API
    return sun.misc.Unsafe.class.getName();
                   ^
1 warning
```

Warning text and source lines can vary across JDK/compiler versions. What matters is that the class file is produced successfully for further analysis.

### 11.4. Running the analysis program

```bash
java -cp out JdepsRunner out/sample.jar
```

Verified stdout on OpenJDK 24.0.2:

```text
sample.jar -> jdk.unsupported
   demo.UnsafeConsumer -> sun.misc.Unsafe JDK internal API (jdk.unsupported)

Warning: JDK internal APIs are unsupported and private to JDK implementation
that are subject to be removed or changed incompatibly and could break your application.
Please modify code to eliminate dependence on any JDK internal APIs.

For the most recent update on JDK internal API replacements, please check:
https://wiki.openjdk.org/display/JDK8/Java+Dependency+Analysis+Tool

JDK Internal API                         Suggested Replacement
----------------                         ---------------------
sun.misc.Unsafe                          See https://openjdk.org/jeps/260
jdepsExitCode=0
```

Output may vary slightly on other JDK versions, especially the suggested replacement table and warning wording. The main finding line is:

```text
demo.UnsafeConsumer -> sun.misc.Unsafe JDK internal API (jdk.unsupported)
```

**Note on exit code:** `jdepsExitCode=0` appears even though the report has a finding. CI must read/evaluate the report rather than treating exit code 0 as “no internal API dependencies”.

### 11.5. If ToolProvider is not found

If `ToolProvider.findFirst("jdeps")` does not find the tool, check:

- You are using a full JDK rather than a stripped-down runtime image missing tools/modules.
- Module `jdk.jdeps` is present in the runtime image.
- The application runs with the appropriate module configuration.
- The JDK path selected in CI/IDE matches what is expected.

In a custom runtime image built with `jlink`, module `jdk.jdeps` may need to be included if running ToolProvider inside the image. If only scanning build artifacts, invoke the `jdeps` binary from a full JDK in the build pipeline.

## 12. Common mistakes

### Mistake 1. Scanning only source code

`jdeps` analyzes bytecode. **Fix:** build class files/JARs first before running.

### Mistake 2. Scanning only the application JAR

A dependency may be the sole source of an internal API. **Fix:** provide the complete runtime class path/module path and scan libraries.

### Mistake 3. Forgetting multi-release JARs

Versioned classes in `META-INF/versions` may use different APIs than base entries. **Fix:** use `--multi-release` with the runtime target.

### Mistake 4. Using --api-only for a full scan

This option only inspects API signatures. **Fix:** omit `--api-only` when all implementation code must be checked.

### Mistake 5. Assuming jdeps detects all reflection

Static analyzers cannot deduce all class/member names constructed at runtime. **Fix:** supplement with runtime tests, code/config reviews, and reflection checks.

### Mistake 6. Using --illegal-access=permit on JDK 17+

This option is obsolete and does not restore access. **Fix:** migrate dependencies; use add-exports/add-opens only for specific, temporary workarounds.

### Mistake 7. Confusing --add-exports with --add-opens

One allows accessing public types/members in a package; the other opens deep reflection into non-public members. **Fix:** choose the right permission for the access type.

### Mistake 8. Thinking an exported API is supported

An internal API may still be accessible yet unsupported. **Fix:** read the contract and API status, don't just test compilation.

### Mistake 9. Assuming all com.sun.* packages are internal

Some APIs are separately documented. **Fix:** rely on jdeps output and official docs rather than package prefix heuristics.

### Mistake 10. Reading only the warning without identifying the owner

A finding may originate from a third-party JAR. **Fix:** locate the class/archive owning the dependency and its version.

### Mistake 11. Treating suggested replacements as auto-fixes

Replacements may not match the application's exact semantics. **Fix:** verify operation, memory ordering, error handling, and lifecycle.

### Mistake 12. Using Unsafe because it is still in the JDK

Some methods are deprecated for removal and produce runtime warnings. **Fix:** migrate to VarHandle/FFM or an API suited to the actual functionality.

### Mistake 13. Scanning against only one JDK version

Internal API sets/module graphs vary by JDK. **Fix:** run the tool from the target JDK and record its version in the report.

### Mistake 14. Trusting exit code 0 to mean no findings

The tool can succeed and still print internal dependencies. **Fix:** inspect report contents per policy.

### Mistake 15. Ignoring missing dependencies

If dependencies are unresolved, the report may be incomplete. **Fix:** supply the right classpath/module path; resolve missing dependencies before drawing conclusions.

### Mistake 16. Using --ignore-missing-deps to make the report look clean

This option hides missing dependencies rather than fixing them. **Fix:** use only with a clear reason; do not use on initial coverage checks.

### Mistake 17. Using class path for a modular app without checking module path

This can miss dependencies or produce the wrong graph. **Fix:** supply proper module path and module roots.

### Mistake 18. Running jdeps on an old artifact

The report does not reflect recently fixed code or upgraded dependencies. **Fix:** run on the fresh artifact after building.

### Mistake 19. Skipping runtime reflection tests after a clean jdeps run

Reflection-only internal access may not show up in the report. **Fix:** test reflection code paths on the target JDK without broad flags.

### Mistake 20. Keeping add-opens/add-exports forever

Workarounds hide dependencies and expand access surface. **Fix:** assign an owner/deadline, upgrade libraries, and remove flags when migration completes.

### Mistake 21. Thinking jdeps is a security vulnerability scanner

The tool only analyzes dependency graphs and internal APIs. **Fix:** use dedicated security checks for dependency CVEs, secrets, cryptography, and runtime threats.

### Mistake 22. Failing to scan plugins and generated classes

Artifacts loaded after startup can also contain internal dependencies. **Fix:** inventory all deployed classes/JARs, including plugins and generated code.

## 13. Practice exercises and answers

**Exercise 1.** What is `jdeps` used for?  
**Answer:** Analyzing class/package/module dependencies in Java class files, directories, and JARs.

**Exercise 2.** Which command finds JDK internal API dependencies?  
**Answer:** `jdeps --jdk-internals application.jar`.

**Exercise 3.** At what level does `--jdk-internals` report dependencies?  
**Answer:** Class-level dependencies on JDK internal APIs.

**Exercise 4.** Does jdeps directly read uncompiled `.java` source files?  
**Answer:** The normal workflow requires built class files/JARs.

**Exercise 5.** Why must dependency JARs be placed on the class path?  
**Answer:** So jdeps can resolve and analyze classes in the runtime dependency set, including third-party libraries.

**Exercise 6.** When is `--module-path` used?  
**Answer:** When analyzing applications/modules resolved via the module path.

**Exercise 7.** What does `--multi-release 17` mean?  
**Answer:** Selects version 17 when analyzing a multi-release JAR.

**Exercise 8.** What part does `--api-only` analyze?  
**Answer:** API signatures of public/protected members in public classes; not a full implementation scan.

**Exercise 9.** Does jdeps detect all reflection calls?  
**Answer:** No. Reflection or dynamically constructed class names may not appear as static dependencies.

**Exercise 10.** What did JDK 17 change regarding strong encapsulation?  
**Answer:** Internal elements are strongly encapsulated; reflective access to non-public members in `java.*` packages is no longer allowed by default.

**Exercise 11.** Does `--illegal-access=permit` bypass strong encapsulation on JDK 17?  
**Answer:** No. This option is obsolete and no longer grants access.

**Exercise 12.** How does `--add-exports` differ from `--add-opens`?  
**Answer:** add-exports permits access to public types/members in a package; add-opens permits deep reflection into non-public members.

**Exercise 13.** Does a `sun.misc.Unsafe` finding mean the code already cannot run?  
**Answer:** Not necessarily. The class may still be accessible in modern JDKs but unsupported; memory-access methods are deprecated for removal and emit runtime warnings starting in JDK 24.

**Exercise 14.** Which standard APIs replace many memory-access use cases of Unsafe?  
**Answer:** VarHandle for variable/field/array access; Foreign Function & Memory API for native/off-heap memory on JDK 22+.

**Exercise 15.** Does `jdepsExitCode=0` prove the report has no findings?  
**Answer:** No. It may simply indicate the analysis command succeeded; the report must be read.

**Exercise 16.** Which tool is dedicated to scanning deprecated APIs?  
**Answer:** `jdeprscan`.

**Exercise 17.** Can you conclude every `com.sun.*` package is internal solely from the package name?  
**Answer:** No. You must check API documentation and support status.

**Exercise 18.** Why is running the target JDK's jdeps useful?  
**Answer:** Results are checked against the internal API inventory/module graph of the exact JDK version the application targets.

**Exercise 19.** Does jdeps replace runtime integration tests?  
**Answer:** No. Runtime tests are needed to catch reflection, dynamic loading, native access, and behavior differences.

**Exercise 20.** A third-party library produces a finding; how should it be handled?  
**Answer:** Identify owner/version, check for a fixed release, upgrade or replace the library; if not yet possible, record an exception with an owner and deadline.

## 14. Checklist when using jdeps in a project

- [ ] Identified target JDK runtime and recorded exact version.
- [ ] Used the `jdeps` binary belonging to the target JDK or an explicitly chosen JDK.
- [ ] Built the latest artifact before scanning.
- [ ] Scanned app JAR, class directories, and deployed libraries.
- [ ] Provided full class path if using classpath dependencies.
- [ ] Provided module path/root modules for modular applications.
- [ ] Used `--jdk-internals` to locate JDK internal API references.
- [ ] Used `--multi-release` matching target when analyzing multi-release JARs.
- [ ] Used `--api-only` only as a supplementary public API check.
- [ ] Checked missing dependencies and avoided hiding them with ignore options.
- [ ] Read every finding and identified the owning class/archive.
- [ ] Distinguished internal APIs from deprecated public APIs.
- [ ] Did not treat package prefix as the sole criterion.
- [ ] Did not treat exit code 0 as a clean report.
- [ ] Archived report, JDK version, and artifact/build identifier.
- [ ] Upgraded third-party dependencies that removed internal APIs.
- [ ] Replaced internal references with appropriate supported Java SE/JDK APIs.
- [ ] Did not use `--illegal-access` as a workaround on JDK 17+.
- [ ] Scoped add-exports/add-opens tightly with a removal plan.
- [ ] Added runtime tests for reflection, plugins, native code, and generated classes.
- [ ] Re-ran jdeps after every dependency/source change.
- [ ] Configured CI review/gating based on finding contents, not exit status alone.

## 15. Official documentation and current reference sources

1. [Oracle JDK 26 — The jdeps Command: options, --jdk-internals, class path, module path, multi-release JAR, and module analysis](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
2. [Oracle JDK 26 Migration Guide — Strong Encapsulation, --add-exports, --add-opens, and --illegal-access](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html)
3. [Oracle JDK 26 Migration Guide — Plan for Removal of sun.misc.Unsafe](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html)
4. [Oracle Java SE 26 — Module jdk.jdeps: ToolProvider for jdeps/javap](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jdeps/module-summary.html)
5. [Oracle Java SE 26 — VarHandle API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VarHandle.html)
6. [Oracle Java SE 26 — MemorySegment API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/MemorySegment.html)
7. [Oracle JDK 23 Release Notes — JEP 471: Deprecate memory-access methods in sun.misc.Unsafe for removal](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
8. [Oracle JDK 24 Release Notes — JEP 498: Warn upon use of memory-access methods in sun.misc.Unsafe](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html)
9. [OpenJDK JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
10. [OpenJDK JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471)
11. [OpenJDK JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498)

**Remember:** Use `jdeps --jdk-internals` to find class-level dependencies on JDK internal APIs. Scan the right artifacts and dependency paths, read findings to identify owners, then replace with supported APIs or upgrade libraries. jdeps does not fully detect reflection/dynamic loading; therefore runtime testing on the target JDK is still mandatory. Strong encapsulation since JDK 17 makes internal access an immediate practical risk; `--illegal-access` is obsolete. `--add-exports`/`--add-opens` workarounds should be narrow and temporary. **A report with findings can still have exit code 0** — inspect report contents rather than treating exit code as a clean verdict.
