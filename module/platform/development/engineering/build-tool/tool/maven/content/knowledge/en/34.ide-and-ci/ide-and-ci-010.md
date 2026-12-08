# Build Once and Promote the Exact Artifact Through Release Stages

> **Group: IDE and CI — Build Tool Maven.** This lesson presents the *build once, promote many* principle: compile and test a single Maven artifact, then preserve the exact **bytes** of that artifact as it moves across verification gates, repositories, and deployment environments. The goal is to prove **what runs in production is identical to what was tested and approved**, rather than merely sharing a name or version.

## 1. Same Version Does Not Mean Same Artifact

Suppose a Java application has Maven coordinates `dev.lesson:build-once-demo:1.0.0`. An uncontrolled pipeline might do:

```text
Developer IDE           CI Build             Staging                  Production
mvn package             mvn verify           mvn package              mvn package
    |                       |                    |                        |
    v                       v                    v                        v
app-1.0.0.jar A          app-1.0.0.jar B     app-1.0.0.jar C         app-1.0.0.jar D
```

All four files share the same filename and GAV, yet **are not guaranteed to have the same bytes**. JDK/compiler version, plugin versions, dependency graph, environment, clock, locale, resource filtering, profiles, build timestamps, or source revision can cause differences.

QA tested JAR B while production runs JAR D. If the two files differ, testing B does not prove D behaves identically.

**Recommended flow:**

```text
Approved Git commit/tag
                |
                v
        CI Build & Test (once)
                |
                v
       Immutable candidate
       app.jar + POM + SHA-256 + source SHA
                |
       +--------+---------+
       |                  |
       v                  v
   QA / Staging      Security / Approval
       |                  |
       +--------+---------+
                |
                v
     Publish/promote exact artifact
                |
         +------+------+
         |             |
         v             v
     Pre-production   Production
         |             |
         +-- same artifact bytes/digest
```

Once the artifact passes tests, downstream steps **never re-run the compiler or packager**. They only download, verify, copy/publish/promote, and deploy the existing file. This is the essence of **"build once."**

### Why Does This Matter?

- Traces cleanly from the Git commit to the artifact tested and deployed.
- Prevents staging/production environments from producing divergent binaries.
- Enables rollbacks using the exact archived artifact instead of rebuilding an old tag.
- Separates low-privilege build jobs from credentialed publish jobs.
- Reduces duplicate builds and errors from differing dependency resolutions.
- Ties test reports, SBOMs, signatures/provenance, and approvals to a single concrete artifact.
- Allows SHA-256 verification at every handoff boundary.

**Limitation:** the exact same JAR can still behave differently across environments with differing configurations, JDK/runtimes, databases, networks, and secrets. Build-once preserves **binary identity**; it does not replace integration tests or environment validation.

## 2. Distinguishing Commonly Confused Terms

| Term | Definition | Appropriate evidence |
| --- | --- | --- |
| Build success | Maven goals finished without error | `BUILD SUCCESS` and reports |
| Functional correctness | Tests verify intended behavior and assertions | Unit/IT/contract/security reports |
| Reproducible build | Independent **rebuilds** from equivalent inputs yield identical bytes | Two matching hashes from independent rebuilds |
| Build once | A single build produces a retained candidate | CI run ID and immutable artifact object |
| Immutable artifact | An artifact cannot be modified/overwritten under the same identity | Object digest, repository immutability |
| Artifact promotion | Moving **the tested file** to an approved status/repository | Before/after hash match, approval/audit |
| Maven artifact deploy | Uploading JAR/POM/metadata to a Maven repository | GAV/registry metadata and checksums |
| Runtime deployment | Delivering the app into a running environment | Deployment manifest, artifact digest/config revision |
| Provenance | Evidence linking source/builder/inputs to outputs | Build attestation/signature |

**Reproducible builds** mean two independent builds *can* yield the same bytes. **Build-once** takes the complementary approach: build a single candidate and promote **that exact object**. Both concepts reinforce each other without being synonyms.

## 3. "The Right Artifact" Must Be Identified by Multiple Fields

Maven uses coordinates structured as:

```text
groupId:artifactId:version[:type[:classifier]]
```

For example:

```text
dev.lesson:build-once-demo:1.0.0:jar
```

These coordinates let the Maven dependency resolver locate a library, yet they are **not a fingerprint of its bytes**. If a repository permits overwrites or a cache points elsewhere, the same GAV does not guarantee the same binary.

A release record should capture:

| Evidence | Meaning |
| --- | --- |
| Git commit SHA | Source revision built |
| Git release tag | Approved release label |
| Group/artifact/version/type/classifier | Maven package identifier |
| SHA-256 of JAR | Byte identity of the main artifact |
| SHA-256 of consumer POM | Integrity of dependency metadata |
| SHA-256 of attached artifacts | Sources/Javadocs/signatures/SBOM if any |
| CI run ID/job/attempt | Origin of build and test reports |
| Maven/JDK/toolchain/plugin versions | Auditability of how the file was produced |
| Builder identity/provenance/signature | Verifies who/what produced the output |
| Repository object/version | Immutable published location |
| Environment/config revision | Which runtime consumes that file |

