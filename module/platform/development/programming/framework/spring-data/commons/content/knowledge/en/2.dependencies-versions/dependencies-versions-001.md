# The spring-data-commons Artifact and How Starters Pull It In

In a Spring Boot application, you can use `CrudRepository`, `Pageable`, or `Sort` even without directly declaring a dependency named `spring-data-commons`. The usual reason is that a data-access starter has brought the corresponding Spring Data module into the dependency tree, and that module in turn depends on Commons.

This lesson belongs to the **Dependencies and Versions** chapter of the `SPRING_DATA_COMMONS` module. The goal is to accurately identify the artifact containing the shared abstractions, understand the path of transitive dependencies, and know which component determines the actual resolved version. This is the foundation for using repositories, derived queries, pagination, projections, Query by Example, metadata, and auditing in the right datastore context.

## 1. Identifying the Artifact Accurately

The Maven coordinates of Spring Data Commons are:

```text
groupId:    org.springframework.data
artifactId: spring-data-commons
packaging:  jar
```

When a specific version is included, the coordinates are usually represented as follows:

```text
org.springframework.data:spring-data-commons:COMMONS_VERSION
```

Here, `COMMONS_VERSION` is an illustrative placeholder, not a downloadable version.

The artifact name used to declare a dependency differs from the Java package name. For example:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
```

Not finding the string `spring-data-commons` in import statements does not mean the application is not using this artifact.

Some representative APIs belonging to Commons:

| Abstraction group | Example APIs | Significance when examining dependencies |
| --- | --- | --- |
| Repository and CRUD | `Repository`, `CrudRepository` | Shared contract for repositories |
| Pagination, sorting | `Page`, `Slice`, `Pageable`, `PageRequest`, `Sort` | Types describing query requests and results |
| Query by Example | `Example`, `ExampleMatcher`, `QueryByExampleExecutor` | Contract and example model for searching |
| Projection | `ProjectionFactory` | Infrastructure for creating projection-based result representations |
| Auditing | `AuditorAware`, `@CreatedDate`, `@LastModifiedDate` | Contracts and annotations related to auditing information |
| Repository metadata | `RepositoryMetadata` | Information about the repository contract for infrastructure processing |

Having an API on the classpath does not guarantee that every datastore implements all capabilities of that API. For example, having `ExampleMatcher` does not prove that a specific module supports all matching options; having auditing annotations also does not automatically enable auditing.

Commons provides the shared foundation. Data-access implementations and how features are integrated remain tied to each individual Spring Data module.

## 2. Distinguishing Four Easily Confused Components

| Component | Example | Primary role |
| --- | --- | --- |
| Shared library | `org.springframework.data:spring-data-commons` | Contains shared abstractions and infrastructure |
| Store-specific module | `org.springframework.data:spring-data-jpa` | Provides repositories and query mechanisms for JPA |
| Spring Boot starter | `org.springframework.boot:spring-boot-starter-data-jpa` | Collection of dependencies to get started with a feature set |
| BOM | `org.springframework.boot:spring-boot-dependencies` | Manages a set of dependency versions |

Three concepts need to be kept separate:

- **Present in the dependency tree:** introduced into the graph by direct or transitive dependencies.
- **Which version is selected:** determined by dependency management, constraints, and resolution rules.
- **Configured to run:** enabled when application configuration, auto-configuration, and infrastructure resources satisfy the conditions.

For instance, importing a BOM does not make `CrudRepository` appear on the compile classpath. Conversely, having the JAR containing `CrudRepository` does not create a datasource, a MongoDB connection, or a working repository bean.

Spring Boot provides a curated catalog of managed versions via `spring-boot-dependencies`. When a project uses this management mechanism, dependencies included in the catalog can usually omit an explicit version in their declaration. [Spring Boot — Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html)

## 3. How Commons Is Pulled In Through a Starter

### 3.1. Direct and Transitive Dependencies

Suppose an application declares:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>
```

For the application, this starter is a direct dependency. If the starter depends on another module, that module can become a transitive dependency of the application. The chain continues to the libraries those modules need, within the limits of scopes, exclusions, and published metadata.

