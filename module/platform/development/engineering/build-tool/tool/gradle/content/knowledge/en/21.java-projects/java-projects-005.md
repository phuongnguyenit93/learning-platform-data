# Configuring compiler args, encoding, and compiler parameters in Gradle

## 1. Overview and learning objectives

In a Java project, using the same source code does not guarantee every machine generates identical bytecode: developers may use a different JDK than CI; `.java` files containing Vietnamese characters may be decoded with the wrong charset; Java reflection may see only synthetic parameter names like `arg0` instead of original names; and `javac` may print warnings in one environment but not another.

Gradle addresses these via the **`JavaCompile`** task and **`CompileOptions`** configuration. When applying `java`, `java-library`, or `application`, Gradle creates tasks such as `compileJava` and `compileTestJava`. They manage source files, compile classpaths, output directories, the Java compiler/toolchain, encoding, target release, and extra flags passed to `javac`.

After this lesson, you will be able to:

1. Distinguish `JavaCompile`, `compileJava`, `compileTestJava`, compiler toolchain, and the `javac` command line.
2. Declare `options.encoding = "UTF-8"` and understand its boundary relative to console encoding, resource filtering, and JVM charset.
3. Use `options.compilerArgs` with `-parameters`, `-Xlint`, `-Werror`, and other useful flags.
4. Use `options.release.set(17)` and Java toolchains to control language features, JDK APIs, and class-file version.
5. Compile and run a Java 17 example with Vietnamese text and reflection, producing verifiable stdout.
6. Choose the right configuration scope: all `JavaCompile` tasks vs. only main/test source sets.
7. Distinguish compiler flags from `org.gradle.jvmargs`, `Test.jvmArgs`, and `JavaExec.jvmArgs`.
8. Know when to use `options.compilerArgumentProviders` for dynamic arguments with declared task inputs.
9. Configure annotation processor paths, generated sources, and understand `-A`, `-processor`, and `-proc:none`.
10. Handle warnings-as-errors, preview language features, fork options, incremental compilation, build cache, and common errors.

This lesson belongs to **Java Projects** of **Gradle Build Tool**, focusing on Kotlin DSL (`build.gradle.kts`) with equivalent Groovy DSL (`build.gradle`) examples. Content prioritizes Java 17; options that differ across JDK/Gradle versions should be verified against the project's Gradle Wrapper.

## 2. What does Gradle `JavaCompile` do?

When using a Java plugin, Gradle models source sets as follows:

~~~text
src/main/java/               Production code
       |
       v
:compileJava                 JavaCompile task
       |
       +-- source            .java files
       +-- classpath         Dependencies for compilation
       +-- javaCompiler      Selected JDK compiler
       +-- options.encoding  Charset for reading source code
       +-- options.release   Java API/language/bytecode target
       +-- options.compilerArgs  Additional javac arguments
       |
       v
build/classes/java/main/     .class files

src/test/java/               Test code
       |
       v
:compileTestJava             JavaCompile task
       |
       v
build/classes/java/test/     Test classes
~~~

`compileJava` and `compileTestJava` are tasks **of the same `JavaCompile` type**, using different source directories and classpaths. If a custom `integrationTest` source set exists, Gradle creates another `JavaCompile` task. Thus, configuring by **task type** is often better than configuring only a single **task name**.

Most of the work of invoking `javac` is handled by Gradle via the Java Compiler API or a compiler process according to configuration. Build script authors rarely construct shell commands like `javac -cp ... -d ...` because Gradle already manages sources, classpaths, task inputs, and outputs.

### 2.1. Gradle ↔ javac mapping table

| Need | Gradle | Equivalent javac |
| --- | --- | --- |
| Source files | Source set / `JavaCompile.source` | List of `.java` files |
| Compile classpath | Dependencies, `JavaCompile.classpath` | `-classpath <paths>` |
| Where `.class` is written | Task output directory | `-d <directory>` |
| Source charset | `options.encoding = "UTF-8"` | `-encoding UTF-8` |
| Java release | `options.release.set(17)` | `--release 17` |
| Java compiler version | `java.toolchain` / `javaCompiler` | Selects JDK `javac` |
| Method parameter names | `options.compilerArgs.add("-parameters")` | `-parameters` |
| Deprecation warning | `options.compilerArgs.add("-Xlint:deprecation")` | `-Xlint:deprecation` |
| Warnings as errors | `options.compilerArgs.add("-Werror")` | `-Werror` |
| Annotation processors | `annotationProcessor` configuration | Processor path and discovery |

**Prefer dedicated typed APIs for encoding, release, classpath, and output.** `compilerArgs` is where you put flags not directly exposed by the Gradle DSL. Do not duplicate `-encoding`, `-d`, `-source`, `-target`, `--release`, or `-classpath` in `compilerArgs` when already configured via typed properties.

### 2.2. `JavaCompile` does not control Kotlin/Groovy/Scala

`tasks.withType<JavaCompile>()` applies strictly to **Java compilation tasks**. If a project uses the Kotlin plugin, `.kt` files are handled by Kotlin compiler tasks with their own settings. Likewise, do not assume `JavaCompile` options automatically change encoding for `ProcessResources`, `Javadoc`, `JavaExec`, unit test runtimes, or console output.

## 3. Important `CompileOptions` properties

In Gradle Kotlin DSL, core properties can be configured like this:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    java
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
    options.compilerArgs.addAll(
        listOf("-parameters", "-Xlint:deprecation")
    )
}
~~~