**Do not confuse:** Git SHA identifies source revision, JAR SHA-256 identifies the **binary**, and a digest returned by a CI artifact service may identify a **multi-file ZIP archive**. None of these three are interchangeable.

### Does a Checksum Prove Security by Itself?

No. A hash only verifies file contents against a **trusted reference value**. If a malicious actor alters both `app.jar` and `SHA256SUMS`, an internal checksum check still passes. Combine checksums with trusted CI run/identity, protection rules, repository permissions, signatures/provenance, and approvals.

## 4. The Maven Lifecycle Can Silently Rebuild a Second Time

Maven's default lifecycle milestones:

```text
validate -> compile -> test -> package -> verify -> install -> deploy
```

Running:

```bash
mvn -B -ntp clean verify
```

executes compile, test, package, and configured quality checks, typically producing the JAR under `target/`.

A common pipeline bug:

```bash
# Test job:
mvn -B -ntp clean verify

# Publish job on another worker:
mvn -B -ntp deploy
```

**`mvn deploy` is a default lifecycle phase**, so the publisher job can re-run compile, test, and package before uploading. There is no guarantee the second JAR matches the bytes QA tested.

Running `mvn package`, `mvn verify`, or `mvn install` at a staging step carries the same risk of regenerating the binary.

### `-DskipTests` Does Not Fix This

```bash
mvn deploy -DskipTests=true
```

Skipping tests does not turn `deploy` into a file-copy command. Maven still runs compiler, resources, JAR packaging, and other goals—still failing to guarantee **the exact prior JAR**.

### Ways to Publish Without Rebuilding

1. **Repository manager promotion:** use staging/close/release/promote features in Nexus/Artifactory or equivalent to move the tested object.
2. **Maven Deploy Plugin `deploy:deploy-file`:** uploads an **existing** JAR/POM without executing default lifecycle packaging.
3. **Object storage:** upload immutable ZIP/JAR/TAR objects keyed by digest.
4. **Container image registry:** promote/deploy by OCI image digest `sha256:...` instead of re-running `docker build` at every stage.

Note that **`mvn deploy:deploy-file`** is a **goal** (with a colon), whereas **`mvn deploy`** is a **phase**. That distinction is decisive for "build once."

## 5. Role of the IDE vs. CI in Releases

Developers use IntelliJ IDEA, Eclipse, or VS Code to:

- Import `pom.xml`.
- Run unit tests, debug, and smoke-test a local JAR.
- Inspect dependency trees and effective POMs during development.
- Catch errors before pushing.

However, an IDE-produced artifact is not an **official release**. A laptop may have a different JDK, private SNAPSHOTs in its local Maven repo, different environment variables/profiles, or uncommitted changes.

A sounder workflow:

```text
IDE -> source code/tests
  -> reviewed Git commit/protected tag
  -> CI build controlled toolchain
  -> immutable artifact bundle
  -> QA/security/approval
  -> release repository
  -> deployment consumes artifact by immutable identity
```

If an organization permits releases from developer workstations, it must still enforce **the same evidence**: clean source revision, pinned toolchain, test results, provenance, hashes, and upload audit. Never exempt IDE artifacts from verification.

## 6. Complete Illustrative Java 17 Project

Use single-module `build-once-demo` to practice byte-level identity. The JAR has no runtime dependencies beyond Java 17. Version `1.0.0` aligns with tag `v1.0.0` in the sample workflow.

### Structure

```text
build-once-demo/
├── pom.xml
└── src/
    ├── main/java/dev/lesson/handoff/ArtifactApp.java
    └── test/java/dev/lesson/handoff/ArtifactAppTest.java
```

`target` is generated by Maven and never committed to Git.

### Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>build-once-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Build Once Demo</name>
    <description>Promote one tested Maven artifact without rebuilding</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.lesson.handoff.ArtifactApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Design decisions:**

- Java 17, Compiler Plugin `3.13.0`, and JAR Plugin `3.4.2` are pinned.
- JUnit Jupiter `5.11.4` + Surefire `3.5.2` provide the unit test gate.
- `failIfNoTests=true` prevents accidentally running 0 tests and reporting green.
- `project.build.outputTimestamp` sets a fixed timestamp to minimize ZIP/JAR entry timestamp drift. This is an **illustrative milestone**, not a requirement that every version use 2024.
- The JAR specifies `Main-Class`, making it runnable via `java -jar`.
- The POM **contains no credentials** and needs no remote deployment URL for the build step.
- The project omits sources/Javadocs/SBOM/signatures; a later section explains expanding the artifact set for real releases.

### `src/main/java/dev/lesson/handoff/ArtifactApp.java`

```java
package dev.lesson.handoff;

public final class ArtifactApp {

    private ArtifactApp() {
    }

    public static long add(long a, long b) {
        return Math.addExact(a, b);
    }

    public static void main(String[] args) {
        System.out.println("HANDOFF_RESULT=" + add(2, 3));
    }
}
```

Method `add` uses Java `Math.addExact`. `long` overflow throws `ArithmeticException`; we test both behaviors. The code reads no clock, network, or env vars, keeping smoke tests deterministic.

### `src/test/java/dev/lesson/handoff/ArtifactAppTest.java`

