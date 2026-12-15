# `javac --release` and Limitations of Target Versions Supported by the Compiler

> **Java 10 — Compilation and Verification.** `javac --release N` is the standard way to use **a newer JDK to compile Java code for a supported older Java SE/JDK platform**. Unlike setting only `-source` and `-target`, this option coordinates **language syntax rules**, **class-file (bytecode) format**, and **the target version's API set**, helping catch accidental calls to APIs introduced after the target release early. However, `--release` **does not support every Java version that has ever existed**, **cannot target a future JDK**, and **does not guarantee compatibility of all third-party libraries or the runtime environment**. While this lesson's scope relates to Java 10 via `--release 9/10/11` examples, practical deployment prioritizes **actively updated and supported JDKs**, such as LTS branches used by the organization.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain the `--release` mechanism introduced to `javac` in **JDK 9** via **JEP 247**, which remains the Oracle-recommended option on modern JDKs.
2. Distinguish **the JDK used for compilation** (compiler/toolchain), **target release**, **class file version**, **platform APIs**, and **the JVM actually running the application**.
3. Understand the three aspects `--release N` combines: syntax/source rules of Java N, class-file target of Java N, and public/exported platform APIs for N.
4. Explain why `-source 10 -target 10` **does not automatically restrict APIs** present in the compiling JDK, whereas `--release 10` does.
5. Check **the list of releases supported by your installed `javac`** using `javac --help`; never assume a fixed range across all JDKs.
6. Distinguish a newer JDK's ability to **read older class files** from its ability to **emit class files targeting every older release** — two different forms of compatibility.
7. Use Java 10 examples: `var` and `List.copyOf` are accepted under `--release 10` but not `--release 9`; `String.repeat` exists only from Java 11; `record` was standardized in Java 16.
8. Explain class-file major versions: Java 8 is 52, Java 9 is 53, Java 10 is 54, Java 11 is 55, Java 17 is 61, Java 21 is 65, Java 25 is 69, and Java 27 is 71.
9. Understand that `--release` does not automatically verify reflection, JNI, OS-dependent behavior, configuration, third-party dependencies, security policies, or runtime semantics.
10. Know the restrictions on `--add-exports` and module-system options, and not use compiler flags to break platform API encapsulation under `--release`.
11. Compile, run, and check the class version of `CompatHello.java` on a **newer JDK that supports target 10**, while **not treating JDK 10 as a recommended production runtime today**.
12. Run `ReleaseMatrixLab.java` on a full JDK 17+ and compare the exact **18 lines of stdout** verified on **JDK 24**, provided the compiler supports targets 9, 10, 11, and 17.
13. Configure Maven Compiler Plugin and Gradle Java toolchains with explicit release targets, distinguishing **toolchain JDK** from **`options.release`**.
14. Design CI steps: compile, read class major, run tests on minimum and current JDKs, check dependency bytecode/APIs, and deploy artifacts with provenance.
15. Identify when to **switch to an organization-supported older toolchain** or raise the minimum supported runtime if a newer compiler no longer supports a historical target.

## 2. Five Layers of "Java Version" That Are Easily Confused

Suppose a build server has **JDK 25**, and the product requires the application to run on **Java 17**:

| Term | In the Example | Meaning |
| --- | --- | --- |
| **Build JDK** | JDK 25 | Provides `javac`, JDK tools, compiler implementation |
| **Source language release** | Java 17 | Syntax rules / language features permitted in source |
| **Target class-file release** | Java 17 | `.class` files have a version suitable for Java 17 |
| **Platform API release** | Java 17 | `javac` permits only Java SE/JDK APIs supported in release 17 |
| **Running runtime** | Java 17, 21, or 25 (per deployment) | JVM actually loading classes, linking dependencies, executing the program |

Running `javac --release 17` on JDK 25 does **not** turn `javac` into `javac 17`. You are still running the JDK 25 compiler, while asking it to emit class files and restrict APIs/source as Java 17.

### 2.1. Workflow Diagram

```text
Source code .java
        |
        | javac from current JDK
        | --release 17 (if supported by compiler)
        v
  [check Java 17 grammar]
  [check Java 17 platform APIs]
  [emit class files for target 17]
        |
        v
    application.jar
        |
        +--> Java 17 runtime: must actually test
        +--> Java 21 runtime: must actually test
        +--> Java 25 runtime: must actually test
        +--> runtime older than 17: cannot run target 17 bytecode by default
```

**Note:** A newer JVM can load many older class files, yet an application can still hit differences in behavior, removed APIs, security, service providers, classpath/module path, or libraries; being able to load bytecode **does not mean** business logic runs correctly.

### 2.2. Three Levels of Compatibility

**Source compatibility:** source code uses syntax and APIs that the compiler accepts for the target version.

**Binary compatibility:** class files are accepted by the target JVM/runtime, linking succeeds, and libraries and method signatures match.

**Behavioral compatibility:** the application executes properly with expected results and side effects on the real runtime.

`--release` strengthens guarantees for **source/platform API/class-file**. It does not replace **integration tests**, compatibility tests, or canary deployments.

## 3. When Was `--release` Introduced?

### 3.1. JEP 247 — Compile for Older Platform Versions

**JEP 247** introduced `--release` in **JDK 9**. Its goal is to allow developers to use a modern compiler to emit class files for **an older platform** without accidentally calling APIs that exist only on the current build JDK.

Previously, many projects only set:

```bash
javac -source 8 -target 8 Example.java
```

This example is solely for conceptual comparison; **it is not recommended as a default configuration for new projects**. It sets syntax rules and class target, but without supplying **Java 8 platform classes** in the compile environment, the compiler could still reference APIs from the newer JDK. The resulting artifact might fail with `NoSuchMethodError` or `NoClassDefFoundError` on the older runtime even when the class major matches.

`--release` solves that platform API issue by selecting the platform information bundled for the target version inside the compiler distribution.

### 3.2. What Role Does Java 10 Play?

**Java 10** is the context of this module:
- `javac --release 10` is a target that **current compilers, if they still support Java 10**, can use to illustrate source/API rules.
- Java 10 enabled local variable type inference `var` (JEP 286).
- Java 10 added `List.copyOf`/`Set.copyOf`/`Map.copyOf` (JEP 269 introduced immutable collection factories in Java 9, while the `copyOf` APIs belong to Java 10).
- Java 11 added `String.repeat`.
- Java records became a standard feature in Java 16 (JEP 395).

**Do not confuse the history:** `--release` **was not introduced in Java 10**; it appeared **in Java 9** and remains relevant when studying new Java 10 features.

