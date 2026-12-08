# Maven Compiler Plugin and the compile and testCompile Goals

## 1. Two goals doing two different jobs in the same Maven lifecycle

When learning Java with Maven, you often run commands like `mvn compile`, `mvn test`, or `mvn package`. Behind these phases, the **Maven Compiler Plugin** handles compiling Java source code into `.class` bytecode. The plugin has several goals, but two fundamental goals that must be understood clearly are:

- **`compiler:compile`:** compiles the **main source code** of the application/library.
- **`compiler:testCompile`:** compiles the **test source code** of the project, which can reference the compiled main classes and dependencies used only for testing.

Maven binds these two goals to **two different lifecycle phases**: `compile` and `test-compile`. **`testCompile` only compiles tests; it does not run the tests itself.** To execute JUnit tests in the `test` lifecycle phase, Maven typically uses the **Maven Surefire Plugin**; integration tests are typically handled by the Failsafe Plugin when configured.

What needs to be learned is not just the goal names, but also the **inputs, output directories, classpath, execution order, JDK/release configuration**, and the differences between invoking a goal directly versus invoking a lifecycle phase. The examples below use Maven 3.9.x, Maven Compiler Plugin **3.13.0**, JDK **17+**, and JUnit 5. Plugin versions are explicitly pinned to prevent an example from changing behavior based on environment defaults.

### Learning Objectives

After completing this lesson, you will be able to:
1. Point out the differences between `compile`, `test-compile`, and `test` in the Maven lifecycle.
2. Distinguish `compiler:compile` and `compiler:testCompile` by source roots, classpath, and output.
3. Know where to declare `maven.compiler.release`, `testRelease`, the Compiler Plugin version, and test dependencies.
4. Create a Java 17 Maven project with main source code + JUnit 5 tests, run each phase, and inspect the resulting class files yourself.
5. Understand why `-DskipTests` differs from `-Dmaven.test.skip=true`.
6. Diagnose compiler/JDK errors, packaging issues, missing test dependencies, and differences between running a goal directly versus running a lifecycle phase.

## 2. Plugin, goal, and phase: not interchangeable terms

### 2.1. A plugin is an artifact; a goal is a task

A plugin is distributed under Maven coordinates:

```text
org.apache.maven.plugins:maven-compiler-plugin:3.13.0
```

Where:
- `groupId` = `org.apache.maven.plugins`;
- `artifactId` = `maven-compiler-plugin`;
- `version` = `3.13.0`.

A goal has the plugin's namespace, such as `compiler:compile` or `compiler:testCompile`. When you need absolute control over the plugin version, you can invoke it with its full coordinates:

```bash
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:testCompile
```

This is **invoking each goal directly**, not asking Maven to execute the entire lifecycle up to a phase.

### 2.2. A phase is a milestone in the Maven lifecycle

`compile` is a **phase** of the default lifecycle; `compiler:compile` is a **goal**. A phase determines which goals bound to it Maven will execute after running all preceding phases. For a typical `packaging=jar` project:

```text
Maven default lifecycle (relevant portion)
    validate
       |
    generate-sources
       |
    process-sources / generate-resources / process-resources
       |
    compile                 -> compiler:compile
       |
    process-classes / generate-test-sources / process-test-sources
       |
    generate-test-resources / process-test-resources
       |
    test-compile            -> compiler:testCompile
       |
    test                    -> surefire:test
       |
    package                 -> jar:jar
       |
    verify / install / deploy
```

This is a **milestone diagram** and does not list every intermediate phase. Goal mappings depend on packaging, POM executions, and plugin versions; the example shows the common mapping for Maven 3 with `packaging=jar`.

Therefore:
- `mvn compile`: runs phases from the start of the default lifecycle up to `compile`, including the corresponding compiler goal.
- `mvn test-compile`: runs up to `test-compile`, meaning **main code is compiled first, then test code is compiled**, without reaching the `test` phase yet.
- `mvn test`: runs up to `test`, **compiling both groups and then running tests** when Surefire is bound and appropriate tests exist.
- `mvn package`: runs up to `package`, including tests in the standard lifecycle, and then builds the artifact.
- `mvn compiler:testCompile`: invokes the goal directly and **does not automatically ensure** that `process-resources`, `compile`, or `process-test-resources` have run. For complex builds, use `mvn test-compile` to ensure the proper input state.

**Naming note:** the phase is `test-compile` with a hyphen and lowercase letters; the goal is `testCompile` with a capital C. The two strings are **not identical**.

## 3. Exact comparison table: compile vs. testCompile

