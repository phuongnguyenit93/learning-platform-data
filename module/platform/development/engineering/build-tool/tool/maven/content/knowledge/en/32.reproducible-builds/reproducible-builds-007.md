# Using Maven Artifact Plugin to Check and Compare Artifacts

Maven can produce a JAR that runs properly yet **fails to reproduce the exact same byte set** when rebuilt from the same source. A ZIP/JAR file with differing per-entry timestamps, file order, manifest, metadata, generated code sources, or build environments can yield different byte-for-byte results even when the application appears to behave identically. **Apache Maven Artifact Plugin** helps detect and investigate this by analyzing the *execution plan*, describing outputs, and **comparing the built artifact against a reference artifact**.

Under the **Reproducible Builds** topic, this lesson aims to answer three practical questions:

1. Does the current build plan use any plugin version or goal known to have reproducible build issues?
2. Which artifacts does a build actually produce, with what fingerprints and context?
3. Given **the same source, build instructions, and controlled environment**, does the output match the installed or published reference?

Key point: **`artifact:check-buildplan` is a configuration/risk check, not proof that bytes match; `artifact:compare` actually compares real outputs against a reference.** Comparing on a single machine is a useful first step, yet **does not replace an independent rebuild** on another machine/container and comparison against the official release.

This lesson uses **Maven 3.9.x, Java 17+, Maven Artifact Plugin 3.7.0**, a small Java library with JUnit 5, JAR Plugin, and Source Plugin supporting fixed timestamps. We will create a reference with `clean install`, rebuild with `clean verify` plus `artifact:compare`, read `.buildcompare`/`.buildinfo`, run a controlled mismatch test, analyze with `diffoscope` when needed, and add a CI gate. Docker is not required for local practice, though the final section covers independent verification in another environment.

## 1. Distinguishing Artifact Plugin from Similar-Sounding Tools

| Tool | Responsibility | Proves Byte-for-Byte Reproducibility? |
| --- | --- | --- |
| **Maven Artifact Plugin** (`maven-artifact-plugin`) | Checks build plan, describes build output, compares artifacts to reference, writes `.buildcompare` | **`compare`** directly verifies bytes/fingerprints within scope |
| Maven JAR Plugin | Packages `.class` and resources into a JAR; has options to stabilize archive metadata | Builds output only; does not compare against reference |
| Maven Source Plugin | Generates attached sources JAR | Does not compare across builds |
| Maven Install Plugin | Installs POM, main artifact, and attachments into local repository | Creates the **local reference** for this lab; does not verify bytes |
| Maven Deploy Plugin | Uploads artifacts to a shared repository | Publishes artifacts; not a reproducibility checker |
| Maven Dependency Plugin | Inspects/copies/analyzes dependencies | Not a tool to compare all build outputs |
| Maven Enforcer Plugin | Enforces JDK/Maven/dependency version rules | Complementary; does not replace `compare` |
| `sha256sum` / `Get-FileHash` | Computes digest of a specific file | Can compare bytes of one file, but lacks Maven-aware scope/reference/workflow |
| `diffoscope` | Deep comparison of two archives/files | Explains **why** they differ; does not build Maven references |

Do not confuse Artifact Plugin with `mvn dependency:tree` or `jar tf`. A program with identical dependencies can still produce byte-different JARs due to timestamps or generated files.

### 1.1. What Is a Reproducible Build?

A build is called **reproducible** when, given the same source, build instructions, and **defined inputs/environment**, independent parties can recreate artifacts whose **contents are byte-for-byte identical to the reference**. Distinguish among:

- **Functional equivalence:** the program runs and returns similar results.
- **Deterministic build on one machine:** the same environment produces identical bytes across runs.
- **Independent reproducible build:** another system/party, using published inputs and a compatible setup, recreates bytes matching the release.
- **Verified provenance:** adds proof of source, builder, and signing/attestation policy; matching bytes help, yet **do not themselves prove** the source is safe or the build wasn't compromised.

For example, two JARs both print `net=200` yet one has different ZIP entry timestamps, so their SHA-256 hashes differ. Checking Java stdout does not replace archive comparison.

### 1.2. Scope of a Compare Run

Artifact Plugin cares about **output files Maven identifies as artifacts**, such as the main JAR/POM and **attached artifacts**. It does not automatically check every log, temp file, or arbitrary file in `target/`. Therefore:

- Know which POM, modules, and classifiers were built/attached.
- Do not assume skipping a file means "that file matches".
- When skip/ignore rules exist, audit whether policy accidentally excludes critical outputs.
- In multi-module releases, compare all expected modules/variants, not only the last module or a `-pl` subset.

## 2. Main Goals of Maven Artifact Plugin 3.7.0

| Goal | Purpose | When to Use? |
| --- | --- | --- |
| `artifact:check-buildplan` | Checks the execution plan against a database of plugins/goals with known reproducibility issues | Before investing in byte comparisons; as a build policy check |
| `artifact:compare` | Compares current package/build outputs against an installed or remote reference; writes `.buildcompare` | The **most important** goal to verify a rebuild |
| `artifact:describe-build-output` | Describes artifacts produced by the current build; currently **experimental** | Investigating build output scope; typically called at reactor root **after** build |
| `artifact:buildinfo` | Writes `.buildinfo` in a format for build info and fingerprints | **Deprecated in current versions**; prefer `describe-build-output`/`compare` for new workflows |
| `artifact:reproducible-central` | Generates a **report** from Reproducible Central status data for the project/dependencies | Observing external status; **not re-verifying on the current machine** |
| `artifact:help` | Displays plugin/goal parameters | Looking up user properties and defaults |

