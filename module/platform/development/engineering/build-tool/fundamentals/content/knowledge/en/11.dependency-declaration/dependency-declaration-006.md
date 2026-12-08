# Runtime-Provided Libraries and Unpackaged Dependencies

A Java application may use libraries that the application itself does not carry inside its release artifact. For example, a web application may call the Servlet API because the servlet container supplies both the API and its implementation at runtime. An application can also be deployed alongside an external `lib/` directory, or run in an environment where shared libraries are pre-installed.

During the build, we still need to declare those libraries so the compiler understands the data types and tests can run. However, we must specify which dependencies are supplied by the deployment environment and which must be packaged or distributed with the application. If configured incorrectly, the application may compile successfully yet fail at startup due to missing classes, or run into version conflicts with libraries provided by the server.

This lesson explains how to declare runtime-provided dependencies in Maven and Gradle, the differences between compile classpath, runtime classpath, and packaged artifacts, and how to inspect the deployment environment.

## 1. What Is a Runtime-Provided Dependency?

A runtime-provided dependency is a library that an application needs to use, yet is not responsible for distributing a copy of inside its release package. Instead, the deployment environment must supply a compatible library when the application runs.

Common examples:

- Servlet API supplied by a servlet container such as Tomcat or Jetty.
- Certain platform APIs supplied by the JDK/JVM.
- Core APIs and libraries supplied by an application server.
- Shared libraries installed in the runtime environment according to the organization's operational conventions.
- Certain native libraries or drivers installed separately on the machine/container and loaded externally at runtime.

The application may need the dependency at compile time to call interfaces, classes, or annotations. Yet at deployment time, the runtime already holds a suitable implementation, so packaging an extra copy is unnecessary.

For example, a web application can compile the following class:

```java
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        response.setContentType("text/plain");
        response.getWriter().println("OK");
    }
}
```

The compiler needs to find the Servlet API to understand `HttpServlet`, `HttpServletRequest`, and `HttpServletResponse`. When the application is deployed to a compatible servlet container, the container supplies the API and required implementation. A typical WAR package should not contain a copy of the Servlet API competing with the one managed by the container.

## 2. Three Concepts to Separate

When calling a dependency "unpackaged," separate three questions:

1. **Does the compiler need the dependency?** If source code references types in the library, the dependency must be on the compile classpath.
2. **Does the application need the dependency when running?** If bytecode needs to load classes or call that API, runtime must provide the corresponding classes on the classpath/module path or via the container's classloader.
3. **Does the release artifact contain the dependency?** This depends on dependency configuration and how the build tool/plugin performs packaging.

These three questions are related, not synonymous. A dependency can be needed at compile time and runtime yet provided by the server, so it is not packaged in the WAR. Conversely, a library can be used at compile time and packaged into a fat JAR. There are also cases where a dependency is needed only at compile time, such as certain annotation processors or code-generation libraries, and not needed when the application runs.

| Need Category | Compile classpath | Application runtime classpath | Packaged inside artifact |
|---|---|---|---|
| Libraries distributed by the application itself | Yes if source code needs it | Yes | Usually inside fat JAR/WAR or distributed separately |
| API provided by container | Yes | Container must provide it | Usually excluded from WAR |
| Compile-only dependency | Yes | No | No |
| Runtime-only dependency not directly referenced by source code | Not necessarily | Yes | Depends on packaging/distribution method |
| Testing dependency | On test compile if tests need it | On test runtime | Not in normal application artifact |

Note: "runtime classpath" in the table means the classpath the application requires in the execution environment. For server applications, some classes may be supplied via container classloaders or modules rather than sitting on a classpath configured by the application itself.

## 3. Maven: The `provided` Scope

Maven has the `provided` scope for dependencies needed during compilation and testing, yet expected to be available in the execution environment. A `provided`-scoped dependency is not placed on the project's regular runtime classpath and is not propagated as a transitive dependency the way `compile` scope is.

Example declaring the Servlet API:

```xml
<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>
</dependencies>
```

With this declaration:

- Main source code can import and compile against Servlet API types.
- Test code can use this dependency on the test classpath.
- The dependency is not placed on the project's regular runtime classpath like a `compile` or `runtime` dependency.
- With the Maven WAR Plugin in standard configuration, `provided` dependencies are not packaged into `WEB-INF/lib`; the servlet container must provide a compatible API.

`provided` is appropriate when the deployment environment is responsible for supplying the dependency. Do not use it merely to shrink JAR size if the application has no other mechanism guaranteeing the library will exist at runtime.

