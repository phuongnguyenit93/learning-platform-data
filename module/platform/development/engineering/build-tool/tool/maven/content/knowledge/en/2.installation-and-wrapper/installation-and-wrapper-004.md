# Maven Home, User Directory, and Configuration Locations

When a Maven project runs on machine A but fails on machine B, the cause often lies in **where Maven is launched from**, **which user's configuration Maven is reading**, or **which configuration applies to the project**. The three most commonly confused locations are the Maven installation directory (Maven Home), the user-specific directory (usually `~/.m2`), and the `.mvn` directory inside the project.

This article focuses on identifying each location, the roles of configuration files, how Maven uses them, and how to inspect the actual paths. Examples mainly apply to Maven 3.9.x; differences in Maven 4 are noted separately.

## 1. Three Configuration Scopes to Distinguish

| Scope | Typical location | Role |
| --- | --- | --- |
| **Installation / Maven Home** | `/opt/apache-maven-3.9.x` or `C:\tools\apache-maven-3.9.x` | Holds the Maven program, `bin/mvn` scripts, libraries, and **global** configuration in `conf/settings.xml`. |
| **User / User Home** | `${user.home}/.m2`, typically `~/.m2` | Per-user configuration such as `settings.xml`, `toolchains.xml`, and the dependency cache in `repository/`. |
| **Project** | `pom.xml` and `.mvn/` under the project root | Project definition and Maven invocation options shareable via Git; `.mvn/wrapper/` stores Maven Wrapper configuration. |

One machine can have **multiple Maven installations**, multiple OS users on the machine have **separate `.m2` directories**, and each Git repository can have its own `.mvn`. These are three independent concepts.

Example layout:

```text
/opt/apache-maven-3.9.x/            <- Maven Home (installed Maven distribution)
├── bin/mvn
├── conf/settings.xml               <- global settings
└── lib/

/home/lan/.m2/                       <- User Maven directory
├── settings.xml                    <- user settings (if present)
├── toolchains.xml                  <- JDK/toolchain descriptors (if present)
└── repository/                     <- default local repository

/home/lan/work/demo-app/             <- Project
├── pom.xml
├── mvnw                            <- wrapper script for Linux/macOS
├── mvnw.cmd                        <- wrapper script for Windows
└── .mvn/
    ├── maven.config
    ├── jvm.config
    ├── extensions.xml
    └── wrapper/maven-wrapper.properties
```

Optional files in the diagram do not necessarily exist in every project. Maven still runs without `~/.m2/settings.xml` or a `.mvn` directory.

## 2. Maven Home: The Maven Installation Directory

**Maven Home** is the root directory of an Apache Maven distribution. For example, if Maven is extracted into `C:\tools\apache-maven-3.9.x`, the launcher script is usually at `C:\tools\apache-maven-3.9.x\bin\mvn.cmd`, and the global configuration is at `C:\tools\apache-maven-3.9.x\conf\settings.xml`.

Common components:

- `bin/`: `mvn`, `mvn.cmd`, and helper scripts.
- `conf/settings.xml`: **global settings**, scoped to the Maven installation by default.
- `lib/`, `boot/`: libraries Maven needs to operate. Do not modify arbitrarily.
- `maven.home`: Maven system property referring to the actual installation directory in the running session.

### Identifying Which Maven Is Actually Running

On Linux/macOS:

```bash
command -v mvn
mvn -version
```

In Windows PowerShell:

```powershell
Get-Command mvn
mvn -version
```

In Windows Command Prompt:

```bat
where mvn
mvn -version
```

In the `mvn -version` output, look for the **Maven home:** line to find the directory of the running Maven instance; also inspect **Java version** and **Java home** to see the JVM in use. Displayed paths and versions depend on the machine, so do not memorize a fixed sample output.

The `MAVEN_HOME` environment variable is often used by scripts or IDEs to reference the Maven installation path. `M2_HOME` may appear in older guides, though it should not be treated as mandatory for all modern Maven versions. `PATH` determines which `mvn` command the shell finds first; thus setting `MAVEN_HOME` properly **does not guarantee** the intended Maven version is executed. Always verify with `mvn -version`.

