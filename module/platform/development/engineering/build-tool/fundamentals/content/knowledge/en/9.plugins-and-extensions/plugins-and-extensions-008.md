# Boundaries Between Build Logic, Utility Scripts, and Application Business Logic

A Java repository typically contains multiple kinds of code serving different times and purposes. There is code configuring how the project is compiled and packaged; scripts helping developers or CI execute repetitive operations; and code implementing business logic when the application runs. All three groups may coexist in the same repository, yet they have different lifecycles, execution environments, consumers, and testing requirements.

Defining clear boundaries prevents build scripts from turning into a second application, avoids embedding business logic inside Gradle plugins, and allows automation tools to be reused without making the application depend on the build environment.

## 1. Three Logic Groups Serving Three Different Purposes

Start by asking: **does this code exist to produce the software, assist the developer, or execute the software's features?**

| Group | Primary Goal | Execution Time | Consuming User or System |
|---|---|---|---|
| Build logic | Configures and orchestrates building, verifying, and packaging the product | When Gradle configures or executes the build | Gradle, plugins, tasks, and CI |
| Utility scripts | Assists development workflows, repository management, or tool orchestration | When a user or pipeline invokes the script | Developers, maintainers, CI |
| Application business logic | Implements rules and features delivered by the product | When the application or service runs | End users, API clients, business systems |

The three groups can coordinate in a single flow:

~~~text
Developer / CI
        |
        +----------------------+
        |                      |
        v                      v
Utility scripts           Gradle Wrapper
        |                      |
        |                      v
        |                Build logic
        |                - plugins
        |                - tasks
        |                - dependencies
        |                - packaging
        |                      |
        +----------------------+
                               |
                               v
                         Application artifact
                               |
                               v
                         Application runs
                               |
                               v
                   Application business logic
~~~

A utility script can invoke Gradle; Gradle builds the artifact; the artifact is deployed and executes business logic. That relationship does not mean all three groups should be written in the same language, module, or process.

### Build Logic Answers Questions About Producing Software

Examples:

- Which plugins does the project need?
- Which JDK/toolchain is used to compile?
- Which dependencies are needed on the compile classpath or runtime classpath?
- Which task runs before which task?
- How are JAR, WAR, ZIP, or documentation artifacts created?
- Under what conditions does a task re-run or pull outputs from cache?
- How are structure, quality, or artifacts validated prior to publishing?

These questions belong to the build system because they describe how the product is built and verified.

### Utility Scripts Answer Questions About Operations Around the Repository

Examples:

- How do you verify a machine has the right tools installed before running a build?
- How do you prepare a working directory or generate sample data?
- How do you invoke multiple commands in a CI sequence?
- How do you package, rename, or collect artifacts after an operation?
- How do you help maintainers perform repository administration tasks?

Utility scripts can invoke Gradle, Git, Docker, or other tools. They act as an external orchestration layer and usually do not need to become part of the application.

### Application Business Logic Answers Questions About Product Behavior

Examples:

- Is a customer eligible for a discount?
- What state does an order transition to after payment?
- Which resources is a user authorized to access?
- How are fees, limits, or reward points calculated?
- What result should an API return when a business condition occurs?

These rules belong to the application because they determine product behavior at runtime. They must be verified with business tests and can be invoked from various interfaces or adapters.

## 2. What Does Build Logic Consist Of?

In Gradle, build logic typically appears across these layers:

- **Settings script**: defines build structure, participating projects, and included builds.
- **Build script**: applies plugins, configures dependencies, tasks, and project conventions.
- **Plugin**: packages capabilities or conventions to apply to one or more projects.
- **Task type**: describes a kind of work with inputs, outputs, and actions.
- **Task configuration**: supplies concrete values for tasks in a project.
- **Build conventions**: standard settings such as Java toolchain, tests, compiler options, or packaging rules.

For example, a Java project might configure:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.test {
    useJUnitPlatform()
}
~~~

