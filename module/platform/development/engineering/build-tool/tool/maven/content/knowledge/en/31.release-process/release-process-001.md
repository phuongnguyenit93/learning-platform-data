# Preparing Versions, Testing, and Checking the Repository Before Release with Maven

## 1. Release Readiness vs. Publishing Operations

A Java project that runs on a developer's machine is not necessarily ready for release. The same source tree can produce different artifacts due to parent/BOM/plugin versions, JDK, profiles, SNAPSHOT dependencies, or filtered resources. Even when `mvn test` is green, the commit used might not be approved, the Git tag name may already exist, integration tests might be skipped, or the released JAR might lack the manifest/resources needed to run.

**Release readiness** is a set of conditions that must be verified **before** creating a release commit/tag or pushing artifacts to an official repository. It centers on three questions:

1. **Are the versions right?** Do the project GAV, release version, next development version, parent/child versions, and dependencies comply with policy?
2. **Has quality been verified?** Have unit tests, integration tests, package smoke tests, and dependency/security/license checks actually run against the exact source/JDK?
3. **Is the source traceable?** Do the Git branch, SHA, remote, working tree, and tag correspond to the approved commit?

Steps to distinguish:

| Step | Example | State Changes |
| --- | --- | --- |
| Observation | `git status`, `help:effective-pom` | Mostly read-only; Maven may generate report files or download plugins. |
| Testing | `mvn clean verify` | Creates outputs in `target`; does not upload artifacts automatically. |
| Dry-run release | `release:prepare -DdryRun=true` | Simulates POM/tag changes, may create temporary files and run verify goals; does not commit/tag SCM via the plugin. |
| Real prepare | `release:prepare` | Can modify POMs, commit, tag, and **push to the Git remote**. |
| Perform/publish | `release:perform` | Checks out the source tag, builds, and can **deploy** to a remote repository. |

**Rule:** do not use real `release:prepare` or `release:perform` just to "try it out." They are operations with side effects that require dedicated release permissions. This lesson primarily covers checks and describes a safe dry-run in an authorized environment.

## 2. The Contract of a Release

Before releasing, create a release candidate record containing:

~~~text
Project:            vn.example.release:release-readiness-demo
Current version:    1.0.0-SNAPSHOT
Approved release:   1.0.0
Next development:   1.0.1-SNAPSHOT
Planned Git tag:    v1.0.0
Source repository:  Organization-managed Git repository
Source commit:      Full reviewed SHA
Build baseline:     Maven 3.9+ / JDK 17+
Verify command:     mvn -B -ntp clean verify
Publish decision:   Only after approval and all gates PASS
~~~

The values above are **illustrative examples**, not metadata from a real release. The version `1.0.1-SNAPSHOT` is an example choice; a team may use `1.1.0-SNAPSHOT` or another convention.

The contract must clearly state who is authorized to review, commit, create tags, push, deploy, perform post-release verification, and handle rollbacks. Do not pick a release version based on a dependency's "latest version" or change version policy simply because a tool suggests it.

### Other Inputs That Must Be Recorded

- Approved branch and commit SHA.
- Parent/BOM dependency versions and plugin versions used.
- Actual CI JDK/Maven; Maven Wrapper if present.
- Minimum target Java runtime.
- Profiles/feature flags to enable in the release.
- Output format (`jar`, `war`, shaded JAR, distribution ZIP, image).
- Publish destination per `<distributionManagement>` and immutable release policy.
- Mandatory tests/gates and any approved exceptions.
- Changelog, migration notes, and compatibility requirements.

## 3. Project SNAPSHOT vs. SNAPSHOT Dependencies

A project under development typically has:

~~~xml
<groupId>vn.example.release</groupId>
<artifactId>release-readiness-demo</artifactId>
<version>1.0.0-SNAPSHOT</version>
~~~

**This is the normal pre-release state**. The Maven Release Plugin will transition the POM to the release version during the preparation step. However, an external dependency such as:

~~~xml
<dependency>
    <groupId>vn.example.library</groupId>
    <artifactId>external-api</artifactId>
    <version>2.4.0-SNAPSHOT</version>
</dependency>
~~~

can make the release non-reproducible. That is an **illustrative snippet**, not a dependency of the runnable example in section 10.

To manage risk, examine:

1. Direct and transitive project dependencies.
2. Parent POM, imported BOM, `dependencyManagement`.
3. Build plugins, plugin dependencies, reporting plugins, extensions.
4. Dependencies only present when the release profile is enabled.
5. SNAPSHOTs in the reactor: do they belong to modules being released together?
6. Version ranges/dynamic selection that cause subsequent resolutions to pick different files/versions.

**Do not enforce checks by banning every `SNAPSHOT` string in the POM before prepare**: doing so would block the `project/version` currently under development. Instead, inspect the reference type, how it is used, and how the Maven Release Plugin resolves internal modules.

### "Pinned" Does Not Mean "Compatible"

A fixed release dependency can still require a higher JDK, change an API, or contain vulnerabilities. You must read release notes and test along the actual usage paths. `dependencyManagement` controls the version when a dependency is used, but **does not declare an actual dependency by itself**.

## 4. What Does the Maven Release Plugin Handle?

Apache Maven Release Plugin 3.3.1 organizes a release into two main milestones:

- **`release:prepare`**: checks the working copy and SNAPSHOT references, selects versions/tag, transforms POMs to the release version, runs preparation goals, creates commit/tag, switches back to the next development version, and commits.
- **`release:perform`**: checks out the prepared SCM tag into a separate workspace, builds, and executes publishing Maven goals, usually including `deploy`.

Related goals:

| Goal | Role | When to Use |
| --- | --- | --- |
| `release:prepare` | Prepares the SCM release: POM version transform, test, commit, tag. | After explicit approval. |
| `release:perform` | Builds from the tag, publishes artifacts as configured. | When deployment is authorized. |
| `release:clean` | Cleans up temporary files/metadata created by the plugin during prepare. | After confirming resume/rollback is not needed. |
| `release:rollback` | Attempts to revert POM/SCM changes based on remaining backups/release descriptor. | Per runbook, after verifying Git/tag state. |
| `release:prepare-with-pom` | Prepares and generates resolved release POMs as needed. | Projects with a policy requiring resolved release POMs. |
| `release:stage` | Releases using a supported staging scenario. | When using a configured staging repository. |
| `release:update-versions` | Updates POM versions. | Intentional version-management workflows. |

For **Release Plugin 3.3.1**, the default `preparationGoals` is **`clean verify`**. The Git provider has `pushChanges` defaulting to **`true`**. Therefore, **a real prepare is not a dry-run** and can modify the remote.

Do not confuse `release:clean` with `git clean`: the former cleans up release metadata/temporary files per the Maven plugin, while the latter is a Git tool capable of deleting untracked files.

## 5. Release Version, Next Dev Version, and Tag Must Be Consistent

Assuming we are at `1.0.0-SNAPSHOT`, the plan:

~~~text
POM before prepare:         1.0.0-SNAPSHOT
POM at release commit/tag:  1.0.0
Git tag:                    v1.0.0
POM after prepare on branch: 1.0.1-SNAPSHOT
~~~

**The tag must point to the source at release version `1.0.0`, not the next development commit.** After prepare succeeds, the branch HEAD may have moved to `1.0.1-SNAPSHOT`. Therefore, you cannot verify a release tag just by opening `pom.xml` at the current HEAD.

Common batch-mode parameters:

~~~text
-DreleaseVersion=1.0.0
-DdevelopmentVersion=1.0.1-SNAPSHOT
-Dtag=v1.0.0
~~~

For multi-module projects sharing the same version, the plugin has `autoVersionSubmodules`; independently released modules may need a per-module plan. **Do not force all modules to share a version just because they sit under the same `<modules>`.**

## 6. Git Preflight: Identifying Commit and Working Tree

From the checkout intended for release:

~~~bash
git status --short
git status --porcelain=v1 --untracked-files=all
git branch --show-current
git rev-parse --verify HEAD
git log -1 --format="%H%n%s"
git remote -v
~~~

Explanation:

- `git status --porcelain=v1 --untracked-files=all`: easily parseable output for regular tracked/untracked changes. If empty, the working tree is generally clean according to Git, though **ignored files may still exist**.
- `git branch --show-current`: returns the branch name if attached to a branch. In **detached HEAD** (common in CI), this may be empty.
- `git rev-parse --verify HEAD`: full SHA of the current commit.
- `git log -1`: verifies the checked-out commit and commit subject.
- `git remote -v`: configured fetch/push endpoints; does not prove HEAD is reviewed, that the tag does not already exist, or that you have push permission.

**Do not infer that the source is approved just because `git status` is clean.** A commit might have been merged after the release plan was locked, or the checkout might be on a different ref. Compare the SHA against the approval/release record system.

### Do Not Destroy Data to Force a Clean Git State

Avoid:

~~~text
git reset --hard
git clean -fdx
git restore .
~~~

These are **risky commands that you should not run casually**, as they can delete unsaved changes. Instead of wiping a shared workspace, create an authorized **separate checkout/worktree/CI runner**. If there are dirty files, identify the owner and commit/stash per process; any version/source change requires re-reviewing the SHA.

## 7. Inspecting Diff, Commit, and the Release File Set

Read-only/inspection commands:

~~~bash
git diff --check
git diff --cached --check
git diff --stat HEAD
git show --stat --oneline HEAD
git log --oneline -5
~~~

- `git diff --check` and `git diff --cached --check` help detect whitespace errors in unstaged/staged diffs.
- `git diff --stat HEAD` summarizes changes relative to HEAD.
- `git show --stat --oneline HEAD` shows the files changed by the latest commit.
- `git log --oneline -5` provides brief historical context for review cross-checking, not a substitute for full code review.

Before release, review at least:

- Root POM and child POMs.
- Maven Wrapper and `.mvn/maven.config`.
- CI configs, pipeline secrets usage, scripts.
- `src/main/resources`, resource filters, migration files.
- Documentation/changelog/license/NOTICE.
- Assembly/shade/source/javadoc plugin configurations.
- Container manifests/Helm charts if the product is also deployed in another format.

Do not add generated files (`target`, test reports) into a commit just to make `git status` look clean. When reports need to be attached as release evidence, store them in CI artifacts or a separate audit system.

## 8. Checking Local and Remote Tags Before Release

For the planned tag `v1.0.0`:

~~~bash
git tag --list "v1.0.0"
git tag --points-at HEAD
~~~

Both commands only read **local tags**. Not seeing a tag locally does not prove the remote is free. When policy allows querying the Git server:

~~~bash
git ls-remote --tags origin refs/tags/v1.0.0
~~~

This command **does not create a tag**; it asks the remote for the ref. If an authentication/network error occurs, do not mark "tag does not exist"; the status is **unverified**.

**Do not force-push, delete, or move an already published release tag** to reuse the name. With an immutable release repository, a duplicate tag or one pointing to a different SHA is a conflict requiring escalation. The organization may require annotated/signed tags; the Release Plugin/SCM provider configuration must satisfy that requirement.

## 9. POM SCM and Git Remote Are Two Different Perspectives

`git remote -v` shows the current remote of the working copy, whereas `<scm>` in the POM provides metadata/connections for Maven SCM and the Release Plugin.

Example:

~~~xml
<scm>
    <connection>scm:git:https://git.example.invalid/team/release-readiness-demo.git</connection>
    <developerConnection>scm:git:ssh://git@git.example.invalid/team/release-readiness-demo.git</developerConnection>
    <url>https://git.example.invalid/team/release-readiness-demo</url>
    <tag>HEAD</tag>
</scm>
~~~

This is a **fictional SCM on the `.invalid` domain**, not a real repository. For a real project:

- `<connection>`: connection used to access SCM, typically read-capable.
- `<developerConnection>`: connection capable of committing/tagging according to the SCM provider and authentication.
- `<url>`: web page for viewing source; does not substitute for a valid SCM URL.
- `<tag>`: tag/revision information; during development this may be `HEAD`, and in the release POM it should reflect the correct tag.

The SCM URL must have the **`scm:git:`** prefix when using the Maven Git provider. The transport is typically HTTPS or SSH. Verify that the POM SCM connection points to the **same approved repository** as the release Git remote; do not switch to a personal fork to bypass protected tag permissions.

## 10. Runnable Java 17 Project for Release Readiness

This example creates a small Java 17 application that can:

1. Build and run with `mvn clean verify`.
2. Read its version from a Maven-filtered resource, avoiding hardcoded dev versions in Java tests.
3. Run **1 unit test** with Surefire.
4. Run **1 integration test `*IT`** with Failsafe after the `package` phase.
5. Verify that the actually packaged JAR has `Main-Class`, the version resource, and runs via `java -jar`.
6. Clearly isolate a POM with **illustrative `.invalid`** SCM/deploy URLs, so it must not be used to perform a real release.

Directory tree:

~~~text
release-readiness-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/release/ReleaseReadiness.java
    │   └── resources/release-info.properties
    └── test/
        └── java/vn/example/release/
            ├── ReleaseReadinessTest.java
            └── ReleaseArtifactIT.java
~~~

Requirements: **Maven 3.9+**, **JDK 17+**, accessible dependency/plugin repository. No Docker, DB, or Git remote is needed to run `clean verify`. Do not run `release:prepare`/`perform` with `.invalid` SCM and `distributionManagement`.

### 10.1. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.release</groupId>
    <artifactId>release-readiness-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Release Readiness Demo</name>
    <description>Verify versions, tests, and SCM before release</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <scm>
        <connection>scm:git:https://git.example.invalid/team/release-readiness-demo.git</connection>
        <developerConnection>scm:git:ssh://git@git.example.invalid/team/release-readiness-demo.git</developerConnection>
        <url>https://git.example.invalid/team/release-readiness-demo</url>
        <tag>HEAD</tag>
    </scm>

    <distributionManagement>
        <repository>
            <id>example-releases</id>
            <url>https://repo.example.invalid/repository/releases/</url>
        </repository>
        <snapshotRepository>
            <id>example-snapshots</id>
            <url>https://repo.example.invalid/repository/snapshots/</url>
        </snapshotRepository>
    </distributionManagement>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>release-info.properties</include>
                </includes>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.5.0</version>
                <executions>
                    <execution>
                        <id>require-platform</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                                <requireMavenVersion>
                                    <version>[3.9,)</version>
                                </requireMavenVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.release.ReleaseReadiness</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.2.5</version>
                <executions>
                    <execution>
                        <id>verify-final-jar</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <release.jar>${project.build.directory}/${project.build.finalName}.jar</release.jar>
                    </systemPropertyVariables>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-release-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <tagNameFormat>v@{project.version}</tagNameFormat>
                    <preparationGoals>clean verify</preparationGoals>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### Explanation of Choices

- The project version is the literal `1.0.0-SNAPSHOT`, making the transition to `1.0.0` by the Release Plugin easy to follow.
- The `.invalid` URLs demonstrate the distinction between **readiness and deploy**. `mvn clean verify` does not attempt to write to them.
- `maven-enforcer-plugin` ensures JDK/Maven meet the baseline before compilation.
- `maven-resources-plugin` filters only `release-info.properties` with the `@project.version@` token, avoiding indiscriminate filtering of other files.
- `maven-jar-plugin` sets `Main-Class`; the JAR runs with `java -jar` because the application needs no runtime dependencies outside the JDK.
- Surefire and Failsafe are pinned to the same version `3.2.5`; Failsafe has executions so it actually runs at `integration-test` and evaluates at `verify`.
- Release Plugin 3.3.1 configures `tagNameFormat` using **`@{project.version}`**, not `${project.version}`, to prevent interpolation while the POM is still at the development version.
- The POM does not contain deployment credentials; those belong in the CI secret store and Maven `settings.xml` when actually releasing.

## 11. Resource Version Metadata, Java Main, and Unit Test

### 11.1. src/main/resources/release-info.properties

~~~properties
project.version=@project.version@
release.demo=true
~~~

After `mvn clean verify` at `1.0.0-SNAPSHOT`, expected content inside the JAR:

~~~properties
project.version=1.0.0-SNAPSHOT
release.demo=true
~~~

When the Release Plugin converts the POM to `1.0.0` and runs preparation goals, the resource is also built with `project.version=1.0.0`. **Do not put secrets into packaged resources**, because anyone receiving the JAR can read them.

### 11.2. src/main/java/vn/example/release/ReleaseReadiness.java

~~~java
package vn.example.release;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class ReleaseReadiness {
    private ReleaseReadiness() {
    }

    public static String greeting() {
        return "RELEASE PRECHECK: OK";
    }

    public static String buildVersion() throws IOException {
        Properties properties = new Properties();
        try (InputStream in =
                ReleaseReadiness.class.getResourceAsStream(
                        "/release-info.properties")) {
            if (in == null) {
                throw new IOException("Missing release-info.properties");
            }
            properties.load(in);
        }

        String version = properties.getProperty("project.version");
        if (version == null || version.isBlank()
                || version.contains("@")) {
            throw new IllegalStateException(
                    "Unresolved project.version");
        }
        return version;
    }

    public static String message() throws IOException {
        return greeting() + " | version=" + buildVersion();
    }

    public static void main(String[] args) throws IOException {
        System.out.println(message());
    }
}
~~~

