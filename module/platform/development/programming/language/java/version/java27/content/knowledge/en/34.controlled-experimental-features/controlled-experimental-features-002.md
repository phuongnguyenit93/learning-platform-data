# Enabling Preview at Compile, Run, Test, and Documentation Time in Java 27

Java provides a **preview feature** mechanism so the community can try out features that already have a specification and implementation, but **are not yet long-term stable API or syntax commitments**. Using preview is a deliberate choice: a project must synchronize how this feature is enabled across **`javac`, the JVM runtime, the test suite, the Javadoc generator, the IDE, and CI**.

A very common mistake: `mvn compile` succeeds with `--enable-preview`, yet `mvn test` fails because the compiler and the JVM process executing the tests are **two separate stages**. Similarly, a program runs from the IDE, but Javadoc generation fails to parse preview code, or the CI build uses a different JDK, rendering the artifact incompatible.

This lesson belongs to the **Controlled Experimental Features** chapter, module **`JAVA_VERSION_JAVA27` — Java 27 and Related Knowledge**. Commands and examples target **JDK 27**, using only features currently present in this version; preview features from older Java versions that have already become final are not used as current preview examples. Preview features are suited for **learning, experimentation, engaging with JEPs, and preparing migrations**; they should not accidentally become a mandatory requirement for a public library or a production environment without a risk acceptance policy.

> **Core rule:** use `javac --enable-preview --release 27` to compile Java 27 preview code; use `java --enable-preview` to run classes requiring preview; configure **both the test JVM** and the **Javadoc tool**. You cannot enable previews of Java 25/26 by selecting `--release 25` or `--release 26` on JDK 27.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the differences between **final features**, **preview language/VM features**, **preview APIs**, and **incubators**.
2. Identify a set of preview features **currently present in JDK 27** rather than relying on outdated lists.
3. Use `javac --enable-preview --release 27` (or `--source 27`) and recognize typical compilation errors.
4. Run classfiles that use preview features with a matching-version JVM and `--enable-preview`.
5. Use `jshell` and `javadoc` properly with preview enabled.
6. Configure Maven Compiler, Surefire, Failsafe, and Javadoc Plugins.
7. Configure Gradle `JavaCompile`, `Test`, and `JavaExec` accordingly.
8. Set up IDEs, CI, and packaging/deployment environments with the same JDK and appropriate flags.
9. Understand preview bytecode compatibility when upgrading JDK versions.
10. Establish rules for isolation, testing, observability, and phasing out preview when a feature changes status.

## 2. What does preview mean?

A **preview** feature already has a specification and implementation in a JDK release, but may:

- Have its syntax or behavior adjusted in a subsequent release.
- Continue in preview for additional rounds.
- Be standardized as a **final** feature.
- Be withdrawn or replaced if real-world feedback uncovers issues.

Therefore, **preview is not default stable Java syntax**; both the author and the runner of the program must express opt-in consent via `--enable-preview`.

### 2.1. Preview language / VM / API

| Category | Example meaning | Control point |
|---|---|---|
| **Preview language feature** | New Java syntax or rules | `javac` requires preview; classfiles using preview require JVM preview enabled |
| **Preview VM feature** | JVM semantics changes during preview stage | Runtime must support/authorize preview for that release |
| **Preview API** | Module/class/method marked preview in the Java Platform | Compiler recognizes preview API; calling code needs matching preview policy |
| **Final feature** | Feature standardized officially | No preview flag needed **just** to use that feature |
| **Incubating API** | API in an incubator module to gather feedback | Usually requires `--add-modules`; **not synonymous** with `--enable-preview` |

Some platform APIs have their own flags—for example, **FFM native access** uses `--enable-native-access`. Do not confuse special permission flags with enabling preview syntax/APIs.

### 2.2. Preview does not mean deprecated

A feature in preview in JDK 27 is a **current feature under controlled development**, not a removed API. However, previews from earlier JDKs do not necessarily work unchanged in 27. Always consult the **JEP and documentation for the exact release** before using it.

## 3. Actual preview examples in Java 27

According to JDK 27 release information (September 15, 2026), notable items include:

| Feature | Status in Java 27 | JEP | Approach |
|---|---|---|---|
| Primitive Types in Patterns, `instanceof`, `switch` | **Fifth Preview** (language) | JEP 532 | Enable preview in compiler/runtime |
| Lazy Constants | **Third Preview** (API) | JEP 531 | Enable preview when using the API |
| Structured Concurrency | **Seventh Preview** (API) | JEP 533 | Enable preview; verify exact JDK 27 API |
| PEM Encodings of Cryptographic Objects | **Third Preview** (API) | JEP 538 | Enable preview; verify key/certificate contract |
| Vector API | **Twelfth Incubator** | JEP 537 | Use incubator module; do not treat as preview |

**Note:** this table establishes the **feature status of JDK 27**; it does not mean APIs/specifications will not change in JDK 28. Features finalized in Java 25 such as module import declarations or compact source files **are no longer current preview examples**.

### 3.1. Distinguishing a preview feature from a final feature

For example, `record`, `sealed classes`, and pattern matching for `switch` on reference types became final in earlier releases; you do not need preview enabled just to use them. Meanwhile, **primitive patterns in `switch`** in JDK 27 remain in preview. You must distinguish precisely "which `switch` pattern" is being used, rather than seeing the `switch` keyword and assuming every `switch` needs flags.

