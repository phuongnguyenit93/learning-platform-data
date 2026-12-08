# Working Across Terminal, IDE, and CI Environments with Consistent Configuration

A Java project is commonly developed across multiple environments: developers run commands in a terminal, click Run or Build inside an IDE, and the CI system automatically compiles and tests after every commit or pull request. All three environments operate on the same source code, yet they may use different JDKs, Gradle/Maven versions, environment variables, working directories, and runtime configurations.

If each place picks its own set of settings, the project easily falls into the "works on my machine" trap: builds pass in the IDE but fail in the terminal, tests pass locally but fail on CI, or the application finds its config on a developer machine but fails to locate the file when deployed. To work reliably, determine which configuration serves as the project's canonical source, which configuration belongs to an individual or environment, and how tools consume them.

## 1. What Does Consistent Configuration Mean?

**Consistent configuration** means environments perform the same work based on the same controlled rules and inputs. It does not require developer machines and CI to have identical hardware, operating systems, or installation paths. What needs to remain stable are the factors that affect build outputs and application behavior.

A build configuration set typically includes:

- The Gradle or Maven version required by the project.
- The JDK version used to run the build and the target Java version of the source code.
- Managed plugins and dependencies along with their versions.
- Compilation, testing, packaging, and quality gate configurations.
- Profiles, environment variables, and properties used in each task.
- Working directories, resource paths, and how arguments are passed.
- Rules for obtaining secrets, credentials, and environment-specific settings.

For example, a team can agree to use the Gradle Wrapper, JDK 21 to run builds, Java 17 as the compiler toolchain, JUnit Platform to run tests, and a `build` task as the standard verification command. Personal machines may run Windows or Linux while CI runs Linux; the machines can still produce equivalent results if the relevant inputs are explicitly declared and controlled.

A high-level view:

```mermaid
flowchart TD
    A["Project configuration source"] --> B["Gradle/Maven Wrapper"]
    A --> C["JDK and toolchain rules"]
    A --> D["Dependencies and plugins"]
    A --> E["Standard build/test commands"]
    B --> F["Terminal"]
    C --> F
    D --> F
    E --> F
    B --> G["IDE"]
    C --> G
    D --> G
    E --> G
    B --> H["CI runner"]
    C --> H
    D --> H
    E --> H
    F --> I["Comparable results"]
    G --> I
    H --> I
```

Environments may have additional settings, but you must know which settings are shared and which take effect only locally.

## 2. Classifying Configuration: Shared, Local, and Environment-Specific

Before adjusting an IDE or CI, classify settings by ownership scope.

| Scope | Examples | Appropriate Place to Manage |
|---|---|---|
| Shared across project | Gradle Wrapper, Java toolchain, dependencies, test tasks, encoding | Build files committed to Git |
| Developer local | Local JDK installation path, personal proxy settings, IDE preferences | IDE settings, user-level Gradle/Maven config, or personal env vars |
| Runtime environment | Database URL, endpoints, log level, feature flags | Environment variables, secret store, or deployment config |
| Pipeline-specific | JDK installed on runner, caches, artifact permissions | CI workflow and runner configuration |
| Secrets | Tokens, passwords, private keys, repository credentials | Secret manager or CI secret store |

A setting should be placed in the smallest scope sufficient for its purpose. For instance, the Gradle version is a shared requirement so it is pinned in the Wrapper; the JDK installation path on each machine is local info; the database password is an environment secret. Putting all three into the same committed file blurs the boundary between project configuration and personal configuration.

### 2.1. Shareable Configuration Belongs in the Repository

Decisions affecting everyone should be expressed in version-controlled files. Common examples:

```text
project/
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
├── settings.gradle
├── build.gradle
├── gradle.properties
└── .github/
    └── workflows/
        └── build.yml
```

With Maven, the repository typically contains `mvnw`, `mvnw.cmd`, the `.mvn/wrapper/` directory, `pom.xml`, and possibly `.mvn/maven.config` or `.mvn/jvm.config` for appropriate options. These files help the team standardize how the build tool is invoked.

### 2.2. Local Configuration Should Not Be Forced on Everyone

