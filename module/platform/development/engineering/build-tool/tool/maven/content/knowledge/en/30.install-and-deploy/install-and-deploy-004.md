# `repository`, `snapshotRepository`, and Separation Policies in Maven

## 1. Problem: why separate release repositories?

In Apache Maven's **Install and Deploy** topic, what matters is not only where `mvn deploy` uploads the artifact, but also whether **the artifact belongs to the SNAPSHOT development channel or the RELEASE channel**.

A team typically has two types of builds:

- **SNAPSHOT**: an in-development build, such as `1.4.0-SNAPSHOT`. Its contents can change between builds/deploys; suitable for integration environments and testing on development branches.
- **RELEASE**: an official release build, such as `1.4.0`. It should be immutable once published, with clear approval, verification, and source traceability processes.

If both are pushed into the same repository without a policy, consumers can accidentally download experimental versions, and administrators struggle to manage retention, write permissions, and immutability; rollback, audit, or promotion workflows also become error-prone. Maven provides **`distributionManagement`** configuration, where:

- **`<repository>`**: the default deploy target, typically used for RELEASEs.
- **`<snapshotRepository>`**: a dedicated deploy target for versions ending in `-SNAPSHOT`.
- If **`snapshotRepository` is absent**, Maven may use `repository` as the target for SNAPSHOTs as well. Therefore, to achieve **true separation**, both must be declared properly and policies configured in the repository manager.

Diagram:

```text
Maven project, groupId/artifactId/version
            |
            v
       mvn deploy
            |
            +-- 1.4.0-SNAPSHOT ----> snapshotRepository
            |                         (snapshots repository)
            |
            +-- 1.4.0 -----------> repository
                                      (releases repository)
```

**Do not confuse `distributionManagement/repository` with `project/repositories/repository`.** One defines **the upload target for the project's artifacts**, while the other defines **sources for downloading dependencies**. This is the core distinction of the lesson.

## 2. How do `install`, `deploy`, and consumption differ?

| Activity | Maven phase/mechanism | Where data goes or is read from |
| --- | --- | --- |
| Compile/test/package | `mvn package` | Output under `target/` |
| Full verification | `mvn verify` | QA/test results, not automatically published |
| Install | `mvn install` | **Local Maven repository** of the machine/runner |
| Deploy | `mvn deploy` | **Remote deployment repository** per `distributionManagement`/override |
| Consumer dependency resolution | `<dependencies>` with download repos list | Local cache first, then authorized remote repositories |
| Upload site docs | `distributionManagement/site` with appropriate site deployment plugin | **Different** from artifact deployment |
| Deploy a standalone file | `deploy:deploy-file` | An independent artifact per plugin parameters; differs from project deploy lifecycle |

Under the default lifecycle, invoking `mvn deploy` also runs preceding phases, including `package`, `verify`, and `install` (unless altered by configuration/flags/plugin behavior). **`mvn deploy` is not an alias for `mvn install`.**

The default local repository is normally `~/.m2/repository`, though it can be set via `settings.xml` or `-Dmaven.repo.local`. A JAR in `target/` is **not yet** a deployed artifact.

The Maven Deploy Plugin is responsible for publishing multiple consistent components for the artifact: JAR/WAR, POM, attached artifacts, metadata, and checksums as appropriate depending on configuration and repository implementation. It does not just copy a single JAR file manually.

## 3. Structure of `distributionManagement`

Two-channel policy template in `pom.xml`:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <name>Company Maven Releases</name>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>

    <snapshotRepository>
        <id>company-snapshots</id>
        <name>Company Maven Snapshots</name>
        <url>https://repo.example.invalid/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

**This is an illustrative configuration snippet for a repository manager, not a real server address.** The `example.invalid` domain is not used for deploying. In a real project, replace it with an HTTPS URL of a repository manager authorized by administrators.

Element breakdown:

| Element | Role |
| --- | --- |
| `distributionManagement` | Configures artifact/site **publication** information |
| `repository` | Release deploy target; may also act as fallback for snapshots if `snapshotRepository` is missing |
| `snapshotRepository` | Dedicated deploy target for SNAPSHOT-style versions |
| `id` | Stable identifier of the target; used to match `settings.xml/servers/server/id` |
| `name` | Descriptive name for humans reading logs/POM |
| `url` | Upload path provided by the repository manager; can be HTTPS or file transport |
| `uniqueVersion` | Model field related to creating unique timestamped snapshots; by default unique snapshots should be used |
| `site` | Separate target for documentation/site, not a replacement for the JAR/POM repository |

**Do not put usernames, passwords, or access tokens into the POM.** POMs are usually committed and published alongside the artifact; credentials belong in the user/CI environment, typically via `settings.xml` and a secret store.

### 3.1. Which target does Maven choose?

For the same POM containing both targets:

| Project version | Selected deploy target (when not overridden) |
| --- | --- |
| `1.0.0-SNAPSHOT` | `distributionManagement/snapshotRepository` |
| `2.0.0-SNAPSHOT` | `distributionManagement/snapshotRepository` |
| `1.0.0` | `distributionManagement/repository` |
| `1.0.1` | `distributionManagement/repository` |
| `2.0.0-RC1` | Normally not a snapshot under the `-SNAPSHOT` suffix rule, so goes to release destination |
| `1.0.0-SNAPSHOT` but POM lacks `snapshotRepository` | **Fallback** to `distributionManagement/repository` |