### 3.1. Comparing Common Maven Scopes

| Scope | Compile | Runtime | Test | Transitive propagation | Common Meaning |
|---|---:|---:|---:|---:|---|
| `compile` | Yes | Yes | Yes | Yes | Default scope, needed for the application and dependency consumers |
| `provided` | Yes | Not on regular runtime classpath | Yes | No | API supplied by JDK/container/deployment environment |
| `runtime` | Not for regular main compile | Yes | Yes | Yes | Library needed at runtime without direct source code references |
| `test` | Not for main compile | Not for application runtime | Yes | No | Frameworks and utilities used only when testing |
| `system` | Yes | Per configuration | Yes | No | Local JAR specified via `systemPath`; avoid in standard projects |
| `import` | Not a regular dependency scope | No | No | No | Imports a BOM inside `dependencyManagement` |

The table describes Maven scope behavior at a high level. Specific packaging plugins may have their own rules, and some packaging types such as WAR handle dependencies according to the corresponding plugin's conventions.

### 3.2. Why Does `provided` Not Propagate Transitively?

Suppose library `web-module` declares the Servlet API with `provided` scope. Another application depending on `web-module` should not by default receive the Servlet API as a transitive runtime dependency, because the web library is designed to run in an environment that already supplies that API.

This forces the deployed application to understand its target environment and declare the dependencies needed for its own compilation/testing if required. This is intentional behavior: container-provided dependencies should not be pulled into every consumer like regular application libraries.

If a library exposes an API whose method signatures use types from a dependency, carefully consider how to declare and document the consumer's runtime/compile requirements. Dependency scopes and metadata must reflect the actual contract of the library.

### 3.3. `provided` in a WAR

For web applications, the Maven WAR Plugin packages dependencies according to WAR rules. Dependencies with `provided` scope are normally omitted from `WEB-INF/lib`, since the container already provides APIs such as Servlet.

A typical WAR has a structure resembling:

```text
order-web.war
├── WEB-INF/
│   ├── classes/
│   │   └── vn/acme/web/HealthServlet.class
│   ├── lib/
│   │   ├── application-library.jar
│   │   └── logging-library.jar
│   └── web.xml                 # if the project uses a deployment descriptor
└── ...
```

The Servlet API does not reside in `WEB-INF/lib` when marked `provided`; the container supplies the API classes and corresponding runtime. Regular application dependencies are still packaged according to WAR configuration.

Do not confuse `provided` with the dependency existing nowhere. It must be present in the deployment environment, typically via the container/server. If deploying the WAR to an environment that does not supply the corresponding API, the application may fail when loading classes or initializing servlets.

## 4. Gradle: `compileOnly` and Configurations for Container-Provided Runtime

With the Gradle Java plugin, `compileOnly` declares a dependency needed for compilation yet excluded from the application's runtime classpath. This is the configuration commonly used for APIs provided by the runtime environment or libraries needed only at compile time.

Kotlin DSL example:

```kotlin
plugins {
    java
    war
}

repositories {
    mavenCentral()
}

dependencies {
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.0.0")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}
```

Groovy DSL example:

```groovy
plugins {
    id 'java'
    id 'war'
}

repositories {
    mavenCentral()
}

dependencies {
    compileOnly 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}

test {
    useJUnitPlatform()
}
```

Here the Servlet API is present when compiling source code. Jackson is declared `implementation` because the application needs this library at runtime. However, remember that the Java plugin producing a standard JAR does not automatically embed all `implementation` dependencies into the JAR; runtime dependencies still must be distributed appropriately. If using the WAR plugin, regular runtime dependencies are placed in `WEB-INF/lib`, while `compileOnly` is not packaged.

### 4.1. Comparing Gradle Configurations

| Configuration | Main compile | Application runtime | Purpose |
|---|---:|---:|---|
| `implementation` | Yes | On runtime classpath | Internal implementation and runtime dependency |
| `api` (Java Library plugin) | Yes and exposed to compile consumers | Per runtime dependency graph | Dependency forming part of the library's public API |
| `compileOnly` | Yes | No | API/library needed only at compile time or supplied by runtime |
| `compileOnlyApi` (Java Library plugin) | Yes; exposed to compile consumers | Not placed into runtime graph solely by this configuration | Compile-only dependency appearing in public API that consumers need at compile time |
| `runtimeOnly` | Not for regular main compile | Yes | Drivers, providers, or libraries needed only at runtime |
| `testImplementation` | Not for main compile | Not for application runtime | Dependencies for test code |
| `testRuntimeOnly` | Not for test compile | On test runtime | Dependencies needed only when running tests |

