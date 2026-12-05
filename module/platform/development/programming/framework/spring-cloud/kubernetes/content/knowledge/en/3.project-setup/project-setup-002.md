# Managing Versions with the Spring Cloud BOM

A Spring project often uses multiple tightly coupled libraries: Spring Boot, Spring Cloud Commons, Spring Cloud Kubernetes, Spring Cloud LoadBalancer, and other foundational libraries. If you declare each version independently, the project might compile yet fail at startup, miss classes at runtime, or exhibit incompatible behavior across modules.

The Spring Cloud BOM is a published set of dependency management metadata for managing Spring Cloud library versions within the same compatibility line. A BOM does not automatically add libraries to your application. It provides version rules so that when a project declares a Spring Cloud module, Maven or Gradle knows which version to use.

This lesson belongs to the **Project Setup** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to understand the role of the BOM, align the right Spring Boot and Spring Cloud lines, declare dependencies for Kubernetes integrations consistently, and verify the result before deployment.

## 1. What Is a BOM?

BOM, short for Bill of Materials, is a POM or metadata artifact that groups dependency versions tested together. When you import a BOM into dependency management, a project can declare modules without repeating the version of each BOM-managed module.

You can visualize it as:

~~~text
Spring Boot version
        +
Spring Cloud release train
        |
        v
Compatible set of Spring Cloud library versions
        |
        +--> discovery module
        +--> config module
        +--> load balancer module
        +--> common Spring Cloud modules
~~~

A BOM solves the problem of aligning versions within a group of libraries. It does not solve every kind of compatibility issue:

- A BOM does not make arbitrary Spring Boot and Spring Cloud versions compatible.
- A BOM does not guarantee that the JDK image, Kubernetes cluster, or client runtime are all suitable.
- A BOM does not replace integration testing against the API server, RBAC, and ConfigMaps/Secrets.
- A BOM does not automatically decide which starters a project needs.
- A BOM does not turn transitively available dependencies into stable APIs for application code.

Therefore, release train selection must start from the compatibility table of the Spring Cloud and Spring Boot lines in use. You should not pick versions by taking the latest release of each dependency and combining them.

## 2. Relationship Between Spring Boot and Spring Cloud

Spring Boot provides the application startup foundation, auto-configuration, Actuator, and Boot-level dependency management. Spring Cloud adds abstractions and integrations for distributed systems, including discovery, config, load balancing, and Kubernetes integration.

The proper relationship looks like this:

| Layer | Decision to Lock Down | Example Role |
| --- | --- | --- |
| JDK | Java version supported by runtime and libraries | Compile, test, and container image share the same target |
| Spring Boot | Foundational framework line | Lifecycle management and auto-configuration |
| Spring Cloud release train | Spring Cloud line compatible with Boot | Manages Cloud modules via BOM |
| Spring Cloud Kubernetes | Kubernetes integration modules in the release train | Discovery, config, or related features |
| Kubernetes client/runtime | API server, namespace, and authentication mechanism | ServiceAccount, RBAC, DNS, EndpointSlice |

Release train names and compatibility tables evolve over time. Use the documentation for the version line chosen by your organization as the authoritative source. In the build file, explicitly record the selected Boot and Spring Cloud versions so others can reproduce the setup.

A good practical rule is to have a single primary source for Spring Cloud versions. If the BOM manages a module's version, avoid repeating that module's version in the dependency declaration unless there is an evaluated reason to do so.

## 3. Importing the Spring Cloud BOM in Maven

With Maven, the BOM is typically imported in `dependencyManagement` using type `pom` and scope `import`. For example, using the Spring Boot parent for foundational rules and then importing the Spring Cloud BOM:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>BOOT_VERSION</version>
    <relativePath/>
  </parent>

  <groupId>com.example.shop</groupId>
  <artifactId>order-api</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <properties>
    <java.version>JAVA_VERSION</java.version>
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
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Choose the Spring Cloud Kubernetes module suited to actual needs -->
    <dependency>
      <groupId>SPRING_CLOUD_KUBERNETES_GROUP</groupId>
      <artifactId>SPRING_CLOUD_KUBERNETES_MODULE</artifactId>
    </dependency>
  </dependencies>
</project>
~~~

