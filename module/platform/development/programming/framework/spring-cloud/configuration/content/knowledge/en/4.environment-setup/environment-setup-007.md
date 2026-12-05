# Checking Dependencies, Auto-Configuration, and Experiment Reproducibility Conditions

A Spring Cloud Config application may run on a developer's machine yet fail on deployment due to incompatible dependencies, inactive auto-configuration, or differences between the test environment and the verified environment. Before evaluating the behavior of Config Server and Config Client, confirm three things: the application loads the right libraries, Spring creates the expected beans, and all inputs affecting the outcome are recorded for reproducibility.

## 1. Checking Spring Boot and Spring Cloud Versions

Spring Boot and Spring Cloud are released in version lines governed by a compatibility matrix. A project must select a Spring Cloud release train compatible with the Spring Boot version in use. Do not independently pick the two latest versions or declare separate versions for individual Spring Cloud libraries, because modules may require different Spring Framework and Spring Boot versions.

With Maven, manage Spring Cloud versions via the `spring-cloud-dependencies` BOM in `dependencyManagement`:

```xml
<properties>
    <java.version>21</java.version>
    <spring-cloud.version>${compatible-cloud-release}</spring-cloud.version>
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
```

`compatible-cloud-release` is a placeholder to replace with a compatible release train from the official Spring Cloud matrix for the chosen Spring Boot version. Use the Spring Boot parent or corresponding BOM to manage Spring Boot dependencies. When upgrading, update as a compatible version pair and re-run integration checks.

With Gradle, you can import the same BOM using a dependency platform:

```kotlin
dependencies {
    implementation(platform("org.springframework.cloud:spring-cloud-dependencies:$springCloudVersion"))
    implementation("org.springframework.cloud:spring-cloud-starter-config")
}
```

Declare the release train version in one shared place in the build, such as `gradle.properties` or a version catalog. Do not mix multiple BOMs sharing version management responsibilities without understanding their ordering and override rules.

## 2. Selecting Dependencies by Role

Config Server and Config Client are two applications with distinct roles. The server provides a REST API to read configuration from backends such as Git; the client calls the server and loads the results into the Spring `Environment`.

| Component | Main Dependency | Role |
| --- | --- | --- |
| Config Server | `org.springframework.cloud:spring-cloud-config-server` | Enables the configuration serving service |
| Config Client | `org.springframework.cloud:spring-cloud-starter-config` | Loads configuration from Config Server |
| Actuator (optional) | `org.springframework.boot:spring-boot-starter-actuator` | Supports health checks and diagnostics |

Example Maven declaration for a Config Server:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

The server application must enable Config Server functionality:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigurationServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigurationServerApplication.class, args);
    }
}
```

Example Maven declaration for a Config Client:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-config</artifactId>
</dependency>
```

The client uses Config Data import to declare the server address:

```yaml
spring:
  application:
    name: billing-api
  config:
    import: "optional:configserver:http://localhost:8888"
```

If remote configuration is mandatory for the application to function, omit `optional:` so connection or configuration loading failures prevent the application from starting. `spring.config.import` is the way to integrate Config Client using the modern Config Data mechanism. Legacy projects may use the bootstrap context with the corresponding bootstrap dependency; do not add the legacy bootstrap mechanism to new projects unless there is a specific compatibility requirement.

Only add dependencies for the role the application actually performs. A client application does not need the Config Server dependency just to call the server; a server application does not need to add Config Client unless it also fetches configuration from another Config Server.

## 3. Reading the Dependency Tree to Find Errors

Direct declarations in the build file do not show every library loaded. A starter can pull in many transitive dependencies; version conflicts often occur in those libraries.

With Maven, the following commands inspect dependencies:

```bash
./mvnw dependency:tree
./mvnw dependency:tree -Dincludes=org.springframework.boot,org.springframework.cloud
./mvnw help:effective-pom
```

