# Declaring spring-data-keyvalue with Maven or Gradle

To use the Spring Data KeyValue APIs in a Java application, you first need to declare the `org.springframework.data:spring-data-keyvalue` module in your build configuration. Both Maven and Gradle support declaring this dependency directly. What you need to decide before adding a version is whether the project uses Spring Boot to manage dependencies or manages Spring Data versions itself.

The `spring-data-keyvalue` module provides foundational components such as `KeyValueTemplate`, `KeyValueOperations`, `KeyValueRepository`, and adapter-related abstractions. The dependency lets your source code compile and run against those APIs; the application still needs to configure the store type, adapter, and repositories suited to its runtime environment.

## 1. Determining How Versions Are Managed

Spring Data consists of multiple modules with interrelated versions. Libraries such as Spring Data Commons and Spring Data KeyValue must be used as a compatible version set. Avoid picking independent versions for individual artifacts, as this can create runtime conflicts.

There are two common management approaches:

- **Spring Boot projects:** prefer the version managed by Spring Boot dependency management. The Spring Boot BOM already selects a set of Spring Data versions compatible with that Boot version.
- **Non-Spring Boot projects:** import the Spring Data BOM (`org.springframework.data:spring-data-bom`) and declare a release train version compatible with Spring Framework, Java, and the rest of your project's libraries.

Do not copy arbitrary version numbers from online examples into your project. Choose a Spring Boot version or Spring Data release train according to the compatibility matrix for your platform, and then let the BOM manage artifacts within the same ecosystem.

## 2. Declaring with Maven

### Spring Boot Projects with Managed Dependencies

If the project inherits from `spring-boot-starter-parent`, or already imports `spring-boot-dependencies` in `dependencyManagement`, simply declare the artifact without specifying a version:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
~~~

Maven resolves the managed version from the Spring Boot configuration. This ensures `spring-data-keyvalue` and related Spring Data libraries share the version set tested for compatibility by Boot.

If the project does not inherit from the Spring Boot parent but wants to use the Spring Boot BOM, you can import the BOM in `dependencyManagement`. In that case, the dependency declaration above still does not need a `version` element.

### Spring Projects Not Using Spring Boot

For projects that manage Spring Data directly, import the Spring Data BOM in `dependencyManagement`. The example below uses a property for the project maintainer to fill in the chosen release train:

~~~xml
<properties>
    <spring-data-bom.version>YOUR_COMPATIBLE_SPRING_DATA_RELEASE_TRAIN</spring-data-bom.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data-bom.version}</version>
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
~~~

Replace `YOUR_COMPATIBLE_SPRING_DATA_RELEASE_TRAIN` with a release train version compatible with your project's platform. The property is declared only once; Spring Data modules managed by the BOM will use the corresponding version set.

If the project already has a BOM managing Spring Data, do not import a second BOM just to declare KeyValue. Before adding a new BOM, check your existing dependency management to avoid unintended version overrides.

## 3. Declaring with Gradle

Gradle supports declaring dependencies using either the Groovy or Kotlin DSL. In both cases, the configuration uses `implementation` for libraries required on the application's compile classpath and runtime classpath.

### Spring Boot Projects

You can import the Spring Boot BOM using a Gradle platform and then declare the KeyValue module:

**Groovy DSL — build.gradle**

~~~groovy
dependencies {
    implementation platform("org.springframework.boot:spring-boot-dependencies:${springBootVersion}")
    implementation "org.springframework.data:spring-data-keyvalue"
}
~~~

**Kotlin DSL — build.gradle.kts**

~~~kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:${springBootVersion}"))
    implementation("org.springframework.data:spring-data-keyvalue")
}
~~~

In this example, `springBootVersion` is a project-defined property pointing to the Spring Boot version in use. You can declare that property in `gradle.properties`:

~~~properties
springBootVersion=YOUR_COMPATIBLE_SPRING_BOOT_VERSION
~~~

If the project already uses the Spring Boot dependency management plugin or imports the Boot BOM elsewhere, there is no need to import the platform a second time. Keep a single consistent source of version management.

### Non-Spring Boot Projects

For projects using Spring Framework and Spring Data directly, import the Spring Data BOM using `platform`:

**Groovy DSL — build.gradle**