**Version note:** Goals and parameters below are based on official Maven Artifact Plugin **3.7.0** documentation. Always pin the plugin version in the POM or invoke fully-qualified coordinates; avoid unversioned prefix calls in undefined environments.

### 2.1. `artifact:check-buildplan`

This goal inspects the planned *Maven execution plan* and detects plugin/goal versions with **documented reproducibility issues**. Example:

```bash
mvn -B org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan
```

Per goal parameters, `check.buildplan.tasks` defaults to `deploy` (evaluating the plan for that lifecycle scope). You can specify tasks/phases when policy requires a smaller plan; do not confuse "checking the `deploy` plan" with "actually deploying".

Notable parameters:

- `check.failOnNonReproducible`: defaults to **true**; can fail the build when the plan contains a plugin with known issues.
- `check.buildplan.tasks`: specifies tasks used to compute the plan.
- `diagnose`: requests additional `outputTimestamp` diagnostic info.
- `check.plugin-issues`: supplies an alternate plugin issues catalog file—only when an organization intentionally manages this policy.

**Limitation:** finding no issues in the known plugin issues list **does not prove** the output is reproducible. A custom generator can still write timestamps, usernames, or UUIDs into a resource even when the plugin version is on the compatible list.

### 2.2. `artifact:describe-build-output`

This is an **experimental** goal designed to describe build outputs. Per documentation, it is an **aggregator** goal, suited for CLI invocation at the reactor root **after the build completes**, rather than bound to a phase where the reactor might run it at the root before child modules create outputs.

Single-module example:

```bash
mvn -B clean verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:describe-build-output
```

In multi-module projects, check build logs/output files to see which modules/artifacts it listed. Do not rely on a single unconfirmed filename or location from examples, as behavior/output format may evolve while experimental.

### 2.3. `artifact:compare`

The `compare` goal takes **current build outputs** and compares them against a reference:

- **Local repository** reference: e.g., the project previously ran `mvn clean install`.
- **Remote repository** reference: e.g., `central` or an accessible staging repository with the same GAV.
- When a reference `.buildinfo` exists, the plugin can use it; otherwise, it can derive info from downloaded reference artifacts.
- On differences, logs and `.buildcompare` describe errors/diffs, helping narrow down files for deep comparison.

Core command sequence:

```bash
mvn -B clean install
mvn -B clean verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

**The second command has NO `install`**, because reinstalling before `compare` would overwrite the local reference we want to compare against. Per official Maven docs, this is the baseline test to catch unstable ZIP timestamps/build outputs. Whenever possible, use a clean source directory and the exact same commit for both builds.

Key parameters:

| Parameter / User Property | Default | Meaning |
| --- | --- | --- |
| `compare.fail` | `true` | Fails Maven when differences are detected. Set `false` only for investigation, not release gates |
| `reference.repo` | `central` | Reference repository; may be a repo ID, URL, or `id::url` |
| `compare.aggregate.only` | `false` | Compare only aggregate at end of reactor or per module as well |
| `buildinfo.ignoreJavadoc` | `true` | Excludes Javadoc attached artifacts from buildinfo by default; reconsider if release requires Javadoc verification |
| `buildinfo.ignore` | empty list | Glob to ignore certain artifacts; risks masking missing/differing files |
| `buildinfo.skipModules` | empty list | Skips entire modules matching glob where policy permits |
| `buildinfo.detect.skip` | `true` | Auto-detects modules configured to skip install/deploy to avoid fingerprinting them |
| `diagnose` | `false` | Diagnoses the effective `project.build.outputTimestamp` value |

Per documentation, `artifact:compare` is **not marked thread-safe**; run sequentially during reproducibility checks, especially in multi-module reactors. Do not add `mvn -T` by default to `compare` commands.

## 3. Input Conditions That Keep Artifacts Stable

Do not expect Artifact Plugin to "fix" differing files. It **detects differences**, while producing stable artifacts belongs to the configuration of the plugins building them.

### 3.1. `project.build.outputTimestamp`

Add the property to the POM:

```xml
<properties>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

Supporting Maven archive plugins use this property to set a **fixed timestamp for ZIP/JAR entries** instead of writing the current wall-clock time into the archive. Per Maven guidance, this is one of the foundations of reproducible builds, especially on Maven 3.9.x.

Do not replace this timestamp with the current time on every build. To tie it to a commit, use a **fixed commit timestamp retrieved deterministically** in the release process, ensuring every rebuilder uses that exact same value. The property is part of the **build instructions**; changing it between two builds creates different inputs.

### 3.2. Pinning Plugin and Dependency Versions

Reproducibility can be broken by:

- Unlocked `LATEST`/`RELEASE`, version ranges, and dynamic `SNAPSHOT`s.
- Unpinned plugin versions, causing later builds to resolve differently.
- Annotation processors/plugins fetching changing code-generator versions.
- Different JDK major versions producing different bytecode even with `--release 17` in some cases.
- Build extensions/toolchains or Maven repositories returning different artifacts over time.
- Different active profiles or environment variables altering output.
- Code/resources generated using wall clock, hostname, username, or random UUIDs.
- Platform text newlines (`CRLF` vs. `LF`), locale, and timezone affecting files.
- Generated manifest/build metadata automatically inserting `Build-Time` or absolute paths.

Use Maven Wrapper, fixed Java toolchains/CI images, dependency lock/policies, and documented full command lines so rebuild environments can reproduce identical inputs. **Having `outputTimestamp` is not enough** if another plugin still embeds variable data.

## 4. Java 17 Practice Project with Two Artifacts

We build a small library containing a **main JAR** and a **source JAR**. No database, server, or Docker is needed; runtime uses only the JDK. JUnit tests ensure the build is not an "empty" example.

Structure:

```text
artifact-compare-lab/
├── pom.xml
└── src/
    ├── main/java/vn/example/repro/
    │   ├── PriceEngine.java
    │   └── Main.java
    └── test/java/vn/example/repro/
        └── PriceEngineTest.java
```

Goals:

1. `mvn clean verify` builds `artifact-compare-lab-1.0.0.jar` and `artifact-compare-lab-1.0.0-sources.jar`.
2. `mvn clean install` creates the **local reference** for both.
3. Rebuild with the same source/instructions using `clean verify` followed by `artifact:compare`.
4. Read `.buildcompare` and build logs, not merely the `BUILD SUCCESS` line.
5. Run the Java app; deterministic stdout is `net=200`.
6. Introduce an intentional input change to prove the tool **detects divergence**, then restore source/property.

### 4.1. Complete POM

File `artifact-compare-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>artifact-compare-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
        <junit.jupiter.version>5.11.0</junit.jupiter.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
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
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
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
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
                <executions>
                    <execution>
                        <id>attach-main-sources</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>jar-no-fork</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.2.0</version>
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

**Explanation:**

- `packaging=jar` binds `jar:jar` by default to `package`, building the main JAR.
- Compiler Plugin fixes Java target release 17; output still depends on actual JDK/toolchain, so record the JDK version used.
- `project.build.outputTimestamp` fixes archive entry timestamps for supporting plugins.
- Source Plugin `jar-no-fork` runs at `verify`, producing an **attached `sources` JAR** without forking the lifecycle or requiring manual commands.
- Maven Install Plugin at `install` installs POM/main/sources into the local repository. Compare **does not reinstall** before evaluating the reference.
- Maven Artifact Plugin is version-pinned with **no automatic execution**; we invoke `compare` and `check-buildplan` explicitly. This prevents `compare` from running prematurely before outputs/references exist.
- JUnit is a test-scoped dependency and does not enter Main's runtime classpath. Plugin versions are pinned for easier reproducibility.

### 4.2. `PriceEngine.java` — Testable Algorithm

File `src/main/java/vn/example/repro/PriceEngine.java`:

```java
package vn.example.repro;

/**
 * Computes discounted totals using integer arithmetic.
 */
public final class PriceEngine {
    private PriceEngine() {
    }

