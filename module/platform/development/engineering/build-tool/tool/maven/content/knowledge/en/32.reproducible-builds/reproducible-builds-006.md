# Checking Reproducibility of Plugins Participating in a Maven Build

## 1. Same Source, Same Command, Yet Different Artifact Bytes: Where Does the Problem Lie?

A Java project can run `mvn clean package` twice, with both runs reporting `BUILD SUCCESS`, green tests, and producing `target/demo-1.0.0.jar`. Yet the SHA-256 hashes of the two JARs can differ: ZIP entries have fresh timestamps, the manifest embeds build time, resources contain the username, or a plugin generates sources in an unstable order.

A **reproducible build** is the ability to produce **identical output bytes** from the same source, build instructions, and defined input environment. This is a requirement on **artifact identity**, not merely program behavior.

Several levels must be distinguished:

| Check | Conclusion You Can Draw | What Cannot Yet Be Concluded |
| --- | --- | --- |
| `mvn test` green | Assertions all passed | JAR bytes are not necessarily identical |
| `mvn package` green | Packaging succeeded | Output may still contain dynamic timestamps |
| `artifact:check-buildplan` green | No known plugin issues found in the evaluated plan | Does not prove every plugin and input is deterministic |
| Two clean builds, matching SHA-256 | Compared artifacts match byte-for-byte in the same environment | Leaks of username/path/other JDKs may remain |
| Two independent environments, identical output | Stronger evidence of reproducibility | Must still assess artifact scope and reference |

**Focus of this lesson:** do not merely set the `project.build.outputTimestamp` property; you must audit **all plugin goals actually participating in the build**, test artifact outputs, and investigate when bytes differ.

## 2. Which Maven Components Can Produce Unstable Bytes?

| Component/Plugin | Related Output | Risk |
| --- | --- | --- |
| Maven Compiler Plugin | `.class` bytecode | Different JDK/compiler/annotation processors |
| Maven Resources Plugin | Copied/filtered resources | Time, env, hostname, absolute path, or encoding |
| Maven JAR Plugin | Binary JAR and manifest | ZIP entry timestamps, metadata, archive ordering |
| Maven Source Plugin | `-sources.jar` | Source line endings, ZIP timestamps, file ordering |
| Maven WAR Plugin | WAR | Archive metadata, web resources |
| Maven Shade Plugin | Uber/fat JAR | Merging services, transformers, dependency order |
| Maven Assembly Plugin | Distribution ZIP/TAR | Timestamps, file modes, ordering |
| Maven Javadoc Plugin | API docs/Javadoc JAR | Doclet/JDK, comments, timestamps, generated HTML |
| Source generator / annotation processor | Generated `.java`/resources | `Instant.now()`, random IDs, filesystem paths |
| Buildnumber / git metadata plugin | Properties, manifest | CI job ID or unstable Git values |
| Signing, obfuscation, container plugins | Signed artifact/image | Signature metadata, randomness, base image state |

**Do not assume a newer plugin always produces reproducible output.** A plugin may support reproducible archives yet still generate a resource containing `System.currentTimeMillis()` through code generation or filtering.

Release artifacts may include binary JARs, sources JARs, Javadoc JARs, assembly ZIPs, shaded JARs, and signatures. State clearly **which set is being compared**.

## 3. Plugin Execution Plan: Which Sources Enter the Checklist?

Some plugins are bound by the **default Maven lifecycle** based on packaging. With `packaging=jar`, Maven invokes goals from Resources, Compiler, Surefire, and JAR even if the POM does not declare every plugin manually. In addition, there are:
- `<build><plugins><executions>` binding goals to phases;
- parent POMs and `pluginManagement` managing versions/configs;
- active profiles such as `release`, `ci`, `distribution`;
- goals invoked directly via CLI;
- plugins used as build extensions or invoking external tools outside Maven.

### 3.1. Effective POM Helps, Yet Does Not Replace the Execution Plan

```bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
```

This file describes the effective project model after inheritance/profiles, helping locate versions, dependencies, and plugin configurations. However, **not every plugin named in the model actually runs**.

A configuration:

```xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
        </plugin>
    </plugins>
</pluginManagement>
```