### 3.3. What Knowledge Still Applies Today?

On **Oracle JDK 27** and updated JDKs:
- `--release` remains documented for `javac`.
- Choose a **current/supported JDK build**.
- Always verify **supported target values** via `javac --help`.
- The goal of targeting Java 10 in this lesson is **verifying the origin of APIs/features**, not advocating deploying an end-of-life JDK 10 in production.
- If a product requires Java 17, 21, or 25, set `--release` accordingly and test on the **minimum permitted runtime**, rather than picking target 10 solely because this is the Java 10 module.

## 4. `javac --release` Syntax and Its Three Guarantees

### 4.1. Basic Syntax

```bash
javac --release 17 -d out src/com/example/App.java
```

This command is a **template**: the file `src/com/example/App.java` must exist and the running `javac` must support release 17.

| Part | Meaning |
| --- | --- |
| `javac` | Uses the compiler selected by environment/toolchain |
| `--release 17` | Java 17 language rules, class target, and platform APIs |
| `-d out` | Writes class files to the `out` directory |
| `src/com/example/App.java` | Source input |
| `-encoding UTF-8` (when needed) | Specifies source encoding; does not affect target APIs |
| `-classpath ...` | Third-party/user dependencies; **does not** force those JARs to target 17 |
| `-proc:none` (useful in testing) | Disables annotation processing so compilation tests/measurements are deterministic |

### 4.2. First Guarantee — Language Rules

`--release 10` allows constructs supported in Java 10, such as:

```java
var count = 2; // Java 10: local variable type inference.
```

This is **an illustrative statement inside a method**, not a standalone Java file. `var` is a **restricted type name** valid in contexts allowed by Java 10, **not** a keyword that can replace every type in fields, method parameters, or return types.

If source using `var` is compiled with `--release 9`, `javac` rejects `var` semantics as local type inference. Exact syntax and diagnostic messages vary by compiler version; **do not hardcode one JDK's error string** as a contract.

### 4.3. Second Guarantee — Class-File Major Version

A `.class` file header consists of:
- 4 magic bytes `0xCAFEBABE`,
- 2 bytes minor version,
- 2 bytes major version.

Common class major versions:

| Java release | Class-file major | Used for |
| --- | ---: | --- |
| Java 8 | 52 | Java 8 runtime or newer (when dependencies/APIs match) |
| Java 9 | 53 | Java 9 runtime or newer |
| **Java 10** | **54** | Java 10 or newer |
| Java 11 | 55 | Java 11 or newer |
| Java 17 | 61 | Java 17 or newer |
| Java 21 | 65 | Java 21 or newer |
| Java 25 | 69 | Java 25 or newer |
| Java 27 | 71 | Java 27 or newer |

For modern versions from Java 8 onward, a common mnemonic is **major = release + 44**. The minor version can carry meaning for preview features in newer JDKs; do not look at the major version alone to conclude **all** runtime features/conditions are met.

`javac --release 10` emits major **54**, not the major version of the JDK 24/25/27 running the compiler. Verify with:

```bash
javap -verbose -classpath out CompatHello
```

Look for `major version: 54`.

**Do not conclude** "major 54 means dependencies are compatible with all Java 10 APIs" or "the program is guaranteed to run properly." It is only a minimum binary requirement.

### 4.4. Third Guarantee — Target Platform API Set

This is the reason to use `--release` instead of only `-source/-target`.

Example:
- Java 9 has `List.of(...)`.
- Java 10 added `List.copyOf(...)`.
- Java 11 added `String.repeat(...)`.

With the same JDK 24 compiler:

| Test | Expected Compiler Result | Reason |
| --- | --- | --- |
| `List.of` with `--release 9` | PASS | Java 9 API |
| `List.copyOf` with `--release 9` | FAIL | API did not exist before Java 10 |
| `List.copyOf` with `--release 10` | PASS | Java 10 API |
| `"a".repeat(3)` with `--release 10` | FAIL | `String.repeat` is from Java 11 |
| `"a".repeat(3)` with `--release 11` | PASS | Java 11 API |
| `record Point(int x,int y)` with `--release 10` | FAIL | Records were not Java 10 syntax |
| `record Point(int x,int y)` with `--release 17` | PASS | Record became standard before Java 17 |

Note these distinctions:
- An API **defined in the JDK platform for that release** may be a Java SE API or a **JDK-specific exported API** permitted by `javac` documentation for that target; do not say `--release` "allows only `java.*` packages."
- A **third-party** library class is not automatically audited by `--release` for per-method/behavioral semantic compatibility in the same way.
- Internal JDK packages **cannot** be opened via `--add-exports` as a way to bypass `--release` restrictions.

## 5. Limits on Target Versions Supported by a `javac`

### 5.1. There Is No Fixed "Java 1 to Java 99" List

Oracle JDK 27 documentation states that valid `--release` values comprise **the current version and a limited number of previous versions**, listed in **`javac` command-line help**.

That means:
- A **JDK 17** compiler does not support `--release 21`.
- A **JDK 21** compiler does not support `--release 25`.
- A **JDK 25** compiler does not support `--release 27`.
- A **JDK 27** compiler may support more historical targets, yet you still must read the installed build's list.
- A very old release may **no longer be supported as a target** on newer compilers once option retirement policies take effect.

**Do not ask "What year did that Java version exist?" to deduce whether `--release N` works.** Ask whether the actual compiler includes the API stubs and code generator for that target.

### 5.2. Mandatory Check Commands

```bash
java --version
javac --version
javac --help
```

Read the `--release <release>` entry and the `Supported releases` line. On a machine tested with **JDK 24.0.2**, the help output listed:

```text
Supported releases:
8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24
```

This is an **illustration of `javac 24.0.2` output**, **not the list for JDK 27 or every JDK build**. If your system has Java 17/21/25/27, run `javac --help` yourself and use the exact list it prints.

### 5.3. Why Compilers Do Not Retain Every Release Since Java 1.0

Supporting old targets requires:
- recognizing language versions and source constructs;
- generating class files with compatible formats, attributes, and bytecode rules;
- shipping release-accurate platform APIs (signature data/`ct.sym` or equivalent);
- testing the compiler across all maintained targets;
- paying ongoing maintenance, security, and compatibility costs.

**JEP 182 — Policy for Retiring javac -source and -target Options** describes the policy of gradually retiring old source/target levels. `--release` is likewise documented only for **limited previous releases**. Therefore, do not promise that a compiler 5–10 years from now will always build target Java 10.

### 5.4. Reading Old Class Files Does Not Mean Generating Old Class Files

