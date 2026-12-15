# Distinguishing `--enable-preview` from `--add-modules` for Incubators

## 1. The Problem When Practicing Java 23 on Modern JDKs

In Java 23, some improvements are in **preview**, while other experimental libraries are delivered as **incubator modules**. Both are often loosely called "experimental features," yet **they have different lifecycles and activation flags**. Choosing the wrong flag can trigger compile errors, startup failures, or accidentally running your application on a JDK that lacks the expected API.

**Representative examples in JDK 23:**

- **Module Import Declarations** — **JEP 476 (Preview)**: the `import module java.base;` syntax is **enabled with `--enable-preview`** at compile and run time while in preview.
- **Vector API** — **JEP 469 (Eighth Incubator)**: classes like `jdk.incubator.vector.IntVector` and `VectorSpecies` live in module **`jdk.incubator.vector`**, added to the **module graph using `--add-modules jdk.incubator.vector`** for classpath programs.

This lesson belongs to the **Practice Environment** chapter, module **`JAVA_VERSION_JAVA23`**. The module explores Java 23 improvements **still useful in modern Java**, especially tooling, libraries, Markdown Javadoc, and language evolution trends. Thus this lesson explains both how to **reproduce JDK 23** and **how configuration changes on Java 24, 25, or 27** so unnecessary flags or outdated code are not retained.

> **Status as of November 2026:** JDK 23 and 24 are past their regular non-LTS support cycles; use them for **reproduction/migration labs**, not as new production deployment platforms. For new projects, prefer a supported JDK such as **Java 25 LTS**. Module import declarations became **final in Java 25**; **Vector API remains an incubator in Java 27 (JEP 537)**. Never treat an incubator module as a finalized API simply because it has persisted across multiple JDK releases.

## 2. Short Answer: Two Flags Solve Two Different Problems

| Criterion | `--enable-preview` | `--add-modules jdk.incubator.vector` |
| --- | --- | --- |
| **Purpose** | Enables **preview language/VM features** and **preview APIs** of the **current JDK** | Asks Java to **resolve one or more modules** into the module graph |
| **Java 23 examples** | `import module java.base;` (JEP 476), `Stream.gather` (JEP 473) | `jdk.incubator.vector.IntVector` (JEP 469) |
| **Compile time** | `javac --enable-preview --release 23 ...` or `-source 23` on **javac 23** | `javac --add-modules jdk.incubator.vector ...` for classpath projects |
| **Run time** | `java --enable-preview ...` on a **JVM of the matching preview version** | `java --add-modules jdk.incubator.vector ...` so the module is present at runtime |
| **Core mechanism** | Permits non-final language/VM features or preview APIs | **Module resolution** (JPMS); does not alter language level |
| **Enables the other flag?** | **No**: preview does not resolve incubator modules | **No**: resolving an incubator does not enable preview |
| **Usable together?** | **Yes**, when a program uses **both groups** | **Yes**, both separate permissions must be granted |
| **Needed forever?** | No; once a feature is final, drop preview unless another preview feature is used | As long as code uses the incubator module on a JDK carrying it, module resolution is still needed |

**Do not equate `--add-modules` with "experimental mode."** It is a general **module resolution** option usable with standard JDK modules or modules on the module path. Here we use it **to resolve the `jdk.incubator.vector` incubator module**; `--add-modules` itself does not declare an incubator API final.

### Decision Flow

```text
          Example source / dependencies
                        |
             Uses a JDK N preview?
                     /      \
                   yes       no
                    |         |
       javac/java --enable-preview   (no preview flag needed)
       javac --release N
                    \         /
                     \       /
          Uses an incubator module on classpath?
                     /      \
                   yes       no
                    |         |
       --add-modules <module-name>   (no extra add needed)
                    \         /
                     \       /
       Compile + run with matching compatible JDK/APIs
```

**If both answers are "yes," pass both flags.** Do not add `--enable-preview` merely because the compiler prints `using incubating module(s)`: that is an **incubator warning**, not a preview language error.

## 3. Preview Under JEP 12: Enables Features of That Exact JDK Only

A **preview feature** has a design and implementation complete enough for community evaluation, yet **no promise of permanent stability**. In subsequent Java releases, the feature may be **finalized**, re-previewed with changes, or withdrawn.

### Compile/Run Rules on JDK 23

**Enable at compile time:**

```bash
javac --enable-preview --release 23 -d out/23-preview PreviewOnlyDemo.java
```

**Enable at run time:**

```bash
java --enable-preview -cp out/23-preview PreviewOnlyDemo
```

These commands assume **`javac` and `java` truly come from JDK 23**, not merely an IDE project set to source level 23. `-source 23` can substitute for `--release 23` when using preview, though `--release` also restricts allowed platform APIs; **never combine `--release` with `-source/-target`**.

**You cannot** pass `javac 27 --enable-preview --release 23` to "recreate Java 23 preview." `--enable-preview` enables only **previews of the running compiler's own version**. To try a JDK 23 preview, you must use the corresponding **JDK 23 compiler and runtime**.

