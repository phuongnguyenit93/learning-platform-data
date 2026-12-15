# Class-File Major Version 68 and Bytecode Markers for Preview Usage

> **Chapter:** Feature Flags and Compatibility · **Module:** `JAVA_VERSION_JAVA24` · **Verification date:** November 29, 2026.  
> This lesson applies Java SE 24 class-file rules to distinguish standard Java 24 bytecode from *preview*-dependent bytecode, troubleshoot errors when running on a different JDK version, and plan testing/upgrades. The major/minor rules remain upheld by current JVM specifications; Java 24 execution examples are intended for deliberate compatibility testing.

## 1. The Problem: Why Do Two `.class` Files Both Compiled for Java 24 Behave Differently at Runtime?

An application compiled with JDK 24 can produce two `.class` files that look nearly identical:

| Class-File Header | Meaning | JVM Class-Loading Condition |
| --- | --- | --- |
| **major 68, minor 0** (`68.0`) | Standard Java SE 24 class-file format, no preview dependency | JVM **Java 24 or newer** supporting major 68; still requires compatible APIs/libraries |
| **major 68, minor 65535** (`68.65535`) | Class-file **dependent on Java SE 24 preview features specifically** | **Only Java 24 JVM** with `--enable-preview`; JDK 25+ **must not load** this class, even with preview enabled |
| **major 69, minor 0** (`69.0`) | Standard Java SE 25 class-file | JVM Java 25 or newer; **Java 24 will not load it** |
| **major 65, minor 0** (`65.0`) | Standard Java SE 21 class-file | JVM Java 21 or newer, if other dependencies are compatible |

This rule comes from the [Java Virtual Machine Specification (JVMS) 24 §4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) and continues to hold in [JVMS 27](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html): each Java release's JVM supports a range of major versions; when `major_version >= 56` (Java 12 onward), valid `minor_version` values must be **0** or **65535**; a class with minor 65535 is bound to the preview features of **that exact** Java release.

**Key takeaway:** `68` is the **class-file format version**, not the source version number, javac build number, vendor label, or proof that code used a specific JEP. Compiling on a newer JDK with `--release 24` can also emit `68.0`. Checking `major` alone is insufficient to assess compatibility.

## 2. Reading the First 8 Bytes of a Class File

Per the JVMS, the header layout begins as follows:

```text
Offset (hex)   Length   Field               Meaning
0x00           4 bytes  magic               CA FE BA BE
0x04           2 bytes  minor_version       unsigned integer, big-endian
0x06           2 bytes  major_version       unsigned integer, big-endian
0x08           ...      constant_pool_count and remaining structures
```

Two Java 24 examples:

```text
CA FE BA BE 00 00 00 44   = major 0x0044 (68), minor 0x0000 (0)
CA FE BA BE FF FF 00 44   = major 0x0044 (68), minor 0xFFFF (65535)
```

`0xCAFEBABE` is the class-file magic identifier; `0x44` equals decimal **68**. The number `65535` is `0xFFFF` in hexadecimal, which is the **value of the minor field**, not an access flag, annotation, or new opcode.

### Quick Reference Table of Related Releases

| Java SE | Class-File Major | Notes |
| --- | ---: | --- |
| 8 | 52 | Common baseline format for older libraries |
| 11 | 55 | Release prior to the minor-65535 rule for previews |
| 17 | 61 | LTS |
| 21 | 65 | LTS |
| 22 | 66 | Before Java 24 |
| 23 | 67 | Before Java 24 |
| **24** | **68** | Subject of this lesson |
| 25 | 69 | LTS; `68.0` class-files can still be loaded |
| 26 | 70 | Java release after 25 |
| 27 | 71 | Java release after 26 |

Do not assume a Java 24 JVM can load a major `69` class merely because the code only calls APIs present since Java 8. The JVM checks the **class-file version** before executing logic.

Sources: [JVMS 24 Table 4.1-A](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.1), [`ClassFile.JAVA_24_VERSION` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html).

## 3. Preview Is a Per-Release Mechanism

A *preview* feature has a design published for broad experimentation, but is **not yet a long-term language/API commitment**. It may change, remain in preview, or become standard in a later release. To compile and run code using Java **24** preview features:

1. Use the **JDK 24 compiler** and specify `--enable-preview --release 24` (or `--enable-preview -source 24`).
2. Run preview-dependent classes on a **Java 24 JVM** with `--enable-preview`.
3. Inspect **individual** `.class` files rather than looking only at project settings or compile flags.
4. When upgrading the JDK, **recompile source code for the new release and handle feature changes**; do not manually patch headers, and do not expect `--enable-preview` on a newer JVM to load `68.65535`.

Decision flowchart:

```mermaid
flowchart TD
    A["Read class major/minor"] --> B{"Is major supported by target JVM?"}
    B -- "No" --> C["Cannot load: need newer runtime or recompile"]
    B -- "Yes" --> D{"minor = 65535?"}
    D -- "No (minor = 0)" --> E["Passes version check; proceed to verify APIs and dependencies"]
    D -- "Yes" --> F{"Does major match the running JVM's release?"}
    F -- "No" --> G["Cannot load even with --enable-preview"]
    F -- "Yes" --> H{"Is --enable-preview enabled at runtime?"}
    H -- "No" --> I["Cannot load: preview is disabled"]
    H -- "Yes" --> J["Passes preview version check; still requires verify/link/test"]
```

`--enable-preview` is a **compiler/runtime flag**. Minor `65535` is the marker recorded **inside the class file** for the JVM to enforce loading rules. Enabling the flag does not automatically mark every `.class` as preview; only code actually using preview causes the compiler to mark the class as preview-dependent. Conversely, a class marked preview still requires the flag at load time. See [Oracle Java 24 Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html).

> **Limitation of header scanning:** Minor `0` indicates the class **carries no preview-dependency marker in its class-file header**, but does not prove the whole application avoids *preview APIs* indirectly, calls no incubator modules, relies on no experimental JVM flags, has no JNI dependencies, or uses no APIs introduced in Java 24. Class-file scanning must be paired with real testing and dependency auditing.

## 4. Hands-On Comparison: Standard Java 24 vs. Preview Java 24

This lab requires an **actual JDK 24** to reproduce Java 24 previews. Since Java 24 is a non-LTS release past regular support, perform this only in an isolated test environment; new deployments should choose a currently maintained JDK branch.

### Case A: Java 24 Code Without Preview

Create `Plain24.java`:

```java
public class Plain24 {
    public static void main(String[] args) {
        System.out.println("Plain Java 24");
    }
}
```

Compile:

```text
javac -version
javac --release 24 -d out Plain24.java
javap -verbose -classpath out Plain24
java -classpath out Plain24
```

In the `javap -verbose` output, look for these two lines:

```text
minor version: 0
major version: 68
```

This is a **`68.0`** class-file. `--enable-preview` is unnecessary. If launched on a Java 21 JVM, the application will be rejected because major 68 exceeds Java 21's maximum major of 65. On a newer JVM supporting major 68, loading can still fail due to incompatible APIs or dependencies even when the version is valid.

### Case B: Code Using a Java 24 Preview Language Feature

Java 24 includes **Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview — JEP 488)**. The example below checks whether an `int` can be represented exactly as a `byte`; the `value instanceof byte b` syntax is *preview* in Java 24.

Create `Preview24.java`:

```java
public class Preview24 {
    public static void main(String[] args) {
        int value = 120;
        if (value instanceof byte b) { // JEP 488: preview in Java 24
            System.out.println("Fits in byte: " + b);
        }
    }
}
```

Compile and inspect with **JDK 24**:

```text
javac --enable-preview --release 24 -Xlint:preview -d out Preview24.java
javap -verbose -classpath out Preview24
```

The output contains:

```text
minor version: 65535
major version: 68
```

Run:

```text
java -classpath out Preview24
# Result: JVM refuses to load preview class when feature is disabled

java --enable-preview -classpath out Preview24
# Result: Fits in byte: 120
```

With `68.65535`, try Java 25/26/27 (if available in a test environment): **both with and without `--enable-preview`, they cannot load that class**, because Java 24 preview is not Java 25/26/27 preview. Do not hardcode verbatim `UnsupportedClassVersionError` wording in inspection logic: phrasing can differ across JVMs and patches; the reliable criteria are **major/minor** and the JVM version.