```java
package dev.lesson.handoff;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ArtifactAppTest {

    @Test
    void addsTwoNumbers() {
        assertEquals(5L, ArtifactApp.add(2, 3));
    }

    @Test
    void detectsOverflow() {
        assertThrows(
                ArithmeticException.class,
                () -> ArtifactApp.add(Long.MAX_VALUE, 1)
        );
    }
}
```

Two tests run in `test`. This is solely a learning fixture; real production suites must cover requirements, integration, security, and risk-appropriate edge cases.

### Building and Running the JAR

```bash
mvn -version
java -version
mvn -B -ntp clean verify
java -jar target/build-once-demo-1.0.0.jar
```

**Exact stdout printed by the application:**

```text
HANDOFF_RESULT=5
```

Key output files:

```text
target/build-once-demo-1.0.0.jar
target/surefire-reports/
```

`clean verify` is the **single build chosen as the release candidate**. Subsequent staging/release commands in later sections **never build the JAR a second time**.

## 7. Creating the Handoff Bundle: JAR + POM + Source Commit + Checksums

To avoid relying on `target/*.jar` filenames across jobs, stage all release candidate outputs in a well-defined directory:

```text
handoff/
├── app.jar
├── pom.xml
├── source-commit.txt
└── SHA256SUMS
```

- `app.jar`: **byte-for-byte copy** of `target/build-once-demo-1.0.0.jar`.
- `pom.xml`: the exact POM to publish alongside the artifact, not re-fetched from another checkout.
- `source-commit.txt`: full Git SHA of the built commit.
- `SHA256SUMS`: SHA-256 digests of the files above to detect byte drift in transit.

**Never include in the bundle:** Maven settings containing secrets, `~/.m2`, SSH private keys, Git tokens, cloud credentials, or sensitive logs.

### Creating the Handoff on Linux

```bash
mkdir -p handoff
cp target/build-once-demo-1.0.0.jar handoff/app.jar
cp pom.xml handoff/pom.xml

# Run only when the project is inside a Git checkout at the exact commit:
git rev-parse HEAD > handoff/source-commit.txt

(
  cd handoff
  sha256sum app.jar pom.xml source-commit.txt > SHA256SUMS
  sha256sum -c SHA256SUMS
)
```

If testing in a brand-new folder without `git init`/commit, `git rev-parse HEAD` will fail. Initialize a sandbox Git repo and commit the files first; **never fabricate a SHA**.

### On macOS

If `sha256sum` is unavailable, use `shasum -a 256`:

```bash
(
  cd handoff
  shasum -a 256 app.jar pom.xml source-commit.txt > SHA256SUMS
  shasum -a 256 -c SHA256SUMS
)
```

### On Windows PowerShell

```powershell
New-Item -ItemType Directory -Path handoff -Force | Out-Null
Copy-Item target\build-once-demo-1.0.0.jar handoff\app.jar
Copy-Item pom.xml handoff\pom.xml

Get-FileHash -Algorithm SHA256 handoff\app.jar
Get-FileHash -Algorithm SHA256 handoff\pom.xml
```

The PowerShell snippet computes hashes without writing a GNU-style `SHA256SUMS`. In cross-platform workflows, standardize on one format via a shared script or tool.

### The POM Must Also Be Verified

For Maven libraries, consumers fetch the POM to resolve dependencies, transitives, and metadata. If the JAR is valid while the POM is wrong, consumers still break.

**Note on CI-friendly versions:** if the POM uses `${revision}`/`${changelist}` or Flatten Maven Plugin, the published POM must be the **resolved/flattened consumer POM**, not the raw source `pom.xml`. The demo uses static `1.0.0`, so copying the source POM works. Production builds must hand off the exact publishable POM generated by the build.

## 8. Three Levels of Integrity and Provenance Verification

### Level 1: File Checksums

```bash
(
  cd handoff
  sha256sum -c SHA256SUMS
)
```

This fails if any file's bytes diverge from the recorded checksum.

### Level 2: Origin of the Artifact Bundle

The handoff must originate from **the exact approved build job and CI run**, not an arbitrary artifact uploaded under the same name. Verify:

- CI run ID, build job ID, and source commit.
- Protected branch/tag rules.
- Who/what holds permissions to upload/modify artifacts.
- Artifact object ID and digest at the CI storage layer.
- Build workflow revision and toolchain configuration.
- Artifact signing/attestation where required by policy.

### Level 3: Bytes at Repository and Runtime

After publishing:

- Fetch the artifact from the target repository and compute SHA-256.
- Compare against the JAR saved in the handoff.
- Confirm Maven GAV and consumer POM match.
- At runtime, record the artifact digest/image digest, config version, and deployment record.

**Matching checksums between two specific files prove byte identity**, yet do not prove every consumer downloaded from the right URL/cache or that runtime configs are valid.

## 9. A CI Artifact Archive Digest Is Not the JAR Digest

GitHub Actions `upload-artifact`/`download-artifact` transfers files between jobs. The artifact service may wrap files into a ZIP archive.

Therefore:

```text
JAR SHA-256           = digest of app.jar
POM SHA-256           = digest of pom.xml
CI artifact digest    = digest of archive wrapping multiple files
Git commit SHA        = ID of source commit
```

All of these values **may be hex hashes**, yet they measure **completely different objects**.