To see the dependency edges clearly, we can use the published structure at the Spring Boot 3.5.0 and Spring Data JPA 3.5.0 milestone:

```mermaid
flowchart TD
    A["Application"] --> B["spring-boot-starter-data-jpa"]
    B --> C["spring-data-jpa"]
    C --> D["spring-data-commons"]
    B --> E["spring-boot-starter-jdbc"]
    B --> F["hibernate-core"]
    B --> G["Other starter dependencies"]
```

At this milestone, the starter source declares Spring Data JPA; the Spring Data JPA POM declares Commons. This is a concrete example of the transitive mechanism, not a requirement that every Spring Boot release line keeps the exact same graph structure. Other release lines may introduce intermediate modules. [Spring Boot 3.5.0 JPA Starter](https://github.com/spring-projects/spring-boot/blob/v3.5.0/spring-boot-project/spring-boot-starters/spring-boot-starter-data-jpa/build.gradle), [Spring Data JPA 3.5.0 POM](https://github.com/spring-projects/spring-data-jpa/blob/3.5.0/spring-data-jpa/pom.xml)

Therefore, when compiling an application that already has an appropriate JPA starter, imports from Commons can work without adding a separate Commons declaration.

### 3.2. JPA Is Not the Only Path

Other Spring Data modules also use the shared foundation. For example, the Spring Data MongoDB POM declares a dependency on Commons. An appropriate MongoDB starter can bring that module and Commons into the application's dependency tree. [Spring Data MongoDB 4.5.0 POM](https://github.com/spring-projects/spring-data-mongodb/blob/4.5.0/spring-data-mongodb/pom.xml)

The generalized path is:

```text
Application
  -> technology-appropriate starter
     -> corresponding Spring Data module
        -> spring-data-commons
```

This is a simplified diagram by responsibility. The project's resolved dependency tree is the accurate evidence of the actual path, scope, and version in use.

Not every starter pulls in Commons. `spring-boot-starter` or a web starter does not automatically imply the presence of Spring Data repositories.

## 4. Maven: Declaring a Starter and Inheriting Versions from Spring Boot

The configurations below are snippets intended for `pom.xml`. The `BOOT_VERSION` placeholder must be replaced with the Spring Boot version chosen for the project. Java and the build tool must be compatible with that Boot release line.

### 4.1. Using the Spring Boot Starter Parent

In a Maven project using Boot's parent:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>BOOT_VERSION</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
</dependencies>
```

In this configuration:

1. The parent provides Boot's dependency management.
2. The starter dependency brings the JPA data-access library group into the project.
3. Commons appears via the Spring Data module's dependency path.
4. The final version is determined when Maven builds the model and resolves dependencies.

There is no need to specify an arbitrary Commons version just to use `Pageable`. If you want to declare Commons directly due to dependency-management conventions, you can still leave the version centrally managed.

The starter parent also provides build defaults and plugin management. This capability differs from merely importing the BOM. [Spring Boot Maven Plugin — Using the Plugin](https://docs.spring.io/spring-boot/maven-plugin/using.html)

### 4.2. Using a Custom Parent and Importing the Boot BOM

If the project must inherit from an organization's parent, you can import the BOM instead of changing the parent:

```xml
<properties>
    <spring-boot.version>BOOT_VERSION</spring-boot.version>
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
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
</dependencies>
```

This is an alternative to the starter parent example. Importing the BOM provides dependency management, while plugin management and other build settings must be handled according to the project's configuration.

If you keep only `dependencyManagement` and omit all related `dependencies`, the BOM does not automatically place the JPA libraries or Commons on the classpath.

Nor can you substitute this step by merely declaring `spring-boot-maven-plugin`. The plugin serves build tasks; declaring the plugin is not equivalent to adding the starter to the application's dependencies.

### 4.3. The JDBC Driver Is a Separate Decision

The JPA starter does not know in advance whether you will use PostgreSQL, MySQL, or another database. For a PostgreSQL application, the project can add:

```xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

The example assumes the driver version is managed by the active BOM. Beyond the driver JAR, the application still needs connection details and a database environment.

The presence of Commons is not proof that the datasource has finished being configured. These are two distinct requirements in getting the application running.

## 5. Gradle: Explicit Version Management Is Also Required

With Gradle, omitting a starter's version must rely on established dependency management or a platform. Merely seeing the Boot plugin in the build script is not enough to conclude that all dependencies are properly managed.

One way using Gradle's native BOM support, in Groovy DSL:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'BOOT_VERSION'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform(
        org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
    )

    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    runtimeOnly 'org.postgresql:postgresql'
}
```

After replacing `BOOT_VERSION` with an appropriate version:

- The Boot plugin provides the `BOM_COORDINATES` constant matching the plugin version.
- `platform(...)` brings version constraints from the BOM into the relevant configurations.
- The starter remains the declaration that brings the JPA dependency group into the project.
- Commons is brought in transitively by the Spring Data module.

Another option is combining the Boot plugin with `io.spring.dependency-management`. When the dependency-management plugin is applied in the way Boot supports, the corresponding Boot BOM is imported automatically. There is no need to combine both management approaches just to obtain Commons.

With a native `platform`, BOM constraints can be influenced by other requirements or constraints. `enforcedPlatform` has stronger enforcement semantics; you should not add it just to mask a conflicting version graph. You should inspect the resolution result rather than treating the BOM as an immutable lock. [Spring Boot Gradle Plugin — Managing Dependencies](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html)

## 6. Who Determines the Commons Version?

You can picture two distinct flows:

```text
Flow bringing the artifact into the project:
starter -> Spring Data module -> spring-data-commons