is a **fragment** pinning a plugin version, not a new execution. Still, that version can be picked up by JAR Plugin because the `jar` packaging lifecycle already binds `jar:jar`.

### 3.2. Read the Build Log with Actual Profiles

Illustrative log example:

```text
--- maven-resources-plugin:3.3.1:resources (...) @ repro-check-demo ---
--- maven-compiler-plugin:3.14.1:compile (...) @ repro-check-demo ---
--- maven-surefire-plugin:3.5.4:test (...) @ repro-check-demo ---
--- maven-jar-plugin:3.4.2:jar (...) @ repro-check-demo ---
--- maven-source-plugin:3.3.1:jar-no-fork (...) @ repro-check-demo ---
```

Depending on Maven version, real logs differ in formatting and execution IDs. What must be recorded are **plugin GAV, goal, phase, profile, and artifact output**. If a release runs `javadoc:jar`, `shade:shade`, or `assembly:single`, inspect **those goals too**, not only the local build plugin set.

## 4. The `outputTimestamp` Property and Reproducible Archive Mechanism

Apache Maven recommends setting a stable value:

```xml
<properties>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

This is only a **POM fragment**; the timestamp is an illustrative fixed value. Supporting archive-aware plugins can use it to normalize timestamps in JAR/ZIP entries.

Maven JAR Plugin since 3.2.0 has the `outputTimestamp` parameter, defaulting to `${project.build.outputTimestamp}`. Maven Source Plugin also supports the `outputTimestamp` parameter. Supported values take ISO 8601 with offset or epoch seconds (similar to `SOURCE_DATE_EPOCH`) per each goal's documentation.

Do not use a value that changes on every build, such as:

```xml
<project.build.outputTimestamp>${maven.build.timestamp}</project.build.outputTimestamp>
```

because every run will receive a different timestamp, defeating the purpose of stabilizing archive metadata.

### Warning About Maven Versions

Current Apache Maven documentation notes that **Maven 3.10.0** and **Maven 4.0.0-beta-5** and newer enable Reproducible Builds mode by default. In projects needing reproducibility across multiple environments/Maven versions, specifying a static value in the POM remains very useful.

**However, `outputTimestamp` does not fix dynamic content already written into resources by a plugin.** For example:

```properties
build.timestamp=2026-11-10T10:00:00Z
build.user=alice
checkout.path=/home/alice/project
```

The bytes above will differ across machines/times even if ZIP timestamps match. Avoid putting information like current time, hostname, username, or working directory into release artifacts, or normalize using a stable value tied to the source commit/release.

## 5. Checking Plugins with `artifact:check-buildplan`

**Apache Maven Artifact Plugin 3.7.0** provides the goal:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan
```

This goal computes the **execution plan** for the selected tasks and flags plugin goals with **known Reproducible Builds issues**. It does not build two JARs to compare.

Per goal 3.7.0 documentation:

| Parameter | Meaning |
| --- | --- |
| `failOnNonReproducible` | Whether to fail if the plan contains a plugin with known reproducibility issues; default `true` |
| `tasks` | List of phases/goals to inspect in the build plan; default `deploy` |
| `outputTimestamp` | Timestamp value used by the plugin during diagnostics |
| `diagnose` | Helps determine the effective `outputTimestamp` |
| `pluginIssues` | File overriding the default plugin issues list |

You can run:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan -Ddiagnose=true
```

If an incompatible plugin version is reported, note the exact version/goal and research a version supporting reproducible output. After upgrading the plugin, **you must still compare artifact bytes**, because an unflagged plugin may still be affected by dynamic inputs.

### Important Limitations

- The known issues list **is not an exhaustive catalog of every bug**.
- Results apply only to the **checked execution plan**, excluding inactive profiles or third-party commands outside Maven.
- A goal declared in `pluginManagement` but not bound/instantiated is not automatically a build step.
- Do not use `-Dcheck.failOnNonReproducible=false` to ignore warnings and claim the build is reproducible.

For releases, check the plan with **the exact release profiles/goal chains**. A build running only `package` may miss plugins used exclusively for release ZIPs, Javadoc, or signing.

## 6. Checking Outputs with `artifact:compare`

Apache Maven suggests two runs:

```bash
mvn -B -ntp clean install
mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