**Distinguish from JDK:** `JAVA_HOME` points to the JDK, whereas Maven Home points to the Maven installation. They serve two different purposes. If using Maven Wrapper (`./mvnw` or `mvnw.cmd`), the project may launch a separate Maven distribution downloaded by the Wrapper, not necessarily the one found by `mvn` on `PATH`.

## 3. User Directory: `${user.home}/.m2`

`user.home` is a Java system property indicating the home directory of the account running Maven. This value typically corresponds to:

| Operating System | Typical location |
| --- | --- |
| Linux | `/home/username/.m2` |
| macOS | `/Users/username/.m2` |
| Windows | `C:\Users\username\.m2`, usually equivalent to `%USERPROFILE%\.m2` |

These are **defaults**, not hardcoded paths for every machine. CI runners, containers, processes running under service accounts, or custom JVM settings may use a different home than your interactive login account. `~` is shell shorthand for home; inside Maven/XML configuration, use the proper `${user.home}` property syntax or an absolute path when needed.

Inside `.m2`, the most important entries are:

- `settings.xml`: user-specific configuration, such as mirrors, proxies, repositories, profiles, and credentials.
- `repository/`: default **local repository**, where Maven caches downloaded artifacts and stores artifacts installed by goals like `install`; this is not the project source directory.
- `toolchains.xml`: describes JDKs/tools selectable by plugins during builds so compilation can use a different JDK than the one running Maven.
- `wrapper/dists/`: location where Maven Wrapper typically stores downloaded Maven distributions (configurable via Wrapper settings).

Not all of these files/directories exist immediately after installing Maven. `settings.xml` is **optional**; if absent, Maven uses defaults and other configuration sources.

### Local Repository Is Not Maven Home

By default, the local repository is located at:

```text
${user.home}/.m2/repository
```

For example, dependency `org.slf4j:slf4j-api:2.0.17` may be stored following the group/artifact/version layout:

```text
.m2/repository/org/slf4j/slf4j-api/2.0.17/
    slf4j-api-2.0.17.jar
    slf4j-api-2.0.17.pom
    ...
```

Maven uses this directory as a local artifact cache and store; remote repositories such as Maven Central or an enterprise repository manager are separate artifact sources. Changing `MAVEN_HOME` **does not** change the local repository. Nor should `.m2/repository` be committed to the project's Git repository.

To change the local repository for **one user**, edit `${user.home}/.m2/settings.xml`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <localRepository>/data/maven-cache</localRepository>
</settings>
```

Replace `/data/maven-cache` with a suitable writable absolute path; on Windows, you can use `D:/maven-cache`. To override temporarily for **a single command** without editing `settings.xml`:

```bash
mvn -Dmaven.repo.local=/data/maven-cache clean verify
```

The command above is only an example for a system with `/data/maven-cache`; Windows users should substitute a path on their machine. Do not confuse `-Dmaven.repo.local` with `MAVEN_HOME`.

## 4. Two `settings.xml` Files: Global and User

In Maven 3, there are two standard locations:

1. **Global settings:** `${maven.home}/conf/settings.xml`, serving as installation-level configuration.
2. **User settings:** `${user.home}/.m2/settings.xml`, serving as account-level configuration.

Maven merges configurations from both places; when properties conflict, **user settings take precedence** according to settings merge rules. This is not a whole-file replacement: sections are merged according to their semantics. Therefore, do not guess the outcome by looking at a single file; inspect **effective settings**.

`settings.xml` is suited for:

- `<localRepository>`: local artifact storage location.
- `<mirrors>`: redirecting repository requests to a mirror/repository manager.
- `<proxies>`: network proxy configuration.
- `<servers>`: repository/server credentials keyed by `id`, keeping real passwords out of `pom.xml`.
- `<profiles>` and `<activeProfiles>`: environment-dependent repository options and properties.

Declarations intrinsic to the **project itself** such as coordinates, dependencies, plugins, lifecycle, and release metadata belong in `pom.xml` or a shared parent POM, rather than hidden in machine-local settings.

### Example: Developer Accessing an Internal Repository

Example configuration in `~/.m2/settings.xml`, with illustrative URL and environment variable names:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <mirrors>
        <mirror>
            <id>company-mirror</id>
            <name>Company Maven mirror</name>
            <url>https://repo.example.com/repository/maven-public/</url>
            <mirrorOf>central</mirrorOf>
        </mirror>
    </mirrors>
    <servers>
        <server>
            <id>company-mirror</id>
            <username>${env.COMPANY_MAVEN_USER}</username>
            <password>${env.COMPANY_MAVEN_TOKEN}</password>
        </server>
    </servers>
</settings>
```

