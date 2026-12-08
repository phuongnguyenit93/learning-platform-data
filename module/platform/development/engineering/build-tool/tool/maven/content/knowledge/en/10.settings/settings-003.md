# localRepository and How to Change the Local Repository Location in Maven

## 1. What Is localRepository?

When running Apache Maven, there are two concepts that are very easy to confuse:

- **Local repository:** a storage area on the disk of the machine running Maven. Maven uses it to store artifacts downloaded from remote repositories as well as artifacts built locally and installed via `install`.
- **Remote repository:** a server hosting artifacts for Maven to download from or deploy to, such as Maven Central or an organization's repository manager.

The default path of the local repository in Maven is typically:

```text
${user.home}/.m2/repository
```

Here `${user.home}` is a **Java system property pointing to the home directory of the account running Maven**, not the project directory. For example:

| Environment | Typical location |
| --- | --- |
| Linux | `/home/alice/.m2/repository` |
| macOS | `/Users/alice/.m2/repository` |
| Windows | `C:\Users\Alice\.m2\repository` |
| CI/container | Home directory of the job/container user, which may differ from a personal machine |

These example values are not fixed paths across all machines. Check Java `user.home` and the effective Maven configuration whenever you need the exact path.

**Why does a local repository exist?** Maven does not need to re-download all dependencies and plugins on every build if the matching artifacts are already in the local repository. When you invoke `mvn install`, Maven also writes your project's artifacts here so other Maven projects in the same environment can consume them.

The local repository is not `target/`. `target/` is the build output directory inside each module; the local repository is the store used when Maven resolves artifact coordinates (`groupId`, `artifactId`, `version`, packaging/classifier, etc.) across projects.

## 2. What Does the Local Repository Contain?

A typical local repository stores artifacts along paths derived from Maven coordinates. For example, the artifact `org.apache.commons:commons-lang3:3.14.0` may appear at:

```text
~/.m2/repository/
└── org/
    └── apache/
        └── commons/
            └── commons-lang3/
                └── 3.14.0/
                    ├── commons-lang3-3.14.0.jar
                    ├── commons-lang3-3.14.0.pom
                    └── ... related metadata/checksum files
```

The local repository typically contains:

- Dependency JARs, POMs, and accompanying metadata;
- Maven plugins and plugin dependencies;
- Parent POMs, BOMs, and artifacts required for build resolution;
- Artifacts installed into the store by `mvn install`;
- Metadata tracking download state, remote origin, and updates.

**Do not treat this as a manually managed directory.** Maven Resolver may use metadata, locking, and different repository layouts (including a *split local repository* when configured). Do not manually drop JARs into folders or edit metadata files to "make Maven recognize a dependency." To install project-built artifacts, use `mvn install`; to handle external artifacts in a supported way, use the appropriate tool or plugin.

A local repository serves both as a **download cache** and as a **store for locally installed artifacts**. Moving it affects both roles.

## 3. Where Is localRepository Configured?

In Maven 3, the standard and Apache Maven-recommended place to configure it is **`settings.xml`** at one of two levels:

| Level | Path | Scope |
| --- | --- | --- |
| User settings | `${user.home}/.m2/settings.xml` | The user running Maven |
| Global/installation settings | `${maven.home}/conf/settings.xml` | The Maven installation and users using that installation |

When both exist, Maven combines the configuration and **user settings takes precedence over global settings** for conflicting values according to merge rules. If there is no user `settings.xml`, Maven still uses defaults; you do not need to create this file just to run a Maven build.

`${maven.home}` belongs to the actual Maven installation, not the project directory; Maven Wrapper may use a separate Maven distribution. Therefore, run `mvn -version` or `./mvnw -version` to check which Maven is executing.

**Place `<localRepository>` directly under the root `<settings>` element**, not inside `pom.xml`, `<profile>`, or `<repositories>`.

Note for Maven 4: it also has a *project settings* mechanism at `.mvn/settings.xml`, but user/machine-specific entries such as `localRepository` are ignored there. Use user/installation settings or Maven's supported CLI/environment mechanism for the build environment rather than placing personal cache paths in project settings.

