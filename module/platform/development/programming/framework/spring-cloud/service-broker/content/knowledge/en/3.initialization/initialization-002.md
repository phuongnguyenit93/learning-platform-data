# Choosing Compatible Java, Spring Boot, and Spring Cloud Open Service Broker Versions

When initializing a service broker with Spring Cloud Open Service Broker, you must select versions from the same compatibility matrix. Java determines the compile and runtime environment; Spring Boot provides the application foundation; Spring Cloud Open Service Broker (SCOSB) provides the components implementing the Open Service Broker API (OSB API). If the broker also uses other Spring Cloud projects, such as Spring Cloud Kubernetes or Spring Cloud Config, you must also choose the Spring Cloud release train corresponding to your Spring Boot version.

Do not pick individual versions based on the latest numbers shown on Maven Central. A set of versions is suitable only when the Java version, Spring Boot, Spring Cloud Open Service Broker, Spring Cloud release train (if any), and the deployment platform can work together.

## 1. Distinguishing the Versions to Choose

In a service broker project, there are several independent version axes:

| Component | Role | What to Check |
|---|---|---|
| Java Development Kit (JDK) | Compiles and runs the broker application | Minimum Java version required by Spring Boot and SCOSB; JDK supported on dev machines, CI, and the runtime environment |
| Spring Boot | Initializes the application, auto-configuration, web server, and core dependency management | Minimum Java version, bundled Spring Framework, and library compatibility matrix |
| Spring Cloud release train | Manages additional Spring Cloud projects together, such as Kubernetes, Config, or Gateway | The release train must be compatible with the Spring Boot version in use |
| Spring Cloud Open Service Broker | Provides the starter, controllers, models, and interfaces to implement the OSB API | The SCOSB version must be built for the corresponding Spring Boot line and satisfy the OSB API supported by the platform |
| Spring MVC or Spring WebFlux | Provides the web stack to receive OSB API requests | Choose a web stack that fits the broker's I/O model and libraries |

Note that **the Spring Cloud Open Service Broker version is not the Spring Cloud release train version number**. For example, SCOSB 5.2.1 is the Open Service Broker project's own version. Spring Cloud 2025.1.x is the release train managing other Spring Cloud projects. These two values can appear together in the same project, but they must be verified against their respective compatibility documentation.

Spring Cloud Open Service Broker provides a starter for Spring Boot applications and supports both Spring MVC and Spring WebFlux. The project's starter does not pull in either web stack dependency automatically; the application must declare the corresponding Spring Boot web starter. [Spring Cloud Open Service Broker Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/).

## 2. Choosing a Java Version

Java is the first foundation to determine because the JDK is used during compilation, testing, and running the broker.

### Determining the Minimum Java Version

Check the Java requirements of the Spring Boot and SCOSB versions you plan to use. Your project's Java version must meet the highest requirement among those components. For example, the Spring Cloud Open Service Broker 5.2.1 documentation states a requirement of Java 17 or higher. Therefore, JDK 17 is the minimum for a sample setup using SCOSB 5.2.1.

The minimum is not necessarily the only choice. For real deployments, consider a JDK LTS release still supported by your JDK vendor and operational platform. Confirm that the version is compatible with Spring Boot, SCOSB, build tools, monitoring agents, and runtime images. If your infrastructure standardizes on Java 17, you can use Java 17 as a baseline; if your organization uses a newer LTS, run the test suite on that exact JDK before releasing.

### Aligning the JDK Across Environments

A common mistake is using a newer JDK on developer machines while CI or production containers run an older JDK. In that case, source code may compile successfully locally but fail to build or start in other environments.

Align the following values:

- The JDK installed on developer machines.
- The Java toolchain or compiler configuration in Maven/Gradle.
- The JDK installed on CI runners.
- The Java runtime in deployment containers or servers.
- The Java version used by the IDE to import and run the project.

Verify quickly with the following commands:

~~~powershell
java -version
javac -version

# Maven Wrapper
.\mvnw.cmd -v

# Gradle Wrapper
.\gradlew.bat -version
~~~

When working on Windows, use the wrapper scripts with `.cmd` or `.bat` extensions as shown in the example. On Linux and macOS, you can use `./mvnw` and `./gradlew`. Wrappers help teams standardize Maven or Gradle versions, but they do not replace the JDK: the build machine must still have a suitable JDK installed.

## 3. Choosing Spring Boot and the Spring Cloud Release Train

Spring Boot and Spring Cloud have a compatibility relationship organized by release train. When a project uses Spring Cloud modules, select a release train published as compatible with the Spring Boot line in use.

