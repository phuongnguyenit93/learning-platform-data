# Maven Release Plugin: Roles of release:prepare and release:perform

## 1. Why Does Maven Need Two Release Steps?

In the **Release Process** topic, you must distinguish two tasks that are often lumped together:

- **Locking down the exact release source:** verifying source control status, choosing the release version, switching the Maven POM to a stable version, running tests, committing, and creating an **SCM tag** to mark an immutable source revision.
- **Publishing artifacts of the locked source:** taking the exact source from the SCM tag, building/testing/packaging, and **deploying** JAR/POM/attachments to a Maven artifact repository.

**Maven Release Plugin** coordinates those two tasks via two main goals:

1. **`release:prepare`**: prepares the release version in SCM; creates release commits/tag and updates the working branch to the next development version. *By default, this goal does not deploy artifacts to a repository*.
2. **`release:perform`**: using the tag/SCM information created by prepare, checks out the tagged source and executes publishing Maven goals; usually includes `deploy` to publish artifacts. *This goal does not simply build the current working tree state*.

Logical diagram:

```text
Working tree, version 1.0.0-SNAPSHOT
          |
          v
    release:prepare
          |
          +-- check SCM clean / snapshot dependencies
          +-- set release version 1.0.0
          +-- run preparation goals (default: clean verify)
          +-- commit release POM(s)
          +-- create SCM tag release-lab-1.0.0
          +-- bump working branch to 1.0.1-SNAPSHOT
          +-- commit next development POM(s)
          +-- write local release.properties descriptor
          |
          v
    release:perform
          |
          +-- read SCM tag from release.properties
          +-- checkout tag into target/checkout
          +-- fork Maven against source in checkout
          +-- run perform goals (deploy by default;
          |   may include site-deploy with site config)
          +-- release JAR/POM goes to Maven repository
          |
          v
  Tag remains at 1.0.0
  Working branch remains at 1.0.1-SNAPSHOT
  Artifact coordinates: dev.course:release-lab:1.0.0
```

**Three distinct entities:** SCM tag = source milestone in Git/SVN; Maven artifact version = JAR/POM coordinates for consumers to download; `release.properties` = temporary descriptor for the local release session. Do not treat any one of the three as a substitute for the other two.

This lesson references **Maven Release Plugin 3.3.1**, Maven 3.9.x, and Java 17. Versions are pinned for the examples, not as claims of the latest releases. This is technical documentation and a hands-on lab **on a local sandbox repository**; no command needs to be executed against production SCM or artifact repositories.

## 2. Comparing release:prepare with release:perform

| Aspect | `release:prepare` | `release:perform` |
| --- | --- | --- |
| Purpose | Lock POM version, tag source, prepare next dev branch | Build and publish artifacts from SCM tag |
| Primary code source | Current Git/SVN working copy | Clean checkout of the locked tag |
| Working tree check | Checks for uncommitted changes | Uses checkout of the tagged source |
| Version handling | `x-SNAPSHOT → x → y-SNAPSHOT` | Keeps the release version already in the tag |
| SCM side effects | Usually commits + tags and pushes (Git when config allows) | Usually checkout; does not need to commit release version changes |
| Maven build | Preparation goals, default `clean verify` | Perform goals, default at least `deploy` |
| Maven artifact publication | **Not its default purpose** | **Yes**, if goals/deploy config allow |
| Supporting files | `release.properties`, POM backups/variants per phase | Uses release descriptor and checkout workspace |
| Key dependencies | Clean SCM, SCM write/tag permissions, version/dependency policy | SCM read/checkout, artifact repository write permissions, build environment |
| Main outcome | An SCM tag + new development branch state | Release artifacts from the tag consumable via repository |

**"Prepare succeeded" does not mean artifacts were deployed.** Likewise, a manual `mvn deploy` build can upload a JAR yet **does not create a release SCM tag** under the Release Plugin mechanism.

## 3. The Lifecycle Picture: The Release Plugin Is Not a Phase

Maven has a default lifecycle:

```text
validate -> compile -> test -> package -> verify -> install -> deploy
```

By contrast, `release:prepare`/`release:perform` are **Maven Release Plugin goals** that orchestrate dedicated steps across SCM and Maven invocations.

- `mvn clean verify` only builds/tests the project along the lifecycle; it does not tag Git.
- `mvn install` places artifacts into the local Maven repository; it does not tag or publish remotely.
- `mvn deploy` runs through deployment and can publish artifacts at the current project version; it does not create a release tag automatically.
- `mvn release:prepare` executes the SCM release workflow, where **by default it forks/runs `clean verify`** after temporarily changing the POM to the release version.
- `mvn release:perform` checks out the release tag and executes the release build (typically `deploy`).

Specifically in Maven Release Plugin 3.3.1, the default perform goals are:

- **`deploy`** when the project has no `distributionManagement/site`.
- **`deploy site-deploy`** when `distributionManagement/site` is present, per this version's goal parameters.

If a pipeline wants different goals, configure `<goals>` or `-Dgoals` intentionally to ensure both tests and the right artifacts are published. **Do not arbitrarily replace perform goals with `package`** and declare the release complete; `package` does not upload artifacts.

### 3.1. Why Can Tests Run Twice?

Typically:

1. Prepare runs `clean verify` with the POM switched to the release version to confirm source and POM are valid before tagging.
2. Perform checks out the tag and runs `deploy`; the deploy lifecycle runs through compile, test, package, verify, install, and then deploy.

When default plugin/phases are kept, tests appearing **twice** in a release workflow is not a bug. The executions run in **two different contexts**: preparation in the working copy versus building from the release-tagged checkout. If there is a reason to reduce duplication, consider caching/staging after understanding the trade-offs rather than blindly disabling tests in perform.

## 4. Sequence of SCM and Version Changes Through Prepare

Assume input source:

```xml
<groupId>dev.course</groupId>
<artifactId>release-lab</artifactId>
<version>1.0.0-SNAPSHOT</version>
```

Desired release version: `1.0.0`.

Desired next development version: `1.0.1-SNAPSHOT`.

Planned tag name: `release-lab-1.0.0`.

Typical sequence of `release:prepare`:

1. Checks POM, SCM connection, clean working tree, and preparation requirements.
2. Checks unresolved snapshot dependencies/plugins per release policy. A release should not depend on a mutable external SNAPSHOT; in multi-module builds, the plugin has mechanisms to adjust internal module versions.
3. Determines release version, development version, and tag name (via prompts or non-interactive parameters).
4. Changes POM(s) from `1.0.0-SNAPSHOT` to `1.0.0`; updates SCM tag metadata.
5. Runs preparation goals (default `clean verify`) against the release-version POM.
6. Commits release POM(s).
7. Creates tag `release-lab-1.0.0` in Git/SVN.
8. Changes working branch POM(s) to `1.0.1-SNAPSHOT`.
9. Commits development POM(s); saves release state for perform to use.
10. With Git and appropriate default config, the plugin can push commits/tags upstream; requires permissions and compatible branch policies.

You can visualize the state:

```text
Git branch:
  commit A: pom version 1.0.0-SNAPSHOT (before release)
       |
  commit B: pom version 1.0.0  <-- tag release-lab-1.0.0
       |
  commit C: pom version 1.0.1-SNAPSHOT (working branch HEAD)

Release artifact build later:
  dev.course:release-lab:1.0.0
  source = commit B/tag release-lab-1.0.0
```

**Never use working branch HEAD after prepare to represent the release source**: HEAD at that point typically already contains the **next development version**. Perform must use the tag.

### 4.1. SCM Tag vs. Artifact Version

Git tags can follow an organization's chosen convention (`v1.0.0`, `release-lab-1.0.0`, etc.). A Maven artifact GAV does not automatically become a Git tag.

Example:

```text
SCM tag:             release-lab-1.0.0
groupId:             dev.course
artifactId:          release-lab
artifact version:    1.0.0
release artifact:    release-lab-1.0.0.jar
next branch version: 1.0.1-SNAPSHOT
```

At prepare time, the Git tag may already exist **while the JAR artifact has not yet been published**. After perform, both the SCM tag and the artifact should be verified for version/provenance.

## 5. `release.properties`, Backup POMs, and Checkout Directory

The Release Plugin uses a **release descriptor** named `release.properties` in the working copy to record phase info, SCM/tag, and parameters needed for perform/resume. Exact key details vary by plugin version; **do not create or edit this file manually**.

Some files generated around prepare/dry-run may include:

```text
release.properties
pom.xml.releaseBackup
pom.xml.tag
pom.xml.next
pom.xml.backup  (depending on scenario/version)
target/
    checkout/
```

These are **possible names/paths**, not a guarantee that every invocation produces all of them. During dry-run, Maven Release Plugin typically creates preview POM variants to verify changes without committing/tagging for real.

Key facts to remember:

- `release.properties` is critical so `release:perform` knows which tag was prepared.
- `target/checkout` is the default checkout for perform; it is not the working tree that was bumped to next development.
- Backup POMs support recovery/rollback on failure.
- `release:clean` cleans temporary release files/descriptors; it **does not replace an SCM rollback**.
- **Do not run `release:clean` between a successful prepare and perform** when perform needs the current descriptor.
- The descriptor is local state: if running perform on another machine, preserve/transfer the descriptor properly or supply SCM connection/tag via a plugin-supported mechanism.

Do not commit these temporary release files into Git. They should generally be ignored and exist only in the release workspace.

## 6. Configuring Maven Release Plugin in the POM

A small application only needs Java source/JUnit, Maven Release Plugin, SCM metadata, and `distributionManagement` to run the full workflow experiment. The POM can declare:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-release-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <tagNameFormat>@{project.artifactId}-@{project.version}</tagNameFormat>
        <preparationGoals>clean verify</preparationGoals>
        <goals>deploy</goals>
    </configuration>
</plugin>
```

This is a **plugin snippet** to place under `<build><plugins>` in a complete POM. Use the placeholder `@{project.version}`, **not `${project.version}`**, in `tagNameFormat` so the Release Plugin evaluates the version after transforming the POM. `<goals>deploy</goals>` is an illustrative decision: publish only the Maven artifact without attempting `site-deploy`.

### 6.1. Common Prerequisites

- Git or an SCM provider supported by Maven Release Plugin is on `PATH`/configured.
- Source is committed with no uncommitted changes that fail prepare.
- Valid `<scm><connection>...` and usually `<developerConnection>...`; the CI account has commit/tag/push permissions.
- If the repository manager uses HTTPS, separate settings credentials for SCM authentication are needed.
- POM version is in development form `x-SNAPSHOT`; the planned release version is valid and its tag does not collide.
- No external SNAPSHOT dependencies violate policy.
- Build/test/quality gates are ready to run non-interactively.
- The checkout/tag is readable by the machine running perform.
- `distributionManagement/repository` points to a hosted release repository or sandbox file transport, **not a read-only mirror**.
- Consistent JDK/Maven/plugin versions configured for prepare and perform.
- Release CI workflow has approvals, protected branch/tag controls, and release credentials.

**Important:** Maven Release Plugin **does not provide the entire security/approval/provenance policy by itself**. It automates version transition/tagging/building/deploying; protecting the release also belongs to CI and SCM/repository servers.

## 7. Safe Hands-On Lab: Maven Java 17 + Local Git Bare Remote + File Repository

This section clearly differentiates the two stages without **touching corporate SCM or Maven repositories**. The sandbox paths belong to a **POSIX Linux/macOS** example; on Windows, replace them with valid environment paths and file URIs.

Choose a dedicated workspace:

```text
/tmp/mvn-release-sandbox/
├── remote.git/              (bare Git repository, acting as remote)
├── artifacts/
│   ├── releases/            (Maven file repository for releases)
│   └── snapshots/           (Maven file repository for SNAPSHOTs)
└── release-lab/             (working Git repository)
    ├── pom.xml
    ├── .gitignore
    └── src/
        ├── main/java/dev/course/
        │   ├── ReleaseMessage.java
        │   └── App.java
        └── test/java/dev/course/
            └── ReleaseMessageTest.java
```

**Requirements:** JDK 17+, Maven 3.9.x, Git 2.28+ (for `--initial-branch`), Bash/zsh, write access to `/tmp/mvn-release-sandbox`, and ability to download Maven plugins/JUnit if not already cached.

The commands in this section are **instructions for the learner to run in a separate sandbox**, not actions already executed in your workspace.

### 7.1. Create the Bare Remote and Working Directory

In Bash/zsh:

```bash
mkdir -p /tmp/mvn-release-sandbox
cd /tmp/mvn-release-sandbox

git init --bare --initial-branch=main remote.git

mkdir -p release-lab/src/main/java/dev/course
mkdir -p release-lab/src/test/java/dev/course
mkdir -p artifacts/releases artifacts/snapshots

