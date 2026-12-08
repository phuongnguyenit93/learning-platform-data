# Linking Artifacts to Commits, Tags, and Build Results in the Maven Release Process

> **Build Tool Maven · Release Process**  
> This hands-on lesson uses **Git, Maven 3.9.x, JDK 17**, Maven Compiler Plugin **3.14.1**, Maven JAR Plugin **3.5.1**, Maven Surefire Plugin **3.6.1**, and JUnit Jupiter **5.11.4**. The goal is to establish a traceability chain **Git commit → release tag → CI run → Maven GAV → artifact bytes → test results**, so you can answer the question: *"Which commit did the running JAR file actually come from, in which build run, and which checks did it pass?"*

## 1. Why Knowing Only `artifactId` and `version` Is Not Enough

After a release, you might see:

```text
org.example:release-provenance-demo:jar:1.4.0
```

or the file:

```text
release-provenance-demo-1.4.0.jar
```

That information tells you **how the artifact is named**, but does not prove:

- Which **commit SHA** was the source actually taken from?
- Does the Git tag `v1.4.0` point to that exact commit?
- Which CI build produced the **specific file bytes**?
- Which Maven/JDK/plugins/dependencies were used?
- Did unit/integration/security checks actually run and PASS, or were they skipped?
- What is the SHA-256 of the JAR actually deployed?
- Is the deployed JAR identical to the JAR that was tested and approved?
- Who/what mechanism supplied the metadata, and is it authenticated?

**A version is not proof of origin.** A Maven GAV can be published incorrectly, have its file replaced in a repository that lacks an immutability policy, or be manually copied/overwritten. Similarly, `Implementation-Version: 1.4.0` in a manifest does not by itself prove the code matches the release commit.

Think in terms of a **chain of evidence**:

```text
Repository URL
     |
Git commit SHA (immutable object ID in the Git object database)
     |
Release tag v1.4.0 -> must resolve to the exact commit
     |
CI job/run ID + builder/toolchain + input sources
     |
mvn clean verify --> tests, reports, quality gates
     |
Artifact Maven GAV + JAR bytes
     |
SHA-256 digest + provenance/attestation + signature (if required by policy)
     |
Artifact repository -> deployment/production
```

Each link must have a **verifiable identifier** and a **consistent relationship**. Merely creating a table with matching strings is not enough; the links between them must be verified.

## 2. Distinguishing Identifiers

| Concept | Illustrative Example | Meaning and Limitations |
| --- | --- | --- |
| Git repository | Project remote URL | Source containing history; URL ownership/permissions can change |
| Git commit | Full object ID from `git rev-parse HEAD` | Pinpoints a Git object; length depends on the repository's object format |
| Git tag | `v1.4.0` | Release reference name; can be lightweight, annotated, or signed |
| Git tag object | Object of an annotated tag | Contains metadata/tagger/message and possibly signature; **distinct** from commit object ID |
| Maven coordinates | `org.example:release-provenance-demo:1.4.0` | Dependency/artifact name per POM/repository |
| CI build/run ID | ID issued by the CI platform | Execution identifier; distinct from commit and Maven version |
| CI run URL | Link to logs/test reports | Requires permissions/retention; may expire |
| Artifact digest | SHA-256 of **JAR bytes** | Used to verify the exact file; does not by itself prove who built it |
| Test results | JUnit XML, CI checks | Evidence of **which checks ran** in a specific run |
| Provenance | Source/build/subject relationship | May be self-declared or a signed attestation issued by a trusted builder |
| Deployment ID | ID of a deployment | Proves which version was deployed if tied to the exact digest |

In Maven, coordinates are commonly written as:

```text
groupId:artifactId:packaging:version
```

for example:

```text
org.example:release-provenance-demo:jar:1.4.0
```

When used as a dependency, the POM declares `groupId`, `artifactId`, `version`; the default packaging is usually `jar`. **Git SHA and CI run ID are not default components of a Maven GAV.** They must be recorded/attached intentionally.

### 2.1. Commit SHA vs. Commit Message and Branch Name

A branch like `main` or `release/1.4` can **keep moving** after a build. A commit message like `Prepare release 1.4.0` is not guaranteed unique. In release records, store the **full commit object ID** and repository identity; use the branch name only as supplementary information.

Do not hardcode a rule that "a commit SHA is always 40 characters long": Git repositories can use SHA-1 or SHA-256 object formats. Store the exact string returned by Git in the source environment without truncating it to "look nice in logs."

### 2.2. A Tag Is Not Necessarily a Commit Object

A **lightweight tag** is a ref pointing to an object (usually a commit). An **annotated tag** has its own tag object storing tagger/date/message; a **signed tag** adds a cryptographic signature.

Example:

```bash
git tag -a v1.4.0 -m "Release 1.4.0"
```

creates an annotated tag; whereas:

```bash
git tag -s v1.4.0 -m "Release 1.4.0"
```

creates a signed annotated tag if signing keys/trust setup are configured.

The two commands above **illustrate actively creating a release tag**, not actions you must execute when reading this lesson. Do not use `git tag -f` to silently move an already-released tag to another commit.

**Note:** signing a Git tag **differs** from signing a JAR, and both differ from **CI provenance attestation**. Signing a tag authenticates the tag object under a key; verifying a JAR built from that tag still requires evidence connecting source, builder, and artifact bytes.

## 3. Verifying the Tag Actually Points to the Built Commit

Inside the repository checked out to the intended source:

```bash
git status --porcelain
git rev-parse --verify HEAD
git rev-parse --verify "refs/tags/v1.4.0^{commit}"
```

`HEAD` is the currently checked-out commit. The expression `refs/tags/v1.4.0^{commit}` **peels an annotated tag object** to the tagged commit; it also handles refs pointing directly to a commit.

Conditions for releasing from the exact tag:

1. `git status --porcelain` is empty before building (no tracked/untracked changes outside policy).
2. The Git tag exists and resolves to a commit.
3. The commit from the tag equals **exactly** the commit at `HEAD`.
4. The remote/repository is trusted, and refs were fetched per the release process.
5. If policy requires a signed tag, the signature is verified with the exact trusted key.
6. The POM version aligns with the release tag (`v1.4.0` → Maven version `1.4.0` in the demo).

Supporting Git inspection commands:

```bash
git show --no-patch --format=fuller HEAD
git show --no-patch v1.4.0
```

For a signed annotated tag, you can run:

```bash
git tag -v v1.4.0
```

