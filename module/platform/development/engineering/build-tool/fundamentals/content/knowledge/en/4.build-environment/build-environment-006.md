# User Configuration Directories, Cache Directories, and Project-Level Configuration

When running Gradle or Maven, the build tool does not just read source code and build descriptor files. It also reads configuration from the project, from the user account running the command, and from the machine's environment. At the same time, it stores downloaded or computed data in cache directories so subsequent builds are faster.

These locations have different scopes and purposes. Project-level configuration is usually shared via Git for the entire team to use. User configuration typically serves a single machine or account, such as credentials for accessing internal repositories. Caches contain data that can be regenerated or re-downloaded. Build outputs are artifacts produced from source code and configuration, such as Gradle's `build/` directory or Maven's `target/` directory.

Understanding the differences between these locations helps troubleshoot build errors, control dependencies, avoid committing sensitive data, and know which directories to delete or keep when cleaning up an environment.

## 1. Four Common Data Scopes

You can start by classifying the data that a build tool uses:

| Scope | Purpose | Examples |
|---|---|---|
| Project-level configuration | Describes how the project is built and shared team rules | `settings.gradle(.kts)`, `build.gradle(.kts)`, `gradle.properties`, `pom.xml`, `.mvn/` |
| User-level configuration | Customizes builds for the running account or machine | `~/.gradle/gradle.properties`, `~/.m2/settings.xml`, Maven `toolchains.xml` |
| Cache and downloaded data | Stores dependencies, build tool distributions, metadata, or reusable results | `~/.gradle/caches/`, `~/.gradle/wrapper/dists/`, `~/.m2/repository/` |
| Build outputs | Stores compiled classes, processed resources, reports, and project artifacts | `build/` in Gradle, `target/` in Maven |

For example, if a dependency fails to download, the cause may lie in the project's repository declaration, a mirror/proxy in user configuration, network connectivity, or cached data. If an application runs with the wrong configuration, inspect runtime configuration and arguments passed to the process; deleting the dependency cache usually does not solve that problem.

A useful principle is identifying **who owns the data** and **whether the data can be regenerated**:

- The project owns shared build configuration.
- The user or CI environment owns personal configuration, credentials, and local paths.
- The build tool manages caches and can regenerate most data inside them.
- Build tasks create outputs; outputs can usually be regenerated from inputs.

## 2. The Gradle User Home Directory

Gradle uses a user directory called **Gradle User Home**. This is where configuration, caches, Gradle Wrapper distributions, daemon logs, and data shared across multiple projects for the same user are stored.

By default, Gradle User Home is usually the `.gradle` directory inside the account's home directory:

```text
Linux/macOS:  ~/.gradle/
Windows:     %USERPROFILE%\.gradle\
```

The path can be changed using the `GRADLE_USER_HOME` environment variable or the `--gradle-user-home` (`-g`) command-line option. Example:

```bash
# Linux/macOS
export GRADLE_USER_HOME="$HOME/.gradle-company"
./gradlew build
```

```powershell
# Windows PowerShell
$env:GRADLE_USER_HOME = "$env:USERPROFILE\.gradle-company"
.\gradlew.bat build
```

When changing Gradle User Home, Gradle looks for configuration and caches in the new location. If that location does not yet have downloaded distributions or dependencies, the first build may have to re-download data.

### 2.1. Common Contents of Gradle User Home

The exact structure varies by Gradle version and features used, but usually includes the following components:

```text
~/.gradle/
├── caches/                 # Gradle dependencies, metadata, and cache data
├── daemon/                 # Logs and data related to the Gradle daemon
├── jdks/                   # JDKs provisioned by Gradle in certain configurations/toolchains
├── wrapper/
│   └── dists/              # Gradle distributions downloaded by the Wrapper
├── gradle.properties       # User-scope Gradle configuration
├── init.gradle(.kts)       # Init script, if configured by the user
└── init.d/                 # Additional init scripts, if any
```

Not every machine has all of these items. Gradle creates only the directories needed when the corresponding feature is used.

**`caches/`** stores reusable Gradle data, such as dependency metadata, downloaded artifacts, transform results, and build cache data depending on configuration. Subdirectories are often tied to Gradle versions or cache formats, so do not rely on a fixed internal directory name when writing operational instructions.

**`daemon/`** contains logs and data for the Gradle daemon. When a build encounters daemon-related errors, logs can help identify the JVM, launch arguments, or errors occurring while the daemon is running.

