# Class File Compatibility Limits and Preview Feature Lifecycle in Java 27

**Preview features** allow developers to test a Java design that is fairly completely specified and implemented, yet **has not become a permanent part of the platform**. In return, programs using preview must accept **strict compatibility constraints tied to a specific Java release**, the risk of API/syntax changes, and explicit build/runtime configuration responsibilities.

In **Java 27** (released September 15, 2026), the key rules to remember are:

- Standard class files compiled for Java 27 have version **`71.0`** (*major.minor*).
- Class files depending on preview features **of Java 27** have version **`71.65535`**.
- A Java 27 JVM loads a `71.65535` class file only when **`--enable-preview` is enabled**.
- A preview class file from **Java 26 (`70.65535`)** cannot be loaded by a Java 27 JVM, even with `--enable-preview` enabled.
- Enabling preview in the compiler **does not mean** every class file in the build automatically gets minor version `65535`; you must inspect **classes that actually depend on preview** and the final artifact.
- Preview, incubator, experimental, and final **are distinct statuses** with different access mechanisms, lifecycles, and risks.

This lesson belongs to the **Controlled Experimental Features** chapter in the **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge** module. The content follows the rules of the **Java SE 27** specification and currently supported JDK tools. Examples use **JEP 532** as a preview case currently existing in Java 27; **do not** apply outdated preview syntax from earlier Java releases as if it were still current syntax.

## 1. First: what does Java "preview" mean?

A preview feature is a feature with a **complete design, specification, and implementation for public testing**, but **no commitment to remain unchanged in future releases**.

Goals of the preview cycle:

1. Gather feedback from real applications, not just prototypes.
2. Uncover flaws in language consistency, the type system, or API usability.
3. Give frameworks, IDEs, analyzers, and build tools time to adapt.
4. Refine the specification before deciding whether it becomes a stable feature.
5. Retain the option to **continue previewing, become final, or be removed** if unsuitable.

Preview features are **not enabled by default** during build/execution. Users accept the risk through explicit configuration.

This does not mean "preview is just half-baked code that doesn't run": it is shipped in a **feature release** for real-world testing. However, it should not be placed into the core API of a long-lived library without clearly publishing **the required JDK and upgrade plan**.

## 2. Classification: preview, incubator, experimental, and final

| Status | Characteristics | Typical enablement | Risks to recognize |
| --- | --- | --- | --- |
| **Preview language/VM feature** | Non-permanent language/VM feature; specified for the release | `--enable-preview` at compile and run time | Syntax/semantics may change; preview class file is release-bound |
| **Preview API** | Library API provided for trial before becoming final | `--enable-preview` when using the preview API, per JDK contract | API may change name, behavior, or signature |
| **Incubator module** | Module containing non-final APIs, distributed for feedback | Usually requires adding module via `--add-modules` | Module/API may change, be replaced, or be removed |
| **Experimental VM feature** | JVM-level experimental option/runtime capability | Configure corresponding VM option, sometimes unlocking experimental options | Behavior/performance/flags may change by JVM |
| **Final/standard** | Included in the official standard/API | Typically requires no preview flag | Must still consider minimum release and API/dependency compatibility |

**Do not conflate** the following flags:

- `--enable-preview`: accepts preview features of the **current release**.
- `--add-modules jdk.incubator.vector`: requests that the specific incubator module be resolved if present in the running JDK.
- `-XX:+UnlockExperimentalVMOptions`: allows configuring certain VM options marked experimental; **does not enable preview language features**.
- `--enable-native-access`: grants permission to perform native access to specified modules; **not a preview flag**.

For features that are already final, stop instructing learners to always pass `--enable-preview` out of habit from older releases.

## 3. Features still in experimental stages in Java 27

According to the JDK 27 release details from **September 15, 2026**, the relevant JEPs include:

| JEP | Feature | Status in JDK 27 |
| --- | --- | --- |
| **JEP 532** | Primitive Types in Patterns, `instanceof`, and `switch` | **Fifth Preview** — language feature |
| **JEP 531** | Lazy Constants | **Third Preview** — library API |
| **JEP 533** | Structured Concurrency | **Seventh Preview** — library API |
| **JEP 538** | PEM Encodings of Cryptographic Objects | **Third Preview** — library API |
| **JEP 537** | Vector API | **Twelfth Incubator** — `jdk.incubator.vector` module |

This reflects the **status specifically in JDK 27**. Round numbers like "Third/Fifth/Seventh/Twelfth" are not JAR version numbers, do not guarantee the next release will be final, and do not mean users need to install multiple versions of the API side by side.

Two other JDK 27 JEPs, such as **G1 as the default collector in all environments (JEP 523)** and **Compact Object Headers by Default (JEP 534)**, are not listed as preview in this table; do not automatically label every new feature as preview.

**Lesson scope:** we use JEP 532 to demonstrate **class file versions and preview flags**. Preview/incubator APIs from other JEPs are mentioned only for status classification, without attempting to reproduce unfinalized syntax or use them as stable design solutions.

## 4. Header structure of a .class file

According to the Java Virtual Machine Specification (JVMS), a class file starts with these fields:

```text
Byte offset   Size         Field                 Java 27 example
0             4 bytes      magic                 0xCAFEBABE
4             2 bytes      minor_version         0 or 65535
6             2 bytes      major_version         71
8             2 bytes      constant_pool_count   Class-dependent
...           ...          remaining bytes       metadata, bytecode...
```