Configuration names and relationships can be extended by plugins. This table describes representative configurations of the Gradle Java/Java Library plugins.

### 4.2. `compileOnly` Does Not Replace `runtimeOnly`

These two configurations address two different needs:

- `compileOnly`: source code needs the library to compile, yet the application does not require that dependency from the Gradle-generated runtime classpath.
- `runtimeOnly`: source code does not need that dependency to compile, yet runtime needs it.

JDBC driver example:

```kotlin
dependencies {
    implementation("org.springframework:spring-jdbc:6.1.14")
    runtimeOnly("org.postgresql:postgresql:42.7.4")
}
```

The PostgreSQL driver can be loaded via the JDBC service provider mechanism at runtime, so source code does not necessarily reference driver classes directly. However, the driver must be on the runtime classpath or provided by the environment. This case differs from a Servlet API provided by a container.

### 4.3. `providedCompile` and `providedRuntime` of the Gradle WAR Plugin

When using the Gradle WAR plugin, you may encounter the `providedCompile` and `providedRuntime` configurations:

- `providedCompile`: dependency needed to compile the web application yet provided by the container, so it is not packaged into the WAR.
- `providedRuntime`: dependency needed in the web application's runtime yet provided by the deployment environment, so it is also not packaged into the WAR.

Example:

```kotlin
dependencies {
    providedCompile("jakarta.servlet:jakarta.servlet-api:6.0.0")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    providedRuntime("org.example:container-integration-api:1.0.0")
}
```

Exact configuration names and behaviors should be checked against the project's Gradle WAR plugin version. For Java projects not building a WAR, `compileOnly` is typically the appropriate configuration for describing compile-only dependencies.

## 5. Unpackaged Dependencies Do Not Mean Standard JARs Automatically Bundle Dependencies

An important misconception is thinking that only `provided` or `compileOnly` dependencies are left out of a JAR. In reality, a standard JAR produced by the Java plugin or Maven JAR Plugin typically contains only the project's own classes and resources; dependencies are usually not embedded inside that JAR.

For example, a project declares:

```kotlin
dependencies {
    implementation("com.google.guava:guava:33.3.1-jre")
}
```

Gradle places Guava onto the project's runtime classpath. Yet the standard `jar` task does not copy all of Guava into the JAR. When deploying, you need to distribute Guava using one of these approaches:

- Place dependency JARs in a `lib/` directory and configure the runtime classpath.
- Use a launcher script or deployment mechanism to build the classpath.
- Package the application into a fat JAR/uber JAR using an appropriate plugin.
- Use framework packaging that produces an executable archive with its own dependency-loading mechanism.
- Deploy to an environment with conventions for supplying dependencies.

The differences are:

- **Dependencies excluded from the project's runtime classpath**: e.g., Maven `provided`, Gradle `compileOnly`.
- **Dependencies present on the runtime classpath yet absent from a standard JAR**: e.g., Gradle `implementation` or Maven `compile` when building a plain JAR.
- **Dependencies embedded/packaged with the application**: e.g., fat JAR, Spring Boot executable JAR, or WAR containing dependencies in `WEB-INF/lib`.

Therefore, when inspecting an artifact, examine both the dependency configuration and the packaging plugin/task being used.

## 6. Ways to Distribute Dependencies Outside the Artifact

If dependencies do not reside inside the main artifact, the deployment system needs a plan to supply them.

### 6.1. `lib/` Directory and Classpath

A traditional approach is distributing the application alongside its dependency JARs:

```text
distribution/
├── app.jar
├── lib/
│   ├── commons-lang3.jar
│   ├── jackson-core.jar
│   └── jackson-databind.jar
└── bin/
    └── run.sh
```

The launcher can set the classpath:

```bash
java -cp "app.jar:lib/*" com.example.Main
```

On Windows, the classpath separator is a semicolon:

```bat
java -cp "app.jar;lib/*" com.example.Main
```

The JVM searches for classes in the declared locations. If a dependency is missing or has an incompatible version, the application may hit `ClassNotFoundException`, `NoClassDefFoundError`, or linkage errors such as `NoSuchMethodError`.

### 6.2. Manifest `Class-Path`

