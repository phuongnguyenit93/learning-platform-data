# Configuration Sources: Project Files, Command Line, Environment, and User Configuration

A Java project often needs many configuration values: Java version, service addresses, application port, library repositories, proxy, compiler options, development profiles, and authentication credentials. If every value were hard-coded in source code or build files, the project would be difficult to use on other machines and could easily expose private information.

Build tools provide multiple configuration sources. Some belong to the project itself and are shared via Git; some apply only to a single invocation; some come from the machine or CI environment; and some are stored in the user's profile on each machine.

This lesson explains common configuration sources, how Maven and Gradle read them, how to pass values from the command line or environment variables, how to use user configuration, and how to control precedence without sacrificing build reproducibility.

## 1. Why Are There Multiple Configuration Sources?

Not every value has the same scope of use.

For example, a Java project may require:

- Java version and build plugins that the whole team must use consistently.
- Development database address on a personal machine.
- Internal repository URL available only inside the corporate network.
- Tokens to access services in CI.
- An option to enable or disable a group of tests for a single run.
- A user's personal proxy and cache directory.

Putting all of these into the same project file easily leads to several problems:

- Each team member's machine has different configuration without clarity on where differences lie.
- Internal-only values get committed to Git.
- Temporary changes for a single run pollute the project configuration.
- CI builds lack necessary information because they depend on a local setup.
- New developers cloning the project do not know which extra values must be declared.

Therefore, choose the configuration source based on the scope and lifecycle of each value.

## 2. Four Main Groups of Configuration Sources

### 2.1. Project Configuration Files

These are files stored alongside source code and usually committed to Git. They describe rules the whole team needs to share, such as:

- Plugin or build tool versions.
- Target Java version.
- Application dependencies.
- Module and source set structure.
- Tasks or lifecycles to execute.
- Non-sensitive default values.

For example, Maven uses **pom.xml**; Gradle uses **build.gradle** or **build.gradle.kts**, along with **settings.gradle** or **settings.gradle.kts** to configure project structure.

Project files should contain shareable default values. If a value varies by machine or environment, provide an appropriate override mechanism.

### 2.2. Command-Line Arguments

Command-line arguments apply to a single build invocation. They provide a convenient way to override defaults or instruct the build tool to perform a specific action.

Examples:

- Selecting a Maven profile.
- Overriding a Gradle project property.
- Skipping tests on an intentional run.
- Selecting a settings file or offline mode.
- Enabling verbose logging when troubleshooting.

Command-line arguments can be placed in CI scripts or typed in the terminal without modifying build files. However, if an important argument is used regularly, the team should document it clearly or put it into pipeline configuration to avoid everyone memorizing different commands.

### 2.3. Environment Variables

Environment variables are provided by the shell, operating system, container, or CI system. They suit values that depend on where the build runs, such as:

- JDK path.
- Build tool cache or home directory.
- Application port.
- Service URLs.
- Tokens and passwords supplied via a secret store.

Environment variables can be read by the build tool, plugins, or the application itself. Not every environment variable automatically becomes a project property; each tool has its own rules.

### 2.4. User Configuration or Machine-Wide Configuration

These are settings stored outside the repository, typically in the user's home directory or the tool's installation directory. Examples:

- Maven user settings in **~/.m2/settings.xml**.
- Gradle user properties in **~/.gradle/gradle.properties**.
- Proxy configuration.
- Internal repository mirrors.
- Cache directories and JVM options.
- Authentication credentials for private repositories.

User configuration is useful when a setting pertains only to one person's machine or account. Other team members do not need a copy of that personal file via Git.

## 3. Choosing the Right Configuration Source

An easy-to-apply rule of thumb:

| Value Type | Usually Appropriate Source |
|---|---|
| Build rules the whole team must agree on | Project configuration files |
| Non-sensitive default values | Project configuration files |
| Temporary overrides for a single run | Command line |
| Values that differ across dev, test, staging, and production | Environment variables or environment profiles |
| Tokens, passwords, private keys | Secret store or protected environment variables |
| User-specific proxy and mirrors | User configuration |
| Machine-specific cache, home directory, JVM settings | User configuration or environment variables |

Do not put real passwords in **pom.xml**, **build.gradle**, committed **gradle.properties**, or shared build scripts. Project files can contain variable names or non-sensitive defaults; secret values are supplied at runtime from a secure environment.

## 4. Configuration Sources in Maven

Maven uses several different files and mechanisms. Key components include:

| Source | Scope | Typical Contents |
|---|---|---|
| **pom.xml** | Project | Dependencies, plugins, build setup, profiles, and project properties |
| **.mvn/maven.config** | Project | Default Maven CLI arguments for the repository |
| **.mvn/jvm.config** | Project | JVM options used to run Maven |
| **~/.m2/settings.xml** | User | Mirrors, proxies, server credentials, local repository, and user profiles |
| **Maven installation/conf/settings.xml** | Entire Maven installation | Default settings for the installation |
| Command line | Single invocation | Goals, phases, profiles, system/user properties, and options |
| Environment variables | Machine or process | Java home, Maven home, environment info, and values referenced by POM |

### 4.1. pom.xml: Shared Project Configuration

The POM describes the project, dependencies, plugins, and build rules. Example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>sample-app</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <app.port>8080</app.port>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
</project>
```

In this example:

- **maven.compiler.release** specifies the Java level the compiler targets when the compiler plugin is configured with this property.
- **app.port** is a custom project property.
- **project.build.sourceEncoding** declares the encoding for plugins that support this property.

These values are shared with the source code. Developers can use the default `8080`, while CI or runtime environments can supply another value when needed.

To use a property inside plugin configuration or elsewhere in the POM, Maven supports interpolation expressions of the form `${app.port}`. For instance, plugin configuration can reference the property instead of repeating a fixed value.

### 4.2. Profiles in Maven

Profiles allow selecting a group of configurations based on environment or conditions. Profiles can be declared in the POM or in `settings.xml`.

Example profile in POM:

```xml
<profiles>
    <profile>
        <id>dev</id>
        <properties>
            <app.environment>development</app.environment>
            <app.port>8081</app.port>
        </properties>
    </profile>

    <profile>
        <id>production</id>
        <properties>
            <app.environment>production</app.environment>
            <app.port>8080</app.port>
        </properties>
    </profile>
</profiles>
```

Activating profiles from the command line:

```bash
./mvnw -Pdev package
./mvnw -Pproduction verify
```

On Windows:

```powershell
.\mvnw.cmd -Pdev package
.\mvnw.cmd -Pproduction verify
```

A profile is only activated when its corresponding condition is satisfied. Besides activation via **-P**, Maven supports activation by JDK, operating system, property, or file existence. `activeByDefault` profiles also have specific rules: when another profile in the same POM is activated, the default profile may no longer be active.

Do not treat profiles as a mechanism for storing secrets. Profiles are suitable for selecting build configurations; credentials belong in `settings` or a secret store.

### 4.3. settings.xml: User and Machine Configuration

Maven typically reads settings from two locations:

- Global settings in the Maven installation directory, usually **MAVEN_HOME/conf/settings.xml**.
- User settings, usually **~/.m2/settings.xml**.

Maven merges both settings sources according to its rules; user settings can override corresponding global settings. User settings are appropriate for information specific to a machine or account.

Common contents placed in `settings.xml`:

- Mirrors to redirect dependency downloads through an internal repository.
- Proxies for network access.
- Server credentials for repositories requiring authentication.
- Local repository path.
- Profiles used only on a specific machine or environment.

Example server configuration:

```xml
<settings>
    <servers>
        <server>
            <id>internal-releases</id>
            <username>your-user</username>
            <password>value-from-secure-setup</password>
        </server>
    </servers>
