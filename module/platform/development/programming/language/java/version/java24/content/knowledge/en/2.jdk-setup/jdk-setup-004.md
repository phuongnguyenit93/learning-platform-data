# Configuring the Java 24 SDK, Language Level, and Runtime in an IDE

Java 24 is the Java SE release published in March 2025. Before learning or testing **JDK 24** capabilities such as Stream Gatherers, the Class-File API, virtual thread improvements, AOT, or post-quantum cryptographic algorithms, you first need to know exactly **which JDK compiles the code** and **which JVM executes the program**. Simply selecting "Java 24" in one IDE dropdown does not guarantee both.

> **Usage timing note (November 2026):** Java 24 is a *non-LTS* release whose regular Oracle update cycle ended in September 2025. Use JDK 24 to study release-specific features, reproduce issues, or test compatibility; for new systems requiring long-term maintenance, prefer a supported LTS release (such as Java 25) aligned with your JDK vendor's support policy. Archived JDK 24 builds may lack recent security patches; do not use them by default for production.

## 1. Distinguishing Configuration Layers

| Layer | Role | Question to answer |
| --- | --- | --- |
| **Project SDK / Module SDK** | The JDK the IDE associates with a project or module to resolve standard libraries and compile when using the IDE's built-in builder | Which JDK directory is the IDE referencing? |
| **Language level** | The Java syntax level accepted by the IDE editor and compiler; can be chosen per module | Are Java 24 syntax or preview modes enabled? |
| **Compiler JDK and `--release`** | The JDK performing compilation; `--release 24` constrains syntax, standard APIs, and output to Java 24 compatibility | Which version are the `.class` files compiled for? |
| **Build tool JVM** | The JVM launching Maven or Gradle; can differ from the compilation JDK when toolchains are used | Which JVM is running Maven/Gradle? |
| **Application runtime / Run Configuration** | The JVM actually running the application, debugger, or tests | When running, what are `java.version` and `java.home`? |
| **IDE runtime and terminal** | The JVM running the IDE itself and the `java` command in the terminal; not necessarily identical to the layers above | Which setting is actually being checked? |

For example: if Project SDK = JDK 24, yet the Run Configuration uses JDK 21, Java 24 compiled code can fail with `UnsupportedClassVersionError`. Conversely, having JDK 25 and compiling with `--release 24` produces Java 24 target bytecode, but that **does not prove** the application is running on JDK 24.

Practical rule for this lesson: **compiler supporting release 24 → language level 24 → Java 24 output → Run with JDK 24**. On real projects, store compiler/release requirements in the build configuration to keep IDE, terminal, and CI aligned. Java 24 bytecode has **major version 68**.

## 2. Preparing JDK 24 and Verifying Paths

1. Install **JDK 24** from a trusted distribution matching your OS and CPU architecture (x64/ARM64). For archived builds, see the [Oracle Java SE 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html); check license terms, file hashes/integrity, and patch warnings. A JRE alone does not include `javac`.
2. Note the **JDK root directory** containing `bin/java` and `bin/javac`. For example, Windows: `C:\jdks\jdk-24`; Linux: `/opt/jdk-24`. This is the path you supply to the IDE and `JAVA_HOME`, not the path to `bin`.
3. If multiple JDKs are installed, prefer selecting the version **per project**. You can set environment variables temporarily for the active terminal:

**Windows PowerShell** (replace path with your installed JDK 24):

```powershell
$env:JAVA_HOME = 'C:\jdks\jdk-24'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
java -version
javac -version
Get-Command java
```

**Linux/macOS** (path depends on installation method; on macOS you can use `/usr/libexec/java_home -v 24` to locate a registered JDK):

```bash
export JAVA_HOME=/opt/jdk-24
export PATH="$JAVA_HOME/bin:$PATH"
java -version
javac -version
command -v java
```

Expected result: both `java -version` and `javac -version` belong to branch **24**. On machines with multiple JDKs, also check executable resolution (`Get-Command java` or `command -v java`). Changing `JAVA_HOME` in a terminal **does not automatically update** Run Configurations or toolchains explicitly configured inside the IDE.

## 3. Configuring Each IDE

### 3.1. IntelliJ IDEA

In a current IntelliJ IDEA version that supports Java 24:

1. Go to **File → Project Structure → SDKs** (or the SDK management section), choose **Add JDK**, and point to the JDK 24 root directory.
2. Under **Project Structure → Project**, set **Project SDK = JDK 24** and **Language level = 24**. For testing standardized Java 24 features, pick the standard language level and **do not enable preview**.
3. For multi-module projects, inspect **Project Structure → Modules → Dependencies → Module SDK** and **Modules → Sources → Language level**; modules can override project-level settings.
4. If using IntelliJ's built-in compiler, check **Settings → Build, Execution, Deployment → Compiler → Java Compiler** and set the target bytecode version to **24**; if the project uses Maven/Gradle, edit `pom.xml` or `build.gradle(.kts)` as in Section 4 rather than changing only IDE settings.
5. Open **Run → Edit Configurations → Java Application configuration → JRE**, choose **JDK 24**, and verify the module/classpath. Run the verification program in Section 5 to confirm the actual JVM.

