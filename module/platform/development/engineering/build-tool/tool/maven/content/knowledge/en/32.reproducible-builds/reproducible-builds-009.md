# Tracing Inputs to Artifacts Using Checksums and Version Info in Maven

## 1. Goal: Proving Which Inputs Produced a JAR

In a Java project using Maven, a build can produce `target/app-1.0.0.jar`, yet that filename **does not fully answer** critical questions: which source commit was built, which parent/BOM and dependencies were resolved, which Maven/JDK/plugin versions ran, which profiles were active, and whether the final JAR bytes match the tested and published file.

**Input-to-artifact traceability** (*build traceability*) means having a linked set of evidence:

1. **Source:** repository + Git commit SHA + working tree state + code generation inputs if any.
2. **Configuration and tools:** POM/effective POM, plugins, parent/BOM, profiles, Maven distribution, JDK/toolchains, and key build environment details.
3. **Dependencies:** actual resolved GAV/classifier/type, repository origins, and selected versions.
4. **Outputs:** artifact GAV, file bytes, SHA-256, attached artifacts, packaging, manifest, and version metadata.
5. **Verification:** which tests/QA ran on which exact source and artifact; who/what software executed them; whether evidence is trustworthy and independently verifiable.

This topic sits within **Reproducible Builds**. Thus, three concepts must be distinguished:

- **Checksum:** a fingerprint computed from **a file's bytes**. Two files sharing the same SHA-256 (under standard hash security assumptions) are strong evidence of identical bytes.
- **Reproducible build:** from the same source, build instructions, and defined environment conditions, one can recreate **byte-for-byte identical artifacts**.
- **Provenance/attestation:** a trusted-origin description stating **who/which tool, where, and from which inputs produced which digest**. A standalone checksum does not authenticate the builder or source.

**Upfront takeaway:** **GAV is not a checksum; checksum is not a Git commit; and matching checksums do not themselves prove an artifact is trustworthy if the verifier lacks a trusted digest/reference source.**

## 2. Evidence Chain Map from Source to Artifact

~~~text
Git repository + immutable commit SHA
                    |
                    v
           POM + parent/BOM + profiles
                    |
                    v
        Resolved dependencies + plugins
                    |
                    v
        Maven version + JDK + toolchain
                    |
                    v
         clean -> compile -> test -> package
                    |
                    +---- Test reports / quality gates
                    |
                    v
          target/traceable-build-demo-1.0.0.jar
                    |
                    +---- Embedded GAV/version metadata
                    |
                    +---- SHA-256 of exact JAR bytes
                    |
                    +---- CI build record / provenance
                    |
                    v
         Artifact repository (read back and verify)
~~~

A release may use a **Git tag** to attach a friendly name to a commit. However, you must verify **which SHA** the tag points to rather than trusting the name `v1.0.0` alone.

**The same GAV can hold different bytes if a repository permits overwrites or a publisher violates immutable release policy.** Therefore, after publishing, compare the SHA-256 of the re-downloaded file against the digest recorded from the tested artifact.

## 3. Five Identity Layers That Should Not Be Mixed Up

| Attribute | Example | Question It Answers | What It Does Not Prove |
| --- | --- | --- | --- |
| **GAV** | `vn.example.trace:traceable-build-demo:1.0.0` | Which artifact in the Maven ecosystem? | Does not guarantee exact bytes/source. |
| **Git SHA** | Full SHA of an approved commit | Which source revision was selected? | Does not describe all dependencies/build conditions. |
| **JAR SHA-256** | 64 hex chars computed from actual file | Which exact bytes were created/downloaded? | Does not prove origin, signer, or safety. |
| **Build environment/version record** | Maven, JDK, profiles, plugins, build runner | With which config/tools was it built? | Does not replace byte verification. |
| **Authenticated provenance** | Attestation binding source/inputs and artifact digest | Who/which tool claims to have built this digest from which inputs? | Trusted only per trust policy and signature/verification mechanism. |

For example, two teams both upload `traceable-build-demo-1.0.0.jar` to a self-managed repo, yet one changes bytecode while keeping the filename. **Filename cannot distinguish them**; SHA-256 can. Still, if an attacker can replace **both the JAR and the `.sha256` file** on an untrusted site, comparing those two values is insufficient to verify origin.

## 4. Inputs to Lock Before Claiming Reproducibility

An input map ordered from obvious to easily missed:

| Input Group | Example | Can It Change Bytes? |
| --- | --- | --- |
| Tracked source | `src/main/java`, `src/main/resources`, `pom.xml` | Yes. |
| Generated sources | OpenAPI/protobuf/annotation processor output | Yes, even when Git is unchanged. |
| Parent/BOM | `parent.version`, imported BOM version | Yes, as it alters plugin/dependency graphs. |
| Resolved dependencies | `groupId:artifactId:version:type:classifier`, repository | Yes if classpath/metadata change. |
| Plugin versions | Compiler, Resources, Jar, Shade, Assembly, Javadoc | Yes. |
| JDK/toolchains | JDK vendor/version, javac options, `release` level | Yes. |
| Maven/runtime | Maven version, plugins, and extensions | Yes in some cases. |
| Profiles/flags | `-Pprod`, `-DskipTests`, filtering properties | Yes. |
| Environment | Locale, timezone, OS, line endings, charset, filesystem | Yes if plugins do not normalize. |
| Time | `Instant.now()`, manifest timestamp, ZIP timestamps | Yes if wall-clock time is embedded. |
| Repository state | Mutable SNAPSHOT or redeployed release | Yes, even with identical POM. |
| CI variables | Build number, branch name, credentials, secrets | Yes if embedded in artifact; secret leakage is a major risk. |