| Criterion | `compiler:compile` | `compiler:testCompile` |
| --- | --- | --- |
| Role | Compiles application/library code | Compiles test code |
| Default phase | `compile` | `test-compile` |
| Default source root | `src/main/java` | `src/test/java` |
| Internal property for source roots | `project.compileSourceRoots` | `project.testCompileSourceRoots` |
| Default bytecode output | `target/classes` | `target/test-classes` |
| Output directory metadata | `project.build.outputDirectory` | `project.build.testOutputDirectory` |
| Required dependency resolution scope | **compile** | **test** |
| Sees `test` dependencies? | No, on main compile classpath | Yes, on test compile classpath |
| Sees compiled main classes? | Produces them itself | Can reference them via test compile classpath |
| Executes JUnit tests? | No | **No** |
| Includes test classes in main JAR by default? | Not applicable; main classes are packaged | **No**, test classes remain separate |
| Requires a Maven project? | Yes | Yes |
| Thread-safe per plugin descriptor | Yes | Yes |

**Two key takeaways:**

1. **`compile` is not allowed to rely on libraries declared with `scope=test`.** If you import JUnit in `src/main/java` while JUnit is only declared as a test dependency, main compilation will report that the package/class does not exist.
2. **`testCompile` typically relies on classes previously produced by `compile`** and uses the test classpath, including JUnit or Mockito when those libraries are declared with test scope. Therefore, test sources can call the public API of main classes without duplicating code.

Information about goal requirements is explicitly documented in Maven Compiler Plugin 3.13.0:
- `compiler:compile` requires dependency resolution scope `compile`.
- `compiler:testCompile` requires dependency resolution scope `test`.

This is the **scope the goal requires to resolve project dependencies**; it does not mean the Compiler Plugin itself becomes a compile/test dependency of the application. Plugin dependencies and project dependencies are two separate graphs.

## 4. Where does Maven actually look for Java code?

### 4.1. Standard layout without manual source root configuration

For a typical Maven JAR project:

```text
my-project/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/       <-- application source code
│   │   └── resources/  <-- application resources
│   └── test/
│       ├── java/       <-- test source code
│       └── resources/  <-- resources for tests
└── target/
    ├── classes/       <-- main compile output
    ├── test-classes/  <-- testCompile output
    └── surefire-reports/  <-- reports after tests run
```

These `target` directories only appear after their corresponding build steps (and may not exist when the project is freshly created). `src/main/resources` is handled by the **Maven Resources Plugin** in the `process-resources` phase; `src/test/resources` is handled in `process-test-resources`. The Compiler Plugin is not the plugin responsible for copying resources.

If you want to use a non-standard layout, you can configure `<build><sourceDirectory>` and `<testSourceDirectory>`, but for beginners it is best to keep the defaults: customizing source roots easily causes issues with IDEs, other plugins, or CI.

### 4.2. Class files can persist across builds

After `mvn compile`, you typically have:

```text
target/classes/com/example/demo/App.class
```

After `mvn test-compile`, you typically also have:

```text
target/test-classes/com/example/demo/AppTest.class
```

However, if you previously ran `mvn test` and then run `mvn compile` again without `clean`, the `target/test-classes` directory **may still remain from the previous run**. **The existence of old files does not prove that the latest command compiled the tests.** When verifying the behavior of individual phases, start with `mvn clean ...`.

### 4.3. Test dependencies do not automatically become production dependencies

POM:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

This declaration states that JUnit Jupiter is used for the **test classpath**, not the main compile classpath or the default runtime dependencies of the production JAR.

If the same library is declared with `compile` scope, the application compile classpath can see it too; however, that is not the recommended approach for a test framework used only in `src/test/java`.

A Maven Plugin can have its own dependencies and its own classloader; do not confuse JUnit being visible to `testCompile` with the Surefire plugin "becoming an app dependency." JUnit is declared in **project dependencies**, whereas Surefire is a **build plugin**.

## 5. Configuring the Java version: release, source, target, and JDK

### 5.1. Prefer `maven.compiler.release`

When using JDK 9+, `javac` supports `--release N` to enforce simultaneously:
- language rules matching Java release N;
- the corresponding class file version;
- the public **Java SE API** set of release N.

Concise POM configuration:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

With Maven Compiler Plugin 3.13.0 and JDK 17+, this is the clear choice for both main sources and the default test configuration when no separate override is specified.

You can also configure it directly in the plugin:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
```

This is a **plugin snippet inside `<build><plugins>`**, not a complete POM. The runnable example in Section 8 uses a **property** and declares the plugin version only once; it intentionally avoids declaring two conflicting release values.

### 5.2. Why source/target alone may not be enough

The two older properties:

```xml
<properties>
    <maven.compiler.source>17</maven.compiler.source>
    <maven.compiler.target>17</maven.compiler.target>
