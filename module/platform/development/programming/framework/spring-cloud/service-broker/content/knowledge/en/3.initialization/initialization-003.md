# Declaring spring-cloud-starter-open-service-broker with Maven or Gradle

To build **SPRING_CLOUD_SERVICE_BROKER**, the Spring application needs the Open Service Broker API (OSB API) integration library. The main starter for Spring Cloud Open Service Broker has the Maven coordinates:

- **Group:** `org.springframework.cloud`
- **Artifact:** `spring-cloud-starter-open-service-broker`

The starter puts the required Spring Cloud Open Service Broker components on the classpath and integrates them with the Spring Boot application. You can declare the dependency using Maven or Gradle. Adding the dependency only prepares the library foundation; the broker still needs application configuration, catalog publication, and implementations for provision, update, deprovision, bind, and unbind logic.

## 1. Understanding the Starter Coordinates and Role

A Maven dependency is identified by details such as group ID, artifact ID, and version. For the Spring Cloud Open Service Broker starter:

| Component | Value | Meaning |
|---|---|---|
| Group ID | `org.springframework.cloud` | Library publishing group |
| Artifact ID | `spring-cloud-starter-open-service-broker` | Starter name to declare |
| Version | Compatible version for the project | Determines which library release is downloaded |
| Scope/configuration | `compile` in Maven or `implementation` in Gradle | Specifies which classpaths include the dependency |

The artifact name must be spelled exactly. Similar names such as `spring-cloud-open-service-broker` or a plain OSB API library do not necessarily substitute for the starter. A starter typically acts as an entry point to aggregate the components a Spring application needs, while core artifacts may be pulled in indirectly as transitive dependencies.

When using the starter, Gradle or Maven resolves direct and transitive dependencies, downloads artifacts from configured repositories, and places them on the appropriate classpaths. Therefore, avoid manually adding all sub-libraries if the starter already provides them, unless there is a specific technical requirement and you have inspected the dependency tree.

## 2. Choosing and Managing Versions

The starter version must be compatible with the Spring Boot, Spring Framework, and Java versions used by your project. Determine the version based on the compatibility matrix and release guidelines of Spring Cloud Open Service Broker at the time of building the project.

There are two common ways to manage versions:

1. Use a Spring Cloud BOM (Bill of Materials) if the chosen BOM manages the version of this starter.
2. Declare the version directly via a shared property or variable if the BOM does not manage the artifact or the project does not use that BOM.

Do not guess versions, use dynamic versions like `+`, or assign random versions to individual Spring libraries. Mixing incompatible versions can cause errors when Maven/Gradle resolves dependencies or when the application starts.

### 2.1. When Using the Spring Cloud BOM

A BOM is a POM whose role is to manage versions for a set of dependencies. In Maven, a BOM is typically imported in the `dependencyManagement` section. In Gradle, a BOM can be used as a platform.

Only omit the version from the starter declaration when the BOM in use actually manages the `spring-cloud-starter-open-service-broker` artifact at a compatible version. Otherwise, declare the version explicitly as shown in Section 3 or 4.

## 3. Declaring the Dependency with Maven

### 3.1. Declaring the Version Directly

In a Maven project, open the `pom.xml` file of the module that runs the broker. Put the version in a property so it can be updated centrally:

~~~xml
<properties>
    <java.version>17</java.version>
    <spring-cloud-open-service-broker.version>YOUR_COMPATIBLE_VERSION</spring-cloud-open-service-broker.version>
</properties>
~~~

The value `YOUR_COMPATIBLE_VERSION` is a placeholder for a verified compatible version; replace it with the actual release version chosen by your project. Then declare the starter in the `dependencies` section:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-open-service-broker</artifactId>
        <version>${spring-cloud-open-service-broker.version}</version>
    </dependency>
</dependencies>
~~~

Maven defaults to `compile` scope if no `scope` is specified. Thus, this dependency is present during compilation and on the runtime classpath. This is appropriate for the starter needed to run the broker application.

### 3.2. Declaring the Version via a BOM

If the project has already chosen a compatible Spring Cloud BOM and that BOM manages the starter, configuration can separate version management from the dependency declaration.

Version management section:

~~~xml
<properties>
    <spring-cloud.version>YOUR_COMPATIBLE_SPRING_CLOUD_TRAIN</spring-cloud.version>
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
~~~

Dependency section:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-open-service-broker</artifactId>
    </dependency>
</dependencies>
~~~

The property name above is just an example; replace it with the release train matching your project's Spring Boot version. If the BOM does not manage the starter, Maven will report a missing version or require another version management mechanism. In that case, add `<version>` to the dependency or use a project-verified BOM that includes it.

Do not import multiple BOMs with overlapping version management rules without understanding their precedence order. If the project already inherits from a parent POM managing Spring Boot/Spring Cloud, inspect the existing configuration before adding a second BOM.

