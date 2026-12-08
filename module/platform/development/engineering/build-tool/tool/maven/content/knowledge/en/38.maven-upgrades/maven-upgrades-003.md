# Upgrading Plugins, Running Verification, and Comparing Before/After Artifacts in Maven

## 1. The Nature of a Maven Plugin Upgrade

A Maven plugin is executable code run during the build. It can compile Java, run tests, generate resources, build JAR/WAR archives, perform quality checks, sign, or publish artifacts. Therefore, **upgrading a plugin is not just changing a version in the POM; it can alter the packaged output** even if Java source code is unchanged.

Lesson example: upgrading Apache Maven JAR Plugin from `3.3.0` to `3.4.2`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
</plugin>
~~~

Both versions appear in Apache Maven documentation and support `outputTimestamp` to reduce noise from ZIP-entry timestamps. Even so, **you must never predict whether the checksums of the two JARs will match or differ** without actually building and measuring them.

An engineer's job is not merely looking at `BUILD SUCCESS`, but answering: did the intended goal/version execute; did the same tests/quality gates pass; are all main/attached artifacts present; where did binary/resources/manifest/Maven metadata change; are consumers compatible; and can we safely roll back?

This lesson belongs to **Maven Upgrades**. Upon completion, you will:

1. Plan an upgrade for a single plugin, exact goal, and POM scope.
2. Check plugin compatibility with Maven/JDK, parameters, parent inheritance, and active profiles.
3. Preserve source commit, toolchain, commands, test reports, and artifacts **before** running `clean` again.
4. Create a complete Java 17 project with Maven Compiler/Surefire/JAR, 4 JUnit tests, and one packaged resource.
5. Run an A/B experiment changing only JAR Plugin `3.3.0 → 3.4.2`.
6. Compare SHA-256, ZIP entries, MANIFEST, embedded POM, class/resource bytes, public API, and stdout.
7. Distinguish **reproducible builds** from **comparing artifacts across two plugin versions**.
8. Finalize the upgrade in a committed POM and run verify without CLI overrides.
9. Design CI, multi-module inventory, consumer tests, review/rollback, and release checks.
10. Write a before/after report grounded in real measured results without fabricating checksums or claiming PASS before running.

**Sample environment:** Maven 3.8+, JDK 17+, JUnit Jupiter 5.11.4, Maven Compiler Plugin 3.13.0, Surefire 3.5.4, Clean 3.4.1, Resources 3.3.1, JAR Plugin 3.3.0/3.4.2. Versions are pinned for reproducibility and must not be interpreted as the latest defaults for every project.

## 2. Risk Lies in the Plugin Goal and Output Contract

Each plugin has a full coordinate `groupId:artifactId:version` and typically provides multiple goals. For example, `jar:jar` builds the main JAR; `jar:test-jar` builds an attached test JAR if configured. `mvn verify` traverses lifecycle bindings and does not automatically run every goal of every plugin.

A plugin change can affect:

| What Changes | Risk to Check |
| --- | --- |
| Compiler Plugin | Java bytecode/API, annotation processing, `--release`, output directories. |
| Surefire Plugin | JUnit provider, test discovery, JVM forks, XML reports, skip behavior. |
| Failsafe Plugin | Integration-test and verify semantics, teardown, CI status. |
| JAR Plugin | Archive entries, manifest, timestamps, Maven metadata. |
| WAR Plugin | `WEB-INF/lib`, overlays, `web.xml`, resources. |
| Shade Plugin | Relocation, duplicate classes, `META-INF/services`, fat JAR. |
| Resources Plugin | Filtering, character encoding, binary resource preservation. |
| Source/Javadoc Plugin | Attached `-sources.jar`, `-javadoc.jar`, publication metadata. |
| GPG/Deploy/Release Plugin | Signatures, staging, remote repository side effects. |
| JaCoCo/Enforcer/Analysis Plugin | Quality gates, rules, report formats, and test coverage. |

**Do not treat upgrading an application dependency the same as upgrading a build plugin.** A plugin has its own dependencies/classloader and has filesystem and network permissions matching the build runner.

### `pluginManagement` and Parent POM

- `build/plugins` directly declares the plugin and configuration.
- `build/pluginManagement` manages versions/default configurations for plugins used.
- A parent POM can cause all modules to inherit plugin executions.
- Active profiles can enable plugins, alter phases, change repositories, or override parameters.
- `reporting/plugins` serves reports/site and must be evaluated separately when relevant.
- Direct CLI goals can run outside executions bound in the POM.

Therefore, you must inspect the **effective configuration** and execution logs, not just the child POM. With Maven Help Plugin allowed to run:

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose -Doutput=effective-pom.xml
~~~

Run this command only **after static-reviewing** the project and in an appropriate environment: Maven Help Plugin and core extensions are still executable code. Effective POM also depends on the active profiles/properties of that specific invocation.

## 3. Pre-Checks Before Touching the Version

Before upgrading, check:

1. Reason for upgrading: security fix, bug fix, JDK support, reproducible output, feature, performance.
2. Release notes of the **plugin and target version**, not just latest docs.
3. Minimum Maven/JDK; deprecated/removed parameters and changed defaults.
4. Whether `goal` or phase bindings change.
5. Plugin dependencies and binary origin against the repository allowlist.
6. Test frameworks/annotation processors and downstream consumers.
7. Parent POM/`pluginManagement` and CI profiles.
8. Attached artifacts, signing/staging/release requirements.
9. Rollback plan, owner review, and acceptance criteria.

For example, Apache Maven JAR Plugin 3.4.2's `plugin-info.html` page lists minimum Maven 3.6.3/JDK 8; the lab's Java 17/Maven 3.8+ environment satisfies this. **Other plugins have higher minimums**; do not assume this compatibility carries over to newer Compiler/Surefire releases without checking.

Write an upgrade card:

~~~text
Component: org.apache.maven.plugins:maven-jar-plugin
From: 3.3.0
To: 3.4.2
Goals: jar:jar (default JAR packaging)
Maven/JDK: record exact local/CI versions
Scope: one Java 17 module for lab
Expected unchanged: public API, resource, stdout, test counts
Allowed differences: only differences explicitly reviewed
Gates: verify, XML reports, artifact diff, consumer smoke
Rollback: restore previously approved plugin version
~~~

The "expected unchanged" field is a **verification target**, not a measured result.

## 4. Save the Baseline: A Single `clean` Can Wipe Old Evidence

Do not upgrade a plugin and run `mvn clean verify` without first saving `target/*.jar`, Surefire/Failsafe XML, generated files, or the original manifest. `clean` can delete the entire `target` directory.

A reliable baseline package:

| Evidence | Purpose |
| --- | --- |
| Git SHA and working tree state | Identifies exact source; SHA excludes uncommitted changes. |
| `java -version`, `mvn --version` | Shows JVM used by Maven, JDK vendor, and Maven version. |
| Full Maven command | Preserves `-P`, `-D`, `-T`, `-pl`, `-am`, `-o` if used. |
| Effective POM (when needed) | Proves actual version/goals/configuration. |
| Build log and exit code | Finds executed goals/versions and the first error. |
| Test XML and test count | Prevents green builds caused by skipped tests. |
| Main JAR and attached artifacts | Real data for before/after comparison. |
| File list/manifest/checksums | Compares archive structure and metadata. |
| JDK/OS/CI runner information | Reduces environment noise. |

Store reports outside `target`:

~~~text
plugin-upgrade-lab/
├── pom.xml
├── src/...
└── evidence/
    ├── before/
    │   ├── verify.log
    │   ├── exit-code.txt
    │   ├── app.jar
    │   ├── app.sha256
    │   ├── entries.sorted.txt
    │   ├── manifest.txt
    │   └── TEST-demo.upgrade.BuildGreetingTest.xml
    └── after/
        ├── verify.log
        ├── exit-code.txt
        ├── app.jar
        ├── app.sha256
        ├── entries.sorted.txt
        ├── manifest.txt
        └── TEST-demo.upgrade.BuildGreetingTest.xml
~~~

Do not assume these files exist before running the experiment: they are generated by the commands in the following sections.

## 5. A/B Design: Change Only One Variable

There are two ways to bump a plugin in a verification test:

**Method A — CLI override of one property.** Keep `pom.xml` source bytes identical between the two runs and pass:

~~~bash
mvn -B -ntp -Djar.plugin.version=3.3.0 clean verify
mvn -B -ntp -Djar.plugin.version=3.4.2 clean verify
~~~

The POM declares the version as `${jar.plugin.version}`. This is used in the lab to isolate differences in **plugin implementation** without repeatedly editing/reverting the POM.

**Method B — two worktrees/branches with a one-line POM diff.** Each copy contains the corresponding explicit version; build on the same JDK/Maven/inputs. This closely mirrors a real release pipeline, though the JAR may embed a different POM, causing the artifact SHA to change due to **POM metadata**, not Java bytecode.

**Important:** CLI A/B is only an experiment. When the plugin version is passed via a user property, the POM stored inside the JAR may still reflect **the original POM's default value**, not the CLI override. When deciding to upgrade officially, you must commit the new plugin version into the POM and build **without overrides** to test the final release candidate.

### What Must Be Held Constant?

- Source/test/resource files and Git revision.
- JDK/Maven major/minor per policy.
- Compiler/Surefire/Resources/Clean plugin versions.
- Dependency versions, scopes, and Maven repositories.
- Maven command/lifecycle, except the plugin version property.
- Test profiles, environment, locale/timezone if relevant.
- Workspace state: `clean verify` so old JARs do not linger.
- Concurrency level, cache state, and network policy when measuring performance.

If you simultaneously upgrade Compiler Plugin, switch JDK 17→21, and change JAR Plugin, bytecode/archive differences cannot be attributed to a single variable.

## 6. Runnable Java 17 Project

Single-module project structure:

~~~text
plugin-upgrade-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/demo/upgrade/BuildGreeting.java
│   │   └── resources/demo/upgrade/build.properties
│   └── test/java/demo/upgrade/BuildGreetingTest.java
└── evidence/                      # Created only when running the lab
~~~

The lab has one Java class, one resource, and **four JUnit Jupiter tests**, with no Docker/DB/credentials, suited for testing the JAR packaging plugin.

### 6.1. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.upgrade</groupId>
    <artifactId>plugin-upgrade-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
        <jar.plugin.version>3.3.0</jar.plugin.version>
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
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>${jar.plugin.version}</version>
                <configuration>
                    <outputTimestamp>${project.build.outputTimestamp}</outputTimestamp>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Configuration rationale:**

- Maven `jar` packaging binds the `jar:jar` goal to the `package` phase.
- Maven Compiler `release=17` produces classes for Java 17 APIs/bytecode; the runner still needs a sufficiently new JDK.
- Resources Plugin copies resources per the default lifecycle.
- JUnit Jupiter is in `test` scope only and is not packaged into the main JAR.
- Surefire 3.5.4 runs `*Test` and `failIfNoTests=true` catches missing test discovery.
- Only Maven JAR Plugin version is the A/B variable; other plugins are pinned.
- `project.build.outputTimestamp` is an explicit reproducible archiving input; it does not prove the entire build is bit-identical.
- The POM does not declare `Main-Class`, so use `java -cp` to run; do not use `java -jar`.

### 6.2. `src/main/java/demo/upgrade/BuildGreeting.java`

~~~java
package demo.upgrade;

public final class BuildGreeting {
    private BuildGreeting() {
    }

    public static String welcome(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name + "!";
    }

    public static void main(String[] args) {
        System.out.println(welcome("Maven"));
    }
}
~~~