## 4. Diagram of the four stages to synchronize

```mermaid
flowchart TD
    A["Source using Java 27 preview"] --> B["javac --enable-preview --release 27"]
    B --> C["Class files / JAR"]
    C --> D["java --enable-preview on JDK 27"]
    B --> E["Test compile"]
    E --> F["Test runner JVM --enable-preview"]
    A --> G["javadoc --enable-preview --release 27"]
    F --> H["Unit / integration test results"]
    D --> I["Application execution results"]
    G --> J["HTML API docs"]
```

| Stage | Tool | Key options |
|---|---|---|
| Main compilation | `javac` or compiler plugin | `--enable-preview --release 27` |
| Test compilation | `javac` or compiler plugin | `--enable-preview --release 27` |
| Run main | `java` or launcher | `--enable-preview` |
| Run tests | Forked test JVM of Surefire/Failsafe/Gradle | `--enable-preview` |
| Generate docs | `javadoc` | `--enable-preview --release 27` |
| Try in REPL | `jshell` | `--enable-preview` |

**Adding the flag to one step does not automatically propagate to another.** A `Test` task has its own JVM; a `JavaExec` task is separate from `JavaCompile`; Javadoc has its own parser/compiler front-end.

## 5. Selecting the right JDK before writing code

Check the actual tools in your terminal:

```bash
java -version
javac -version
javadoc --version
jshell --version
```

All tools should belong to **JDK 27** when compiling, running, and generating docs for code using 27 preview features. On systems with multiple JDKs, `java` may point to one installation while `javac` points to another due to `PATH` or IDE toolchain settings.

When using Maven/Gradle, also check which JDK toolchain the build selects; `JAVA_HOME` and shell `java -version` do not always prove that the compiler/test JVM inside the build uses the right JDK.

### 5.1. Do not use an older runtime to run 27 preview bytecode

Classfiles with Java 27 preview semantics are not designed to run on JDK 25 or 26, even if `--enable-preview` is passed. Preview is bound to a **specific release**, not a universal mode for Java to "accept anything new".

## 6. Real Java 27 example using preview

JEP 532 extends `switch` and type patterns to primitive types such as `long`, `float`, `double`, and `boolean`. Create `src/main/java/demo/PreviewSwitchDemo.java`:

```java
package demo;

/**
 * Demonstrates primitive type patterns in switch.
 * This is Java 27 preview syntax (JEP 532).
 */
public final class PreviewSwitchDemo {

    private PreviewSwitchDemo() {
    }

    public static String classify(long value) {
        return switch (value) {
            case 0L -> "zero";
            case long n when n < 0L -> "negative";
            case long n -> "positive";
        };
    }

    public static void main(String[] args) {
        System.out.println(classify(-7L));
        System.out.println(classify(0L));
        System.out.println(classify(12L));
    }
}
```

Expected output:

```text
negative
zero
positive
```

**Why is this preview?** In older Java versions, `switch` did not allow all primitive types such as `long` and lacked full type patterns for those types. In JDK 27, JEP 532 still carries the **Fifth Preview** label. We deliberately use syntax belonging to the exact release being studied instead of historical preview examples.

### 6.1. Case ordering

- `case 0L` handles the value 0.
- `case long n when n < 0L` handles negative numbers.
- `case long n` is the general pattern handling the remaining values.

Place the general pattern last to avoid a **dominated/unreachable case**. A guard is evaluated only when the type pattern before `when` matches. Not every `case` ordering is accepted by the compiler.

## 7. Compiling with javac

From the project directory containing `src/main/java/demo/PreviewSwitchDemo.java`:

```bash
javac --enable-preview --release 27 -encoding UTF-8 \
      -d out src/main/java/demo/PreviewSwitchDemo.java
```

In PowerShell, to avoid shell-specific line-continuation syntax, use a single line:

```powershell
javac --enable-preview --release 27 -encoding UTF-8 -d out src/main/java/demo/PreviewSwitchDemo.java
```

Flags:

| Flag | Effect |
|---|---|
| `--enable-preview` | Enables preview features of the JDK currently in use |
| `--release 27` | Sets language/API/bytecode target to Java 27 |
| `-encoding UTF-8` | Reads source files using UTF-8 |
| `-d out` | Places class files in an output directory rather than next to sources |

When used with `javac`, `--enable-preview` must be paired with **`--release 27` or `--source 27`**. Specifying `--enable-preview` alone in a `javac` command is generally not a valid configuration under the contract; select the appropriate release.

### 7.1. Using --source 27 instead of --release 27?

You can:

```bash
javac --enable-preview --source 27 -d out src/main/java/demo/PreviewSwitchDemo.java
```

However, `--release 27` is usually clearer when you want to target the exact API surface and bytecode of the release. **Do not use `--release` and `--source` simultaneously in the same command**; they overlap in role and the compiler enforces compatibility between them.

### 7.2. Why not use --release 25?

With JDK 27's `javac`, the preview flag applies only to **the current release's preview**. For example:

```bash
# Invalid configuration when the active JDK is JDK 27:
javac --enable-preview --release 25 -d out src/main/java/demo/PreviewSwitchDemo.java
```

`--release 25` can be used to compile **stable** code for Java 25 compatibility, but **you cannot enable "Java 25 preview" on a Java 27 compiler** this way.

## 8. Running with java: the runtime must enable preview

After compilation:

```bash
java --enable-preview --class-path out demo.PreviewSwitchDemo
```

Output:

```text
negative
zero
positive
```

If you omit `--enable-preview` when the classfile uses a preview language feature, the JVM refuses to load/execute the preview-marked classfile, typically manifesting as a preview-related `UnsupportedClassVersionError`.

```bash
# Used to observe the error, not a valid run command:
java --class-path out demo.PreviewSwitchDemo
```

**Note:** not every file compiled with preview enabled necessarily carries the same bytecode marker as a file that **actually uses a preview language/VM feature**. Use a real preview example to test your pipeline rather than compiling a stable `HelloWorld` class and concluding a missing flag would be caught.

## 9. Preview classfiles and compatibility

A classfile using a preview language/VM feature can carry **preview minor version `65535`** (per classfile rules / JEP 12), along with the major version corresponding to the release that created it.

Therefore:

- A JDK 27 JVM requires `--enable-preview` to load a 27 preview classfile.
- A JVM of a different release is not considered a valid runtime for a 27 preview classfile.
- Simply changing `--release 27` to `--release 28` during a future upgrade build does not guarantee the source remains valid: preview language/APIs may have changed.
- Public libraries distributing preview classfiles force downstream consumers to accept compatibility/runtime constraints.

**Do not use "build successful" as proof that the code runs on every Java version.** You must state clearly that the artifact requires JDK 27 + preview enabled.

## 10. javac preview warnings and -Xlint:preview

When compiling preview code, `javac` typically emits a notice similar to:

```text
Note: ... uses preview features of Java SE 27.
Note: Recompile with -Xlint:preview for details.
```

To see details:

```bash
javac --enable-preview --release 27 -Xlint:preview \
      -d out src/main/java/demo/PreviewSwitchDemo.java
```

This is a **diagnostic about a deliberate decision**, not automatically a bug in the source. However, do not suppress all warnings across the entire project to mask accidentally pulling preview features into disallowed areas.

### 10.1. When using -Werror

If CI uses `-Werror`, preview lint or other warnings can cause compilation to fail. An appropriate policy:

1. Identify the actual warning type.
2. Review which target projects are permitted to use preview.
3. Scope the lint exception/policy to the experimental module.
4. Keep strict diagnostics for stable application modules.

Do not arbitrarily drop `-Werror` for the entire repository just because of one experimental module.

## 11. Running source-file mode with java

The Java launcher has a mode to run a single source file directly. With JDK 27 you can run:

```bash
java --enable-preview src/main/java/demo/PreviewSwitchDemo.java
```

In this mode, the launcher performs compilation during source-file execution; the preview option is forwarded to the required stages. This is convenient for small experiments, **not a replacement for a build/test pipeline** with classpaths/module paths, processors, artifacts, and docs.

For code in a real classpath/named module, prefer separate compile and run steps to control outputs and dependencies.

## 12. JShell: quickly trying preview syntax

JDK 27 `jshell` supports:

```bash
jshell --enable-preview
```

Inside JShell, enter:

```java
long n = -9L;

String kind = switch (n) {
    case 0L -> "zero";
    case long x when x < 0L -> "negative";
    case long x -> "positive";
};

System.out.println(kind);
```

The output is `negative`. To exit JShell:

```text
/exit
```

Trying syntax in JShell is great for verifying pattern semantics, but **is not sufficient proof** that Maven, Gradle, IDE, or CI have preview enabled for the whole application.

## 13. Javadoc also needs preview enabled

`javadoc` has to read and parse source files. If a class uses Java 27 preview syntax, generating documentation requires enabling the corresponding flag and specifying source/release:

```bash
javadoc --enable-preview --release 27 \
        -d out/docs src/main/java/demo/PreviewSwitchDemo.java
```

In PowerShell, use a single line:

```powershell
javadoc --enable-preview --release 27 -d out/docs src/main/java/demo/PreviewSwitchDemo.java
```

For a package in a source tree:

```bash
javadoc --enable-preview --release 27 \
        -sourcepath src/main/java -d out/docs demo
```

`--enable-preview` on Javadoc **cannot be substituted by** `java --enable-preview`: they are two separate tools and two separate processes.

### 13.1. Checking the result

After the Javadoc command succeeds:

- Inspect the `out/docs` directory and `index.html`.
- Verify that the `PreviewSwitchDemo` class and `classify` method appear properly.
- Check doclint warnings, links, and source parsing.
- Do not treat successful HTML generation as proof that the program runs correctly: runtime tests are still required.

### 13.2. When preview APIs are present

If your documentation contains signatures referencing a platform preview API, Javadoc must be able to resolve those types. Enabling preview at the docs step is a pipeline requirement; it does not turn a preview API into a stable public contract.

## 14. Separating four configuration layers in a system

A project typically involves multiple processes:

```text
Build system (Maven/Gradle)
    |
    +-- compiler process (main)
    |
    +-- compiler process (test)
    |
    +-- forked test JVM
    |
    +-- JavaExec / application JVM
    |
    +-- Javadoc tool process
```

Putting `--enable-preview` in **`MAVEN_OPTS`** only affects the JVM running Maven itself (if applicable); it does not guarantee that forked `javac` processes, the Surefire JVM, or Javadoc receive the same option. Similarly, putting flags into `GRADLE_OPTS` for the Gradle daemon does not automatically configure `JavaCompile`/`Test`/`JavaExec` tasks.

