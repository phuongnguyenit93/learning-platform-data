# Choosing Modulith Artifacts by Required Features

Spring Modulith is split into multiple independent artifacts so an application only includes the capabilities it needs. For a typical Spring Boot application, a convenient starting point is `spring-modulith-starter-core`; then you can add starters or individual JARs for event publication, publication registry persistence, module testing, Actuator, and observability.

To keep artifacts compatible with one another, import `spring-modulith-bom` and let the BOM manage versions for all Modulith dependencies. Dependency scopes also need to match their usage lifecycle: libraries and annotations used in production code belong in the compile scope; components that only run at application runtime can belong in the runtime scope; and test support belongs in the test scope.

After this lesson, you will be able to:

- Choose the right starter for the Spring Modulith features you need to implement.
- Distinguish between aggregate starters and specialized JARs.
- Manage versions using the Spring Modulith BOM.
- Choose compile, runtime, and test scopes for their intended purpose.
- Choose an event publication registry backed by JDBC, JPA, MongoDB, or Neo4j.
- Add externalization, Actuator, and observability without pulling in unintended features.
- Avoid mixing Modulith versions or declaring duplicate dependencies that a starter already pulls in.

## 1. Start with Features, Not JAR Names

Before adding dependencies, determine what the application needs to do:

| Need | Commonly used artifact |
|---|---|
| Analyze application modules, declare metadata, and use basic runtime support | `spring-modulith-starter-core` |
| Test individual modules with `@ApplicationModuleTest` and `Scenario` | `spring-modulith-starter-test` in test scope |
| Expose the module model via Spring Boot Actuator and monitor module interactions | `spring-modulith-starter-insight` in runtime scope |
| Persist event publication state with JDBC | `spring-modulith-starter-jdbc` |
| Persist event publication state with JPA | `spring-modulith-starter-jpa` |
| Persist event publication state with MongoDB | `spring-modulith-starter-mongodb` |
| Persist event publication state with Neo4j | `spring-modulith-starter-neo4j` |
| Externalize events to Kafka, AMQP, JMS, or Spring Messaging | Corresponding `spring-modulith-events-*` JAR |
| Generate module documentation with `Documenter` or optimize tests based on module changes | `spring-modulith-docs` or `spring-modulith-junit` in test scope |

A starter is a curated set of dependencies for a group of features. Individual JARs allow a narrower selection when the application already has certain components or wants to control the dependency graph directly.

## 2. Managing Versions with the Spring Modulith BOM

Modulith artifacts are released as part of the same version train. If you specify versions manually for each JAR, a project can accidentally mix modules from different versions. The BOM solves this by managing versions centrally.

The examples below use Spring Modulith `2.2.0`; choose the version compatible with your project's Spring Boot version according to the official compatibility matrix.

### Maven