Meaning:

- `mirrorOf=central` instructs Maven to use this mirror instead of the repository with id `central`. To mirror other repositories as well, reconsider the `mirrorOf` pattern.
- `servers/server/id` must match the id of the repository/mirror requiring authentication; here, `company-mirror`.
- `${env.COMPANY_MAVEN_USER}` and `${env.COMPANY_MAVEN_TOKEN}` read values from the environment at runtime. The URL `repo.example.com` is only an example and must be replaced with the real endpoint.
- Do not commit a `settings.xml` containing credentials to a repository. For CI, use the CI platform's secrets management.

If you have no internal mirror, proxy, or custom requirements, the configuration above is **unnecessary**.

### Specifying a Different Settings File at Runtime

```bash
# Override user settings for this run
mvn -s /path/to/custom-settings.xml validate

# Override global settings for this run (depending on Maven CLI)
mvn -gs /path/to/global-settings.xml validate
```

`-s` (`--settings`) and `-gs` (`--global-settings` in Maven 3) select specific files. Maven needs a valid project/POM to run the `validate` goal; the example paths must be replaced with real files.

**Version note:** Maven 4 can also read `.mvn/settings.xml` at the project root. This project-shared settings file accepts only project-appropriate entries; Maven ignores user-bound settings such as `localRepository` and credentials. On Maven 3, do not assume `.mvn/settings.xml` replaces `~/.m2/settings.xml`.

## 5. `pom.xml` and `.mvn/`: Project-Level Configuration

`pom.xml` is the **Project Object Model**. It describes the project to build: `groupId`, `artifactId`, `version`, dependencies, plugins, modules, repositories, build profiles… This file belongs to the project source code and is normally committed to Git.

The **`.mvn/`** directory sits at the project root or multi-module root and contains files affecting *how Maven starts* for the project:

| File | Effect | Example |
| --- | --- | --- |
| `.mvn/maven.config` | Shared **Maven CLI arguments**. | `-B` (batch mode), `--fail-at-end`. |
| `.mvn/jvm.config` | **JVM options for running Maven**, not Maven goals. | `-Xmx1g`, `-Dfile.encoding=UTF-8`. |
| `.mvn/extensions.xml` | Declares core extensions to load into Maven startup. | Extensions configured by Maven coordinates. |
| `.mvn/wrapper/maven-wrapper.properties` | Selects the Maven distribution downloaded/used by the **Wrapper**. | `distributionUrl`. |

Example `.mvn/maven.config` in Maven 3.9+:

```text
-B
--fail-at-end
```

Each argument sits on its own line. Note: starting with Maven 3.9.0, arguments in `maven.config` must each be placed on a separate line; putting multiple arguments on one line as in some older Maven examples causes errors.

Example `.mvn/jvm.config`:

```text
-Xmx1g
-Dfile.encoding=UTF-8
```

`-Xmx1g` caps the maximum heap for the JVM running Maven; it **does not automatically** set heap for test processes or Java applications forked separately by plugins. JVM options in `MAVEN_OPTS` and `.mvn/jvm.config` can apply to the same session; when options overlap, precedence depends on the Maven version, so check your version and its documentation instead of guessing.