This snippet is a simple `build.gradle.kts` template applying to both main and test `JavaCompile` tasks.

| Option | Effect | Note |
| --- | --- | --- |
| `encoding` | Charset for reading `.java` sources | Set `"UTF-8"` explicitly |
| `compilerArgs` | List of `javac` flags | One argument per list element |
| `compilerArgumentProviders` | Generates flags from declared inputs | Good for custom plugins/dynamic flags |
| `release` | Java language/API/class-file target | Usually preferred over source/target |
| `annotationProcessorPath` | Location to load annotation processors | Populated by `annotationProcessor` config |
| `generatedSourceOutputDirectory` | Output dir for processor-generated sources | Must not overlap another task's output |
| `fork` / `forkOptions` | Configures compiler process and memory | Not application runtime |
| `debug` / `debugOptions` | Debug metadata inside `.class` | Different from `-parameters` |
| `warnings` / `deprecation` | Controls warning reporting | Does not replace full `-Xlint` |
| `incremental` | Incremental Java compilation | Usually enabled by default in modern Gradle |
| `failOnError` | Fails task on compiler errors | Defaults to `true` |

When modifying flags cleanly, `options.compilerArgs.add(...)`/`addAll(...)` is safer than accidentally overwriting a list configured by another plugin.

## 4. Complete Java 17 example: UTF-8 encoding and `-parameters`

This lab has no dependencies outside the JDK; it verifies **Vietnamese string literals** and **method parameter names** preserved in bytecode.

### 4.1. Project structure

~~~text
compiler-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/
│   └── main/
│       └── java/
│           └── demo/
│               ├── Greeter.java
│               └── Main.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

The `.java` source files must **actually be saved as UTF-8**, not merely displayed as UTF-8 in the IDE. If a Gradle Wrapper is not present yet, initialize it per project procedure before running `./gradlew`.

**settings.gradle.kts**

~~~kotlin
rootProject.name = "compiler-demo"
~~~

### 4.2. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

tasks.withType<JavaCompile>().configureEach {
    // Charset for reading .java sources.
    options.encoding = "UTF-8"

    // Restrict language, API, and bytecode to Java 17.
    options.release.set(17)

    // Additional javac flags.
    options.compilerArgs.addAll(
        listOf(
            "-parameters",
            "-Xlint:deprecation",
            "-Xlint:unchecked"
        )
    )
}
~~~

Explanation:

- `application` sets up the workflow to run a Java app and applies the Java plugin.
- The toolchain selects a JDK 17 compiler for toolchain-aware Java tasks. The environment must have JDK 17 installed or toolchain provisioning configured.
- `options.release.set(17)` constrains Java language level, JDK APIs, and target bytecode, corresponding to `javac --release 17`.
- `options.encoding` declares the `.java` charset explicitly instead of relying on locale/JDK defaults.
- `-parameters` stores formal parameter names in bytecode, accessible via Java reflection.
- `-Xlint:deprecation` and `-Xlint:unchecked` make `javac` print details when code triggers those warnings.
- No `repositories` or external dependencies are needed since the code uses only the Java Standard Library.

### 4.3. `src/main/java/demo/Greeter.java`

~~~java
package demo;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

### 4.4. `src/main/java/demo/Main.java`

~~~java
package demo;

import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args)
            throws NoSuchMethodException {
        System.out.println(Greeter.greet("Lan"));

        Method method = Greeter.class.getDeclaredMethod(
            "greet", String.class
        );
        Parameter parameter = method.getParameters()[0];

        System.out.println(
            "parameterName=" + parameter.getName()
        );
        System.out.println(
            "namePresent=" + parameter.isNamePresent()
        );
    }
}
~~~

`Method.getParameters()` returns the method's parameters. When `javac` compiles with `-parameters`, the original name `name` is recorded in the `MethodParameters` attribute, and `isNamePresent()` reports whether reflection sees the real name.

### 4.5. Running the program

macOS/Linux:

~~~bash
./gradlew --quiet clean run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --quiet clean run
~~~

**Three lines of application stdout**:

~~~text
Xin chào, Lan!
parameterName=name
namePresent=true
~~~

`--quiet` suppresses Gradle logs, though JVM/toolchain messages may still appear outside program stdout. A terminal lacking Unicode support may **display** Vietnamese characters improperly; that is separate from compiling the Java file with the wrong encoding.

After running, Gradle produces representative files:

~~~text
build/classes/java/main/demo/Greeter.class
build/classes/java/main/demo/Main.class
~~~

### 4.6. Inspecting bytecode

With the JDK tool:

~~~bash
javap -v build/classes/java/main/demo/Greeter.class
~~~

Look for `MethodParameters` and the name `name` in the output rather than matching the entire constant-pool dump. When `--release 17` is in effect, the Java class-file **major version is 61**.

### 4.7. Removing `-parameters` and comparing

Temporarily remove `"-parameters"` from the list and rebuild cleanly:

~~~bash
./gradlew --quiet clean run
~~~

With standard `javac`, the result reflects the missing parameter-name metadata:

~~~text
Xin chào, Lan!
parameterName=arg0
namePresent=false
~~~

`arg0` is a synthetic name synthesized by Java reflection when bytecode lacks original names; it does not mean the source code changed `name` to `arg0`. After the experiment, restore the flag and run `clean` to return the project to its original configuration.

## 5. The same example with raw `javac`

