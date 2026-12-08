# Maven: Registering Additional Sources with the Right Plugin

> **Build Tool Maven · Resources and Code Generation**  
> Focus: adding **source roots** beyond `src/main/java` and `src/test/java` using the **MojoHaus Build Helper Maven Plugin**, distinguishing Java sources from resources, and ensuring generated code is compiled in the right phase.

## 1. Real-world problem: Java files exist, yet Maven does not compile them

A standard Java Maven project typically lays out:

```text
src/main/java/       application Java code
src/main/resources/  runtime resources
src/test/java/       test Java code
src/test/resources/  test resources
```

This is the **default convention**, not the entirety of locations Maven can compile. Occasionally a project also has:

- Shared Java code located in `src/additional/java`.
- Java code generated from schemas, API specifications, or models under `target/generated-sources/...`.
- Dedicated test helper code in `src/additional-test/java`.
- Source code produced by another tool during `generate-sources` or `generate-test-sources`.

If those directories contain `.java` files yet are **not registered as compile source roots or test compile source roots**, the Maven Compiler Plugin may **ignore them**. Typical outcomes are `package ... does not exist`, `cannot find symbol`, or **a build that succeeds while helper/test classes are never compiled**.

The solution in Maven 3.x is **registering directories of the right type into the build model**, rather than recklessly copying Java sources into `src/main/java` or dangerously replacing `<sourceDirectory>`.

**Representative plugin:** `org.codehaus.mojo:build-helper-maven-plugin`, featuring:

- `build-helper:add-source`: adds source roots for **main code**.
- `build-helper:add-test-source`: adds source roots for **test code**.
- `build-helper:add-resource`: adds **resource** directories for main code.
- `build-helper:add-test-resource`: adds **test resource** directories.

This lesson uses **Build Helper Maven Plugin 3.6.2**, **Maven Compiler Plugin 3.14.1**, **Maven 3.x**, and **JDK 17+**. Subsequent sections clarify the difference between **registering a directory** and **actually generating files**, as well as how to choose phases so the compiler never runs too early.

### Learning objectives

1. Understand compile source roots and test source roots, and why Java files in an arbitrary folder are not compiled automatically by Maven.
2. Choose properly among `add-source`, `add-test-source`, `add-resource`, and `add-test-resource`.
3. Write a complete POM that adds multiple Java directories **without losing the default roots**.
4. Compile and run a Java 17 project with a main class in the default root and a helper class in an additional source directory.
5. Add an extra test source directory, verify `.class` generation, and run a smoke check.
6. Connect code generation to the `generate-sources` → `compile` lifecycle and avoid duplicating roots already registered by a code generator.
7. Diagnose wrong paths, wrong phase bindings, wrong modules, stale compilations, or IDEs not recognizing directories.

## 2. What exactly is a source root?

A **source root** is the directory path that build tools treat as the base of the Java package tree.

For example:

```text
src/additional/java/
└── com/
    └── example/
        └── shared/
            └── Greeter.java
```

When the source root is `src/additional/java`, the class:

```java
package com.example.shared;
```

sits at the exact relative path:

```text
com/example/shared/Greeter.java
```

Similarly, `src/main/java` is the default source root; therefore, the file:

```text
src/main/java/com/example/app/Main.java
```

has package `com.example.app`.

**What must be registered is `src/additional/java`, not `Greeter.java`, and not `com/example/shared` inside it.** Pointing to the wrong directory level can keep the compiler from finding the class or misalign source packages.

In Maven, compile roots are typically represented via `project.compileSourceRoots`, and test roots via `project.testCompileSourceRoots`. The Maven Compiler Plugin uses these source roots to determine **which sources to compile**. Its documentation describes the `compileSourceRoots` parameter as defaulting from `${project.compileSourceRoots}`.

### 2.1. A source root is not a classpath dependency

Registering `src/additional/java` causes `.java` files inside that folder to be compiled into the **same module**. It **does not**:

- Create a separate Maven artifact with its own `groupId:artifactId:version`.
- Pull dependencies automatically from another module.
- Resolve missing JARs on the classpath.
- Publish source files automatically as a source JAR.
- Change the runtime version or Java target.

If you want to use a class located in **another Maven module**, the proper mechanism is usually declaring a `<dependency>` on that module; **do not** register a sibling module's source directory as a root of the current module. Cross-module source inclusion blurs architectural boundaries and creates fragile builds.

### 2.2. A source root is not a resource root

| Input | Example | Typical destination | Appropriate declaration |
| --- | --- | --- | --- |
| Main Java source | `Greeter.java` | `target/classes/*.class` by package | `build-helper:add-source` |
| Test Java source | `SourceRootCheck.java` | `target/test-classes/*.class` | `build-helper:add-test-source` |
| Main resource | `messages.properties` | Copied into `target/classes` | `<resources>` or `build-helper:add-resource` |
| Test resource | `test-data.json` | Copied into `target/test-classes` | `<testResources>` or `build-helper:add-test-resource` |
| Generated main Java source | `target/generated-sources/api/.../*.java` | Compiled into main classes | Generator + source-root registration **if needed** |
| Generated test Java source | `target/generated-test-sources/.../*.java` | Compiled into test classes via `testCompile` | Generator + test-source registration **if needed** |
| Other JAR artifact | `shared-lib-1.0.jar` | Classpath via dependency resolution | `<dependencies>` |

