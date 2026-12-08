# Distinguishing the main classpath, test classpath, and plugin classpath in Maven

## 1. Why does Maven have multiple classpaths?

In Java, a **classpath** is the set of directories and JAR files used by the compiler or JVM to locate classes and resources. When a Maven project runs `compile`, `test`, `package`, or a plugin goal, not every tool uses the same set of JARs.

Four contexts must be distinguished:

- **Main compile classpath:** libraries used to compile main code in `src/main/java`.
- **Main runtime classpath:** libraries and bytecode used to run the application after building; this set can differ from the compile set.
- **Test compile/runtime classpath:** libraries for `src/test/java` and the test runner framework; normally contains main code, test code, and test-only dependencies.
- **Plugin class realm/classpath:** JARs for a Maven plugin **itself to operate** (Compiler, Surefire, Resources, Shade, etc.) inside Maven; not the classpath of the project's Java source.

The three groups in the title are **main, test, and plugin**. Main compile and main runtime are separated in this lesson because failing to understand their difference leads to a common error: **Maven compilation succeeds, yet running the application with `java` reports missing classes**.

Another principle: Dependencies declared under `<project><dependencies>` serve the project's code according to scope, whereas dependencies declared under `<plugin><dependencies>` are added to the environment of **that specific plugin**. Do not swap the two places as if they were equivalent.

## 2. Directory map and classpaths

With the standard Maven layout:

~~~text
project/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── target/
    ├── classes/                 # main classes/resources after build
    ├── test-classes/            # test classes/resources
    ├── surefire-reports/        # test results if Surefire ran
    └── project-1.0.0.jar        # main JAR artifact if packaged as JAR
~~~

Classpaths viewed by role:

~~~text
MAIN COMPILE
  project dependencies in compile/provided (and legacy system)
  --> compile src/main/java --> target/classes

MAIN RUNTIME
  target/classes or main JAR
  + project dependencies in compile/runtime
  --> run application with JVM

TEST COMPILE
  target/classes
  + project dependencies eligible for tests (compile/provided/runtime/test)
  --> compile src/test/java --> target/test-classes

TEST RUNTIME (e.g., Surefire)
  target/test-classes
  + target/classes
  + project dependencies for tests
  + additional elements configured by plugin
  --> run unit tests

PLUGIN CLASS REALM
  plugin's own JAR
  + plugin's own dependency JARs
  + <plugin><dependencies> if declared
  + appropriate Maven API/class realm imports
  --> plugin executes its goal
~~~

This is a conceptual diagram, not an absolute classloading order for every plugin. **A plugin can ask Maven for the project's compile/test/runtime classpath and then launch a child compiler or JVM**, yet that mechanism is distinct from project JARs automatically living inside the plugin's own class realm.

## 3. Project dependency scopes: table to remember

`<scope>` placed on a project dependency controls where it appears. The basic scopes:

| Project dependency scope | Main compile | Main runtime | Test compile/runtime | Explanation |
| --- | --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Yes | Main code imports API directly, e.g., Commons Lang. |
| `provided` | Yes | Not on Maven's scope-selected runtime classpath | Yes | Runtime/container/JDK expected to supply library, e.g., servlet API. |
| `runtime` | No | Yes | Yes | Implementation needed only when running, e.g., dynamically loaded JDBC driver. |
| `test` | No | No | Yes | JUnit, Mockito, test fixtures. |
| `system` | Uses JAR at `systemPath`, legacy classpath | Should not rely on Maven's automatic runtime mechanism | Yes when serving compile/test | Hard to reproduce; avoid when a repository is available. |
| `import` | Not applicable | Not applicable | Not applicable | Valid only for `type=pom` BOM in `dependencyManagement`. |

This table describes direct/effective dependency sets in a typical project, without covering every JPMS exception, plugin override, or custom packaging mechanism. Maven also computes **effective scopes of transitive dependencies** via scope combination rules; therefore do not assume all transitive dependencies retain their original scope.

Example where main code needs `org.apache.commons.lang3.StringUtils`:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
</dependency>
~~~

Omitting `<scope>` means `compile` scope. If `src/test/java` uses JUnit:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
~~~

