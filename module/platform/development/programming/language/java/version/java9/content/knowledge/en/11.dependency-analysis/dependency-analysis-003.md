# Detecting Internal API Usage with --jdk-internals

Java provides public APIs with documented compatibility contracts. Alongside them, the JDK also contains internal classes and packages that serve runtime implementation needs. These internal APIs may change or be removed between JDK releases, so applications depending on them risk breaking when upgrading Java.

The **jdeps** tool included with the JDK provides the **--jdk-internals** option to find class-level dependencies on JDK internal APIs in class files, bytecode directories, or JARs. This is a useful check when upgrading the JDK, migrating an application to JPMS, or auditing third-party dependencies.

This option analyzes compiled bytecode. It is not a flag for **javac** or **java**, does not modify source code automatically, and does not block a program from using internal APIs. Its results should be used to locate dependencies, assess risk, and replace them with appropriate public APIs.

## 1. What Is a JDK Internal API?

Internal APIs are classes, interfaces, methods, or packages that belong to the JDK's implementation details and are not guaranteed as stable public APIs for external applications.

Package names commonly encountered in legacy code include:

- **sun.***, for example **sun.misc.Unsafe**.
- **com.sun.*** in certain internal implementation packages.
- **jdk.internal.***, containing many internal components of the runtime and JDK modules.

Do not draw conclusions solely from a package prefix. Some packages named **com.sun** are provided as officially documented platform APIs, such as **com.sun.net.httpserver** in the **jdk.httpserver** module. Rely on **jdeps --jdk-internals** analysis and JDK documentation to determine whether a specific API is an internal API.

The key distinction is the support contract:

| API Category | Usage Contract |
|---|---|
| Documented Java SE API | Has a specification/API documentation and version compatibility policy |
| Separately documented JDK extension API | May have its own support scope; check the module/vendor documentation |
| JDK internal API | Implementation detail; may be renamed, change behavior, be encapsulated, or be removed with no compatibility guarantee for applications |

Just because an internal API is currently still accessible does not mean an application should depend on it. For example, **sun.misc.Unsafe** is retained for certain critical compatibility needs through the **jdk.unsupported** module, yet **jdeps** still identifies it as a JDK internal API.

## 2. Which Tool Provides the --jdk-internals Option?

**--jdk-internals** is an option of the JDK's **jdeps** dependency analysis tool. It finds class-level dependencies on JDK internal APIs and shows the module containing the referenced API.

Basic command:

~~~bash
jdeps --jdk-internals path/to/application.jar
~~~

The target input can be:

- A **.class** file.
- A directory containing compiled class files.
- A JAR file.

Example scanning a bytecode directory:

~~~bash
jdeps --jdk-internals out/
~~~

Example scanning a JAR:

~~~bash
jdeps --jdk-internals application.jar
~~~

You can check the tool version:

~~~bash
jdeps --version
~~~

Use **jdeps** from the target JDK or a newer JDK supported by the project. Results depend on the JDK version and the set of system modules the tool uses to identify internal APIs.

Do not confuse the following commands:

| Command/tool | Role |
|---|---|
| **javac** | Compiles Java source code into bytecode |
| **java** | Launches the application |
| **jdeps --jdk-internals** | Analyzes bytecode to find dependencies on JDK internal APIs |
| **jdeprscan** | Scans for usage of deprecated APIs against a JDK version database |

**--jdk-internals** is not an option for running an application and does not grant access to internal packages.

## 3. How to Read the Analysis Output

When an internal API is found, **jdeps** typically displays the source module, the dependent class, the API name, and the JDK module that owns that API.

Example output verified on JDK 24.0.2:

~~~text
legacy-allocator.jar -> jdk.unsupported
   legacy.LegacyAllocator -> sun.misc.Unsafe JDK internal API (jdk.unsupported)

Warning: JDK internal APIs are unsupported and private to JDK implementation that are
subject to be removed or changed incompatibly and could break your application.