## 4. Method 1 — Permanently Change the Location via User settings.xml

This option fits when a user wants Maven to **default** to a different repository across all their projects.

Linux/macOS example: suppose you want to store the repository at `/home/alice/maven-cache/repository`. In `~/.m2/settings.xml` for account `alice`, set:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.0.0 https://maven.apache.org/xsd/settings-1.0.0.xsd">
    <localRepository>/home/alice/maven-cache/repository</localRepository>
</settings>
```

The example above is a **complete, minimal `settings.xml` file** for changing the local repository. Replace the path with your machine's **actual** account and drive, rather than copying `alice` verbatim.

The Maven Settings Reference also supports interpolating Java system properties; to place it under the home directory without hard-coding the username, replace the element value with:

```xml
<localRepository>${user.home}/maven-cache/repository</localRepository>
```

The line above is **a single element to replace inside `settings.xml`**, not a standalone XML file. Because Maven resolves `${user.home}` from the Java system property, the final value is an absolute path when Java home is properly resolved.

### Steps on Linux/macOS

Create the configuration directory if it does not exist:

```bash
mkdir -p "$HOME/.m2"
```

If `~/.m2/settings.xml` **already exists**, open it and add or edit **one** `<localRepository>` element directly under `<settings>`. Do not overwrite an entire file that already holds `mirrors`, `proxies`, `servers`, or profiles you need to keep. If it does not exist, create the file using the XML template above and adjust the path before saving.

You can proactively create the repository directory:

```bash
mkdir -p "$HOME/maven-cache/repository"
```

Maven can also create needed directories if it has write permission, but creating it beforehand surfaces permission issues early.

### Steps on Windows

User settings is typically located at `C:\Users\<UserName>\.m2\settings.xml`. Example configuring an absolute path on drive `D:`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.0.0 https://maven.apache.org/xsd/settings-1.0.0.xsd">
    <localRepository>D:/maven-cache/repository</localRepository>
</settings>
```

In XML, prefer `/` to avoid escaping mistakes with Windows paths; Java/Maven can handle valid Windows paths. Do not use the `D:` example if your machine has no `D:` drive.