**Explanation:**
1. The first run builds and installs the reference artifact into the **local Maven repository** under the exact GAV.
2. The second run rebuilds the artifact from the same checkout, then `artifact:compare` compares current outputs against the reference.
3. Results are written to a `.buildcompare` file, and `compare` can fail if bytes differ.
4. `compare.fail` in 3.7.0 defaults to `true`.

The `install` command does **not** publish to a remote repository, yet it can still overwrite an artifact with the same GAV in the local Maven repo. In CI or experiments where stale references must be avoided, use a dedicated local repo for the task.

Several parameters to note:
- `reference.repo`: reference repository when comparing against a published artifact.
- `buildinfo.ignoreJavadoc`: defaults to **`true`**, so Javadoc JARs may be skipped.
- `buildinfo.ignore`, `buildinfo.skipModules`: exclude artifacts/modules; when used, document the exception scope.
- `compare.aggregate.only`: aggregate compare mode for multi-module builds.
- Goal `compare` is not marked thread-safe, so avoid running with `-T` by default when clear diagnostics are needed.

**Two matching runs on the same machine only demonstrate local reproducibility.** Both artifacts might embed `/home/alice/...`, matching on Alice's machine yet differing on Bob's machine.

An example remote reference:

```bash
mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare -Dreference.repo=https://repo.example.org/releases/
```

This is a **sample URL**, not a real repository. The reference must have the right GAV, be trustworthy, and use the same release profile; do not use a recently updated SNAPSHOT to conclude a project is non-reproducible.

## 7. Complete Java 17 Example: Two Artifacts to Check

We build a Maven project:
- A binary JAR containing a Java class and a stably filtered resource;
- A sources JAR attached by Maven Source Plugin;
- JUnit 5 tests to verify logic;
- Artifact Plugin to check the buildplan and compare.

### 7.1. Directory Tree

```text
repro-check-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/repro/BuildInfo.java
    │   └── resources/build-info.properties
    └── test/
        └── java/com/example/repro/BuildInfoTest.java
```

### 7.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.repro</groupId>
    <artifactId>repro-check-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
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
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>build-info.properties</include>
                </includes>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <encoding>UTF-8</encoding>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <outputTimestamp>${project.build.outputTimestamp}</outputTimestamp>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.3.1</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-artifact-plugin</artifactId>
                <version>3.7.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a **standalone POM** for the lab. Do not merge in other illustrative fragments.

Key points:
- `outputTimestamp` is locked in the POM; JAR Plugin 3.4.2 supports and picks up the property.
- Source Plugin 3.3.1 generates the sources JAR via `jar-no-fork` in the `package` phase and supports `outputTimestamp`.
- Resources Plugin filters only `build-info.properties`, avoiding corruption of binary files.
- Filtering uses `@...@` delimiters and `useDefaultDelimiters=false`, preventing accidental replacement of other `${...}` tokens in resources.
- `maven.compiler.release=17`, UTF-8 encoding, and plugin versions are declared explicitly.
- JUnit Jupiter is in `test` scope. Artifact Plugin can be called with fully-qualified coordinates when needed, rather than comparing automatically on every `package`.

### 7.3. File `src/main/resources/build-info.properties`

```properties
artifact=@project.artifactId@
version=@project.version@
```

After Maven Resources Plugin filtering:

```properties
artifact=repro-check-demo
version=1.0.0
```

Both values come from the locked POM, keeping the resource content stable. Avoid adding `build.timestamp=@maven.build.timestamp@` or `build.user=@env.USER@` if it will sit inside a reproducible artifact.

### 7.4. File `src/main/java/com/example/repro/BuildInfo.java`

```java
package com.example.repro;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Objects;
import java.util.Properties;

public final class BuildInfo {

    private BuildInfo() {
    }

    public static String identity() {
        Properties values = new Properties();

        try (InputStream input =
                     BuildInfo.class.getResourceAsStream("/build-info.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing build-info.properties");
            }
            values.load(input);
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }

        String artifact =
                Objects.requireNonNull(values.getProperty("artifact"), "artifact");
        String version =
                Objects.requireNonNull(values.getProperty("version"), "version");

        return artifact + ":" + version;
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            return "Hello, friend!";
        }
        return "Hello, " + name.strip() + "!";
    }

    public static void main(String[] args) {
        System.out.println(identity());
        System.out.println(greet(" Maven "));
    }
}
```