A JAR can declare `Class-Path` in its manifest to reference external JARs. Example:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Class-Path: lib/commons-lang3.jar lib/jackson-databind.jar
```

Paths in `Class-Path` are interpreted relative to the location of the JAR containing the manifest. The referenced dependencies still have to be distributed at the corresponding locations. The manifest does not embed those libraries into the JAR.

### 6.3. Fat JAR or Executable Archive

A fat JAR (also called an uber JAR in some tools) bundles the application and runtime dependencies into a single artifact or organizes them in a special archive structure.

Several ways to build one:

- Maven Shade Plugin or Maven Assembly Plugin.
- Gradle Shadow Plugin.
- Spring Boot `bootJar`.

For example, with Spring Boot, an executable JAR typically holds runtime dependencies inside its own archive structure and uses Spring Boot's launcher to load them. It is not the same as a plain Java JAR with only `.class` files at the root.

A fat JAR is convenient at deployment because it reduces the number of files to distribute. However, bundling libraries can create issues with duplicate resources, service descriptors, JAR signatures, licenses, classloaders, or native libraries. Use an appropriate plugin and configuration, and inspect the final artifact.

### 6.4. Platform-Provided Runtime

In a server/container environment, the platform may supply APIs or shared libraries. The application packages only its own dependencies and relies on the container for the provided APIs.

Example:

```text
Servlet container
├── Servlet API / container implementation
├── Container classloader
└── Application deployment
    └── order-web.war
        ├── WEB-INF/classes/
        └── WEB-INF/lib/
            ├── application-library.jar
            └── logging-library.jar
```

In this case, the Servlet API does not need to be copied into `WEB-INF/lib`. However, the container must actually be compatible with the API the application compiled against.

## 7. Choosing the Right Scope for the Deployment Environment

The decision to use `provided` or `compileOnly` must rest on the runtime contract:

1. Determine who is responsible for supplying the dependency: the application, container, JDK, or another infrastructure component.
2. Determine on which compile, test, and runtime classpaths the dependency is needed.
3. Determine whether the packaging plugin includes the dependency in the artifact.
4. Confirm the deployment environment has a compatible version.
5. Test the application running in the actual environment or an equivalent simulated environment.

Servlet API example:

| Component | Responsibility |
|---|---|
| Build | Have the Servlet API on the compile classpath |
| Unit/integration tests | Need a suitable test runtime if tests instantiate servlet/container APIs |
| WAR | Do not package Servlet API if supplied by the container |
| Servlet container | Supply compatible API and implementation |
| Deployment | Ensure the container supports the exact Jakarta Servlet version the application requires |

Do not look only at the dependency version in the POM/build file. Check the actual platform version. For example, an application compiled against Jakarta Servlet API 6 requires a container supporting that corresponding Servlet version. If an older server only provides an earlier Servlet API, declaring `provided` will not automatically upgrade the server.

## 8. Distinguishing JDK-Provided APIs from External Libraries

Core Java modules supplied by a suitable JDK/runtime do not need to be declared like regular Maven libraries in every project. Examples include `java.base`, `java.logging`, and many standard Java Platform APIs.

However, not every package that once appeared in the JDK remains in the JDK in every version. Several Java EE/CORBA modules were removed from the JDK in modern Java versions; applications may need to declare separate dependencies for those APIs.

For example, some projects previously relied on `javax.xml.bind` from older JDKs. On newer JDKs, JAXB is no longer supplied the same way and projects must declare the corresponding API/runtime implementation if they use it.

Therefore:

- Check whether the API belongs to Java SE/JDK of the target version.
- Check the module system if the project uses `module-info.java`.
- Do not assume a package is available just because it was present on a developer's JDK.
- For APIs outside the JDK, declare the dependency and clearly determine who provides the runtime implementation.

## 9. Risks When Runtime Provides the Wrong or Missing Dependency

Successful compilation proves only that the compiler found the required types on the compile classpath. It does not prove the deployment environment has compatible libraries.

Common errors:

| Error | Possible Cause | Resolution |
|---|---|---|
| `ClassNotFoundException` | Classloader cannot find the requested class | Check classpath, `lib/` directory, container, and packaging |
| `NoClassDefFoundError` | Required class absent at runtime or failed to initialize due to a prior error | Check root cause in stack trace, inspect runtime dependencies |
| `NoSuchMethodError` | Runtime loaded a version of the class lacking a method the compiled code relied on | Align compile/runtime versions, check classloader and dependency conflicts |
| `NoSuchFieldError` | Runtime class differs in version from compile time | Inspect the actual artifact being loaded |
| `AbstractMethodError` | Runtime implementation does not match the interface/abstract class expected by code | Check API and implementation versions |
| `LinkageError` | Conflict or incompatibility when linking classes | Inspect classloaders, duplicate classes, and versions |
| `UnsupportedClassVersionError` | Java runtime is older than the bytecode | Use an appropriate runtime or compile with a lower Java target |

One common cause is the container supplying a different API version from the one used during compilation. Another cause is the application accidentally packaging its own copy of the API, causing the classloader to load classes from an unintended source.

## 10. Checking Whether a Dependency Is Packaged

Do not rely solely on scope names. Inspect the final artifact and runtime classpath.

### 10.1. Checking Maven

View the dependency tree:

```bash
./mvnw dependency:tree
```

View the runtime classpath resolved by Maven:

```bash
./mvnw dependency:build-classpath -Dmdep.outputFile=runtime-classpath.txt
```

This command requires the appropriate Maven Dependency Plugin and may need classpath scope configured if targeting a different scope. To inspect a WAR, open the archive as a ZIP and check `WEB-INF/lib/`:

```bash
jar --list --file target/order-web.war
```

If the Servlet API is marked `provided`, you should normally not see `jakarta.servlet-api-*.jar` inside `WEB-INF/lib` of a WAR built under standard configuration.

### 10.2. Checking Gradle

Inspect dependencies of compile/runtime configurations:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

Find why a dependency appears in the runtime graph:

```bash
./gradlew dependencyInsight \
    --dependency jakarta.servlet-api \
    --configuration runtimeClasspath