An IDE might store a JDK path such as `C:\Program Files\Java\jdk-21` or `/usr/lib/jvm/jdk-21`. This path differs across machines, making it unsuitable to hard-code in shared build files. The project should declare the toolchain version; each machine provides a matching JDK or lets Gradle/Maven locate/download toolchains according to configured policy.

Similarly, personal proxies, cache directories, Docker daemon paths, or a user's default profile name should be configured at the user/IDE level whenever possible. If a setting is truly needed by everyone, turn it into documented project configuration with sensible defaults.

### 2.3. Environment Configuration Is Not Build Configuration

An application may run against a local, staging, or production database. Those endpoints and credentials generally should not be hard-coded into build scripts. The build creates the artifact; runtime receives environment configuration at startup. Separating these two moments lets the same tested artifact be deployed to multiple environments with appropriate configuration.

For example, a Spring Boot application can read `SPRING_PROFILES_ACTIVE` or `SPRING_DATASOURCE_URL` from the environment. The build script does not need the production database password to compile and run unit tests.

## 3. Standardizing Gradle/Maven Versions with Wrappers

A common reason a build passes on one machine and fails on another is that machines invoke different versions of the build tool. Gradle Wrapper and Maven Wrapper let a project specify the tool version directly inside the repository.

### 3.1. Gradle Wrapper

Gradle Wrapper consists of launch scripts, a helper JAR file, and Gradle distribution configuration. In `gradle/wrapper/gradle-wrapper.properties`, the project declares the distribution version, for example:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.5-bin.zip
```

Team members should run:

```bash
./gradlew clean build
```

On Windows:

```powershell
.\gradlew.bat clean build
```

This command uses the Gradle version specified by the Wrapper. Running `gradle build` directly may invoke a globally installed Gradle of a different version. In that case, the local build no longer accurately reflects the configuration CI uses.

The Wrapper alone does not guarantee everything matches. Machines still need a compatible JDK to launch Gradle, and dependencies/plugins still need to be resolved. Still, pinning the Wrapper version eliminates a major source of divergence and ensures CI uses the exact same tool as developers.

### 3.2. Maven Wrapper

Maven Wrapper plays a similar role. The project stores Maven version config in `.mvn/wrapper/` and provides `mvnw`/`mvnw.cmd` scripts.

Linux/macOS:

```bash
./mvnw clean verify
```

Windows:

```powershell
.\mvnw.cmd clean verify
```

If the project provides a Maven Wrapper, use it in documentation, IDEs, and CI. Having Maven installed globally on a machine is not a reason to bypass the project's Wrapper.

### 3.3. When Should You Update the Wrapper?

Upgrading Gradle/Maven affects the whole team. Update Wrapper files in an intentional change, re-run standard tasks, and document any new JDK requirements. Do not let individual developers upgrade globally installed versions and treat that result as the team baseline.

## 4. Standardizing JDK, Java Version, and Toolchains

"Java version" can refer to several different concepts. Without distinguishing them, an IDE might compile with JDK 21 while CI uses JDK 17, or Gradle runs on one JDK while the compiler uses another.

Three key pieces of information:

1. **JDK running the build tool:** the JDK launching Gradle/Maven and related processes.
2. **Java toolchain/compiler:** the JDK selected to compile or run tests per build configuration.
3. **Target Java release:** the language version and Java APIs that output bytecode is permitted to use.

These can match, though they do not have to. What matters is that the project publishes its requirements clearly and every environment respects them.

### 4.1. Gradle Java Toolchains

With Gradle, the Java plugin supports declaring toolchains. Example:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

This configuration requests a Java 21 toolchain for supported Java tasks. If the project wants to control the Java release level separately, it can configure `options.release` for `JavaCompile`:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}
```

In this example, the toolchain can supply a JDK 21 compiler while `--release 17` restricts the target language/APIs to Java 17. Pick values suited to your project's actual requirements; do not copy verbatim if your project uses a different baseline.

### 4.2. Maven Compiler Configuration

With Maven, you can declare the target Java version via the compiler release property, commonly combined with the Maven Compiler Plugin:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

`maven.compiler.release` instructs the compiler to produce bytecode matching the chosen Java release and restricts APIs accordingly. The JDK actually running Maven still needs to satisfy the requirements of the Maven and plugin versions in use. If the project needs a compiler JDK different from the JDK running Maven, configure Maven Toolchains and declare the corresponding toolchain.

