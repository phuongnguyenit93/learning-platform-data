# Choosing a Compatible Java, Spring Boot, and Spring Cloud Release Train Combination

Before building Spring Cloud Config Server and Config Client applications, you need to agree on the Java, Spring Boot, and Spring Cloud versions. These three components have a compatibility relationship: Spring Boot defines the Java and Spring Framework baseline that the application uses; Spring Cloud adds integration libraries and releases in release trains corresponding to specific Spring Boot release lines.

If versions are chosen independently, the project may encounter dependency errors, compilation errors, startup failures, or incompatible APIs. Therefore, choose a clearly supported set of versions, manage them with a BOM, and verify them with the build tool before starting Config Server/Client configuration.

## 1. Learning Objectives

After this lesson, you can:

- Explain the relationship between the JDK, Spring Boot, and the Spring Cloud Release Train.
- Select a Java version that meets the requirements of Spring Boot and the libraries in use.
- Look up the release train compatible with the chosen Spring Boot release line.
- Manage Spring Cloud dependencies using the `spring-cloud-dependencies` BOM instead of setting versions individually for each library.
- Check the actual JDK version used by the terminal, Maven/Gradle, and IDE.
- Recognize common errors caused by mixing versions or performing uncoordinated upgrades.

## 2. Why Choose Versions as a Set?

A Spring Cloud application typically consists of multiple library layers:

- **Java Development Kit (JDK):** provides the compiler, runtime, and foundational APIs.
- **Spring Boot:** provides application startup mechanisms, auto-configuration, dependency management, and integration of Spring components.
- **Spring Cloud:** adds libraries for distributed systems, such as Config, Gateway, LoadBalancer, and other integrations.
- **Foundational libraries:** Spring Framework, Reactor, Jackson, Netty, and many other transitive dependencies managed by the BOMs.

These layers depend on each other. A Spring Cloud release train is tested against specific Spring Boot release lines. If you use a Spring Cloud version that is too old with a newer Spring Boot, or vice versa, some classes may reference APIs that have changed or been removed. If the compiler uses a newer JDK while the runtime runs on an older JDK, the application may also fail to start.

```mermaid
flowchart TD
    JDK[JDK and Java runtime] --> Boot[Spring Boot release line]
    Boot --> Cloud[Compatible Spring Cloud Release Train]
    Cloud --> BOM[Spring Cloud BOM managing library versions]
    BOM --> Config[Config Server and Config Client]
    BOM --> Other[Other Spring Cloud libraries]
```

The goal is to create a combination where every component falls within the support scope of the others. Seeing that a project resolves dependencies or compiles successfully is not enough to conclude that the combination is supported.

## 3. Distinguishing Version Types

The version numbers that appear in a project have different meanings:

| Component | Example Naming | Role |
| --- | --- | --- |
| Java | Java 17, Java 21 | Language and JDK runtime version that the application compiles/runs on |
| Spring Boot | 3.5.x, 4.0.x | Application baseline release line and core dependency set |
| Spring Cloud Release Train | 2025.0.x, 2025.1.x | Coordinated release line across Spring Cloud projects |
| Spring Cloud Config | Version managed by BOM | Version of the Config Server/Client libraries included in the release train |

The release train is neither the Spring Boot version nor the standalone version of Spring Cloud Config. For example, `spring-cloud-starter-config` usually does not need an explicit version declared when the project has already imported the appropriate `spring-cloud-dependencies` BOM.

## 4. Choosing the Java Version Before Creating the Project

Java is the execution platform of the application. Check the minimum Java requirement and support range of the Spring Boot release line you intend to use. At the same time, check the requirements of additional libraries and the deployment environment.

### Choosing a Suitable JDK

When choosing a JDK, consider the following factors:

- **Minimum version:** the JDK must meet the minimum level required by Spring Boot and its dependencies.
- **LTS version:** prefer a Java LTS release still supported by your organization, to make security updates and long-term operations easier.
- **Production environment:** the JDK must be available in the container image, server, or deployment platform.
- **Development tools:** the IDE, Maven/Gradle wrapper, and CI pipeline must all be able to use the same JDK version.
- **Internal libraries:** check whether your organization's internal libraries require a higher Java version.

Do not rely solely on the Java version installed on a personal machine. You need to know exactly which JDK is being used by the terminal, Maven/Gradle, IDE, and CI.

### Checking the Active JDK

On Windows PowerShell, Linux, or macOS, you can check with:

```bash
java -version
javac -version
```

With the Maven Wrapper:

```bash
./mvnw -version
```