**Design principle:** configure preview on the **specific task/plugin** rather than relying on an opaque global environment variable.

## 15. Maven: enabling preview at compile time

`maven-compiler-plugin` supports the `<enablePreview>true</enablePreview>` option. A configuration snippet:

```xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>27</release>
                <enablePreview>true</enablePreview>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is an **XML snippet placed inside `pom.xml`**, not a full POM. `<enablePreview>true</enablePreview>` maps to the `--enable-preview` compiler argument. `maven.compiler.release=27` ensures source/API targeting for JDK 27.

**Note:** this snippet only addresses compilation. If the test JVM is not given the flag, tests that load preview classfiles can still fail.

## 16. Maven: enabling preview when running unit tests

`maven-surefire-plugin` manages unit test execution, usually via a forked JVM. Add:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <argLine>--enable-preview</argLine>
    </configuration>
</plugin>
```

When writing a JUnit test:

```java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PreviewSwitchTest {

    @Test
    void classifiesLongValues() {
        assertEquals("negative", PreviewSwitchDemo.classify(-7L));
        assertEquals("zero", PreviewSwitchDemo.classify(0L));
        assertEquals("positive", PreviewSwitchDemo.classify(12L));
    }
}
```

**Two things must be right:**

- Test sources are compiled by the compiler plugin (with preview enabled if test sources use preview syntax).
- Surefire's test JVM is launched with `--enable-preview` to load main/test preview classfiles.

### 16.1. Test JVM in the IDE is still a separate configuration

Running tests in an IDE does not necessarily use Surefire. The IDE may spawn its own JVM; you must enable `--enable-preview` in the JUnit Run/Debug configuration or configure "delegate test execution to Maven/Gradle" according to project rules.

## 17. Maven: Failsafe for integration tests

If the project uses Maven Failsafe to run integration tests during the `integration-test` and `verify` phases, you must also supply the JVM flag:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <argLine>--enable-preview</argLine>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Name the integration test class according to the pattern recognized by Failsafe, such as `PreviewSwitchIT.java`; run:

```bash
mvn verify
```

Do not just check `mvn test` and claim integration tests have run. Under the standard Failsafe model, `mvn verify` executes the required phases.

## 18. Maven: generating Javadoc for preview sources

`maven-javadoc-plugin` can pass options to `javadoc`. For example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.11.2</version>
    <configuration>
        <release>27</release>
        <additionalJOptions>
            <additionalJOption>--enable-preview</additionalJOption>
        </additionalJOptions>
    </configuration>
