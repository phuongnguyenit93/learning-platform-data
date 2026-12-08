# Compile, Runtime, and Test-Only Dependencies

A Java project typically uses many libraries: libraries providing data types and APIs for application code, database connection drivers, web frameworks, logging libraries, testing frameworks, and tools used only during the build. Not every library needs to be present at every stage.

When declaring a dependency, you must determine **when the library is needed**:

- **Compile time:** the compiler needs the library to resolve classes, interfaces, methods, and data types referenced in source code.
- **Runtime:** the JVM or application needs the library during execution, even though the source code may not directly reference specific classes of that library.
- **Test compile/runtime:** test code needs the library to compile or run tests.
- **Build time:** a tool such as an annotation processor, compiler plugin, or code generator needs the library to perform build work.

Choosing the right scope or configuration ensures the classpath at each stage contains only the necessary libraries. This reduces unnecessary dependencies, prevents packaging the wrong libraries, clarifies runtime provisioning responsibilities, and limits version conflicts.

## 1. How Do Compile Time and Runtime Differ?

### 1.1. Compile Time

When compiling Java, the compiler needs to know the types used by the source code. If class `OrderService` declares a parameter of type `ObjectMapper`, the compiler must find the `ObjectMapper` class on the compile classpath. Otherwise, common errors are `package ... does not exist` or `cannot find symbol`.

Example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class OrderJsonWriter {
    private final ObjectMapper mapper = new ObjectMapper();

    public String write(Object value) throws Exception {
        return mapper.writeValueAsString(value);
    }
}
```

To compile this snippet, the dependency providing `ObjectMapper` must be present on the compile classpath. If the dependency is declared only for runtime, the compiler cannot see that class and cannot compile.

The compile classpath also affects which API version the compiler sees. If there are two versions of the same library, ordering and dependency resolution rules can determine which class is selected. Therefore, declaring the right scope is not enough; you must also check the actual resolved version.

### 1.2. Runtime

After compilation, bytecode may require library classes when the JVM executes. The runtime classpath is the set of classes and JARs that the application can load when running.

A classic case is a JDBC driver. Application code may use only the standard `java.sql` API and call `DriverManager`, while the PostgreSQL driver is loaded when the application connects to the database. The compiler does not need driver-specific classes if source code does not reference those classes directly, whereas runtime needs the driver to establish a connection.

```java
import java.sql.Connection;
import java.sql.DriverManager;

public class DatabaseConnection {
    public Connection open(String url, String user, String password)
            throws Exception {
        return DriverManager.getConnection(url, user, password);
    }
}
```

This code can compile using only the JDBC API included in the JDK. When running, the application needs the corresponding driver on the runtime classpath. If the driver is absent, connecting can fail even though compilation succeeded.

### 1.3. Test Compile and Test Runtime

Test source is separate Java code, usually located in `src/test/java`. It can use libraries that application code does not need, such as JUnit, Mockito, AssertJ, or Testcontainers.

Example:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    @Test
    void appliesDiscount() {
        PriceCalculator calculator = new PriceCalculator();
        assertEquals(90, calculator.finalPrice(100, 10));
    }
}
```

JUnit needs to be present when compiling test sources and when the test runner executes tests. However, the production application does not need JUnit to run. Therefore, this dependency should belong to test scope rather than the application's runtime dependencies.

Some testing libraries split the API needed when compiling tests from the engine/launcher needed when running tests. Build tools can represent them using separate configurations or dependency metadata so the corresponding parts appear on the right classpaths.

## 2. Four Classpaths to Distinguish

In a Java project using a build tool, you can picture the main classpaths as follows:

| Classpath | Typical Components | Who Uses It? |
|---|---|---|
| `compileClasspath` | Dependencies needed to compile application code | Java compiler for `src/main/java` |
| `runtimeClasspath` | Compiled outputs and dependencies needed when running the application | JVM or task running the application |
| `testCompileClasspath` | Main code outputs, application dependencies needed for compilation, and test compile libraries | Compiler for `src/test/java` |
| `testRuntimeClasspath` | Main code outputs, test outputs, and dependencies needed to run tests | Test runner/JVM running tests |

These are configuration names commonly seen in Gradle. Maven has classpaths constructed according to lifecycle and dependency scope, though it does not use these exact configuration names.

