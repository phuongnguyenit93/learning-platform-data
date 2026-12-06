# Declaring Dependencies with Maven or Gradle

> **Chapter:** Platform and Versions  
> **Objective:** Know how to add Spring Web Flow to a Java project using Maven or Gradle; choose artifacts and versions compatible with Spring Framework, Spring Security, JDK, and the servlet container; manage direct/transitive dependencies, packaging scopes, test dependencies, and verify the actual classpath.

## 1. Why Must Dependencies Be Declared Intentionally?

Spring Web Flow (SWF) models multi-step web journeys using **flow definitions**, **states**, **events**, and **transitions**. A flow can span multiple HTTP requests, retain data in scopes, bind forms, invoke actions, and integrate with Spring MVC.

To compile and run an application using Web Flow, the project needs libraries matching the features actually used:

- **Spring Web Flow:** engine executing flows, states, transitions, executions, and binding.
- **Spring Framework:** container, context, MVC, and abstractions used by the app.
- **Servlet API:** servlet contract for the container deploying the web app.
- **Spring Security:** if the app has authentication/authorization or security integration listeners.
- **Testing libraries:** testing services, Spring context, MVC, and flow journeys.

Incorrect dependency declarations can cause:

- Clean compilation yet missing classes at runtime.
- Multiple Spring Framework versions appearing together on the classpath.
- `NoSuchMethodError`, `ClassNotFoundException`, or bean initialization errors.
- Conflicts between `javax.servlet` and `jakarta.servlet`.
- Test dependencies accidentally packaged into the WAR/JAR.
- Flow definitions existing while the app lacks registry/executor configuration to run flows.

**Adding a dependency puts libraries on the classpath.** It does not automatically create `FlowRegistry`, `FlowExecutor`, `FlowHandlerMapping`, `FlowHandlerAdapter`, view resolvers, or register flow definitions.

## 2. Identify Components Before Adding Libraries

Before editing `pom.xml` or Gradle files, identify the project architecture:

| Question | Why is it important? |
| --- | --- |
| Does the project use Maven or Gradle? | Selects the right build file and dependency management approach |
| Is the app a WAR on a servlet container or another packaging? | Determines Servlet API and packaging |
| Which Spring Framework/Spring Boot version is in use? | Determines baseline and compatibility |
| Is Spring Security used? | Selects security modules and matching versions |
| What is the target JDK? | Libraries have different minimum Java requirements |
| Which Servlet API does the container provide? | Must match `javax` or `jakarta` |
| Do flows integrate with Spring MVC or another environment? | Determines additional modules and configuration |

Do not pick versions by grabbing the latest version of each dependency independently. Spring libraries evolve against a compatibility matrix; a newer version of one module is not necessarily compatible with the rest of your stack.

### 2.1. Distinguishing Dependencies from Runtime Configuration

~~~text
Build configuration
  -> dependency artifacts
  -> compile/test/runtime classpath

Spring application configuration
  -> ApplicationContext
  -> FlowRegistry
  -> FlowBuilderServices
  -> FlowExecutor
  -> Spring MVC integration
  -> flow definitions and views
~~~

If dependencies are present yet requests to `/booking` fail to run the flow, the cause may lie in runtime configuration, URL mapping, the registry, or views rather than Maven/Gradle.

## 3. The Spring Web Flow Artifact

The primary artifact in Maven Central has coordinates:

~~~text
groupId:    org.springframework.webflow
artifactId: spring-webflow
~~~

A version commonly seen in Web Flow 2.x projects is `2.5.1.RELEASE`. This is an **illustrative version for reading dependency syntax**, not a default recommendation for new projects or a claim that it is the latest release.

Do not pick a version solely because of the example above. Identify an SWF release compatible with:

- The active Spring Framework version.
- The active Spring Security version, if any.
- The target Java/JDK.
- The Servlet API and container.
- XML/Java configuration and required extensions.

### 3.1. Related Artifacts