On Windows, use `mvnw.cmd -version`. With the Gradle Wrapper:

```bash
./gradlew -version
```

The wrapper commands show the JVM that the build tool is actually using. If `java -version` differs from the JVM reported by Maven/Gradle, check `JAVA_HOME`, `PATH`, and the IDE's JDK configuration.

### Distinguishing the Execution JDK from the Target Java Level

The JDK running the compiler does not necessarily equal the bytecode level that the project produces. A project can use JDK 21 to build while targeting a lower Java compatibility level, as long as Spring Boot and all dependencies support that level.

With the Spring Boot Maven plugin and `spring-boot-starter-parent`, the `java.version` property is commonly used to configure the project's Java level. If the project configures the Maven Compiler Plugin or Gradle Java Toolchains directly, make sure the settings do not conflict.

Example of configuring a Java toolchain in Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

The number `21` here is only an example. Replace it with the JDK version chosen after checking the requirements of Spring Boot, Spring Cloud, and the deployment environment.

## 5. Choosing the Spring Boot Release Line

After determining which JDK can be used, choose the Spring Boot release line based on these criteria:

1. The release line is still maintained and receives bug fixes/security patches appropriate for the expected operational lifespan.
2. It supports the JDK standardized by the team.
3. It is compatible with the foundational libraries and required dependencies of the project.
4. It has a clear upgrade path from the current version if this is an existing project.
5. It fits the deployment platform and internal standards.

Do not pick Spring Boot simply because it is the latest version seen in an online example. A newer version may require a different Spring Cloud release train, change default behavior, or force upgrades across many libraries.

If starting a new project, prefer a stable, supported Spring Boot release line that has a corresponding Spring Cloud release train. If an existing project uses an older Boot line, check its support status and plan a step-by-step upgrade instead of just changing a single number in the build file.

## 6. Choosing a Compatible Spring Cloud Release Train

Spring Cloud releases related projects together in a release train. A release train defines a compatible set of versions across projects such as Config, Gateway, Commons, and LoadBalancer. Therefore, choose the release train based on the Spring Boot release line, rather than independently picking the highest version number.

Lookup procedure:

1. Note the planned Spring Boot version, including its minor and patch line.
2. Open the compatibility table and support status on the official Spring Cloud website.
3. Find the release train that supports that Spring Boot release line.
4. Check the train's release status: still supported, end of support, or only a milestone/snapshot release.
5. Select the latest stable service release in the appropriate train, following your organization's upgrade policy.
6. Check the release notes if the project uses specific Spring Cloud libraries or involves important behavior changes.

Primary lookup sources should be the official project page and release documentation:

- [Spring Cloud — Overview and Release Trains](https://spring.io/projects/spring-cloud#overview)
- [Spring Cloud Reference Documentation](https://docs.spring.io/spring-cloud/docs/current/reference/html/)
- [Spring Boot Reference Documentation](https://docs.spring.io/spring-boot/index.html)

The compatibility table changes over time. Therefore, do not copy a version pair from an old article without re-verifying it. When an organization upgrades Spring Boot to a new line, check whether the current release train supports that line or if Spring Cloud must be upgraded at the same time.

### Reading the Compatibility Table

Treat the compatibility table as a two-way cross-check:

| Question | What to Verify |
| --- | --- |
| Which train supports the chosen Boot line? | The release train lists that Boot line within its compatibility range |
| Is the train still supported? | Support status and release schedule of the train |
| Is the JDK suitable? | Java requirements of Boot and the components in the train |
| Are milestones or snapshots being used? | Use only in intentional experiments, not in place of stable releases in production |
| Are there custom dependencies outside the BOM? | Check compatibility notes and the dependency tree |

If the Boot line is not listed in the compatibility table, treat that combination as unverified. Do not disable the compatibility check just to force the application to start.

## 7. Using a BOM to Manage Spring Cloud Versions

A BOM (Bill of Materials) is a POM that manages a coordinated set of dependency versions. Spring Cloud provides a BOM with the coordinates:

```text
org.springframework.cloud:spring-cloud-dependencies
```

When you import the BOM matching Spring Boot, Spring Cloud dependencies such as Config Client can omit the version element. This prevents each library from using a different version and reduces the risk of creating an untested combination.

### Example with Maven

The snippet below illustrates the version management structure. The Spring Boot version in `parent` and the `spring-cloud.version` value must be replaced with a pair verified against the official compatibility table. Do not copy the illustrative version numbers without checking them against your project's actual Boot line.

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
</parent>

<properties>
    <java.version>21</java.version>
    <spring-cloud.version>2025.0.0</spring-cloud.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
</dependencies>
```

The example above uses a version pair to illustrate how to declare the BOM. In a real project, choose a supported patch release within your verified Boot and Cloud lines. If you use a different `spring-boot-starter-parent`, keep the same principle of importing the corresponding Spring Cloud BOM.

For Config Server, the server application typically declares the `spring-cloud-config-server` dependency and enables `@EnableConfigServer`. For Config Client, the application declares `spring-cloud-starter-config`. Both receive their versions from the same Spring Cloud BOM.

### Example with Gradle Kotlin DSL

When using Spring's dependency management plugin, you can import the BOM as follows:

```kotlin
plugins {
    id("java")
    id("org.springframework.boot") version "<spring-boot-version>"
    id("io.spring.dependency-management") version "<dependency-management-plugin-version>"
}

extra["springCloudVersion"] = "<compatible-spring-cloud-train-version>"

dependencyManagement {
    imports {
        mavenBom("org.springframework.cloud:spring-cloud-dependencies:${property("springCloudVersion")}")
    }
}

dependencies {
    implementation("org.springframework.cloud:spring-cloud-starter-config")
}
```

The strings in angle brackets are placeholders for actual versions, not valid versions for building. Choose the dependency management plugin and compatible Boot/Cloud versions according to the project documentation. If you use Gradle's native platform/BOM instead of the plugin, do not import the BOM both ways at the same time unless intentional.

## 8. Do Not Mix Individual Spring Cloud Library Versions

A common mistake is declaring explicit versions for `spring-cloud-starter-config`, `spring-cloud-commons`, or other Spring Cloud libraries while the project has already imported a BOM. Doing so can override the version selected by the release train.

Follow these principles:

- Import one Spring Cloud BOM corresponding to your Spring Boot release line.
- Do not declare individual versions for Spring Cloud dependencies managed by the BOM, unless there is a verified compatibility reason.
- Avoid importing multiple Spring Cloud BOMs from different release trains in the same module.
- Do not force versions of Spring Framework, Reactor, or foundational libraries with arbitrary overrides.
- If a third-party library requires a different version, inspect the dependency tree and compatibility documentation before overriding.

If a project needs to upgrade a specific dependency, identify which BOM manages that dependency, because overriding it can affect many other components.

## 9. Verifying the Version Combination After Configuration

After updating the build file, run verification steps before adding Git configuration or endpoints for Config Server.

### Checking the Build Environment

```bash
java -version
./mvnw -version
```

Or with Gradle:

```bash
./gradlew -version
```

Confirm that the displayed JDK matches the version agreed upon by the team. In CI, use the same major JDK and the same wrapper as in the development environment.

### Checking the Dependency Tree

With Maven:

```bash
./mvnw dependency:tree
./mvnw help:effective-pom
```

With Gradle:

```bash
./gradlew dependencies
./gradlew dependencyInsight --dependency spring-cloud-config
```

Check the following points:

- Only the expected release train is imported.
- The Spring Cloud Config version comes from the intended BOM.
- No Spring Cloud dependency is pulled back to an older version by a direct declaration or transitive dependency.
- Foundational libraries are not unexpectedly overridden.

### Building and Running Checks

With Maven:

```bash
./mvnw clean verify
```

With Gradle:

```bash
./gradlew clean build
```

After a successful build, start the application and inspect the initial logs. Errors such as `NoSuchMethodError`, `ClassNotFoundException`, bean creation failures, or compatibility verifier messages usually indicate a version or dependency configuration issue.

Spring Cloud includes a compatibility verification mechanism for certain Spring Boot lines at application startup. If the check reports an incompatible version, re-verify the release train and Spring Boot versions. Do not disable the compatibility verifier to hide errors; only consider customizing it when you have clearly identified the combination, have test evidence, and understand the risks.

## 10. Preparing Separate Environments for Config Server and Config Client

Once the version set is agreed upon, identify the two applications or two roles to build:

| Role | Main Dependency | Responsibility |
| --- | --- | --- |
| Config Server | `spring-cloud-config-server` | Reads the configuration repository and provides APIs for clients |
| Config Client | `spring-cloud-starter-config` | Connects to the server and loads property sources into the application |

The two applications can reside in two separate repositories or two separate modules. If they are in the same multi-module build, manage the Boot and Cloud versions centrally in the parent/root build to avoid version drift between modules.

Several tools and components should be prepared:

- The agreed-upon JDK installed in the development environment and CI.
- Maven Wrapper or Gradle Wrapper committed to the repository to pin the build tool version.
- An IDE that supports the chosen Java release line.
- Git for managing source code and the configuration repository.
- A container or Git service accessible from the environment running Config Server.
- An HTTP testing tool such as `curl` or a REST client to test APIs after the application runs.
- A secrets management mechanism to supply Git credentials or other secrets required by the application.

You do not need to install every supporting service directly on the developer machine if containers or shared environments can be used. However, document all required dependencies clearly so others can reproduce the environment.

## 11. Common Compatibility Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Maven/Gradle reports unsupported Java version | The JDK running the build is older than required by a plugin or dependency | Check `JAVA_HOME`, the wrapper, and the JDK in the IDE/CI |
| Spring Cloud compatibility verifier refuses to start | The release train does not support the Spring Boot line in use | Choose a compatible train from the official table |
| `NoSuchMethodError` or `NoClassDefFoundError` | Spring/Cloud library versions are mixed | Inspect the BOM, dependency tree, and version overrides |
| Build succeeds but application fails at runtime | Runtime JDK or classpath differs from the build environment | Check the runtime image, Java version, and packaged dependencies |
| Config Client does not receive configuration | Missing starter, wrong application name, wrong server URL, or Config Data initialization error | Check dependencies, `spring.application.name`, `spring.config.import`, and startup logs |
| IDE builds fine but CI fails | IDE uses a different JDK or dependency cache than CI | Use the wrapper, toolchain, and consistent CI configuration |
| One module uses a different Cloud version than the other | BOM or explicit versions declared in multiple places | Move version management to the parent/root build |

Not every startup failure is caused by version mismatch. Read the first error message in the logs, inspect the dependency tree, and verify configuration before changing multiple dependencies at once.

## 12. Version Selection Process for a New Project

You can use the following sequence as a checklist when creating a project:

1. Determine the project's support lifespan and deployment requirements.
2. Choose an organization-supported LTS JDK that meets Spring Boot's requirements.
3. Choose a stable, actively maintained Spring Boot release line.
4. Consult the official table to pick a Spring Cloud Release Train compatible with that Boot line.
5. Choose appropriate patch releases in each line and import the Spring Cloud BOM.
6. Generate the Maven/Gradle Wrapper, configure the Java toolchain, and standardize the JDK across IDE and CI.
7. Add the Config Server or Config Client dependency according to the application's role.
8. Inspect the dependency tree, run the build, and test startup.
9. Document the chosen versions in the project documentation so team members use the same set.

## 13. Upgrade Process for an Existing Project

For a project already running stably, upgrades should be performed in a controlled manner:

- Record the current JDK, Spring Boot, Spring Cloud train, and any dependency overrides.
- Check support status and the upgrade paths recommended by official documentation.
- Read the migration guides and release notes for Spring Boot and Spring Cloud across the lines you will cross.
- Identify Java changes, removed APIs, default configuration changes, and transitive dependencies.
- Upgrade according to a testable plan, avoiding simultaneous changes to multiple unrelated layers.
- Run tests and verify Config Server/Client startup, Git connectivity, configuration retrieval, and refresh in a staging/test environment.
- Document how to roll back if the upgrade changes behavior or fails to meet operational requirements.

Do not simply update the Spring Boot parent while keeping an older Spring Cloud train if that train does not support the new Boot line. Similarly, do not upgrade the Spring Cloud train while ignoring Java requirements or Spring Boot API changes.

## 14. Environment Readiness Checklist

- [ ] The JDK meets the requirements of Spring Boot and its dependencies.
- [ ] The terminal, IDE, Maven/Gradle, and CI use the standardized JDK.
- [ ] Spring Boot belongs to a supported release line suited to the project.
- [ ] The Spring Cloud Release Train is confirmed compatible with the Spring Boot line.
- [ ] The Spring Cloud BOM is imported once at the appropriate management scope.
- [ ] Spring Cloud dependencies do not have unintended individually pinned versions.
- [ ] Maven/Gradle Wrapper and Java toolchain are configured.
- [ ] The dependency tree has no unexpected conflicts.
- [ ] Build and startup checks succeed.
- [ ] The selected versions are documented for consistent use by the whole team and CI.

A ready Spring Cloud Config environment starts with a compatible, supported combination of Java, Spring Boot, and Spring Cloud. When the JDK is standardized, the release train is chosen from the official table, and dependencies are managed via the BOM, the team has a solid foundation to proceed with configuring the Git repository, Config Server, and Config Client.
