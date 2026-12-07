# Managing Versions with the Micrometer BOM or Spring Boot BOM

A Java application may use multiple libraries within the Micrometer ecosystem, such as `micrometer-core`, `micrometer-observation`, and a registry like `micrometer-registry-prometheus`. These modules must be compatible with each other. If each dependency declares its own separate version, the application can easily run into mismatched Micrometer module versions, unexpected transitive dependency versions, or hard-to-maintain build configurations.

A BOM (Bill of Materials) solves this by centralizing version management for a group of libraries. Instead of declaring a version on every dependency, the project imports the BOM once and declares the needed artifacts. The build tool resolves the versions managed by the BOM.

With Micrometer, there are two common options:

- **Micrometer BOM** (`io.micrometer:micrometer-bom`) manages the versions of modules belonging to the Micrometer project. This option fits applications that manage Micrometer themselves or do not use the Spring Boot BOM to manage those dependencies.
- **Spring Boot BOM** (`org.springframework.boot:spring-boot-dependencies`) manages a broader set of dependencies, including the Micrometer versions selected by that Spring Boot release. This is usually the right choice for Spring Boot applications.

The goal is for Micrometer modules to resolve to a consistent version set while aligning with the Spring Boot platform if the application uses it.

## 1. How Does a BOM Manage Versions?

A BOM is a POM artifact that publishes dependency management metadata. When importing a BOM, the project inherits the version rules for the dependencies listed in that BOM. A BOM is not a code library that the application calls directly, nor does it automatically add every artifact in the BOM to the classpath.

For example, after importing the Micrometer BOM, a project can declare `micrometer-core` and `micrometer-registry-prometheus` without specifying a separate version on each artifact. If the registry depends on other Micrometer modules, dependency resolution can also apply the corresponding managed versions.

The version management flow can be summarized as follows:

```mermaid
flowchart TD
    A["Choose the right BOM for the project"]
    B{"Does the app use Spring Boot?"}
    C["Import Micrometer BOM"]
    D["Use Spring Boot BOM"]
    E["Declare needed artifacts<br/>without repeating versions"]
    F["Build tool resolves dependencies"]
    G["Verify actual versions<br/>in the dependency tree"]
    A --> B
    B -->|No| C
    B -->|Yes| D
    C --> E
    D --> E
    E --> F --> G
```

A BOM manages versions, while dependency declarations specify which libraries are actually used. Therefore, importing a BOM does not mean the application already has a registry or has enabled metrics endpoints.

## 2. Using the Micrometer BOM When Managing Micrometer Yourself

Choosing the Micrometer BOM suits Java applications that do not use Spring Boot dependency management, or projects that intentionally manage Micrometer libraries independently of another platform's BOM.

### Maven

Import the BOM in the `dependencyManagement` section:

```xml
<properties>
    <micrometer.version>MICROMETER_VERSION</micrometer.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-bom</artifactId>
            <version>${micrometer.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-core</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Replace `MICROMETER_VERSION` with the chosen Micrometer version published in the dependency repository your project uses. The `micrometer.version` property lets you change the version in a single place.

A few key points to understand:

- `dependencyManagement` sets default managed versions; it does not automatically add dependencies to the project.
- `type=pom` and `scope=import` tell Maven this is a BOM whose management rules should be imported.
- Dependencies inside `dependencies` do not need to repeat `version` if the BOM manages that artifact.
- `runtime` is appropriate when the application only needs the registry at runtime, for example when discovered by Spring or another initialization mechanism. If source code directly references the registry's implementation classes, use a scope appropriate for compilation.

If the project uses multi-module Maven, you can place the BOM import in the parent POM so child modules inherit the version rules. Verify that child modules inherit the proper parent and do not declare separate versions that diverge from the shared configuration.

### Gradle with Native Platform

Gradle supports importing a BOM via platform dependencies:

```groovy
def micrometerVersion = 'MICROMETER_VERSION'