| Component | When to declare directly? |
| --- | --- |
| `org.springframework.webflow:spring-webflow` | The app actually uses Spring Web Flow |
| `org.springframework:spring-webmvc` | The app uses Spring MVC and imports MVC APIs directly |
| `org.springframework:spring-context` | Code/config uses this API and project rules require direct declaration |
| `org.springframework.security:*` | When the app uses Spring Security; choose modules per capability |
| Servlet API (`javax.servlet` or `jakarta.servlet`) | When code needs to compile against container-supplied Servlet APIs |
| `org.springframework:spring-test` | When writing tests using Spring TestContext/MVC test |

Spring Web Flow may pull in some dependencies transitively. Before manually adding every artifact, inspect the dependency tree. Declaring directly the libraries your project source depends on keeps builds clearer; avoid duplicate declarations just "to be safe".

### 3.2. Do Not Confuse the Artifact with a Spring Boot Starter

`spring-webflow` is a Spring Web Flow artifact. Do not assume every Spring Boot version has an official, compatible starter that fully auto-configures Web Flow.

If the project uses Boot, verify:

- Who publishes the starter in use and which versions it supports.
- Whether it actually configures `FlowRegistry`/`FlowExecutor` and Spring MVC integration.
- Whether there are dependency or auto-configuration conflicts.
- Which beans must still be declared manually.

Do not add a third-party starter merely because its name contains `webflow` without checking its metadata, documentation, and dependency tree.

## 4. Version Management and Compatibility

~~~text
Spring Web Flow
  ├─ Spring Binding / Web Flow internals
  ├─ Spring Framework
  │    ├─ spring-core
  │    ├─ spring-context
  │    ├─ spring-beans
  │    └─ spring-web / spring-webmvc
  ├─ Spring Security (if used)
  └─ Servlet API provided by deployment environment
~~~

These dependencies must align on both **API** and **runtime baseline**.

### 4.1. Do Not Mix Spring Versions Arbitrarily

Dangerous example:

~~~text
spring-core       version A
spring-context    version B
spring-webmvc     version C
spring-webflow    version D
spring-security   version E
~~~

If versions do not belong to a supported combination, the application may compile yet fail at startup or on method invocation.

Best practices:

1. Choose a unified Spring Framework baseline.
2. Use the Spring Framework BOM or dependency management to align modules on the same line.
3. Choose a Spring Web Flow version compatible with that baseline.
4. If using Spring Security, manage Security modules via a matching BOM/version.
5. Lock JDK and Servlet API to the actual environment.
6. Run dependency tree checks and integration tests.

### 4.2. What Is a BOM?

A **Bill of Materials (BOM)** is a `pom`-packaged POM imported to manage versions for a group of artifacts. Instead of pinning individual versions on every Spring Framework module, a BOM supplies unified versions via `dependencyManagement`.

A BOM does not add dependencies to a project by itself. It only manages versions when the corresponding dependencies are declared.

### 4.3. Spring Framework BOM Does Not Automatically Manage Spring Web Flow Versions

The Spring Framework BOM manages artifacts within its scope. Do not assume it selects a version for `org.springframework.webflow:spring-webflow`.

Manage the Web Flow version explicitly while verifying that version is compatible with the Spring Framework modules managed by the BOM.

### 4.4. Pay Attention to the javax and jakarta Boundary

Different Spring/Servlet generations use different namespaces:

~~~text
javax.servlet.*
jakarta.servlet.*
~~~

These are two distinct package namespaces. A library compiled against `javax.servlet` is not automatically compatible with a container that only provides `jakarta.servlet`, and vice versa.

Before picking an SWF version, check the namespace the artifact actually uses and the Spring/container baseline. Do not work around this by packaging both Servlet APIs into a WAR simultaneously; that does not rewrite bytecode or library APIs.

## 5. Declaring Dependencies with Maven

Maven manages dependencies in `pom.xml`. A basic dependency:

~~~xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>2.5.1.RELEASE</version>
</dependency>
~~~

The version in this example merely illustrates syntax and one specific Web Flow 2.x release. In real projects, place versions in properties for easier control:

~~~xml
<properties>
    <spring-webflow.version>2.5.1.RELEASE</spring-webflow.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.webflow</groupId>
        <artifactId>spring-webflow</artifactId>
        <version>${spring-webflow.version}</version>
    </dependency>