A library may appear on one classpath without appearing on another. For example, JUnit typically resides on test compile and test runtime, not on the application's runtime classpath. A JDBC driver may be needed only at runtime. An API supplied by an application server may be needed at compile time without being packaged with the application.

```mermaid
flowchart TD
    A[Dependency declarations] --> B[Compile classpath]
    A --> C[Runtime classpath]
    A --> D[Test compile classpath]
    A --> E[Test runtime classpath]
    B --> F[Compile main sources]
    C --> G[Run application]
    D --> H[Compile test sources]
    E --> I[Run tests]
```

The diagram shows only the roles. Specific relationships between classpaths are determined by the build tool based on dependency scope, configuration, plugins, and project type.

## 3. Maven: Dependency Scopes

In Maven, scope is declared via the `<scope>` element inside a dependency in `pom.xml`. If scope is omitted, Maven uses `compile` by default.

Common scopes:

| Maven scope | Compile main code | Application runtime | Compile/run tests | Propagated as a dependency to projects using the library? |
|---|---:|---:|---:|---|
| `compile` | Yes | Yes | Yes | Yes, according to Maven's dependency mediation rules |
| `provided` | Yes | No | Yes | Not propagated as a regular dependency |
| `runtime` | No | Yes | Yes | Yes, with appropriate runtime scope |
| `test` | No | No | Yes | No |
| `system` | Yes | Not in regular runtime | Yes | No; uses a local path, not recommended |

Maven also has the `import` scope inside `dependencyManagement` for BOMs; this is a special dependency management case, not a scope for adding regular libraries onto the application code's classpath.

### 3.1. `compile`: Dependency Used for Application Code

`compile` is the default scope. Dependencies in this scope are present on the compile classpath, runtime classpath, and test classpaths. They can also propagate to dependent projects according to Maven's dependency resolution rules.

For example, if application code directly calls Jackson's API, declare:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
    <scope>compile</scope>
</dependency>
```

Because `compile` is the default, the scope line can be omitted entirely:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
</dependency>
```

Choose this scope when main code directly references types or APIs of the library and the application also needs that library at runtime.

### 3.2. `provided`: Compilable, Runtime Supplied by the Environment

`provided` is present on the compile classpath and test classpath, but not on the application's regular runtime classpath. Maven assumes the deployment environment will provide that library.

For example, a web application deployed to a servlet container can compile against the Servlet API without needing to package that API as a separate library if the container already provides it:

```xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
```

Only use `provided` when the runtime environment genuinely provides the exact API and a compatible version. If running the application standalone where runtime lacks the Servlet API, the application may encounter class-loading errors.

The `provided` scope also does not propagate as a regular dependency to consuming projects. This is important to remember when creating libraries: downstream projects may need to declare dependencies that the library needs at compile time themselves.

### 3.3. `runtime`: Needed at Runtime, Not Needed to Compile Main Code

`runtime` is absent from the main code's compile classpath, yet present on the runtime classpath and test classpaths.

For example, if source code uses only the JDBC API in the JDK and the driver is discovered automatically at runtime, you can declare the PostgreSQL driver as follows:

```xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.3</version>
    <scope>runtime</scope>
</dependency>
```

If source code directly references driver-specific classes, such as `org.postgresql.ds.PGSimpleDataSource`, then the driver must be present on the compile classpath. In that case `runtime` scope is insufficient; you need a scope suited to main code referencing that API, typically `compile`.

### 3.4. `test`: Only for Testing

A `test`-scoped dependency is present only on the test compile classpath and test runtime classpath. It is absent from the main application's compile or runtime classpaths and is not propagated as a regular dependency.

Example:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
```

Choose `test` scope for testing frameworks, assertion libraries, mocking libraries, and utilities serving only tests. Do not use `compile` just because test sources need that library; doing so places the test library into the application's dependency scope.

### 3.5. `system`: Special Case, Best Avoided

`system` requires specifying a path to a JAR on the machine via `systemPath`. Example:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-library</artifactId>
    <version>1.0</version>
    <scope>system</scope>
    <systemPath>${project.basedir}/lib/legacy-library.jar</systemPath>
</dependency>
```

This approach depends on the file existing at the exact path on each machine, bypasses normal repository mechanisms, and creates difficulties for CI as well as the development team. Whenever possible, install or publish the JAR to an internal Maven repository and declare it like a normal dependency.

### 3.6. `import`: Importing a BOM in Dependency Management