Never use `add-resource` to "compile" `.java` files. Resource goals only make Maven aware of **directories to copy/filter**, never turning them into compile source roots.

## 3. The right plugin: `build-helper-maven-plugin`

Official MojoHaus documentation describes these plugin goals:

| Goal | Purpose | Default phase when executed |
| --- | --- | --- |
| `build-helper:add-source` | Adds main source directories | `generate-sources` |
| `build-helper:add-test-source` | Adds test source directories | `generate-test-sources` |
| `build-helper:add-resource` | Adds main resources | `generate-resources` |
| `build-helper:add-test-resource` | Adds test resources | `generate-test-resources` |

These goals **modify the build model**; they are not code generators. The plugin does not know what Java classes to generate just because you configure `<sources>`.

Per the official goal pages for version **3.6.2**:

- `add-source` expects a `<sources>` configuration containing `<source>` elements.
- `add-test-source` also uses `<sources>`.
- Both goals support parallel builds and are marked thread-safe.
- Parameters `skipAddSourceIfMissing`/`skipAddTestSourceIfMissing` (default `false`) allow skipping **registration** of a directory if it does not yet exist when the phase runs. Do not enable skipping for **mandatory** source roots that a generator ought to produce.

### 3.1. Minimal `add-source` configuration

This **fragment** goes inside `<build><plugins>` of the POM:

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>build-helper-maven-plugin</artifactId>
    <version>3.6.2</version>

    <executions>
        <execution>
            <id>register-main-source-roots</id>
            <phase>generate-sources</phase>
            <goals>
                <goal>add-source</goal>
            </goals>
            <configuration>
                <sources>
                    <source>${project.basedir}/src/additional/java</source>
                </sources>
            </configuration>
        </execution>
    </executions>
</plugin>
```

Explanation:

1. `<phase>generate-sources</phase>` runs **before** `compile`.
2. `<goal>add-source</goal>` appends the directory to the compile roots list.
3. `${project.basedir}` is the directory containing the POM **of the module currently being built**, not a hardcoded laptop path.
4. `<sources>` can contain **multiple** `<source>` entries.
5. Execution `<id>` distinguishes it from other executions; the ID name is a project convention, not a goal name.

In a normal project, **you do not need to re-add** `src/main/java` to `<sources>`: Maven already includes the default root. The plugin appends roots without necessarily replacing existing ones.

### 3.2. Adding test sources

**Fragment** for another execution in **the same plugin**:

```xml
<execution>
    <id>register-test-source-roots</id>
    <phase>generate-test-sources</phase>
    <goals>
        <goal>add-test-source</goal>
    </goals>
    <configuration>
        <sources>
            <source>${project.basedir}/src/additional-test/java</source>
        </sources>
    </configuration>
</execution>
```

Code in `src/additional-test/java` belongs to **test compile roots**, not main compile roots. This has clear consequences:

- It can use application classes in the main output and dependencies with an appropriate test scope.
- Its output goes to `target/test-classes`.
- Test classes are not packaged into the main JAR under standard JAR packaging.
- Maven Surefire/JUnit **does not automatically run every class** in a test source root; test framework/discovery conventions still apply.

This is a key point: **registering and compiling test sources does not equate to running tests**.

### 3.3. Adding multiple sources in one execution

```xml
<sources>
    <source>${project.basedir}/src/additional/java</source>
    <source>${project.build.directory}/generated-sources/custom-api</source>
    <source>${project.build.directory}/generated-sources/custom-model</source>
</sources>
```

Directories under `target/generated-sources` suit **automatically generated files**, whereas `src/additional/java` suits **repository-managed code**. Never point a source root at the **entire `target/` directory**: it also contains compiled classes, reports, temporary outputs, and non-source artifacts.

A huge directory holding multiple languages, resources, and non-module code can cause the compiler to scan unintended files or create unwanted dependencies. Keep roots **narrow, explicit, and stable**.

## 4. Complete Java 17 example: adding main and test source roots

We will create a project with:

- `Main.java` in the **default** `src/main/java`.
- `Greeter.java` in `src/additional/java`, **visible to the compiler only after `add-source`**.
- `SourceRootCheck.java` in `src/additional-test/java`, **visible to the test compiler only after `add-test-source`**.

No third-party libraries are needed for the code. Build Helper Maven Plugin and Compiler Plugin are **build plugins** Maven downloads as needed; the Java code uses only the JDK and the project's own classes.

### 4.1. Directory structure

```text
extra-source-roots-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/
    │           └── example/
    │               └── app/
    │                   └── Main.java
    ├── additional/
    │   └── java/
    │       └── com/
    │           └── example/
    │               └── shared/
    │                   └── Greeter.java
    └── additional-test/
        └── java/
            └── com/
                └── example/
                    └── check/
                        └── SourceRootCheck.java