    /**
     * Returns the price after applying a discount percentage.
     *
     * @param price nonnegative price in integer units
     * @param discountPercent number from 0 through 100
     * @return discounted price, rounded down
     * @throws IllegalArgumentException for invalid inputs
     */
    public static int net(int price, int discountPercent) {
        if (price < 0 || discountPercent < 0 || discountPercent > 100) {
            throw new IllegalArgumentException("invalid price or discount");
        }
        return (int) ((long) price * (100 - discountPercent) / 100);
    }
}
```

Uses `long` in multiplication to avoid premature `int` overflow, then casts back to `int`. Since `price` is in `0..Integer.MAX_VALUE` and `discountPercent` is `0..100`, the result stays within `0..Integer.MAX_VALUE`; the cast is safe here. No randomness/time/current user appears in the calculation data.

### 4.3. `Main.java` — Exact Stdout

File `src/main/java/vn/example/repro/Main.java`:

```java
package vn.example.repro;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("net=" + PriceEngine.net(250, 20));
    }
}
```

After building:

```bash
java -cp target/artifact-compare-lab-1.0.0.jar vn.example.repro.Main
```

**Sole stdout from Java main:**

```text
net=200
```

This is a **plain JAR** without `Main-Class` in the manifest, so invoke `java -cp ... FQCN` rather than `java -jar`. The compare test does not depend on whether you run main before or after packaging.

### 4.4. `PriceEngineTest.java` — Real Unit Tests

File `src/test/java/vn/example/repro/PriceEngineTest.java`:

```java
package vn.example.repro;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceEngineTest {

    @Test
    void appliesTwentyPercentDiscount() {
        assertEquals(200, PriceEngine.net(250, 20));
    }

    @Test
    void roundsDownFractionalResult() {
        assertEquals(84, PriceEngine.net(99, 15));
    }

    @Test
    void rejectsInvalidPrice() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PriceEngine.net(-5, 20)
        );
    }

    @Test
    void rejectsInvalidPercentage() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PriceEngine.net(100, 101)
        );
    }

    @Test
    void acceptsOneHundredPercentDiscount() {
        assertEquals(0, PriceEngine.net(1000, 100));
    }
}
```

There are **5 test methods**. In Maven Surefire, the `*Test` pattern runs this class during `test`. Assertions check results, rounding, and invalid inputs; dedicated tests would still be needed if bringing this algorithm into production business logic.

## 5. Running the First Build and Creating the Reference

In `artifact-compare-lab`, ensure JDK 17+ and Maven 3.9.x:

```bash
java -version
mvn --version
mvn -B clean install
```

Expected behaviors:

1. Maven compiles two production Java classes and one test class.
2. Surefire runs 5 unit tests.
3. JAR Plugin creates `target/artifact-compare-lab-1.0.0.jar`.
4. Source Plugin bound to `verify` creates `target/artifact-compare-lab-1.0.0-sources.jar`.
5. Install Plugin installs the main JAR, sources JAR, and POM into the local repository, establishing the **reference** for comparison.
6. The Maven log ends with `BUILD SUCCESS` if tests, plugin resolution, and tooling are valid.

Default Maven local repository structure:

```text
~/.m2/repository/vn/example/artifact-compare-lab/1.0.0/
├── artifact-compare-lab-1.0.0.pom
├── artifact-compare-lab-1.0.0.jar
└── artifact-compare-lab-1.0.0-sources.jar
```

Other metadata/resolver marker files may exist. If the machine uses a custom `localRepository` in `settings.xml` or `-Dmaven.repo.local`, reference **that exact actual directory**. Do not delete/overwrite a reference used for release auditing.

### 5.1. Inspecting Generated JARs

```bash
jar tf target/artifact-compare-lab-1.0.0.jar
jar tf target/artifact-compare-lab-1.0.0-sources.jar
```

Main JAR should contain:

```text
vn/example/repro/Main.class
vn/example/repro/PriceEngine.class
```

Sources JAR should contain:

```text
vn/example/repro/Main.java
vn/example/repro/PriceEngine.java
```

Additional `META-INF`/manifest/POM descriptor files may exist. **These are the required entries to look for**, not the complete `jar tf` output. File existence does not prove matching fingerprints; run `compare`.

### 5.2. Computing Manual SHA-256 for Observation

On Linux/macOS:

```bash
sha256sum target/artifact-compare-lab-1.0.0.jar
sha256sum target/artifact-compare-lab-1.0.0-sources.jar
```

On PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 "target\artifact-compare-lab-1.0.0.jar"
Get-FileHash -Algorithm SHA256 "target\artifact-compare-lab-1.0.0-sources.jar"
```

No fixed digest is provided in the text, because it must be computed from actual build bytes; **never fabricate hashes**. Hash checks confirm identical bytes of a single file, while `compare` provides a Maven-aware workflow to resolve artifact families/references and report differences.

## 6. Rebuilding and Comparing Against the Installed Reference

After the **first** `clean install`, keep source/POM unchanged and run:

```bash
mvn -B clean verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

Or on Windows PowerShell on one line:

```powershell
mvn.cmd -B clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

Because `verify` runs before the `compare` goal, current build outputs already exist when the plugin collects fingerprints. The plugin looks up the installed reference in the local repository and/or appropriate remote repo, then reports the conclusion. With identical source/POM, same JDK/toolchain, and archive plugins supporting `outputTimestamp`, the sample project **is expected to pass `compare`**.

**Order must be right:**

```text
Run 1: clean install
  => reference R1 in local repository

Run 2: clean verify + artifact:compare
  => current build B2 compared against R1
  => DO NOT install B2 before comparing, avoiding overwriting R1
```

If `compare` tries to download the reference from `central` instead of local, or cannot find the GAV, check logs and repository settings. Do not claim "byte mismatch" when the plugin actually hit a **missing reference/401/403/404/timeout** error.

### 6.1. Reading `.buildcompare` Output

Maven docs describe `artifact:compare` generating a `.buildcompare` file recording summaries and diffs. For `artifact-compare-lab`, build logs typically reference a file like:

```text
target/artifact-compare-lab-1.0.0.buildcompare
```

The plugin may also create a `.buildinfo` file and a directory holding **downloaded reference artifacts**, depending on goal/version. In multi-module builds, an aggregate `.buildcompare` may appear at the root or final module. **Always read the actual path from the Maven log** rather than relying strictly on example names/locations.

File/log contents may describe:

- Which artifacts have matching fingerprints.
- Which artifacts differ in size or digest.
- Build metadata (JDK/OS/`outputTimestamp`) to help narrow down issues.
- Paths to current and reference artifacts for running `diffoscope`.
- Summary of how many files matched/differed within the selected scope.

No fixed "matched file count" is written here because the plugin can count POMs, sources, and attached outputs, and some entries depend on config. **`BUILD SUCCESS` + summary showing no differences** is the expectation, not a log executed inside this document.

### 6.2. `compare.fail` Turns the Build Red on Divergence

In version 3.7.0, `compare.fail` defaults to `true`. When an artifact mismatch is detected, the Maven invocation fails per goal rules. This is a useful property for a CI release gate.

You can temporarily use:

```bash
mvn -B clean verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare \
  -Dcompare.fail=false
```

only to collect logs/`.buildcompare` while investigating, **never use `compare.fail=false` on a release-gating job**, as the workflow can turn green even when bytes differ. Transport/reference resolution errors must also never be classified as PASS.

