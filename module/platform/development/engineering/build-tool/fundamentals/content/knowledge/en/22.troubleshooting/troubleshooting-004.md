# Compilation Errors Due to Java Version or Dependency Paths

When compiling a Java project, the compiler must be able to read the source code, apply the right language rules, and locate the classes referenced by the source code. If the selected JDK is incompatible with the source/target configuration, or a dependency is missing from the classpath/module path, the build can fail even when the source code has no logic errors.

These errors often appear as `invalid source release`, `release version ... not supported`, `class file has wrong version`, `package ... does not exist`, `cannot find symbol`, or `module not found`. The messages may look similar, yet their causes differ. You need to identify which compiler is running, which Java version the project requires, which build configuration is active, and which path is used to locate dependencies.

This lesson explains how to diagnose the two main groups of causes: **Java version incompatibility** and **unresolved dependencies on the compile path**. Examples use Gradle and Maven, while also distinguishing compilation errors from errors that only appear at runtime.

## 1. What Does the Compiler Need to Compile Java Code?

To compile a Java file, `javac` needs at least:

- Syntactically valid source code.
- A compiler version that understands the syntax and language features used.
- Core JDK/API classes corresponding to the target Java version.
- Required dependencies on the compile classpath or module path.
- Annotation processors and generated sources if the project uses them.
- Appropriate compiler options such as encoding, source/release, lint, and processor path.

Example:

```java
package com.example.order;

import com.fasterxml.jackson.databind.ObjectMapper;

public class OrderJsonReader {
    public Order read(String json) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        return mapper.readValue(json, Order.class);
    }
}
```

To compile this class, the compiler must see `ObjectMapper` from Jackson on the compile classpath, see `Order` in the source output or an appropriate dependency, and understand all Java syntax used. If Jackson only appears on the runtime classpath without being on the compile classpath, the import will not be resolved.

You can picture it as:

```text
Java source
    |
    +---- JDK/compiler + source/release options
    |
    +---- Compile classpath / module path
    |
    +---- Annotation processors / generated sources
    |
    v
  javac
    |
    v
  .class files
```

If any component does not match, the compiler stops before producing complete bytecode.

## 2. Distinguishing JDK, JVM, javac, and Java Runtime

These concepts are often lumped together as "Java version", yet they serve different roles:

| Component | Role |
|---|---|
| JDK (Java Development Kit) | Development kit, including the compiler and JDK tools |
| `javac` | Java compiler, converting `.java` source code into `.class` bytecode |
| JVM | Virtual machine that executes bytecode |
| Java runtime | Environment for running the application, including the JVM and required runtime libraries |
| Java toolchain | Build tool configuration selecting an appropriate JDK/compiler for compile/test/javadoc tasks |
| Java release target | The Java level that output bytecode/APIs must be compatible with per compiler configuration |

A machine can have multiple JDKs installed. `java` on `PATH` may come from one JDK, while the Gradle daemon or Maven runs on a different JDK. Gradle can also use a separate toolchain for compilation. Therefore, running `java -version` alone is not enough to know the actual compiler a task is using.

Example:

```text
java -version       -> JDK 21
javac -version      -> JDK 21
Gradle daemon       -> JDK 17
Java compile toolchain -> JDK 21
```

In a setup like this, the Gradle daemon and the compiler can run on different JDKs. This is not necessarily an error if the Gradle version supports running its daemon on that JVM and the toolchain is configured properly.

## 3. Understanding `source`, `target`, and `--release`

These three concepts are often confused when builds fail due to Java versions.

### 3.1. `source`

`source` specifies the Java syntax/language level accepted by the compiler. For instance, source 17 lets the compiler process Java 17 language features according to the corresponding rules.

### 3.2. `target`

`target` specifies the bytecode format version produced by the compiler. For example, target 17 generates class files for a JVM compatible with Java 17.

Setting only `source` and `target` does not always guarantee that source code only uses APIs present in the target Java release. If a newer compiler compiles with older source/target yet still sees new APIs of the current JDK, the code can compile and then fail when running on an older runtime.

### 3.3. `--release`

`--release` (available since JDK 9) combines selecting the language level, bytecode version, and the Java SE API set matching the specified release. When available, this is usually the clearer choice for applications needing compatibility with a specific Java release.

Example using JDK 21 while producing output targeting Java 17:

```bash
javac --release 17 -d out src/main/java/com/example/App.java
```