**The input set must reflect reality**, not only `pom.xml`. Maven lacks a built-in standard lockfile that automatically freezes the entire graph like some other ecosystems. For strict control, record the resolved dependency tree or SBOM, enforce overwrite-blocking repository policies, and inspect transitive dependencies too.

Do not record secrets in public provenance; environment variables can be documented by **name, policy, or safe digest** instead of raw secret values.

## 5. Checksums: Computing Properly from Files and Knowing Limits

**SHA-256** is a cryptographic hash function producing a 256-bit digest, typically rendered as **64 hex characters**. It does not encrypt content and requires no private key.

For an actually built JAR file:

**Linux/macOS:**

~~~bash
shasum -a 256 target/traceable-build-demo-1.0.0.jar
~~~

Or on Linux environments with `sha256sum`:

~~~bash
sha256sum target/traceable-build-demo-1.0.0.jar
~~~

**Windows PowerShell:**

~~~powershell
Get-FileHash target\traceable-build-demo-1.0.0.jar -Algorithm SHA256
~~~

These commands **do not have a fixed hash string to copy from documentation**: digests must be computed from actual post-build files. Do not substitute a source ZIP hash for a JAR hash, and do not hash a directory in place of an artifact unless the tool canonicalizes directory contents.

### Do `sha256sum` and `shasum` Produce Different Results?

When both compute SHA-256 on identical file bytes, the digest is identical. **Output formatting** can differ (filename, upper/lowercase, `*` marker, trailing line), yet the underlying 256-bit digest is the same value.

### When Must Hashes Be Computed?

1. **After** all plugins finish packaging/transforming/signing.
2. On the **exact artifact** to be stored/published, not a stale JAR in `target`.
3. Before uploading, record the digest in evidence.
4. After re-downloading from the repo, recompute the digest and compare.
5. With multiple classifiers (`sources`, `javadoc`, `all`, `dist`) or POM artifacts, **each file has its own digest**.

**Do not embed the JAR's own final SHA-256 inside that same JAR**: this creates a **self-referential dependency cycle**, since changing the embedded digest changes the bytes, which changes the digest. Store the final artifact's digest **externally**, such as in a CI artifact manifest or attestation.

## 6. `project.build.outputTimestamp` and Reproducible Archives

ZIP/JAR files store archive entry metadata, usually including timestamps. If identical class files are packaged with the current wall-clock time on each run, **the whole-JAR SHA-256 can differ**.

Maven supports the property:

~~~xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

With Maven Jar Plugin and compatible archive plugins, this property acts as a **fixed timestamp for entries**. Values can be ISO-8601 timestamps with timezone or epoch seconds like `SOURCE_DATE_EPOCH` per plugin documentation.

**Do not treat this as a magic switch for every plugin.** It does not automatically fix sources calling `new Date()`, class generators stamping time, random UUIDs, non-deterministic map iteration, username/working directory leaks, or changing network data.

### Which Timestamp to Pick?

- A **stable value defined in the POM** works well to teach the mechanism, as in the sample.
- For real releases, policy may pick the **commit/release timestamp** passed consistently as a stable value into builds.
- Do not pick `now()` on every build when bit-for-bit reproducibility is the goal.
- If using `SOURCE_DATE_EPOCH`, ensure toolchains/plugins actually use it and receive **the same value** across environments.

**Maven 3/4 and plugin versions evolve over time**, so inspect effective configuration and support for the exact plugin version rather than guessing from the Maven name.

## 7. Demo Project: Java 17, GAV Inside Artifact, Fixed JAR Timestamp

We build a **single-module** project with no runtime dependencies beyond the JDK:

~~~text
traceable-build-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/trace/TraceApp.java
    │   └── resources/build-info.properties
    └── test/
        └── java/vn/example/trace/TraceAppTest.java
~~~

The lesson pins Maven Compiler Plugin, Resources Plugin, Jar Plugin, Surefire, and Artifact Plugin. Version metadata is filtered from the POM into `build-info.properties`; the program reads that file from the JAR's classpath. **The source commit SHA is not embedded in the demo JAR**—it is attached in external evidence to avoid embedding an uncontrolled environment-dependent value.

Practice prerequisites: Maven 3.9+, JDK 17+, a trusted repository providing the specified plugins and JUnit. Documentation describes expected outputs based on code; it does not claim to have executed builds directly inside the learner's workspace.

### 7.1. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.trace</groupId>
    <artifactId>traceable-build-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Traceable Build Demo</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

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
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.trace.TraceApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-artifact-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Explanation:**

1. Fixed GAV is `vn.example.trace:traceable-build-demo:1.0.0`.
2. `maven.compiler.release=17` specifies the Java language/API target; Maven must still run on a suitable JDK.
3. `project.build.sourceEncoding=UTF-8` keeps compiler/resource handling independent of default charsets.
4. `project.build.outputTimestamp` stabilizes JAR entry metadata via supporting plugins.
5. Resources Plugin filters only **one explicitly named properties file** using `@` delimiters; never blindly filter binary files.
6. Jar Plugin configures `Main-Class` so it runs via `java -jar`.
7. JUnit Jupiter is used in `test` scope, adding no runtime library to the JAR.
8. Artifact Plugin is pinned yet **does not bind `compare` to the lifecycle**; the learner invokes it intentionally once a reference artifact exists.
9. The example configures no `distributionManagement`, so `verify` commands have no remote publish target; you do not need and should not run `mvn deploy` to test reproducibility.

**About plugin versions:** the numbers establish a verifiable baseline; they **are not claimed to be the latest versions**. For production adoption, verify plugin requirements and organizational version policies.

