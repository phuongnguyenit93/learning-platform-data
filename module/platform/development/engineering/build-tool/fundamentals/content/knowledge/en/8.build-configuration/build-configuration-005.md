# Configuration Precedence and How to Trace the Effective Value

A Java project can receive configuration from many places: repository files, user configuration, environment variables, command-line arguments, system properties, plugins, and build tool defaults. Therefore, when a value differs from what you expect, merely finding one line in `build.gradle`, `pom.xml`, or `gradle.properties` is not enough to conclude it is the final value.

The **effective value** is the value that the executing component actually uses after reading, merging, and applying configuration sources according to its rules. To find it accurately, first determine which kind of configuration is being asked about, what scope it belongs to, and which component consumes it.

This lesson presents the mental model and practical tools for tracing configuration in Gradle and Maven, while distinguishing build tool configuration, Java compilation configuration, and application runtime configuration.

## 1. Why Can One Value Be Declared Multiple Times?

In a project, the same property can appear across multiple scopes because each scope serves a distinct purpose:

- Project-level configuration defines rules the whole team must share.
- User configuration tailors the build to the developer's account or workstation.
- Environment configuration provides values specific to local, test, staging, or CI.
- Command-line arguments allow intentional overrides for a single run.
- Plugins and build tools may provide default values when explicit configuration is absent.

For example, a project might declare a default application version of `1.0.0`, while CI passes `2.4.0` for a release run. The project configuration keeps the default; the CI build uses the supplied value if the build script is written to read that property.

Another example is Maven repositories. A POM may declare the project's repositories, while `settings.xml` on a user's machine may define a mirror redirecting requests through an internal server. Reading only the POM will not reveal the final URL Maven actually accesses.

Consequently, no single precedence order applies universally to every value. Order depends on the type of configuration and the mechanism Gradle, Maven, a plugin, or the application uses to read it.

## 2. Classify Before Tracing

Before searching for declarations, identify which category the value belongs to:

| Value Category | Example | Component Reading the Value |
|---|---|---|
| Gradle project property | `appVersion`, `-PappVersion=...` | Build script or Gradle plugin |
| JVM system property | `-Dhttp.proxyHost=...`, `System.getProperty(...)` | JVM running Gradle/Maven or the application |
| Environment variable | `JAVA_HOME`, `ORG_GRADLE_PROJECT_appVersion` | Launcher, build tool, plugin, or application |
| Gradle settings/build configuration | plugins, repositories, tasks, toolchains | Gradle settings and project model |
| Maven user property | `-Drevision=...` when running Maven | Maven model interpolation or plugins consuming properties |
| Maven model property | `<properties>` in `pom.xml` | Maven model and plugins |
| Maven settings | mirrors, proxies, servers, local repository | Maven during repository and environment resolution |
| Java compiler option | `--release`, source/target, encoding | `javac` or compiler plugin |
| Application configuration | `application.yml`, runtime system properties | The application itself or framework runtime |

The same name can represent different kinds of values. For instance, `version` could be a Gradle project property, a Maven model property, an artifact version, or an application-specific config field. Locate where it is consumed before reasoning about precedence.

### 2.1. Distinguishing `-P` and `-D`

This is the most common source of confusion when switching between Gradle and Maven.

| Syntax | Gradle | Maven |
|---|---|---|
| `-Pname=value` | Sets a Gradle project property named `name` | Not standard syntax for setting a Maven user property |
| `-Dname=value` | Sets a JVM system property named `name` for the Gradle process via Gradle's JVM argument handling | Sets a Maven user property named `name`; at the same time, Maven running in a JVM may expose a corresponding system property via the launcher mechanism |
| `-Dorg.gradle.project.name=value` | Sets a Gradle project property via a specially prefixed system property | Simply a Maven system/user property with that full name; has no Gradle project property meaning |

Gradle example:

```bash
./gradlew -PappVersion=2.0.0 build
```

The build script can read `appVersion` as a Gradle project property.

Maven example:

```bash
./mvnw -Drevision=2.0.0 verify
```

The POM can reference `${revision}` in the model if the project is configured accordingly.

Do not copy `-P` or `-D` syntax verbatim from one tool to the other without checking what it means.

## 3. Gradle Project Properties Precedence

Gradle supports project properties for passing values into build scripts and plugins. A project property can come from command-line arguments, Gradle-convention system properties, environment variables, or `gradle.properties` in multiple locations.

For standard project properties, the common precedence order from highest to lowest is:

1. Command-line argument `-Pname=value`.
2. System property of the form `-Dorg.gradle.project.name=value`.
3. Environment variable of the form `ORG_GRADLE_PROJECT_name=value`.
4. `gradle.properties` in Gradle User Home.
5. `gradle.properties` in the root project.
6. `gradle.properties` in the Gradle installation.

The order above describes **Gradle project properties**. It is not a general precedence table for every JVM system property, daemon option, or setting in settings/build scripts.

### 3.1. Example of a Property Declared Multiple Times

Suppose the root project has `gradle.properties`:

```properties
appVersion=1.0.0
```

Gradle User Home (`~/.gradle/gradle.properties`) has:

```properties
appVersion=1.1.0
```

The CI environment has:

```text
ORG_GRADLE_PROJECT_appVersion=1.2.0
```

If you run:

```bash
./gradlew -PappVersion=2.0.0 printVersion
```

and the task/build logic reads the `appVersion` project property, the command-line value `2.0.0` takes highest precedence among the listed sources. If `-PappVersion` is omitted, the environment variable `1.2.0` takes precedence over both properties files. If the environment variable is also omitted, the value in Gradle User Home takes precedence over the root project value.

Crucially, verify that the build script actually reads that project property. If it reads a different system property or an environment variable directly, the order above does not apply.

### 3.2. Reading Project Properties in a Build Script

In Kotlin DSL, a property can be read with `providers.gradleProperty`:

```kotlin
val appVersion = providers.gradleProperty("appVersion")
    .orElse("0.0.0-local")

version = appVersion.get()
```

In Groovy DSL:

```groovy
version = providers.gradleProperty('appVersion').getOrElse('0.0.0-local')
```

`providers.gradleProperty` reads a Gradle project property using Gradle's mechanism. If absent, `orElse` or `getOrElse` supplies a fallback value. Thus, when an artifact version differs from expectations, inspect both the property sources and the default value in the build script.

### 3.3. System Properties Are Not Project Properties

In Gradle, the command:

```bash
./gradlew -Dapp.environment=staging build
```

sets a system property for the JVM running Gradle. Build logic might read it via `System.getProperty("app.environment")` or forward it in its own way.

The command:

```bash
./gradlew -Papp.environment=staging build
```

sets a Gradle project property. Build logic reads it via `providers.gradleProperty("app.environment")` or the corresponding project property API.

Both values can coexist and even hold different contents. Gradle does not treat them as a single variable. To know which value is used, locate the exact API reading the value in the build script or plugin.

### 3.4. Other Gradle Configuration Sources

Gradle also has configuration types that should not be lumped into the project property table:

- `org.gradle.jvmargs` tunes the JVM running the Gradle daemon, typically set in `gradle.properties` or via appropriate environment configuration.
- `systemProp.http.proxyHost` in `gradle.properties` can set system properties for the JVM running Gradle.
- `JAVA_HOME` and `PATH` affect how the launcher locates Java to start Gradle.
- `org.gradle.java.home` can specify the Java home for the Gradle daemon.
- Init scripts in Gradle User Home can configure or alter behavior across multiple builds.
- `settings.gradle(.kts)` can configure plugin management, dependency resolution management, and project structure.

Example:

```properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
org.gradle.java.home=C:/Java/jdk-21
systemProp.http.proxyHost=proxy.example.com
systemProp.http.proxyPort=8080
```

These settings serve distinct purposes. You cannot assume `-P` overrides `org.gradle.jvmargs` or `JAVA_HOME`; each value is read by a different component with its own rules.