Multi-byte numbers in a class file are stored in **big-endian** order. The pair `major_version` and `minor_version` determines the class file format version:

```text
version = major_version.minor_version
        = 71.0       (regular Java 27 class)
        = 71.65535   (Java 27 preview-dependent class)
```

**Major version is not a Maven/Gradle version or JAR manifest attribute.** It belongs to each individual class file. A JAR can contain multiple class files compiled for different releases, so inspecting a single class does not guarantee the entire JAR is safe for the target runtime.

### 4.1. Do not confuse "class file version" with "Java version"

| Java SE release | Standard class file major | Preview class file |
| --- | ---: | --- |
| Java 17 | 61 | 61.65535 when using Java 17 preview |
| Java 21 | 65 | 65.65535 when using Java 21 preview |
| Java 23 | 67 | 67.65535 when using Java 23 preview |
| Java 24 | 68 | 68.65535 when using Java 24 preview |
| Java 25 | 69 | 69.65535 when using Java 25 preview |
| Java 26 | 70 | 70.65535 when using Java 26 preview |
| **Java 27** | **71** | **71.65535** |

For class files from Java 12 onward (major 56 and up), the JVMS specifies that minor may only be **0 or 65535**. Earlier Java releases had historical uses for other minor values, but those are not the class file formats generated when compiling modern Java 27 applications.

### 4.2. Version indicates format, not all runtime requirements

A `65.0` class file can usually be loaded on JVM 27 because the current JVM supports older formats; however, the program may still fail if:

- A required API is absent or was removed from the runtime.
- An accompanying dependency only supports a newer JDK.
- Module/service configuration is incorrect.
- Native code or OS dependencies are incompatible.
- Security rules or access permissions changed.

Therefore, **major/minor is a necessary condition for class loading**, not a guarantee that all behaviors/ABIs/APIs are compatible.

## 5. Special rule for minor version 65535

Java SE 27 JVMS specifies:

1. `71.0`: standard Java 27 class file.
2. `71.65535`: preview-dependent class file of **Java 27**; JVM 27 loads it only when `--enable-preview` is enabled.
3. `70.65535`, `69.65535`, ...: preview class files **from older releases**; JVM 27 **will not** load them, even with preview enabled.
4. `72.0` or higher: class file from a release newer than JVM 27 supports; JVM 27 will not load it.
5. A `71.0` class does not need `--enable-preview` merely to pass the **class file version** check (though dependencies/APIs it uses must still be considered).

Here, 65535 = `0xFFFF` — a sentinel value in the 16-bit unsigned `minor_version` field. It is not a "patch number" and does not mean "preview number 65535".

### 5.1. Why is preview hard-locked to the release?

Suppose a class is compiled with JDK 26 and uses Java 26 preview syntax. When JDK 27 is released, that syntax may:

- Remain in preview but **be revised**.
- Become final syntax with differences.
- No longer be supported.
- Keep the same syntax while changing related runtime/metadata rules.

Allowing Java 27 to run a Java 26 preview class under normal binary compatibility could **silently apply the wrong semantics**. The major/minor rule forces maintainers to **recompile and verify** against Java 27.

## 6. Class file loading compatibility table

This table focuses on **class file version rules**, assuming the class is valid and other required dependencies are available:

| Artifact/class file | JVM 26, preview off | JVM 27, preview off | JVM 27, preview on |
| --- | --- | --- | --- |
| `70.0` (Java 26 stable) | Format accepted | Format accepted | Format accepted |
| `70.65535` (Java 26 preview) | No | **No** | **No** |
| `71.0` (Java 27 stable) | **No**, major too new | Format accepted | Format accepted |
| `71.65535` (Java 27 preview) | **No**, major too new | **No** | **Format accepted** |
| `72.0` (compiled for release after 27) | No | No | No |

On a JVM **after Java 27**, a `71.0` class generally belongs to a prior format generation and can be supported. However, **`71.65535` does not automatically become valid on a subsequent release** even if the new runtime enables `--enable-preview`: the preview minor is bound strictly to Java 27.

### 6.1. Enabling preview does not upgrade the JVM

`java --enable-preview` only enables preview features of the **running JDK**. It **does not**:

- Let JVM 26 understand `71.0` class files.
- Let JVM 27 understand `72.0` class files.
- Let JVM 27 run Java 26 preview class `70.65535`.
- Activate an incubator module when that module is unresolved.
- Repair broken bytecode or missing dependencies.

This is a critical distinction between **authorization to use preview** and **capability to read a class file format**.

## 7. Compiling preview code in JDK 27

To compile a **Java 27 preview language feature**, invoke the JDK 27 compiler with:

```bash
javac --enable-preview --release 27 -d out PreviewLongSwitch.java
```

Or:

```bash
javac --enable-preview -source 27 -d out PreviewLongSwitch.java
```

In both forms, **`--enable-preview` must accompany `--release 27` or `-source 27`**. When restricting language level, standard APIs, and class-file target simultaneously, `--release` is generally preferable.

You cannot use JDK 27 to enable **preview language features of an older release** via:

```bash
# Not a valid workflow for compiling Java 26 preview features:
javac --enable-preview --release 26 PreviewLongSwitch.java
```

The rule is **preview of the current JDK**, not a mechanism to "pick any preview from history".

### 7.1. Compiling does not guarantee running

After generating a preview-dependent class, the runtime also requires:

```bash
java --enable-preview -cp out PreviewLongSwitch
```

If `--enable-preview` is omitted, JVM 27 rejects the preview class; the error occurs at class loading time, rather than "running with the feature silently turned off".

**Compile flags and runtime flags are two separate steps.** Successful Maven/Gradle compilation with preview does not guarantee JUnit, the IDE launcher, the app inside Docker, or `JavaExec` also have it enabled.

## 8. Real Java 27 example: long in switch (JEP 532)

Java 27 JEP 532 allows using **primitive types** in new ways in `switch` and pattern matching. The snippet below uses `long` as the selector of a switch expression, a case requiring preview in Java 27.

Create `PreviewLongSwitch.java`:

```java
public final class PreviewLongSwitch {

    private PreviewLongSwitch() {}

    static String classify(long value) {
        return switch (value) {
            case 0L -> "zero";
            case long n when n < 0L -> "negative";
            default -> "positive";
        };
    }

    public static void main(String[] args) {
        System.out.println(classify(-7L));
        System.out.println(classify(0L));
        System.out.println(classify(27L));
    }
}
```

Compile and run with **JDK 27**:

```bash
javac --enable-preview --release 27 -d out PreviewLongSwitch.java
java --enable-preview -cp out PreviewLongSwitch
```

Output:

```text
negative
zero
positive
```

Analysis:

- `switch (value)` has a `long` selector rather than `int`.
- `case long n when n < 0L` creates a guarded type pattern.
- `case 0L` handles the exact 0 case.
- `default` handles positive values.
- The lesson here is **preview lifecycle and class-file boundaries**, not a recommendation to use this syntax in a public library needing multi-JDK compatibility.

### 8.1. Compiler warnings are a review signal

When preview is used, `javac` may emit notices/warnings reminding you that the code uses an unfinalized feature. JDK guides describe inspecting detailed messages with `-Xlint:preview` when needed.

Do not **hide all preview warnings** in the pipeline by default. Enabling preview should be an explicit team decision, paired with tests and documented release support; if you want to enforce `-Werror`, test it on the exact Java 27 compiler to understand how warnings are categorized and how the toolchain interacts.

## 9. Reading class-file major/minor with javap

The JDK provides `javap -verbose` to inspect metadata of a compiled class:

```bash
javap -verbose -classpath out PreviewLongSwitch
```

In the output, look for:

```text
minor version: 65535
major version: 71
```

These are the two lines illustrating expected values for a Java 27 preview class; `javap -verbose` also displays plenty of other metadata such as constant pool, flags, and bytecode.

An example **not using preview**:

```java
public final class StableGreeting {
    public static void main(String[] args) {
        System.out.println("Java 27 stable class");
    }
}
```

Compile with:

```bash
javac --release 27 -d out StableGreeting.java
javap -verbose -classpath out StableGreeting
```

Expected version fields:

```text
minor version: 0
major version: 71
```

**Important:** two classes can target the same Java 27 release yet **only classes depending on preview** require the preview version. Do not conclude that an entire output directory or JAR is preview just because a compiler invocation included `--enable-preview`.

### 9.1. Checking a specific .class file

```bash
javap -verbose out/PreviewLongSwitch.class
```

Direct file path syntax helps analyze artifacts not on the runtime classpath. For multi-release JARs, select the **exact entry** by version before drawing conclusions; passing a JAR via `javap`'s classpath may inspect only the base version entry.

## 10. Accurately reading class file headers with standard APIs

If you want to write your own class file scanner, you only need to read the first 8 bytes to identify magic/major/minor. Using `DataInputStream` suffices for this purpose and **does not load the class into the JVM**.

Create `ClassFileHeader.java`:

```java
import java.io.DataInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ClassFileHeader {

    private static final int CLASS_MAGIC = 0xCAFEBABE;

    private ClassFileHeader() {}

    public static void main(String[] args) throws IOException {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                    "Usage: ClassFileHeader <file.class> ...");
        }

        for (String name : args) {
            inspect(Path.of(name));
        }
    }

    private static void inspect(Path classFile) throws IOException {
        try (DataInputStream input =
                     new DataInputStream(Files.newInputStream(classFile))) {

            int magic = input.readInt();
            if (magic != CLASS_MAGIC) {
                throw new IOException("Not a .class file: " + classFile);
            }

            int minor = input.readUnsignedShort();
            int major = input.readUnsignedShort();

            boolean preview = minor == 65535;
            System.out.printf("%s: %d.%d%s%n",
                    classFile, major, minor,
                    preview ? " (preview)" : "");
        }
    }
}
```

Example commands:

```bash
javac --release 27 -d out ClassFileHeader.java
java -cp out ClassFileHeader \
  out/StableGreeting.class \
  out/PreviewLongSwitch.class
```

Output (paths depend on OS):

```text
out/StableGreeting.class: 71.0
out/PreviewLongSwitch.class: 71.65535 (preview)
```

Advantage: the program **reads the header as data**, so it does not need preview enabled to **inspect existing files**. It does not invoke `Class.forName` and does not execute bytecode of the scanned class.

Limitations: this example reads only the first 8 bytes, **does not validate the full class format**, and does not handle scanning JARs, ZIP entries, multi-release JARs, or artifact signature verification. When building a real scanner, extract/read each class entry according to format rules and validate against malicious inputs.

### 10.1. Class-File API is the modern choice for deep tooling