```

Inspect WAR contents:

```bash
jar --list --file build/libs/order-web.war
```

With the Gradle Java plugin and WAR plugin, compare `compileOnly`, `providedCompile`, or `providedRuntime` configurations against the actual artifact structure. For regular JARs, the `jar` task does not automatically package all runtime dependencies; check the launcher or packaging plugin if dependencies must be distributed outside the JAR.

### 10.3. Checking Which Class Is Actually Loaded

When suspecting runtime is loading the wrong version of a library, you can inspect the class-loading source. With modern Java, the following option logs class loading:

```bash
java -Xlog:class+load=info -jar app.jar
```

The log can show where classes are loaded from. In a container environment, collecting logs may require configuration through server startup options. This is useful evidence when multiple versions with the same name exist on the classpath or across multiple classloaders.

## 11. Testing When Dependencies Are Provided Externally

A unit test may pass on a developer's machine because the IDE or test runner happens to put the dependency onto the classpath, yet the deployed artifact lacks a runtime provider. Test and verify deployments against the actual target environment.

Some approaches:

- Use separate test dependencies for test runtime if tests need a framework or implementation not included in the production artifact.
- Use an embedded container or integration tests to confirm API/behavior in a production-like environment.
- Run smoke tests after deploying the WAR to the exact container type.
- Confirm the container and API versions are compatible with compile dependencies.
- Inspect the packaged artifact rather than relying on the IDE's classpath.

For example, marking Servlet API `provided` for compilation does not create a servlet container for unit tests. If tests need to run a servlet lifecycle, the project must supply an appropriate test runtime or use a test container. That test runtime part does not need to go into the production WAR.

## 12. Avoiding Duplicate Packaging of Platform Libraries

Putting a container-provided dependency inside a WAR can cause classloader conflicts. For example, the container already has the Servlet API yet the WAR carries another API copy. Consequences depend on the server's classloader policy: it may use the container's classes, use the application's classes, or raise type-incompatibility errors across classloaders.

Practical rules:

- Read the container's documentation to know which APIs it supplies.
- Mark container-provided APIs with the corresponding scope/configuration.
- Do not package internal server implementation libraries unless deployment documentation explicitly requires it.
- Keep application-specific libraries in the WAR/JAR or distribute them via the chosen mechanism.
- Inspect the dependency tree and archive contents after building.
- Do not use `provided` to hide a runtime dependency that the real environment does not supply.

## 13. Settings Easily Confused with Runtime-Provided Dependencies

### `optional` in Maven

`optional` controls whether a dependency propagates to consumers as a transitive dependency. It does not mean the dependency is container-provided, nor does it automatically exclude the dependency from every artifact.

Example:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>metrics-adapter</artifactId>
    <version>1.2.0</version>
    <optional>true</optional>
</dependency>
```