To see what Gradle actually passes to the compiler, we can compile the two Java files directly with JDK 17.

### 5.1. Linux/macOS

~~~bash
mkdir -p out

javac \
  -encoding UTF-8 \
  --release 17 \
  -parameters \
  -Xlint:deprecation \
  -Xlint:unchecked \
  -d out \
  src/main/java/demo/Greeter.java \
  src/main/java/demo/Main.java

java -cp out demo.Main
~~~

### 5.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac -encoding UTF-8 --release 17 -parameters `
  -Xlint:deprecation -Xlint:unchecked -d out `
  .\src\main\java\demo\Greeter.java `
  .\src\main\java\demo\Main.java

java -cp out demo.Main
~~~

Java output:

~~~text
Xin chào, Lan!
parameterName=name
namePresent=true
~~~

Condition: `javac` on `PATH` must actually be JDK 17 or a newer JDK supporting `--release 17`. Check `javac -version` if needed. **The terminal's `javac` may differ from the compiler Gradle selects via toolchain**.

Direct mapping:

~~~text
Gradle: options.encoding = "UTF-8"
Javac:  -encoding UTF-8

Gradle: options.release.set(17)
Javac:  --release 17

Gradle: options.compilerArgs.add("-parameters")
Javac:  -parameters

Gradle: options.compilerArgs.add("-Xlint:deprecation")
Javac:  -Xlint:deprecation

Gradle: JavaCompile task output directory
Javac:  -d out
~~~

Gradle adds task graphs, input/output tracking, compile classpath resolution, build caching, and incremental compilation rather than being merely a shell wrapper around `javac`.

## 6. What is encoding and why set UTF-8?

A source file on disk is just bytes. When opening a `.java` file, the IDE decodes bytes into characters; when the compiler runs, `javac` likewise decodes bytes using a charset.

If a file contains UTF-8 bytes while the compiler reads it with another charset, it can:

- Fail with `unmappable character for encoding ...`.
- Produce corrupted String literals if bytes happen to form valid characters in that other charset.
- Compile successfully yet print garbled Vietnamese at runtime.
- Fail only on machines with a different OS, locale, or JDK.

In Gradle:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

This works properly provided the source files **were actually saved as UTF-8**.

### 6.1. Distinguishing multiple encoding layers

| Data layer | Controlled by | Meaning |
| --- | --- | --- |
| `.java` source | `JavaCompile.options.encoding` | Compiler decoding source bytes |
| Resources `.txt`, `.properties`, JSON | Resource filtering/Java file-reading APIs | Does not automatically inherit source encoding |
| Console stdout | Terminal/code page, JVM output stream | Rendering characters when running |
| Gradle Daemon | JVM settings and locale | Does not replace `javac` options |
| Javadoc | Javadoc task options | Documentation has its own pipeline |
| Editor/VCS | UTF-8 save settings, EditorConfig | How sources are written to disk |

Starting with Java 18+, JEP 400 makes UTF-8 the default charset across many standard APIs. However, since projects may use JDK 17 or special environments, setting encoding explicitly on `JavaCompile` remains useful and clear.

### 6.2. EditorConfig helps unify file bytes

`.editorconfig` file:

~~~ini
root = true

[*.java]
charset = utf-8
end_of_line = lf
insert_final_newline = true
~~~

This is an **editor** configuration file, not a required Gradle plugin. Supporting editors save `.java` files in UTF-8 with consistent line endings.

If an existing file uses a legacy charset, convert its **actual bytes** using an appropriate tool and review the diff; changing `options.encoding` alone does not re-encode existing files.

### 6.3. Do not confuse `-Dfile.encoding`

Setting in `gradle.properties`:

~~~properties
org.gradle.jvmargs=-Dfile.encoding=UTF-8
~~~

can affect the Java process running Gradle, yet **is not a semantically equivalent replacement for `options.encoding`**. If your goal is controlling how `javac` reads `.java` files, set `options.encoding` explicitly.

Similarly, `Test.jvmArgs("-Dfile.encoding=UTF-8")` (where valid/applicable) targets only the test JVM and does not make the compiler decode Java sources properly. Configuring the JVM default charset also depends on JDK version and environment.

## 7. Toolchain, release, and source/target compatibility

These three concepts are easily confused.

### 7.1. Java toolchain selects the JDK compiler

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

This lets Gradle choose JDK 17 for Java plugin-integrated tasks. Having the Gradle Daemon run on a different JDK **does not necessarily** change the compiler once a toolchain is defined.

However, the machine/CI must still have the toolchain available or a properly configured resolver/provisioning setup. Do not assume Gradle will automatically download the right JDK in every environment.

### 7.2. `--release` sets API, language, and bytecode level

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

Equivalent to `javac --release 17`. It prevents sources from using syntax or JDK APIs unavailable in Java 17, while emitting the matching target classfile version.

For instance, if the actual compiler is JDK 21 while `release=17`, code calling a JDK API introduced in 21 is rejected at compile time, even though JDK 21 is running compilation.

### 7.3. `sourceCompatibility` / `targetCompatibility` are older mechanisms

~~~kotlin
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
~~~

These two properties correspond closely to `-source` and `-target`. They **do not guarantee** code avoids referencing JDK APIs added after the target version. When runtime compatibility with a specific Java release is the goal, prefer `options.release`.

### 7.4. Newer toolchain, older release

Example using JDK 21 compiler while producing Java 17 bytecode:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