Java 27 also provides **`java.lang.classfile`** (*Class-File API*, which became a standard API in JDK 24). It supports structured parsing and transformation of class files, more convenient than manually parsing constant pools and attributes if you need analysis beyond the header.

Fragment inside a Java 27 tool:

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Path;

var model = ClassFile.of().parse(Path.of("out/StableGreeting.class"));
System.out.println(model.majorVersion()); // 71
System.out.println(model.minorVersion()); // 0

int previewMarker = ClassFile.PREVIEW_MINOR_VERSION; // 65535
```

This is a **fragment inside a method handling `IOException`**, not a standalone file. Its goal is to point to the current Java SE API, **not using internal `com.sun.tools.classfile` APIs**.

## 11. "UnsupportedClassVersionError" is not always caused by preview

When the JVM cannot load a class file of an unsupported version, you may see `UnsupportedClassVersionError`. Distinguish:

| Situation | Root cause | Handling |
| --- | --- | --- |
| JVM 26 loads `71.0` class | Major too new | Use runtime 27 or compile for a supported release if code/APIs allow |
| JVM 27 loads `71.65535` with preview off | Preview class of right JDK, not enabled | Enable `--enable-preview` **per policy** or remove preview from artifact |
| JVM 27 loads `70.65535` | Preview class of **JDK 26** | Recompile under JDK 27, update syntax/APIs |
| JVM 27 loads `71.0` but library missing | Class version valid, dependency issue | Inspect module path/classpath and libraries |
| JVM 27 fails to load due to malformed bytecode | Not merely a preview issue | Inspect generators/bytecode transformers, build cache |

Exact error messages vary by JVM and failure point. Do not fix by adding `--enable-preview` to every command line when **major is too new** or **preview major belongs to another release**.

## 12. --release and compatibility with lower JDKs

`javac --release N` compiles sources against the **language, class-file format, and public APIs of release N** supported by the compiler.

For example, a library that must run on Java 21 while built with JDK 27:

```bash
javac --release 21 -d out StableGreeting.java
javap -verbose -classpath out StableGreeting
```

Resulting class file in this example:

```text
minor version: 0
major version: 65
```

Choosing `--release 21` does not automatically make all runtime dependencies compatible with Java 21. Every JAR, annotation-generated class, plugin, and native dependency must still be verified separately.

**There is no valid "`--release 21 --enable-preview` on JDK 27 to get Java 21 preview" mode.** Preview language features are enabled for the **running JDK release**, while sources compiled for older releases must use solutions finalized in those older releases.

### 12.1. -source/-target is not a complete substitute

`-source` sets language rules; `-target` controls class-file version. When you need to ensure code does not reference **Java SE APIs introduced after the target release**, prefer `--release` per the compiler contract.

Do not manually edit `major_version` with a hex editor or bytecode transformer just to run a class on an older JDK. New instructions, constant pool entries, APIs, or semantics may still be incompatible even if you alter two bytes in the header.

## 13. Preview language and preview API do not necessarily leave the same footprint

You must distinguish **source syntax**, **API references**, and **class-file version**:

- Using a **preview language feature** may require the compiler to mark the class file as preview-dependent for that release.
- Using a **preview API** may require matching compiler/runtime configuration and API version, even though the source looks like a normal method call.
- Not every preview-related call site carries identical metadata or class-loading paths; inspect the **actual artifact**, JEP, and Javadoc.
- A `71.0` class file alone does not prove a project has zero dependencies on **preview APIs**, incubator modules, unfinalized libraries, or runtime privileges. Therefore, a header scanner is **one quality gate**, not comprehensive compatibility testing.

Examples of JDK 27 preview API names to check via JEP/Javadoc: **Structured Concurrency (JEP 533)** and **Lazy Constants (JEP 531)**. This lesson does not write code calling those APIs because they remain in preview; using them in real products requires separate evaluation of upgrade policies.

## 14. Lifecycle of a preview feature: no "automatic final"

A feature can go through multiple rounds:

```text
JEP Proposal
    │
    ▼
Preview round 1 (JDK N)
    │
    ├──► Preview round 2 (JDK N+1)
    │           │
    │           ├──► Preview round 3, ... (subject to change)
    │           │
    │           └──► Final
    │
    ├──► Final (if design is mature enough)
    │
    └──► Removed/Withdrawn/Redesigned (if unsuitable)
```

Each preview round is a **commitment for the current release**, not a promise that JDK N's preview will stay unchanged in JDK N+1.

| Status | What users should do |
| --- | --- |
| New JEP in first preview round | Read JEP/spec, try in experimental branch, and submit feedback |
| JEP in a subsequent preview round | Compare new JEP with previous round, update source and tests |
| JEP becomes final | Migrate to final standard API/syntax, remove preview flag if no longer needed |
| JEP removed or replaced | Rewrite dependent parts, remove obsolete imports/syntax/options |
| Application JDK changes while JEP remains preview | **Recompile** with new release; do not reuse old preview class files |

**Do not guess lifecycle from preview round counts:** "Seventh Preview" does not guarantee it will become final in the eighth round. JDK 27 has preview APIs that have gone through many rounds, yet their status remains preview in this exact release.

### 14.1. JEPs, specifications, and release notes play different roles

- **JEP:** goals, motivation, change history, status, and design rationale.
- **Java Language Specification / JVM Specification:** language rules or class-file semantics in force for the release.
- **Java SE Javadoc:** specific APIs, exceptions, annotations, and usage permissions.
- **JDK release notes:** release-time changes, compatibility warnings, and removals.
- **Migration guide:** impact on legacy code and practical upgrade steps.

A blog tutorial from last year may use syntax valid for a **previous preview round** that is no longer valid in Java 27. Under the goal of "only knowledge still valid today", look up the JEP/JLS of the exact version rather than blindly copying old snippets.

## 15. Upgrading preview code from Java 26 to Java 27

Suppose an application uses a JEP that was in preview on Java 26, and the team wants to move to Java 27.

**Do not** merely swap the image from JDK 26 to 27:

```text
Old artifact:
  class file 70.65535
          │
          ▼
  JVM 27 --enable-preview
          │
          └──► Rejected: preview of an older release
