# Choosing a Micrometer Version Compatible with Your JDK and Framework

## Objectives

When adding Micrometer to a Java application, the first question is usually which Micrometer version to use. Picking the latest version by version number alone is not enough to guarantee the application will run. That version must also match the JDK used to compile and run the application, the framework in use, the integration libraries, and the metrics export registry.

This decision directly affects compilation, startup, auto-configuration, and future upgrades. A Micrometer version may run standalone on a given JDK yet still be incompatible with the set of libraries managed by the framework. Therefore, check the entire dependency graph before adding or upgrading dependencies.

After this lesson, you will be able to:

- Identify the minimum JDK of your application and of the Micrometer modules you need.
- Choose a Micrometer version based on the Spring Boot or framework version you are running.
- Use a BOM to align core, registry, and test module versions.
- Declare dependencies with Maven or Gradle.
- Inspect the actually resolved versions and verify the application after an upgrade.

## Three Compatibility Layers to Check

Version selection should follow this order:

1. **Application JDK:** Identify the lowest Java version that your build environment, runtime environment, and deployment image must support.
2. **Framework and platform:** Identify the Spring Boot, Spring Framework, or other framework version; review its JDK requirements and the dependency set tested by the framework.
3. **Micrometer and registry:** Choose the Micrometer release line compatible with the framework, then use the appropriate registry module for your metrics backend.

Micrometer core is a relatively framework-independent Java library. Most Micrometer artifacts work with Java 8 and later, though some additional artifacts have higher requirements, such as modules dedicated to Java 11 or Jetty 11. When an application uses Spring Boot, Spring Boot's JDK requirement is usually higher than Micrometer's baseline requirement and becomes the limiting constraint to follow.

Beyond the JDK, also check related components:

- Spring Framework and Spring Boot versions.
- Kotlin or Groovy versions if the project uses those languages.
- The servlet container or web server if a corresponding integration module is used.
- Monitoring system client versions and export protocols.
- Other libraries sharing Micrometer, such as Spring Integration, Reactor, or Hibernate.

Do not assume two dependencies are compatible simply because they compile together. They must also work together at runtime and belong to vendor-supported release lines.

## Checking JDK Requirements

### Distinguishing Build JDK and Runtime JDK

A project may be compiled on a newer JDK yet deployed on an older JRE or JDK. In that case, the compiler's Java version does not prove that every dependency can run on the runtime.

Check at least three places:

- The JDK running Maven or Gradle on developer machines and CI.
- The Java toolchain or the project's source/target/release configuration.
- The JDK present in the container image or deployment host.

The following commands help identify the current environment:

~~~bash
java -version
./mvnw -version
./gradlew --version
~~~

On Windows, you can use the corresponding wrappers:

~~~powershell
java -version
.\mvnw.cmd -version
.\gradlew.bat --version
~~~

The wrapper commands show which Java version Maven or Gradle is running on. Toolchain settings and the deployment runtime still need to be checked separately.

For example, a project can declare a Java 17 toolchain in Gradle:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

A toolchain standardizes the compiler used during builds. It does not automatically upgrade the JDK inside the production container. The deployment image must still contain a JDK/JRE new enough to load the bytecode of both the application and its dependencies.

### Spring Boot JDK Requirements

Spring Boot defines the JDK baseline for the entire application. The following figures are examples from stable releases published as of November 2026:

| Platform | Minimum JDK | Published Supported JDK Range | Minimum Spring Framework |
|---|---:|---:|---|
| Spring Boot 3.5.16 | 17 | up to Java 25 | 6.2.19 |
| Spring Boot 4.2.0 | 17 | up to Java 27 | 7.1.0 |

These are requirements of the specific Spring Boot releases, not a standalone Micrometer compatibility matrix. A newer Spring Boot release may support newer JDKs, which does not mean every legacy application is ready to upgrade. Always check the exact version your project uses in Spring Boot's System Requirements documentation.

### Module-Specific Micrometer Requirements

Micrometer is split into multiple artifacts. The core module contains the instrumentation API and common meter types. Additional integration modules may use APIs or classes from a specific JDK, web server, or framework.

For example:

- micrometer-core provides the general metrics API.
- micrometer-registry-prometheus provides the registry that exports metrics in Prometheus format.
- micrometer-test provides testing utilities.
- micrometer-java11 or micrometer-jetty11 are modules with specific JDK or platform requirements.
- micrometer-java21 adds instrumentation for Java 21 capabilities, such as observing virtual threads in supported integrations.

