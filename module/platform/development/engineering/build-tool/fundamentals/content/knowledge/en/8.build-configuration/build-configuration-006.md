# Parameterizing Configuration by Environment Without Duplicating Workflows

A Java project is commonly built and run across multiple environments: developer workstations, test environments, CI, staging, and production. Each environment may use different endpoints, artifact names, connection details, or options. Creating a separate set of scripts for each environment quickly causes the workflow to diverge: a compile step gets updated in one environment and forgotten in another, or one environment runs an extra check that the others omit.

**Configuration parameterization** is the practice of keeping a single shared build workflow while supplying different input values per environment. The build script defines the steps once; each run simply passes or reads the corresponding configuration values.

For example, the same build command can use `local` configuration on a personal machine and `ci` in a pipeline. The tasks remain `build`, `test`, and `package`; values such as environment name, endpoint, or check options are supplied externally.

## 1. Why Parameterize Configuration?

Suppose a project has four environments:

| Environment | Purpose | Values That May Differ |
|---|---|---|
| `local` | Developer runs on a personal machine | `localhost` endpoints, verbose logging, test data |
| `ci` | Automated build and testing | Strict checks enabled, mock endpoints, no manual interaction |
| `staging` | Pre-release verification | Staging endpoints, staging integration configuration |
| `production` | Serving real users | Production endpoints, credentials supplied by the deployment system |

An inflexible way to organize this is creating separate scripts:

```text
build-local.gradle
build-ci.gradle
build-staging.gradle
build-production.gradle
```

Each script gradually accumulates duplicate copies of the same workflow. Whenever a check is added or packaging changes, all copies must be updated and kept in sync.

A more maintainable approach is keeping one build script and passing configuration:

```text
                 targetEnvironment
                         |
             +-----------+-----------+
             |           |           |
           local         ci        staging
             |           |           |
             +-----------+-----------+
                         |
                 Same task graph
                         |
               compile -> test -> package
```

The build script can use a configuration value to pick an endpoint or check level. Tasks and execution order are still declared once.

## 2. Distinguishing Build Configuration from Runtime Configuration

Before parameterizing, determine whether a value belongs to the build process or to the application at runtime.

**Build configuration** controls how the build tool operates, for example:

- Version or path of a tool to use.
- Whether to enable a special verification step.
- Output artifact directory or name.
- Parameters for a code generator.
- Service endpoint that a build task needs to call.
- Credentials for publishing artifacts.

**Runtime configuration** controls application behavior after the JVM starts, for example:

- Database URL the application connects to.
- HTTP port.
- Application log level.
- Feature flags.
- Queue or service names the application uses.

The two categories can be related, but they should not be mixed indiscriminately. If the application can use the same JAR in staging and production, prefer supplying runtime configuration at deployment time instead of building two different JARs solely because an endpoint or password differs.

For example, a Spring Boot application can read `SPRING_DATASOURCE_URL` at runtime. That value does not necessarily need to be passed to Gradle. The build tool only needs to compile and package the application; the deployment system supplies the database endpoint to the JVM process.

Conversely, if a Gradle task needs an endpoint to download a schema before generating sources, that endpoint is a build task input and must be passed to the task in an observable, controllable, and verifiable way.

## 3. Parameterizing with Gradle Project Properties

Gradle supports project properties for passing configuration values into a build. You can declare a default value and allow the caller to override it with the `-P` option.

Example:

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

tasks.register('showBuildEnvironment') {
    inputs.property('targetEnvironment', targetEnvironment)

    doLast {
        println "Build environment: ${targetEnvironment.get()}"
    }
}
```

Where:

- `providers.gradleProperty('targetEnvironment')` creates a `Provider` reading the project property named `targetEnvironment`.
- `orElse('local')` supplies a default value when no property is passed.
- `inputs.property(...)` declares the value as a task input.
- `get()` retrieves the value when the task action executes.

Run with default:

```bash
./gradlew showBuildEnvironment
```

Run with staging environment:

```bash
./gradlew showBuildEnvironment -PtargetEnvironment=staging
```

On Windows PowerShell:

```powershell
.\gradlew.bat showBuildEnvironment -PtargetEnvironment=staging
```

The build script does not need a separate copy for staging. The caller simply changes the input value.

### 3.1. Using a Project Property Across Multiple Tasks

One property can be shared by multiple tasks in the same project. For instance, a generator and a metadata task might both need to know the target environment.

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

tasks.register('generateBuildMetadata') {
    inputs.property('targetEnvironment', targetEnvironment)

    doLast {
        def environment = targetEnvironment.get()
        println "Generating metadata for ${environment}"
    }
}

tasks.register('verifyBuildConfiguration') {
    inputs.property('targetEnvironment', targetEnvironment)

    doLast {
        println "Verifying ${targetEnvironment.get()} configuration"
    }
}
```