```

Appropriate workflow:

1. Identify the preview feature used and the **corresponding Java 27 JEP**.
2. Compare changes in APIs, type rules, syntax, modules, and feature scope.
3. Verify build tools, IDEs, formatters, and static analyzers support Java 27.
4. Recompile **from source** using JDK 27 with `--enable-preview --release 27` if the feature is still in preview.
5. Inspect the new artifact's class files: preview-dependent classes must correspond to **71.65535**.
6. Run tests, integration tests, and workloads on **JDK 27** with runtime flags.
7. Run canary/staging before replacing production rollout (if organizational policy permits preview).
8. Update the compatibility matrix and explicitly state the JDK 27 requirement when releasing the artifact.

If syntax or APIs changed, you must **fix the source**; do not expect a simple recompile to always succeed.

### 15.1. What if the feature became final in the new release?

When a feature becomes final:

- Find the **actual final syntax/API**, do not assume the preview code stays identical.
- Update and compile under the final release **without `--enable-preview`** if the code uses no other previews.
- Re-inspect bytecode/JARs, and add tests comparing critical semantics.
- Do not expect previously built `70.65535` class files to automatically work on JVM 27 just because a seemingly similar feature is now final.

**Source compatibility** and **class file compatibility** are two distinct matters. A feature becoming final does not change minor versions on older preview class files back to 0.

## 16. Upgrading from Java 27 to a future release

Suppose the system later moves from Java 27 to Java 28:

| Artifact | Compatibility to expect |
| --- | --- |
| `71.0` class using only stable APIs | Likely still compatible at class-file format level, though dependencies must be tested |
| `71.65535` class | **Cannot** be loaded directly on JVMs released after Java 27 |
| Source using JEP 532/JEP 531/JEP 533/JEP 538 | Must check the status and changes of each JEP in the new release |
| Artifact with only stable classes, yet runtime flags still pass `--enable-preview` | Not proof of preview dependency; flag can be removed after auditing |

Do not predict in advance that Java 28 will **definitely** finalize or keep any given API unchanged: when preparing an upgrade, inspect the published Java 28 documentation. What can be stated from the JVMS is that **preview class files are tied to their exact release**.

## 17. API boundary: why is preview riskier when publishing a library?

For internal applications, a team can lock **source, compiler, container image, and runtime** to JDK 27. For a **public library**, consumers may run:

- Java 21 or 25 (cannot understand class-file major 71).
- Java 27, but without permitting `--enable-preview`.
- A JDK after Java 27, where `71.65535` preview classes are rejected.
- A build tool or analyzer that does not yet support preview syntax.

If the library's public API carries preview API types or contracts, the dependency can **bleed into consumer source code**, even when consumers do not use preview syntax directly.

### 17.1. Strategy to isolate preview

```text
            Stable application/core
                    │
        Stable API, clear contract
                    │
                    ▼
          preview-adapter module
                    │
           JDK 27 + preview flags
                    │
                    ▼
             Preview feature
```

Principles:

1. Separate preview from long-term public APIs whenever possible.
2. Use stable interfaces at the boundary; minimize exposing preview types.
3. Clearly document which artifacts are solely for **JDK 27 with preview enabled**.
4. Maintain adapter tests against the exact JDK and current preview round.
5. Have a fallback path built on standard APIs if the preview is removed/changed.
6. Do not accidentally pull preview features into the shared dependency graph of all consumers.

This isolation does not remove preview limits; it **limits the scope of changes** needed when upgrading the JDK.

### 17.2. Dependency documentation must be explicit

If a preview artifact must be distributed, minimum details include:

- **Exact JDK/Java SE release** (Java 27), not merely "Java 17+".
- Required compile/runtime flags.
- JEP and preview round in use.
- Which modules/JARs contain preview-dependent classes.
- Which JDK and application combinations were tested.
- Support/migration plan when the next Java release arrives.
- Security update policy and experimental environment deployment guidelines.

## 18. Multi-release JARs do not eliminate preview constraints

A multi-release JAR can contain classes for multiple Java versions:

```text
library.jar
  ├── META-INF/MANIFEST.MF
  ├── com/example/Api.class                    (base)
  └── META-INF/versions/27/com/example/Api.class