The values `BOOT_VERSION`, `JAVA_VERSION`, and `SPRING_CLOUD_RELEASE_TRAIN_VERSION` are placeholders to be replaced with a verified version combination. Kubernetes module names in the example are shown symbolically to emphasize the rule: choose artifacts according to the release train's documentation rather than copying module names from another project without checking.

In Maven, `dependencyManagement` does not add dependencies to the classpath. It only provides versions and managed attributes for dependencies declared below or in child modules. If you only import the BOM without declaring starters/modules, the application will not automatically gain `DiscoveryClient`, ConfigMap integration, or LoadBalancer.

If a project does not use `spring-boot-starter-parent`, it can still import the Spring Cloud BOM. In that case, the project must manage or inherit other Boot rules according to its chosen approach:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-dependencies</artifactId>
      <version>BOOT_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>${spring-cloud.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

The ordering and override behavior across multiple BOMs must be clearly understood. If two BOMs manage the same artifact with different versions, the outcome may depend on import order or closer dependency management. Never resolve conflicts by randomly reordering imports; identify which BOM owns the version and inspect the dependency tree after the change.

## 4. Declaring Dependencies After Importing the BOM

Once the BOM manages versions, dependencies can omit the version field:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>SPRING_CLOUD_KUBERNETES_DISCOVERY_MODULE</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>SPRING_CLOUD_KUBERNETES_CONFIG_MODULE</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>SPRING_CLOUD_LOADBALANCER_MODULE</artifactId>
  </dependency>
</dependencies>
~~~

Only add modules matching the behavior you actually need:

- If the application calls a Service via stable DNS, you may not need a discovery module.
- If you need an abstraction to query instances, choose a compatible discovery module.
- If reading ConfigMaps or Secrets directly through the Kubernetes API, choose the config module and design RBAC.
- If selecting instances client-side, add LoadBalancer along with an integrated HTTP client.
- If dynamic refresh is required, design the config source, notification mechanism, and refreshable beans together.

Do not add the entire set of starters "just in case." Each module can bring in auto-configuration, API server connections, RBAC permissions, or network dependencies. Minimal dependencies keep the startup path lean and make diagnostics clearer.

Actual dependency names may be split by functionality and change across version lines. Check the official documentation for your selected release train before filling in an `artifactId`. Do not reuse an `artifactId` from a tutorial targeting a different version line without verifying it.

## 5. The Spring Cloud BOM Does Not Manage Every Dependency

The Spring Cloud BOM primarily manages modules in the Spring Cloud ecosystem and related dependencies it publishes. It does not necessarily manage every library in your project, such as a PostgreSQL driver, cloud SDKs, third-party JSON libraries, or image tooling.

Distinguish three states:

| State | Meaning |
| --- | --- |
| Explicit direct version | The project is responsible for choosing and updating it |
| Version from Spring Boot BOM | Boot manages that version |
| Version from Spring Cloud BOM | Cloud manages that version |

Do not add a manual version just because your IDE shows a transitive dependency. First check where dependency management is supplying the version from. If a library is not managed by any BOM, set a direct version intentionally and document the reason if it affects compatibility.

A project may also layer an internal organizational BOM on top of foundational BOMs. In that case, define clear version ownership rules and prevent child modules from declaring inconsistent overrides.

## 6. Importing the BOM in Gradle

Gradle can use the dependency management plugin to import a Maven BOM:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'BOOT_VERSION'
    id 'io.spring.dependency-management' version 'PLUGIN_VERSION'
}

group = 'com.example.shop'
version = '0.0.1-SNAPSHOT'

ext {
    set('springCloudVersion', 'SPRING_CLOUD_RELEASE_TRAIN_VERSION')
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Choose the actual Spring Cloud Kubernetes module needed.
    implementation 'SPRING_CLOUD_KUBERNETES_GROUP:SPRING_CLOUD_KUBERNETES_MODULE'
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}
~~~

With the Gradle Kotlin DSL, the corresponding syntax typically uses Kotlin string interpolation:

~~~kotlin
plugins {
    java
    id("org.springframework.boot") version "BOOT_VERSION"
    id("io.spring.dependency-management") version "PLUGIN_VERSION"
}

extra["springCloudVersion"] = "SPRING_CLOUD_RELEASE_TRAIN_VERSION"

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("SPRING_CLOUD_KUBERNETES_GROUP:SPRING_CLOUD_KUBERNETES_MODULE")

    dependencyManagement {
        imports {
            mavenBom(
                "org.springframework.cloud:spring-cloud-dependencies:" +
                    property("springCloudVersion")
            )
        }
    }
}
~~~