The compiler verifies that the code uses syntax and APIs compatible with Java 17, then emits bytecode runnable on a compatible Java 17 runtime. This does not mean every external library automatically becomes compatible with Java 17; dependencies must also have compatible bytecode/APIs.

### 3.4. Comparison table

| Option | Controls | Limitations |
|---|---|---|
| `-source` | Java syntax/language level | Does not automatically restrict the full visible JDK API |
| `-target` | Output bytecode version | Does not automatically ensure only target release APIs are used |
| `--release` | Language, bytecode, and Java SE API of the target release | Supports only releases the JDK compiler can target; does not control external dependency APIs |

Do not set `source` or `target` higher than what the running JDK compiler supports. For instance, a JDK 11 compiler cannot emit Java 17 bytecode just because the build script sets `targetCompatibility = 17`.

## 4. Identifying Java Version Errors from Compiler Messages

### 4.1. `invalid source release: 17`

This message usually means the invoked compiler does not support source level 17. A common situation is a build running on JDK 11 while configuration requests source 17.

Check:

```bash
java -version
javac -version
```

Then check the actual JDK used by Gradle/Maven. If the project requires Java 17, select a sufficiently recent compiler JDK or adjust the target to match project requirements.

### 4.2. `release version 17 not supported`

This is also usually a sign that the compiler JDK does not support the requested release. For example, Maven is configured with `maven.compiler.release=17` while Maven is running on JDK 11.

Do not confuse this message with the application running on Java 17 or 21. This is an error in the compiler step failing to fulfill the configured release requirement.

### 4.3. `Source option 5 is no longer supported` or overly old default source

Some legacy builds use an old Maven Compiler Plugin version or omit release/source configuration. The plugin may pass an old source level no longer supported by newer JDKs.

The fix is usually to update and pin an appropriate Maven Compiler Plugin version, then configure `maven.compiler.release` explicitly. Do not simply downgrade the JDK to make an old build run if the project needs a newer compiler or already uses newer APIs.

### 4.4. `class file has wrong version` or `UnsupportedClassVersionError`

Both messages relate to class file versions, yet typically appear at different times:

- `class file has wrong version` can appear when the compiler or a tool reads a dependency `.class` compiled with a newer Java version than it supports.
- `UnsupportedClassVersionError` typically appears when the JVM loads a class with newer bytecode than the current JVM can execute.

Examples of common class file major versions:

| Java release | Class file major version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

If a Java 11 runtime encounters class file major 61, that dependency or application requires Java 17 or newer at runtime. If a JDK 11 compiler reads a dependency compiled with Java 17, a class file version error can occur during compilation.

Identify which class has the incompatible version. It could be an application class, an external dependency, an annotation processor, or a plugin running inside the build JVM.

### 4.5. Compiler JDK and runtime JDK differ

Code can compile successfully with JDK 21 yet fail to run on JDK 17 if the build produces bytecode/APIs requiring Java 21. Conversely, you can use JDK 21 to compile with `--release 17`, then run on Java 17 provided all dependencies are also compatible.

Always distinguish three questions:

1. Which JDK runs Gradle/Maven?
2. Which JDK runs compiler/test tasks?
3. What is the lowest Java release the artifact must support?

## 5. Checking the Actual Java Version in the Build Environment

### 5.1. Checking from the shell

Linux/macOS:

```bash
which java
which javac
java -version
javac -version
echo "$JAVA_HOME"
```

Windows PowerShell:

```powershell
Get-Command java
Get-Command javac
java -version
javac -version
$env:JAVA_HOME
```

These commands show the executables found by the shell and the current environment variable. They do not prove the build tool is using that exact JDK.

### 5.2. Checking the Gradle JVM

```bash
./gradlew --version
```

The output shows the Gradle version and the JVM running Gradle. This is the JVM of the Gradle process/daemon under the current environment. If the build configures a Java toolchain, compiler tasks may use a different JDK.

Places that can affect the JVM running Gradle include:

- `JAVA_HOME` and `PATH`.
- `org.gradle.java.home` in `gradle.properties`.
- Gradle JVM selected in the IDE.
- Wrapper/Gradle version and Gradle's own JVM compatibility limits.

An IDE may use a different Gradle JVM from the terminal. Therefore, if a build works in the terminal yet fails in the IDE (or vice versa), compare the Gradle JVM selected in both places.

### 5.3. Checking the Maven JVM

```bash
./mvnw --version
```

Maven prints the Java version and Java home used by the Maven process. This is important because the compiler plugin defaults to using the compiler from the JDK running Maven.