### Preview APIs Also Require Version Verification

Java 23 also includes **preview library APIs**, for example:

- **Stream Gatherers** — **JEP 473, Second Preview**; **JEP 485, Final in Java 24**.
- **Class-File API** — **JEP 466, Second Preview**; **JEP 484, Final in Java 24**.
- **Scoped Values** — **JEP 481, Third Preview**; **JEP 506, Final in Java 25**.

Thus, source calling `Stream.gather` in JDK 23 follows JDK 23 preview rules; **JDK 24+ uses the final API** and has no reason to enable preview just for Stream Gatherers. Source using **both Gatherers and another preview feature** on JDK 24 still needs preview **because of the remaining preview feature**.

### Preview Class Files Have Strict Runtime Binding

When a class uses a preview feature that marks the class file, the compiler emits **class-file minor version `65535`** alongside the **major version of that JDK** (Java 23: **67**). Such **preview-dependent** class files can run only on a **JDK of the same major version** with `--enable-preview`.

**Do not assume running `javac --enable-preview` stamps minor 65535 on every class file**: the compiler evaluates whether a class **actually depends on a preview**. Inspect specific APIs/syntax with `javap -verbose` rather than guessing from flags.

## 4. Incubator Under JEP 11: Libraries Packaged in Separate Modules

**Incubator modules** deliver **non-final APIs/tools** under a dedicated namespace. For the Vector API, the module is **`jdk.incubator.vector`**; classes are typically imported from `jdk.incubator.vector.*`.

### Module Graph and Why Resolution Is Needed

In the Java Platform Module System (JPMS), not **every module shipped in the JDK** enters the module graph of a classpath application by default. `jdk.incubator.vector` **is not automatically resolved** merely because a `.java` file contains `import jdk.incubator.vector.IntVector;`.

**For a program on the classpath (unnamed module):**

```bash
# When compiling on JDK 23:
javac --add-modules jdk.incubator.vector \
    -d out/23-incubator VectorOnlyDemo.java

# When running on JDK 23:
java --add-modules jdk.incubator.vector \
    -cp out/23-incubator VectorOnlyDemo
```

When the JDK provides that module, these commands may print an **incubator warning** such as `using incubating module(s): jdk.incubator.vector`. This warning is **normal and intentional**; **do not add `--enable-preview`** trying to silence it.

### Why Must It Be Passed at Both Compile Time and Run Time?

- **Compile:** `javac` must resolve the module to see package `jdk.incubator.vector` and classes like `IntVector` and `VectorSpecies`.
- **Run:** the JVM must resolve the module to load those classes; if omitted from the runtime graph, execution fails with **`NoClassDefFoundError`/`ClassNotFoundException`** or startup failure.
- **Having the module in the JDK is not enough:** `java --list-modules` proves the module **exists in the runtime image**, **not** that it was added to the graph for a specific run.

### Named Module: `requires` Instead of Relying Only on `--add-modules`

If the application is a **named module** (with `module-info.java`), the module descriptor should explicitly declare:

```java
module com.acme.vectorapp {
    requires jdk.incubator.vector;
}
```

This is an **illustrative `module-info.java` snippet** (unlike the classpath example in Section 7). `requires` causes the module system to **resolve the dependency** when the main module resolves; in that case, you **do not necessarily need `--add-modules jdk.incubator.vector`** on every command. By contrast, **classpath** applications have no `module-info.java`, so they usually need `--add-modules` at compile and run time.

**Important limits:** `--add-modules` does **not** grant access to unexported internal packages, is **not** equivalent to `--add-exports`, does **not** download external Maven dependencies, and does **not** promote an incubator module into a standard Java SE API.

## 5. Verify the Exact JDK and Incubator Module Before Running

### Bash on Linux/macOS

```bash
java -version
javac -version
command -v java
command -v javac

# Check whether the incubator module is present in the current JDK:
java --list-modules | grep '^jdk.incubator.vector@'
```

### PowerShell on Windows

```powershell
java -version
javac -version
Get-Command java -All
Get-Command javac -All

java --list-modules | Select-String '^jdk.incubator.vector@'
```

The `--list-modules` output may include a version after `@`, e.g., `jdk.incubator.vector@23`. If the module is absent:

1. Verify which JDK/distribution `java` actually comes from and whether it is a **custom `jlink` image** that stripped the module.
2. Confirm that the JDK build includes the Vector API incubator.
3. **Never** download a standalone JAR named `jdk.incubator.vector.jar` expecting to drop it into a JDK; incubator modules are built and tightly coupled with their JDK release.

### When Multiple JDKs Are Installed

You can define environment variables `JDK23_HOME`, `JDK24_HOME`, `JDK25_HOME`, and `JDK27_HOME` pointing to installed JDKs from **trusted sources**. These are **custom user variables**, not standard ones generated by the JDK:

```bash
"$JDK23_HOME/bin/javac" -version
"$JDK23_HOME/bin/java" --list-modules | grep jdk.incubator.vector
"$JDK27_HOME/bin/java" -version
```

**Windows PowerShell** uses the call operator `&`:

```powershell
& "$env:JDK23_HOME\bin\javac.exe" -version
& "$env:JDK23_HOME\bin\java.exe" --list-modules | Select-String 'jdk.incubator.vector'
& "$env:JDK27_HOME\bin\java.exe" -version
```

Do not rely on `JAVA_HOME` alone: `PATH`, IDEs, Maven/Gradle toolchains, and JUnit test JVMs may invoke a **different JDK**. Only after verifying the real compiler and runtime should you compare preview and incubator behavior.

## 6. Lab A — Preview Only, **No Incubator Needed**

In Java 23, **Module Import Declarations (JEP 476)** allow `import module java.base;` to import public top-level types from packages exported by `java.base`.

Create **`PreviewOnlyDemo.java`**:

```java
import module java.base; // Preview on JDK 23/24; final since JDK 25

public class PreviewOnlyDemo {
    public static void main(String[] args) {
        List<String> versions = List.of("Java 23", "Java 25");
        System.out.println(versions);
    }
}
```

### Compile and Run with JDK 23

```bash
mkdir -p out/23-preview

"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-preview PreviewOnlyDemo.java

"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-preview PreviewOnlyDemo
```

**Expected output:**

```text
[Java 23, Java 25]
```

**No `--add-modules jdk.incubator.vector` is needed**, because the example **does not use the Vector API**. `java.base` is the foundational module resolved by default; `import module java.base;` is **preview syntax** here, not an incubator module request.

### How Flags Change on Newer JDKs

| Java | `import module` Status | Compile | Run |
| --- | --- | --- | --- |
| **23** | Preview — JEP 476 | `javac --enable-preview --release 23` | `java --enable-preview` |
| **24** | Second Preview — JEP 494 | `javac --enable-preview --release 24` | `java --enable-preview` |
| **25** | **Final** — JEP 511 | `javac --release 25` | `java` |
| **27** | Final | `javac --release 27` | `java` |

On **JDK 25+**, remove `--enable-preview` unless the application uses another preview feature. If you must support JDKs older than 23, use standard imports such as `import java.util.List;` instead of `import module`.

## 7. Lab B — Vector API Incubator Only, **No Preview Needed**

The **Vector API** expresses **SIMD (Single Instruction, Multiple Data)** computations over lanes of elements. Its API lives in the JDK-specific module **`jdk.incubator.vector`**, not `java.base`.

Create **`VectorOnlyDemo.java`**:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorOnlyDemo {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        int[] input = {
                1, 2, 3, 4, 5, 6, 7,
                8, 9, 10, 11, 12, 13
        };
        int[] output = new int[input.length];

        int index = 0;
        int bound = SPECIES.loopBound(input.length);

        // Process full vectors without reading past array end.
        for (; index < bound; index += SPECIES.length()) {
            IntVector values = IntVector.fromArray(
                    SPECIES, input, index);
            values.add(10).intoArray(output, index);
        }

        // Scalar tail loop when element count is not divisible by lanes.
        for (; index < input.length; index++) {
            output[index] = input[index] + 10;
        }

        System.out.println("lanes=" + SPECIES.length());
        System.out.println(Arrays.toString(output));
    }
}
```

### Compile and Run on JDK 23

**Bash (Linux/macOS):**

```bash
mkdir -p out/23-incubator

"$JDK23_HOME/bin/javac" \
    --add-modules jdk.incubator.vector \
    -d out/23-incubator VectorOnlyDemo.java

"$JDK23_HOME/bin/java" \
    --add-modules jdk.incubator.vector \
    -cp out/23-incubator VectorOnlyDemo
```

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force out/23-incubator | Out-Null

& "$env:JDK23_HOME\bin\javac.exe" --add-modules jdk.incubator.vector -d out/23-incubator VectorOnlyDemo.java
& "$env:JDK23_HOME\bin\java.exe" --add-modules jdk.incubator.vector -cp out/23-incubator VectorOnlyDemo
```

**Expected output:** lane count depends on CPU/JVM; the resulting array is **mathematically invariant**:

```text
lanes=<lane count depending on CPU/JIT>
[11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23]
```

`lanes=...` is a **placeholder**, not a measured constant. `SPECIES_PREFERRED` selects the optimal vector shape for the current CPU/JVM; never hardcode an assumption that `lanes` equals 4 or 8. Because the scalar tail loop handles remaining elements, the code works correctly even when the array is shorter than one vector.

**No `--enable-preview` is needed**, because the source uses no Java 23 preview feature. The incubator warning (if printed) is a **normal signal that the incubating module was resolved**, not an error to suppress with unrelated flags.

### Using on JDK 24, 25, 27

Across those releases, **Vector API remains an incubator**, unlike finalized Module Imports and Gatherers. Example for JDK 27:

```bash
mkdir -p out/27-incubator
"$JDK27_HOME/bin/javac" \
    --add-modules jdk.incubator.vector \
    -d out/27-incubator VectorOnlyDemo.java

"$JDK27_HOME/bin/java" \
    --add-modules jdk.incubator.vector \
    -cp out/27-incubator VectorOnlyDemo
```

JDK 27 corresponds to **JEP 537, Vector API (Twelfth Incubator)**. Although the API has stabilized considerably across rounds, it carries **no permanent compatibility guarantee** like final Java SE APIs. When upgrading JDKs, review the corresponding Javadoc/JEP, rebuild, and benchmark on target CPUs.

### Why `--release` Is Omitted in the Vector-Only Command

Here we invoke **the target JDK's own `javac`**, which compiles for that release by default. With a **JDK-specific incubator module**, this avoids confusing `--release N` (which checks **the standard platform API of N**) with a **JDK-specific module present in the actual build**. If a project requires `--release`, set it to **the exact release doing the compilation** and confirm the compiler still sees the incubator module in that environment. **Do not pass `--release 23` to a newer `javac` expecting to reproduce JDK 23's exact incubator API**.

## 8. Lab C — A Program Using **Both Preview and Incubator**

When source combines **JDK 23's** preview module import syntax with `IntVector`, **both independent mechanisms** must be enabled.

Create **`BothModesDemo.java`**:

```java
import module java.base; // Preview on JDK 23/24
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class BothModesDemo {
    public static void main(String[] args) {
        VectorSpecies<Integer> species =
                IntVector.SPECIES_PREFERRED;
        int[] input = new int[species.length()];
        int[] output = new int[input.length];

        Arrays.fill(input, 7);
        IntVector.fromArray(species, input, 0)
                .mul(2)
                .intoArray(output, 0);

        // List and Arrays are imported via "import module java.base".
        System.out.println("first=" + output[0]);
        System.out.println("elements=" + List.of(output.length));
    }
}
```

Output is **`first=14`** and `elements=[N]` where `N = species.length()` (architecture-dependent). The array is sized to the exact lane count, preventing out-of-bounds access.

### Compiling on JDK 23: Both Flags Passed Together

```bash
mkdir -p out/23-both

"$JDK23_HOME/bin/javac" \
    --enable-preview --release 23 \
    --add-modules jdk.incubator.vector \
    -d out/23-both BothModesDemo.java

"$JDK23_HOME/bin/java" \
    --enable-preview \
    --add-modules jdk.incubator.vector \
    -cp out/23-both BothModesDemo
```

| If You Omit... | Consequence |
| --- | --- |
| Omit `--enable-preview` at compile time | `import module ...` syntax is rejected by compiler 23. |
| Omit `--add-modules jdk.incubator.vector` at compile time | `IntVector`/`VectorSpecies` are invisible in the classpath app's module graph. |
| Omit `--enable-preview` at run time | May be rejected because the class file is marked as preview-dependent on JDK 23. |
| Omit `--add-modules` at run time | Vector API module is not resolved, leading to class/module load failure. |

**PowerShell** can run each command on **a single line**:

```powershell
New-Item -ItemType Directory -Force out/23-both | Out-Null
& "$env:JDK23_HOME\bin\javac.exe" --enable-preview --release 23 --add-modules jdk.incubator.vector -d out/23-both BothModesDemo.java
& "$env:JDK23_HOME\bin\java.exe" --enable-preview --add-modules jdk.incubator.vector -cp out/23-both BothModesDemo
```

### Moving This Example to JDK 25 or 27

`import module` **became final in JDK 25**, so **drop `--enable-preview`** if no other preview feature is used. However, **keep `--add-modules jdk.incubator.vector`** because the Vector API is still incubating:

```bash
mkdir -p out/25-both
"$JDK25_HOME/bin/javac" \
    --add-modules jdk.incubator.vector \
    -d out/25-both BothModesDemo.java
"$JDK25_HOME/bin/java" \
    --add-modules jdk.incubator.vector \
    -cp out/25-both BothModesDemo
```

**Recompilation is mandatory**; never copy Java 23 preview `BothModesDemo.class` to Java 25. If on Java 27 you add **another** preview feature (such as a preview primitive-pattern variant per JEP 532), `--enable-preview` becomes necessary again **because of Java 27's new preview**, not because of finalized `import module`.

## 9. Contrasting with Markdown Javadoc and Final APIs

As a reference point against the two non-final mechanisms, **Markdown Javadoc** is an example **standard right from Java 23** under **JEP 467**.

```java
/// Computes the sum of two integers.
///
/// - Uses **Markdown** for description.
/// - Requires neither preview nor incubator flags.
public final class StandardDocDemo {
    /// @param a first operand
    /// @param b second operand
    /// @return sum of the two integers
    public static int sum(int a, int b) {
        return Math.addExact(a, b);
    }
}
```

On JDK 23+:

```bash
"$JDK23_HOME/bin/javac" StandardDocDemo.java
"$JDK23_HOME/bin/javadoc" -d docs/23 StandardDocDemo.java
```

**Do not add `--enable-preview` or `--add-modules jdk.incubator.vector`**. They add nothing to standard Markdown documentation. Likewise, **Stream Gatherers became final in JDK 24 (JEP 485)** and **Class-File API became final in JDK 24 (JEP 484)**, so those APIs **no longer require preview** when running on a sufficiently recent JDK without other previews.

**Key takeaway:** Flags must match the **feature status of the current JDK**, not the year a feature first appeared. Never invent a hypothetical "`--enable-experimental-all`": Java separates **preview**, **incubator modules**, and **experimental JVM options**, each with distinct flags and stability levels.

## 10. Maven Configuration: Compiler, Tests, and Module Resolution

When structuring a Java 23 exercise as a Maven project, manage **compiler JDK**, **target release**, **compiler flags**, and **test JVM flags** as four parts of one contract.

### 10.1. Maven Module Using Only the Vector Incubator

Place the snippets below **inside `<project>...` of `pom.xml`**, not as a standalone POM:

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>23</release>
                <compilerArgs>
                    <arg>--add-modules</arg>
                    <arg>jdk.incubator.vector</arg>
                </compilerArgs>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.3</version>
            <configuration>
                <argLine>--add-modules jdk.incubator.vector</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**This demonstrates flag placement, not a recommendation to pin these plugin versions forever.** Choose up-to-date Maven plugins compatible with your project policy; most importantly, ensure **Maven Compiler Plugin uses a JDK 23 toolchain** when reproducing JDK 23's Vector API, rather than relying only on `<release>23</release>` under a newer compiler.

**If the module uses only Vector incubator:** `--enable-preview` **is not needed**. If running `BothModesDemo` on Java 23, add `<enablePreview>true</enablePreview>` to the compiler configuration and append `--enable-preview` to Surefire's `argLine`:

```xml
<!-- Add ONLY to compiler configuration for the JDK23 BOTH profile -->
<enablePreview>true</enablePreview>

<!-- Set ONLY in surefire configuration for the JDK23 BOTH profile -->
<argLine>--enable-preview --add-modules jdk.incubator.vector</argLine>
```

**Do not reuse the JDK 23 preview configuration for Java 25** once sources migrate to final APIs. If the app still uses Vector, **keep only `--add-modules`** on the corresponding JavaExec and test JVMs.

**Very important with JaCoCo or other plugins:** `argLine` may already hold Java agents, JVM flags, or plugin-injected variables. **Merge** flags into the existing `argLine` instead of overwriting it and breaking coverage or instrumentation. Also check Maven **Failsafe** if integration tests run in a separate JVM.

### 10.2. Maven Toolchains Are Not `--release`

`maven.compiler.release=23` controls source/API targets, yet **does not ensure** Maven or the compiler JVM is JDK 23. When reproducing an incubator:

1. Select **JDK 23** via Maven Toolchains or launch Maven with the chosen JDK.
2. Verify the actual compiler and test JVM via Maven logs and `java -version`.
3. Ensure `jdk.incubator.vector` exists in that JDK and resolves during compile and tests.
4. Use **separate profiles** for Java 24/25/27 if APIs or flags change.

Never copy a JDK 27 incubator JAR as a dependency for JDK 23: this API belongs to a **module bound to a specific JDK build**.

## 11. Gradle Configuration: Separating Compile, Test, and JavaExec

**Gradle Java Toolchains** choose the JDK for compile, test, and Javadoc as configured; `options.release` manages the source/API/class-file target. Pick a **Gradle wrapper** supporting the target JDK version.

### 11.1. Gradle Groovy DSL for Vector-Only on JDK 23

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(23)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 23
    options.compilerArgs += [
        '--add-modules', 'jdk.incubator.vector'
    ]
}

tasks.withType(Test).configureEach {
    jvmArgs '--add-modules', 'jdk.incubator.vector'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--add-modules', 'jdk.incubator.vector'
}
```

Flags **apply only when running the matching task**. Running `gradle test` receives `Test` JVM flags, while running the app outside Gradle with `java -jar` still needs the module flag if running on the classpath.

### 11.2. If a Project Also Uses a JDK 23 Preview

Add to a **separate profile/subproject**:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['--enable-preview']
}

tasks.withType(Test).configureEach {
    jvmArgs '--enable-preview'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--enable-preview'
}
```

**Do not enable preview across an entire multi-project build** when only one Java 23 preview lab requires it. On JDK 25/27 where module imports are final while Vector remains incubating, omit the `--enable-preview` lines from subprojects using module imports.

**Caution:** a JDK 23 toolchain can differ from the **Gradle daemon JVM**, and an IDE can invoke Gradle with yet another JVM. Read the actual JDK version in build output rather than assuming from `JAVA_HOME`.

## 12. Quick Testing with `java File.java` and `jshell`

