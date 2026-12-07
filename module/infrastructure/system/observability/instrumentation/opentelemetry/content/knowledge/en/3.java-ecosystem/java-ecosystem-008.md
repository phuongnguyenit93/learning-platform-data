# Managing versions with the API/SDK BOM and instrumentation BOM

A Java/Spring Boot application may use multiple OpenTelemetry components at the same time: the API for business code to create spans or metrics, the SDK to implement those APIs, exporters to send telemetry, instrumentation libraries to automatically monitor frameworks and libraries, or a Spring Boot starter to configure these components. Each library can pull in transitive OpenTelemetry dependencies. Declaring versions separately makes applications prone to incompatible modules, unintended dependency upgrades or downgrades, or multiple versions of the same library coexisting on the classpath.

OpenTelemetry Java provides Bills of Materials (BOMs) to manage versions as cohesive groups. The API/SDK BOM manages core artifacts; the instrumentation BOM manages instrumentation libraries. Importing the right BOM lets a project select compatible versions without repeating version numbers on every dependency. A BOM only provides version management rules; developers still must explicitly declare the dependencies the application actually uses.

## What problem does a BOM solve?

A BOM is a Maven POM with pom packaging containing dependencyManagement rules for a set of artifacts. When a project imports a BOM, the build tool resolves managed versions for dependencies in that set. The goal is to keep related modules on a version set released and tested together.

For example, an application may need:

- **opentelemetry-api** so source code can call APIs to create spans, read context, or record metrics.
- **opentelemetry-sdk** to provide the implementation for the API.
- **opentelemetry-exporter-otlp** to export data via OTLP.
- Instrumentation libraries for Spring MVC, JDBC, HTTP clients, or other libraries.

These modules belong to different release groups. A manually versioned dependency can pull in an API/SDK version different from the one tested by an instrumentation library. A BOM reduces that skew by managing versions within its scope.

Key points to remember:

- Importing a BOM does not automatically add every library to the application. It only manages versions when a dependency is declared.
- A BOM only manages artifacts listed in its own dependency management table.
- A version declared directly on a dependency can override the version managed by a BOM in Maven.
- A BOM does not configure endpoints, exporters, samplers, resources, or context propagation; those are separate runtime configurations.
- A BOM does not replace compatibility checks across Java, Spring Boot, the agent, the SDK, and third-party libraries.

## Distinguishing the API/SDK BOM and instrumentation BOM

OpenTelemetry Java has two important dependency groups:

| Group | Common BOM | Management scope |
|---|---|---|
| API/SDK and core components | io.opentelemetry:opentelemetry-bom | Core artifacts such as API, SDK, and exporters belonging to OpenTelemetry Java |
| Instrumentation libraries | io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom | Stable instrumentation libraries and integrations in the OpenTelemetry Java Instrumentation project |
| Alpha instrumentation libraries | io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom-alpha | Artifacts released in alpha status from the instrumentation project |

The BOM name reflects management scope, not telemetry signal type. The API/SDK BOM is not just for traces; it manages core components used to create and export multiple signals. The instrumentation BOM manages automatic or manual integration libraries for Java frameworks and libraries.

These BOMs belong to separate version streams. For instance, the OpenTelemetry API/SDK version may belong to the 1.x line, while Java Instrumentation may belong to the 2.x line. Do not pick the same version string for every BOM simply because they all belong to OpenTelemetry. Choose each BOM's version according to release notes and the compatibility matrix of the instrumentation release in use.

If a project only uses stable artifacts, the stable instrumentation BOM is usually sufficient. Import the alpha BOM only when actually using alpha artifacts. Alpha APIs can change or be removed between releases; accept and test the corresponding upgrade risk.

## Importing BOMs in Maven

In Maven, import BOMs inside dependencyManagement with type pom and scope import. The following example illustrates setting two separate version streams in a project's root POM:

~~~xml
<properties>
    <otel.version>1.x.y</otel.version>
    <otel.instrumentation.version>2.x.y</otel.instrumentation.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>io.opentelemetry.instrumentation</groupId>
            <artifactId>opentelemetry-instrumentation-bom</artifactId>
            <version>${otel.instrumentation.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The strings 1.x.y and 2.x.y are placeholders illustrating two version streams, not usable versions. Replace them with selected releases verified as compatible.

After importing the BOMs, dependencies can omit version elements if the artifact is managed by the corresponding BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry.instrumentation</groupId>
        <artifactId>opentelemetry-spring-boot-starter</artifactId>
    </dependency>
</dependencies>
~~~

Runtime scope fits when source code does not directly reference exporter classes; if the application instantiates the exporter directly in Java code, the dependency is needed on the compile classpath. This example shows an application managing the SDK itself and using a Spring Boot starter/instrumentation matching the chosen setup. In real projects, you do not always declare every artifact simultaneously. Only add the API, SDK, exporter, or starter required by the application architecture. If the starter already configures the SDK and exporter, avoid initializing a second independent SDK unintentionally.

For alpha dependencies, also import the alpha BOM using the matching instrumentation stream version:

Place the following dependency element inside the dependencies section of dependencyManagement, at the same level as the two BOMs in the previous example:

~~~xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-instrumentation-bom-alpha</artifactId>
    <version>${otel.instrumentation.version}</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
~~~

Then declare only the specific alpha artifacts the application needs. If an artifact is managed by multiple BOMs or by Spring Boot's BOM, inspect the effective POM to see which final version Maven chooses; do not rely on guesses about import order.

## Placing BOMs in multi-module Maven projects

For multi-module projects, place version properties and BOM imports in the parent POM or shared management POM so child modules follow the same policy. Example:

~~~text
commerce-platform/
├── pom.xml
├── order-service/
│   └── pom.xml
├── inventory-service/
│   └── pom.xml
└── payment-service/
    └── pom.xml
~~~

The root POM manages the BOMs; each child module declares only the dependencies it actually uses. This keeps services on the same approved version set and simplifies upgrades. If a module requires a different version due to compatibility constraints, document the intentional exception and check impacts on remaining modules.

Do not place runtime dependencies merely to "activate" a BOM in the parent POM. BOM imports belong in dependencyManagement; child modules still declare dependencies in their own dependencies sections or inherit dependencies by project design.

## Using BOMs with Gradle

Gradle supports Maven BOMs via platform(...). Example with Groovy DSL:

~~~groovy
def otelVersion = "1.x.y"
def otelInstrumentationVersion = "2.x.y"

dependencies {
    implementation platform('io.opentelemetry:opentelemetry-bom:' + otelVersion)
    implementation platform('io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:' + otelInstrumentationVersion)

    implementation 'io.opentelemetry:opentelemetry-api'
    implementation 'io.opentelemetry:opentelemetry-sdk'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
    implementation 'io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter'
}
~~~

With Kotlin DSL:

~~~kotlin
val otelVersion = "1.x.y"
val otelInstrumentationVersion = "2.x.y"

dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:$otelVersion"))
    implementation(platform("io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:$otelInstrumentationVersion"))

    implementation("io.opentelemetry:opentelemetry-api")
    implementation("io.opentelemetry:opentelemetry-sdk")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
    implementation("io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter")
}
~~~

Replace placeholder versions with chosen release versions. If alpha artifacts are needed, add opentelemetry-instrumentation-bom-alpha as a platform and declare the exact alpha artifact. platform(...) adds dependency constraints from the BOM into dependency resolution. enforcedPlatform(...) forces BOM-specified versions more strongly and can affect the dependency graph of projects consuming the module; use it only when strict version enforcement is required and its impact has been evaluated.

If the project uses the Spring Boot Gradle plugin or another platform, multiple constraints may manage the same dependency. Inspect the version Gradle actually chooses using dependencyInsight instead of assuming the OpenTelemetry BOM always wins.

## The Java Agent and application BOMs are separate concerns