## 4. Gradle Settings, Plugins, and Build Logic Also Shape the Final Configuration

Even after identifying the right project property, the effective value of a build setting may still originate from multiple layers of logic:

```text
Gradle Wrapper / Launching JVM
          |
          v
Init scripts and settings
          |
          v
Plugins and convention plugins
          |
          v
Root/project build script
          |
          v
Task configuration and command-line options
          |
          v
Task execution
```

This diagram shows the places to inspect, not a linear precedence table for every property. A plugin may set a default, a convention plugin may apply shared conventions, a module build script may configure specifics, and the user may pass properties that build logic reads.

Java toolchain example:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

The toolchain selects the JDK for tasks supporting Java toolchains. It is not synonymous with the JVM used to launch Gradle. If the Gradle daemon runs on JDK 17 while Java compilation requires a JDK 21 toolchain, Gradle can locate an installed JDK 21 or provision one if a toolchain resolver is configured.

When investigating, ask clearly: am I tracing the JVM running Gradle, the compiler JDK, or the target bytecode/API version? These three values can differ.

## 5. Maven Configuration Ordering and Merging

Maven has a different configuration model from Gradle. Sources commonly affecting the build model and behavior include:

- The project POM and parent POMs.
- POMs of modules in a reactor build.
- Profiles in the POM and profiles in settings.
- Global `settings.xml` in the Maven installation.
- User `settings.xml` for the account.
- User properties passed via `-D` on the command line.
- JVM system properties and environment variables.
- Plugin configuration and plugin defaults.

Do not merge all of these into a single order because Maven processes the model, settings, profiles, and plugin parameters using different rules.

### 5.1. Global Settings and User Settings

Maven has two common settings files:

- Global settings: `${maven.home}/conf/settings.xml`.
- User settings: `${user.home}/.m2/settings.xml`.

Maven merges both sources. User settings can override corresponding configuration sections from global settings; sections not overridden may still be inherited from global settings.

Alternate files can be specified with:

```bash
./mvnw -s ci-settings.xml verify
```

or by specifying global settings:

```bash
./mvnw -gs company-global-settings.xml verify
```

If local builds download dependencies successfully while CI fails, verify whether both environments use the same settings, mirrors, server IDs, proxies, and credentials.

### 5.2. Maven User Properties and `-D`

Maven lets you pass user properties from the command line:

```bash
./mvnw -Drevision=2.5.0 verify
```

The POM can reference that property:

```xml
<properties>
    <revision>1.0.0-SNAPSHOT</revision>
</properties>

<version>${revision}</version>
```

When running with `-Drevision=2.5.0`, the user property passed on the command line takes precedence in corresponding model interpolations, so the value used in the run can be `2.5.0` instead of the POM default.

However, not every plugin parameter automatically picks up an arbitrary property. A plugin must declare a matching user property or expression, or the build must wire the value into plugin configuration. When a property has no effect, check the plugin documentation/descriptor and the effective POM rather than merely renaming variables.

### 5.3. Properties, Profiles, and Parent POMs

Maven can pull properties from the current POM, parent POMs, and active profiles. Profiles can add or alter properties, repositories, dependencies, and certain build sections within Maven's allowed scope.

A profile can be activated via:

- The `-Pprofile-id` argument.
- Activation conditions based on JDK, OS, property, or file.
- The active profiles list in `settings`.
- The `activeByDefault` mechanism where applicable.

Activating another profile in the same POM can deactivate an `activeByDefault` profile under Maven's activation rules. Therefore, when values differ between local and CI, check which profiles are actually active in each environment.

Example:

```xml
<profiles>
    <profile>
        <id>local</id>
        <properties>
            <app.environment>local</app.environment>
        </properties>
    </profile>
    <profile>
        <id>ci</id>
        <properties>
            <app.environment>ci</app.environment>
        </properties>
    </profile>
</profiles>
```

Run with the corresponding profile:

```bash
./mvnw -Plocal verify
./mvnw -Pci verify
```

If both profiles are active or profiles with the same name exist in both POM and settings, examine the merged model and active profile list to determine the actual value.

### 5.4. Environment Variables and System Properties in Maven

Maven allows expressions to access certain system sources, for example:

```xml
<properties>
    <build.user>${user.name}</build.user>
    <java.home.used>${java.home}</java.home.used>
    <repository.token>${env.REPOSITORY_TOKEN}</repository.token>
</properties>
```

`user.name` and `java.home` are JVM system properties; `env.REPOSITORY_TOKEN` references an environment variable. Interpolation behavior can vary by model/plugin context and Maven version, so verify the value using the appropriate tool.

Do not print tokens or passwords to logs when tracing values. To confirm whether a secret variable was supplied, verify its presence or configuration state without exposing its contents.

## 6. Plugins and Default Values Can Also Determine the Result

A common mistake is finding a property in a POM or Gradle build file while the plugin still uses a different value. Possible causes include:

- The plugin does not read that property.
- The plugin has explicit configuration in `plugins`/`build`.
- The plugin has its own default value.
- A parent POM or convention plugin supplied configuration.
- The task was reconfigured elsewhere.
- The value is computed during task execution.

For example, the Maven Compiler Plugin can receive `release` from plugin configuration or a supported property. Simply declaring a property named `java.version` does not guarantee every compiler plugin uses it unless the plugin binds that property to a compiler parameter.

Similarly, a Gradle task can be configured by the Java plugin, an organization's convention plugin, and a module's build script. To find the final value, inspect the task/property after plugins have been applied and configuration completes.

## 7. Distinguishing Three Java Versions in a Build

One of the most frequent causes of configuration misunderstanding is conflating three separate concepts:

1. **JDK/JVM running the build tool**: the Java installation used to run Gradle or Maven.
2. **JDK used to compile/test**: the compiler/toolchain used by compile or test tasks.
3. **Target Java version**: the language, bytecode, and API level the artifact is permitted to rely on.

For example, a CI agent may run Gradle on JDK 21, compile using a JDK 21 toolchain, and set `--release 17` so the artifact remains compatible with Java 17. The deployed application can run on a Java 17 runtime.

Commands to inspect the environment:

```bash
java -version
javac -version
```

With Gradle Wrapper:

```bash
./gradlew --version
```

With Maven Wrapper:

```bash
./mvnw --version
```

`--version` reports the build tool and the JVM running it. To see the actual compiler toolchain or `--release`, inspect the build script/POM, plugin configuration, and compile task logs. You cannot fully deduce the target version from `java -version` alone.

## 8. How to Trace Effective Values in Gradle

Trace in a consistent sequence to avoid reading too many unrelated files.

### Step 1 — Identify the Value's Name and Type

For example, determine whether `appVersion` is a Gradle project property, a JVM system property, or a value computed in the build script. Search where it is read:

```kotlin
providers.gradleProperty("appVersion")
System.getProperty("appVersion")
System.getenv("APP_VERSION")
```

These three expressions read three different sources.

### Step 2 — Check Sources for the Right Type

For project properties, check in order:

1. Whether the Gradle command includes `-PappVersion=...`.
2. Whether `-Dorg.gradle.project.appVersion=...` is present.
3. Whether the environment contains `ORG_GRADLE_PROJECT_appVersion`.
4. `GRADLE_USER_HOME/gradle.properties`.
5. `project-root/gradle.properties`.
6. `gradle.properties` in the Gradle installation.

For system properties, look for `-D` arguments, `systemProp.*` in `gradle.properties`, daemon configuration, and related launcher environment variables. Do not mechanically apply project property precedence to system properties.

### Step 3 — Check Settings and Init Scripts

If the value relates to plugins, repositories, project inclusion, or toolchains, inspect:

- `settings.gradle(.kts)`.
- `build.gradle(.kts)` at the root and relevant modules.
- Convention plugins or included builds if used by the project.
- Init scripts in Gradle User Home.
- Applied plugins and task configurations.