dependencies {
    implementation platform("io.micrometer:micrometer-bom:${micrometerVersion}")

    implementation 'io.micrometer:micrometer-core'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Replace `MICROMETER_VERSION` with the chosen version. `platform(...)` feeds dependency constraints from the BOM into Gradle's resolution process. Micrometer module declarations below it can omit versions because the platform supplies the constraints.

For projects using Groovy DSL, the snippet above goes in `build.gradle`; for Kotlin DSL, the equivalent syntax is:

```kotlin
val micrometerVersion = "MICROMETER_VERSION"

dependencies {
    implementation(platform("io.micrometer:micrometer-bom:$micrometerVersion"))

    implementation("io.micrometer:micrometer-core")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Gradle also provides `enforcedPlatform(...)`, but you should not use it by default for managing BOMs. `enforcedPlatform` forces the versions in the platform and can affect dependency resolution for dependent components. Use `platform(...)` first; only use forced version mechanisms when you clearly understand the impact and have a specific reason.

## 3. Using the Spring Boot BOM for Spring Boot Applications

Spring Boot provides the `spring-boot-dependencies` BOM to manage versions for Spring Framework, Spring Boot, and many integrated libraries. The Micrometer version set is also selected and tested by Spring Boot within the dependency set of that Boot release.

Therefore, Spring Boot applications should generally let Spring Boot manage Micrometer. This helps prevent accidentally picking a Micrometer version incompatible with the running Boot version.

### Maven with Spring Boot Parent

If the project uses `spring-boot-starter-parent`, dependency management is inherited from the parent:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>SPRING_BOOT_VERSION</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Replace `SPRING_BOOT_VERSION` with the Spring Boot version your project uses. There is no need to declare separate versions for Actuator or the Prometheus registry when they are managed by the BOM.

The Actuator starter provides Actuator integration and foundational metrics components. The Prometheus registry still needs to be added as a separate dependency if you want to export metrics in Prometheus format. Adding the registry does not automatically guarantee that the endpoint is exposed or that Prometheus is configured to scrape it.

### Maven Without Spring Boot Parent

If the project must keep its own parent POM, you can import the Spring Boot BOM directly inside `dependencyManagement`:

```xml
<properties>
    <spring-boot.version>SPRING_BOOT_VERSION</spring-boot.version>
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
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Importing the BOM this way allows the project to inherit Spring Boot's dependency management without changing its parent POM. Keep the BOM version aligned with the Spring Boot plugin or Boot platform version the project actually uses.

### Gradle with the Spring Boot Dependency Management Plugin

When a Gradle project uses the `io.spring.dependency-management` plugin, the Spring Boot Gradle plugin can integrate the `spring-boot-dependencies` BOM matching the declared Boot version:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'SPRING_BOOT_VERSION'
    id 'io.spring.dependency-management' version 'DEPENDENCY_MANAGEMENT_PLUGIN_VERSION'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Replace the placeholders with the selected plugin versions. In this setup, there is no need to import an additional Micrometer BOM just to manage Micrometer module versions; the Spring Boot BOM already supplies the corresponding versions.

If a Gradle project does not use `io.spring.dependency-management`, you can use a native platform to import the Spring Boot BOM:

```groovy
def springBootVersion = 'SPRING_BOOT_VERSION'

dependencies {
    implementation platform(
        "org.springframework.boot:spring-boot-dependencies:${springBootVersion}"
    )

    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

The native platform approach fits when you want to use Gradle's built-in dependency management mechanism. If the project already uses Spring's dependency management plugin, follow one consistent mechanism and avoid re-importing the same BOM in multiple places unintentionally.

## 4. Which BOM Should You Choose?

| Scenario | Recommended Choice | Reason |
|---|---|---|
| Plain Java app managing Micrometer manually | Micrometer BOM | Aligns Micrometer modules consistently |
| Standard Spring Boot application | Spring Boot BOM | Uses the Micrometer version set compatible with Boot |
| Maven project with custom parent POM still using Spring Boot | Import Spring Boot BOM | Preserves current parent while receiving Boot dependency management |
| Gradle project using Spring Boot and dependency-management plugin | Spring Boot BOM integrated by the plugin | Versioned dependencies are managed by Boot |
| Gradle project using native dependency constraints | Import BOM with `platform(...)` | Manages versions using Gradle's standard mechanism |

A useful principle is to let one primary BOM take responsibility for version management of a dependency group. For Spring Boot applications, start with the Spring Boot BOM. For applications not using Spring Boot dependency management, the Micrometer BOM is the direct choice for Micrometer modules.

Do not import both the Micrometer BOM and the Spring Boot BOM simultaneously simply because the application has both Micrometer and Spring Boot dependencies. Two BOMs may manage the same artifact. In that case, the result depends on build tool precedence rules and specific configuration, making it hard for readers to tell which version is selected. Only combine multiple BOMs when you have a clear need, understand the precedence order, and verify the resolution outcome.

## 5. Why Shouldn't You Declare Individual Versions per Module?

Suppose a project uses `micrometer-core` at one version and the Prometheus registry at another version. The registry may depend on APIs or other modules from the same release train. Version drift can cause compilation errors, bean initialization failures, class linkage errors, or incompatible runtime behavior.

The example below is hard to maintain because each module picks its own version:

```xml
<dependencies>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-core</artifactId>
        <version>CORE_VERSION</version>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <version>REGISTRY_VERSION</version>
    </dependency>
</dependencies>
```

If the two placeholders point to incompatible versions, the application can fail even when the build succeeds. With a BOM, dependencies only declare artifacts; version selection is centralized in management configuration.

Also watch out for transitive dependencies. Another library may pull in a Micrometer module as an indirect dependency. A BOM helps apply version rules to artifacts it manages, but it does not eliminate the need to inspect the dependency tree, especially when a library declares its own constraint or version.

## 6. When Should You Override the Micrometer Version?

For Spring Boot applications, use the Micrometer version set chosen by the Spring Boot BOM. Only consider overriding when there is a specific reason, such as needing a confirmed bug fix or a tested compatibility requirement.

Before overriding, you must:

1. Identify the exact artifact that needs changing and the reason for the change.
2. Verify that the Micrometer version is compatible with your Spring Boot version, Java version, and remaining Micrometer modules.
3. Manage the change in one centralized place in the build configuration.
4. Check the entire group of related artifacts, not just a single module if they need to share a release train.
5. Run application startup tests and verify the actual registry loaded.
6. Inspect the dependency tree to confirm the final versions match expectations.

If a newer Micrometer version is not yet included in the current Spring Boot BOM, forcing an upgrade can move outside the dependency combination tested by Boot. When possible, upgrading Spring Boot to an appropriate release is usually easier to maintain. If an override is unavoidable, document the reason and scope of impact so the next upgrade can re-evaluate it.

Do not use `enforcedPlatform` or force dependencies project-wide just to silence conflict warnings. Broad forcing can hide root causes and affect libraries outside Micrometer's scope.

## 7. Verifying the Actually Resolved Versions

After configuring a BOM, inspect the versions actually selected by Maven or Gradle. Build files express management intent; dependency reports show the outcome after combining direct dependencies, transitive dependencies, constraints, and override rules.

### Maven

Run the following command in the directory containing the POM of the module to inspect:

```bash
mvn dependency:tree -Dincludes=io.micrometer
```

The output reveals the Micrometer artifacts, their resolved versions, and which dependencies pulled them in. If you need to inspect a specific artifact or expand details, you can use additional options of the Maven Dependency Plugin.

When reading the output, check:

- Whether multiple versions of the same artifact appear across dependency branches.
- Whether the final versions of `micrometer-core` and the registry belong to the expected release train.
- Whether a direct dependency declares a version that prevents the BOM from being the sole management source.
- Whether child modules inherit the right parent or import the right BOM.

### Gradle

Use `dependencies` to view the runtime dependency tree:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Use `dependencyInsight` to see why a version was chosen:

```bash
./gradlew dependencyInsight \
    --dependency micrometer-core \
    --configuration runtimeClasspath
```

You can replace `micrometer-core` with `micrometer-registry-prometheus` or whichever Micrometer artifact you want to inspect. `dependencyInsight` is especially useful when Gradle chooses a version different from what you expected, as it shows the version requests and the reason the version was selected.

If the application compiles but fails at startup, check `runtimeClasspath` as well. A dependency on the compile classpath is not guaranteed to be included at runtime in the scope the application needs.

## 8. Common Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Maven reports missing version for dependency | BOM was not imported or artifact is not managed by the BOM | Check `dependencyManagement`, BOM coordinates, and artifact |
| Dependency tree shows unexpected Micrometer version | Direct version, another BOM, or transitive dependency is affecting resolution | Inspect the dependency tree and remove unnecessary duplicate declarations |
| Core and registry are not in the same expected version set | Fragmented version management or incomplete override | Let a single BOM manage Micrometer modules and re-check the dependency tree |
| Spring Boot app has Actuator but no Prometheus endpoint | Prometheus registry not added or endpoint not configured | Add the appropriate registry, check Actuator config and runtime classpath |
| Gradle does not pick up version from BOM | Platform not declared in the right configuration or module | Check `platform(...)`, dependency configuration, and dependency report |
| Child module uses a different version than parent module | Module does not inherit parent or has its own rules | Check multi-module structure and dependency management in the child module |

Some issues do not come from the BOM. For example, adding the Prometheus registry only resolves the registry dependency; the application still needs endpoint configuration and to ensure the endpoint is exposed via Actuator. Likewise, having the right version does not guarantee the Prometheus server is already scraping the application.

## 9. Version Management Checklist

- [ ] Determine whether the project uses Spring Boot dependency management.
- [ ] Choose one primary BOM to manage Micrometer versions.
- [ ] Import the BOM properly for Maven or Gradle.
- [ ] Do not repeat versions on individual modules if the BOM manages them.
- [ ] With Spring Boot, prefer the Micrometer version provided by the Spring Boot BOM.
- [ ] Only override versions with a clear reason and verified compatibility.
- [ ] Inspect the dependency tree or dependency insight after making changes.
- [ ] Confirm the required registry is present on the runtime classpath.
- [ ] Verify application startup and metrics endpoints in an integration environment.
- [ ] Document upgrade or override decisions to support maintenance.

Managing versions with a BOM keeps Micrometer modules on an intentional, unified version set. In Java applications that manage libraries themselves, the Micrometer BOM is the direct choice. In Spring Boot applications, the Spring Boot BOM is usually the right control point because it keeps Micrometer within the dependency set chosen by the platform. After every change, check the dependency report and the running application to confirm the configuration took effect properly.