A BOM (Bill of Materials) manages versions for a group of dependencies. Maven allows importing a BOM inside `dependencyManagement` using `type` `pom` and `scope` `import`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.10.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Dependencies can then use versions managed by the BOM:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

`dependencyManagement` manages versions and metadata when a dependency is declared; it does not automatically add every dependency in the BOM to the project. To use a library, you still must declare the corresponding dependency.

## 4. Gradle: Dependency Configurations

Gradle does not call these dependency settings Maven scopes. With the Java plugin, the primary configurations typically include:

| Gradle configuration | Compile main code | Application runtime | Compile tests | Run tests |
|---|---:|---:|---:|---:|
| `implementation` | Yes | Yes | On inherited test classpath | On inherited test classpath |
| `compileOnly` | Yes | No | Can be on inherited compile classpath | Not automatically in runtime |
| `runtimeOnly` | No | Yes | Not a test compile dependency | On inherited test runtime classpath |
| `testImplementation` | No | No | Yes | Yes |
| `testCompileOnly` | No | No | Yes | No |
| `testRuntimeOnly` | No | No | No | Yes |

This is a functional view of the standard configurations. Additional plugins, custom source sets, or project dependencies can introduce further configurations and inheritance relationships.

### 4.1. `implementation`: Needed to Compile and Run

When application code directly uses a library's API and the application needs that library at runtime, use `implementation`:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
```

An `implementation` dependency participates in the compile classpath and runtime classpath of the main source set. With the Java plugin, it is also part of the classpaths needed when compiling and running tests.

If the project is a library and applies the `java-library` plugin, `implementation` also keeps the dependency as an implementation detail: projects consuming the library do not automatically see that dependency on their compile classpath just because it is used inside the library.

### 4.2. `compileOnly`: Needed Only When Compiling

Use `compileOnly` when source code needs an API to compile, while runtime is supplied by the environment or another component.

Example with Servlet API:

```kotlin
dependencies {
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.0.0")
}
```

This is the choice corresponding in intent to Maven's `provided` in many cases. However, dependency propagation behavior and packaging rules between the two tools are not completely identical.

If running the application outside a servlet container, you must supply the appropriate API/runtime yourself. `compileOnly` does not automatically add the JAR to the application's runtime classpath.

With the `java-library` plugin, if a dependency is used only at compile time yet appears in the library's public API and consumers need it to compile, you may need to consider `compileOnlyApi`. This is a configuration of the Java Library Plugin, intended to expose a compile-only API to consumers. Do not use it in place of `compileOnly` for dependencies that are merely internal details.

### 4.3. `runtimeOnly`: Needed Only When Running

Use `runtimeOnly` when the application needs the library during execution but source code does not directly reference that library's API.

```kotlin
dependencies {
    runtimeOnly("org.postgresql:postgresql:42.7.3")
}
```

For example, a JDBC driver can be discovered through the service provider mechanism or loaded by a framework at runtime. If source code references specific classes of the driver, move the dependency to a configuration present on the compile classpath, typically `implementation`.

### 4.4. `testImplementation`: Needed to Compile and Run Tests

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}

tasks.test {
    useJUnitPlatform()
}
```

`testImplementation` places the dependency on the test compile and test runtime classpaths. It does not put JUnit onto the main application's runtime classpath.

If tests use Mockito, AssertJ, or other test libraries, they are typically also declared in `testImplementation`.

### 4.5. `testCompileOnly`: Needed Only to Compile Tests

Some APIs are needed only to compile tests, while during test execution another environment or engine supplies them. In that case you can use `testCompileOnly`.

General example:

```kotlin
dependencies {
    testCompileOnly("com.example:test-annotations:1.0.0")
}
```

Choose this configuration only when you are certain the library does not need to be present when tests execute. If the test runner needs to load that class, use `testRuntimeOnly` or `testImplementation` as needed.

### 4.6. `testRuntimeOnly`: Needed Only When Running Tests

Some test frameworks separate API and engine. Test code can compile thanks to the API already in `testImplementation`, while the engine/launcher is needed at runtime:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter-api:5.10.2")
    testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine:5.10.2")
}
```

This is a declaration style that separates API and engine. In many projects, the aggregate dependency `junit-jupiter` in `testImplementation` already pulls in the required components via metadata; in that case duplicate declarations are unnecessary. Inspect the dependency graph of the version you are using.

## 5. `api` and `implementation` When Building a Gradle Library

If a project only builds an application, `implementation` is usually the choice for main code dependencies. If a project builds a library that other modules will depend on, you need to understand `api` as well.

`api` is provided by the `java-library` plugin. Dependencies declared with `api` are placed on the API compile classpath of projects consuming the library. Use it when types or APIs of the dependency appear in the public API that consumers need to see in order to compile.

Example of a library exposing a Guava type:

```java
package com.example.library;