Version management flow:
Boot configuration / BOM / constraints
  -> managed version
  -> final resolution result
```

A dependency can be pulled in by module A while receiving a managed version from BOM B. You should not just read the version in A's POM and conclude the application is definitely using that exact version.

Factors that can affect the outcome:

| Factor | Impact to understand |
| --- | --- |
| Active BOM or parent | Provides the set of managed versions |
| Directly declared version | Can change the intended version to use |
| Multiple dependency paths | Can introduce different version requirements |
| Other dependency management or constraints | Can alter the final selection |
| Exclusion | Removes a path bringing the artifact into the graph |
| Scope/configuration | Determines whether the artifact is present at compile, runtime, or test |

Maven and Gradle have different version-selection rules. Maven uses dependency mediation and dependency management; Gradle has its own resolution mechanism and constraints. Do not apply Maven's "nearest definition" rule as a universal rule across all build tools. [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)

### 6.1. Spring Data BOM and Boot BOM Do Not Share the Same Scope

Spring Data provides `org.springframework.data:spring-data-bom` to manage the modules within the Spring Data release train. Spring Boot manages a broader set of dependencies for an application, including libraries outside Spring Data.

The release train version number is not the Commons artifact version number. Spring Data modules are also not required to share the same major/minor numbers. To choose a compatible set, rely on the BOM and documentation for the release line in use rather than assigning the same version number to every artifact. [Spring Data Commons — Dependencies](https://docs.spring.io/spring-data/commons/reference/dependencies.html)

If the application is already managed by Boot, the clearest starting point is to keep the version set chosen by Boot. When upgrading to meet a specific requirement, you must review the entire set of related modules and underlying platform.

An operation that upgrades only `spring-data-commons` while leaving `spring-data-jpa`, Spring Framework, and other parts untouched can produce an incompatible combination. Being able to download the JAR or partially compile does not prove the application will start and run properly.

### 6.2. Interpreting Version-Mismatch Errors Correctly

For example, a module may be compiled against a Commons version that has method A, yet at runtime the classpath resolves a Commons version without that method. The error may manifest as `NoSuchMethodError`.

`ClassNotFoundException` or `NoClassDefFoundError` must also be examined in light of the runtime classpath, not merely whether the IDE suggests the import. These errors also have other causes; read the class name, cause, and dependency paths before drawing conclusions.

Fixing this by randomly adding a new version can push the error somewhere else. You need to identify who requests the version, who manages it, and which artifact ultimately gets packaged.

## 7. When Should You Declare Commons Directly?

### 7.1. A Boot Application Already Using a Data Starter

If the starter and dependency management have already placed the right Commons onto the classpath, there is no need to add Commons separately just for imports to work.

However, declaring a direct dependency can still be useful to express that the module's source code depends directly on the Commons API:

```xml
<!-- Use when the version is already managed by the parent or BOM. -->
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-commons</artifactId>
</dependency>
```

This is a decision about clarity of the dependency contract, not a prerequisite for the starter to function. Avoid pinning a separate version unless there is a specifically determined compatibility purpose.

Having both a direct declaration and a transitive path pointing to the same module does not automatically create two copies of that module's JAR in a normally resolved classpath. What needs checking is the selected version and the resolution rules.

### 7.2. A Library That Only Needs Commons Abstractions

Suppose a library defines an API that accepts `Pageable` or returns `Page<Result>` without accessing JPA itself. That library can depend directly on Commons instead of adding the entire JPA starter just to obtain those types.

With Gradle `java-library`:

- Use `api` if Commons types appear in the public API that consumers must compile against.
- Use `implementation` if Commons is only an internal implementation detail.

The following example assumes the `java-library` plugin and version management are already in place:

```groovy
dependencies {
    api 'org.springframework.data:spring-data-commons'
}
```

For Maven, a library's normal compile dependency can be propagated to consumers according to metadata and scope rules. Exposing an API containing Commons types also couples consumers to this dependency, so the library's API design should be weighed carefully.

### 7.3. Projects Not Using Spring Boot

You can still use Spring Data without using Boot. For example, a library using Commons can import the Spring Data BOM:

```xml
<properties>
    <spring-data.train>SPRING_DATA_TRAIN</spring-data.train>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data.train}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-commons</artifactId>
    </dependency>