The Oracle Migration Guide notes that `javac` can **read and process class files created by very old JDKs**, while the list of **target outputs** covers only a limited set of previous releases.

For example:
- A JDK 27 compiler can read a JAR containing Java 8 class files on the classpath, if valid and compatible.
- That does not prove the JDK 27 compiler still emits code for **every** release from Java 1 through 27.
- A Java 8 dependency might be usable in a Java 17 app, or it might rely on runtime behavior/APIs that are no longer suitable; you must test.

**Backward class-file reader** compatibility is different from **cross-compiler target** support.

### 5.5. What to Do If `--release N` Is Unsupported

Proper workflow:
1. Record `java --version`, `javac --version`, and `javac --help` from CI.
2. Check whether an **organization-approved JDK/toolchain** supporting the needed target is available.
3. If the target is truly EOL, consider **raising the minimum supported runtime** and updating the product contract instead of freezing an ancient toolchain.
4. If compatibility must be maintained for contracts or embedded devices, use a **target-specific toolchain** in a secure, isolated build environment per security policy; **do not** try to force a newer compiler to accept a value it rejects.
5. Use the corresponding runtime for integration/compatibility tests and verify external dependencies.
6. Document the decision in CI/build scripts; avoid "changing the target to another number just to make the build green," which violates the artifact contract.

Do not enable undocumented flags or rely on internal compiler implementations to "restore" a retired release.

## 6. Java 10 CLI Demo: Runnable Two-Line Example

### 6.1. File `CompatHello.java`

Create the file:

```java
import java.util.List;

public class CompatHello {
    public static void main(String[] args) {
        var names = List.copyOf(List.of("A", "B"));
        System.out.println(names);
    }
}
```

This source intentionally uses only:
- `var` in a local declaration (Java 10);
- `List.copyOf` (Java 10);
- `List.of` (Java 9).

It uses no syntax or API requiring Java 11+.

### 6.2. Compiling with a Newer Compiler Supporting Java 10

In Bash, PowerShell, or CMD (no shell-specific expansion needed here):

```bash
javac --version
javac --help
javac --release 10 -d out CompatHello.java
java -cp out CompatHello
javap -verbose -classpath out CompatHello
```

**Stdout of `java -cp out CompatHello`:**

```text
[A, B]
```

With `javap -verbose`, look for:

```text
major version: 54
```

Compile and execution were verified using `javac 24.0.2`, yielding stdout `[A, B]` and class major 54. The `javac --version` line and most of `javap` output will **vary by build and class-file details**, so do not hardcode the entire log.

### 6.3. Compiling with `--release 9` Fails

```bash
javac --release 9 -d out CompatHello.java
```

Java 9 lacks local type inference `var` and `List.copyOf`, so compilation fails. Across compilers, diagnostics may show syntax errors, missing symbol/method errors, or multiple errors at once. **Do not depend on exact English wording, paths, or line numbers in error logs** when writing automated CI tests; check the exit status and inspect the key message.

**Do not run stale output in `out` and think the compilation just succeeded.** A failed compiler run can leave class files from an earlier build behind. When testing targets, use a clean output directory or isolated toolchain builds.

### 6.4. If `javac` Reports "release version 10 not supported"

That only means **the running compiler does not support target 10**; it does not prove:
- Java 10 never existed;
- `--release` syntax was removed from all JDKs;
- `List.copyOf` disappeared from modern Java;
- JVMs cannot read class major 54.

Inspect `Supported releases` and pick a **supported target**, or use an appropriate toolchain if required by a special contract.

### 6.5. Running JDK 10 as a Production Runtime Today Is Not Recommended

The `--release 10` demo serves to **teach the origins of Java 10 syntax/APIs**. For new application development, select a practical minimum runtime such as **JDK 17/21/25 LTS** per organizational policy, with active security patches and testing. Do not "put Java 10 into production" just to make the runtime match the module name.

## 7. Why Are `-source/-target` Less Reliable Than `--release`?

### 7.1. Same Bytecode Version, Different API Checks

Suppose a developer runs on a newer compiler:

```bash
javac -source 10 -target 10 Example.java
```

Depending on the compiler, the command may still be accepted or may already be retired; even if accepted, it **is not sufficient** to prove that the referenced platform methods exist in Java 10. Rather than manually configuring matching bootclasspath or module system platform classes, Oracle recommends:

```bash
javac --release 10 Example.java
```

If the compiler supports target 10, this sets the **API level** alongside the language and bytecode levels.

**Do not combine `-source`, `-target`, and `--release` in the same command:** they are mutually exclusive options according to the `javac` command specification.

### 7.2. A Valid Bytecode Major Can Still Fail at Runtime

For instance, `-source 10 -target 10` can produce class-file major 54 while the source calls a method **introduced in Java 11** because the compiler saw JDK 24 APIs. A Java 10 runtime attempting to load/resolve that call can throw `NoSuchMethodError`. `--release 10` catches this platform error early during compilation.

**Important exception:** `--release` only checks APIs present in the **platform signature** carried by the compiler, **not reflection or third-party JNI use cases**. A method in a dependency can still link against a class introduced later; the Java compiler cannot replace full application runtime testing.

### 7.3. Do Not Use `--add-exports` to Break the API Barrier

Per Oracle `javac` docs, when `--release` targets a Java release with the **module system**, `--add-exports` **is not allowed** to export additional packages from Java SE/JDK/standard modules beyond the exports defined by that target release. Internal JDK classes are not stable public APIs.

If a project depends on `jdk.internal.*` or `sun.*`:
- find supported public APIs to replace them;
- run `jdeps --jdk-internals` as a static discovery step;
- strengthen runtime testing for reflection, `MethodHandles`, and JNI;
- do not assume `--release` lets you keep using internals via a compiler flag.

Newer JDKs also enforce stronger encapsulation, making removing internal dependencies even more critical.

### 7.4. Flag Semantics for JDK 8 vs. JDK 9+ Targets

The Oracle `javac` manual establishes these constraints:
- When targeting **JDK 8 and earlier**, module-system options do not apply because the module system did not exist yet.
- When targeting **JDK 9+**, do not configure JDK 8-style bootclasspath options.
- When specifying `--release`, do not arbitrarily combine options that override platform classes or open internal APIs against the target release.

Key takeaway: **do not mix cross-compilation mechanisms from different eras in a single command**. Prefer `--release` whenever possible and consult the current compiler's help/docs.

## 8. Complete Lab: Testing a Source/API/Bytecode Matrix with the Java Compiler API

