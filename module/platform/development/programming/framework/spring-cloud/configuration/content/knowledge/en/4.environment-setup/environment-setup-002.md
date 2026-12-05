# Managing Versions with the Spring Cloud BOM in Maven and Gradle

A Spring Boot application using Spring Cloud Config typically pulls in multiple Spring Cloud libraries and related foundational libraries. If each dependency declares its own version, the project can accidentally combine modules released for different Spring Boot generations. Compatibility errors sometimes appear only at startup, when auto-configuration is loaded, or when internal APIs no longer align.

Spring Cloud provides a BOM (Bill of Materials) named `spring-cloud-dependencies` to manage the versions of modules belonging to the same release train. Maven and Gradle can import this BOM so that Spring Cloud dependencies use a coordinated set of versions. As a result, the team only needs to select a release train compatible with the Spring Boot version in use and let the build tool apply the corresponding component versions.

## 1. What Problem Does a BOM Solve?

A BOM is a Maven POM with `packaging` set to `pom` that contains dependency management rules. A BOM typically declares versions for many libraries in its `dependencyManagement` section. When a project imports the BOM, it can declare dependencies covered by the BOM without repeating the version on each line.

For example, a service might need Config Client, service discovery, and load balancing. These modules have their own release cycles, yet they are released together under a Spring Cloud release train. The BOM describes the recommended version set for that release train.

Without a BOM, the configuration can become fragmented:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
        <version>...</version>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-loadbalancer</artifactId>
        <version>...</version>
    </dependency>
</dependencies>
```

When using a BOM, the project declares the release train version once in dependency management; the starters only need dependency coordinates. The BOM manages versions, while the dependencies in `<dependencies>` actually add the libraries to the classpath. Importing the BOM alone does not automatically add Config Client or Config Server to the application.

## 2. Choosing a Release Train Compatible with Spring Boot

Spring Boot and Spring Cloud have a compatibility matrix across release lines. You should not pick a Spring Cloud version simply because it is the latest or because it compiles on a local machine. Before updating, determine the project's Spring Boot version, check the compatibility matrix, and select a Spring Cloud release train supported for that version.

Selection principles:

- Use a single consistent Spring Cloud release train across modules in the same application or build system.
- Choose a supported service/patch release within the selected release train, according to current Spring Cloud project recommendations.
- Read the release notes when upgrading a release train because there may be compatibility, dependency, or configuration changes.
- Avoid mixing starters from multiple release trains, milestone versions, snapshots, and GA releases on the same classpath unless there is an explicit experimental reason.
- When upgrading Spring Boot, re-check the compatible Spring Cloud release train; do not assume the current BOM remains suitable.

The Spring Boot BOM and the Spring Cloud BOM have different management scopes. The Spring Boot parent or `spring-boot-dependencies` manages Spring Boot versions and many foundational dependencies. `spring-cloud-dependencies` manages Spring Cloud modules along with related dependencies in the release train. A Spring Boot project typically uses both: the Boot parent/BOM for the Boot platform and the Cloud BOM for the Spring Cloud ecosystem.

No single version pair fits every project. Specific versions must be taken from the compatibility matrix and release documentation at the time of the upgrade. The examples below use the placeholder `SPRING_CLOUD_RELEASE_TRAIN_VERSION`; replace it with a verified release train version before building.

## 3. Importing the Spring Cloud BOM in Maven

With Maven, import the BOM inside `<dependencyManagement>` using `type` `pom` and `scope` `import`:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>SPRING_BOOT_VERSION</version>
        <relativePath/>
    </parent>

    <properties>
        <java.version>17</java.version>
        <spring-cloud.version>SPRING_CLOUD_RELEASE_TRAIN_VERSION</spring-cloud.version>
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
</project>
```

`SPRING_BOOT_VERSION` and `SPRING_CLOUD_RELEASE_TRAIN_VERSION` are example placeholders, not downloadable Maven versions. Replace them with the specific versions chosen by your project. If the project does not use `spring-boot-starter-parent`, you can import `spring-boot-dependencies` as a BOM in `dependencyManagement` and still import the Spring Cloud BOM in the same way.

Once the BOM is imported, Maven looks up the version of `spring-cloud-starter-config` from dependency management. Therefore, the dependency in `<dependencies>` does not need a `<version>` element. The same approach applies to other Spring Cloud starters in the release train.