</properties>
```

mean:
- `source`: controls the accepted Java syntax version.
- `target`: controls the output bytecode version.

However, setting `source`/`target` alone **does not necessarily restrict you from calling APIs from a newer JDK**. For example, if you build on JDK 21 while targeting 17, `source`/`target` 17 still risks using APIs that only exist in 21, leading to runtime errors on Java 17. `--release 17` helps the compiler check APIs against Java 17.

Therefore, for modern Java projects, **prefer `release`** and test on the actual supported runtime. Do not automatically set both `release` and `source/target` to conflicting values unless there is a specific verified requirement.

### 5.3. The JDK running Maven, the compilation JDK, and the Java runtime

The commands:

```bash
mvn -version
java -version
javac -version
```

help identify which JDK Maven is using and where the `java`/`javac` commands in the terminal point. **Maven Compiler Plugin uses the compiler of the JDK running Maven by default**, but you can use **Toolchains** or compiler/fork options to switch to a different JDK.

For example, if you use `maven.compiler.release=17` while `mvn -version` shows Java 11, the Java 11 compiler cannot target release 17 without another supporting toolchain/compiler. In that case, Maven may report:

```text
error: release version 17 not supported
```

The exact error message depends on the JDK/plugin, but the common cause is that **the selected JDK is too old for the requested release**. Resolution: select JDK 17+ for Maven or configure Toolchains so the compiler uses an appropriate JDK.

**Do not interpret `release=17` as "Maven automatically downloads JDK 17."** This property only controls target compilation; it does not install a Java runtime or configure Java home.

### 5.4. The `testRelease` option for separate test configuration

The Compiler Plugin provides parameters specifically for test compilation:

| Parameter | Related user property | Meaning |
| --- | --- | --- |
| `release` | `maven.compiler.release` | General/main compiler release |
| `testRelease` | `maven.compiler.testRelease` | Release override for the test compiler |
| `source` | `maven.compiler.source` | General Java source level |
| `target` | `maven.compiler.target` | General Java bytecode target level |
| `testSource` | `maven.compiler.testSource` | Source level override for tests |
| `testTarget` | `maven.compiler.testTarget` | Target level override for tests |

An **illustrative-only** example, when the JDK/compiler supports Java 21 and the team genuinely wants test code to use newer syntax than main code:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <maven.compiler.testRelease>21</maven.compiler.testRelease>
</properties>
```

The snippet above **cannot run in an environment that only has JDK 17** if tests require release 21. It produces test bytecode that may not run on a Java 17 runtime; if used, the test JVM/toolchain must be designed accordingly. The runnable example in Section 8 **does not set a separate `testRelease`**, keeping both main and test on JDK 17 for simplicity and stability.

### 5.5. Do not rely on unintended default source/target values

Compiler Plugin 3.13.0 defaults `source` and `target` to `1.8` when unconfigured. That can lead someone using JDK 17 to think they are compiling Java 17 while the compiler is restricting language features and bytecode to Java 8. Always **declare the target release explicitly** for the project, especially in CI.

If the project uses Maven Compiler Plugin 4.x (the newer line for Maven 4), re-read the docs for that exact version: configuration and new source root mechanisms may differ. This example intentionally pins the 3.x line.

## 6. Understanding main and test classpaths

### 6.1. Compile classpath

`compiler:compile` requires Maven to resolve project dependencies in the `compile` scope. In the standard model, main compilation is provided with the JDK and appropriate dependencies for the compile classpath (such as `compile` and `provided` dependencies per Maven rules).

Main sources cannot see libraries **scoped only to `test`**. If `src/main/java/com/example/Foo.java` contains:

```java
import org.junit.jupiter.api.Test;
```

while JUnit is only declared with `scope=test`, Maven may report:

```text
package org.junit.jupiter.api does not exist
```

That is not a Compiler Plugin bug; it happens because a test-only library is being used in the wrong location. Place `@Test` and test assertions in `src/test/java`.

### 6.2. Test compile classpath

`compiler:testCompile` requires dependency resolution scope `test`. It needs:
- compiled classes from `src/main/java`;
- dependencies required to compile tests, such as the JUnit Jupiter API;
- other libraries allowed in the test classpath according to Maven scopes.

Thus, tests can write `import com.example.compilerlab.Calculator;` and `import org.junit.jupiter.api.Test;`. If the JUnit dependency is removed, the test file is still in the right `src/test/java` directory, but compilation fails due to missing `Test`/`Assertions` symbols.

### 6.3. Test compilation and test execution occur in two separate stages

Observed sequence:

```text
mvn clean compile
  -> compiles main source
  -> target/classes/Calculator.class

mvn clean test-compile
  -> compiles main source
  -> compiles test source
  -> target/classes/Calculator.class
  -> target/test-classes/CalculatorTest.class
  -> tests not yet run

mvn clean test
  -> compiles main source
  -> compiles test source
  -> Surefire executes tests
  -> target/surefire-reports/...
```

`target/test-classes` contains **test bytecode**, not proof that tests PASSED. Similarly, `BUILD SUCCESS` after `mvn test-compile` only tells you that the test sources compiled, not that the test logic is correct.

### 6.4. Test classes are not automatically included in the main JAR

`mvn package` with `packaging=jar` builds the main JAR from the main build output. It **does not by default put `target/test-classes` into the production JAR**. If you need to publish test utilities separately, Maven has a dedicated test-JAR mechanism, which is outside the purpose of the two compiler goals.

This maintains the boundary between production code and test frameworks/dependencies. An application should not depend on test classes that merely happen to exist in a local target folder.

## 7. Direct goal invocation vs. running a phase: when is each appropriate?

### 7.1. Lifecycle phases are the standard approach

For daily builds, use lifecycle phases:

```bash
mvn clean compile
mvn clean test-compile
mvn clean test
mvn clean verify
```

- `clean` belongs to the clean lifecycle and deletes previous build output; the subsequent phases belong to the default lifecycle.
- `compile` runs all steps required before main compilation in the lifecycle.
- `test-compile` additionally runs test resource processing and test compilation.
- `test` additionally runs test execution when an appropriate plugin is configured or bound by default.
- `verify` is typically used to run related quality checks and verify the built package.

Do not chain multiple sequential phases like `mvn compile test-compile test` unless you know why it is needed: Maven automatically runs preceding phases when you invoke a later phase, so `mvn test` alone is usually sufficient.

### 7.2. Direct goal invocation is useful for debugging

For example:

```bash
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:testCompile
```

This forces a specific goal to run, which is useful for diagnosing compiler parameters or the goal descriptor. However:
- calling `testCompile` directly **does not mean Maven automatically runs `compile` beforehand**;
- generated sources or filtered resources from earlier phases may not exist yet;
- output may rely on state already present in `target` from a previous build.

Therefore, for a clean build, use `mvn clean test-compile` to test the entire pipeline up to test compilation. If you only want the `testCompile` goal alone after already running `mvn compile`, you can invoke the goal directly while remaining aware of the existing inputs.

### 7.3. How to inspect the official metadata of both goals

Use the Maven Help Plugin:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=compile -Ddetail=true
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=testCompile -Ddetail=true
```

For `compile`, look for default phase `compile`, resolution scope `compile`, and `outputDirectory` mapped from `project.build.outputDirectory`. For `testCompile`, look for default phase `test-compile`, resolution scope `test`, and `outputDirectory` mapped from `project.build.testOutputDirectory`.

**The Help Plugin only describes the goal; it does not execute the described goal.** Do not treat a "goal is thread-safe" line as certification that every plugin in the build is safe for parallel reactor execution.

## 8. Runnable example: Maven 3.9 + Java 17 + JUnit 5

This example set is intentionally small so you can inspect **two source directories**, **two output directories**, the lifecycle phases, and test execution behavior. The project consists of one main class and one JUnit 5 test class. All required files are provided in full.

### 8.1. Directory structure

```text
compiler-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/compilerlab/Calculator.java
    └── test/
        └── java/
            └── com/example/compilerlab/CalculatorTest.java