This snippet specifies how the build compiles and tests the project. It does not define how the application calculates product prices or processes orders.

A task can generate data used by the application, such as generating source code, copying resources, or writing metadata files. That remains build logic if the work serves artifact creation and runs before or during the build. Distinguish **data generated at build time** from **business rules executed at application runtime**.

### Build Scripts Are for Configuration, Not Every Algorithm

A build script may use expressions and conditional logic to select configuration. However, once a script accumulates helper functions, network calls, arbitrary file operations, or hard-to-test rules, it becomes difficult to maintain.

For example, the following configuration fits a build script's role:

~~~groovy
tasks.named('test') {
    maxParallelForks = 2
}
~~~

Conversely, putting full data-analysis algorithms, calls to multiple remote services, and processing thousands of records directly inside `build.gradle` turns project configuration into a large program. When such work is part of the build, encapsulate it in a task type or plugin; if it merely orchestrates tools outside the repository, consider a utility script.

### Distinguishing the Configuration Phase from Task Execution

Gradle evaluates settings and build scripts to configure projects and build the task graph. Only afterward do task actions execute. Therefore:

- Declaring plugins, dependencies, and tasks belongs to build configuration logic.
- Declaring inputs/outputs and task conditions belongs to task configuration.
- Reading inputs, processing, and writing outputs belong inside task actions.
- Operations unrelated to tasks placed directly at the top level of a build script may run during the configuration phase, even when the relevant task is not requested.

For instance, reading files or spawning a process directly during configuration forces every Gradle invocation to run that operation. If work only needs to run when a task is requested, place it inside a task action and declare proper inputs and outputs.

## 3. Utility Scripts Are an External Support Layer

Utility scripts are usually shell scripts, PowerShell scripts, Python scripts, or small programs serving developers and CI. They can coordinate multiple tools without pulling everything into Gradle.

For example, an environment-checking script run prior to a build:

~~~powershell
$ErrorActionPreference = 'Stop'

if (-not $env:JAVA_HOME) {
    throw 'JAVA_HOME is not configured.'
}

$javaCommand = Get-Command java -ErrorAction SilentlyContinue
if (-not $javaCommand) {
    throw 'Java executable was not found on PATH.'
}

java -version
.\gradlew.bat --version
.\gradlew.bat build
~~~

This script checks a basic environment precondition, prints Java/Gradle versions, and invokes the build. It should never contain order-pricing logic or product user authorization checks.

Utility scripts are appropriate when:

- The work depends on a shell or operating system tools.
- Multiple repositories or independent tools must be orchestrated.
- The work supports maintainer tasks, bootstrapping, or CI operations.
- Gradle does not need to manage each step as a task with inputs/outputs.
- The work is simple and does not need reuse as a build capability.

However, if a script performs a core build step, consider moving that step into a Gradle task. Once a task is part of the graph, Gradle understands dependencies, ordering, inputs/outputs, up-to-date status, and the build cache.

### Utility Scripts and Gradle Tasks Can Invoke One Another

A script can invoke Gradle:

~~~shell
./gradlew clean build
~~~

A Gradle task can also invoke an external tool via APIs like `Exec` if that tool is an intentional part of the build step. The deciding factor is not the language used, but **who owns the work and at what level it must be managed**.

If the pipeline needs to see the work as a node in the task graph with explicit dependencies and managed outputs, a Gradle task is usually right. If it only prepares an environment, selects a runner, checks out a repository, or coordinates multiple external systems, a script or CI workflow may be the right orchestration layer.

### Scripts Are Not Automatically Portable

A utility script can depend on:

- Specific shells, such as Bash or PowerShell.
- Tools installed on the machine, such as `git`, `docker`, `curl`, or `tar`.
- Execution permissions, directory write permissions, and current working directory.
- Environment variables, proxies, credentials, and network settings.
- Path handling, separators, encoding, and line endings.