Maven determines the version type from the project model, **not from the Git branch name**. A branch named `release` whose POM version still ends in `-SNAPSHOT` still results in a SNAPSHOT. A branch named `develop` whose POM has a release version will attempt to deploy to the release target if permitted by the system.

**Safety rule:** before running deploy, read the effective version, upload target, and server blocking policies. Do not guess from the CI job name.

## 4. What kind of development version is SNAPSHOT?

Version `1.0.0-SNAPSHOT` normally indicates content that can change before the final release. When deployed to a standard Maven repository with unique snapshots, a snapshot build may be stored under filenames **with a timestamp and build number**; the version requested by consumers remains `1.0.0-SNAPSHOT`.

Illustrative example, **not real timestamps**:

```text
repository path:
dev/course/channel-demo/1.0.0-SNAPSHOT/

deployed files (example):
channel-demo-1.0.0-20261110.090000-1.jar
channel-demo-1.0.0-20261110.090000-1.pom
maven-metadata.xml
...
```

Subsequent deploys may add a new build number and update metadata to point to the corresponding published build. Exact filenames/timestamps are determined by the Maven repository, time, and deployment process.

Consumers still declare:

```xml
<dependency>
    <groupId>dev.course</groupId>
    <artifactId>channel-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</dependency>
```

Maven uses metadata/cache/update policy to determine which snapshot to download. **Do not manually copy a timestamped filename into the dependency version** just to bypass understanding the SNAPSHOT mechanism; use the proper coordinates and metadata.

### 4.1. Difference from RELEASE

When changing the project version to `1.0.0`, the release artifact in a Maven 2-style repository layout typically has the path:

```text
dev/course/channel-demo/1.0.0/
    channel-demo-1.0.0.jar
    channel-demo-1.0.0.pom
    ...
```

**RELEASEs should be immutable:** for the same GAV, different consumers expect to download **the exact same bytes**. Repository managers like Nexus Repository or Artifactory can enforce a policy disallowing release redeploys; that is typically a **server policy**, not just an XML condition in the Maven Deploy Plugin.

Discovering a bug in an already-published release should normally lead to **a new version**, not silently overwriting the old version.

### 4.2. `uniqueVersion` is not a classification switch

The Maven model has a `uniqueVersion` field relating to how unique snapshot versions are named; the standard default behavior is generating timestamps/build numbers. **Do not set `<uniqueVersion>false</uniqueVersion>` to turn a snapshot into a release or force overwrites at will.** That is not the goal of channel separation. Some repository managers and newer Maven versions also impose specific restrictions on non-unique snapshot behavior.

For reliable release management, retain the current unique snapshot mechanism and let the repository manager govern retention, cleanup, and immutability per repository type.

## 5. Three repository groups easily confused

In Maven, there are at least three configuration layers to distinguish:

### 5.1. Deployment destination

```xml
<distributionManagement>
    <repository>
        <id>releases-write</id>
        <url>https://repo.example.invalid/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>snapshots-write</id>
        <url>https://repo.example.invalid/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

During `mvn deploy`, the Maven Deploy Plugin uses this target (unless overridden on the command line or in plugin config). This is the **upload configuration**.

### 5.2. Download dependency repositories

```xml
<repositories>
    <repository>
        <id>releases-read</id>
        <url>https://repo.example.invalid/repository/releases/</url>
        <releases>
            <enabled>true</enabled>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
    <repository>
        <id>snapshots-read</id>
        <url>https://repo.example.invalid/repository/snapshots/</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>always</updatePolicy>
        </snapshots>
    </repository>