Both tasks consume the same configuration source, avoiding per-task variables or duplicating per-environment logic.

### 3.2. Storing Defaults in `gradle.properties`

Default project properties can be placed in `gradle.properties`:

```properties
targetEnvironment=local
```

Gradle can read `gradle.properties` from supported configuration locations, commonly the project root or Gradle User Home. The file at the project root is suitable for non-sensitive default configuration shareable in the repository.

When running:

```bash
./gradlew showBuildEnvironment -PtargetEnvironment=ci
```

the value passed on the command line is used for that run. You do not need to edit the default file to switch between environments.

Do not store passwords, tokens, or private keys in a committed `gradle.properties`. If secret values are needed, use a CI secret store or protected environment variables.

## 4. Reading Environment Variables with the Provider API

Some configuration is supplied by the operating system, container, or CI. Gradle can read it via `providers.environmentVariable(...)`.

Example:

```groovy
def deploymentRegion = providers.environmentVariable('DEPLOYMENT_REGION')
    .orElse('local')

tasks.register('showDeploymentRegion') {
    inputs.property('deploymentRegion', deploymentRegion)

    doLast {
        println "Deployment region: ${deploymentRegion.get()}"
    }
}
```

On Linux/macOS:

```bash
DEPLOYMENT_REGION=ap-southeast-1 ./gradlew showDeploymentRegion
```

On PowerShell:

```powershell
$env:DEPLOYMENT_REGION = 'ap-southeast-1'
.\gradlew.bat showDeploymentRegion
```

On Windows CMD:

```bat
set DEPLOYMENT_REGION=ap-southeast-1
gradlew.bat showDeploymentRegion
```

The environment variable is passed into the Gradle process. The build script uses the Provider API to read it when needed.

### 4.1. Project Properties and Environment Variables Are Different

| Source | How to Read in Gradle | Common Way to Pass | When to Use |
|---|---|---|---|
| Gradle project property | `providers.gradleProperty('name')` | `-Pname=value`, `gradle.properties`, or `ORG_GRADLE_PROJECT_name` | Project-defined build parameters |
| Environment variable | `providers.environmentVariable('NAME')` | Shell, CI, container, or OS | Values provided by the process environment |
| JVM system property | `providers.systemProperty('name')` | `-Dname=value` | Options for the JVM/Gradle process or related Java systems |

Do not choose a source merely for shorter syntax. Identify who owns the value and how deployment supplies it. Project properties are often convenient for build options; environment variables suit system- or CI-managed configuration; system properties should be used when a specific API or tool requires them.

Gradle also supports environment variables prefixed with `ORG_GRADLE_PROJECT_` to supply project properties. For example, `ORG_GRADLE_PROJECT_targetEnvironment=ci` can be read with `providers.gradleProperty('targetEnvironment')`. This is useful in CI when configuring project properties without placing values on the command line.

### 4.2. Avoid Arbitrary Environment Reads in Build Scripts

Legacy build scripts sometimes contain:

```groovy
def target = System.getenv('TARGET_ENVIRONMENT') ?: 'local'
```

This reads the environment variable directly during the configuration phase. In modern builds, prefer the Provider API:

```groovy
def target = providers.environmentVariable('TARGET_ENVIRONMENT')
    .orElse('local')
```

Providers defer value retrieval and integrate better with Gradle's lazy configuration model. When using a value as a task input, pass the provider into an input property so Gradle knows the task depends on that value.

## 5. Combining Defaults, Environment Selection, and Validation

A property can be mistyped, such as `stagin` instead of `staging`. If the build script silently accepts an invalid value, an artifact could be produced with unintended configuration.

Validate values before executing work that depends on them.

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

def allowedEnvironments = ['local', 'ci', 'staging', 'production']