Import the BOM in `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>2.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Then declare dependencies without repeating the version:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

### Gradle

You can import the BOM using Gradle's native platform support:

```groovy
dependencies {
    implementation platform("org.springframework.modulith:spring-modulith-bom:2.2.0")

    implementation "org.springframework.modulith:spring-modulith-starter-core"
    testImplementation "org.springframework.modulith:spring-modulith-starter-test"
}
```

If the project already imports the Spring Modulith BOM in a convention plugin or version catalog, there is no need to import it again in every Gradle module. Make sure all Modulith dependencies receive the same managed version.

Do not upgrade only `spring-modulith-runtime` or `spring-modulith-events-jdbc` while leaving other Modulith artifacts on an older version. When upgrading the version train, check the Spring Boot compatibility matrix and the corresponding release notes.

## 3. `spring-modulith-starter-core`: The Module Model Foundation

The core starter is the common starting point for applications wanting to use Spring Modulith's core concepts. According to the Spring Modulith 2.2.0 module catalog, this starter includes:

- `spring-modulith-api` in compile scope: annotations and abstractions used in production code to customize default behavior.
- `spring-modulith-apt` in compile scope: annotation processor supporting Javadoc extraction for Application Module Canvases.
- `spring-modulith-moments` in compile scope: time-related events.
- `spring-modulith-core` in runtime scope: the module model and API for analyzing application structure.
- `spring-modulith-runtime` in runtime scope: module model bootstrap and runtime support.

With the core starter, an application can declare `@ApplicationModule` and `@NamedInterface`, build the module model, verify structure, and use the basic runtime features pulled in by the starter. Runtime verification at startup still requires enabling the corresponding property; having the JAR on the classpath does not mean every feature is automatically enabled.

If a project only wants to use a very small subset and control every JAR individually, it can declare individual artifacts. However, for most Spring Boot applications, the core starter reduces the effort of selecting compatible foundational dependencies.

## 4. `spring-modulith-starter-test`: Module Testing

Add the test starter in test scope when you want to use:

- `@ApplicationModuleTest` to bootstrap a single module or a group of dependencies.
- `Scenario` to publish events, invoke beans, and wait for events or state changes.
- Spring Modulith's module testing utilities.
- Documentation APIs required for certain test/documentation workflows.

Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Gradle:

```groovy
dependencies {
    testImplementation "org.springframework.modulith:spring-modulith-starter-test"
}
```

The test starter should not be included in production runtime. Test support belongs on the test classpath so the build can compile and run module integration tests without packaging test utilities into the deployed application.

If you want to optimize test selection based on modified modules, you can add `spring-modulith-junit` in test scope. This JUnit extension uses the module arrangement and project changes to skip unaffected tests under supported conditions. This is an optional optimization; it does not replace running the full test suite in situations where the extension intentionally disables the optimization.

## 5. `spring-modulith-starter-insight`: Actuator and Observability

When you need to observe module architecture and interactions at runtime, the insight starter is the all-in-one choice. It includes:

- `spring-modulith-actuator` to expose the module arrangement via Spring Boot Actuator.
- `spring-modulith-observability-api` to customize observability.
- `spring-modulith-observability-core` to provide metrics and tracing infrastructure for module interactions.
- `spring-boot-starter-actuator` to enable Spring Boot's Actuator support.

Declare in runtime scope:

```groovy
dependencies {
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
}
```

When the endpoint is exposed according to Actuator configuration, the module structure can be accessed via `GET /actuator/modulith`. Observability support can create spans for calls to Spring components belonging to a module API and metrics for event publication.

The insight starter does not provide a trace collection backend by itself. If you want to send data to a system such as OpenTelemetry Collector, Zipkin, or another monitoring platform, the application still needs the corresponding Spring Boot Micrometer Tracing bridges/exporters and configuration.

If production code needs to directly reference APIs to customize observability, such as `ModulithEventMetricsCustomizer`, declare `spring-modulith-observability-api` in compile scope. The insight starter is typically declared in runtime scope, so you should not assume customization APIs are already available on the compile classpath.

If you only need the module structure endpoint without tracing/metrics, you can use `spring-modulith-actuator` along with `spring-boot-starter-actuator`. If you only need instrumentation without the endpoint, you can use `spring-modulith-observability-core` and the appropriate observability dependencies.

## 6. Choosing an Event Publication Registry by Persistence Technology

Spring Modulith can record event publications to track whether listeners have received and completed processing an event. The publication registry requires a storage backend. Choose the starter corresponding to the persistence technology used by your application:

| Starter | Publication registry backend | Components pulled in beyond core |
|---|---|---|
| `spring-modulith-starter-jdbc` | JDBC | `events-api`, `events-core`, `events-jdbc`, `events-jackson` |
| `spring-modulith-starter-jpa` | JPA | `events-api`, `events-core`, `events-jpa`, `events-jackson` |
| `spring-modulith-starter-mongodb` | MongoDB | `events-api`, `events-core`, `events-mongodb`, `events-jackson` |
| `spring-modulith-starter-neo4j` | Neo4j | `events-api`, `events-core`, `events-neo4j`, `events-jackson` |

These persistence starters also pull in `spring-modulith-starter-core`. Therefore, if your application already uses one of these starters, you usually do not need to declare the core starter again just to get the module model.

Example for an application using JPA:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jpa</artifactId>
</dependency>
```

Gradle example with JDBC:

```groovy
dependencies {
    implementation "org.springframework.modulith:spring-modulith-starter-jdbc"
}
```

These starters provide Spring Modulith integration for the publication registry; they do not replace the database driver, Spring Data, datasource configuration, or transaction manager required by your application. Ensure the actual backend is configured and compatible with the chosen starter.

Do not choose both JDBC and JPA simultaneously just because the application uses both `JdbcTemplate` and Spring Data JPA. Choose a single publication registry that fits the application's transaction and persistence strategy. Only combine multiple backends when there is a clear architectural requirement and you have verified how the registry is configured.

## 7. Choosing Individual JARs for Event Publication and Externalization

When finer-grained dependency control is needed, you can choose individual JARs:

| Artifact | Role |
|---|---|
| `spring-modulith-events-api` | API for customizing event features |
| `spring-modulith-events-core` | Event publication registry abstraction and core implementation |
| `spring-modulith-events-jackson` | Jackson-based serializer for event publication |
| `spring-modulith-events-jdbc` | Publication registry using JDBC |
| `spring-modulith-events-jpa` | Publication registry using JPA |
| `spring-modulith-events-mongodb` | Publication registry using MongoDB |
| `spring-modulith-events-neo4j` | Publication registry using Neo4j |
| `spring-modulith-events-kafka` | Externalize events to Kafka |
| `spring-modulith-events-amqp` | Externalize events via AMQP |
| `spring-modulith-events-jms` | Externalize events via JMS |
| `spring-modulith-events-messaging` | Externalize events to a Spring Messaging `MessageChannel` |