If Maven is configured to use a toolchain or fork a separate compiler, you also need to check the JDK selected by that mechanism. `mvnw --version` alone does not prove every forked plugin uses the same JDK.

### 5.4. Checking Java toolchains

Gradle can select a JDK via toolchain configuration. Maven can use the Maven Toolchains Plugin and `toolchains.xml`. Thus, read the build configuration to determine the actual compiler rather than looking only at `JAVA_HOME`.

## 6. Configuring Java Toolchains in Gradle

### 6.1. Selecting a JDK for the project

Kotlin DSL:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

Groovy DSL:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Toolchains tell Gradle to select a JDK with a matching version for supported Java tasks. The JDK can be discovered locally on the machine or provisioned automatically if the build has an appropriate resolver configured and environment policy allows it.

### 6.2. Setting an explicit release target

If the build uses JDK 21 to compile yet needs to support a Java 17 runtime, you can configure the toolchain and release separately:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
```

In this example, the toolchain selects a JDK 21 compiler, while `options.release` instructs the compiler to conform to Java 17 for language, bytecode, and Java SE APIs. External dependencies must still be checked for Java 17 compatibility.

If the goal is to compile and run on Java 21, set both toolchain and release to 21 or configure accordingly per build policy. The important thing is choosing deliberately and avoiding unclear default source/target settings.

### 6.3. Gradle daemon JVM is not always the compiler JDK

Toolchains separate the JDK running Gradle from the JDK used for Java compilation. For instance, the Gradle daemon can run on JDK 17 while JavaCompile uses JDK 21. However, a Gradle version still has its own requirements on which JVM can run Gradle itself; toolchains do not allow an old Gradle version to run on every newer JDK.

When encountering compatibility errors, check all of:

- Gradle Wrapper version and the JVM running Gradle.
- Selected toolchain JDK.
- `options.release`, `sourceCompatibility`, and `targetCompatibility`.
- The JDK used by test workers or forked plugin processes if configured separately.

### 6.4. Checking discovered toolchains

Gradle can locate JDKs via installation paths and toolchain resolver configurations. If no matching JDK is found, tasks may report no matching toolchain.

Troubleshooting steps:

1. Determine which Java release the project requires.
2. Check whether the corresponding JDK is installed.
3. Check whether Gradle detects the installation path.
4. Check auto-download/resolver configuration if the project uses toolchain provisioning.
5. Confirm the CI environment has permission to download or already has the required JDK installed.

Do not change the project's Java version just to match whatever JDK happens to be installed on a machine. Cross-check the project's runtime requirements and support policy.

## 7. Configuring the Compiler in Maven

### 7.1. Using `maven.compiler.release`

Example in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>${maven.compiler.release}</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`release` instructs the compiler to emit bytecode and restrict Java SE APIs to the target release. A compiler JDK supporting that release is required. For example, targeting release 17 requires Maven to use a compiler JDK new enough to support `--release 17`.

### 7.2. Do not set only `source` and `target`

Legacy configurations often contain:

```xml
<maven.compiler.source>17</maven.compiler.source>
<maven.compiler.target>17</maven.compiler.target>
```

These two properties control source and target, yet lack the full API guarantees of `release`. For JDK 9 and newer, prefer configuring `release` when the goal is compatibility with a specific Java release.

### 7.3. Maven Toolchains

If the Maven process runs on one JDK while the project needs a different compiler JDK, the Maven Toolchains Plugin can select the proper JDK for toolchain-aware plugins.

The user's toolchains file is commonly configured at `~/.m2/toolchains.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Example plugin configuration in POM:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-toolchains-plugin</artifactId>
            <version>3.2.0</version>
            <executions>
                <execution>
                    <goals>
                        <goal>toolchain</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <toolchains>
                    <jdk>
                        <version>17</version>
                    </jdk>
                </toolchains>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Toolchain selection must match `provides` metadata and an actual JDK path. The example above illustrates the structure; vendor name and installation path must be adapted to the machine/CI. Never commit an individual developer's local JDK path into a shared POM.

### 7.4. Maven JVM and compiler toolchain

`./mvnw --version` shows the JDK running Maven. Toolchains can choose a different JDK for the compiler plugin if the plugin supports it and is configured properly. Without toolchains, the compiler usually comes from the JDK running Maven (unless a separate fork/executable is configured).

When Maven compiles with the wrong version, check `JAVA_HOME`, Maven Wrapper, `toolchains.xml`, compiler plugin version, and release configuration. Do not just look at `java -version` in another terminal.