```

When declared and packaged according to the **multi-release JAR specification**, the runtime selects the class matching the running Java version. However:

- If `META-INF/versions/27/...` contains **`71.65535`**, it is valid only on **JVM 27 with preview enabled**.
- On a JVM after 27, the multi-release lookup algorithm may **still select version 27** if no higher override exists, encountering an older release's preview class and failing.
- A `65.0` base entry cannot rescue the runtime once a higher versioned entry is selected and fails to load.
- The JAR manifest and entry path do not magically turn a preview class into a stable class.

Therefore, do not view multi-release JARs as a way to package **universal preview APIs across all JDKs**. If multiple runtimes must be supported, prefer separate artifacts or ensure the entries actually selected never contain preview class files outside controlled test environments.

### 18.1. jdeps/javap and multi-release entries

Inspection tools must distinguish **base version** from **versioned entries**. Use:

```bash
jar --list --file library.jar
javap -verbose -classpath library.jar com.example.Api
```

These commands assist inventory, yet **checking a single class lookup from the classpath is insufficient** for a multi-release JAR. With `javap`, you can pass `--multi-release 27` or point directly to the entry via a URL format supported by `javap` docs to inspect the exact version. For comprehensive scanning, open the JAR as a ZIP and inspect **all `.class` entries**, including those under `META-INF/versions/`.

## 19. Gradle: enabling preview in a controlled manner

With Gradle Kotlin DSL, an example fragment in `build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
```

Meaning:

1. Java toolchain selects the JDK 27 compiler.
2. `options.release.set(27)` controls source/API/bytecode target.
3. `compilerArgs` enables preview for Java compile tasks in scope.
4. Test JVMs require `--enable-preview` when loading preview classes.
5. `JavaExec` tasks require the corresponding runtime flag.

**This configuration is for deliberate application**, not advice to enable preview in every project. In practice you must also:

- Confirm the Gradle wrapper **supports JDK 27** both for running Gradle and toolchain provisioning.
- Confirm the JUnit engine, formatter, annotation processors, and analyzers support Java 27 sources/class files.
- Check tasks beyond `JavaCompile`/`Test`/`JavaExec` (custom `integrationTest` tasks, shadow JARs, native image, IDE run configurations...).
- Control flags in the **container launcher** if the artifact is deployed.
- Separate preview modules from stable source sets/artifacts whenever possible.

### 19.1. Enable only on the module needing experimentation

In a multi-module monorepo, do not apply `subprojects { ... --enable-preview ... }` across the whole build if only one module uses preview. Keep stable production modules as independent as possible, with a quality gate blocking `71.65535` classes from disallowed artifacts.

If a single source set mixes stable and preview code, the compiler may still produce `71.0` classes for files not depending on preview; nevertheless, **explicit module separation** makes dependency scope and runtime flags much easier to govern.

## 20. Maven: configuring compiler and test runtime for the same release

In Maven, a **condensed** configuration example:

```xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <compilerArgs>
                    <arg>--enable-preview</arg>
                </compilerArgs>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.4</version>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

These are only **elements inside a POM**; a real `pom.xml` needs complete structure, dependencies/test engine, and plugin versions verified on the project. Plugin versions are written **explicitly as configuration examples**, not as claims that they are the latest versions or guaranteed compatible with all Java 27 features.

Items to verify:

- Maven actually runs with the appropriate JDK/toolchain.
- Compiler plugin passes `--enable-preview` to the right `javac 27`.
- Surefire passes the flag to the **forked test JVM**.
- If using Failsafe, configure its integration tests separately.
- `exec:java`, IDE launchers, Docker `java -jar`, or framework run plugins may require **different** ways to pass preview flags.
- If JaCoCo or bytecode analyzers report class version errors, verify versions supporting JDK 27; do not disable bytecode verification to mask the issue.

### 20.1. Separating experiments from release builds

A safer policy when an organization publishes widely used libraries:

- Main modules: build without preview, using stable APIs.
- Experimental modules: conditionally configure preview via a separate profile/project.
- Tests of experimental modules: run on **exact JDK 27**.
- Publishing: block or clearly classify preview artifacts; do not accidentally push to shared repositories.
- CI: maintain a test job migrating from Java 26 preview to Java 27 preview when assigned to upgrade the JDK.

## 21. Other tools: java, jshell, javadoc, IDE, and containers

| Tool/context | Configuration to consider |
| --- | --- |
| `javac` | `--enable-preview --release 27` |
| `java` classpath | `java --enable-preview -cp out Main` |
| `java` JAR | `java --enable-preview -jar app.jar` |
| `java` module | `java --enable-preview --module-path mods -m module/main.Class` |
| `jshell` | `jshell --enable-preview` |
| `javadoc` | `javadoc --enable-preview --source 27 ...` if docs include preview constructs |
| Unit/integration tests | Preview flag must be on the **test JVM** loading preview classes |
| IDE | Select matching JDK/language level, enable preview in compiler **and run configurations** |
| Docker/Kubernetes | JDK 27 runtime image and `java` command line enabling preview if artifact requires it |

**There is no guarantee** that the IDE automatically passes Gradle flags to every custom run configuration, or that containers run the same Java runtime as the developer machine.

### 21.1. Docker entrypoint example

```dockerfile
# Illustrative snippet: use an organization-verified JDK 27 base image.
# FROM <trusted-java27-runtime-image>

COPY app.jar /app/app.jar
ENTRYPOINT ["java", "--enable-preview", "-jar", "/app/app.jar"]
```

This is a **launch command** fragment, not a directly buildable Dockerfile because the actual `FROM` line is commented out. Real systems must choose a trusted runtime image, apply security patches, and verify dependency compatibility as well.

If production is not allowed to use preview, you must **remove preview code from the artifact** and **remove the flag from `ENTRYPOINT`**, not merely delete `--enable-preview` and expect the JVM to cope.