**Only use `git tag -v` as a signature check when the tag is actually signed.** An annotated tag created with `-a` without signing cannot produce a signature PASS. Verification also depends on trusted public keys/trust policy.

### 3.1. Easy-to-Miss Bug: Tag Was Built, But Pipeline Checked Out the Wrong Commit

A release job might receive an environment variable for tag `v1.4.0` yet check out the newer **tip of the `main` branch**. If the job merely writes the tag name into the manifest, the artifact may receive false provenance.

The right approach: CI checks out the exact commit referenced by the release tag, then asserts:

```text
Git HEAD == peel(refs/tags/v1.4.0)
```

**Do not trust a variable named `TAG_NAME` or `GITHUB_REF` as proof that the working tree is at the tag's commit.** Some CI environments use merge commits/temporary refs for pull-request workflows. The release job must verify the actual working checkout.

### 3.2. Post-Release Tag Integrity

A Git tag is a **ref name that can be moved** by an operator with sufficient permissions. Protect release tags on the Git hosting platform, restrict force-push/rewrites, record the commit SHA at approval time, and use signed tags if required by the organization.

When investigating historical releases, do not just run `git show v1.4.0` and assume the current ref is always what was used on release day. Cross-check the SHA recorded in CI logs/provenance and release records.

## 4. How Maven GAV, POM Version, and Tag Must Align

The lab example uses:

```xml
<groupId>org.example</groupId>
<artifactId>release-provenance-demo</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
```

Demo release convention:

```text
Git tag:           v1.4.0
Maven POM version: 1.4.0
Expected JAR:      target/release-provenance-demo-1.4.0.jar
```

**This is a project policy**, not Maven automatically inferring a tag from `<version>` or creating a Git tag on its own. By default, Maven does not enforce that a Git tag matches the project version. The team must define the rule and check it in the pipeline.

### 4.1. Why Not Put the Full SHA Into `artifactId`?

For example:

```text
release-provenance-demo-a7c1...jar
```

might be convenient for internal file storage, but complicates Maven/consumer identity. Usually you should keep **GAV as the release identifier**, and store **full source commit, build ID, SHA-256** in records alongside the artifact. If a team uses commit-derived versions, align the Maven version policy and repository layout rather than arbitrarily embedding SHAs in `artifactId` as a substitute for provenance.

### 4.2. The Same Version Can Still Contain Different Bytes

Running the command twice:

```bash
mvn clean package
mvn clean package
```

can produce identically named JARs, yet bytes/hashes can differ if timestamps, file ordering, inputs, plugin configuration, or an embedded build ID change.

Even when JARs are byte-for-byte identical, that does not by itself prove the JAR was produced in an approved CI run. The **artifact digest** must be linked to verified build/test records.

### 4.3. SNAPSHOT vs. Release

`1.4.0-SNAPSHOT` can be published multiple times with different snapshot metadata/timestamped builds depending on the repository; **a simple display GAV is not enough** to pinpoint an exact snapshot binary. When identifying a running snapshot, use the actual resolved version, repository URL, artifact digest, and CI run.

`1.4.0` is a release version; production repositories should enforce **immutable release artifacts**, rejecting uncontrolled re-uploads of different files under the same GAV. Do not rely on "an unchanging name" as an integrity check.

## 5. Build Metadata Storage Strategy: Inside vs. Outside the JAR

A practical approach splits metadata into two layers:

**Layer inside the JAR, relatively stable per source/release:**

```text
META-INF/MANIFEST.MF
    Implementation-Version: 1.4.0
    Git-Commit: <value obtained from HEAD>
    Git-Tag: v1.4.0
```

The lines above **illustrate structure**, not verified data from a real release.

**Layer outside the JAR, changing per CI run:**

```text
ci-run-id
ci-run-url
builder identity
mvn -version / JDK / OS / build image
test report paths and results
artifact SHA-256
artifact repository URL
approval/deployment references
attestation/signature references
```

Because each CI run gets a new ID, **do not accidentally embed that ID into the JAR bytes** if you want rebuilds of the same commit to yield byte-identical JARs. Keep run-specific metadata **external** and link it via the JAR's SHA-256.

### 5.1. Why Manifest Metadata Is Not "Cryptographic Proof"

Anyone who modifies a JAR can modify an unprotected manifest. A `Git-Commit: ...` in `MANIFEST.MF` **is a build-supplied label**, not self-sufficient proof that the JAR was built from that Git commit.

For stronger provenance, you need:

- CI actually checking out and verifying the commit/tag.
- Builder identity and build invocation recorded by a trusted system.
- Artifact digest recorded after build/test.
- Test results linked to **the same run and same artifact digest**.
- Appropriate attestation/signature verified against a trusted key or identity.
- Release repository and deployment verifying the digest.

**A checksum alone only detects byte changes when you already have an expected value from a trusted source.**

### 5.2. Reproducibility Trade-Off

If you embed:

```xml
<Ci-Build-Id>${ci.run.id}</Ci-Build-Id>
```

then two builds of the same commit with different run IDs **can yield different JAR hashes**. This is not necessarily wrong for every product, but it breaks byte-identical artifacts whenever the run ID changes.

That is why the lab **does not embed the CI run ID inside the JAR**. It places source identity in the manifest and run identity in an external build record, linking them via the artifact SHA-256.

## 6. Maven Java 17 Lab: JAR with Commit/Tag Source and Tests

This lesson uses a single-module project to keep artifact traceability clear.

### 6.1. File Tree

```text
release-provenance-demo/
├── pom.xml
├── src/
│   ├── main/java/org/example/release/ReleaseMain.java
│   └── test/java/org/example/release/ReleaseMainTest.java
└── audit/
    └── ArtifactAudit.java
```

`audit/ArtifactAudit.java` is an **independent inspection tool** compiled with the JDK, not main Java source packaged into the JAR. The audit tool's `.class` files sit outside the application artifact so they do not alter the artifact under inspection.

### 6.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>release-provenance-demo</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>
    <name>Release Provenance Demo</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>

        <!-- Values only for local runs before releasing from a tag -->
        <release.commit>local-unverified</release.commit>
        <release.tag>untagged</release.tag>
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
                <version>3.6.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>org.example.release.ReleaseMain</mainClass>
                            <addDefaultImplementationEntries>true</addDefaultImplementationEntries>
                        </manifest>
                        <manifestEntries>
                            <Git-Commit>${release.commit}</Git-Commit>
                            <Git-Tag>${release.tag}</Git-Tag>
                        </manifestEntries>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**What does this configuration do?**