## 8. Resource `src/main/resources/build-info.properties`

~~~properties
groupId=@project.groupId@
artifactId=@project.artifactId@
version=@project.version@
~~~

Maven Resources Plugin substitutes the three tokens from the effective project model. With the example POM, the file packaged into the JAR must contain:

~~~properties
groupId=vn.example.trace
artifactId=traceable-build-demo
version=1.0.0
~~~

**Distinguish version output from source input:** this metadata tells which GAV the JAR claims to be, **not which Git SHA produced it**. Someone could edit the POM and rebuild while still keeping version `1.0.0`. That is why digests and independent provenance are also required.

The properties file uses ASCII values in the demo, so `Properties.load(InputStream)` works smoothly without non-ASCII transcoding issues. To store complex Unicode, design consistent encoding/loading.

**Do not add `build.time=@maven.build.timestamp@` or current timestamps to this file if builds at different times should share identical bytes.** A dynamic value like a CI run ID also changes the entire JAR when filtered into content.

## 9. Java 17 Reading Metadata Straight from the JAR

Create `src/main/java/vn/example/trace/TraceApp.java`:

~~~java
package vn.example.trace;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class TraceApp {
    private TraceApp() {
    }

    private static Properties loadInfo() throws IOException {
        Properties info = new Properties();
        try (InputStream input =
                TraceApp.class.getResourceAsStream("/build-info.properties")) {
            if (input == null) {
                throw new IOException("Missing build-info.properties");
            }
            info.load(input);
        }
        return info;
    }

    public static String identity() throws IOException {
        Properties info = loadInfo();
        String groupId = info.getProperty("groupId");
        String artifactId = info.getProperty("artifactId");
        String version = info.getProperty("version");

        if (groupId == null || artifactId == null || version == null
                || groupId.isBlank() || artifactId.isBlank()
                || version.isBlank() || version.contains("@")) {
            throw new IllegalStateException(
                    "Unresolved artifact identity");
        }
        return groupId + ":" + artifactId + ":" + version;
    }

    public static String describe() throws IOException {
        return "ARTIFACT: " + identity();
    }

    public static void main(String[] args) throws IOException {
        System.out.println(describe());
    }
}
~~~

The class uses only the Java standard library. `loadInfo()` closes the `InputStream` and verifies the resource exists. The GAV string is constructed from **actual bytes inside the JAR/classpath**, not from command-line arguments or a Git working directory.

**Limitation:** this info remains a self-declaration from the producer. For trustworthy attestation, the CI system itself must verify that GAV against the built POM, Git SHA, and final file digest.

## 10. Unit Test for Version Metadata

Create `src/test/java/vn/example/trace/TraceAppTest.java`:

~~~java
package vn.example.trace;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TraceAppTest {
    @Test
    void metadataIsResolvedAndConsistent() throws Exception {
        String identity = TraceApp.identity();

        assertTrue(identity.matches(
                "vn\\.example\\.trace:traceable-build-demo:"
                + "\\d+\\.\\d+\\.\\d+(?:-SNAPSHOT)?"));
        assertFalse(identity.contains("@"));
        assertEquals("ARTIFACT: " + identity,
                TraceApp.describe());
    }
}
~~~

The test ensures:

- Correct group/artifact identity per demo design.
- Version is a semantic-like string `x.y.z` or valid `SNAPSHOT` pattern.
- Resource tokens were filtered; no unresolved `@` symbol remains in `identity`.
- The description line uses the GAV metadata properly.

**Do not hardcode version `1.0.0` in the test if intending to reuse tests across future releases.** The example POM picks that version to illustrate a specific GAV, while the test accepts other policy-compliant versions.

This is a **metadata unit test**, not proof the entire JAR is reproducible. SHA-256 verification and independent rebuilds are separate steps.

## 11. First Build and Reliable Stdout

In the `traceable-build-demo` root directory:

~~~bash
mvn --version
mvn -B -ntp clean verify
java -jar target/traceable-build-demo-1.0.0.jar
~~~

When the POM, Java files, and resource are created properly, the **exact stdout of that final `java -jar` command alone** is:

~~~text
ARTIFACT: vn.example.trace:traceable-build-demo:1.0.0
~~~

Maven output can vary by plugin version, cache, and environment; it is not a fixed transcript. With the example POM, Surefire executes one unit test method.

Primary files typically include:

~~~text
target/classes/vn/example/trace/TraceApp.class
target/classes/build-info.properties
target/traceable-build-demo-1.0.0.jar
target/surefire-reports/...
~~~

The `...` indicates that report filenames vary by plugin, not a literal file that must exist. **`mvn clean verify` is not a remote deploy.**

## 12. Confirming Metadata Inside the JAR

List JAR contents:

~~~bash
jar tf target/traceable-build-demo-1.0.0.jar
~~~

Entries to look for:

~~~text
META-INF/MANIFEST.MF
vn/example/trace/TraceApp.class
build-info.properties
~~~

Maven Jar Plugin may add entries such as `META-INF/maven/.../pom.xml` and `pom.properties`; check actual output rather than guessing from an old example.

Running `java -jar` verifies both manifest `Main-Class` and resource lookup. Running only:

~~~bash
java -cp target/classes vn.example.trace.TraceApp
~~~

checks compiled classes/resources **before packaging**, without proving the JAR has all files or a valid manifest.

### Checking Version with Maven Help Plugin

~~~bash
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
~~~

With the example source POM, expected Help Plugin output on success:

~~~text
1.0.0
~~~

**Do not treat Help Plugin output alone as proof the JAR in `target/` was built from the current POM**: `target/` could hold a stale artifact. Run `clean verify`, execute the actual JAR, then hash the newly generated file.