When choosing a module whose name is tied to a JDK version, check the documentation for that specific artifact. Do not assume every module in Micrometer shares the same Java baseline as micrometer-core.

## Choosing a Version by Framework

### When Using Spring Boot

Spring Boot provides a curated set of dependencies selected and tested together through the spring-boot-dependencies BOM. This BOM manages the versions of Micrometer and related libraries. If your project already uses Spring Boot dependency management, let Spring Boot choose the Micrometer version.

The two examples below show the Micrometer versions managed by Spring Boot release lines as of November 2026:

| Spring Boot | BOM-Managed Micrometer Version | Notes |
|---|---:|---|
| 3.5.16 | 1.15.12 | Spring Boot 3.5 line, requires Java 17 or later |
| 4.2.0 | 1.18.0 | Spring Boot 4.2 line, requires Java 17 or later |

The versions in the table are reference examples for the stated releases, not fixed rules for every Spring Boot patch release. When upgrading Spring Boot, review the managed dependency coordinates for that exact new version.

An important benefit of the BOM is keeping Micrometer modules aligned. If the Prometheus registry is declared without a version, Spring Boot selects the version matching its dependency set.

### Spring Boot 3.x

With Spring Boot 3.x, Actuator provides Micrometer integration and auto-configuration. The example below adds Actuator and the Prometheus registry. Dependency versions are managed by Spring Boot:

~~~xml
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
~~~

With Gradle Kotlin DSL, if the project has applied the Spring Boot plugin and configured the corresponding dependency management:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

There is no need to pin a separate Micrometer version on each dependency. When using the Spring Boot parent or BOM, let dependency management supply the version.

### Spring Boot 4.x

Spring Boot 4 separates modules and starters more explicitly. The Micrometer Metrics starter is named spring-boot-starter-micrometer-metrics. For an application needing Actuator endpoints and Micrometer metrics, you can declare the following dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-micrometer-metrics</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

With Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-micrometer-metrics")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

These dependencies must use the same Spring Boot BOM version. Do not assign a manual version to the registry if the BOM already manages it. When using a higher-level starter that already brings Micrometer Metrics into the dependency graph, avoid redundant declarations; inspect the dependency tree to see what is already included.

### When Not Using Spring Boot

For plain Java applications or applications using Spring Framework without Spring Boot dependency management, you can import the Micrometer BOM to align Micrometer artifacts.

Gradle example:

~~~kotlin
dependencies {
    implementation(platform("io.micrometer:micrometer-bom:1.18.0"))
    implementation("io.micrometer:micrometer-core")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    testImplementation("io.micrometer:micrometer-test")
}
~~~

Maven example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-bom</artifactId>
            <version>1.18.0</version>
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

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Version 1.18.0 in the example illustrates a Micrometer BOM release at the time this article was updated. When starting a new project, check the releases page and support policy to pick the latest supported patch release, and verify the JDK requirement of every module you need.

If another framework already provides its own BOM or extension for Micrometer, prefer the dependency set supported by that framework. Only import the Micrometer BOM directly when no more suitable dependency management exists.

## BOM and Version Management

### What Problem Does a BOM Solve?

Micrometer has multiple artifacts released together in a single release train, such as:

- micrometer-core.
- micrometer-commons.
- micrometer-observation.
- micrometer-registry-prometheus or a registry for another backend.
- micrometer-test.

If each artifact is given an independent version, the project can accidentally mix modules from different release lines. When internal APIs or integration behavior change, mixing versions can cause compilation failures or runtime errors.

A BOM (Bill of Materials) declares recommended versions for a group of dependencies. After importing the BOM, dependencies in that group can be declared without repeating their versions.

Use only one primary version management source for the same group of dependencies:

| Project Type | Preferred Management Source |
|---|---|
| Spring Boot with parent/BOM | Spring Boot dependency management |
| Spring Framework without Boot | Micrometer BOM or organization platform BOM |
| Plain Java | Micrometer BOM |
| Other framework with a metrics extension | Official framework BOM/extension |

Do not let the Spring Boot BOM manage Micrometer while simultaneously importing another Micrometer BOM without a clear reason and checking precedence rules. Two BOMs can specify different versions; the final outcome depends on Maven or Gradle resolution rules.