Starting with `upload-artifact` v4, GitHub treats artifacts as immutable objects and reports SHA-256 digests during upload/download. Per GitHub's March 18, 2025 announcement, when an artifact digest mismatch is detected, certain versions/flows may **warn without automatically failing the workflow**. Thus, publisher jobs should run an explicit **fail-closed** `SHA256SUMS` check.

**Note:** handoff checksums cannot defeat an attacker who can tamper with both the file and the checksum. Pair them with protected tags, run identity, permission boundaries, signatures/provenance, and environment approvals.

## 10. Publishing Exact Bytes with Maven Deploy Plugin

Apache Maven Deploy Plugin offers the goal:

```text
org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file
```

`deploy-file` takes existing files as inputs with parameters:

| Parameter | Meaning |
| --- | --- |
| `-Dfile` | **Already built** JAR artifact |
| `-DpomFile` | Selected POM to publish |
| `-DrepositoryId` | Server ID matching `settings.xml` |
| `-Durl` | Destination Maven repository |
| `-DgroupId`/`-DartifactId`/`-Dversion` | Can be inferred from `pomFile` if POM suffices |
| `-Dfiles`, `-Dclassifiers`, `-Dtypes` | Side artifacts if needed; counts/types must match |

**Key takeaway:** `deploy-file` never re-runs default lifecycle `compile/test/package`. It uploads **the existing file**. By contrast, `mvn deploy` can rebuild before deploying.

### Testing Against a Local File Repository (No Real Credentials Needed)

On Linux/macOS with write access to `/tmp` and a dedicated demo directory:

```bash
(
  cd handoff
  sha256sum -c SHA256SUMS
)

mvn -B -ntp \
  org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file \
  -Dfile=handoff/app.jar \
  -DpomFile=handoff/pom.xml \
  -DrepositoryId=local-demo \
  -Durl=file:///tmp/build-once-demo-repository
```

Expected Maven repository layout:

```text
/tmp/build-once-demo-repository/
└── dev/lesson/build-once-demo/
    ├── maven-metadata.xml
    └── 1.0.0/
        ├── build-once-demo-1.0.0.jar
        ├── build-once-demo-1.0.0.pom
        └── ...checksums/metadata (depending on plugin/repository)
```

The path above is illustrative. **Never overwrite a local repository holding valuable data or an existing release version.**

Verify:

```bash
sha256sum handoff/app.jar
sha256sum /tmp/build-once-demo-repository/dev/lesson/build-once-demo/1.0.0/build-once-demo-1.0.0.jar
```

**Both hashes must match.** If they don't, you cannot claim the right artifact was published. Never fabricate a fixed hash without measuring actual bytes.

For a real repository, replace `file:///tmp` with an approved release repo URL and inject credentials via `settings.xml`/CI secret stores—never embed passwords in the POM or CLI URLs.

### Why Doesn't This Single Call Fit Every Multi-Module Reactor?

`deploy-file` targets one artifact plus optional side artifacts. In a reactor with many modules, sources/Javadoc JARs, attached classifiers, GPG signatures, SBOMs, staging repository metadata, and custom lifecycles, uploading **one JAR** is insufficient. Use repository-native promotion or a publisher that handles **the full tested and QA-approved artifact set**.

## 11. GitHub Actions Workflow: Build Job Lacks Publish Rights

The sample workflow demonstrates **a single `1.0.0` release**. When releasing another version, update tag filters, POM, and expected filenames deliberately. Never accept an arbitrary `v*` tag while the POM remains at `1.0.0`.

- Job **`build`** checks out the tag, runs `mvn clean verify` **once**, stages the handoff, and checks checksums.
- Job **`publish`** runs only after `build`, inside GitHub Environment `maven-releases`; **it neither checks out source again nor rebuilds the JAR**.
- The publisher job receives **separate** repository credentials, keeping secrets out of the build job.
- Both jobs belong to the same workflow run; the publisher downloads the exact named candidate from that build job.

### `.github/workflows/release.yml`