Consumers do not automatically receive an optional dependency as a transitive dependency. If an application needs that adapter, it must declare it explicitly. `optional` is information about dependency propagation, whereas `provided` is a scope indicating the runtime environment is responsible for supplying it.

### `exclusions` in Maven

`exclusions` removes a transitive dependency from a specific dependency's dependency graph. It does not provide a replacement library. If you exclude a library that the application still needs, you must ensure another dependency or the runtime environment supplies the corresponding classes.

### `runtimeOnly` in Gradle and `runtime` Scope in Maven

These two settings describe dependencies needed at runtime yet not needed on the main compile classpath. They do not mean an external environment already supplies the dependency. When using them, the application or distribution package remains responsible for placing the dependency onto the runtime classpath.

### `system` Scope in Maven

`system` requires a JAR at a local path specified by `systemPath`. It typically makes builds hard to reproduce across machines and is not recommended for regular dependencies. Use a Maven repository or a clear artifact distribution mechanism instead of relying on local paths.

## 14. Complete Example: A WAR Relying on a Servlet Container

Suppose a team develops `order-web` and deploys it to a Jakarta Servlet 6-compatible servlet container. The POM can declare:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.acme.order</groupId>
    <artifactId>order-web</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>

        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
        </dependency>
    </dependencies>
</project>
```

In this example:

1. The Servlet API is present for compilation and testing.
2. The WAR plugin excludes the Servlet API from `WEB-INF/lib` according to provided rules.
3. Jackson is an application library, so it is included in the WAR according to regular dependency/packaging configuration.
4. The deployment container must supply a compatible Servlet API.
5. At runtime, the container loads the application and provides the necessary Servlet classes.

If the team moves the application to a runtime that does not provide the Servlet API, they need to change the architecture or packaging so that runtime has the necessary API/implementation. Simply changing the scope in the POM without preparing the corresponding runtime will not solve the problem.

## 15. Workflow for Deciding Scope and Packaging

When adding a new dependency, you can follow these steps:

1. Does main source code import or reference types from the dependency? If yes, the dependency is needed on the compile classpath.
2. Does the application need that class when running? If no, it may be compile-only or an annotation processor; if yes, determine who supplies it.
3. Does the server/container environment guarantee supplying the right API and version? If yes, consider `provided`/`compileOnly` or the corresponding configuration.
4. If the application is responsible itself, choose an appropriate runtime scope and ensure the dependency is distributed with the application.
5. Check the packaging plugin: plain JAR, WAR, fat JAR, and executable archives have different rules.
6. Inspect the artifact and run smoke/integration tests in a production-like environment.

Condensed decision diagram:

```text
Does the application need the dependency at runtime?
          |
      +---+---+
      |       |
     No      Yes
      |       |
 compile-only | Does runtime provide the dependency?
              |
          +---+---+
          |       |
         Yes     No
          |       |
      provided   Application must distribute the dependency
      /compileOnly  via runtime classpath or packaging
```

This is an initial selection guide. For libraries used by consumers, public APIs, annotation processors, native libraries, and container plugins, check the specific rules of your build tool and runtime as well.

## 16. Things to Remember

- A runtime-provided dependency may still be needed on the compile classpath so the compiler understands the API.
- Maven `provided` is for dependencies present at compile/test time yet supplied by the runtime environment; this scope does not propagate transitively like `compile`.
- Gradle `compileOnly` places a dependency on the compile classpath without putting it on the application's runtime classpath.
- The Gradle WAR plugin has `providedCompile` and `providedRuntime` configurations for container-provided dependencies.
- `implementation` or Maven `compile` does not mean a dependency is automatically embedded in a plain JAR; the packaging plugin decides archive contents.
- `runtimeOnly`/Maven `runtime` describes a dependency needed at runtime, yet the application still must distribute it if the environment does not supply it.
- `optional` and `exclusions` control dependency propagation/graph, not the same thing as `provided`.
- Inspect the dependency tree, runtime classpath, and JAR/WAR contents to confirm whether a dependency is packaged.
- The deployment environment must provide the right API/version; successful compilation does not guarantee runtime compatibility.

When choosing a scope for a library, start from who is responsible for supplying the dependency in the execution environment. If the container is responsible, clearly declare the dependency as compile-only/provided and confirm the container has a compatible version. If the application is responsible, ensure the dependency is present on the runtime classpath or inside the release package. Finally, inspect the actual archive and test in the intended deployment environment to avoid missing classes or version conflicts.