</plugin>
```

Generate docs:

```bash
mvn javadoc:javadoc
```

**Important distinction:** `enablePreview` is a **Compiler Plugin** parameter; do not assume the Javadoc Plugin has the exact same parameter. For the Javadoc Plugin, the example above passes the flag via `additionalJOptions`.

In multi-module projects, configure preview docs only for modules that actually contain preview code or fall under that policy. If using a different plugin version, check the parameter documentation for the **exact version in use** and inspect the command-line output.

## 19. Maven: complete POM for the Java 27 demo

Example POM for `PreviewSwitchDemo.java` and `PreviewSwitchTest.java`. Plugin/dependency versions are an **illustrative configuration set**, not guaranteed to always be the latest; manage them via your project's dependency lock/policy.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>java27-preview-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>27</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>6.0.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
                <configuration>
                    <enablePreview>true</enablePreview>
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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <argLine>--enable-preview</argLine>
                </configuration>
                <executions>
                    <execution>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.11.2</version>
                <configuration>
                    <release>27</release>
                    <additionalJOptions>
                        <additionalJOption>--enable-preview</additionalJOption>
                    </additionalJOptions>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

Run from the project directory:

```bash
mvn clean verify
mvn javadoc:javadoc
```

`mvn clean verify` compiles main/test sources, runs unit tests, and runs integration tests matching Failsafe's patterns. `mvn javadoc:javadoc` generates documentation separately; if docs are required in the deploy/release lifecycle, configure a specific execution.

### 19.1. Do not overwrite other JVM options

If the project already configures Surefire `argLine` for a code coverage agent or memory flags, **do not mechanically replace the entire value with `--enable-preview`**. Merge it with existing arguments according to the plugin/agent mechanism, and verify the actual flags passed to the forked JVM.

### 19.2. Scope preview dependencies within the build

If only one experimental module uses preview, keep the options in **that module's POM or an intentionally activated Maven profile**. Avoid putting them in a parent POM applied across the entire project merely for convenience, as doing so obscures where preview usage originates.

## 20. Gradle Kotlin DSL: compile, test, and JavaExec

Gradle also runs multiple tasks with separate JVM and compiler configurations. Create a `build.gradle.kts` suitable for a small `java` project:

```kotlin
plugins {
    java
    application
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:6.0.0")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

application {
    mainClass.set("demo.PreviewSwitchDemo")
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.encoding = "UTF-8"
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
```

Steps:

```bash
gradle clean test
gradle run
```

If using the project's Gradle wrapper, prefer `./gradlew` (Linux/macOS) or `gradlew.bat` (Windows) to pin the Gradle version tested by the team. Gradle **must be compatible with JDK 27**; if the wrapper does not yet support a 27 toolchain, upgrade Gradle per team policy instead of working around it by enabling preview on an older JDK.

### 20.1. Meaning of each configuration

- `java.toolchain` specifies the Java 27 toolchain JDK.
- `JavaCompile.options.release.set(27)` pins the source/target/API version for the compiler.
- `JavaCompile.options.compilerArgs` adds `--enable-preview` for **main and test compilation**.
- `Test.jvmArgs` adds `--enable-preview` for the **test runner JVM**.
- `JavaExec.jvmArgs` adds `--enable-preview` for the **application execution command**.

Tasks created by other plugins with their own JVMs may still need corresponding configuration. For instance, a custom `JavaExec` task created by a plugin has its own settings; inspect task output rather than assuming it inherits every setting from `application`.

## 21. Equivalent Gradle Groovy DSL

If the project uses `build.gradle` instead of `build.gradle.kts`, the principles remain identical. Example task configuration:

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:6.0.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

application {
    mainClass = 'demo.PreviewSwitchDemo'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 27
    options.encoding = 'UTF-8'
    options.compilerArgs += '--enable-preview'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
    jvmArgs += '--enable-preview'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs += '--enable-preview'
}
```

This is a template for standard Java tasks. If the project uses a Kotlin/Scala compiler or a plugin generating sources in another language, Java preview features do not automatically apply to other compilers; read the respective plugin documentation.

### 21.1. The Javadoc issue in Gradle

The `Javadoc` task **is neither `JavaCompile`** nor `JavaExec`. Therefore, the blocks above **do not automatically enable preview for the Javadoc task**.

The least ambiguous check is using the Javadoc CLI directly on the built sources:

```bash
javadoc --enable-preview --release 27 -sourcepath src/main/java -d build/docs/javadoc demo
```

If you want `gradle javadoc` to work automatically, configure the `Javadoc` / `StandardJavadocDocletOptions` task for your **exact Gradle version** so that both `--enable-preview` and `--release 27` are actually passed to the Javadoc tool. Inspect the command line/output on the first run. **Do not assume `JavaCompile.options.compilerArgs` gets forwarded to Javadoc**, because they are two different tasks.

## 22. Should preview be placed in the repository's parent build?

Normally, **you should not enable it by default across all modules**. A stable backend module should not expose preview APIs just because a spike module is experimenting with them.

A cleaner, more governable structure:

```text
root-project/
    stable-domain/               # Without --enable-preview
    stable-api/                  # Contracts containing no preview types
    experiments-java27/         # Preview enabled for compile/test/docs
    benchmarks-java27/          # Preview enabled if benchmarks need it
```

Advantages:

- Limits which classfiles require a preview runtime.
- Avoids accidentally publishing preview APIs in stable libraries.
- Allows building stable modules without enabling preview.
- Makes it easy to track which features/JEPs are under evaluation.
- JDK upgrades can address one group of modules first.

If there is a genuine reason to use preview in production, maintain a **documented engineering decision**, upgrade testing, and a rollback procedure. Do not treat a build flag as the entirety of risk management.

## 23. IDE: synchronizing configuration across layers

IDEs such as IntelliJ IDEA, Eclipse, or VS Code support Java, though menu locations vary by version and plugin. Verify functionally:

1. **Project SDK / JDK:** uses JDK 27.
2. **Language level / compiler:** select Java 27 **Preview** or add `--enable-preview` if the IDE requires it.
3. **Project target/release:** Java 27, not an older release.
4. **Application Run/Debug configuration:** JVM arguments contain `--enable-preview`.
5. **JUnit Run/Debug configuration:** test JVM has `--enable-preview`.
6. **Javadoc generation:** preview enabled and source/release 27.
7. **Maven/Gradle import:** IDE reads the POM/build script and toolchain accurately.

### 23.1. Avoiding IDE ↔ CI discrepancies

Situations can arise such as:

```text
IDE compiler: preview ON
IDE Run:      preview ON
Maven CI:     preview OFF  -> compile FAIL
```

Or the reverse:

```text
Maven compile: preview ON
Maven test:    preview ON
IDE JUnit Run: preview OFF -> runtime FAIL
```

**The build script should be the reproducible source of configuration.** The IDE should import/delegate to the build script where appropriate, while still verifying how the IDE launches classes/tests directly.

## 24. CI: checking JDK 27 and all phases

A conceptual CI workflow:

```text
Checkout source
    |
    v
Set up supported JDK 27 + Maven/Gradle version
    |
    v
Verify java/javac/javadoc versions
    |
    v
Compile main + test (preview ON)
    |
    v
Unit tests (test JVM preview ON)
    |
    v
Integration tests (runner JVM preview ON)
    |
    v
Generate API docs (javadoc preview ON)
    |
    v
Review artifact metadata + release policy
```

Example verification commands in CI using Maven:

```bash
java -version
javac -version
mvn -version
mvn clean verify
mvn javadoc:javadoc
```

Do not rely on an arbitrary JDK picked up from `PATH`. If using containers, confirm the image truly contains JDK 27 and a compatible toolchain. When updating a JDK patch version, re-run preview tests to detect behavior changes or bug fixes.

### 24.1. Separating compile/run/docs steps for easier diagnosis

A pipeline running only `mvn package` might **skip Javadoc** and might also miss integration tests if Failsafe is not bound. Separating steps makes failures clear:

- Failed at `javac` because preview wasn't enabled?
- Failed in Surefire test JVM due to missing `--enable-preview`?
- Failed in Failsafe while running `*IT`?
- Failed in Javadoc due to forgotten flag or missing classpath/module path?
- Failed in integration test because the environment wasn't ready?

## 25. Packaging a JAR does not preserve JVM flags

A `.jar` file can contain preview classfiles, but the launcher does not automatically enable preview simply because you run `java -jar`:

```bash
java --enable-preview -jar target/java27-preview-demo-1.0-SNAPSHOT.jar
```

This command only works when the JAR has an appropriate `Main-Class` and dependencies/classpath are packaged properly. The example POM above **does not configure an executable manifest or fat JAR**, so do not copy this command assuming a JAR produced by `mvn package` automatically has an executable entry point.

If running via classpath:

```bash
java --enable-preview -cp target/classes demo.PreviewSwitchDemo
```

### 25.1. Runtime containers, service managers, and scripts

Places where the flag is easily forgotten:

- Docker `ENTRYPOINT` or Kubernetes container command.
- Service managers such as systemd (`ExecStart`).
- `.sh` / `.bat` / PowerShell scripts.
- Buildpacks or runtime images published by CI.
- Custom Java launchers or plugin host processes.
- Forked JVMs spawned by test frameworks or applications themselves.

**Build-time configuration alone is insufficient**, and a JAR does not carry `--enable-preview` on its own to force the JVM to enable it.

## 26. Preview in named modules (JPMS)

If code resides in a named module, `--enable-preview` remains a compiler/runtime flag and cannot be replaced with `requires`.

Example `module-info.java`:

```java
module demo.preview {
    exports demo;
}
```

With an appropriate modular source layout, compile/run commands require:

- Proper module path and output module.
- Release/source 27 and preview at the compiler.
- `--enable-preview` on the JVM.
- `requires` only if actually depending on another named module.

Do not add `requires jdk.incubator.vector` just because you are using Java preview features; that is a dependency on a **specific incubator module**, not a flag to enable all previews.

## 27. Preview APIs: differences from preview syntax

An API can carry preview status even when code calling that API **uses no unusual syntax**:

```java
// Conceptual illustration (not a standalone runnable import):
// X = new SomePreviewApi(...);
// X.operation();
```

Differences:

- **Language preview** affects the parser/type checker and can mark classfiles as preview.
- **Preview API** affects referencing unfinalized APIs; you must verify the API is actually enabled and present in the target JDK.
- A preview API can change names/methods/contracts in a subsequent release even when the calling source code looks like ordinary Java.
- Not every class built with `--enable-preview` gets a special classfile marker; details depend on the type of feature used.

Current examples in JDK 27 are **Structured Concurrency** (JEP 533), **Lazy Constants** (JEP 531), and **PEM Encodings** (JEP 538). This lesson avoids writing lengthy API examples for those features to keep focus and avoid mixing in signatures from older releases.

### 27.1. Reading Javadoc of the exact release

When importing a preview API:

1. Open the **Java SE 27 API docs** for the class you intend to use.
2. Read the preview banner and referenced JEP.
3. Inspect `@PreviewFeature`/warnings if displayed by the compiler.
4. Run tests on the **exact JDK 27 build**.
5. Document version upgrade risk directly in the experimental module.

## 28. Incubator differs from preview: Vector API example

In JDK 27, the **Vector API** belongs to an incubating module (JEP 537), not a preview language feature. When using `jdk.incubator.vector`, you typically declare/add the module:

```bash
javac --add-modules jdk.incubator.vector --release 27 -d out VectorDemo.java
java --add-modules jdk.incubator.vector -cp out VectorDemo
```

`VectorDemo.java` is an example filename; running requires code that actually imports APIs from `jdk.incubator.vector`. **Do not assume that merely adding `--enable-preview` will resolve an incubator module.**

Similarly, do not use `--enable-preview` in place of `--enable-native-access` for the Foreign Function & Memory API. These mechanisms solve different problems:

| Flag | Purpose |
|---|---|
| `--enable-preview` | Allows preview language/VM/APIs of the release |
| `--add-modules jdk.incubator.vector` | Resolves a specific incubating module |
| `--enable-native-access=...` | Grants native access permission to specified modules |
| `--add-opens` | Opens packages for deep reflection under JPMS |
| `--release 27` | Selects target language/API/bytecode level at compile time |

Do not pile on every flag "just in case": enable only the permissions/features actually used.

## 29. Common compile errors and fixes

| Symptom | Common cause | Resolution |
|---|---|---|
| `preview features are disabled by default` | Source uses preview but javac lacks the flag | Add `--enable-preview --release 27` |
| `--enable-preview must be used with either -source or --release` | Missing source/release specification | Specify `--release 27` |
| `invalid source release: 27` | Compiler is an older JDK | Check `javac -version` and toolchain |
| Preview only supported for current release | Using JDK 27 while targeting release 25/26 | Choose JDK 27 preview or drop preview |
| `cannot find symbol` with preview API | Wrong API name/release mismatch or not enabled | Read JDK 27 API docs and JEP |
| Pattern dominance/exhaustiveness errors | Invalid `case` logic | Reorder cases, add appropriate fallback |
| Error from `-Werror` after preview lint | Preview warning promoted to error | Identify warning and module policy |
| Output classes not generated | Missing `-d`/permissions/dependencies | Check command, output path, classpath |

### 29.1. Not every failure requires enabling preview

A file using `switch` with final reference patterns can still fail due to logic bugs, wrong imports, or JDK/toolchain mismatches. Do not apply `--enable-preview` as a reflex to every compiler error: read the actual message and identify which feature needs enabling.

## 30. Common runtime and test errors

| Symptom | Situation | Fix |
|---|---|---|
| Preview-related `UnsupportedClassVersionError` | Running preview classfile with JVM preview off | `java --enable-preview` on the right JDK |
| Class file version newer than runtime | JDK 27 artifact on an older runtime | Use an appropriate 27 runtime |
| Main runs, JUnit fails | Surefire/IDE test JVM missing flag | Enable `argLine`/`Test.jvmArgs` |
| Maven test passes, Gradle run fails | `JavaExec` lacks preview enabled | Configure `JavaExec` |
| Unit passes, integration fails | Failsafe JVM differs from Surefire | Enable Failsafe `argLine` |
| CLI passes, container fails | Docker `ENTRYPOINT` missing flag | Add JVM flag to startup command |
| JDK 27 code fails to build on JDK 28 | Preview API/syntax changed | Migrate code per new release JEP |
| Runtime reports class not found | Wrong classpath/manifest | Check packaging; do not blame preview |

### 30.1. Placing the flag in the right position in the launcher

Example:

```bash
java --enable-preview -cp out demo.PreviewSwitchDemo
```

`--enable-preview` is a **`java` option**; it must appear before the main class/`-jar` per launcher syntax. If placed after the class name, it may be passed as an **argument to `main(String[])`** instead of enabling preview.

## 31. Generating docs: Javadoc-specific issues

| Symptom | What to check |
|---|---|
| Javadoc fails to parse preview source | Was `--enable-preview` passed? |
| Javadoc reports invalid source/release | Is the tool actually using JDK 27? |
| Compiler build passes but Javadoc fails | Javadoc is a separate tool requiring its own flag |
| Javadoc cannot find dependencies | Is Javadoc's classpath/module path complete? |
| Link/Doclint warnings | Inspect annotations, symbols, and links |
| Preview API documented as stable | Mark experimental status/limits in public docs |

### 31.1. Transparency about experimental status in API docs

If an experimental module has a public API, documentation should clearly state:

- Which JEP and preview round it uses.
- Requirement for JDK 27 and preview enabled.
- That the contract may change on JDK upgrade.
- Whether users should depend on this API in production.
- When the team plans to review it again upon the next JDK release.

Do not strip preview badges from docs to make the interface look more "stable".

## 32. Verifying CI with a smoke test that genuinely uses preview

A reliable way to check configuration is ensuring tests actually load a class using **preview syntax**:

```java
// File PreviewSwitchTest.java in package demo.
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PreviewSwitchTest {

    @Test
    void supportsPrimitiveSwitchPreview() {
        assertEquals("negative", PreviewSwitchDemo.classify(-1L));
        assertEquals("zero", PreviewSwitchDemo.classify(0L));
        assertEquals("positive", PreviewSwitchDemo.classify(1L));
    }
}
```

PASS criteria:

1. Main source contains JEP 532 syntax.
2. Compiler actually accepts `--release 27 --enable-preview`.
3. Test compiler and runtime actually use JDK 27.
4. Test JVM has `--enable-preview`.
5. Javadoc can process the source if the pipeline includes a docs step.

If you only test a `HelloWorld` that uses no preview features, the pipeline may pass even if the flag was forgotten at runtime.

## 33. Risk assessment when publishing a library with preview

A library depended upon by many applications must examine carefully:

- Preview classfiles may not run on JVMs of a different release.
- Consumers may be forced to enable preview even if most of their app does not use that feature.
- Preview APIs may change package/method signatures in the next JDK.
- Bytecode, AOT, coverage, mocking, and annotation processing tools may need upgrades.
- The library's documentation and semantic versioning must reflect change risk.
- Customers' JDK LTS policies may forbid Java 27 preview features.

If the goal is solely learning or experimentation, **keeping preview within an internal module/private application boundary** reduces risk. When possible, expose a stable interface at the boundary and hide the preview implementation behind it.

## 34. Migration strategy from JDK 27 to the next JDK

**Do not** treat upgrading from `--release 27` to a new number as the only configuration change.

Recommended workflow:

1. List preview JEPs in use and their current version (e.g., JEP 532).
2. Read the target JDK's JEPs/docs: did the feature **continue previewing, become final, change, or get withdrawn**?
3. If final, try removing `--enable-preview` once the source has no remaining preview dependencies.
4. If still in preview, update source/APIs per the new spec and enable preview accordingly.
5. Run compile/test/docs on the target JDK.
6. Run semantic tests: boundary conditions, runtime exceptions, concurrency semantics.
7. Verify artifacts, dependencies, toolchain, bytecode, and launch scripts.
8. Publish the new version only after comparing results and accepting the risk.

**Do not assume** JDK 27 preview APIs/sources will run unchanged on JDK 28 just because the JDK is newer.

## 35. Controlled preview usage policy

A team can establish:

| Decision | Recommendation |
|---|---|
| Scope | Experimental/POC modules only unless separately reviewed |
| Owner | Designated person responsible for tracking JEPs/releases |
| Toolchain | Pin compatible JDK, Maven/Gradle, IDE, and CI |
| Enablement | Enable at compile/test/run/docs; avoid vague global flags |
| API boundary | Avoid publishing preview classfiles/APIs to stable consumers |
| Tests | Maintain smoke tests using real preview syntax/APIs |
| Observability | Record release/preview dependencies in docs and artifacts |
| Upgrades | Re-evaluate whenever a new JDK releases |
| Rollback | Keep a fallback path to a stable implementation if needed |
| Disabling preview | Remove flags once preview is no longer used |

Preview is not a "forbidden feature". It is an official OpenJDK experimentation mechanism, but it must be **managed as a temporary technical decision**.

## 36. Practical exercises

### Exercise 1. Feature classification

Given these cases: `record`, `switch` with primitive patterns JEP 532, Structured Concurrency JEP 533, Vector API JEP 537, FFM native access. Classify each as final/preview/incubator/restricted and list the required flags for each group.

### Exercise 2. Intentional compilation failure

Compile `PreviewSwitchDemo.java` with `javac --release 27` **without** `--enable-preview`. Record the diagnostic. Then add the flag and verify the result. Do not rewrite the code with stable syntax to create a "false pass".

### Exercise 3. Release mismatch

Using JDK 27, try `javac --enable-preview --release 25` on preview code. Explain why the compiler does not allow "using an older release's preview" with a newer JDK.

### Exercise 4. Runtime flag

Compile properly, run `java -cp out demo.PreviewSwitchDemo` without preview enabled, and observe the error. Re-run with `java --enable-preview -cp out demo.PreviewSwitchDemo` and compare outputs.

### Exercise 5. -Xlint:preview

Add `-Xlint:preview`, record the actual warnings, and explain which warnings represent accepted trade-offs versus warnings requiring source fixes.

### Exercise 6. JShell

Run `jshell --enable-preview` and write a `switch` with a `long` selector handling negative, 0, and positive branches. Compare the result with the Java example in the lesson.

### Exercise 7. Maven compiler + Surefire

Create a POM with `<enablePreview>true</enablePreview>` and `Surefire argLine`. Write a JUnit test calling `PreviewSwitchDemo.classify`. Remove the flag from the compiler and test runner one at a time to observe the different error types.

### Exercise 8. Maven Failsafe

Add `PreviewSwitchIT.java`, configure Failsafe `integration-test`/`verify` and `argLine`. Explain why running only `mvn test` may not exercise the integration-test phase.

### Exercise 9. Javadoc

Generate docs for `PreviewSwitchDemo.java` with `javadoc --enable-preview --release 27`. Omit the flag to observe the source parsing error. Inspect `index.html` and the `classify` method.

### Exercise 10. Gradle

Create a `build.gradle.kts` with a JDK 27 toolchain, `JavaCompile`, `Test`, and `JavaExec` flags. Run `test` and `run`, confirming the real JVM has preview enabled.

### Exercise 11. CI and IDE

A developer can run tests in the IDE, but CI fails in Surefire. Build a checklist: JDK, language level, compiler, test JVM, Maven effective POM, and launcher args. Propose a smoke test to prevent recurrence.

### Exercise 12. Module separation

Propose how to organize `stable-api` and `experiments-java27`. Prove that the stable module does not need preview in compile/run, while the experimental module runs compile/test/docs completely.

### Exercise 13. Release upgrade

Assume the next JDK changes primitive patterns. Write a plan covering JEP inspection, source updates, build, tests, Javadoc, and risks to distributed classfiles/JARs.

### Exercise 14. Runtime image

Design a Docker/service launch configuration to pass `--enable-preview` to the JVM in the right position. Describe the symptoms if enabled only in `javac` but missing in the production container.

### Exercise 15. Incubator differs from preview

Create a build plan using the Vector API incubator module and describe how to use `--add-modules jdk.incubator.vector`. Explain why `--enable-preview` does not replace `--add-modules`.

## 37. Summary

**Enabling preview in Java 27 spans multiple stages**, not just adding a single compiler flag:

- **Compile:** `javac --enable-preview --release 27`.
- **Run:** `java --enable-preview` on JDK 27.
- **Test:** test compilation uses preview and the **test JVM** (Surefire/Failsafe/Gradle/IDE) must also enable it.
- **Documentation:** `javadoc --enable-preview --release 27`.
- **Quick experimentation:** `jshell --enable-preview`.

Java 27 preview code should be demonstrated with **features genuinely in preview in JDK 27**, such as primitive patterns/`switch` (JEP 532), not already finalized features. Preview APIs and incubator modules also have distinct mechanisms; the Vector API incubator is not enabled by `--enable-preview` alone.

A well-run preview project pins its toolchain, maintains real smoke tests, restricts module scope, avoids accidentally publishing preview classfiles, documents version risk, and maintains an upgrade/removal process when JEPs change. **Getting syntax to compile is only the first step; what matters is keeping build, runtime, tests, and docs consistent with the release.**

## References

- [Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [Java SE 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html)
- [JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [JDK 27 — javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [JDK 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [JDK 27 — javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html)
- [JDK 27 — jshell Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jshell.html)
- [JDK 27 Release Notes — 15 September 2026](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JEP 12 — Preview Features](https://openjdk.org/jeps/12)
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532)
- [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531)
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [JEP 538 — PEM Encodings (Third Preview)](https://openjdk.org/jeps/538)
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [Apache Maven Compiler Plugin — enablePreview](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Javadoc Plugin](https://maven.apache.org/plugins/maven-javadoc-plugin/)
- [Gradle — Enabling Java Preview Features](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [JUnit 6 User Guide](https://docs.junit.org/6.0.0/user-guide/)