</dependencies>
```

`SPRING_DATA_TRAIN` must be replaced with the appropriate release train. This is an example for a non-Boot project, not a requirement to import this BOM additionally into every Boot-managed application.

If the project actually needs JPA repositories, you should declare the corresponding JPA module and configure the required infrastructure. Adding Commons alone does not replace `EntityManagerFactory`, the provider, the transaction manager, or the storage module's repository configuration.

## 8. Having Classes on the Classpath Differs from Having Working Repositories

Consider an interface:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, Long> {
}
```

If `Customer` is a valid Java type and Commons is on the compile classpath, the contract declaration can compile. However, to inject and use the repository in practice, appropriate conditions must also be met.

| Level to achieve | What must be established |
| --- | --- |
| Interface compiles | Java types and the dependency containing the API are present |
| Repository bean is created | Corresponding storage module, scan scope, and factory are present |
| Domain is mapped | The domain is mapped according to the technology in use |
| Data can be read/written | Appropriate connections, resources, and access configuration exist |
| Transactions, auditing, or extra features work | Integration and configuration satisfy the feature requirements |

For example, with JPA, Commons does not automatically turn an arbitrary class into an entity. With auditing, merely importing `@CreatedDate` does not prove that callbacks or listeners have been enabled.

A starter usually gives the application a sensible set of dependencies for auto-configuration to take effect. Auto-configuration still needs its conditions satisfied; it cannot infer all business and environment details.

## 9. How to Inspect Where the Artifact Came From

The commands below are examples for learners to use in an appropriate project. Results must be taken from the exact module and exact classpath being diagnosed; the illustrative trees in this lesson are not output measured from a specific project.

### 9.1. Maven

View dependency paths to Commons:

```shell
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-commons
```

View the POM model after inheritance, property, and dependency management processing:

```shell
mvn help:effective-pom
```

How to read a condensed tree:

```text
customer-app
\- spring-boot-starter-data-jpa:BOOT_VERSION
   \- spring-data-jpa:JPA_VERSION
      \- spring-data-commons:COMMONS_VERSION
```

