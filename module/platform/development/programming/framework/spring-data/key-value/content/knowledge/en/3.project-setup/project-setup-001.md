# Selecting Compatible Java, Spring Framework, and Spring Data Versions

When initializing a Spring Data KeyValue project, version decisions must be made as a unified set. Java determines the build and runtime environment; Spring Framework provides the container and foundational infrastructure; Spring Data adds the repository model, mapping, and data operations. If these components drift out of the compatibility matrix, the project may fail to compile, fail to start, or encounter class linkage errors at runtime.

The easiest way to manage versions in a Spring Boot application is to choose the Spring Boot version first and let Boot's dependency management handle Spring Framework and Spring Data. For applications that do not use Spring Boot, you need to choose Spring Framework and Spring Data according to the official compatibility matrix, and then manage versions with the corresponding BOM.

## 1. Understanding the Role of Each Version

Three version groups are interrelated but address different concerns:

| Component | Role in the Project | What to Verify |
|---|---|---|
| Java JDK | Compiles source code, provides runtime and language APIs | Minimum version required by the selected Spring Boot/Spring Framework; actual JDK used by Maven or Gradle |
| Spring Framework | IoC container, dependency injection, application context, transactions, and core APIs | Version managed by Spring Boot or version compatible with Spring Data |
| Spring Data | Mapping metadata, repository abstraction, template, and store integration | Release train compatible with Spring Framework and Java; KeyValue module version |
| Spring Boot (if used) | Default configuration set, dependency management, and application integration | Boot version supports the Java version in use and properly manages the required Spring modules |

Spring Data KeyValue does not replace Spring Framework. It uses Spring infrastructure to create beans, manage repositories, and wire components together. Likewise, Spring Data KeyValue is not a JDK or a standalone database; it is a module that provides a key–value data access model.

A valid version set must satisfy all of the following conditions simultaneously:

1. The JDK used to run the application meets the minimum requirement of the Spring Boot or Spring Framework version.
2. The Spring Data version belongs to a release train compatible with the Spring Framework version.
3. Spring Data modules within the same application are managed under the same release train.
4. The build tool compiles source code at a Java level matching the target runtime.
5. Dependencies do not pull in multiple conflicting versions due to manual version declarations or third-party libraries.

## 2. Choosing Java Before Locking Build Configuration

Distinguish between the JDK installed on your machine, the JDK Maven/Gradle actually uses, and the Java level to which bytecode is compiled. These three values can differ.

For example, a machine may have multiple JDKs installed. The `java -version` command shows the runtime found via PATH, whereas Maven might be launched with a different JDK due to `JAVA_HOME` or IDE configuration. Therefore, check the build tool as well:

```bash
java -version
mvn -version
```

With Gradle Wrapper:

```bash
./gradlew -version
```

The Maven or Gradle output indicates the JVM running the build tool. This is important information when troubleshooting class version errors or plugin failures.

### 2.1. Using a Java Toolchain or Compiler Release

Example Maven configuration to compile with Java 17:

```xml
<properties>
    <java.version>17</java.version>
    <maven.compiler.release>${java.version}</maven.compiler.release>
</properties>
```

With Gradle, you can lock the toolchain:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Java 17 is a common baseline across Spring Boot 3.x lines. If you choose a different Spring Boot or Spring Framework major version, check the system requirements for that exact version before configuring the toolchain. Do not upgrade the JDK only on your development machine while forgetting to update the JDK in CI, containers, or deployment environments.

### 2.2. Distinguishing the Build JDK from Application Compatibility

- **Build JDK** is the JVM launching Maven or Gradle.
- **Compiler release/toolchain** determines the language version and APIs that source code is allowed to use.
- **Deployment JRE/JDK** is the environment running the packaged application.

If you build with a newer JDK but deploy on a JDK older than the required bytecode level, the application may fail immediately at startup. Ensure the deployment environment matches the Java level the application was compiled for.

## 3. Choosing Spring Boot and Letting the BOM Manage Spring Framework and Spring Data

If the project uses Spring Boot, start by selecting a Boot version that is still supported and compatible with your JDK, deployment environment, and other libraries in the system.

Spring Boot provides dependency management through the `spring-boot-dependencies` BOM. This BOM locks a set of versions tested together, including Spring Framework and the Spring Data modules it manages. As a result, applications usually do not need to specify individual versions for each Spring dependency.

A Maven configuration using the BOM might look like this:

```xml
<properties>
    <java.version>17</java.version>
    <!-- Replace with the selected, supported Spring Boot version. -->
    <spring-boot.version>REPLACE_WITH_BOOT_VERSION</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This configuration illustrates importing the BOM; replace `REPLACE_WITH_BOOT_VERSION` with the specific Boot version you selected. If the project uses `spring-boot-starter-parent`, the parent already provides Boot's dependency management and you may not need to import the BOM again.

For Map repositories, the required direct dependency is the `org.springframework.data:spring-data-keyvalue` module. You do not need to add a Redis driver or an external database if the exercises only use the in-memory Map adapter. Check the starter catalog of your Spring Boot version before adding a similarly named starter; do not guess artifact coordinates from module names.

### 3.1. Why Should You Avoid Setting Versions Manually for Individual Spring Modules?

Suppose a project uses the Spring Boot BOM, yet manually specifies versions for `spring-data-keyvalue`, `spring-data-commons`, or `spring-context`. That dependency can then drift away from the version set Boot selected. Some errors only surface at runtime, such as `NoSuchMethodError`, `NoClassDefFoundError`, or bean creation failures because APIs between modules are no longer compatible.

When using Boot:

- Declare Spring dependencies without specifying a version if the BOM already manages them.
- Do not override Spring Framework or Spring Data individually just to work around an undiagnosed error.
- If you must override a version, check the compatibility matrix and the entire application's dependency tree.
- Upgrade the Boot version in a controlled step so dependencies are updated together.

## 4. When Not Using Spring Boot

A plain Spring Framework application can still use Spring Data KeyValue. However, the development team is responsible for choosing and managing versions themselves.

Spring Data releases its modules in **release trains**. Modules in the same train are designed to work together. Consult Spring Data's compatibility matrix to choose a train matching your target Spring Framework and Java versions. Do not pick a train just because it is the latest; verify the requirements of your application and the integration libraries in use.

You can import the Spring Data BOM to manage Spring Data modules from the same release train:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

In this example, `spring-data.version` must be set to a specific release train verified for compatibility. The Spring Data BOM manages Spring Data modules; the development team must still choose a matching Spring Framework version per the compatibility matrix and manage it via appropriate dependency management configuration.

Do not arbitrarily mix modules from different release trains—for example, a newer Spring Data module with an older Spring Data module—just because both resolve as dependencies. Successful resolution does not prove runtime API compatibility.

## 5. Choosing the Right Dependency for Spring Data KeyValue

For exercises using the Map adapter, the core dependency is:

```xml
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-keyvalue</artifactId>
</dependency>
```

If the project uses Spring Boot, the dependency version should come from the Boot BOM. If the project does not use Boot, the version should be managed by the Spring Data BOM after selecting the appropriate release train.

Once the dependency is added, the application can configure Map repositories:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.keyvalue.repository")
public class KeyValueConfiguration {
}
```

Package scanning should point to the package containing the repository interfaces. Example repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

The example above demonstrates enabling Map repositories in a Spring configuration. It does not create an external database. The Map adapter stores data in the process's memory, so it is suitable for exercises, transient data, or reproducible state.

If the project switches to another backend, you must choose the Spring Data integration module for that backend or a custom adapter implementation. Having a key–value data model on a backend does not automatically make it compatible with Map repositories.

## 6. Verifying Dependencies After Configuration

After choosing versions and declaring dependencies, verify the actual dependency tree rather than relying solely on the build file.

With Maven:

```bash
mvn dependency:tree
mvn help:effective-pom
```

You can filter the dependency tree by relevant groups when needed:

```bash
mvn dependency:tree -Dincludes=org.springframework,org.springframework.data,org.springframework.boot
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-keyvalue --configuration runtimeClasspath
```

These commands help answer:

- Is there exactly one expected version of each Spring Data module?
- Is Spring Framework managed by the same dependency management setup?
- Is any transitive dependency pulling in a different version?
- Is the `spring-data-keyvalue` dependency present on both the compile and runtime classpaths?

Next, run the build and verify `ApplicationContext` creation:

```bash
mvn test
```

A context startup test can catch missing dependencies, wrong package scans, or invalid repository configurations early. If repositories exist, add a test that saves and reads back an entity to confirm that the Map repositories infrastructure actually works.

## 7. Recognizing and Resolving Version Mismatch Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| `UnsupportedClassVersionError` | Java runtime is older than the bytecode version | Check the JDK running the application and the compiler release level |
| `NoSuchMethodError` | Modules were compiled against different APIs or a version was overridden | Inspect the dependency tree, effective POM, and active BOM |
| `ClassNotFoundException` or `NoClassDefFoundError` | Missing artifact or dependency absent from the runtime classpath | Check declared dependencies and scopes |
| Repository bean not found | Repositories not enabled or wrong package scan | Check `@EnableMapRepositories` and the repository package |
| Bean creation error at startup | Duplicate configuration, mismatched dependencies, or missing required components | Read the root cause in the stack trace and inspect the context configuration |

Do not fix these errors by adding random dependencies or excluding libraries by guesswork. First find which module is introducing the unexpected version into the dependency tree, then adjust the BOM or dependency management at the right level.

## 8. Selection Workflow Before Writing Code

You can use the following workflow for a new Spring Data KeyValue project:

1. **Identify the target Java environment.** Record the JDK for the development machine, CI, and deployment environment.
2. **Choose Spring Boot if the project uses Boot.** Select a supported version compatible with the JDK and existing library ecosystem.
3. **Let the Boot BOM manage Spring Framework and Spring Data.** Avoid manually declaring versions for modules managed by the BOM.
4. **If not using Boot, choose Spring Framework and Spring Data per the compatibility matrix.** Import the Spring Data BOM to keep modules on the same release train.
5. **Add `spring-data-keyvalue`.** Only add other integrations when the application genuinely requires the corresponding backend.
6. **Enable Map repositories and verify package scanning.** Confirm that Spring creates the repository beans.
7. **Inspect the dependency tree and run tests.** Confirm classpath consistency and verify save/read operations work.
8. **Document the version set in the project.** Update CI and deployment configurations to use the same Java level.

Completing these steps gives the development team a consistent version baseline to continue learning entities, keyspaces, `KeyValueTemplate`, and repositories. In particular, remember that choosing the right Java, Spring Framework, and Spring Data versions only ensures a compatible foundation; it does not change the in-memory storage behavior of the Map adapter and does not provide data durability after the JVM stops.