On Windows, you can run `mvnw.cmd` instead of `./mvnw`. `dependency:tree` shows dependency paths and selected versions; `effective-pom` shows configurations inherited and merged from parents, profiles, and BOMs.

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-cloud-config --configuration runtimeClasspath
```

`dependencies` displays the dependency tree for the selected configuration. `dependencyInsight` explains why a specific version was selected, such as via a BOM, constraint, or transitive dependency request. Configuration names may differ in multi-module or Android projects; choose the application's actual runtime configuration.

When reading the output, look for these signs:

- Multiple different versions of Spring Boot, Spring Framework, or Spring Cloud on the runtime classpath.
- A library whose version was forced manually and no longer matches the BOM.
- The required starter for Config Server or Config Client is missing from the runtime classpath.
- A dependency exists only in `test` or `provided` scope while the application needs it at runtime.
- Multiple libraries providing the same capability or an unexpected implementation.

Do not resolve conflicts by excluding transitive dependencies immediately upon seeing two versions. First identify which library requests that version, which BOM manages it, and whether a more compatible release train exists. Use exclusions or version constraints only after understanding the impact and having test coverage to verify.

## 4. How Does Spring Boot Auto-Configuration Work?

`@SpringBootApplication` includes Spring Boot's auto-configuration setup. Auto-configuration inspects the classpath, registered beans, configuration properties, and application type to decide which configurations apply. Configuration classes commonly use conditions such as:

| Condition | Meaning |
| --- | --- |
| `@ConditionalOnClass` | Activates when the required class or library is on the classpath |
| `@ConditionalOnMissingBean` | Provides a default bean when the application has not declared a matching bean |
| `@ConditionalOnProperty` | Activates based on a property's value |
| `@ConditionalOnBean` | Activates when a dependent bean already exists |
| `@ConditionalOnWebApplication` | Activates when the application has a matching web environment type |

Because of these conditions, simply adding a dependency does not mean every related feature is automatically enabled. For example, Config Server needs the server dependency and the `@EnableConfigServer` annotation to expose server endpoints. Config Client needs the client starter and import configuration to request and load remote configuration. The two roles are not interchangeable.

Auto-configuration typically supplies a default bean if the application has not declared one itself. When a developer defines a bean of the same type, `@ConditionalOnMissingBean` can cause the default configuration to back off. This is an intentional extension mechanism, yet a custom bean with the wrong qualifier, name, or lifecycle can also keep the application from working as expected.

## 5. Viewing the Auto-Configuration Condition Report

When a bean or feature does not appear, enable the condition evaluation report to see which configurations matched and which were excluded:

```bash
./mvnw spring-boot:run -Dspring-boot.run.arguments=--debug
```

Or when running a JAR:

```bash
java -jar app.jar --debug
```

`--debug` instructs Spring Boot to print the condition evaluation report in the startup logs. Look for the relevant auto-configuration name and the reason a condition did not match, such as a missing class, missing property, or an existing bean.

If the project has Actuator enabled, the `conditions` endpoint can also provide the condition report:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,conditions
```

Once exposed, the endpoint is typically accessed at `/actuator/conditions`. Enable diagnostic endpoints only in appropriate environments and protect them with authentication, authorization, and network restrictions. The `env` and `configprops` endpoints are also useful for checking configuration values and bound beans, but can reveal sensitive information; do not expose them indiscriminately.

If an auto-configuration needs to be excluded, you can use `exclude` on `@SpringBootApplication` or the `spring.autoconfigure.exclude` property. Exclude only after the condition report confirms that configuration is the cause and you have identified which bean or capability replaces it. Excluding a configuration can remove multiple dependent beans, not just the first one you noticed.

## 6. Distinguishing Dependency, Auto-Configuration, and Config Loading Errors

These three error groups often share similar symptoms yet require different remedies:

| Symptom | Cause Group to Check First |
| --- | --- |
| `ClassNotFoundException` or `NoClassDefFoundError` | Missing dependency, wrong scope, or incompatible versions in the dependency tree |
| Expected bean not found | Auto-configuration condition did not match, required annotation not enabled, or custom bean replaced default configuration |
| Client fails to load property sources | Missing Config Client, wrong `spring.config.import`, wrong URL, profile, label, or connection/auth failure |
| Application starts but values remain defaults | Property source not loaded, wrong application name/profile, or higher-precedence source overrides it |
| Error appears only in deployment environment | Different JDK, environment variables, Git permissions, networking, secrets, or configuration revision |