```yaml
name: Maven Build Once Demo

on:
  push:
    tags:
      - 'v1.0.0'

permissions:
  contents: read

concurrency:
  group: maven-release-${{ github.ref }}
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout approved release tag
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Java 17 for build
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - name: Build and test once
        run: mvn -B -ntp clean verify

      - name: Assemble immutable candidate
        shell: bash
        run: |
          set -euo pipefail
          test "$GITHUB_REF_NAME" = "v1.0.0"
          test -f target/build-once-demo-1.0.0.jar
          mkdir -p handoff
          cp target/build-once-demo-1.0.0.jar handoff/app.jar
          cp pom.xml handoff/pom.xml
          printf '%s\n' "$GITHUB_SHA" > handoff/source-commit.txt
          (
            cd handoff
            sha256sum app.jar pom.xml source-commit.txt > SHA256SUMS
            sha256sum -c SHA256SUMS
          )

      - name: Smoke test candidate
        shell: bash
        run: |
          set -euo pipefail
          test "$(java -jar handoff/app.jar)" = "HANDOFF_RESULT=5"

      - name: Save exact handoff
        uses: actions/upload-artifact@v4
        with:
          name: build-once-demo-1.0.0
          path: handoff/
          if-no-files-found: error
          retention-days: 14

  publish:
    needs: build
    runs-on: ubuntu-latest
    timeout-minutes: 15
    environment: maven-releases
    steps:
      - name: Java 17 and Maven settings
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          server-id: releases
          server-username-env-var: MAVEN_REPO_USERNAME
          server-password-env-var: MAVEN_REPO_TOKEN

      - name: Get the same candidate
        uses: actions/download-artifact@v4
        with:
          name: build-once-demo-1.0.0
          path: handoff

      - name: Verify exact files and source
        shell: bash
        run: |
          set -euo pipefail
          test -f handoff/app.jar
          test -f handoff/pom.xml
          (
            cd handoff
            sha256sum -c SHA256SUMS
          )
          test "$(cat handoff/source-commit.txt)" = "$GITHUB_SHA"

      - name: Publish existing JAR and POM without rebuilding
        shell: bash
        env:
          RELEASE_REPOSITORY_URL: ${{ vars.MAVEN_RELEASE_REPOSITORY_URL }}
          MAVEN_REPO_USERNAME: ${{ secrets.MAVEN_REPO_USERNAME }}
          MAVEN_REPO_TOKEN: ${{ secrets.MAVEN_REPO_TOKEN }}
        run: |
          set -euo pipefail
          test -n "$RELEASE_REPOSITORY_URL"
          test -n "$MAVEN_REPO_USERNAME"
          test -n "$MAVEN_REPO_TOKEN"
          mvn -B -ntp \
            org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file \
            -Dfile=handoff/app.jar \
            -DpomFile=handoff/pom.xml \
            -DrepositoryId=releases \
            "-Durl=$RELEASE_REPOSITORY_URL"
```

### Mandatory Preconditions Before Running This Workflow

1. Create **GitHub Environment** `maven-releases` and configure **required reviewers/protection rules**. Writing `environment: maven-releases` in YAML **does not enable approval gates** if repository settings lack rules.
2. Define the repository/environment **variable** `MAVEN_RELEASE_REPOSITORY_URL` pointing to a real, authorized release repository URL.
3. Define **secrets** `MAVEN_REPO_USERNAME` and `MAVEN_REPO_TOKEN` on the publisher environment.
4. Enable tag protection/release branch rules and verify the source tag was reviewed.
5. In the publisher, `setup-java@v6` writes `settings.xml` referencing **environment variable names** `MAVEN_REPO_USERNAME`/`MAVEN_REPO_TOKEN`, never embedding plaintext tokens in the POM.
6. Use an **immutable** release repository that rejects overwriting `dev.lesson:build-once-demo:1.0.0`.
7. The workflow assumes GitHub-hosted Linux runners with Maven preinstalled. On self-hosted runners, provision compatible Maven/JDK and action runtimes.
8. Under strict supply-chain hardening, **pin GitHub Actions to audited full commit SHAs**; `@v7`/`@v6`/`@v4` major tags are shown for readability.
9. This sample publishes a single JAR and static POM. Multi-module/full-artifact sets require corresponding workflows.
10. Never execute repository uploads without authorization/approval; never guess external secrets or URLs.

### What Guarantees No Rebuild Occurred?

In `build`, **only one** Maven command runs the default lifecycle up to `verify`. `publish` has no `actions/checkout` step and never runs `mvn package`, `mvn verify`, or `mvn deploy`. It downloads the handoff, checks checksums, and runs the **pinned `deploy-file` goal**.

Maven may still download/start the `deploy-file` plugin in the publish job, yet it **never compiles or packages the project**. The Maven repository updates repository metadata, which does not mean the JAR was rebuilt.

**Trust boundary:** `publish` holds secrets and never executes `java -jar handoff/app.jar`. Smoke-testing the application already ran in the low-privilege build job. For PR or unreviewed code, the build job must also run inside an appropriate sandbox and never receive publisher tokens.

### Limitations of This Example

Checksums travel **inside** the bundle; if the bundle origin is untrusted or both the JAR and `SHA256SUMS` are modified, checksum checks alone are insufficient. Combine with source/CI run provenance, tag protection, environment approvals, and attestations per policy.

Publisher jobs should also verify **POM GAV matches the tag** and repository policies; the demo hardcodes `v1.0.0`/`1.0.0` for clarity without general multi-version checks.

## 12. Repository Promotion Differs from Runtime Deployment

A production system often separates three distinct workflows:

```text
(A) CI BUILD:
source -> mvn clean verify -> app.jar/POM -> SHA-256

(B) MAVEN PUBLISH/PROMOTE:
candidate -> staging repository -> approve -> release repository

(C) RUNTIME DEPLOY:
read exact released GAV/digest -> stage env -> production env
```

**Maven's `mvn deploy`** uploads a Maven artifact to a repository; it does not deploy an application into Kubernetes, a VM, or a live runtime.

With repository managers like Nexus or Artifactory:

- Upload candidates to a staging repository, inspect, and approve.
- Then **promote/copy/move** the appropriate objects and metadata to the release repository without rebuilding the JAR.
- APIs and action names vary by product, version, and edition; **there is no single Maven CLI command universal to all repository managers**.
- Ensure promotion transfers the full POM/JAR/side-artifact set without dropping classifiers or signatures.
- After promotion, read back the JAR and compare its digest against the candidate.

