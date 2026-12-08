# Installation-Level Settings, User-Level Settings, and Merged Configuration in Maven

## 1. Why Does Maven Need `settings.xml` Besides `pom.xml`?

A Java project using Maven typically has a `pom.xml` to define **project identity, dependencies, plugins, and build instructions**. However, Maven itself also needs to know about **the runtime environment**: where the local repository resides, whether to route through a proxy, which mirror to download artifacts from, and which credentials to use for private repositories.

Settings specific to an **installation machine or user** should not be copied into the project's shared POM. That is the purpose of **`settings.xml`**.

This lesson focuses on three concepts:

1. **Installation-level settings (global/installation settings):** default configuration for a Maven installation.
2. **User-level settings (user settings):** personal configuration for the user running Maven on that machine.
3. **Effective settings:** the configuration Maven actually sees after **merging** the applicable settings and resolving effective values.

You will learn the file locations, precedence rules, how to use `-s` and `-gs`, how to inspect `help:effective-settings`, and how to diagnose why one machine builds while another does not.

> **Example scope:** the two-level rules below reflect the familiar Maven 3.x model. Maven 4 adds several configuration mechanisms, including project settings at `.mvn/settings.xml` in supported versions. Therefore, with Maven 4, check the documentation for your **exact version** before asserting the complete precedence order.

## 2. Three Common Configuration Levels: Project, Installation, User

### 2.1. Project Configuration — `pom.xml`

`pom.xml` lives inside the project and is usually committed to Git. It describes:

- `groupId`, `artifactId`, `version`, `packaging`;
- `dependencies`, `dependencyManagement`;
- `build/plugins`, compiler/test/packaging settings;
- project-related repositories when appropriate;
- profiles and shareable build configuration.

The POM should strive to be **portable**: anyone cloning the repository should understand how to compile and test without copying developer-specific paths or passwords.

### 2.2. Installation-Level Configuration — Global Settings

For Maven 3, the default path is:

```text
${maven.home}/conf/settings.xml
```

That is, the `conf/settings.xml` file inside the **Maven distribution directory currently being used**, not necessarily the Java code directory and not necessarily matching `JAVA_HOME`. For example, if Maven 3.9.x is installed at `C:\tools\apache-maven`, the global file is typically `C:\tools\apache-maven\conf\settings.xml`.

Global settings is suitable for values shared across a Maven installation, such as a repository/mirror policy managed on an image or build machine. When **upgrading or switching Maven installations**, the global file may differ; do not assume multiple Maven installations on the same machine share one global settings file.

### 2.3. User-Level Configuration — User Settings

Default path:

```text
${user.home}/.m2/settings.xml
```

On Linux/macOS, the path usually corresponds to `~/.m2/settings.xml`. On Windows, it typically sits inside `.m2` under the home directory of the account running Maven.

User settings usually holds **single-user** customizations: a custom local repository, proxy, server credentials, mirrors, profiles, and `activeProfiles`. This file is **not required to exist**: if missing, Maven still uses defaults and any available global configuration.

Especially in CI, the "user" may be a **service/runner account**, not the interactive desktop account. Look up the `user.home` of the **actual Maven process** rather than guessing from a login name.

### 2.4. Comparison Table

| Criterion | `pom.xml` | Global `settings.xml` | User `settings.xml` |
| --- | --- | --- | --- |
| Scope | One project / POM inheritance chain | Maven installation | Account running Maven |
| Maven 3 location | Project | `${maven.home}/conf/settings.xml` | `${user.home}/.m2/settings.xml` |
| Commit with source? | Usually yes | No | No; especially when containing credentials |
| Controls build dependencies/plugins? | Yes, directly | Does not replace POM | Does not replace POM |
| Can configure mirrors, proxies, server credentials? | Should not store credentials in POM | Yes | Yes |
| If both settings define the same value? | Not part of settings merge | Baseline | User settings **takes precedence** on conflict |

**Two `settings.xml` files are not two projects, nor parent/child POMs**, and Maven does not use `<parent>` to merge them. `settings.xml` configuration has its own XML schema, distinct from a POM.

## 3. Important Sections in `settings.xml`

A `settings.xml` has root `<settings>`, with common element groups:

| Element | Purpose |
| --- | --- |
| `<localRepository>` | Path to local Maven repository; typically defaults to `${user.home}/.m2/repository` |
| `<offline>` | `true` to run offline; defaults to `false` |
| `<interactiveMode>` | Whether Maven may prompt the user when needed |
| `<pluginGroups>` | Additional groupIds searched when invoking goals by short prefix |
| `<servers>` | Credentials and connection configuration for servers/repositories by `id` |
| `<mirrors>` | Routes requests to a mirror for one or more repositories |
| `<proxies>` | Proxy used when Maven makes network connections |
| `<profiles>` | Environment-specific properties/repositories/pluginRepositories |
| `<activeProfiles>` | List of profile IDs enabled by default |