**Do not confuse `.mvn` with `.m2`**: `.mvn` belongs to the **project repository** and is usually shared via Git; `.m2` belongs to the **user account** and is usually not shared.

## 6. Maven Wrapper and Its Relationship to These Directories

Maven Wrapper consists of scripts at the project root (`mvnw`, `mvnw.cmd`) and configuration in `.mvn/wrapper/maven-wrapper.properties`. When running:

```bash
./mvnw -version
./mvnw clean verify
```

on Linux/macOS, or in Windows PowerShell:

```powershell
.\mvnw.cmd -version
.\mvnw.cmd clean verify
```

The Wrapper uses the Maven version described by `distributionUrl`; if needed, it downloads that distribution before executing. Downloads are typically stored under `~/.m2/wrapper/dists`, without modifying any `mvn` already installed on `PATH`. With newer Wrapper types like `only-script`, the project may **not contain** `maven-wrapper.jar`; the absence of the JAR is not an error by itself.

The Wrapper standardizes the **Maven version** across developer machines and CI, but still requires a suitable JDK. Nor does it turn user A's user settings into user B's user settings. Two people running the same `mvnw` can still use different mirrors, credentials, or local repositories because they have different `~/.m2/settings.xml` files.

When comparing, run `mvn -version` and `./mvnw -version` (or `.\mvnw.cmd -version`) **in the same project**. The two commands may print different versions and Maven Home paths; that is diagnostic data identifying the executed binary, not evidence of an error.

## 7. Related Environment Variables and Their Locations

| Variable / property | What does it control? | Remember |
| --- | --- | --- |
| `PATH` | How the shell finds the `mvn` command. | When multiple Maven installations exist, directory order in `PATH` matters. |
| `MAVEN_HOME` | References the Maven installation in certain scripts/tools. | Not a name for `~/.m2`; always confirm with `mvn -version`. |
| `JAVA_HOME` | JDK used by the Maven launcher when configured to use this variable. | Different from Maven Home; verify `Java home` in `mvn -version`. |
| `MAVEN_OPTS` | JVM options for running Maven. | E.g. `-Xmx1g`; do not put goals like `verify` here. |
| `MAVEN_ARGS` | Arguments for the Maven CLI since Maven 3.9.0+. | E.g. `-B`; distinct from JVM options. |
| `maven.repo.local` | Property specifying the local repository for a build session. | Can be passed via `-Dmaven.repo.local=...`. |
| `user.home` | Home determined by the JVM. | Base path for the default `${user.home}/.m2`. |

If an IDE uses its bundled Maven or Maven Wrapper while the terminal uses a system-wide installation, the "Maven Home" setting in the IDE may differ from `command -v mvn`. When diagnosing, inspect the **actual executable chosen by the IDE/CI**, rather than looking at a single environment variable.

## 8. Checking Effective Configuration in Order

Suppose you just changed a mirror or local repository directory, yet Maven still downloads artifacts from the old location. Follow this procedure inside the project directory:

**Step 1 — Identify the Maven and JDK being used.**

```bash
mvn -version
```

If the project has a Wrapper, also test `./mvnw -version` (Linux/macOS) or `.\mvnw.cmd -version` (Windows PowerShell). Confirm the exact Maven Home, Maven version, and Java home.

**Step 2 — Identify the home of the account running Maven.**

- Linux/macOS: `echo "$HOME"` usually shows the current shell's home.
- Windows PowerShell: `$env:USERPROFILE` usually shows the user profile directory.
- When running in CI, a container, or a JVM with custom properties, these values may not match Java's `user.home` property. In that case, inspect the actual Maven execution environment/process.

**Step 3 — Identify the effective settings.**

```bash
mvn help:effective-settings
```

This goal displays the configuration after Maven merges all applicable settings sources. The Maven Help Plugin may need to be downloaded on the first run if not yet in the local repository. Passwords are masked by default, though you should still review for sensitive data before sharing logs.

Compare `localRepository`, `mirrors`, `servers`, and `activeProfiles` against expectations. If your build command passes `-s` or `-gs`, pass **those same flags** when checking; otherwise, you are comparing two different configuration sessions.