This is an **optional pattern**, not replacing the JDK 17 toolchain in the main lab. The project must have/provision JDK 21. `--release` enforces the API/language target limits supported by the compiler; it does not change the compiler's own version.

### 7.5. Do not pass conflicting source/target flags in `compilerArgs`

The following configuration has conflicting intent:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.compilerArgs.addAll(
        listOf("-source", "11", "-target", "11")
    )
}
~~~

`--release` takes precedence over source/target compatibility in the Gradle DSL; adding manual `javac` flags can be rejected or make the effective target ambiguous. Pick **one single source of truth** for the target API/bytecode.

## 8. `compilerArgs`: commonly used flags

| Flag | Effect | When useful |
| --- | --- | --- |
| `-parameters` | Emits parameter names for reflection | Framework binding, DI, metadata |
| `-Xlint:deprecation` | Detailed warnings on deprecated API usage | Cleaning up old APIs |
| `-Xlint:unchecked` | Warnings on unchecked generic casts | Checking type safety |
| `-Xlint:rawtypes` | Warnings on raw generic types | Modernizing source code |
| `-Xlint:all` | Enables supported `javac` lint warnings | Auditing warnings |
| `-Werror` | Fails compilation if warnings occur | Strict CI gates |
| `-Xmaxerrs` + count | Limits number of displayed errors | Diagnosing compiles |
| `-Xmaxwarns` + count | Limits number of displayed warnings | Auditing warnings |
| `-Akey=value` | Configures annotation processor | Per processor documentation |
| `-proc:none` | Disables annotation processing | Only with a clear reason |
| `-processor` + class | Selects specific processor | Advanced processors |
| `--enable-preview` | Enables preview features of that JDK | Experimental code |

Lint categories can be specified in two ways:

~~~kotlin
options.compilerArgs.addAll(
    listOf("-Xlint:deprecation", "-Xlint:unchecked")
)
~~~

or:

~~~kotlin
options.compilerArgs.add("-Xlint:deprecation,unchecked")
~~~

For flags unsupported by the selected JDK toolchain, `javac` reports `invalid flag` or an equivalent error. Use `javac --help`, `javac -X`, and the documentation for your exact JDK to verify.

### 8.1. Each compiler argument is one list element

Correct:

~~~kotlin
options.compilerArgs.addAll(
    listOf("-parameters", "-Xlint:all")
)
~~~

Wrong idea:

~~~kotlin
// Combines two arguments into one String; javac may treat it as an unknown flag.
options.compilerArgs.add("-parameters -Xlint:all")
~~~

An option taking a separate value becomes **two tokens** when `javac` expects it that way:

~~~kotlin
options.compilerArgs.addAll(
    listOf("-Xmaxerrs", "200")
)
~~~

Whereas `-Akey=value` is **one token**, e.g., `-AcustomMode=strict`.

### 8.2. `-parameters` differs from debug metadata

`-parameters` records formal method/constructor parameter names so `java.lang.reflect.Parameter` can read them. Debug metadata (`-g` or `CompileOptions.debugOptions`) provides line numbers, source filename, and local variables for debugging.

Enabling debug info **does not substitute** for `-parameters` in reflection. Conversely, `-parameters` does not guarantee full local-variable debug symbols are emitted.

### 8.3. `-Werror` does not generate warnings itself

`-Werror` **promotes warnings that actually occur** into compilation failures. If sources produce zero warnings, `-Werror` produces no extra output. It is useful in CI once a team has a warning policy and has cleaned up existing warnings.

## 9. Configuring all tasks vs. a single task

### 9.1. Applying to all `JavaCompile` tasks

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
    options.compilerArgs.add("-parameters")
}
~~~

`configureEach` supports **configuration avoidance**. It applies to `compileJava`, `compileTestJava`, and any additional `JavaCompile` tasks registered in the same project.

### 9.2. Production compile only

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.add("-parameters")
}
~~~

Only `compileJava` receives the flag. Choose this when test compilation has a different policy.

### 9.3. Test compile only

~~~kotlin
tasks.named<JavaCompile>("compileTestJava") {
    options.compilerArgs.add("-Xlint:unchecked")
}
~~~

Does not affect compiler args of `compileJava`.

### 9.4. Watch out for custom source sets

If a plugin creates `compileIntegrationTestJava` or similar tasks, configuring only `compileJava` is not enough. You can use `withType<JavaCompile>().configureEach` for shared policy, then configure exceptions by task name where justified.

### 9.5. Do not mutate `compilerArgs` inside `doFirst`

Anti-pattern:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    doFirst {
        options.compilerArgs.add("-parameters")
    }
}
~~~

`doFirst` runs during the execution phase. Mutating compiler inputs right as the task executes conflicts with how Gradle snapshots inputs and manages the build cache. **Configure flags before execution phase**, or use `compilerArgumentProviders` for dynamic flags.

## 10. Separate experiment: warnings and `-Werror`

The main lab has no deprecated APIs or unchecked casts, so it may print no warnings even with `-Xlint` enabled. Let's add an intentional warning.

**src/main/java/demo/Legacy.java**

~~~java
package demo;

public final class Legacy {
    private Legacy() {
    }

    @Deprecated(since = "17")
    public static String oldMessage() {
        return "old";
    }
}
~~~

**src/main/java/demo/WarningDemo.java**

~~~java
package demo;

public final class WarningDemo {
    private WarningDemo() {
    }

    public static String sample() {
        return Legacy.oldMessage();
    }
}
~~~