The snippets above are **XML fragments of `<project><dependencies>`**, not complete POMs. JUnit with `test` scope is not present on the main compile classpath merely because Maven downloaded it into the local repository.

## 4. When Maven runs the lifecycle, when is each classpath used?

With default `jar` packaging:

| Phase | Main activity | Relevant classpath |
| --- | --- | --- |
| `process-resources` | Copy/filter main resources. | Resources Plugin with its configuration and resources. |
| `compile` | Compile `src/main/java` to `target/classes`. | Main compile classpath. |
| `process-test-resources` | Copy/filter test resources. | Resources Plugin in test context. |
| `test-compile` | Compile `src/test/java` to `target/test-classes`. | Test compile classpath. |
| `test` | Run unit tests when Surefire is bound/configured appropriately. | Test runtime classpath. |
| `package` | Create JAR/WAR/... artifact per packaging. | Build outputs and packaging plugin. |
| `integration-test`/`verify` | Integration test/verify tasks if bound to lifecycle. | Per plugin, e.g., Failsafe. |

The command:

~~~bash
mvn -B -ntp clean test
~~~

clears previous outputs and runs the phases up through `test`. Meanwhile:

~~~bash
mvn -B -ntp clean package
~~~

continues through `package`, which in a normal JAR lifecycle includes compile and test before packaging.

Do not conclude "the Compiler plugin has Commons Lang on its own classpath" merely because the Compiler Plugin compiled main code importing Commons Lang: the plugin received the **project's classpath** for compilation. Those are two different concepts.

## 5. Main compile classpath: where main source code looks for APIs

Code in `src/main/java` is processed by the compiler with the dependencies Maven permits at compile time. For example:

~~~java
package org.example;

import org.apache.commons.lang3.StringUtils;

public final class Labels {
    private Labels() {
    }

    public static String clean(String raw) {
        return StringUtils.trimToEmpty(raw);
    }
}
~~~

This is a valid class if the project declares Commons Lang in an appropriate scope. If that JAR is absent from the main compile classpath, the Java compiler can report:

~~~text
package org.apache.commons.lang3 does not exist
~~~

The fix is placing the corresponding dependency in **`<project><dependencies>`**, not in the plugin dependencies of Maven Compiler Plugin.

If main code contains:

~~~java
import org.junit.jupiter.api.Test;
~~~

while the POM declares JUnit only with `scope=test`, main compile cannot see JUnit. In most cases this happens because test code was accidentally placed in `src/main/java`; move the code to `src/test/java` instead of mechanically promoting JUnit to a production scope.

Maven does not require separate dependencies for standard library classes like `java.util.List` or `java.util.Locale` if provided by the active JDK. Java release/JDK version and the dependency graph are related yet distinct concerns.

## 6. Main runtime classpath: the difference behind `NoClassDefFoundError`

After building, the project's `.class` files live in `target/classes`; the JAR normally holds only the project's own classes/resources. The command:

~~~bash
java -cp target/classes org.example.ClasspathApp
~~~

does not read `pom.xml` and does not automatically include dependency JARs that Maven used during compilation. If `ClasspathApp` calls Commons Lang, the JVM can report:

~~~text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
~~~

Maven compilation **may have succeeded**: the error now is missing JARs on the **runtime classpath** of the newly launched `java` command.

Two things must be placed on the runtime classpath:

- **Application code**: `target/classes` or the project's own JAR.
- **Runtime dependencies**: project dependencies with effective `compile`/`runtime` scope (and required supporting artifacts from the graph).

A JAR packaged under the standard JAR lifecycle **is not automatically a fat JAR**. To run with `java -jar` including dependencies, design a custom manifest/classpath or use an appropriate packaging plugin (Shade, Assembly, framework repackaging, etc.). Do not assume `java -jar target/app.jar` fetches JARs from the Maven repository automatically.

You can assemble a runtime dependencies directory with the Maven Dependency Plugin:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
~~~

This goal's `includeScope=runtime` filter includes both **`runtime` and `compile`** scoped dependencies, excluding test-only/provided. Java command on Unix:

~~~bash
java -cp "target/classes:target/dependency/*" org.example.ClasspathApp
~~~

On Windows PowerShell/CMD:

~~~text
java -cp "target\classes;target\dependency\*" org.example.ClasspathApp
~~~

`:` separates classpath entries on Unix, `;` on Windows. `*` is the JAR classpath wildcard understood by the Java launcher; quote the classpath so the shell does not misinterpret it. Full examples appear in section 10.

## 7. Test compile classpath: why does test code see more than main code?

Code in `src/test/java` typically needs:

1. Compiled main classes in `target/classes`.
2. Libraries that main code depends on at compile/runtime.
3. Test-only dependencies like JUnit and Mockito.
4. Valid provided/system dependencies for the test environment.

During `test-compile`, Maven Compiler Plugin compiles tests into `target/test-classes`. Those test classes **do not automatically appear inside the main JAR**.

Example JUnit test:

~~~java
package org.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ClasspathAppTest {
    @Test
    void verifiesMainCode() {
        assertEquals("Maven", ClasspathApp.normalize("  MAVEN  "));
    }
}
~~~

The test accesses `ClasspathApp` from main output while using JUnit from a test dependency. This is precisely what the test classpath is designed to support.

Do not reverse the conclusion: main code **cannot** by default access `ClasspathAppTest` or JUnit just because tests can access main code. That one-way separation is beneficial for application structure.

## 8. Test runtime classpath of Maven Surefire Plugin

Maven Surefire Plugin runs unit tests in the `test` phase in many projects using the default lifecycle. According to the official guide on **Surefire's default classpath**, the order of entry groups when executing tests is normally:

1. `target/test-classes`.
2. `target/classes`.
3. **Project dependencies** in scopes applicable to tests.
4. Additional classpath elements if configured.

In some versions, Surefire supports `additionalClasspathElements` or `additionalClasspathDependencies`, but note that **adding classpath entries solely for test execution does not necessarily help the compiler compile test sources**. If `src/test/java` imports an API, make sure that API is present on the **test compile classpath** via an appropriate project dependency.

Surefire can fork a JVM, use a provider to discover/run JUnit tests, and generate XML/text reports under `target/surefire-reports`. Key points:

- **The Surefire plugin** itself runs inside Maven's plugin environment.
- **Test code** runs inside the classpath/JVM created by Surefire.
- **JUnit** normally belongs to the project test dependency graph, not a production library to place on the main runtime classpath.
- Internal dependencies needed by Surefire to execute its goal do not automatically become APIs for `src/main/java`.

For integration tests, Failsafe can use similar test classes/dependencies but different goals/lifecycle phases; `mvn verify` does not guarantee Failsafe runs if the project has not configured it.

## 9. Plugin class realm: not the application's classpath

Maven uses **class realm/classloader isolation** (Plexus Classworlds) to execute plugins and build extensions. For a standard Maven plugin:

~~~text
Maven Core / applicable APIs
          |
          v
  plugin class realm
    ├── plugin JAR
    ├── plugin's own dependency JARs
    └── additional plugin dependencies declared by the project
          |
          v
     plugin goal executed
~~~

For example, Maven Compiler Plugin uses compiler/Maven-plugin libraries inside its own realm. Maven Surefire Plugin has its own dependencies to support test execution. **Do not expect these JARs to automatically appear on the app's compile classpath**.

A plugin can query `MavenProject` for the project's compile/test/runtime classpath and then pass that classpath to a child compiler or JVM. A plugin "reading the project dependency list via API" **differs** from the plugin realm directly containing every JAR from the project graph.

The [Guide to Maven Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html) is the primary reference for distinguishing Maven core, project realms, plugin realms, and build extensions.

### Plugin dependencies have separate syntax

An example **configuration snippet** adding a library to the Maven Antrun Plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.1.0</version>
            <dependencies>
                <dependency>
                    <groupId>commons-io</groupId>
                    <artifactId>commons-io</artifactId>
                    <version>2.16.1</version>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
~~~

This is **not a required plugin** for the section 10 example project, and the snippet above does not automatically bind an Antrun goal to the lifecycle. It only illustrates adding Commons IO to Antrun's **plugin realm**.