import com.google.common.collect.ImmutableList;

public class ProductCatalog {
    public ImmutableList<String> productNames() {
        return ImmutableList.of("Book", "Pen");
    }
}
```

If consumers need to compile code calling `productNames()` and see the `ImmutableList` type, the Guava dependency is part of the public API. With the Gradle Java Library Plugin, you can declare:

```kotlin
plugins {
    `java-library`
}

dependencies {
    api("com.google.guava:guava:33.2.1-jre")
}
```

If the library only uses Guava inside its implementation and the public API does not expose Guava types, you should generally use:

```kotlin
dependencies {
    implementation("com.google.guava:guava:33.2.1-jre")
}
```

This distinction helps reduce dependencies exposed on consumers' compile classpaths and limits implementation changes from affecting builds of dependent projects.

You should not pick `api` merely because a dependency is used in source code. Check whether the dependency's types appear in public signatures, public superclasses/interfaces, or annotations that consumers need to resolve.

## 6. Comparing Maven Scopes and Gradle Configurations

The two tools have similar goals, but their models do not map strictly one-to-one.

| Need | Maven | Gradle Java Plugin |
|---|---|---|
| Main code needs at compile and runtime | `compile` (default) | `implementation` |
| Compilable, runtime provided by environment | `provided` | `compileOnly` |
| Needed only when running the application | `runtime` | `runtimeOnly` |
| Used only for compiling test sources and running tests | `test` | `testImplementation` |
| Needed only to compile tests | No common separate equivalent scope; typically use `test` if runtime is also needed | `testCompileOnly` |
| Needed only when running tests | No common separate equivalent scope; typically use `test` | `testRuntimeOnly` |
| API dependency exposed for consumer compilation | `compile` dependencies usually propagate per Maven rules | `api` from the `java-library` plugin |
| Processor running during compilation | Usually configured via compiler plugin/processor path | `annotationProcessor`, `testAnnotationProcessor` |

This is a usage-based selection guide, not a mechanical conversion rule. Maven and Gradle have their own rules regarding transitive dependencies, API visibility, project dependencies, packaging, and plugin classpaths.

When migrating a project from Maven to Gradle or vice versa, check how dependencies are actually used and which classpaths are needed, rather than simply replacing scope names with similar-sounding names.

## 7. Annotation Processors and Build-Time Dependencies

Some libraries are not called when the application runs, but are used by the compiler or build tool to generate code during compilation. A common example is an annotation processor.

Lombok is a frequent example: the compiler needs the processor to process annotations and generate required members during compilation. With Gradle, the processor should be placed in `annotationProcessor`:

```kotlin
dependencies {
    compileOnly("org.projectlombok:lombok:1.18.34")
    annotationProcessor("org.projectlombok:lombok:1.18.34")
}
```

If test sources also use annotations requiring the processor, declare the corresponding configurations as well:

```kotlin
dependencies {
    testCompileOnly("org.projectlombok:lombok:1.18.34")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.34")
}
```

Putting the processor on the regular compile classpath can cause unintended processor discovery, bloat the classpath, or create differences across environments. Using a dedicated processor path makes explicit which libraries are used by the compiler during the build.

With Maven, you can configure `annotationProcessorPaths` on the Maven Compiler Plugin:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <annotationProcessorPaths>
            <path>
                <groupId>org.projectlombok</groupId>
                <artifactId>lombok</artifactId>
                <version>1.18.34</version>
            </path>
        </annotationProcessorPaths>
    </configuration>
</plugin>
```

This example illustrates where to configure the processor. The project may need to declare additional Lombok dependencies for compile/test in a way matching how source code uses annotations and the compiler plugin version.

## 8. Dependency Scopes and Transitive Dependencies

A direct dependency can pull in many other dependencies. For example, a JSON library may depend on annotations or core libraries. The pulled-in dependencies are called **transitive dependencies**.

Build tools resolve scopes/configurations of transitive dependencies according to their own rules. Therefore, declaring a dependency in compile scope does not mean every transitive dependency of it will always appear on every classpath. Scopes combine across dependency layers and can be restricted by `provided`, `test`, optional flags, or exclusions.