</settings>
```

The placeholder values are illustrative, not real credentials. In practice, use Maven's and your environment's appropriate encryption or secret management mechanisms; never commit personal settings containing passwords into the repository.

The POM can declare a repository with a matching `id`. Maven uses that `id` to look up server credentials in `settings.xml`. This separates project repository details from user login credentials.

### 4.4. Properties from the Command Line

Maven allows passing user properties with **-D**:

```bash
./mvnw -Dapp.port=9090 package
./mvnw -DskipTests=true package
```

If the POM or a plugin uses the corresponding property, the command-line value can override the project default. For example, **skipTests** is a user property commonly supported by the Surefire Plugin to skip running tests during a build.

Distinguish **-D** from **-P**:

- **-Dname=value** sets a system/user property for Maven and plugins.
- **-Pprofile** activates one or more Maven profiles.

They address two different needs. Passing a property does not automatically activate a profile of the same name.

You can select a different settings file for a single run:

```bash
./mvnw -s ./config/ci-settings.xml verify
```

The **-s** option selects an alternate user settings file. The **-gs** option selects an alternate global settings file. Do not place settings files containing credentials into the repository just for command convenience; CI can generate a temporary settings file from a secret store.

### 4.5. Environment Variables in Maven

Maven allows referencing environment variables from the POM using the **env.** prefix. Example:

```xml
<properties>
    <app.port>${env.APP_PORT}</app.port>
</properties>
```

When the shell or CI provides the `APP_PORT` variable, Maven can interpolate that value into the property. If the variable does not exist, do not assume Maven automatically chooses a sensible default; provide an explicit default in configuration or check the variable before running.

Some common environment variables:

| Variable | Role |
|---|---|
| **JAVA_HOME** | Points to the JDK/JRE Maven uses to launch |
| **MAVEN_OPTS** | JVM options when running Maven |
| **MAVEN_HOME** | Maven installation location in some environments |
| **M2_HOME** | Legacy variable still encountered in existing environments |
| **APP_PORT** | Example custom variable defined by an application or pipeline |

Custom variables like `APP_PORT` have no special meaning to Maven until the POM, a plugin, or the application reads them.

## 5. Configuration Sources in Gradle

Gradle also has multiple configuration layers, though file names and property-passing mechanisms differ from Maven.

| Source | Scope | Typical Contents |
|---|---|---|
| **settings.gradle(.kts)** | Project | Project name, modules, and settings configuration |
| **build.gradle(.kts)** | Project | Plugins, dependencies, tasks, and build rules |
| **gradle.properties** in project | Project | Project properties and certain Gradle settings |
| **GRADLE_USER_HOME/gradle.properties** | User | Properties, proxies, and machine-specific options |
| **Gradle installation/gradle.properties** | Installation | Settings for the installed Gradle distribution |
| Command line | Single invocation | Project properties, system properties, and task options |
| Environment variables | Machine or process | Gradle home, Java home, project properties, and environment info |

### 5.1. build.gradle: Project Build Configuration

Example `build.gradle`:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}

tasks.test {
    useJUnitPlatform()
}
```

This file describes plugins, dependencies, repositories, and how tests are run. Because it is stored with the project, these rules can be shared via Git.

Project structure configuration such as including modules usually resides in **settings.gradle** or **settings.gradle.kts**. Gradle reads settings to determine which projects belong to the build, then evaluates the build scripts of the corresponding projects.

### 5.2. gradle.properties

Gradle supports **gradle.properties** files in several locations. Common locations:

```text
my-project/
├── gradle.properties
├── settings.gradle
├── build.gradle
└── ...

User home:
~/.gradle/gradle.properties
```

- The file in the project root is suitable for non-sensitive properties shareable in the repository.
- The file in Gradle User Home is suitable for user-specific properties.
- The file in the Gradle installation directory can provide installation-scoped configuration.