Check in order: confirm runtime dependencies; inspect logs and the condition report; verify Config Client loaded the right endpoint and metadata; then determine which property source won and the final bound value. This approach avoids changing dependencies to fix an error actually caused by a profile or label.

## 7. Recording Conditions for Experiment Reproducibility

A configuration experiment is reproducible only when every input affecting the outcome is recorded. With Spring Cloud Config, not just application source code but also the remote configuration revision is part of the experiment.

| Information Group | What to Record |
| --- | --- |
| Source code | Application Git commit, working branch, and modification status |
| JDK and build | Java version, Maven/Gradle wrapper, toolchain, and build command |
| Framework | Spring Boot version, Spring Cloud release train, and dependency lock or dependency tree |
| Config Client | `spring.application.name`, active profiles, Config Server URI, and label |
| Config Server | Actual Git revision, backend, access status, and server version |
| Runtime | Required environment variables, OS or container image, timezone, and locale if they affect results |
| Results | Run commands, relevant logs, test results, and execution timestamp |

Do not record secret values in experiment notes. Record variable names, provisioning sources, and secret reference versions if needed; never store tokens, passwords, private keys, or sensitive contents in logs or reports.

Basic commands to collect build and environment details:

```bash
java -version
./mvnw -version
./mvnw dependency:tree -Dincludes=org.springframework.boot,org.springframework.cloud
git rev-parse HEAD
git status --short
```

With Gradle, use `./gradlew --version` and `./gradlew dependencies --configuration runtimeClasspath`. On Windows, use the corresponding `.cmd` or `.bat` wrappers. Wrappers ensure the project uses the declared Maven or Gradle version; the JDK must still be controlled separately via a toolchain or standardized build environment.

## 8. Pinning Dependencies and Configuration for Reproducibility

To ensure two runs produce equivalent results, pin inputs that could otherwise drift:

1. Commit the Maven Wrapper or Gradle Wrapper and explicitly declare the JDK toolchain.
2. Manage Spring Cloud with a compatible BOM, avoiding scattered version overrides.
3. Enable dependency locking or store appropriate dependency verification if the project requires strict control over resolved versions and downloaded artifacts.
4. Record the application commit and Git configuration revision. For important experiments, pick an immutable tag or specific commit as the Config Server label instead of relying on a branch that may continue changing.
5. Explicitly declare profiles, the Config Server URI, and required environment variables in deployment configuration or run instructions.
6. Reference container images by digest when both OS and runtime must be pinned, while keeping secrets outside the image.
7. Run the same test command suite and save logs, outputs, and run metadata.

Dependency locking prevents dependency resolution from shifting unexpectedly, though it does not replace regular security updates. After upgrading versions, intentionally update the lockfile and re-run tests. Similarly, pinning a Config Server label makes configuration data reproducible, yet does not guarantee all external dependent services have the same state; document those dependencies if they affect results.

## 9. Pre-Run Verification Checklist

You can apply the following short procedure before each experiment or deployment:

1. Verify the JDK and build wrapper versions.
2. Check the BOM and dependency tree to confirm compatible Spring Boot/Spring Cloud modules and proper server/client starters for each role.
3. Run the application with `--debug` if needed and confirm expected auto-configurations matched.
4. Verify Config Client uses the right application, profile, label, and Config Server URI.
5. Confirm Config Server returns the expected Git revision and required property sources.
6. Verify bound values, environment variables, and secrets are supplied properly.
7. Record the application commit, configuration revision, run commands, and test results.

When dependencies, auto-configuration, and the environment are verified systematically, configuration issues become much easier to isolate. Saving the application version alongside the configuration revision also enables the team to explain, compare, and reproduce operational behavior in future runs.