```

Environment requirements: Maven 3.9.x, JDK 17+, and repository connectivity to download the plugins/JUnit on the first run. If the project uses Maven Wrapper, replace `mvn` with `./mvnw` or `mvnw.cmd` depending on your environment.

### 8.2. Complete `pom.xml` file

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>compiler-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

POM breakdown:

1. `packaging=jar` uses Maven's default lifecycle mapping to compile, testCompile, test, and package.
2. `maven.compiler.release=17` specifies the target Java release for standard compilation, avoiding reliance on default `source/target`.
3. `junit-jupiter:5.11.4` has `scope=test` only: the `Calculator` class does not depend on JUnit, while `CalculatorTest` can import JUnit.
4. `maven-compiler-plugin:3.13.0` has a pinned version. **There is no need to manually add `<execution>` blocks to bind `compile`/`testCompile` to the default JAR lifecycle.**
5. `maven-surefire-plugin:3.5.2` is pinned to run JUnit 5 tests when reaching the `test` phase. Surefire is a different plugin from the compiler; do not attribute test execution to the `testCompile` goal.

### 8.3. File `src/main/java/com/example/compilerlab/Calculator.java`

```java
package com.example.compilerlab;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }

    public static void main(String[] args) {
        System.out.println("2 + 3 = " + add(2, 3));
    }
}
```

This is a **complete Java class** with `main(String[] args)`. After `compiler:compile`, the bytecode class is placed at `target/classes/com/example/compilerlab/Calculator.class` under the default layout.

### 8.4. File `src/test/java/com/example/compilerlab/CalculatorTest.java`

```java
package com.example.compilerlab;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class CalculatorTest {
    @Test
    void addsPositiveNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void supportsNegativeNumbers() {
        assertEquals(1, Calculator.add(4, -3));
    }
}
```

This test class:
- resides in `src/test/java` so `compiler:testCompile` compiles it;
- uses JUnit Jupiter `@Test` and `assertEquals` from the test-scoped dependency;
- calls `Calculator.add` from the main code;
- has two independent test methods, both matching the `add` implementation;
- uses the name `CalculatorTest` matching Surefire's standard test discovery pattern; JUnit Jupiter can run package-private test methods.

There is no `main()` method in `CalculatorTest` because the test runner orchestrates invoking `@Test`. **JUnit `@Test` is metadata for running tests, not a Java instruction that auto-executes during compilation.**

### 8.5. Step 1: check JDK and Maven

Open a terminal in the `compiler-lab` directory:

```bash
mvn -version
java -version
javac -version
```

Java 17+ is required for the Compiler Plugin to produce `--release 17` code, unless you explicitly use another suitable toolchain. If the terminal uses JDK 11, adjust the JDK running Maven or the toolchain before concluding that the POM has an error.

### 8.6. Step 2: compile main code only

```bash
mvn clean compile
```

After `BUILD SUCCESS`, you should expect:

```text
target/classes/com/example/compilerlab/Calculator.class
```

After a successful `clean`, `target/test-classes/com/example/compilerlab/CalculatorTest.class` **has not yet been generated by `compiler:testCompile`**, because the lifecycle only reached `compile`. This is a direct way to observe the boundary of the `compiler:compile` goal.

Run the compiled program:

```bash
java -cp target/classes com.example.compilerlab.Calculator
```

**Exact stdout of the last Java command**:

```text
2 + 3 = 5
```

Do not treat Maven build logs as fixed stdout; logs vary depending on Maven, JDK, repository, and cache.

### 8.7. Step 3: compile tests without running them

```bash
mvn clean test-compile
```

After success, both class files exist:

```text
target/classes/com/example/compilerlab/Calculator.class
target/test-classes/com/example/compilerlab/CalculatorTest.class
```

The `test-compile` command runs preceding phases, including `compiler:compile`, and then `compiler:testCompile`. It requires the JUnit test dependency to compile `CalculatorTest.java`.

**However, the two test methods have not been invoked by Surefire**, because the lifecycle has not reached the `test` phase. Do not interpret `BUILD SUCCESS` here as "2 tests passed"; it only confirms that compilation and prior phases succeeded.

### 8.8. Step 4: run unit tests

```bash
mvn clean test
```

The command runs full main compilation, test compilation, and **Surefire execution** in the `test` phase. For this sample project, Surefire is expected to discover **2 tests**, with both passing. Reports are typically located in:

```text
target/surefire-reports/
```

Sample test report count summary (not the exact full Maven stdout):

```text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
```

Depending on the version and verbosity mode, the console log may also print the class name, plugin version, elapsed time, and environment details. If the build fails here, distinguish between a **Java compilation error**, a **missing test dependency error**, and an **assertion failure when Surefire runs**.

### 8.9. Step 5: package the JAR and run the main class

```bash
mvn clean package
```

After success, the main JAR is typically located at:

```text
target/compiler-lab-1.0.0.jar
```

Since the demo has no runtime dependencies outside the JDK, you can run:

```bash
java -cp target/compiler-lab-1.0.0.jar com.example.compilerlab.Calculator
```

Stdout:

```text
2 + 3 = 5
```

**Do not confuse `java -cp jar mainClass` with `java -jar jar`.** The example does not declare `Main-Class` in the manifest, so `java -jar target/compiler-lab-1.0.0.jar` may report that there is no main manifest attribute; that is not a `compiler:compile` or `compiler:testCompile` error.

**JUnit test classes are not packaged into the main JAR by default.** To inspect the JAR contents, you can run:

```bash
jar tf target/compiler-lab-1.0.0.jar
```

You will see the main class, metadata, and manifest, but you should not expect to see `CalculatorTest.class`. If you want an executable JAR via `java -jar`, you need separate `jar` plugin/manifest configuration, which is outside the scope of the Compiler Plugin.

## 9. When skipping tests: two completely different flags

Many people confuse `-DskipTests` with `-Dmaven.test.skip=true`. These two flags cause different behaviors in the standard lifecycle:

### 9.1. `-DskipTests`: skips running tests, still compiles tests

```bash
mvn -DskipTests clean package
```

With the sample configuration and Surefire 3.5.2:
- `compiler:compile` still compiles main sources.
- `compiler:testCompile` still compiles test sources.
- Surefire **skips executing** the tests.
- The product JAR is still packaged.

Therefore, after a successful `clean`, you will still see `CalculatorTest.class` in `target/test-classes`, but there is no evidence that the two assertions were executed during this build.

### 9.2. `-Dmaven.test.skip=true`: skips test compilation as well

```bash
mvn -Dmaven.test.skip=true clean package
```

The `maven.test.skip` property is recognized by **Maven Compiler Plugin, Surefire, and Failsafe** per Maven documentation. In the example:
- main code is still compiled;
- **test compilation is skipped**;
- test execution also does not occur;
- after `clean`, `CalculatorTest.class` is typically not generated in `target/test-classes`.

Thus, the two flags are not equivalent. `-Dmaven.test.skip=true` can hide compilation errors in test sources; only use it when you intentionally accept skipping test code verification.

### 9.3. Decision table

| Command | Compile main | Compile test | Run tests |
| --- | --- | --- | --- |
| `mvn clean compile` | Yes | No | No |
| `mvn clean test-compile` | Yes | Yes | No |
| `mvn clean test` | Yes | Yes | Yes |
| `mvn -DskipTests clean package` | Yes | Yes | No |
| `mvn -Dmaven.test.skip=true clean package` | Yes | No | No |

This table applies to a **standard Maven 3 JAR project** with default compiler/Surefire bindings as shown in the example. If a POM has custom plugin executions or other plugins also performing testing, check the effective POM to determine every step that is actually skipped.

## 10. Compiler configuration and advanced scenarios

### 10.1. Shared configuration and execution-specific configuration

When needed, you can configure the plugin once:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
                <showWarnings>true</showWarnings>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is an **illustrative POM snippet**, not a standalone file. It applies plugin-level configuration to the corresponding goals/executions. `showWarnings` displays compiler warnings; it does not automatically turn warnings into errors unless an appropriate fail-on-warning setting is enabled.

If main and test need different settings, the Compiler Plugin supports several `test...` parameters such as `testRelease` or `testSource`, as well as per-execution `<configuration>`. However, **you do not need to manually add two executions for `compile` and `testCompile`** in a default JAR project: the lifecycle already defines those bindings, and adding improper executions can cause goals to run twice.

### 10.2. Annotation processing is not Surefire

The Maven Compiler Plugin can invoke annotation processors during `compile`/`testCompile`, such as frameworks that generate Java sources. However, annotation processing:
- occurs during **compilation**, not test execution;
- has `annotationProcessorPaths` and related configuration parameters;
- can produce generated sources; you should not manually copy generated files into `src/main/java` and edit them directly;
- depends on the JDK/plugin version and processor discovery policies.

When encountering `cannot find symbol` for a class expected to be generated by an annotation processor, in addition to dependencies, check compiler annotation processing, generated-sources output, JDK version, and module path. Newer JDKs may change default discovery/processing behavior; configure processors explicitly per the plugin documentation.

### 10.3. Modular Java and module path

With Java 9+, if a project has `module-info.java`, the Compiler Plugin may use the **module path** instead of the classpath depending on conditions and configuration. That adds a layer of complexity beyond simply distinguishing main and test goals. JUnit test compilation for Java modules may require module patching/opens configuration depending on the case.

The example in Section 8 **does not include `module-info.java`**, keeping the classic Java classpath layout. When upgrading to JPMS, check the Compiler/Surefire documentation for the exact versions rather than assuming classpath examples apply verbatim.

### 10.4. Incremental compilation and why `clean` is still needed when in doubt

Compiler Plugin 3.13.0 includes incremental compilation configuration. It can inspect changes in sources and dependencies to decide what to recompile. This speeds up builds, but can be confusing when you modify configuration:
- class files remaining in `target` may be from an earlier build;
- dependency classpath changes can trigger recompilation;
- simply checking whether a file exists does not prove which sources compiled in the current invocation.

When diagnosing reproducible errors, run `mvn clean test-compile` or `mvn clean test` to start from a clean state. Disabling incremental compilation indiscriminately is not recommended because it risks leaving stale class references out of sync when sources change.

### 10.5. Compiler Plugin vs. other plugins: responsibility boundaries

| Task | Typical plugin/goal | Is it a default Compiler Plugin responsibility? |
| --- | --- | --- |
| Copy/filter main resources | Resources Plugin: `resources:resources` | No |
| Copy/filter test resources | Resources Plugin: `resources:testResources` | No |
| Compile main Java | Compiler Plugin: `compiler:compile` | Yes |
| Compile test Java | Compiler Plugin: `compiler:testCompile` | Yes |
| Run unit tests | Surefire Plugin: `surefire:test` | No |
| Run integration tests | Failsafe Plugin (if configured) | No |
| Create JAR | JAR Plugin: `jar:jar` | No |
| Check quality gates or deploy | Respective plugins | No |

**Do not use `compiler:testCompile` as a way to run integration tests.** This goal only compiles Java test sources. The integration test lifecycle, process startup/cleanup, Failsafe, and `verify` are separate mechanisms requiring their own configuration.

## 11. Common errors and troubleshooting guide

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `release version 17 not supported` | Compiler/JDK is too old | Check `mvn -version`, toolchain |
| `invalid target release: 17` | Compilation JDK does not support target | Select JDK 17+ or an appropriate toolchain |
| `Source option 5 is no longer supported` | Plugin/default source level is too old or unconfigured | Pin Compiler Plugin, set `maven.compiler.release` |
| `package org.junit.jupiter.api does not exist` in `src/test/java` | Missing JUnit or wrong scope/dependency resolution | Check JUnit test dependency and `dependency:tree` |
| Same JUnit error, but in `src/main/java` | JUnit test API imported in the wrong directory | Move test code to `src/test/java` |
| `cannot find symbol Calculator` in tests | Main not compiled yet, wrong package/path, main compile failed | Run `mvn clean test-compile` and inspect `target/classes` |
| `mvn test-compile` reports BUILD SUCCESS but broken assertion is undetected | Tests have not run | Run `mvn test` |
| Surefire reports `Tests run: 0` despite having a Java test class | Wrong filename/test discovery/JUnit engine, or skipped | Check `*Test` naming, JUnit version, Surefire |
| `-DskipTests` passed, yet `CalculatorTest.class` still exists | Expected: only test execution is skipped | Use `-Dmaven.test.skip=true` if you truly want to skip test compilation |
| Direct compiler goal cannot find resources | Lifecycle phase producing resources did not run | Run `mvn compile` or `mvn test-compile` |
| New class does not appear after running Maven | Source in wrong root, exclude filter, stale state | Check paths, use `-X` if needed, run `clean` |
| `java -jar` reports missing Main-Class | JAR manifest is not configured | Use `java -cp ... mainClass` or configure the JAR Plugin |
| Java runs old class despite updated source | Wrong classpath/target or stale artifact | Clean, verify the right module and path |
| `UnsupportedClassVersionError` at runtime | Java runtime is older than compiled bytecode | Check runtime `java -version`, `javap -verbose` |
| Main compile uses a test dependency | Source/dependency declared in wrong scope | Separate code and libraries by main/test |
| `testCompile` uses an unexpected JDK version | Maven Toolchains, fork/`compilerId` | Check effective POM, toolchains, Maven log |
| Builds locally on dev machine but fails in CI | Different JDK, plugin version, profile, repository | Pin versions, compare `mvn -version` and effective POM |

### 11.1. Ordered inspection workflow

1. **Identify the command being run:** `mvn compile`, `mvn test-compile`, `mvn test`, or a direct goal invocation?
2. **Check the environment:** `mvn -version`, JDK/toolchain, `java -version`, and `javac -version`.
3. **Inspect the effective POM:** run `mvn help:effective-pom` to inspect Compiler Plugin version, `release`, source directories, and plugin executions.
4. **Inspect dependencies:** run `mvn dependency:tree` to verify test libraries/versions in the graph.
5. **Run a clean build:** `mvn clean compile` or `mvn clean test-compile`; avoid using stale bytecode as proof.
6. **Inspect the bytecode:** locate files in `target/classes` and `target/test-classes`, or run `javap -verbose` to check the classfile major version (Java 17 is **61**).
7. **Actually run the tests:** `mvn test`; open Surefire reports instead of relying on test compilation alone.
8. **Investigate deeply when needed:** use `-e` or `-X`, read the log/plugin descriptor for the exact version, and avoid sharing tokens/credentials in logs.

### 11.2. Self-check commands for goals and compiler version

```bash
mvn -version
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=compile -Ddetail=true
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0" -Dgoal=testCompile -Ddetail=true
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