If `src/main/java` needs `org.apache.commons.io.FileUtils`, the code **does not automatically see** Commons IO just because of this snippet. Declare that library in **`<project><dependencies>`** with the right scope. Conversely, declaring Commons IO in project `compile` scope **does not ensure** Antrun Plugin loads it into its internal realm if the plugin needs that library to run.

Distinguishing XML locations:

| XML location | Effect |
| --- | --- |
| `project/dependencies` | Creates project dependencies, used to build main/test/runtime classpaths by scope. |
| `project/dependencyManagement` | Manages versions/scopes; does not add JARs to the project classpath automatically. |
| `build/plugins/plugin/dependencies` | Adds dependencies to the realm of **one specific plugin**. |
| `build/pluginManagement` | Manages plugin versions/config; does not trigger any goal automatically. |
| `build/extensions` | Build extensions via a separate mechanism, not a way to declare APIs for project sources. |

## 10. Runnable Java 17 example: main + test + plugin

This is a standalone example comprising **Java 17 code**, JUnit 5 tests, Maven Compiler Plugin, and Maven Surefire Plugin. Main code uses Commons Lang; test code uses JUnit.

Structure:

~~~text
classpath-realm-demo/
├── pom.xml
└── src/
    ├── main/java/org/example/ClasspathApp.java
    └── test/java/org/example/ClasspathAppTest.java
~~~

### 10.1. Complete pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>classpath-realm-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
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
~~~

This is a **complete POM**, with project dependencies and build plugins separated. It omits the Maven Antrun Plugin from the section 9 illustration. Run with JDK 17+, compatible Maven 3.9.x, and repository access to download uncached artifacts.

### 10.2. src/main/java/org/example/ClasspathApp.java

~~~java
package org.example;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class ClasspathApp {
    private ClasspathApp() {
    }

    public static String normalize(String input) {
        String text = StringUtils.trimToEmpty(input);
        return text.isEmpty()
                ? "(empty)"
                : StringUtils.capitalize(text.toLowerCase(Locale.ROOT));
    }

    public static void main(String[] args) {
        System.out.println("main=" + normalize("  MAVEN  "));
        System.out.println("blank=" + normalize(" \t "));
    }
}
~~~

Explanation: `Locale` comes from the JDK; `StringUtils` comes from Commons Lang, a project dependency in `compile` scope. `trimToEmpty` trims leading/trailing ASCII whitespace in the example string; `toLowerCase(Locale.ROOT)` followed by `capitalize` turns `MAVEN` into `Maven`.

### 10.3. src/test/java/org/example/ClasspathAppTest.java

~~~java
package org.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ClasspathAppTest {
    @Test
    void normalizesText() {
        assertEquals("Maven", ClasspathApp.normalize("  MAVEN  "));
        assertEquals("(empty)", ClasspathApp.normalize(" \t "));
    }
}
~~~

The test compiles because the test classpath includes main classes and JUnit. The test has **one test method** with two assertions. If JUnit were only a plugin dependency without project `scope=test`, test sources would not automatically see `@Test`.

### 10.4. Building and inspecting outputs

In the project directory, run:

~~~bash
mvn -B -ntp clean verify
~~~

When the build succeeds, the key outputs are:

~~~text
target/
├── classes/org/example/ClasspathApp.class
├── test-classes/org/example/ClasspathAppTest.class
├── surefire-reports/
│   ├── TEST-org.example.ClasspathAppTest.xml
│   └── org.example.ClasspathAppTest.txt
└── classpath-realm-demo-1.0.0.jar
~~~

This is an abbreviated tree; Maven may generate additional directories and metadata. Surefire tests are discovered and run when the environment/plugin aligns. Do not treat the file list above as exhaustive of all outputs.

### 10.5. Real runtime classpath to run Java

First copy the dependencies needed for runtime:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
~~~

Then on Linux/macOS:

~~~bash
java -cp "target/classes:target/dependency/*" org.example.ClasspathApp
~~~

Or Windows PowerShell/CMD:

~~~text
java -cp "target\classes;target\dependency\*" org.example.ClasspathApp
~~~

**Exact stdout of the `java` command alone**:

~~~text
main=Maven
blank=(empty)
~~~

Maven has its own logs, which are not part of the stdout snippet above.