Create the directory in PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path 'D:\maven-cache\repository' | Out-Null
```

PowerShell can also locate files via `$env:USERPROFILE`, but Java's `user.home` is what Maven relies on. In environments with services, different users, or containers, those two paths do not necessarily match the home directory of the interactive desktop login.

### Important Rule: Always Use an Absolute Path

Per Apache Maven configuration documentation, `localRepository` must be an **absolute path**. Avoid:

```xml
<localRepository>../repository</localRepository>
```

because it is a relative path; changing the working directory can make resolution inconsistent or invalid.

Use an absolute value such as `/opt/maven-cache/repository` or `C:/maven-cache/repository`, or an expression like `${user.home}/maven-cache/repository` that Maven interpolates cleanly.

## 5. Method 2 — Change the Repository for a Single Run with -Dmaven.repo.local

If you only want one build to use an isolated local repository without editing user settings:

```bash
mvn -B -ntp -Dmaven.repo.local=/tmp/maven-repo-isolated clean verify
```

In Maven 3, `-Dmaven.repo.local=<path>` is a **user property** specifying the local repository for the current Maven process; it takes precedence over `<localRepository>` in `settings.xml` when choosing the active repo for that run. This is the standard approach for CI jobs, containers, and isolated test builds.

Example for a project with Maven Wrapper:

```bash
./mvnw -B -ntp -Dmaven.repo.local=/opt/build-cache/maven-repository clean package
```

In Bash, when a path contains spaces, quote the **entire argument**:

```bash
mvn -B -ntp "-Dmaven.repo.local=$HOME/Maven Cache/repository" clean package
```

This still passes a single `-Dmaven.repo.local=...` argument to Maven. However, choosing a cache path without spaces generally makes scripts and tooling easier to maintain.

### Windows PowerShell

```powershell
$repoPath = 'D:\maven-cache\repository'
New-Item -ItemType Directory -Force -Path $repoPath | Out-Null
mvn "-Dmaven.repo.local=$repoPath" -B -ntp clean package
$exitCode = $LASTEXITCODE
Write-Host "Maven exit code: $exitCode"
```

This example requires `mvn` in `PATH` and a valid `D:` drive. When using Wrapper, change `mvn` to `.\mvnw.cmd`. Read `$LASTEXITCODE` immediately after the native Maven command to check success or failure before another native command overwrites it.

**Core differences:**
- `settings.xml`: changes the default behavior for an account/installation across subsequent runs.
- `-Dmaven.repo.local`: applies to **a specific run**; does not modify `settings.xml`.
- When using both, verify the location **Maven actually uses** for that invocation, not just by reading the settings file.

In CI, when using ephemeral workspaces, cache path names may need to be keyed by Java/Maven version, runner, or branch. Cache scoping depends on your CI platform and build structure.

## 6. Method 3 — Use an Alternative settings.xml with -s

In addition to editing default user settings, Maven supports specifying a **separate user settings file**:

```bash
mvn -s /opt/ci/config/maven-settings.xml -B -ntp clean verify
```

This is equivalent to the long flag `--settings` in Maven 3. The specified file is a valid **`settings.xml`** that may contain `localRepository` along with needed mirrors/proxies/servers. The file path must also be well-defined and readable.

On Windows PowerShell:

```powershell
mvn -s 'D:\ci-config\settings.xml' -B -ntp clean verify
```

**Do not confuse the two paths:**
- `-s /opt/ci/config/maven-settings.xml` specifies the **location of the configuration file** Maven reads.
- `<localRepository>/opt/ci/cache/repository</localRepository>` inside that file specifies the **location of the artifact store**.

If you pass `-Dmaven.repo.local=...` alongside `-s`, the active local repository normally follows the `maven.repo.local` user property rather than just `<localRepository>` in the settings file. When verifying, follow the actual check steps below.

`-gs`/`--global-settings` in Maven 3 swaps global settings; that is a different config file, not a direct flag to swap the local repository. CLI syntax and settings layout may differ in Maven 4, so check the documentation for the exact version you run if scripts must be portable across Maven versions.

## 7. How to Verify Maven Switched to the New Repository

**Editing a config file is not enough to draw conclusions.** You must verify which user, settings, and actual local repository path the Maven command used.

### Step 1: Identify the Running Maven and Java

```bash
mvn -version
```

If using Wrapper:

```bash
./mvnw -version
```

Check `Java home`, Maven version, OS, and execution account. In CI or an IDE, Maven may use a different installation and user account than your terminal.

### Step 2: Inspect Effective Settings

```bash
mvn help:effective-settings -Doutput=effective-settings.xml
```

Maven Help Plugin generates the **effective settings** representation, letting you see the `localRepository` resolved from user/global settings. Open `effective-settings.xml` and inspect `<localRepository>`.

You can pass a custom settings file to the command:

```bash
mvn -s /opt/ci/config/maven-settings.xml help:effective-settings -Doutput=effective-settings.xml
```

**Limitation:** effective settings checks the **settings model**; when a CLI/JVM property override (such as `-Dmaven.repo.local`) is present, do not infer the actual repo path solely from the value printed in `effective-settings` output. Cross-check the exact command invoked and observe an actual build.

**Security note:** `help:effective-settings` can expose server addresses, mirrors, proxies, or other sensitive settings. Never post this file on public issues or commit it to Git carelessly; review and redact sensitive data before sharing.

### Step 3: Check the Log of an Actual Build Run

Run a command with the repo override and debug logging in a **verification environment**, for example:

```bash
mvn -X -B -ntp -Dmaven.repo.local=/tmp/maven-repo-isolated validate
```

In Maven 3 debug logs, there is typically an entry similar to `Using local repository at ...`. Compare the logged path against `-Dmaven.repo.local` or the active settings.

Do not leave `-X` enabled regularly in public CI: debug output is very verbose and can expose sensitive configuration/URLs/data printed by plugins or the environment. If needed for private verification, store logs securely and turn `-X` off afterward.

### Step 4: Verify Artifacts Appear in the New Repository

Run a build with dependencies/plugins or run `mvn install` on a small project. If the new repository is empty, Maven will need to download missing components (unless in offline mode and provided repositories are reachable).

Do not confuse files generated in `target/` with artifacts in the local repository. For a self-built project with coordinates `com.example:repo-location-demo:1.0.0`, after `mvn install` succeeds, installed files typically live under:

```text
<localRepo>/com/example/repo-location-demo/1.0.0/
```

This structure illustrates standard artifact layout, not a recommended API for scripts to edit or manually inject artifacts into.

## 8. Standalone Hands-On Lab with Java 17 and Maven

Create a small two-file project so you can **verify yourself that the repository moves while project build output stays unchanged**.

```text
repo-location-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/example/repo/App.java
```

### `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>repo-location-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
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