This Java 17 code requires no third-party runtime dependencies. The method handles `null`/blank explicitly.

### 6.3. `src/main/resources/demo/upgrade/build.properties`

~~~properties
role=training
~~~

After the resources phase, the file resides under `target/classes/demo/upgrade/build.properties`; JAR Plugin will include it in the main JAR unless other excludes/transformations apply. This entry is used to verify that packaging does not drop resources.

### 6.4. `src/test/java/demo/upgrade/BuildGreetingTest.java`

~~~java
package demo.upgrade;

import java.io.InputStream;
import java.util.Properties;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

class BuildGreetingTest {
    @Test
    void greetsByName() {
        assertEquals("Hello, Maven!", BuildGreeting.welcome("Maven"));
    }

    @Test
    void rejectsNullName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> BuildGreeting.welcome(null));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> BuildGreeting.welcome("  "));
    }

    @Test
    void includesResourceOnTestClasspath() throws Exception {
        try (InputStream in = getClass()
                .getResourceAsStream("/demo/upgrade/build.properties")) {
            assertNotNull(in);
            Properties properties = new Properties();
            properties.load(in);
            assertEquals("training", properties.getProperty("role"));
        }
    }
}
~~~

Four tests verify method response, input validation, and the resource on the test classpath. **The resource test does not replace checking whether the entry is present in the JAR**, because Surefire runs before `package`. Check the real JAR file using `jar tf` in Section 9.

### 6.5. Running Java and Deterministic Stdout

Once `mvn clean verify` completes:

~~~bash
java -cp target/classes demo.upgrade.BuildGreeting
~~~

**Exact stdout:**

~~~text
Hello, Maven!
~~~

If running from the generated JAR:

~~~bash
java -cp target/plugin-upgrade-lab-1.0.0-SNAPSHOT.jar demo.upgrade.BuildGreeting
~~~

**Stdout is still:**

~~~text
Hello, Maven!
~~~

The JAR has no `Main-Class` manifest attribute, so `java -jar ...` is not a valid invocation in this lesson.

## 7. Building Baseline and Preserving the Artifact

Use Linux/macOS Bash from the project root. The commands assume Maven/JDK are available and repositories resolve; **do not execute demos on an untrusted repository or a runner holding production secrets**.

~~~bash
mkdir -p evidence/before evidence/after
java -version > evidence/before/java-version.txt 2>&1
mvn --version > evidence/before/maven-version.txt 2>&1
mvn -B -ntp -Djar.plugin.version=3.3.0 clean verify > evidence/before/verify.log 2>&1
printf '%s\n' "$?" > evidence/before/exit-code.txt
~~~

**`printf` must appear right after Maven** to capture the true exit code; scripts with `set -e` must handle expected failure cases. Only copy the JAR and test report after verify PASSES and the files exist. If it fails, keep the log/exit status and investigate **without grabbing a stale artifact**.

On a successful baseline:

~~~bash
cp target/plugin-upgrade-lab-1.0.0-SNAPSHOT.jar evidence/before/app.jar
cp target/surefire-reports/TEST-demo.upgrade.BuildGreetingTest.xml evidence/before/TEST-demo.upgrade.BuildGreetingTest.xml
jar tf evidence/before/app.jar | LC_ALL=C sort > evidence/before/entries.sorted.txt
unzip -p evidence/before/app.jar META-INF/MANIFEST.MF > evidence/before/manifest.txt
sha256sum evidence/before/app.jar > evidence/before/app.sha256
~~~

`unzip`, `sha256sum`, and `sort` are OS tools; Windows alternatives are in Section 10.

**Expectations (to be verified from real logs):**

- Maven log contains `maven-jar-plugin:3.3.0:jar`.
- Surefire runs 4 tests, 0 failures, 0 errors, 0 skipped.
- Main JAR exists with exact coordinate `demo.upgrade:plugin-upgrade-lab:1.0.0-SNAPSHOT`.
- JAR contains class `demo/upgrade/BuildGreeting.class` and resource `demo/upgrade/build.properties`.
- Running `java -cp evidence/before/app.jar demo.upgrade.BuildGreeting` prints `Hello, Maven!`.
- File `app.sha256` contains a SHA-256 value **computed from real bytes**; there is no fixed digest to copy beforehand.

## 8. Building Candidate After Changing Exactly One Variable

Keep POM/source/resources/test files and toolchain as before, changing only the plugin override:

~~~bash
mvn -B -ntp -Djar.plugin.version=3.4.2 clean verify > evidence/after/verify.log 2>&1
printf '%s\n' "$?" > evidence/after/exit-code.txt
~~~

When the candidate PASSES:

~~~bash
cp target/plugin-upgrade-lab-1.0.0-SNAPSHOT.jar evidence/after/app.jar
cp target/surefire-reports/TEST-demo.upgrade.BuildGreetingTest.xml evidence/after/TEST-demo.upgrade.BuildGreetingTest.xml
jar tf evidence/after/app.jar | LC_ALL=C sort > evidence/after/entries.sorted.txt
unzip -p evidence/after/app.jar META-INF/MANIFEST.MF > evidence/after/manifest.txt
sha256sum evidence/after/app.jar > evidence/after/app.sha256
~~~

Verify directly which plugin was used:

~~~bash
grep "maven-jar-plugin:3.3.0:jar" evidence/before/verify.log
grep "maven-jar-plugin:3.4.2:jar" evidence/after/verify.log
~~~

Maven may print different prefixes depending on log formatter/version. If the line is missing, inspect the build log and effective POM; **do not declare the upgrade successful** just because the input property was set.

Run the saved JARs directly:

~~~bash
java -cp evidence/before/app.jar demo.upgrade.BuildGreeting
java -cp evidence/after/app.jar demo.upgrade.BuildGreeting
~~~

**Expected stdout from each run:**

~~~text
Hello, Maven!
~~~

The two JARs may have different SHA-256 hashes, and that **is not automatically a regression**. The next section explains meaningful comparison.