## 7. Negative Test: Verifying the Tool Detects Output Differences

After creating reference R1, intentionally modify a **build input** to confirm `compare` actually flags mismatches.

The least intrusive way without touching Java code is changing the property in a test edit:

```xml
<project.build.outputTimestamp>2024-02-02T00:00:00Z</project.build.outputTimestamp>
```

then rerun **`clean verify` + `compare`** **without running `install`**. Because ZIP entry/POM timestamps are a modified input, artifact bytes are expected to differ and `compare` should report a mismatch. Afterward, **restore** the original `2024-01-01T00:00:00Z` property and rerun `compare`.

**Distinguish what the result means:** this is only a *negative control* proving the comparison mechanism detects differences. It **does not prove** the original build is non-reproducible, because you **changed the build instructions**. A real reproducibility test must keep source, build instructions, and specified inputs identical.

Alternatively, you could alter a string literal in `Main.java` and rebuild to produce a different JAR, though that **changes the source**, so it likewise only tests the detector rather than measuring reproducibility on identical inputs.

### 7.1. Mismatch Due to Code or Metadata?

Common causes:

| Symptom | Likely Cause |
| --- | --- |
| JAR digest differs, class files match | ZIP entry timestamps/order, manifest, `pom.properties`, extra resources |
| `Main.class` differs | Different JDK/compiler/options, different generated source, source actually changed |
| Reference `pom.xml` differs | Build altered POM, release plugin rewrote version, CI-friendly resolution |
| Sources JAR differs | Newline/encoding/file ordering, source filtering, generated source paths |
| Classifier `javadoc` differs | Javadoc timestamps/toolchain/locale/doclint; plugin may ignore Javadoc by default |
| Diff only in build metadata | Build time, username, hostname, path, Git dirty flag, random seed |
| `compare` cannot find artifact | GAV/classifier/repository/auth mismatch, not installed/deployed yet |
| Current has only JAR, reference has sources | Different Source Plugin execution/profile/skip, **scope already differs** |

When mismatches involve sources/Javadoc/JARs, inspect **effective POM and plugin versions** first; do not assume the Java algorithm is wrong.

## 8. Detailed Analysis with `diffoscope`, `jar tf`, and `unzip`

Artifact Plugin points out which file differs; `diffoscope` (if installed) shows where bytes/metadata differ. For example, if plugin logs report paths to the reference and current main JAR:

```bash
diffoscope \
  target/reference/artifact-compare-lab-1.0.0.jar \
  target/artifact-compare-lab-1.0.0.jar
```

**Path `target/reference/...` here is illustrative**, used only if the plugin actually saved the reference at that path. If the reference sits in the local repo:

```bash
diffoscope \
  "$HOME/.m2/repository/vn/example/artifact-compare-lab/1.0.0/artifact-compare-lab-1.0.0.jar" \
  target/artifact-compare-lab-1.0.0.jar
```

The command requires `diffoscope` installed separately; Maven Artifact Plugin **does not install `diffoscope`**. Exit codes/report formats depend on the tool, though it typically reveals differences in ZIP metadata, manifests, generated classes, source line endings, or resources.

Without `diffoscope`, you can still check:

```bash
jar tf target/artifact-compare-lab-1.0.0.jar
unzip -l target/artifact-compare-lab-1.0.0.jar
unzip -p target/artifact-compare-lab-1.0.0.jar META-INF/MANIFEST.MF
```

`unzip` is an OS utility that must be available or installed; `jar` comes with the JDK. On PowerShell, use `Get-FileHash` or `tar -tf` if the environment supports reading ZIP/JAR files.

**Do not confuse entry display order with class content.** Digests can differ due to ZIP header/timestamp bytes even when unpacked Java bytecode matches; byte-for-byte reproducibility still considers them different.

## 9. Reference from a Remote Repository

Once a library is published, testing a rebuild against a remote reference is more meaningful than comparing two builds on the same machine.

Example when a package GAV is already on Maven Central:

```bash
mvn -B clean verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare \
  -Dreference.repo=central
```

**Meaningful only if that exact release version/GAV actually exists on Central.** Demo project `vn.example:artifact-compare-lab:1.0.0` **does not exist publicly as a valid library release**. Use the local reference for it; do not expect Central to serve illustrative coordinates.

For private staging repos, the plugin accepts `reference.repo` as a repository ID, URL, or `id::url`. Conceptual example:

```bash
mvn -B clean verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare \
  -Dreference.repo=staging::https://repo.example.org/repository/release-candidates/
```

The hostname is a placeholder in an **illustrative config**, not a real endpoint. For authenticated repositories, configure Maven `settings.xml` with a matching `server.id` and credentials from CI secrets. Never hardcode tokens on the command line where logs/process lists can expose them.

### 9.1. What Must Be Recorded About the Reference

A trustworthy comparison should record:

- Coordinates `groupId:artifactId:version` and extension/classifier.
- Repository ID/URL or local reference path.
- Hashes of reference and current artifacts, at least for the main JAR and policy-mandated attachments.
- Built source commit/tag and Git clean/dirty state.
- Maven, JDK vendor/major, plugin versions, and OS/locale/TZ where influential.
- Build command, profiles, environment inputs, and timestamp property.
- `.buildcompare` output and CI job ID/data retained for audit.