The example declares no dependencies outside the JDK, yet the first run may still need to download Maven plugins and related components from remote repositories. `maven.compiler.release=17` requires building with a JDK supporting release 17.

### `src/main/java/com/example/repo/App.java`

```java
package com.example.repo;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Local repository demo");
    }
}
```

File name, package, and public class match properly. This is a standalone Java program compilable with the Maven configuration above.

### Running on Linux/macOS

From the directory containing `pom.xml`:

```bash
mkdir -p "$HOME/maven-cache/repository"
mvn -B -ntp "-Dmaven.repo.local=$HOME/maven-cache/repository" clean install
java -cp target/classes com.example.repo.App
```

In a successful build, Maven executes phases through `install`: compiles main sources, creates `target/repo-location-demo-1.0.0.jar`, and installs the artifact into the new local repository. The `target/` directory **remains in the project**, not moved to `$HOME/maven-cache`.

**Exact stdout of the final Java command:**

```text
Local repository demo
```

The Maven command outputs its own INFO logs; do not confuse them with Java stdout.

To inspect the installed artifact under the standard layout:

```bash
ls "$HOME/maven-cache/repository/com/example/repo-location-demo/1.0.0"
```

Here you will typically find the JAR, POM, and related metadata files. On systems using another local repository manager/split repo mechanism, internal layout may differ, so rely on `mvn install` results and Maven verification rather than hard-coding physical paths in automation.

### Running on Windows PowerShell

From the directory containing `pom.xml`:

```powershell
$repoPath = 'D:\maven-cache\repository'
New-Item -ItemType Directory -Force -Path $repoPath | Out-Null
mvn "-Dmaven.repo.local=$repoPath" -B -ntp clean install
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    Write-Error "Maven install failed (exit code $exitCode)"
    exit $exitCode
}
java -cp target/classes com.example.repo.App
```

Java stdout matches Linux/macOS if JDK, Maven, and POM are valid. Adjust the `D:` path to a drive available on your machine. Do not treat directory creation as proof of a successful build; check the exit code and artifact.

**To test the default configuration from `settings.xml`**, omit `-Dmaven.repo.local=...` from the command above. This lets you distinguish a **persistent configuration** from a **per-run override**.

## 9. Migrating from an Old Repository to a New One: What About the Cache?

When changing the local repo path, Maven **does not automatically move artifacts from the old repository to the new one** just because you changed `<localRepository>` or passed `-Dmaven.repo.local`. The new repository starts empty; Maven will re-download needed dependencies/plugins during builds, provided network connectivity and valid repositories are available.

There are two operational options:

**A. Let Maven re-populate the new repository (simple and usually safest).**

1. Choose the new path and ensure sufficient disk space and read/write permissions.
2. Configure it via user settings or a CLI flag for a test run.
3. Run an appropriate online build, such as `mvn -B -ntp clean verify`.
4. Verify the cache works and builds finish before considering removing the old repo.
5. If there are artifacts that were only `install`ed on the old machine and do not exist in any remote repository, rebuild/re-install them into the new repository.

**B. Move/copy the old cache when avoiding large re-downloads is genuinely necessary.**

Copying should be evaluated carefully because a local repo holds metadata about remote origins, snapshots, and resolution state. If an organization decides to migrate the physical cache, **stop any Maven processes using the repo**, back it up, copy it completely with an OS-appropriate tool, and verify builds; do not manually edit individual `.jar`/`.pom` or metadata files by guesswork. In environments using custom repository managers/split repos, follow product guidance rather than assuming the classic layout.