**With Maven/Gradle in IntelliJ:** also inspect **Settings → Build Tools → Maven → Runner → JRE** or **Settings → Build Tools → Gradle → Gradle JVM**. These control the JVM running the *build tool*, not necessarily the compilation toolchain or application JVM. When the IDE delegates build/run to Maven or Gradle, the build configuration and toolchain are decisive; re-sync the project after editing them.

### 3.2. Eclipse IDE

1. Use an **actively maintained Eclipse IDE/JDT version that supports Java 24**, with the necessary Java tooling updates installed.
2. Open **Preferences → Java → Installed JREs** (on Windows/Linux usually under **Window → Preferences**), click **Add → Standard VM**, point to the **JDK 24 directory**, and select it for the project as needed. The "JRE" label in the UI can represent a full JDK.
3. Under **Project → Properties → Java Build Path → Libraries**, confirm **JRE System Library** references JDK 24. If appropriate, choose **Execution Environment: JavaSE-24** when provided by the IDE.
4. Open **Project → Properties → Java Compiler**, enable project-specific settings, and set **Compiler compliance level = 24**; preview features have a separate toggle.
5. Open **Run → Run Configurations → Java Application → JRE** to select **JDK 24** as the runtime JVM, then verify via the program's output.

For Maven/Gradle projects imported into Eclipse, changes in the build file can be synchronized back into the IDE. Do not rely on local compiler settings when the project's build configuration specifies another version.

### 3.3. Visual Studio Code (Extension Pack for Java)

1. Install **Extension Pack for Java** and keep the Java extensions on versions that support JDK 24.
2. Open **Command Palette → Java: Configure Java Runtime** to view detected JDKs and configure the project runtime.
3. When you need to specify a local JDK explicitly, configure `settings.json` (Linux example; on Windows use properly escaped `\\` paths in JSON):

```json
{
  "java.configuration.runtimes": [
    {
      "name": "JavaSE-24",
      "path": "/opt/jdk-24",
      "default": true
    }
  ]
}
```

`default: true` matters primarily for projects **not managed by a build tool**; with Maven/Gradle, the project runtime and compile target follow the build configuration. Launch via **Run/Debug** and verify `java.version` and `java.home`, because the JDK running the Java Language Server, the integrated terminal, and your application can all be different installations.

## 4. Locking Compilation Settings at the Project Level

### Maven: Use `--release` Instead of `source/target`

In `pom.xml` for a Java 24 test project:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
        </plugin>
    </plugins>
</build>
```

Maven Compiler Plugin maps `release=24` to the corresponding `javac` option. `--release` also checks **standard APIs present in Java 24**; setting only `-source 24 -target 24` on a newer JDK could accidentally allow APIs introduced later. To compile for Java 24, the compiler must support that release target (e.g., JDK 24 or a newer JDK that still supports target 24).

```bash
./mvnw -version
./mvnw clean test
```

On Windows run `.\mvnw.cmd`; if the repo has no Maven Wrapper, use `mvn`. `mvn -version` shows the JDK **launching Maven**. If Maven needs to run on one JDK while compilation/tests use a separate JDK 24, configure **Maven Toolchains**; when toolchains are active, `mvn -version` alone does not confirm which JDK the compiler used.

### Gradle: Use Java Toolchains and `options.release`

In `build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(24)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24)
}
```

The toolchain selects the right JDK for supported Java tasks; `options.release` sets the target API/bytecode level for compilation. **Gradle 8.14 and later** officially support Java 24 for *toolchains* and running Gradle (per the [compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html)); check the project's **Gradle Wrapper** version, since the IDE may use a wrapper different from a globally installed Gradle.

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew test
```

On Windows use `.\gradlew.bat`. If JDK 24 is not installed locally and no toolchain download repository is configured, Gradle may report it cannot find a matching toolchain. Install JDK 24 so Gradle can detect it, or configure whichever JDK provisioning mechanism the project uses. The JVM running the **Gradle Daemon** does not have to match the JDK toolchain used for compilation.

## 5. End-to-End Verification from IDE to Runtime