`WarningDemo` calls a `@Deprecated` method. With `-Xlint:deprecation`, `javac` can report the call site of `Legacy.oldMessage()`.

Run:

~~~bash
./gradlew clean compileJava --console=plain
~~~

To demonstrate `-Werror`, temporarily add:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-Werror")
}
~~~

Then re-run:

~~~bash
./gradlew clean compileJava --console=plain
~~~

The compiler with a deprecation warning and `-Werror` terminates compilation with failure. **Diagnostic text, line numbers, and formatting depend on the JDK**, so there is no fixed cross-JDK stdout to copy verbatim.

After the experiment, remove `-Werror` and the two warning-triggering source files to return the initial demo project to a clean build.

### 10.1. Enabling warnings-as-errors only via a property

An optional addition to `build.gradle.kts`:

~~~kotlin
val strictWarnings = providers.gradleProperty("strictWarnings")
    .map { it.equals("true", ignoreCase = true) }
    .orElse(false)

tasks.withType<JavaCompile>().configureEach {
    if (strictWarnings.get()) {
        options.compilerArgs.add("-Werror")
    }
}
~~~

Run:

~~~bash
./gradlew -PstrictWarnings=true clean compileJava
~~~

`strictWarnings` is a **non-sensitive property** controlling build policy. Never pass passwords/tokens via `-P` on the command line. In larger organizations, a convention plugin can keep policies consistent across CI and local builds.

## 11. Compiler flags vs. JVM flags

A Gradle Java project involves at least three JVM contexts:

1. **Gradle Daemon JVM** running the build engine.
2. **Compiler JVM/JDK** providing `javac` (via Compiler API or forked process).
3. **Application/Test JVM** executing compiled code.

| What to configure | Right place |
| --- | --- |
| JDK running Gradle | Gradle daemon criteria / `JAVA_HOME` depending on setup |
| JDK compiler | Java toolchain / `JavaCompile.javaCompiler` |
| Source charset | `JavaCompile.options.encoding` |
| `javac` flags | `JavaCompile.options.compilerArgs` |
| Bytecode/API target | `JavaCompile.options.release` |
| Daemon RAM | `org.gradle.jvmargs` |
| Compiler fork RAM | `JavaCompile.options.forkOptions` |
| Test Java system properties | `Test.jvmArgs` |
| App run Java system properties | `JavaExec.jvmArgs` |

Example Gradle Daemon RAM in `gradle.properties`:

~~~properties
org.gradle.jvmargs=-Xmx2g
~~~

This is not a way to directly increase memory for a standalone compiler process or the running Java application.

### 11.1. Forking the compiler

In a project with `JavaCompile` tasks:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.isFork = true
    options.forkOptions.memoryMaximumSize = "1g"
}
~~~

This is an **optional pattern**, not required for the main demo. `isFork=true` tells Gradle to run the compiler in a forked mechanism, though **not necessarily spawning a brand-new process per task**.

Forking can increase isolation or help handle special memory/performance needs, at the cost of extra overhead. Change it only after measuring an actual problem.

### 11.2. Test JVM args

~~~kotlin
tasks.withType<Test>().configureEach {
    jvmArgs("-Ddemo.testMode=true")
}
~~~

This passes a system property to the **test JVM**; it does not enable `-parameters` on `javac`.

### 11.3. `JavaExec` runtime args

~~~kotlin
tasks.withType<JavaExec>().configureEach {
    jvmArgs("-Ddemo.mode=runtime")
}
~~~

This affects `JavaExec` tasks such as the `application` plugin's `run`, without changing compiler flags or source encoding.

Do not put `-Xmx1g` inside `options.compilerArgs` expecting it to act as a JVM memory argument; use the right context.

## 12. `compilerArgumentProviders` for dynamic flags

`options.compilerArgs` works well for **static** arguments. If a custom plugin needs to generate flags lazily from Gradle properties or file inputs, use `CommandLineArgumentProvider`.

Gradle uses annotations like `@Input`, `@InputFile`, `@Classpath`, and `@PathSensitive` to understand which inputs determine the command-line arguments. This matters for incremental compilation, build caching, and reproducibility.

### 12.1. A Kotlin DSL example with a Boolean input

This is a **separate `build.gradle.kts` example** illustrating `compilerArgumentProviders`. It does not replace the `application` script of the main demo project.

~~~kotlin
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.process.CommandLineArgumentProvider
import javax.inject.Inject

plugins {
    java
}

abstract class LintOptions @Inject constructor() :
    CommandLineArgumentProvider {

    @get:Input
    abstract val enabled: Property<Boolean>

    override fun asArguments(): Iterable<String> =
        if (enabled.get()) {
            listOf("-Xlint:deprecation")
        } else {
            emptyList()
        }
}

val lintOptions = objects.newInstance<LintOptions>().apply {
    enabled.set(
        providers.gradleProperty("javacLint")
            .map { it.equals("true", ignoreCase = true) }
            .orElse(false)
    )
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.compilerArgumentProviders.add(lintOptions)
}
~~~

When running:

~~~bash
./gradlew -PjavacLint=true compileJava
~~~

the provider returns a list containing `-Xlint:deprecation`. With:

~~~bash
./gradlew -PjavacLint=false compileJava
~~~

the provider returns an empty list. Both commands may print nothing if there are no warnings and the task does not need to run.

### 12.2. Why is `@Input` needed?