### 11.3. src/test/java/vn/example/release/ReleaseReadinessTest.java

~~~java
package vn.example.release;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ReleaseReadinessTest {
    @Test
    void messageMatchesFilteredProjectVersion() throws Exception {
        assertEquals("RELEASE PRECHECK: OK",
                ReleaseReadiness.greeting());

        String version = ReleaseReadiness.buildVersion();
        assertTrue(version.matches(
                "\\d+\\.\\d+\\.\\d+(?:-SNAPSHOT)?"));
        assertFalse(version.contains("@"));
        assertEquals("RELEASE PRECHECK: OK | version=" + version,
                ReleaseReadiness.message());
    }
}
~~~

**Important design point:** the test **does not hardcode `1.0.0-SNAPSHOT`**. If hardcoded, it could fail when the Release Plugin temporarily changes the POM to `1.0.0` and runs `clean verify`. The test verifies the example's version format and resource content; if a project uses CalVer or another SemVer pre-release format, update the regex to match the actual version policy.

## 12. Integration Test Running the Final JAR in an Independent Java Process

Create **src/test/java/vn/example/release/ReleaseArtifactIT.java**:

~~~java
package vn.example.release;

import org.junit.jupiter.api.Test;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import java.util.jar.Attributes;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

class ReleaseArtifactIT {
    @Test
    void packagedJarHasVersionAndRuns() throws Exception {
        String configured = System.getProperty("release.jar");
        assertNotNull(configured, "Missing release.jar system property");

        Path jarPath = Path.of(configured).toAbsolutePath();
        assertTrue(Files.isRegularFile(jarPath));

        String version;
        try (JarFile jar = new JarFile(jarPath.toFile())) {
            assertNotNull(jar.getManifest());
            assertEquals("vn.example.release.ReleaseReadiness",
                    jar.getManifest().getMainAttributes().getValue(
                            Attributes.Name.MAIN_CLASS));

            assertNotNull(jar.getEntry(
                    "vn/example/release/ReleaseReadiness.class"));

            JarEntry resource = jar.getJarEntry(
                    "release-info.properties");
            assertNotNull(resource);

            Properties data = new Properties();
            try (InputStream in = jar.getInputStream(resource)) {
                data.load(in);
            }
            version = data.getProperty("project.version");
            assertNotNull(version);
            assertTrue(version.matches(
                    "\\d+\\.\\d+\\.\\d+(?:-SNAPSHOT)?"));
        }

        String executable = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win")
                ? "java.exe" : "java";
        Path java = Path.of(System.getProperty("java.home"),
                "bin", executable);

        Process process = new ProcessBuilder(
                java.toString(), "-jar", jarPath.toString())
                .redirectErrorStream(true)
                .start();

        if (!process.waitFor(15, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor(5, TimeUnit.SECONDS);
            fail("Packaged Java process timed out");
        }

        String output = new String(
                process.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8).strip();
        assertEquals(0, process.exitValue(),
                "Child output: " + output);
        assertEquals("RELEASE PRECHECK: OK | version="
                + version, output);
    }
}
~~~

This integration test proves:

1. The JAR file created by `package` exists.
2. The manifest has the correct `Main-Class`.
3. The Java class and release metadata are present in the JAR.
4. The version was filtered by Maven and matches the accepted format.
5. A new JVM runs **`java -jar` on the exact final JAR**.
6. The child process exits with code 0 and stdout matches the metadata inside the JAR.

This example only prints one short line, so process output can be read after `waitFor`. For programs that write large logs, consume output concurrently or redirect to a file to avoid deadlocks from full buffers. Tests need a finite timeout; 15 seconds is just an example value for a small application.

**Do not equate the demo JAR with a product that has a DB/network/container.** Real projects need additional integration tests against external components and smoke tests for the actual artifact format.

## 13. Running the Baseline and Verifying Stdout

From the project directory:

~~~bash
mvn --version
mvn -B -ntp clean verify
java -jar target/release-readiness-demo-1.0.0-SNAPSHOT.jar
~~~

In the development version state, the **exact stdout of the final `java -jar` command**:

~~~text
RELEASE PRECHECK: OK | version=1.0.0-SNAPSHOT
~~~

In Maven logs, Surefire is expected to run **1 unit test**, and Failsafe **1 integration test**. Message formatting, timestamps, and elapsed times vary by environment, so do not compare full Maven console output against a fixed transcript.

**Why is `mvn test` not enough?** Surefire tests run against `target/classes` and the test classpath, whereas `ReleaseArtifactIT` only runs under Failsafe in the `integration-test`/`verify` phases, after the JAR is packaged.

**Why is `mvn package` not enough?** The JAR is created, but Failsafe verification is not run automatically. The standard preflight command for the example is:

~~~bash
mvn -B -ntp clean verify
~~~

Expected output artifacts:

~~~text
target/release-readiness-demo-1.0.0-SNAPSHOT.jar
target/surefire-reports/...
target/failsafe-reports/...
~~~

The `...` indicates report files depending on Maven/JUnit versions, not literal filenames.

## 14. Inspecting JAR Contents After Package

You can list them with:

~~~bash
jar tf target/release-readiness-demo-1.0.0-SNAPSHOT.jar
~~~

Important entries:

~~~text
META-INF/MANIFEST.MF
vn/example/release/ReleaseReadiness.class
release-info.properties
~~~

The Maven Jar Plugin usually adds POM metadata under `META-INF/maven/...`. However, the most important check here is the entrypoint and version resource that the application actually uses.

If `jar tf` shows the class but `java -jar` reports `no main manifest attribute`, check `<archive><manifest><mainClass>...` on the Jar Plugin. If the class appears in `target/classes` but is missing from the JAR, investigate packaging, resource includes/excludes, or wrong artifact selection.

Do not work around an issue by running main with the **Maven test classpath** and concluding the release JAR is valid. Always verify the final artifact from a clean build directory.

### Checksum and Provenance

Linux/macOS:

~~~bash
shasum -a 256 target/release-readiness-demo-1.0.0-SNAPSHOT.jar
~~~

Windows PowerShell:

~~~powershell
Get-FileHash target\release-readiness-demo-1.0.0-SNAPSHOT.jar -Algorithm SHA256
~~~

The hash must be computed from actual bytes; there is no fixed SHA-256 invented for this lesson. For release traceability, record alongside the hash: project GAV, SCM tag SHA, Maven/JDK versions, CI build run ID, and source commit.

## 15. Inspecting Effective POM and Selected Dependencies

A source POM can inherit from a parent, BOM, `pluginManagement`, and profiles. Therefore, `grep`ping a `<version>` line in the root POM is not enough. Export the effective POM after building:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=target/effective-pom.xml
~~~

Inspect specifically:

~~~text
project/groupId, project/artifactId, project/version
project/parent
project/dependencyManagement/dependencies
project/dependencies
project/build/plugins
project/scm
project/distributionManagement
~~~

These are **XML locations to guide reading**, not XPath commands. To inspect the resolved dependency graph:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

- `dependencyManagement` is a catalog/set of rules; it does not add dependencies to the classpath on its own.
- The dependency tree shows the graph actually in use, including transitive paths.
- A new parent, plugin, or BOM can change selected versions even when a child POM does not change directly.
- For multi-module builds, inspect representative modules. Running a goal outside the full reactor may miss sibling artifacts if the local repo does not yet contain them.

If plugin versions change due to a parent update, also review how Surefire/Failsafe/Resources/JAR plugins behave. Release readiness should not be mixed with a PR that swaps a large batch of unverified dependencies.

## 16. Checking JDK, Maven, and Build Reproducibility

Run:

~~~bash
mvn --version
java -version
git rev-parse --verify HEAD
~~~

`mvn --version` shows Maven and the Java JVM running Maven; `java -version` shows `java` from `PATH` and may print to stderr. The two Java paths can differ if `JAVA_HOME`, toolchains, or CI runners are inconsistently configured.

Before release:

- Pin the Maven version using Maven Wrapper if the team has adopted it.
- Pin plugin versions or verify effective `pluginManagement`.
- Ensure `maven.compiler.release` matches the supported Java runtime.
- Verify toolchains/annotation processors if required by the project.
- Check settings mirrors/repositories and lock dependency download sources to approved ones.
- Do not rely on a stale `target/` or a local `.m2` containing unpublished artifacts.
- For products supporting multiple JDKs/OSes, run the test matrix as committed.
- Record build environment details in release evidence.

**`BUILD SUCCESS` does not prove artifact bytes are reproducible**. If reproducible builds are required, control timestamps (`project.build.outputTimestamp` and plugin support), file ordering, line endings, and non-deterministic inputs. Build twice in equivalent environments and compare SHA-256 digests.

## 17. Which Test Gates Are Mandatory for a Release?

| Gate | Example | Why It Is Needed |
| --- | --- | --- |
| Unit | Surefire/JUnit | Catches logic regressions in small units. |
| Integration | Failsafe + test DB/service | Catches wiring errors and cross-module behavior. |
| Artifact smoke | `java -jar`, `JarFile` | Catches missing resources, manifest, or runtime dependencies. |
| Contract/API | Consumer compatibility tests | Crucial when releasing a library used by many projects. |
| Security/license | Dependency scan, secrets, SBOM | Protects the supply chain and ensures compliance. |
| Migration | DB/schema/config migration tests | Reduces risk when deploying across environments. |
| Quality | Enforcer/Checkstyle/static analysis | Blocks violations defined by the team. |
| Reproducibility | SHA/provenance | Ties the artifact to the exact source/version. |

**Do not mark PASS just because a job is green.** Check which suites were discovered and how many tests actually ran. Flags like `-DskipTests`, `-Dmaven.test.skip=true`, or per-plugin skip parameters can silently prevent checks from executing.

False passes occur if integration tests are not bound properly: a project with `ExampleIT` running only Surefire may never execute that test. For DB/network tests, use isolated staging/test environments, timeouts, resource cleanup, and non-production credentials.

## 18. Quality Gates Are Not Just HTML Reports

A Maven Site website or coverage report can look thorough without failing the build when thresholds are missed, unless plugins/gates are configured. Options include:

- Maven Enforcer `requireMavenVersion` and `requireJavaVersion`.
- Enforcer `dependencyConvergence` or `requireUpperBoundDeps` if the dependency graph requires it.
- JaCoCo `check` if the team enforces a coverage threshold.
- Checkstyle/PMD/SpotBugs with check goals matching quality levels.
- SBOM generation/secret scanning/vulnerability scanning in the official pipeline.
- License/NOTICE verification on the released artifact.

**Enforcer does not prove API/ABI compatibility**; a converged set of dependencies can still fail at runtime. Tests covering the impact surface and release notes are required.

## 19. When Git Is in Detached HEAD in CI

Many CI providers check out a commit SHA into a **detached HEAD** state. `git branch --show-current` may be empty while `git rev-parse HEAD` still returns the commit. This is not a Git error.

However, the Maven Release Plugin may need a **working copy/branch with sufficient permissions** to create release commits and push. Do not run a real prepare directly inside a detached-HEAD PR job and expect it to pick the right branch/tag automatically. The release process must:

1. Lock the approved SHA.
2. Use a checkout/branch appropriate for the CI release design.
3. Verify `HEAD` matches the approved SHA.
4. Confirm the remote push target and permissions.
5. Guard the environment so only one release job runs per version.
6. Never expose release credentials on untrusted PRs.

If `git remote -v` points to a read-only mirror while the POM `<developerConnection>` points upstream, check permissions and the official release mechanism rather than changing the URL to a personal fork to bypass restrictions.

## 20. SCM and distributionManagement Do Not Replace Each Other

In Maven:

- `<scm>` specifies the source repository and how plugins access source to commit/tag/check out.
- `<distributionManagement>` specifies where **the project's artifacts** are deployed, usually including a release repository and a `snapshotRepository`.
- `<repositories>` or settings mirrors specify where to **download dependencies/plugins**.

A correctly created Git tag **does not mean** the JAR has been uploaded to the Maven repository. And a successful JAR upload **does not guarantee** it was built from the approved tag.

Preflight must check **all three**: source SHA, project GAV, and remote artifact destination. `settings.xml` usually supplies credentials based on `<server><id>` matching the deployment repository ID; do not hardcode tokens in the POM.

**Security note:** a URL/ID can be altered via POM or CLI. Do not grant release tokens to jobs running POMs from unreviewed PRs; use URL allowlists and protected environments.

## 21. Dry-Run of release:prepare After SCM Is Correct

Once you have a **clean Git working copy, real SCM URLs, and test execution permissions**, you can try:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-release-plugin:3.3.1:prepare \
    -DdryRun=true \
    -DreleaseVersion=1.0.0 \
    -DdevelopmentVersion=1.0.1-SNAPSHOT \
    -Dtag=v1.0.0
~~~

PowerShell (single line because PowerShell 5.1 does not use `\` for line continuation):

~~~powershell
mvn -B -ntp org.apache.maven.plugins:maven-release-plugin:3.3.1:prepare -DdryRun=true -DreleaseVersion=1.0.0 -DdevelopmentVersion=1.0.1-SNAPSHOT -Dtag=v1.0.0
~~~

**Do not run this command on the `.invalid` example POM**: the placeholder SCM configuration cannot check out/commit like a real project.

### What Does Dry-Run Show?

- Planned POM transition to `1.0.0`.
- Planned tag `v1.0.0`, next dev version `1.0.1-SNAPSHOT`.
- SCM actions are simulated; no real commit/tag is created by the Release Plugin.
- `preparationGoals` may execute for verification.
- Simulated files such as `pom.xml.tag`, `pom.xml.next`, and release metadata may be created depending on plugin version.

**`dryRun` does not mean zero side effects.** `clean verify` still creates test results/artifacts; a custom plugin inside the lifecycle can call APIs, modify DBs, or write external files if poorly configured. Run only in a sandbox environment with a trusted POM.

After dry-run, inspect the simulated POMs and verify they preserve parent/dependency versions, SCM connection, and modules. Do not include `.tag`/`.next` files in a release commit.

## 22. How Real `release:prepare` Changes Git

After approval, a release operator invokes a real prepare, for example:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-release-plugin:3.3.1:prepare \
    -DreleaseVersion=1.0.0 \
    -DdevelopmentVersion=1.0.1-SNAPSHOT \
    -Dtag=v1.0.0
~~~

Under the default workflow, the Release Plugin:

1. Checks for modifications in the SCM working copy.
2. Checks SNAPSHOT references.
3. Transitions the project POM from development to release version.
4. Updates SCM tag metadata.
5. Runs preparation goals (default `clean verify`).
6. Commits the release state to SCM.
7. Creates the release tag.
8. Changes the POM to the next development version.
9. Commits the next development state.
10. May push changes with the Git provider since `pushChanges` defaults to `true`.

Do not treat this as a test run. **It can write commits/tags upstream immediately during preparation**. Lock down the release candidate, CI concurrency, and SCM permissions beforehand.

### What to Check After Prepare?

- Whether the tag exists and points to the exact release commit.
- Whether the POM at the tag has version `1.0.0`, no longer the development version.
- Current branch HEAD may now be at `1.0.1-SNAPSHOT`; this is normal when the plugin completes.
- `release.properties`/logs show which release plan was applied.
- Whether the tag and commits were pushed to the right remote.
- No artifact was accidentally deployed merely because the source tag exists.
- SCM audit/provenance is recorded per policy.

Do not use `git rev-parse HEAD` after prepare as the release SHA if HEAD has already moved to the next development commit. Check the **tag SHA**.

## 23. `release:perform` Is a Publish Step, Not a Regular Test

After prepare, `release:perform` normally checks out source from the tag into another directory (e.g. `target/checkout`) and runs perform goals. The default for Plugin 3.3.1 is **`deploy`**, or it may add `site-deploy` if the POM has `<distributionManagement><site>`.

The following command is **only for an authorized release operator**:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-release-plugin:3.3.1:perform
~~~

It can upload artifacts to the remote repository. **Do not run it in the demo** because `distributionManagement` points to `.invalid`, there is no real server/credentials, and there is no release approval.

**Why does checking out the tag matter?** It avoids building from HEAD after prepare has bumped it to the next development version. Even when building from the tag, you must still verify artifact hashes, POM GAV, dependencies, JDK/Maven versions, and deployment target to ensure provenance.

## 24. release.properties, Resume, Rollback, and Clean

Release workflow files may include:

~~~text
release.properties
pom.xml.releaseBackup
pom.xml.tag
pom.xml.next
~~~

The exact set of files varies by plugin version and dry-run/prepare state; do not assume every run produces the exact list above. `release.properties` is an important release descriptor for resume/perform/rollback in the workflow.

### When Prepare Fails

**Do not blindly rerun.** A failed prepare may have already:

- Modified some POMs.
- Committed the release state.
- Created a local tag.
- Pushed partially to the remote.
- Switched some POMs to the next development version.

Read Git status/log/tags, `release.properties`, and backups to determine which phase completed before deciding to resume or roll back.

The Release Plugin has `resume=true` by default and `-Dresume=false` to restart from the beginning per plugin semantics. **`resume=false` does not automatically delete remote tags, commits, or written artifacts**.

### Distinguishing Rollback and Clean

| Goal | Effect | Key Limitations |
| --- | --- | --- |
| `release:clean` | Cleans temporary/release metadata in the working copy. | Does not roll back remote history. May erase state needed for recovery. |
| `release:rollback` | Uses backups/release descriptor to revert prepare changes, including SCM actions as supported by plugin/provider. | Does not delete published artifacts; may affect Git remote/tags and newer edits if misused. |

If a release artifact has already been published, "rollback" usually must be handled via a **new version, quarantine, or notifying consumers**, not simply deleting a tag or trying to overwrite an immutable release JAR.

## 25. Multi-Module Releases Require Extra Checks

With a reactor:

~~~text
platform/                    parent POM + aggregator
├── pom.xml                  2.0.0-SNAPSHOT
├── api/pom.xml              parent platform
├── engine/pom.xml           depends on api
└── cli/pom.xml              depends on engine
~~~

This is an illustrative diagram, not part of the runnable demo. Preflight needs:

1. `<modules>` lists all modules that must be released.
2. Parent references, dependency versions, and internal artifacts match the release plan.
3. The reactor graph is based on **actual dependencies**, not just `dependencyManagement`.
4. `-pl`/profiles do not accidentally exclude modules that must be tested/released.
5. Unit/integration tests for all relevant modules actually run.
6. No unresolved external SNAPSHOTs remain.
7. If using `autoVersionSubmodules`, all modules are permitted to share the same release cadence.
8. Artifact classifiers/attachments (sources/javadoc/shaded/ZIP) are created and attached properly.
9. The release tag contains all sources needed to rebuild, not just one module.
10. Multi-module deploy can fail partially; `deployAtEnd` does not turn the upload into an atomic transaction.

An independent module with a different version **should not be forced to change** just to look synchronized. Depending on the project, separate release trains or configure a per-module multi-module version policy.

## 26. CI-Friendly `${revision}` Requires an Appropriate Workflow

Maven 3 supports special version placeholders:

~~~text
${revision}
${sha1}
${changelist}
~~~

Example of an alternative design:

~~~xml
<version>${revision}</version>
<properties>
    <revision>1.0.0-SNAPSHOT</revision>
</properties>
~~~

This POM snippet **does not apply to the literal-version example in section 10**. Do not use an arbitrary property like `${myVersion}` for `project.version` and assume Maven supports it the same way as `${revision}`.

When using CI-friendly versions in Maven 3:

- Internal dependency references typically must use `${project.version}` per Maven guidelines.
- When installing/deploying POMs for consumers, the **Flatten Maven Plugin** may be required so the published POM contains no unresolved placeholders.
- The Maven Release Plugin has logic to transform literal versions; combining it with `${revision}` must be designed and verified separately—do not copy the demo's `release:prepare` command and assume it will work.
- Test the actually published POM, not only the POM in the source workspace.

## 27. Security, Supply Chain, and Provenance

A release produces an artifact that may be used long-term. Before publishing:

- Scan source and packaged artifacts to prevent embedding private keys, tokens, `.env`, credentials, or personal data.
- Assess dependency vulnerabilities per policy and remediation options.
- Check license/NOTICE files, especially when using shaded JARs.
- Generate/verify SBOMs when required by the organization.
- Review API/ABI compatibility for public libraries.
- Lock down build provenance: SCM commit/tag SHA, GAV, plugin/JDK versions, artifact digest.
- Use only organization-managed remote repository hosting/credential IDs.
- Restrict publish permissions to protected branches/tags; never pass release secrets into untrusted pull request workflows.
- If using staging, promote **the exact approved bytes**, rather than rebuilding a new version and calling it the same GAV.

**SHA-256 proves two files have identical bytes, but does not by itself prove the file came from approved source.** The checksum must be linked to source SHA, builder identity, and an audit trail.

## 28. Common Pre-Release Errors Table

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Working copy dirty | Uncommitted POM/source or untracked file. | `git status` and file owner; do not reset blindly. |
| Release tag already exists | Local/remote tag collision. | `git tag -l` and `git ls-remote`, compare SHA. |
| SCM cannot commit/tag | Wrong `developerConnection` or missing push permission. | Compare POM/remote and protected tag policy. |
| Dry-run fails even though baseline tests pass | Release version POM alters filtering/tests; different profiles. | Inspect simulated POMs and preparation goals logs. |
| Snapshot dependency error | External artifact has no release yet or plugin/report snapshot dependency. | Check effective POM and selected dependency graph. |
| Parent POM fails to resolve | Wrong parent GAV, repository, or `relativePath`. | Check SCM/repo settings and parent version. |
| Local build green, CI red | Different JDK/Maven/cache/settings/profiles. | Compare `mvn --version` and CI environment. |
| `release:prepare` fails but tag appears | Failure in a phase after tagging or partial push. | Inspect tag/commits/descriptor; do not resume blindly. |
| Unit tests green but artifact fails | JAR missing resource, `Main-Class`, or runtime dependency. | Smoke test the exact final JAR/WAR. |
| Tests skipped | `-DskipTests`, profiles, or wrong discovery names. | Read Surefire/Failsafe reports. |
| `release:perform` cannot find `release.properties` | Prepare not run or metadata deleted. | Verify tag and descriptor before perform. |
| Deploy HTTP 401/403 | Wrong credential ID/scope or policy. | Compare settings/server ID, token scope, and URL. |
| Deploy HTTP 409 | Release version already exists/immutable. | Verify repository state; do not retry overwrite. |
| Deploy timeout | Partial upload may have occurred before client lost response. | Check remote repository before deciding to retry. |
| HEAD after prepare has next dev version | Normal Release Plugin behavior. | Check release tag SHA; do not use HEAD instead of tag. |
| `release:clean` then rollback fails | Descriptor/backups already deleted. | Follow release recovery runbook; do not rewrite tags arbitrarily. |

## 29. Hands-On Exercises

**Exercise 1 — Build the project.** Create the POM, resource, two test classes, and main class from sections 10–12. Run `mvn -B -ntp clean verify`; explain why there is **1 unit test** and **1 artifact IT**.

**Exercise 2 — Stdout.** Run `java -jar target/release-readiness-demo-1.0.0-SNAPSHOT.jar`; verify the exact output **RELEASE PRECHECK: OK | version=1.0.0-SNAPSHOT**.

**Exercise 3 — Source identity.** In a test Git repo, run `git status`, `git rev-parse HEAD`, `git remote -v`, `git tag --list`. List which fields an approved release record must contain besides the version.

**Exercise 4 — Version change during testing.** On an authorized copy, change the project version to `1.0.0` and run `clean verify`. Prove the unit test does not depend on a hardcoded development version and that the resource inside the JAR records `1.0.0`. Do not deploy the demo.

**Exercise 5 — Snapshot dependency.** Draw a dependency graph containing an external `2.4.0-SNAPSHOT`. Explain why the project's own SNAPSHOT version is allowed before prepare, while an external snapshot may be rejected by the release gate.

**Exercise 6 — Tag collision.** Explain the difference between `git tag --list v1.0.0` locally and `git ls-remote --tags origin refs/tags/v1.0.0`. When the remote is unreachable, what must the gate status be?

**Exercise 7 — Dry-run.** On a **test repository with real SCM URLs and permissions**, run a dry-run with defined `releaseVersion`, `developmentVersion`, and `tag`. Inspect `.tag`/`.next` POMs; explain why you must not assume dry-run has zero side effects outside SCM.

**Exercise 8 — Distinguish prepare and perform.** Create a table showing which commit/tag/upload actions can occur in each goal. Why should `release:perform` not be used merely to verify a build?

**Exercise 9 — Failure and recovery.** Describe a scenario where prepare fails after the tag has been created. List the Git status/tag/`release.properties` checks before choosing resume or rollback; do not run commands that write/delete real tags.

**Exercise 10 — Design release CI.** Give the PR build read-only access, the protected release job SCM tag/push permissions, and the deployment job upload permissions. Specify gates, concurrency control, hash/provenance, and post-publish artifact verification.

## 30. Final Checklist Before Pressing Release

1. Project GAV and release version are approved.
2. Next development version and tag name are locked.
3. Full Git commit SHA matches the reviewed source.
4. Working tree is clean with no uncontrolled edits.
5. SCM `developerConnection` and Git remote point to the correct repository.
6. Tag does not exist locally or remotely per policy.
7. POM parent/child/internal dependency versions are consistent.
8. No SNAPSHOT/dynamic dependencies violate policy.
9. Plugin/BOM/parent updates are reviewed and appropriately version-pinned.
10. Maven/JDK/Toolchain meet requirements.
11. Unit tests executed without being skipped.
12. Integration/Failsafe tests executed without being skipped.
13. Artifact smoke test runs the exact final JAR/WAR/ZIP.
14. Metadata, manifest, resource filtering, and runtime deps are valid.
15. Security/license/secret checks passed.
16. Changelog, migration docs, and release notes are ready.
17. CI pipeline separates verify from SCM/tag/publish.
18. Release credentials are restricted to protected environments.
19. Deployment target and hosted repo policy match release/snapshot.
20. Dry-run reviewed if used by the release workflow.
21. Release owner approval obtained.
22. After prepare, tag SHA and release POM version verified.
23. After perform, remote artifact GAV/hash verified.
24. Contingency plan exists if tag/deploy partially fails.

### Conclusion

**Maven release readiness is the thorough verification of versions, tests, and SCM source, not merely running a single Maven goal.** `1.0.0-SNAPSHOT` is valid for a development branch before prepare; the release target, tag, and next development version must align. Valid verification must run `mvn clean verify`, inspect unit/integration reports, manifest, and the final runtime artifact, while also confirming the source commit SHA and clean Git state.

**The Release Plugin automates high-impact operations**: `release:prepare` can commit/tag/push; `release:perform` can deploy. Dry-run is a useful trial step, but it does not render other plugins harmless. Proceed from preflight to real preparation and publication only with approval, source provenance, proper SCM/repository permissions, and a recovery plan for failures.

### Official Documentation

- [Apache Maven — Releasing Projects](https://maven.apache.org/guides/mini/guide-releasing.html)
- [Maven Release Plugin 3.3.1 — Introduction](https://maven.apache.org/maven-release/maven-release-plugin/)
- [Maven Release Plugin 3.3.1 — release:prepare](https://maven.apache.org/maven-release/maven-release-plugin/prepare-mojo.html)
- [Maven Release Plugin 3.3.1 — Prepare a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/prepare-release.html)
- [Maven Release Plugin 3.3.1 — release:perform](https://maven.apache.org/maven-release/maven-release-plugin/perform-mojo.html)
- [Maven Release Plugin — Non-interactive Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/non-interactive-release.html)
- [Maven Release Plugin — Rollback](https://maven.apache.org/maven-release/maven-release-plugin/usage/rollback-release.html)
- [Maven Release Plugin — Clean a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/clean-release.html)
- [Apache Maven — SCM URLs](https://maven.apache.org/pom-scm-urls.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — CI-friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/)