JDK Internal API                         Suggested Replacement
----------------                         ---------------------
sun.misc.Unsafe                          See https://openjdk.org/jeps/260
~~~

How to read it:

- **legacy-allocator.jar** is the artifact being analyzed.
- **legacy.LegacyAllocator** is the application class holding the reference.
- **sun.misc.Unsafe** is the internal API being used.
- **jdk.unsupported** is the JDK module containing this API.
- **Suggested Replacement** provides a reference direction if the JDK has a proposed replacement.

This output helps trace from an internal API back to the class or dependency using it. If the class belongs to a third-party library, identify the library version and look for an updated release that has removed the dependency.

The replacement table is not an automated code-migration tool. Some APIs have concrete suggestions while some cases only point to overview documentation; the development team still needs to choose a replacement design matching the behavior the application actually needs.

## 4. Complete Example: Scanning a JAR That Uses sun.misc.Unsafe

The following example simulates a legacy library using **sun.misc.Unsafe** to allocate an object without invoking a constructor. This relies on implementation details and should not be used in new application code.

Structure:

~~~text
project/
  src/
    legacy/
      LegacyAllocator.java
  out/
  legacy-allocator.jar
~~~

**File src/legacy/LegacyAllocator.java:**

~~~java
package legacy;

import sun.misc.Unsafe;

public final class LegacyAllocator {
    private static final Unsafe UNSAFE;