### 8.1. Maven: Scope Affects Transitive Propagation

In Maven, a `compile` dependency usually propagates to consuming projects. `provided` and `test` dependencies do not propagate as regular dependencies. `runtime` dependencies propagate with appropriate runtime scope.

This matters when developing a library. If the library uses an API that consumers need in order to compile, determine whether that dependency should be a propagated compile dependency. If the library relies on a runtime supplied by a container, `provided` scope may fit, though consumers must know that environment provides the library.

### 8.2. Gradle: Configurations and API Visibility

In the Gradle Java Library Plugin:

- `api` places the dependency into the consumer's compile API;
- `implementation` keeps the dependency on the project's implementation side;
- `compileOnly` is not placed onto the runtime classpath;
- `runtimeOnly` does not participate in the compile classpath;
- test configurations have their own isolated scope.

Separating `api` and `implementation` helps keep consumer builds insulated from internal dependencies. If a library changes its implementation from library A to B while the public API stays unchanged, consumers generally do not need to recompile just because an implementation dependency changed.

### 8.3. Optional and Exclusions Are Not Scopes

In Maven, `optional` and `exclusions` control how dependencies are propagated or removed from the graph. They do not replace scope.

Optional example:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>database-integration</artifactId>
    <version>1.0.0</version>
    <optional>true</optional>
</dependency>
```

Optional dependencies do not automatically propagate to consuming projects as required dependencies. Consumers must declare them themselves if they use that feature.

Exclusion example:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>2.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>commons-logging</groupId>
            <artifactId>commons-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

An exclusion removes a specific transitive dependency from that branch. Use it only after identifying a conflict or unwanted dependency and confirming an appropriate replacement exists.

In Gradle, you can use constraints, exclusions, or dependency substitution to adjust the dependency graph. Inspect dependency insight before making changes because removing a library can break runtime even if compilation still succeeds.

## 9. Complete Configuration Example for a Java Application

Suppose a web application has the following needs:

- Jackson is used in main code to read/write JSON;
- Servlet API is used to compile controllers, while the servlet container supplies it at runtime;
- PostgreSQL JDBC driver is needed only when the application connects to the database;
- JUnit is used only for testing.

### 9.1. Maven `pom.xml`

```xml
<dependencies>
    <!-- Main code uses the API and the application needs the library at runtime. -->
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>

    <!-- Compile/test need the API; the servlet container provides it at runtime. -->
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>

    <!-- Needed only when the application runs and opens a PostgreSQL connection. -->
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.3</version>
        <scope>runtime</scope>
    </dependency>

    <!-- Used only to compile and run tests. -->
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

### 9.2. Gradle `build.gradle.kts`

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")

    compileOnly("jakarta.servlet:jakarta.servlet-api:6.0.0")

    runtimeOnly("org.postgresql:postgresql:42.7.3")

    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}