Example documentation: [JDK 24 Type Patterns with Primitive Types](https://docs.oracle.com/en/java/javase/24/language/type-patterns.html), [JDK 24 Safe Casting with `instanceof`](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html).

### What Not to Infer from These Two Tests

- Passing `--enable-preview` at compile time **does not guarantee** every output class has minor 65535: inspect actual output with `javap` to determine which classes depend on preview.
- `javap` **disassembles bytecode** so it can read headers without running `main`; `javap` succeeding does not mean the target JVM will load the class.
- `68.65535` does not reveal **which specific** preview feature was used; examine source code, compiler/JEP warnings, dependencies, and bytecode.
- Preview flags do not solve **changed API** compatibility, classpath errors, other verifier failures, or runtime security risks.

## 5. Inspecting with the Standardized Java 24 Class-File API

The **Class-File API (JEP 484)** is a **standard** API finalized in Java 24 under package `java.lang.classfile`. It is a durable alternative to ad-hoc parsers or internal `com.sun.tools.classfile` APIs when inspecting/generating/transforming class files. It provides explicit fields and constants:

- `ClassFile.JAVA_24_VERSION == 68`.
- `ClassFile.PREVIEW_MINOR_VERSION == 65535`.
- `ClassModel.majorVersion()` and `ClassModel.minorVersion()` read versions after parsing.
- `ClassFile.of().parse(Path)` reads and parses a `.class` file within the active runtime's supported capabilities.

Example `InspectClassVersion.java`, run on JDK 24 (or a newer API-compatible JDK):

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class InspectClassVersion {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java InspectClassVersion file.class");
        }

        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        int major = model.majorVersion();
        int minor = model.minorVersion();

        if (major >= 56 && minor != 0
                && minor != ClassFile.PREVIEW_MINOR_VERSION) {
            throw new IllegalStateException("Invalid minor: " + minor);
        }

        System.out.printf("Class version: %d.%d%n", major, minor);
        if (minor == ClassFile.PREVIEW_MINOR_VERSION) {
            System.out.println("WARNING: Class depends on preview of release "
                    + (major - 44));
        } else {
            System.out.println("No preview marker in class-file header");
        }
    }
}
```

```text
javac --release 24 InspectClassVersion.java
java InspectClassVersion out/Plain24.class
# Class version: 68.0
# No preview marker in class-file header