`enabled` determines whether a flag is passed to `javac`. Annotating it with `@Input` tells Gradle to treat changes to this value as a relevant task input.

If a provider reads **a file's contents**, annotating just a path string with `@Input` is insufficient: the file content could change while the path stays the same. Use `@InputFile` and `@PathSensitive`, or `@Classpath` for JAR classpaths, matching the semantics of the input.

Do not use `asArguments()` to download resources, write files, print secrets, or read undeclared environment variables. It should purely compute arguments from declared inputs.

### 12.3. When a provider is unnecessary

For static `-parameters`, `-Xlint:unchecked`, and `-Werror`, `options.compilerArgs.add(...)` is sufficient and simpler. `CommandLineArgumentProvider` is not mandatory for every project, but rather an advanced tool when build logic requires dynamic flags or plugin reuse.

## 13. Annotation processing and compiler arguments

Java annotation processors run during compilation to analyze annotations and generate code. Familiar examples: Lombok, MapStruct, AutoValue, or Dagger.

### 13.1. Declaring processors on the proper classpath

Example snippet when a project actually uses Lombok:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    compileOnly("org.projectlombok:lombok:1.18.34")
    annotationProcessor("org.projectlombok:lombok:1.18.34")

    testCompileOnly("org.projectlombok:lombok:1.18.34")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.34")
}
~~~

This is an **optional snippet**, not needed for `Greeter`/`Main`; versions are illustrative and must match your project's JDK and plugins.

- `compileOnly`: provides annotation types on the compile classpath without leaking the library into runtime.
- `annotationProcessor`: places the processor on the **processor path** for `javac` to discover and run.
- `testAnnotationProcessor`: equivalent for test sources.
- `options.annotationProcessorPath` is the corresponding `JavaCompile` property, wired by the Java plugin from these configurations.

### 13.2. `-Akey=value` flag

A processor can accept custom options, for example:

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.add("-AcustomMode=strict")
}
~~~

`customMode` is an **illustrative key**; to have effect, an actual processor must support it. If no processor handles the option, `javac` may emit a warning or ignore it depending on behavior. Consult the annotation processor's docs before configuring.

### 13.3. `-proc:none`

~~~kotlin
tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.add("-proc:none")
}
~~~

This **disables annotation processing**; it is not an always-safe optimization. If the codebase depends on generated classes, the build will fail because outputs are never created. Use only for diagnostics or when intentionally running without processors.

### 13.4. Do not override output manually with `-s`

`JavaCompile.options.generatedSourceOutputDirectory` tells Gradle where generated Java sources are written. Passing `-s` manually via `compilerArgs` can send outputs outside Gradle's tracked location, breaking incremental compilation/build caching or colliding with files managed by another task.

When customization is needed, use the typed property and a dedicated build directory for the task.

## 14. Preview features require both compile and runtime flags

Java preview features apply only to **the exact compiler release being used**. To try preview features on JDK 17, the project must use a JDK 17 toolchain and configure both the compiler and JVM runtime.

Addition for a project with the Java plugin:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
~~~

Explanation:

- Compilation needs `javac --enable-preview`.
- The test JVM needs `--enable-preview` at runtime if running preview bytecode.
- Apps launched via `JavaExec` also need the flag.
- `java -cp ...` or `java -jar ...` outside Gradle must pass the flag when needed.

**The demo project in section 4 does not use preview features**, so do not add this block when testing encoding or reflection.

If your toolchain is JDK 21 while setting `options.release.set(17)`, you cannot enable preview thinking "use Java 17 preview"; `javac` supports preview features only for the matching compiler release. Preview features are not a mechanism for keeping apps compatible with older JVMs.

## 15. Groovy DSL equivalent

If the project uses Groovy DSL `build.gradle`, the equivalent to the main lab is:

~~~groovy
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
    options.compilerArgs.addAll([
        '-parameters',
        '-Xlint:deprecation',
        '-Xlint:unchecked'
    ])
}
~~~

With the same `demo.Greeter` and `demo.Main`, the command:

~~~bash
./gradlew --quiet clean run
~~~

prints the three stdout lines from section 4.

Do not place both `build.gradle` and `build.gradle.kts` with duplicate purpose expecting Gradle to merge them; a project should follow one chosen DSL and convention.

## 16. Incremental compilation, task inputs, and build cache

In modern Gradle, `JavaCompile` supports incremental compilation:

- Unchanged sources/classpath/compiler flags → task can be `UP-TO-DATE`.
- Matching inputs and cache key → can be `FROM-CACHE` if build cache is active.
- No Java sources → task can be `NO-SOURCE`.
- Changed source files or ABI/classpath → Gradle re-evaluates which compilation units must run.
- Changed flags such as `-parameters` or `options.encoding` → compilation output can differ, so they must be tracked as task inputs.

For instance, toggling `-parameters` alters `.class` metadata for `greet`. If Gradle did not know the flag changed, the cache could restore wrong outputs. That is why you should use DSL properties and providers with annotated inputs rather than reading arbitrary files/env vars inside a task action.

### 16.1. Annotation processors can impact performance

A processor that does not support incremental annotation processing or is configured on the wrong path can force Gradle to recompile more broadly than needed. Declare processors properly in `annotationProcessor`, use compatible versions, and let Gradle manage generated outputs.

Do not turn off incremental compilation by default to work around an unidentified bug. Inspect source sets, processor logs, compiler options, and task execution reasons first.

### 16.2. Do not confuse `UP-TO-DATE` with ignored flags