**`wrapper/dists/`** stores Gradle distributions downloaded by the Wrapper. As a result, subsequent runs do not need to re-download the same distribution if the data remains valid.

**`gradle.properties`** in Gradle User Home is user configuration. It can hold properties applying to multiple projects run by that account, such as proxy settings, daemon JVM args, or properties for personal environments. Keep in mind that user-scope properties can affect builds across multiple repositories.

**`init.gradle` and `init.d/`** allow users or organizations to add configuration logic applied when Gradle initializes. For example, an organization can use an init script to configure internal repositories or shared rules. Because init scripts can broadly affect every build for that user, check these scripts when debugging.

### 2.2. User Configuration in `gradle.properties`

A `~/.gradle/gradle.properties` file may contain properties such as:

```properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
org.gradle.parallel=true

# Property specific to the user's environment
companyRepositoryUrl=https://repo.example.com/maven-public
```

Build scripts can read a project property if the project is designed to use it. However, not every property in the file is a valid Gradle core setting; custom properties only take effect when build scripts or plugins read them.

A `gradle.properties` file can also live at the project root directory. These two files have different scopes:

- `project-root/gradle.properties`: configuration shipped with the project and usually shared via Git.
- `GRADLE_USER_HOME/gradle.properties`: personal configuration applied to the user's builds according to Gradle's property precedence rules.

With multiple definition sources, Gradle follows a precedence order. In general, values passed directly on the command line can override values in files; `gradle.properties` in Gradle User Home has higher precedence than the same-named file at the project root, and a file in the Gradle installation has lower precedence. When an exact conclusion is needed, verify the property type and input source rather than checking only one line in one file.

Do not put passwords, access tokens, or private keys into a committed `gradle.properties` file. If repository credentials are needed, obtain them from environment variables or a secret store and ensure build logs do not print secret values.

### 2.3. How Does Gradle's Cache Directory Differ from the Build Cache?

Two concepts that are easily confused are **Gradle's dependency/internal cache** and the **build cache**.

- The dependency cache stores resolved/downloaded dependency metadata and artifacts. It prevents Gradle from re-downloading every library on each build.
- The build cache stores outputs of tasks configured and marked as cacheable. When inputs match and cache conditions hold, Gradle can restore outputs without re-executing the task.

The build cache can use a local cache or a remote cache if configured by the project. Enabling `org.gradle.caching=true` enables using the build cache under the current configuration, but does not automatically make every task cacheable. A task needs an appropriate input/output model and must not exhibit behavior depending on undeclared external state.

Therefore, if a dependency fails to download, check the dependency cache and repositories. If a task re-runs even though inputs have not changed, check the build cache, task declarations, and the reason Gradle decided to execute the task.

## 3. Gradle Project-Level Configuration

Project-level files usually sit at the root of the Gradle build or inside the `gradle/` directory:

```text
project-root/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
├── gradle/
│   ├── libs.versions.toml
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
├── .gradle/                    # local build data, usually not committed
├── build/                      # build outputs, usually not committed
└── src/
```

**`settings.gradle(.kts)`** defines the build structure, root project, subprojects, and certain plugin/dependency resolution policies.

**`build.gradle(.kts)`** describes plugins, dependencies, source sets, toolchains, tasks, and build rules for the corresponding project. Multi-module projects may have build files at the root and in each module.

**`gradle.properties`** at the project root holds Gradle properties shared with the project. Only put values here that are suitable for all team members and CI to receive.

**`gradle/libs.versions.toml`** is the default Version Catalog, used to centrally declare aliases and plugin/dependency versions. It is a configuration source file managed in Git, not a cache.

**`gradle/wrapper/gradle-wrapper.properties`** specifies the Gradle distribution that the wrapper must run. Wrapper scripts and supporting files accompanying the project ensure everyone uses the right version.

### 3.1. The `.gradle/` Directory at the Project Root

The `.gradle/` directory in the project root stores local state and cache data related to the project's build. It can store metadata, file state, execution information, or acceleration data. This is data created and managed by Gradle, not the place to declare dependencies or canonical team configuration.

Do not confuse:

- `~/.gradle/`: Gradle User Home, shared across multiple projects for a user.
- `project-root/.gradle/`: local data tied to a specific project/build.
- `project-root/build/`: project task outputs, such as `.class` files, processed resources, JARs, and reports.

The root `.gradle/` directory is usually ignored in Git. If deleted, Gradle may need to rebuild state or re-run some work on the next build. Deleting it is not the same as deleting the entire shared dependency cache in Gradle User Home.