If the same property is declared in multiple `gradle.properties` files, Gradle applies precedence rules across locations. User-level `gradle.properties` in `GRADLE_USER_HOME` has higher precedence than the project root file; the project root has higher precedence than the Gradle installation file. Properties passed directly on the command line can override values declared in files.

Example `gradle.properties` in the project:

```properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
org.gradle.parallel=true
appPort=8080
```

The first two properties configure how Gradle runs; `appPort` is a project property that the build script can read.

Do not place real tokens or passwords in a committed `gradle.properties` file. If secret values are needed, use environment variables or a secret store.

### 5.3. Passing Project Properties with -P

Gradle supports project properties from the command line with **-P**:

```bash
./gradlew -PappPort=9090 run
```

In a Groovy build script, the property can be read with:

```groovy
def appPort = providers.gradleProperty('appPort').getOrElse('8080')

tasks.register('showAppPort') {
    doLast {
        println 'App port: ' + appPort
    }
}
```

When running:

```bash
./gradlew -PappPort=9090 showAppPort
```

the value `9090` is passed for this build invocation. If the property is absent, the example uses the default value `8080`.

Gradle also supports project properties via system properties prefixed with **org.gradle.project.**:

```bash
./gradlew -Dorg.gradle.project.appPort=9090 run
```

This differs from an arbitrary system property. The `org.gradle.project.` prefix tells Gradle to expose that system property as a project property.

### 5.4. Reading Environment Variables in Gradle

Build scripts can read environment variables via the `providers` API. Example:

```groovy
def apiUrl = providers.environmentVariable('API_URL')
    .getOrElse('http://localhost:8080')

tasks.register('showApiUrl') {
    doLast {
        println 'API URL: ' + apiUrl
    }
}
```

If `API_URL` is present, the script uses that value; otherwise, it uses the default local address.

Gradle also supports the **ORG_GRADLE_PROJECT_name** environment variable convention to supply project properties. For example, the variable:

```text
ORG_GRADLE_PROJECT_appPort=9090
```

can be read as the project property **appPort**. This mechanism is helpful in CI because pipelines can supply properties without writing them into project files.

Other common environment variables:

| Variable | Role |
|---|---|
| **JAVA_HOME** | Points to the Java installation used to launch Gradle |
| **GRADLE_USER_HOME** | Changes Gradle's user home directory |
| **GRADLE_OPTS** | JVM options for the Gradle client process |
| **ORG_GRADLE_PROJECT_name** | Supplies a project property named `name` |
| **CI** | Commonly set by CI systems to indicate the build is running in a CI environment; not a special property for all plugins |

### 5.5. JVM Configuration and System Properties

Gradle distinguishes project properties from JVM system properties. Examples:

- **-PappPort=9090** sets the `appPort` project property.
- **-Dorg.gradle.project.appPort=9090** sets a project property via a specially prefixed system property.
- **-Dfile.encoding=UTF-8** passes a system property to the JVM in the way Gradle supports.
- **org.gradle.jvmargs** in `gradle.properties` configures the JVM used by the Gradle daemon.

If a value is consumed by the build script, choose a project property or the appropriate Provider API. If it tunes the JVM, use the corresponding JVM mechanism. Do not confuse the two property types simply because both can be passed via command-line flags.

## 6. Precedence Order and Configuration Overrides

Multiple sources can supply the same value. When that happens, the build tool needs rules to decide the effective value.

However, **there is no single precedence order that applies to every configuration type in both Maven and Gradle**. Profiles, system properties, project properties, environment variables, settings, and JVM options are different mechanisms. Consider the specific property type and tool.

### 6.1. Practical Design Convention

You can apply the following design convention for a project:

1. Project files provide non-sensitive default values.
2. User configuration provides machine-specific settings such as proxies, mirrors, or caches.
3. The environment provides runtime-dependent values and secrets.
4. Command-line flags provide temporary overrides for testing or diagnostics.