cd release-lab
git init --initial-branch=main
git config user.name "Maven Release Lab"
git config user.email "maven-release-lab@example.invalid"
git remote add origin file:///tmp/mvn-release-sandbox/remote.git
```

This is a **local bare Git remote** to demonstrate prepare's commit/tag/push effects; it has nothing to do with corporate GitHub/GitLab accounts. Use a fictional Git identity scoped only to this lab repository; do not alter global Git config.

Do not re-run `git init` inside a real working repository. If you already have a working copy and remote, use a fresh lab directory to avoid accidental commits/tags.

### 7.2. Complete POM

Create `/tmp/mvn-release-sandbox/release-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>release-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <scm>
        <connection>scm:git:file:///tmp/mvn-release-sandbox/remote.git</connection>
        <developerConnection>scm:git:file:///tmp/mvn-release-sandbox/remote.git</developerConnection>
        <tag>HEAD</tag>
    </scm>

    <distributionManagement>
        <repository>
            <id>lab-releases</id>
            <url>file:///tmp/mvn-release-sandbox/artifacts/releases</url>
        </repository>
        <snapshotRepository>
            <id>lab-snapshots</id>
            <url>file:///tmp/mvn-release-sandbox/artifacts/snapshots</url>
        </snapshotRepository>
    </distributionManagement>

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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-release-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <tagNameFormat>@{project.artifactId}-@{project.version}</tagNameFormat>
                    <preparationGoals>clean verify</preparationGoals>
                    <goals>deploy</goals>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**POM explanation:**

- `<version>1.0.0-SNAPSHOT</version>`: source under development, ready to transition to release `1.0.0`.
- `<scm>`: tells the Release Plugin the Git URL for commit/tag/checkout. This is a **fixed sandbox file URL**, not a domain/network repository.
- `<developerConnection>`: SCM information supporting write operations; distinct from `<distributionManagement>`.
- `<distributionManagement>`: defines two Maven artifact repositories **on the same machine**, not a production remote.
- Release Plugin is pinned to `3.3.1`; preparation goal is `clean verify`; perform goals is `deploy` to publish only the artifact.
- Maven Deploy Plugin version `3.1.4` uses file transport to `artifacts/releases`.
- Surefire runs JUnit Jupiter; Compiler targets Java release 17.
- Neither `<scm>` nor `distributionManagement` **contains passwords**.
- The project is a single JAR module. Multi-module considerations appear in a later section.

**To run on Windows**, replace both `scm:git:file:///...` and `file:///...` with valid absolute file URIs such as `file:///C:/path/...`, and replace Bash commands with PowerShell/Windows equivalents; do not use `/tmp` verbatim if the machine lacks a POSIX filesystem.

### 7.3. Java Source: `ReleaseMessage.java`

Create `src/main/java/dev/course/ReleaseMessage.java`:

```java
package dev.course;

public final class ReleaseMessage {
    private ReleaseMessage() {
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên không hợp lệ");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
```

Uses Java 17 APIs `String.isBlank` and `String.strip`, requiring no runtime dependencies outside the JDK.

### 7.4. `App.java`

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(
                "RELEASE_LAB: " + ReleaseMessage.greet(" Maven "));
    }
}
```

**Exact stdout printed by the Java code:**

```text
RELEASE_LAB: Xin chào, Maven!
```

### 7.5. `ReleaseMessageTest.java`

Create `src/test/java/dev/course/ReleaseMessageTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ReleaseMessageTest {
    @Test
    void greetsVietnameseName() {
        assertEquals("Xin chào, Maven!",
                ReleaseMessage.greet(" Maven "));
    }

    @Test
    void rejectsBlank() {
        assertThrows(IllegalArgumentException.class,
                () -> ReleaseMessage.greet(" "));
    }

    @Test
    void rejectsNull() {
        assertThrows(IllegalArgumentException.class,
                () -> ReleaseMessage.greet(null));
    }
}
```

These are **3 JUnit 5 unit tests**. The Release Plugin is not a test framework; it triggers the configured Maven lifecycle, in which Surefire is responsible for running tests.

### 7.6. `.gitignore` for Temporary Build/Release Files

Create `release-lab/.gitignore`:

```gitignore
target/
release.properties
pom.xml.releaseBackup
pom.xml.tag
pom.xml.next
pom.xml.branch
*.releaseBackup
*.tag
*.next
```

The goal is to avoid committing Maven build outputs and temporary release descriptors. Do not add `pom.xml` itself or `src/` to ignore.

Temporary files can vary by plugin/SCM/phase; after a dry-run, inspect `git status --short` and the actual files. If unexpected untracked files appear, inspect their contents before adjusting; never blindly run `git add -A` in a repository mixing source and credentials.

## 8. Verifying Java and Creating the Initial Commit

In `/tmp/mvn-release-sandbox/release-lab`:

```bash
mvn -version
git --version

mvn clean verify
java -cp target/classes dev.course.App
```

Expected Java stdout:

```text
RELEASE_LAB: Xin chào, Maven!
```

Expected unit test results:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

These two lines are only **abbreviated indicators** in Maven output, not a verbatim log.

Then commit and push the demo source **to the local bare remote**:

```bash
git add pom.xml .gitignore src
git commit -m "Initial Maven release lab"
git push -u origin main

git status --short
git log --oneline -1
```

`git status --short` is expected to **print nothing** after commit/push if temporary files are properly ignored. A clean SCM working tree is a key requirement for `release:prepare` to work by default.

**Git commit/push here is on a dedicated test repository**. In a real project, these are SCM changes affecting collaborators; never run them just to "see how the release plugin behaves."

## 9. The Safest Check Step: Prepare Dry-Run

Before creating real tags and pushing, use:

```bash
mvn -B -DdryRun=true \
    -DreleaseVersion=1.0.0 \
    -DdevelopmentVersion=1.0.1-SNAPSHOT \
    -Dtag=release-lab-1.0.0 \
    release:prepare