tasks.test {
    useJUnitPlatform()
}
```

Both configurations express the same general intent, though you should not assume all dependency propagation and packaging behaviors are identical. When switching tools, inspect the actual runtime classpath and artifact contents.

## 10. Choosing a Scope Based on How Source Code Uses the Library

A useful rule is to check whether source code references the library's API and whether the library must exist in the execution environment.

| Usage Pattern | Typically Appropriate Choice | Reason |
|---|---|---|
| Main code directly calls classes/methods of the library; application needs the library when running | Maven `compile`; Gradle `implementation` | Needed at both compile and runtime |
| Main code references an API provided by the server/container | Maven `provided`; Gradle `compileOnly` | Needed at compile time; deployment environment supplies runtime |
| Main code does not reference driver classes, yet framework loads the driver at runtime | Maven `runtime`; Gradle `runtimeOnly` | Not needed at compile time, needed at runtime |
| Test source calls testing framework APIs | Maven `test`; Gradle `testImplementation` | Needed only for test compile/runtime |
| Tests need only an engine/launcher when running | Configurable via appropriate plugin/dependency; Gradle `testRuntimeOnly` | API not needed at test compile if already supplied separately |
| Compiler needs a processor to generate code | Compiler plugin processor path; Gradle `annotationProcessor` | Needed only during compile/build |

This is a starting rule. For a specific library, read its documentation and examine how the application or plugins load classes.

## 11. Diagnosing Scope-Related Errors

Dependency errors can surface at multiple stages. Identifying the first stage where the error occurs helps narrow down which configuration to check.

| Symptom | Stage | Common Cause | Resolution |
|---|---|---|---|
| `package ... does not exist` | Compile | Dependency missing on compile classpath or wrong version/artifact | Check scope/configuration and dependency graph |
| `cannot find symbol` for an external class | Compile | Dependency not declared properly or version lacks that API | Identify the required JAR and version |
| `ClassNotFoundException` | Runtime/reflection | Class absent from runtime classpath or wrong class name loaded | Check runtime dependencies and class loading mechanism |
| `NoClassDefFoundError` | Runtime | JVM cannot load a required class; may be missing JAR or prior class initialization failure | Inspect full stack trace and runtime classpath |
| `NoSuchMethodError` | Runtime | Class loaded from a version lacking a method expected by bytecode | Inspect dependency conflicts and selected version |
| Tests compile but do not launch | Test runtime | Missing test engine/launcher or test runner configuration | Inspect test runtime classpath and test plugin |
| Application runs in IDE but fails in container | Production runtime | IDE accidentally has a JAR absent from artifact/container, or container supplies a different API version | Inspect artifact and deployment environment runtime |

### 11.1. Distinguishing Dependency Resolution Errors from Classpath Errors

A resolution error occurs when the build tool cannot find an artifact by coordinates/version/repository. A classpath error occurs when the artifact may have been downloaded, yet is absent from the classpath of the stage that needs it.

For example:

- `Could not resolve ...` is usually related to repositories, coordinates, versions, authentication, or networking.
- `package ... does not exist` is usually related to the compile classpath or JAR contents.
- `ClassNotFoundException` is usually related to the runtime classpath or class loading mechanisms.

Do not change scope to fix a resolution error if the real cause is an unreachable repository.

### 11.2. Maven: Inspecting the Dependency Tree

View the entire dependency tree:

```bash
./mvnw dependency:tree
```

Filter by scope:

```bash
./mvnw dependency:tree -Dscope=runtime
./mvnw dependency:tree -Dscope=test
```

Filter by artifact or group when needed:

```bash
./mvnw dependency:tree -Dincludes=org.postgresql:postgresql
```

View the effective POM after inheritance and dependency management:

```bash
./mvnw help:effective-pom
```

### 11.3. Gradle: Inspecting Configuration Dependencies

View the compile classpath:

```bash
./gradlew dependencies --configuration compileClasspath
```

View the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

View test classpaths:

```bash
./gradlew dependencies --configuration testCompileClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

Find why a dependency version was chosen:

```bash
./gradlew dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

In Windows PowerShell, you can write the command on one line or use backticks according to PowerShell rules. Run it from the directory containing the project's Gradle Wrapper.

### 11.4. Checking Actual Runtime

The dependency tree shows which artifacts the build tool resolves. However, the execution environment can add, remove, or replace libraries. When an error occurs only in production, check:

- Does the JAR/WAR contain the necessary dependencies;
- Which dependencies are packaged and which are provided by the container;
- Does the application server's classloader prioritize server libraries or application libraries;
- Is the runtime classpath in the service/container as expected;
- Does the actual dependency version contain the methods/APIs the application requires?

## 12. Common Confusions

### 12.1. Thinking Compile Success Means Runtime Will Succeed

The compiler only checks what is on the compile classpath and configured language/API rules. A `runtimeOnly` or Maven `runtime` library might be missing in the execution environment. Thus, successful compilation does not confirm the application has all libraries needed to run.

### 12.2. Putting Every Dependency in Compile Scope Just to Be Safe

Declaring everything with `compile` or `implementation` can bloat the compile classpath, expose internal dependencies to consumers, and needlessly bring test/build libraries into the application's scope.

Determine the actual role of each library. Use compile+runtime for APIs the application genuinely needs at both stages; use runtime-only when code does not need the API at compile time; use test-only for testing libraries.

### 12.3. Assuming `provided` and `compileOnly` Are Completely Identical

They share a similar goal: compilable yet excluded from the regular runtime classpath. However, dependency propagation rules, test classpaths, packaging plugins, and library project configurations differ. When switching tools, verify consumers and artifacts.

### 12.4. Thinking Test Dependencies Cannot Affect Main Code

If a test framework or test library is mistakenly declared in the application's compile/runtime scope, it may propagate or get packaged unintentionally. Conversely, a dependency needed for tests that is declared only for application runtime may be insufficient to compile test sources.

### 12.5. Using `runtimeOnly` Even Though Source Code References Library Classes

If source contains `import org.vendor.SomeType`, the compiler needs the JAR containing `SomeType`. `runtimeOnly` does not place that JAR on the compile classpath. Use an appropriate compile configuration.

### 12.6. Forgetting Tests Have Their Own Runtime

The test runner needs the JUnit engine, launcher, and potentially drivers or test fixtures. Having a dependency on the test compile classpath does not guarantee it is also on the test runtime classpath. Inspect `testCompileClasspath` and `testRuntimeClasspath` separately.

### 12.7. Confusing Dependency Scope with Version Management

Scope answers at which stage a dependency is used. BOMs, `dependencyManagement`, Gradle version catalogs, and dependency constraints help manage versions. The two topics are related, yet do not replace each other.

## 13. Workflow for Deciding Scope/Configuration

When adding a new dependency, answer in order:

1. Does main source code import or reference types/APIs from the library?
2. Does the application need that library when running?
3. Does the deployment environment provide the library on behalf of the application?
4. Does only test code use the library?
5. Is the library an annotation processor or a tool that runs only during the build?
6. If the project is a library, does the public API expose the dependency's types to consumers?
7. Does the dependency pull in conflicting versions or transitive libraries?
8. Does the final artifact contain the exact needed libraries and exclude the libraries supplied by the environment?

After selecting a scope/configuration, inspect the corresponding classpath via dependency reports and run the appropriate targets. For applications, confirm both test runtime and how the artifact launches. For libraries, check the compile classpath of a sample consumer to ensure the public API has the required dependencies.

## 14. Practice Exercises

### Exercise 1 — Classify Dependencies

For a web application using Jackson, Servlet API, PostgreSQL driver, and JUnit, determine which of `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, and `testRuntimeClasspath` each library needs to be in. Write down the reason for each choice.

### Exercise 2 — Observe Maven Classpaths by Scope

Create a small Maven project and declare:

- one default `compile` dependency;
- one `provided` dependency;
- one `runtime` dependency;
- one `test` dependency.

Run `dependency:tree` with different scopes. Record which dependencies appear in each report and explain why.

### Exercise 3 — Observe Gradle Configurations

In a Gradle Java project, declare `implementation`, `compileOnly`, `runtimeOnly`, `testImplementation`, `testCompileOnly`, and `testRuntimeOnly` with suitable libraries. Run the commands:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testCompileClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

Compare the results and explain why each dependency appears or does not appear.

### Exercise 4 — Reproduce Compile and Runtime Errors

Declare a library only at runtime, yet write main code directly referencing a class from that library. Observe the compile error. Then change the configuration so compilation succeeds. Try removing the JAR from the runtime environment and observe the runtime error.

The goal is to recognize that the compile classpath and runtime classpath are two different sets.

### Exercise 5 — Distinguish API and Implementation

Create a Gradle library that uses a dependency in a public method signature. Compare `api` and `implementation` in the `java-library` plugin. Create a consumer project and observe how the consumer's compile classpath changes.

## 15. Self-Check Questions

1. How does the compile classpath differ from the runtime classpath?
2. Why can a JDBC driver be needed only at runtime?
3. When does a dependency need to be present at both compile time and runtime?
4. What kind of environment is Maven's `provided` scope suited for?
5. Does Maven's `runtime` scope allow the compiler to see the library's classes?
6. Why is JUnit typically declared with `test` scope?
7. How does Gradle's `implementation` differ from `api` in a library using the Java Library Plugin?
8. On which classpath does `compileOnly` differ from `runtimeOnly`?
9. When should you use `testRuntimeOnly`?
10. In which Gradle configuration should an annotation processor be placed?
11. Why is Maven's `system` scope usually unsuitable for team projects?
12. Does a BOM in Maven `dependencyManagement` automatically add dependencies to a project?
13. How can transitive dependencies be affected by scopes, optional flags, and exclusions?
14. Which commands display the Maven dependency tree and Gradle dependency insight?
15. When an application compiles successfully yet reports a missing class at runtime, what should you check?

Once you can classify dependencies into compile, runtime, test, and build time, you can produce lean classpaths suited to each stage's purpose. Declare according to how source code and the actual environment use libraries, then inspect the dependency graph and artifacts to verify your configuration produces the intended behavior.