If you run `java -cp target/classes ...` without adding `target/dependency/*`, the JVM will not have Commons Lang automatically. If you run `java -jar target/classpath-realm-demo-1.0.0.jar`, the sample POM does not declare `Main-Class` in the manifest nor package runtime dependencies into the same JAR; therefore do not use that command as the sample run method.

## 11. Inspecting classpaths with Maven Dependency Plugin

Use the `dependency:tree` goal to view the **project dependency graph**:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

Exact output depends on versions/transitive graph, yet the sample POM will show the `compile` project dependency Commons Lang and `test` JUnit along with related dependencies. **Do not** expect this tree to list all internal JARs used by Compiler/Surefire Plugin inside their plugin realms.

To generate classpath strings strictly for **project dependencies**, use the `dependency:build-classpath` goal:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath -DincludeScope=compile -Dmdep.outputFile=target/compile-deps.txt
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/runtime-deps.txt
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath -DincludeScope=test -Dmdep.outputFile=target/test-deps.txt
~~~

Meaning of `includeScope` in this goal:

| Value | Selected dependency set |
| --- | --- |
| `compile` | `compile` + `provided` + `system`. |
| `runtime` | `compile` + `runtime`. |
| `test` | all eligible project dependencies, including `test`. |

The `target/*-deps.txt` files contain JAR paths in the local repository and **do not by default include `target/classes` and `target/test-classes`**. To build a complete classpath for a Java process, add the output directories required for the task.

Note: `-Dmdep.outputFile=...` is a user property of the `build-classpath` goal; other goals have their own parameter/property names. Do not assume `-DincludeScope` changes the scopes declared in `pom.xml`; it only controls the Dependency Plugin goal's filter in the commands above.

You can check the project's actual output directories:

~~~bash
mvn -q -Dexpression=project.build.outputDirectory -DforceStdout help:evaluate
mvn -q -Dexpression=project.build.testOutputDirectory -DforceStdout help:evaluate
~~~

With standard Maven configuration, these point to `target/classes` and `target/test-classes` of the **current module**; if the POM customizes build directories, use the actual values.

## 12. Inspecting plugin realms and debugging plugins

If an error happens inside **a Maven plugin's own code**, inspect:

~~~bash
mvn help:effective-pom
mvn -X test
~~~

`help:effective-pom` shows plugin versions/configurations and `<plugin><dependencies>` after merging parents/profiles. `-X` logs can reveal plugin class realm creation and artifact lists, depending on the Maven version.

However, **`help:effective-pom` does not prove a goal actually executed**; read the lifecycle and execution logs. `-X` can contain sensitive information; never post raw logs publicly when they contain secrets, proxies, repository URLs, or internal user properties.

Error classification table:

| Where did the error happen? | What to inspect first |
| --- | --- |
| Compiler reports missing import from `src/main/java`. | **Project main compile classpath**, dependency scopes/coordinates. |
| Test compiler cannot find JUnit or main classes. | **Test compile classpath**, main outputs, test dependencies. |
| Test execution fails with `ClassNotFoundException`/provider error. | **Test execution classpath**, Surefire/Failsafe, fork/provider/config. |
| `java` command post-package throws `NoClassDefFoundError`. | **Main runtime classpath**, `java -cp`, and packaging. |
| Maven plugin itself throws `ClassNotFoundException` inside plugin stack trace. | **Plugin class realm**, plugin version, plugin dependencies, and API compatibility. |

Do not edit main `<dependencies>` when the fault is actually in a plugin realm, and do not edit plugin realms when the fault is a Java source import.

## 13. Test plugins can have a custom classpath for execution

Surefire supports configuring extra classpath elements during test execution, which introduces yet another boundary:

- **Test compilation classpath** is used by Maven Compiler Plugin to compile `src/test/java`.
- **Test execution classpath** is constructed by Surefire to run tests, which may differ if JARs or resources are added/removed by plugin config.
- **Surefire plugin realm** executes plugin logic and does not by default match the test runtime classpath.

For example, adding a path to Surefire's `additionalClasspathElements` can make that path available **when tests execute**, yet compiling test sources beforehand may still lack the required API. If test code directly imports an API, place a valid dependency in project test dependencies.