## 8. Dependency Paths: Compile Classpath and Runtime Classpath

A common compilation error occurs when the compiler cannot find a class or package imported by the source code.

### 8.1. Compile classpath

The compile classpath holds the classes needed for the compiler to check source code. Example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
```

To compile, `slf4j-api` must be present on the compile classpath of the corresponding source set.

### 8.2. Runtime classpath

The runtime classpath holds classes needed when the application or tests run. A dependency present only on the runtime classpath cannot necessarily be imported in source code.

Gradle example:

```kotlin
dependencies {
    runtimeOnly("org.postgresql:postgresql:42.7.4")
}
```

If source code directly imports `org.postgresql.Driver`, declaring `runtimeOnly` may be insufficient for compilation. If only JDBC APIs are used in source and the driver is loaded at runtime, `runtimeOnly` may be the right choice.

### 8.3. Common Gradle configurations

| Configuration | General purpose |
|---|---|
| `implementation` | Dependency needed for module compile/runtime, not exposed as compile API to Java Library consumers |
| `api` | Dependency exposed on the compile API of library consumers |
| `compileOnly` | Needed for compilation, not automatically added to the module's runtime |
| `runtimeOnly` | Needed at runtime, not needed to compile source directly |
| `testImplementation` | Dependency used to compile and run tests |
| `testRuntimeOnly` | Dependency needed only when executing tests |
| `annotationProcessor` | Processor used during compilation of the main source set |
| `testAnnotationProcessor` | Processor used during compilation of the test source set |

Configuration names may vary when a project uses plugins or custom source sets. Inspect actual configurations rather than assuming every project shares the exact same layout.

### 8.4. Common Maven scopes

| Scope | Project compile | Project runtime | Test |
|---|---|---|---|
| `compile` (default) | Yes | Yes | Yes |
| `provided` | Yes | Not provided by application runtime under this scope | Yes |
| `runtime` | Not used to compile main source | Yes | Yes |
| `test` | No | No | Yes |
| `system` | Yes via configured local path | Per scope semantics, depends on local file | Yes |

`system` is generally discouraged because it introduces dependence on local files and hurts reproducibility. Use standard repositories and dependency metadata.

## 9. Diagnosing `package ... does not exist`

Example message:

```text
error: package com.fasterxml.jackson.databind does not exist
import com.fasterxml.jackson.databind.ObjectMapper;
```

The compiler cannot find the package containing `ObjectMapper`. Possible causes include:

- Dependency not declared.
- Wrong `groupId`, `artifactId`, or version.
- Dependency declared in a configuration not on the compile classpath.
- Dependency declared only in another module while the current module does not depend on it.
- Repository lacks the artifact or is not configured.
- Dependency was excluded or replaced by a resolution rule.
- Build is running offline and the artifact is not cached.
- Source set or module path is configured differently than expected.

Inspection steps:

1. Look up the imported class/package name and identify the artifact providing it.
2. Confirm the dependency is in the build file of the right module.
3. Check whether the configuration/scope grants compile visibility.
4. Inspect the dependency graph or compile classpath.
5. Check repositories, credentials, network, and cache.
6. Check exclusions, constraints, and dependency substitutions if the artifact still does not appear.

Do not rush to add the same dependency to every module. Declare it only in modules whose sources directly require that API, or expose it via `api` when types from the dependency appear in the public API.

## 10. Diagnosing `cannot find symbol`

Example:

```text
error: cannot find symbol
    ObjectMapper mapper = new ObjectMapper();
    ^
  symbol:   class ObjectMapper
  location: class OrderJsonReader
```

This message can result from a missing dependency, yet can also be a naming or source-scope error. Check:

- Does the class/method/field exist in the dependency version being used?
- Is the import package and capitalization exact?
- Does the current module have the required compile dependency?
- Are you accidentally using an API introduced only in a newer version?
- Were generated sources created before compilation?
- Does the source set include the file declaring that class?
- If the class belongs to another module, is the package exported and does the module have the proper `requires`?

If the dependency is present yet the class does not exist in that version, the compiler still reports cannot find symbol. In that case, identify which version introduced the API and select a compatible version rather than just adding another repository.

## 11. Inspecting the Dependency Graph with Gradle

### 11.1. Viewing the compile classpath

```bash
./gradlew :application:dependencies --configuration compileClasspath
```

This command prints the dependency graph of the compile classpath in project `application`. Check whether the artifact appears and which version is selected.

For tests:

```bash
./gradlew :application:dependencies --configuration testCompileClasspath
```

If the error occurs only when compiling tests, inspect the test configuration instead of checking only the main source compile classpath.

### 11.2. Tracing a specific dependency

```bash
./gradlew :application:dependencyInsight \
    --dependency jackson-databind \
    --configuration compileClasspath