tasks.register('validateTargetEnvironment') {
    inputs.property('targetEnvironment', targetEnvironment)

    doLast {
        def selected = targetEnvironment.get()

        if (!allowedEnvironments.contains(selected)) {
            throw new GradleException(
                "Unsupported targetEnvironment '${selected}'. " +
                "Allowed values: ${allowedEnvironments.join(', ')}"
            )
        }

        println "Using target environment: ${selected}"
    }
}
```

The task uses `GradleException` to fail the build with a clear message when the value is invalid. It can be wired to the task that requires validated configuration:

```groovy
tasks.named('build') {
    dependsOn(tasks.named('validateTargetEnvironment'))
}
```

If only one task needs that value, wire validation to that task instead of forcing unrelated tasks to run validation.

### 5.1. Mapping an Environment to Configuration

Instead of writing a separate build script branch per environment, map the environment name to a set of configuration values.

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

def environmentSettings = [
    local: [apiBaseUrl: 'http://localhost:8080'],
    ci: [apiBaseUrl: 'http://mock-service:8080'],
    staging: [apiBaseUrl: 'https://staging-api.example.test'],
    production: [apiBaseUrl: 'https://api.example.com']
]

def apiBaseUrl = targetEnvironment.map { name ->
    def settings = environmentSettings[name]
    if (settings == null) {
        throw new GradleException("Unknown targetEnvironment: ${name}")
    }
    settings.apiBaseUrl
}

tasks.register('showApiTarget') {
    inputs.property('targetEnvironment', targetEnvironment)
    inputs.property('apiBaseUrl', apiBaseUrl)

    doLast {
        println "Environment: ${targetEnvironment.get()}"
        println "API base URL: ${apiBaseUrl.get()}"
    }
}
```

Here, the task workflow does not change. Only the `apiBaseUrl` value is mapped from the environment name. The configuration table holds only non-sensitive values; credentials must come from a separate secret source.

For large projects, place the mapping in a convention plugin or shared configuration class. Avoid letting multiple modules define near-identical environment maps that can drift out of sync over time.

## 6. Using a Shared Task Graph Across Environments

The goal of parameterization is keeping a unified workflow. For example, the same `verifyDeploymentInputs` task can validate configuration for local, staging, or production:

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

tasks.register('verifyDeploymentInputs') {
    inputs.property('targetEnvironment', targetEnvironment)

    doLast {
        def environment = targetEnvironment.get()
        println "Verifying deployment inputs for ${environment}"
        // Check values appropriate for the selected environment.
    }
}

tasks.named('check') {
    dependsOn(tasks.named('verifyDeploymentInputs'))
}
```

The following commands use the same task and the same task graph:

```bash
./gradlew check -PtargetEnvironment=local
./gradlew check -PtargetEnvironment=ci
./gradlew check -PtargetEnvironment=staging
```

What differs is the configuration input. The task graph does not need to be duplicated into `checkLocal`, `checkCi`, and `checkStaging` when the underlying steps are essentially the same.

### 6.1. When Are Environment-Specific Conditionals Allowed?

Parameterization does not mean every environment must execute the exact same operations. For instance, only production might run an artifact signing step, or only CI might generate coverage reports. However, conditions should be explicit and centralized.

Example of a task enabled conditionally:

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

tasks.register('signReleaseArtifact') {
    onlyIf {
        targetEnvironment.get() == 'production'
    }

    doLast {
        println 'Signing release artifact'
    }
}
```

`onlyIf` decides whether the task action executes once the task is in the graph. It does not replace dependencies and does not guarantee that required inputs exist. For sensitive operations like signing or publishing, also validate credentials and release conditions.

If environments genuinely require different workflows, dedicated tasks can exist for those operations. Keep common steps in one place and branch only where substantive differences exist. Do not duplicate an entire build pipeline just because a few parameters differ.

## 7. Declaring Configuration as Task Inputs for Correct Builds

Gradle uses inputs and outputs to decide whether a task needs to re-run. If a task uses a property without declaring it as an input, Gradle may fail to detect that outputs must be regenerated when the value changes.

Example of a task generating an environment-specific metadata file:

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

def metadataFile = layout.buildDirectory.file('generated/build-info.txt')