```

Or as a single line in an appropriate shell:

```bash
mvn -B -DdryRun=true -DreleaseVersion=1.0.0 -DdevelopmentVersion=1.0.1-SNAPSHOT -Dtag=release-lab-1.0.0 release:prepare
```

- `-B` is Maven batch mode, suppressing interactive prompts.
- `-DreleaseVersion=1.0.0` sets the Maven release version.
- `-DdevelopmentVersion=1.0.1-SNAPSHOT` sets the next version for the working branch.
- `-Dtag=release-lab-1.0.0` specifies the SCM tag, avoiding reliance on default naming.
- `-DdryRun=true` requests a preview of release steps; **does not commit/tag SCM and does not modify the real checkout as a real release would**.
- Prepare can still execute preparation goals/checks and generate preview POM variants/temp files; it is not a command completely without filesystem effects.

Verify:

```bash
git status --short
git tag --list "release-lab-*"
git log --oneline -3
```

Dry-run is expected **not to create new release tags** or new release commits in Git. The command also **does not deploy artifacts** to a Maven repository. Inspect the preview files created by the plugin to understand version replacement before a real release.

After inspecting, clean up temporary files:

```bash
mvn release:clean
```

**`release:clean` only cleans release descriptors/backups in the working directory; it does not revert SCM commits/tags of a real release**. In this lesson, use it after dry-run to prevent stale descriptors/previews from affecting the real prepare run.

### 9.1. Dry-Run Does Not Prove Perform Can Deploy

Dry-run prepare helps catch:

- SCM connection/plugin config errors at check level.
- Unreasonable next version.
- SNAPSHOT dependency policy violations.
- Incorrect release POM transformation.
- Build/test failures at the release version.

However, dry-run **does not guarantee**:
- The Git remote will accept real tag/commit pushes when protected branch/tag rules apply.
- The artifact repository allows release publishing and credentials are valid.
- Perform checkout/build in the release CI environment has matching JDK/plugins/permissions.
- The deployed artifact is signed, scanned, or approved.

Therefore the pipeline still needs real release verification and repository metadata/provenance checks.

## 10. Real `release:prepare` in the Sandbox

**Only run this section in the local Git sandbox**, after checking the POM URLs and remote. This command **has real SCM side effects** even when all URLs are on the local filesystem.

```bash
mvn -B \
    -DreleaseVersion=1.0.0 \
    -DdevelopmentVersion=1.0.1-SNAPSHOT \
    -Dtag=release-lab-1.0.0 \
    release:prepare
```

Equivalent single-line command:

```bash
mvn -B -DreleaseVersion=1.0.0 -DdevelopmentVersion=1.0.1-SNAPSHOT -Dtag=release-lab-1.0.0 release:prepare
```

On success:

1. Default/configured preparation goals `clean verify` run against the `1.0.0` POM.
2. Maven commits the release version POM.
3. SCM tag `release-lab-1.0.0` points to the version `1.0.0` source.
4. Maven updates the working branch to `1.0.1-SNAPSHOT` and commits.
5. Execution info is stored in `release.properties` for perform to use.
6. The Git provider may push commits/tags to the configured local bare remote (`pushChanges` defaults to true on Git).

Verify:

```bash
git tag --list "release-lab-*"
git log --oneline --decorate -4
git show release-lab-1.0.0:pom.xml
git show HEAD:pom.xml
git status --short
```

What to look for:

```text
Tagged pom.xml:
  <version>1.0.0</version>

Current branch HEAD pom.xml:
  <version>1.0.1-SNAPSHOT</version>

Artifact repository:
  No release artifact yet from prepare alone
```

The block above shows **expected state**, not raw Git/Maven logs. If Maven Release Plugin fails mid-way, do not immediately rerun a command that could create duplicate commits/tags; check SCM state, descriptor, and the failure-handling section below.

### 10.1. Preparing a Release Is Not Publishing

After `release:prepare` succeeds, **do not report that the artifact is available to consumers** just because the tag exists. A Git tag is source; the JAR/POM must be built and deployed in the perform step or another release workflow.

A Git tag may be visible to source viewers, yet does not make `release-lab-1.0.0.jar` exist in the Maven repository.

## 11. `release:perform`: Check Out Tag Then Deploy

After prepare succeeds, from **the same working directory** still holding `release.properties`:

```bash
mvn -B release:perform
```

Main steps:

1. The plugin reads the descriptor/release tag and SCM connection.
2. Checks out tag `release-lab-1.0.0` into perform's default working directory, usually `target/checkout`.
3. Forks a new Maven instance to build the project **from the tag**, not from the bumped branch HEAD.
4. Runs perform goals `deploy` (explicitly set in the lab POM).
5. The default Maven deploy lifecycle runs through compile, test, package, verify, install, and uploads artifacts to the `distributionManagement/repository` inside the tagged POM.
6. Because the tagged version is release `1.0.0`, Maven Deploy Plugin selects the file repository `lab-releases`.

Expected paths after perform:

```text
/tmp/mvn-release-sandbox/artifacts/releases/
    dev/course/release-lab/1.0.0/
        release-lab-1.0.0.jar
        release-lab-1.0.0.pom
        ... metadata/checksum files if emitted ...
```

In this sandbox, the file repository has no remote credentials; **this is still a Maven-executed deploy operation**, merely writing to the local filesystem.

Verify:

```bash
find /tmp/mvn-release-sandbox/artifacts/releases -type f
git show release-lab-1.0.0:pom.xml
```

If the repository contains the release JAR/POM and the Maven log shows `Uploading to lab-releases` succeeded, that proves **perform used the tagged release version**.

**Do not run `java -jar release-lab-1.0.0.jar` and conclude the JAR is broken**: the sample POM builds an ordinary JAR without declaring `Main-Class`. To run the demo, use compiled classes from the working copy, or inspect artifact contents with `jar tf`.

### 11.1. How to Verify the Artifact Contains Code from the Tag

- Check the Git tag SHA, source, and release POM version.
- Check SHA/checksum of the published artifact if the repository exposes it.
- To inspect classes, run `jar tf` on the JAR downloaded from staging or the local file repo.
- To replay the build, check out the tag in a clean workspace and run the same JDK/Maven/plugin config.
- Do not compare bytes across two different environments and claim guaranteed reproducibility; timestamps/manifests/generated files can cause bytes to differ despite identical source.

A serious release workflow records provenance: SCM revision, tag, build run ID, tool versions, artifact GAV, checksums, and approvals.

## 12. Default `release:perform` and Configuring `<goals>`

Per Maven Release Plugin 3.3.1 documentation:

- When no site deployment is configured, perform typically runs `deploy`.
- If the project has `distributionManagement/site`, default perform goals may be `deploy site-deploy`.
- In the lab POM, `<goals>deploy</goals>` **explicitly states the policy** not to deploy a website/site.

To run additional goals:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-release-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <goals>deploy</goals>
        <releaseProfiles>release</releaseProfiles>
    </configuration>
</plugin>
```