**Settings profiles have a limited scope.** In Maven 3, a profile declared in `settings.xml` is only meant to contribute elements related to properties, repositories, and pluginRepositories; it is **not the place to declare full `<build>`, `<dependencies>`, or plugin executions** like a POM profile. When shared company build rules are needed, use a **parent POM** or an appropriate project-configuration sharing approach.

### 3.1. `<servers>` and Mirrors/Repositories Must Match `id`

For example, an internal repository requiring authentication: a POM, profile, or settings file may declare a repository with `id=company-releases`. If Maven uses a mirror with `id=company-mirror`, credentials must be linked to the **ID of the server/mirror actually selected**, not inferred from a URL or `artifactId`.

Example of an **illustrative snippet, not a standalone file**:

```xml
<servers>
    <server>
        <id>company-mirror</id>
        <username>your-login</username>
        <password>DO_NOT_STORE_REAL_PASSWORD_IN_EXAMPLES</password>
    </server>
</servers>
```

Do not replace placeholders with real credentials or push files containing passwords to Git. Use CI secret/credential management and the password encryption approach supported by your Maven version. **Settings can contain sensitive information**, so restrict read permissions and control debug logs.

### 3.2. `<mirrors>` Is Not Synonymous with `<repositories>`

`<mirror>` has `<id>`, `<url>`, and `<mirrorOf>` to redirect selected repositories. It does not create repository contents, grant permissions, or turn an unreachable address into real artifacts.

Example for an organization with a repository manager:

```xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <url>https://repo.example.invalid/maven</url>
        <mirrorOf>*</mirrorOf>
    </mirror>
</mirrors>
```

This is an **illustrative XML snippet**; the `example.invalid` URL is intentionally unusable and is **not** part of the runnable practice in Section 5. In real environments, use the official URL provided by your administrators. `mirrorOf=*` is broad and can affect every repository Maven tries to access; do not apply it indiscriminately to every machine.

### 3.3. `<profiles>` and `<activeProfiles>`

A settings profile is a way to enable repositories or properties per environment:

```xml
<profiles>
    <profile>
        <id>internal-repo</id>
        <repositories>
            <repository>
                <id>internal-releases</id>
                <url>https://repo.example.invalid/releases</url>
            </repository>
        </repositories>
    </profile>
</profiles>
<activeProfiles>
    <activeProfile>internal-repo</activeProfile>
</activeProfiles>
```

These two sections are **illustrative snippets**, and placeholder URLs are not used in the runnable exercise. If a profile is not activated, the repositories/properties defined inside it do not automatically take effect.

You can also select a profile via `-P profile-id`. To inspect currently active profiles, use the Maven Help Plugin. Remember that **profiles in settings** and **profiles in a POM** participate in different processing stages; do not merge them into a blanket assumption that "settings always overrides POM in every case."

## 4. Merged Configuration: How Does Maven Process Two Settings Files?

In the typical Maven 3 model:

```text
Global settings                     User settings
${maven.home}/conf/settings.xml      ${user.home}/.m2/settings.xml
            \                            /
             \                          /
              +---[Maven settings merge]+
                            |
                            v
                   Effective settings
                            |
                            v
         Artifact resolution / plugins / profiles
```

Official Maven documentation states clearly: **if both global settings and user settings exist, Maven merges them, with user settings taking precedence where conflicts occur**.

Do not misinterpret this operation as "read user settings and completely discard global settings." Configurations present only in global can still appear in effective settings, provided they are not replaced by another value or affected by specific merge logic.

### 4.1. Single Elements: User Overrides When Declared in Both

Suppose global settings contains:

```xml
<offline>true</offline>
<interactiveMode>false</interactiveMode>
```

In user settings, you write:

```xml
<offline>false</offline>
```

Expected result in effective settings:

- `offline=false` because **user overrode** global.
- `interactiveMode=false` because user did not declare a different value, so the global value remains in effect.

If global defines `localRepository` as path A and user defines it as B, effective settings selects **B**. However, if user configuration **does not exist**, the global value or Maven default continues to be used.

### 4.2. Element Lists: Check `id` and Merge Rules

Groups such as `servers`, `mirrors`, `proxies`, and `profiles` are **collections** with entries distinguished by `id`. When merging, Maven can retain non-conflicting entries from both levels, while entries with duplicate keys follow precedence/merge rules for that element type. **Do not assume** Maven simply takes all XML lines from user and appends them verbatim after global, or always replaces the entire list just because user declares one entry.