tasks.register('generateBuildMetadata') {
    inputs.property('targetEnvironment', targetEnvironment)
    outputs.file(metadataFile)

    doLast {
        def output = metadataFile.get().asFile
        output.parentFile.mkdirs()
        output.text = "environment=${targetEnvironment.get()}\n"
    }
}
```

Run:

```bash
./gradlew generateBuildMetadata -PtargetEnvironment=local
./gradlew generateBuildMetadata -PtargetEnvironment=staging
```

When the input value changes, Gradle can detect that the task is no longer up-to-date and needs to re-run. If the task did not declare `targetEnvironment` as an input, changing the value might not be reflected accurately in up-to-date checks.

For custom task types, use typed properties and matching annotations:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class GenerateEnvironmentMetadata extends DefaultTask {
    @Input
    abstract Property<String> getTargetEnvironment()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.text = "environment=${targetEnvironment.get()}\n"
    }
}

def targetEnvironmentProvider = providers.gradleProperty('targetEnvironment')
    .orElse('local')

tasks.register('generateEnvironmentMetadata', GenerateEnvironmentMetadata) {
    targetEnvironment.set(targetEnvironmentProvider)
    outputFile.set(layout.buildDirectory.file('generated/environment.txt'))
}
```

The task type example shows how to model configuration with `@Input` and generated files with `@OutputFile`. In real build logic, place task types in a convention plugin or shared build logic rather than declaring many task classes inside scattered build scripts.

## 8. Parameterizing Secrets Safely

Values such as API tokens, repository passwords, signing keys, and credentials must not be stored in committed build files or written directly to logs.

Secrets can be read from environment variables:

```groovy
def publishToken = providers.environmentVariable('PUBLISH_TOKEN')

tasks.register('publishInternalArtifact') {
    doLast {
        def token = publishToken.orNull

        if (token == null || token.isBlank()) {
            throw new GradleException('PUBLISH_TOKEN is required for publishing')
        }

        // Pass token securely to the publish API/client.
        // Do not print the token to the console.
        println 'Publishing with configured credentials'
    }
}
```

The CI system should store `PUBLISH_TOKEN` in a secret store and expose it only to jobs that need to publish. On a personal machine, configure the environment variable in the shell session or through your organization's credential management mechanism.

Avoid:

- Committing tokens or passwords into `gradle.properties`, `build.gradle`, or public YAML files.
- Passing secrets directly in `-Ptoken=...` if the command line can appear in shell history or process listings.
- Printing the entire environment or all project properties to logs for debugging.
- Embedding secrets into artifacts, generated sources, or distributed metadata.
- Using a production credential across all tasks or environments when unnecessary.

If using `ORG_GRADLE_PROJECT_publishToken`, Gradle can expose it as a project property. However, storing and provisioning the variable must still follow CI or deployment secret-protection policies.

## 9. Distinguishing Parameterization from Task Duplication

When environments differ, build script authors sometimes create multiple tasks:

```groovy
tasks.register('buildLocal') {
    // Local build workflow
}

tasks.register('buildStaging') {
    // Copy of staging build workflow
}

tasks.register('buildProduction') {
    // Copy of production build workflow
}
```

If the three tasks only differ by endpoint, environment name, or a few flags, that setup increases the amount of logic to maintain.

Instead, use one task and one property:

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

tasks.register('buildForTarget') {
    inputs.property('targetEnvironment', targetEnvironment)

    doLast {
        println "Building for ${targetEnvironment.get()}"
        // Same workflow, using the selected configuration value.
    }
}
```

Run:

```bash
./gradlew buildForTarget -PtargetEnvironment=local
./gradlew buildForTarget -PtargetEnvironment=staging
./gradlew buildForTarget -PtargetEnvironment=production
```

The task graph remains declared once. If specialized tasks are needed for publishing or deploying, keep them separate while reusing shared logic and configuration instead of copying the entire build workflow.

## 10. Environment-Based Configuration in Maven

Maven supports properties and profiles to conditionally alter parts of the configuration.

### 10.1. Using Properties

In `pom.xml`:

```xml
<properties>
  <target.environment>local</target.environment>
</properties>
```

You can override the property when running Maven:

```bash
mvn verify -Dtarget.environment=staging
```

Properties can be used in plugin configuration or places where Maven supports interpolation.

### 10.2. Using Profiles

Profiles group configuration activated by condition or by name:

```xml
<profiles>
  <profile>
    <id>staging</id>
    <properties>
      <target.environment>staging</target.environment>
      <api.base.url>https://staging-api.example.test</api.base.url>
    </properties>
  </profile>

  <profile>
    <id>production</id>
    <properties>
      <target.environment>production</target.environment>
      <api.base.url>https://api.example.com</api.base.url>
    </properties>
  </profile>