When runtime deployment selects a version, prefer **immutable GAV/object versions** or image digests. Never pull a mutable `"latest"` alias and assume it is the QA-verified release.

## 13. Build Once, Vary Configuration at Runtime

A codebase commonly needs:

- Different staging vs. production database URLs.
- Different API endpoints, feature flags, timezones, locales, and auth configs.
- Environment-only secrets absent from build artifacts.
- Different runtime JDKs or infrastructure targets to test compatibility.

Approach that **breaks build-once**:

```bash
# Anti-pattern — each environment produces a different JAR.
mvn package -Pstaging
mvn package -Pproduction
```

When Maven profiles trigger resource filtering or swap code/configs, you create **two separate artifacts**. Instead, supply runtime configuration outside the JAR via environment variables, ConfigMaps/Secrets, deployment-platform config files, or secret managers.

```text
Same SHA-256(app.jar)
  + staging config revision S
  -> staging runtime
  + production config revision P
  -> production runtime
```

Environments **are allowed to differ in configuration**, provided deployment records track **both the binary digest and config revision** for debugging. Identical binaries do not guarantee identical behavior across differing data or DB versions.

## 14. Artifact Set: A JAR Alone Is Not Always Enough

For a library release, beyond the main JAR/POM you may need:

```text
build-once-demo-1.0.0.jar
build-once-demo-1.0.0.pom
build-once-demo-1.0.0-sources.jar
build-once-demo-1.0.0-javadoc.jar
build-once-demo-1.0.0.jar.asc
build-once-demo-1.0.0.pom.asc
build-once-demo-1.0.0-sources.jar.asc
build-once-demo-1.0.0-javadoc.jar.asc
SBOM / provenance / checksums, per policy
```

The demo POM **does not generate** sources, Javadocs, or signatures, so the list above illustrates a fuller real-world release.

### Do Not Regenerate Javadocs/Sources at the Publisher

If a release requires sources/Javadocs, generate them in the **build job**, verify, hash, and promote them together with the candidate. Running the Javadoc plugin again in the publisher can yield different bytes due to JDK, plugin, or timestamp differences.

### Consumer POM Differs from Source POM

With CI-friendly version placeholders `${revision}`, `${sha1}`, `${changelist}` and Flatten Maven Plugin, the published **consumer POM** is the flattened/resolved output. If the publisher copies an unprocessed source POM, downstream Maven consumers may fail to resolve dependencies properly. Handoffs must capture the exact **publishable POM generated by the build** and verify its metadata.

### Signatures and Attestations

Signatures and attestations are **evidence artifacts bound to a digest**, never a reason to modify the QA-tested JAR's bytes. Signing can happen post-approval using a protected key, producing **new signature files** logged, audited, and bound to the exact hash. Never supply signing keys to untrusted PR build jobs.

## 15. Immutable Releases vs. `SNAPSHOT`s

Sound versioning policy:

```text
dev.lesson:build-once-demo:1.0.0 -> immutable JAR A
dev.lesson:build-once-demo:1.0.1 -> immutable JAR B (fix)
```

Once `1.0.0` is cached by consumers, **never overwrite `1.0.0` with different bytes**. If a bug is found, release `1.0.1` or a new version per policy.

### `SNAPSHOT` Is Not an Immutable Release Identity

`1.0.1-SNAPSHOT` can receive new uploads continuously, shifting repository metadata and timestamped snapshots. Staging fetching "the latest SNAPSHOT" while production fetches a day later **can pull two different files**.

If you must promote a snapshot candidate, pin a **specific timestamped object/digest**, or cut a unique immutable release version before approval. Never use `latest` or open version ranges to determine production bytes.

### Why Does Artifact Retention Matter?

CI artifact uploads have finite retention. Releases needing long-term auditability and rollback must reside in an **immutable artifact repository/storage** governed by retention policies, not merely temporary workflow archives.

## 16. Verifying at the Final Destination: Don't Stop at "Upload Success"

After publishing:

1. Query the target repository, version, and path.
2. Download the **actual JAR** from the repository via an authorized path.
3. Compare the downloaded SHA-256 against the approved artifact record.
4. Check that the published POM has the exact GAV and dependency metadata.
5. Verify counts and signatures of any attached files/signatures/SBOMs.
6. Run a consumer integration or smoke test against the JAR fetched from **the repository** using low privileges.
7. Record the repository object digest, build run, commit/tag, and approver.
8. On production deploy, record the exact artifact digest actually loaded by the runner/container runtime.

**Note:** repository managers may add supplementary metadata/checksum side files. `maven-metadata.xml` changing does not mean **JAR bytes were altered**. Define clearly which objects must remain immutable.

## 17. Rollback: Redeploy the Archived Artifact, Do Not Rebuild Old Source

Suppose production runs `1.0.0` and suffers an incident. A rollback can:

- Check the deployment manifest for the current artifact digest.
- Select a previously verified release, e.g., `0.9.9`.
- Verify database/schema/config compatibility.
- Deploy **the exact archived artifact** of `0.9.9`.
- Verify health and log the rollback audit record.

Avoid running `git checkout v0.9.9 && mvn package` to "recreate" an old JAR on the spot for rollback. Even with reproducible builds as a goal, you cannot assume today's builder, dependency cache, or toolchain yields byte-identical output to the QA-tested `0.9.9`.