</dependencies>
~~~

### 5.1. Using dependencyManagement for Spring Framework

The example below illustrates importing the Spring Framework BOM. Replace the placeholder value with a version verified by your project to be compatible with Spring Web Flow and the JDK:

~~~xml
<properties>
    <spring-framework.version>REPLACE_WITH_COMPATIBLE_VERSION</spring-framework.version>
    <spring-webflow.version>2.5.1.RELEASE</spring-webflow.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework</groupId>
            <artifactId>spring-framework-bom</artifactId>
            <version>${spring-framework.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.webflow</groupId>
        <artifactId>spring-webflow</artifactId>
        <version>${spring-webflow.version}</version>
    </dependency>
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-webmvc</artifactId>
    </dependency>
</dependencies>
~~~

`REPLACE_WITH_COMPATIBLE_VERSION` is a placeholder, not a valid Maven version. Replace it before building. If the project already uses Spring Boot dependency management or an internal BOM, do not import another BOM without checking for conflicts.

### 5.2. Why Declare spring-webmvc Separately?

If the application uses Spring MVC directly, declaring `spring-webmvc` as a direct dependency accurately describes source dependencies. Even if another artifact pulls it in transitively, do not rely on an indirect dependency when your project directly depends on that API.

However, inspect the dependency tree before adding it. If the web module does not use Spring MVC or integrates the framework differently, do not add it just because an example shows it.

### 5.3. Servlet API in a Maven WAR

A WAR application running on a servlet container typically needs the Servlet API to compile. The container supplies the implementation at runtime, so the scope is normally `provided`.

Illustrative example for a `javax.servlet`-generation project:

~~~xml
<dependency>
    <groupId>javax.servlet</groupId>
    <artifactId>javax.servlet-api</artifactId>
    <version>REPLACE_WITH_CONTAINER_COMPATIBLE_VERSION</version>
    <scope>provided</scope>
</dependency>
~~~

If the stack belongs to the Jakarta generation, the artifact and namespace are `jakarta.servlet:jakarta.servlet-api`. Never use both lines at once to "support both"; pick the one matching your chosen Spring/Web Flow and container.

The version placeholder must be replaced with the version matching your container. Scope `provided` puts the API on compile/test classpaths per Maven scope rules without packaging it as a regular runtime library inside the WAR.

### 5.4. Testing Dependencies

A typical test setup includes:

~~~xml
<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

If tests integrate with Spring Security, you may need the corresponding test module:

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

These dependencies are only needed when tests actually use their APIs. The Spring Security version must be compatible with Spring Framework and the other Security modules; manage it via the project's chosen BOM or dependency management.

## 6. Declaring Dependencies with Gradle

Gradle declares dependencies in `build.gradle` or `build.gradle.kts`. With Groovy DSL:

~~~groovy
plugins {
    id 'java'
    id 'war'
}

repositories {
    mavenCentral()
}

ext {
    springWebFlowVersion = '2.5.1.RELEASE' // Illustrative version, verify compatibility.
}

dependencies {
    implementation "org.springframework.webflow:spring-webflow:" + springWebFlowVersion
    implementation "org.springframework:spring-webmvc"

    // Only for javax.servlet stack and WAR running on an API-providing container.
    providedCompile "javax.servlet:javax.servlet-api:REPLACE_WITH_CONTAINER_COMPATIBLE_VERSION"

    testImplementation "org.springframework:spring-test"
    testImplementation "org.springframework.security:spring-security-test"
}
~~~

The snippet above is an **illustrative template**. `providedCompile` belongs to the `war` plugin configuration; other project/Gradle setups may require different configurations. Placeholder versions must be replaced, and the Security test module should only be kept if the project uses Spring Security.

### 6.1. Managing Versions with platform/BOM

With Gradle, you can import a BOM to manage Spring Framework module versions:

~~~groovy
ext {
    springFrameworkVersion = 'REPLACE_WITH_COMPATIBLE_VERSION'
    springWebFlowVersion = '2.5.1.RELEASE'
}

dependencies {
    implementation platform(
        "org.springframework:spring-framework-bom:" + springFrameworkVersion
    )

    implementation "org.springframework.webflow:spring-webflow:" + springWebFlowVersion
    implementation "org.springframework:spring-webmvc"
}
~~~

Gradle `platform(...)` imports dependency constraints from the BOM into resolution. It does not choose a Spring Web Flow version if the BOM does not manage that artifact.

If Spring Security must also be managed, import a BOM matching the project's Spring Security version or configure aligned versions per build policy. Do not mix new and old BOMs arbitrarily.

### 6.2. Kotlin DSL

With `build.gradle.kts`, the equivalent syntax is:

~~~kotlin
plugins {
    java
    war
}

repositories {
    mavenCentral()
}

val springWebFlowVersion = "2.5.1.RELEASE"

dependencies {
    implementation(
        "org.springframework.webflow:spring-webflow:$springWebFlowVersion"
    )
    implementation("org.springframework:spring-webmvc")

    // Version must match the project's servlet namespace/container.
    compileOnly("javax.servlet:javax.servlet-api:REPLACE_WITH_COMPATIBLE_VERSION")

    testImplementation("org.springframework:spring-test")
}
~~~

This is an example for a Kotlin DSL configuration. `compileOnly` does not package the Servlet API; with the WAR plugin and container deployment, also check packaging/test configurations so scopes match how the project deploys.

## 7. Choosing the Right Scope/Configuration

Dependencies have more than a name and version; **scope** determines which phase a library appears in and whether it gets packaged.

| Need | Maven | Typical Gradle | Meaning |
| --- | --- | --- | --- |
| App code needs library at compile and runtime | `compile` (default) | `implementation` | Included on application classpath |
| API provided by container | `provided` | `providedCompile`/`compileOnly` depending on plugin and target | Not packaged as a regular runtime dependency |
| Needed only for tests | `test` | `testImplementation` | Excluded from production runtime artifact |
| Library needed only at compile, not runtime | `provided` or appropriate config | `compileOnly` | Use only when runtime supplies it |
| Library needed at runtime but not direct compile | `runtime` | `runtimeOnly` | Present on runtime classpath |

Exact configuration names and semantics can vary by plugin/version. Verify the generated WAR/JAR and test/runtime classpaths rather than relying solely on configuration names.

### 7.1. Do Not Put Spring Web Flow in Test Scope

If application code contains:

~~~java
import org.springframework.webflow.execution.RequestContext;
~~~

then `spring-webflow` is a compile/runtime dependency of the application, not just `test`. Only auxiliary libraries used exclusively by test utilities belong in test scope.

### 7.2. Do Not Package the Container's Servlet API in a WAR

If the container provides the Servlet API, packaging another copy into `WEB-INF/lib` can cause classloading conflicts. Use the scope/configuration appropriate for the chosen servlet container.

### 7.3. Distinguish `compileOnly` and `runtimeOnly`

- `compileOnly`: the compiler sees the API, yet the application does not carry that library as a runtime dependency.
- `runtimeOnly`: code does not compile directly against the API, yet the runtime requires the implementation.

Do not use `runtimeOnly` for Spring Web Flow if the application imports Web Flow classes in source code.

## 8. Transitive Dependencies and Version Conflicts

When you declare `spring-webflow`, the build tool may download dependencies required by that artifact. These are called **transitive dependencies**.

~~~mermaid
flowchart TD
    A["Application"] --> B["spring-webflow"]
    B --> C["Related Spring modules"]
    B --> D["Spring Binding / other dependencies"]
    A --> E["Directly declared spring-webmvc"]
    A --> F["spring-security if used"]
    A --> G["Container-provided Servlet API"]
~~~

This is a conceptual diagram, not a fixed dependency list for every version. Actual dependencies are declared in each artifact's POM and vary by version.

### 8.1. When Is an Exclusion Needed?

Maven:

~~~xml
<dependency>
    <groupId>some.vendor</groupId>
    <artifactId>some-library</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>example.group</groupId>
            <artifactId>conflicting-module</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

Gradle:

~~~groovy
implementation("some.vendor:some-library:1.0.0") {
    exclude group: "example.group", module: "conflicting-module"
}
~~~

Only apply an exclusion after identifying which dependency causes the conflict and actively supplying a compatible replacement version. Blindly excluding dependencies can cause missing classes at runtime.

### 8.2. Avoid Forcing Versions by Stripping All Old Dependencies

If the dependency tree contains two `spring-core` versions, find out why:

- Which direct module pulls in the old version?
- Which BOM manages the versions?
- Is a dependency coming from a legacy library?
- Are multiple Spring Framework lines coexisting?

Then align versions via dependency management/constraints. Do not scatter exclusions everywhere just to silence build warnings.

### 8.3. Dependency Convergence

A project should prevent multiple dependency paths from introducing different versions of the same artifact. Maven can use the Enforcer plugin to check dependency convergence; Gradle can use dependency constraints, resolution rules, or dependency-check plugins.

If a resolution rule is unavoidable, document the reason and test at runtime. Forcing all Spring artifacts onto an unsupported version can still break APIs.

## 9. Maven: Checking Resolved Dependencies

Useful commands:

~~~bash
# Display the project's dependency tree
mvn dependency:tree

# Filter Spring/Web Flow modules (plugin syntax may vary by version)
mvn dependency:tree -Dincludes=org.springframework:*,org.springframework.webflow:*

# Build and run tests
mvn -U clean test
~~~

Depending on the Maven Dependency Plugin version, `-Dincludes` syntax and filtering behavior may vary. You can run the full `dependency:tree` and manually search for `spring-webflow`, `spring-core`, `spring-context`, `spring-webmvc`, and `spring-security`.

### 9.1. Reading the Dependency Tree

Illustrative example:

~~~text
com.example:appointment-app:war:1.0
+- org.springframework.webflow:spring-webflow:jar:2.5.1.RELEASE:compile
|  +- org.springframework:spring-context:jar:<resolved-version>:compile
|  \- ...
+- org.springframework:spring-webmvc:jar:<resolved-version>:compile
\- org.springframework:spring-test:jar:<resolved-version>:test
~~~

The `<resolved-version>` values are placeholders. Check the actual resolved versions in your project; do not copy placeholders into build files.

Verify:

- Only one suitable version exists for each key Spring module.
- Spring Security modules are aligned.
- Servlet API is not mis-packaged.
- Test dependencies do not leak into production artifacts.
- No outdated artifacts are pulled in by legacy libraries.

### 9.2. `dependency:tree` Does Not Prove Flows Run Correctly

The commands above prove Maven resolved the dependency graph. They do not prove:

- Flow XML files are found.
- Flow IDs are registered.
- `FlowExecutor` is created.
- MVC mappings receive requests.
- View resolvers find templates.
- Listeners/validators/converters are configured.

Those require Spring context tests and integration tests.

## 10. Gradle: Checking Resolved Dependencies

Useful commands:

~~~bash
# List runtime dependencies
./gradlew dependencies --configuration runtimeClasspath

# List compile dependencies
./gradlew dependencies --configuration compileClasspath

# Explain why a module version was chosen
./gradlew dependencyInsight --dependency spring-core --configuration runtimeClasspath

# Inspect Web Flow
./gradlew dependencyInsight --dependency spring-webflow --configuration runtimeClasspath

# Run tests
./gradlew clean test
~~~

On Windows, use `gradlew.bat` instead of `./gradlew`.

### 10.1. Reading Resolution Output

Gradle may choose a version via conflict resolution or constraints. `dependencyInsight` shows:

- Which modules requested the dependency.
- Why a version was selected.
- Whether constraints/platforms applied.
- Whether any version was substituted.

If the selected version is incompatible with Web Flow, adjust constraints/BOMs or source dependencies; do not conclude the app is safe simply because Gradle picked a version.

### 10.2. Inspecting the WAR Artifact

If the app packages as a WAR:

~~~bash
./gradlew war
~~~

Then inspect `WEB-INF/lib` contents to confirm:

- Spring Web Flow and required runtime dependencies are present.
- Container-provided Servlet API is not accidentally packaged.
- Test dependencies are absent from the WAR.
- Two versions of a Spring module are not packaged side by side.

Exact filenames and output WAR locations depend on project configuration.

## 11. Spring Web Flow in a Spring MVC Project

Applications using Spring MVC typically require these runtime components:

~~~text
DispatcherServlet
  -> FlowHandlerMapping
  -> FlowHandlerAdapter
  -> FlowExecutor
  -> FlowRegistry
  -> FlowDefinition
~~~

Exact classes/namespace configurations depend on version. The objectives are:

1. Register flow definitions in the registry.
2. Configure required flow builder services.
3. Create `FlowExecutor` to start/resume executions.
4. Register `FlowHandlerMapping` and `FlowHandlerAdapter` in the right MVC context.
5. Configure the view resolver and corresponding views.
6. Integrate Spring Security if needed.

**Maven/Gradle only puts classes onto the classpath.** Without the beans and mappings above, requests may hit ordinary controllers or return 404/500.

### 11.1. Do Not Assume Dependencies Auto-Create Flows

Declaring `org.springframework.webflow:spring-webflow` does not automatically scan every `*-flow.xml` file in the project and expose URLs for them. The application must configure the registry, executor, and MVC integration according to Web Flow documentation.

### 11.2. Resource Structure Does Not Determine Dependencies

A flow may live at:

~~~text
src/main/resources/flows/booking/booking-flow.xml
~~~

yet placing a file on the classpath does not mean the flow is registered. The registry must be configured with the right location and flow ID.

## 12. Projects Using Spring Boot

Spring Boot provides dependency management and auto-configuration for many modules. With Spring Web Flow, however, you must verify the exact integration in use.

Checklist:

- Is the Boot version compatible with the Spring Framework line required by SWF?
- Is the Web Flow artifact version supported with the JDK and servlet namespace?
- Does a truly compatible starter exist, and who publishes it?
- Are `FlowRegistry`/`FlowExecutor` auto-configured, or must beans be created manually?
- Are `FlowHandlerMapping`/`Adapter` registered in the right order with MVC?
- Are Flow XML files and view resources packaged into the artifact?

Do not add an unverified starter just to avoid manual configuration. A third-party starter may manage versions or configure beans under its own assumptions.

### 12.1. Do Not Mix Spring Boot BOM with Arbitrary BOMs

If Boot already manages Spring Framework/Security versions, prefer the dependency management the project already uses. Importing a separate Spring Framework BOM can override Boot-selected versions and produce an unsupported stack.

If an override is necessary, justify it, verify compatibility, and run full application integration tests.

## 13. Spring Security Is an Optional Dependency Based on Need

Not every flow needs Spring Security. If the app needs authentication/authorization, declare only the Security modules actually used, such as web/security config and test support.

Dependency snippet illustrating structure only:

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-config</artifactId>
</dependency>
~~~

Versions must be managed consistently per the chosen Spring Security baseline. An app may need extra modules depending on authentication providers, OAuth2, or tests; do not declare all of Spring Security just because a flow has a `<secured>` element.

### 13.1. Dependencies Do Not Enable Security

Adding `spring-security-web` and `spring-security-config` does not automatically create:

- The security filter chain.
- Authentication providers.
- Login page.
- CSRF policy.
- Method security.
- `SecurityFlowExecutionListener`.

These components must be configured. If a Web Flow listener is used, it must also be registered on `FlowExecutor` via a compatible mechanism.

## 14. Dependencies for Tests and Integration Tests

A Web Flow project needs multiple test layers:

| Test type | Typical dependencies |
| --- | --- |
| Unit tests for services/actions | JUnit or the project's chosen test framework |
| Spring context tests | `spring-test` |
| Spring MVC tests | `spring-test` and an appropriate test framework |
| Security tests | `spring-security-test` if using Spring Security |
| Database integration tests | Driver/test database environment per project |
| View/template tests | View engine libraries and matching test support if needed |

Do not place test dependencies into runtime. Maven uses `test` scope; Gradle uses `testImplementation` or appropriate test configurations.

### 14.1. Test Dependencies Do Not Replace Runtime Verification

Tests can boot a Spring context without packaging a WAR like production. Artifact checks are still needed:

- Build the WAR/JAR.
- Inspect runtime dependencies.
- Start the application in an equivalent container/environment.
- Open a sample flow.
- Send events across multiple requests.
- Verify sessions, views, binding, and services.

## 15. Diagnosing Common Dependency Errors

| Symptom | Common cause | Where to check |
| --- | --- | --- |
| `ClassNotFoundException` | Missing runtime artifact or wrong scope | Dependency tree and WAR contents |
| `NoClassDefFoundError` | Class available at compile time but missing at runtime | Runtime classpath, packaging |
| `NoSuchMethodError` | Incompatible API version | Align Spring Framework/SWF/Security |
| `NoSuchBeanDefinitionException` | Missing bean configuration, not necessarily missing dependency | `ApplicationContext` and bean registration |
| `No flow found with id ...` | `FlowRegistry` did not load flow or wrong ID | Registry location / flow ID |
| HTTP 404 for flow | Incorrect MVC mapping/handler | `FlowHandlerMapping`/Adapter |
| `javax.servlet`/`jakarta.servlet` error | Incompatible namespace/container | JDK/framework/container baseline |
| Tests pass but WAR fails | Scope or packaging differs from test classpath | Inspect WAR, run integration |
| Version downgraded | BOM/constraint/transitive conflict | `dependency:tree` or `dependencyInsight` |

### 15.1. `NoSuchBeanDefinitionException` Is Not Necessarily a Maven Error

For example, bean `flowExecutor` does not exist. The dependency may be present while configuration omits declaring the executor or the context fails to load the config file. Do not add `spring-webflow` repeatedly to fix missing-bean errors.

### 15.2. `No flow found` Is Not a Missing Class

If the engine is running yet cannot find a flow ID, check:

- Flow ID in the registry.
- Flow definition location.
- Resource loader patterns.
- Registry configuration.
- Flow ID requested by the URL/handler.

The dependency tree cannot verify any of these.

## 16. Practice: Verifying Dependencies End-to-End

For a Maven application:

1. Add the chosen `spring-webflow` version.
2. Align Spring Framework using an appropriate BOM/dependency management.
3. Add `spring-webmvc` if the app uses MVC.
4. Add Servlet API with appropriate scope if needed for WAR compilation.
5. Add test dependencies.
6. Run `dependency:tree` and verify versions.
7. Build and run tests.
8. Package the WAR and inspect `WEB-INF/lib`.
9. Start in a compatible servlet container.
10. Test a flow from start to end across multiple requests.

With Gradle, the steps are analogous:

1. Add dependencies in `dependencies`.
2. Import platform/BOM if needed.
3. Choose `implementation`, `compileOnly`/`providedCompile`, and `testImplementation` appropriately.
4. Run `dependencies` and `dependencyInsight`.
5. Run tests.
6. Build the WAR and inspect contents.
7. Run integration tests through `FlowExecutor`/MVC.

### 16.1. A Minimal Flow Example to Verify Runtime

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="start">

    <view-state id="start" view="demo/start">
        <transition on="next" to="finish"/>
    </view-state>

    <end-state id="finish" view="demo/finish"/>
</flow>
~~~

This is a minimal flow definition example. To run it, you still need a registry, executor, MVC handler, `demo/start` and `demo/finish` views, and a compatible servlet environment.

### 16.2. Verify Behavior, Not Just Startup

An integration test should prove:

- The flow ID resolves.
- The first request initializes the execution.
- Event `next` resumes the right execution.
- Transition reaches `end-state`.
- Views resolve.
- No class/method incompatibilities arise during execution.

That confirms dependencies and runtime configuration cooperate in a real scenario.

## 17. Managing Dependencies Across Environments and Deployment

Do not allow different dependency sets on different developer machines without control. Use explicit dependency management and lockfiles/verification suitable for your build tool and CI.

Principles:

- Production dependency versions are pinned or centrally managed.
- Never use dynamic versions like `2.+` for critical dependencies in production builds.
- CI must run on the declared JDK baseline.
- Built artifacts are checked for dependencies and packaging.
- Changing the Web Flow version requires running full-flow integration tests.
- Security updates are evaluated alongside compatibility rather than bumping one module in isolation.
- Internal repositories/proxies must mirror artifacts and metadata accurately.

### 17.1. Maven Enforcer and Gradle Dependency Locking

Maven can use Enforcer to validate Java/Maven versions, dependency convergence, and internal rules. Gradle can use dependency locking to record resolved versions.

These mechanisms make builds more reproducible, yet do not prove API compatibility by themselves. Runtime tests remain necessary.

### 17.2. Never Put Sensitive Information in Build Files

Dependency repositories may require credentials. Never commit passwords/tokens into `pom.xml`, `settings.gradle`, or `gradle.properties` in the repository. Use a secret manager, environment variables, or appropriate CI configuration.

## 18. Practice Lab: Adding Spring Web Flow to a Booking Application

An existing project uses Spring MVC and deploys as a WAR. The team wants to add a multi-step booking flow with test support.

**Requirements:**

1. Identify current JDK, Spring Framework, Spring Security (if any), Servlet API, and container.
2. Select a compatible Spring Web Flow version; document the rationale and version source.
3. Add `org.springframework.webflow:spring-webflow` in Maven or Gradle.
4. Manage Spring Framework versions consistently via BOM/platform or the project's existing mechanism.
5. Declare `spring-webmvc` directly if code uses MVC APIs.
6. Select the Servlet API with the right namespace and scope for the WAR; do not package the container's API into the WAR.
7. Add `spring-test` and Security test support if the app uses Security.
8. Run `dependency:tree`/`dependencyInsight` and explain each major dependency.
9. Inspect the WAR artifact to catch duplicate Spring modules or test dependencies.
10. Configure `FlowRegistry`, `FlowExecutor`, and Spring MVC integration.
11. Create a minimal `start → finish` flow and test across two requests.
12. Write an integration test proving dependencies, wiring, and views all work.

**Result tracking table:**

| Item | Project value |
| --- | --- |
| Build tool | Maven / Gradle |
| JDK | Selected version |
| Spring Framework | Version/BOM |
| Spring Web Flow | Artifact + version |
| Spring Security | Version or unused |
| Servlet namespace | `javax` / `jakarta` |
| Container | Name and version |
| WAR/JAR | Artifact type |
| Dependency conflict | Tree/insight result |
| Flow integration test | Pass/Fail |

**Acceptance criteria:** dependencies resolve consistently, no Spring module has an unintended version mismatch, the Servlet API matches the container, the WAR contains no test libraries or mis-scoped Servlet API, `FlowExecutor` starts, and the sample flow progresses through its states.

## 19. Summary and Self-Check Questions

To use Spring Web Flow, a project typically declares `org.springframework.webflow:spring-webflow` in Maven or Gradle. Version selection must rely on a **compatible combination** of Spring Framework, Spring Security, JDK, Servlet API, and container. Use a BOM/platform to align modules within its scope; manage the Web Flow version explicitly if the BOM does not include that artifact.

Scopes must be right: application dependencies at runtime, container-supplied Servlet API normally excluded from WAR packaging, and test dependencies restricted to the test classpath. `dependency:tree` and `dependencyInsight` show resolved versions, yet **do not prove flows are configured at runtime**. Running flows requires `FlowRegistry`, `FlowExecutor`, MVC integration, views, and the associated beans.

**Self-check questions:**

1. Which `groupId` and `artifactId` make up the Maven coordinates of Spring Web Flow?
2. Why shouldn't `2.5.1.RELEASE` in examples be assumed as the default version for every project?
3. How does BOM version management differ from adding a dependency directly?
4. Why doesn't the Spring Framework BOM automatically manage Spring Web Flow?
5. When should `spring-webmvc` be declared directly?
6. Why does the Servlet API in a WAR usually use `provided` scope or equivalent configuration?
7. How does the difference between `javax.servlet` and `jakarta.servlet` affect dependencies?
8. Which issues do `dependency:tree` and `dependencyInsight` help diagnose?
9. Why can having `spring-webflow` on the classpath still yield HTTP 404 or a flow-not-found error?
10. Which integration tests are needed to prove dependencies, `FlowExecutor`, and Spring MVC work together?
