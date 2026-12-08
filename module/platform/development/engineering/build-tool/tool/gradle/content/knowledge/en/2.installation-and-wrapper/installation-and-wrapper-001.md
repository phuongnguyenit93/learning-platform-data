# Prerequisites for Running Gradle and Distinguishing the Build Runtime JDK from the Compilation JDK

A Java project can **run Gradle on JDK 17**, **compile with JDK 21**, and **produce an application that runs on Java 17**. These three numbers do not conflict: they belong to three different layers. Understanding these layers helps you configure local machines, IDEs, and CI consistently while avoiding Java version errors.

## 1. Three Roles to Distinguish

| Role | What is it used for? | How is it determined? |
| --- | --- | --- |
| **JVM/JDK running Gradle** (*Gradle runtime/Daemon JVM*) | Runs the Gradle engine, evaluates `build.gradle`/`build.gradle.kts` scripts, runs plugins, and orchestrates tasks | Whether the Gradle version supports that JVM; launcher/Daemon/IDE configuration |
| **Compilation JDK** (*compiler toolchain*) | Provides `javac` to compile Java source code into `.class` files | `java.toolchain` or per-task compiler configuration |
| **Java running the product or tests** (*execution runtime*) | Runs `main()`, JUnit, or the built application; reads bytecode and APIs used by the application | The actual JVM used to run the program, `Test`/`JavaExec` launcher, deployment environment |

A Gradle process must have a JVM to start, but `JavaCompile` can use a compiler from a **different JDK**. The target Java version of the product can also differ from the compiler version, via `--release`.

For example: Gradle runs on JDK 17; Gradle Toolchains selects JDK 21 for compilation; `options.release = 17` produces Java 17 bytecode and restricts APIs to Java 17; the program runs on Java 17 or higher, provided that dependent libraries and runtime configuration are also compatible.

## 2. Prerequisites for Running a Gradle Build

1. **Use the project's exact Gradle version.** Prefer the **Gradle Wrapper**, consisting of `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.properties`, and `gradle-wrapper.jar`. From the project root directory, run `./gradlew ...` (Linux/macOS) or `.\gradlew.bat ...` (PowerShell). The Wrapper uses the Gradle distribution declared for the project, so a system-wide Gradle installation is usually unnecessary.
2. **Have a JVM compatible with that Gradle version.** Minimum requirements change across Gradle releases; do not assume that "installing the latest JDK will always run old Gradle". For example, Gradle **8.4** added support for **Java 21 as a toolchain** but **did not yet support running Gradle on Java 21**; running on Java 21 became supported starting with **Gradle 8.5**. Starting from **Gradle 9.0**, the Gradle Daemon requires **JVM 17 or higher**. Upper bounds and support for each Java version must be checked in the **Compatibility Matrix** for the Gradle version.
3. **Have the tools required by the tasks.** For a Java project using `JavaCompile`, a JDK containing the `javac` compiler must be present and either discovered by Gradle or provisioned via a toolchain. Having only a JRE may suffice for some execution tasks, but it is not enough to compile Java itself.
4. **Meet plugin/build logic requirements.** Plugins or Android/Kotlin/Spring plugins may require a newer Gradle or JVM version than Gradle's own minimum. Check plugins as well, not just Gradle's Java compatibility matrix.
5. **Have network/resources available when needed.** On first run, the Wrapper may download the Gradle distribution; the build may need to download dependencies, plugins, or toolchains from repositories. Network/offline caches, directory permissions, and repository configuration therefore affect whether a build can complete, even if Java is configured correctly.

**Note on Gradle 9:** The Wrapper/launcher script may launch from JVM 8 in some configurations, but the JVM used to execute the Gradle Daemon must still be 17 or higher. When referring to "the JDK running the build", identify the **Daemon JVM executing the build**, not only the JVM that initially launches the script.

### Representative Scenarios

| Configuration | Conclusion |
| --- | --- |
| Gradle 8.4 running on JDK 21 | **Not supported** for running the Gradle engine; use a compatible JVM or upgrade the Wrapper |
| Gradle 8.4 running on JDK 17, toolchain JDK 21 | **Supported** for compiling/testing Java 21 via toolchain |
| Gradle 8.5 running on JDK 21 | **Supported** with Java 21 |
| Gradle 9.x running Daemon on JDK 11 | **Not supported**; requires JVM 17+ and still check the upper bound of the specific 9.x version |
| Gradle running on JDK 17, compiling with JDK 21, `--release 17` | **Valid** if the Gradle version supports a JDK 21 toolchain; output targets Java 17 |

These examples reflect **Gradle/JDK compatibility** and do not guarantee that every plugin in the project supports those versions.

## 3. Which JDK Actually Runs Gradle?

There are multiple configuration sources, depending on how Gradle is launched:

- **Terminal:** The Wrapper script typically locates Java via `JAVA_HOME` (if set) or `java` on `PATH`. `JAVA_HOME` must point to the **JDK root directory**, not `bin/java`.
- **Gradle Daemon:** Can use a JVM selected separately via `org.gradle.java.home` or **Daemon JVM criteria** configuration; therefore, the Daemon JVM may differ from the launcher JVM.
- **IDE (e.g., IntelliJ IDEA):** The IDE's **Gradle JVM** setting may select a different JDK than the terminal. As a result, running a build from the IDE and from the terminal may yield different outcomes.
- **CI:** Images, environment variables, and Java setup configuration can determine the JVM running Gradle; declare this explicitly in the pipeline.

Verification commands (Linux/macOS):

```bash
java -version
javac -version
echo "$JAVA_HOME"
./gradlew --version
./gradlew -q javaToolchains
```

Corresponding commands in PowerShell:

```powershell
java -version
javac -version
$env:JAVA_HOME
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
```

How to interpret:

- `java -version`: The Java found from the **terminal**. Not sufficient to conclude which JDK the Daemon or compiler uses.
- `javac -version`: The compiler on `PATH`, not necessarily the compiler selected by Gradle Toolchains.
- `gradlew --version`: Checks the Gradle distribution and JVM info; newer Gradle versions may display **Launcher JVM** and **Daemon JVM** separately.
- `gradlew -q javaToolchains`: Lists Java installations detected by Gradle, used to check whether required JDKs are present. This command does not mean every toolchain has been selected for tasks.

To see details of JVM and compiler selection during a build, run `./gradlew compileJava --info` (or `.\gradlew.bat compileJava --info`). Logs may vary depending on the Gradle version and build.

You can choose the JDK running the Daemon via a Gradle property, for example in **local configuration**:

```properties
org.gradle.java.home=/opt/jdks/jdk-17
```

The path here is only an **example** and must be replaced with an actual JDK path. Avoid committing machine-specific absolute paths into a shared `gradle.properties`; consider environment variables, CI setup, or Daemon JVM criteria for standardized environments. This property selects the JVM to run Gradle and **does not replace** the project's Java toolchain declaration.

## 4. Compilation JDK: Using Java Toolchains

If a project does not declare a separate toolchain/compiler, Gradle usually uses the JDK running Gradle to process Java. In that case, changing `JAVA_HOME` or the **Gradle JVM** in the IDE can accidentally change the compiler version and output.

A more reliable way to control this is to declare Java Toolchains directly in the build. Groovy DSL example in `build.gradle`:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

With the Java plugin, Gradle will locate a matching JDK 21 and use it for toolchain-aware tasks such as `JavaCompile`, `Test`, and `Javadoc`. **This does not require the Gradle engine to run on JDK 21**; Gradle can still run on JDK 17 if the Gradle version supports a Java 21 toolchain.

If the machine does not yet have JDK 21, you can point Gradle to JDKs in custom locations (e.g., `org.gradle.java.installations.paths`) or configure automatic toolchain provisioning via a **toolchain download repository/resolver**. **Do not assume by default that Gradle can automatically download any JDK**: when no repository/resolver is configured, tasks may report that no matching toolchain was found.

When a project needs multiple Java versions, you can configure a separate launcher/compiler per task. The following example is **only an addition** to a build that already applies the Java plugin to require tests to run on JDK 17:

```groovy
tasks.named('test', Test) {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This is useful when you want to verify that the application actually runs on Java 17, rather than just compiling to Java 17 bytecode and running tests with JDK 21. JDK 17 must also be available for Gradle to detect.

## 5. Compiler Version, Bytecode, and API Are Not the Same Thing

Three commonly confused options:

| Configuration | Primary effect | What it does **not** guarantee |
| --- | --- | --- |
| `java.toolchain.languageVersion = 21` | Selects **JDK 21 / javac 21** for supported tasks | Does not automatically guarantee the artifact runs on Java 17 |
| `sourceCompatibility = 17`, `targetCompatibility = 17` | Constrains source syntax and bytecode version | Does not strictly prevent calling APIs that only exist in newer JDKs |
| `options.release = 17` | Instructs `javac` to compile against **Java 17** syntax, bytecode, and **APIs** | Does not select which compiler JDK is used; does not guarantee third-party libraries are Java 17 compatible |

With a sufficiently new compiler, combine **toolchain** to select the right JDK with **`--release`** to control the Java level the product supports. For example, JDK 21 compiler + `--release 17` produces `.class` files with **major version 61** (Java 17), instead of major version 65 (Java 21).

`--release` checks the target JDK's Java APIs at compile time, but it does not turn third-party dependencies into compatible dependencies and does not verify all deployment conditions. You should run tests on the target Java runtime, especially when packaging an application with external libraries.

## 6. Complete Example: Gradle Runs on JDK 17, Compiles with JDK 21, App Runs on Java 17

**Assumptions:** using a Gradle version compatible with JDK 17 at runtime and JDK 21 as a toolchain (e.g., Gradle 8.5), the machine has JDK 17 and JDK 21 installed, and the Wrapper is present in the project. Using Groovy DSL in `build.gradle`:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

Create `src/main/java/demo/Hello.java`:

```java
package demo;