This lab demonstrates `--release` via **runnable Java code**, without requiring a real Java 9/10/11 installation or external frameworks. The program uses the **Java Compiler API (`javax.tools`)** of the running **full JDK** to create source units in memory, invoke `javac` with different releases, read the class major from each compiled `.class`, and delete temporary directories after each test.

**Requirements to run:**
- JDK **17+ including module `jdk.compiler`** (a full JDK), not a custom runtime stripped of the compiler.
- The running JDK's `javac` **still supports targets 9, 10, 11, and 17**. This was verified on **JDK 24.0.2**, **not guaranteed permanently for all future JDKs**; check `javac --help`.
- The lab code itself is compiled with the current JDK **without `--release 10` for the lab class itself**, because the lab uses `record`, `Stream.toList`, and Java 17+ Compiler APIs.
- No Java 10 runtime is needed; no elevated privileges or edits to project repositories are required.
- Expected output is **18 lines** under these conditions; compiler diagnostics are captured in a collector so stdout does not vary by build or locale.

### 8.1. File `ReleaseMatrixLab.java`

```java
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;

public class ReleaseMatrixLab {
    record Outcome(boolean success, int major, long errors) {
    }

    // In-memory source file, avoiding writing each snippet to a .java file.
    static final class Source extends SimpleJavaFileObject {
        private final String code;

        Source(String name, String code) {
            super(URI.create(
                    "string:///" + name + Kind.SOURCE.extension),
                    Kind.SOURCE);
            this.code = code;
        }

        @Override
        public CharSequence getCharContent(
                boolean ignoreEncodingErrors) {
            return code;
        }
    }

    static Outcome compile(
            JavaCompiler javac,
            int release,
            String name,
            String code) throws IOException {

        Path dir = Files.createTempDirectory("release-matrix-");

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager files =
                     javac.getStandardFileManager(
                             diagnostics,
                             Locale.ROOT,
                             StandardCharsets.UTF_8)) {

            List<String> options = List.of(
                    "--release", Integer.toString(release),
                    "-proc:none",
                    "-d", dir.toString());

            Boolean success = javac.getTask(
                    null, files, diagnostics, options, null,
                    List.of(new Source(name, code))).call();

            long errors = diagnostics.getDiagnostics().stream()
                    .filter(d ->
                            d.getKind() == Diagnostic.Kind.ERROR)
                    .count();

            int major = -1; // No valid class file when compilation fails.

            if (Boolean.TRUE.equals(success)) {
                byte[] bytes = Files.readAllBytes(
                        dir.resolve(name + ".class"));

                // Class-file layout: 0..3 magic, 4..5 minor,
                // 6..7 major (big-endian, unsigned bytes).
                major = ((bytes[6] & 255) << 8)
                        | (bytes[7] & 255);
            }

            return new Outcome(
                    Boolean.TRUE.equals(success), major, errors);

        } finally {
            // Delete only temporary .class files generated by the lab.
            try (var children = Files.list(dir)) {
                for (Path file : children.toList()) {
                    Files.deleteIfExists(file);
                }
            }
            Files.deleteIfExists(dir);
        }
    }

    public static void main(String[] args)
            throws Exception {

        JavaCompiler javac = ToolProvider
                .getSystemJavaCompiler();

        System.out.println(
                "javac compiler available: " + (javac != null));

        if (javac == null) {
            // Custom runtime image without jdk.compiler.
            return;
        }

        String api10 =
                "import java.util.List; "
                + "class ApiTen { "
                + "static int n(){ "
                + "return List.copyOf(List.of(1,2)).size(); "
                + "} }";

        String api11 =
                "class ApiEleven { "
                + "static String f(){ "
                + "return \"a\".repeat(3); "
                + "} }";

        String var10 =
                "class VarTen { "
                + "static int f(){ "
                + "var s = \"hi\"; return s.length(); "
                + "} }";

        String record16 =
                "record Point(int x, int y) {}";

        Outcome a = compile(
                javac, 10, "ApiTen", api10);
        Outcome b = compile(
                javac, 9, "ApiTen", api10);

        Outcome c = compile(
                javac, 10, "ApiEleven", api11);
        Outcome d = compile(
                javac, 11, "ApiEleven", api11);

        Outcome e = compile(
                javac, 9, "VarTen", var10);
        Outcome f = compile(
                javac, 10, "VarTen", var10);

        Outcome g = compile(
                javac, 10, "Point", record16);
        Outcome h = compile(
                javac, 17, "Point", record16);

        System.out.println(
                "Java 10 List.copyOf accepted: "
                        + a.success());
        System.out.println(
                "Java 10 List.copyOf class major: "
                        + a.major());
        System.out.println(
                "Java 9 List.copyOf rejected: "
                        + (!b.success() && b.errors() > 0));
        System.out.println(
                "Java 10 String.repeat rejected: "
                        + (!c.success() && c.errors() > 0));
        System.out.println(
                "Java 11 String.repeat accepted: "
                        + d.success());
        System.out.println(
                "Java 11 String.repeat class major: "
                        + d.major());
        System.out.println(
                "Java 9 var rejected: "
                        + (!e.success() && e.errors() > 0));
        System.out.println(
                "Java 10 var accepted: "
                        + f.success());
        System.out.println(
                "Java 10 var class major: "
                        + f.major());
        System.out.println(
                "Java 10 record rejected: "
                        + (!g.success() && g.errors() > 0));
        System.out.println(
                "Java 17 record accepted: "
                        + h.success());
        System.out.println(
                "Java 17 record class major: "
                        + h.major());
        System.out.println(
                "classfile major 54 means Java 10: "
                        + (a.major() == 54 && f.major() == 54));
        System.out.println(
                "classfile major 55 means Java 11: "
                        + (d.major() == 55));
        System.out.println(
                "classfile major 61 means Java 17: "
                        + (h.major() == 61));

        System.out.println(
                "API and syntax checked against release: "
                        + (a.success() && !b.success()
                            && !c.success() && d.success()
                            && !e.success() && f.success()
                            && !g.success() && h.success()));

        System.out.println(
                "runtime compatibility still requires testing: true");
    }
}
```

### 8.2. Compiling and Running the Lab

```bash
javac ReleaseMatrixLab.java
java ReleaseMatrixLab
```

Here, **the main lab uses JDK 17+**, while **the sub-compilations** test several lower `--release` targets. If target 9/10/11/17 has been retired in your compiler, choose a supported JDK with the appropriate target range, or run the lab after updating targets to real requirements; do not fake a "PASS" result.

### 8.3. Exact 18-Line Stdout Verified on JDK 24.0.2

