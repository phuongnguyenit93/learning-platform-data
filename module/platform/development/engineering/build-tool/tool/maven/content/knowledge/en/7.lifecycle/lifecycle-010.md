# Maven install, deploy, and the Difference Between Local and Remote Repositories

## 1. Why Do install and deploy Exist?

Once a Java project compiles and passes tests, Maven can produce an **artifact** (a build product, such as a JAR, WAR, or POM). However, simply having a JAR file in the `target/` directory is not enough for other projects to automatically pull it in as a library. Maven needs a mechanism to store artifacts by coordinates and a mechanism to share them.

**`install` puts the artifact into the local Maven repository on the running machine. `deploy` publishes the artifact to a remote Maven repository so other systems can consume it according to access permissions.** These are two consecutive phases of the default build lifecycle, serving two different scopes.

```text
                 pom.xml + src/
                       |
                    compile
                       |
                      test
                       |
                     package
                       |     -> target/math-kit-1.0.0-SNAPSHOT.jar
                     verify
                       |
                     install
                       |     -> ~/.m2/repository/.../math-kit/
                     deploy
                             -> remote repository (Nexus, Artifactory, ...)
                                         |
                                   other machines / CI
```

The diagram illustrates the path of the build output and phase order. Deploy Plugin receives the build's artifact and project info to publish; do not think of it simply as manually copying a file from `~/.m2/repository` onto a server.

Distinguish right away: **Maven `deploy` by default publishes an artifact to a Maven repository, not deploying a running application to production.** Runtime deployment workflows to VMs, Kubernetes, or server fleets typically use separate tools once the artifact exists.

## 2. How install and deploy Relate to the Lifecycle

Maven's default lifecycle has many phases. The primary milestones are:

```text
validate -> compile -> test -> package -> verify -> install -> deploy
```

Maven also has intermediate phases, such as `process-resources`, `test-compile`, `integration-test`, and `post-integration-test`. They are still traversed in exact order, even though the diagram above omits them for memorability.

| Command | Main Activity After Preceding Phases | Output Target |
| --- | --- | --- |
| `mvn compile` | Compile main Java code | `target/classes` |
| `mvn test` | Compile and run unit tests per config | `target/test-classes`, test reports |
| `mvn package` | Package classes and resources | JAR/WAR in `target/` |
| `mvn verify` | Check results using configured plugin goals | Quality check milestone |
| `mvn install` | Install artifact along with POM and attached artifacts if any | Local Maven repository |
| `mvn deploy` | Publish artifact/POM and related metadata | Remote Maven repository |

With standard `jar` packaging, Maven binds `install:install` to the `install` phase and `deploy:deploy` to the `deploy` phase. Maven executes phases up to the **final phase requested by the user**. Therefore:

- `mvn install` already runs the steps preceding it, including `package` and `verify`.
- `mvn deploy` already runs `install` within the same lifecycle execution.
- There is no need to run `mvn compile`, `mvn test`, `mvn package`, `mvn install`, and then `mvn deploy` sequentially for a single release: a single `mvn deploy` command suffices when configuration is ready.
- `mvn clean deploy` runs `clean` from its separate lifecycle before running up to `deploy`. `clean` deletes project outputs like `target/`; it does not delete the local repository.
- If tests or a check bound to `verify` fail, normal build execution halts and does not reach `install` or `deploy`.

**Phases differ from plugin goals.** `mvn install` runs the lifecycle up to that phase; `mvn install:install` invokes a goal directly and does not guarantee code was compiled/packaged within that same command. In practice, invoke the appropriate phase.

## 3. What Is the Local Repository?

The **local Maven repository** is where Maven stores downloaded artifacts to resolve dependencies/plugins and artifacts installed by projects via `mvn install`. In standard Maven 3.x setups, it resides at:

```text
Linux/macOS: ~/.m2/repository/
Windows: C:\Users\<tai-khoan>\.m2\repository\
```

The actual path can be changed by `<localRepository>` in `settings.xml` or the command-line argument `-Dmaven.repo.local=...`. To verify, inspect effective settings and Maven logs rather than assuming the repository always lives in the home directory.

Artifacts have **Maven coordinates** consisting of `groupId:artifactId:version`. For example:

```text
dev.example:math-kit:1.0.0-SNAPSHOT
```

The path in the local repository following this structure looks like:

```text
~/.m2/repository/
└── dev/
    └── example/
        └── math-kit/
            └── 1.0.0-SNAPSHOT/
                ├── math-kit-1.0.0-SNAPSHOT.jar
                ├── math-kit-1.0.0-SNAPSHOT.pom
                └── metadata/auxiliary files if present
```

There, dots in `groupId` correspond to directory levels. Maven stores the POM too because consumers need metadata to understand dependencies, versions, and related configuration. For a project with `<packaging>pom</packaging>`, there is no main JAR; the artifact is the POM.