If a repository supports multiple operating systems, explicitly document which shells each script supports and provide matching entry points. Do not assume a `.sh` file runs directly in PowerShell or that every runner pre-installs the exact same tools.

## 4. Application Business Logic Belongs in Runtime Source Code

Business logic typically lives inside the source sets of an application or library, for example:

~~~text
src/
  main/
    java/
      com/example/orders/
        domain/
        application/
        infrastructure/
        web/
    resources/
  test/
    java/
~~~

Package names and layering depend on application architecture. What matters is that business logic lives in components compiled into the application/library and executed at runtime to handle requests.

For example, a pricing service:

~~~java
public final class PriceCalculator {
    public Money calculate(Order order, Customer customer) {
        if (customer.isEligibleForDiscount()) {
            return order.total().multiply(0.9);
        }
        return order.total();
    }
}
~~~

This is a conceptual example; `Money`, `Order`, and `Customer` are assumed to be application types. The discount rule is business logic because it determines the product's outcome when processing an order.

Putting this rule inside a Gradle plugin would force the application to depend on build tooling to perform behavior needed in production. That inverts the dependency direction and makes business logic difficult to use outside the build.

### Signs Logic Belongs to the Application

Logic typically belongs to runtime if:

- It determines business outcomes returned to users or APIs.
- It requires transaction, user, order, or business-domain state.
- It must run upon application requests, messages, schedules, or events.
- It deploys with the application and follows the application's release lifecycle.
- It must be testable independently of Gradle or CI.
- It can be invoked from multiple adapters, such as a REST API, message consumer, or batch endpoint.

The build compiles and verifies business code, but it should never own those business policies.

## 5. Dependency and Classpath Boundaries

One way to verify boundaries is to examine which component depends on which.

~~~text
              Build system
       (Gradle scripts / plugins)
                  |
                  | builds
                  v
          Application artifact
                  |
                  v
          Application runtime
       (domain / use cases / adapters)

Utility scripts ---> invoke Gradle / Git / Docker / CI tools
~~~

The build system can read project metadata, configure dependencies, and produce artifacts. The application should not need Gradle APIs to execute business logic at runtime.

Examples of dependency groups:

| Dependency | Typical Usage Location | Reason |
|---|---|---|
| Gradle API | Plugins or build logic | Registering/configuring tasks, accessing the build model |
| Gradle TestKit | Plugin/task testing | Running sample builds and observing behavior |
| Java/Jakarta/Spring API | Application source code | Building runtime functionality |
| JUnit or test frameworks | Application or build logic tests | Testing respective behavior |
| CLI tools | Utility scripts or process-invoking tasks | Performing operations outside the JVM |

If an application class imports `org.gradle.api.*` just to process business logic, that usually indicates an inverted dependency. If a plugin needs to import application runtime classes to compute a business rule, consider moving the rule back to an application module or a suitable standalone domain library.

### Do Not Confuse Build-Time Dependencies with Runtime Dependencies

A library may be required to run a Gradle plugin yet unneeded in the application artifact. Conversely, an application library may be needed at runtime yet should not be added to the build logic classpath simply because both live in the same repository.

Declare dependencies in the exact build or source set that owns them. This keeps classpaths clean and prevents accidentally bundling build tools into the product.

## 6. Where Should Build Logic Live in Gradle?

Gradle offers multiple ways to organize build logic. The choice depends on reuse level, project count, complexity, and testing needs.

### Project Build Scripts

Use `build.gradle` or `build.gradle.kts` for concise configuration tied directly to the project:

~~~groovy
plugins {
    id 'java'
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is the right place to apply plugins, declare dependencies, and configure existing tasks. If a build script accumulates many classes, algorithms, or logic duplicated across projects, extract those parts.

### Script Plugins

A script plugin is a script file applied from another build script. It can group shared configuration, though it remains a script evaluated in the build context.

Example:

~~~groovy
// gradle/common-java.gradle
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

Applying it:

~~~groovy
apply from: "$rootDir/gradle/common-java.gradle"
~~~

Script plugins fit splitting simple configurations. When you need clear APIs, type safety, versioning, isolated tests, or broad reuse, binary or convention plugins are usually the better direction.

### `buildSrc`

`buildSrc` is a special build automatically recognized by Gradle inside the root project. It can hold source code for custom tasks, plugins, and supporting build-logic libraries. Classes defined there become available to the main build's scripts.

Typical structure:

~~~text
buildSrc/
  build.gradle
  src/
    main/
      groovy/
        ...
    test/
      groovy/
        ...
~~~

`buildSrc` is convenient when first extracting build logic out of scripts. However, changes in `buildSrc` can invalidate configuration/caching across the main build because this build logic is built as a tightly coupled piece. For large builds or when clear module boundaries are needed, a dedicated included build for build logic is usually easier to manage.

### Included Builds for Build Logic

An included build can package convention plugins and custom tasks. For example, a repository structured as:

~~~text
repository/
  settings.gradle
  build.gradle
  build-logic/
    settings.gradle
    build.gradle
    src/
      main/
        groovy/
          ...
      test/
        groovy/
          ...
  app/
    build.gradle
~~~

Root settings can connect the included build:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}
~~~

Inside the included build, shared plugins can be defined. Exact structure and declarations depend on whether convention plugins are written in Groovy or Kotlin DSL.

Included builds give build logic its own structure and dependencies, allowing more independent testing and development. They also establish a clean boundary between project configuration and plugin implementation.

### Init Scripts

An init script is a Gradle script applied for a single run or a user environment, typically to configure shared behavior outside the repository, such as internal organizational settings or build observability.

Init scripts are usually not the right place to store mandatory project build rules, because someone cloning the repository may not have that init script on their machine. If a build needs a configuration to produce artifacts properly, that configuration should be version-controlled in the repository or managed through explicit dependencies/plugins.

## 7. When Should You Use a Custom Task or Plugin?

Not every piece of code in a build script needs to become a plugin. Pick the appropriate organizational level.

| Need | Usually Appropriate Organization |
|---|---|
| Configuring a few properties of an existing task | Build script |
| Sharing a few configuration lines across some projects | Convention or script plugin depending on complexity |
| A new build step with concrete inputs/outputs | Custom task |
| Reusing tasks and conventions across multiple projects | Convention/binary plugin |
| Large build logic with dedicated tests and dependencies | Included build for build logic |
| Personal settings or external environment policies | Init script or environment configuration |
| Orchestrating checkouts, tool installs, and multiple CI services | CI workflow or utility script |
| Order processing, pricing, or user authorization rules | Application business module |

### Example: Convention Plugin

Suppose multiple Java projects in a repository share these rules:

- Use Java toolchain 21.
- Compile with UTF-8.
- Run tests with JUnit Platform.
- Enable specific compiler warnings.

This is a repeated build convention. It can be packaged in a plugin, such as one with ID `example.java-conventions`. Projects simply apply the plugin:

~~~groovy
plugins {
    id 'example.java-conventions'
}
~~~

This way, each project avoids copying the same configuration block. The plugin owns the build conventions; projects simply opt in to those conventions.

### Example: Custom Task

Suppose a build needs to generate a version file from source tree metadata. This is build work with identifiable inputs and outputs, suitable for packaging as a `GenerateVersionFile` task type. The task takes metadata as input, writes a file in `build/generated/` as output, and is wired into tasks needing that file.

The task should declare input/output properties using Gradle managed properties and corresponding annotations. Avoid reading hidden environment variables or accessing the network without declaring them as inputs if those values affect the output.

### Example: Business Logic Is Not a Custom Task

Suppose the application calculates shipping fees based on region, weight, and customer tier. This rule is invoked while processing orders, so it belongs in a business module with unit tests. Gradle simply compiles, tests, and packages that module.