## 13. Testing Two Builds in the Same Working Directory — Linux/macOS

This is a **preliminary check**, helping detect byte changes between two builds from the same source under identical conditions.

~~~bash
mvn -B -ntp clean verify
cp target/traceable-build-demo-1.0.0.jar ../traceable-reference.jar

mvn -B -ntp clean verify
shasum -a 256 ../traceable-reference.jar target/traceable-build-demo-1.0.0.jar
~~~

Both `shasum` lines must print the **same digest** if bytes match. To verify and print a digest-independent result:

~~~bash
if cmp -s ../traceable-reference.jar target/traceable-build-demo-1.0.0.jar; then
  printf 'MATCH\n'
else
  printf 'DIFFER\n'
fi
~~~

If the two files are byte-for-byte identical, the **exact stdout of the `if` block** is:

~~~text
MATCH
~~~

If bytes differ, stdout is:

~~~text
DIFFER
~~~

**Note:** The reference file is saved outside `target/` because `mvn clean` deletes `target/` before the second build. Fixed reference names in the parent directory are suitable only for a lesson sandbox; in CI use a managed artifact store/dedicated directory without overwriting someone else's data.

**Do not copy the reference file right after the second build**—that compares the file against itself, giving a false `MATCH`.

## 14. Testing Two Builds in PowerShell

Windows PowerShell:

~~~powershell
mvn -B -ntp clean verify
Copy-Item target\traceable-build-demo-1.0.0.jar ..\traceable-reference.jar

mvn -B -ntp clean verify
$reference = (Get-FileHash ..\traceable-reference.jar -Algorithm SHA256).Hash
$current = (Get-FileHash target\traceable-build-demo-1.0.0.jar -Algorithm SHA256).Hash
if ($reference -eq $current) { 'MATCH' } else { 'DIFFER' }
~~~

If both SHA-256s match, output of the final line is `MATCH`. **Stop if any Maven command fails**; sequential PowerShell lines do not automatically enforce `set -e` like Bash, so in automation check `$LASTEXITCODE` after each Maven invocation.

**Compare SHA-256 of actual files, not just filenames or byte sizes.** Two JARs can have identical size yet differing contents; SHA-256 catches differences with negligible collision probability under normal conditions.

## 15. Local Repeatability Differs from Independent Reproducibility

Two builds in the **same working directory**, using the same `.m2` cache, JDK, and environment, can match bytes. That is a good sign yet **not enough** to claim others can reproduce the release.

For serious independent verification:

1. Lock the approved source **Git commit SHA**.
2. Two builders create **fresh checkouts** from the same commit without sharing `target/`.
3. Use policy-compliant Maven/JDK/plugin/toolchain versions (potentially across two OSes if portability is required).
4. Resolve dependencies from controlled repositories; do not use unpublished artifacts existing only in personal `.m2` caches.
5. Run identical profiles/flags and identical `project.build.outputTimestamp`.
6. Build the exact specified artifact set, including classifiers if published.
7. Compute SHA-256 separately in each environment.
8. Compare digests and, if they differ, investigate *which entry/file*.
9. Record builder identity, environment, dependencies, and results in provenance/evidence.

**Reproducibility claims apply only to the specified artifacts and build conditions.** If a project publishes a JAR and a Javadoc JAR yet only hashed the main JAR, it cannot claim the entire release is reproducible.

### Do Not Ignore the Environment

Even with identical Git SHAs, differing JDK vendors/versions, locales, timezones, line endings, file permissions, or Maven plugin behaviors can produce different bytes. Reproducibility engineering is **reducing or pinning volatile inputs**, not merely repeating a command.

## 16. Maven Artifact Plugin: `check-buildplan` and `compare`

Apache Maven provides **Maven Artifact Plugin** to help verify reproducible builds.

### Checking the Plugin Buildplan

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-artifact-plugin:3.6.1:check-buildplan
~~~

Goal `artifact:check-buildplan` inspects the buildplan to see whether active plugins have **known reproducible build issues**. It helps **catch risks early**, though it does not itself prove all outputs will match bytes.

### Comparing a New Build Against an Installed Reference Artifact

In a **sandbox**, with the same version `1.0.0`:

~~~bash
mvn -B -ntp clean install
mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.6.1:compare
~~~

- Step 1 builds and **installs reference artifacts into the local Maven repository**; does not deploy remotely.
- Step 2 builds fresh outputs and invokes `artifact:compare`, comparing against the resolvable reference, typically from the local repository first.
- The plugin writes comparison details to a `.buildcompare` file and can return `BUILD FAILURE` on differences per `compare.fail` configuration.
- If **no reference artifact exists**, or repository resolution, version, or packaging differs, failure may indicate a missing reference rather than a nondeterministic JAR.

**Note:** `artifact:compare` supports reference repositories; to compare against a published release, `-Dreference.repo` can point to an authorized repository, never an uncontrolled production URL for testing. Do not treat local comparison results as proof of *independent* reproducibility.

### Other Goals

- **`artifact:describe-build-output`** describes build outputs (experimental per plugin documentation).
- **`artifact:buildinfo`** writes build metadata, though in newer versions it is considered an internal format/not a universal attestation solution; check plugin version warnings.
- **`artifact:compare`** detects differing outputs; it does not certify provenance or upload artifacts.

Do not confuse Maven Artifact Plugin with Maven Deploy Plugin, Dependency Plugin, or Maven Jar Plugin: each solves a different step.

## 17. Reconciling Effective Inputs with the Source POM

A POM can inherit a parent, import a BOM, activate profiles, and use `pluginManagement`. Thus, the `<dependency>` list visible at the root **is not always the final resolved graph**.