Gradle also supports the `platform` model. Exact syntax depends on how the project uses plugins and dependency management mechanisms:

~~~groovy
dependencies {
    implementation platform('org.springframework.cloud:spring-cloud-dependencies:SPRING_CLOUD_RELEASE_TRAIN_VERSION')
    implementation 'SPRING_CLOUD_KUBERNETES_GROUP:SPRING_CLOUD_KUBERNETES_MODULE'
}
~~~

Do not mix multiple version management approaches in the same project without understanding how each takes effect. Follow the repository's convention and inspect dependency insight after making changes. If using the Spring Boot Gradle plugin, check how the plugin manages Boot dependencies before adding another platform.

When declaring modules without versions after importing the BOM, the goal is for all selected modules to receive the same version management baseline. If a dependency still needs an explicit version, record it as an exception and verify compatibility in CI.

## 7. Choosing Spring Cloud Kubernetes Modules for Your Project

The BOM only manages versions; architecture decides which modules need to be added. For the SPRING_CLOUD_KUBERNETES module, you can build a requirements table before editing the build:

| Deployment Need | Good Starting Point | Question to Answer |
| --- | --- | --- |
| Call internal Service by stable name | Kubernetes DNS and Service | Does the application layer truly need an instance list? |
| Query services/instances via Spring Cloud abstraction | Discovery integration | Which APIs and RBAC permissions does the app need? |
| Read ConfigMap/Secret via API | Config integration | Could data be injected more simply via env/volume? |
| Client-side endpoint selection | Spring Cloud LoadBalancer | Does the client integrate LoadBalancer or only use a hostname? |
| Watch configuration changes | Watcher and suitable refresh mechanism | Which beans can update when values change? |
| Report health to Kubernetes | Spring Boot Actuator and probes | Do readiness/liveness accurately reflect serving capability? |

An application that only calls `catalog-api` via `http://catalog-api` may not need a discovery dependency. An application that needs to read an instance list to perform metadata-based routing may need discovery and LoadBalancer. Both scenarios share the same Kubernetes Service yet have different dependency graphs.

Module selection also impacts the ServiceAccount. A dependency that only uses DNS does not need permissions to read the Kubernetes API. A dependency reading ConfigMaps directly requires a corresponding identity and permissions. A separate watcher dependency may need a different Role than the business application.

## 8. BOM and Auto-Configuration

Spring Boot and Spring Cloud can activate auto-configuration when matching dependencies and properties are present on the classpath. Adding a starter can alter the startup path even if application code does not yet call the module's APIs directly.

When adding a dependency, check:

- Which auto-configurations are enabled.
- Which beans are created and what conditions trigger them.
- Whether the application tries to connect to the Kubernetes API locally.
- Whether any properties alter discovery or config import behavior.
- Whether startup depends on a ConfigMap, Secret, or ServiceAccount.
- Whether unit tests need to disable or mock integrations.

Local environments usually lack an in-cluster Kubernetes API. If a module automatically looks for the API server at startup, local configuration needs appropriate profiles or test slices. Do not disable all auto-configuration locally just because a cluster is absent without understanding which beans production will require.

A clear strategy is separating profiles by environment while avoiding unnecessary business logic changes across profiles. Profiles should adjust configuration sources, endpoints, and integrations; critical validation should still run across all environments.

## 9. Inspecting the Dependency Tree in Maven

After importing the BOM, inspect the dependency tree to see actual resolved versions and transitive sources:

~~~text
mvn dependency:tree -Dincludes=org.springframework.cloud
mvn help:effective-pom
~~~

The commands above are inspection examples for developers. What to look for:

- Whether any Spring Cloud module is pulled in at multiple versions.
- Whether Kubernetes modules and Commons modules belong to the same release train.
- Whether a direct dependency overrides a BOM version.
- Whether an older library is pulled transitively by another starter.
- Whether dependency scopes are correct for runtime/test.

In the dependency tree, a line marked "omitted for conflict" does not by itself mean the project is broken; it indicates Gradle/Maven chose one version during conflict resolution. Verify whether the selected version belongs to the compatible combination.

