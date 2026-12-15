# Rules for Compiling and Running Preview Features Within the Same JDK Version; Distinguishing from Incubator

## 1. Scope and Objectives

When upgrading a project that previously experimented with features in Java 22, you must re-check the status of each feature in the target JDK. A feature that was once in preview may have become permanent; an incubator API may still need to be added to the module graph.

This lesson presents the rules that remain applicable in modern Java: choosing the right compiler and runtime, enabling preview at the right stages, identifying preview-dependent class files, and using incubator modules. Current executable examples use JDK 27; commands containing version number 22 merely illustrate version rules when handling a Java 22 build.

In this lesson, **N is a Java feature version**, such as 22 or 27. It is the number passed to `--release N`, not a patch number or a JEP's preview count.

## 2. Preview and Incubator Solve Different Problems

Preview allows trying out a feature whose design and implementation are complete enough for evaluation, though not yet finalized for the long term. A preview feature can be a language feature, a JVM feature, or an API. Incubator delivers APIs still under development to users through separate JDK modules, such as `jdk.incubator.vector`.

Therefore, you cannot determine a feature's status solely by whether it is syntax or an API. `StructuredTaskScope` is a preview API in `java.util.concurrent`, whereas the Vector API resides in an incubator module.

| Criterion | Preview | Incubator, Illustrated by the Vector API |
| --- | --- | --- |
| How to identify | Documentation/JEP and preview label of the version in use | Module and package `jdk.incubator.vector`, incubating label |
| Allow compiler to use feature | `--enable-preview` with the matching source level | Make the module available, typically via `--add-modules` |
| Allow runtime to use feature | `--enable-preview` for preview-dependent classes | Add the module to the resolved module graph at launch |
| Specific constraint | Preview-dependent classes are bound to the exact Java version | API/module may change; no long-term compatibility guarantee |
| Automatically require the other mechanism? | Does not automatically require `--add-modules` | Does not automatically require `--enable-preview` merely for being an incubator |