    static {
        try {
            var field = Unsafe.class.getDeclaredField("theUnsafe");
            field.setAccessible(true);
            UNSAFE = (Unsafe) field.get(null);
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    private LegacyAllocator() {
    }

    public static Object allocate(Class<?> type) throws InstantiationException {
        return UNSAFE.allocateInstance(type);
    }
}
~~~

Compile with JDK 17 or higher:

~~~bash
javac --release 17 -d out src/legacy/LegacyAllocator.java
~~~

The compiler may emit a warning that **Unsafe** is a proprietary/internal API and may be removed in a future release. This compiler warning is a helpful signal, though it does not replace scanning the complete artifacts and dependencies.

Package the JAR:

~~~bash
jar --create --file legacy-allocator.jar -C out .
~~~

Run the analysis:

~~~bash
jdeps --jdk-internals legacy-allocator.jar
~~~

The output will identify class **legacy.LegacyAllocator** as depending on **sun.misc.Unsafe** in module **jdk.unsupported**.

The example does not need to call the **allocate** method for jdeps to detect the dependency. As long as the bytecode contains a reference to the internal type, the tool can report it. This is static dependency analysis, not runtime behavior testing.

## 5. Scanning Directories, JARs, and Bundled Dependencies

In real projects, scanning only the main JAR can miss internal APIs inside dependent libraries. Include the dependencies to analyze on the classpath or module path so **jdeps** can resolve and inspect them.

Example when an application uses a library JAR:

~~~bash
jdeps --jdk-internals --class-path lib/dependency.jar application.jar
~~~

Multiple JARs can be specified in the classpath using the operating system's path separator: semicolon on Windows and colon on Linux/macOS.

If you want to analyze chained runtime dependencies as well, consider the **--recursive** option. Depending on the build layout, you may need to supply the full module path/classpath so the tool can locate dependencies. Check the output to confirm the right set of artifacts was analyzed.

A useful workflow:

1. Scan the output directory after compiling application modules.
2. Scan the packaged main JAR.
3. Scan direct and transitive libraries present at runtime.
4. Scan separately distributed plugins or extensions if they run within the same product.
5. Save results per target JDK version for comparison during upgrades.

Do not scan only the source directory. **jdeps** needs compiled bytecode to analyze class-level references.

## 6. Scanning Multi-Release JARs for the Right Version

A multi-release JAR can contain multiple versions of a class for different Java levels, typically under **META-INF/versions/**. The runtime selects the class matching the running Java version.

When analyzing this kind of JAR, specify the view to inspect with **--multi-release**:

~~~bash
jdeps --multi-release 17 --jdk-internals application.jar
~~~

The value is a Java version of 9 or higher, or **base**. The example above tells jdeps to analyze the multi-release content corresponding to Java 17.

If an artifact supports multiple runtime versions, check each relevant view. A class branch for Java 17 may differ from the branch for Java 21 or higher. Scanning one view does not automatically prove that all remaining branches avoid internal APIs.

## 7. Limitations of Static Analysis

**jdeps --jdk-internals** analyzes class-level dependencies in bytecode. It is very useful, but cannot observe every way a program may access an API.

Cases that may be missed include:

- Internal class names appearing only as strings in **Class.forName("...")**.
- Class names constructed dynamically from configuration or external data.
- Frameworks loading classes via reflection, plugin registries, or custom class loaders without direct bytecode references.
- JNI or native code accessing runtime components.
- Bytecode generated at runtime or loaded from sources outside the scanned artifact set.
- Dependencies or plugins omitted from the classpath/module path of the analysis run.

Therefore, output with no internal API lines only means the tool found no class-level dependencies in the supplied input set. It is not absolute proof that the entire system contains no dynamic access.

Combine the analysis with source searches for patterns such as **Class.forName**, **getDeclaredField**, **setAccessible**, **MethodHandles**, and plugin-loading mechanisms. These patterns are not errors by default, but should be checked to see whether internal names or members are being accessed dynamically.

## 8. From Detection to Replacing Internal APIs

When **jdeps** reports an internal API, do not replace it based solely on the class name. First identify the actual functionality the application is using.

Common replacement directions:

| Current need | Public API to consider |
|---|---|
| Field access with volatile/atomic operations or typed access | **java.lang.invoke.VarHandle** |
| Creating method handles or controlling lookup | **java.lang.invoke.MethodHandles** |
| Working with byte data regions | **java.nio.ByteBuffer** and buffer APIs |
| Accessing native memory and controlled native interop on modern JDKs | **java.lang.foreign** Foreign Function & Memory API |
| Allocating objects without calling a constructor | Redesign object lifecycle using constructors, factories, or supported deserialization APIs |

Not every capability of **Unsafe** has a one-to-one replacement API. For instance, if an application uses **allocateInstance** to bypass constructors, review why the design requires that behavior. You may need to switch to a factory, a suitable constructor, or a supported initialization/deserialization process.

Example using **VarHandle** for atomic field updates:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class Counter {
    private volatile int value;
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(Counter.class, "value", int.class);
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    public int increment() {
        return (int) VALUE.getAndAdd(this, 1) + 1;
    }

    public static void main(String[] args) {
        Counter counter = new Counter();
        System.out.println(counter.increment());
        System.out.println(counter.increment());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -d out Counter.java
java -cp out Counter
~~~

Output:

~~~text
1
2
~~~

This illustrates an example for atomic field access. **VarHandle** is not a drop-in replacement for all memory allocation or manipulation capabilities of **Unsafe**.

## 9. Strong Encapsulation on Modern JDKs

JPMS was introduced in Java 9. JEP 260 defined the strategy for encapsulating most internal APIs and pointed to replacements. JEP 403 reinforced strong encapsulation of JDK internals starting in Java 17.

Some important APIs may still be provided for compatibility reasons through modules like **jdk.unsupported**. This does not turn them into stable Java SE APIs. **sun.misc.Unsafe** is an example: it may still be reachable in some JDK configurations, yet **jdeps --jdk-internals** still flags it as an internal API.

When upgrading the JDK:

1. Re-run **jdeps --jdk-internals** on artifacts and dependencies.
2. Read compile/runtime warnings related to internal APIs.
3. Check the JEP or JDK documentation for the specific API and its replacement.
4. Upgrade third-party dependencies if the vendor has already eliminated the internal API.
5. Replace internal application code with suitable public APIs.
6. Re-run tests on the target JDK version and check reflection/dynamic loading flows separately.

Do not rely on module-opening flags to turn an internal API into a long-term supported API. **--add-exports** or **--add-opens** may alter access permissions in some situations, but they create no compatibility commitment for JDK implementation details.

## 10. Integrating into Build and CI Workflows

Include an internal API scanning step in post-compile/package artifact checks, especially before upgrading JDK versions or publishing a library reused across multiple applications.

A pipeline can proceed as follows:

~~~text
Compile
   |
   v
Package application and dependencies
   |
   v
Run jdeps --jdk-internals
   |
   v
Review reported classes and dependencies
   |
   v
Replace or update dependencies
   |
   v
Run tests on target JDK
~~~

Minimal example commands:

~~~bash
javac --release 17 -d out src/example/Main.java
jar --create --file application.jar -C out .
jdeps --jdk-internals application.jar
~~~

If the project has external libraries, add the classpath/module path matching the runtime configuration. In CI, save the report so the development team can track newly introduced APIs after each dependency update.

**jdeps** is a diagnostic tool; the command itself does not rewrite code and is not a complete policy enforcement mechanism. If you want the pipeline to fail when internal APIs are detected, build an intentional output-checking step, handle exit codes properly, and distinguish warnings from tool execution errors.

You can manage a temporary exception list for dependencies that cannot yet be upgraded, but each exception should have an owner, reason, dependency version, impact scope, and review date. Do not ignore the entire report simply because one legacy library cannot be replaced immediately.

## 11. Common Errors and Misconceptions

| Symptom | Cause | Resolution |
|---|---|---|
| **jdeps** cannot find dependent classes | Missing classpath or module path during analysis | Provide the appropriate dependency paths and re-run |
| Scanning source produces no results | jdeps analyzes compiled classes/JARs | Compile first, then scan the output directory or artifact |
| javac emits warnings while the jdeps report differs | Compiler warnings and bytecode analysis have different scopes | Inspect both compile output and the jdeps report |
| **sun.misc.Unsafe** still runs, yet jdeps reports an internal API | Some internal APIs remain for compatibility | Treat this as a dependency to address, not as an implicit stability guarantee |
| No report, yet the application still uses internal reflection | Dynamic references do not appear as class-level dependencies | Audit reflection, configuration, plugins, and native code |
| Multi-release JAR yields varying results | Each Java version can select a different class implementation | Specify **--multi-release** for each target runtime |
| Trying to filter by package with **-p** simultaneously | **--jdk-internals** cannot be combined with certain filters such as **-p**, **-e**, **-s** | Run analyses separately or filter the report in a post-processing step |
| Assuming jdeps replaces APIs automatically | The tool only reports dependencies and suggestions | Evaluate the required behavior and refactor/upgrade dependencies |

## 12. Pre-Release Checklist

- [ ] Ran **jdeps --jdk-internals** on compiled class directories or built JARs.
- [ ] Included runtime dependencies to inspect on the classpath/module path.
- [ ] Scanned separately distributed plugins or extensions.
- [ ] Selected the right **--multi-release** view if the artifact is a multi-release JAR.
- [ ] Identified the specific class and JDK module containing each reported internal API.
- [ ] Distinguished internal APIs from public APIs with easily confused package names.
- [ ] Audited dynamic access paths via reflection, class loading, and native code.
- [ ] Found a public replacement or a fixed dependency version.
- [ ] Tested on the target JDK rather than relying solely on successful compilation.
- [ ] Documented remaining exceptions and a plan to eliminate those dependencies.

## 13. References

- [Java SE 25 — jdeps tool reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html)
- [JEP 260 — Encapsulate Most Internal APIs](https://openjdk.org/jeps/260)
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
- [Java SE 25 API — VarHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [Java SE 25 API — MethodHandles](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html)
- [Java SE 25 API — Foreign Function & Memory API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/package-summary.html)