Inspect Maven/JDK:

~~~bash
mvn --version
java -version
~~~

Inspect effective POM of the build:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=target/effective-pom.xml
~~~

Inspect dependency graph:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

Read:

~~~text
project/groupId
project/artifactId
project/version
project/parent
project/properties
project/dependencyManagement
project/dependencies
project/build/plugins
project/build/pluginManagement
project/profiles
~~~

**`dependencyManagement` does not automatically create runtime dependencies.** Listing a version in a managed catalog does not mean the JAR needs that runtime dependency. Conversely, a transitive dependency can genuinely affect compilation/runtime even without appearing directly under `<dependencies>` in the source module.

### Pinning Versions and Repository Identity

- Pin direct dependency/plugin/BOM/parent versions per policy.
- With snapshot dependencies or repositories allowing overwrites, inspect **actual downloaded artifact checksums**.
- A fixed release version GAV cannot defend against a repository manager misconfigured to allow overwrites.
- Maven settings mirrors can cause two people to resolve from two different backends despite identical POMs.
- Record repository URL/ID and policy in build evidence; never store auth tokens.

To trace the origin of a specific dependency, inspect `dependency:tree`, effective POM, and resolver logs at an appropriate level without exposing sensitive URLs/headers.

## 18. Git Commit and Working Tree: Are Inputs Truly Immutable?

In a Git checkout:

~~~bash
git rev-parse --verify HEAD
git status --porcelain=v1 --untracked-files=all
git remote -v
~~~

- `git rev-parse HEAD` shows the commit SHA `HEAD` points to.
- `git status --porcelain...` returns empty when there are no normal tracked/untracked changes; **ignored files** may still exist.
- `git remote -v` shows repository identity, though URLs can point to mirrors/forks, so verify against approved repositories.

**A JAR built from a dirty working tree cannot be honestly described solely by `git rev-parse HEAD`** because uncommitted source edits are not reflected in the SHA. When release CI demands accurate provenance, use a clean checkout from an immutable commit and check dirty status before building.

In builds with generated sources, document **generator version and input schemas/files**. If generated files are uncommitted, treat them as **derived inputs** to the compiler and ensure reproducibility of the generation step.

### Git Tags

Tag `v1.0.0` is a name pointing to a Git object/revision. Verify which SHA the tag points to:

~~~bash
git rev-list -n 1 v1.0.0
~~~

Do not infer source commits from tag names, artifact filenames, or changelogs. Signed tags and protected tag policies help prevent unauthorized changes; still verify the trust chain.

## 19. Embedding Git SHA in the JAR: Benefits and Risks

Many projects want `java -jar app.jar --version` to print the commit SHA alongside the GAV. This helps operations **if the Git SHA comes from a stable, verified source revision**.

However:
- If a plugin pulls `git describe --dirty` or branch name, builds from dirty trees or detached HEADs can embed different values.
- If taking a CI run ID or **wall-clock timestamp**, two builds of the same commit can yield **different JAR hashes**.
- If a plugin embeds a short SHA, ambiguity risks grow as the repository expands; external provenance records should use the **full SHA**.
- If the embedded revision is replaced by an arbitrary user-supplied value without verifying Git HEAD, it is merely a **forgeable self-declaration**.

**Recommended design for the example:** the JAR contains static GAV/version; CI build records Git SHA + digest in an **external manifest/attestation**. If the product needs runtime SHA output, add `git-commit-id` plugin or resource filtering driven by a verified revision, backed by tests ensuring identical commits yield identical bytes and checking dirty-build policy.

Do not strip all version metadata just to make hashes match; **embed necessary metadata into the JAR stably** and put dynamic build details into external build evidence.

## 20. Source-to-Artifact Traceability Table Template

A release evidence record can include:

| Field | Meaning | Source |
| --- | --- | --- |
| Repository | Authorized Git source identifier | VCS/CI config. |
| Source revision | Full Git commit SHA | Verified Git checkout. |
| Working tree state | Clean or approved exceptions | `git status` on checkout. |
| Artifact GAV | Group, artifact, version | Effective Maven project model. |
| Main artifact path | Built and tested JAR/WAR | Maven lifecycle output. |
| SHA-256 | Final artifact file digest | Hash computed after `verify/package`. |
| Maven version | Version executing build | `mvn --version`. |
| JDK/toolchain | Vendor/version/compiler target | CI image, Java/Maven diagnostics. |
| Build invocation | Goals, profiles, approved flags | CI build record. |
| Dependency inputs | Resolved graph/SBOM/lock evidence | Maven Dependency Plugin/SBOM generator. |
| Plugin/parent/BOM inputs | Versions and active effective config | POM/effective POM. |
| Tests/quality gates | Suite names, test counts, pass/fail, artifact checks | Surefire/Failsafe/CI. |
| Builder identity | Trusted CI workflow/runner | CI identity/attestation. |
| Distribution location | Repository URL/coordinate | Release manifest/repository audit. |

**Not every field must be embedded inside the artifact.** An external evidence file allows recording CI-job-specific variable data (job ID, build time, reviewer) **without breaking JAR reproducibility**.

Classify viewing permissions for sensitive data like private repository URLs, access tokens, and personal machine paths; public provenance should strip secrets and non-public paths.

## 21. External Artifact Manifest and Signatures

A **document-style** release manifest (not a runnable POM/plugin config) can follow this schema:

~~~text
source.repository      = Organization-controlled Git repository
source.revision        = Full SHA of approved commit
source.clean           = true
build.mavenVersion     = Actual version from Maven
build.javaVersion      = Actual version from JDK
build.profileSet       = Build profiles and flags
artifact.gav           = vn.example.trace:traceable-build-demo:1.0.0
artifact.filename      = traceable-build-demo-1.0.0.jar
artifact.sha256        = SHA-256 digest computed from actual file
verification           = Test and rebuild comparison results performed
~~~

This is a **schema of fields to collect**, not a signed release manifest. When publishing for real, CI tooling writes **actual values with a fixed schema/data types**, and then generates a **signed attestation** under the organization's trust system if needed.

### Checksums vs. Digital Signatures

- SHA-256 verifies bytes have not changed relative to a reference digest.
- **Digital signatures** verify that an entity holding a private key/identity signed the exact object, given valid verification and trust policy.
- A signed attestation can bind a subject digest to source revision, builder identity, and build instructions.
- Signatures do not guarantee bug-free code; a trusted signer does not mean a safe dependency graph.
- If an attacker alters both an artifact and its checksum on an untrusted host, checksum comparison alone does not stop tampering.

For stronger supply-chain provenance, review **SLSA/in-toto/Sigstore or an appropriate attestation framework**, applying proper workflow/certificate/identity policies; Maven does not automatically produce trustworthy attestations simply from setting `project.build.outputTimestamp`.

## 22. Post-Upload Verification: Do Not Trust `BUILD SUCCESS` Alone

A release can build, hash, and upload cleanly per logs yet land in the **wrong repository, wrong GAV, or with swapped files**. Verification should:

1. Take the GAV and file digest from **evidence of the tested artifact**.
2. Verify `<distributionManagement>` and approved repository ID/URL.
3. Check the main artifact, POM, and attached artifacts slated for release.
4. Re-download the artifact using an authorized consumer/test runner from the target repository.
5. Compute SHA-256 of the **re-downloaded file** and compare against the original digest.
6. Check embedded version, manifest, or run an artifact smoke test.
7. Cross-check source tag/SHA, CI run ID, and provenance signature if used.
8. Never republish to the same immutable GAV to patch a broken file; per policy, cut a new version or quarantine.

**`mvn install` does not prove a remote repository received the artifact** since it writes only to local `.m2`. And when testing remote downloads, do not let a stale local Maven cache mask an artifact missing remotely. Use an isolated test local repository where policy permits.

### Hash Before or After Signing?

If signatures are **detached** as `.asc`/attestation files, the built JAR hash usually stays unchanged; the signature file has its own digest/identity. If a plugin **modifies the JAR itself after signing/packaging**, the earlier digest is no longer the final artifact digest. Always compute checksums **after the last plugin that modifies bytes of the published file**.

## 23. Why Can Two JARs Differ in SHA-256 Even When Source Is Unchanged?

Common causes:

| Symptom | Cause | How to Diagnose |
| --- | --- | --- |
| Only ZIP entry timestamps differ | Jar/Assembly plugin lacked fixed `outputTimestamp`. | Use `project.build.outputTimestamp`, verify plugin version support. |
| `MANIFEST.MF` differs | Tool/JDK version, dynamic manifest entries. | Diff manifests, remove unnecessary build-clock fields. |
| `.class` differs | JDK/compiler flags, annotation processors, source paths. | Pin JDK/toolchain/compiler plugin, inspect class diffs. |
| `pom.properties` differs | Plugin behavior, encoding/newlines/version metadata. | Inspect entry and plugin version; avoid hand-editing JARs. |
| Generated sources differ | Codegen plugin timestamps/random IDs. | Pin generator, supply identical source schemas and seeds. |
| Service/resource order differs | Non-deterministic iteration or merge order. | Locate generating plugin, normalize sort order. |
| Shaded JAR differs | Archive input order, dependency contents, relocation plugin. | Compare extracted entries; lock dependency graph and shade plugin. |
| JavaDoc/sources JAR differs | Javadoc tool/version/time/footer. | Use reproducible plugin settings, verify exact JDK. |
| Resources differ | `@buildTime@`, CI run number, hostname. | Move dynamic metadata to external manifests. |
| Directory path/username embedded | Plugin log/metadata includes absolute paths. | Lock/normalize paths or fix plugin; build independently to detect. |
| SNAPSHOT bytes changed | Mutable repository artifact or resolution policy. | Switch to stable releases, compare hashes. |
| ZIP bytes differ yet extracted files match | Timestamps, entry order, permissions, or ZIP extra fields. | Use archive diff, `diffoscope`, plugin reproducibility support. |

**Do not resolve this by skipping hash checks.** When hashes mismatch, first identify **which component differs**. Open both JARs with an archive comparison tool; use `diffoscope` when needed to pinpoint exact variance.

### Caution with Comparing Extracted Files

Two JARs can hold files with identical contents yet differing entry order/timestamps/ZIP metadata, causing whole-JAR checksums to differ. If the goal is **bit-for-bit reproducible artifacts**, **whole-file hashes must match**; never substitute "looks the same after unzipping".

## 24. Maven Artifact Plugin and `diffoscope`: Investigation Workflow

If running:

~~~bash
mvn -B -ntp clean install
mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.6.1:compare
~~~

and the plugin detects differences:

1. Verify the reference artifact has the right version, classifier, and repository.
2. Confirm both builds used the same source commit/working tree.
3. Compare `project.build.outputTimestamp` and active Maven profiles.
4. Compare Maven/JDK/toolchain/plugins and resolved dependencies.
5. Use `.buildcompare` output to identify which files differ.
6. For JAR/ZIP, compare `MANIFEST.MF`, properties, class files, and metadata.
7. Run `diffoscope` in an appropriate environment to locate byte differences.
8. Fix the root cause in plugins/inputs; **do not hand-patch built artifacts**.
9. Re-verify on a clean checkout; then run an independent rebuild.