```

The directory names `additional` and `additional-test` **are not mandatory Maven conventions**; they are chosen to make clear why explicit registration is required. You can rename them as long as you update the source paths in the POM accordingly.

### 4.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>extra-source-roots-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>build-helper-maven-plugin</artifactId>
                <version>3.6.2</version>

                <executions>
                    <execution>
                        <id>register-main-source-roots</id>
                        <phase>generate-sources</phase>
                        <goals>
                            <goal>add-source</goal>
                        </goals>
                        <configuration>
                            <sources>
                                <source>${project.basedir}/src/additional/java</source>
                            </sources>
                        </configuration>
                    </execution>

                    <execution>
                        <id>register-test-source-roots</id>
                        <phase>generate-test-sources</phase>
                        <goals>
                            <goal>add-test-source</goal>
                        </goals>
                        <configuration>
                            <sources>
                                <source>${project.basedir}/src/additional-test/java</source>
                            </sources>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**This is a complete Maven POM**, not a fragment. Every plugin has explicit coordinates and versions. The two executions of Build Helper Plugin register two kinds of roots in **two different phases**. They do not compile anything themselves; Maven Compiler Plugin consumes the registered roots when `compile` and `test-compile` run.

**Why is Maven Compiler Plugin listed before Build Helper Plugin?** Because they execute in **different phases** in this example. `generate-sources` always precedes `compile`; `generate-test-sources` precedes `test-compile`. Plugin declaration order does not cause the compiler to run ahead of an earlier lifecycle phase. If multiple executions share the **same phase**, declaration/execution ordering must be considered separately.

### 4.3. File `src/additional/java/com/example/shared/Greeter.java`

```java
package com.example.shared;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

The file's package matches `com/example/shared`, measured from the **new root** `src/additional/java`. It has no imports outside the JDK. The compiler outputs the class to:

```text
target/classes/com/example/shared/Greeter.class
```

**Not** `target/additional/classes`, because this extra root is still **source belonging to the same main Maven module**.

### 4.4. File `src/main/java/com/example/app/Main.java`

```java
package com.example.app;

import com.example.shared.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet("Maven"));
    }
}
```

The `Main` class sits in the default source root, yet imports `Greeter` from the additional root. If you remove the `add-source` execution from the POM and run a **clean compile**, you will see errors like:

```text
package com.example.shared does not exist
cannot find symbol: variable Greeter
```

These lines are only **symptom samples**, not a verbatim full `javac` log. The cause is that the compiler was not informed about the additional source root, not necessarily that the class's `package` declaration is wrong.

### 4.5. File `src/additional-test/java/com/example/check/SourceRootCheck.java`

```java
package com.example.check;

import com.example.shared.Greeter;

public final class SourceRootCheck {
    private SourceRootCheck() {
    }

    public static void main(String[] args) {
        String actual = Greeter.greet("Maven");
        if (!"Hello, Maven!".equals(actual)) {
            throw new AssertionError("Unexpected greeting: " + actual);
        }
        System.out.println("Test source root OK");
    }
}
```

This is a **Java smoke-check class with a `main` method**, **not a JUnit test**. Its purpose is to prove that the extra test source directory is **compiled** by `compiler:testCompile` and can then be executed independently to verify. Maven Surefire will not automatically discover and run this class because it does not follow test framework discovery conventions.

This layout verifies two things independently:

- `Main` uses `Greeter` from the extra main compile root.
- `SourceRootCheck` in the extra test compile root also uses `Greeter` from the main output.

### 4.6. Step-by-step build

From `extra-source-roots-demo`:

```bash
java -version
javac -version
mvn -version
mvn clean test-compile
```

**Key phases in sequence:**

```text
generate-sources
    -> build-helper:add-source
compile
    -> compiler:compile
generate-test-sources
    -> build-helper:add-test-source
test-compile
    -> compiler:testCompile
```

This is a simplified diagram and **does not list all phases** (`process-sources`, `process-resources`, `test`, etc.). `clean` is also a goal of the `clean` lifecycle running before the default lifecycle. The point is showing that registration happens **before the compilation that needs it**.

Inspect the generated class files:

```text
target/classes/com/example/app/Main.class
target/classes/com/example/shared/Greeter.class
target/test-classes/com/example/check/SourceRootCheck.class
```

These files are direct proof: sources outside the two default roots were included by the Maven compiler.

### 4.7. Running the application via Java CLI

Main code has no external dependencies, so it runs directly:

```bash
java -cp target/classes com.example.app.Main
```

**Exact stdout:**

```text
Hello, Maven!
```

This is stdout from `Main.main`; Maven logs from the previous step are not part of this output block.

### 4.8. Running the smoke check from the test source root

On Linux/macOS:

```bash
java -cp "target/classes:target/test-classes" com.example.check.SourceRootCheck
```

On Windows PowerShell or cmd:

```powershell
java -cp "target/classes;target/test-classes" com.example.check.SourceRootCheck
```

**Exact stdout on both platforms:**

```text
Test source root OK
```

The classpath separator is `:` on Unix and `;` on Windows. That is a **Java CLI** difference, not a syntax difference for `<sources>` in the POM.

If the Java code in `SourceRootCheck` fails, the program throws an `AssertionError` instead of printing the success line. However, because this check is **not run automatically by Surefire**, teams must invoke the command above or convert it into a real JUnit test.

### 4.9. Packaging the JAR

```bash
mvn clean package
jar tf target/extra-source-roots-demo-1.0.0.jar
```

The **main JAR** contains classes from `target/classes`, including `Main.class` and `Greeter.class`. It **does not contain** `SourceRootCheck.class` from test classes by default. To publish a test JAR, you need a separate mechanism like `maven-jar-plugin:test-jar`, which is unrelated to `add-test-source`.