1. Maven Compiler Plugin uses release level **17**.
2. Surefire **3.6.1** runs JUnit Jupiter tests from `src/test/java`.
3. Maven JAR Plugin **3.5.1** creates `release-provenance-demo-1.4.0.jar`.
4. `<manifest><mainClass>...` makes the JAR runnable via `java -jar`.
5. `<addDefaultImplementationEntries>true</addDefaultImplementationEntries>` adds implementation metadata, including `Implementation-Version`.
6. `<manifestEntries>` adds `Git-Commit` and `Git-Tag` via Maven Archiver; header names contain hyphens so use the exact XML element names shown.
7. `release.commit=local-unverified` and `release.tag=untagged` are **markers of a local build**, **not eligible for release**. Release CI **must** override them with verified Git values before publishing.
8. `project.build.outputTimestamp` helps stabilize entry timestamps in packaging plugins that support reproducible builds; it **does not by itself guarantee identical hashes across all environments**.

**Note:** Maven does not automatically read the Git SHA into `${release.commit}`. In the demo, these are **plain Maven properties** that must be supplied via `-D` from verified Git values; there is no automatic Git plugin in the POM.

### 6.3. `src/main/java/org/example/release/ReleaseMain.java`

```java
package org.example.release;

public final class ReleaseMain {
    private ReleaseMain() {
    }

    public static String message() {
        return "release-provenance-demo: OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

The class has no runtime dependencies outside the JDK. It has `main`, matching `Main-Class` in the manifest.

### 6.4. `src/test/java/org/example/release/ReleaseMainTest.java`

```java
package org.example.release;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ReleaseMainTest {
    @Test
    void messageIsStable() {
        assertEquals("release-provenance-demo: OK",
                ReleaseMain.message());
    }

    @Test
    void messageHasExpectedPrefix() {
        assertTrue(ReleaseMain.message()
                .startsWith("release-provenance-demo:"));
    }
}
```

The two tests check a value property and a format property. A real project must have real tests for business logic, API compatibility, and integration/security checks per release policy; this demo uses 2 tests only to illustrate **linking build results**.

### 6.5. Local Build Before Tagging

From the project directory:

```bash
java -version
javac -version
mvn -version
mvn -B clean verify
```

If tools/dependencies resolve and tests PASS, the outputs include:

```text
target/classes/org/example/release/ReleaseMain.class
target/test-classes/org/example/release/ReleaseMainTest.class
target/release-provenance-demo-1.4.0.jar
target/surefire-reports/TEST-org.example.release.ReleaseMainTest.xml
```

Expected test summary line:

```text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
```

This is **the test result snippet to verify**, not the entire Maven console log.

Run the JAR:

```bash
java -jar target/release-provenance-demo-1.4.0.jar
```

**Exact stdout:**

```text
release-provenance-demo: OK
```

Because this is a local build without passing a Git SHA, the manifest will contain the headers:

```text
Git-Commit: local-unverified
Git-Tag: untagged
```

**Never release an artifact carrying those two local values as an attested release.** The default values are only to let learners build the example independently before having a Git repository/tag.

### 6.6. `audit/ArtifactAudit.java`: Reading Manifest and Computing SHA-256

This is a **complete Java 17 utility** taking a JAR path and two expected values, checking `Git-Commit` and `Git-Tag`, and printing `Main-Class`, `Implementation-Version`, and checksum.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.jar.Attributes;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public final class ArtifactAudit {
    private ArtifactAudit() {
    }

    private static String sha256(Path file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream in = Files.newInputStream(file)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = in.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            System.err.println(
                    "Usage: ArtifactAudit JAR EXPECTED_COMMIT EXPECTED_TAG");
            System.exit(2);
        }

        Path jarPath = Path.of(args[0]);
        String actualCommit;
        String actualTag;
        String mainClass;
        String implementationVersion;

        try (JarFile jar = new JarFile(jarPath.toFile())) {
            Manifest manifest = jar.getManifest();
            if (manifest == null) {
                throw new IllegalStateException("Missing JAR manifest");
            }
            Attributes attributes = manifest.getMainAttributes();
            mainClass = attributes.getValue("Main-Class");
            implementationVersion = attributes.getValue(
                    "Implementation-Version");
            actualCommit = attributes.getValue("Git-Commit");
            actualTag = attributes.getValue("Git-Tag");
        }

        if (!args[1].equals(actualCommit)) {
            throw new IllegalStateException(
                    "Git-Commit does not match expected source");
        }
        if (!args[2].equals(actualTag)) {
            throw new IllegalStateException(
                    "Git-Tag does not match expected release tag");
        }

        System.out.println("Main-Class=" + mainClass);
        System.out.println("Implementation-Version="
                + implementationVersion);
        System.out.println("Git-Commit=" + actualCommit);
        System.out.println("Git-Tag=" + actualTag);
        System.out.println("SHA-256=" + sha256(jarPath));
        System.out.println("Metadata match: PASS");
    }
}
```

Compile the **audit utility outside the main Maven artifact**:

```bash
javac audit/ArtifactAudit.java
```

At the project root, after a local build:

```bash
java -cp audit ArtifactAudit target/release-provenance-demo-1.4.0.jar local-unverified untagged
```

Expected first/last lines:

```text
Main-Class=org.example.release.ReleaseMain
Implementation-Version=1.4.0
Git-Commit=local-unverified
Git-Tag=untagged
SHA-256=...  (64 hexadecimal characters of the actual JAR)
Metadata match: PASS
```

The `SHA-256=...` line in the block above is **illustrative**, not literal predictable stdout. The real tool prints **64 hexadecimal characters** after `=`. The value depends on the final artifact bytes. The remaining lines are deterministic from the demo POM/arguments.

**Important limitation:** this utility compares **metadata inside the JAR against user-supplied expected values**. It does not verify the Git repository, signatures, CI logs, or trust chain. If someone supplies fake expected values, the tool can still report `Metadata match: PASS`. Combine it with the CI source steps below.

### 6.7. Why Read the Manifest Using the Java API?

Manifest files follow the Java JAR specification: a long header can wrap across byte boundaries using continuation lines. Do not parse `MANIFEST.MF` with naive text-line rules like "each line is one header."

`JarFile.getManifest()` together with `Attributes.getValue()` reads **logical header values**, avoiding errors from wrapped continuation lines. Having the utility print the Git SHA reads directly from the **packaged JAR artifact**, rather than relying on the workspace source POM.

## 7. Building a Release Artifact from a Verified Git Commit/Tag

### 7.1. Bash Commands for Linux/macOS