**Goal `artifact:compare` is not proof of a signed or approved release.** It is a technical comparison check.

## 25. Versions, SNAPSHOTs, and Repository Immutability

A snapshot artifact such as:

~~~text
vn.example.trace:traceable-build-demo:1.1.0-SNAPSHOT
~~~

can be republished multiple times with snapshot repository timestamps/build numbers. Two resolutions of the same logical SNAPSHOT version can receive **two different byte files**. That is not inherently a bug; it is a property of snapshot workflows.

For releases:

~~~text
vn.example.trace:traceable-build-demo:1.0.0
~~~

organizations usually require **immutable GAVs**: one version bound to a specific byte set. If a bug is found, release `1.0.1`/a new version instead of overwriting `1.0.0`.

### Release vs. SNAPSHOT Reproducibility

- Release versions/commits/tags should be immutable.
- Plugin/dependency versions should be pinned and resolved from trusted repositories.
- Snapshot dependencies complicate reproducing builds days later once metadata/snapshot bytes change.
- Checking only the final JAR SHA does not reveal a swapped snapshot dependency if code did not affect output in that run.
- If using internal snapshots in development, save build input digests and do not advertise them as long-term release reproducibility proof.

**Maven Central or private repository URLs are artifact storage, not automatic provenance validators.** Publishing policies, checksums, metadata, signatures, and independent verification are required per desired assurance level.

## 26. Multi-Module: Do Not Collapse All Artifacts into One Anonymous Hash

With a Maven Reactor:

~~~text
parent/                    packaging pom
├── pom.xml                groupId=vn.example.trace
├── api/pom.xml            jar
├── service/pom.xml        jar, depends on api
└── cli/pom.xml            jar, depends on service
~~~

A `mvn verify` run may produce:

~~~text
parent/pom.xml
parent/api/target/api-1.0.0.jar
parent/service/target/service-1.0.0.jar
parent/cli/target/cli-1.0.0.jar
~~~

This is an **illustrative tree**, not files of the runnable demo. Each module needs at least:

- Its own GAV.
- Artifact path/classifier/type.
- SHA-256 of each actual file.
- Parent/BOM and selected dependency graph.
- Build/test status.
- Shared or individual source commits depending on repository architecture.
- Actual dependency relationships to trace propagation.

`<modules>` only defines projects in the aggregator; it **does not itself declare a dependency graph**. A module holding a managed entry in `dependencyManagement` does not necessarily require that dependency.

### Attached Artifacts

If Maven Source/Javadoc/Shade/Assembly Plugins generate attached artifacts, checksum each file **individually**. `service-1.0.0.jar`, `service-1.0.0-sources.jar`, `service-1.0.0-all.jar`, and distribution ZIPs are distinct byte streams and cannot share one checksum.

**Maven Deploy Plugin uploads only main/attached artifacts**, not arbitrary files in `target`. Release evidence must match the exact set of files actually published.

## 27. Provenance in CI: Two Verification Layers

A trustworthy pipeline should separate **technical verification** from **origin attestation**:

~~~text
Checkout immutable Git SHA
          |
          +-- Verify repository origin, clean state
          |
          v
Pin Maven/JDK / resolve dependencies
          |
          v
Run mvn -B -ntp clean verify
          |
          +-- Surefire/Failsafe/security gates
          |
          v
Inspect JAR + embedded GAV
          |
          v
Compute SHA-256 of final artifact
          |
          +-- Compare with independent rebuild
          |
          v
Write build record: Git SHA + GAV + digest + toolchain
          |
          v
Sign/attest record using approved CI identity
          |
          v
Stage/promote or publish exact artifact bytes
          |
          v
Download and compare SHA-256
~~~

CI systems must protect **builder identity and secrets**. Never pass release credentials to untrusted pull request jobs, as POM/plugin executions can run code with runner permissions. Separate read-only build/test jobs from publish/sign jobs, gating approvals on protected commits/tags.

### Which Gates Should Fail the Pipeline?

- Git HEAD does not match approved SHA or workspace is dirty outside policy.
- Maven/JDK/required profiles deviate from release policy.
- Dependency/plugin sources are unapproved or SNAPSHOTs violate policy.
- Unit/integration tests or static/security/license gates fail.
- Artifact lacks manifest/metadata or embedded version differs from GAV.
- Checksum mismatches the approved reference without explanation.
- Independent rebuild fails to recreate the artifact **when the organization mandates** bit-for-bit reproducibility.
- Re-downloaded artifact after publish mismatches the signed digest.
- Attestation or signature cannot be generated/verified per release policy.

**Never mark success simply because the build job exited 0** if tests were skipped, artifact paths were wrong, or publish authorization failed.

## 28. Input Traceability Anti-Patterns

**1. "A JAR with the right name is the right artifact."** Filename/GAV does not guarantee bytes; checksums are required.

**2. "SHA-256 itself proves the Git commit."** A hash cannot tell which source revision created a file; linked provenance is needed.

**3. "Embed build timestamp inside the JAR for auditing."** Putting wall-clock time inside the JAR makes hashes vary per build. Store job timestamps in external evidence outside the JAR, or use a controlled stable value.

**4. "Rebuilding on the same laptop gave matching hashes so it's definitely reproducible."** That is only local repeatability; test an independent environment for stronger proof.

**5. "`project.build.outputTimestamp` is all you need."** Other plugins/generators/resources can still be nondeterministic.

**6. "Same Git SHA is enough."** Dirty working trees, generated files, mutable dependencies, and different JDKs can alter bytes.