Questions to answer from the output:
- Which **default phase** do `compile` and `testCompile` have?
- How do they differ in **requires dependency resolution scope**?
- Which Maven property supplies the `outputDirectory` for each goal?
- Is any plugin execution causing a goal to run an extra time?
- Does the executing Compiler Plugin version match the documented version?

## 12. Self-assessment exercises

**Exercise 1 — predict the phase:** A project has `src/main/java` and `src/test/java`. Running `mvn clean compile` generates bytecode for which group? Answer: **main**; tests are not compiled in the default lifecycle up to `compile`.

**Exercise 2 — distinguish compiling vs. running:** Run `mvn clean test-compile`; a JUnit assertion is wrong, yet the Java test source is valid. Is the command guaranteed to fail? **Not necessarily**; the assertion has not been executed. Run `mvn test` to execute tests.

**Exercise 3 — dependency scopes:** Why can `src/test/java` import JUnit while `src/main/java` cannot when JUnit has `scope=test`? Because `compiler:testCompile` uses the **test classpath**, whereas `compiler:compile` uses the **compile classpath**.

**Exercise 4 — skipping:** Which flag typically still compiles tests without running them: `-DskipTests` or `-Dmaven.test.skip=true`? Answer: **`-DskipTests`**.

**Exercise 5 — source/target/release:** If compiling on JDK 21 and releasing for Java 17, why is `--release 17` safer than just `-source 17 -target 17`? Because it also enforces using only the **Java SE API of release 17**.