The publication registry and externalization solve two different problems:

- The registry tracks the publication status and listener processing within the application.
- Externalization sends events to external messaging systems.

For example, an application can use `spring-modulith-starter-jpa` to store the publication registry using JPA and add `spring-modulith-events-kafka` to externalize certain events to Kafka. The two artifacts serve two distinct roles.

```groovy
dependencies {
    implementation "org.springframework.modulith:spring-modulith-starter-jpa"
    runtimeOnly "org.springframework.modulith:spring-modulith-events-kafka"
}
```

Externalization artifacts do not replace the Kafka client, broker, or the application's serializer/connection configuration. Add the Spring Kafka, AMQP, or JMS dependencies and configuration appropriate for your actual infrastructure.

## 8. Specialized Supporting JARs

Besides starters, some JARs serve narrow use cases:

| Artifact | Typical scope | When needed |
|---|---|---|
| `spring-modulith-api` | compile | Production code needs Modulith abstractions/annotations without wanting the full core starter |
| `spring-modulith-core` | runtime | Need the module model and structure analysis API |
| `spring-modulith-runtime` | runtime | Need to bootstrap the module model at runtime; usually already pulled transitively by the core starter, actuator, or observability |
| `spring-modulith-actuator` | runtime | Need to expose the module structure via Actuator without using the insight starter |
| `spring-modulith-observability-api` | compile | Need to customize observability via API |
| `spring-modulith-observability-core` | runtime | Need instrumentation for module interactions and event publication |
| `spring-modulith-docs` | test | Need `Documenter` to generate Asciidoctor or PlantUML documentation from the module model |
| `spring-modulith-junit` | test | Need to optimize test execution based on module structure and code changes |
| `spring-modulith-apt` | compile | Need the annotation processor to extract Javadoc for Application Module Canvases |
| `spring-modulith-moments` | compile | Use time-based events and `TimeMachine` |

There is no need to re-declare an individual JAR if a starter already pulls in that exact artifact. For example, the insight starter already includes Actuator and observability support; the test starter already includes module test support and docs APIs according to the module catalog.

## 9. Rules for Choosing Dependency Scopes

Three common scopes need to be distinguished:

| Scope | Maven | Gradle | Examples |
|---|---|---|---|
| Compile/production | Default `compile` | `implementation` | `spring-modulith-starter-core`, `spring-modulith-starter-jpa` |
| Runtime | `runtime` | `runtimeOnly` | `spring-modulith-starter-insight`, `spring-modulith-runtime`, externalization adapters |
| Test | `test` | `testImplementation` | `spring-modulith-starter-test`, `spring-modulith-junit`, `spring-modulith-docs` |

Scopes affect the classpath and the packaged artifact:

- Compile dependencies are available when compiling production code and at runtime.
- Runtime dependencies are available when running the application, but are not required for compiling normal source code.
- Test dependencies only exist on the test compile/runtime classpath and are not packaged into the production application.

Do not declare `spring-modulith-starter-test` in compile scope or put test utilities into production dependencies. Conversely, if production code uses annotations or abstractions from `spring-modulith-api`, the artifact containing that API must be on the compile classpath; the core starter provides this out of the box.

## 10. Dependency Examples for Three Common Configurations

### Application needing module model and module integration tests

Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

### Application using JPA, module tests, and Actuator/observability

Gradle:

```groovy
dependencies {
    implementation platform("org.springframework.modulith:spring-modulith-bom:2.2.0")

    implementation "org.springframework.modulith:spring-modulith-starter-jpa"
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
    testImplementation "org.springframework.modulith:spring-modulith-starter-test"
}
```

`starter-jpa` already pulls in `starter-core`, so there is no need to add `starter-core` again. `starter-insight` adds Actuator and observability; `starter-test` is only used in tests.

### Application using a JDBC registry and externalizing events to Kafka

```groovy
dependencies {
    implementation platform("org.springframework.modulith:spring-modulith-bom:2.2.0")

    implementation "org.springframework.modulith:spring-modulith-starter-jdbc"
    runtimeOnly "org.springframework.modulith:spring-modulith-events-kafka"
    testImplementation "org.springframework.modulith:spring-modulith-starter-test"
}
```

The application also needs Spring Kafka, the JDBC driver, and the corresponding broker/database configuration. Those dependencies are not replaced simply by adding a Modulith starter.