A conceptual example:

- Global defines server `id=ci-readonly` and server `id=shared-repo`.
- User defines server `id=shared-repo` to supply personal credentials.
- Effective settings should be inspected to verify which entry `shared-repo` uses and whether `ci-readonly` is preserved.

In teams with multiple configurations, **rely on `help:effective-settings` to inspect the actual result**, especially when mirrors/proxies/profiles share an `id` or change across Maven versions.

### 4.3. Why File Order on Disk Is Not Enough

Maven execution results can also be influenced by:

- **`-s` / `--settings`:** selects an alternative user settings file instead of the default.
- **`-gs` / `--global-settings`:** selects an alternative global settings file instead of the default.
- **`-o` / `--offline`, `-P`:** runtime/profile options passed on the command line.
- **`MAVEN_ARGS` (Maven 3.9+)** or `.mvn/maven.config`: can inject extra command-line arguments depending on the environment/project.
- **Maven Wrapper (`mvnw`)**: may use a different Maven distribution than the system `mvn` command, so global settings may change as well.
- **POM and active profiles:** affect selected repositories, plugins, and dependencies; overall build behavior cannot be inferred from the two settings files alone.

Therefore, **effective settings does not mean effective POM**; both the active configuration and the actual command invoked must be checked when investigating environment issues.

## 5. Safe Practice: Merging Two Files Without Modifying Real Settings

This example uses **two simulated global/user files** inside a learning directory and points to them with `-gs`/`-s`. It does not require editing `conf/settings.xml` in your Maven installation or your real `~/.m2/settings.xml`.

You need JDK 17+, Maven 3.9.x, a terminal, and repository connectivity the first time Maven downloads plugins. Create this structure:

```text
settings-lab/
├── global-demo.xml
├── user-demo.xml
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/example/settingslab/App.java
```

### 5.1. `global-demo.xml` — Simulating Installation Level

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <localRepository>${user.home}/.m2/settings-lab-global-repo</localRepository>
    <offline>true</offline>
    <interactiveMode>false</interactiveMode>
</settings>
```

This is a complete XML settings file. If only this file were applied, Maven would run offline, not prompt the user, and use a dedicated local repository at the global demo path.

### 5.2. `user-demo.xml` — Simulating User Level

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <localRepository>${user.home}/.m2/settings-lab-user-repo</localRepository>
    <offline>false</offline>
</settings>
```

User settings resets the local repository and enables online mode. It **does not declare** `interactiveMode`, so the global value is preserved.

### 5.3. `pom.xml` — Standalone Java 17 Project

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>settings-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The POM contains no fake repository URLs, passwords, or machine-specific settings. The Java class itself does not need to know about the settings files; Maven uses them to determine the build environment.

### 5.4. `src/main/java/com/example/settingslab/App.java`

```java
package com.example.settingslab;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Maven settings lab OK");
    }
}
```

This is a complete Java program compatible with JDK 17. Its only role is to verify that the artifact compiled and runs; it does not display effective settings itself.

### 5.5. Displaying Effective Settings Across Both Levels

Open a terminal in the `settings-lab` directory (containing `global-demo.xml`, `user-demo.xml`, and `pom.xml`):

```bash
mvn -version
mvn -gs global-demo.xml -s user-demo.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings -DshowPasswords=false
```

CLI flags:

- `-gs global-demo.xml`: **selects the global settings file** in the lab directory instead of the default global file.
- `-s user-demo.xml`: **selects the user settings file** in the lab directory instead of the default user settings.
- Goal `help:effective-settings`: prints the merged Maven configuration (invoked here using full plugin coordinates and an explicit version).
- `-DshowPasswords=false`: instructs the Help Plugin **not to display passwords**; this is also the goal's default value.

Look for the following fields in the effective settings output (`${user.home}` may have been expanded to the actual absolute path):

```xml
<localRepository>.../.m2/settings-lab-user-repo</localRepository>
<offline>false</offline>
<interactiveMode>false</interactiveMode>
```

These three lines are an **abbreviated illustrative snippet**, do not necessarily appear consecutively, and are not a complete XML file. `...` is a path placeholder notation, **not** something to type into real settings.

You have just verified:

1. User settings overrides `localRepository` from `settings-lab-global-repo` to `settings-lab-user-repo`.
2. User settings overrides `offline=true` to `offline=false`.
3. Global settings still contributes `interactiveMode=false` because user did not declare that element.