Do not create a `calculateShippingFee` task for the application to call at runtime. Tasks belong to the build lifecycle; they are not runtime business APIs.

## 8. Designing Custom Tasks with Clear Boundaries

A well-designed custom task clearly expresses:

1. **Purpose**: what output or check does the task produce?
2. **Inputs**: which data affects the outcome?
3. **Outputs**: which files or states does the task produce?
4. **Dependencies**: which other outputs or tasks does it require?
5. **Execution**: what work does the action perform?
6. **Environment**: which tools, network access, or environment variables does the task need?
7. **Failure behavior**: which errors should fail the task and with what messages?

For example, a metadata validation task:

~~~groovy
abstract class ValidateModuleMetadata extends DefaultTask {
    @InputFile
    abstract RegularFileProperty getMetadataFile()

    @TaskAction
    void validateMetadata() {
        def file = metadataFile.get().asFile
        if (!file.isFile()) {
            throw new GradleException("Metadata file does not exist: " + file)
        }

        if (file.length() == 0) {
            throw new GradleException("Metadata file is empty: " + file)
        }
    }
}
~~~

This task checks technical preconditions of a metadata file during the build. It should not decide a business policy such as which customers are allowed to buy a product.

In practice, ensure required input properties are configured, error messages are helpful, and the task never modifies source files. If a task only validates inputs, it may not need to declare outputs. If a task generates reports, declare the corresponding output file or directory.

### Keep Actions Independent of the Project Model

In modern task design, pass needed data into task properties and use Gradle-managed types. Actions focus on processing configured properties.

Avoid letting actions arbitrarily access `Project`, `Settings`, or other Gradle model objects. Doing so makes tasks harder to test, harder to cache, and incompatible with the configuration cache.

Task actions should also limit side effects outside declared outputs. If a task arbitrarily writes into the source tree, calls remote services, or edits files outside the build directory, Gradle struggles to track outputs and decide when outputs can be reused.

### Do Not Let Plugins Own Project Data

Plugins should provide capabilities and conventions; projects supply configuration values. For example, a plugin can create a metadata validation task, while file paths, versions, or check modes should be configured via appropriate extensions or task properties.

Avoid hardcoding personal machine paths, usernames, absolute directories, or credentials inside plugins. That makes plugins hard to reuse in other projects and causes failures on CI.

## 9. Testing Each Logic Group at the Right Layer

Code boundaries should also be reflected in testing strategy.

| Group | Appropriate Test Type | What to Verify |
|---|---|---|
| Build logic | Unit tests for pure classes; Gradle TestKit for plugins/tasks | Plugin applies, tasks created properly, inputs/outputs and build results correct |
| Utility scripts | Function/script tests or integration tests on supported environments | Exit codes, error messages, generated files, argument and environment handling |
| Application business logic | Domain/use case unit tests, adapter integration tests | Business rules and runtime outcomes across scenarios |

### Testing Plugins and Tasks with Gradle TestKit

Gradle TestKit lets you test plugins by creating a sample project, applying the plugin, and running test builds. Tests can verify:

- The plugin applies successfully.
- Expected tasks exist.
- Tasks receive the right configuration.
- Builds succeed or fail under specified conditions.
- Outputs are generated accurately.
- Tasks hit up-to-date or cached states when appropriate.

Conceptual test example:

~~~java
BuildResult result = GradleRunner.create()
    .withProjectDir(testProjectDir)
    .withArguments("generateGreeting")
    .withPluginClasspath()
    .build();

assertTrue(result.getOutput().contains("BUILD SUCCESSFUL"));
~~~

This snippet illustrates using Gradle TestKit in plugin tests; you must prepare the test project and plugin classpath according to your module structure. TestKit verifies plugin behavior through an actual Gradle build rather than just calling a Java method directly.

### Testing Business Logic Independently