**Step 4 — Separate project configuration from user configuration.**

- Check `pom.xml` when project-level dependencies/plugins/repositories have issues.
- Check `.mvn/maven.config` when Maven always receives extra flags.
- Check `.mvn/jvm.config`/`MAVEN_OPTS` when the JVM reports insufficient heap or startup errors.
- Check `.mvn/wrapper/maven-wrapper.properties` when the Wrapper selects the wrong Maven version.
- Check `~/.m2/settings.xml` and global `conf/settings.xml` when mirrors, proxies, credentials, or local repository are wrong.

**Step 5 — Edit only the appropriate configuration level.** Edit user settings if the issue affects one user; edit project configuration when build rules should be shared; edit global settings when an administrator truly intends to apply changes to that Maven installation. Re-run the build command and compare results.

## 9. Common Mistakes

1. **Putting `settings.xml` in the wrong place.** In Maven 3, `project/.mvn/settings.xml` is not a default user settings path; use `~/.m2/settings.xml` or pass `-s`. Maven 4 supports project settings, but restricts allowed configuration types.
2. **Changing only `MAVEN_HOME` and expecting `mvn` to switch versions.** The shell may still pick up a script from another Maven on `PATH`, or the IDE/Wrapper may use its own distribution.
3. **Confusing `JAVA_HOME` with Maven Home.** The JDK used to run Maven is a separate product from the Maven distribution.
4. **Editing `conf/settings.xml` and then switching machines.** That is configuration for a specific installation; when upgrading/extracting Maven into a new directory, previous edits do not carry over automatically.
5. **Assuming `.m2/repository` holds Maven configuration.** It primarily stores artifacts; mirrors, proxies, and credentials are configured via settings.
6. **Using `~` or relative paths in `localRepository`.** Use absolute paths or supported Maven property expressions like `${user.home}`; avoid assuming XML automatically expands shell shorthand.
7. **Wrong `id` in `servers`.** Credentials bind to the repository/mirror `id`; a mismatched id causes authentication failures even when valid credentials are entered.
8. **Putting secrets into `pom.xml` or Git.** Account-specific credentials belong in user settings or CI secrets; never place tokens in public project configuration.
9. **Deleting all of `~/.m2` to fix every error.** This can wipe configuration, toolchains, and caches, forcing builds to re-download massive numbers of artifacts. Target only specific artifacts/caches once the issue is identified.
10. **Comparing outputs from two different environments.** Terminal, IDE, containers, and CI may run as different users, JDKs, or Maven versions.

## 10. Knowledge Self-Check

**Scenario A:** Two developers clone the same project with identical `pom.xml` and `mvnw`; one downloads dependencies via an internal repository, while the other downloads directly from Maven Central. Inspect `~/.m2/settings.xml`, mirrors, and the account running Maven on each machine before concluding `pom.xml` differs.

**Scenario B:** To make all team members use `-B` when building the project, put this flag in `.mvn/maven.config`. To set heap for the JVM running Maven, use `.mvn/jvm.config` or the corresponding JVM configuration; do not pass `-Xmx` as a Maven goal.

**Scenario C:** Running `mvn` shows Maven Home at `C:\tools\apache-maven-A`, while `.\mvnw.cmd` reports a different Maven Home. This can be normal behavior: `mvn` uses the installation on `PATH`, while the Wrapper uses the distribution configured in the project.

## Official References

- [Apache Maven – Configuring Maven](https://maven.apache.org/configure.html): `MAVEN_OPTS`, `MAVEN_ARGS`, `.mvn/maven.config`, `.mvn/jvm.config`, extensions.
- [Apache Maven – Settings Reference](https://maven.apache.org/settings.html): global/user settings, mirror, proxy, server, profile, local repository.
- [Apache Maven – Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html): `toolchains.xml` and JDK toolchains.
- [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/): Wrapper, `distributionUrl`, and distribution cache.
- [Apache Maven Help Plugin – effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html): viewing the actual merged settings configuration.
