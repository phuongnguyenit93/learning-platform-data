# Do Not Reuse Preview Class Files from Another JDK Version

A class file compiled using a preview feature belongs strictly to the exact Java SE release that defined that preview. For instance, a preview class file produced by JDK 26 carries version `70.65535`; a Java 26 JVM loads this file only when preview is enabled, whereas a Java 27 JVM rejects it even when launched with `--enable-preview`. Java 27's `--enable-preview` flag enables Java 27 preview features only and does not unlock Java 26 preview class files.

In the `JAVA_VERSION_JAVA26` module, this rule is part of the upgrade and deployment workflow covering improvements to HTTP, pattern matching, structured concurrency, the Vector API, security, and JVM optimizations. Any dependency using preview or incubator features must be evaluated against its exact lifecycle and target runtime before entering deployment artifacts.

This rule applies to class files in the application, dependent libraries, plugins, annotation processors, and classes packaged inside JARs. When switching JDKs, identify dependencies containing preview class files, recompile from source using the exact target JDK, and test the entire runtime. If you want an artifact to run reliably across multiple JDKs, use finalized APIs and compile without preview enabled. [Java 26 JVMS, Section 4.1](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html) · [Java 26 JVMS, Section 1.5](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html) · [JEP 12 — Preview Features](https://openjdk.org/jeps/12).

## 1. Class file versions consist of major and minor

The Java compiler does not package Java source into `.class` files. It generates a class file containing a header, constant pool, fields, methods, bytecode, and metadata. Two version fields in the header tell the JVM the class file format version and the Java release the file depends on:

- `major_version`: the primary class file format version.
- `minor_version`: the minor version; for Java SE 12 and later, the value `65535` marks a class file as depending on preview features of the corresponding release.

Java 26 uses major version `70`. The table below highlights the key differences:

| Compilation source | Class file version | Meaning |
|---|---:|---|
| Java 26, no preview dependency | `70.0` | Standard Java 26 class file. |
| Java 26, preview dependency | `70.65535` | Class file using Java 26 preview features. |
| Java 27, no preview dependency | `71.0` | Standard Java 27 class file. |
| Java 27, preview dependency | `71.65535` | Class file using Java 27 preview features. |

For major versions 56 and above, valid minor versions are `0` or `65535`. JDK 26 supports class file major versions 45 through 70. A `70.65535` class file loads only on a Java 26 JVM with preview enabled. A Java 26 JVM will not load Java 25 preview class files; likewise, a Java 27 JVM will not load Java 26 preview class files. [JVMS 26 — The `ClassFile` Structure](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html).

## 2. Why are preview class files tied to a single release?

A preview feature has a complete design and implementation for developers to test, but is not yet committed as a stable API/language feature. Across releases, a feature may:

- Be modified and continue in preview.
- Be finalized as a standard feature.
- Be withdrawn or removed.

Consequently, bytecode or metadata generated against preview features of release N may no longer be compatible with release N+1. The JVM uses the major/minor version pair to detect this dependency instead of guessing whether the class file actually invokes a specific preview instruction.

The JVM enforces two conditions for preview class files of the current release:

1. The class file must belong to the JVM's exact release.
2. Preview features must be enabled at runtime.

Preview class files from any other release are rejected regardless of whether `--enable-preview` appears on the command line. This is a rule of the class file format and the JVM, not a setting specific to Maven, Gradle, or an IDE. [JVMS 26 — Restrictions on the Use of Preview Features](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html) · [Java 26 `ClassFileVersion`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassFileVersion.html).

Minor version `65535` is not a detector for whether bytecode contains a preview instruction. The compiler may need to mark a class file as depending on the release's preview features even when the class file uses no preview VM feature—for instance, when the class source uses a preview language feature. Therefore, you cannot omit the marker by assuming a class "looks like ordinary Java bytecode" or does not directly call a preview API.

### Preview is not a backward-compatibility mode

`--enable-preview` does not mean the JVM accepts all preview class files from earlier JDKs. It permits using preview features belonging strictly to the running release. The JVM has no option like `--enable-preview=25` to run Java 25 preview class files on Java 26.

| Runtime | `70.65535` class file from Java 26 | `71.65535` class file from Java 27 |
|---|---|---|
| Java 26, preview disabled | Rejected | Rejected |
| Java 26, preview enabled | Allowed to load | Rejected |
| Java 27, preview disabled | Rejected as preview from another release | Rejected because preview is disabled |
| Java 27, preview enabled | Rejected as preview from another release | Allowed to load |

Standard class files with minor version `0` follow different format compatibility rules. Newer JDKs normally support older major class file versions; however, loading a class file does not guarantee that the APIs the application calls still exist or behave identically. Distinguish bytecode format compatibility from API and runtime behavioral compatibility.

## 3. Example preview feature in Java 26

Java 26 includes the preview feature **Primitive Types in Patterns, `instanceof`, and `switch`**, specified in JEP 530 (Fourth Preview). This feature extends pattern matching to work with primitive types and expands safe conversion checks. In Java 26, this remains a preview feature, not stable Java syntax. [Java 26 Language Changes](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html) · [JEP 530 — Fourth Preview](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html).

Illustrative code snippet using a Java 26 primitive pattern:

```java
public class PrimitivePatternExample {
    static String describe(Object value) {
        return switch (value) {
            case int number when number >= 0 -> "non-negative int: " + number;
            case int number -> "negative int: " + number;
            case null -> "null";
            default -> "other value";
        };
    }

    public static void main(String[] args) {
        System.out.println(describe(42));
        System.out.println(describe(-7));
    }
}
```

This code requires the Java 26 compiler and runtime with preview enabled. You cannot take `PrimitivePatternExample.class` compiled under Java 26 and drop it into an application running Java 27 hoping Java 27's `--enable-preview` will accept it. If the feature is previewed again in a later release, recompile the source with that release's compiler and review specification changes, warnings, and tests.

## 4. Compiling and running preview code on the exact release

When evaluating Java 26 previews, use JDK 26 for both steps:

```bash
# Compile with javac 26, enabling Java 26 preview.
javac --release 26 --enable-preview \
      -d out-preview-26 \
      src/PrimitivePatternExample.java

# Run with java 26, enabling Java 26 preview.
java --enable-preview \
     -cp out-preview-26 \
     PrimitivePatternExample
```

`--release 26` tells the compiler to apply Java 26 language rules, class file target, and APIs. `--enable-preview` enables preview features at compile time. The runtime must also receive `--enable-preview`; enabling it only at the compiler is not enough.

If packaged as an executable JAR, the runtime flag must still be passed on launch:

```bash
java --enable-preview -jar app-preview-26.jar
```

With modules:

```bash
java --enable-preview \
     --module-path mods-preview-26 \
     --module com.example.app/com.example.Main
```

Do not omit the runtime flag simply because compilation succeeded. The JVM disables preview features by default, and class files with minor version `65535` will fail to load unless preview is enabled.

### Compiling stable code

If code uses only finalized APIs and language features, do not enable preview:

```bash
javac --release 26 -d out-stable src/main/java/com/example/Main.java
java -cp out-stable com.example.Main
```

Normal class files generated by JDK 26 carry version `70.0`. A newer JDK can support this format, though you must still verify API dependencies and application behavior on the target runtime.

## 5. Do not use an older `--release` to retain a newer release's preview

`--release` is not a mechanism to backport one release's preview features to an earlier release. If source uses a Java 26 preview feature, you cannot pass `--release 25` to produce Java 25 preview class files. A Java 26 preview feature is meaningful only to a Java 26 compiler and runtime.

When you need to run on Java 25, there are two paths:

1. Rewrite the preview-dependent code using finalized syntax/APIs present in Java 25, then compile with `--release 25`.
2. Upgrade the runtime baseline to Java 26, and compile and run preview code on that exact release if the organization accepts preview risk.

Example stable Java 25 baseline:

```bash
# Use a JDK supporting --release 25; do not enable preview.
javac --release 25 -d out-java25 src/main/java/com/example/Main.java
```

This command succeeds only if the source uses no preview syntax and references no APIs introduced in Java 26 or later. `--release` also restricts the allowed API surface rather than merely changing the class file major version. [JDK 26 `javac` — `--release`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html).

## 6. Dependencies can also introduce preview class files

Class files compiled by your own project are not the only source of preview dependencies. A dependency JAR may contain class files compiled with preview on another JDK. For example:

```text
application.jar
  com/example/Main.class                 70.0

vendor-library.jar
  com/vendor/Parser.class                70.65535
```

The application might compile cleanly if the compiler does not need to load that preview class along the compilation path being checked. At runtime, when `com.vendor.Parser` is first loaded, the JVM may reject the class file because the preview marker mismatches the release or preview is disabled.

Common sources of preview classes:

- Internal libraries experimenting with preview features.
- Plugins or extensions built with a different preview JDK.
- Annotation processors, compiler plugins, or code generators emitting preview class files.
- JARs cached from a pipeline running a different JDK.
- A dependency wrapping a preview API that loads the class only in a rarely executed branch.

Because class loading can be lazy, a successful application startup does not prove the entire dependency graph is free of preview classes. Inspect artifacts and run integration tests covering the flows that load those classes.

### Do not confuse preview class files with incubator modules

Preview features and incubator modules are both subject to change, but their delivery mechanisms differ:

| Criterion | Preview feature/API | Incubator module/API |
|---|---|---|
| Goal | Trial a specific Java SE release feature before finalization or withdrawal. | Trial a module/API that may be refined before standardization or removal. |
| Common flag | `--enable-preview` at compile and run time. | `--add-modules jdk.incubator...` at compile/run time if the module must be resolved. |
| Class file marker | Preview-dependent class files carry minor version `65535`, tied to the release. | Does not automatically get minor version `65535` merely for using an incubator API; class files can carry standard versions. |
| Upgrade risk | A JVM of another release rejects preview class files. | The module/API may change, rename, or be removed; requires dependency/module compatibility checks and recompilation/retesting. |

For example, `jdk.incubator.vector` is an incubator module. Using the Vector API requires resolving that module, yet you must not infer that every class using the Vector API carries a preview marker. If the same source also uses a preview language feature, the class file may carry a preview dependency for that reason. Do not use the `65535` minor-version rule as a substitute for checking incubator module/API usage.

## 7. Distinguishing three cases during a JDK upgrade

| Existing artifact | Moving to a new JDK | Remediation |
|---|---|---|
| Standard class file, major version `<=` runtime and minor `0` | Typically loadable by the newer JVM. | Verify APIs, dependencies, and behavior; test on the target runtime. |
| Standard class file with major version higher than runtime | Older runtime does not understand the newer format. | Recompile with an appropriate `--release` or upgrade the runtime. |
| Preview class file, minor `65535` from a release other than runtime | JVM rejects even with `--enable-preview`. | Obtain source and recompile on the exact target release; or replace dependency with a stable build. |
| Preview class file matching runtime release, but preview disabled | JVM refuses to load the class. | In testing environments only, enable `--enable-preview` on the matching release; if production needs stability, remove preview usage. |

For Java 26, standard class files `70.0` can be supported at the format level by JDK 27. Preview class files `70.65535` belong strictly to Java 26. Java 27 uses major version `71`; Java 27 preview class files are `71.65535` and likewise run only on a Java 27 runtime with preview enabled. Do not assume adjacent major versions imply preview binary compatibility.

## 8. Inspecting class files with `javap`

`javap -verbose` displays the major and minor versions of a class file. For example:

```bash
javap -verbose -classpath app-preview-26.jar com.example.Main
```

Look for two lines:

```text
minor version: 65535
major version: 70
```

This output shows the class file depends on Java 26 previews. A normal stable Java 26 class file shows:

```text
minor version: 0
major version: 70
```

You can inspect a class inside a dependency JAR by putting that JAR on the classpath:

```bash
javap -verbose -classpath vendor-library.jar com.vendor.Parser
```

`javap` inspects a specific class. To audit a dependency graph, iterate over class entries across all deployed JARs/modules and check each class's version, not just the main class. `jar tf` lists entries only and does not show class file versions. `jdeps` is useful for module/package dependencies, but does not replace checking for minor version `65535`.

### Inspecting header bytes during deep investigation

Class files begin with the magic `CAFEBABE`, followed by the minor version and major version as 2-byte big-endian integers. For a Java 26 preview class file, the version header is:

```text
CA FE BA BE  FF FF  00 46  ...
             ^^^^^  ^^^^^
             minor  major 70
```

In regular operations, use `javap -verbose` rather than parsing bytes manually. The hex layout simply clarifies that `65535` is stored as the unsigned 16-bit value `0xFFFF`.

## 9. Rebuilding the dependency graph when changing JDKs

When upgrading from Java 26 to Java 27, do not simply change `JAVA_HOME` while keeping existing output directories. Proceed in order:

1. Lock down the target JDK and release target: Java 27 stable, Java 27 preview, or a lower baseline.
2. Check whether sources use preview APIs or language features.
3. Check dependency JARs, plugins, annotation processors, and generated class files for minor version `65535`.
4. Update dependencies to versions supporting the target JDK; prefer builds without preview dependencies.
5. Create a fresh output directory/build cache for the target JDK so stale class files do not linger.
6. Recompile all relevant modules from source using the target compiler.
7. Verify class file versions and the dependency graph post-build.
8. Run unit, integration, packaging, and startup tests on the exact runtime image to be deployed.
9. Verify production command lines do not inadvertently pass `--enable-preview` if the artifact is expected to be stable.

Do not copy `.class` files or JARs from an earlier preview release's output into a new release's output. Never alter the two version bytes in a class file with a hex editor to force JVM acceptance; patching headers does not translate bytecode, constant pools, semantics, or preview APIs to the new release.

### Caches and artifact repositories

Build caches can return outputs compiled under a different JDK if cache keys omit compiler version, release target, and preview flags. Ensure build pipelines distinguish at least:

- JDK vendor and full version (including update/build if policy requires).
- `--release` or source/target baseline.
- `--enable-preview` state.
- Compiler plugin and annotation processor versions.
- Dependency lock/versions and toolchain configuration.

Name artifacts clearly, such as `app-java26-preview` for artifacts intended solely for Java 26 experiments. Do not publish them under generic stable artifact names where other pipelines might pull them unknowingly.

## 10. Testing the compiler/runtime matrix

If your organization migrates multiple services across JDKs, construct a test matrix matching your exact support commitments:

| Compiler | Runtime | Artifact | Expectation |
|---|---|---|---|
| JDK 26, no preview | JDK 26 | `70.0` | Runnable if dependencies/APIs are compatible. |
| JDK 26, preview | JDK 26 + `--enable-preview` | `70.65535` | Runnable under Java 26 preview. |
| JDK 26, preview | JDK 27 + `--enable-preview` | `70.65535` | Rejected as preview class file from another release. |
| JDK 27, preview | JDK 27 + `--enable-preview` | `71.65535` | Runnable under Java 27 preview. |
| JDK 26, no preview, `--release 25` | JDK 25 | Java 25 baseline class file | Runnable if source/APIs are genuinely Java 25 compatible. |

Do not test only on the newest JDK. Production runtimes must be tested with the exact version, flags, module path, dependency set, and container image that will run. For previews, also test launching without `--enable-preview` to catch misconfigured launch commands; for upgrades, test plugin class loading and lazy-loaded code paths.

## 11. Common errors

| Symptom | Cause | Remediation |
|---|---|---|
| `Preview features are not enabled for ...` | Preview class file matches the release, but runtime preview is disabled. | In testing environments only, add `--enable-preview` for that exact JDK; or rebuild without preview. |
| `UnsupportedClassVersionError` on preview class from older JDK | Minor version `65535` is bound to a different release. | Recompile from source with the target JDK; replace dependency if source is unavailable. |
| Runs on dev machine, fails in container | Dev and container use different JDKs or lack the runtime flag. | Check `java -version`, image digest, command line, and class file versions. |
| App starts, fails when invoking plugin | Plugin class is lazy-loaded and carries an incompatible preview marker. | Audit all plugins/dependencies and test the branches that load them. |
| Rebuild still hits old preview class error | Build cache or output directory retained stale `.class` files. | Use fresh output/cache keys keyed by JDK and preview flag; rebuild dependency graph. |
| `javap` shows `70.0`, yet app still fails | Another class in a dependency uses preview or calls an API absent at runtime. | Inspect the classes actually loaded and the dependency graph, not just the main class. |
| JAR has `META-INF/versions/`, yet runtime still fails | Multi-release JAR selects a class per runtime; the selected entry may carry an invalid preview marker. | Audit class entries per version directory and runtime selection. |

Do not fix errors by bypassing version checks, editing class file headers, passing preview flags to a mismatched release, or disabling the bytecode verifier. Those actions do not yield compatible binaries and can mask failures until classes load in production.

## 12. Recommendations for stable deployments

For systems needing periodic JDK upgrades, treat previews as bounded experimental tracks:

- Keep preview code in isolated modules or services so preview class files do not leak into shared libraries.
- Never publish preview class files into stable artifacts or public libraries.
- Document JDK release and `--enable-preview` in experimental artifact metadata.
- Pin compiler and runtime to the same release for tests and deployment.
- Track the feature's JEP for changes, re-previewing, finalization, or withdrawal.
- Once a feature finalizes, update source for official API/semantics and rebuild normally; do not reuse old preview class files.
- When a feature is withdrawn, replace it with a stable API or alternate design before upgrading the runtime.
- For third-party dependencies, require vendors to disclose their JDK baseline and whether preview/incubator features are used.

If multi-JDK compatibility is a priority, compile with the lowest `--release` your product commits to supporting and avoid previews. For code using previews to evaluate features, explicitly accept that the artifact targets only that exact JDK release.

## 13. Checklist before upgrading the JDK

- [ ] Identified target runtime and required class file baseline.
- [ ] Distinguished standard class files (`minor=0`) from preview class files (`minor=65535`).
- [ ] Confirmed Java 26 uses major version `70`; Java 26 preview is `70.65535`.
- [ ] Verified preview class files load only on the matching release with preview enabled.
- [ ] Checked for preview classes across all dependencies, plugins, processors, and generated outputs.
- [ ] Distinguished preview features from incubator modules; did not treat `--enable-preview` as enabling incubator modules.
- [ ] Compiled previews with the matching release compiler and ran on the same release runtime.
- [ ] Used appropriate `--release`; did not expect an older `--release` to preserve a newer release's preview.
- [ ] Used isolated output directories/cache keys per JDK, release target, and preview flag.
- [ ] Checked class versions with `javap -verbose` and audited dependency JARs.
- [ ] Ran integration tests on the exact runtime image and deployment command line.
- [ ] Verified stable artifacts contain no preview class files and do not require `--enable-preview`.
- [ ] Prepared a plan to rebuild or replace dependencies when a preview changes or is withdrawn.

## Official references

- [JEP 12 — Preview Features](https://openjdk.org/jeps/12)
- [Java SE 26 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html)
- [Java SE 26 — Primitive Types in Patterns, `instanceof`, and `switch` (JEP 530)](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html)
- [Java SE 26 — Java Virtual Machine Specification, Chapter 1](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html)
- [Java SE 26 — Java Virtual Machine Specification, Chapter 4](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html)
- [Java SE 26 — `ClassFileVersion`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassFileVersion.html)
- [JDK 26 — `javac` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [JDK 26 — `java` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Java SE 27 — Java Virtual Machine Specification, Chapter 4](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html)

*Content updated: 27-11-2026. Preview class files carry minor version `65535` and run only on the exact matching release with preview enabled. Do not patch headers to bypass checks; rebuild from source or replace the dependency with a stable build.*