**Note when running:** because `user-demo` chooses a dedicated local repository, on the first run Maven may need to download the Maven Help Plugin/compiler/JAR plugin from remote into this repository, even if you already downloaded them into `~/.m2/repository`. This is a consequence of changing the local repository, **not** an effect of merging `pom.xml`.

### 5.6. Building and Running the Program with the Same Effective Settings

Still in the `settings-lab` directory:

```bash
mvn -gs global-demo.xml -s user-demo.xml clean package
java -cp target/classes com.example.settingslab.App
```

The Maven command uses the **same two settings files** as when inspecting effective settings. When online and able to download plugins, Maven compiles `App.java`, produces `target/classes/com/example/settingslab/App.class`, and packages `target/settings-lab-1.0.0.jar`. Maven logs vary across machines.

**Exact** stdout of the Java command:

```text
Maven settings lab OK
```

If you prefer not to create a new local repository under `~/.m2`, use a separate demo path appropriate for your OS. Do not accidentally alter or delete the real local repository used by other projects.

### 5.7. Immediately Observing User Precedence

Temporarily change `<offline>false</offline>` in **user-demo.xml** to `<offline>true</offline>`, then re-run the effective settings goal. The displayed value will change to `offline=true`. When offline, Maven can only use plugins/dependencies already cached in the selected local repository; if not sufficiently cached, some goals may fail. Restore `false` after the experiment.

Next, try deleting **only the `<interactiveMode>false</interactiveMode>` element** from the global demo. Effective settings will revert to the default or a value applied from another source, if any. This experiment helps distinguish **override** from **fallback**.

## 6. What Happens When Mirrors, Servers, and Profiles Exist at Both Levels?

Enterprise setups are typically more complex than `offline` and `localRepository`:

- Global settings on a CI image has an organization-managed mirror.
- A developer's user settings has a proxy for working on a different network.
- Some server credentials reside in user settings or are supplied via a CI secret mechanism.
- Profiles define multiple repositories for different environments.
- CLI enables/disables profiles with `-P`; Maven Wrapper may use a different distribution.

As a result, the same repository may build on machine A, while machine B reports `401`, `403`, `Could not find artifact`, or fails to download plugins.

### 6.1. Example of Two Mirrors Sharing the Same `id`

If global and user both contain `<mirror><id>company-mirror</id>...` but declare different URLs, **inspect effective settings** to determine which mirror configuration is actually selected. Do not look only at the global file and assume Maven definitely uses global's URL. In the two-level merge model, user settings takes precedence on conflict, but mirror selection **also depends on `mirrorOf`, mirror order/selection logic, and present repositories**.

Similarly, `server` entries with the same `id` do not simply "combine passwords"; inspect the resulting entry and credential validity for your Maven version. **Never print credentials in plaintext** to "test merging" when all you need is the ID or URL.

### 6.2. Profiles in Settings Are Environment Config, Not a Full Project Replacement

A profile in user settings can add an internal repository only for machines with access. A profile in global settings can apply across all build agents. Yet which profiles are active also depends on `<activeProfiles>`, activation conditions, and CLI `-P`. Use:

```bash
mvn help:active-profiles
mvn help:effective-pom
```

to inspect active profiles and the resulting POM **when the project can be loaded**. These commands help explain a build, but do not replace `help:effective-settings` for inspecting how the two settings files merged.

### 6.3. Never Put Secrets in POMs or Shared Repos

The POM is a project asset and is usually committed; user/CI passwords are not. Even when using Maven password encryption, you must still protect the related files and build account permissions, and never share tokens or decrypted files.

Maven Help Plugin hides passwords by default in `help:effective-settings`. Even so, the output can still contain **internal repository addresses, usernames, home paths, and infrastructure details**. Never post raw logs, screenshots, or effective settings to public issues before redacting sensitive data.

## 7. Typical Errors and Diagnostic Workflow

| Symptom | What to check |
| --- | --- |
| Edited `~/.m2/settings.xml` but Maven behavior did not change | Is `-s`, Maven Wrapper, another CI user, a different IDE Maven distribution, or an unsaved file being used? |
| `settings.xml` not found in `~/.m2` | This file is optional; Maven may be using global/defaults |
| Local repository is not `~/.m2/repository` | Check effective `localRepository`, CLI/system config, or user settings override |
| Build fails as "offline" despite network access | Check effective `offline` and CLI `-o` flag |
| Machine A downloads artifacts, machine B gets `401/403` | Check `servers/id`, repository/mirror ID, credentials, network, and permissions |
| Maven uses a repository URL different from the POM | Check `mirrors` and `mirrorOf` in effective settings |
| Dependencies download but plugins fail to download | Check both `repositories` and `pluginRepositories`/mirrors; do not assume they are identical |
| Changed `-gs` but old mirror still appears | User settings may be overriding or supplying its own mirror; check effective settings |
| Settings profile has no effect | Check `activeProfiles`, activation conditions, `-P`, and profile name |
| Running `help:effective-settings` fails to download plugin | Help Plugin must also be resolved from repository/cache; check offline, mirror, proxy, and permissions |
| Using Maven 4 gives different results from Maven 3 examples | Check `mvn -version`, project settings/CLI, and documentation for the running version |