### Step 4 — Inspect What Gradle Configured

Useful commands:

```bash
# Gradle version and JVM running Gradle
./gradlew --version

# Properties of the current project
./gradlew properties

# Task list, including tasks added by plugins
./gradlew tasks --all

# Dependency information for the build script/plugin classpath
./gradlew buildEnvironment
```

`properties` helps view the project properties Gradle exposes for the project. It does not necessarily explain the full origin of every value or every internal plugin setting. To see which dependency was selected for a specific configuration, use `dependencyInsight`:

```bash
./gradlew dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

This command shows the chosen dependency and why that version was selected in the specified configuration. It is not a general-purpose tracer for all property types.

### Step 5 — Enable Logs When More Evidence Is Needed

```bash
./gradlew --info build
```

If still unclear, `--debug` can be used, but debug logs are very verbose and risk containing internal URLs or sensitive data printed by plugins. Only share logs after reviewing and redacting secret information.

## 9. How to Trace Effective Values in Maven

Maven provides goals from the Maven Help Plugin to inspect the merged model and settings. These are plugin goals, so the environment must have the appropriate plugin in the local repository or repository access to download it.

### Step 1 — Identify Where the Property Is Read

Search expressions in the POM, parent POM, profiles, and plugin configurations:

```xml
<properties>
    <app.environment>local</app.environment>
</properties>

<configuration>
    <environment>${app.environment}</environment>
</configuration>
```

Then check whether the property can originate from `-D`, profiles, parent POM, settings, or environment variables.

### Step 2 — Inspect the Effective POM

```bash
./mvnw help:effective-pom -Dverbose
```

The effective POM is the model after Maven applies parent POMs, inheritance, active profiles, and related configuration sections. When verbose mode is supported by the plugin, output may include origin annotations to assist tracing.

To save the output to a file:

```bash
./mvnw help:effective-pom -Dverbose -Doutput=effective-pom.xml
```

This is vital evidence when suspecting that configuration in a parent POM or profile altered project settings.

### Step 3 — Inspect Effective Settings and Active Profiles

```bash
./mvnw help:effective-settings
./mvnw help:active-profiles
```

Effective settings reveal settings after global and user settings are merged. Active profiles show which profiles were actually activated in the run.

If you suspect a mirror, proxy, or local repository issue, inspect `effective-settings` and the settings file selected via `-s`/`-gs`.

### Step 4 — Evaluate a Specific Expression

```bash
./mvnw help:evaluate \
    -Dexpression=app.environment \
    -q \
    -DforceStdout
```

The `help:evaluate` goal prints the value of an expression Maven can resolve in the project. If the expected value does not appear, check whether the expression belongs to a model/property supported by the goal and whether the relevant profile is active.

Do not use this command to print secrets. If an expression references a token or password, inspect configuration without exposing the value.

### Step 5 — Inspect Dependencies and Resolution Logs

```bash
./mvnw dependency:tree
```

This command shows the project's actual dependency graph, including transitive dependencies and selected versions. When more detailed logs are needed:

```bash
./mvnw -X verify
```

`-X` produces very long debug logs and may expose paths, repository URLs, or sensitive data. Review logs before sharing them with others.

## 10. A General Workflow for Finding Effective Values

Use the following workflow for both Gradle and Maven:

```text
1. Identify the value to trace
             |
             v
2. Determine the property type and which component reads it
             |
             v
3. List applicable configuration sources
             |
             v
4. Apply the right precedence order for that property type
             |
             v
5. Inspect the merged configuration / actual tasks / active profiles
             |
             v
6. Cross-check logs or dependency graph when needed
             |
             v