Effective POM shows the merged result after combining the parent and BOMs. It helps when a child module unexpectedly receives a version. Never read only the root POM and jump to conclusions; dependency management may come from the parent or an imported BOM.

## 10. Inspecting Dependency Insight in Gradle

With Gradle, the dependency tree and dependency insight help trace why a specific version was chosen:

~~~text
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-cloud --configuration runtimeClasspath
~~~

Inspect the configuration relevant to the failure. A dependency might be right in `compileClasspath` yet differ in `runtimeClasspath` or `testRuntimeClasspath`. When failures occur only at startup, `runtimeClasspath` is usually more important than the compile list.

Check:

- The selected component and rejected candidates.
- Constraints coming from the BOM, platform, or direct dependencies.
- Any forced versions or `resolutionStrategy` rules.
- Whether tests are using a different version than production.
- Whether an excluded dependency removed required auto-configuration.

Do not reach for `resolutionStrategy.force` as a first reflex. Forcing can mask conflicts and create a combination untested by the release train. If forcing is unavoidable due to a security issue or organizational mandate, document the scope, test thoroughly, and plan to remove the override.

## 11. When You Need to Override a Version

Overriding carries risk. Valid reasons include security patches, known bugs, organizational runtime requirements, or an external non-BOM dependency needing a newer level. However, changing a single Spring Cloud module's version independently can break binary compatibility with sibling modules in the train.

Before overriding, answer:

1. Is the new version within a compatible release train?
2. Does it change APIs, properties, or auto-configuration?
3. Do related Spring Cloud modules also need to be updated together?
4. Is there an official CVE or issue explaining the reason?
5. Does the dependency tree after the override still resolve to a single version?
6. Are startup tests and integration tests covering the Kubernetes path in place?
7. Is there a note to remove the override once a new BOM is released?

Maven overrides are typically placed in `dependencyManagement` after importing the BOM or via a parent-managed property, depending on project structure. Gradle can use constraints or dependency management. Syntax matters less than keeping the override scope explicit and verified.

Do not override by adding explicit versions directly to every dependency. That defeats the purpose of the BOM and causes child modules to drift. When an exception is necessary, centralize it in one auditable place.

## 12. BOM, Security, and Periodic Updates

A BOM is not a security scanner. A compatible release train may still include a dependency requiring updates for a new advisory, or a library outside the train may have its own CVE. Your update process must combine dependency management with scanning and testing.

When upgrading the BOM:

- Read the release notes for Spring Boot and Spring Cloud.
- Check the release train compatibility table.
- Review deprecation and property changes.
- Refresh and inspect the dependency tree.
- Run appropriate unit, context, and integration tests.
- Verify startup in a Kubernetes environment.
- Verify discovery, config, readiness, and RBAC if relevant modules are used.
- Document the changes and a rollback path if the rollout fails.

If updating only a transitive version to close a CVE, check whether a newer release train already manages that fix. Keeping many long-lived overrides increases technical debt and makes it hard to know which combinations have actually been tested.

Do not disable security checks just because the dependency tree contains many unrelated warnings. Triage warnings, upgrade via the owning dependency, and record evidence when accepting risk.

## 13. Where to Place Versions for Maintainability?

A project should have a single clear place for Boot, Cloud release train, and build plugin versions. Maven example:

~~~xml
<properties>
  <java.version>JAVA_VERSION</java.version>
  <spring-boot.version>BOOT_VERSION</spring-boot.version>
  <spring-cloud.version>SPRING_CLOUD_RELEASE_TRAIN_VERSION</spring-cloud.version>
</properties>
~~~

If using the Spring Boot parent, the Boot version usually lives in the parent. Avoid redeclaring the same property unnecessarily. If using an internal parent, check which properties are already managed before adding duplicate property names.

Gradle example placing versions in a version catalog or centralized build variables:

~~~toml
[versions]
spring-boot = "BOOT_VERSION"
spring-cloud = "SPRING_CLOUD_RELEASE_TRAIN_VERSION"
~~~

Actual structure depends on project conventions. The goal is that a release train change can be reviewed in a single location rather than hunting across multiple submodules.

In multi-module builds, child modules should declare dependencies without versions for anything managed by the BOM. A child module should only declare a version when a dependency is unmanaged or has a project-level approved exception.

## 14. Troubleshooting Startup Errors After Changing the BOM