The sample POM does not declare `Main-Class` in the manifest, so do not assume you can run:

```bash
java -jar target/extra-source-roots-demo-1.0.0.jar
```

Using `java -cp target/classes com.example.app.Main` is the reliable approach for this lesson.

## 5. Experimenting by removing registration to observe symptoms

To confirm it is the Build Helper Plugin making the difference, you can test on a branch or lab project:

### 5.1. Removing `add-source`

Temporarily remove the **`register-main-source-roots` execution** from the POM, keep all `.java` files intact, and run:

```bash
mvn clean compile
```

Because `Main.java` imports a class outside the default root, the compiler **cannot find `com.example.shared.Greeter`**, so the build fails. Restore the execution after the experiment.

**Do not run only `mvn compile` after removing registration**, because `target/classes` from an earlier build may still hold `Greeter.class` and mislead you. Always use `clean` to prevent stale classes from masking errors.

### 5.2. Removing `add-test-source`

Keep `add-source` and temporarily remove the **`register-test-source-roots` execution**:

```bash
mvn clean test-compile
```

Maven may still report **BUILD SUCCESS**, because the default `src/test/java` has no test code and `SourceRootCheck.java` sits outside known roots. This does not prove Maven compiled `src/additional-test/java`.

Check the file:

```text
target/test-classes/com/example/check/SourceRootCheck.class
```

It will **not exist** after `clean test-compile` without another registration mechanism. Trying to run the smoke-check class will raise `ClassNotFoundException` or a missing main class error. Afterward, restore the execution and re-run.

**Lesson:** a passing build can mean certain sources **were skipped from compilation**, not that the build saw every `.java` file in the workspace.

## 6. Coordinating with a code generator at `generate-sources`

A code-generation workflow typically has two actions:

1. **The generator creates `.java` files** into a destination under `target/generated-sources/...`.
2. The Maven Compiler Plugin **compiles those files** once that directory is known as a source root.

The Build Helper Plugin handles **step 2 (registration)**; it does not perform **step 1 (generation)**. Conceptual pipeline:

```text
validate
    |
generate-sources
    |-- [Generator Plugin] creates GeneratedApi.java
    |     in target/generated-sources/custom-api/
    |
    |-- build-helper:add-source
    |     registers target/generated-sources/custom-api/
    |
process-sources
    |
generate-resources / process-resources
    |
compile
    |-- maven-compiler-plugin compiles both:
    |      src/main/java/
    |      target/generated-sources/custom-api/
```

**Ordering within the same phase matters.** If both the generator and `build-helper:add-source` bind to `generate-sources`, verify that Maven executes the plugins in the expected order and that the folder actually exists before using `skipIfMissing`. In Maven 3, executions in a POM normally run in declaration order within a phase, after matching default bindings; still, inspect execution logs rather than guessing.

### 6.1. `add-source` fragment for generated code

Inside `build-helper-maven-plugin` of the consuming module, an execution can be configured as:

```xml
<execution>
    <id>register-generated-api-sources</id>
    <phase>generate-sources</phase>
    <goals>
        <goal>add-source</goal>
    </goals>
    <configuration>
        <sources>
            <source>${project.build.directory}/generated-sources/custom-api</source>
        </sources>
    </configuration>
</execution>
```

This is **only a registration fragment**, not a complete generator; you must have another generator/step writing `.java` files into that exact directory. If your generator uses a different output folder name, take the **generator's actual configured value** rather than copying a guessed path.

**Timing note:** `generate-sources` runs before `compile`, yet check whether the generator runs in a different phase or only under a profile. If the generator is skipped in CI, Build Helper may still register an empty directory and the Maven compiler will find no files, causing downstream failures or missing generated APIs.

### 6.2. Do not add manually if the generator already registers source roots

Many code-generation tools automatically add the generated source root to the Maven project. Typical cases:

- The Maven Compiler Plugin can handle annotation-processing generated sources based on plugin/version configuration.
- API/schema generation plugins often register their output directory in compile roots automatically.
- Various Maven integrations for Protobuf, JAXB, or DSLs have goals that both generate sources and register roots.

**Never assume every plugin self-registers.** Read the documentation for your **exact plugin and version**. If the generator already registers the root, adding `build-helper:add-source` redundantly can clutter logs, increase rescan risk, or create IDE/CI discrepancies. Before adding Build Helper, inspect the compiler's actual inputs.

### 6.3. Generated sources belong in `target`, not mixed with hand-written code

A sensible directory:

```text
target/generated-sources/custom-api/
```

rather than overwriting:

```text
src/main/java/
```

Because generated sources in `target`:

- Can be cleaned cleanly with `mvn clean`.
- Need not be committed to Git if the generator runs deterministically.
- Cannot overwrite developer-written code.
- Separate tool-generated sources from manually maintained sources.
- Clearly show each generator's output via subdirectory names.

However, **do not commit generated source files while also regenerating non-deterministic content without a convention**. Teams must agree whether schemas/specs or generated files are the source of truth and how to detect drift.

### 6.4. Generated test sources need the corresponding phase

If a generator outputs test Java files to:

```text
target/generated-test-sources/custom-tests/
```

register it with `build-helper:add-test-source` at `generate-test-sources`, before `test-compile`. Never put generated tests into main compile roots merely because they are `.java` files; doing so can package test helpers or framework classes into the application artifact.