If Gradle reports `:compileJava UP-TO-DATE`, the `javac` action did not execute in that run, so you will not see warnings printed. To verify warnings on a fixture, run:

~~~bash
./gradlew clean compileJava --console=plain
~~~

For daily builds, you do not need `clean` every time; Gradle tracks inputs. Use `clean` for diagnostics to discard previous outputs.

## 17. Debugging and inspecting actual compiler behavior

### 17.1. Core commands

~~~bash
./gradlew --version
./gradlew javaToolchains
./gradlew clean compileJava --console=plain
./gradlew compileJava --info --console=plain
./gradlew test --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat javaToolchains
.\gradlew.bat clean compileJava --console=plain
.\gradlew.bat compileJava --info --console=plain
.\gradlew.bat test --console=plain
~~~

`./gradlew --version` prints the JVM/Gradle running the build, **not necessarily the JDK selected by `JavaCompile` via toolchain**. `javaToolchains` lists JDK installations discovered by Gradle. `--info` provides extra task/compilation diagnostics, though there is no guarantee every Gradle version prints a ready-to-copy `javac` command line verbatim.

### 17.2. Inspecting classfiles

~~~bash
javap -v build/classes/java/main/demo/Greeter.class
~~~

Look for:

- `major version: 61` if targeting Java 17.
- `MethodParameters` containing `name` if `-parameters` was applied.
- Matching constant pool/bytecode, without snapshotting the entire output.

### 17.3. Inspecting Java source bytes

If code contains Vietnamese text and compilation fails on one machine:

1. Check which charset the editor is saving `.java` files with.
2. Check `JavaCompile` `options.encoding`.
3. Identify the compiler toolchain and Gradle version.
4. If compilation passes yet console output scrambles accents, inspect terminal/output stream encoding separately.
5. Do not hastily rewrite source literals into ASCII escapes when the issue lies in the console.

### 17.4. Separating runtime from compile issues

`NoClassDefFoundError` or `NoSuchMethodError` after a successful compile usually points to runtime classpath/API compatibility issues rather than `compilerArgs`. Before tweaking flags, run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency your-module --configuration runtimeClasspath
~~~

This command snippet applies only if the project has a Java `runtimeClasspath` configuration and a real module replacing `your-module`.

## 18. Common errors table

| Symptom | Cause | Fix |
| --- | --- | --- |
| `unmappable character` | File encoding mismatches compiler encoding | Convert file to UTF-8, set `options.encoding` |
| Vietnamese prints as garbled characters | Wrong console charset or source encoding | Distinguish source bytes from console output |
| Reflection returns `arg0` | Compiled without `-parameters` | Configure the right task and clean compile |
| `namePresent=false` | Bytecode lacks `MethodParameters` | Inspect with `javap` and verify flags |
| `invalid flag` | Merged flags in one string or unsupported JDK option | Separate tokens; check `javac -X` |
| Compiler does not support release | Toolchain too old | Use a JDK compiler supporting the target |
| Newer JDK API used yet targeting older JVM | Set only `targetCompatibility` | Use `options.release` appropriately |
| Warnings do not appear | No warning-producing code or task is `UP-TO-DATE` | Use a warning fixture / `clean` to test |
| CI fails due to `-Werror` | Actual warning promoted to error | Fix the warning or adjust policy |
| Test compilation differs from main | Configured only `compileJava` | Use `withType` to align |
| Duplicate flags | Another plugin also adds flags | Audit convention plugins/tasks |
| JVM memory flag in `compilerArgs` | Confused compiler flags with JVM flags | Use `forkOptions`/Daemon JVM context |
| Annotation processor does not run | Wrong dependency scope or `-proc:none` | Use `annotationProcessor`, remove flag if needed |
| Generated sources missing | Processor skipped or wrong path | Check processor path/output |
| Preview code compiles yet fails at runtime | Missing `--enable-preview` at runtime | Set `Test`/`JavaExec.jvmArgs` |
| Test JVM flags do not alter `javac` behavior | Wrong process context | Configure `JavaCompile.options` |
| Kotlin sources unaffected | `KotlinCompile` is a separate task | Configure Kotlin `compilerOptions` |
| Compiler flags changed yet output looks stale | Reading wrong output or cached state | Check task graph and class paths |
| Gradle Daemon JDK differs from compiler JDK | Independent toolchain | Check `javaToolchains` |
| Build slowed down after enabling fork | Process overhead | Measure and consider disabling fork |
| Annotation processing output breaks cache | Undeclared inputs/outputs | Use providers/typed outputs and proper processors |
| `--debug` prints sensitive info | Logs contain paths/classpaths/options | Restrict logs; never put secrets in flags |

## 19. Self-check exercises with answers

**Question 1.** Set UTF-8 for all `JavaCompile` tasks in Kotlin DSL.

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

**Question 2.** A framework needs method parameter names via reflection; which flag is needed?

**Answer:** `-parameters` in `JavaCompile` `options.compilerArgs`. Verify `Parameter.isNamePresent()` instead of looking only at source parameter names.

**Question 3.** `-parameters` is set, yet `arg0` still appears—why?

**Answer:** The task producing the `.class` file might not have received the flag, compilation didn't re-run, or you are inspecting a stale artifact. Clean compile and inspect `MethodParameters` with `javap -v`.

**Question 4.** Want to compile with JDK 21 while emitting bytecode restricted to Java 17 APIs?

**Answer:**

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