Create `Java24Check.java` under your Java application's source root (or in an empty directory to run from the terminal):

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class Java24Check {
    public static void main(String[] args) {
        System.out.println("java.version = " + System.getProperty("java.version"));
        System.out.println("java.home = " + System.getProperty("java.home"));
        System.out.println("runtime.feature = " + Runtime.version().feature());

        var windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println("windows = " + windows);
    }
}
```

**Why use this example?** `Stream.gather(...)` and `Gatherers.windowFixed(...)` became **standard APIs in Java 24** (JEP 485). This is a practical test to catch cases where the compiler or standard library inadvertently points to Java 23 or older; `--enable-preview` is not needed.

If running directly with JDK 24 in a terminal:

```bash
javac --release 24 Java24Check.java
java Java24Check
javap -verbose Java24Check
```

When running via Run/Debug in the IDE, the key output to verify is:

```text
java.version = 24...
java.home = .../jdk-24...
runtime.feature = 24
windows = [[1, 2], [3, 4], [5]]
```

In `javap -verbose` output, a class file compiled with `--release 24` shows `major version: 68`. The `java.home` path and `runtime.feature` value confirm the **running JVM**; the major version confirms the **target bytecode format**, not that the program is necessarily executing on JDK 24.

### When a Lesson Intentionally Uses a Java 24 Preview Feature

Some features in **JDK 24** remained in preview, whereas Stream Gatherers and the Class-File API became final. For code using a **JDK 24 preview feature**, select the preview-enabled language level in the IDE and pass the flags to both compiler and runtime:

```bash
javac --enable-preview --release 24 PreviewExample.java
java --enable-preview PreviewExample
```

In Maven/Gradle projects, add the corresponding arguments to **both the compiler and run/test tasks** in the build file; adding a VM option only to a Run Configuration will not make the compiler accept preview syntax. Preview features can change API or semantics between JDK releases; do not apply syntax or flags from guides written specifically for JDK 25/26/27 to code compiled with JDK 24.

## 6. Diagnosing Common Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `error: release version 24 not supported` | `javac` used by the build is too old, or the IDE/build tool chose the wrong compiler | Check `javac -version`, Maven/Gradle toolchain, and the compiler JDK invoked by the IDE; choose a JDK supporting `--release 24`. |
| `UnsupportedClassVersionError` with **class file version 68.0** | The JVM running the app is older than Java 24 | Check **Run Configuration → JRE**, test task JVM, or container runtime; switch to an appropriate runtime. |
| `cannot find symbol` on `Gatherers` or `Stream.gather` | Classpath/JDK API is Java 23 or lower, or compile release is below 24 | Verify Project/Module SDK, toolchain, and `--release 24`, then re-sync the project. |
| Terminal shows Java 24, but Run in IDE still uses another Java | Terminal `PATH`/`JAVA_HOME` is independent of the Run Configuration | Print `java.version` and `java.home` in the program, and update the JRE on that specific Run Configuration. |
| Gradle reports Java 24 toolchain not found | JDK 24 not installed, not discovered by Gradle, or provisioning not configured | Run `./gradlew -q javaToolchains`, check JDK path and toolchain settings, then re-sync. |
| Gradle does not work with Java 24 | Gradle Wrapper is too old or the JVM running Gradle is incompatible with the wrapper version | Check `./gradlew --version` and the official compatibility matrix; update the wrapper per project policy. |
| Preview code reports preview disabled / fails to run | Missing `--enable-preview` on the compiler or JVM | Add the flag to both compile and run/test tasks, and align the preview language level. |
| IDE shows Java 24, but CI produces a different result | Build file or CI does not lock toolchain or release | Declare settings in `pom.xml`/`build.gradle(.kts)` and configure the matching JDK in the CI environment. |

## 7. Completion Checklist

- [ ] **JDK 24** (`java` and `javac`) is installed and verified; non-LTS security support limits are understood.
- [ ] **Project SDK / Module SDK** selects the right JDK for the lesson.
- [ ] **Language level** matches Java 24; preview is enabled only when actually needed.
- [ ] Maven/Gradle declares **release/toolchain** in the project configuration; IDE has been re-synced.
- [ ] **Run/Debug JRE** points to the right runtime, verified via `java.version` and `java.home`.
- [ ] `Java24Check` prints `runtime.feature = 24` and the Stream Gatherers windows; target bytecode has major version **68**.
- [ ] When moving to a long-term supported JDK, re-evaluate features according to the **target version's standardization status** and re-run builds/tests.

## References

- [Oracle — Java SE 24 Archive Downloads](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html) and [Java SE Support Roadmap](https://www.oracle.com/technetwork/java/javase/documentation/eol-135779.html): support timelines and downloading archived Java 24 builds.
- [JetBrains — Which JDK is IntelliJ IDEA using for your project?](https://support.jetbrains.com/hc/en-us/articles/40252201177618-Which-JDK-is-IntelliJ-IDEA-using-for-your-project): project/module SDK, language level, compiler, and Run/Debug JRE (updated October 2026).
- [Microsoft — Managing Java Projects in VS Code](https://code.visualstudio.com/docs/java/java-project): `Java: Configure Java Runtime` and `java.configuration.runtimes`.
- [Apache Maven — Setting the `--release` of the Java Compiler](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html) and [Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains).
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) and [Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html).
- [Oracle — Stream Gatherers (Java 24)](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html), [`javac` command (Java 24)](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html), and [ClassFile API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): standard APIs, compiler options, and class-file version.