Maven Surefire docs also explain the default order of the test runtime classpath: **`test-classes` → `classes` → project dependencies → additional elements**. Some plugins/versions support exclusion mechanisms or module path; when using JPMS or customized providers, consult the documentation for your exact version.

For integration tests, Failsafe has separate `integration-test` and `verify` lifecycles; the plugin must be bound/configured accordingly. Having Surefire in the build does not make Failsafe automatically run integration tests.

## 14. Multi-module projects: classpaths belong to each module

In a Maven reactor:

~~~text
root/pom.xml
├── core/pom.xml
│   └── src/main/java/...
└── app/pom.xml
    ├── src/main/java/...
    └── src/test/java/...
~~~

- `core` has its own project dependency graph and compile/test/runtime classpaths.
- `app` has its own classpaths; if `app` code uses classes from `core`, `app/pom.xml` must declare a dependency on `core`, rather than relying merely on sharing `<modules>` in root.
- Root `<dependencyManagement>` managing versions does not automatically put any dependency on child classpaths.
- `core/src/test/java` does not automatically appear when `app` depends on `core`'s main JAR; sharing test fixtures requires a dedicated module or a `test-jar` with matching coordinates/classifier.
- Plugin configuration can be inherited from the parent, yet that belongs to the build/plugin layer, not a "shared single Java classpath for all modules."

You can inspect individual modules with:

~~~bash
mvn -pl :core dependency:tree
mvn -pl :app dependency:tree
mvn -pl :app -am test
~~~

These are **illustrative** commands for a reactor actually having `core` and `app` artifactIds, not commands for the single-module project in section 10.

## 15. Java 17, JPMS, and module path: advanced notes

Starting in Java 9, the Java Platform Module System (JPMS) introduced the **module path** alongside the classpath. If a project contains `module-info.java`:

- Dependencies declared in the POM still carry Maven scopes (`compile`/`runtime`/`test`).
- The Java compiler/launcher may place JARs on the **module path** instead of the classpath based on module declarations and plugin configuration.
- Named modules must satisfy `requires`, `exports`, and visibility rules; therefore a Maven-resolved JAR does not automatically allow importing all its packages inside a named module.
- Surefire handles JPMS and options such as `useModulePath`; verify your specific plugin/JDK version.

Separate **illustrative** `module-info` example, not a file from the sample project:

~~~java
module org.example.app {
    requires org.apache.commons.lang3;
}
~~~

Module names in `requires` must be verified against actual artifact/module metadata rather than guessed from `artifactId`; on the traditional classpath of the sample project, `module-info.java` is unnecessary.

**When encountering visibility errors on Java 17**, do not blindly change scopes or copy the same dependency into plugin dependencies: first determine whether the JVM/compiler is using the classpath or the module path.

## 16. Common mistakes and fixes

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `package org.apache.commons.lang3 does not exist` at compile time. | Commons Lang missing from main compile classpath, wrong scope/coordinates. | Inspect `project/dependencies`, `mvn dependency:tree`. |
| `package org.junit.jupiter.api does not exist` at `test-compile`. | Missing JUnit `test` dependency or JUnit failed to resolve. | Inspect test dependencies and Compiler/Surefire plugins. |
| Main source fails to import JUnit. | `test`-scoped JUnit is excluded from main compile. | Move test code into `src/test/java`. |
| Build succeeds yet `java -cp target/classes` reports missing `StringUtils`. | Runtime JARs missing from the Java command. | Use proper runtime classpath or appropriate packaging. |
| `dependency:tree` does not list compiler/surefire plugin JARs. | You are viewing the project graph, not plugin realms. | Check `build/plugins`, plugin docs, and controlled debug logs. |
| Added JAR under `<plugin><dependencies>` yet main import still fails. | Plugin dependencies do not become project dependencies. | Declare the library in project `<dependencies>`. |
| Added project `compile` JAR yet plugin still throws `ClassNotFound`. | The plugin realm itself lacks a JAR it needs. | Inspect stack trace, plugin version/dependencies. |
| Test compiles yet execution fails. | Test runtime classpath/fork/provider differs from compilation. | Check Surefire classpath/config and reports. |
| Switched scope to `provided` and production app misses classes. | The runtime environment does not actually supply the JAR. | Inspect container/runtime dependencies. |
| Tests or app hit `NoSuchMethodError`. | Version conflict/binary incompatibility, possibly via dependency mediation. | Check `dependency:tree`, loaded class versions, and compatibility. |
| Multi-module shares parent yet `app` lacks `core` classes. | Aggregation/inheritance does not create a dependency automatically. | Add a project dependency `app` → `core`. |
| Project has `module-info.java` and Java says module/package not visible. | Module path/readability/exports differ from plain classpath. | Check module descriptors and Maven plugin JPMS settings. |