</profiles>
```

Activate a profile:

```bash
mvn verify -Pstaging
```

Or:

```bash
mvn verify -Pproduction
```

Profiles allow grouping necessary differences. However, if each profile contains a full copy of plugin executions or the dependency graph, the project still risks workflow divergence. Keep shared steps in common configuration and place only differing values inside profiles.

### 10.3. Comparing Gradle and Maven

| Need | Gradle | Maven |
|---|---|---|
| Pass build parameters | `-Pname=value` | `-Dname=value` |
| Default values | `gradle.properties`, `Provider.orElse(...)` | `<properties>` in POM |
| Read environment variables | `providers.environmentVariable(...)` | `${env.NAME}` where Maven supports it |
| Profile-based configuration | Map property to configuration | Maven profiles |
| Keep shared workflow | Shared task graph and tasks | Shared lifecycle/plugin executions |
| Declare inputs for output checks | Task input/output properties | Plugin goal parameters and plugin incremental mechanisms |

Gradle and Maven model builds differently, but the principle is the same: keep shared logic in one place, pass differing values from the environment, and branch only when the workflow truly differs.

## 11. Preventing Environments from Breaking Build Reproducibility

A build may produce different artifacts from the same source code if given different parameters. Sometimes that is intentional, but it must be controlled.

For example, if a metadata-generating task writes the environment name into the JAR, staging and production artifacts will differ. If the goal is to build a single artifact and promote it across environments, do not bake endpoints or environment names into the artifact's bytecode or resources. Supply runtime configuration at deployment time.

Principles to consider:

- Explicitly declare which properties affect task outputs.
- Use deterministic defaults and avoid implicit dependence on personal machine state.
- Do not read current time, hostname, or arbitrary environment variables to produce output unless declared as inputs.
- Keep dependencies and toolchains controlled so identical inputs produce consistent results.
- Never place secrets into outputs or logs.
- Record important build parameters in safe logs or non-sensitive metadata when traceability is needed.

### 11.1. Configuration Changes Can Trigger Task Re-Execution

If a task generates outputs based on `targetEnvironment`, that property must be declared as an input. When `staging` changes to `production`, Gradle needs to know this is a different input so it does not reuse an inappropriate output.

Conversely, if a value is only used when the application runs and does not affect the build artifact, do not make it a build task input. Properly separating build-time and runtime configuration keeps caching effective and artifacts reusable.

### 11.2. Configuration Cache and the Provider API

Gradle's configuration cache stores configuration phase results to reduce configuration overhead on subsequent runs. Reading the environment directly or accessing external state during the configuration phase in ways Gradle does not track can make a build incompatible with the configuration cache.

The Provider API expresses configuration values lazily and tracks their sources. Avoid calling `System.getenv()` or `System.getProperty()` directly in arbitrary configuration blocks; use `providers.environmentVariable`, `providers.gradleProperty`, and `providers.systemProperty` where appropriate.

Example testing the configuration cache:

```bash
./gradlew build --configuration-cache
```

If Gradle reports that a task or build script is incompatible, read the specific diagnostic message and adjust data access accordingly. Not all legacy plugins or tasks support the configuration cache immediately.

## 12. Do Not Confuse Environment Profiles with Source Sets or Variants

Some projects have `main`, `test`, `integrationTest`, or plugin-created variants. These are structures for organizing source code and build outputs, not deployment environments like `local`, `staging`, or `production`.

| Concept | Example | Purpose |
|---|---|---|
| Environment | `local`, `staging`, `production` | Configuration values for an execution or deployment target |
| Source set | `main`, `test` | Organizes sources/resources and classpaths in Gradle |
| Build variant | An artifact variant defined by a plugin or build model | Produces different artifacts based on build attributes |
| Task | `compileJava`, `test`, `jar` | Performs a unit of work in the build |

Do not create separate source sets for staging and production merely because endpoints differ. Source sets are appropriate when source code or classpaths genuinely differ. If only configuration values differ, properties or runtime configuration are usually simpler.

## 13. Workflow for Implementing Multi-Environment Configuration

When introducing parameterization to a project, follow these steps:

1. **List supported environments:** identify local, CI, staging, production, and each environment's purpose.
2. **Classify values:** distinguish build-time from runtime values; flag secrets vs. non-sensitive data.
3. **Choose configuration sources:** project properties, environment variables, system properties, config files, or secret stores.
4. **Set sensible defaults:** e.g., `local` for development, while never defaulting to `production` for operations with side effects.
5. **Validate inputs:** reject invalid environment names or values with clear error messages.
6. **Reuse shared tasks and logic:** change only parameters, not duplicate entire workflows.
7. **Declare inputs/outputs:** ensure Gradle knows which configuration affects outputs and caching.
8. **Protect secrets:** obtain credentials from CI or a secure environment; never commit or log them.
9. **Test each environment:** run the same task with different values and verify outputs/behavior.
10. **Consider artifact promotion:** where possible, build one artifact and supply runtime configuration per deployment environment.

## 14. Example Using One Workflow for Local and CI

Suppose a project has a metadata verification task and tests. Developer machines use `local`; the pipeline passes `ci`. The build script can be organized as:

```groovy
plugins {
    id 'java'
}