The table below shows key compatibility milestones for modern Spring lines. This reflects Spring documentation at the time of writing; check the project page before every upgrade because service releases can add support or change support status.

| Spring Cloud release train | Compatible Spring Boot line | Notes |
|---|---|---|
| 2026.0.x (Paddington) | 4.2.x | 2026.0.0 GA is built on Spring Boot 4.2.0 |
| 2025.1.x (Oakwood) | 4.0.x; 4.1.x from 2025.1.2 | Suitable for Boot 4.1.x when using a supporting train release |
| 2025.0.x (Northfields) | 3.5.x | Check current support status before choosing |
| 2024.0.x (Moorgate) | 3.4.x | Check current support status before choosing |
| 2023.0.x (Leyton) | 3.2.x and 3.3.x from 2023.0.2 | Older line; review support policy |

Spring Cloud documentation marks several older release trains as having reached end of community support. Therefore, do not take an old compatibility table and assume every line listed still receives security updates. Verify both facts: whether the version is technically compatible and whether it is still supported.

At the time of writing, Spring Cloud 2026.0.0 has been released as GA and is based on Spring Boot 4.2.0. The Spring Cloud 2025.1.x line supports Spring Boot 4.1.x starting from 2025.1.2. If the project only uses Spring Cloud Open Service Broker and no other Spring Cloud modules, it is not strictly necessary to import the Spring Cloud release train BOM just for the OSB starter. If you also use Spring Cloud Kubernetes, Config, or other modules, import the corresponding BOM to manage those module versions consistently.