The local repository serves **two distinct roles**:

1. Caching Maven dependencies and plugins downloaded from remote repositories, reducing network access in later builds.
2. Receiving self-built artifacts via `install`, so other independent projects **on the same machine with the same repository configuration** can consume them.

This is a repository private to the machine or Maven execution environment. A project on a teammate's machine **does not automatically see an artifact you just installed**. And the `target/` directory is not the local repository: `target/` holds compiled classes, test reports, and temporary build products of a single project build.

## 4. What Is a Remote Repository?

A **remote Maven repository** is a repository accessed over the network, typically via HTTPS and managed by Maven Central, Nexus Repository, Artifactory, or a system supporting the Maven repository layout. A remote repository may permit downloading artifacts, receiving published artifacts, or both depending on policy.

| Criterion | Local Repository | Remote Repository |
| --- | --- | --- |
| Location | Machine running Maven | Network-accessible server |
| Purpose | Cache and install artifacts for local builds | Share artifacts across multiple machines/teams |
| Artifact written via | `mvn install` | `mvn deploy` |
| Network needed when writing | Not needed to write built artifact; build may still download dependencies | Typically needs network and write permissions |
| Who can use it | Builds sharing that local repository | Clients with configuration and access permissions |
| Role in releasing | Local testing and project builds | Publishing artifacts for CI, teams, and other systems |

A remote repository used to download dependencies does not necessarily allow publishing. **Read** and **write** configurations must be clearly distinguished:

- `<repositories>` in the POM: sources from which dependencies can be downloaded.
- `<pluginRepositories>`: sources from which Maven plugins can be downloaded.
- `<mirrors>` in `settings.xml`: redirects specified repositories when downloading.
- `<distributionManagement>` in the POM: declares the project's **publishing destination** for Deploy Plugin.
- `<servers>` in settings: declares authentication credentials linked to server/repository IDs.

Changing the local repository path or configuring a mirror does not automatically turn that repository into a `deploy` target. Publishing requires an explicit upload destination and appropriate permissions.

## 5. Java 17 Project Practicing install

Create a directory with the following files:

```text
math-kit/
├── pom.xml
└── src/
    ├── main/java/dev/example/MathKit.java
    └── test/java/dev/example/MathKitTest.java
```

Create a complete `pom.xml` for Maven 3.9.x and JDK 17+:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>math-kit</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>
</project>
```

File `src/main/java/dev/example/MathKit.java`:

```java
package dev.example;

public final class MathKit {
    private MathKit() {
    }

    public static int add(int left, int right) {
        return Math.addExact(left, right);
    }

    public static void main(String[] args) {
        System.out.println(add(7, 5));
    }
}
```

File `src/test/java/dev/example/MathKitTest.java`:

```java
package dev.example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MathKitTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(12, MathKit.add(7, 5));
    }

    @Test
    void reportsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> MathKit.add(Integer.MAX_VALUE, 1));
    }
}
```

In the directory containing `pom.xml`, run:

```bash
mvn -version
mvn clean verify
java -cp target/classes dev.example.MathKit
mvn install
```

The Java command prints **exactly**:

```text
12
```

When `mvn clean verify` succeeds, both tests in `MathKitTest` should pass and the JAR is created at `target/math-kit-1.0.0-SNAPSHOT.jar`. When `mvn install` succeeds, Maven installs the JAR and POM into the local repository. If using the default path, check:

```bash
ls "$HOME/.m2/repository/dev/example/math-kit/1.0.0-SNAPSHOT/"
```

On Windows PowerShell:

```powershell
Get-ChildItem (Join-Path $env:USERPROFILE ".m2/repository/dev/example/math-kit/1.0.0-SNAPSHOT")
```

The check commands assume the local repository has not been altered by settings or Maven parameters. The `pom.xml` above **has not declared a deploy destination**, because this section only demonstrates installing into the local repository.

## 6. Another Project Consuming the Newly Installed Artifact

A second project on the same machine can declare the following snippet **inside `<dependencies>` of its POM**:

```xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>math-kit</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</dependency>
```

If both projects share the same local repository, Maven can locate the newly installed artifact and allow classes in the second project to call `dev.example.MathKit.add(2, 3)`.

However, there are three cases to recognize:

1. **Another machine:** a teammate's local repository lacks that artifact; if no version has been published to a remote repository they can reach, Maven may report a missing dependency.
2. **Two different local repositories on the same machine:** `mvn "-Dmaven.repo.local=$HOME/.m2/repo-a" install` installs into `repo-a`; a build using `repo-b` will not automatically see that copy.
3. **Multi-module reactor:** when building related modules within the same Maven reactor, Maven can resolve dependencies among reactor modules without needing to install them one by one beforehand. `install` is especially useful when building two independent projects on the same machine.

That is why `install` is not a distribution mechanism for an entire team, even though it is very convenient during local library development.

## 7. Declaring the Publishing Destination in distributionManagement

To use `mvn deploy`, you must first have a real artifact repository and write permissions. In the POM, add the following snippet **at the same level as `<build>` inside `<project>`**:

```xml
<distributionManagement>
    <repository>
        <id>team-releases</id>
        <name>Team releases</name>
        <url>https://repo.example.org/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>team-snapshots</id>
        <name>Team snapshots</name>
        <url>https://repo.example.org/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