This is **compilable Java 17**. `identity()` reads the classpath resource without using clocks, users, paths, or random IDs. Values in the illustrative properties file contain ASCII only.

Exact program stdout:

```text
repro-check-demo:1.0.0
Hello, Maven!
```

### 7.5. File `src/test/java/com/example/repro/BuildInfoTest.java`

```java
package com.example.repro;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class BuildInfoTest {

    @Test
    void loadsStableIdentity() {
        assertEquals("repro-check-demo:1.0.0", BuildInfo.identity());
    }

    @Test
    void trimsInput() {
        assertEquals("Hello, Maven!", BuildInfo.greet(" Maven "));
    }

    @Test
    void handlesBlankName() {
        assertEquals("Hello, friend!", BuildInfo.greet(" "));
    }
}
```

Three JUnit Jupiter tests with no randomness. On a proper build, expect 3 tests, 0 failures, 0 errors.

### 7.6. Build and Run Commands

From `repro-check-demo`:

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/classes com.example.repro.BuildInfo
```

Expected Java output:

```text
repro-check-demo:1.0.0
Hello, Maven!
```

Artifacts produced in the `package` phase:

```text
target/repro-check-demo-1.0.0.jar
target/repro-check-demo-1.0.0-sources.jar
```

Verify the JAR contains `com/example/repro/BuildInfo.class` and `build-info.properties` using:

```bash
jar tf target/repro-check-demo-1.0.0.jar
```

**`jar tf` only lists entries**; it does not prove two JARs are byte-for-byte identical.

## 8. Practicing Plugin and Artifact Checks

### 8.1. Scanning for Plugin Issues

```bash
mvn -B -ntp org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan
```

This goal checks against the catalog and tasks/plan. If no known issues are reported, proceed to measuring actual artifacts.

### 8.2. Measuring via Maven Artifact Plugin

```bash
mvn -B -ntp clean install
mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

Read the `.buildcompare` file reported by the plugin. On mismatch, keep the logs and reference/current files for analysis.

### 8.3. Manually Comparing Two JARs with SHA-256 on Linux/macOS

```bash
mvn -B -ntp clean package

cp target/repro-check-demo-1.0.0.jar /tmp/repro-first.jar
cp target/repro-check-demo-1.0.0-sources.jar /tmp/repro-first-sources.jar

mvn -B -ntp clean package

sha256sum /tmp/repro-first.jar target/repro-check-demo-1.0.0.jar
sha256sum /tmp/repro-first-sources.jar target/repro-check-demo-1.0.0-sources.jar

cmp -s /tmp/repro-first.jar target/repro-check-demo-1.0.0.jar \
  && echo MATCH_JAR || echo DIFFERENT_JAR

cmp -s /tmp/repro-first-sources.jar target/repro-check-demo-1.0.0-sources.jar \
  && echo MATCH_SOURCES || echo DIFFERENT_SOURCES
```

On macOS without `sha256sum`, use `shasum -a 256`.

If both artifacts genuinely match byte-for-byte, the check lines output:

```text
MATCH_JAR
MATCH_SOURCES
```

This is **conditional expected output**, not a pre-measured SHA-256. Actual hashes depend on source and toolchain.

**Copy the artifacts before the second `clean`**; otherwise, the first build's outputs are deleted from `target`.

### 8.4. Windows PowerShell

```powershell
mvn -B -ntp clean package

$refJar = Join-Path $env:TEMP "repro-first.jar"
$refSources = Join-Path $env:TEMP "repro-first-sources.jar"

Copy-Item "target/repro-check-demo-1.0.0.jar" $refJar
Copy-Item "target/repro-check-demo-1.0.0-sources.jar" $refSources

mvn -B -ntp clean package

(Get-FileHash $refJar -Algorithm SHA256).Hash
(Get-FileHash "target/repro-check-demo-1.0.0.jar" -Algorithm SHA256).Hash
(Get-FileHash $refSources -Algorithm SHA256).Hash
(Get-FileHash "target/repro-check-demo-1.0.0-sources.jar" -Algorithm SHA256).Hash
```