### 4.3. Configuring JDKs in Each Environment

In the terminal, you can check:

```bash
java -version
javac -version
```

In PowerShell:

```powershell
java -version
javac -version
Get-Command java
Get-Command javac
```

These commands show the executables found by the shell via `PATH`. You can check `JAVA_HOME`:

```bash
echo "$JAVA_HOME"
```

```powershell
$env:JAVA_HOME
```

IDEs can use JDKs selected in Project SDK, Gradle JVM, or Maven runner. Some IDEs have a JDK setting for the project and a separate JVM setting for Gradle/Maven; inspect both. CI runners must install or select the right JDK and also use the project's Wrapper.

Do not look solely at `java -version` and conclude Gradle's compiler uses the same JDK. Check the toolchain configuration and actual build information. You can add a temporary diagnostic task or enable appropriate logging to see which compiler/launcher was chosen.

## 5. Using the Same Build Commands in Terminal, IDE, and CI

An effective way to reduce discrepancies is defining standard commands that all environments invoke. For example, a project might standardize on:

| Purpose | Gradle | Maven |
|---|---|---|
| Primary build and verification | `./gradlew clean build` | `./mvnw clean verify` |
| Run tests | `./gradlew test` | `./mvnw test` |
| Inspect tasks/projects | `./gradlew tasks` / `./gradlew projects` | Use appropriate goal/plugin or inspect reactor logs |
| Clean old outputs | `./gradlew clean` | `./mvnw clean` |

Standard commands should be documented in the README or contributing guide. When there are multiple modules, documentation should state which build root to run from and which task/module paths to select.

### 5.1. Terminal

The terminal is the most direct way to run the Wrapper and observe full logs. Example:

```bash
./gradlew clean build
```

Or:

```bash
./mvnw clean verify
```

On Windows, use the corresponding `.bat` or `.cmd` script. When a command fails, keep the exact command, working directory, JDK version, and first error message. These details help compare against the IDE and CI.

### 5.2. IDE

IDEs provide convenient editing, source navigation, debugging, and test running. However, an IDE may use an internal build mechanism or invoke Gradle/Maven. If its build mechanism differs from CI, results may differ too.

To improve consistency:

- Choose a Project SDK/JDK matching the project's requirements.
- Set an appropriate Gradle JVM or Maven runner JDK.
- Import the project from the exact directory containing the needed settings/POM.
- When verifying canonical build results, run the Gradle or Maven Wrapper task from the IDE tool window or integrated terminal.
- Re-sync the project after changing build scripts, dependencies, or toolchains.
- Check the Working directory in Run Configurations when the application needs to read relative paths.

With IntelliJ IDEA, you can configure the Gradle distribution to use the Wrapper and select the Gradle JVM in Gradle settings. With Eclipse/Buildship or VS Code, also verify the JDK and how extensions invoke the build tool. Menu names vary across IDE versions; the principle is that the IDE must import and execute the exact same project configuration.

IDEs can store personal settings inside `.idea`, workspace metadata, or separate settings files. Commit only files the team agreed to share; avoid committing absolute JDK paths or personal settings that break other machines.

### 5.3. CI

CI should reproduce the project's standard command from a clean checkout. Example GitHub Actions workflow for Gradle:

```yaml
name: Build

on:
  pull_request:
  push:
    branches: [ main ]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Build with Gradle Wrapper
        run: ./gradlew clean build
```

The JDK version in the example is illustrative; replace it with the version your project actually requires. If the build lives in a subdirectory, declare `working-directory` or invoke the Wrapper using an explicit path. For Maven, replace the final step with `./mvnw clean verify` and prepare Maven caching as needed.

CI may run on Linux runners while some developers use Windows. That is why you should avoid relying on absolute paths, OS-specific separators, inconsistent filename casing, or tools present only on a personal machine.

## 6. Environment Variables, System Properties, and Application Configuration

Environment variables allow supplying per-machine or per-environment values without editing source code. Java can read them via `System.getenv(...)`. System properties are passed to the JVM via `-D` options and read with `System.getProperty(...)`.

Example:

```java
String profile = System.getenv("APP_PROFILE");
String region = System.getProperty("app.region", "local");

System.out.println("Profile: " + profile);
System.out.println("Region: " + region);
```