## 7. When to use `add-source` vs. `add-resource`

This is a frequent point of confusion in **Resources and Code Generation**.

### 7.1. Properties file example

If you have:

```text
src/extra-config/config.properties
```

and want it on the runtime classpath when packaged, use **resources** (the Maven Resources Plugin or Build Helper `add-resource`), not `add-source`.

A POM fragment for Build Helper:

```xml
<execution>
    <id>add-extra-resource-directory</id>
    <phase>generate-resources</phase>
    <goals>
        <goal>add-resource</goal>
    </goals>
    <configuration>
        <resources>
            <resource>
                <directory>${project.basedir}/src/extra-config</directory>
            </resource>
        </resources>
    </configuration>
</execution>
```

This is a fragment **of the same plugin** `build-helper-maven-plugin` inside `<executions>`. In simple projects, you can also declare `<build><resources>` without Build Helper Plugin if you do not need to add a resource root conditionally in the lifecycle.

**Do not carelessly paste a new `<build><resources>` block that drops the default `src/main/resources`.** When configuring custom resources, verify that the default root is still processed if the project needs it.

### 7.2. Comparing results

| Input file | Appropriate goal | Typical behavior |
| --- | --- | --- |
| `src/additional/java/.../Greeter.java` | `add-source` | `compiler:compile` produces `.class` |
| `src/additional-test/java/.../SourceRootCheck.java` | `add-test-source` | `compiler:testCompile` produces test `.class` |
| `src/extra-config/config.properties` | `add-resource` | `resources:resources` copies into `target/classes` |
| `src/extra-test-data/input.json` | `add-test-resource` | `resources:testResources` copies into `target/test-classes` |

**Registering a resource does not automatically enable filtering.** To substitute placeholders in `.properties`/`.xml`, configure filtering properly and avoid filtering binary data. These belong to the Maven Resources Plugin and `<resources>` configuration, not Java compiler logic.

## 8. Do not replace `<sourceDirectory>` when you only want to add a root

The Maven POM supports:

```xml
<build>
    <sourceDirectory>src/additional/java</sourceDirectory>
</build>
```

This **replaces the main source directory**, rather than adding a source directory **alongside** `src/main/java`. Changing `<sourceDirectory>` to the new folder causes the project to **stop compiling code in `src/main/java`** as before.

The safer way to **keep the default and append another** is:

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>build-helper-maven-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <id>extra-main</id>
            <phase>generate-sources</phase>
            <goals>
                <goal>add-source</goal>
            </goals>
            <configuration>
                <sources>
                    <source>${project.basedir}/src/additional/java</source>
                </sources>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is the **fragment** already shown in the complete POM in section 4. If a module genuinely has only one non-standard source directory and does not need `src/main/java`, `<sourceDirectory>` can make sense. When there are **multiple roots**, Build Helper Plugin expresses intent much better.

### 8.1. Do not turn `Greeter.java` into a dependency JAR if it belongs to the same module

If `Greeter.java` is code belonging to the same artifact/app, registering an extra source root is reasonable in legacy or codegen setups. However, if it is truly a shared library across multiple services, consider **extracting a separate Maven module** with explicit GAV coordinates and dependencies, rather than having multiple modules compile the same source tree or duplicate code.

Choosing proper **module boundaries** matters—not every "compiler cannot see class" problem should be solved with `add-source`.

## 9. Parent POMs and multi-module builds: avoid adding to all modules by mistake

In a multi-module reactor, a parent POM might configure Build Helper Plugin in `<build><plugins>` and child modules inherit the plugin and its executions. Then **every module** attempts to register:

```text
${project.basedir}/src/additional/java
```

under that module's own directory. This works if all modules share the exact same layout, or it can create empty roots and unintended behavior.

### 9.1. Use `pluginManagement` to manage versions without forcing all children to run

The parent can manage just the version:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>build-helper-maven-plugin</artifactId>
                <version>3.6.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

This is a **parent POM fragment**. It does not create source roots across all modules; modules needing a plugin execution declare it in `<build><plugins>` and inherit the managed version.

### 9.2. Specific modules declare executions

For instance, `api-codegen` actually has generated sources while `web` does not. Only `api-codegen` should register:

```xml
<source>${project.build.directory}/generated-sources/api</source>
```

in its execution. Avoid putting the generated API path in the parent POM where every module receives it without running a code generator.

### 9.3. Aggregation differs from inheritance

Root `<modules>` tells Maven which projects belong to the reactor. However, plugin executions in the parent are inherited by children only when children declare an appropriate `<parent>`. **Merely being listed in `<modules>` does not cause a module to inherit build-helper config.**

For compile errors in just the `app` module, run inside that module or use `mvn -pl :app -am ...`; do not blindly alter parent config before identifying which module lacks the source root.

## 10. Verifying registered roots: rely on actual output

Ideally, check **all three layers**:

1. **POM:** plugin declares the right goal and phase.
2. **Maven execution logs:** `build-helper:add-source` / `add-test-source` actually ran before the compiler.
3. **Compiled artifacts:** `.class` files from extra roots exist in `target/classes` or `target/test-classes`.