```

`dependencyInsight` shows where the dependency was requested from, which constraints apply, and why Gradle selected that version. This is useful when the dependency is present yet the chosen version lacks the API needed by source code.

### 11.3. Checking repositories and offline mode

If the artifact cannot be downloaded, check repositories configured in Settings/project, resolution messages, and network. A build running with `--offline` uses only artifacts/metadata already in the appropriate cache. If the dependency was never downloaded, offline mode can cause resolution to fail.

Do not fix resolution errors by deleting the cache immediately. First read the message, confirm coordinates, repositories, and network status. Deleting the cache can destroy evidence and force re-downloading all dependencies.

## 12. Inspecting Dependencies with Maven

### 12.1. Viewing the dependency tree

```bash
./mvnw -pl application dependency:tree
```

The dependency tree shows direct and transitive dependencies, versions, scopes, and branches omitted by mediation/exclusions. For compilation errors, pay attention to dependencies with `compile` scope and dependencies managed by a parent/BOM.

You can filter by artifact:

```bash
./mvnw -pl application dependency:tree \
    -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

If the artifact does not appear, check the POM of the exact module, parent, profiles, and dependency management.

### 12.2. Viewing the effective POM

```bash
./mvnw -pl application help:effective-pom
```

The effective POM shows the configuration after Maven applies parents, properties, profiles, and plugin management. This helps when the source POM does not directly declare compiler release or dependency versions yet the build receives another value.

### 12.3. Distinguishing `dependencyManagement` and `dependencies`

`dependencyManagement` manages default versions/scopes when a dependency is declared. It does not automatically put a dependency onto the compile classpath just because the artifact is listed in the management section.

Example of a parent managing Jackson:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The module wanting to use it must still declare:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

If only the `dependencyManagement` block is present, the compiler will not automatically see `ObjectMapper`.

## 13. Dependency Version Errors and API Conflicts

### 13.1. Selected version lacks the API used by source

Source code might be written against Jackson 2.17 APIs while the dependency graph resolves an older version. The compiler then reports `cannot find symbol` for the new method/class.

Check the actual selected version rather than looking only at a version declared in one file. Gradle may pick another version due to conflict resolution, constraints, or platforms. Maven may pick a version through dependency mediation and dependency management.

### 13.2. Dependency conflicts do not always cause compile errors

Two libraries may request different versions of the same module. The build tool selects one version per resolution rules. If the compile API happens to be compatible, the build can still compile; however, runtime may encounter:

- `NoSuchMethodError`.
- `NoSuchFieldError`.
- `AbstractMethodError`.
- Incorrect behavior due to semantic changes.

This is why you need to inspect both the compile classpath and runtime classpath. An error appearing after the application starts is not necessarily a compile bug, even though the root cause may still be a dependency version.

### 13.3. BOMs and dependency constraints

If multiple modules belong to the same release train, use a BOM/platform or dependency constraints to align versions. However, verify that the BOM actually manages the needed artifact and that the project imported/applied the BOM in the right configuration.

Do not force versions by repeating explicit versions across many modules. Centralized configuration reduces version drift and makes resolution reasons easier to trace.

## 14. Classpath and Module Path Errors in JPMS

Java has two common ways to organize class lookup:

- **Classpath:** classes are searched in classpath order; the traditional model without full JPMS module boundaries.
- **Module path:** modules are identified by name, declaring `requires`, `exports`, and encapsulation rules.

If a project has `module-info.java`, errors may relate to the module path rather than simply a missing JAR on the classpath.

### 14.1. `module not found`

Example:

```text
error: module not found: com.fasterxml.jackson.databind
    requires com.fasterxml.jackson.databind;
```

The compiler cannot find the requested module name on the module path. Check:

- Is the dependency JAR on the module path?
- Is the actual module name accurate?
- Does the JAR have `module-info.class`, or is it treated as an automatic module?
- Does `requires` use the right module name?
- Did the build tool configure the module path rather than the classpath as intended?

Maven/Gradle artifact names are not necessarily the same as JPMS module names. Use `jar --describe-module --file path/to/library.jar` to inspect the module name declared by the JAR or the derived automatic module name.