def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

def strictChecks = targetEnvironment.map { it == 'ci' }

tasks.register('verifyEnvironmentConfiguration') {
    inputs.property('targetEnvironment', targetEnvironment)
    inputs.property('strictChecks', strictChecks)

    doLast {
        println "Environment: ${targetEnvironment.get()}"

        if (strictChecks.get()) {
            println 'Running strict CI checks'
            // Enable checks required for CI.
        } else {
            println 'Running local checks'
            // Same workflow, with appropriate check level.
        }
    }
}

tasks.named('check') {
    dependsOn(tasks.named('verifyEnvironmentConfiguration'))
}
```

Local run:

```bash
./gradlew check
```

CI run:

```bash
./gradlew check -PtargetEnvironment=ci
```

The pipeline can pass `targetEnvironment=ci` via a project property or the `ORG_GRADLE_PROJECT_targetEnvironment` environment variable. Both runs use the same build script and the same task lifecycle. The task reads the input value and applies the corresponding configuration.

In real projects, strict CI checks should be modeled as dedicated tasks with clear inputs/outputs where appropriate, rather than just printing messages. This example focuses on illustrating how one parameter controls behavior without duplicating the pipeline.

## 15. Common Mistakes When Parameterizing

| Symptom | Common Cause | Resolution |
|---|---|---|
| Gradle always uses the default value | Misspelled property name, wrong flag syntax, or reading from the wrong source | Verify `-P`, environment variable name, and Provider API |
| Staging environment typed as `stagin` | Input values are not validated | Use a list of allowed values and fail with a clear error |
| Task does not re-run when property changes | Configuration value not declared as a task input | Add `inputs.property` or `@Input` |
| Each environment has its own build script copy | Workflow and configuration are mixed together | Separate shared logic from environment parameters |
| Secret appears in logs | Printing properties/environment or passing secrets on the command line | Use a secret store and avoid logging sensitive values |
| Production artifact contains staging endpoint | Environment values baked into outputs improperly | Separate build-time and runtime configuration |
| Configuration cache cannot be used | Direct environment state access during the configuration phase | Prefer the Provider API and follow Gradle diagnostics |
| Local machine builds, CI misses configuration | Values exist only in local shell or local files | Declare variables/project properties in the CI job |
| Maven profile alters too many steps | Plugin executions or dependencies duplicated across profiles | Move shared configuration outside profiles, keeping only necessary differences |

## 16. Principles to Remember

- Keep one shared build workflow and supply differing values externally.
- Use `providers.gradleProperty`, `providers.environmentVariable`, or `providers.systemProperty` to read the right configuration type.
- Set explicit defaults and validate environment names before performing critical operations.
- Declare properties affecting outputs as task inputs so Gradle checks up-to-date status and caches accurately.
- Separate build-time configuration from runtime configuration; prefer reusing the same artifact if differences are only runtime endpoints or credentials.
- Never commit or log secrets; obtain credentials from CI or deployment secret management.
- Do not duplicate task graphs or build scripts just because a few values differ.
- Branch the workflow only when an environment genuinely has different work.
- In Maven, keep shared plugin executions and use properties/profiles for necessary differences.

Parameterization lets a build script describe a workflow once while the environment supplies appropriate data for that run. When configuration sources, defaults, inputs/outputs, and secret boundaries are clearly defined, a project can support multiple environments without creating multiple copies of the same workflow.