Useful commands:

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn clean test-compile
mvn -X clean test-compile
```

`effective-pom` shows the **execution configuration** after parent/profile inheritance. However, source roots added by the Build Helper Plugin **dynamically during the lifecycle** may **not appear as a final `<sourceDirectory>` list in the effective POM of a separate invocation**. Therefore, do not conclude a goal failed to work just because `help:effective-pom` lacks a new `<sourceDirectory>` element.

For the demo project, classes to observe:

```text
target/classes/com/example/app/Main.class
target/classes/com/example/shared/Greeter.class
target/test-classes/com/example/check/SourceRootCheck.class
```

If `Greeter.class` exists from an older build where you skipped `clean`, that **is not** proof the new configuration works. Always use `mvn clean test-compile` when diagnosing.

### 10.1. Verifying with `javap`

After building:

```bash
javap -classpath target/classes com.example.shared.Greeter
javap -classpath target/test-classes com.example.check.SourceRootCheck
```

If those commands print the respective class signatures, the `.class` files are present. If missing, re-check the phase, root path, output files, and plugin configuration.

This verifies the **compilation output**, not a runtime `project.compileSourceRoots` inspection. For deep debugging, use `mvn -X` to see which source roots the plugin and Compiler Plugin receive.

### 10.2. What `mvn test` does not prove

`mvn test` runs the lifecycle through `test`, giving `generate-test-sources` and `test-compile` a chance to execute. However:

- Without `@Test` annotations or a matching test provider, the test runner may run **0 tests**.
- An unregistered test source root may **cause no compile error** if the files are simply ignored.
- A test class outside naming conventions will not run automatically.
- Tests may be skipped via flags or config.

If you need **true automated testing**, use an appropriate framework (such as JUnit Jupiter) and a compatible Maven Surefire Plugin version; check the executed test count, test reports, and exit code. This demo uses a **Java CLI smoke check** to remain independent of external test libraries.

## 11. `skipIfMissing`: convenient yet prone to hiding generator failures

Per Build Helper 3.6.2 docs, relevant parameters include:

| Goal | Parameter | Default | Meaning |
| --- | --- | --- | --- |
| `add-source` | `skipAddSource` | `false` | Skips the entire goal |
| `add-source` | `skipAddSourceIfMissing` | `false` | Does not add the root if the folder does not yet exist |
| `add-test-source` | `skipAddTestSource` | `false` | Skips the entire goal |
| `add-test-source` | `skipAddTestSourceIfMissing` | `false` | Does not add the test root if the folder does not yet exist |

Example for a **genuinely optional source**:

```xml
<configuration>
    <skipAddSourceIfMissing>true</skipAddSourceIfMissing>
    <sources>
        <source>${project.build.directory}/generated-sources/optional-model</source>
    </sources>