This is an optional snippet, not a complete POM. `releaseProfiles` is only meaningful if you **have defined a Maven profile named `release`** with the desired configuration.

**Important version difference:** Maven Release Plugin **3.x does not automatically activate a default `release` profile the way 2.x used to**. If an organization has artifact signing, source/Javadoc JARs, site publishing, or vulnerability checks inside a release profile, activate the profile explicitly and verify the effective build. Do not set `releaseProfiles` out of habit without a matching profile.

Do not use `-Dgoals=deploy` to disable required security checks bound in the normal lifecycle; `deploy` still runs through lifecycle phases, though profiles/skip flags can alter the outcome.

## 13. Non-Interactive CI Execution and Version Inputs

When automating releases, Maven needs the release version, next development version, and SCM tag without interactive prompts:

```bash
mvn -B \
    -DreleaseVersion=1.0.0 \
    -DdevelopmentVersion=1.0.1-SNAPSHOT \
    -Dtag=release-lab-1.0.0 \
    release:prepare
```

Then:

```bash
mvn -B release:perform
```

If SCM/CI policy permits, these parameters make the workflow repeatable with identical configuration. However, **repeating the same tag/version against remote Git or an immutable artifact repository is not always valid**. Use exact versions, uniqueness checks, approvals, and state reconciliation instead of blind retries.

### 13.1. Parameters You Should Understand

| Parameter/Option | Goal | Role |
| --- | --- | --- |
| `-B` | Maven CLI | Batch mode; avoids prompts |
| `releaseVersion` | prepare | Release version written into POM/tag |
| `developmentVersion` | prepare | Next development version after release |
| `tag` | prepare | SCM tag name |
| `tagNameFormat` | prepare plugin config | Tag naming pattern using `@{project.version}` |
| `preparationGoals` | prepare | Goals run to verify the release POM; default `clean verify` |
| `autoVersionSubmodules` | prepare | Reduces prompts/synchronizes multi-module versions with parent |
| `dryRun` | prepare/perform | Preview without creating real SCM/tags/deploys per goal |
| `resume` | prepare | Resumes a halted release attempt; default true |
| `pushChanges` | prepare (Git) | Whether to push changes upstream; default true |
| `connectionUrl` | perform | Supplies SCM URL if not taken from descriptor/POM |
| `workingDirectory` | perform | Checkout dir, default `target/checkout` |
| `goals` | perform | Goals run in the forked Maven release build |
| `arguments` | forked invocations | Additional arguments forwarded to Maven build |
| `releaseProfiles` | perform | Extra profiles for release build, if configured |
| `localCheckout` | perform | Local checkout mode on supported SCMs, not default |
| `maven.repo.local` | Maven | Local artifact cache; not the target release repository |

**Note on Git `pushChanges=false`:** it can leave tags/commits only in the local repository; a perform checking out from upstream risks **not seeing the tag**. Do not disable `pushChanges` without carefully accounting for SCM URL, remote visibility, and execution environment.

### 13.2. Non-Interactive Does Not Solve Authentication Automatically

- Git SCM push needs write credentials/permissions and compatible tag policies.
- Checkout during perform needs Git tag read access.
- Maven Deploy Plugin needs write permission to the artifact repository.
- These credentials may reside in **separate systems**.
- Do not embed passwords/tokens in POMs, commands printed in CI logs, or `release.properties`.
- For Maven repositories, `settings.xml/servers/server/id` must match `distributionManagement/repository/id` in the tagged POM.
- CI should use a bot account/short-lived token with least privilege; release tags/branches require appropriate protection policies.

In the `file://` sandbox lab, no network credentials are needed; it only demonstrates the lifecycle and **cannot evaluate production server auth policies**.

## 14. SNAPSHOT Dependencies and Multi-Module Releases

A release with external SNAPSHOT dependencies is risky because dependency contents can change over time, causing the same release tag rebuilt later to yield different results.

Per documentation, `release:prepare` checks SNAPSHOT dependencies and generally requires resolving them before release (with dedicated options for snapshot resolution). Distinguish:

- **External SNAPSHOT dependencies:** libraries from other projects with mutable versions. Typically must be switched to a published release version before locking the release.
- **Internal modules in the same reactor:** may share `x-SNAPSHOT` before release; the Release Plugin updates their versions as part of the reactor release transaction if configured compatibly.
- **SNAPSHOT plugin/report/extension deps:** may also be checked depending on type; verify plugin version policy.
- **Timestamped SNAPSHOTs:** even with a specific timestamp, consider immutability, repository retention, and policy. Do not enable `allowTimestampedSnapshots` to bypass review.

Multi-module example:

```text
platform-parent 2.0.0-SNAPSHOT
├── platform-api  2.0.0-SNAPSHOT
└── platform-app  2.0.0-SNAPSHOT
         |
         +-- dependency platform-api 2.0.0-SNAPSHOT
```

Preparing from the **reactor root** can synchronize parent/module POMs and internal dependencies to release version `2.0.0`, then next development `2.0.1-SNAPSHOT` per version inputs/policy.

To avoid numerous prompts in a reactor sharing one version:

```bash
mvn -B -DautoVersionSubmodules=true -DreleaseVersion=2.0.0 -DdevelopmentVersion=2.0.1-SNAPSHOT -Dtag=platform-2.0.0 release:prepare
```

**This example applies to a different multi-module project**, not runnable directly against the single-module lab POM. You need a proper root aggregator, parent inheritance, SCM, and module dependencies.

When using multi-module:

1. Run the Release Plugin from the root aggregator per configuration.
2. Inspect effective POMs and inter-module dependency version references.
3. Ensure internal modules do not become unresolved external SNAPSHOT dependencies after version transition.
4. Test the full reactor at the release version.
5. Guard against partial deploy: one module succeeding and a later one failing can leave published artifacts out of sync.
6. If atomic group publishing is needed, prefer staging repository/promotion policies or appropriate release manager tooling.
7. Do not let a developer release only a submodule and break version lineage if the whole system is managed as a single release train.

**`release:perform` is not an atomic transaction.** Even with `deployAtEnd` in the Deploy Plugin, a batch upload can fail mid-way and require staging/cleanup per repository manager policy.

## 15. Distinguishing SCM `<scm>` from `distributionManagement`