</repositories>
```

This is **download configuration** for dependencies. It does not substitute for `distributionManagement`. A POM with `<repositories>` but no `distributionManagement` may still lack a valid target for `mvn deploy`.

### 5.3. `pluginRepositories` and mirrors

- `<pluginRepositories>`: source for downloading Maven plugins such as Compiler, Surefire, and Deploy Plugin. Not an upload target for the project artifact.
- `<mirrors>` in `settings.xml`: changes where Maven finds/downloads artifacts or plugins from repositories matching `mirrorOf`, which may point to an internal repository group/proxy.
- **Mirrors serve resolution/download; they are not a mechanism to automatically redirect `distributionManagement` uploads.** To change the publish target, configure the deployment target or use an appropriate override.
- A repository manager may provide a **read-only group URL** for consumers alongside **hosted release/snapshot URLs** for publishers to upload. Do not upload to a group/download URL unless the repository manager explicitly allows it.

Summary table:

| Configuration | Data direction | Responsibility |
| --- | --- | --- |
| `distributionManagement/repository` | Build → remote | Publish releases |
| `distributionManagement/snapshotRepository` | Build → remote | Publish snapshots |
| `repositories` | Remote → local cache | Resolve dependencies |
| `pluginRepositories` | Remote → local cache | Resolve plugins |
| `settings.xml/servers` | Credentials for connections | Authenticate by `id` |
| `settings.xml/mirrors` | Replace/route repository downloads | Read caching/proxying |
| `~/.m2/repository` | Local filesystem | Cache/install artifacts |

One server may share infrastructure/hosts across multiple URLs, yet **channels and write permissions** should still differ.

## 6. Server-side separation policies matter more than just adding XML

Simply declaring two URLs in the POM **does not guarantee** releases and snapshots will never mix. Both the repository manager and CI must enforce policy:

| Criterion | SNAPSHOT repository | RELEASE repository |
| --- | --- | --- |
| Purpose | Continuous integration/dev/test | Stable release versions |
| Accepted versions | `-SNAPSHOT` | Release versions without `-SNAPSHOT` |
| Redeploy same GAV | May allow multiple unique snapshot builds | Should forbid overwrite/be immutable |
| Retention | Prune old snapshots by age/count | Retain per release/audit/retention policy |
| Write access | Dedicated build/dev CI, limited scope | Release pipeline / approved maintainers |
| Consumer | Integration/test environments | Staging/production per policy |
| Naming | Timestamped unique snapshots and metadata | Stable version files |
| CI trigger | Typically development branches | Tag/release approval/signing |
| Audit | Commit/build run metadata | Release provenance, approval, checksums, signatures when needed |

**Separating access permissions** is a practical safeguard. If every developer build has permission to deploy releases, an accidentally edited POM version can push an experimental build into the official repository even when the POM has both URLs configured properly.

A repository manager can enable a **repository-specific version policy** to reject uploads of the wrong type. The Maven client routes by version, while the server acts as the final gate rejecting mismatched artifacts.

### 6.1. Download policies are not upload gates

In `<repositories>` or a `settings.xml` profile, these two blocks:

```xml
<releases>
    <enabled>true</enabled>
    <updatePolicy>daily</updatePolicy>
</releases>
<snapshots>
    <enabled>false</enabled>
</snapshots>
```

determine **whether the consumer searches this remote repository for that artifact type** and how often cache/metadata is refreshed. They **do not replace** write permissions or upload policies on `distributionManagement` or the repository manager.

For example, `<snapshots><enabled>false</enabled></snapshots>` in a download repository does not prevent the Maven Deploy Plugin from uploading a snapshot to another URL. To block wrong channels, use server-side version policies and CI checks.

### 6.2. `updatePolicy` for SNAPSHOTs

When reading/downloading, a Maven repository policy can use:

- `always`: check for updates on every run per resolver rules.
- `daily`: common default, check once per day.
- `interval:X`: minutes between checks.
- `never`: avoid checking for newer versions when already present locally.

`mvn -U` can force updating snapshot metadata/artifacts from remote, yet **it does not create a new deploy**, does not rebuild dependency sources outside the reactor, and does not fix wrong URLs/credentials.

A production CI build should avoid `-SNAPSHOT` dependencies when reproducible immutable builds are required. Merely increasing the check frequency does not make a SNAPSHOT immutable.

## 7. Safe practice: deploying into two local directory repositories

To learn the separation mechanism **without needing credentials or a remote server**, use the **file transport** targeting two separate local directories. The Maven Deploy Plugin still uses the deployment lifecycle and generates Maven-style repository metadata; the lesson's destination is simply a lab directory.

Structure:

```text
workspace-lab/
├── channel-demo/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/course/
│       │   ├── Greeter.java
│       │   └── App.java
│       └── test/java/dev/course/
│           └── GreeterTest.java
├── consumer-demo/
│   ├── pom.xml
│   └── src/main/java/dev/consumer/ConsumerApp.java
└── repo-lab/
    ├── releases/     (Maven will create when deploying a release)
    └── snapshots/    (Maven will create when deploying a snapshot)
```

**Prerequisites:** JDK 17+, Apache Maven 3.9.x or compatible, internet or local cache to download plugins/JUnit on the first run. Example commands use **relative `file:../repo-lab/...` paths**; run from the exact `channel-demo` or `consumer-demo` directory as instructed. In environments/URIs that do not support relative file URLs, use a **valid absolute file URI** for your OS, such as `file:///home/user/workspace-lab/repo-lab/releases` on Unix. Do not use another machine's path by copying it verbatim.

**Do not run these commands to upload to a company repository.** All example POMs set their write destinations to the local filesystem.

## 8. Complete sample POM: `channel-demo/pom.xml`

Create `workspace-lab/channel-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>channel-demo</artifactId>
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
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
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

    <distributionManagement>
        <repository>
            <id>lab-releases</id>
            <name>Local Lab Releases</name>
            <url>file:../repo-lab/releases</url>
        </repository>
        <snapshotRepository>
            <id>lab-snapshots</id>
            <name>Local Lab Snapshots</name>
            <url>file:../repo-lab/snapshots</url>
        </snapshotRepository>
    </distributionManagement>
</project>
```

Even though they are named `lab-releases` and `lab-snapshots`, these are just **two local directories**, not commercial repositories with overwrite-blocking policies. This setup allows **observing upload destination selection**; server rejection of a mismatched release/snapshot channel must be tested against a real repository manager in an authorized environment.

The initial version is `1.0.0-SNAPSHOT` so the first deploy goes to `snapshotRepository`. Plugin `maven-deploy-plugin:3.1.4` is pinned so command syntax remains consistent; no extra execution is needed because the `deploy` goal is already bound to the `deploy` phase in Maven's default lifecycle for a JAR project.