**Important caveat:** binary rollback does not automatically roll back schema or data migrations. If a schema is not backward-compatible, a forward fix or dedicated database procedure may be required.

## 18. Common Mistakes and Fixes

| Symptom | Root issue | Fix |
| --- | --- | --- |
| Staging green, prod broken with same version | Prod rebuilt or pulled a different object | Pin/promote by digest; never rebuild |
| `mvn deploy` in publisher produces new hash | Default lifecycle ran again | Use repository promotion or `deploy-file` |
| `-DskipTests` still creates a new JAR | Skipping tests doesn't skip packaging | Remove lifecycle rebuild from publisher |
| Same Git SHA yet different artifact SHA | Different JDK/plugins/clock/dependencies | Lock toolchain, audit reproducibility |
| Downloaded artifact from wrong run | Queried by name only, not run ID | Download from exact run/job, check commit/digest |
| CI artifact digest mismatches JAR digest | One hashed the ZIP, the other hashed the JAR | Measure each object accurately |
| Published POM still contains `${revision}` | Copied unflattened source POM | Stage the flattened consumer POM |
| JAR right yet missing sources/Javadocs | Handoff included only one file | Transfer the entire release artifact set |
| `401/403` on upload | Wrong `repositoryId`, token, or ACL | Match `repositoryId` with `settings.xml` and server perms |
| Registry rejects redeploy of `1.0.0` | Immutability policy working properly | Bump to a new version; never disable immutability |
| Smoke test passes yet stage/prod differ | Different runtime config/environment | Track config revisions, run integration tests |
| `SNAPSHOT` shifts between stages | Mutable metadata/version | Pin timestamped object/digest |
| Cannot roll back release | Old artifacts were purged | Fix retention / immutable storage |
| Checksum passes on altered candidate | JAR and checksum came from compromised source | Require signatures/provenance, protected workflows |
| Publisher runs JAR while holding secrets | Broken trust boundary | Smoke-test in low-privilege job; publisher only transfers |
| JAR and POM GAVs mismatch | Mixed outputs from multiple builds | Hash both JAR and POM, validate metadata/tag |
| Maven artifact published yet app isn't live | `deploy` means repository upload, not runtime | Add digest-based runtime deployment job |
| Quality reports don't match release | Reports from one run, artifact from another | Bind reports/approvals to the exact immutable candidate |

### Debugging Execution Order

Inspect CI logs for any `mvn package`, `mvn verify`, `mvn install`, `mvn deploy`, or repackager plugin executing **after** the candidate was built. If present, check what they did and whether new files were written.

Inspect container image pipelines too: a Dockerfile running `RUN mvn package` during staging rebuilds the Java artifact even if CI previously uploaded a QA-tested JAR. The right pattern is **`COPY`ing the verified JAR into the image** (and pinning/deploying the resulting image digest), or building the image once and promoting its digest.

## 19. Hands-On Exercise: Local Maven Repository

Inside the created project:

```bash
mvn -B -ntp clean verify

mkdir -p handoff
cp target/build-once-demo-1.0.0.jar handoff/app.jar
cp pom.xml handoff/pom.xml

(
  cd handoff
  sha256sum app.jar pom.xml > SHA256SUMS
  sha256sum -c SHA256SUMS
)

java -jar handoff/app.jar

mvn -B -ntp \
  org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file \
  -Dfile=handoff/app.jar \
  -DpomFile=handoff/pom.xml \
  -DrepositoryId=local-demo \
  -Durl=file:///tmp/build-once-demo-repository

sha256sum handoff/app.jar
sha256sum /tmp/build-once-demo-repository/dev/lesson/build-once-demo/1.0.0/build-once-demo-1.0.0.jar
```

**Note:** the example uses a writable local Linux/macOS path; do not delete or overwrite repositories outside the exercise scope. No network publishing occurs unless you change the URL. If Maven hasn't cached the Deploy Plugin yet, invoking the goal may download the plugin, while the application JAR **is never recompiled or repackaged**.

You should observe:

- Stdout `HANDOFF_RESULT=5`.
- SHA-256 of `handoff/app.jar` **equals** SHA-256 of the JAR stored in the local repo.
- The accompanying POM has the right coordinates.
- No second Maven compile/package run occurred after staging the handoff.

**The core lesson is byte identity**, not proving a business application is production-ready.

## 20. Self-Check Questions

**Q1:** Is `mvn clean verify` in a test job followed by `mvn deploy` in a publisher job build-once?

**Answer:** Not automatically. `deploy` is a default lifecycle phase that can recompile and repackage. Use repository promotion or `deploy-file` on the already built bytes.

**Q2:** Are two files both named `app-1.0.0.jar` guaranteed to be byte-identical?

**Answer:** No. Compare hashes/digests from the actual files.

**Q3:** Can a Git commit SHA substitute for a JAR's SHA-256?

**Answer:** No. One identifies source; the other identifies artifact bytes.

**Q4:** Why upload the POM in addition to the JAR?

**Answer:** Maven consumers require the POM to resolve dependency metadata accurately.

**Q5:** Why does the colon `:` in `deploy:deploy-file` matter?