7. Edit the proper owning source and rerun to confirm
```

Example: finding the final repository URL:

1. Identify whether the build tool is Gradle or Maven.
2. Identify repositories declared in settings/build scripts or POM.
3. Check Gradle init scripts or Maven mirrors in `settings`.
4. Check proxy environment variables and user configuration.
5. Check resolution logs to see the actual URL accessed.
6. Edit the right configuration source and verify with a build run.

Example: finding the Java compiler in use:

1. Check the JDK running the build tool with `./gradlew --version` or `./mvnw --version`.
2. Check the Gradle Java toolchain or Maven Toolchains Plugin.
3. Check the compiler plugin and `release`/source/target options.
4. Check compile logs to confirm the actual compiler.
5. Verify against the Java runtime the product must support.

## 11. Where to Edit for Stable Results?

Once you locate the effective value, decide where to make edits based on desired scope:

| Goal | Place to Consider |
|---|---|
| Change shared rules for the whole team | Committed build scripts/settings or POM |
| Change default dependencies for the project | Dependency declarations / version catalog or dependency management |
| Change values for a single CI run | Command-line flags or explicitly designed environment variables |
| Configure user proxy/credentials | User settings or machine/CI secrets/environment |
| Change Gradle/Maven version | Wrapper properties and related wrapper files |
| Change JVM running the build tool | `JAVA_HOME`, `org.gradle.java.home`, `org.gradle.jvmargs`, `MAVEN_OPTS`, or `.mvn/jvm.config` as applicable |
| Change compile JDK | Java toolchain or Maven toolchain/plugin configuration |
| Change target Java API/bytecode | `--release` or corresponding compiler plugin configuration |
| Change application runtime config | Runtime config, JVM arguments, or application environment |

Do not edit user configuration to solve a team-wide requirement; those changes will not travel with the repository. Conversely, never place credentials or local paths into shared build files.

## 12. Common Misconceptions

**Assuming a line in `gradle.properties` is always the final value.** Gradle can receive project properties from the command line, convention system properties, or environment variables with higher precedence. Verify which API reads the property.

**Assuming `-D` has the same meaning in Gradle and Maven.** Gradle uses `-D` to set JVM system properties; Maven uses `-D` to set user properties for the model/plugins, and the value may also be visible as a JVM system property. Distinguish the context.

**Assuming effective POM shows all runtime configuration.** Effective POM shows the merged Maven project model. It does not show all environment variables, JVM runtime options, or how the application reads configuration after startup.

**Assuming a profile is always active because it is declared in the POM.** Profiles must be activated by condition or selection. Check the active profiles list for the specific run.

**Assuming the wrapper determines the compile JDK.** The wrapper selects the Gradle/Maven version. The JDK running the build tool and the JDK toolchain used for compilation are separate choices.

**Assuming a plugin reads every familiar-looking property.** Plugins only use properties declared or bound in their configuration. Inspect plugin parameters and effective configuration before drawing conclusions.

**Sharing debug logs without checking them.** Gradle `--debug` or Maven `-X` logs can contain internal URLs, machine paths, and sensitive data. Filter/redact before sharing.

## 13. Key Takeaways

- The effective value depends on the property type and the component reading it; there is no universal precedence order for all configuration.
- For Gradle project properties, `-P` has high precedence; `org.gradle.project.*` system properties, `ORG_GRADLE_PROJECT_*` environment variables, and `gradle.properties` files supply subsequent sources per Gradle's rules.
- Gradle `-D` sets JVM system properties; Gradle `-P` sets project properties.
- Maven `-D` sets user properties; POM, parent, profiles, and plugin configuration together produce the final model/configuration.
- Maven user settings are merged with global settings and can override matching sections.
- Effective POM, effective settings, active profiles, Gradle `properties`, dependency insight, and logs are evidence for tracing actual configuration.
- The JDK running the build tool, the compiler/toolchain JDK, and the target Java version are separate values.
- Edit the configuration source matching the desired scope; keep credentials in secret stores and inspect logs before sharing.

When a value behaves unexpectedly, do not start by randomly editing multiple files. Identify the value type, locate where it is consumed, list applicable sources, inspect the merged configuration, and cross-check evidence from the build tool. Once you know which source determines the outcome, you can fix the right place and make build behavior clear across local machines and CI.