**Do not delete the old repository immediately after changing configuration.** Beyond cached downloads, it may contain locally installed snapshots or internal versions that should be inventoried before cleanup.

## 10. Local Repo in CI/CD, Docker, and Multi-User Environments

### CI/CD

Each runner may have a different home directory and filesystem. When using ephemeral workspaces, the default `~/.m2/repository` can disappear after each job; if CI supports caching, explicitly specify the directory to persist. For example:

```bash
mvn -B -ntp "-Dmaven.repo.local=$HOME/.cache/maven-repo" clean verify
```

Configuring CI cache save/restore is a **separate** step. Setting `-Dmaven.repo.local` alone does not persist the cache across runners or jobs.

Cache design should consider write permissions, Java/Maven compatibility, dependency changes, and retention policies. If a runner lets parallel jobs share one local repo directory, ensure the locking mechanism/implementation supports concurrent use; dedicated caches are safer without that guarantee.

### Docker/Containers

Inside a container, `user.home` may be `/root` or a non-root user's home. Image layers and mounted volumes also determine whether the local repo persists across runs. You can point the repo flag at a mounted volume, provided the user running Maven has write access. Do not assume `~/.m2` on the host and inside the container are the same directory.

### Shared Machines

The Apache Maven Settings Reference mentions scenarios where a build server shares a common local repo. However, a shared repo must address **access permissions, concurrent writers, metadata/locking, and isolation**. For multiple independent users or runners, consider a remote repository manager plus separate local caches rather than letting processes mutate a shared folder without coordination.

## 11. Comparing Options and Common Confusions

| Configuration/command | Purpose | Does it change localRepository? |
| --- | --- | --- |
| `<localRepository>...` in user `settings.xml` | Default repository path for the user | **Yes** |
| `-Dmaven.repo.local=/abs/path` | Overrides repo for the Maven run | **Yes** |
| `-s /abs/path/settings.xml` | Selects a different user settings file | **Indirectly** if that file defines `localRepository` |
| `-gs /abs/path/settings.xml` (Maven 3) | Selects a different global settings file | **Indirectly** depending on content and merge |
| `<repositories>...` in POM/settings profile | Declares **remote** artifact repository addresses | **No** |
| `<distributionManagement>...` in POM | Defines remote artifact deployment targets | **No** |
| `-o` / `--offline` | Disables remote connections during artifact resolution | **No** |
| `-U` | Forces update checks for snapshots/metadata as applicable | **No** |
| `mvn clean` | Cleans project build output (usually `target/`) | **No** |
| `<build><directory>...` in POM | Changes the project build output directory | **No** |
| `<localRepository>...` in `pom.xml` | Invalid placement in POM model | **Invalid** |
| `<localRepository>...` in Maven 4 project settings | Project-attached settings | **Ignored** in this location |

Specifically: `mvn clean` **does not clean the local repository**. It invokes the Clean Plugin to remove build output, typically `target/`. Deleting the local repository cache is a separate administrative action that can trigger heavy re-downloads and lose locally installed artifacts.

## 12. Common Errors When Changing localRepository

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Maven still uses `~/.m2/repository` | Wrong `settings.xml` edited, command run as different user, settings not read, or CLI override | Check `mvn -version`, user/global settings files, `-s`, `-Dmaven.repo.local`, and debug logs |
| `Non-parseable settings` | Broken XML: missing closing tag, wrong namespace/syntax, unescaped `&` | Fix XML; keep `<localRepository>` directly under `<settings>` |
| Maven reports invalid path | Relative path, invalid characters, non-existent drive | Use an absolute path and an existing drive |
| Permission denied when downloading artifacts | Maven account lacks create/write access to new repo | Grant proper permissions to the runtime account; do not default to root/admin |
| Heavy downloading right after changing path | New repo is empty or differs from old repo | Expected behavior; verify network, disk space, and caching |
| Offline build fails due to missing artifacts | `-o` enabled while new repo lacks dependencies/plugins/parents | Pre-populate online before going offline or use a populated cache |
| IDE uses a different repo than terminal | IDE has its own Maven runtime/settings/VM options | Check IDE Maven settings and align with target setup |
| CI cache is not reused | Workflow caches wrong folder or path varies between jobs | Match Maven's active path with the path CI actually caches |
| Maven fails downloading from Maven Central/proxy | Wrong mirror/proxy/server in settings, network/TLS error | Check remote settings, credentials, and network; moving local repo does not fix network |
| Artifact exists in old repo but missing in new repo | `-Dmaven.repo.local` or user settings picked another repo | Check active config; re-install artifact via Maven if needed |
| Sharing a repo causes strange parallel errors | Unsafe concurrent writes/sharing or metadata contention | Isolate caches, configure proper repo management, avoid manual file edits |
| Effective settings shows path A but Maven uses path B | CLI/JVM property override active | Check exact command and debug log rather than relying solely on effective-settings |