### 14.2. Package is not exported

A module may be found yet the needed package is not exported. The compiler may report that the package is not visible or not exported.

Example:

```java
module com.example.consumer {
    requires com.example.library;
}
```

If `com.example.library` does not export package `com.example.library.internal`, the consumer cannot access that package as a normal module API. Use exported public APIs or change the module design if there is a valid reason.

### 14.3. Classpath and module path are not arbitrarily interchangeable

A JAR that works on the classpath may require adjustments when placed on the module path due to split packages, module names, `requires`, or encapsulation. If the build reports module-related errors, do not simply move JARs into another classpath list without determining which model the project runs under.

## 15. Annotation Processors and Generated Sources

Some libraries not only provide APIs, they also generate code during compilation—for example, Lombok, MapStruct, or metamodel-generating processors.

### 15.1. Error symptoms

Example:

```text
error: cannot find symbol
    return order.getCustomerName();
```

If a method expected to be generated by an annotation processor is missing, the cause may be that the processor is not configured, is incompatible with the JDK, or did not run for the current source set.

### 15.2. Gradle annotation processor configuration

Example:

```kotlin
dependencies {
    compileOnly("org.projectlombok:lombok:1.18.34")
    annotationProcessor("org.projectlombok:lombok:1.18.34")

    testCompileOnly("org.projectlombok:lombok:1.18.34")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.34")
}
```

API dependencies and processors have different roles. Declaring a processor only as `implementation` does not necessarily put it on the annotation processor path used by the compiler.

### 15.3. Maven annotation processors

Maven Compiler Plugin supports configuring annotation processors and processor paths. Exact configuration depends on the plugin version and how the project manages processors. If using `annotationProcessorPaths`, ensure the processor artifact and version can be resolved.

### 15.4. Inspecting code generation output

Gradle and Maven have dedicated generated source directories. Check annotation processing tasks/goals, processor versions, and compiler logs. If generated code is committed to the repository, establish clear conventions to avoid using stale generated sources alongside newly generated ones.

## 16. Encoding, Filename, and Package Errors

Not every compiler error is caused by JDKs or dependencies, yet they can be mistaken for path errors.

### 16.1. Inconsistent encoding

If a file is saved as UTF-8 while the compiler uses a different encoding, non-ASCII characters may be misread or trigger errors. Specify encoding explicitly.

Gradle:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

Maven:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

### 16.2. Filenames and public classes

A public top-level class typically must reside in a file with a matching name. For example, `public class OrderService` must be in `OrderService.java`. If the filename, package, or source directory structure is wrong, the compiler can fail even with complete dependencies.

### 16.3. Packages and source roots

The build tool needs to know which directory is the source root. If `Order.java` declares `package com.example.order` yet sits outside the source directory or in the wrong package hierarchy, the compile task may fail to locate it as expected.

Check source sets/source directories before adding dependencies or changing Java versions.

## 17. Error Lookup and Troubleshooting Table

| Message | Common cause | Where to check first |
|---|---|---|
| `invalid source release: 17` | Compiler JDK is too old for the source level | Compiler JDK, toolchain, source/release |
| `release version 17 not supported` | Compiler JDK does not support `--release 17` | Maven/Gradle compiler JDK and plugin config |
| `Source option 5 is no longer supported` | Legacy compiler plugin/config or overly low default source | Maven Compiler Plugin and release property |
| `class file has wrong version` | Dependency/class compiled with newer Java than compiler can read | Class file version, compiler JDK, dependency version |
| `UnsupportedClassVersionError` | Runtime JVM is too old for the bytecode | Java runtime in the execution environment |
| `package ... does not exist` | Dependency missing from compile path or wrong package | Dependency declaration, compileClasspath/scope, repository |
| `cannot find symbol` | Typo/wrong API, missing dependency/version, or missing generated source | Source, dependency graph, annotation processor |
| `module not found` | Module missing from module path or wrong module name | Module path, `requires`, `jar --describe-module` |
| `package ... is not visible` | Package not exported or module encapsulation | `module-info.java`, `exports` |
| `NoSuchMethodError` | Runtime uses an incompatible API version | Runtime dependency graph and version mediation |
| `Could not resolve ...` | Repository, coordinates, credentials, network, or variant | Resolution log, repositories, dependency metadata |
| Generated method/class missing | Annotation processor did not run or is incompatible | Processor path, plugins, generated source output |

The first message in the log usually carries higher diagnostic value than cascading errors. When one dependency fails to resolve, the compiler can report dozens of missing symbols. Address the root error first before reading the remaining errors.