## 9. Java 17 sources and three unit tests

### 9.1. `Greeter.java`

Create `channel-demo/src/main/java/dev/course/Greeter.java`:

```java
package dev.course;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "Tên không hợp lệ");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
```

### 9.2. `App.java`

Create `channel-demo/src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("APP: " + Greeter.greet(" Maven "));
    }
}
```

After compiling, the **exact** stdout produced by `main` is:

```text
APP: Xin chào, Maven!
```

### 9.3. `GreeterTest.java`

Create `channel-demo/src/test/java/dev/course/GreeterTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreeterTest {
    @Test
    void trimsName() {
        assertEquals("Xin chào, Maven!",
                Greeter.greet(" Maven "));
    }

    @Test
    void rejectsBlank() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeter.greet("   "));
    }

    @Test
    void rejectsNull() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeter.greet(null));
    }
}
```

**3 tests** check Unicode, blank, and null inputs. All depend only on Java/JUnit; no network is required once dependencies are resolved.

## 10. Build, verify, and install before deploying

Starting at `workspace-lab`, enter the project:

```bash
cd channel-demo
mvn -version
mvn clean verify
java -cp target/classes dev.course.App
```

Expected:

```text
APP: Xin chào, Maven!
```

Expected Surefire log contains:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is a **truncated log showing only key indicators**, not the full Maven output.

After `verify`, the JAR is at:

```text
channel-demo/target/channel-demo-1.0.0-SNAPSHOT.jar
```

Try:

```bash
mvn clean install
```

This command installs the artifact + POM into the user/runner's **local Maven repository**. It **has not executed the deploy phase yet**, so do not use the result of `install` to infer that `repo-lab/snapshots` already holds remote-style published artifacts.

**Do not run `java -jar target/channel-demo-1.0.0-SNAPSHOT.jar`** when the POM has no `Main-Class` in the manifest. Use `java -cp target/classes dev.course.App` for the runnable demo; packaging an executable JAR is a separate topic.

## 11. Deploy SNAPSHOT into the `snapshotRepository` directory

While in `workspace-lab/channel-demo`:

```bash
mvn clean deploy
```

Note that this command **writes to the filesystem in `repo-lab`**. In this lesson, the URLs are `file:../repo-lab/...`, so there is zero remote upload to any company server.

While the project version is still `1.0.0-SNAPSHOT`:

1. Maven runs compile, test, package, verify, install.
2. Deploy Plugin detects a SNAPSHOT project.
3. It selects the `lab-snapshots` target under `distributionManagement/snapshotRepository`.
4. It publishes the JAR/POM/metadata into `../repo-lab/snapshots` following Maven repository layout.
5. The `../repo-lab/releases` directory **is not the destination for this SNAPSHOT artifact**.

Typical resulting paths:

```text
workspace-lab/repo-lab/snapshots/dev/course/channel-demo/1.0.0-SNAPSHOT/
    channel-demo-1.0.0-<timestamp>-<build>.jar
    channel-demo-1.0.0-<timestamp>-<build>.pom
    maven-metadata.xml
    ...
```

The `<timestamp>` and `<build>` placeholders in the diagram are **descriptions of Maven-generated names**, not literal filenames learners should type. When verifying in practice, inspect the `Uploading to lab-snapshots` output and `ls/dir` the destination directory.

In Bash/zsh (from `channel-demo`):

```bash
find ../repo-lab/snapshots -type f
```

In PowerShell:

```powershell
Get-ChildItem -Path ..\repo-lab\snapshots -Recurse -File
```

Inspecting metadata helps confirm this is a published snapshot repository, not just a JAR sitting in `target`.

## 12. Switching to RELEASE and observing different routing

To experiment with a release, change **only** the version in `channel-demo/pom.xml`:

```xml
<version>1.0.0</version>
```

This is an action in the **lab project**, not a request to edit the POM of a project used in production. Avoid accidentally changing versions of other dependencies or plugins.

From `channel-demo`:

```bash
mvn clean verify
mvn clean deploy
```

Because the version is now `1.0.0` (without `-SNAPSHOT`), Deploy Plugin selects **`lab-releases`**. Expected output:

```text
workspace-lab/repo-lab/releases/dev/course/channel-demo/1.0.0/
    channel-demo-1.0.0.jar
    channel-demo-1.0.0.pom
    ...
```

The previously deployed snapshot remains in `repo-lab/snapshots` and does not turn into a release just because you changed the POM version. Maven creates a **new artifact version** with the release GAV; it does not “promote” or move the snapshot file into the release repository by default.

**Important note:** In a file-based lab without a repository manager's immutable release policy, repeating `mvn deploy` with the same release GAV may overwrite it. On real release systems, configure the server to **reject release redeploys** and use a controlled release workflow.

After the experiment, you can switch the lab version back to `1.0.0-SNAPSHOT` if you want to continue practicing on the development channel, but **do not manually edit artifacts already published in the repository**.

## 13. Consumer: configuring a DOWNLOAD source distinct from DEPLOY

An independent consumer wants to use the JAR deployed into `repo-lab`. Create the `workspace-lab/consumer-demo` project next to `channel-demo`, outside `channel-demo`'s reactor.