This snippet only **illustrates syntax**. The `repo.example.org` domain is not a repository address for publishing practice. Use a real URL provided by your artifact management system when authorized; do not attempt deploying to a guessed address.

Two distinct targets:

- `repository` typically receives stable release versions such as `1.0.0`.
- `snapshotRepository` typically receives in-development versions such as `1.0.0-SNAPSHOT`.

If `snapshotRepository` is not declared, Maven may use `repository` as the target for SNAPSHOTs; the target repository may still reject it if policy only allows releases. Separating the two repositories keeps version management clearer.

**Do not use `<repositories>` to declare an upload destination.** `<repositories>` describes where Maven looks for libraries to download, whereas `<distributionManagement>` points to where the artifact built by the project should be published.

## 8. Matching Repository ID with Credentials in settings.xml

Maven reads environment credentials from `settings.xml`, typically at `~/.m2/settings.xml`, or from a file selected via `mvn -s <path>`. Machine-specific configuration should not be committed into the source code repository.

Example **snippet placed inside `<settings>`**:

```xml
<servers>
    <server>
        <id>team-releases</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_TOKEN}</password>
    </server>
    <server>
        <id>team-snapshots</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_TOKEN}</password>
    </server>
</servers>
```

This is **not a complete `settings.xml` file**. The example assumes environment variables `MAVEN_REPO_USER` and `MAVEN_REPO_TOKEN` have been securely set by the OS or CI; Maven can interpolate `env.*` variables in settings. Never write real token values into the POM, README files, logs, or Git commits.

Maven matches the `<id>` of the destination in `distributionManagement` with `<server><id>` in settings. Both IDs must match. If the POM uses `team-snapshots` while settings only has `team-snapshot`, Maven does not automatically recognize those two names as equivalent. Depending on the situation, the repository may return `401 Unauthorized` or `403 Forbidden`.

Grant write-capable credentials only to jobs truly permitted to release; PR check jobs only need download permissions. Short-lived tokens and the CI platform's secret vault can be used. Do not commit a personal settings file containing username/password.

## 9. Running deploy Properly

Once the POM holds a real destination, credentials are configured, and the team authorizes publishing, the pipeline command can be:

```bash
mvn -B -ntp clean deploy
```

Explanation:

- `-B` runs batch mode, suited for non-interactive environments.
- `-ntp` suppresses download progress lines in logs.
- `clean` cleans the `target/` output directory.
- `deploy` executes phases up to `deploy`, including compile, test, package, verify, install, and then publishes the artifact to the remote repository.

Deploy Plugin normally publishes the main artifact, POM, and any attached artifacts created (e.g., sources, javadoc if corresponding plugins exist), along with necessary repository metadata.

**Do not run `mvn install` followed by `mvn deploy` consecutively just to publish one release.** The latter already includes the former phase. If tests fail, forcing a direct plugin goal to bypass checks can publish a defective product; standard workflows should require `verify` to pass first.

In CI, a common split is: branches/PRs run `mvn clean verify`; authorized release jobs run `mvn clean deploy` after meeting review, versioning, and security criteria. Maven Wrapper (`./mvnw` or `mvnw.cmd`) can be used if provided by the project.

## 10. SNAPSHOT vs. Release and Its Effect on deploy

A version `1.0.0-SNAPSHOT` is an **in-development build**; multiple builds can share the same SNAPSHOT coordinates while contents change. Repositories supporting SNAPSHOTs can store each actual published copy with timestamp and build number info, combined with metadata pointing to the corresponding builds.

A version `1.0.0` is normally a published **release**. Many repository managers block republishing the same release version to keep the contents referenced by consumers immutable.

| Criterion | SNAPSHOT | Release |
| --- | --- | --- |
| Example | `1.0.0-SNAPSHOT` | `1.0.0` |
| Purpose | Integration testing during development | Controlled release |
| Typical repository | `snapshotRepository` | `repository` |
| Can newer builds share same coordinates? | Usually yes, per snapshot rules | Usually no, per immutability policy |
| When do consumer machines update? | According to metadata and update check policy | When selecting a new release version |