## 4. Maven User Directory

Maven uses a user configuration directory typically named `.m2` inside the home directory:

```text
Linux/macOS:  ~/.m2/
Windows:     %USERPROFILE%\.m2\
```

In this directory, Maven usually looks for user configuration and stores the local repository. Common entries include:

```text
~/.m2/
├── repository/          # local repository: downloaded or installed dependencies/artifacts
├── settings.xml         # user's Maven configuration
└── toolchains.xml       # declarations of available JDKs/toolchains, if present
```

Depending on installation options and environment layout, there may be additional files or directories. `~/.m2` is the default directory under the user's home, though Maven allows changing the local repository and specifying a different settings file.

### 4.1. User-Level `settings.xml`

Maven has two common settings scopes:

- **Global settings**: located in the `conf/` directory of the Maven installation.
- **User settings**: located by default at `${user.home}/.m2/settings.xml`.

Maven merges global settings and user settings; user configuration can override corresponding global configuration. You can specify another settings file when running Maven using `-s` (user settings) or `-gs` (global settings).

`settings.xml` can contain:

- Mirrors to route repository requests through an internal server.
- Server credentials to access repositories requiring authentication.
- Proxies for network connections.
- The local repository path.
- Profiles and settings-scoped profile activation.

Example configuring a custom local repository:

```xml
<settings>
    <localRepository>D:/maven-cache/repository</localRepository>
</settings>
```

Example configuring a mirror:

```xml
<settings>
    <mirrors>
        <mirror>
            <id>internal-mirror</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.com/maven-public</url>
        </mirror>
    </mirrors>
</settings>
```

When configuring server credentials, the `<id>` in `<server>` must match the id of the repository or mirror Maven uses. Do not commit real passwords or tokens in shared settings; supply them via a secret store or secure machine/CI mechanism.

### 4.2. `toolchains.xml`

Maven Toolchains lets a project request a specific tool type, usually a JDK, without directly depending on the JDK used to launch Maven. The `toolchains.xml` file usually resides in the `.m2` user configuration directory and declares toolchains installed on the machine.

Abbreviated example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>21</version>
            <vendor>any</vendor>
        </provides>
        <configuration>
            <jdkHome>C:/Program Files/Java/jdk-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

The project can configure the Maven Toolchains Plugin or an equivalent plugin to request a matching JDK. The `jdkHome` path must exist on the machine running the build; therefore, `toolchains.xml` is usually per-machine/per-user configuration, whereas the toolchain version requirement should be described in project configuration.

This helps separate the JDK running Maven from the JDK used for compile/test. If Maven is launched with JDK 21 while the project requests a different toolchain, the build can use the JDK selected via the toolchain for plugins supporting this mechanism.

### 4.3. Local Repository `~/.m2/repository`

The Maven local repository is where Maven stores artifacts downloaded from remote repositories as well as artifacts installed into the local repository, for instance via `mvn install`.

Illustrative structure:

```text
~/.m2/repository/
└── org/
    └── junit/
        └── jupiter/
            └── junit-jupiter/
                └── 5.11.0/
                    ├── junit-jupiter-5.11.0.pom
                    └── junit-jupiter-5.11.0.jar
```

Paths inside the repository are organized by Maven coordinates such as `groupId`, `artifactId`, and `version`. When a project declares a dependency, Maven checks the local repository for a matching artifact first; if missing or needing an update per policy, Maven can access remote repositories to download it.

The local repository is not merely a temporary cache: it also holds artifacts that a developer installed from another project on the machine using `mvn install`. If you delete the entire `repository/`, downloaded artifacts will need to be re-downloaded, and artifacts existing only locally may no longer be available for other projects to use.

You can change the local repository using the `<localRepository>` element in `settings.xml`, or by passing the system property `-Dmaven.repo.local=...` when running Maven. This is useful when wanting an isolated cache for a CI job, a different drive, or a test environment.

## 5. Maven Project-Level Configuration

A Maven project typically has a structure like:

```text
project-root/
├── pom.xml
├── .mvn/
│   ├── maven.config             # default options for the project's Maven commands
│   ├── jvm.config               # JVM options running Maven
│   ├── extensions.xml           # core-level extensions, if any
│   └── wrapper/
│       └── maven-wrapper.properties
├── mvnw
├── mvnw.cmd
├── .mvn/wrapper/                # may contain additional wrapper files depending on distribution type
├── .gitignore
├── src/
└── target/                      # build outputs, usually not committed
```