java InspectClassVersion out/Preview24.class
# Class version: 68.65535
# WARNING: Class depends on preview of release 24
```

Subtracting `major - 44` works for consecutive modern Java SE releases from Java 5 onward, though general-purpose tooling should consult the JVMS table rather than extrapolating versions for all historical majors (especially Java 1.0/1.1 and unsupported values). The parser may reject malformed files or majors newer than the tool's own runtime; in that case run the tool on a JDK capable of reading that format.

**Note:** `Class-File API` is a standardized feature, so `--enable-preview` is **not needed** solely to use `ClassFile`/`ClassModel`; parsing bytecode does not load the class into the JVM for execution.

Sources: [ClassFile Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [ClassModel Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html), [ClassFileVersion Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html).

## 6. JAR Libraries, Nested Classes, and Multi-Release JARs

**A JAR does not have a single major/minor version**: each `.class` carries its own header, including `module-info.class` and compiler-generated classes. A project may contain `Plain24.class` (68.0), `Preview24.class` (68.65535), Java 21 dependencies (65.0), and non-bytecode resources.

Inspecting a class inside a JAR:

```text
jar tf app.jar
javap -verbose -classpath app.jar com.example.App
```

If the JAR contains `META-INF/versions/N/...` (a multi-release JAR), multiple variants of the same class name may exist for different Java releases. Check the manifest for `Multi-Release: true` and specify the version to inspect, e.g.:

```text
javap --multi-release 24 -verbose -classpath app.jar com.example.App
```

For deployment validation, inspect the **classes actually selected by the target JVM** as well as classes loaded dynamically later, not just the `main` class. A `.class` packaged under a multi-release path with minor 65535 is still governed by preview rules; JAR packaging does not bypass the restriction. Scan `.class` entries inside JARs and nested JARs (such as executable fat JARs) with suitable build tooling or a controlled archive scanner script.

### Clues When Reading Runtime Errors

| Clue | Interpretation and Resolution |
| --- | --- |
| `UnsupportedClassVersionError`, runtime supports up to 65 but saw 68.0 | JVM is running **Java 21** against Java 24 bytecode; upgrade runtime to sufficient major or recompile with an appropriate `--release` |
| `UnsupportedClassVersionError` mentioning preview disabled, saw 68.65535 on JDK 24 | Run Java 24 with `--enable-preview` if genuinely intended for lab/test |
| Saw 68.65535 on JDK 25+ even with preview enabled | No flag workaround exists; **update source and recompile** for the new JDK, checking feature changes |
| `javap` reports error unable to read too-new version | Use `javap` from a JDK that understands the class's major version |
| Major/minor valid, yet `NoSuchMethodError`, `NoClassDefFoundError`, or module error | Check classpath/module path, API target, binary compatibility, and runtime dependencies; the header is only one check |

**Do not edit** bytes `FF FF` to `00 00` or change major version to "trick" the JVM. That produces a binary with no semantic guarantees, which may fail verification, cause linkage errors, or mask API mismatches that must be fixed in source.

## 7. Compatibility of `--release`, Preview Flags, and Java 24 Capabilities

| Compilation Method / Mechanism | Typical Output Class-File | Is It a Preview Class-File? |
| --- | --- | --- |
| `javac --release 21` for code using Java 21 APIs | 65.0 | No |
| `javac --release 24` for standard Java 24 code | 68.0 | No |
| `javac --release 24 --enable-preview` and source **actually uses** a Java 24 preview language feature | 68.65535 | **Yes** |
| Java 24 **Stream Gatherers** (JEP 485, standard) | 68.0 when compiled targeting 24 | No preview flag needed for this API |
| Java 24 **Class-File API** (JEP 484, standard) | 68.0 when compiled targeting 24 | No preview flag needed for this API |
| Java 24 **virtual threads pinning improvements** (JEP 491, runtime change) | Does not require minor 65535 | Not a preview language marker |
| Java 24 **AOT Class Loading & Linking** (JEP 483, runtime mechanism) | Does not automatically emit minor 65535 | Runtime deployment/configuration mechanism |
| Java 24 **ML-KEM/ML-DSA** (JEP 496/497, security algorithms/providers) | Does not automatically emit minor 65535 | Not a preview language flag |
| **Experimental/incubator** JVM flags in Java 24 | Cannot be identified from major/minor alone | Check flags/modules, Java release, and dedicated docs |

Distinguishing **standardized platform features** from preview/experimental/incubator capabilities is crucial when evaluating Java 24 features. `--release 24` **constrains source level, class-file target, and APIs exposed in Java 24**; it does not guarantee that Java 24 preview features can be compiled by JDK 25+ merely by adding `--enable-preview`. To compile **release N's previews**, use **javac release N** and the corresponding flag. After upgrading to a newer JDK, preview syntax/APIs may have changed or become standard; always consult documentation **for the target JDK**.

### Build and Test Integration

If a project uses Gradle Kotlin DSL and needs to build and run Java 24 preview bytecode in a lab, configure **specifically toolchain 24**:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(24)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
```