### Ordered Diagnostic Process

1. **Record the exact command** executed, including `-s`, `-gs` (if Maven 3), `-Dmaven.repo.local`, and Wrapper.
2. **Check Maven/JDK**: `mvn -version` or `./mvnw -version`; identify the user account running the job.
3. **Inspect user/global settings**: open the actual file used and check `<localRepository>`; do not edit `pom.xml` to change the cache.
4. **Generate effective settings** to see merged settings configuration; note this file can contain sensitive data and does not necessarily reflect CLI overrides.
5. **Run a test build with verification logging**, then verify the actual repo path, write permissions, and newly installed/downloaded artifacts.
6. **Verify the exit code**. Having the repo in the right place does not guarantee build success; inspect Maven logs to distinguish dependency, network, test, or permission failures.

## 13. Checklist and Self-Check Questions

**Checklist:**

- I understand `localRepository` is the artifact/cached metadata store, **not** `target/` build output.
- I know Maven's default is `${user.home}/.m2/repository` and know which user actually runs Maven.
- I place `<localRepository>` in **user/global `settings.xml`**, never in `pom.xml`.
- The final repo path is an **absolute path** on an existing drive with read/write permissions.
- I know how to use `-Dmaven.repo.local` to temporarily select a separate repo for **one run**.
- I distinguish `-s` (selecting a config file) from `-Dmaven.repo.local` (selecting the repo).
- I verified with effective settings **and**, when overrides exist, with the actual command/logs/artifacts.
- I do not delete or manually edit local repo metadata without understanding its effect on Maven Resolver.
- For CI/containers, I accounted for cache persistence, user permissions, concurrency, and security.

**Review questions:**

1. Why can two Maven projects on the same machine normally reuse already-downloaded dependencies?
2. How do `target/repo-location-demo-1.0.0.jar` and the JAR installed by `mvn install` differ?
3. If you switch `<localRepository>` to a new empty drive, what can happen on the first build?
4. When should you use user `settings.xml`, and when should you use `-Dmaven.repo.local`?
5. Should you put `./.m2/repository` in `<localRepository>` to keep a cache inside the project? Why or why not?
6. Does `mvn clean` delete the local repository?
7. If Help Plugin prints settings path A while Maven runs with `-Dmaven.repo.local=B`, what should you verify?
8. Why should settings containing passwords or internal effective settings files never be committed to public Git?

**Summary:** `localRepository` specifies **where Maven stores its cache and artifacts locally**. The default is `${user.home}/.m2/repository`. For a persistent change, set `<localRepository>` in user/global `settings.xml`; to isolate cache for a single build or CI job, use `-Dmaven.repo.local=/absolute/path`. After changing it, verify which user/settings Maven used, whether the actual path was used, and whether the build succeeded.

## Apache Maven Documentation

- [Settings Reference — localRepository, user/global settings](https://maven.apache.org/settings.html)
- [Guide: Configuring Maven — Changing Your Local Repository](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
- [Maven Local Repositories — cache and installed artifacts](https://maven.apache.org/repositories/local.html)
- [Maven Help Plugin: help:effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Apache Maven — Maven CLI Options](https://maven.apache.org/ref/3.9.16/maven-embedder/cli.html)