</configuration>
```

This is a **fragment** for `build-helper:add-source`, not a complete POM. If the directory does not exist when the goal runs, the plugin **skips adding the root**.

Dangerous scenario: a generator was supposed to create code in `generate-sources` but failed or was skipped; `skipAddSourceIfMissing=true` prevents adding the root, and the compiler misses required generated sources. For **mandatory** generated sources, never use `skipIfMissing` to mask failed generation; verify that the generator ran and produced output.

Conversely, for truly optional source roots, this option avoids registering non-existent paths, especially when profiles toggle features. Distinguish **intentional optionality** from **a broken build step**.

## 12. Diagnosing common errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `package com.example.shared does not exist` | `src/additional/java` unregistered, phase didn't run, or wrong path | Check `add-source`, path, and `mvn clean compile` |
| `cannot find symbol: Greeter` | `Greeter.java` not inside a compiler-known source root | Verify source root and package/path |
| Stale `Greeter.class` exists yet new source doesn't compile | Cached `target/classes` masks error | Run `mvn clean compile`, inspect fresh `.class` |
| `mvn compile` OK, yet test helper missing | Haven't reached `generate-test-sources`/`test-compile` | Run `mvn clean test-compile` |
| `mvn test` passes, yet runs no tests | Test root unregistered or no test discovery | Check compiled tests, Surefire, and reports |
| Test class compiled into main JAR | Used `add-source` instead of `add-test-source` | Switch to test roots and run clean build |
| `.properties` missing from classpath | Registered via `add-source` instead of a resource mechanism | Use `<resources>` or `add-resource` |
| Java source copied verbatim into JAR | Used resource copy instead of compiler | Use `add-source` to produce `.class` |
| Edited `<sourceDirectory>` and lost `src/main/java` | Replaced main source root instead of appending | Restore default and use `add-source` |
| Generated Java not compiled | Generator didn't run, wrong output folder, or late registration | Audit `generate-sources` and compiler source roots |
| Source root added, yet folder missing | Wrong path or generator produced nothing | Check artifact output / generator |
| `skipIfMissing` caused code to be skipped | Flag enabled while folder hadn't been created | Remove flag for mandatory sources and fix generator |
| Plugin runs in every child module | Execution inherited from parent | Move execution to the module that needs it |
| Plugin managed, yet never executes | Declared only in `pluginManagement` | Declare plugin/execution in `<build><plugins>` |
| IDE shows red imports, Maven CLI builds OK | IDE importer hasn't picked up generated/additional sources | Reload Maven project, inspect generated-source settings |
| Maven CLI fails, yet IDE runs | IDE added source folder manually while POM lacks execution | Fix the POM so CI/CLI is the source of truth |
| Registration runs after compile | Goal bound to a phase too late | Move to `generate-sources` or `generate-test-sources` |
| Class duplicated / duplicate class | Same Java class appears under two roots | Remove duplicates, standardize generator output |
| Code from another module added as source | Violated Maven module boundaries | Use GAV dependency instead of pointing into another module's sources |
| Source path works on laptop, fails in CI | Machine-specific absolute path | Use `${project.basedir}` / `${project.build.directory}` |
| `target/generated-sources` committed | Build output managed like hand-written code | Agree on source-of-truth and `.gitignore` |
| Compilation sees only one module's sources | Reactor selection and plugin inheritance differ from expectations | Check `-pl`, `-am`, and each module's effective POM |

### 12.1. A repeatable debugging workflow

```bash
mvn -version
mvn clean test-compile
mvn -X clean test-compile
mvn help:effective-pom -Doutput=effective-pom.xml
javap -classpath target/classes com.example.shared.Greeter
javap -classpath target/test-classes com.example.check.SourceRootCheck
```

**Debugging note:** `-X` can log repository details, paths, or credentials/environment values; inspect before sharing logs. In large projects, debug a single module with `-pl :module-id` or run from the module's POM and build prerequisites with `-am` when appropriate.

### 12.2. When Maven reports `No sources to compile`

This **is not automatically an error**, because a POM-only module or a module without Java sources may have nothing to compile. However, if you **expected Java sources**, check:

- Did `add-source` run before `compile`?
- Does `<sources><source>...` point to a **directory**, not a file?
- Does the directory exist and contain `.java` files in the proper package layout?
- Were generated sources created in the right phase?
- Did an IDE or plugin alter `sourceDirectory`/compile roots?
- Did a profile or skip option omit the generator or registration?

Do not accept "No sources to compile" as a passing build when a module is supposed to produce compiled code.

## 13. Multi-language projects and annotation processors: when Build Helper is unnecessary

Not every additional source directory should go through `build-helper:add-source`.

### 13.1. Kotlin, Groovy, Scala

Other JVM languages have their **own compiler plugins** and phase/source-layout conventions. Registering a Kotlin or Groovy folder as a Java source root will not necessarily cause the Maven Compiler Plugin to compile that language. Use the appropriate Kotlin/Groovy/Scala Maven plugin, and check compilation ordering between Java and the other language as well as test compiler integration.

### 13.2. Annotation processing

Java annotation processors can generate `.java` files from annotations while the Maven Compiler Plugin runs. The plugin can manage the generated sources directory and feed generated files into compilation on its own. Do not manually add all of `target/generated-sources/annotations` via build-helper before confirming how the Compiler Plugin and annotation processor handle it.

Double-compilation and duplicate-class errors often stem from letting the compiler handle generated sources automatically while redundantly registering the same directory manually. Read the docs for your exact compiler and processor versions.

### 13.3. OpenAPI, Protobuf, JAXB, jOOQ, and API generators

Each generator has its own plugin/output configuration; many plugins have goals or flags that automatically add generated source roots. Answer:

1. Which **phase** does the generator run in?
2. Which **directory** does it write `.java` files to?
3. Does it **self-register** the source root?
4. Are the generated files **main** or **test** sources?
5. If codegen is skipped or fails, will the build catch the mismatch?
6. Are there differences across local, IDE, CI, and profiles?

Add Build Helper only if the **register root** step is missing. Do not treat it as a universal hammer for every code generator.

## 14. Repeatable builds, clean, and Git

A project with additional sources must clearly establish **who owns each directory's contents**.

| Directory type | Contents | Typical policy |
| --- | --- | --- |
| `src/additional/java` | Hand-written version-controlled code | Commit like main code |
| `src/additional-test/java` | Hand-written test code | Commit like test sources |
| `target/generated-sources/custom-api` | Code generated during the build | Do not commit; cleaned by `mvn clean` |
| `target/generated-test-sources/custom-tests` | Automatically generated test code | Do not commit; explicit generation step |
| `target/classes` | Compiled `.class` files | Build output, do not commit |
| `target/test-classes` | Compiled test `.class` files | Build output, do not commit |

While registering roots with relative/module-based paths makes builds **portable**, it does not automatically make artifacts **reproducible**. Generators might inject timestamps, local paths, non-deterministic output, or rely on unpinned plugin versions. Control inputs, tool versions, encoding, and the runtime environment.

### 14.1. Do not use source roots to bypass module design

If multiple services copy from a shared generated-sources folder during builds, class conflicts and hidden dependencies arise. If shared code is genuinely used across modules, consider a shared artifact or a dedicated codegen module publishing proper outputs. Extra source roots solve **compile inputs**, not dependency/architecture management.

## 15. Checklist when adding a new source root

1. Identify whether the new folder holds **Java sources**, **test Java sources**, **resources**, or another language.
2. For main Java sources: use `build-helper:add-source` at `generate-sources`.
3. For test Java sources: use `build-helper:add-test-source` at `generate-test-sources`.
4. For resources: use `<resources>`/`<testResources>` or `add-resource`/`add-test-resource`.
5. Add only the **root directory**; `.java` package paths must sit properly underneath.
6. Use `${project.basedir}` or `${project.build.directory}`, avoiding personal paths.
7. If using a generator: run the generator **before** the compiler and confirm real output exists.
8. Check whether the generator already registers the root; avoid duplicate configs.
9. Do not replace `<sourceDirectory>` when your intent is only to **append** a root.
10. Bind executions only in the **modules that use them**, avoiding unintended inheritance.
11. Run `mvn clean test-compile` to eliminate stale output.
12. Verify `.class` files actually exist in `target/classes` or `target/test-classes`.
13. Run programs/tests with the right classpath instead of assuming Surefire ran smoke checks.
14. Confirm both IDE and CI understand the POM; Maven CLI must succeed on a clean checkout.
15. For generated sources: clarify what is committed and what the build regenerates.
16. When a build fails: check phases/executions, roots, and compiler logs before overhauling project structure.

## 16. Self-check questions

**Question 1.** `Greeter.java` in `src/additional/java` is not being compiled; which goal should you use?  
**Answer:** `build-helper:add-source` declaring `src/additional/java` inside `<sources>` at `generate-sources`, provided it is Java source for the same module.

**Question 2.** Why shouldn't you simply change `<sourceDirectory>` to `src/additional/java`?  
**Answer:** Because doing so replaces the main source directory, dropping the default `src/main/java` compile root if the project still needs it.

**Question 3.** Test code sits in `src/additional-test/java`; which goal registers it?  
**Answer:** `build-helper:add-test-source` at `generate-test-sources`.

**Question 4.** `mvn clean test-compile` succeeds, yet `SourceRootCheck.class` is missing. Does that mean the test code is fine?  
**Answer:** No. The test source root may be unregistered, causing the compiler to skip the Java file. Check `.class` files and compiler inputs.

**Question 5.** Does `add-source` automatically generate `.java` files from OpenAPI YAML?  
**Answer:** No. It only registers the source root; a suitable generator is needed to create the files.

**Question 6.** A generator runs at `generate-sources`, and Build Helper registers the generated root at `compile`. What can go wrong?  
**Answer:** Registration may execute too late relative to the compiler goal in the same phase; register during `generate-sources`, before `compile`.

**Question 7.** Should `.properties` files be registered with `add-source` so Maven copies them into the JAR?  
**Answer:** No. Use the resources mechanism; `add-source` is for compiler sources.

**Question 8.** Maven Compiler Plugin handles annotation-generated sources itself; do you need Build Helper for the same output folder?  
**Answer:** Usually not. Check the plugin/version and actual roots; avoid duplicate registration.

**Question 9.** Why is `src/additional-test/java` not packaged inside the main JAR?  
**Answer:** It is added to **test compile roots**, outputting to `target/test-classes`; the main JAR normally packages only `target/classes`.

**Question 10.** Why use `${project.basedir}` instead of a path like `C:\Users\...`?  
**Answer:** Module-relative paths work across CI, other machines, and multiple operating systems without depending on personal folder layouts.

**Question 11.** If the parent POM manages `build-helper` version in `pluginManagement`, do all child modules gain extra roots?  
**Answer:** No. The module itself must have the plugin/execution active in its build.

**Question 12.** To run a Java smoke-check located in a test root via `java -cp`, what must be on the classpath?  
**Answer:** `target/test-classes` for the test class and `target/classes` for the main classes used by the test.

**Question 13.** Why use `mvn clean compile` when debugging source roots?  
**Answer:** To delete stale `.class` files that could hide the fact that new sources are unregistered or uncompiled.

**Question 14.** One module needs a class from another Maven module. Should you use Build Helper to point at the sibling module's source?  
**Answer:** No. Normally declare a Maven `<dependency>` on the proper artifact/module to preserve clean boundaries.

**Question 15.** If a generated Java folder does not exist yet and `skipAddSourceIfMissing=true` is set, what can happen?  
**Answer:** Build Helper skips registering the root and the compiler misses the generated code; if the code is required, fix the generator/phase instead of masking the error.

## 17. References

1. [MojoHaus Build Helper Maven Plugin — Overview](https://www.mojohaus.org/build-helper-maven-plugin/)
2. [MojoHaus Build Helper Maven Plugin — Usage](https://www.mojohaus.org/build-helper-maven-plugin/usage.html)
3. [MojoHaus Build Helper Maven Plugin 3.6.2 — build-helper:add-source](https://www.mojohaus.org/build-helper-maven-plugin/add-source-mojo.html)
4. [MojoHaus Build Helper Maven Plugin 3.6.2 — build-helper:add-test-source](https://www.mojohaus.org/build-helper-maven-plugin/add-test-source-mojo.html)
5. [MojoHaus Build Helper Maven Plugin — Plugin Goals](https://www.mojohaus.org/build-helper-maven-plugin/plugin-info.html)
6. [Apache Maven Compiler Plugin — compiler:compile](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
7. [Apache Maven Compiler Plugin — compiler:testCompile](https://maven.apache.org/plugins/maven-compiler-plugin/testCompile-mojo.html)
8. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
9. [Apache Maven — POM Reference: Build, Resources, Directories](https://maven.apache.org/pom.html)
10. [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)

**Remember:** When you have additional Java sources, **register the right source root, of the right main/test type, in the right phase before the compiler**. `build-helper:add-source` and `build-helper:add-test-source` only **add directories to the build model**; they do not generate code, run tests, or turn Java files into resources. Finally, verify with **compiled class files and an actual running program**, not just `BUILD SUCCESS`.