**Question 5.** Why doesn't `targetCompatibility` fully replace `--release`?

**Answer:** Target compatibility sets the classfile target version without constraining allowed JDK APIs as strictly as `--release`.

**Question 6.** Is `options.compilerArgs.add("-parameters -Xlint:all")` correct?

**Answer:** No. That is a single string. Use `addAll(listOf("-parameters", "-Xlint:all"))`.

**Question 7.** Does `-Werror` automatically fix deprecations?

**Answer:** No. It fails compilation when warnings exist; the code or warning policy must be addressed separately.

**Question 8.** Does `org.gradle.jvmargs=-Xmx2g` set the RAM for an app started with `JavaExec`?

**Answer:** No. It configures the Gradle JVM process; app/`JavaExec` JVMs have separate settings.

**Question 9.** Does `options.encoding` force IDEs to save sources as UTF-8?

**Answer:** No. It only tells `javac` how to decode files. Use IDE/EditorConfig settings and re-encode files if needed.

**Question 10.** Can an annotation processor be added solely with `implementation(...)`?

**Answer:** In modern Gradle Java, declare processors explicitly via `annotationProcessor(...)`; annotation types may need `compileOnly`/`implementation` depending on the library.

**Question 11.** What error can `-proc:none` cause?

**Answer:** Generated classes are not produced if the project relies on annotation processing, causing compilation to fail.

**Question 12.** When should `compilerArgumentProviders` be used?

**Answer:** When compiler args are generated from dynamic inputs and Gradle needs to track them accurately; annotate properties affecting flags with `@Input`, `@InputFile`, or the appropriate input annotation.

**Question 13.** For preview features, is `options.compilerArgs.add("--enable-preview")` alone enough?

**Answer:** Not yet. The JVM running the application/tests also needs `--enable-preview` and matching JDK/release settings.

**Question 14.** Why don't `JavaCompile` warnings appear on the second build?

**Answer:** The task may be `UP-TO-DATE` or `FROM-CACHE`, so the `javac` action did not run. To inspect fixture warnings, run a clean compile.

**Question 15.** If a build has both Java and Kotlin sources, does `withType<JavaCompile>` configure the Kotlin compiler?

**Answer:** No, Kotlin compiler tasks have their own DSL; only Java sources are handled by `JavaCompile`.

## 20. Checklist for real-world projects

1. Use the repository's Gradle Wrapper and define the required JDK toolchain.
2. Save `.java` source files in UTF-8 via IDE/EditorConfig.
3. Set `options.encoding = "UTF-8"` on relevant `JavaCompile` tasks.
4. Declare `options.release` when strict Java API/bytecode targets are needed.
5. Pass compiler flags via `options.compilerArgs` with proper token splitting.
6. Enable `-parameters` when reflection metadata is needed.
7. Enable targeted `-Xlint` checks and establish a `-Werror` policy.
8. Keep `JavaCompile` arguments, compiler JVM memory, Gradle Daemon args, and `Test`/`JavaExec` JVM args separate.
9. Declare `annotationProcessor` and `testAnnotationProcessor` in their proper configurations.
10. Do not manually override `-d`, `-classpath`, `-s`, `-encoding`, or `--release` when typed Gradle properties exist.
11. For dynamic flags, use `compilerArgumentProviders` with input annotations.
12. Avoid `doFirst` mutations and secrets on the `javac` command line.
13. Run compile/tests in CI and verify generated classes or reflection output.
14. Treat source encoding and console encoding as two separate concerns.
15. Consult Gradle and `javac` docs matching your versions before using advanced flags.

**Key takeaways:**

~~~text
options.encoding = "UTF-8"
    -> Javac reads .java source files as UTF-8

options.release.set(17)
    -> Java 17 syntax, JDK APIs, and classfile target

java.toolchain
    -> Selects JDK compiler, not a list of flags

options.compilerArgs.add("-parameters")
    -> Emits parameter names for reflection

options.compilerArgs.add("-Xlint:deprecation")
    -> Enables diagnostics for deprecated APIs

options.compilerArgumentProviders
    -> Generates dynamic flags from declared Gradle inputs

DO NOT CONFUSE:
    compilerArgs != Test.jvmArgs != JavaExec.jvmArgs != org.gradle.jvmargs
~~~

## 21. Official resources

1. Gradle — Building Java & JVM Projects: https://docs.gradle.org/current/userguide/building_java_projects.html
2. Gradle — Java Toolchains: https://docs.gradle.org/current/userguide/toolchains.html
3. Gradle — CompileOptions DSL: https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html
4. Gradle — JavaCompile Java API: https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/compile/JavaCompile.html
5. Gradle — Java Plugin: https://docs.gradle.org/current/userguide/java_plugin.html
6. Gradle — Java Library Plugin and Annotation Processing: https://docs.gradle.org/current/userguide/java_library_plugin.html
7. Gradle — Gradle Build Performance: https://docs.gradle.org/current/userguide/performance.html
8. Gradle — Configuring Gradle JVM: https://docs.gradle.org/current/userguide/config_gradle.html
9. Oracle — Java 17 javac command: https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html
10. OpenJDK — JEP 400 (UTF-8 by Default): https://openjdk.org/jeps/400

`current` URLs describe the current Gradle API; a specific project may use another Gradle Wrapper version. Verify documentation matching your running Wrapper/JDK, especially when `javac` options, `compilerArgumentProviders`, or annotation processing behaviors change across releases.