**Source-file mode** works well for single-file labs, preventing `.class` files from mixing across configurations. The current JDK's `java` launcher compiles and runs directly; place options **before the filename**.

### Running Source Directly on JDK 23

```bash
# A: JDK 23 preview only
"$JDK23_HOME/bin/java" --enable-preview PreviewOnlyDemo.java

# B: incubator only
"$JDK23_HOME/bin/java" --add-modules jdk.incubator.vector \
    VectorOnlyDemo.java

# C: both mechanisms together
"$JDK23_HOME/bin/java" --enable-preview \
    --add-modules jdk.incubator.vector BothModesDemo.java
```

**Source-file mode does not bypass version rules.** Running `PreviewOnlyDemo.java` with a Java 25 launcher needs no preview because module imports are final, whereas the Vector API still requires `--add-modules`. On JDK 23, `--enable-preview` is mandatory for module imports.

### Using `jshell` with Real APIs and Modules

```bash
# Launch JDK 23 jshell to try a preview language feature:
"$JDK23_HOME/bin/jshell" --enable-preview

# Launch JDK 23 jshell to try the Vector API:
"$JDK23_HOME/bin/jshell" --add-modules jdk.incubator.vector

# To try both preview and incubator together:
"$JDK23_HOME/bin/jshell" --enable-preview \
    --add-modules jdk.incubator.vector
```

Inside the incubator `jshell` session, try:

```java
import jdk.incubator.vector.*;
IntVector.SPECIES_PREFERRED.length()
```

**Preview does not need to be enabled just to import `IntVector`**; for `import module java.base;` on JDK 23, `--enable-preview` is required. Use the `jshell` bundled with the exact JDK you are testing; do not assume JDK 27's `jshell` behaves identically for JDK 23 preview syntax.

## 13. Verifying Class Files and the Module Graph

### 13.1. Checking Class-File Versions

After compiling with `javac`:

```bash
"$JDK23_HOME/bin/javap" -verbose \
    -classpath out/23-preview PreviewOnlyDemo

"$JDK23_HOME/bin/javap" -verbose \
    -classpath out/23-incubator VectorOnlyDemo
```

Inspect:

- **`major version`**: Java 23 = **67**, Java 24 = **68**, Java 25 = **69**, Java 27 = **71**.
- **`minor version`**: `65535` for **preview-dependent class files**; typically `0` for standard classes.
- **Class references**: Vector-only classes contain references to `jdk/incubator/vector/*` even though they are **not preview-dependent class files**.

**Never assume incubator = minor `65535`.** Vector API is an **incubating module**, not a preview language/VM feature. Class files calling incubator APIs can still carry **minor `0`**; the **module dependency** itself is the runtime constraint.

### 13.2. Inspecting Modules and Dependencies

```bash
"$JDK23_HOME/bin/java" --list-modules
"$JDK23_HOME/bin/java" --describe-module jdk.incubator.vector
```

For a packaged JAR, you can check:

```bash
jdeps --list-deps vector-demo.jar
```

`vector-demo.jar` is an **illustrative name**: package it with `jar` first before running the command. `jdeps` analyzes module dependencies across class files, though it **does not guarantee all code paths succeed** and does not replace a smoke test on the actual JDK/runtime image.

**Module path note:** `--module-path` specifies directories/JARs containing **application modules**, whereas `--add-modules` requests resolving additional root modules. The two options solve **different problems**. For an incubator already built into the JDK image, do not pass a custom incubator JAR path to `--module-path`.

### 13.3. Never Mix Outputs Across Profiles

Example structure:

```text
labs/
├── PreviewOnlyDemo.java
├── VectorOnlyDemo.java
├── BothModesDemo.java
├── out/
│   ├── 23-preview/
│   ├── 23-incubator/
│   ├── 23-both/
│   ├── 24-preview/
│   ├── 25-stable/
│   └── 27-incubator/
└── docs/
    └── 23/
```

**Isolate outputs by JDK and flag combination** so you never compile a JDK 23 preview and accidentally run the stale `.class` on JDK 25. In build tools, cache keys should include **JDK major version, Gradle/Maven version, and compiler flags**.

## 14. Cross-Version Practice and CI Matrix

**This matrix reflects the status as of November 2026**; do not assume a Java 23 command runs unchanged on Java 27.