## 11. Artifact Selection Decision Tree

```mermaid
flowchart TD
    start["What features does the application need?"] --> core["Module model / annotations / basic runtime"]
    core --> coreStarter["starter-core"]
    start --> test["Module integration tests"]
    test --> testStarter["starter-test · test scope"]
    start --> insight["Actuator + metrics/tracing"]
    insight --> insightStarter["starter-insight · runtime scope"]
    start --> events["Persistent event publication registry"]
    events --> db{"Persistence technology?"}
    db -->|JDBC| jdbc["starter-jdbc"]
    db -->|JPA| jpa["starter-jpa"]
    db -->|MongoDB| mongo["starter-mongodb"]
    db -->|Neo4j| neo["starter-neo4j"]
    start --> external["Externalize events"]
    external --> transport{"Transport?"}
    transport -->|Kafka| kafka["events-kafka"]
    transport -->|AMQP| amqp["events-amqp"]
    transport -->|JMS| jms["events-jms"]
    transport -->|MessageChannel| messaging["events-messaging"]
```

After choosing artifacts, import the BOM to synchronize versions and inspect the dependency tree to avoid pulling in two unnecessary registry implementations or declaring duplicate JARs already included in a starter.

## 12. Checking the Dependency Tree and Upgrading Versions

When an application fails at startup with `NoSuchMethodError`, `ClassNotFoundException`, or auto-configuration does not behave as expected, one possible cause is that Modulith artifacts are not on the same version train or a dependency was inadvertently overridden.

Check the following:

1. Has the Spring Modulith BOM been imported properly?
2. Does any Modulith dependency declare a version directly and override the BOM?
3. Does a starter already pull in an artifact while the project declares a different version of it?
4. Does the scope match where the API is used?
5. Is the Spring Boot version listed in the compatibility matrix of the Spring Modulith release in use?
6. For externalization, have the client dependencies and broker configuration been declared?

In Maven, you can view the dependency tree with:

```bash
mvn dependency:tree -Dincludes=org.springframework.modulith
```

In Gradle, you can view dependency insight or the dependency tree per configuration:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

The commands above are simply ways to diagnose dependencies when a project runs into issues. Inspect the actually resolved versions rather than only looking at the lines declared in the build file.

## 13. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Modulith JARs resolve to different versions | Specifying individual versions per artifact or BOM not imported | Use a single `spring-modulith-bom` and remove repeated versions on dependencies |
| Missing `@ApplicationModule` or API annotations at compile time | Only runtime JARs were added, while production source needs the API | Use `starter-core` or declare `spring-modulith-api` in compile scope |
| `@ApplicationModuleTest` not on the test classpath | Missing test starter or declared in the wrong scope | Add `spring-modulith-starter-test` in test scope |
| `/actuator/modulith` is missing | Actuator support not added or endpoint not exposed | Add `starter-insight` or the actuator JAR along with Spring Boot Actuator and configure exposure |
| Module structure is present, but no traces appear | Missing observability backend/exporter or tracing configuration | Add the appropriate Micrometer bridge/exporter and configure the collection system |
| Event publications are not persisted | Missing registry implementation matching the persistence layer | Choose the appropriate JDBC/JPA/MongoDB/Neo4j starter and configure the database |
| Events are not sent to the broker | Only registry persistence was added, without an externalization adapter | Add `events-kafka`, `events-amqp`, `events-jms`, or `events-messaging` according to the transport |
| Test libraries packaged into the production artifact | Using compile/implementation instead of test scope | Switch to Maven `test` or Gradle `testImplementation` |
| Duplicate JAR declarations | A starter already pulls in the artifact, yet the build file adds it manually again | Check the module catalog and dependency tree before adding |

## 14. Key Takeaways

Choose Spring Modulith artifacts based on the features you need. Use `spring-modulith-starter-core` for the module model foundation; `starter-test` for module integration tests; `starter-insight` for Actuator and observability; and the JDBC/JPA/MongoDB/Neo4j starters for the event publication registry matching your persistence backend. Use `events-kafka`, `events-amqp`, `events-jms`, or `events-messaging` JARs when you need to externalize events. Import `spring-modulith-bom` to synchronize versions, assign dependencies to the proper compile/runtime/test scopes, and check compatibility with Spring Boot. Before adding an individual JAR, verify that your current starter does not already pull it in.

## References

- [Spring Modulith 2.2.0 – Overview and BOM](https://docs.spring.io/spring-modulith/reference/)
- [Spring Modulith 2.2.0 – Appendix B: Configuration Properties and Appendix C: Modules](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith 2.2.0 – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith 2.2.0 – Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith 2.2.0 – Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