Ensure the Gradle Wrapper supports JDK 24 (Gradle **8.14+** for running on Java 24). This configuration is for a Java 24 build reproducing behavior; when upgrading the JDK, update **toolchain, `options.release`, preview source code, and test JDK** together. If the application uses only standard APIs, do not enable preview unnecessarily. See [Gradle Compatibility](https://docs.gradle.org/current/userguide/compatibility.html) and [Gradle Preview Features Configuration](https://docs.gradle.org/current/userguide/building_java_projects.html).

With Maven, Maven Compiler Plugin uses `maven.compiler.release=24` and `maven.compiler.enablePreview=true` when preview is genuinely used. Test runner configs (such as Surefire) must also pass `--enable-preview` to the **forked test JVM**; adding the flag only to the compiler is insufficient. Never blindly overwrite an `argLine` shared with other agents/plugins. See [Maven Compiler Plugin — `enablePreview`](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html).

## 8. CI Testing Strategy When Upgrading From Java 24

To ensure a build runs on a supported JDK without falling into old preview traps:

1. **Record baseline**: versions of `java`, `javac`, bytecode `major.minor` of classes, and Maven/Gradle versions. Identify which libraries are compiled at `68.0`, `68.65535`, or higher majors.
2. **Detect preview bytecode early**: in the pipeline, scan output `.class` files and dependency JARs on paths the JVM will load; fail on `68.65535` if targeting Java 25+ or if policy forbids previews.
3. **Verify against target runtime**: before deployment, verify the runtime supports the major version of all loadable classes and dependency APIs. A valid header does not mean tests passed.
4. **Upgrade preview source code**: recompile using the target JDK, handling JEPs that moved from preview to final or changed usage. Two releases sharing a feature name do not guarantee identical syntax or behavior.
5. **Run cross-environment tests**: unit, integration, and smoke tests on the exact target JDK/vendor/architecture, including dynamic class loading, serialization, reflection, bytecode-enhancement frameworks, and agents.
6. **Use a still-updated JDK for production**: JDK 24 is a non-LTS release and not a long-term choice as of November 2026; retain a JDK 24 environment only for bounded compatibility or research purposes.

Sample Java 24 output check criteria:

```text
if major > maxSupportedMajor(runtime):
    FAIL("Bytecode too new for JVM")

if minor == 65535:
    if major != majorOf(runtime) or not previewEnabled(runtime):
        FAIL("Preview bytecode requires matching release and --enable-preview")
    else:
        REQUIRE_FURTHER_TESTING()

if minor == 0 and major <= maxSupportedMajor(runtime):
    REQUIRE_FURTHER_TESTING()  # Continue checking API, module, native, behavior

if major >= 56 and minor not in (0, 65535):
    FAIL("Invalid class-file version")
```

This is a **version screening rule**, not a full JVM verifier. For bytecode generated by auxiliary tools, verify those read/write tools support class-file major 68+ and handle minor 65535 properly.

## 9. Quick Review Questions

**1. When `javap` shows `major version: 68`, can we conclude the app runs on Java 25?** Not yet. If `minor=65535`, a Java 25 JVM cannot load the class; if `minor=0`, the class passes the version check, but APIs and dependencies still need testing.

**2. Why does `--enable-preview` not resolve a `68.65535` file on a Java 27 JVM?** Because the flag only enables previews **of the running release**. Header `68.65535` specifies **Java 24** preview.

**3. Why can code using Java 24 Stream Gatherers or Class-File API produce `68.0`?** Those APIs were **standardized in Java 24**; using them does not mean using preview. Compatibility with older JVMs is still bounded by major 68 and API availability.

**4. Is a JAR containing 100 `68.0` classes and one `68.65535` class completely portable to JDK 25?** You cannot assume so. Once the preview class is loaded, JVM 25 will reject it; inventory loadable classes and remove or recompile preview dependencies.

**5. How do you check reliably?** Inspect both `minor` and `major` of **actual output classes** using `javap -verbose` or the Class-File API, and run integration tests on the target JVM.

## Authoritative and Current Reference Sources

1. [JVMS 24 §4.1 — ClassFile Structure](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html#jvms-4.1) — header layout, Java 24 ↔ major 68 mapping, minor 0/65535, preview loading rules.
2. [JVMS 27 §4.1 — ClassFile Structure](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.1) — confirming rules remain maintained in newer Java versions.
3. [Java 24 `ClassFile` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html), [`ClassModel`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassModel.html), [`ClassFileVersion`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html) — standardized API for parsing class files.
4. [Java 24 Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — compiler/runtime flags and meaning of preview.
5. [Java 24 Primitive Types in Patterns](https://docs.oracle.com/en/java/javase/24/language/type-patterns.html) — practical example of JEP 488.
6. [JDK 24 Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — distinguishing standard APIs, runtime mechanisms, and previews.
7. [Gradle Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html), [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — integrating preview into compile/test.

> **Practical rule to keep in mind:** `68.0` = standard Java 24 bytecode; `68.65535` = Java 24 preview-bound bytecode. Choose a JDK based on **headers, API standardization status, and current support/security conditions**; do not rely solely on a JEP name or release number.