After changing the BOM, the application might encounter errors such as `NoSuchMethodError`, `ClassNotFoundException`, `BeanDefinitionException`, or unmet auto-configuration conditions. Do not fix these by randomly adding a JAR.

Troubleshooting sequence:

| Step | Question |
| --- | --- |
| 1 | Do Boot and the Cloud release train match the compatibility relationship? |
| 2 | Does the dependency tree contain multiple versions of Spring Framework or Spring Cloud? |
| 3 | Is the failing module directly overridden? |
| 4 | Is an older dependency transitively pulling in an incompatible API? |
| 5 | Did properties or auto-configuration names change in the release train? |
| 6 | Does the error happen during compile, test, startup, or calling the Kubernetes API? |
| 7 | Can it be reproduced with a minimal context test? |

`NoSuchMethodError` usually indicates a binary mismatch between compile time and runtime. `ClassNotFoundException` can stem from a missing dependency, wrong scope, or an exclusion. `BeanDefinitionException` may occur when multiple auto-configurations create the same bean or when property conditions change.

If an error occurs only when calling the Kubernetes API, do not assume the BOM is the sole cause. Check the API endpoint, token, namespace, RBAC, NetworkPolicy, and API server version. Dependency alignment and cluster environment are two distinct layers to analyze separately.

## 15. Example Release Train Upgrade Workflow

A reviewable workflow might look like this:

1. Select a release train compatible with the target Spring Boot line.
2. Update a single property or parent version in a centralized location.
3. Keep Spring Cloud Kubernetes dependencies versionless when managed by the BOM.
4. Inspect the dependency tree and identify any overrides.
5. Run context tests to catch auto-configuration issues.
6. Run integration tests for discovery/config if the project uses them.
7. Build the image and test startup with a sample ServiceAccount and ConfigMap/Secret.
8. Verify readiness, confirm logs do not expose Secrets, and test behavior when the API server briefly errors.
9. Deploy via canary or controlled rollout.
10. Record versions, test results, and rollback steps.

The BOM simplifies step 3, but does not eliminate the remaining steps. It is a dependency control point, not proof that the application is already compatible with the cluster.

## 16. Dependency Setup Checklist

Before committing build changes, verify:

- JDK, Spring Boot, and Spring Cloud release train are chosen according to compatibility rules.
- The BOM is imported in the proper dependency management scope.
- Spring Cloud Kubernetes dependencies do not repeat versions already managed by the BOM.
- Only modules serving actual needs are added.
- Compile, runtime, and test dependencies are properly separated.
- Maven effective POM or Gradle dependency insight produces explainable results.
- No arbitrary overrides or unmotivated forced versions exist.
- Dependencies outside the BOM have clear versions and owners.
- New auto-configurations have been reviewed across local, test, and production.
- If a module reads the Kubernetes API, RBAC and ServiceAccount are explicitly designed.
- If a module only uses DNS/Service, unnecessary API permissions are not granted.
- Appropriate startup and integration tests exist.
- Release notes, deprecations, and security advisories have been reviewed.
- A rollback plan exists if post-upgrade rollout fails.

## 17. Self-Check

1. How does a BOM manage versions and why does it not automatically add dependencies?
2. Why shouldn't you combine the latest versions of Spring Boot and Spring Cloud independently?
3. In Maven, how does importing a BOM differ from declaring a regular dependency?
4. In Gradle, what roles do `dependencyManagement` and `platform` play?
5. If an application only calls a Service by DNS, is Spring Cloud Kubernetes discovery strictly necessary?
6. Why can adding a starter change the startup path even when application code hasn't called its APIs yet?
7. When a dependency tree has conflicts, why shouldn't forcing a version be the first choice?
8. What checks are needed after overriding a module for security reasons?
9. If `NoSuchMethodError` occurs after changing the BOM, how should you distinguish compile classpath from runtime classpath?
10. Does dependency alignment prove that an application already has the right RBAC and readiness setup in Kubernetes?

The Spring Cloud BOM helps put Spring Cloud modules on a single version baseline, but its value is realized only when paired with selecting the right release train, keeping dependencies minimal, and inspecting the dependency tree. With Spring Cloud Kubernetes, let the BOM manage versions while architecture decides whether you need discovery, config, LoadBalancer, or watcher. Then verify classpath, startup, RBAC, configuration, and Pod behavior before considering a version upgrade complete.