### A BOM Is Not a Runtime Dependency

Placing a BOM in `<dependencyManagement>` with `scope=import` only brings version management rules into the Maven model. It does not place Config Client classes onto the classpath. For an application to use Config Client, you still need to declare `spring-cloud-starter-config` in `<dependencies>`. A Config Server application needs to declare the corresponding `spring-cloud-config-server` dependency.

### When a Project Has Multiple Maven Modules

For multi-module projects, manage the release train version in the parent POM or a shared base POM. Child modules inherit dependency management and declare only the starters each module actually uses. This prevents situations where module A uses one patch release while module B uses a different patch release.

For example, the parent POM can contain `<properties>` and `<dependencyManagement>` as shown above; child modules only need:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
</dependencies>
```

There is no need to re-declare the BOM in each module if the module inherits from a parent that already has that configuration. If a module does not inherit from the right parent or sits outside the module tree, it will not automatically receive this dependency management.

## 4. Importing the Spring Cloud BOM in Gradle

Gradle supports Maven BOMs through dependency platforms. This native approach does not require a separate dependency management plugin.

Example with Gradle Kotlin DSL (`build.gradle.kts`):

```kotlin
val springCloudVersion = providers.gradleProperty("springCloudVersion").get()

dependencies {
    implementation(platform("org.springframework.cloud:spring-cloud-dependencies:$springCloudVersion"))

    implementation("org.springframework.cloud:spring-cloud-starter-config")
}
```

Put the version in `gradle.properties` at the project root:

```properties
springCloudVersion=SPRING_CLOUD_RELEASE_TRAIN_VERSION
```

With Gradle Groovy DSL (`build.gradle`), the corresponding syntax is:

```groovy
def springCloudVersion = providers.gradleProperty('springCloudVersion').get()

dependencies {
    implementation platform("org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}")

    implementation 'org.springframework.cloud:spring-cloud-starter-config'
}
```

Replace the placeholder in `gradle.properties` with the compatible release train. `platform(...)` imports version constraints from the BOM so Gradle uses them when resolving dependency versions. Spring Cloud dependencies managed by the platform can omit an individual version in their declaration.

### Using the Dependency Management Plugin

Some existing Gradle projects include the `io.spring.dependency-management` plugin, often used alongside the Spring Boot Gradle plugin. When a project is standardized this way, you can import the BOM using the plugin's DSL:

```groovy
ext {
    set('springCloudVersion', 'SPRING_CLOUD_RELEASE_TRAIN_VERSION')
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}

dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-config'
}
```

There is no need to apply both a native platform and the dependency management plugin for the same BOM simultaneously unless you have a clear reason. Follow one consistent management approach across the project to avoid confusion when Gradle resolves constraints.

### `platform` and `enforcedPlatform`

Gradle `platform(...)` imports dependency constraints from the BOM. If other constraints or dependencies participate in version resolution, Gradle still applies its normal conflict resolution rules.

`enforcedPlatform(...)` applies the versions in the platform as strict/forced versions and can affect the dependency graph of dependent projects. Use it only when the team genuinely wants to force those versions and understands the impact when the project is consumed as a library. For typical applications, `platform(...)` is usually the better choice.

## 5. Declaring Config Client and Config Server

After importing the BOM, each module declares dependencies according to its role. Maven example:

```xml
<dependencies>
    <!-- Application retrieving configuration from Config Server -->
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
</dependencies>
```

A module implementing Config Server uses the server dependency:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-config-server</artifactId>
</dependency>
```

With Gradle, the corresponding declaration is:

```kotlin
dependencies {
    implementation("org.springframework.cloud:spring-cloud-config-server")
}
```

Do not add individual versions to Spring Cloud artifacts when the BOM already manages them. If a dependency is not managed by the BOM, determine its version from that dependency's own documentation or another suitable BOM; do not guess a version by copying the release train version number.

## 6. Checking the Actual Versions Selected by the Build

Successfully importing a BOM is not enough to guarantee that the entire dependency graph matches expectations. A dependency with an explicitly declared version, another BOM, or a resolution rule can produce a different result than intended. After changing the BOM, inspect the build model and dependency graph.

### Maven

View the dependency tree:

```bash
mvn dependency:tree
```

Filter Spring Cloud dependencies:

```bash
mvn dependency:tree -Dincludes=org.springframework.cloud
```