```text
javac compiler available: true
Java 10 List.copyOf accepted: true
Java 10 List.copyOf class major: 54
Java 9 List.copyOf rejected: true
Java 10 String.repeat rejected: true
Java 11 String.repeat accepted: true
Java 11 String.repeat class major: 55
Java 9 var rejected: true
Java 10 var accepted: true
Java 10 var class major: 54
Java 10 record rejected: true
Java 17 record accepted: true
Java 17 record class major: 61
classfile major 54 means Java 10: true
classfile major 55 means Java 11: true
classfile major 61 means Java 17: true
API and syntax checked against release: true
runtime compatibility still requires testing: true
```

Verified on **OpenJDK 24.0.2**: all **18 lines of stdout** match above. `DiagnosticCollector` confirms that failed cases **have at least one error** without printing full compiler error messages. Other compiler builds may word diagnostics differently, yet `--release` must preserve blocking APIs/syntax outside the release.

### 8.4. What Does Each Test Prove?

| Test | Target | Result | What It Proves |
| --- | ---: | --- | --- |
| `ApiTen` with `List.copyOf` | 10 | PASS, major 54 | Java 10 API is available at target 10 |
| `ApiTen` with `List.copyOf` | 9 | FAIL | Java 10 API cannot be assumed to exist on 9 |
| `ApiEleven` with `String.repeat` | 10 | FAIL | Java 11 API is blocked at target 10 |
| `ApiEleven` with `String.repeat` | 11 | PASS, major 55 | Java 11 API is permitted |
| `VarTen` with local `var` | 9 | FAIL | Java 10 inference syntax does not belong to 9 |
| `VarTen` with local `var` | 10 | PASS, major 54 | Java 10 inference syntax is valid |
| `Point` using `record` | 10 | FAIL | Record did not exist in Java 10 |
| `Point` using `record` | 17 | PASS, major 61 | Java 17 has standard records |

These are **compilation tests**. The lab **does not** execute the generated bytecode on Java 9/10/11 runtimes, nor does it test networking, GC, security providers, or dependencies. It intentionally separates what the compiler can prove from what requires runtime validation.

### 8.5. Why Read the Two Bytes at Offsets 6–7?

A valid class file starts with:
- offsets `0..3`: `CAFEBABE` (magic);
- offsets `4..5`: minor version;
- offsets `6..7`: **major version**.

Java code:
```java
int major = ((bytes[6] & 255) << 8)
          | (bytes[7] & 255);
```

This is an **illustrative snippet from the lab's `compile` method**. The original code reads the file only after the compiler confirms PASS, without attempting to read a class from a FAIL test. It only inspects the two major-version bytes; a production verifier should use `javap -verbose` or a supported class-file/bytecode library rather than writing a full parser from scratch.

### 8.6. Why Disable Annotation Processing in the Lab?

`-proc:none` helps:
- Avoid processors automatically running depending on classpath/module path.
- Reduce noise from generated sources and files.
- Isolate pure Java compiler/API-level checks.

In production projects using Lombok, MapStruct, framework processors, or generated code, **do not** disable annotation processing just because the lab did. You must ensure processors are compatible with the build JDK and generated outputs match the target release; an annotation processor running on the build JDK may require a different API/toolchain than the program being compiled.

## 9. Limitations: `--release` Cannot Guarantee All Runtime Compatibility

### 9.1. Third-Party Dependencies

Suppose an application targets Java 17, but a dependency was built for Java 21 (class major 65):
- Your source code can be valid Java 17.
- The dependency may fail to load on Java 17.
- `--release 17` does **not** make the compiler automatically **downgrade** dependency bytecode.
- The compiler may report a "bad class file" error when reading a class newer than the toolchain/runtime limit, or an error may surface at runtime when loading an indirectly used dependency.
- You must inspect the **entire dependency graph**, including transitive JARs and runtime plugins.

A dependency with a suitable class major that calls an API added after the target can still fail at runtime with a missing method/class, especially if the library author built or tested improperly.

### 9.2. Reflection and Dynamic Loading

Code:
```java
Class<?> clazz = Class.forName("com.example.SomePlugin");
```

This is an illustrative snippet inside a method (not a complete program). `javac` cannot determine **which runtime class names** will be loaded from strings or plugin systems, nor can it know module exports/permissions in a specific deployment.

Similarly:
- reflection invoking methods by name;
- `MethodHandles` and `invokedynamic`;
- framework-generated bytecode;
- JNI/native libraries;
- `ServiceLoader`/providers;
- Java agents and instrumentation;

all require compatibility tests beyond `--release`.

### 9.3. OS, Locale, Timezone, Security, and Data Formats

A Java 17 build may:
- behave differently regarding timezone databases when a JDK is updated;
- use different security providers or TLS policies;
- encounter different GC, encoding, networking, and filesystem behaviors;
- have different module path/classpath configurations;
- require native library architectures that do not match the host;
- encounter newer service responses or data sources.

`--release 17` does not freeze the **behavior** of the entire Java 17 platform, does not guarantee appropriate security patches are applied, and does not guarantee results from external services.

### 9.4. Preview Features Are Not "Older Compatibility Targets"

Preview language features have their own lifecycle and typically require `--enable-preview` paired with the compiler's current release per relevant documentation. Do not expect to use a **JDK 25 preview feature** and produce a binary fully compatible with Java 17 merely by passing `--release 17`.

If an application must remain compatible with an older LTS runtime, prefer **standard features already available at that target**. Avoid basing compatibility contracts on preview syntax or incubator APIs outside the target.

### 9.5. Multi-Release JARs Are a Separate Mechanism

A **Multi-release JAR** can contain class-file variants under `META-INF/versions/N/` so supporting runtimes choose an implementation by version. This is a packaging technique requiring proper configuration and multi-runtime testing; a single `javac --release N` call does **not** automatically generate all variants.

To ship a Java 17 core with a Java 21-optimized implementation:
- compile the core with `--release 17`;
- compile the variant targeting Java 21 with a supporting toolchain;
- package the multi-release JAR with the proper structure;
- run tests on at least Java 17 and 21+;
- do not rely on the JAR manifest/version directory while skipping binary/API verification.

This lesson only introduces the boundary and does not implement full multi-release packaging.

## 10. Maven Integration — `maven.compiler.release`

### 10.1. `pom.xml` Template Suitable for Modern JDKs

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>release-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.15.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Maven Compiler Plugin **3.15.0** documentation (January 2026) documents `maven.compiler.release`; use a version vetted by your organization for compatibility/security. If the actual build JDK does not support target 17 (which does not happen on JDK 17+ with proper `--release 17` support), compilation must fail early rather than silently switching targets.