**Answer:** It invokes a plugin goal directly on existing files. `mvn deploy` invokes a lifecycle phase that can rebuild outputs.

**Q6:** Does a GitHub Actions artifact digest equal the JAR's SHA-256?

**Answer:** Not by default; CI may hash a ZIP archive wrapping the JAR and other files.

**Q7:** Why shouldn't you run `java -jar` inside a secret-bearing publisher job?

**Answer:** An untrusted binary could execute code with the job's privileges. Smoke-test in an isolated, low-privilege job before approval.

**Q8:** Does deploying the exact same JAR to staging and prod guarantee identical runtime behavior?

**Answer:** No. Runtime configs, databases, JDKs, and downstream services can still differ.

**Q9:** If sources/Javadocs/signatures are missing, should the publish job generate them on the fly?

**Answer:** Not ideal. Generate, QA, and stage them in the candidate build so the entire set transfers intact.

**Q10:** Why never overwrite a published `1.0.0` version?

**Answer:** Consumer caches and mirrors could retain old and new bytes under the same GAV, breaking consistency and traceability.

**Q11:** Does a bundle passing `SHA256SUMS` prove who built the JAR?

**Answer:** Not by itself. You also need provenance, trusted CI identity, signatures, and approved sources.

**Q12:** How should rollbacks handle older artifacts?

**Answer:** Redeploy the exact archived immutable artifact after verifying digest and config/schema compatibility; avoid rebuilding old tags unnecessarily without verification.

## 21. Build-Once Implementation Checklist for IDE and CI

- [ ] Exact Git commit/tag, GAV/version, and reviewed source are identified.
- [ ] Only one build job compiles, tests, and packages the release candidate.
- [ ] Maven, JDK, plugin, and dependency inputs are controlled and recorded in the build record.
- [ ] Unit/IT/security quality gates actually ran before approval.
- [ ] Candidate JAR, POM, and attachments have per-file checksums.
- [ ] Handoff records the source commit, CI run/job, and provenance references.
- [ ] No tokens, settings, passwords, or private keys exist in the handoff bundle.
- [ ] Git SHA, JAR SHA-256, and CI archive digest are kept clearly distinct.
- [ ] Receiving steps fail closed on checksum or commit mismatch.
- [ ] Artifact upload permissions are scoped to the specific CI workflow/run.
- [ ] Publish steps enforce environment approvals and dedicated credentials.
- [ ] Publish jobs never run `mvn package`, `mvn verify`, or `mvn deploy` to rebuild files.
- [ ] When using Maven Deploy Plugin, invoke pinned `deploy:deploy-file` with existing files/POM.
- [ ] For multi-module/attached artifacts, promote **the entire release set**.
- [ ] Consumer POM is flattened/resolved if using CI-friendly versioning.
- [ ] The repository blocks overwriting immutable release GAVs.
- [ ] `SNAPSHOT`s and aliases are never used as immutable release identities.
- [ ] Staging and production consume the exact approved artifact digest.
- [ ] Runtime configs and secret management never alter JAR bytes.
- [ ] Checksums are cross-checked at registry, download, and deployment endpoints where appropriate.
- [ ] Artifacts/versions are retained long enough for rollback and audit.
- [ ] Signatures, SBOMs, and provenance bind to the exact digest.
- [ ] Unreviewed PR code never runs inside a secret-bearing publisher.
- [ ] Complete records capture SHA, artifact, config, approver, environment, and timestamp.

**Conclusion:** in Maven, "build once" is a **CI/CD architectural decision**: build and test **one deterministic artifact set**, keep it immutable, and promote **those exact bytes** through every release gate. `mvn deploy` is a default lifecycle phase capable of re-packaging; `deploy:deploy-file` and repository-native promotion let you reuse the already-built artifact. GAVs and Git tags manage identity, while SHA-256 digests, provenance, approvals, and repository immutability prove **the exact QA-tested file** reached the final environment.

## Official References

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Deploy Plugin — Introduction](https://maven.apache.org/plugins/maven-deploy-plugin/)
- [Apache Maven Deploy Plugin 3.2.0 — deploy:deploy-file](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html)
- [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html)
- [Apache Maven — Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [GitHub Docs — Store and Share Workflow Artifacts](https://docs.github.com/en/actions/tutorials/store-and-share-data)
- [GitHub Actions — Artifact v4 Immutability](https://github.blog/changelog/2024-02-12-github-actions-artifacts-v4-is-now-generally-available/)
- [GitHub Actions — Artifact Digest Verification](https://github.blog/changelog/2025-03-18-github-actions-now-supports-a-digest-for-validating-your-artifacts-at-runtime/)
- [GitHub Actions — setup-java](https://github.com/actions/setup-java)
- [GitHub Actions — checkout](https://github.com/actions/checkout)
- [GitHub Docs — Environments and Deployment Protection Rules](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)

*Examples use Java 17, Maven Compiler Plugin 3.13.0, Surefire 3.5.2, JAR Plugin 3.4.2, Deploy Plugin 3.2.0, and JUnit Jupiter 5.11.4. The workflow illustrates releasing a fixed version `v1.0.0`. Commands publish remotely only once you configure a real repository URL, GitHub Environment, and authorized credentials; this article does not claim a live release was executed.*