For example, `PriceCalculatorTest` should test discount cases, ineligible customers, zero totals, and related boundaries. Tests do not need to launch a Gradle plugin to invoke pricing logic. Gradle is merely the tool running those tests.

This independence ensures business logic can be tested from an IDE, Maven, or another build system if the project changes build tools.

### Testing Utility Scripts

Scripts should be tested for both success and failure paths: missing executables, missing environment variables, invalid arguments, denied write permissions, or subcommands returning non-zero exit codes. For orchestration scripts, verify that child command failures propagate upward and the pipeline never reports false success.

## 10. Managing Configuration and Secrets in the Right Place

Configuration values appear at both build time and runtime, with distinct meanings.

| Value | Appropriate Management Location |
|---|---|
| Gradle Wrapper version | Repository |
| Java toolchain for compile/test | Repository build logic |
| Compiler and test rules | Build script or convention plugin |
| Runner-specific tool paths | CI configuration or environment |
| Private repository access tokens | Secret store/credential store |
| Application database URL | Runtime configuration |
| Database password | Secret manager or runtime environment secret mechanism |
| Discount rates or business policies | Business model/rules with controlled config sources |

Some tasks may need credentials to publish artifacts. Those credentials serve build/publish steps and should come from a secret store or Gradle credential mechanism, never written into scripts or logs.

The runtime application may need different credentials, such as database connection details. Avoid baking runtime secrets into artifacts during the build. Artifacts should receive runtime configuration and secrets from the deployment environment.

If a value affects a task's output, model it as an input appropriately. If the value is a secret, never include sensitive content in logs, task paths, artifact names, or public cache keys. Choose appropriate caching policies for tasks handling sensitive data.

## 11. Warning Signs That Boundaries Are Misplaced

Common symptoms indicating logic is sitting in the wrong place:

| Symptom | Potential Problem | How to Reorganize |
|---|---|---|
| `build.gradle` contains hundreds of lines of algorithms and file operations | Build script is hard to read and configuration causes side effects | Extract into task types or plugins |
| Multiple projects copy identical configuration | Build conventions are scattered | Create convention plugins |
| Gradle plugin contains pricing or user permission logic | Build tooling owns runtime business logic | Move logic into domain/application modules |
| Application imports Gradle API to run business logic | Runtime depends on build system | Remove build dependencies from application classpath |
| Utility scripts duplicate the same command blocks everywhere | Hard to edit and synchronize | Create shared scripts or suitable tasks/plugins |
| Task silently edits source files or makes hidden network calls | Unclear inputs/outputs and side effects | Declare inputs/outputs, clarify dependencies and environment |
| Init script contains mandatory project configuration | Build depends on user machine state | Move mandatory config into the repository |
| Task uses runtime application credentials | Mixing build and operational responsibilities | Separate secrets by environment and purpose |

Having many lines in a build script does not automatically demand creating a plugin. The goal is choosing boundaries that make it obvious where work belongs, where it can be tested, and who owns its lifecycle.

## 12. Comprehensive Example: From Source Code to Running Application

Suppose an ordering service needs to be built, verified, and deployed.

### Illustrative Layout

~~~text
order-service/
  settings.gradle
  build.gradle
  build-logic/
    ...
  scripts/
    check-environment.ps1
    package-release.ps1
  src/
    main/
      java/
        com/example/order/
          domain/
          application/
          infrastructure/
          web/
    test/
      java/
~~~

In this layout:

- `build.gradle` applies plugins and configures the project.
- `build-logic/` can be an included build containing shared convention plugins and task types.
- `scripts/` holds scripts supporting environment checks or release orchestration.
- `src/main/java/` holds application source code, including order business logic.
- `src/test/java/` holds application tests.

Directory names are only meaningful when settings/build scripts actually connect the included build and plugins are configured. A directory named `build-logic` does not automatically become a Gradle included build on its own.

### Execution Flow