`maven.compiler.release=17` guarantees **target Java 17**. It **does not** force Maven itself to run on **JDK 17**; check `mvn -version` and use toolchains or the CI image/runner to pick the compiler JDK.

### 10.2. Toolchain JDK Differs from Minimum Runtime

A project can build with Maven running on JDK 25 while setting `maven.compiler.release=17`. Maven plugins and annotation processors can run inside the build JVM, **not necessarily** in the product's Java 17 runtime.

Make clear in CI:
- What **JDK is running Maven**?
- Which version of **`javac` is Maven actually invoking**?
- What is **`maven.compiler.release`**?
- What is the **minimum JRE/JDK supported by the product**?
- Do **tests running on the minimum runtime** exist?

Do not assume a Maven property automatically installs JDK 17 or runs the entire test suite on runtime 17.

### 10.3. Do Not Mix Source/Target with Release

A POM configuration containing simultaneously:
```xml
<maven.compiler.release>17</maven.compiler.release>
<maven.compiler.source>11</maven.compiler.source>
<maven.compiler.target>11</maven.compiler.target>
```

can cause conflicts or plugin/compiler-dependent behavior. In new projects, pick **a single source of truth** for the minimum supported runtime and use `release` consistently; keep toolchain selection separate from target release.

Maven 3.15.0 documentation notes special compatibility branches when Maven runs on JDK 8, but do not treat those as primary recommendations for projects developed on modern LTS JDKs.

## 11. Gradle Integration — Toolchains and `options.release`