### 13.1. `consumer-demo/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.consumer</groupId>
    <artifactId>channel-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.course</groupId>
            <artifactId>channel-demo</artifactId>
            <version>1.0.0-SNAPSHOT</version>
        </dependency>
    </dependencies>

    <repositories>
        <repository>
            <id>lab-releases-read</id>
            <url>file:../repo-lab/releases</url>
            <releases>
                <enabled>true</enabled>
            </releases>
            <snapshots>
                <enabled>false</enabled>
            </snapshots>
        </repository>
        <repository>
            <id>lab-snapshots-read</id>
            <url>file:../repo-lab/snapshots</url>
            <releases>
                <enabled>false</enabled>
            </releases>
            <snapshots>
                <enabled>true</enabled>
                <updatePolicy>always</updatePolicy>
            </snapshots>
        </repository>
    </repositories>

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
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Notable points:

- The consumer uses **`<repositories>`** and **does not need `distributionManagement`** because the consumer only downloads dependencies and builds itself.
- `lab-snapshots-read` allows only snapshot downloads; `lab-releases-read` allows only release downloads.
- `updatePolicy=always` for snapshots makes updates from `repo-lab` easy to observe in the experiment; **it should not be applied by default in production** when reproducible builds are required.
- The consumer is requesting `1.0.0-SNAPSHOT`, matching the artifact deployed in section 11. If you want to use the release, change the dependency version to `1.0.0` after completing section 12.

### 13.2. `ConsumerApp.java`

Create `consumer-demo/src/main/java/dev/consumer/ConsumerApp.java`:

```java
package dev.consumer;

import dev.course.Greeter;

public final class ConsumerApp {
    private ConsumerApp() {
    }

    public static void main(String[] args) {
        System.out.println(
                "CLIENT: " + Greeter.greet(" Kho lưu trữ "));
    }
}
```

Expected stdout line:

```text
CLIENT: Xin chào, Kho lưu trữ!
```

### 13.3. Building the consumer

After deploying the snapshot, move from `workspace-lab/channel-demo` back to `workspace-lab` and into the consumer:

```bash
cd ../consumer-demo
mvn clean package
mvn -q compile exec:java -Dexec.mainClass=dev.consumer.ConsumerApp
```

Maven downloads the dependency `dev.course:channel-demo:1.0.0-SNAPSHOT` via the declared `repositories` when needed and may store it in the local cache. Exec Maven Plugin runs `ConsumerApp` with a runtime classpath containing the dependency.

If the consumer already has an artifact with the same GAV in the local repository from an earlier run, Maven resolver may use/update it according to metadata/policy. **To prove conclusively that the download source is `repo-lab`**, use a separate test local Maven repository or inspect `mvn -X` logs while guarding sensitive info.

If you change the consumer dependency version to `1.0.0` after deploying the release, Maven will look in `lab-releases-read` instead of the snapshot-only repository.

## 14. Credentials: match `id` with `settings.xml`, never write in `pom.xml`

When moving from a local file directory lab to a real HTTPS repository manager, publishers typically need authentication. Put the **deploy destination** in the POM:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.invalid/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.invalid/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

And put **login credentials** in a protected user/CI `settings.xml`, for example:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.MVN_RELEASE_USER}</username>
            <password>${env.MVN_RELEASE_TOKEN}</password>
        </server>
        <server>
            <id>company-snapshots</id>
            <username>${env.MVN_SNAPSHOT_USER}</username>
            <password>${env.MVN_SNAPSHOT_TOKEN}</password>
        </server>
    </servers>
</settings>
```

**This example only illustrates the structure**; it contains no real secrets and does not use `example.invalid` to connect. The environment variables must be supplied properly by a CI secret manager.

- `server/id` must match `distributionManagement/repository/id` or `snapshotRepository/id` exactly.
- These `id`s **are not usernames**; `id` identifies the credentials/connection settings set used for a repository.
- The same account might have two different permissions; separating release and snapshot roles/permissions is generally better.
- Do not hardcode passwords/tokens into the POM, git history, or command-line arguments that easily get logged.
- Maven supports credential management/encryption depending on version; settings and key material must still be protected.
- Some recent Maven releases add mechanisms restricting credentials by repository origin; when upgrading Maven, check the security documentation for your version.

**Do not run deploy against a company repository just to practice this lesson.** Use the file lab or a staging repository authorized by an administrator.

### 14.1. Why do 401 and 403 differ?

- **401 Unauthorized**: usually missing/wrong credentials or authentication challenge.
- **403 Forbidden**: credentials may be valid, yet lack write permission, the repo is locked, or policy forbids the action.
- **404 Not Found**: wrong URL/path, nonexistent endpoint, or some systems hide resources.
- **409 Conflict / 400 Bad Request**: may be caused by version policy, forbidden release redeploy, wrong repository type, or repository manager metadata validation.

Read the specific response body and server logs; do not claim every repository manager returns the same status for all cases.

## 15. What happens when `snapshotRepository` is missing?

The following POM:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.invalid/repository/releases/</url>
    </repository>
</distributionManagement>
```

**does not automatically prevent SNAPSHOTs from being routed to the release URL.** Per the Maven POM reference, when `snapshotRepository` is not declared, `repository` may be used for snapshot distribution.

What can happen:

- The Maven client attempts to upload `1.0.0-SNAPSHOT` to the release URL.
- A repository manager with a release-only policy may **reject** it.
- If the server enforces no policy, a SNAPSHOT may be pushed into what the team thought was a releases-only repository.

Therefore, “writing only `repository` because we only do releases” must be paired with a **CI policy** rejecting project versions still ending in `-SNAPSHOT` on the release pipeline. For the clearest separation, declare both targets and enforce server policies.

**Conversely:** having only `snapshotRepository` without `repository` is insufficient for a normal RELEASE deploy; the Maven Deploy Plugin needs a release target or a valid override configuration.

## 16. Overriding deployment repositories on the CLI

Maven Deploy Plugin 3.x supports overrides, useful for staging/CI when you do not want to modify the POM:

- `-DaltDeploymentRepository=id::url`: general alternative destination.
- `-DaltReleaseDeploymentRepository=id::url`: alternative destination when project version is a release.
- `-DaltSnapshotDeploymentRepository=id::url`: alternative destination when project version is a snapshot.

Example **publishing only into a local lab directory**:

```bash
mvn clean deploy "-DaltSnapshotDeploymentRepository=lab-staging::file:../repo-lab/staging-snapshots"
```

Run in `channel-demo` with project version `1.0.0-SNAPSHOT`. This overrides the snapshot destination for a single invocation.

**Maven Deploy Plugin 3.x syntax is `id::url`.** Very old guides for Deploy Plugin 2.x may use `id::layout::url`; do not mix the two formats.

Because overrides can alter the POM's publication URL, treat them as **privileged options**:

1. Verify the actual Deploy Plugin version.
2. Check the effective project version.
3. Confirm the URL and `id` belong to the intended publish environment.
4. Protect CI variables/credentials; never allow untrusted input to choose the upload URL.
5. Inspect `Uploading to...` logs and verify the destination repository after deploy.
6. Maintain repository manager policies blocking SNAPSHOTs from entering releases and blocking overwrites of immutable releases.

**A Maven mirror for downloads is not equivalent to `altDeploymentRepository` for uploads.**

## 17. DeployPlugin settings: skip, retry, and multi-module

For Maven Deploy Plugin 3.x, several parameters are worth knowing:

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `maven.deploy.skip` | Skips deploy per configuration; values `true`, `releases`, or `snapshots` depending on plugin version | Check plugin version and CI job |
| `deployAtEnd` | Defers deploy in a multi-module reactor until the appropriate end of the deploy phase | **Does not make the transaction atomic** |
| `retryFailedDeploymentCount` | Enables retries on transient network upload errors | Does not replace investigating 401/403/policy errors |
| `altDeploymentRepository` | General upload URL override | `id::url` in 3.x |
| `altReleaseDeploymentRepository` | Release URL override | Does not guarantee server immutability |
| `altSnapshotDeploymentRepository` | Snapshot URL override | Does not guarantee server accepts only snapshots |
| `deploy-file` goal | Pushes an arbitrary file to a Maven repo | Requires accurate GAV and POM/metadata |

Some teams want to avoid publishing SNAPSHOTs from a release job. You can configure plugin skip per the appropriate version, but **do not use skip as a substitute for a version-blocking policy** in the pipeline/server: a green job because deploy was skipped is not proof the artifact was published.

### 17.1. `deployAtEnd` is not all-or-nothing

In a multi-module reactor, by default the plugin can deploy each module as it reaches the `deploy` phase. If a later module fails, earlier artifacts have already been published.

`deployAtEnd=true` can reduce this risk by waiting until the appropriate end of the build before deploying. However:

- It does not guarantee rollback of already-uploaded artifacts.
- If one request in the deploy batch fails after earlier successful requests, the repository may be partially published.
- Modules/plugins not sharing the same execution config may still deploy at a different time.
- If the deployed artifacts span multiple repositories, there is no automatic distributed transaction.

Therefore, a multi-module release pipeline needs **staging repository, validation, promotion, and rollback policies** from the repository manager. Never claim `deployAtEnd=true` “guarantees all modules are uploaded or none are.”

## 18. Managing repositories in a multi-module parent POM

Typically `distributionManagement` is placed in the parent POM so children inherit it:

```xml
<project>
    <!-- illustrative excerpt in parent -->
    <groupId>dev.course</groupId>
    <artifactId>parent-demo</artifactId>
    <version>2.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <distributionManagement>
        <repository>
            <id>company-releases</id>
            <url>https://repo.example.invalid/repository/releases/</url>
        </repository>
        <snapshotRepository>
            <id>company-snapshots</id>
            <url>https://repo.example.invalid/repository/snapshots/</url>
        </snapshotRepository>
    </distributionManagement>
</project>
```

This is a **snippet illustrating the parent's role**, not a runnable POM: a real Maven project also needs `modelVersion`, `modules`, parent declarations, and other elements.

When root/children inherit `distributionManagement`, each module can use the same destination URL while keeping different artifact GAVs. The Maven Deploy Plugin publishes the parent's POM and the children's artifacts depending on packaging/goals.

Do not confuse `<modules>` with inheritance: an aggregator that is not a child's parent does not necessarily pass down `distributionManagement`. Run:

```bash
mvn help:effective-pom
mvn help:active-profiles
```