The OpenTelemetry Java Agent is usually deployed as a standalone JAR file and attached to the Java process via the -javaagent flag. Example:

~~~bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

The agent file version is selected during image packaging, container configuration, or deployment pipelines. Importing a BOM into the application POM does not download, upgrade, or swap an external agent file outside that classpath. Manage the agent version separately and verify compatibility across the agent, accompanying extensions, the API compiled against in application code, and any instrumentation libraries added directly to the application.

When an application uses the Java Agent, the agent typically provides the runtime SDK and exporter according to agent configuration. If the application only calls the API to create manual spans or metrics, it may only need the API dependency at compile time; do not arbitrarily add redundant runtime SDK/exporters. If the application manages the SDK via the Spring Boot starter or manual SDK config, choose one clear SDK ownership model and prevent the Agent and starter from creating two unintended telemetry pipelines.

The instrumentation BOM manages artifacts inside the BOM's scope. Do not assume it manages every agent distribution file, internal extension, or third-party dependency. Check artifact coordinates and your project's own dependency graph.

## Coordinating with Spring Boot dependency management

Spring Boot provides its own BOM to keep dependencies in the Spring ecosystem compatible. Projects can import both spring-boot-dependencies and OpenTelemetry BOMs. This is standard practice, though a dependency may receive version recommendations from multiple BOMs or management rules.

Practical guidelines:

- Use the Spring Boot BOM to manage Spring dependencies and Spring-managed libraries.
- Use the OpenTelemetry BOM to manage core OpenTelemetry artifacts.
- Use the instrumentation BOM to manage OpenTelemetry instrumentation libraries.
- Do not add versions directly onto BOM-managed dependencies without a specific reason.
- When overriding a version, document the reason and verify compatibility at both compile time and runtime.
- Do not assume Spring Boot, OpenTelemetry API/SDK, and instrumentation must share the same version numbers.

With Maven, inspect effective-pom to see dependencyManagement rules after inheritance and BOM imports. With Gradle, check constraints and dependency resolution results. If Spring Boot manages a library that instrumentation also pulls in, confirm the final version lies within the compatible range for both.

## Inspecting the dependency graph

Declaring BOMs properly is only the first step. Verify which versions the build actually selects, especially when transitive dependencies pull in another version.

With Maven:

~~~bash
# View OpenTelemetry-related dependency tree
mvn dependency:tree -Dincludes=io.opentelemetry

# View POM after inheritance and BOM imports
mvn help:effective-pom
~~~

With Gradle:

~~~bash
# View runtime dependency tree
./gradlew dependencies --configuration runtimeClasspath

# View why a specific version was selected
./gradlew dependencyInsight --dependency opentelemetry-api --configuration runtimeClasspath
~~~

When reading the output, check:

1. Whether multiple versions of the same OpenTelemetry artifact appear in the dependency graph.
2. Whether API, SDK, exporters, and instrumentation fall within the chosen version lines.
3. Whether a directly versioned dependency is overriding the BOM.
4. Whether Spring Boot's BOM, another platform, or transitive dependencies introduce competing constraints.
5. Whether compile and runtime dependencies share consistent expectations about implementations.

If the build uses Maven Enforcer, consider the dependencyConvergence rule or a rule matching project policy to catch multiple versions in the dependency tree. That rule can flag dependency trees that have valid intentional exceptions; read the root cause and resolve conflicts intentionally rather than mechanically suppressing checks.

## Common mistakes when managing BOMs