### Do Not Upgrade Only micrometer-core

A common mistake is upgrading micrometer-core to a newer version while leaving micrometer-registry-prometheus or micrometer-test on an older version. This makes the dependency graph inconsistent.

If you need to override a framework-managed version:

1. Identify the specific bug or feature you need to address.
2. Check which Micrometer versions the framework supports.
3. Read Micrometer's release notes and compatibility notes.
4. Check whether related Micrometer artifacts can be upgraded together.
5. Run compilation checks, unit tests, integration tests, and export verification.
6. Document the reason for the override so it can be re-evaluated on the next framework upgrade.

Do not override a version simply because its number is higher. A newer version may change APIs, modules, or behaviors that the framework has not yet integrated and tested.

## Reviewing Micrometer's Support Policy

Technical compatibility and active support are two different criteria. An older release line may still run, yet have passed its community bug-fix window.

The Micrometer support policy page publishes the initial release date and end-of-support date for each line. As of November 2026, the published information includes:

| Micrometer Line | Initial Release | End of OSS Support |
|---|---|---|
| 1.18.x | 2026-11 | 2027-12 |
| 1.17.x | 2026-06 | 2027-07 |
| 1.16.x | 2025-11 | 2026-12 |
| 1.15.x | 2025-05 | 2026-06 |

OSS support is the period during which the community provides bug fixes and security updates. Some lines may continue to receive commercial support after OSS support ends. Check the current policy rather than relying solely on version numbers.

For example, Spring Boot 3.5.16 manages Micrometer 1.15.12. According to Micrometer's support schedule, the 1.15.x line passed its OSS support end date in June 2026, even though extended commercial support programs may exist. If operational policy requires a Micrometer line still under OSS support, the team needs to evaluate the framework roadmap, commercial support policies, and compatibility before changing the BOM.

For production:

- Prefer stable releases and the latest patch version in a supported line.
- Avoid using SNAPSHOT, milestone, or release candidate versions as production dependencies unless you have a dedicated testing process.
- Check security advisories and release notes before every upgrade.
- Track end-of-support dates for critical dependencies in your upgrade plan.

## Inspecting Resolved Dependencies

Declarations in a build file only express intent. Maven or Gradle determines the actual versions after applying BOMs, dependency constraints, and transitive dependencies.

### Maven

View all Micrometer dependencies in the dependency tree:

~~~bash
./mvnw dependency:tree -Dincludes=io.micrometer
~~~

On Windows:

~~~powershell
.\mvnw.cmd dependency:tree -Dincludes=io.micrometer
~~~

You can generate the effective POM to inspect dependency management after Maven applies the parent and BOMs:

~~~bash
./mvnw help:effective-pom
~~~

In the output, verify whether artifacts such as micrometer-core, micrometer-commons, micrometer-observation, and your registry share the same version line.

### Gradle

View the runtime dependency tree:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Find out why Gradle selected a specific version:

~~~bash
./gradlew dependencyInsight --dependency micrometer-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency micrometer-registry-prometheus --configuration runtimeClasspath
~~~

The dependencyInsight command is especially helpful when a transitive dependency requests a different version than the one provided by the BOM. Its output shows the dependency path and resolution rule that led to the final version.

### Reading the Output

Suppose the dependency tree displays:

~~~text
io.micrometer:micrometer-core:1.18.0
io.micrometer:micrometer-commons:1.18.0
io.micrometer:micrometer-observation:1.18.0
io.micrometer:micrometer-registry-prometheus:1.18.0
~~~

This indicates that the core modules are aligned on the same line. If the output shows both 1.15.x and 1.18.x, find which dependency pulled in the older version, then decide how to handle it in the BOM or dependency constraints. Do not exclude modules arbitrarily, as a transitive dependency may be required by another library.

## Version Selection Workflow for a New Project

Follow this sequence:

1. **Lock down the production JDK.** Identify the minimum JDK the application must run on in servers or containers.
2. **Select the framework.** Check which framework versions are supported and their corresponding JDK requirements.
3. **Identify dependency management.** Check whether the framework provides a BOM or extension that manages Micrometer.
4. **Select the registry.** Pick the right artifact for Prometheus, OTLP, Datadog, Graphite, or whichever backend you use.
5. **Choose a supported line.** Cross-reference Micrometer's support policy and release notes.
6. **Let the BOM manage versions.** Do not pin individual module versions if a BOM already manages them.
7. **Inspect the dependency graph.** Use dependency:tree or dependencyInsight to confirm resolved versions.
8. **Test on the target runtime.** Build, run tests, and start the application using the same JDK as production.