1. CI provisions a runner and checks out source code.
2. Utility scripts may check tools or prepare the environment.
3. The Gradle Wrapper launches Gradle.
4. Convention plugins configure the Java toolchain, compiler, and tests.
5. Tasks compile source code and run tests.
6. Packaging tasks produce artifacts.
7. Scripts or CI workflows archive artifacts and perform deployment steps under granted permissions.
8. The application starts at runtime, reads environment configuration, and executes order business logic.

The build can verify that configuration files exist or artifacts have valid structure. Application business logic determines whether an order is valid, what its total is, or which state transitions are allowed.

### When Requirements Change

- Changing Java version for compilation: update toolchain/build conventions.
- Adding a metadata file generation task: update custom task/plugin.
- Changing CI environment checks: update scripts or workflows.
- Changing order total calculation rules: update business code and application tests.
- Rotating production database secrets: update runtime environment configuration/secrets.

Categorizing by purpose identifies the exact module to update and limits blast radius.

## 13. How to Decide Where to Place a Piece of Logic

When unsure which group a piece of logic belongs to, ask in order:

1. **Does it determine product behavior at runtime?** If yes, it is usually application business logic.
2. **Does it build, verify, or package artifacts?** If yes, it is usually build logic.
3. **Does it orchestrate tools or manipulate the repository/environment outside the build?** If yes, a utility script or CI workflow usually fits.
4. **Do multiple projects need the same build conventions?** Consider a convention plugin.
5. **Does the work have explicit inputs/outputs and belong in the task graph?** Consider a custom task.
6. **Can pure logic be used independently of Gradle?** If yes, keep it in a suitable standalone library or module and have build logic call it via an API rather than forcing domain code to depend on Gradle.

Quick decision table:

| Question About the Code | Location to Consider |
|---|---|
| Does it make business decisions when requests/events arrive? | Application/domain code |
| Does it configure compilers, dependencies, or tasks? | Build script/convention plugin |
| Does it create or validate build outputs? | Custom task/task type |
| Does it repeat conventions across multiple projects? | Convention plugin |
| Does it prepare machines, invoke CLIs, or coordinate multiple systems? | Utility script/CI workflow |
| Is it personal configuration outside the repository? | Init script or user environment |

Some jobs sit near the boundary. For example, code generation may involve complex algorithms yet remains build logic if it transforms source-tree inputs into compiled outputs. Conversely, validating a business policy does not become build logic merely because developers want to run it before publishing. Look at purpose and execution time, not just complexity or programming language.

## 14. Common Misconceptions

| Common Misconception | Accurate Understanding |
|---|---|
| All code in a repository is application code | A repository can contain build logic, utility scripts, tests, documentation, and runtime code |
| Build scripts are where all automation should be written | Build scripts configure the build; complex build work belongs in tasks/plugins |
| Utility scripts and Gradle tasks are the same | Scripts orchestrate externally; tasks participate in the task graph with Gradle-managed inputs/outputs |
| Custom tasks are where business rules live | Tasks serve the build process; business logic belongs in application/domain code |
| Plugins must contain all project logic | Plugins should provide reusable capabilities and conventions; projects supply configuration |
| `build-logic/` is automatically recognized by Gradle | Included builds must be connected from settings; directory names alone do not create that link |
| `buildSrc` and included builds are always identical | Both can hold build logic, yet they have different integration mechanisms and build boundaries |
| All configuration belongs in init scripts | Configuration required to build the project correctly must be version-controlled with the project |
| The build cache can store any arbitrary task | Tasks must declare inputs/outputs and satisfy cacheability requirements |
| Secrets can be written into build scripts for convenience | Secrets should come from credential/secret stores scoped by environment and purpose |

Clean boundaries give each component one easily explainable responsibility: Gradle decides how the product is built; utility scripts help humans and pipelines interact with the environment; the application delivers the features the product promises. Placing logic in the right layer allows each part to be tested, modified, and reused according to its own lifecycle.