Both prepare and perform may need Git/SCM; only perform under default goals needs artifact deployment.

| Configuration | Used By | Function |
| --- | --- | --- |
| `<scm><connection>` | SCM read/check | Repo/branch/tag source |
| `<scm><developerConnection>` | SCM write when needed | Commit/tag/push per permissions |
| `<scm><tag>HEAD</tag>` | Release SCM metadata | Marks development HEAD before prepare |
| `<distributionManagement><repository>` | Maven Deploy Plugin | Upload release JAR/POM |
| `<distributionManagement><snapshotRepository>` | Maven Deploy Plugin | Upload development SNAPSHOT |
| `<repositories>` | Maven dependency resolver | Download dependencies, not an upload destination |
| `<pluginRepositories>` | Plugin resolver | Download plugins |
| `settings.xml/servers` | Repository auth | Credentials keyed by server ID |
| `release.properties` | Maven Release Plugin | Stores descriptor info for SCM/tag/steps |

A Maven artifact repository is not a Git repository. An SCM tag named `release-lab-1.0.0` is created under the Git remote, not inside `artifacts/releases`; the `1.0.0` JAR/POM is deployed to the artifact repository, not stored inside the Git tag object.

### 15.1. Release Repositories Should Be Immutable

In real environments:

- Published release artifact GAVs should **not be overwritten**.
- SNAPSHOT repositories may allow multiple builds/metadata updates but need retention and rules.
- The server must reject publishing the wrong artifact type (release vs. snapshot).
- The release CI bot should have dedicated write permissions rather than using permanent tokens on untrusted pull requests.
- Release artifacts may require signing, source/Javadoc JARs, SBOMs, scans, and provenance depending on requirements.

Maven Release Plugin **does not automatically enable** all security gates or cryptographic signing. Those steps must be explicitly bound into Maven build/CI/release profiles and verified.

## 16. Rollback, Clean, and Resume Are Not Synonymous

A release failing mid-way can leave modified POMs, descriptor, tag, SCM commits, or partially published artifacts. Classify the failure **by stage**.

### 16.1. `release:rollback`

Per Maven Release Plugin 3.3.1 documentation, `release:rollback` can use POM backups/descriptor to restore POMs to their pre-release state and roll back SCM modifications/tags within the plugin's supported scope.

```bash
mvn release:rollback
```

However:

- The goal requires state/backups to still exist (must not have run clean first).
- Depending on SCM/version/permissions, rollback can affect tags/commits; **inspect SCM state and team policy carefully** before running on a shared repository.
- If artifacts were already deployed to a remote repository, SCM rollback **does not delete or recall artifacts**.
- A public release tag already consumed should generally not be deleted/rewritten arbitrarily; evaluate under release governance.
- Never promise rollback always "undoes everything" after perform.

**This is not an undo button for the entire release.**

### 16.2. `release:clean`

```bash
mvn release:clean
```

Clean removes temporary release descriptors/POM backups. **It does not delete deployed artifacts and does not revert SCM commits/tags**. Do not run clean while you still need state to roll back or run perform using the descriptor.

### 16.3. Prepare Resume

By default, prepare can **resume** from the stopped phase if the descriptor remains. So when a job fails:

1. Identify the last succeeded phase in the log.
2. Check Git status, existing tags/commits, and `release.properties`.
3. Confirm no release artifact was accidentally published to the repository.
4. To continue the same attempt, consider `mvn release:prepare` per resume policy.
5. To start a completely fresh attempt, review `-Dresume=false` documentation and consider rollback/clean in proper order.
6. Do not blindly rerun prepare, which can create duplicate tags or unwanted commits.

`-Dresume=false` is not a switch that deletes old tags or deployed artifacts; it only affects the Release Plugin's resume logic. Coordinate with actual SCM and repository state.

### 16.4. Distinguishing Failure Stages

| Failure Point | What May Have Happened | First Action |
| --- | --- | --- |
| Prepare fails on dirty working tree | No release tag/commit yet | Commit/stash or fix source state and retry controlled |
| Prepare fails due to SNAPSHOT dependency | Release not locked per policy | Move external deps to released versions |
| Prepare fails at verify tests | POM temporarily transformed, no tag yet | Fix tests/config; inspect backups |
| Prepare fails on push | Local commits/tag may exist, remote out of sync | Inspect both local/remote refs, avoid duplicates |
| Prepare succeeds, perform not run | SCM tag/next dev commit exist; no artifact published by perform | Check descriptor and checkout/deploy permissions |
| Perform checkout fails | SCM tag invisible from perform environment | Check remote, tag, read permissions/connection URL |
| Perform build/test fails | Tag exists, artifact may not be published | Do not edit tag directly; create new release after fix |
| Perform deploy fails mid-upload | Partial artifacts may be published | Check repository manager and staging/cleanup policy |
| Perform succeeds, consumer cannot find it | Download repo policy/credentials/GAV wrong | Check artifact URL, metadata, consumer repositories |
| Published release found buggy | Immutable release already has downstream users | Publish new bugfix version/recall per procedure |

**Do not run `git reset --hard`, delete remote tags, or delete repository artifacts as a default recovery step**. Such actions can destroy others' data/work; read state first and notify release owners.

## 17. CI Pipeline: Two Stages and Safeguards

A reliable release pipeline usually separates two responsibilities:

**Prepare job:**

- Runs on an approved commit/branch with appropriate Git write permissions.
- Checks clean working tree, POM version/version policy, and required quality gates.
- Pins SCM tag name, `releaseVersion`, `developmentVersion`.
- Has permissions to create commits/tags; do not grant repository publish tokens to jobs that do not need them.
- Persists descriptor/tag ID/SCM revision for the perform job so local state is not lost across CI workers.

**Perform job:**

- Checks out from the locked release tag (not development branch HEAD).
- Uses the release build toolchain and appropriate repository credentials.
- Runs required tests/static analysis/signing/scans per policy.
- Publishes to an authorized **staging/release repository**.
- Verifies remote artifacts and GAV/checksum info.
- Reports release complete only after upload/verification truly succeeds.

Policy diagram:

```text
Git approved source + version policy
            |
            v
   prepare (SCM write/tag)
            |
            +-- fail -> stop, reconcile Git state
            |
            +-- pass -> record tag/SHA + descriptor
                         |
                         v
                 perform from SCM tag
                         |
                         +-- tests/quality/security gates
                         +-- deploy to authorized repo
                         +-- verify artifact/provenance
                         |
                         +-- pass -> release complete
                         +-- fail -> reconcile repository state
```