Assume the repository contains the demo POM and **tag `v1.4.0` already exists**. Run from the repository root; this is a release script that **verifies conditions and then builds**, without creating or pushing tags itself.

```bash
set -euo pipefail

TAG=v1.4.0
COMMIT="$(git rev-parse --verify HEAD)"
TAG_COMMIT="$(git rev-parse --verify "refs/tags/$TAG^{commit}")"

if [ -n "$(git status --porcelain)" ]; then
  echo "Refuse release: working tree is dirty" >&2
  exit 1
fi

if [ "$COMMIT" != "$TAG_COMMIT" ]; then
  echo "Refuse release: HEAD is not the tag commit" >&2
  exit 1
fi

mvn -B -ntp -Drelease.commit="$COMMIT" \
    -Drelease.tag="$TAG" clean verify

javac audit/ArtifactAudit.java
java -cp audit ArtifactAudit \
    target/release-provenance-demo-1.4.0.jar "$COMMIT" "$TAG"
```

In Windows WSL/Bash with `sha256sum`:

```bash
sha256sum target/release-provenance-demo-1.4.0.jar
```

**Preconditions before running:** the tag truly belongs to the checked-out repository and the working tree is clean. If the script stops at `git rev-parse`, `git status`, or Maven tests, the pipeline must halt and **not publish**.

### 7.2. Windows PowerShell

Equivalent example run from the project root in PowerShell:

```powershell
$tag = "v1.4.0"
$commit = (git rev-parse --verify HEAD).Trim()
if ($LASTEXITCODE -ne 0) {
    throw "Cannot resolve HEAD"
}

$tagRef = "refs/tags/" + $tag + "^{commit}"
$tagCommit = (git rev-parse --verify $tagRef).Trim()
if ($LASTEXITCODE -ne 0) {
    throw "Cannot resolve release tag"
}

$changes = git status --porcelain
if ($LASTEXITCODE -ne 0) {
    throw "Cannot inspect Git working tree"
}
if ($changes) {
    throw "Refuse release: working tree is dirty"
}
if ($commit -ne $tagCommit) {
    throw "Refuse release: HEAD is not tag commit"
}

mvn -B -ntp "-Drelease.commit=$commit" "-Drelease.tag=$tag" clean verify
if ($LASTEXITCODE -ne 0) {
    throw "Maven build or tests failed"
}

javac audit/ArtifactAudit.java
if ($LASTEXITCODE -ne 0) {
    throw "Audit tool compilation failed"
}

java -cp audit ArtifactAudit target/release-provenance-demo-1.4.0.jar $commit $tag
if ($LASTEXITCODE -ne 0) {
    throw "Artifact metadata audit failed"
}

Get-FileHash -Algorithm SHA256 target/release-provenance-demo-1.4.0.jar
```

**PowerShell `Get-FileHash` and Bash `sha256sum` both compute the SHA-256 of file bytes**. Output formatting differs, but the hex digest must match for identical file bytes. `Get-FileHash` returns an object with a `Hash` property; ignore case differences when comparing if appropriate.

### 7.3. Expected Manifest After Building from a Tag

Because Maven receives `-Drelease.commit` and `-Drelease.tag`, the JAR has:

```text
Implementation-Version: 1.4.0
Git-Commit: <actual full commit object ID from Git>
Git-Tag: v1.4.0
Main-Class: org.example.release.ReleaseMain
```

This is a logical display, **not a raw manifest required to preserve line order**. Java Archiver may add other headers and wrap overly long headers. Use `ArtifactAudit` to check logical values.

### 7.4. Preventing Tag Mix-Ups Due to Wrong POM Version

The demo keeps POM `1.4.0` and tag `v1.4.0`. In a real system you need a **version-matching gate**: extract `project.version` from the effective POM and compare it against the tag convention, for example:

```bash
mvn -N -q -DforceStdout help:evaluate -Dexpression=project.version
```

Expected output from the demo:

```text
1.4.0
```

When a project uses CI-friendly `${revision}`, compare **effective version and published POM** per process (which may require flattening). Do not rely on the JAR filename or tag to guess the POM version unverified.

## 8. Build/Test Results Must Bind to the **Same Artifact Digest**

A useful release report needs at least:

| Field | Desired Trusted Source |
| --- | --- |
| `repository` | Canonical repository URL from CI checkout configuration |
| `commit` | Full Git object ID of the actually checked-out source |
| `tag` | Release ref resolved/verified to the commit |
| `artifactGav` | Effective POM GAV and repository artifact path |
| `artifactSha256` | SHA-256 computed on **the final JAR file** after packaging |
| `ciRunId`, `ciRunUrl` | Assigned by the CI platform, not freely filled in by users |
| `builder` | CI runner image/VM/toolchain identity |
| `toolchain` | `mvn -version`, `java -version`, OS, build image digest |
| `tests` | Names/counts/status and XML report paths from **the current run** |
| `gates` | Unit tests, integration tests, dependency scan, static checks... |
| `buildStatus` | Success/failure based on CI exit code and gates |
| `artifactRepositoryUrl` | Where it was published and ability to read bytes back |
| `approval` | Release approval/change record, if required |
| `attestation` | Signature, builder attestation, provenance reference if present |

**Do not write `tests=PASS` just because `mvn site` generated a green HTML report.** With Maven Surefire, store the XML report at:

```text
target/surefire-reports/TEST-org.example.release.ReleaseMainTest.xml
```

and the CI job concludes PASS from exit code, test count, XML failures/errors/skipped, and other quality gates.

### 8.1. Test Result Data Can Be Stale

If a build does not run `clean`, XML files may belong to a previous run. If tests are skipped, the project can still package successfully; if CI loads a cached report, it can confuse it with current results.

A release pipeline should:

1. Check out the tag's commit into a clean workspace.
2. Run `mvn -B clean verify` without skipping tests.
3. Store test XML/logs under the **current CI run ID**.
4. Fail if executed test count is below the policy threshold.
5. After the build PASSes, compute the SHA-256 of the produced JAR.
6. Bind that hash to the CI run/test summary and source commit/tag.
7. Publish **the exact file that was verified**, rather than rebuilding arbitrarily and assuming identical bytes.
8. If signing/attestation is used, perform it per policy with the artifact digest and trusted identity.

### 8.2. An External Evidence File Outside the JAR

You can create a **simple text record** as an example (not SLSA standard or signed attestation) in Bash after tests PASS:

```bash
ARTIFACT=target/release-provenance-demo-1.4.0.jar
SHA256="$(sha256sum "$ARTIFACT" | cut -d ' ' -f1)"

{
  printf 'artifact_gav=%s\n' "org.example:release-provenance-demo:jar:1.4.0"
  printf 'artifact_sha256=%s\n' "$SHA256"
  printf 'source_commit=%s\n' "$COMMIT"
  printf 'source_tag=%s\n' "$TAG"
  printf 'ci_run_id=%s\n' "${CI_RUN_ID:-local-manual}"
  printf 'surefire_xml=%s\n' \
      "target/surefire-reports/TEST-org.example.release.ReleaseMainTest.xml"
  printf 'build_result=%s\n' "verify-command-succeeded"
} > target/release-evidence.txt
```

Conditions: `COMMIT` and `TAG` were set/verified as in section 7, `sha256sum` is available, and Maven `verify` exited with code 0. If CI uses a different ID variable, the pipeline must map it to `CI_RUN_ID` accurately. **`local-manual` only marks a local manual run**, and must not be accepted as an attested CI run.

The record at `target/release-evidence.txt` enables basic lookup. However, **its contents can be edited by anyone with file write access**; therefore do not call it a **trusted attestation**. When strong chain-of-custody is needed, require the CI platform to produce signed attestations and enforce policy verification.

### 8.3. Where Should Evidence Be Stored?

A sensible layout:

```text
release record / artifact repository / CI artifacts:
  release-provenance-demo-1.4.0.jar
  release-provenance-demo-1.4.0.pom
  release-provenance-demo-1.4.0.jar.sha256
  source-commit.txt
  build-evidence.json or .txt
  tests/TEST-*.xml
  build-toolchain.txt
  signed-attestation (if required by policy)
```

The directories/filenames above are an **example structure**, not files Maven automatically generates. POM/JAR are created and deployed by Maven; the remaining evidence requires separate **CI/release tooling** management.

Do not place private deployment tokens, private keys, or secret environment values into published evidence.

## 9. SHA-256: Identifies Bytes, Does Not by Itself Prove Legitimacy

With Bash on Linux/macOS:

```bash
sha256sum target/release-provenance-demo-1.4.0.jar
```

With PowerShell on Windows:

```powershell
(Get-FileHash -Algorithm SHA256 `
    target/release-provenance-demo-1.4.0.jar).Hash
```

Both tools produce identical digests when input bytes are identical. SHA-256 changes only when bytes change, assuming the hash function is used properly.

### 9.1. Verifying After Downloading an Artifact

Once you have an expected digest from a trusted release record, download the JAR from the repository and then:

1. Compute the SHA-256 of the **downloaded file**.
2. Compare against the expected digest using hex comparison.
3. Inspect the manifest to verify commit/tag metadata.
4. Verify the published POM/GAV/version and dependency graph.
5. Verify provenance/signatures, builder identity, and build policy.
6. Run appropriate smoke tests or binary checks on the actual deployed file.

Do not compare only the filename or `Implementation-Version`.

### 9.2. Limitations of Checksum Files Stored Next to the JAR

If an attacker has permission to replace **both the JAR and the `.sha256` file** in the same location, comparing those two files can still PASS. The expected digest must come from a source with trust/integrity independent of that channel, such as a verified signed release manifest/attestation or a protected release system.

**A hash guarantees equality against input bytes**, not authorship or build origin.

### 9.3. JAR Signing vs. Attestation Signing

- **JAR signing**: authenticates a JAR via the JAR signature/certificate mechanism (when used).
- **Git tag signing**: protects a tag object with a signature.
- **Provenance attestation**: states which artifact digest was created by which builder from which inputs and parameters.
- **Checksums**: identify bytes.

These mechanisms can **complement** each other, but do not replace each other and must not be treated as equivalent.

## 10. How Reproducible Builds Relate to Commit Provenance

A build is **reproducible** when the same source, inputs, environment, and instructions produce **byte-for-byte identical** artifacts under defined conditions. This provides a way to verify the source-to-binary link by rebuilding.

Apache Maven recommends using:

```xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

along with plugins supporting reproducible outputs. The demo already declares this property.

**However:** a fixed timestamp is **not enough** if unpinned factors remain, such as:

- Different compiler/JDK versions or OSes.
- Changing versions of Maven plugins/dependencies.
- Archive entry ordering.
- Generated content carrying the current timestamp.
- Artifacts embedding absolute paths, usernames, or random values.
- Locale/timezone-dependent resource filtering.
- Changing CI run IDs or build timestamps embedded inside the JAR.
- Overwritten/unpinned snapshot dependencies.

### 10.1. Why Not Embed the CI Run ID in the Demo Manifest?

Suppose the same commit/tag is rebuilt twice with CI IDs `run-201` and `run-202`. If the build packages `Ci-Run-Id` into the JAR, the two JARs differ in bytes solely because the ID differs.

Putting **source/release** metadata inside the JAR (`Git-Commit`, `Git-Tag`, version) and **run-specific** metadata in sidecars/attestations improves rebuildability. You still need to check for other non-deterministic sources.

### 10.2. How to Check Maven Reproducibility

The Apache Maven Reproducible Builds Guide suggests using the Maven Artifact Plugin to check the build plan and compare results across builds, for example:

```bash
mvn clean install
mvn clean verify artifact:compare
```

This is an **advanced workflow** depending on the current Maven Artifact Plugin version/resolution. In production CI, pin the specific plugin version and align with organizational configuration. Comparing twice locally **is not strong proof** of independent reproducibility on another machine.

Stronger verification is **rebuilding from the exact commit/tag in an independent environment**, comparing the rebuilt artifact's SHA-256 against the published digest, and comparing toolchain/dependency inputs. If they differ, analyze buildinfo, timestamps, archive contents, and source inputs.

### 10.3. Watch Out for Maven Version Changes Over Time

For the **Maven 3.9.x** lab, setting `project.build.outputTimestamp` explicitly in the POM clarifies intent. Newer Maven versions may change default reproducible mode behavior; still check the **exact Maven major/minor and plugin versions**. Do not assume from a single passing build that artifacts will automatically be reproducible everywhere.

## 11. SLSA Provenance and in-toto Attestation: When Stronger Proof Is Needed

Large-scale releases should consider **SLSA provenance** or in-toto attestations generated by a trusted build platform, especially under supply-chain security requirements.

In SLSA provenance v1.x, key concepts include:

- **Subject**: artifact(s) identified by digest, e.g., SHA-256.
- **Build definition**: build type, external parameters, resolved dependencies.
- **Run details**: builder identity, execution metadata, byproducts.
- **Source dependency**: repository/commit recorded with an appropriate immutable digest/ref.
- **Attestation**: a signable statement consumers can verify for origin and integrity.

A hand-written file:

```text
commit=...
build=...
sha256=...
```

**does not automatically become valid SLSA provenance**. To claim SLSA conformance, use the proper schema, producer/trust requirements, and verify signatures/policies at the chosen assurance level.

### 11.1. Who Is Trusted to Generate Provenance?

Do not trust a script running in an unprotected job to label itself "trusted builder" and write a JSON file. Provenance is meaningful when:

- The build platform identity is authenticated.
- Inputs/build recipe are recorded accurately.
- Artifact digests come from actual outputs.
- The statement is signed or protected by an appropriate mechanism.
- Consumers verify signer identity, source repository, ref/commit, and build policy.

A Maven POM can provide configuration/metadata, but **cannot by itself issue** strong attestations merely from `mvn package`.

### 11.2. Verification Chain in a Release Pipeline

A standardized workflow might include:

```text
Protected, signed release tag (if required by policy)
     |
Trusted CI checks out exact Git commit
     |
Build/test in controlled environment
     |
Final Maven artifact bytes
     |
SHA-256
     |
Trusted provenance attestation keyed by that digest
     |
Immutable artifact repository / controlled deployment
     |
Consumer verifies digest, signature, and policy
```

Organizations may choose different assurance levels. For individual labs, manifest + Git gates + SHA + test XML form the foundation. Production requires protecting release identities and the release chain per actual requirements.

## 12. Maven Install, Deploy, and Artifact Repository

`mvn package` creates the JAR in `target/`; `mvn install` installs artifacts into the local repository; `mvn deploy` publishes Maven artifacts to the configured remote repository.

POM syntax may include:

```xml
<distributionManagement>
    <repository>
        <id>releases</id>
        <url>https://repo.example.invalid/maven/releases</url>
    </repository>
    <snapshotRepository>
        <id>snapshots</id>
        <url>https://repo.example.invalid/maven/snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

This is an **illustrative fragment**; the `.invalid` domain intentionally points to no real repository and **is not in the lab POM**. Release deployment requires a real URL, credentials in `settings.xml`/secret manager, and proper approval.

**Do not place passwords, access tokens, or private keys directly in the POM.**

### 12.1. Why `deploy` Can Break the Traceability Chain

If CI has two jobs:

```text
Job A: mvn clean verify      → tests JAR A
Job B: mvn clean deploy      → rebuilds JAR B
```

then you must **prove A and B have identical bytes**. Without a reproducibility check, `Job B` can upload a different file than the one tested/approved.

Better design:

- Build once, test that artifact, compute its digest.
- Retain the JAR/POM/evidence as controlled CI artifacts.
- Publish the exact JAR that was built/tested; or
- If rebuilding is unavoidable, compare the hash against the tested artifact and fail on mismatch.

### 12.2. `deploy` Does Not Provide Test Provenance by Itself

The Maven Deploy Plugin handles publishing artifacts and POMs per `distributionManagement`; it **does not automatically generate** a full report of Git SHA/tag/test results/CI run policy. Those details must be added by the pipeline.

In the release record, store GAV, original JAR SHA-256, POM SHA-256, source commit, CI run link, test summary, and attestation reference. Name/version alone is not enough.

### 12.3. Rollbacks Also Need Provenance

When rolling back, do not pick a version string from memory. Select a **previously deployed and approved artifact digest**; verify its source commit/tag, CI build, tests, config compatibility, and vulnerability status per policy.

A release tag may still exist in Git while the artifact repository has been overwritten or purged. Therefore manage **artifact byte and deployment history** as separate release data.

## 13. Reference CI Workflow from Tag Creation to Deploy

A pipeline can be divided into stages:

| Step | Action | Blocking Condition |
| --- | --- | --- |
| 1. Trigger | Accept only protected release tags | Triggered from PR or non-release branch |
| 2. Checkout | Fetch ref, check out exact commit | Fails to resolve tag or does not match HEAD |
| 3. Verify source | Clean tree, review/signature policy | Dirty/unsigned tag fails policy |
| 4. Version gate | POM version vs. tag | `v1.4.0` does not match `1.4.0` |
| 5. Build | Pinned JDK/Maven/plugins, `clean verify` | Non-zero exit code |
| 6. Test QA | Read Surefire/Failsafe XML, quality gates | Tests missing/skipped/failed outside policy |
| 7. Artifact QA | Read manifest, compute SHA-256 | Wrong metadata, missing main JAR, hash unrecorded |
| 8. Record evidence | Link commit, tag, run ID, digest, tests | Missing source/run/digest |
| 9. Sign/attest | Trusted builder signs per policy | Fails identity/signature verification |
| 10. Publish | Exact file bytes to immutable release repo | Upload error or repository digest differs |
| 11. Deploy | Exact approved digest | Mismatch between approved and deployed |
| 12. Audit/rollback | Retain evidence and retrieval | Logs/artifacts lack retention |

**No single Maven command performs all 12 steps.** Maven handles the appropriate build/test/package/deploy parts; Git/CI/artifact registry/provenance tooling coordinate the rest.

### 13.1. Do Not Confuse Job Success with Tests PASS

If CI runs `mvn clean package -DskipTests`, the job may be green, yet Surefire did not run tests. If Failsafe is not bound to `integration-test`/`verify`, integration tests may also not have run.

The release record should log **actuals**: executed test count, failures, errors, skips, test suite names, quality gates, and statuses. Do not infer total test count from HTML file counts or just a `BUILD SUCCESS` log line.

### 13.2. Source Repo Metadata and Maven Artifact Versions Must Be Consistent

In a multi-module mono-repo, multiple JARs can come from the same commit with **different GAVs**. Each artifact should have its own digest recorded in the release manifest/evidence. Do not use a single SHA-256 to represent all JARs.

Similarly, a Maven aggregator/parent POM may be published as a **`packaging=pom`** artifact; though it produces no JAR, it has published POM bytes requiring proper version and provenance.

### 13.3. Lock Source and Binaries in the Same Release Manifest

Ideally, the release record specifies:

```text
source: repository + immutable commit
release: tag + version
build: CI run ID + builder + parameters
quality: test results + pass/fail gates
outputs: every artifact GAV + SHA-256
publication: repository URL + upload verification
deployment: environment + deployed SHA-256
```

A single summary row in a dashboard cannot replace full evidence if it does not link to underlying records and verifiable hashes.

## 14. Handling Real-World Scenarios

### 14.1. Production Artifact Has Correct `Git-Commit` But CI Run Cannot Be Found

CI logs may have expired retention, the artifact may have been copied manually, the manifest edited post-build, or the build run outside a trusted system. Check the release registry, deployment record, artifact digest, and attestation. **A matching commit label does not prove CI ever ran tests.**

Long-term solution: retain release evidence/attestations long enough and key them by artifact SHA.

### 14.2. Git Tag Has Same Version But Points to a Different Commit

Someone may have retagged after release or the job checked out the wrong ref. **Do not** continue publishing just because the Maven version is still `1.4.0`. Compare the SHA saved in the release record against the currently peeled tag and the job's commit. On mismatch, block the release and investigate.

### 14.3. Two CI Runs of the Same Tag Yield Two Different Checksums

A run ID/timestamp may be embedded in the JAR, a snapshot dependency changed, JDK/compiler/plugins differed, generated resources included the current time, or the build is non-deterministic. Compare manifests, archive entries, plugin versions, toolchains, and input artifacts. **Do not assume either is malicious by default**, but never ignore a mismatch.

### 14.4. Maven Build PASSes But No Test XML Is Found

There may be no tests, wrong test naming, skipped tests, a broken Surefire provider, or reports written to a different configured directory. Check `target/surefire-reports`, Surefire logs, and test counts. **Do not report release quality gate PASS** when policy requires tests without evidence.

### 14.5. Same GAV But JARs in Two Repositories Have Different Hashes

This indicates repository divergence/overwrite or artifacts created by two different workflows. Determine the **approved digest** and inspect the deployed repositories. Do not rely on the filename `artifactId-version.jar`.

### 14.6. Manifest `Git-Commit` Displays a Short SHA

Short SHAs are convenient to read but increase collision risk in large repositories; release records should store the **full object ID**. UIs may display a prefix, while APIs/evidence should preserve the full Git identifier.

### 14.7. JAR Is an Uber/Fat JAR Processed by Shade

The final artifact can **differ from the regular JAR**. If the build uses Shade/Assembly, checksums and provenance must be computed on **the exact published/deployed file**, not an intermediate `target/original-...jar` or unshaded main JAR. Inspect the final manifest as well, since Shade transformers can modify or replace metadata from source JARs.

### 14.8. Tag Is Signed But JAR Is Not Signed

This can happen: a tag signature only authenticates the tag object, not the JAR bytes. If policy requires signed artifacts, sign the artifact or attestation at the proper step and verify after packaging. Do not infer "Git tag signed ⇒ Maven JAR signed."

### 14.9. Checksums Match But Build Logs Differ

If JAR bytes are identical, differences in run duration, runner ID, or non-output-affecting details are normal. Reproducibility targets artifact bytes, not identical log lines. You must still verify that each run satisfied test/approval policies.

### 14.10. Git Repo Has Submodules or Generated Sources

The top-level repo's Git commit ID is insufficient to describe all inputs if the build relies on submodules, external downloads, generated code, Git LFS objects, or private dependencies. Build records/provenance must capture **resolved dependencies** and key input digests/refs. Never claim "one repo SHA is enough" for every build system.

## 15. Troubleshooting

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| JAR records `local-unverified` | CI did not pass Git properties | Verify Git, pass `-Drelease.commit` |
| JAR records `untagged` during release | Tag not passed or built from branch | Halt release, check tagged checkout |
| Tag does not point to HEAD | Wrong commit/ref checkout or tag moved | Compare `git rev-parse HEAD` with peeled tag |
| `git tag -v` fails | Tag unsigned/untrusted key/bad signature | Check tag policy and trusted keys |
| JAR version differs from tag name | POM/CI version mismatch | Block publish, read `project.version` |
| `java -jar` reports no main manifest attribute | `Main-Class` not set or wrong JAR run | Check `maven-jar-plugin`, final artifact |
| `ArtifactAudit` reports mismatch | Manifest metadata differs from expected | Check CLI properties, checkout, exact file |
| `ArtifactAudit` shows different SHA from release record | File bytes changed or wrong record | Do not deploy, investigate source |
| `mvn package` produces JAR but tests did not run | Skipped/no tests/plugin config | Check Surefire XML, summary |
| Surefire XML has stale data | Reused target/cache | `mvn clean verify`, audit timestamps |
| Right GAV but different hash in prod | Repository overwrite, wrong file copied | Compare release digest with deployed binary |
| Rebuilding same tag yields different hash | Timestamp/build ID/snapshot/toolchain | Reproducible build investigation |
| CI run link returns 404 | Retention or access permissions | Store independent long-term evidence |
| Manifest contains short commit SHA | Script used short hash | Use `git rev-parse --verify HEAD` |
| Site report shows PASS but build failed | Stale HTML report or unbound quality gate | Current run result/exit code/test XML |
| Deployed artifact missing POM | Uploading individual file omitted Maven metadata | Check published POM and GAV |
| Snapshot changes bytes with same version | Snapshot lifecycle/repository semantics | Record timestamped version and specific digest |
| Signed tag but unattested artifact | No attestation/JAR signature | Verify artifact provenance separately |
| Audit ran on unshaded JAR | Wrong output selected | Hash and audit the actual published JAR |
| Release build took `main` instead of tag | CI checked out wrong ref | Gate `HEAD == peeled tag` |
| CI job red yet release still published | Missing workflow conditions | Fail closed if gates have not PASSed |
| `mvn deploy` rebuilt different artifact from tested one | Two jobs packaged separately | Promote exact file or compare digests |
| Provenance file says "trusted" but is unsigned | Self-declared metadata file | Use trusted builder and verify identity/signature |
| External dependency changed | Version range/snapshot/unpinned | Pin inputs, record resolved dependency digests |

### 15.1. Repeatable Debugging Workflow

1. Identify the **actual deployed artifact file**.
2. Compute its SHA-256 and compare against the release record.
3. Read manifest `Git-Commit`/`Git-Tag` of that exact file.
4. Peel the Git tag and check the commit in the release record.
5. Retrieve CI run ID/URL, source checkout SHA, `mvn -version`.
6. Read the test XML from that exact run, test count, and quality gates.
7. Compare GAV/POM version with the tag/repository path.
8. Inspect artifact repository upload history/digest.
9. If higher assurance is needed, verify signed provenance/attestation policy.
10. Only when all links hold should you conclude the artifact matches the tested release.

## 16. Self-Check Questions

**1.** Does Maven `1.4.0` by itself prove a Git commit?  
**Answer:** No. Maven version is a coordinate, not cryptographic source provenance.

**2.** Why is a full commit object ID required?  
**Answer:** To pinpoint the exact commit, avoiding moving branches/refs or short SHAs.

**3.** How do `git tag -a` and `git tag -s` differ?  
**Answer:** Both create annotated tags; `-s` signs the tag object with a signing key.

**4.** Why peel a tag with `^{commit}`?  
**Answer:** To get the commit behind an annotated/lightweight tag, avoiding confusing the tag object ID with the commit ID.

**5.** Does Maven automatically look up `Git-Commit` in the manifest from Git?  
**Answer:** Not in the demo; the pipeline must pass `-Drelease.commit` after verifying Git.

**6.** Why keep the CI run ID in an evidence file outside the JAR?  
**Answer:** The run ID changes on every run; embedding it in the JAR changes bytes/hashes even for identical source.

**7.** Does `Git-Commit` in the manifest prove the artifact is legitimate?  
**Answer:** No; the header is self-reported metadata requiring a trusted build chain/attestation.

**8.** What is SHA-256 used for?  
**Answer:** Identifying and comparing exact artifact bytes.

**9.** If an attacker modifies both the JAR and the adjacent checksum, does the checksum verify the author?  
**Answer:** No; you need an expected digest from a trusted source or a signature/attestation.

**10.** Does `mvn clean verify` automatically prove all tests ran?  
**Answer:** No; check skip flags, test count, Surefire/Failsafe XML, and quality gates.

**11.** Why save the CI run URL?  
**Answer:** To access logs, evidence, and the checks that ran; requires appropriate retention and access permissions.

**12.** How do you confirm a production file is the QA-approved build?  
**Answer:** Compare the production artifact's SHA-256 against the digest recorded and approved after QA, along with provenance.

**13.** Can a release tag be moved?  
**Answer:** Yes, if someone has permission to modify refs; protect tags and record the commit SHA at release time.

**14.** Does signing a tag mean the JAR is signed?  
**Answer:** No. They authenticate different objects.

**15.** What does a different hash from rebuilding the same commit mean?  
**Answer:** Investigate non-deterministic inputs/toolchains/metadata rather than assuming either artifact is trustworthy.

**16.** Does the same artifact GAV guarantee identical JAR bytes?  
**Answer:** No, if the repository allows overwrites or build inputs differ.

**17.** Is SLSA provenance just a text file containing `commit` and `sha256`?  
**Answer:** No; it requires statement schemas, builder identity, and policy verification.

**18.** Why publish the QA-verified JAR instead of rebuilding in a deploy job?  
**Answer:** To ensure deployed bytes are the tested/approved bytes; if rebuilt, hash equality must be verified.

**19.** Should a multi-module mono-repo store one shared SHA-256?  
**Answer:** No. Each artifact's bytes have their own digest; they may share the same source commit.

**20.** Which situations leave provenance incomplete despite a matching Git SHA?  
**Answer:** Uncontrolled external dependencies, submodules, generated sources, build containers, toolchains, and artifact publication.

## 17. Traceable Maven Release Checklist

- [ ] Release triggered from a protected tag or approved workflow.
- [ ] Git checked out the exact commit pointed to by the tag.
- [ ] Working tree is clean; dependencies are controlled.
- [ ] Release tag is protected; signature verified if required by policy.
- [ ] Maven GAV/project version matches release tag convention.
- [ ] JDK/Maven/plugin versions and build image are recorded.
- [ ] No unpinned SNAPSHOT/dynamic dependencies in release if forbidden by policy.
- [ ] `mvn clean verify` succeeded without skipping mandatory checks.
- [ ] Surefire/Failsafe XML from the exact run has expected test count/status.
- [ ] Final artifact JAR has expected `Implementation-Version`, `Git-Commit`, `Git-Tag`.
- [ ] No JAR with `local-unverified`/`untagged` is released.
- [ ] SHA-256 computed on **the final file to be published/deployed**, not intermediates.
- [ ] CI run ID/URL linked to commit/tag/GAV/digest and test evidence.
- [ ] Run-specific metadata kept outside the JAR if reproducibility is required.
- [ ] Signed provenance/attestation generated if required by supply-chain policy.
- [ ] Expected checksum/attestation stored in a trusted channel.
- [ ] Release repository forbids arbitrary overwrites of the same GAV.
- [ ] Published artifact re-downloaded/byte-compared when needed.
- [ ] Deployment uses the exact tested/approved digest.
- [ ] Release/rollback history and retention are sufficient for audit.
- [ ] No secrets, signer keys, or private tokens exposed in manifest/evidence.
- [ ] Test logs and provenance retained longer than the incident traceability window.

## 18. Official Documentation and Reference Standards

1. [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html) — artifact coordinates, versions, dependencies.
2. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — `package`, `verify`, `install`, `deploy`.
3. [Apache Maven JAR Plugin — Manifest Customization](https://maven.apache.org/plugins/maven-jar-plugin/examples/manifest-customization.html) — Main-Class and custom archive manifest.
4. [Apache Maven Archiver — Manifest Entries](https://maven.apache.org/shared/maven-archiver/examples/manifestEntries.html) — custom `manifestEntries`.
5. [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) — `outputTimestamp`, build plan, and compare.
6. [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html) — `distributionManagement`, artifact repository.
7. [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/) — test execution and XML reports.
8. [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse) — full commit ID, `^{commit}` peel syntax.
9. [Git — git-tag](https://git-scm.com/docs/git-tag) — annotated/signed tags, verify.
10. [SLSA — Build Provenance v1](https://slsa.dev/spec/v1.1/provenance) — subject digest, build definition, run details, builder.
11. [in-toto — Attestation Statement](https://github.com/in-toto/attestation/blob/main/spec/v1/statement.md) — statement subject/predicate structure.
12. [Java SE 17 — JarFile](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/jar/JarFile.html) — reading manifest entries from packaged JAR.
13. [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html) — SHA-256 digest.
14. [Java SE 17 — HexFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html) — converting digest bytes to hex.

**Conclusion:** **Commit SHA** identifies the Git source; **tag** identifies the release milestone (and must resolve to that commit); **Maven GAV** identifies the artifact in the repository; **CI run/test reports** describe the build and testing quality; **SHA-256** identifies exact file bytes. Only by connecting and **verifying** all of these — ideally with trusted provenance/attestation — can you state that a released or deployed artifact truly corresponds to the approved code and build.