On Linux/macOS:

```bash
APP_PROFILE=local java -Dapp.region=ap-southeast-1 -jar app.jar
```

On PowerShell:

```powershell
$env:APP_PROFILE = 'local'
java -Dapp.region=ap-southeast-1 -jar app.jar
```

Environment variable names are usually case-sensitive on Linux, while Windows follows different rules. To reduce surprises, teams should agree on variable naming conventions and avoid relying on unnecessary OS differences.

### 6.1. Separating Build Configuration from Runtime Configuration

The build needs to know what is required to compile and test. The runtime application needs endpoints, credentials, profiles, and behavior for the running environment. These two groups may overlap slightly, but do not mix all values into build scripts.

Example with Spring Boot:

```yaml
spring:
  datasource:
    url: ${APP_DATABASE_URL:jdbc:h2:mem:localdb}
    username: ${APP_DATABASE_USER:sa}
    password: ${APP_DATABASE_PASSWORD:}
```

The `APP_DATABASE_*` variables are supplied by the runtime environment. The default values in the example suit an illustrative local setup; real applications need safe and appropriate defaults. Never put production database passwords in committed YAML files.

Profiles such as `local`, `test`, `staging`, or `production` should represent real runtime behavior/configuration differences. Do not create a profile merely to work around a misconfigured JDK or build tool. Application profiles are also distinct from Maven profiles or Gradle properties; they operate at different layers.

### 6.2. Maven Profiles and Gradle Properties

Maven profiles can activate a group of build settings at runtime:

```bash
./mvnw -P integration-tests verify
```

Gradle can accept project properties:

```bash
./gradlew -Penv=local build
```

Build scripts can read that property and adjust tasks when truly needed. Clearly document which profiles/properties are used locally and in CI. Avoid always enabling a profile locally that CI does not enable, causing both places to compile or test with different configurations.

Gradle also has `gradle.properties` at the project or user level. Project files can be committed if they contain shared, non-sensitive values; user-level files usually live in Gradle User Home and serve personal configuration. Maven has user-level `settings.xml`, typically used to declare mirrors, server credentials, and repository settings. Do not commit passwords/tokens into these files.

## 7. Working Directories and Paths Must Be Explicitly Defined

A project can be invoked from a terminal at the repository root, from an IDE in a module directory, or from CI with a separately configured working directory. Relative paths can therefore point to different locations.

Check the current directory:

```bash
pwd
```

```powershell
Get-Location
```

In Java:

```java
System.out.println(System.getProperty("user.dir"));
```

If an application opens `config/app.yml` via a relative path, determine whether the file is searched relative to the CWD or an application-defined base directory. Do not assume relative paths are always resolved from the directory containing sources or JARs.

### 7.1. Choosing Project/Build Root Explicitly

With Gradle, `-p`/`--project-dir` specifies the project directory for Gradle to select the build:

```bash
./gradlew -p /work/project/backend build
```

With Maven, `-f`/`--file` specifies the POM:

```bash
./mvnw -f /work/project/backend/pom.xml verify
```

In CI, you can use `working-directory` for a step. In the IDE, check the imported project/module and the Run Configuration's Working directory. When writing scripts, determine the script's location or accept explicit input paths rather than depending on where the user opened their terminal.

### 7.2. Operating System Differences

Some errors appear only on Linux CI because the filesystem is case-sensitive. For example, importing `com.example.UserService` might work on a case-insensitive environment yet fail when the filename or package in the repository does not match exact casing.

Other points to watch:

- Path separators (`/` and `\`). Use `Path.resolve(...)` in Java instead of manual string concatenation.
- Execute permissions on shell scripts. The `gradlew` file on Unix needs the proper executable bit.
- Script file line endings (`LF`/`CRLF`). Can be enforced via `.gitattributes` when needed.
- Source/resource encoding. Declare UTF-8 explicitly when compiling and processing resources.
- Environment variable names and how shells set values.
- Auxiliary tools available on runners (Docker, Node, native compilers, etc.).

Do not force every machine to use the exact same installation paths. Standardize meaningful behaviors and let each environment supply appropriate local paths.

## 8. Encoding, Locale, Timezone, and Other Environmental Factors

Two machines using the same JDK and dependencies can still yield different results if their locale, timezone, or encoding differs. This often shows up in tests handling dates/times, decimal numbers, accented characters, or data formatting.

### 8.1. Encoding

Save source code and text resources in UTF-8. With the Gradle Java plugin:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
```

With Maven, you can declare:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Setting compiler encoding does not automatically fix files already saved in the wrong encoding. Editors, formatters, resource processors, and code generators must also be configured properly.

### 8.2. Locale and Timezone

Tests should not implicitly depend on the machine's locale or timezone if results need to be stable. For instance, formatting a date as `dd/MM/yyyy` can differ from US locale formatting; a test running near midnight can yield different dates between two timezones.

If business logic requires a standard timezone, specify it explicitly in code or runtime configuration, such as `ZoneId.of("UTC")` when data requires UTC. If system properties need to be set for the test JVM, configure them explicitly in the build and document why. Do not arbitrarily force a single timezone across the entire environment if the application must simulate real user timezones.

### 8.3. System Clock and External Data

Tests relying directly on `now()` can fail depending on when they run. Whenever possible, inject a `Clock` or a controllable time source into the logic under test. Integration tests relying on external services should have well-defined environments, test data, and timeouts.

Factors like network, DNS, proxies, TLS certificates, and repository access permissions also affect dependency resolution or service calls. CI must be provisioned with necessary access, without leaking credentials into logs or source code.

## 9. Dependencies, Caching, and Build Reproducibility

Consistent builds require the same source code to resolve predictable dependencies. Using dynamic versions or overly broad ranges means two builds run at different times can pick up different dependencies without changing source code.

Example declaring a fixed version:

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

The version in the example merely illustrates syntax. Real projects should manage versions centrally using version catalogs, dependency constraints, platforms/BOMs, or equivalent mechanisms. When high reproducibility is required, use Gradle dependency locking and checksum verification per project policy.

Maven can centralize version management via `dependencyManagement` or BOMs. Avoid letting each module declare inconsistent versions when they belong to the same system.

### 9.1. Caches Are Not the Source of Truth

Gradle and Maven can cache downloaded dependencies; Gradle also supports build caching for task outputs. Caching saves time, but should not become a hidden requirement causing builds to succeed only on machines with stale state.

Ensure the build can run in a clean environment with proper repository access. When suspecting a cache-induced error, try rebuilding with the appropriate flag, such as Gradle's `--refresh-dependencies` or Maven's `-U`, to check snapshot/release metadata updates as needed. Do not routinely wipe caches as a default step because it wastes time and can mask the real root cause.

### 9.2. Offline Mode

Gradle has `--offline` and Maven has `-o` to force using only dependencies already in the cache. This mode is helpful when working without network access, but succeeds only if all required dependencies/plugins were downloaded beforehand. Offline mode does not prove repository configuration on CI is correct.

### 9.3. Reproducible Builds

Builds are more reproducible when inputs are pinned or clearly recorded: commit, Wrapper version, JDK/toolchain, dependencies, plugins, profiles, and build arguments. Some archives also contain timestamps or metadata that cause two files to differ in checksum despite identical logical contents. Gradle can configure archive tasks to be reproducible; Maven can use `project.build.outputTimestamp` alongside supporting plugins. Verify the degree of reproducibility according to the artifact type and plugins used.

## 10. Secrets and Credentials: Same Access Method, Different Values by Environment

A build may need credentials to download dependencies from an internal repository or publish artifacts. The runtime application may need tokens to call services. These values must be provided through appropriate secret management mechanisms.

Best practices:

- Never commit passwords, tokens, private keys, or credential files to Git.
- Never write secrets directly into commands that might appear in shell history or process logs.
- Use the CI secret store or the organization's credential mechanism to supply values when needed.
- Scope token permissions strictly to the required repository, environment, and actions.
- Do not print environment variables containing secrets in debug logs.
- Maintain a process to rotate and revoke credentials when exposed or expired.

For example, GitHub Actions can pass a secret into a step by referencing a secret configured in the repository/environment:

```yaml
- name: Publish artifact
  env:
    REPOSITORY_TOKEN: ${{ secrets.REPOSITORY_TOKEN }}
  run: ./gradlew publish
```

The secret name in the example is a placeholder. Real configuration must create the secret in the CI system and grant it only to jobs that need to publish. Pull requests from forks usually cannot read repository secrets; pipelines should be designed so build/test steps do not require secrets if possible.

Local developers can supply credentials via password managers, environment variables, or user-level Gradle/Maven settings. User-level files must not be committed and should not be shared by sending files containing passwords over chat.

## 11. Example Setting Up a Unified Workflow for Gradle

Suppose a team adopts the following illustrative conventions:

- Gradle Wrapper is committed and is the sole documented way to invoke builds.
- JDK 21 runs Gradle.
- Java toolchain 17 is used for compilation.
- Source code and text resources use UTF-8.
- `./gradlew clean build` is the main verification command.
- Unit tests do not require credentials or production services.

A `build.gradle` snippet could look like:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

tasks.test {
    useJUnitPlatform()
}
```

This snippet illustrates toolchain and encoding settings. The Wrapper version is pinned in wrapper properties; JDK 21 must be installed or selected in terminal/IDE/CI to run the corresponding Gradle version. Compiler toolchain 17 must be available or provisioned per Gradle configuration.

### 11.1. Running in the Terminal

```bash
java -version
./gradlew --version
./gradlew clean build
```

On Windows:

```powershell
java -version
.\gradlew.bat --version
.\gradlew.bat clean build
```

`./gradlew --version` provides details on Gradle and the JVM running the Wrapper. If the details do not match, check `JAVA_HOME`, `PATH`, and how the terminal was initialized.

### 11.2. Configuring in the IDE

Import the project from the directory containing `settings.gradle`, select Wrapper as the Gradle distribution, and set the Gradle JVM according to build execution requirements. Verify the project's Java toolchain and the application's Run Configuration. Then run the `build` task from the IDE's Gradle tool window to compare with the terminal.

If the IDE uses an internal compiler for fast incremental builds, you can still use that feature during development. When verifying results equivalent to CI, run the exact Gradle task CI uses.

### 11.3. Running on CI

The workflow can select JDK 21 and run the Wrapper:

```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Build
        run: ./gradlew clean build
```

If caching is needed, configure the action or Gradle User Home cache per the CI platform's recommendations. Caching optimizes speed only; the build must still succeed when the cache is empty. If the project contains multiple builds in a monorepo, set `working-directory` or specify the appropriate build root.

## 12. Example with Maven

With Maven, a team can agree on using Maven Wrapper, compiler release, encoding, and the same lifecycle phase for verification.

Example properties in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Every environment runs the same command:

```bash
./mvnw clean verify
```

In the IDE, import the Maven project from the right POM, choose the JDK for the Maven runner, and re-sync the model whenever the POM changes. In CI, install a compatible JDK, check out source code, and invoke `./mvnw clean verify`. If using Maven profiles, pass the same required profiles locally and on CI, or document why the pipeline uses a different configuration.

Maven can read mirrors and credentials from `~/.m2/settings.xml`. That file belongs to user configuration, so two machines may use different repository mirrors. If the organization requires a shared mirror, document it or securely provision settings for CI; never put passwords in committed `pom.xml`.

## 13. Diagnosing When Local and CI Produce Different Results

When a command passes in the terminal but fails in the IDE or CI, do not start by changing multiple configuration files at once. Collect information layer by layer to find the impactful difference.

| Symptom | Points to Compare |
|---|---|
| `Unsupported class file major version` or Gradle/JDK compatibility error | JDK running build, Gradle Wrapper version, plugin versions |
| Compiler reports unsupported source/release | Java toolchain, compiler release, actual JDK |
| Unable to resolve dependencies | Repository/mirror, proxy, credentials, versions, network, and cache |
| Tests fail only on CI | Environment variables, profiles, timezone, locale, filesystem case sensitivity, test order, and external data |
| File not found | CWD, project root, relative paths, IDE/CI working directory |
| Runs locally, but CI lacks publish permission | Secrets/permissions, event triggers, and job token permissions |
| IDE builds fine, but Wrapper fails | IDE compiler vs. Gradle/Maven, runner JDK, import settings, and actual task |
| Build succeeds only when cache is warm | Undeclared dependency/plugin or unstable repository access |

A useful bug report should include:

- Exact command run and the directory it was executed from.
- Build tool version from the Wrapper.
- JVM version running the build and configured toolchain.
- Name of the failing task/phase and the first error in the log.
- Relevant profiles, arguments, and environment variables (with secret values redacted).
- Operating system and runner/IDE being used.

Do not send a full environment dump if it could contain tokens or passwords. Supply only the variable names and states needed for diagnosis.

### 13.1. Comparing Environments Systematically

You can create a task or script that prints only non-sensitive info such as Java version, Gradle/Maven version, OS name, default charset, and working directory. Using the same collection method locally and on CI surfaces differences faster.

Java example:

```java
System.out.println("java.version=" + System.getProperty("java.version"));
System.out.println("java.vendor=" + System.getProperty("java.vendor"));
System.out.println("os.name=" + System.getProperty("os.name"));
System.out.println("user.dir=" + System.getProperty("user.dir"));
System.out.println("file.encoding=" + System.getProperty("file.encoding"));
System.out.println("user.timezone=" + System.getProperty("user.timezone"));
```

These values describe only part of the environment. They do not replace inspecting toolchains, the dependency graph, build arguments, and IDE/CI configurations.

### 13.2. Separating Environment Errors from Source Code Errors

If a compile error is identical across all machines, the issue likely lies in source code or shared configuration. If only one environment fails, check differences in JDK, paths, permissions, environment, and dependency resolution first. However, do not assume an error occurring only on CI is a CI bug; CI may be exposing a hidden dependency or an uncommitted file that happened to exist on a personal machine.

A helpful test is running the build from a clean checkout or fresh clone using the published Wrapper and JDK. If that step reproduces the error, you have evidence the build still depends on undeclared local state.

## 14. Designing Shared Conventions for the Team

A team can record build conventions in the README or `CONTRIBUTING.md` so new members set up quickly and CI follows the same instructions.

The content should clearly state:

1. The JDK required to run the build tool.
2. The Java toolchain/release the project uses.
3. The Wrapper and pinned Gradle/Maven version.
4. Standard build, test, and verification commands.
5. The directory to stand in when running commands or flags to select the project root.
6. Required environment variables, their meaning, and how to supply values safely.
7. How to configure the IDE to use the Wrapper and right JDK.
8. How the equivalent runs in CI and where to view test/build reports.
9. Which external services are needed for integration tests and how to run tests without them.

There is no need to copy every personal preference into documentation. Record enough information for a newcomer to clone the repository, install the JDK, run the Wrapper, and execute the standard verification command.

### 14.1. A Short Example Guide in CONTRIBUTING.md

```markdown
## Build prerequisites

- Install the JDK version required to run the repository's Gradle Wrapper.
- Use the Java toolchain and release configured by the build.
- Run Gradle through the checked-in Wrapper.

## Verify changes

From the Gradle build root, run:

    ./gradlew clean build

On Windows, use:

    .\gradlew.bat clean build

Configure the IDE to use the Gradle Wrapper and the required Gradle JVM.
Do not commit local credentials or machine-specific JDK paths.
```

The snippet above is an illustrative template. Real documentation should state the project's actual JDK version, build root, task, and environment variable names.

## 15. Principles for Maintaining Consistency Over Time

- When changing the Wrapper or JDK baseline, update documentation and CI in the same change.
- When adding dependencies or plugins, manage versions through the project's shared mechanism.
- When adding tests requiring external services, document how to start those services and configure the tests clearly.
- When adding environment variables, document names, purposes, safe defaults if applicable, and how secrets are supplied.
- When changing working directories or module layout, update scripts and workflows referencing old paths.
- When CI fails, preserve logs and reports so the failure can be reproduced locally.
- Periodically review Wrapper, plugin, and dependency versions per the team's upgrade policy.
- Avoid creating a secret build command that works only inside an IDE or on one person's machine.

Terminal, IDE, and CI are three ways of interacting with the same project. The terminal lets you invoke commands directly and observe the shell environment; the IDE adds its own project, compiler, and working directory settings; CI provides an automated, clean environment with controlled permissions. When the Wrapper, toolchain, dependencies, build commands, paths, and configuration delivery are clearly specified, all three can execute the same workflow with predictable, reproducible results. Necessary environment-specific differences remain within their proper scope, keeping developer ergonomics smooth without sacrificing build reliability.