View the effective POM to inspect the BOM and dependency management after Maven merges parents, profiles, and current configuration:

```bash
mvn help:effective-pom
```

If a dependency has an unexpected version, inspect the dependency tree to find the path pulling it in, and check the effective POM to locate management declarations or explicit versions. Do not fix it by adding an arbitrary version in a child module before identifying the source of the conflict.

### Gradle

View the dependency graph of the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Check why Gradle selected a version for a specific module:

```bash
./gradlew dependencyInsight --dependency spring-cloud-starter-config --configuration runtimeClasspath
```

On Windows, you can use `gradlew.bat` instead of `./gradlew`. Configuration names can vary depending on module type and plugins; choose the classpath appropriate for the application under inspection.

The `dependencyInsight` output helps identify constraints from the platform, directly requested versions, and why Gradle upgraded or selected a version. This is a useful step when multiple BOMs or transitive dependencies affect the same artifact.

## 7. Common Errors When Managing a BOM

| Symptom | Common Cause | Resolution |
|---|---|---|
| Maven reports missing version for starter | BOM is not properly imported in `dependencyManagement`, coordinates are wrong, or version property is not set | Check the effective POM, BOM placement, and property value |
| Gradle cannot find version for dependency | Platform is not declared in the appropriate configuration or the version property is missing | Check `platform(...)`, `gradle.properties`, and the dependency graph |
| Application fails compatibility check at startup | Spring Boot and Spring Cloud release train are not a compatible pair | Check the compatibility matrix, pick a compatible release train, and review release notes |
| A module uses a different version than expected | Explicit version, another BOM, or a resolution rule is interfering | Use `dependency:tree`, `effective-pom`, or `dependencyInsight` to locate the source |
| Child module does not receive the BOM | Module does not inherit the Maven parent or does not apply the platform in Gradle | Move version management to the root configuration or apply the platform to the right module |
| Upgrading the BOM causes compilation errors | API or dependency changes came with the new release train | Read release notes, update code for compatibility, and run relevant tests |

An easy mistake to make is adding versions directly to each starter to silence build errors. This can hide the underlying reason—such as an unimported BOM or an unsuitable release train—while creating a hard-to-reproduce classpath. Fix the source of version management in the parent or platform first, and only apply individual overrides when there is a documented reason.

## 8. Controlled Version Upgrade Process

When updating Spring Boot or Spring Cloud, follow a reviewable process:

1. Record the current Spring Boot, Java, and Spring Cloud release train versions.
2. Consult the compatibility matrix and select a supported release train for the target Boot version.
3. Update a single centralized property in the parent POM or `gradle.properties`/version catalog.
4. Inspect the dependency graph to detect overridden versions and conflicting dependencies.
5. Read the release notes for Spring Boot, Spring Cloud, and upgraded modules.
6. Build all related modules, run automated tests, and verify startup and Config Server connectivity behavior.
7. Record the verified artifact versions so all environments use the same dependency set.

In a multi-module project, there should be a single place managing the release train. With Gradle, you can centralize the property in `gradle.properties` or a version catalog; with Maven, use a property in the parent POM. Avoid letting each module set its own separate Cloud version number.

If the system requires reproducible builds, you can combine a BOM with dependency locking or a mechanism for storing verified build outputs. The BOM defines the managed constraint set, while dependency locking records the exact versions resolved during a build. The two mechanisms serve related purposes and do not replace each other.

## 9. Principles to Remember

- Use `spring-cloud-dependencies` to synchronize the versions of modules belonging to a Spring Cloud release train.
- Choose the release train based on the Spring Boot and Spring Cloud compatibility matrix at the time of upgrade.
- With Maven, import the BOM in `<dependencyManagement>` with `type=pom` and `scope=import`.
- With Gradle, use `platform(...)` or whichever BOM management approach the project has standardized on.
- A BOM manages versions; you still need to declare the starters you use in dependencies.
- Avoid explicit versions on individual starters when the BOM already manages them, unless an override is intentional and verified.
- Inspect the dependency tree and resolved versions after every BOM upgrade.
- Centralize release train management in multi-module projects so services build consistently.

The Spring Cloud BOM helps Maven and Gradle use a coordinated set of Spring Cloud versions. By combining a BOM with the Spring Boot compatibility matrix, centralized dependency configuration, and dependency graph checks, the team can prepare a stable build environment for Config Server, Config Client, and other Spring Cloud components.