This is a configuration organization convention for readability and maintainability, not a claim that every Maven or Gradle property strictly follows this exact order.

### 6.2. Specific Rules in Gradle

For **gradle.properties** files, Gradle checks configuration in user home, project root, and the installation directory; user home has higher precedence than project root, and project root has higher precedence than the Gradle installation.

For project properties, Gradle supports multiple ways to supply values:

- Command-line flag **-Pname=value**.
- System property **-Dorg.gradle.project.name=value**.
- Environment variable **ORG_GRADLE_PROJECT_name**.
- Properties in `gradle.properties`.

When determining which value is in effect, check the property type, the specific source, and the documentation for your Gradle version. If an important value is unexpectedly overridden, inspect both the project's `gradle.properties` and the one in `GRADLE_USER_HOME`.

### 6.3. Specific Rules in Maven

In Maven:

- The POM defines project configuration.
- Global settings and user settings are merged; user settings can override corresponding global settings.
- Profiles are activated by condition or via **-P**.
- User properties passed via **-D** can be used by plugins or POM expressions to override default values.
- Environment variables are used only when referenced by the POM, a plugin, or the application; not every variable automatically overrides every property.

If a value appears in the POM, profiles, and command line, examine how that property is consumed by the Maven model, plugin, or application. Do not mechanically apply a Gradle precedence order to Maven.

## 7. Example: One Project, Multiple Environments

Suppose an application has properties `app.port` and `app.environment`.

Default values in the POM or build script:

- Port: `8080`.
- Environment: `development`.

On a personal machine, a developer might change the port to avoid conflicting with another app. In CI, the pipeline might supply service URLs and tokens. In production, the deployment system supplies dedicated configuration.

A possible breakdown:

| Value | Local Development | CI | Production |
|---|---|---|---|
| Java toolchain | Per project configuration | Same required version | Per supported runtime |
| Port | `8081` | May not need a fixed port | Provided by environment |
| API URL | Local or mock server | Test endpoint | Production endpoint |
| Repository mirror | User configuration | CI mirror | Not needed at runtime |
| Access token | Unused or local token | CI secret | Deployment system secret |
| Log level | `DEBUG` | `INFO` | `INFO`/`WARN` |

The key point is that build artifacts should be produced according to clear rules, while required environment values can be supplied at runtime. Do not build different artifacts merely to change a URL or token if the application can safely receive configuration from its environment.

## 8. Example: Running the Same Command with Different Configuration

### 8.1. Gradle

Suppose `build.gradle` has:

```groovy
def appPort = providers.gradleProperty('appPort')
    .orElse(providers.environmentVariable('APP_PORT'))
    .getOrElse('8080')

tasks.register('showConfig') {
    doLast {
        println 'Effective app port: ' + appPort
    }
}
```

Run with the default:

```bash
./gradlew showConfig
```

Pass a project property directly:

```bash
./gradlew -PappPort=9090 showConfig
```

Or supply an environment variable:

```bash
APP_PORT=7070 ./gradlew showConfig
```

On Windows PowerShell:

```powershell
$env:APP_PORT = '7070'
.\gradlew.bat showConfig
Remove-Item Env:APP_PORT
```

In this example, the build script explicitly chooses the lookup order: project property first, environment variable second, default last. Because this logic is defined by the build script itself, readers can clearly tell which value wins in this example.

### 8.2. Maven

In the POM, a default property can be declared:

```xml
<properties>
    <app.port>8080</app.port>
</properties>
```

If a plugin or configuration uses that property, a different value can be passed:

```bash
./mvnw -Dapp.port=9090 package
```

To read an environment variable, the POM can reference:

```xml
<properties>
    <app.port>${"$" + "{env.APP_PORT}"}</app.port>
</properties>
```

Maven will interpolate the `APP_PORT` environment variable if present. If a fallback is desired, define an appropriate profile or default mechanism and verify the effective value during the build; do not assume `env` expressions automatically have a default.