In real CI, the two jobs may run on different runners. If `release.properties` is not preserved, perform needs explicit SCM URL/tag parameters to fetch the exact source. Do not claim jobs are completely independent when descriptor/state is not passed across.

### 17.1. CI Command Example (Do Not Auto-Upload to Production)

In an **authorized** environment, commands may look like:

```bash
mvn -B -ntp clean verify
mvn -B -DdryRun=true -DreleaseVersion=1.0.0 -DdevelopmentVersion=1.0.1-SNAPSHOT -Dtag=release-lab-1.0.0 release:prepare
```

This is **preflight**, not real SCM tagging/deployment.

Only after approval and verifying tags/repositories:

```bash
mvn -B -ntp -DreleaseVersion=1.0.0 -DdevelopmentVersion=1.0.1-SNAPSHOT -Dtag=release-lab-1.0.0 release:prepare
mvn -B -ntp release:perform
```

The last two lines **have real side effects**: Git commits/tags and artifact deployment. Run them only in a sandbox or an approved release pipeline, never automatically during a lesson or on untrusted pull requests.

## 18. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "`release:prepare` already uploaded the JAR" | Prepare mainly creates release SCM state; publishing is in perform by default |
| "`release:perform` builds branch HEAD" | Perform checks out the **SCM tag**, not the next development HEAD |
| "Git tag and Maven artifact are the same thing" | Tag is an SCM ref; artifact is JAR/POM at GAV coordinates |
| "Running `mvn deploy` also tags Git" | Deploy does not run the version/SCM release process |
| "`mvn install` is enough for consumers on other machines" | Install goes to local repo; remote consumers need deploy/publish |
| "After prepare the main branch stays at the release version" | The working branch is typically bumped to the next development `-SNAPSHOT` |
| "`release:clean` rolls back SCM" | Clean only deletes temporary local release files |
| "`release:rollback` deletes the deployed JAR too" | There is no automatic artifact repository rollback |
| "Dry-run creates zero files at all" | Can create preview/temp artifact files in the working directory |
| "Release Plugin 3.x enables the release profile automatically" | Must inspect/specify `releaseProfiles` explicitly |
| "Just rerunning prepare after an error is safe" | Resume/tag/commits hold state; inspect before retrying |
| "Testing once in prepare is enough, skip perform tests" | Perform builds from the tag; run required checks on published code |
| "POM needs to know Git username/password" | SCM credentials/CI secrets are managed separately, never hardcoded in POM |
| "POM repository URL is used to clone Git" | SCM URL and `distributionManagement` URL are separate settings |
| "Git tag pushed means Maven Central has the artifact" | Repository publication is a separate step |
| "`deployAtEnd` makes multi-module publishing atomic" | No all-or-nothing transaction/rollback by default |
| "A release can be overwritten at the same version anytime" | Should be immutable; use a new version and approval |

## 19. Tools and Commands to Check at Each Stage

Before prepare (no publishing):

```bash
git status --short
git branch --show-current
git remote -v
git tag --list
mvn -version
mvn help:effective-pom
mvn clean verify
```

After prepare:

```bash
git log --oneline --decorate -5
git tag --list
git show release-lab-1.0.0:pom.xml
git show HEAD:pom.xml
```

After perform, check the lesson's local file-based release repo:

```bash
find /tmp/mvn-release-sandbox/artifacts/releases -type f
jar tf /tmp/mvn-release-sandbox/artifacts/releases/dev/course/release-lab/1.0.0/release-lab-1.0.0.jar
```

When running against a real remote repository, use authorized repository manager UI/API to confirm artifacts, SCM provenance, and checksums; do not guess from `BUILD SUCCESS` if the deploy goal was skipped or uploads hit the wrong URL.

### 19.1. Inspecting the Archive vs. Running an Executable JAR

The example POM produces an ordinary JAR without declaring `Main-Class`. Therefore:

```bash
java -cp target/classes dev.course.App
```

is the command guaranteed to work on the project source after `verify`, printing:

```text
RELEASE_LAB: Xin chào, Maven!
```

Whereas:

```bash
java -jar target/release-lab-1.0.0-SNAPSHOT.jar
```

is not guaranteed to run because `Main-Class` is missing. When learning the Release Plugin, separate "artifact released properly" from "artifact packaged as an executable/fat JAR." Those are different build configurations.

## 20. Quick Q&A

**Q1. Can you skip prepare and run only perform?**

There are ways to invoke perform with an explicit SCM connection URL/tag per plugin docs; however, **by default perform relies on the descriptor created by prepare**. If you skip prepare, you must ensure the tag/release POM already exists properly and supply appropriate SCM info. Do not treat this as a safe shortcut for routine releases.

**Q2. When is release preparation considered successful?**

When the plugin completes checks, version transformations, preparation goals, SCM commits/tag, and the required next development state. Verify remote visibility if `pushChanges` is true.

**Q3. When is perform complete?**

When tag checkout/build/deploy succeed and artifacts are in the proper repository; in rigorous release pipelines, post-deploy verification/approval also applies.

**Q4. Why does the release version on the tag differ from the working tree after prepare?**

Prepare locks the release tag at a fixed version and bumps the working copy to the next development version, allowing the team to continue developing while the release artifact remains traceable to the old tag.

**Q5. Why does prepare fail if there are uncommitted changes?**

Because the source is ambiguous to reproduce and tag; by default the plugin checks for a clean working copy. Commit/fix source first rather than bypassing the check.

**Q6. Why are external SNAPSHOT dependencies usually disallowed in a release?**

Because their contents can change after the release tag is created. Replace them with stable release dependencies or verified pinning/policy mechanisms.

**Q7. How does multi-module prepare differ from single-module?**

It must synchronize versions/POM dependencies across modules and lock a consistent tag for the reactor source; use `autoVersionSubmodules` when appropriate and review effective POMs.

**Q8. Is deploying to Maven Central mandatory?**

No. The Release Plugin can deploy to a lab file repository, hosted internal repository, or configured staging repository. Central publication is a workflow with additional authorization, signing, and policy requirements.

**Q9. Should `release:clean` be run before every perform?**

No. Clean can delete the descriptor that perform needs. Clean up only when you understand the release state and no longer need that info.

**Q10. Why can an SCM tag exist yet perform still fail?**