**7. "Record one hash for the whole release."** Each main/attached artifact has its own checksum.

**8. "Verifying a download using a checksum fetched from the same untrusted page is completely safe."** Attackers can modify both; a trusted digest source/signature is required.

**9. "Compute the hash before Shade/Assembly/final plugin."** If bytes change afterward, the earlier hash is invalid for the final artifact.

**10. "`mvn install` verified the remote."** `install` writes only to the local repo; download and verify digests from the authorized remote.

**11. "Keeping stale `.m2`/target caches is harmless."** Caches can mask missing dependencies and modified artifact bytes; independent builds need cache control.

**12. "Pass a short Git SHA via ad-hoc CLI into the JAR."** Without checking actual HEAD, metadata can be wrong and break reproducibility.

## 29. Self-Check Questions and Practice Exercises

**Exercise 1 — Distinguishing identifiers.** Explain the difference among GAV, Git SHA, and checksum. If a JAR keeps its GAV yet bytes change, what detects the change?

**Exercise 2 — Building the demo.** Create `pom.xml`, `build-info.properties`, `TraceApp.java`, `TraceAppTest.java`. Run `mvn -B -ntp clean verify`; verify unit tests pass and the JAR has `Main-Class`.

**Exercise 3 — Runtime version.** Run `java -jar target/traceable-build-demo-1.0.0.jar`. Stdout must be **ARTIFACT: vn.example.trace:traceable-build-demo:1.0.0**. Prove this line comes from the resource inside the JAR, not the Git directory.

**Exercise 4 — Comparing checksums.** Run `clean verify` twice in a sandbox, keeping the reference outside `target`. Compare SHA-256; explain why you must not copy the reference after the last build.

**Exercise 5 — Effect of timestamps.** In a copy of the project, remove `project.build.outputTimestamp` and build twice. **Observe actual results**; do not assert they always differ, as newer Maven/plugin versions may have default reproducible behavior.

**Exercise 6 — Dynamic metadata.** Add a resource containing current wall-clock time, build twice, and compare SHAs. Analyze why a change outside the source commit alters bytes.

**Exercise 7 — `artifact:compare`.** Run `mvn clean install`, then `mvn clean verify ...:compare`. Identify the selected reference and inspect `.buildcompare` if differences occur.

**Exercise 8 — Environment independence.** Use two clean checkouts at the same Git SHA with different build directories; run with identical Maven/JDK/profiles and compare digests. Note uncontrolled environmental factors.

**Exercise 9 — Input inventory.** Use `help:effective-pom`, dependency tree, `mvn --version`, and Git SHA to write a build record. Distinguish "declared inputs" from "verified artifact bytes".

**Exercise 10 — Release verification.** Design CI to record GAV/SHA256, sign an attestation, upload the artifact, and re-download to verify. If hashes mismatch, at which gate must the pipeline halt?

## 30. Checklist for Tracing a Maven Artifact

1. Source repository and full Git commit SHA approved.
2. Working tree clean, or deviations explained and recorded.
3. Root/parent/module POM versions match the release plan.
4. Embedded GAV/version metadata inside JAR matches effective POM.
5. Plugins, parent/BOM, and resolved dependencies recorded.
6. Maven/JDK/toolchain versions reproducible.
7. Profiles/flags and generated source inputs controlled.
8. Runtime dependencies and license/security risks evaluated.
9. `project.build.outputTimestamp`/archive plugin behavior verified.
10. No wall-clock times or CI runtime secrets embedded in JAR.
11. `mvn clean verify` succeeds from a clean checkout.
12. Tests actually discovered and executed, with no out-of-policy skips.
13. Main JAR/WAR and attached artifacts match required types/classifiers.
14. Manifest/resources/metadata valid and runtime smoke test passes.
15. SHA-256 computed on each file after the final byte-modifying step.
16. Digests stored **outside** the artifact and bound to commit/build records.
17. Same-environment rebuild comparison run where appropriate.
18. Independent rebuild executed when required by release policy.
19. Build evidence/provenance has access control and signatures per trust model.
20. Re-downloaded file from repository matches approved reference digest.
21. Immutable GAV never reused to publish different bytes.
22. Audit trail links artifact digest back to commit, dependencies, toolchain, and CI run.

### Summary

**Tracing a Maven artifact requires combining identity, integrity, and provenance.** GAV/metadata state which version an artifact claims to be; Git SHA identifies the source revision; SHA-256 identifies **final artifact bytes**; effective POM, resolved dependencies, Maven/JDK, and flags describe the build environment; and a trustworthy build record/attestation binds these together.

**Reproducible builds** require defined inputs to recreate **bit-for-bit identical outputs**. `project.build.outputTimestamp` helps control archive timestamps, while `artifact:check-buildplan`, `artifact:compare`, and diff tools uncover nondeterminism. Comparing hashes in one workspace is only a first step; independent rebuilds and comparing downloads from a trusted repository provide stronger evidence. **Checksums are not signatures and do not self-verify source**—supply-chain protection requires provenance, signer identity, and release policies.

### Official Documentation and Definitions

- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven Artifact Plugin — Plugin Goals](https://maven.apache.org/plugins/maven-artifact-plugin/plugin-info.html)
- [Apache Maven Artifact Plugin — artifact:compare](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html)
- [Apache Maven Artifact Plugin — Reproducibility Diagnosis](https://maven.apache.org/plugins/maven-artifact-plugin/reproducible.html)
- [Apache Maven JAR Plugin — jar:jar outputTimestamp](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Reproducible Builds — Definition](https://reproducible-builds.org/docs/definition/)
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/spec/)
- [in-toto — Supply Chain Attestations](https://in-toto.io/)