## 9. Comparing Artifacts from Outside In

### 9.1. Inventory and GAV

Verify both runs produced the intended main JAR without confusing `-tests.jar`, `-sources.jar`, fat JAR, or another module. For multi-module builds, record GAV/classifier/extension for **all artifacts**. The demo configures only the main JAR; if source/Javadoc/signature artifacts do not exist, do not mark them "missing".

### 9.2. SHA-256 and Size

~~~bash
sha256sum evidence/before/app.jar evidence/after/app.jar
ls -l evidence/before/app.jar evidence/after/app.jar
~~~

- **Matching hash:** JAR bytes are identical under negligible hash-collision assumptions; test/consumer contracts still need verification.
- **Different hash:** one or more bytes differ, possibly due to ZIP metadata, MANIFEST, embedded POM, classes/resources, compression, or entry ordering. Dig deeper.
- **Same file size** does not prove identical bytes.
- **Different file size** is a signal requiring explanation, not automatically a breaking change.

Never insert fabricated checksums into documentation or CI reports before running.

### 9.3. ZIP/JAR Entry Names

~~~bash
diff -u evidence/before/entries.sorted.txt evidence/after/entries.sorted.txt
~~~

The sorted list focuses on **entry names**, not bytes/timestamps. Compare entries:

~~~text
META-INF/MANIFEST.MF
META-INF/maven/demo.upgrade/plugin-upgrade-lab/pom.xml
META-INF/maven/demo.upgrade/plugin-upgrade-lab/pom.properties
demo/upgrade/BuildGreeting.class
demo/upgrade/build.properties
~~~

The exact presence of the Maven descriptor depends on Maven Archiver configuration and defaults. If entry names match while contents differ, the sorted list still matches: you must unpack.

### 9.4. `MANIFEST.MF`

~~~bash
diff -u evidence/before/manifest.txt evidence/after/manifest.txt
~~~

Check fields if present:

- `Manifest-Version`, `Created-By`, `Build-Jdk-Spec`.
- `Main-Class` or `Class-Path` for executable JARs.
- `Automatic-Module-Name` for Java modules.
- `Multi-Release` for multi-release JARs.
- Implementation/Specification version/vendor.
- Custom manifest entries required by the project.

Do not assume every field is present. A metadata change might not affect class behavior yet still impact consumers reading the manifest or release tooling.

### 9.5. Unpacking and Comparing Content Bytes

On Linux/macOS with `unzip`/`diff`:

~~~bash
mkdir -p evidence/before/unpacked evidence/after/unpacked
unzip -q evidence/before/app.jar -d evidence/before/unpacked
unzip -q evidence/after/app.jar -d evidence/after/unpacked
diff -r evidence/before/unpacked evidence/after/unpacked
~~~

From the diff output, inspect specifically:

~~~bash
unzip -p evidence/before/app.jar demo/upgrade/build.properties
unzip -p evidence/after/app.jar demo/upgrade/build.properties
~~~

**Expected resource in both artifacts:**

~~~properties
role=training
~~~

When files differ, classify into **intentional change**, **nondeterministic metadata**, or **suspected regression**. Never delete differing files just to make hashes match without understanding the impact.

### 9.6. Public API and Bytecode

Use `javap` included in the JDK:

~~~bash
javap -public -classpath evidence/before/app.jar demo.upgrade.BuildGreeting > evidence/before/api.txt
javap -public -classpath evidence/after/app.jar demo.upgrade.BuildGreeting > evidence/after/api.txt
diff -u evidence/before/api.txt evidence/after/api.txt
~~~

Inspect disassembly when needed:

~~~bash
javap -c -p -classpath evidence/before/app.jar demo.upgrade.BuildGreeting > evidence/before/bytecode.txt
javap -c -p -classpath evidence/after/app.jar demo.upgrade.BuildGreeting > evidence/after/bytecode.txt
diff -u evidence/before/bytecode.txt evidence/after/bytecode.txt
~~~

`javap -public` compares only the selected class and **is not a full binary compatibility checker**. Library projects should use approved tools like Revapi/`japicmp` and consumer regression tests. If compiler/JDK changed in the same PR, bytecode differences may come from those tools rather than JAR Plugin alone.

### 9.7. Embedded POM and Maven Descriptor

Maven Archiver may include:

~~~text
META-INF/maven/demo.upgrade/plugin-upgrade-lab/pom.xml
META-INF/maven/demo.upgrade/plugin-upgrade-lab/pom.properties
~~~

When a commit changes `<jar.plugin.version>3.3.0</jar.plugin.version>` to `3.4.2`, **the POM bytes inside the JAR can change**, even though Java source did not. If you override the version via CLI in A/B, the source POM still records the old default in the sample case, so the embedded POM may not reflect the real override. **Therefore, the final candidate must be built from the committed POM, not solely from a CLI override.**

Do not disable `addMavenDescriptor` just to match hashes: that is a separate artifact contract change requiring its own review.

## 10. How to Inspect on Windows PowerShell

Windows does not necessarily have Bash `diff`, `sha256sum`, or `unzip`. Use:

~~~powershell
Get-FileHash -Algorithm SHA256 evidence\before\app.jar
Get-FileHash -Algorithm SHA256 evidence\after\app.jar
~~~

Use JDK `jar` to list entries:

~~~powershell
jar tf evidence\before\app.jar | Sort-Object | Set-Content evidence\before\entries.sorted.txt
jar tf evidence\after\app.jar | Sort-Object | Set-Content evidence\after\entries.sorted.txt
Compare-Object (Get-Content evidence\before\entries.sorted.txt) (Get-Content evidence\after\entries.sorted.txt)
~~~

Unpack using the JDK:

~~~powershell
New-Item -ItemType Directory -Force evidence\before\unpacked | Out-Null
New-Item -ItemType Directory -Force evidence\after\unpacked | Out-Null