The tag might not be pushed to the remote, SCM URL/credentials might be wrong, the tagged code might not build on the perform runner, or the artifact repository might reject the deploy. Read the exact failing step.

**Q11. Can you build directly from a tag using Git + Maven without the Release Plugin?**

Yes, but then the pipeline takes responsibility for version bumps, SCM/tag integrity, `release.properties`/state, tests, deploy, and rollback policy. The plugin is a standardized workflow, not a mandatory requirement for every Maven project to release.

**Q12. Are the lesson's release commands safe to run on a current real project?**

Only inspection commands like `mvn clean verify`/`git status` do not actively trigger a release. `release:prepare` and `release:perform` **have side effects**; use them only on the specified sandbox or in an authorized pipeline.

## 21. Hands-On Exercises

1. Explain why `release:prepare` does not equate to publishing a JAR.
2. Given POM version `1.0.0-SNAPSHOT`, predict the tagged POM version and next development version.
3. Compare SCM tag, Maven artifact GAV, and `release.properties`.
4. Run the Java 17 project and verify 3 tests PASS, stdout `RELEASE_LAB: Xin chào, Maven!`.
5. Set up the sandbox bare Git remote, commit/push initial source; verify clean working tree.
6. Run prepare dry-run, list POM variants or descriptor generated by the plugin. Is there a real Git release tag yet?
7. Run `mvn release:clean` after dry-run. Why is it not considered an SCM rollback?
8. Run real prepare in the sandbox, locate Git tag `release-lab-1.0.0`. Which POM version does the tag point to?
9. Check current branch HEAD after prepare; is the version still `1.0.0`?
10. Before perform, is the release JAR guaranteed to be in the Maven artifact repository?
11. Run perform in the sandbox, inspect `target/checkout` and `artifacts/releases`. What is the artifact version?
12. Why should perform not build from working branch HEAD after prepare?
13. Delete `release.properties` **only in a backed-up test sandbox**; what information does perform lack, and what explicit SCM URL/tag options exist?
14. Explain the difference between `preparationGoals=clean verify` and `goals=deploy`.
15. Per 3.3.1 docs, when a POM has `distributionManagement/site`, how can default perform goals change?
16. Why does Maven Release Plugin 3.x require explicit `releaseProfiles` if signing/extra release checks are needed?
17. What risk can an external SNAPSHOT dependency pose to release reproducibility?
18. How does `autoVersionSubmodules=true` help in a multi-module release?
19. If Git tag push fails while the local tag already exists, should you rerun prepare without inspecting state?
20. If perform publishes one JAR and fails on the rest, does SCM rollback recall that JAR?
21. Compare `release:rollback`, `release:clean`, and `resume=false`.
22. When the SCM tag is created but the artifact repository returns HTTP 403, what succeeded and what did not?
23. Why should multi-module releases use staging/approval/immutability?
24. Why must Git or repository credentials not be hardcoded into the POM?
25. List the minimum checklist to confirm a release is complete across tag, artifact version, and repository URL.

## 22. Pre-Release Checklist

- [ ] Source reviewed, Git working tree clean, and commit approved.
- [ ] SCM URL, `developerConnection`, branch/tag permissions verified.
- [ ] Current version is development SNAPSHOT; `releaseVersion` and `developmentVersion` intentionally chosen.
- [ ] No external SNAPSHOT dependencies disallowed by policy.
- [ ] Maven Release Plugin version pinned and its release profile behavior understood.
- [ ] JDK, Maven, Compiler/Surefire/Deploy Plugin versions controlled.
- [ ] `mvn clean verify` and mandatory quality/security gates PASS.
- [ ] Artifact repository configured via `distributionManagement` (release hosted/staging URL).
- [ ] SCM auth and Maven repository auth separated, no hardcoded secrets.
- [ ] Dry-run reviewed and created no unintended tags/pushes.
- [ ] Real prepare explicitly approved; Git commit/tag/version transitions correct.
- [ ] `release.properties` available when perform needs it.
- [ ] Perform checks out **the exact SCM tag** and builds release source.
- [ ] Perform goals include `deploy` and required checks/packaging.
- [ ] Artifact JAR/POM published with correct GAV/repository, not skipped.
- [ ] Release repo enforces immutable versions and version policies.
- [ ] If multi-module, staging/promotion and partial failure plans exist.
- [ ] Checksums/provenance/tag SHA/CI run ID recorded.
- [ ] Consumer resolution from the release repository verified when needed.
- [ ] Do not announce completion before actually verifying published artifacts.

## 23. Summary

**`release:prepare` prepares and marks the release in SCM:** transitions from `x-SNAPSHOT` to the release version, runs validation/tests, commits/tags the source, and switches the branch to the next development version.

**`release:perform` publishes from the exact SCM tag:** checks out the tag into a dedicated workspace, runs Maven build/deploy goals, and publishes release JAR/POM artifacts to the configured Maven repository.

These two steps represent **two distinct commitments**:

- **Release source locked:** tag + release POM + tests in prepare.
- **Artifact actually published:** built from tag + deployed + repository verified in perform.

Do not treat an SCM tag as an artifact, a JAR in `target/` as published, `release:clean` as a full rollback, or `BUILD SUCCESS` as proof of full release approval/provenance.

In the Java 17 sandbox example, the program prints **`RELEASE_LAB: Xin chào, Maven!`** exactly, and 3 JUnit tests run through the lifecycle. A local bare Git remote lets you observe release tags without touching real source servers; a Maven file repository lets you observe perform publishing a release without uploading to corporate repositories.

## 24. Official References

- [Apache Maven Release Plugin — Overview](https://maven.apache.org/maven-release/maven-release-plugin/)
- [Apache Maven Release Plugin 3.3.1 — Prepare a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/prepare-release.html)
- [Apache Maven Release Plugin 3.3.1 — Perform a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/perform-release.html)
- [Apache Maven Release Plugin 3.3.1 — release:prepare parameters](https://maven.apache.org/maven-release/maven-release-plugin/prepare-mojo.html)
- [Apache Maven Release Plugin 3.3.1 — release:perform parameters](https://maven.apache.org/maven-release/maven-release-plugin/perform-mojo.html)
- [Apache Maven Release Plugin — Rollback a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/rollback-release.html)
- [Apache Maven Release Plugin — Clean a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/clean-release.html)
- [Apache Maven Release Plugin — Non-interactive Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/non-interactive-release.html)
- [Apache Maven — Releasing Projects](https://maven.apache.org/guides/mini/guide-releasing.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