## 22. Quality gate: detecting preview class files before release

A release pipeline should know its **release target and preview policy**.

Example workflow:

```text
Source + JDK 27 toolchain
       │
       ├─► javac (stable/preview policy)
       │
       ▼
Generated .class / packaged .jar
       │
       ▼
Scan major/minor version of ALL .class entries
       │
       ├─ major > supported target   ──► FAIL
       ├─ minor = 65535, policy bans ──► FAIL
       ├─ minor = 65535, policy allows
       │      ├─ major == target's class major? ──► continue
       │      └─ other? ──────────────────────────► FAIL
       └─ regular class ──────────────────────────► continue
                          │
                          ▼
                 Integration tests
                          │
                          ▼
                     Release/canary
```

When building a scanner, note:

1. Scan **all JARs/classes belonging to final runtime dependencies**, not just classes from source modules.
2. Scan multi-release entries as well.
3. Account for class files generated by annotation processors and bytecode generators.
4. Read `u2 minor_version` at offset 4 and `u2 major_version` at offset 6 accurately; verify `CAFEBABE`.
5. Enforce policy per artifact; preview might be allowed in a test fixture while banned in a public library.
6. Separate the **class-file gate** from the **dependency/API gate**: not all preview API usages can be spotted solely via the minor version marker.

### 22.1. CI report sample

```text
Target runtime: Java 27
Preview policy: forbidden for public-library artifacts

artifact: core-api.jar
  class files scanned: 164
  max major: 71
  preview marker (minor=65535): 0
  decision: PASS

artifact: preview-adapter.jar
  class files scanned: 13
  preview marker (minor=65535): 2
  preview release: Java 27
  decision: ISOLATED / NOT PUBLISHED TO STABLE REPOSITORY
```

This is **illustrative report data**, not actual output from a repository run. CI must generate reports from real bytecode and store the policy for the corresponding release.

## 23. Practical testing at version boundaries

A useful test matrix:

| Test | Expectation |
| --- | --- |
| Compile `StableGreeting.java` with `--release 27` | Succeeds, `71.0` |
| Compile `PreviewLongSwitch.java` without `--enable-preview` | Compiler rejects preview syntax |
| Compile `PreviewLongSwitch` with `--enable-preview --release 27` | Succeeds, `71.65535` |
| Run `PreviewLongSwitch` on JVM 27, preview off | JVM refuses to load preview class |
| Run `PreviewLongSwitch` on JVM 27, preview on | Runs and prints three lines as shown |
| Run `71.0` class on JVM 26 | Class version too new |
| Feed `70.65535` class to JVM 27, preview on | Refused to load |
| Compile stable source with `--release 21` (if toolchain supports) | `65.0` class |
| Test preview code in Gradle/Maven | Test JVM also receives preview flag |
| Scanner scans packaged JAR | Does not miss generated/MR-JAR entries |
| Upgrade JDK 27 to next release | Preview code recompiled and retested, not reusing old artifacts |

There is no need to **deliberately tamper with bytecode** to craft invalid-version classes for tests. You can use valid artifacts compiled by the corresponding JDKs inside a controlled test environment.

## 24. Common errors and misconceptions

| Misconception | Reality | How to address |
| --- | --- | --- |
| "Java 27 means class version 27" | Java 27 uses major **71** | Check JVMS/javap |
| "`--enable-preview` makes the JVM read any newer class" | JVM 27 still caps max major at 71 | Use the matching runtime release |
| "Java 27 can run Java 26 preview" | `70.65535` is rejected on Java 27 | Recompile/migrate source |
| "Enabling preview once avoids needing it at runtime" | Compile and run are two processes | Configure both compiler and launcher |
| "`--release 21 --enable-preview` uses old preview" | Preview is only for the current JDK release | Use final APIs of the older target |
| "The whole JAR is preview if the compiler had the flag" | Marker is **per class file** | Scan the actual artifact |
| "A `71.0` class cannot relate to preview" | It may have unstable runtime dependencies/APIs | Add dependency/API checks |
| "`71.65535` class works on Java 28 if preview is on" | Preview is bound strictly to Java 27 | Recompile for the new release |
| "A finalized feature allows running old preview bytecode" | Old preview marker remains version-locked | Recompile using final syntax/API |
| "Incubator module needs `--enable-preview`" | Incubator has its own module mechanism | Use proper module path and add-modules |
| "Experimental VM option equals preview JEP" | VM-level experimental flags differ from preview class-file contracts | Track JVM flag docs |
| "Changing `.class` header to a lower major creates compatibility" | Bytecode, constant pool, and APIs may still be new | Build with a valid `--release` |
| "Multi-release JAR solves preview automatically" | JVMs after 27 can still pick the `71.65535` class | Audit every versioned entry |
| "Compiling cleanly is enough to publish a library" | Consumers may use different JDKs or forbid preview | Document compatibility matrix and CI |
| "Every JDK 27 feature is preview" | Includes final/VM changes and incubators | Read JEPs/release notes per feature |
| "Seventh preview means definitely final next" | No guaranteed timeline to final | Track JEPs each release |
| "Previously running sources need no changes on JDK upgrade" | Preview language/APIs can change | Recompile and run full tests |
| "Only production JVM needs matching release; build tools can be arbitrarily old" | Compiler/build/analyzers also have compatibility constraints | Pin and verify toolchain |