Push-Location evidence\before\unpacked
jar xf ..\app.jar
Pop-Location

Push-Location evidence\after\unpacked
jar xf ..\app.jar
Pop-Location
~~~

Then compare the manifest:

~~~powershell
Compare-Object (Get-Content evidence\before\unpacked\META-INF\MANIFEST.MF) (Get-Content evidence\after\unpacked\META-INF\MANIFEST.MF)
~~~

**Do not use text `Get-Content` to compare binary `.class` files**: use `Get-FileHash` per file, binary diff, or `javap`. When PowerShell compares strings, encoding/newlines can differ; rely on bytes when concluding bitwise equality.

Run the JAR at runtime:

~~~powershell
java -cp evidence\before\app.jar demo.upgrade.BuildGreeting
java -cp evidence\after\app.jar demo.upgrade.BuildGreeting
~~~

Both are expected to print `Hello, Maven!`.

## 11. Reproducible Builds vs Comparing Two Plugin Versions

**Reproducible builds** require the same source, environment, and build instructions to produce byte-for-byte identical deterministic artifacts. In this lesson, A and B **intentionally have different build instructions** (plugin version), so the two JARs do not have to be bit-identical for each version to be called reproducible.

Two separate questions:

- **A1 vs A2**, same JAR Plugin 3.3.0 and same inputs: does each run produce identical bytes?
- **B1 vs B2**, same JAR Plugin 3.4.2 and same inputs: is the candidate reproducible?
- **A vs B**, two different plugin versions: did any artifact contract change?

If A1/A2 already differ due to timestamps, do not attribute all A/B differences to the plugin upgrade.

### `project.build.outputTimestamp`

The lab POM contains:

~~~xml
<project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
~~~

JAR Plugin supports `outputTimestamp` to stabilize archive entry timestamps; it is **one part** of reproducibility and is not sufficient for every plugin, JDK, OS, or dynamically generated file. In newer Maven versions, default reproducibility behavior may change; setting it explicitly keeps the lab consistent across Maven 3.8+.

### Maven Artifact Plugin

Apache Maven provides `maven-artifact-plugin` with `check-buildplan` and `compare`. Example:

~~~bash
mvn org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan
~~~

This goal helps identify plugins/goals with known reproducible build issues. It **does not replace API testing or artifact semantic checks**.

The documentation also describes a **same-version rebuild** workflow using the local repository reference:

~~~bash
mvn clean install
mvn clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
~~~

This is a **same-build-instruction experiment**; `install` writes the artifact into the local repository and can overwrite the local reference GAV. Avoid running it on a repository whose state must be preserved. Do not use `artifact:compare` as the sole replacement for before/after snapshots when upgrading a plugin between two different versions.

If `diffoscope` is installed/approved:

~~~bash
diffoscope evidence/before/app.jar evidence/after/app.jar
~~~

it can reveal deeper ZIP/manifest/class differences. The tool can produce very large output; assess sensitive data before sharing.

## 12. Test Coverage and Test Counts Matter More Than One Green Line

Maven `clean verify` can end with `BUILD SUCCESS` without running the tests the team assumes ran if skip flags, profiles, or test naming are wrong.

In the demo:

~~~text
target/surefire-reports/TEST-demo.upgrade.BuildGreetingTest.xml
~~~

should show **4 tests, 0 failures, 0 errors, 0 skipped** in a normal environment. This is a verification target, not an execution result observed in this document.

A plugin upgrade report should compare:

| Metric | Before | After |
| --- | --- | --- |
| Unit test count | Measured value | Measured value |
| Failures/errors/skipped | Measured value | Measured value |
| Integration tests (if any) | Failsafe XML | Failsafe XML |
| Coverage (if policy requires) | JaCoCo XML + metric | JaCoCo XML + metric |
| Enforcer/static analysis | Rule/goal results | Rule/goal results |
| Maven exit status | Actual exit code | Actual exit code |
| Goal/plugin version | From Maven log | From Maven log |

Never fix failures by disabling tests or adding `-DskipTests`, `-Dmaven.test.skip=true`, or `-fn` to turn CI green. If an upgrade causes test discovery to drop from 4 to 0, block or investigate.

**`mvn verify` does not automatically run Failsafe/JaCoCo unless the corresponding goals are bound.** Never report "integration tests/coverage verified" simply because `verify` succeeded.

## 13. Official Upgrade: Commit the Change into the POM

A/B in Sections 7–9 used a CLI override. Once deciding to adopt the new plugin, update the value in the POM:

**Before:**

~~~xml
<jar.plugin.version>3.3.0</jar.plugin.version>
~~~

**After:**

~~~xml
<jar.plugin.version>3.4.2</jar.plugin.version>
~~~

Run from the source containing the intended diff:

~~~bash
mvn -B -ntp clean verify
~~~

**Do not pass `-Djar.plugin.version` in this step.** Confirm the Maven log shows `maven-jar-plugin:3.4.2:jar`, all 4 tests run, the JAR has the right GAV, resource/class are present, and Java runtime stdout matches.

Difference of the post-commit candidate: the embedded Maven POM may contain `3.4.2`, so the final JAR hash can differ from experiment B using CLI override. This can be an expected metadata difference; document it in the before/after report.

### Distinguishing Outcomes of the Three Builds

~~~text
A: same source POM, CLI forces 3.3.0
B: same source POM, CLI forces 3.4.2
C: committed POM 3.4.2, NO CLI override
~~~

- **A/B** isolates the plugin implementation version.
- **C** reflects the official candidate developers/CI will build going forward.
- Never use artifact B to claim artifact C was verified when build instructions differ.
- For release workflows, publish only after approval and full quality gates; never run `deploy` in an A/B PR.

## 14. Multi-Module: Do Not Compare Only One JAR

A large project:

~~~text
root/
├── pom.xml
├── api/pom.xml
├── service/pom.xml
├── web/pom.xml
└── distribution/pom.xml
~~~