An example decision matrix:

| Context | Selection Approach |
|---|---|
| Spring Boot 3.5 app running Java 17 | Keep the Micrometer version managed by that Boot version's BOM; separately assess the support status of that line |
| Spring Boot 4.2 app running Java 21 | Use the Spring Boot 4.2 BOM; add the Micrometer Metrics starter and the corresponding registry |
| Plain Java app running Java 17 | Use the Micrometer BOM for a supported stable line, after confirming each artifact is compatible with JDK 17 |
| App on another framework | Prefer the framework's official BOM or extension; only manage Micrometer manually if the framework provides none |

## Upgrading Micrometer Safely

Upgrading Micrometer independently of the framework can be useful when you need a security fix or a new feature. However, this change affects the entire group of related artifacts and may change how the registry exports data.

Before upgrading:

- Read the release notes between the current version and the target version.
- Check for deprecated or removed APIs.
- Check for changes in the registry you use, especially metric formats, metric names, and labels.
- Verify the JDK requirements of the new modules.
- Identify other libraries sharing Micrometer.

After upgrading:

- Run compilation and all unit tests related to instrumentation.
- Run integration tests to verify auto-configuration and export endpoints.
- Inspect the dependency tree to confirm all artifacts are aligned.
- Start the application on the exact production JDK.
- Compare metric names, tags, units, and histograms before and after if dashboards or alerts depend on them.

If upgrading both the framework and Micrometer at the same time, separate the changes into steps when possible. That makes it easier to isolate whether an issue comes from the framework, JDK, or registry.

## Common Compatibility Pitfalls

**Picking the latest Micrometer for an older framework.** The framework may not have been tested with newer APIs or modules. Start from the framework's BOM.

**Checking only the compile JDK.** Bytecode may be produced on a newer JDK and fail to run on an older runtime. Check both the Java toolchain and container images.

**Assigning separate versions to each registry.** The registry can drift out of sync with micrometer-core. Use a BOM to align them.

**Importing multiple BOMs with conflicting versions.** Resolution results may differ from expectations. Establish one primary version management source and inspect the dependency tree.

**Using an incompatible integration module artifact.** A module for Jetty, Jakarta, or a specific JDK may have its own requirements. Check the documentation for that exact artifact.

**Ignoring the support policy.** A version may still run while no longer receiving community bug fixes. Check the support schedule before choosing it for production.

**Using preview releases in production.** Milestones, release candidates, and snapshots are for testing. Use them in production only when the organization has an explicit risk acceptance process.

## References

- [Micrometer - Installing](https://docs.micrometer.io/micrometer/reference/installing.html): how to add the Micrometer BOM and registry dependencies.
- [Micrometer - Support](https://micrometer.io/support/): support schedule for Micrometer release lines.
- [Micrometer GitHub](https://github.com/micrometer-metrics/micrometer): Java requirements per artifact and release details.
- [Spring Boot 3.5 - System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html): JDK and Spring Framework baselines for Boot 3.5.
- [Spring Boot 4.2 - System Requirements](https://docs.spring.io/spring-boot/4.2/system-requirements.html): JDK and Spring Framework baselines for Boot 4.2.
- [Spring Boot 3.5 - Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html): dependency versions managed by the Boot 3.5 BOM.
- [Spring Boot 4.2 - Managed Dependency Coordinates](https://docs.spring.io/spring-boot/4.2/appendix/dependency-versions/coordinates.html): dependency versions managed by the Boot 4.2 BOM.
- [Spring Boot 4.2 - Metrics](https://docs.spring.io/spring-boot/4.2/reference/actuator/metrics.html): Micrometer and registry integration.

## Conclusion

To choose a Micrometer version, first determine the production JDK, then identify the framework and BOM managing dependencies. For Spring Boot, prefer the Micrometer version provided by that exact Spring Boot line; for standalone applications, use the Micrometer BOM to align core, registry, and test modules. Finally, verify the support policy, dependency graph, and run the application on the target runtime. This process yields a compatible, verifiable, and maintainable set of versions.