## 25. Policy on which projects should use preview

**Do not issue a blanket ban on all experimentation**; Java needs feedback from real-world applications to mature features. However, acceptance levels should differ:

| Context | Approach |
| --- | --- |
| Learning/testing a Java 27 JEP | Use a separate branch/module, state JDK 27, and enable preview |
| Internal prototype rebuilt frequently | Allow in controlled manner, pin toolchain/runtime and tests |
| Internal production app where team accepts upgrades | Must have owner, test matrix, rollback, and migration plan |
| Public library or multi-JDK SDK | Prefer final APIs, **avoid public preview dependencies** |
| Uncontrolled runtime image (customers pick JDK) | Do not distribute preview class files by default |
| Large plugin/framework ecosystem | Evaluate tooling, analyzers, bytecode transformers, and dependency matrix |
| Workloads requiring long-term stability with rare JDK upgrades | Prefer features finalized in the supported release |

### 25.1. Criteria to "authorize preview" should be evidence-based

A preview feature should be accepted only after establishing:

1. **Concrete benefit** over current standard APIs.
2. **Exact JEP/preview round** matching the deployed JDK.
3. **Migration owner** when the next release arrives.
4. **Isolation scope** (source set/module/artifact).
5. **Repeatable test suite** runnable on newer JDKs.
6. **Clear CI/class file gate rules**.
7. **Responsibility for updating compiler, runtime, plugins, and container images**.
8. **Exit plan** if the JEP changes or is withdrawn.
9. **Consumer communication plan** if artifacts must be published.
10. **Scheduled review checkpoints** at each JDK upgrade.

## 26. Checklist before building or releasing

1. Are you using **actual JDK 27** or merely declaring target release 27?
2. Is the feature a **preview language**, **preview API**, **incubator**, **experimental VM** feature, or already final?
3. Have the specific JEP and preview round in Java 27 been verified?
4. Are compiler flags `--enable-preview --release 27` enabled only where needed?
5. Do runtime/test launchers include `--enable-preview` if preview classes must be loaded?
6. Does the JDK 27 build produce `71.0` or `71.65535` classes as expected?
7. Does the artifact contain any classes with **minor 65535 from Java 26 or earlier**?
8. Have JARs on the runtime classpath/module path been version-scanned?
9. Do multi-release JARs have versioned entries containing preview classes?
10. Do annotation processors, code generators, instrumenters, and formatters support Java 27?
11. If using an incubator module, is it added properly and still present on JDK 27?
12. Do IDE, Gradle/Maven, JUnit, integration tests, and container launchers use a compatible JDK?
13. Are any preview types leaking into public APIs or cross-project shared libraries?
14. Are migration tests in place for JDK 26 → 27 or 27 → next release?
15. Is `--release` set to the proper compatibility target for stable code?
16. Is there a policy removing `--enable-preview` from production images if preview is unused?
17. Have consumers been notified of exact JDK/preview flag requirements if applicable?
18. Is there a plan to update sources/rebuild when the JEP becomes final, changes, or is removed?
19. Have you distinguished **class format compatibility** from **API/runtime behavior compatibility**?
20. Do quality gates prevent artificially patching bytecode headers or disabling verifiers to pass builds?

**Remember:** `71.0` denotes a regular Java 27 class file; **`71.65535` denotes Java 27 preview dependence**. Both compiler and runtime must enable preview **for the exact Java 27 release**, and preview class files from earlier releases are **not automatically backward-compatible**. The proper workflow is **read JEP → test in isolation → pin JDK/build/runtime → scan artifacts → test → migrate proactively each release**.

## 27. Official Java 27 references

### 27.1. Specifications and JDK tools

- [Java Virtual Machine Specification, Java SE 27 — §1.5 Preview Features](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-1.html#jvms-1.5): definition, enablement, and release-bound preview constraints.
- [Java Virtual Machine Specification, Java SE 27 — §4.1 ClassFile](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html#jvms-4.1): magic, major/minor, `71.0`, and `71.65535`.
- [Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): `javac`/`java` preview flags and feature lifecycle.
- [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--enable-preview`, `--release`, `-source`, and `-Xlint`.
- [The java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--enable-preview` when launching classes, JARs, and modules.
- [The javap Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html): `-verbose`, `--multi-release`, reading class versions.
- [java.lang.classfile.ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html): `JAVA_27_VERSION`, `PREVIEW_MINOR_VERSION`, and Class-File API.
- [java.lang.classfile.ClassFileVersion — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileVersion.html): major/minor and preview class loading capability.

### 27.2. JEPs and Java 27 feature status

- [JEP 12 — Preview Features](https://openjdk.org/jeps/12): purpose, design, and preview feature lifecycle.
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): JDK 27 preview language feature example.
- [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): preview API.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): preview API.
- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview)](https://openjdk.org/jeps/538): preview API.
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): example of an incubator API, not a preview language feature.
- [Oracle — The Arrival of Java 27 (15 September 2026)](https://blogs.oracle.com/java/the-arrival-of-java-27): JEP list and distinction between preview/incubator/experimental.
- [Java SE 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): current preview language rules.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): release changes and compatibility checks.

### 27.3. Packaging and build tools

- [JAR File Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html): JAR/multi-release JAR structure.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): selecting compiler/runtime and checking compatibility.
- [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): `release` and `compilerArgs`.
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): JVM arguments for test forks.