## 9. User Configuration and Internal Repositories

In a development team, different machines may need to access the same dependency repositories through different proxies or mirrors.

Maven typically configures mirrors, proxies, and server credentials in `settings.xml`. Gradle can use repositories declared in build scripts or settings, while proxies and certain options can be placed in user home `gradle.properties` or JVM system properties.

For instance, one team member may need a proxy to reach the Internet while another does not. This is machine-specific configuration and should not force everyone to commit the same proxy into the project.

Conversely, if a project requires an internal repository to guarantee consistent dependency distribution, the team should document how to configure the repository and supply appropriate instructions or mirrors for CI.

Do not place credentials directly inside repository URLs or build scripts. In Maven, use a server `id` in `settings.xml`. In Gradle, read credentials from environment variables or a secret provider and use them only in tasks that need repository access.

## 10. JVM Configuration and Application Configuration Are Two Separate Layers

A common mistake is confusing build tool options with application configuration.

Examples:

- `JAVA_HOME` selects the Java installation used to launch the tool.
- `GRADLE_OPTS` or `MAVEN_OPTS` passes JVM options to the build tool process.
- `org.gradle.jvmargs` tunes the Gradle daemon's JVM.
- `-PappPort=9090` passes a project property to the build script.
- `APP_PORT` may be read by the application upon startup.
- `-Dapp.mode=dev` may be a system property read by the application via `System.getProperty`, depending on how it is forwarded to the application process.

A value may need to be forwarded from the build tool to the application process. Setting a property for Gradle does not automatically make that property visible to the Java application. For example, the `appPort` project property in Gradle is only available to the build script until the `run` task is configured to pass that value into the process environment or JVM arguments.

Similarly, a Maven user property passed to Maven does not by default become an environment variable inside a Java process launched by a plugin. Configure the plugin to forward the value properly.

## 11. How to Find the Effective Configuration

When a build produces different results on two machines, identify the actual configuration source instead of randomly editing multiple files.

### 11.1. With Maven

Useful commands:

```bash
./mvnw -v
./mvnw help:active-profiles
./mvnw help:effective-pom
./mvnw help:effective-settings
```

- **-v** reports the Maven and Java versions in use.
- **help:active-profiles** shows which profiles are active.
- **help:effective-pom** displays the POM after inheritance and configuration merging.
- **help:effective-settings** displays the effective settings after merging.

The `help` goals require the Maven Help Plugin to be downloadable. Output from `effective-settings` or `effective-pom` may contain internal paths or information that should not be shared publicly; inspect and mask sensitive details before sharing logs.

### 11.2. With Gradle

Useful commands:

```bash
./gradlew --version
./gradlew properties
./gradlew tasks --all
```

- **--version** reports the Gradle and JVM versions running.
- **properties** displays the project's properties.
- **tasks --all** lists tasks, including those not in the default groups.

The `properties` command may display values that the team does not want in logs. Do not run or share output containing secrets on public systems. If you need to diagnose a specific value, write a small task that prints only non-sensitive values or merely confirms whether a variable exists.

### 11.3. Comparing Environments

When two machines produce different results, record at a minimum:

- Maven or Gradle version from the wrapper.
- Java version running the build tool.
- JDK/toolchain version used for compilation.
- Profiles or project properties being passed.
- Relevant environment variables.
- Influential user settings or user `gradle.properties`.
- Repository mirrors and dependency caches if errors involve downloading libraries.