to verify which effective settings each module uses. Do not deploy while effective URLs or project versions remain unclear.

## 19. CI/CD: safe branching policy

A release pipeline can choose its path based on **actual version**, **permissions**, and **approval process**:

```text
checkout source
     |
     v
mvn -B -ntp clean verify
     |
     +-- FAIL --> stop, report errors/tests/quality gate
     |
     +-- PASS
           |
           +-- version == *-SNAPSHOT ?
           |        |
           |        +-- yes -> snapshot publishing job
           |                  -> snapshot credential
           |                  -> snapshot-only repository
           |
           +-- version == stable release ?
                    |
                    +-- approval/tag/provenance checks
                    +-- release credential
                    +-- release-only repository
                    +-- immutable publication policy
```

This is a **policy diagram**, not a script that automatically infers branches/tags to auto-publish.

Governance recommendations:

- Untrusted pull request jobs **do not get release tokens**.
- Snapshot publishers only have write permission to the hosted snapshot repository.
- Release publishers only trigger from valid tags/approvals/commits and have write permission to the hosted release repository.
- Do not put tokens in `pom.xml`, output logs, artifacts, or public workspaces.
- Pin JDK/Maven/plugin versions, and run unit/integration tests and quality gates before deploy.
- Inspect server audit logs, checksums/signatures when supply-chain assurance is required, and artifact provenance.
- If publishing a release that already exists, **stop and release a new version** instead of turning off immutability.
- Every publish must verify the exact repository ID, URL, GAV, and metadata.

**Do not judge success solely by `BUILD SUCCESS`** if deploy was skipped or used an override to the wrong URL. Verify the actual remote repository, version, and metadata.

## 20. Common errors

| Symptom | Possible causes to check | Resolution |
| --- | --- | --- |
| `mvn deploy` reports missing repository | Missing `distributionManagement/repository` and no suitable alt repo | Add a valid target per workflow |
| SNAPSHOT uploaded to release URL | Missing `snapshotRepository` causing fallback to `repository` | Declare `snapshotRepository` and enable server policy |
| Release sent to snapshot URL | Wrong CLI override, misconfigured version/URL | Check POM, version, overrides, server rules |
| HTTP 401 | Missing/wrong credentials, mismatched server ID | Check `settings.xml/servers/server/id` |
| HTTP 403 | Account lacks publish permission or repo policy blocked it | Check roles/policies with admin |
| HTTP 404 | Wrong endpoint/URL or hidden resource | Check exact upload URL; do not use group/read-only URL |
| HTTP 409 | Release redeploy forbidden or metadata conflict | Do not overwrite; bump version/follow policy |
| Artifact in `target/` but missing remotely | Only ran `package`/`verify`, not `deploy` | Run `deploy` in an authorized environment |
| Artifact in local repo but remote empty | Only ran `install` | Distinguish `install` from `deploy` |
| Consumer cannot find snapshot | Consumer download repositories disallow snapshots | Enable the proper snapshot repository |
| Consumer sees old snapshot | Metadata/update policy/local cache | Check `maven-metadata`, `-U`, repo coordinates |
| `-U` still does not use new source | Dependency source is outside reactor and not deployed/installed | Build/publish appropriate version |
| Client downloads dependencies fine yet deploy FAILS | Download mirror and upload destination differ | Inspect `distributionManagement` |
| Deploy succeeds yet consumer doesn't see it | Consumer uses different URL/repo policy/credentials | Compare read URL, write URL, and permissions |
| Snapshot rejected in release repository | Repository manager enforces release-only policy | Expected behavior; fix version/target |
| Release rejected as redeploy | Immutable release policy | Increment version; do not disable policy |
| Multi-module only partially published | Error midway through reactor deploy requests | Use staging/promotion, check `deployAtEnd` |
| Green pipeline yet no artifact | `maven.deploy.skip` or deploy goal did not run | Verify plugin invocation and logs |
| File URI path wrong for OS | Relative `file:` URL resolved against wrong directory | Run from right cwd or use absolute URI |
| Settings has secret yet still 401 | Different server ID or credential scope / origin policy | Inspect effective settings carefully |
| Release branch still emits snapshot | POM version ends with `-SNAPSHOT` | Check effective version before deploy |
| JAR artifact exists without POM metadata | Manual upload instead of Maven Deploy Plugin | Use the deploy goal; do not copy files arbitrarily |

When an error occurs, inspect in order: **project version → effective `distributionManagement` → Maven goal → server ID/credentials → URL/type policy → logs/metadata**. Do not blindly retry in bulk against a release repository after hitting 409; retries can increase risk or mask the root cause.

## 21. Useful inspection commands

From the project containing the POM (read-only config inspection or build, no remote publish):

```bash
mvn -version
mvn help:effective-pom
mvn help:active-profiles
mvn clean verify
mvn dependency:tree
```