A newly published SNAPSHOT **is not guaranteed to appear immediately on every machine**, because Maven has caches and metadata update policies. In appropriate situations `mvn -U` can be used to force re-checking SNAPSHOT updates; it does not fix wrong URLs, missing credentials, or non-existent artifacts.

When needing to ship a bugfix for a library, bump the release version rather than overwriting the contents of an already-published version. That way each build can be uniquely identified and traced via its coordinates.

## 11. What Evidence Verifies install and deploy?

### Verifying install

For a `jar` project:

1. Confirm the `mvn install` command finished successfully.
2. Identify the actual local repository, accounting for `<localRepository>` and `-Dmaven.repo.local`.
3. Check the `groupId/artifactId/version` directory contains the corresponding JAR/POM.
4. Try having another consumer project on the same machine use that dependency.

A way to isolate a lab repository from your personal repository (Bash/zsh):

```bash
mvn "-Dmaven.repo.local=$HOME/.m2/math-kit-lab" clean install
ls "$HOME/.m2/math-kit-lab/dev/example/math-kit/1.0.0-SNAPSHOT/"
```

A fresh local repository may re-download libraries and plugins, so it needs network access when the cache is empty. If the build uses a separate repository, checking only the default `~/.m2/repository` can lead to false conclusions.

### Verifying deploy

1. Confirm the publishing command finished successfully without errors during upload.
2. Verify in the provided repository manager's UI/API that the JAR, POM, and metadata with the right version appeared in the **target remote repository**.
3. From another machine or an environment with a **clean local repository** and suitable read config, try resolving that dependency. This avoids mistaking an artifact that only exists due to `install` on the publishing machine.
4. Record the version, source commit, pipeline, and storage location for traceability.

An **insufficient** sign is seeing the JAR in `target/` or `~/.m2/repository` after `mvn deploy`; the `package` and `install` steps ran earlier, so they do not prove the remote upload step succeeded.

## 12. Diagnosing Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| JAR exists in `target/` yet another project cannot find it | Only ran `package`, not `install` or published yet | Locate local repository and verify install |
| `install` succeeded yet another CI cannot see new version | CI is on a different machine/local repository | Publish to remote repository and configure client to read |
| `deploy` reports missing destination | Missing `distributionManagement` or alternative deploy setup | Check effective POM and assigned repository |
| `401 Unauthorized` | Wrong server ID, missing credentials, or invalid token | Cross-check IDs and active settings |
| `403 Forbidden` | Write permission denied or repository policy disallows publishing | Check permissions and repository type |
| SNAPSHOT rejected by releases repository | Chose wrong destination or missing valid snapshot repository | Configure appropriate `snapshotRepository` |
| Publishing release with same version rejected | Repository forbids overwriting release artifacts | Use a new release version |
| Local repository has right version yet remote does not | `install` succeeded, `deploy` failed due to network/permissions | Read Deploy Plugin log and check on server |
| Unit tests fail before deploy | Lifecycle halted at `test` or `verify` | Fix failing tests instead of disabling them |
| Clients still see old SNAPSHOT | Metadata/cache/update check policy | Inspect repository, use `-U` if appropriate |
| `clean` does not clear Maven cache | `clean` only clears build outputs | Do not wipe local repo without knowing cause |

To inspect the POM after inheritance/configuration, use `mvn help:effective-pom`. To inspect merged settings, use `mvn help:effective-settings`. Avoid sharing debug logs or full effective settings if they contain internal addresses or sensitive details.

## 13. Self-Check Questions and Exercises

1. Run `mvn clean package` for `math-kit`. Identify where the JAR is and why this command **is not yet synonymous** with install.
2. Run `mvn install`. Inspect the artifact path matching coordinates `dev.example:math-kit:1.0.0-SNAPSHOT`.
3. A teammate clones the same Git repository yet cannot use the `math-kit` you just installed on your machine. Explain why and what extra step is needed to share it.
4. Compare `<repositories>`, `<pluginRepositories>`, `<distributionManagement>`, `<mirrors>`, and `<servers>` regarding purpose, data direction, and access permissions.
5. If the POM uses ID `team-snapshots` while settings has server ID `team-snapshot`, predict the error and how to fix the configuration.
6. When `mvn deploy` reaches `BUILD SUCCESS`, where do you check to confirm the artifact truly exists on the remote repository? Why is checking `~/.m2/repository` alone insufficient?
7. If a new release changes source code while keeping a release version already on remote, what risks arise? How should you version it?
8. Why does `mvn deploy` not prove the service is running in production? State the additional step for a runtime system to receive and run the artifact.

You understand the topic when you can accurately distinguish **build output `target/`**, **artifact installed to local repository**, and **artifact deployed to remote repository**, and know how to choose the phase, version, and repository for each objective.

## 14. References

- [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Maven Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/)
- [Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html)
- [Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Maven — Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html)