### 11.1. Kotlin DSL: Build JDK 25, Target Java 17

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
```

This is **`build.gradle.kts`** content — it requires a valid Gradle project and a Gradle version supporting JDK 25 to run. Do not assume Gradle will auto-download toolchains if the environment has no JDK provisioning/resolver enabled.

- `toolchain.languageVersion=25`: uses the **Java 25** compiler/toolchain.
- `options.release=17`: **Java 17** source syntax, class target, and platform APIs.
- No need to set `sourceCompatibility=17`/`targetCompatibility=17` separately to mimic `--release`.

### 11.2. Equivalent Groovy DSL

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

This is **`build.gradle`** (Groovy DSL); do not paste Groovy DSL syntax into `build.gradle.kts`. Gradle docs recommend toolchains to pick the JDK actually used for compilation, and `options.release` to enforce strict target compatibility.

### 11.3. Must Verify an Actual Gradle Run

```bash
./gradlew --version
./gradlew clean compileJava
./gradlew test
```

Commands illustrate Bash/macOS/Linux. On Windows CMD/PowerShell, use `gradlew.bat`. Do not call these "pure JDK commands" since they require a Gradle project, wrapper, and plugins.

Inspect `build/classes/java/main` outputs or the JAR artifact using `javap -verbose`; run runtime tests on **Java 17** if the product promises Java 17 support.

## 12. CI/CD: Good Build Config Is Not Enough; Verify Artifact and Runtime

### 12.1. Standard Ordered Checklist

**Step A — Define the contract:**
- Which minimum Java runtime is actually maintained and security-patched?
- What is the maximum supported runtime?
- Does the application run on the classpath or module path?
- Are there dependencies, JNI, or agents causing version-specific behavior?
- Is support for multi-release JARs or preview features needed?

**Step B — Reliable build:**
- Pin JDK distribution/build and Maven/Gradle versions.
- `javac --help` must include the target release.
- Build with `--release MIN_JAVA`; use a clean output directory.
- Pin dependencies/lockfiles, with offline/reproducible builds if required by policy.
- Separate main application sources from processor-generated code if targets differ.

**Step C — Binary verification:**
- Check the class major of all classes in the application/JAR.
- Inspect dependencies and transitive JARs.
- Use `jdeps` where appropriate to find JDK internal API dependencies or module dependencies.
- For multi-release JARs, verify class versions per folder.
- Enable appropriate lint/build errors rather than swallowing compatibility warnings.

**Step D — Runtime verification:**
- Run unit/integration tests on the minimum supported JDK.
- Run smoke tests on the JDK deployed in production.
- When supporting multiple JDKs, test a matrix from min to max according to risk.
- Check reflection, TLS, serialization, database drivers, native libraries, and file encoding/timezone.
- Evaluate performance/GC and security behavior on critical runtimes.

**Step E — Release:**
- Record JDK build, compiler flags, dependency manifest, and artifact SHA.
- Publish only if compilation, tests, and security scans pass.
- Have environment-specific canary/rollback procedures.

### 12.2. Example Platform-Agnostic CI Matrix

| Phase | Build JDK | Release Target | Runtime Test | Criteria |
| --- | --- | --- | --- | --- |
| Compile | JDK 25 | 17 | Not yet run | Build PASS, no Java 18+ APIs used |
| Minimum runtime | — | Artifact target 17 | Updated JDK 17 | Unit + integration PASS |
| Current LTS | — | Artifact target 17 | Updated JDK 21/25 | Smoke + compatibility PASS |
| Latest-feature check | — | Artifact target 17 | JDK 27 (if supported/trialed) | Detect behavior changes; does not replace LTS |

**Do not force every product to test every JDK** if the contract supports only one JDK; the matrix illustrates purposeful coverage. JDK 10 must not be included as a recommended production runtime.

### 12.3. How to Inspect an Entire JAR

A JAR containing many classes can include classes produced by build plugins or dependency shading. **`javap` on a single main class is not enough** to conclude every class version complies.

You can:
1. Run `jar tf application.jar` to list class entries.
2. Use a maintained bytecode tool or code that checks every `.class` entry by reading the major version at offsets 6–7.
3. Report any class exceeding the target and fail CI.
4. For multi-release JARs, apply separate policy rules to `META-INF/versions/N`; do not flag false positives for classes only used on runtime version N and up.
5. Check all dependencies on the final runtime classpath, not only your artifact's own classes.

**Class major does not verify platform APIs or semantic behavior**, so building with `--release` and running runtime tests remain necessary.

### 12.4. Do You Need to Install an Older JDK to Cross-Compile?

If a newer compiler supports target N, **`--release N` does not require installing JDK N separately just to check public platform APIs**. The current JDK ships the signature information required for supported releases.

However:
- To **actually test at runtime on Java N**, you need an approved, suitable runtime.
- For EOL releases, this lesson **does not recommend installing old runtimes for production** due to security requirements.
- If the compiler does not support N, you must use a supported toolchain or change the contract; `--release` does not download target SDKs from the internet.
- For annotation processors or third-party classpaths, separate build tooling may be needed.

## 13. Common Errors/Misconceptions and How to Handle Them

| Error / Misconception | Cause | Resolution |
| --- | --- | --- |
| "`--release` appeared in Java 10" | Feature debuted in JDK 9 / JEP 247 | Record history accurately; Java 10 is just a target |
| "`--release 10` works on every newer `javac`" | Compiler supports only limited previous releases | Run `javac --help` on the actual compiler |
| "JDK 17 can do `--release 25`" | Compiler cannot target future releases | Pick build JDK 25+ |
| "`-source/-target` are enough to block newer APIs" | They do not restrict platform API classes | Use `--release` |
| "Class major 54 means every API must be Java 10" | Bytecode format and API linking are separate checks | Verify `--release 10` + runtime tests |
| "A compiler that reads a Java 8 JAR can target any JDK" | Reader compatibility differs from target support | Read the `Supported releases` list |
| "`--release 10` allows calling `String.repeat`" | Java 11 API | Change API or raise minimum runtime |
| "Java 9 supports `List.copyOf`" | API debuted in Java 10 | `--release 9` must reject it |
| "`record` is Java 10 syntax" | Records standardized in Java 16 | Use Java 16+ target |
| "`var` works for all fields/parameters since Java 10" | Local variable type inference has strict rules | Use `var` in valid contexts |
| "Enable `--add-exports` to bypass `--release`" | `javac` disallows widening target release exports | Eliminate JDK internals |
| "Just running `javac` tests on the older runtime" | Compilation differs from execution | Set up a runtime test matrix |
| "`--release` downgrades dependency bytecode" | Compiler does not rewrite JARs | Choose compatible dependencies |
| "`--release` tests JNI/Reflection" | Dynamic linkage is outside static checks | Run integration tests and native checks |
| "Maven property automatically selects JDK" | Toolchain selection differs from target release | Configure JDK/toolchains separately |
| "Gradle `sourceCompatibility` equals `options.release`" | API validation is stronger in `--release` | Use `options.release` |
| "JDK 27 is newest so all its APIs are safe on Java 17" | Target 17 API differs from 27 | Keep `--release 17` when building |
| "One class showing `javap` major 61 checks the whole JAR" | Other classes may target newer versions | Scan the entire artifact |
| "Compilation success proves performance/security" | API/source checks say nothing about runtime security/behavior | Testing, monitoring, canary |
| "Release 10 unsupported so drop `--release`" | Toolchain lacks the target; the flag itself isn't wrong | Switch toolchain/migration plan, don't drop guardrails |
| "No need to clean output between two compile runs" | Stale classes cause false positives | Clean build or isolated output directories |
| "JDK 10 is still production-ready because `javac` targets 10" | Cross-compile capability is unrelated to support lifecycle | Use a supported JVM/runtime |
| "`--enable-preview` lets new previews run on old targets" | Preview follows current release/compiler | Don't rely on preview when older runtimes are required |
| "Newer JVMs always behave identically to older JVMs" | Behavioral compatibility differs from binary | Test integration and SLOs on runtime |

## 14. Exercises with Answers

### Exercise 1 — History

**Prompt:** Was `--release` first introduced in JDK 10 or JDK 9?

**Answer:** **JDK 9**, via **JEP 247 — Compile for Older Platform Versions**. The Java 10 module uses the flag to verify Java 10 features/APIs.

### Exercise 2 — Three Constraints

**Prompt:** What components does `javac --release 17` check?

**Answer:** Java 17 language grammar/features, class file format for release 17, and the allowed Java 17 platform API set (comprising Java SE + corresponding exported JDK APIs).

### Exercise 3 — Java 10 Classfile

**Prompt:** What is the class-file major version after compiling with `--release 10`?

**Answer:** **54**. Viewable with `javap -verbose` or by reading the bytecode header.

### Exercise 4 — Java 17 Classfile

**Prompt:** JDK 25 compiler builds with `--release 17`; what is the class-file major?

**Answer:** **61**, not 69. Java 25 is the **build JDK**, 17 is the target.

### Exercise 5 — Java 10 API

**Prompt:** Why is `List.copyOf(List.of(1))` rejected under `--release 9`?

**Answer:** `List.of` is from Java 9, but `List.copyOf` was added in Java 10. `--release 9` blocks post-Java 9 APIs.

### Exercise 6 — Java 11 API

**Prompt:** Is `"a".repeat(3)` accepted under `--release 10`?

**Answer:** No; `String.repeat` was added in **Java 11**. Use `--release 11` or implement a Java 10-compatible alternative if the old target is genuinely required.

### Exercise 7 — Java 10 Source

**Prompt:** Is `var s="hello";` valid in a local declaration under `--release 9`?

**Answer:** Not as Java 10 local variable inference. `var` was added as a restricted type name for local inference in Java 10.

### Exercise 8 — Records

**Prompt:** Why does `record Point(int x,int y) {}` fail to compile under `--release 10`?

**Answer:** Records were standardized after Java 10 (Java 16). `--release 17` accepts standard records.

### Exercise 9 — Compiler Too Old

**Prompt:** With `javac 17` installed, can you run `--release 25`?

**Answer:** No. A JDK 17 compiler cannot emit code targeting Java 25. Use JDK 25+ if the target is actually Java 25.

### Exercise 10 — Compiler Too New

**Prompt:** A future JDK compiler no longer supports `--release 10`. Should you remove the flag and use only `-target 10` "to avoid errors"?

**Answer:** No. That removes the API compatibility guardrail. Choose a toolchain supporting the target or plan to raise the minimum runtime.

### Exercise 11 — Old Runtime Reading New Class

**Prompt:** A major 61 class file is loaded by JVM 11. Result?

**Answer:** JVM 11 does not support Java 17 class files and typically throws `UnsupportedClassVersionError`. Run on Java 17+ or recompile for a target compatible with source/APIs.

### Exercise 12 — Class Major Does Not Prove API Level

**Prompt:** `-source 10 -target 10` emits major 54, yet source uses a Java 11 API. Will it definitely run on Java 10?

**Answer:** No. It can fail with `NoSuchMethodError`/`NoClassDefFoundError`. Use `--release 10` to catch platform API errors at compile time, and runtime tests for integration.

### Exercise 13 — Higher-Version Dependency

**Prompt:** The application targets Java 17, and a third-party library has class major 65. Does `--release 17` automatically downgrade it to major 61?

**Answer:** No. You must choose a dependency built for Java 17 or a matching library version, scan runtime artifacts, and test linkage.

### Exercise 14 — Reflection

**Prompt:** Does `--release` guarantee that every runtime plugin loaded by `Class.forName(configValue)` exists?

**Answer:** No. Class names are determined at runtime, requiring integration tests with actual plugin packages, classpath, and security policies.

### Exercise 15 — Checking Supported Versions

**Prompt:** Why shouldn't you hardcode "every `javac 27` supports 1–27"?

**Answer:** The Oracle `javac` manual specifies the current plus a **limited number of previous releases**. Obtain the exact list from `javac --help`, not from Java's historical age.

### Exercise 16 — Maven

**Prompt:** A POM has `<maven.compiler.release>17</maven.compiler.release>`, while Maven runs on JDK 25. What is the artifact target?

**Answer:** Provided the compiler supports the option, target Java 17. Maven running on JDK 25 does not automatically shift the target to 25; verify the actual compiler/toolchain and test on Java 17.

### Exercise 17 — Gradle Toolchains

**Prompt:** Gradle sets `languageVersion=25` and `options.release=17`. Do the two numbers have different roles?

**Answer:** 25 selects the build JDK/toolchain; 17 constrains Java source/API/class-file target. The project needs a Gradle version supporting JDK 25 and runtime tests on Java 17.

### Exercise 18 — CI Runtime Matrix

**Prompt:** A Java 17 target build PASSES on JDK 25. Do you still need to run tests on Java 17 if the contract supports Java 17?

**Answer:** Yes. Compilation does not verify runtime behavior, dependencies, security/OS differences, or dynamic loading.

### Exercise 19 — Preview

**Prompt:** Can you pass `--enable-preview` on JDK 25 alongside `--release 17` to use new preview syntax in a Java 17 app?

**Answer:** You cannot use preview language features of a newer build JDK as though they were standard features in an older target. Either avoid preview features or raise the minimum runtime.

### Exercise 20 — Modern Target

**Prompt:** Why should you use `--release 17/21/25` per product contract rather than forcing a Java 10 runtime just because you are studying Java 10?

**Answer:** Cross-compilation is a compatibility technique; the Java 10 runtime is past common update lifecycles. Products should use supported, security-patched JDKs with targets matching SLOs, dependencies, and real customers.

## 15. Lesson and Project Verification Checklist

- [ ] Distinguish Java 10 in the module title from modern production Java runtimes.
- [ ] Record history accurately: JEP 247 and `--release` started in JDK 9.
- [ ] Do not assume every compiler supports target Java 10 or all historical releases.
- [ ] Run `java --version`, `javac --version`, and `javac --help` on the real build runner.
- [ ] Only use a target N listed in `javac`'s `Supported releases`.
- [ ] Use `--release` instead of `-source/-target` when cross-compiling on JDK 9+.
- [ ] Do not mix `--release` with `-source`, `-target`, or flags that break platform encapsulation.
- [ ] Choose the target from the minimum supported **runtime**, not the newest JDK installed on a laptop.
- [ ] Understand `--release` checks language rules, platform APIs, and class-file version together.
- [ ] Know `var` and `List.copyOf` belong to Java 10; `String.repeat` to Java 11; standard records to Java 16.
- [ ] Use `javap -verbose` or class-file header scanning to verify major 54/55/61/... matches target.
- [ ] Do not call a major version check proof of full runtime compatibility.
- [ ] Check transitive dependencies, annotation processors, generated code, and JNI.
- [ ] Use `jdeps --jdk-internals` to detect some JDK internal dependencies (not all reflection).
- [ ] With Maven, use `maven.compiler.release` and record the actual compiler JDK/toolchain.
- [ ] With Gradle, distinguish `toolchain.languageVersion` from `options.release`.
- [ ] Clean output before testing failed compilations; avoid stale class files.
- [ ] Run unit/integration/smoke tests on the minimum supported runtime.
- [ ] If a runtime is EOL, plan to raise the target rather than forcing unsafe legacy builds.
- [ ] Do not use newer preview features to bypass older compiler targets.
- [ ] Run `CompatHello.java` with `--release 10` on a supporting compiler and check `[A, B]` + major 54.
- [ ] Run `ReleaseMatrixLab.java` with a full JDK supporting 9/10/11/17; verify exact **18 lines of stdout** on JDK 24.0.2.
- [ ] Publish artifacts only after both compiler compatibility and runtime verification PASS.

## 16. Conclusion

**`javac --release N` is a three-layer compilation contract:** source language level, class-file target, and platform APIs for release N. It lets a newer JDK build applications for an **older runtime still supported by the compiler** without accidentally calling newer APIs. In this Java 10 module's examples, `--release 10` accepts `var`/`List.copyOf` while `--release 9` does not; `--release 10` rejects Java 11's `String.repeat` and Java 16's `record`.

However, `--release` **does not have an immutable target list**. Always **read `javac --help` on the actual build JDK** to see supported releases instead of guessing from release years. Nor can it **test** third-party libraries, reflection, JNI, runtime behavior, operating systems, or production dependencies; matching CI runtime tests are required. When a target is no longer supported by the compiler or vendor, **choose a managed toolchain or raise the minimum runtime** rather than removing compatibility checks to make a build pass.

That is how to use `--release` appropriately with **actively updated JDKs today**, avoiding turning historical Java 10 examples into advice to deploy legacy runtimes.

## 17. References and Authoritative Sources

- [Oracle Java SE 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, supported previous releases, platform APIs, `--source`/`--target`, restrictions.
- [Oracle Java SE 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): recommendation for `--release`, target value limits, compatibility risks.
- [OpenJDK JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247): rationale for introducing `--release` in JDK 9, target API signatures.
- [OpenJDK JEP 182 — Policy for Retiring javac -source and -target Options](https://openjdk.org/jeps/182): policy on retiring compiler support as releases age.
- [Oracle Java SE 27 — javap Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html): `-verbose`, checking major version/class-file details.
- [Java Virtual Machine Specification — Class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html): magic/minor/major version, bytecode compatibility.
- [Oracle Java SE 25 — javax.tools.JavaCompiler](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): public Java Compiler API used in the lab.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): Java 10 `var`.
- [Oracle Java SE 10 — List.copyOf](https://docs.oracle.com/javase/10/docs/api/java/util/List.html#copyOf(java.util.Collection)): Java 10 immutable copy API.
- [Oracle Java SE 11 — String.repeat](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html#repeat(int)): new API in Java 11.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): records standardized in Java 16.
- [Apache Maven Compiler Plugin 3.15.0 — Setting the --release](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html): `maven.compiler.release` and Maven build caveats.
- [Gradle — JVM Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): configuring compiler JDK, `options.release`, and strict cross-compilation.
- [Gradle — Building Java and JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): difference between `sourceCompatibility`/`targetCompatibility` and `options.release`.