If a reference in the local repository could be overwritten by a new `install`, it is **no longer an immutable reference**. For independent release checks, use an immutable staging repository, checksums, and access control.

## 10. Integrating Checks into CI

A pipeline can include two job types:

**A. Same-environment repeatability check** (fast feedback):

```text
checkout immutable commit
  -> pin JDK + Maven + plugin versions
  -> mvn -B clean install
  -> mvn -B clean verify artifact:compare
  -> archive .buildcompare / build logs
```

With real commands, use the FQ goal:

```bash
mvn -B clean install
mvn -B clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

This is a basic local repo test. The CI job must start with a clean workspace, must not use `mvn -fn`, and must not set `compare.fail=false`. **The local reference may not be independent**, so do not advertise this job as third-party verification.

**B. Independent rebuild against a release reference** (stricter):

```text
release artifact published to immutable repository
  -> independent machine/container/runner checks out same source tag
  -> pin JDK/Maven/build inputs per release instructions
  -> mvn -B clean verify
  -> artifact:compare -Dreference.repo=<staging-or-central>
  -> store diff/buildcompare + attest verifier identity
  -> PASS only when required artifacts match and reference resolved
```

Maven dependency/plugin inputs must be stably defined; avoid SNAPSHOTs/versions changing between setups. Separating publisher and verifier permissions increases supply-chain audit confidence.

### 10.1. Artifact Comparison Does Not Replace Other Quality Gates

| Gate | What It Checks |
| --- | --- |
| Unit/integration tests | Functionality and assertions |
| Static analysis/SCA | Code quality/vulnerabilities per tool |
| License/secret scan | Policy compliance and sensitive data |
| Maven Artifact Plugin `compare` | Build output matches reference in bytes/fingerprints |
| Signatures/checksums/attestation | Provenance/integrity/signer per mechanism |
| Deploy approval | Authorized repo/namespace/version for release |

A JAR can be reproducible **yet contain security flaws**. Conversely, a functionally correct program may still be non-reproducible. Multiple complementary quality gates are needed rather than a single `BUILD SUCCESS` line.

### 10.2. Preserve `.buildcompare` Even When CI Fails

Because `compare.fail=true` turns the job red, CI should collect logs and `target/**/*.buildcompare` using the platform's `always/finally` mechanism. In multi-module builds, glob patterns must fit the shell/CI artifact collector; do not assume every module puts files at the same path.

If no reference exists, a resolution failure is not a **measured artifact mismatch**. CI must classify network/credential/401/403/404 repository errors separately and fail the gate rather than treating them as passes.

## 11. Multi-Module Reactors and Aggregator Behavior

Consider the structure:

```text
reactor-root/
├── pom.xml              # packaging pom, <modules>
├── core/pom.xml         # JAR
├── api/pom.xml          # JAR, depends on core
└── reports/pom.xml      # packaging pom, project-dependent
```

Reactor build order is governed by the dependency graph; root `<modules>` is aggregation, not producing one combined output file. Each child has its own `target` and Maven coordinates.

For Maven Artifact Plugin:

- `compare` can compare per module and generate an **aggregate result**; parameter `compare.aggregate.only` determines whether to evaluate only at the end or per module as well.
- `describe-build-output` is an experimental aggregator goal; docs advise invoking it at the reactor root **after build** from the CLI, not binding it early to a phase before child modules emit outputs.
- `artifact:buildinfo` in earlier versions aggregated `.buildinfo` at the last module; now deprecated, do not build new workflows solely around it.
- `buildinfo.detect.skip` (default `true`) finds modules configured to skip install/deploy to avoid unnecessary fingerprints, though `buildinfo.skipModules` may be needed if auto-detection misses something.
- `buildinfo.ignore` matches patterns against `groupId/filename`; `buildinfo.ignoreJavadoc` defaults to `true`, so if releases require bit-identical Javadoc, adjust policy and verify actual outputs.
- Avoid `mvn -T` for `compare` if the plugin is not thread-safe, unless verified for your specific version. Parallel builds can run in another job, while the comparison stage should execute safely.

### 11.1. Wrong Scope Can Produce a False Green Result

Example:

```bash
mvn -pl :core -am verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

This command selects only `core` and its reactor dependencies, **not** necessarily `api` or all release modules. If the goal reports a match in that scope, the accurate conclusion is "selected modules match", not "full reactor release matches".

If a project has multiple classifiers (`sources`/`javadoc`/`tests`), ensure attachments are produced in the exact same phase/profile as the reference; by default the plugin can ignore Javadoc, so do not infer from `compare` PASS that **every** attached file matches. A release manifest/list of expected artifacts helps avoid missing items.

## 12. How Do `.buildinfo` and `.buildcompare` Differ?

**`.buildinfo`** describes metadata and fingerprints of build outputs; depending on version it can contain OS/JDK/reproducibility context and checksums/files. Version 3.7.0 docs mark the `buildinfo` goal **deprecated** as an internal format, recommending `describe-build-output` or `compare`. `compare` may still generate/consume buildinfo **internally**; deprecated here means not building new workflows relying on that standalone goal, **not that all `.buildinfo` files are useless**.