**`pom.xml`** describes the project, dependencies, plugins, properties, profiles, and module/parent relationships.

**`.mvn/maven.config`** holds default Maven command-line options applied to the project as supported by Maven. For example, a team can configure common flags used by every Maven invocation from the project root.

**`.mvn/jvm.config`** holds JVM arguments used when Maven launches, such as heap size or system properties. This configures the Maven process itself.

**`.mvn/extensions.xml`** declares Maven core extensions if the project needs to extend Maven behavior at the core level. Extensions have a broader scope of impact than ordinary plugins, so they should be managed and reviewed carefully.

**`.mvn/wrapper/`**, `mvnw`, and `mvnw.cmd` belong to Maven Wrapper, selecting the declared Maven version.

**`target/`** is the output directory typically containing bytecode, processed resources, test reports, and artifacts. It is not a configuration directory.

### 5.1. Profiles in POM vs. Profiles in Settings

Maven supports profiles to adjust configuration by condition or environment. Profiles can be declared in `pom.xml` or in `settings.xml`, but their scopes and sharing differ:

- A profile in POM is part of project configuration and can be shared via Git.
- A profile in settings belongs to the user environment or Maven installation, typically used for mirrors, repositories, or machine-specific values.

Profiles can be activated with `-P` when running Maven, or via activation conditions supported by Maven. Do not put all environment configuration into the POM if it contains private info or applies only to one machine.

## 6. Cache and Build Output Directories by Tool

Caches and outputs can both consume disk space, but their meanings differ.

| Item | Gradle | Maven |
|---|---|---|
| User data | Gradle User Home, default `~/.gradle/` | Maven user home, default `~/.m2/` |
| Downloaded dependencies | Caches in Gradle User Home | Local repository, default `~/.m2/repository/` |
| Wrapper build tool distribution | `~/.gradle/wrapper/dists/` | Typically stored under `.m2/wrapper/dists/` per wrapper config |
| Project-specific state/cache | `project-root/.gradle/` | Maven mainly uses the shared local repository and data in `target/`; plugins may have their own caches |
| Build outputs | `project-root/build/` | `project-root/target/` |
| User configuration | `~/.gradle/gradle.properties`, init scripts | `~/.m2/settings.xml`, `toolchains.xml` |
| Project configuration | Settings/build scripts, `gradle.properties`, wrapper files | `pom.xml`, `.mvn/`, wrapper files |

Exact locations can be changed using tool options or configuration. The table above describes common defaults to orient you when locating files.

### 6.1. Dependency Caching

On the first build, Gradle or Maven may need to download plugins, dependencies, and metadata from remote repositories. This data is stored in the cache/local repository so subsequent builds can reuse it.

If a build lacks network access, cached data can allow the build to proceed in some cases. However, offline mode works only when all required plugins, dependencies, and metadata are already present. If a single artifact is missing, the build will fail rather than automatically finding another source.

With Gradle, you can request offline mode:

```bash
./gradlew --offline build
```

With Maven:

```bash
./mvnw -o verify
```

These commands do not download new dependencies. They are useful for checking whether the current cache is sufficient, but do not replace configuring repositories or preparing dependencies for the build environment.

### 6.2. Build Output

Gradle usually places project outputs in `build/`; Maven usually places outputs in `target/`. These directories can contain:

- Compiled bytecode.
- Copied or filtered resources.
- Test results and reports.
- JAR/WAR or other artifacts.
- Intermediate files generated by plugins.

Build outputs belong to a project and can be regenerated by the corresponding tasks/lifecycle. Therefore, `build/` and `target/` are usually listed in `.gitignore`. If a project requires storing a special artifact, follow a dedicated release convention rather than committing all default outputs.

## 7. Where Is Configuration Read From and How Does Precedence Work?

A build can receive the same value from multiple sources: files in the repository, user files, environment variables, system properties, or command-line arguments. When the final value differs from expectations, identify which source is winning.

### 7.1. With Gradle

Gradle has multiple configuration sources:

- `settings.gradle(.kts)` and `build.gradle(.kts)` files define build structure and behavior.
- `gradle.properties` can reside in Gradle User Home, the root project, or the Gradle installation.
- Project properties can be passed with `-Pname=value`.
- System properties can be passed with `-Dname=value` or via Gradle-supported project property mechanisms.
- Environment variables can be read by build scripts or plugins.

For Gradle properties, sources have an order of precedence. In common cases, project property arguments on the command line take precedence over file values; `gradle.properties` in Gradle User Home takes precedence over the file in the root project, and the file in the Gradle installation has lower precedence. Distinguish project properties from system properties because their syntax and mapping rules differ.