**Exercise 6 — target higher than JDK:** Maven runs with JDK 11, while the POM requests `release=17`. Can this be fixed simply by switching to `maven.compiler.target=17`? **No**; a JDK 17+ compiler (or matching toolchain) is required.

**Exercise 7 — bytecode:** After `mvn clean test-compile`, where are main class files located by default? **`target/classes`**. Test classes? **`target/test-classes`**. Are both automatically placed in the main JAR? **No**.

**Exercise 8 — invoking goals:** Does `mvn compiler:testCompile` by default run all phases up to `test-compile`? **No**; that is a direct goal invocation. Use `mvn test-compile` if you need the full lifecycle pipeline.

**Exercise 9 — separate test release:** Why is `maven.compiler.testRelease=21` unsuitable if all CI runners only have Java 17? The compiler cannot produce release 21 test bytecode, and a Java 17 test JVM cannot execute Java 21 classfiles.

**Exercise 10 — hands-on:** Using the code in Section 8, temporarily change `assertEquals(5, Calculator.add(2, 3))` to `assertEquals(6, Calculator.add(2, 3))`. Compare `mvn clean test-compile` with `mvn test`, then restore the correct assertion. You will see that **successful compilation does not mean test logic passes**.

## 13. Checklist before pushing compiler changes to CI