Do not collect all environment variables on a machine, as they may contain secrets. Inspect only variables directly relevant to the build.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Local machine builds, CI fails | CI lacks environment variables or user settings present on the personal machine | List required variables and settings explicitly; supply via CI secrets or pipeline config |
| Gradle uses an unexpected property value | `gradle.properties` in user home overrides the project property | Check `GRADLE_USER_HOME` and where the property is read |
| Maven downloads dependencies from a different repository | A mirror or profile in `settings.xml` is active | Inspect user/global settings and `effective-settings` |
| Maven profile is not activated | Wrong id, activation condition unmet, or missing `-P` | Check active profiles and Maven invocation |
| Application does not receive a project property | Property exists only in the build script, not forwarded to the app process | Configure the `run` task or plugin to forward via arguments, system properties, or environment |
| Secret appears in Git or logs | Secret value written to project files or printed to logs | Remove secret from shared config, revoke/rotate exposed secret, and use a secret store |
| Machines use different JDKs | `JAVA_HOME` or toolchain configuration differs | Specify the required JDK and configure toolchains/CI explicitly |
| Changing a config file produces no effect | Another source has higher precedence or the property is not read | Inspect effective configuration and exact property names |

## 13. Principles for Maintainable Configuration Organization

### Keep Defaults in the Project

Anything the team needs to know and reproduce should be described in the repository, such as plugin versions, Java release, dependencies, and build structure.

### Put Machine-Specific Values in User Configuration

Proxies, personal mirrors, caches, and private paths generally belong in user configuration. Avoid requiring team members to modify project files just to suit their machines.

### Supply Secrets Through Secure Channels

Never commit passwords, tokens, or private keys. Use protected environment variables, CI secrets, or the deployment environment's secret manager.

### Document Required Variables

The README should list variable names, meanings, dummy example values, and setup instructions for supported operating systems. Never put real secrets in examples.

### Choose Consistent Property Names

Use clear names like `appPort`, `apiUrl`, or `APP_PORT`. Avoid multiple near-identical names for the same concept across the POM, build script, pipeline, and application.

### Do Not Rely on Implicit Configuration

If a build only succeeds when a personal file exists, document that requirement or move the needed setup into the standard workflow. CI builds should be reproducible from the repository and declared input variables.

### Avoid Overriding the Same Value in Too Many Places

If `appPort` appears in the POM, profiles, environment, user settings, and command line without a clear convention, readers cannot tell which value is used. Define one default source and intentional override sources.

## 14. Key Takeaways

- Project files contain build rules and shareable defaults.
- Command-line flags are appropriate for single-run overrides or selections.
- Environment variables suit environment-dependent values and securely supplied secrets.
- User configuration suits proxies, mirrors, caches, and machine-specific settings.
- Maven uses POMs, profiles, `settings.xml`, user properties, and environment interpolation.
- Gradle uses build/settings scripts, `gradle.properties`, project properties, system properties, and environment variables.
- Maven `-D` sets properties; `-P` activates profiles.
- Gradle `-P` sets project properties; `ORG_GRADLE_PROJECT_name` provides project properties via environment.
- User configuration can cause results to differ from repository configuration.
- There is no single precedence order for all configuration types; inspect each tool's specific mechanism.
- Build tool properties do not automatically become configuration for the application process.
- Secrets must never be written to shared files or public logs.

## 15. Self-Check

1. Why shouldn't all project configuration be placed in a single file?
2. When should you use project configuration files, command line, environment variables, and user configuration?
3. For what different purposes does Maven use POMs and `settings.xml`?
4. How does Maven `-D` differ from `-P`?
5. How does Gradle read project properties from `-P` and `ORG_GRADLE_PROJECT_name`?
6. Why can `gradle.properties` in user home produce different results from another machine?
7. Why should Maven's `settings.xml` not contain real credentials in the repository?
8. Why doesn't a Gradle project property automatically appear in the application's `System.getenv`?
9. When a CI build fails due to missing configuration, which sources should you check?
10. Why can't a single precedence order be applied to all properties in Maven and Gradle?

When you can determine whether a value belongs in project files, the command line, environment variables, or user configuration—and know how to inspect effective values in Maven and Gradle—you have mastered the fundamentals of managing configuration sources in the build process.