**`.buildcompare`** records the comparison result between current and reference, such as matched/different summaries and paths to investigate. This file is useful for CI artifact retention and release reviews.

**`.jar`/`.pom`/`-sources.jar`** are the actual artifacts published/byte-checked in the example. Do not put `.buildcompare` onto the compile classpath, and do not treat it as a replacement for SHA-256/signatures/attestations.

### 12.1. `buildinfo.reproducible` and Ignore Options

Enabling `buildinfo.reproducible` can omit granular environment metadata (e.g., generic OS, JVM major) inside buildinfo. **This does not automatically make binary artifacts reproducible**; it only changes how metadata is represented.

`buildinfo.ignoreJavadoc=true` is default for practical reasons since Javadoc HTML can vary across environments, yet the side effect is **narrowing the comparison's claim below the entire release bundle**. If policy mandates bit-identical docs, review plugin help and explicitly enable Javadoc checking:

```bash
mvn -B clean verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare \
  -Dbuildinfo.ignoreJavadoc=false
```

Use this command only when the reference actually contains the Javadoc classifier and plugin versions/workflows generate docs consistently. Never enable it and ignore errors, or leave `ignore=true` and claim everything was checked.

## 13. Common Errors and Root Cause Identification

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `compare` cannot find reference | Not `install`ed yet, wrong GAV, repo URL/credentials error | Install local reference or configure remote properly |
| Reference overwritten before compare | Ran `clean install compare` on second run | Separate prior `install` from `clean verify compare` |
| ZIP/JAR differs on rebuild | Unpinned ZIP entry timestamps | Set `project.build.outputTimestamp`; upgrade JAR/Source plugins |
| Same JAR logic yet different digest | Manifest, resource filtering, file order, generated metadata | Use `diffoscope`/`unzip`, inspect archive entries |
| Class files differ | JDK/toolchain/compiler flags or generated Java changed | Pin JDK major/vendor, Compiler Plugin, and sources |
| `pom.xml` artifact differs | CI-friendly version, release plugin/POM rewrite, changed build instructions | Compare published POM vs. current POM; check release process |
| `check-buildplan` PASS yet `compare` FAIL | No known-issue plugin, yet a generator/env is nondeterministic | Inspect `.buildcompare`/`diffoscope` and fix cause |
| `compare` PASS when Javadoc missing | Default `buildinfo.ignoreJavadoc=true` | Check `ignoreJavadoc` policy and expected artifact inventory |
| Compare report shows one module only | `-pl` selected subset, `skipModules`/`ignore` rules | Check scope against release manifest |
| `compare` PASS on one machine, fails on another | Username/path/locale/JDK/OS newlines or dependency diffs | Independent rebuild, pin inputs, normalize metadata |
| `compare.fail=false` keeps CI green | Diagnostic flag, not a release gate | Remove flag, use default `true` |
| Plugin prefix `artifact:compare` picks odd version | Maven Artifact Plugin unpinned | Use FQ goal version 3.7.0 |
| `.buildcompare` not at expected path | Multi-module aggregate output/layout differs | Read plugin log and check each `target` |
| `compare` plugin fails on parallel reactor | Goal not thread-safe | Remove `-T` or isolate sequential stage |
| Sources JAR missing from compare | Source Plugin unattached/skipped in profile | Bind `jar-no-fork` before `verify`; check installed reference |
| Release 1.0.0 reference is a different snapshot | Repo metadata resolved another build | Verify exact GAV/version, pin dependencies/plugins |
| `compare` FAIL after source/JDK change | Inputs changed, not nondeterminism on identical inputs | Restore inputs before testing real reproducibility |
| File hashes equal yet tests fail | Byte-identical JAR does not address correctness | Keep separate test/quality gates |

### 13.1. Sequential Investigation Workflow

1. Print `java -version`, `mvn --version`, and active Maven profiles.
2. Check Git commit/dirty state and POM `project.build.outputTimestamp`.
3. Run `artifact:check-buildplan` and review warnings about plugin versions/goals.
4. Create a reference from the defined source/tag via `mvn -B clean install`.
5. Run `mvn -B clean verify ...:compare` **without reinstalling** before the goal.
6. Read the compare log, distinguishing missing references from byte mismatches.
7. Open `.buildcompare` and the current/reference filenames listed in the log.
8. Use SHA-256, `jar tf`, `unzip -l`, and `diffoscope` to pinpoint differing bytes/metadata.
9. Fix plugin versions, timestamps, resource filtering, generated code, line endings, or toolchains per root cause.
10. Rerun with identical source and locked environment; then perform an **independent rebuild**.
11. Save reports/build environment provenance along with commit, reference repository, and CI job ID.
12. Keep `compare.fail=true` on the release gate and never ignore failed/missing artifacts.

## 14. Illustrative Scenario: Two JARs with Identical Classes Yet Different Hashes

Suppose both builds generate byte-identical `Main.class` and `PriceEngine.class`, yet one JAR has ZIP entry timestamp `2026-11-10` and the other `2026-11-11`. Then:

```text
Same Java classes and application behavior
              |
              v
Different ZIP metadata bytes
              |
              v
Different JAR SHA-256
              |
              v
artifact:compare -> mismatch (if artifact is in scope)
```