can produce multiple artifacts:

~~~text
api-version.jar
service-version.jar
web-version.war
distribution-version.zip
*-sources.jar
*-javadoc.jar
*.pom
*.asc                # if signed
~~~

When a plugin is managed in the parent, an upgrade can affect many modules. Build an inventory by **module + GAV + classifier + extension**, along with size/checksum/report status. Attached classifiers should only be expected if the project configures Source/Javadoc/Test-JAR/Signing goals.

Run the full Reactor:

~~~bash
mvn -B -ntp clean verify
~~~

If you select only `service`:

~~~bash
mvn -B -ntp -pl :service -am clean verify
~~~

upstream dependencies are included, **but this does not prove all other modules verified**. Full scope is required per release policy.

### Which Artifacts Need Close Inspection per Plugin?

- JAR Plugin: main/test JAR, manifest, class/resource entries.
- Shade: fat JAR dependencies, service files, relocation paths.
- Resources: filtered files, character encodings, placeholders.
- Compiler: class file version, annotation-generated sources, public API.
- WAR: `WEB-INF` tree, deployment descriptor, and static assets.
- Assembly: ZIP/TAR file modes, scripts, and directory layout.
- GPG/Deploy: signed GAVs, checksums, staging repository, source/Javadoc attachments.

A plugin version bump might leave Java classes untouched yet drop `META-INF/services`; for `ServiceLoader` at runtime, that is a severe regression even though main bytecode is unchanged.

## 15. Testing Consumers, Not Just Binary Diff

For a library used by downstream services:

1. Compile a consumer project against the candidate artifact.
2. Run consumer integration/contract tests.
3. Check public API/binary compatibility with specialized tools when available.
4. Compare module metadata/`Automatic-Module-Name`, manifest, and services.
5. Check Java bytecode target against supported consumer JDKs.
6. Verify serialized data/config/resource loading.
7. Check transitive dependency POM and runtime classpath if packaging or publication changed.
8. Monitor startup/performance/resource regressions when at risk.

A `Hello, Maven!` smoke test is useful for the lab, but cannot replace hundreds of real project consumer contract tests. **Matching hashes** also do not prove release equivalence if the accompanying `.pom` or repository metadata changed.

## 16. CI Matrix Comparing Baseline and Candidate

GitHub Actions example for this exact demo:

~~~yaml
name: Maven Plugin Upgrade Verification

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  compare-plugin-versions:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    strategy:
      fail-fast: false
      matrix:
        jar-plugin: ['3.3.0', '3.4.2']

    steps:
      - name: Checkout source
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Set up Java 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
          cache-read-only: ${{ github.event_name == 'pull_request' }}

      - name: Record toolchain
        run: |
          java -version
          mvn --version
          git rev-parse HEAD

      - name: Verify with selected JAR Plugin
        run: mvn -B -ntp -Djar.plugin.version=${{ matrix.jar-plugin }} clean verify

      - name: Inspect produced JAR
        if: ${{ success() }}
        run: |
          jar tf target/plugin-upgrade-lab-1.0.0-SNAPSHOT.jar
          java -cp target/plugin-upgrade-lab-1.0.0-SNAPSHOT.jar demo.upgrade.BuildGreeting
          sha256sum target/plugin-upgrade-lab-1.0.0-SNAPSHOT.jar

      - name: Upload results even on failure
        if: ${{ always() }}
        uses: actions/upload-artifact@v7
        with:
          name: jar-plugin-${{ matrix.jar-plugin }}-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            **/target/surefire-reports/**
            target/plugin-upgrade-lab-1.0.0-SNAPSHOT.jar
          if-no-files-found: warn
          retention-days: 7
~~~

**Scope explanation:**

- Both matrix legs use the same source event ref and overridden plugin versions.
- `fail-fast: false` keeps the remaining leg running if one leg FAILS.
- The build step preserves its exit code; do not set `continue-on-error: true` to mask test failures.
- `Inspect produced JAR` runs when prior steps succeed; upload still runs if verify fails.
- `always()` **does not create missing JAR/XML files**; it only attempts to upload existing files.
- Artifact names are unique by plugin version + run ID + attempt.
- Uploading artifacts **does not automatically parse tests or compare the two JARs**. An automated comparison job must download both artifacts after the build, analyze them, and enforce its own policy.
- Major action tags can move; to pin immutable SHAs, use real SHAs verified by upstream/organization—never fabricate them.
- For older GitHub Enterprise/self-hosted runners, check action/runtime compatibility.
- PR jobs hold no publish/signing/cloud production secrets; `contents: read` is the minimal baseline permission.

This is an **evaluation** matrix, not a release workflow. A final candidate after committing the new version into the POM still needs an override-free build in required CI. Never run `mvn deploy` in a PR just to measure JAR plugin impact.

## 17. Difference Triage Workflow

| Indicator | Possible Meaning | Initial Decision |
| --- | --- | --- |
| SHA identical | JAR bytes are identical. | Tests, external POM, and consumers still need checks. |
| SHA differs, entry names match | Metadata/entry bytes/ZIP compression differ. | Unpack and compare per-entry. |
| Only manifest changed | Plugin/JDK/Archiver metadata. | Review whether the field is a consumer contract. |
| Only embedded POM changed | Version property/source POM changed. | Record metadata change, check release instructions. |
| Class bytes differ | Compiler/JDK/source/generator may differ. | `javap`/API + check toolchain. |
| Resource bytes differ | Filtering/encoding/packaging may have changed. | Check config, contract, and runtime. |
| Missing class/resource | Packaging regression. | Block if consumers require it. |
| Missing source/Javadoc artifact | Plugin attach/phase/skip changed. | Block release contract if required. |
| Tests drop from 4 to 0 | Discovery or skip behavior changed. | Block, do not call PASS. |
| CI build fails, local PASS | Toolchain/profile/repo/cache differs. | Record exact environment and reproduce. |
| Reproducibility fails on one version | Plugin/version/toolchain nondeterminism. | Diagnose same-version rebuild. |
| Release signing differs | Signature timestamps/keys and artifact bytes. | Check signing policy; don't compare signatures out of context. |

When artifacts differ, **never disable the Maven descriptor, manifest entries, or tests just to make hashes match**. Those workarounds create new contract changes that can hide regressions.

## 18. Controlled Performance Measurement

Plugin upgrades sometimes promise faster builds, but a single subsequent run with a warmer cache proves nothing.

To benchmark:

- Keep Git SHA, Maven/JDK, OS/CPU/memory, and network roughly equivalent.
- Distinguish warm/cold dependency caches and un-downloaded plugins.
- Repeat multiple trials for baseline/candidate, excluding outliers with justification.
- Compare wall-clock duration, CPU/memory, test forks, download sizes, and module timings.
- Never trade build correctness/test counts for speed.
- If baseline and candidate use different `-T`, you are also measuring a concurrency change; do not attribute it solely to the plugin.
- Release/reproducibility can depend on timestamp sources, file ordering, and archive compression; record these parameters.

On Linux:

~~~bash
/usr/bin/time -p mvn -B -ntp -Djar.plugin.version=3.3.0 clean verify
/usr/bin/time -p mvn -B -ntp -Djar.plugin.version=3.4.2 clean verify
~~~

`/usr/bin/time` is not present on every machine. This measures duration; you must still check exit status and outputs. Never run benchmark loops containing `deploy` or operations that write to production repositories.

## 19. Troubleshooting Plugin Upgrades

| Error | Common Cause | How to Verify |
| --- | --- | --- |
| Maven still uses the old JAR Plugin. | Property not applied or inherited version. | Build log and effective POM with identical flags. |
| `UnsupportedClassVersionError` | Plugin or dependency requires a higher JDK. | Release docs/JDK running Maven. |
| `No plugin found` | Wrong prefix/GAV/`pluginRepositories`. | Use full coordinates, check repository and metadata. |
| `Could not resolve plugin` | Offline, proxy, rate limit, missing artifact. | Check repo/settings and status; don't share credentials. |
| JAR not created. | Different packaging, skipped goal, build failed before `package`. | Reactor summary/goal log. |
| `ClassNotFoundException` running candidate. | Missing class or wrong runtime classpath. | `jar tf`/manifest/Java command. |
| `java -jar` fails missing `Main-Class`. | Lab intentionally does not configure executable JAR. | Use `java -cp JAR Class`. |
| `build.properties` missing. | Resources/packaging includes/excludes. | `jar tf` and unpack. |
| Tests = 0. | Surefire naming/provider/skip. | `failIfNoTests` and XML. |
| SHA differs across A/B. | Byte differences of several kinds. | Compare entries, manifest, unpack, `javap`. |
| Hash differs across two runs of same version. | Nondeterministic timestamp/env. | `outputTimestamp`, `artifact:compare`, `diffoscope`. |
| Candidate POM descriptor still records old version. | CLI override does not edit source POM. | Commit target property and rebuild without override. |
| JAR differs though `.class` matches. | Manifest/Maven metadata/ZIP bytes differ. | Unpack and inspect archive. |
| Version upgraded but Failsafe IT does not run. | Execution unbound or only `mvn test`. | Check `verify`/Failsafe goals. |
| Local Maven and CI differ. | Different JDK/Maven/profile/OS/cache. | Record tool versions and exact flags. |
| Multi-module artifacts missing. | Ran only `-pl` subset. | Full Reactor verify and inventory. |
| Publishing fails after verify. | Different repository/signing/staging config. | Test deploy stage in an authorized environment. |
| Uploaded PR reports contain secrets. | Tests/plugins print to stdout/exceptions. | Sanitization, restrict retention/access. |
| Multiple plugins upgraded together. | Root cause not isolated. | Split PRs or run incremental A/B. |

If failures are intermittent, record failure frequency and conditions instead of simply rerunning until green. If a plugin is an untrusted build-time executable, do not run A/B with signing/publish permissions just to collect more logs.

## 20. Upgrade Decision and Rollback

**Approve** when: the new plugin version actually ran; tests/quality gates PASS with valid counts; artifact inventory is accurate; differences are explained and approved; API/consumer checks fit; and release staging and rollback are ready.

**Hold** when: hashes differ without entry-level analysis; test counts are missing; CI toolchain differences are unexplained; attached artifacts are unchecked; or you only have `BUILD SUCCESS` without knowing goal/version.

**Block** when: required tests FAIL/are skipped; required classes/resources/APIs are missing; plugin version is incompatible with JDK/Maven; artifacts have security/provenance errors; release lacks signatures; or build scripts have destructive side effects.

If rollback is needed:

1. Keep the old POM/plugin version revision and toolchain snapshot.
2. Before deploying, revert the change and rerun `clean verify`.
3. If an immutable release GAV has already been published, **do not overwrite that artifact**: follow repository policy to publish a new fix release.
4. Check signing/staging state and consumers that already fetched the artifact.
5. Save logs/hashes/diffs and the rollback decision.
6. Assign an owner responsible for upgrading next once upstream fixes the issue.

Do not assume reverting a property reverts all production artifacts if the previous release has already been published.

## 21. Exercises with Answers

### Exercise A — Full A/B Practice

Create the 4 files in Section 6, run baseline 3.3.0 then candidate 3.4.2 per Sections 7–8. For each run:

- Record Maven/JDK versions, exit code, and plugin goal log.
- Verify 4 JUnit tests ran.
- Copy the main JAR and Surefire XML to `evidence`.
- Compare SHA-256, entries, manifest, extracted class/resource/POM.
- Run Java from the saved JAR and confirm stdout `Hello, Maven!`.
- Only when all differences are explained, commit the target version.
- Rebuild without override and verify the final artifact.

**Guided answer:** base the report on **measured values** from the real environment; do not assume SHAs match or differ. If the JAR differs only due to POM metadata, classify it as metadata rather than declaring a class regression.

### Exercise B — Bytewise vs Semantic Comparison

Two JARs have identical entries and identical Java classes, yet `MANIFEST.MF` differs in `Created-By`. Must this fail?

**Answer:** not necessarily. Determine whether that field is a contract/runtime dependency, check reproducibility policy, and verify reports/consumers pass. If unaffected and the difference is approved, the upgrade can PASS even though hashes differ.

### Exercise C — Plugin and JDK Changed Together

A PR upgrades Compiler Plugin and JDK 17→21 while setting target `release=21`. Can bytecode differences be attributed to Compiler Plugin?

**Answer:** no, because at least three variables changed. Test the plugin upgrade under the same JDK/target whenever possible; then test the JDK migration separately. Bytecode target 21 will not run on Java 17.

### Exercise D — Release Artifacts

A reactor produces 10 JARs, 10 `sources.jar`, and 10 `javadoc.jar`. After a plugin upgrade, only 10 JARs remain; full `verify` PASSES.

**Answer:** do not approve if the release contract requires sources/Javadoc. Check the release profile and attach plugins; the current config's `verify` may not have activated those executions.

### Exercise E — Distinguishing Reproducibility

Baseline built twice (A1/A2) yields differing hashes, candidate built twice (B1/B2) yields matching hashes. A/B hashes differ.

**Answer:** the candidate likely fixed a source of nondeterminism, though you must compare entry-by-entry and check environments. **An A/B difference is not the test defining reproducibility**; that test is A1/A2 and B1/B2 under identical instructions. Use `outputTimestamp`, `artifact:compare`, and `diffoscope` to find the root cause.

## 22. Checklist Before Merging a Maven Plugin Upgrade PR

**Preparation**

- [ ] Record full before/after plugin GAV/version and affected goals.
- [ ] Check release notes/min Maven/JDK/plugin dependencies.
- [ ] Review parent/`pluginManagement`, CI active profiles, and repositories.
- [ ] Record commit SHA, working tree, versions, command, and environment.
- [ ] Save baseline JAR/report/log outside `target`.
- [ ] Change exactly one variable in the A/B experiment.

**Verification**

- [ ] Both runs have real Maven exit codes recorded.
- [ ] Goal/version in logs match what was tested.
- [ ] Unit/IT/coverage/analysis gates ran fully per policy.
- [ ] Test counts and failures/errors/skipped compared.
- [ ] Main and attached artifact inventory matches GAV/classifier/extension.
- [ ] SHA-256 computed from real bytes.
- [ ] Entries, manifest, embedded POM, and classes/resources compared.
- [ ] Public API and consumer smoke/integration tests run when needed.
- [ ] Differences have explanations and reviewer approval.
- [ ] Same-version reproducibility check run if required by release policy.

**Release**

- [ ] Target plugin version committed into POM; built without CLI overrides.
- [ ] Full Reactor/CI/staging profile run per scope.
- [ ] PR builds do not receive publish/signing secrets.
- [ ] Source/Javadoc/signatures/repository POM checked if applicable.
- [ ] Rollback/release immutability confirmed.
- [ ] No skip flags or suppressions hiding failures.

## 23. Summary

**Successful Maven plugin upgrade = verify the right plugin + verify the right build + verify the right artifact + verify the right consumer contract.**

~~~text
Record source/toolchain + plugin GAV
              │
              ▼
Build before upgrade, save artifacts
              │
              ▼
Change exactly one plugin version
              │
              ▼
Build after upgrade, save artifacts
              │
              ▼
Compare tests + hash + ZIP entries
              │
              ▼
Compare manifest + POM + class/resource + API
              │
              ▼
Verify same-version reproducibility
              │
              ▼
Commit new version, build without override
              │
              ▼
Full CI/staging + approval + rollback
~~~

Remember: **a different SHA only means different bytes**, not automatically a regression; **an identical SHA does not replace consumer tests**. A Maven JAR may embed the POM, so bumping a plugin in the source POM can itself change the JAR hash. `outputTimestamp` reduces noise and does not prove every plugin/tool produces reproducible output. Always keep before/after evidence and verify the actual version in Maven logs before declaring an upgrade safe.

## Official Documentation

- Apache Maven — Guide to Configuring Plug-ins: https://maven.apache.org/guides/mini/guide-configuring-plugins.html
- Maven — Introduction to the Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- Maven — POM Reference: https://maven.apache.org/pom.html
- JAR Plugin 3.3.0 — `jar:jar`: https://maven.apache.org/plugins-archives/maven-jar-plugin-3.3.0/jar-mojo.html
- JAR Plugin 3.4.2 — Plugin Info & Requirements: https://maven.apache.org/plugins-archives/maven-jar-plugin-3.4.2/plugin-info.html
- JAR Plugin — `jar:jar` parameters: https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html
- Maven Archiver — Embedded Maven Descriptor: https://maven.apache.org/components/shared-archives/maven-archiver-3.3.0/
- Maven — Configuring for Reproducible Builds: https://maven.apache.org/guides/mini/guide-reproducible-builds.html
- Maven Artifact Plugin `artifact:compare`: https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html
- Maven Artifact Plugin — Goals: https://maven.apache.org/plugins/maven-artifact-plugin/plugin-info.html
- Maven Help Plugin — Effective POM: https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html
- Maven Surefire — Test reports: https://maven.apache.org/surefire/maven-surefire-plugin/
- Maven — Multiple Modules: https://maven.apache.org/guides/mini/guide-multiple-modules.html
- GitHub Actions — Checkout: https://github.com/actions/checkout
- GitHub Actions — Setup Java: https://github.com/actions/setup-java
- GitHub Actions — Upload Artifact: https://github.com/actions/upload-artifact