Example passing a value at runtime:

```bash
./gradlew -PappVersion=2.0.0 build
```

If the build script reads `appVersion`, the value `2.0.0` can be used for this build without editing files in the repository. This is appropriate for certain CI values like versions or environment endpoints, provided the project defines the property clearly and the value is not a secret.

### 7.2. With Maven

Maven combines multiple configuration sources:

- `pom.xml` and parent POMs provide the project description.
- Global `settings.xml` provides configuration scoped to the Maven installation.
- User `settings.xml` provides user-scoped configuration and can override corresponding parts of global settings.
- Profiles can be activated by configuration or with `-P`.
- System properties can be passed with `-Dname=value`.
- Environment variables can be referenced in certain expressions and plugins.

Example passing a different local repository for a single run:

```bash
./mvnw -Dmaven.repo.local=/tmp/maven-repository verify
```

Example using a separate settings file:

```bash
./mvnw -s ci-settings.xml verify
```

The specified settings file must exist on the machine/agent running the build. If CI generates this file from a secret store, ensure its contents are not printed to logs or saved in public artifacts.

Do not assume every Maven setting is written in the POM. Mirrors, proxies, credentials, and local repositories often come from settings or the environment; this is why the same commit can work on one machine and fail on another.

## 8. How to Investigate Configuration- and Cache-Related Errors

When a build behaves differently between a personal machine and CI, locate the data before deleting caches or modifying build scripts.

### Case 1: Gradle Uses the Wrong Repository or Proxy

Check in order:

1. Repositories declared in settings or build scripts.
2. Whether `~/.gradle/gradle.properties` has user-level proxy or repository properties.
3. Whether Gradle init scripts in `~/.gradle/init.gradle` or `~/.gradle/init.d/` alter repositories.
4. Proxy environment variables and network configuration on the machine/CI.
5. Build logs to identify the actual repository URL being accessed.

If only one person encounters the error, configuration in that person's Gradle User Home or environment is an important place to check.

### Case 2: Maven Downloads Dependencies from an Unexpected Server

Check:

1. `repositories` in the POM and parent POM.
2. Global and user `settings.xml`, especially the `mirrors` section.
3. Mirror/server IDs and corresponding credentials.
4. Proxies or environment variables in the Maven execution environment.
5. Whether the local repository has stale artifacts or metadata needing an update.

You can use `-U` to ask Maven to check for updates to SNAPSHOT dependencies and related metadata per update rules. Do not use this option as a cure-all for every dependency error; first confirm the repository and access permissions are correct.

### Case 3: Build Fails After Changing JDK or Build Tool

Check both versions:

- The JDK running Gradle/Maven.
- The Gradle/Maven version selected by the wrapper.
- The JDK toolchain or compiler target required by the project.
- Whether plugin and dependency versions are compatible.

With Gradle, check the Gradle version and JVM in use with:

```bash
./gradlew --version
```

With Maven:

```bash
./mvnw --version
```

These commands identify which Java the build tool is running on and which tool version is used. If you need to know the specific compiler toolchain, inspect the configuration and logs of the corresponding task/plugin.

### Case 4: Build Fails Due to Corrupted Cache or Stale Metadata

Only consider refreshing the cache after confirming the error relates to cached data. For example, a partially downloaded artifact or corrupted metadata can cause builds to keep failing even when repositories and credentials are correct.

Lower-impact steps to try first:

- Re-run the build and see if the error reproduces.
- Request a dependency refresh using the build tool's mechanism when suspecting stale metadata.
- Delete the specific problematic artifact or sub-cache once its location is identified.
- Only wipe large caches or the entire user directory when you understand what data will need to be re-downloaded or rebuilt.

Do not delete the entire `~/.gradle` or `~/.m2` as a first reflex. Doing so can wipe out many downloaded dependencies, wrapper distributions, user configuration, and local-only artifacts, making subsequent builds slower or causing failures because needed data is missing.

## 9. Managing Data in Git and CI

When deciding whether a file should be committed, base the decision on its role:

| Location/File | Usually Committed? | Reason |
|---|---|---|
| Gradle settings/build scripts | Yes | Shared build description |
| Gradle wrapper scripts, JAR, and properties | Yes | Ensures everyone uses the same Gradle version |
| Gradle Version Catalog | Yes | Manages project dependencies/plugins |
| Root Gradle `gradle.properties` | Usually yes if it contains only shared config, no secrets | Shares build properties |
| `~/.gradle/gradle.properties` and personal init scripts | No | Belongs to user/machine config |
| `~/.gradle/caches/`, `~/.gradle/daemon/` | No | Local data managed by Gradle |
| Project `.gradle/` and `build/` | Usually no | Local state and regenerable outputs |
| Maven `pom.xml` | Yes | Describes project and dependencies |
| Maven Wrapper scripts and required wrapper files | Yes | Standardizes Maven version |
| Shared `.mvn/maven.config`, `.mvn/jvm.config` | Yes if suitable for all environments | Project-scope command/JVM configuration |
| `~/.m2/settings.xml`, `toolchains.xml` | No | User/machine-specific config; may contain credentials and local paths |
| `~/.m2/repository/` | No | Local repository and artifact cache |
| Maven `target/` | Usually no | Regenerable build outputs |

Some projects may choose differently, but need clear reasons and conventions. In particular, shared files should not contain disk paths that exist only on one member's machine or repository access tokens.

In CI, clearly separate:

- Build configuration pulled from the repository.
- Credentials supplied via secret store or environment variables.
- Caches saved/restored using CI mechanisms, keyed appropriately by OS, JDK, build tool, and required lock/config files.
- Outputs generated in the workspace and published as artifacts at the appropriate step.

CI caches shorten dependency downloads and build times, but are not the project's source of truth. If a cache is missing, a properly configured build must still be able to regenerate data from repositories and valid inputs.

## 10. Example: Same Project Running on a Personal Machine and CI

Suppose a team has a Gradle project that needs to download dependencies from a company repository. A sensible organization could look like:

```text
Repository (committed)
├── settings.gradle.kts       # build structure and repository policy
├── build.gradle.kts          # plugins, dependencies, tasks
├── gradle.properties         # shared values, no secrets
└── gradle/wrapper/           # Gradle version

Developer machine
└── ~/.gradle/
    ├── gradle.properties     # personal credentials/proxy if needed
    ├── caches/               # dependencies and caches
    └── wrapper/dists/        # downloaded Gradle distribution

CI agent
└── GRADLE_USER_HOME/
    ├── gradle.properties     # securely provisioned from secrets/env if needed
    ├── caches/               # isolated cache or restored from CI cache
    └── wrapper/dists/        # downloaded distribution
```

The personal machine and CI both pull build scripts and the wrapper from the same commit, so they use the same Gradle version and build rules. Credentials are supplied per environment. Caches may differ, but only affect performance and offline capability; they should not alter the dependencies or artifacts the build is expected to produce.

With Maven, the model is similar: POM and Maven Wrapper are committed; `settings.xml` and toolchains are provisioned for the user/CI; the local repository is cached per environment; `target/` holds build outputs.

## 11. Questions to Ask When You See a Directory

When encountering a directory named `.gradle`, `.m2`, `caches`, `repository`, `build`, or `target`, ask yourself:

1. Does this directory belong to the repository or reside in the user's home?
2. Does it contain human-managed configuration or build-tool-generated data?
3. Is the data shared across multiple projects or specific to one project?
4. If deleted, can the data be re-downloaded/regenerated? Would local-only artifacts or credentials be lost?
5. Does CI need to cache this directory, or only publish build outputs?

Answering these questions helps choose the right configuration location, know how to share across the team, and avoid overly broad cleanup actions.

## 12. Key Points to Remember

- Project-level configuration describes shared build behavior and is usually committed with source code.
- User-level configuration serves one account/machine's environment and may hold proxies, credentials, or local paths.
- Gradle User Home defaults to `~/.gradle`; it can be changed via `GRADLE_USER_HOME` or `--gradle-user-home`.
- Maven user settings default to `~/.m2/settings.xml`; the local repository defaults to `~/.m2/repository/`.
- Gradle's dependency cache and build cache serve different purposes; Maven's local repository stores both downloaded artifacts and locally installed artifacts.
- `project-root/.gradle/`, `build/`, and `target/` are local data/build outputs and usually do not need to be committed.
- Caches can speed up builds, but project configuration and dependencies must still be explicitly described for reproducibility.
- Do not delete an entire user directory without knowing what data is needed; do not commit secrets or personal config to the repository.

When investigating an unstable build, distinguish project configuration, user configuration, caches, and outputs. Then inspect the actual value sources Gradle or Maven is reading. This approach helps pinpoint root causes and keeps build environments reproducible across personal machines, CI machines, and team members.