To inspect Deploy Plugin configuration:

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-deploy-plugin -Dgoal=deploy -Ddetail
```

To inspect the local publish lab after `mvn clean deploy` (using file-transport POM only):

```bash
find ../repo-lab -type f
```

In PowerShell:

```powershell
Get-ChildItem ..\repo-lab -Recurse -File
```

If Maven debugging is needed:

```bash
mvn -X clean verify
```

Note: **do not share raw verbose logs or `effective-settings`** if they contain tokens, internal server URLs, paths, or sensitive details. Also **never invoke `mvn deploy` in a real environment** just to capture logs: deploy has side effects, so target/staging and permissions must be explicit.

## 22. Self-check questions

1. In which data direction does `<distributionManagement><repository>` differ from `<repositories><repository>`?
2. Why doesn't `mvn install` automatically make the artifact appear on the release server?
3. Given version `1.2.0-SNAPSHOT` and both targets defined, which repository does Maven choose?
4. Given version `1.2.0` and both targets defined, which repository does Maven choose?
5. If `snapshotRepository` is not declared, where will a SNAPSHOT go?
6. Why does the release branch name not determine Maven snapshot/release routing?
7. How does a Maven unique timestamped SNAPSHOT differ from the `1.0.0-SNAPSHOT` version written in a consumer POM?
8. How should a repository manager handle release overwrites differently from snapshot overwrites?
9. Why is a download repository `<snapshots><enabled>false</enabled></snapshots>` not an upload gate?
10. Which value in `distributionManagement` must settings `server/id` match?
11. Why should credentials not reside in the POM?
12. Why isn't a Maven mirror automatically an upload target during `deploy`?
13. Build the lab project as SNAPSHOT, inspect the `repo-lab/snapshots` path, and identify JAR/POM/metadata.
14. Change the lab version to a release and deploy. Which repo contains `channel-demo-1.0.0.jar`?
15. Why doesn't `file:../repo-lab/releases` have immutability enforcement like a real hosted release repo?
16. Which section does the consumer POM need to download SNAPSHOTs from `repo-lab`?
17. When a consumer still uses an old snapshot, what do `updatePolicy` or `mvn -U` do?
18. Why doesn't `-U` replace `mvn deploy` when the library project source has just changed?
19. Does Deploy Plugin 3.x use the `id::url` or `id::layout::url` format?
20. How do `altDeploymentRepository`, `altReleaseDeploymentRepository`, and `altSnapshotDeploymentRepository` differ?
21. On a 403/409 when publishing a release, should you manually delete the old release's artifacts to retry?
22. Why is `deployAtEnd=true` not a multi-module atomic transaction?
23. If a build is green with `maven.deploy.skip=true`, has the artifact definitely been published?
24. Which checks and permissions does a release pipeline need to prevent pushing SNAPSHOTs into the release repo?
25. Why must POM version and artifact GAV be verified alongside provenance before publishing?

## 23. Release checklist

- [ ] Effective project version is right: `-SNAPSHOT` or release.
- [ ] `distributionManagement/repository` points to the appropriate **releases hosted URL**.
- [ ] `distributionManagement/snapshotRepository` points to the appropriate **snapshots hosted URL**.
- [ ] Missing `snapshotRepository` does not cause unintended fallback.
- [ ] Repo manager enforces separate snapshot/release version policies.
- [ ] Releases cannot be overwritten after publication.
- [ ] Snapshots have appropriate retention and metadata policies.
- [ ] DeployPlugin version and optional overrides have been verified.
- [ ] `server/id` matches repo ID, with credentials in the CI secret store.
- [ ] Download repositories/proxies are not confused with upload destinations.
- [ ] CI runs full compile/tests/verify/quality gates.
- [ ] Publish job has least privilege and approval for releases.
- [ ] If using multi-module, partial-deploy/staging recovery is designed.
- [ ] Maven logs confirm the exact `Uploading to...` repository.
- [ ] After deploy, verify artifact POM, JAR, metadata, and checksums at destination.
- [ ] Consumer test uses the right version and read repository.
- [ ] Do not run production deploy just for practice.

## 24. Summary

In Maven, `distributionManagement` manages **publishing artifacts**:

- **`repository`** is the release target, and also serves as the fallback for SNAPSHOTs if `snapshotRepository` is not defined.
- **`snapshotRepository`** is the dedicated snapshot target, helping separate development from release streams.
- **`repositories` / `pluginRepositories` / `mirrors`** serve downloading/resolution, not replacing deploy configuration.
- **`settings.xml/servers`** provides credentials by repository `id`; never put secrets in the POM.
- **Maven Deploy Plugin** uploads artifact/POM/metadata; server policies govern acceptance conditions, permissions, and immutability.

The sample Java 17 project has three JUnit tests, prints **`APP: Xin chào, Maven!`**, and uses two file-based repositories `repo-lab/snapshots` and `repo-lab/releases` to observe routing. A separate consumer verifies artifact downloading and prints **`CLIENT: Xin chào, Kho lưu trữ!`**.

**Safe separation must be enforced in all three places: POM routing, repository manager policy, and CI permissions/approval.** Simply adding two XML tags without governing publication is not enough.

## 25. Official documentation

- [Apache Maven — POM Reference: Distribution Management](https://maven.apache.org/pom.html#distribution-management)
- [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html)
- [Apache Maven Deploy Plugin — deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html)
- [Apache Maven Deploy Plugin — Deploying with Network Issues](https://maven.apache.org/plugins/maven-deploy-plugin/examples/deploy-network-issues.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html)
- [Apache Maven — Deploying over HTTP, FTP and SSH](https://maven.apache.org/guides/mini/guide-deployment-transports.html)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