**Short debugging workflow:** identify whether the failure occurs at **compile main → compile test → run test → run app → run plugin**; locate the **corresponding classloader/classpath**; inspect effective POM, dependency tree, or plugin logs; fix only the right scope/configuration and do a clean build. Avoid hardcoding JAR paths inside `~/.m2/repository` in CI because identical paths across machines are not guaranteed.

## 17. Checklist and self-check questions

Checklist before concluding a build is correct:

- [ ] Main code imports APIs only from the JDK or valid project dependencies for main compilation.
- [ ] JUnit/Mockito/test fixtures are declared for the test classpath and not accidentally leaked into production runtime.
- [ ] `target/classes` and `target/test-classes` are treated as two distinct outputs.
- [ ] When launching Java directly, the main runtime classpath includes both project outputs and runtime JARs.
- [ ] Project `dependency:tree` is not confused with plugin class realms.
- [ ] `plugin/dependencies` is not used as a workaround for `project/dependencies`.
- [ ] Surefire's test execution classpath is inspected whenever test runtime differs from test compilation.
- [ ] Maven plugins and JDK versions are pinned/aligned per project configuration.
- [ ] In a multi-module reactor, each module's dependencies are verified individually.
- [ ] If using JPMS, classpath/module path and actual module names are verified.

Self-check:

1. **Why can tests import JUnit while main sources cannot?** Because JUnit is in `test` scope, present only on test compile/run classpaths.
2. **Maven compilation succeeds yet Java throws `NoClassDefFoundError` at runtime: is the compiler broken?** No. Check the runtime `-cp` and dependency JARs.
3. **Does putting Commons IO in Antrun's `<plugin><dependencies>` let main code import `FileUtils`?** No. That is a plugin realm, not the project compile classpath.
4. **Does `dependency:tree` show everything inside plugin realms?** No. It shows the project dependency graph.
5. **How do Surefire tests see main code?** The test runtime classpath includes `target/test-classes`, `target/classes`, project dependencies, and configured extra elements.
6. **Why is `runtime` scope unsuitable for APIs directly imported by main code?** `runtime` scope is absent from the main compile classpath.
7. **In a multi-module project, is sharing a root reactor enough to use classes from another module?** No. The consuming module needs an explicit project dependency.
8. **Is a dependency on the Maven classpath always readable by a Java named module?** No; JPMS also checks the module path, `requires`/`exports`, and module visibility rules.

## 18. References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependency scopes and classpaths.
- [Apache Maven — Guide to Maven Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html) — Maven core/plugin class realms.
- [Apache Maven Surefire Plugin — Configuring the Classpath](https://maven.apache.org/surefire/maven-surefire-plugin/examples/configuring-classpath.html) — test runtime classpath.
- [Apache Maven Dependency Plugin — build-classpath](https://maven.apache.org/plugins/maven-dependency-plugin/build-classpath-mojo.html) — `includeScope`, `mdep.outputFile`.
- [Apache Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html) — copying runtime dependencies.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — project dependency graph.
- [Apache Maven Compiler Plugin — compiler:compile](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — compiler configuration.
- [Apache Maven Surefire Plugin — surefire:test](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html) — unit tests.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html) — project dependencies and build plugins.

**Key takeaway:** **Main compile** compiles application code; **main runtime** runs the application; **test classpath** compiles and runs tests; **plugin realm** runs Maven plugins themselves. They may draw JARs from the same repository, yet **are not a single shared classpath**. Identify exactly where the missing class is needed before modifying dependencies, scopes, runtime launchers, or plugin configuration.