The specification distinguishes preview categories in [JLS §1.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-1.html#jls-1.5). The current incubator status of the Vector API is documented in [JDK 27 module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).

## 3. Check Current Status Before Keeping Old Flags

Do not enable preview for an entire project simply because it used preview in Java 22.

| Java 22-Related Feature | Status in Java 27 | Configuration Consequence |
| --- | --- | --- |
| Unnamed Variables and Patterns | Permanent since Java 22 | No preview needed just for this feature |
| Foreign Function & Memory API | Permanent API since Java 22 | No preview needed for FFM; native access permission is a separate concern |
| Stream Gatherers | Permanent API since Java 24 | No preview needed for Gatherers on JDK 27 |
| Scoped Values | Permanent API since Java 25 | No preview needed for Scoped Values on JDK 27 |
| Structured Concurrency | Still preview in JDK 27 | Preview configuration required if using this API |
| Vector API | Still incubator in JDK 27 | Must make module `jdk.incubator.vector` available |

Verification sources: [Java language changes history](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html), [java.lang.foreign](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/package-summary.html), [Gatherer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html), [ScopedValue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html), and [StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

This table indicates whether a feature requires preview in the target JDK. It does not claim that source code written against an old preview API will compile unchanged with the current API. When upgrading, still check API signatures and behavior.

## 4. Core Rule: Preview of N Must Use Compiler and Runtime N

For code using preview features of Java N:

1. Use `javac` from JDK N.
2. Compile with `--enable-preview --release N`, or `--enable-preview --source N`.
3. Use `java` of version N with `--enable-preview` to run preview-dependent classes.

General command form, where N must be replaced with a specific version number:

```text
javac --enable-preview --release N -d out App.java
java --enable-preview -cp out App
```

This rule is described in [Oracle's Preview Features guide](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html).

### 4.1. What Does “Same Version” Mean?

The compiler and runtime must belong to the same Java feature release that the preview belongs to. For example, Java 22 preview belongs to Java 22; Java 27 preview belongs to Java 27.

This rule does not require both tools to share the exact same patch update number. However, for build reproducibility and easier debugging, a project may intentionally pin both the JDK vendor and update version in its toolchain.

A JEP's preview round number also does not replace the Java version number. For instance, a feature introduced as “Seventh Preview” in JDK 27 still uses `--release 27`, not `--release 7`.

### 4.2. Newer JDKs Do Not Provide Preview Execution Modes for Older JDKs

| Artifact or Operation | Environment | Result Under Version Rules |
| --- | --- | --- |
| Java 22 preview-dependent class | Java 22, preview enabled | Satisfies version and preview conditions |
| Java 22 preview-dependent class | Java 22, preview disabled | Rejected when loading that class |
| Java 22 preview-dependent class | Java 27, preview enabled | Still rejected due to version mismatch |
| Compiling Java 22 preview | `javac` 27 with `--release 22 --enable-preview` | Not supported |
| Java 27 preview-dependent class | Java 27, preview enabled | Satisfies version and preview conditions |

“Satisfies conditions” here does not rule out independent failures such as missing libraries, incorrect module paths, or business logic bugs.

When moving from an older preview to a newer JDK, you must recompile the source code for the target JDK. Switching runtimes and adding flags does not convert old preview artifacts into new ones.

## 5. Current Preview Example: Structured Concurrency on JDK 27

The snippet uses the current JDK 27 preview API. It illustrates compiler/runtime configuration, not the API signature of the Java 22 preview.

File `PreviewDemo.java`:

```java
import java.util.concurrent.StructuredTaskScope;

public class PreviewDemo {
    public static void main(String[] args) throws Exception {
        try (var scope = StructuredTaskScope.open()) {
            var itemCost = scope.fork(() -> 120);
            var deliveryCost = scope.fork(() -> 15);

            scope.join();

            int total = itemCost.get() + deliveryCost.get();
            System.out.println(total);
        }
    }
}
```

With both `javac` and `java` from JDK 27:

```shell
javac --enable-preview --release 27 -Xlint:preview -encoding UTF-8 -d out-preview PreviewDemo.java
java --enable-preview -cp out-preview PreviewDemo
```

Expected business output:

```text
135
```

`-Xlint:preview` tells the compiler to report preview usage warnings/notes. It is a diagnostic option; the flag that permits using the feature is `--enable-preview`.

The example intentionally uses the familiar `public static void main(String[] args)` signature so that the part requiring preview is focused on the `StructuredTaskScope` API.

Variations to observe the mechanism:

- Omit `--enable-preview` from the compile command: the compiler rejects normal preview API references.
- Compile successfully but omit the flag from the run command: the runtime refuses to load the preview-dependent class.
- Keep the flag but run the artifact with a different Java version: the flag cannot overcome a version mismatch.

Rules for ordinary preview APIs and exceptions for certain reflective preview APIs are specified in [JLS §1.5.1](https://docs.oracle.com/javase/specs/jls/se27/html/jls-1.html#jls-1.5.1). Do not generalize that every preview-labeled API handles warnings identically; check the documentation of the API you use.

## 6. Why Do Preview Classes Fail to Run on Newer JDKs?

A class file stores its format version in two fields: `major_version` and `minor_version`. For the Java versions considered here, minor `65535` marks a preview-dependent class.

Java 22 example:

| Class File Type | Major | Minor |
| --- | --- | --- |
| Normal class targeting Java 22 | 66 | 0 |
| Java 22 preview-dependent class | 66 | 65535 |

A Java 22 JVM allows loading `66.65535` only when preview is enabled. Format details are specified in [JVMS Java 22 §4.1](https://docs.oracle.com/javase/specs/jvms/se22/html/jvms-4.html#jvms-4.1).

In Java 27, the major version is 71. A Java 27 JVM can accept `71.65535` when preview is enabled, but must not load classes marked as preview from an earlier version, such as `66.65535`. See [JVMS Java 27 §4.1](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.1).

You can inspect the example class with the tool from the same JDK:

```shell
javap -verbose -classpath out-preview PreviewDemo
```

In the output, locate the version fields. For the example class compiled with JDK 27 and depending on preview, the values to observe are:

```text
minor version: 65535
major version: 71
```

Not every class compiled during a `javac --enable-preview` run necessarily carries the preview marker. The flag permits the compiler to process preview features; whether a generated artifact carries the marker depends on the generated class and the marking rules.

A feature later becoming permanent also does not rewrite old bytecode. Old artifacts still carry the preview marker from the previous compilation and must be recompiled when moving to a new runtime.

## 7. Distinguishing --release, --source, and --target

These three options do not serve the same purpose:

| Option | Primary Role |
| --- | --- |
| `--source N` | Selects language rules at source level N |
| `--target N` | Selects the output class file format version |
| `--release N` | Selects language level, class file target, and corresponding platform API set for N |

For regular Java code that must target an earlier version supported by the compiler, `--release` prevents accidentally calling platform APIs newer than the target runtime.

The following example applies **only to non-preview code**:

```shell
javac --release 22 -d out-java22 App.java
```

A modern compiler that supports release 22 can compile normal code at that level. That does not mean it can compile Java 22 preview code.

The following command is invalid when `javac` belongs to JDK 27:

```shell
javac --enable-preview --release 22 App.java
```

Neither `--source 22` nor `--target 22` can bypass the per-version preview restriction. You also cannot combine `--release` with `--source` or `--target` in the same invocation.

Option roles and combination restrictions are documented in [JDK 27 javac documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html#standard-options). For Java 22 builds that must be reproduced, use [JDK 22's own javac](https://docs.oracle.com/en/java/javase/22/docs/specs/man/javac.html).

Note that `--release` governs platform APIs; it does not by itself guarantee that all third-party dependencies are compatible with the target runtime.

## 8. Incubator via the Vector API Example

### 8.1. Application Running on the Class Path

File `VectorDemo.java`:

```java
import jdk.incubator.vector.IntVector;

public class VectorDemo {
    public static void main(String[] args) {
        var species = IntVector.SPECIES_PREFERRED;

        var left = IntVector.broadcast(species, 3);
        var right = IntVector.broadcast(species, 4);

        var result = left.add(right);
        System.out.println(result.lane(0));
    }
}
```

With JDK 27 providing module `jdk.incubator.vector`:

```shell
javac --add-modules jdk.incubator.vector -d out-vector VectorDemo.java
java --add-modules jdk.incubator.vector -cp out-vector VectorDemo
```

The expected business value is `7`. The JDK may simultaneously print a notice about using an incubator module.

Here, `--add-modules` makes the module part of the resolved module graph. The example uses no preview language features or separate preview APIs, so `--enable-preview` is not needed.

The vector operations above are in the [JDK 27 IntVector API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html). The example focuses on module configuration; it is not a SIMD performance benchmark.

### 8.2. Present in the JDK Does Not Mean Added to the Module Graph

You can check whether the runtime contains the module with:

```shell
java --list-modules
```

Then look for `jdk.incubator.vector` in the list.

Distinguish two situations:

- The module is present in the runtime but not yet resolved for the application: configure the module graph.
- The module is absent from the runtime, such as a custom runtime that omitted it: adding `--add-modules` alone cannot create a missing module.

An `import` statement only lets source code reference type names. It does not replace module configuration.

### 8.3. JPMS Application with module-info.java

If the application is a named module, it can declare the dependency directly:

```java
module demo.vector {
    requires jdk.incubator.vector;
}
```

Illustrative source layout:

```text
src/
  demo.vector/
    module-info.java
    demo/
      vector/
        VectorDemo.java
```

In this case, add the following declaration to the top of the example's `VectorDemo.java`:

```java
package demo.vector;
```

Compile and run:

```shell
javac --module-source-path src -d out-module -m demo.vector
java --module-path out-module -m demo.vector/demo.vector.VectorDemo
```

Because root module `demo.vector` declares `requires jdk.incubator.vector`, the dependency is resolved through that declaration; you do not need to repeat `--add-modules jdk.incubator.vector` in this exact configuration.

Module paths, root modules, and `--add-modules` are described in [the java command documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) and [javac's module system configuration](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html#configuring-the-module-system).

## 9. When an Application Uses Both Preview and Incubator

An application may use Structured Concurrency to coordinate tasks while individual tasks use the Vector API. Then both the preview requirement and the module requirement must be satisfied.

File `MixedDemo.java`, using JDK 27 APIs:

```java
import java.util.concurrent.StructuredTaskScope;
import jdk.incubator.vector.IntVector;

public class MixedDemo {
    public static void main(String[] args) throws Exception {
        var species = IntVector.SPECIES_PREFERRED;

        try (var scope = StructuredTaskScope.open()) {
            var left = scope.fork(
                    () -> IntVector.broadcast(species, 3));
            var right = scope.fork(
                    () -> IntVector.broadcast(species, 4));

            scope.join();

            var total = left.get().add(right.get());
            System.out.println(total.lane(0));
        }
    }
}
```

With both compiler and runtime from JDK 27:

```shell
javac --enable-preview --source 27 --add-modules jdk.incubator.vector -d out-mixed MixedDemo.java
java --enable-preview --add-modules jdk.incubator.vector -cp out-mixed MixedDemo
```

This compile command uses `--source 27` to select the current preview source level matching the JDK 27 APIs in use. The expected business output is `7`.

| If Missing | Remaining Issue |
| --- | --- |
| Preview flag at compile time | Preview API references are rejected |
| Preview flag at runtime | Preview-dependent classes fail to load |
| Vector module at compile time | Type `IntVector` is unavailable for compilation |
| Vector module at runtime | Required module/API is unavailable to the application |
| Matching runtime version | Preview is still rejected even if other flags are present |

Do not enable both mechanisms across every application. Base configuration on the list of features and modules actually used.

## 10. Controlling Compiler, Test JVM, and Deployment Runtime

In real projects, “preview enabled” must be checked per process.

| Stage | What Must Align |
| --- | --- |
| Compiling main code | Compiler N, source level N, and preview flag if needed |
| Compiling test code | Matching compiler/source level; enable preview if test code references preview features or preview-dependent classes |
| Running tests | JVM N; enable preview if tests load preview-dependent classes |
| Running from IDE | Project JDK, language setting, and VM options of the run configuration |
| Running packaged app | Runtime N and required JVM/module options |
| Running in a container | JDK in build stage, Java in runtime stage, and modules present in the image |

A build tool may run on one JVM, use a different toolchain to compile, and spawn a separate JVM to run tests. A flag set for one process does not automatically propagate to all remaining processes.

When investigating failures, begin with:

```shell
javac --version
java --version
```

These two lines check only the tools found by the current shell. For IDEs, CI, or build toolchains, inspect the exact executable and version actually used by each step.

### 10.1. Checking Paths in PowerShell

On Windows, inspect discovered commands with:

```powershell
Get-Command javac -All | Select-Object Source
Get-Command java -All | Select-Object Source
```

To test with a specific JDK, invoke that installation's executables directly. The example below assumes JDK 27 is installed at the illustrative path:

```powershell
$previewJdkPath = 'C:\Java\jdk-27'

& "$previewJdkPath\bin\javac.exe" --version
& "$previewJdkPath\bin\java.exe" --version

& "$previewJdkPath\bin\javac.exe" --enable-preview --release 27 -d out-preview PreviewDemo.java
& "$previewJdkPath\bin\java.exe" --enable-preview -cp out-preview PreviewDemo
```

The variable above only selects a path for the example commands. Replace it with the actual JDK installation location.

### 10.2. Flag Placement at Launch

JVM options must appear before the class name or `-jar`:

```shell
java --enable-preview -cp out-preview PreviewDemo
java --enable-preview -jar app.jar
```

The second command assumes the JAR already has an appropriate main class and contains the classes to run.

In the following command, `--enable-preview` sits in the application argument position:

```shell
java -cp out-preview PreviewDemo --enable-preview
```

It does not enable preview for the JVM. Packaging classes into a JAR also does not alter their preview markers or version requirements.

## 11. Diagnosing Errors by Root Cause

Exact error messages vary across tool versions, but they should be classified as follows:

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Compiler reports preview is disabled | Missing `--enable-preview` | Enable it on the compiler command actually invoked |
| Compiler reports preview is only supported for current release | Enabling preview with a source level different from the compiler version | Use compiler N or update code to target JDK's preview/API |
| Runtime reports preview is not enabled | JVM loads a class with a preview marker without the flag | Add the flag to the right Java process |
| Runtime reports preview class belongs to another version | Preview artifact was built with a different Java version | Recompile for the target JDK |
| `UnsupportedClassVersionError` with major newer than runtime | Compiler/target is higher than the running Java | Align runtime and compilation target |
| Vector package is not in the module graph | Module exists in runtime but is not resolved | Use `--add-modules` or appropriate `requires` |
| `Module ... not found` | Runtime or module path lacks the required module | Check JDK/runtime image and module path |
| Build still uses old preview classes after upgrade | Stale output or old dependency is being reused | Rebuild artifacts from source and update matching dependencies |
| Build fails on warnings | A policy such as `-Werror` is active | Identify the warning category and configure warning policy intentionally |

`-Xlint:preview` reveals where preview features are used. Suppressing warnings does not replace enabling the feature, change the class file version, or create compatibility guarantees for the API.

Do not use access-opening flags such as `--add-exports` or `--add-opens` to fix missing-preview errors. They adjust module accessibility, not per-version preview rules.

When reproducing errors, use fresh output directories such as `out-preview`, `out-vector`, and `out-mixed` in this lesson. This avoids mistaking classes from a previous attempt for newly compiled artifacts.

## 12. Upgrading a Project That Used Preview Features in Java 22

Recommended practical workflow:

1. **Inventory feature usage:** separate language syntax, preview APIs, incubator modules, and third-party libraries.
2. **Choose the target JDK:** check the status and API of each feature in that exact version's documentation.
3. **Update source code:** adjust API signatures or call sites for the target JDK if they changed.
4. **Recompile:** build new artifacts with the chosen toolchain; do not reuse Java 22 preview classes.
5. **Align execution environments:** tests, IDEs, CI, and deployment environments need runtimes matching any preview features still in use.
6. **Minimize flags:** keep preview and incubator module flags strictly aligned with actual dependencies.
7. **Inspect final artifacts:** confirm class versions, dependencies, and launch configuration of the packaged application.

For example, a Java 22 project that previously used Scoped Values and the Vector API, now moving to JDK 27:

- Update the Scoped Values code to the current API and recompile. Scoped Values itself is permanent, so no preview flag is needed for this part alone.
- Code using the Vector API still requires the `jdk.incubator.vector` module.
- If the project adds or still uses current Structured Concurrency, keep the preview flag for compilation and any JVMs loading preview-dependent classes.
- If no other preview dependencies remain, drop the preview flag after re-verifying the entire build.

Record alongside the project configuration: the target JDK version, features still in preview, required incubator modules, and per-process options. This information lets the next upgrade start from the project's actual state.
