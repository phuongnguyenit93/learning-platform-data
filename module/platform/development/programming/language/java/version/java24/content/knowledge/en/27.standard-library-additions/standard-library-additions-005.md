# Comparing Added, Deprecated, and Removed APIs Using Javadoc 24

## 1. Why Must Three Distinct API States Be Checked Separately?

Each Java release can **add APIs**, **mark APIs as no longer recommended** (*deprecated*), and **eliminate APIs** (*removed*). These three states lead to different actions: adopt new APIs when the runtime is new enough, plan migrations off deprecated APIs, or fix code immediately when an API is removed and can no longer compile or link.

In the `JAVA_VERSION_JAVA24` module, learners need to evaluate useful capabilities on newer JDKs (Stream Gatherers, Class-File API, virtual threads, AOT, post-quantum cryptography) while distinguishing **final, preview, incubator, and JDK-version-dependent** features. This lesson belongs to the **Standard Library Additions** chapter, directly addressing the topic: **"Comparing Added, Deprecated, and Removed APIs Using Javadoc 24"**.

**Most important point:** **New API**, **Deprecated API**, and **Removed API** are not three interchangeable tabs of a single master table. They have distinct meanings and scopes:

- **New API**: an element appearing in the API specification starting from a given release; it can be **final or preview**.
- **Deprecated API**: an element **still present in that version's documentation** that developers are advised to avoid; it may carry `forRemoval=true`.
- **Removed API**: an element **no longer in the API of the version under review**. Consequently, it typically **does not appear in the current Javadoc as an entry you can look up directly**; you must use the *Migration Guide*, release notes, and comparisons against earlier documentation.

You should also check **"APIs that still exist but whose behavior changed"**, as that fourth group is especially prone to causing upgrade bugs. For example, Java 24 **permanently disables the Security Manager (JEP 486)**, yet `System.setSecurityManager` and `getSecurityManager` remain documented in Java 24; they are **not equivalent to removed APIs**.

### Learning Objectives

After this lesson, you will be able to:

1. Navigate **Javadoc 24** to filter elements added or deprecated **specifically in JDK 24**.
2. Locate **preview APIs**, and read `Since`, `@Deprecated(since, forRemoval)`, module/package, and method signatures.
3. Identify **APIs actually removed in Java SE 24** via *Migration Guide Removed APIs*.
4. Distinguish **Java SE APIs**, **JDK-specific APIs**, provider/VM changes, and **CLI tools**.
5. Compile an example using Java 24's new final APIs; observe the error when forcing down to `--release 23`.
6. Use `jdeprscan`, `jdeps`, the compiler, and integration tests to audit an application and its third-party dependencies.
7. Cross-reference **Javadoc 25–27** to apply Java 24 knowledge without depending on outdated preview signatures or obsolete mechanisms.

## 2. Official Sources and Opening the Right Pages

Official Javadoc 24 is located at:

**https://docs.oracle.com/en/java/javase/24/docs/api/**

This is the **Java SE 24 & JDK 24 API Specification**, spanning two scopes: Java SE platform APIs (e.g., modules starting with `java.`) and **JDK-specific** APIs (modules starting with `jdk.`). Not every API discoverable inside a JDK distribution is part of the Java SE standard.