Compare hashes pairwise. If only the binary JAR matches while the sources JAR differs, **do not** claim all release artifacts are reproducible.

## 9. When Bytes Differ, Use `diffoscope` and Identify the Responsible Goal

If two JARs differ in bytes, do not blindly upgrade every plugin. You can use **`diffoscope`** (an external tool outside Maven, installed separately) to inspect archive contents:

```bash
diffoscope /tmp/repro-first.jar target/repro-check-demo-1.0.0.jar
```

Next steps:

1. Read `.buildcompare` to identify which artifact differs.
2. Check archive entries, ZIP timestamps, and `META-INF/MANIFEST.MF`.
3. If `build-info.properties` differs, inspect **Maven Resources Plugin** and filtered inputs.
4. If `.class` differs, inspect **JDK, Maven Compiler Plugin, annotation processors**, and generated sources.
5. If the binary JAR matches yet the sources JAR differs, inspect **Maven Source Plugin**, EOLs, and filesystem ordering.
6. If a plain JAR matches yet the shaded JAR differs, inspect **Maven Shade Plugin** and resource transformers.
7. If a distribution ZIP differs, inspect **Assembly Plugin**, manifests, permissions, file ordering, and extra resources.
8. If the Javadoc JAR differs, inspect **Javadoc Plugin/JDK doclet** and the default scope of `artifact:compare`.
9. After fixing the plugin or input, rebuild from `clean` and compare.

**Maven `project.build.outputTimestamp` cannot fix a generated Java file that embeds the real date/time in a comment or resource.** Fix the plugin/code generator or adjust stable inputs.

### Quick Diagnostic Table

| Difference | Plugin/Input Usually Involved |
| --- | --- |
| Different JAR timestamps | JAR/Source/Assembly/WAR/Shade archiver |
| Manifest contains `Build-Time` | Plugin generating manifest or custom metadata |
| Different resources | Filtering, environment, encoding |
| Different bytecode | JDK/compiler/annotation processor |
| `.class` contains absolute paths | Generator/compiler debug metadata |
| `-sources.jar` differs | Source Plugin/source bytes/newlines |
| `-javadoc.jar` differs | Javadoc tool/version/options |
| Service file merge order differs | Shade transformers |
| CI Linux differs from Windows machine | EOL, filesystem case, platform tools |
| SNAPSHOT dependency changed | Non-immutable dependency input |
| Signature artifacts differ | Signing stage/time/nonce; distinguish from payload |

## 10. Multi-Module and Release Profiles: Do Not Skip the Final Module

Reactor example:

```text
platform/
├── pom.xml                 (aggregator)
├── api/pom.xml
├── service/pom.xml
└── distribution/pom.xml
```

`api` produces a library JAR, `service` may produce a shaded JAR, and `distribution` produces a ZIP. Matching hashes for the API JAR are **not enough** to conclude the distribution ZIP is reproducible.

**Multi-module checklist:**
- Run the buildplan check at the root with the proper profile.
- Use the exact same release goals that CI deploys.
- Check all modules and attached artifacts.
- Do not confuse `pluginManagement` with an executed goal.
- Note that `artifact:compare` can emit per-module and aggregate reports.
- If using `-T` in CI, verify thread-safety of plugins and check for race conditions.
- Do not use `-pl` on a single module and claim the whole reactor passed.

Beyond Maven plugins, external scripts/container tools are also build pipeline inputs and must be controlled.

## 11. Why Build from Another Directory or Machine?

Identical paths, user, and timezone produce identical metadata across both builds, which can make a local test **match hashes while still hiding environment leaks**.

For stronger evidence:

1. Lock the **source commit** and toolchain versions.
2. Build from directory A, keeping artifacts + checksums.
3. Rebuild from directory B with a **different path**, or an independent runner/container/machine.
4. Keep source, dependencies, timestamp, Maven/JDK versions, profiles, and flags consistent.
5. Compare all published artifacts, including sources/Javadoc/distributions per scope.
6. If they differ, use `diffoscope` to locate embedded paths/hostnames/locales/JDK versions.
7. Document any allowed exclusions, rationale, and scope.