This is a **hypothetical scenario**, not an actual log from the sample project. Setting a fixed `project.build.outputTimestamp` eliminates one source of unstable timestamps, though if a plugin inserts build time into the manifest or a generated resource, outputs will still differ.

Similarly, two builds whose JARs match bytes on the same machine while embedding an absolute path containing a username fixed on that machine will **both match locally**; a verifier machine with a different username will diverge. That is why an independent rebuild is required, not only a local compare.

## 15. Self-Practice Questions and Answers

**Q1.** If `artifact:check-buildplan` reports no errors, does that prove all artifacts are reproducible?

**A:** No. The goal checks the execution plan against known plugin issues; you must actually rebuild and run `artifact:compare`.

**Q2.** Why is the right two-command sequence `clean install` followed by `clean verify artifact:compare`?

**A:** The first installs the reference; the second builds only the current output and compares. Installing a second time before comparing would overwrite the local reference.

**Q3.** What is `project.build.outputTimestamp` used for?

**A:** Helps supporting archive plugins set stable ZIP/JAR entry timestamps instead of writing current wall-clock time into build outputs.

**Q4.** Is `artifact:buildinfo` still recommended as the primary goal in 3.7.0?

**A:** No. The goal is marked deprecated/internal; prefer `describe-build-output` or `compare`.

**Q5.** When `compare.fail=false`, does a green pipeline prove artifacts match?

**A:** No. The flag lets the workflow continue even when differences are detected, so read the results and never use it as a release gate.

**Q6.** Why doesn't `compare` automatically inspect every file in `target/`?

**A:** Scope is based on Maven artifact outputs/attachments and ignore/skip configs; unattached temporary files are not automatically included.

**Q7.** Why are two passing local comparisons insufficient to verify independent reproducibility?

**A:** Both runs may share username/path/locale/JDK differing from a verifier's system; an independent environment and immutable published reference are required.

**Q8.** If the Javadoc classifier is unchecked by default, which parameter should you look at?

**A:** `buildinfo.ignoreJavadoc`; defaults to `true` in the described Maven Artifact Plugin version.

**Q9.** If source is changed between reference and current, does a `compare` FAIL prove the build is non-deterministic?

**A:** No, because inputs changed. It only proves the tool detects differing outputs. Reproducibility requires identical source/build instructions/inputs.

**Q10.** How does `compare` differ from `diffoscope`?

**A:** `compare` determines match/mismatch between Maven artifact families and a reference; `diffoscope` helps explain which metadata/entries/bytes differ.

**Q11.** When running `-pl :core`, can you claim the entire reactor release is reproducible?

**A:** No. Only the selected modules and artifacts in that scope were compared.

**Q12.** How do you distinguish a `compare` FAIL due to an unreachable repo from an artifact mismatch?

**A:** Check logs/HTTP/credentials/GAV; only call it a mismatch once the reference was fetched and outputs compared. Both should fail CI, though their root causes differ.

## 16. Acceptance Checklist

- [ ] Identify immutable GAV/commit/reference repository and expected artifact inventory.
- [ ] Pin Maven/JDK and plugin/dependency versions; avoid volatile SNAPSHOTs/ranges outside policy.
- [ ] Configure stable `project.build.outputTimestamp` and verify archive plugins support it.
- [ ] Run `artifact:check-buildplan` and resolve known reproducibility issues.
- [ ] Build `clean install` once to create the local reference (or use a remote release reference).
- [ ] Rebuild identical inputs with `clean verify` followed by `artifact:compare`, **without overwriting the reference**.
- [ ] Inspect `.buildcompare`/logs to know which output files matched/mismatched.
- [ ] On differences, use `diffoscope`/manifest/ZIP timestamps/class files to isolate the cause.
- [ ] Do not confuse testing the detector (by changing source/timestamp) with a true reproducibility test.
- [ ] Audit `ignoreJavadoc`, `skipModules`, `ignore`, and required classifier files per release policy.
- [ ] In reactors, compare the full module scope and avoid non-thread-safe parallel `compare`.
- [ ] CI archives reports even on failure and keeps `compare.fail=true` in the quality gate.
- [ ] Run an independent rebuild from the source tag against the published immutable reference for supply-chain assurance.
- [ ] Maintain separate test/security/attestation gates; a byte-for-byte match does not mean software is secure.

## 17. Official Documentation

- [Apache Maven Artifact Plugin — Introduction / Goals](https://maven.apache.org/plugins/maven-artifact-plugin/plugin-info.html)
- [Artifact Plugin — Usage](https://maven.apache.org/plugins/maven-artifact-plugin/usage.html)
- [Artifact Plugin — compare goal](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html)
- [Artifact Plugin — check-buildplan goal](https://maven.apache.org/plugins/maven-artifact-plugin/check-buildplan-mojo.html)
- [Artifact Plugin — describe-build-output goal](https://maven.apache.org/plugins/maven-artifact-plugin/describe-build-output-mojo.html)
- [Artifact Plugin — buildinfo goal (deprecated)](https://maven.apache.org/plugins/maven-artifact-plugin/buildinfo-mojo.html)
- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven JAR Plugin — Examples / Configuration](https://maven.apache.org/plugins/maven-jar-plugin/examples/attached-jar.html)
- [Maven Source Plugin — jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html)
- [Reproducible Builds — Definition and Background](https://reproducible-builds.org/docs/definition/)