| Need | Page to Open | How to Use |
| --- | --- | --- |
| View new APIs | [New API](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html) | Select/filter **24** in "Show API added in"; read the **Added in** column. |
| View deprecated APIs | [Deprecated API](https://docs.oracle.com/en/java/javase/24/docs/api/deprecated-list.html) | Select/filter **24** in "Show API deprecated in"; check **forRemoval** in element details. |
| View preview APIs | [Preview API](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html) | Associate each preview with its **JEP**; do not confuse with final. |
| Understand Javadoc classifications | [API Help](https://docs.oracle.com/en/java/javase/24/docs/api/help-doc.html) | Explains new/deprecated/preview/restricted tags and navigation. |
| View **removed APIs** | [JDK 24 Migration Guide — Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html) | The **"APIs Removed in Java SE 24"** section lists elements no longer present. |
| View removed tools, options, features | [Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html) | Keep separate from removed **Java SE APIs**. |
| Check major changes and bug fixes | [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) | Combine with Javadoc rather than guessing from JEP titles alone. |

**Do not assume typing a `removed-list.html` URL in Javadoc 24 will yield a complete list.** The authoritative source provided by Oracle for Java SE 24's "removed" group is the **Migration Guide**. In Javadoc, a removed element no longer has its detail page, so **absence must be verified against prior-release documentation and the Guide**.

### 2.1. Auditing Sequence for an API

```mermaid
flowchart TD
    A["API / method / module name"] --> B["Javadoc 24: search element"]
    B --> C{"Present in Javadoc 24?"}
    C -->|"Yes"| D["Read Since, module, signature"]
    D --> E{"Preview / Deprecated?"}
    E -->|"Preview"| F["Preview API + JEP + --enable-preview"]
    E -->|"Deprecated"| G["Deprecated list + forRemoval"]
    E -->|"No"| H["Final/public API, verify Java SE vs JDK scope"]
    C -->|"No"| I["Compare Javadoc 23 + Removed APIs"]
    I --> J{"Evidence of removal?"}
    J -->|"Yes"| K["Update code / replace API"]
    J -->|"No"| L["Possible wrong name/module, JDK-specific, vendor-only"]
    F --> M["Cross-check Javadoc 25–27"]
    G --> M
    H --> M
    K --> M
```

**Verification tip:** Do not see `Since: 24` and automatically conclude "final API." **KDF** has `Since: 24` in Javadoc 24 but is marked **PREVIEW**; its compile and runtime flags differ completely from `Stream.gather` and `ClassFile`, which are final.

## 3. Reading Javadoc 24's "New API" Correctly

The [New API List](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html) page may by default display **multiple releases from JDK 11 to 24**. Filter by **Added in: 24** before concluding an API is new specifically in **Java 24**.

Key example table:

| API / Location | JDK 24 Milestone | Role | As of JDK 27 |
| --- | --- | --- | --- |
| `java.lang.classfile` and `attribute`, `constantpool`, `instruction` packages | [JEP 484 — Class-File API](https://openjdk.org/jeps/484), **final** | Read, generate, and transform `.class` files via a standard Java API. | Still a standard API; newer JDKs may add specific methods. |
| `java.lang.classfile.ClassFile`, `ClassModel` | **Since 24**, final | `ClassFile.of().parse(...)` and the class-file model. | Usable wherever a Java 24+ runtime provides this API. |
| `java.util.stream.Gatherer`, `Gatherers` | [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485), **final** | Custom intermediate Stream operations: windowing/scan/fold. | Still standard and useful. |
| `Stream.gather(Gatherer)` | **Since 24**, final | Inserts a gatherer into a stream pipeline. | No preview flag needed from JDK 24 onward. |
| `javax.crypto.KDF`, `KDFParameters`, `KDFSpi`, `HKDFParameterSpec` | [JEP 478 — KDF API (Preview)](https://openjdk.org/jeps/478) | Derives keying material, especially HKDF. | **Final since JDK 25**, [JEP 510](https://openjdk.org/jeps/510). |
| `NamedParameterSpec.ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024` | [JEP 496](https://openjdk.org/jeps/496), final | Selects parameters for ML-KEM. | Still supported with an appropriate provider. |
| `jdk.management.VirtualThreadSchedulerMXBean` | **JDK-specific** API, Since 24 | Observes virtual thread scheduler metrics via management/JMX. | Usable on supporting JDKs; not required on every Java SE implementation. |

**Do not confuse "new algorithm" with "new class."** JEP 496 adds the **ML-KEM** implementation via JCA; `javax.crypto.KEM` **already existed since JDK 21**, so looking up `KEM` in the New API list shows **21**, whereas the `ML_KEM_*` parameters show **24**. The history of an **engine API** differs from that of an **algorithm/provider implementation**.

### 3.1. Comparing Java SE vs. JDK-Specific

- `java.util.stream.Gatherers` resides in `java.base`: **Java SE API**.
- `java.lang.classfile.ClassFile` resides in `java.base`: **Java SE API**.
- `javax.crypto.KDF` resides in `java.base`: Java SE API, **preview in 24, final since 25**.
- `jdk.management.VirtualThreadSchedulerMXBean` resides in `jdk.management`: **JDK-specific API**, which may not exist in every custom Java SE runtime; applications must verify the module is present in the runtime image.
- `-XX:...` flags or security provider algorithms **do not become Java SE APIs** merely by shipping in Oracle JDK.

**Check the module** at the top of the Javadoc detail page: module name, package, interface/class/method, `Since`, `@Deprecated`, and `Preview` tags. When using `jlink`, needed JDK-specific modules must be included in the runtime image.

## 4. Example Final APIs Added in JDK 24: Gatherers and Class-File API

Create the file **`Javadoc24NewApiDemo.java`** in your practice directory (this is an example for the learner to run manually; workers must not create extra Java files outside the assigned Markdown/YAML files):

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class Javadoc24NewApiDemo {
    public static void main(String[] args) throws Exception {
        // Gatherers.windowFixed has existed since JDK 24.
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println("Windows: " + windows);

        // ClassFile.parse(Path) has existed since JDK 24.
        Path self = Path.of("Javadoc24NewApiDemo.class");
        ClassModel model = ClassFile.of().parse(self);
        System.out.println("Class: "
                + model.thisClass().asInternalName());
    }
}
```

Compile with **JDK 24 or newer**:

```bash
java -version
javac -version
javac --release 24 Javadoc24NewApiDemo.java
java Javadoc24NewApiDemo
```

When run from the same directory containing the newly generated `.class` file, expected output:

```text
Windows: [[1, 2], [3, 4], [5]]
Class: Javadoc24NewApiDemo
```

Explanation:

1. `Stream.gather` and `Gatherers.windowFixed` belong to **JDK 24's final APIs**, needing no `--enable-preview`.
2. `windowFixed(2)` groups elements in encounter order; the final group **may be shorter than the window size**.
3. `ClassFile.of().parse(Path)` reads the class file via the standard model, avoiding `sun.misc.Unsafe` or internal bytecode libraries.
4. `ClassModel.thisClass().asInternalName()` reads the JVM-format class name (using `/` between packages); since the example is in the default package, it prints just the class name.
5. If run from a different working directory where `Javadoc24NewApiDemo.class` is not found, a file error occurs; that is not a Class-File API bug. Use the correct class-file path when practicing.

**Proving the `Since` milestone:**

```bash
# Run on JDK 24+ while targeting JDK 23 APIs.
javac --release 23 Javadoc24NewApiDemo.java
```

**Compilation is expected to fail** because `java.lang.classfile`, `Gatherers`, and `Stream.gather` **do not exist in the Java 23 API**. `--release` enforces **the permitted API/bytecode level**, rather than merely stamping a version number into the class file.

### 4.1. Do Not Equate `--release 24` with Preview Features

In the example using only final APIs, `javac --release 24` is appropriate. If using JDK 24 **preview APIs**, you need **`--enable-preview --release 24` at compile time** and `--enable-preview` when running on JDK 24 itself. A preview class file compiled under JDK 24 cannot be assumed to run unchanged on JDK 25/27.

## 5. Preview APIs: Still Listed Under "New API", Yet Not Final

Opening the [Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html) shows entries tied to JEPs:

- **JEP 478 — Key Derivation Function API (Preview)**: `javax.crypto.KDF`, `KDFParameters`, `KDFSpi`, `HKDFParameterSpec`.
- **JEP 487 — Scoped Values (Fourth Preview)**: `ScopedValue` and related methods.
- **JEP 499 — Structured Concurrency (Fourth Preview)**: `StructuredTaskScope` and related types.
- **JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)**: `java.io.IO` (preview, used in compact source program contexts).
- **JEP 494 — Module Import Declarations (Second Preview)**: primarily **language syntax**; do not assume every preview JEP introduces a new public class.

**As of 2026-11-29:**

| API / Topic | In Java 24 | Valid Status on Newer JDKs |
| --- | --- | --- |
| `javax.crypto.KDF` | **Preview (JEP 478)** | **Final in JDK 25 (JEP 510)**; use the standard API on JDK 25–27. |
| `ScopedValue` | **Fourth Preview (JEP 487)** | **Final since JDK 25 (JEP 506)**. Verify current types/signatures before porting preview code. |
| `StructuredTaskScope` | **Fourth Preview (JEP 499)** | Continues through previews with **API changes across JDKs**; still preview in JDK 27, check target release docs. |
| `java.io.IO`/simple source files | Tied to preview in JDK 24 | Simple source files standardized in **JDK 25 (JEP 512)**; check current API and launcher rather than copying JDK 24 preview snippets verbatim. |
| `java.lang.classfile`, `Gatherers` | **Final** | Still final; no preview flag needed merely because they have `Since 24`. |

Example compile command check with **KDF preview on JDK 24**:

```bash
# Only use with JDK 24 when source actually calls preview APIs.
javac --enable-preview --release 24 HkdfPreviewDemo.java
java --enable-preview HkdfPreviewDemo
```

On **JDK 25–27**, use **final KDF**:

```bash
javac --release 25 HkdfPreviewDemo.java
java HkdfPreviewDemo
```

The filename `HkdfPreviewDemo.java` here is just an **example for the porting workflow**; you need to write/adapt the source to match the JDK 25 final API. `--enable-preview` is not an "enable all new APIs" toggle and cannot rescue changed preview signatures on a newer JDK.

**Keep information roles distinct:** `Since: 24` answers **when the API first appeared**; the **PREVIEW** badge answers **its stability in JDK 24 itself**; JDK 27 docs answer **whether to use that approach today**.

## 6. Using Javadoc 24's Deprecated API List

The [Deprecated API List](https://docs.oracle.com/en/java/javase/24/docs/api/deprecated-list.html) enumerates APIs that **remain present yet should not be used**. It includes **Terminally Deprecated Elements**, modules, interfaces, classes, fields, methods, and constructors.

Filter by `Deprecated in: 24` to view elements **newly marked in Java 24**, rather than mixing them with APIs already deprecated in JDK 9/17/23.

### 6.1. Examples Newly Deprecated *in 24*

| Element listed by Javadoc 24 | Status in 24 | Action |
| --- | --- | --- |
| `java.awt.AWTPermission` | `@Deprecated(since="24", forRemoval=true)` | Security Manager–style permissions are no longer supported; do not build AWT security policies on it. |
| `java.util.zip.ZipError` | `@Deprecated(since="24", forRemoval=true)` | Obsolete API; for ZIP error handling use `java.util.zip.ZipException` as appropriate. |
| `java.awt.Window.getWarningString()` | `Deprecated in 24`, terminally deprecated | Lost Security Manager meaning; do not rely on warning text supplied by the Security Manager. |
| Module `jdk.jsobject` | Deprecated for removal since **24** | JavaScript bridge component moving to the JavaFX ecosystem; check JavaFX version/support policy. |
| `netscape.javascript.JSObject` and `JSException` | Deprecated in 24 | Audit dependencies on `jdk.jsobject`; do not treat this module as a long-term JDK direction. |
| Module `jdk.jstatd` | Deprecated in 24 | Review monitoring tools; prefer supported observability solutions for your current JDK/vendor. |

**Do not claim the elements above were removed in Java 24**: since they appear in Java 24's **Deprecated API List**, that documentation still describes them. Many continue to exist in Javadoc 27, so `forRemoval=true` **does not promise a specific removal version**.

### 6.2. Examples Deprecated in **Older** Releases Still in Javadoc 24

| API | Deprecated since | Status to remember |
| --- | --- | --- |
| `java.lang.SecurityManager` | **17**, for removal | **JEP 486 permanently disabled it in JDK 24**, yet the type remains in Javadoc 24. |
| `System.setSecurityManager(SecurityManager)` | **17**, for removal | In JDK 24, **always throws `UnsupportedOperationException`**. |
| `System.getSecurityManager()` | **17**, for removal | In JDK 24, **always returns `null`**. |
| `Thread.getId()` | **19** | Prefer `Thread.threadId()`; this deprecation did not originate in JDK 24. |
| `Object.finalize()` | **9**, for removal | Do not use finalization for resource management; prefer `AutoCloseable`/try-with-resources, or `Cleaner` when appropriate. |

**Why does this table matter?** A **JDK 24** `deprecated-list.html` page **does not mean every entry on it was "newly deprecated in 24."** Read the **Deprecated in** column and `@Deprecated(since, forRemoval)` details.

### 6.3. Meaning of `forRemoval`

| Annotation State | Meaning |
| --- | --- |
| `@Deprecated(since="24", forRemoval=false)` | API is discouraged; not explicitly marked for removal by that annotation. |
| `@Deprecated(since="24", forRemoval=true)` | API **is slated for potential removal** in a future release; prioritize migrating off it. |
| No `@Deprecated` | Does not automatically guarantee eternal stability or unchanged runtime behavior. |
| Removed API | Symbol no longer exists for compiler/JVM under that release's contract; no annotation remains to inspect via reflection on the new runtime. |

**There is no rule "forRemoval=true → definitely removed in the very next JDK."** To know whether it has been removed, inspect the **Javadoc/Migration Guide of the target release**, not plans alone.

## 7. Example Inspecting Annotations and Compiler Warnings of a Deprecated API

Create **`Deprecated24Probe.java`** to inspect the actual metadata of a class:

```java
import java.util.zip.ZipError;

public final class Deprecated24Probe {
    public static void main(String[] args) {
        // Used ONLY to OBSERVE metadata; do not design new code
        // depending on ZipError or throw this obsolete Error type.
        Deprecated marker = ZipError.class.getAnnotation(Deprecated.class);

        System.out.println("Has Deprecated: " + (marker != null));
        if (marker != null) {
            System.out.println("Since: " + marker.since());
            System.out.println("For removal: " + marker.forRemoval());
        }
    }
}
```

Compile on JDK 24:

```bash
javac --release 24 -Xlint:deprecation -Xlint:removal Deprecated24Probe.java
java Deprecated24Probe
```

Expected business output:

```text
Has Deprecated: true
Since: 24
For removal: true
```

The compiler may emit an additional **warning** because `ZipError` is directly referenced and marked deprecated for removal. That **does not mean the file fails to compile** on JDK 24.

**Do not reach for `@SuppressWarnings("removal")` as a first fix**: suppression only hides the warning while leaving compatibility risk intact. In production code, remove dependencies on `ZipError` and use an appropriate exception/API (typically `ZipException` for ZIP format errors).

### 7.1. Reflection Cannot Replace Historical Tables

`ZipError.class.getAnnotation(Deprecated.class)` only works **if the class still exists at runtime**. For a removed API, code will fail to compile or link, so there is no simple reflection call on a missing `Class`. Consult JDK history tables/guides instead of expecting the new runtime to catalog what is gone.

## 8. APIs Actually **Removed** in Java SE 24

According to [Oracle JDK 24 Migration Guide — Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html), the **"APIs Removed in Java SE 24"** section lists **two fields**:

| Removed API | Previously belonged to | Consequence on JDK 24+ |
| --- | --- | --- |
| **`java.awt.Window.warningString`** | `java.desktop`, class `Window` | Source referencing the field directly no longer compiles; older binaries may hit linkage errors when accessing it. |
| **`javax.naming.Context.APPLET`** | `java.naming`, interface `Context` | Source referencing constant `Context.APPLET` will fail to recompile on Java 24. |

**Do not generalize this to "all of AWT was removed" or "JNDI was removed."** Only those **specific elements** were removed in Java SE 24. `Window` and `Context` still exist and provide their other capabilities. Meanwhile, several other **JDK/platform components** were removed in JDK 24 yet **do not belong to the list of removed Java SE API fields**.

### 8.1. Example Intentionally Failing Compilation

The file **`RemovedApi24Probe.java`** below is a **negative test**, not a runnable JDK 24 program:

```java
import javax.naming.Context;

public final class RemovedApi24Probe {
    // Context.APPLET has been removed from Java SE 24.
    static final String obsoleteKey = Context.APPLET;
}
```

Test with JDK 24 or newer:

```bash
javac --release 24 RemovedApi24Probe.java
```

**Expected result:** the compiler reports it cannot find symbol `APPLET` in `Context` (exact wording depends on JDK). This is **direct evidence of source incompatibility** for a removed field.

**Do not** replace `Context.APPLET` with a hardcoded string holding the same value to "salvage" the API: that constant belonged to legacy Applet context passing and is obsolete. Audit the **entire code path** and eliminate old Applet/remote-loading dependencies; if JNDI is still needed, use **currently documented** JNDI properties for modern use cases.

### 8.2. What Are Source and Binary Incompatibility?

- **Source compatibility:** does recompiling source files with `javac --release 24` succeed? If a symbol is gone, the compiler fails.
- **Binary compatibility:** a **previously compiled** `.class` file referencing a removed field might load other classes fine, but when actually linking/accessing the missing symbol it can throw **`NoSuchFieldError`** or an equivalent linkage error.
- **Behavior compatibility:** even when a symbol remains, its behavior may have changed. `System.setSecurityManager` is a strong example: the type/method still appears in Javadoc 24, yet **enabling the Security Manager is disabled**.
- **Configuration/runtime compatibility:** removed properties, flags, GC modes, or OS ports also break deployments, even though they are **not removed Java SE APIs**.

Therefore **`jdeprscan` alone is insufficient to catch all removed APIs**: it primarily finds **deprecations in Java SE API sets**; a removed symbol requires **compilation, linkage tests, release notes, and dependency checks** to detect.

## 9. Do Not Lump "Removed API" Together with "Removed Feature/Tool/Option"

JDK 24 includes many changes **outside the Java SE API surface**. Examples:

| Change | JDK 24 Milestone | Why not listed under the two removed fields? |
| --- | --- | --- |
| **JEP 486** — permanently disable Security Manager | JDK 24 | **Platform behavior change**; does not mean `SecurityManager` and related methods were deleted from Javadoc. |
| **JEP 490** — remove non-generational ZGC mode | JDK 24 | **GC/VM runtime mode**, not a public Java SE method. |
| **JEP 479** — remove Windows 32-bit x86 port | JDK 24 | **Build/OS architecture port**, not a `java.base` API. |
| JNDI remote code downloading permanently disabled | JDK 24 | **Security behavior** and runtime default, not removal of all JNDI APIs. |
| Certain legacy launcher options removed | JDK 24 | **CLI syntax**; check *Removed Tools and Components*, not Deprecated API Javadoc. |
| `sun.misc.Unsafe` memory-access warnings (JEP 498) | JDK 24 | **Runtime warnings** for internal APIs deprecated since JDK 23, not removal of all `Unsafe` in 24. |
| Restricted JNI/native-access warnings (JEP 472) | JDK 24 | **Permission/warning policy**; `System.loadLibrary` still exists but is marked **Restricted**. |

**Key takeaway:** "Removed in release notes" may refer to an **API, module, CLI option, GC mode, platform port, or runtime feature**. When auditing, record **the category of removed item** before estimating code impact.

### 9.1. "Restricted" Is Also Not Deprecated

Javadoc 24 features a **Restricted Methods** list. For example, `System.loadLibrary` remains a documented API, yet starting in JDK 24 native access can emit warnings unless permission is granted per JEP 472. Do not see **Restricted** and write down "Removed API."

An API can be completely valid while requiring **launcher permission**, unlike a preview API needing `--enable-preview`, and unlike a deprecated API needing migration.

## 10. The `jdeprscan` Tool: Detecting Deprecated Java SE APIs in Binaries

**`jdeprscan`** is a JDK tool for scanning **compiled** class files/JARs for usage of deprecated Java SE APIs. It is especially useful when an application uses dependency JARs not recompiled from source on every release.

### 10.1. Listing Deprecated APIs by Release Set

```bash
# Use JDK 24 to list APIs in Java SE 24's deprecated set.
jdeprscan --release 24 --list

# Show only elements marked forRemoval=true.
jdeprscan --release 24 --for-removal --list
```

Using short flag `-l` instead of `--list` is also valid. **In list mode, do not pass a JAR name**, because the tool only prints the flagged API list without scanning a project.

### 10.2. Scanning a JAR and Dependency Classpath

```bash
# Scan only app.jar (place all dependencies needed for resolution on classpath).
jdeprscan --release 24 --class-path 'lib/*' app.jar

# Prioritize APIs at risk of removal.
jdeprscan --release 24 --for-removal \
           --class-path 'lib/*' \
           app.jar
```

This is a Linux/macOS shell example; quotes around `'lib/*'` preserve the wildcard for the tool to expand the classpath. On Windows PowerShell, `"lib/*"` can be used, and the multi-path separator is `;` instead of `:`.

**Results must be interpreted carefully:**

- If the tool reports `ZipError`, that is a **deprecated-for-removal API in Java 24**, not a removed one.
- If you see `error: cannot find class ...`, add the missing dependencies to the classpath; **do not treat the scan as complete**.
- The tool analyzes what is visible in **compiled bytecode** and can miss reflection, generated classes, or runtime-synthesized code paths.
- `jdeprscan` focuses on **deprecated Java SE APIs**; it does not cover all JDK-specific internals, third-party deprecations, or VM flags.
- When scanning pre-built JARs, an API **already removed from the target JDK** may not produce a clear deprecation warning; combine with compile, integration, and runtime linkage tests.

Read [Oracle — Running jdeprscan](https://docs.oracle.com/en/java/javase/24/core/running-jdeprscan.html) and [jdeprscan Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html) to verify tool options and syntax.

## 11. `jdeps` and `javac`: Checking Two Different Kinds of Risk

**`jdeps` is not another name for `jdeprscan`**:

| Tool | What does it find? | Limitations |
| --- | --- | --- |
| `javac --release 24` | Whether source compiles against Java 24's API surface and emits matching class-file target. | Only inspects compiled source; does not directly validate uncompiled third-party JARs. |
| `javac -Xlint:deprecation -Xlint:removal` | Warns when source uses APIs deprecated/for-removal in target. | Warnings can be suppressed; does not replace integration tests. |
| **`jdeprscan`** | References to **deprecated Java SE APIs** in binaries/JARs. | Not a tool for finding all removed APIs or JDK-internal usage. |
| **`jdeps --jdk-internals`** | Dependencies on **JDK internal APIs** like `sun.misc.Unsafe`. | Does not cover all deprecated APIs and is not guaranteed to detect reflection. |
| Javadoc 24 **New/Deprecated/Preview** | Stability, `Since` milestone, signatures, and replacements. | Does not analyze your application automatically. |
| **Migration Guide/Release Notes** | APIs/features/tools removed or changed in behavior. | Must be paired with tests and actual source/dependency checks. |

Examples:

```bash
# Find JDK internals usage in app.jar.
jdeps --jdk-internals --recursive app.jar

# With extra dependencies, supply the matching classpath.
jdeps --jdk-internals --recursive \
      --class-path 'lib/*' app.jar

# Compile source against Java 24 final APIs.
javac --release 24 -Xlint:deprecation -Xlint:removal MyApp.java
```

**Do not enable `--enable-preview` project-wide just to silence a compile error**. If code genuinely relies on a preview API, document the JEP/version; if code references a **removed API**, `--enable-preview` cannot restore that symbol.

### 11.1. Using `--release` to Enforce Minimum Supported JDK

Suppose a library targets **JDK 21 LTS or newer**; you **cannot** put `Stream.gather` and `ClassFile` directly into baseline code and compile with `--release 21`. Those APIs have `Since 24`. Options are:

1. Raise the **minimum supported JDK** to 24/25, documented and tested.
2. Write an alternative implementation using APIs available since JDK 21 (with different capabilities/cost).
3. Split modules/artifacts by target JDK or adopt a multi-release JAR if truly warranted and maintainable.

**Do not pass `-source 21 -target 21` and assume Java 24 APIs are blocked.** `--release 21` restricts the standard **API level** of the target release as well, making it the right flag for binary/library compatibility.

## 12. Workflow for Cross-Checking Javadoc 24 Against Javadoc 25–27

**Javadoc 24 is a point-in-time snapshot**, not the sole guide for writing new code on JDK 27. An API may be:

- final in 24 and still present in 27;
- preview in 24 but final since 25;
- preview in 24 with API surface changes in subsequent releases;
- deprecated in 24 and still deprecated in 27;
- removed in 24 and absent in 25/27;
- still present yet differing in **runtime behavior**.

### 12.1. Example Tracking Table

| Element / Topic | Javadoc / JDK 24 | JDK 25–27 | Current Action |
| --- | --- | --- | --- |
| `java.lang.classfile.ClassFile` | **Final, Since 24** | Final, still present; API continues to evolve | Use directly if minimum JDK ≥24; check new signatures before calling. |
| `Stream.gather` / `Gatherers` | **Final, Since 24** | Final | Use reliably on compatible target JDKs; test semantics/performance. |
| `javax.crypto.KDF` | **Preview** in 24 | **Final since 25** | For new systems, prefer the final API on JDK 25+. |
| `ScopedValue` | **Preview** in 24 | **Final since 25** | Use the final API; do not copy old preview examples verbatim. |
| `StructuredTaskScope` | **Preview** in 24 | Preview API continues evolving across releases | Follow docs for exact target JDK, enable preview for that version or pick a stable alternative. |
| `ZipError` | **Deprecated for removal since 24** | Still in Javadoc 27 as deprecated | Avoid in new code; handle ZIP errors with `ZipException`/current APIs. |
| `AWTPermission` | **Deprecated for removal since 24** | Still deprecated in Javadoc 27 | Drop old security permission model; replace with OS/app-level access controls. |
| `Context.APPLET` | **Removed in 24** | No longer a Java SE API | Remove dependency; do not hardcode old constant. |
| `System.setSecurityManager` | **Deprecated since 17** and **non-functional** in 24 | Not a current app protection mechanism | Do not rely on Security Manager for sandboxing. |

**Recommended practice:** Pick **JDK 25 LTS** or a supported JDK in your environment, then consult the **API docs of your actual runtime release**. Use Javadoc 24 only to **understand when an item appeared or changed**; do not copy `--enable-preview` instructions from 24 into modern code if the feature became final in 25.

### 12.2. Direct Comparison Links

- [Javadoc 24](https://docs.oracle.com/en/java/javase/24/docs/api/)
- [Javadoc 25](https://docs.oracle.com/en/java/javase/25/docs/api/)
- [Javadoc 26](https://docs.oracle.com/en/java/javase/26/docs/api/)
- [Javadoc 27](https://docs.oracle.com/en/java/javase/27/docs/api/)
- [Deprecated API 27](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html)
- [Migration Guide 27 — Removed APIs](https://docs.oracle.com/en/java/javase/27/migrate/removed-apis.html)

**Read dated release notes** and anchor decisions on the JDK you will actually deploy. Java 24 APIs may continue evolving, and applying outdated preview instructions to JDK 27 can cause compile errors or false assumptions.

## 13. Creating a Verifiable Change Inventory for a Project

When auditing an enterprise project, do not just save a screenshot of a Javadoc page. Create an evidence table:

| Inventory Field | Example Value | Why Needed |
| --- | --- | --- |
| `symbol` | `java.util.zip.ZipError` | Fully qualified name to search directly in code/binaries. |
| `owner_module` | `java.base` | Identifies Java SE / JDK-specific / module path. |
| `added_since` | `1.6` | True age of the API, distinct from deprecation date. |
| `deprecated_since` | `24` | Separates newly deprecated items from older warnings. |
| `for_removal` | `true` | Sets migration priority. |
| `removed_in` | Not yet removed in 27 | Do not infer a version number from `forRemoval=true`. |
| `current_replacement` | `java.util.zip.ZipException` | Replacement grounded in newer Javadoc. |
| `used_by` | `app.jar / library X` | Identifies source/dependency owner. |
| `evidence` | Javadoc24, Javadoc27, scanner output, compile test | Re-verifiable proof. |
| `minimum_jdk` | `25` | Ensures source/library API availability is accurate. |
| `risk` | Compile warning or linkage failure | Prioritizes regression tests. |
| `status` | Planned / Migrated / Tested | Tracks progress without marking done prematurely. |

A practical workflow can follow these steps:

1. **Lock the baseline**: record JDK vendor/build, `java -version`, minimum JDK, build tool, and dependencies.
2. **Identify new APIs in use**: from imports/calls, check **New API** and `Since` to confirm target runtime support.
3. **Identify previews**: check `Preview API` + JEP + compiler flags so production code does not accidentally depend on stale previews.
4. **Scan deprecations**: run `javac -Xlint` and `jdeprscan`; inspect `Deprecated in`, `forRemoval`, and replacements.
5. **Check removals**: compare [Migration Guide Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html) against source/dependencies and run a clean build with `--release 24`.
6. **Check JDK internals**: run `jdeps --jdk-internals`, find replacement APIs, and avoid `--add-exports` as a long-term strategy.
7. **Check behavior changes**: review release notes/JEPs, Security Manager, native access, GC/VM flags, and security providers.
8. **Cross-check current JDKs**: use Javadoc 25–27 to update "preview → final" or new removal statuses.
9. **Update source/dependencies**: upgrade libraries, replace call sites, remove obsolete features.
10. **Test thoroughly**: unit, integration, class-loading, compatibility, security, and performance tests; never rely solely on compiler exit code.
11. **Publish results**: table of symbols, releases, risks, migration owners, and test evidence.
12. **Repeat on every JDK upgrade**: deprecated lists and replacements can change with each release.

### 13.1. Remediation Priority Levels

| Priority | Condition | Action |
| --- | --- | --- |
| **P0** | API is **removed**, currently used by source/binary; production fails | Fix immediately or stay on a supported runtime under a controlled short-term rollback plan. |
| **P1** | API is semantically non-functional like Security Manager on 24; risks losing security controls | Reassess security architecture/policy and fix before rollout. |
| **P1** | API **deprecated for removal** called on a hot path or critical dependency | Assign migration owner/deadline and test the replacement. |
| **P2** | Preview API used when moving to JDK 25–27 | Port to current final/preview API, update flags and tests. |
| **P2** | JDK-specific API missing from custom runtime image | Add the module where supported or pick a Java SE fallback. |
| **P3** | New final API whose `Since` exceeds minimum target JDK | Keep out of baseline code; raise minimum JDK or write an alternative. |

## 14. Common Misconceptions When Reading Javadoc 24

| Misconception | Accurate Explanation |
| --- | --- |
| "Everything on New API List is new in JDK 24." | Default page spans multiple releases; filter **Added in: 24**. |
| "`Since: 24` means final." | **False**. `KDF` in JDK 24 has `Since 24` **yet is Preview**. |
| "Opening 24's deprecated-list shows only items newly deprecated in 24." | **False**. It includes APIs deprecated across many releases; read **Deprecated in**. |
| "`forRemoval=true` means already removed." | **False**. `ZipError` still exists in Javadoc 27. |
| "Removed APIs still have a detail page labeled removed in Javadoc 24." | Usually not; use **Migration Guide — Removed APIs** and prior-release Javadocs. |
| "JDK 24 removed all of `java.naming` because `Context.APPLET` was removed." | Only the **`APPLET` field** was removed, not `Context` or the JNDI module. |
| "`Window.warningString` was removed so AWT/Swing is gone." | Only that specific field was removed. |
| "Security Manager was disabled, so `SecurityManager` was removed in 24." | The class remains in Javadoc 24, though its functionality is disabled per JEP 486. |
| "`jdeprscan --for-removal` lists every removed API." | It focuses on APIs **deprecated for removal**; cross-check Migration Guide/build/tests. |
| "`jdeps` and `jdeprscan` are the same tool." | `jdeps` inspects dependencies/JDK internals; `jdeprscan` scans for deprecated Java SE API usage. |
| "`--release 23` can use `Gatherers` if the compiler is JDK 24." | No; the API did not exist in target release 23. |
| "`--enable-preview` brings back removed `Context.APPLET`." | No. Preview does not resurrect removed symbols. |
| "JEP 496 introduced `javax.crypto.KEM` in 24." | `KEM` arrived in JDK 21; ML-KEM implementation/`ML_KEM_*` arrived in 24. |
| "`jdk.management` is a Java SE API required on every JVM." | `jdk.management` is a **JDK-specific module**; verify runtime vendor/image. |
| "If the library compiles, all dependency JARs will certainly run." | Binaries may reference removed symbols, use reflection, or depend on JNI/GC/OS; integration tests are required. |
| "24 docs are the latest guidance for JDK 27." | Cross-check **Javadoc 27** and release notes; many previews became final or changed signatures. |
| "Using `--add-opens` solves removed APIs." | `--add-opens` only alters JPMS reflection access; it does not restore removed classes/fields/methods. |

## 15. Exercises and Verification Matrix

### 15.1. Practice Exercises

1. Open Javadoc 24 **New API**, filter **24**, and verify the four `java.lang.classfile*` packages plus `Gatherer`/`Gatherers`.
2. Look up `javax.crypto.KDF` in Javadoc 24: note **Since** and the **PREVIEW** badge. Open Javadoc 25 for the same class to explain why preview is no longer needed starting in 25.
3. Look up `Stream.gather` and `NamedParameterSpec.ML_KEM_768`: both are new in 24, yet what **two distinct problems** do they solve?
4. Look up `jdk.management.VirtualThreadSchedulerMXBean`; explain the difference between `jdk.` and `java.` modules, and the risk when building a runtime image containing only `java.base`.
5. Compile and run `Javadoc24NewApiDemo` with `--release 24`, then try `--release 23`. Record the compile errors from missing APIs.
6. Open **Deprecated API**, filter `24`. Record three examples — `AWTPermission`, `ZipError`, `Window.getWarningString()` — and their `forRemoval` flags.
7. Run `Deprecated24Probe` and verify `Since: 24`/`For removal: true`; explain why the class still exists in JDK 27.
8. Look up `System.setSecurityManager`: deprecated in **17**, yet what is its Java 24 behavior? Why is it not classified under the two fields **removed in 24**?
9. Open *Removed APIs* for JDK 24; list the exact **two fields**. Why do `Context` and `Window` remain in Javadoc?
10. Attempt to compile `RemovedApi24Probe` on JDK 24+. How does a missing-symbol error differ from `ZipError`'s compiler warning?
11. Run `jdeprscan --release 24 --for-removal --list` and explain why the output is **not solely** APIs newly deprecated in 24.
12. Use `jdeprscan` to scan a test JAR referencing deprecated APIs; compare with `javac -Xlint:removal` output when recompiling source.
13. Run `jdeps --jdk-internals` on a library, distinguishing "JDK internal API" from "deprecated Java SE API."
14. Create a comparison table across **JDK 24, 25, 27** for `KDF`, `ScopedValue`, and `StructuredTaskScope`: final vs. preview, and whether signatures or flags change.
15. Inventory 5 symbols in a project: API symbol, `Since`, `Deprecated since`, `forRemoval`, removed version (if any), remediation, and accompanying test.

### 15.2. Pre-Migration Checklist for Moving Production to a Newer JDK

- [ ] Record the exact **JDK version and vendor** for compile, test, and runtime.
- [ ] Distinguish **Javadoc 24** from **the target runtime's Javadoc**.
- [ ] Use the New API list filtered to **Added in 24**, not the unfiltered default page.
- [ ] Read **PREVIEW** badges, identify JEPs, and use version-matched `--enable-preview`.
- [ ] Read **Deprecated in**, `@Deprecated(since, forRemoval)`, and replacements.
- [ ] Source removed APIs from the **Migration Guide**, not by guessing "removed" from a warning line.
- [ ] Distinguish removed `Context.APPLET`/`Window.warningString` from still-existing classes/modules.
- [ ] Audit behavior changes that do not remove symbols, such as **Security Manager in JDK 24**.
- [ ] Run `javac --release <minimum>`, `-Xlint:deprecation`, and `-Xlint:removal`.
- [ ] Run `jdeprscan` and `jdeps --jdk-internals` on relevant dependencies.
- [ ] Test classloading/linkage/runtime, not just compilation of the main module.
- [ ] Never use `--add-opens` or `--enable-preview` to mask removed-API errors.
- [ ] Assign migration owners and deadlines for `forRemoval` APIs or JDK-specific behavior.
- [ ] Cross-check JDK 25–27 docs and update when changing target releases.

## 16. Official References and Conclusion

### 16.1. Java 24 Documentation for Re-Verification

- [Oracle Javadoc 24 — API Overview](https://docs.oracle.com/en/java/javase/24/docs/api/): distinguishes **Java SE** and **JDK-specific** modules.
- [Oracle Javadoc 24 — New API List](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html): filter **Added in 24** to inspect new packages/classes/methods.
- [Oracle Javadoc 24 — Deprecated API List](https://docs.oracle.com/en/java/javase/24/docs/api/deprecated-list.html): filter **Deprecated in 24** to review terminal deprecations and replacements.
- [Oracle Javadoc 24 — Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html): APIs associated with JEP 478/487/494/495/499.
- [Oracle Javadoc 24 — API Help](https://docs.oracle.com/en/java/javase/24/docs/api/help-doc.html): explains Javadoc views and restricted methods.
- [Oracle JDK 24 Migration Guide — Removed APIs](https://docs.oracle.com/en/java/javase/24/migrate/removed-apis.html): **`Window.warningString`** and **`Context.APPLET`**.
- [Oracle JDK 24 Migration Guide — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html): features and CLI options outside Java SE API fields.
- [Oracle JDK 24 — jdeprscan](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html), [Running jdeprscan](https://docs.oracle.com/en/java/javase/24/core/running-jdeprscan.html): checking deprecated uses in bytecode/JARs.
- [Oracle JDK 24 — `ClassFile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): API for reading/writing/transforming class files.
- [Oracle JDK 24 — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): `windowFixed`/`windowSliding`/`scan`/`fold`.
- [Oracle JDK 24 — `ZipError`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/zip/ZipError.html): `@Deprecated(since="24", forRemoval=true)`.
- [Oracle JDK 24 — `AWTPermission`](https://docs.oracle.com/en/java/javase/24/docs/api/java.desktop/java/awt/AWTPermission.html): deprecated due to Security Manager removal of support.
- [Oracle JDK 24 — `System`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.html): `getSecurityManager` returns null, `setSecurityManager` throws `UnsupportedOperationException`.

### 16.2. JEPs and Docs Still Applicable After Java 24

- [JEP 484 — Class-File API](https://openjdk.org/jeps/484), [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): final in JDK 24.
- [JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478), [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): preview 24, final 25.
- [JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487), [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): final JDK 25.
- [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): preview 24; continue checking preview signatures on target JDKs.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): JDK 24 Security Manager behavior.
- [JEP 496 — Quantum-Resistant ML-KEM](https://openjdk.org/jeps/496): new ML-KEM parameters; `KEM` engine existed earlier.
- [JEP 277 — Enhanced Deprecation](https://openjdk.org/jeps/277): meaning of `since` and `forRemoval`.
- [Oracle Javadoc 27 — Deprecated API](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html), [Oracle Javadoc 27 — ClassFile](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html): check current status rather than treating Javadoc 24 as the final word.

### 16.3. Decision Summary

**Remember:** Use **Javadoc 24/New API** to find elements **added in 24** (such as final `Gatherers` and `java.lang.classfile`, or preview `javax.crypto.KDF`); use **Deprecated API** to learn which APIs **still exist yet should be replaced** (e.g., `ZipError`, `AWTPermission` marked `forRemoval=true` in 24); use **Migration Guide Removed APIs** to identify **what was actually removed** (Java SE 24: `java.awt.Window.warningString` and `javax.naming.Context.APPLET`). **`forRemoval=true` does not mean removed**, and **a symbol remaining present does not guarantee its behavior still works** (Security Manager disabled since 24). For modern upgrades, combine **`javac --release`, `jdeprscan`, `jdeps`, integration tests**, and **Javadoc 25–27**. Prefer supported final APIs, replace deprecated APIs semantically, and avoid carrying forward obsolete preview or legacy usage.