Two runs in the same Docker image on the same host are still only a partial check; **independent reproducibility** requires a second builder and an independently verifiable reference.

## 12. Simple CI Pipeline

An illustrative GitHub Actions workflow for the Java 17 demo:

```yaml
name: Maven reproducibility
on:
  pull_request:
  push:

jobs:
  reproducibility:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Inspect plugin build plan
        run: mvn -B -ntp org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan
      - name: Create reference artifact
        run: mvn -B -ntp clean install
      - name: Rebuild and compare artifacts
        run: mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

**Transparent limitations:**
- The job checks repeatability on the same runner, not an independent rebuild.
- `mvn install` writes to the job's local repository, not a remote deploy.
- If releases use `-Prelease`, signing, or ZIP/Javadoc plugins, check the exact release execution.
- Branch protection/required checks must be enabled in Git hosting to enforce a green job.
- For private repositories, manage credentials via secrets rather than POMs or public logs.

Do not configure CI to mutate sources to hide mismatches. CI should return a nonzero exit code and preserve reports for developers to fix.

## 13. Common Issues

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `check-buildplan` fails | Plugin version has known issue | Upgrade and compare output |
| `check-buildplan` passes, hash fails | Catalog does not cover custom inputs/plugins | Compare files, use `diffoscope` |
| Two JARs differ in entry time | Archiver not using a stable timestamp | Configure `outputTimestamp` properly |
| `outputTimestamp` uses current time | Value changes across builds | Use a stable release/commit value |
| Resource contains `build.user`/hostname | Dynamic filtering | Remove or normalize metadata |
| Bytecode differs across JDKs | Toolchain unpinned | Pin JDK/vendor/update |
| Binary JAR matches, sources JAR fails | Source Plugin/line endings | Inspect source artifact separately |
| Javadoc JAR ignored | Default `buildinfo.ignoreJavadoc=true` | Adjust scope |
| Plain JAR matches, shaded JAR fails | Shade transformers/ordering | Inspect shaded output |
| `compare` cannot find reference | Right GAV not installed or wrong repo | Create a reliable reference |
| `compare` uses stale artifact | Local repository has older GAV | Use an isolated local repo |
| Build differs when checkout path changes | Absolute path embedded | Fix generator/metadata |
| Same machine matches, cross-OS differs | Encoding/EOL/file modes | Normalize per policy |
| Release ZIP differs while module JARs match | Assembly/extra resources | Compare distribution artifact |
| Maven `-T` makes output fluctuate | Thread-safety/race condition | Investigate parallel plugins |
| Plugin only in `pluginManagement` | Goal not instantiated | Check lifecycle/actual executions |
| SNAPSHOT changes overnight | Non-immutable dependency | Use releases/lock inputs |
| `install` confused with `deploy` | Mixing up local and remote repos | Use the right lifecycle phase |
| Fail flag disabled | Check gate does not block | Re-enable enforcement after fixing |

### Debugging Sequence

1. Record source commit, plugin/JDK/Maven versions, and profiles.
2. Record SHA-256 of each reference and current artifact.
3. Isolate archive time, manifest, resource, class, or source JAR differences.
4. Identify which goal generated the differing file.
5. Check plugin version and `outputTimestamp`.
6. Find dynamic inputs: clock, environment, randomness, filesystem paths.
7. Fix the root cause, not merely XML element order.
8. Clean build twice and run `artifact:compare`.
9. If needed, test across different directories/machines.
10. Document comparison scope and any unresolved exceptions.

## 14. Exercises

1. Why does Maven `BUILD SUCCESS` not prove JARs are byte-for-byte identical?
2. What different things do `artifact:check-buildplan` and `artifact:compare` check?
3. Why can a green `check-buildplan` still involve a non-reproducible generator plugin?
4. How does `project.build.outputTimestamp` affect ZIP metadata?
5. Why should `${maven.build.timestamp}` not be used for the reproducible archive property?
6. Does compiler `release=17` guarantee identical bytecode across all JDK 17 builds?
7. Why must `-sources.jar` be checked separately?
8. Can `artifact:compare` ignore Javadoc artifacts by default?
9. Why must JARs be copied outside `target` before the second build?
10. What alone do `Get-FileHash` and SHA-256 verify?
11. Why is building in two different working directories a stronger check?
12. If `build-info.properties` differs while classes match, which plugin should you inspect?
13. If a plain JAR matches while a shaded JAR differs, what should you inspect?
14. Does `mvn install` publish artifacts remotely?
15. What lines does `BuildInfo.main` print in the example?

### Brief Answers

- **1:** Building/testing does not verify timestamps and bytes.
- **2:** One checks known issues in the buildplan; the other compares actual artifact outputs.
- **3:** The catalog only lists known issues and does not audit all dynamic inputs.
- **4:** Normalizes entry timestamps for supported archive plugins.
- **5:** Its value changes with invocation time.
- **6:** No; JDK/compiler/processors are also inputs.
- **7:** The sources JAR is an independent release artifact.
- **8:** Yes, default `buildinfo.ignoreJavadoc=true`.
- **9:** `clean` deletes previous build artifacts.
- **10:** Compares bytes of the measured files; does not verify provenance on its own.
- **11:** Helps detect embedded paths and environment data.
- **12:** Maven Resources Plugin and filtered values.
- **13:** Shade transformers, merge order, inputs, and timestamps.
- **14:** No, only to the local repository.
- **15:** `repro-check-demo:1.0.0` and `Hello, Maven!`.

## 15. Pre-Release Quality Checklist

- [ ] Source commit and release profiles are identified.
- [ ] Maven/JDK/compiler/plugin versions are locked.
- [ ] Dependencies use immutable versions.
- [ ] Stable `project.build.outputTimestamp` is set where needed.
- [ ] Actual plugin executions from lifecycle/profiles are inventoried.
- [ ] `artifact:check-buildplan` ran with the exact execution scope.
- [ ] Known non-reproducible plugin issues are resolved.
- [ ] JAR/Source/WAR/Shade/Assembly/Javadoc outputs are evaluated per release scope.
- [ ] Resources and codegen do not write random clocks/users/paths into artifacts.
- [ ] Two clean builds were compared via SHA-256 or `artifact:compare`.
- [ ] `.buildcompare` was reviewed and any exclusions/ignore flags explicitly stated.
- [ ] Binary/source/Javadoc JARs to be published are compared individually.
- [ ] Signing, Docker/images, and non-Maven tools are accounted for.
- [ ] When claiming independence, rebuilt in a different path/machine.
- [ ] CI uses the exact release profile and lifecycle/goal chain.
- [ ] Fail/skip flags are not set to hide non-reproducible results.
- [ ] Reports claim only the level of reproducibility backed by evidence.

**Conclusion:** Checking reproducibility of Maven plugins requires combining **execution plan inspection** and **artifact byte measurement**. `artifact:check-buildplan` flags known issues in the plugin plan, while `artifact:compare` or SHA-256 reveals whether current outputs match a reference. `project.build.outputTimestamp` helps stabilize archive metadata, yet does not automatically fix inputs from clocks, usernames, filesystems, or custom plugins. A release should only be called reproducible within the scope of artifacts and environments that were explicitly verified.

## Official References

- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven Artifact Plugin 3.7.0 — Goals](https://maven.apache.org/plugins/maven-artifact-plugin/plugin-info.html)
- [Apache Maven Artifact Plugin — check-buildplan](https://maven.apache.org/plugins/maven-artifact-plugin/check-buildplan-mojo.html)
- [Apache Maven Artifact Plugin — compare](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html)
- [Apache Maven Artifact Plugin — Usage](https://maven.apache.org/plugins/maven-artifact-plugin/usage.html)
- [Apache Maven Artifact Plugin — Diagnosing Reproducible Builds](https://maven.apache.org/plugins/maven-artifact-plugin/reproducible.html)
- [Apache Maven JAR Plugin — jar:jar outputTimestamp](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
- [Apache Maven Source Plugin — source:jar](https://maven.apache.org/plugins/maven-source-plugin/jar-mojo.html)
- [Apache Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Reproducible Builds — JVM](https://reproducible-builds.org/docs/jvm/)