References: [Spring Cloud project and release train compatibility table](https://spring.io/projects/spring-cloud/), [Spring Cloud 2026.0.0 GA announcement](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/).

## 4. Choosing a Spring Cloud Open Service Broker Version

SCOSB has its own release cycle and compatibility matrix. When choosing a version, check which Spring Boot version the library was built against, the minimum Java version, the accompanying Spring Framework version, and the OSB API level supported.

As of November 27, 2026, the following milestones illustrate how to choose:

| SCOSB Line | Built Against Spring Boot | Spring Framework | Java | OSB API | Status |
|---|---|---|---|---|---|
| 5.2.1 | 4.1.2 | 7.0.10 | 17+ | 2.17 | GA |
| 5.3.x | 4.2.x | 7.1.x | 17+ | 2.17 | Prerelease |

SCOSB 5.2.1 is the stable choice for projects using Spring Boot 4.1.x. The SCOSB 5.3.x line is built for Spring Boot 4.2 and Spring Framework 7.1, but is currently prerelease. If your goal is a production broker requiring GA releases, prefer a GA line matching your chosen Spring Boot version. Only use milestones, release candidates, or snapshots when your project deliberately accepts the risks of prerelease software and has corresponding testing and upgrade plans.

Do not assume every SCOSB 5.x version works with every Spring Boot 4.x version. For example, SCOSB 5.2.1 is built with Spring Boot 4.1.2; the 5.3.x line is the one targeting Spring Boot 4.2. When moving from Boot 4.1 to 4.2, upgrade SCOSB according to the compatibility matrix and rerun integration tests.

Also check the OSB API version supported by the target platform. SCOSB 5.2.1 and the 5.3.x line are announced as supporting OSB API 2.17. If Cloud Foundry, a Kubernetes integration, or an internal marketplace requires a specific API version, confirm the version headers and request/response fields supported by both sides before deployment.

References: [Spring Cloud Open Service Broker](https://spring.io/projects/spring-cloud-open-service-broker/), [SCOSB compatibility matrix and release history](https://github.com/spring-cloud/spring-cloud-open-service-broker/releases).

## 5. Choosing a Concrete Version Set

For a new service broker, start with a clear, supported version set that is reproducible across developer machines, CI, and production.

### Recommended Stable Configuration

The sample version set below uses published compatible GA releases:

| Component | Sample Version | Rationale |
|---|---|---|
| JDK | 17 or higher | Meets the Java baseline of SCOSB 5.2.1 |
| Spring Boot | 4.1.2 | Base version that SCOSB 5.2.1 is built against |
| Spring Cloud release train | 2025.1.2 or higher within the 2025.1.x line, if using other Spring Cloud modules | This line supports Boot 4.1.x starting from 2025.1.2 |
| Spring Cloud Open Service Broker | 5.2.1 | GA release supporting Boot 4.1.2 and OSB API 2.17 |
| Spring Web stack | Spring MVC or Spring WebFlux | Choose one based on the application's I/O model |

This is a starter configuration for learning and building a broker. When deploying in a specific organization, adjust the JDK version to match operational standards and verify the latest patch releases for the Spring Boot, Spring Cloud, and SCOSB lines. Do not pin an old patch version long-term when security patches or compatibility fixes are available.

### Experimental Configuration with Spring Boot 4.2

If you want to try Spring Boot 4.2.0 and Spring Cloud 2026.0.0, you can evaluate the SCOSB 5.3.x line. However, at the time of writing, the 5.3.x line is still prerelease. Use this combination on an experimental branch, run regression tests, and test the OSB API against the target platform. Before using it in production, wait for a compatible SCOSB GA release or obtain formal prerelease sign-off from operations.

## 6. Declaring Dependencies with Maven

Maven can use the Spring Boot parent to manage Spring Boot dependencies while importing the Spring Cloud BOM if the project uses additional modules from the Spring Cloud release train. The SCOSB version is declared explicitly via its own property.

The following example illustrates the stable version set above:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.1.2</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>service-broker</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <spring-cloud.version>2025.1.2</spring-cloud.version>
        <spring-cloud-open-service-broker.version>5.2.1</spring-cloud-open-service-broker.version>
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
            <artifactId>spring-cloud-starter-open-service-broker</artifactId>
            <version>${spring-cloud-open-service-broker.version}</version>
        </dependency>

        <!-- Choose Spring MVC for this example. -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

If the project only needs SCOSB and uses no other Spring Cloud modules, you can omit importing the Spring Cloud BOM. The SCOSB starter version must still be declared explicitly according to the project documentation. When adding Spring Cloud Kubernetes or Config, add the corresponding dependency and manage its version through the chosen release train's BOM.

To use WebFlux, replace the Spring MVC dependency with the WebFlux starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
~~~

Do not add both web starters arbitrarily. If you need both MVC and WebFlux for different endpoints, you must understand how Spring Boot determines the application type and configures the server; for your first hands-on broker, pick one stack.

## 7. Declaring Dependencies with Gradle

With Gradle, declare the Spring Boot plugin version, Java toolchain, and Spring Cloud BOM. The SCOSB version is still specified explicitly:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.1.2'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

ext {
    set('springCloudVersion', "2025.1.2")
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}

dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-open-service-broker:5.2.1'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
~~~

If you choose WebFlux, replace `spring-boot-starter-web` with `spring-boot-starter-webflux`. Use a Java toolchain so Gradle requests the exact JDK version for compilation tasks, even if the developer machine's default JDK differs. Even so, CI and the runtime must still be configured compatibly.

Do not explicitly declare versions of Spring Framework, Reactor, Jackson, or other foundational dependencies when they are already managed by Spring Boot, unless there is a clear technical reason and you have verified the compatibility matrix. Arbitrarily overriding core dependencies can cause runtime failures even when compilation succeeds.

## 8. Choosing Spring MVC vs. Spring WebFlux

Spring Cloud Open Service Broker supports both web stacks. This choice affects how the broker integrates with providers and handles I/O.

| Criterion | Spring MVC | Spring WebFlux |
|---|---|---|
| Processing model | Servlet, typically imperative | Reactive, supports non-blocking I/O |
| Suitable when | Provider SDKs or integration libraries are mostly blocking | Provider APIs and integration layers support reactive/non-blocking |
| Dependency | `spring-boot-starter-web` | `spring-boot-starter-webflux` |
| Note | SCOSB's reactive return types can still be used on the blocking web stack | Avoid calling blocking I/O directly on the event loop |

For brokers calling database management SDKs or cloud providers in a blocking style, Spring MVC is usually the more approachable choice. If all provider clients support reactive APIs and the team is comfortable with Reactor, WebFlux can be a good fit. Do not pick WebFlux solely because SCOSB interfaces return `Mono` or `Flux`; examine the entire I/O path.

Whichever stack you choose, the SCOSB starter requires a Spring Boot web starter to activate auto-configuration. Missing a web dependency can allow the application to start without configuring the OSB endpoints as expected.

## 9. Verifying Versions After Configuration

After creating the project and declaring dependencies, verify both the actual JDK version and the dependencies resolved by the build tool.

### Checking Maven

~~~powershell
java -version
.\mvnw.cmd -v
.\mvnw.cmd dependency:tree
.\mvnw.cmd verify
~~~

### Checking Gradle

~~~powershell
java -version
.\gradlew.bat -version
.\gradlew.bat dependencies
.\gradlew.bat check
~~~

When inspecting the dependency tree, focus on these groups:

- `spring-boot` and `spring-framework` must belong to the line managed by the Spring Boot parent or plugin.
- `spring-cloud-commons`, `spring-cloud-kubernetes`, and other Spring Cloud modules must belong to the chosen release train.
- `spring-cloud-starter-open-service-broker` and SCOSB artifacts must belong to the same compatible version line.
- Only the intended web stack is active, unless the project intentionally configures both.
- No unintended `SNAPSHOT`, milestone, or release candidate versions are present.

A successful build alone does not prove the broker is compatible with the platform. After compiling and passing unit tests, run contract tests or integration tests against the OSB API to verify catalog, provision, binding, polling, and deprovision in an environment similar to the target platform. Also verify the API version headers sent by the platform to the broker.

## 10. Version Selection Workflow for New Projects or Upgrades

You can follow this workflow whenever creating a project or upgrading the stack:

1. **Identify the runtime environment.** Record the JDK supported by Cloud Foundry, Kubernetes containers, or target servers; determine the organization's LTS policy.
2. **Choose the Java baseline.** Cross-check the minimum Java requirements of Spring Boot and SCOSB, then pick a JDK supported across all environments.
3. **Choose Spring Boot.** Prefer a supported GA release with patches aligned with operational policy.
4. **Choose the Spring Cloud release train.** If using other Spring Cloud modules, check the Boot compatibility table and import the right BOM. If not using those modules, do not add the BOM just because the project name includes "Spring Cloud".
5. **Choose SCOSB.** Check Spring Cloud Open Service Broker's own matrix and verify the Boot, Framework, Java, and OSB API versions it supports.
6. **Choose the web stack.** Add Spring MVC or WebFlux matching your provider clients and I/O model.
7. **Lock dependencies.** Use Maven parent/BOM or Gradle dependency management; avoid floating versions via `latest` or `snapshot`.
8. **Verify on CI and the target platform.** Build with the target JDK, run tests, inspect the dependency tree, and run contract/integration tests against the platform.

When upgrading, make controlled changes. For instance, if moving from Spring Boot 4.1 to 4.2, re-check the Spring Cloud release train, SCOSB, the Java runtime, and third-party libraries before switching everything at once. Then run regression tests and verify the OSB API endpoints used by the platform.

## 11. Common Version Selection Mistakes

**Using the latest Spring Cloud version with any Spring Boot version.** Spring Cloud releases in release trains, and each train is compatible only with specific Boot lines. Always check the matrix instead of guessing from version numbers.

**Assuming SCOSB shares the same version number as the Spring Cloud release train.** SCOSB has its own project versioning. Check the SCOSB page and select the starter according to its own compatibility matrix.

**Using prerelease versions in production without risk assessment.** Milestones, release candidates, and snapshots may change APIs or dependencies. Only use them for experimentation with pinned versions and adequate test coverage.

**Setting source compatibility without checking the actual runtime JDK.** Compiler settings do not guarantee the runtime container has the same Java version. You must verify both CI and deployment images.

**Forgetting to declare Spring MVC or WebFlux.** The SCOSB starter does not pull in a web stack. Declare an appropriate web starter so auto-configuration activates.

**Overriding dependency versions managed by Spring Boot.** Forcing a separate Spring Framework or Reactor version can break dependency graph alignment. Override only with a clear justification, compatibility verification, and supporting tests.

**Failing to verify the platform's OSB API version.** The broker may start normally, yet the platform may send requests or expect fields unsupported by the library version. Check API version negotiation and contract tests.

## Conclusion

Choosing versions for Spring Cloud Service Broker is a process of aligning multiple compatibility matrices. Start with the JDK supported by your environment, choose an appropriate Spring Boot version, pair a Spring Cloud release train if using related modules, and then pick a Spring Cloud Open Service Broker version from the project's own matrix. With the stable GA set illustrated here, you can start with Java 17+, Spring Boot 4.1.2, and Spring Cloud Open Service Broker 5.2.1; if using additional Spring Cloud modules, choose the 2025.1.x release train compatible with Boot 4.1.x starting from 2025.1.2. Finally, verify the dependency tree and run contract tests against the target platform before releasing.

## References

- [Spring Cloud Open Service Broker — project page and current versions](https://spring.io/projects/spring-cloud-open-service-broker/)
- [Spring Cloud Open Service Broker — Reference Documentation 5.2.1](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/)
- [Spring Cloud Open Service Broker — Releases and version compatibility](https://github.com/spring-cloud/spring-cloud-open-service-broker/releases)
- [Spring Cloud — Spring Boot and release train compatibility table](https://spring.io/projects/spring-cloud/)
- [Spring Cloud 2026.0.0 GA — released on Spring Boot 4.2.0](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/)
- [Spring Boot 4.2.0 — release announcement](https://spring.io/blog/2026/11/19/spring-boot-4-2-0-available-now/)