| Symptom | Possible cause | Resolution |
|---|---|---|
| Maven reports missing version for dependency | Artifact is not in the imported BOM or BOM was imported in wrong scope | Check artifact coordinates, BOM version, and effective-pom |
| ClassNotFoundException or NoSuchMethodError | Incompatible API/SDK/instrumentation versions on classpath | Inspect dependency tree, remove unnecessary overrides, and align BOMs |
| Gradle selects an unexpected version | Another constraint, platform, or dependency participates in resolution | Use dependencyInsight to inspect the version source and selection reason |
| Java Agent behaves differently from app dependencies | Agent file has its own version outside BOM dependency management | Manage agent version separately and verify compatibility |
| Spring Boot starter emits duplicate telemetry | Multiple mechanisms initialize SDKs or instrument the same library | Pick one primary setup model; review Agent, starter, and manual SDK |
| Importing alpha BOM causes unexpected upgrades | Alpha dependencies carry different versions or constraints from stable line | Import alpha BOM only when needed and inspect affected artifacts |
| Upgrading BOM changes behavior | New release modifies APIs, instrumentation, or semantic conventions | Read release notes, run integration tests, and monitor telemetry after upgrading |

A BOM can manage versions for an artifact, yet cannot guarantee all non-OpenTelemetry transitive dependencies are compatible. Nor should you put versions on every dependency "just to be safe"; doing so defeats centralized management and makes upgrades harder to control.

## Safe version upgrade workflow

When upgrading OpenTelemetry, follow a repeatable process:

1. **Record the current state:** capture versions of API/SDK BOM, instrumentation BOM, Java Agent, Spring Boot, and Java runtime.
2. **Read release notes:** inspect compatibility changes, removed artifacts, alpha/stable status shifts, and Java/Spring Boot requirements.
3. **Select versions per stream:** update the core BOM and instrumentation BOM per the compatibility matrix; pick the agent version separately if used.
4. **Build and check dependencies:** compile, test, inspect dependency tree or dependencyInsight, and confirm no unexpected version conflicts.
5. **Test instrumentation:** confirm spans, metrics, and logs are created properly, context propagates across calls, and exporters reach the right target.
6. **Trial deployment:** update one service or a small group, comparing telemetry before and after the upgrade.
7. **Roll out and lock versions:** after verification, update remaining modules, store dependency locks or reproducible build config, and record approved versions.

Do not upgrade the Java Agent, all BOMs, Spring Boot, and logging libraries simultaneously in one massive change without broad test coverage. When something breaks, grouping changes separately helps pinpoint what caused the difference faster.

## Example dependency selection by deployment model

| Model | Typically needed dependencies | How to manage |
|---|---|---|
| Application creates spans and configures SDK itself | API, SDK, exporter, and needed instrumentation | Core BOM + instrumentation BOM |
| Application uses Spring Boot starter to configure SDK | Starter and any needed extra instrumentations | Core BOM + instrumentation BOM; check how starter owns SDK/exporter |
| Application uses Java Agent and only creates manual spans in code | API at compile time; agent JAR at runtime | Core BOM for API; manage agent version independently |
| Application uses an alpha instrumentation | Specific alpha dependency and required core components | Core BOM + stable instrumentation BOM if needed + alpha instrumentation BOM |

These tables and snippets are patterns for organizing dependencies, not mandatory checklists for every project. Consult the guide for your selected artifacts, because a starter or agent may already bundle components the application need not redeclare.

## Checklist before merging dependency changes

- Core API/SDK BOM and instrumentation BOM are declared at the right version streams.
- Alpha BOM is imported only when real alpha dependencies exist.
- Declared dependencies omit versions when managed by the corresponding BOM.
- Java Agent version is managed separately if `-javaagent` is used.
- Spring Boot BOM and OpenTelemetry BOMs do not produce unintended version overrides.
- The dependency graph contains no incompatible OpenTelemetry versions.
- Builds, unit tests, and integration tests all run against the final classpath.
- Live telemetry has valid spans, metrics, logs, and context after application startup.
- Versions are locked or recorded so builds and deployments remain reproducible.

BOM management helps Java/Spring Boot applications keep OpenTelemetry components compatible and simplifies upgrades. The core BOM manages the API/SDK and core pieces; the instrumentation BOM manages instrumentation libraries; the alpha BOM covers alpha artifacts when needed. When combining BOMs with Spring Boot, Gradle platforms, or the Java Agent, verify the dependency graph and actual runtime versions. Doing so prevents classpath conflicts and keeps telemetry pipelines stable as the project evolves.