public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from Java 17 bytecode");
    }
}
```

Run on Linux/macOS with **Gradle runtime JDK 17** already configured:

```bash
./gradlew clean classes
java -cp build/classes/java/main demo.Hello
```

On PowerShell:

```powershell
.\gradlew.bat clean classes
java -cp build/classes/java/main demo.Hello
```

Output **of the `java ... demo.Hello` command**, when successful:

```text
Hello from Java 17 bytecode
```

The printed output of `gradlew clean classes` varies by Gradle version, cache, and environment, so there is no fixed stdout. The example uses JDK 21 to **compile** while restricting the artifact to **Java 17**; to prove actual compatibility, the `java` command above must point to Java 17 (check with `java -version`). Do not use Java 21 syntax or APIs in source code when `--release 17` is set.

Reading the configuration layer by layer:

```text
Wrapper Gradle 8.5
  └── Gradle Daemon: JDK 17            (runs build scripts, plugins)
       └── JavaCompile: javac JDK 21   (selected via toolchain)
            └── --release 17           (target bytecode + Java APIs)
                 └── Hello.class       (runs on Java 17)
```

If there is a `test` task and you want to test on JDK 17, apply the `javaLauncher` configuration from section 4. Otherwise, tests may use JDK 21 from the project toolchain, even though `--release` is 17.

## 7. Diagnosing Common Errors

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `JAVA_HOME is set to an invalid directory` | `JAVA_HOME` points to the wrong path or to `bin` instead of the JDK directory | Check and reset to the JDK root directory |
| Gradle reports current JVM is too old/unsupported | The JDK **running Gradle** is incompatible with Gradle/Plugins | Check the compatibility matrix; adjust the Gradle JVM or upgrade the Wrapper |
| Old Gradle fails when run on a JDK that is too new | That Gradle version does not yet support running its engine on that JVM | Use a supported runtime JDK or upgrade Gradle after checking plugins |
| `No matching toolchains found` or Java installation not found | Missing declared toolchain JDK or Gradle has not detected it | Install the required JDK version, declare paths, or configure a resolver |
| `invalid source release: 21` | Task is using an older compiler (e.g., `javac` 17) while requesting source 21 | Check the actual compiler and toolchain 21; only change source level if appropriate |
| `UnsupportedClassVersionError` | The JVM running the program/plugin cannot read bytecode compiled by a newer Java | Identify which class failed; upgrade the JVM running it or rebuild with an appropriate release |
| Behavior differs between IDE and terminal | IDE uses a different Gradle JVM/toolchain or is still using an old Daemon | Compare Gradle JVM, `JAVA_HOME`, `javaToolchains`, and logs; restart Daemon only when actually needed |
| Build succeeds but throws `NoSuchMethodError` on older Java | Possibly using an API/library incompatible with the target runtime | Combine `--release`, check dependencies, and test on the exact target Java |

An effective diagnostic workflow:

1. Identify the **Wrapper's Gradle version** and the JDK actually used by the Gradle Daemon.
2. Check **Gradle ↔ build runtime JVM** against the compatibility matrix and plugin requirements.
3. Inspect the **compilation JDK** via toolchain/task logs rather than inferring from the terminal's `javac -version`.
4. Verify `options.release` or target level, then run/test the artifact on the **target runtime**.
5. If you changed JVMs or fixed paths and the build still uses an old Daemon, you can run `./gradlew --stop` and rebuild; do this only when necessary.

## 8. Self-Check

- **Q:** Is it mandatory to use the same JDK to run Gradle and to compile code? **A:** No. Java Toolchains allows the compiler to differ from the Gradle Daemon JVM.
- **Q:** Does compiling with JDK 21 guarantee the application runs on Java 17? **A:** No. You need `--release 17`, compatible dependencies, and verification on a Java 17 runtime.
- **Q:** Why can `java -version` be 17 while Gradle still compiles with 21? **A:** The toolchain selects `javac` 21 independently of the Java on `PATH`.
- **Q:** Does the Wrapper automatically ensure every toolchain JDK is downloaded? **A:** No. The Wrapper primarily pins/provisions the **Gradle distribution**; toolchain JDKs must be pre-installed or provisioned by a configured resolver.

## Official Sources and Further Reading

- [Gradle: Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — verify which Gradle runs on which JVM and which Java versions are supported via toolchains.
- [Gradle: Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html) — configure compilers, launchers, and JDK detection/provisioning.
- [Gradle: Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html) — `org.gradle.java.home`, Java installations, and environment configuration.
- [Gradle: Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) — how to run the right Gradle distribution per project.
- [Gradle 8.5 Release Notes](https://docs.gradle.org/8.5/release-notes.html) — milestone adding support for running Gradle on Java 21.