| Job | JDK compiler/runtime | Source/feature | Compile flags | Runtime flags |
| --- | --- | --- | --- | --- |
| **JDK23 preview** | JDK 23 | `PreviewOnlyDemo` (`import module`) | `--enable-preview --release 23` | `--enable-preview` |
| **JDK23 incubator** | JDK 23 | `VectorOnlyDemo` | `--add-modules jdk.incubator.vector` | `--add-modules jdk.incubator.vector` |
| **JDK23 combined** | JDK 23 | `BothModesDemo` | **Both preview and add-modules** | **Both preview and add-modules** |
| **JDK24 module import** | JDK 24 | `PreviewOnlyDemo` — JEP 494 | `--enable-preview --release 24` | `--enable-preview` |
| **JDK24 Gatherers final** | JDK 24 | `Stream.gather` — JEP 485 | No preview for Gatherers | No preview for Gatherers |
| **JDK25 module import final** | JDK 25 | `PreviewOnlyDemo` — JEP 511 | `--release 25`, no preview | No preview |
| **JDK25 Vector incubator** | JDK 25 | `VectorOnlyDemo` | `--add-modules jdk.incubator.vector` | `--add-modules jdk.incubator.vector` |
| **JDK27 module import final** | JDK 27 | `PreviewOnlyDemo` | `--release 27`, no preview | No preview |
| **JDK27 Vector incubator** | JDK 27 | `VectorOnlyDemo` — JEP 537 | `--add-modules jdk.incubator.vector` | `--add-modules jdk.incubator.vector` |
| **Other JDK27 preview** | JDK 27 | E.g. primitive patterns JEP 532 | `--enable-preview --release 27` | `--enable-preview` |

### Conditions CI Must Verify

1. Log **`java -version`, `javac -version`, vendor/build**, and launcher paths.
2. Verify the target module exists via `java --list-modules` before running incubator jobs.
3. Clean the output directory of the active job/profile.
4. Pass flags **to both the compiler and test/runtime JVMs**, not just one side.
5. Never attempt to run **JDK 23 preview class files on JVM 24/25/27**.
6. Use source code and preview APIs **matching the exact JDK**; a newer compiler cannot recreate old previews via `--release 23`.
7. Treat incubator warnings as a **signal to monitor**, never removing flags or silencing warnings by skipping tests.
8. Keep legacy JDK 23 jobs scoped to limited testing; run production on a **supported JDK**.

### Plugins and Profilers

- With **JUnit/Surefire/Failsafe**, ensure the test process receives `--enable-preview` if tests or classes belong to that preview release.
- With **JMH / Vector API benchmarks**, measure on the same CPU, JDK, and SIMD shape; **do not claim the Vector API always beats scalar loops** on every processor.
- With **JaCoCo / bytecode instrumentation**, the plugin must understand the build JDK's class-file major/minor version; if it errors, upgrade the plugin and verify the toolchain before dropping preview or incubator usage.
- With **JFR / async-profiler**, certain builds/tools require support for newer JDKs. **Do not blame every startup failure on these two flags** when the true culprit is an agent or library.

## 15. Common Errors: Which Message Belongs to Which Mechanism?

| Symptom | Likely Real Cause | Resolution |
| --- | --- | --- |
| `preview features are disabled by default` compiling `import module` on JDK 23 | **Language preview** not enabled | Run `javac 23 --enable-preview --release 23` |
| `invalid source release 23 with --enable-preview` on JDK 25/27 | Can enable preview **only for the current compiler** | Use JDK 23 compiler to reproduce, or port source to final APIs on the newer JDK |
| JVM rejects class with **minor 65535** | Preview class not enabled on matching version | Run `java --enable-preview` on a JVM of the **same major version** |
| `package jdk.incubator.vector is not visible` | Incubator module not resolved at compile time | `javac --add-modules jdk.incubator.vector` |
| `NoClassDefFoundError: jdk/incubator/vector/IntVector` | Runtime did not resolve Vector module, or image lacks module | Check `java --list-modules` and `java --add-modules` |
| `Module jdk.incubator.vector not found` | JDK/runtime image omits the module | Use a JDK distribution/image providing it, not just flags |
| `WARNING: Using incubator modules` | Using an incubator module as designed | No `--enable-preview` needed; plan API reviews/upgrades |
| `--enable-preview` passed yet `IntVector` still not found | Preview does not add modules to the graph | Add `--add-modules jdk.incubator.vector` at compile and run |
| `--add-modules` passed yet `import module java.base` fails on JDK 23 | Module resolution does not enable preview syntax | Add `--enable-preview --release 23` |
| `--add-modules` errors on invalid name | Supplied package or JAR name instead of **module name** | Use `jdk.incubator.vector`; verify with `--list-modules` |
| `--enable-preview` fails to enable an old preview on JDK 27 | Preview syntax/semantics changed or withdrawn | Use current JDK 27 final APIs/JEPs rather than copying JDK 23 source verbatim |
| `import module` is final yet JDK 25 build still passes preview flag | Stale configuration reused | Remove preview flag if no other preview feature is used |
| Vector API still emits warning on JDK 27 | **JEP 537** is still incubating | Keep module resolution; assess API version risk |
| Gradle/Maven selects a different JDK than terminal | Daemon, runner, toolchain, or test JVM differs | Print JDK version in every job; enforce toolchains explicitly |
| `ClassNotFoundException` despite clean compile | Wrong classpath/module path at runtime | Check `-cp`/`--module-path`, output directory, and main class |
| SIMD output differs across CPUs | `SPECIES_PREFERRED` has different lane counts | Test correctness independent of vector length using tail loops or masks |