~~~groovy
dependencies {
    implementation platform("org.springframework.data:spring-data-bom:${springDataBomVersion}")
    implementation "org.springframework.data:spring-data-keyvalue"
}
~~~

**Kotlin DSL — build.gradle.kts**

~~~kotlin
dependencies {
    implementation(platform("org.springframework.data:spring-data-bom:${springDataBomVersion}"))
    implementation("org.springframework.data:spring-data-keyvalue")
}
~~~

Declare the `springDataBomVersion` property in `gradle.properties` according to the selected release train:

~~~properties
springDataBomVersion=YOUR_COMPATIBLE_SPRING_DATA_RELEASE_TRAIN
~~~

A Gradle platform applies dependency management rules from the BOM. Spring Data dependencies can then be declared without repeating the version on each line.

## 4. Choosing the Right Configuration

Gradle dependency configurations and Maven scopes indicate at which stage a dependency is used:

| Need | Maven | Gradle |
|---|---|---|
| Application needs the library at compile and runtime | `compile` (default when scope is omitted) | `implementation` |
| Library is used only in test code | `test` | `testImplementation` |
| Manage versions via BOM | `dependencyManagement` with `type=pom`, `scope=import` | `platform(...)` inside dependencies |

For an application that actually uses KeyValue at runtime, declare the dependency in the application scope/configuration—typically Maven's default or `implementation` in Gradle. Only use test scope when production code does not reference this module.

You do not need to manually declare every transitive dependency if it is already provided by the artifact. If your project enforces a dependency allowlist, inspect the dependency graph to see which libraries are pulled in and whether any other component needs to be declared directly.

## 5. Verifying Dependencies After Declaration

After editing the build file, run a dependency check command to confirm the module resolves and no version is unexpectedly overridden.

**Maven:**

~~~bash
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-keyvalue
~~~

You can inspect the full dependency tree if you need to check related Spring Data Commons or Spring Framework versions:

~~~bash
mvn dependency:tree
~~~

**Gradle:**

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

To find why Gradle chose a specific version:

~~~bash
./gradlew dependencyInsight --dependency spring-data-keyvalue --configuration runtimeClasspath
~~~

On Windows, you can run the corresponding wrapper `gradlew.bat`. If the dependency fails to resolve, check the group/artifact coordinates, Maven repository configuration, network connectivity, and BOM version. If the dependency resolves but the application encounters compatibility errors at startup, check the Spring Data Commons, Spring Framework, and Spring Boot versions in the same dependency tree.

## 6. A Dependency Is Not Yet Store Configuration

Declaring `spring-data-keyvalue` only places the module on the classpath. It does not decide where the application stores data and does not automatically create every bean required for a specific store.

When moving forward with implementation, determine which adapter will be used:

- For learning examples or temporary data, you can configure the Map-based adapter if it fits the application's goals.
- For an external store, you must add the corresponding integration module and configure the connection, credentials, and operational properties of that store.
- If using repositories, you must enable the appropriate repository mechanism and provide the configuration components required by the adapter type.
- If operating directly, you can configure and use `KeyValueTemplate` or `KeyValueOperations`.

A Spring Boot application can use Boot's parent/BOM to manage versions, but using Spring Boot does not automatically mean every KeyValue adapter is already configured. Check the documentation for the specific adapter before writing bean configurations.

In particular, the Map-based adapter typically stores data in process memory. A successfully resolved dependency does not make data persist across restarts, nor does it cause multiple instances to share the same Map. If durability, recoverability, or data sharing is required, you must choose a store and adapter that satisfy those requirements.

## 7. Checklist Before Moving to Configuration

- [ ] Determine whether the project uses Spring Boot or manages Spring Data directly.
- [ ] Choose a Boot version or Spring Data release train compatible with your project's Java and Spring Framework versions.
- [ ] Declare `org.springframework.data:spring-data-keyvalue` in Maven or Gradle.
- [ ] Use the existing BOM to manage versions and avoid scattered manual version declarations.
- [ ] Place the dependency in the scope/configuration matching its usage in the application.
- [ ] Inspect the dependency tree or dependency insight to catch conflicting versions.
- [ ] Identify the adapter, repository configuration, and storage location to use in the next step.

Once these steps are complete, the project has the Spring Data KeyValue module on its classpath with consistently managed versions. The next step is configuring the adapter and repositories or template so the application can actually work with key–value data.