### 3.3. Placing the Dependency in the Right Module

If the repository has multiple Maven modules, the starter should be declared in the module that actually runs the broker application. It does not necessarily belong in the parent POM if the parent only manages versions or aggregates shared modules.

Example structure:

~~~text
service-broker/
├── pom.xml
├── broker-api/
│   └── pom.xml
├── broker-core/
│   └── pom.xml
└── broker-application/
    └── pom.xml
~~~

If `broker-application` is the module that builds the Spring Boot executable JAR, the starter dependency is typically placed in `broker-application/pom.xml`. Core modules may only need the APIs they directly use. The exact module split depends on your architecture; what matters is that the dependency appears on the runtime classpath of the executable application.

## 4. Declaring the Dependency with Gradle

Gradle supports declaring dependencies in `build.gradle` (Groovy DSL) or `build.gradle.kts` (Kotlin DSL). For Spring Boot applications, the starter is typically declared using the `implementation` configuration.

### 4.1. Gradle Groovy DSL — Direct Version

In `build.gradle`:

~~~groovy
def springCloudOpenServiceBrokerVersion = 'YOUR_COMPATIBLE_VERSION'

dependencies {
    implementation "org.springframework.cloud:spring-cloud-starter-open-service-broker:${springCloudOpenServiceBrokerVersion}"
}
~~~

Replace `YOUR_COMPATIBLE_VERSION` with your chosen compatible version. Putting the variable near the top of the file avoids repeating the version and makes the dependency management intent clearer.

### 4.2. Gradle Kotlin DSL — Direct Version

In `build.gradle.kts`:

~~~kotlin
val springCloudOpenServiceBrokerVersion =
    providers.gradleProperty("springCloudOpenServiceBrokerVersion").get()

dependencies {
    implementation(
        "org.springframework.cloud:spring-cloud-starter-open-service-broker:$springCloudOpenServiceBrokerVersion"
    )
}
~~~

Declare the property in `gradle.properties`:

~~~properties
springCloudOpenServiceBrokerVersion=YOUR_COMPATIBLE_VERSION
~~~

As in the Maven example, replace the placeholder value with a concrete release version. You can also manage versions via a Gradle version catalog if the project already uses that mechanism.

### 4.3. Gradle with a BOM

When the selected Spring Cloud BOM manages the starter, you can import the BOM as a platform. Groovy DSL example:

~~~groovy
dependencies {
    implementation platform("org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}")
    implementation "org.springframework.cloud:spring-cloud-starter-open-service-broker"
}
~~~

Kotlin DSL example:

~~~kotlin
dependencies {
    implementation(platform("org.springframework.cloud:spring-cloud-dependencies:$springCloudVersion"))
    implementation("org.springframework.cloud:spring-cloud-starter-open-service-broker")
}
~~~

The `springCloudVersion` variable must be declared in the appropriate place in your project's Gradle configuration. Use the BOM examples only when the chosen release train manages the starter's version. Otherwise, specify the version directly on the dependency as in the earlier examples.

`implementation` places the starter on the module's compile classpath and the application's runtime classpath. Do not use `compileOnly` for a dependency needed at runtime to run the broker, because the library could be missing at startup or when handling requests.

## 5. Minimal Application Structure Using the Starter

Once the dependency is resolved, the application still needs a Spring Boot entry point. A minimal bootstrap class might look like this:

~~~java
package com.example.broker;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ServiceBrokerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ServiceBrokerApplication.class, args);
    }
}
~~~

This class initializes Spring Boot and enables component scanning and auto-configuration based on the classpath and application configuration. The starter provides the integration components; it does not automatically know your organization's catalog, plans, resources, or business policies.

To become a broker capable of serving requests, the application must also provide business components matching the Spring Cloud Open Service Broker version in use. At a functional level, these include:

- Providing the catalog of published services and plans.
- Handling service instance provisioning and querying operation status.
- Handling instance updates and deprovisioning.
- Handling binding and unbinding, including issuing and revoking credentials.
- Connecting to data stores and infrastructure systems that perform resource provisioning.

Therefore, adding the starter is the step that prepares dependencies and framework integration. It does not replace implementing the OSB API behaviors.

## 6. Repositories and Dependency Resolution

Maven and Gradle require access to repositories containing the artifacts. Spring projects typically pull public dependencies from Maven Central or a repository configured by the organization's build environment.

When the coordinates are declared properly yet the build still fails, distinguish between a dependency configuration error and a repository access error:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Artifact not found | Incorrect group/artifact/version or the repository does not host that release | Check coordinates and repository |
| Maven reports missing version | Dependency is not managed by the BOM or parent | Declare the version or fix dependency management |
| Gradle cannot resolve | Repository not declared, network issue, or invalid credentials | Check `repositories` and authentication configuration |
| Download timeout | Network connectivity or internal mirror issue | Check proxy, mirror, and repository status |
| Build works on one machine but fails on another | Local cache hides an issue or repository configs differ | Try a clean build in a CI-equivalent environment |