**Error examples illustrate failure categories only.** Exact text and stack traces vary across JDK builds, compilers, module graphs, and operating systems; never build log parsers tied to a single diagnostic string.

## 16. Self-Check Questions and Checklist

### Questions

1. **On Java 23, which flag does `import module java.base;` require?** `--enable-preview` at compile and run time, using `javac` from JDK 23 with `--release 23` or `-source 23`.
2. **On Java 23, which flag does `IntVector` require?** `--add-modules jdk.incubator.vector` to resolve the module for classpath applications, at both compile and run time.
3. **What if a program uses both?** Pass **both flags**; neither flag replaces the other.
4. **Does a named module declaring `requires jdk.incubator.vector;` always need `--add-modules`?** No, when the dependency already resolves via `requires` in the module graph.
5. **Does `--add-modules` turn an incubator into a final API?** No, it merely adds the module to the graph.
6. **Can a Java 23 preview class run on JDK 27 with `--enable-preview`?** Never assume that; preview class files depend on major version and must be recompiled against the target JDK's APIs/features.
7. **Are module imports still preview in Java 25?** No, **final under JEP 511**; drop `--enable-preview` if no other preview is used.
8. **Is the Vector API final in Java 27?** No, still **twelfth incubator under JEP 537**.
9. **Should `using incubating module(s)` be fixed with `--enable-preview`?** No; that notice comes from the incubator mechanism.
10. **Which of those two flags does Java 23's `///` Markdown Javadoc need?** Neither; **JEP 467 is final**.

### Practice Checklist

- [ ] Verified the **actual compiler/runtime JDK running**, not just IDE language level.
- [ ] Confirmed `java --list-modules` lists `jdk.incubator.vector` when needed.
- [ ] For **JDK 23 previews**, compiled with `--enable-preview --release 23` and ran with `--enable-preview`.
- [ ] For **Vector incubator on the classpath**, passed `--add-modules jdk.incubator.vector` at compile and run time.
- [ ] For **sources using both**, passed **both flags** at compile and run time.
- [ ] For **named modules**, declared `requires jdk.incubator.vector` properly instead of relying blindly on classpath flags.
- [ ] Separated `out/23-preview`, `out/23-incubator`, `out/23-both`, and outputs of other JDKs.
- [ ] Never mixed minor `65535` preview class files from JDK 23 into JDK 25/27.
- [ ] When moving JDK 23 → 25, removed the preview flag for **finalized module imports**, while keeping incubator resolution for **Vector**.
- [ ] Did not treat the incubating Vector API as final; tested compatibility per JEP/JDK and CPU.
- [ ] Configured Maven/Gradle/CI to pass flags to the right **compiler, tests, and application runner**, and verified the real launcher.
- [ ] Used a currently supported JDK for new applications and production workloads.

## Official and Valuable References

1. [Oracle Java 23 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html): `--enable-preview` rules, matching compiler release, and preview runtime major version lock.
2. [OpenJDK — JEP 12: Preview Features](https://openjdk.org/jeps/12): language/VM preview mechanism, preview class files, and final/re-preview lifecycle.
3. [OpenJDK — JEP 11: Incubator Modules](https://openjdk.org/jeps/11): packaging experimental APIs into `jdk.incubator.*` modules and the module graph.
4. [Dev.java — Using JDK Preview Features](https://dev.java/learn/first-steps/using-preview/): distinguishing preview/experimental/incubator, classpath incubator `--add-modules`, and named module `requires`.
5. [Dev.java — Extending the Module Graph with `--add-modules`](https://dev.java/learn/modules/add-modules-reads/): adding root modules at compile/run time and understanding module resolution.
6. [Oracle Java 23 — The `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html), [The `java` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html): `--release`, `--enable-preview`, `--add-modules`, `-cp`, and source-file launcher.
7. [Oracle Java 23 — Module Import Declarations](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html), [OpenJDK — JEP 476](https://openjdk.org/jeps/476): preview language example; [JEP 511](https://openjdk.org/jeps/511) final in Java 25.
8. [Oracle Java 23 — `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/23/docs/api/jdk.incubator.vector/module-summary.html), [Vector API package](https://docs.oracle.com/en/java/javase/23/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html), [OpenJDK — JEP 469](https://openjdk.org/jeps/469): Vector API incubating in JDK 23.
9. [OpenJDK — JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537), [Oracle Java 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): still incubating in JDK 27.
10. [OpenJDK — JEP 473 (Stream Gatherers, Preview)](https://openjdk.org/jeps/473), [JEP 485 (Final)](https://openjdk.org/jeps/485), [JEP 466 (Class-File API Preview)](https://openjdk.org/jeps/466), [JEP 484 (Final)](https://openjdk.org/jeps/484): preview library APIs standardized in JDK 24.
11. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): Javadoc feature final right in Java 23, requiring neither flag.
12. [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html), [Apache Maven — Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): configuring compiler/toolchain, preview, and additional module options.