## 18. Ordered Compilation Error Diagnostic Workflow

When a build reports errors, you can follow these steps:

1. **Identify the failing task/phase.** `compileJava`, `compileTestJava`, Maven `compile`, `testCompile`, or another plugin goal?
2. **Read the first message.** Determine whether the error is about source level, class file version, package, symbol, module, or processor.
3. **Record the build tool's JDK.** Run `./gradlew --version` or `./mvnw --version`.
4. **Identify the actual compiler/toolchain.** Check Gradle toolchains, Maven Toolchains, forked compilers, and IDE settings.
5. **Compare target release.** Check `options.release`, `sourceCompatibility`, `targetCompatibility`, or `maven.compiler.release`.
6. **Identify the artifact providing the missing class.** Find the right dependency and version.
7. **Inspect compile classpath/module path.** Check configurations, scopes, dependency graph, module names, and exports.
8. **Inspect generated sources/annotation processors.** Confirm processors are present, compatible, and invoked.
9. **Inspect repositories and environment.** Check network, offline mode, credentials, profiles, and cache.
10. **Fix one cause and rebuild.** Avoid changing JDK, dependencies, and plugins simultaneously, as it becomes hard to tell which factor solved the error.

If the error appears only in the IDE, compare IDE Project SDK, Gradle JVM/Maven importer JVM, and the terminal. If it appears only in CI, compare CI's JDK/toolchain, Wrapper, profiles, environment variables, and dependency cache with local.

## 19. Example: Gradle Uses the Wrong Compiler JDK