- [ ] Compiler Plugin version is explicitly pinned in the POM or parent `pluginManagement`.
- [ ] Target Java release is declared explicitly, preferring `maven.compiler.release`.
- [ ] CI JDK/compiler and test JVM match the generated bytecode version.
- [ ] Main and test sources reside in `src/main/java` and `src/test/java` or intentionally configured source roots.
- [ ] Test dependencies like JUnit have `scope=test`.
- [ ] Team understands how `compile` differs from `test-compile` and `test`.
- [ ] No redundant plugin executions duplicating lifecycle defaults unless needed.
- [ ] CI runs a phase that actually executes tests, not stopping at `test-compile` for a quality gate.
- [ ] `-Dmaven.test.skip=true` is not abused to mask test compilation failures.
- [ ] Generated resources/sources and annotation processing are verified if used by the project.
- [ ] Clean builds and Surefire reports are used when debugging.
- [ ] Released artifacts are verified not to accidentally contain test classes or test-only dependencies.

**Conclusion:** `compiler:compile` compiles **main source code** in the `compile` phase, while `compiler:testCompile` compiles **test source code** in the `test-compile` phase with the test classpath. Both belong to the Maven Compiler Plugin, yet differ in responsibility, dependency resolution scope, and output directories. **To verify whether tests PASS, you must run the `test` phase with an appropriate test runner**, not merely compile the tests.

### Official Apache Maven Documentation

- [Maven Compiler Plugin 3.13.0 — compiler:compile](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.13.0/compile-mojo.html)
- [Maven Compiler Plugin 3.13.0 — compiler:testCompile](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.13.0/testCompile-mojo.html)
- [Maven Compiler Plugin — Setting the --release of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Maven Compiler Plugin — Compiling Sources Using A Different JDK](https://maven.apache.org/plugins/maven-compiler-plugin/examples/compile-using-different-jdk.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Surefire Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html)
- [Maven Help Plugin — help:describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html)
- [Maven POM Reference — build/plugins/dependencies](https://maven.apache.org/pom.html)