Minimal workflow:

1. **Identify the real environment:** run `mvn -version` or `./mvnw -version` to confirm the Maven distribution and JDK.
2. **Identify the two selected settings:** are `-s`/`-gs` present in the terminal, IDE, CI, `MAVEN_ARGS`, or `.mvn/maven.config`?
3. **Inspect effective settings:** run `mvn help:effective-settings -DshowPasswords=false` (or the full plugin invocation from Section 5) and check `localRepository`, `offline`, `mirrors`, `servers`, and `profiles`.
4. **Inspect active profiles/effective POM:** run `help:active-profiles` and `help:effective-pom` when you need to understand project repository/dependency configuration.
5. **Read the actual error:** `401/403` points to auth/permissions, timeouts point to network/proxy, "not found" points to repository/coordinates, and offline points to cache/run mode.
6. **Keep changes small and re-verify:** fix the specific faulty file/ID, re-run the goal, and confirm effective settings; do not wipe all of `.m2` or disable security checks just to test.

### Notes on `-s`, `-gs`, and Environment Variables

- `-s path/to/settings.xml` only selects an **alternative user settings**, and does not mean global settings disappears.
- `-gs path/to/global-settings.xml` only selects an **alternative global settings**, and does not mean user settings is ignored.
- `-o` (offline) is a command-line option; runtime values can be affected by CLI flags beyond the XML content.
- `MAVEN_OPTS` is primarily for passing JVM startup flags to Maven; it is not synonymous with XML settings and is not a direct place to pass `-s` as JVM syntax. In Maven 3.9+, `MAVEN_ARGS` can hold Maven arguments; check the version in use.
- `${user.home}` and `${env.HOME}` are examples of interpolation Maven can support in settings. **Properties declared directly inside a settings profile are not used to interpolate values within the settings file itself** per official guidance.

## 8. Conclusion and Self-Assessment Exercises

**Summary:** Global settings establishes a baseline for a Maven installation; user settings adds to or overrides it according to merge semantics, with **user taking precedence on conflicts**; effective settings is the result to inspect. The POM remains responsible for describing the project, and developer-specific secrets or paths should not be stuffed into the POM.

**Exercise A — Predict then verify:** with `global-demo.xml` containing `offline=true`, `interactiveMode=false` and `user-demo.xml` containing `offline=false`, predict the effective settings. Run `help:effective-settings` to verify each value.

**Exercise B — Change local repository:** change `localRepository` in `user-demo` to another directory, re-run effective settings and build; observe that Maven may have to download plugins/artifacts on the first run because the new local repository is empty.

**Exercise C — Distinguish the selected file:** omit `-s` when invoking Maven and compare effective settings. The result will depend on the machine's real user settings; do not assume a fixed output across every machine.

**Exercise D — Explain a CI issue:** a developer has credentials for `company-mirror` in user settings while the runner does not, so the same POM yields different build outcomes. Explain why this is an **environment/settings** issue that cannot be solved merely by editing `groupId` or `artifactId` in the POM.

**End-of-lesson questions:**

- What are the two default `settings.xml` paths in Maven 3?
- Which file takes precedence when both global and user declare `offline`?
- Why is `help:effective-settings` needed instead of reading just one file?
- How do `-s` and `-gs` differ?
- Which configuration groups can a settings profile contain, and what should belong in a parent POM?
- Why should passwords never be pushed to Git even when the configuration works?
- When using Maven Wrapper or CI, what causes the actual global/user settings to differ from a personal terminal?

### Official Maven Documentation

- [Maven Settings Reference — locations, structure, and merge rules](https://maven.apache.org/settings.html)
- [Configuring Maven — configuration layers and Maven arguments](https://maven.apache.org/configure.html)
- [Guide to Configuring Maven — project, installation, user](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
- [Maven Help Plugin — help:effective-settings and password safety](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Introduction to Build Profiles — profiles in POM/settings](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Maven CLI Options Reference — -s and -gs](https://maven.apache.org/ref/3-LATEST/maven-embedder/cli.html)