Suppose a project requires Java 17, yet the development machine has JDK 11 in `JAVA_HOME`. The build file configures release 17:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
```

If Gradle has no toolchain configured and uses a JDK 11 compiler, the compile task may report that release 17 is not supported.

Troubleshooting steps:

1. Run `./gradlew --version` to identify the JVM running Gradle.
2. Check `JAVA_HOME` and `javac -version`.
3. Confirm the project actually requires Java 17 rather than Java 11.
4. Install JDK 17 or configure a toolchain so Gradle locates JDK 17.
5. Keep `options.release = 17` if the artifact must remain compatible with Java 17.
6. Re-run compilation in the right environment and verify the runtime target.

If your organization wants to use JDK 21 to build while supporting a Java 17 runtime, set toolchain 21 and release 17. Confirm dependencies and plugins also support that target.

## 20. Example: Dependency Exists at Runtime but Is Missing at Compile Time

A Gradle module declares:

```kotlin
dependencies {
    runtimeOnly("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
```

Yet source code imports:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
```

The compiler does not see `ObjectMapper` on the compile classpath. If source code directly uses Jackson, the dependency needs to be declared with a configuration granting compile visibility, such as:

```kotlin
dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
```

If only a JDBC driver needs to be loaded at runtime and source code uses only `java.sql` APIs, `runtimeOnly` for the driver may be appropriate. Decide based on whether source code directly references types from the dependency.

In Maven, a similar case is a dependency declared with `runtime` scope while main source imports a class from that dependency. Change scope to `compile` if main source truly needs compile visibility and dependency policy permits it.

## 21. Example: Dependency Version Lacks the Method Used

Suppose source code calls a new method added in a newer Jackson version, yet Gradle resolves an older version due to a constraint or transitive dependency.

```java
mapper.someNewMethod();
```

The compiler reports it cannot find the method. Check:

```bash
./gradlew :application:dependencyInsight \
    --dependency jackson-databind \
    --configuration compileClasspath
```

Or Maven:

```bash
./mvnw -pl application dependency:tree \
    -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

If the selected version is lower than the version containing the needed API, update the catalog/platform/parent dependency management according to compatibility policy. If the version is already right, check imports, method names, the actual artifact, and source sets.

Do not manually drop another JAR onto the classpath. Having two versions coexist can make the compiler and runtime pick different ones, causing unpredictable errors.

## 22. IDE and Terminal Use Different Configurations

A project may build in the terminal while showing red errors in the IDE, or compile in the IDE while failing from the command line. The cause is usually that the two environments are using different configurations.

Check in the IDE:

- Project SDK / Project JDK.
- Module SDK or language level.
- Gradle JVM if imported with Gradle.
- Maven importer/runner JDK if using Maven.
- Build and run configurations.
- Annotation processing settings if the IDE runs compilation separately.
- Module dependencies and source roots recognized by the IDE.

When builds are delegated to Gradle/Maven, build tool configuration is normally the authoritative source for compiler and dependencies. If the IDE uses its own internal compiler for build actions, discrepancies with the command line can occur. Align the IDE with the project's Wrapper and toolchain to minimize drift.

## 23. Do Not Fix Errors by Blindly Deleting Cache

When dependency resolution fails, deleting `.gradle`, `.m2`, or global caches is not the first step. Caches may hold valid artifacts and metadata useful for reproducing the error.

Check first:

- Are dependency coordinates accurate?
- Does the repository contain that artifact/version?
- Are credentials or proxies valid?
- Is the build running offline?
- Was the dependency excluded or substituted?
- Is repository metadata broken or changed?

Only consider refreshing cache when there is evidence the cache is corrupted or stale metadata is no longer valid. If a refresh is needed, prefer a narrow scope and record the command used. Deleting caches can force the next build to re-download many artifacts, altering subsequent build times.

## 24. Controlling Java Versions and Dependencies in CI

Errors occurring only in CI usually stem from environment differences. A pipeline can be better controlled by:

- Using the committed Gradle Wrapper or Maven Wrapper.
- Selecting the JDK explicitly in the CI image/setup step.
- Configuring Java toolchains or Maven Toolchains when needed.
- Setting an explicit release target.
- Pinning versions of the compiler plugin and critical plugins.
- Using a Version Catalog, BOM/platform, or Maven dependency management.
- Using dependency locking/verification if required by the project.
- Printing JDK and build tool versions to the log.
- Keeping repositories and credentials consistent across runners.

For example, a diagnostic step can print:

```bash
java -version
javac -version
./gradlew --version
```

Or with Maven:

```bash
java -version
javac -version
./mvnw --version
```

This is initial observational data. If the build uses a different toolchain, inspect the toolchain configuration and corresponding compiler logs.

## 25. Practice Exercise

A Gradle module declares Java release 17. On machine A, `./gradlew compileJava` succeeds; on machine B, the build reports `invalid source release: 17`. At the same time, another module reports `package com.fasterxml.jackson.databind does not exist`.

Determine:

1. Why is `java -version` on both machines insufficient to conclude the compiler JDKs are identical?
2. Which command should be run to inspect the JVM running Gradle?
3. How do Java toolchains resolve differences between the Gradle daemon JVM and the compiler JDK?
4. How do `source`, `target`, and `--release` differ?
5. If a JDK 11 compiler receives a request for release 17, what needs to be changed?
6. Which configuration must the Jackson dependency be in if main source imports `ObjectMapper`?
7. Which Gradle commands inspect `compileClasspath` and why a Jackson version was chosen?
8. If using Maven, is `runtime` scope sufficient for main source importing that class?
9. If source imports a JPMS module yet reports `module not found`, what should be checked besides artifact coordinates?
10. If the error occurs only in CI, which environment details should be recorded?

You can create a small project with a Java toolchain and one dependency. Try setting the release target higher than the compiler JDK to observe the error, then pick a compatible toolchain. Next, switch the dependency from `implementation` to `runtimeOnly` and run compile to observe the difference between compile classpath and runtime classpath. Practice similarly in Maven by changing compiler release and dependency scope.

## 26. Principles for Handling Compilation Errors

- Identify the failing task or phase before editing configuration.
- Distinguish the JDK running the build, the compiler/toolchain JDK, and the target Java runtime.
- Use `--release` or corresponding release configuration when compatibility with a specific Java version is required.
- Pin the Wrapper and compiler plugin for consistent builds.
- Inspect the compile classpath, runtime classpath, and module path according to the specific error.
- Declare dependencies in the module that actually uses the API; select the appropriate scope/configuration.
- Use `dependencyInsight`/`dependency:tree` to verify the selected version rather than only reading declared versions.
- Inspect annotation processors and generated sources when missing symbols are expected to be generated.
- Determine whether the IDE and CI are using a different JDK/toolchain from the terminal.
- Only refresh cache when there is evidence the cache is the cause.
- Change one factor at a time and rebuild to verify the root cause has been resolved.

Compilation errors due to Java versions usually stem from the compiler not supporting the project's requested release or dependencies compiled with a newer Java version. Errors due to dependency paths usually stem from missing artifacts, incompatible versions, or dependencies placed on the wrong classpath/module path. Reading the message properly, identifying the actual tools in use, and inspecting the graph of the right source set will help fix the root cause rather than guessing JDKs or dependencies.