The version tokens above are illustrative labels. When reading real output, check the groupId, artifactId, version, and scope together. If multiple paths request the same artifact, pay attention to omitted or managed version details; a filtered tree may not display every cause completely.

### 9.2. Gradle

View the dependency tree of the runtime classpath:

```shell
./gradlew dependencies --configuration runtimeClasspath
```

View request paths and the reason the Commons version was selected:

```shell
./gradlew dependencyInsight --dependency org.springframework.data:spring-data-commons --configuration runtimeClasspath
```

When diagnosing compilation errors, you may need to inspect `compileClasspath` instead of `runtimeClasspath`. For multi-module projects, choose the right task path, such as `:app:dependencyInsight`.

Gradle provides `dependencies` to view the graph and `dependencyInsight` to analyze provenance along with the reason a dependency was selected. [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)

### 9.3. Four Questions to Answer from Real Output

1. Is the Commons artifact present in the configuration under inspection?
2. Which dependency path brings it in?
3. What is the final version, and why was that version chosen?
4. Do compile, test, and runtime results differ due to scope or configuration?

The IDE recognizing `Pageable` answers only part of the question about the compile classpath. It does not prove that runtime has the same graph or that repositories have been configured successfully.

## 10. Common Scenarios

| Symptom | Appropriate reasoning |
| --- | --- |
| Commons not declared, yet `Sort` can be imported | Trace the transitive dependency path from a starter or another module |
| Boot BOM imported, yet `CrudRepository` cannot be imported | The BOM manages versions; a dependency that actually pulls in Commons is needed |
| Commons added, yet the repository cannot be injected | Check the storage module, factory, scanning, and related configuration |
| Only tests run, main code fails to compile | Check whether the dependency was placed in test scope or a test configuration |
| Compiles fine, yet missing-class error occurs at runtime | Cross-check the runtime classpath, scope, and actual packaging |
| `NoSuchMethodError` appears after forcing a Commons version | Check version compatibility between Commons and the modules using it |
| JPA starter is present, yet a suitable JDBC driver is missing | Declare the driver for your database and verify connection configuration |
| Two Spring Data modules used and multiple paths to Commons appear | Check the final version; multiple paths do not automatically mean multiple JARs |
| Wanting to reduce dependencies by excluding Commons from JPA | Evaluate Commons' mandatory role; exclusion can break the JPA module |
| `Pageable` is present, yet a query feature is unsupported | Distinguish the shared contract from the datastore's level of support |

If you need to control the dependencies of an internal library, declare dependencies according to the API the library truly uses. If you need a complete data-access application, choose the starter matching your technology and maintain a consistent version-management mechanism.

## 11. Configuration Reading Exercises

### Scenario A: BOM Only

A project imports `spring-boot-dependencies` without declaring any data dependencies. The developer expects to use `CrudRepository` immediately.

**Explanation:** The BOM does not create a path bringing Commons onto the classpath. A starter or dependency appropriate to the intended use must be declared.

### Scenario B: JPA Starter Present and Commons Added with a Separate Version

The application was previously managed by Boot. After adding Commons with a different version, the application develops class-linkage errors.

**Resolution approach:** inspect the resolved tree and effective configuration to identify which version changed. Cross-reference the version sets of Boot and Spring Data before making adjustments; do not keep bumping individual JARs by guesswork.

### Scenario C: Library Exposing Only a Pagination API

A library uses `Page` and `Pageable` in its API without performing database access.

**Appropriate choice:** declare Commons directly and express the right level of public dependency. There is no need to add a datastore starter just to obtain these abstractions.

### Scenario D: Commons Present, Yet Auditing Does Not Run

The project can import auditing annotations, yet creation-date fields remain unpopulated.

**Explanation:** the dependency problem and feature activation are two separate layers. You must inspect the auditing integration for the storage module and the write path in use.

When evaluating a configuration, connect three pieces of information: which artifact provides the API, which dependency path brings it in, and which mechanism selects the version. Only then examine the infrastructure needed for Commons abstractions to work with a specific datastore.