Example of configuring Maven Central in Gradle:

~~~groovy
repositories {
    mavenCentral()
}
~~~

With Maven, Maven Central is usually configured by default. If your company uses a repository proxy or mirror, follow the configuration provided by your project administrators instead of adding unnecessary download sources.

Never place repository usernames, passwords, or access tokens inside committed build files. Use your build environment's credentials and secrets mechanisms.

## 7. Verifying Dependencies After Declaration

After editing the build file, run the appropriate command to verify that the starter is resolved and appears in the dependency graph.

With Maven:

~~~bash
./mvnw -pl broker-application dependency:tree -Dincludes=org.springframework.cloud:spring-cloud-starter-open-service-broker
~~~

If the project does not have Maven Wrapper or the module is not named `broker-application`, use your installed Maven and adjust the path/module accordingly:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.cloud
~~~

You can inspect the POM after merging parent and BOM definitions with:

~~~bash
mvn help:effective-pom
~~~

With Gradle:

~~~bash
./gradlew :broker-application:dependencies --configuration runtimeClasspath
~~~

To see which dependency brings a library into the graph or which version is selected:

~~~bash
./gradlew :broker-application:dependencyInsight --dependency spring-cloud-starter-open-service-broker --configuration runtimeClasspath
~~~

Replace the module name in the examples with your project's actual module name. On Windows, you can run the corresponding wrapper `mvnw.cmd` or `gradlew.bat`.

Results to confirm:

1. The artifact has the correct group ID and artifact ID.
2. A concrete version has been selected.
3. The dependency is present on the runtime classpath of the broker application module.
4. There are no obvious Spring Boot/Spring Cloud version conflicts in the dependency tree.
5. The build completes without resolution or compilation errors.

If a dependency appears multiple times in the tree, it may be because multiple transitive branches reference it. Maven and Gradle have version resolution mechanisms; use `dependency:tree` or `dependencyInsight` to understand the final selected version rather than arbitrarily excluding a dependency.

## 8. Common Declaration Mistakes

### Wrong Artifact ID

A single typo in `spring-cloud-starter-open-service-broker` causes the build tool to look for a non-existent artifact. Copy coordinates from release documentation or a project-verified configuration.

### Omitting the Version Without a Managing BOM

Maven may report `'dependencies.dependency.version' is missing`; Gradle may fail to determine a version if there is no platform or version constraint. Check whether the BOM actually manages the starter, then declare an appropriate version.

### Using an Incompatible BOM

A BOM manages multiple Spring libraries along a single release train. Choosing the wrong train can pull in versions incompatible with your current Spring Boot or Spring Framework version. Check the compatibility matrix before upgrading or downgrading a BOM.

### Placing the Dependency in the Wrong Module or Configuration

A dependency declared in a module that does not run the application will not automatically appear on the broker module's runtime classpath. Similarly, `compileOnly` does not guarantee the library is present at runtime. Verify the executable module and the `implementation` configuration or appropriate runtime scope.

### Manually Declaring Too Many Sub-Dependencies

The starter is designed to bundle required dependencies. Adding core modules with differing versions can introduce conflicts. Inspect the dependency tree first; only declare a child artifact directly when your source code actually depends on it or the release documentation requires it.

### Build Succeeds, Yet the Broker Cannot Handle Requests

Successful dependency resolution only proves the library is on the classpath. The application still requires Spring configuration, catalog and lifecycle components, state persistence, request authentication, and integration with the resource provisioning system. Continue checking startup logs and business configuration after completing the dependency step.

## 9. Declaration Completion Checklist

Before moving on to configuring and implementing the broker, confirm:

- [ ] Maven or Gradle was chosen according to the project's build system.
- [ ] `org.springframework.cloud:spring-cloud-starter-open-service-broker` is declared accurately.
- [ ] The version is managed centrally or provided by a compatible BOM.
- [ ] A BOM is used only if it actually manages the starter at a suitable version.
- [ ] The dependency is placed in the module that runs the broker application.
- [ ] The starter is present on the runtime classpath.
- [ ] The dependency graph has no unresolved version conflicts.
- [ ] The build succeeds in the development environment and is reproducible in CI.

## 10. Conclusion

For Spring Cloud Service Broker, the starter to declare is `org.springframework.cloud:spring-cloud-starter-open-service-broker`. Maven places the dependency in `pom.xml`; Gradle places it in `build.gradle` or `build.gradle.kts`. Both tools require a concrete version, managed either directly or through a compatible BOM.

After declaring it, verify the dependency graph and runtime classpath of the exact module that launches the broker. This provides the foundation for configuring the Spring application and implementing the catalog, service plans, provision, update, deprovision, binding, and the state and security mechanisms of the Open Service Broker API.
