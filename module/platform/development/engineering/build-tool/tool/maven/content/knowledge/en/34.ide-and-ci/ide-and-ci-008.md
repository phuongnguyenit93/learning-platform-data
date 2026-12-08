# Distinguishing Dependency Download Caches from Deliverable Artifacts in Maven, IDE, and CI

> **Build Tool Maven · IDE and CI**  
> Practice scope: Maven 3.9.x, Java 17, Maven Compiler Plugin 3.14.1, Surefire Plugin 3.6.1, JAR Plugin 3.5.1, and JUnit Jupiter 5.11.4. This lesson explains why the **Maven local repository cache**, **the `target/` directory**, **CI cache**, **CI build artifact**, and **Maven artifact repository** are not the same concept; and guides you on how to create, inspect, store, and hand off the exact files so downstream jobs can proceed without depending on a developer's or runner's private cache.

## 1. Real-World Problem: "Works on My Machine, Yet the Next Job Can't Find the JAR"

Suppose a developer runs:

```bash
mvn -B clean verify
```

and gets:

```text
BUILD SUCCESS
```

The IDE uses JUnit, Maven downloaded several libraries, and the JAR sits under `target/`. Later, a deployment job on another runner fails with:

```text
File not found: handoff-demo-1.0.0.jar
```

The build itself might not be broken. The problem is **confusing build-support data with the deliverable artifact**:

- The developer's machine had dependencies in `~/.m2/repository`.
- The build job produced the JAR in `target/`.
- The deployment job ran in a **different workspace**.
- A CI cache may hold dependencies, yet **makes no promise to hold the QA-verified JAR**.
- Without uploading/downloading workflow artifacts or publishing to a controlled repository, **deliverable files do not automatically reach the next job**.

**Foundational rule:**

> **A cache is a performance optimization that can be lost and regenerated. A deliverable artifact is the concrete output of a build run that must be named, stored, transferred, and integrity-checked by contract.**

A cache hit cuts download time; it **does not replace** building the JAR, running tests, and guaranteeing the downstream job receives the exact tested JAR.

## 2. Five Types of "File Storage" to Distinguish

| Type | Typical location | Contents | Purpose | Deliverable? |
| --- | --- | --- | --- | --- |
| Maven local repository | `~/.m2/repository` or `-Dmaven.repo.local=...` | Dependency JAR/POMs, plugins, metadata, locally `mvn install`ed artifacts | Reusable inputs for Maven Resolver | **Not by default** |
| Project build output | `target/` | `.class`, test XMLs, JAR/WAR, resources, generated files | Build outputs and intermediates in current workspace | **Only after selecting the right output and storing separately** |
| CI dependency cache | GitHub/GitLab/runner cache store | Downloaded libraries/plugins and expensive-to-rebuild intermediates | Speeds up multiple CI runs | **No** |
| CI workflow/job artifact | Artifact store tied to CI run/job | Built JAR, test reports, checksums, selected logs | Inter-job handoff, inspection downloads, retaining evidence | **Yes, per retention and access controls** |
| Maven artifact repository | Maven Central/Nexus/Artifactory/GitLab registry or internal repo | GAV-versioned JAR/POM, classifiers, metadata | Publish/distribute releases to consumers | **Yes, per versioning/immutability policy** |

**Specifically:** `target/` is not a **CI artifact store**. It is merely a directory on the current job's filesystem. CI only preserves files when the workflow executes an explicit artifact upload step.

### 2.1. Data Flow Diagram

```text
             Project source + pom.xml
                       |
                 Maven Resolver
                       |
      Remote repositories (Central/mirror/private)
                       |
                       v
         Local Maven repository cache
               ~/.m2/repository
                       |
                 compile + test
                       |
                       v
                 target/ folder
        +--------------+-------------------+
        |                                  |
  build intermediates                 final output
  .class, generated, temp            handoff-demo-1.0.0.jar
        |                                  |
        |                             select + verify
        |                                  |
        |                                  v
        |                      handoff/JAR + POM + reports
        |                          + SHA-256 record
        |                                  |
        |                         CI upload-artifact
        |                                  |
        |                       CI artifact store
        |                                  |
        |                   next job: download + verify
        |                                  |
        |                         deployment/promotion
        |                                  |
        |                    Maven repository/registry
        |
        +--> never treat all of target/ as a release package
```

**Not every project needs both CI artifacts and a Maven repository.** A PR pipeline might only need CI artifacts for review; shared libraries should publish Maven GAVs to a registry; deployable applications might pass a JAR through an immutable artifact store into a container image. What matters is **the handoff point and byte verification**.

## 3. Maven Local Repository: Cache for Libraries, Plugins, and Metadata

Per the Maven Settings Reference, the default local repository is typically:

```text
Linux/macOS:
  ~/.m2/repository

Windows:
  %USERPROFILE%\.m2\repository
```

It can be overridden via `settings.xml` or the CLI:

```bash
mvn -Dmaven.repo.local=/tmp/maven-cache-lab clean verify
```

The `/tmp/...` example path applies to Unix systems; use a valid equivalent path on Windows.

### 3.1. Typical Layout

After resolving JUnit Jupiter or Maven plugins, the cache may contain:

```text
~/.m2/repository/
├── org/junit/jupiter/junit-jupiter/5.11.4/
│   ├── junit-jupiter-5.11.4.pom
│   └── junit-jupiter-5.11.4.jar
├── org/apache/maven/plugins/maven-compiler-plugin/3.14.1/
│   └── maven-compiler-plugin-3.14.1.jar
├── org/apache/maven/plugins/maven-surefire-plugin/3.6.1/
│   └── maven-surefire-plugin-3.6.1.jar
└── ... related metadata, checksums, and dependencies
```

This is an **illustrative tree**, not an exhaustive guarantee; Maven also stores `.lastUpdated`, `_remote.repositories`, `maven-metadata-...xml`, transitive dependency POMs, plugin dependencies, and bookkeeping files. Before an artifact is downloaded, those files do not exist.

A **local repository** can also store artifacts **installed by the project itself via `mvn install`**. Hence "local repository" is more accurate than "downloaded libraries folder."

### 3.2. Role of the Local Cache in the Maven Lifecycle

When Maven needs:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

it consults the local repository and remote/mirror repositories per resolution rules. If a valid artifact already resides locally, Maven **skips re-downloading**. Metadata updates, `SNAPSHOT`s, or other policies may still contact remotes.

In this lesson's example, JUnit is a **test input**; it is not bundled into the main JAR simply by existing in the Maven cache. Having `junit-jupiter` in the project does not mean the runtime app needs JUnit.

### 3.3. Caching Guarantees Neither "Latest" Nor "Right Release"

Common scenarios:

- Machine A downloaded a `SNAPSHOT` yesterday while Machine B fetches today's snapshot.
- Two runners hold different metadata ranges.
- A mirror/repository manager swapped an artifact or upstream.
- A local repository contains a locally `install`ed artifact from another project.
- A cache was evicted due to disk cleanup, retention, or quota limits.
- An uncached plugin causes an offline build to fail.
- A cache was compromised or poisoned across a weak workflow trust boundary.

Consequently, **a cache hit is not a QA step**. CI must still build the code, run tests, verify dependencies, and produce a properly versioned release output.

### 3.4. `mvn -o` and `mvn -U`

```bash
mvn -o clean verify
mvn -U clean verify
```

- `-o` enables offline mode: Maven does not contact remotes and relies solely on the existing local repository. The build fails if any dependency, plugin, or metadata is missing.
- `-U` forces Maven to check for updates to certain metadata and `SNAPSHOT`s; it does not "lock" versions or guarantee reproducibility.

**Offline mode is not a lockfile.** Two machines' caches can differ, so two offline runs can yield different results. **Refreshing is not verification either:** it can cause snapshot or range resolutions to shift.

### 3.5. `dependency:go-offline` Helps Yet Does Not Replace Deliverable Artifacts

Maven Dependency Plugin 3.11.0 provides:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:go-offline
```

Its goal is pre-resolving project dependencies, plugins, and reporting dependencies for offline builds. It **does not** package the application into a JAR and **does not** upload a JAR to another job.

In projects with custom plugins, generators, or profiles, still test `mvn -o clean verify` in a test environment because some executions request inputs not prefetched by default.

**Never bundle all of `~/.m2` into a release artifact** just because `go-offline` populated it. The cache can be huge and contain irrelevant versions and metadata meaningless to JAR consumers.

## 4. `target/`: Local Build Output, Not a Complete Handoff Package

In a standard Maven project, the output directory typically holds:

```text
target/
├── classes/
├── test-classes/
├── generated-sources/
├── maven-status/
├── surefire-reports/
├── maven-archiver/
└── handoff-demo-1.0.0.jar
```

The tree varies by packaging, plugins, active profiles, and executed phases. There is no `surefire-reports` if tests haven't run, and no JAR if packaging hasn't executed in a JAR project.

### 4.1. Build Intermediates vs. Final Outputs

| Path | Nature | Should be handed off? |
| --- | --- | --- |
| `target/classes/` | Compiled classes/resources | Usually **no** when delivering a JAR |
| `target/test-classes/` | Compiled test classes | Never include in production packages by default |
| `target/surefire-reports/` | XML/text unit-test results | Can **attach as evidence**, not a runtime artifact |
| `target/generated-sources/` | Generated source code | Hand off only if a contract requires it |
| `target/maven-status/` | Compiler/build bookkeeping | No |
| `target/handoff-demo-1.0.0.jar` | Packaged application JAR | Yes, after tests/QA and inspection |
| `target/*-sources.jar` | Classified source artifact if generated | Yes if library release policy requires it |
| `target/*-javadoc.jar` | API docs artifact if generated | Yes if release policy requires it |
| `target/*.war` | WAR deployment package if WAR packaging | Yes, per application |
| `target/site/` | HTML site/reports if Site lifecycle ran | Yes if publishing site, not JAR runtime |

**Do not assume `target` always holds exactly one JAR.** Projects with classifiers, shade/assembly plugins, or multi-module layouts produce multiple files. Know which file is the **final artifact** and which are intermediate or original unshaded files.

### 4.2. What Does `mvn clean` Delete?

By default, Maven Clean Plugin deletes the project build output directory, usually:

```text
target/
```

It **does not automatically delete** the `~/.m2/repository` local repository and **does not delete** CI artifacts already uploaded to remote CI storage.

Thus learners can run `mvn clean verify` for clean outputs while reusing downloaded dependencies and plugins in the local repository.

Illustration of three distinct scopes:

```text
mvn clean:
  target/ is deleted and rebuilt

~/.m2/repository:
  retains existing dependency/plugin caches

CI artifact archive:
  remains in CI storage until retention expiry or deletion
```

### 4.3. Why Doesn't `target/` Automatically Persist Across Jobs?

GitHub-hosted runners and many GitLab runners allocate an isolated workspace per job. Once the build job finishes, **never assume the filesystem persists for the next job**.

Even on self-hosted runners reusing disks, never treat accidental workspace persistence as a contract—it introduces stale outputs, race conditions, and weak auditability. Always **upload artifacts** or publish packages through supported mechanisms.

## 5. CI Cache and CI Artifacts: Both Store Files, Different Contracts

Per official GitHub Actions and GitLab CI documentation:

- **Cache:** reuses files expensive to download or recompute for speed. A cache can miss, be evicted, be absent, or live in another namespace.
- **Artifact:** stores **a job's outputs** for download after completion, inter-job/stage sharing, or evidence retention.

### 5.1. Focused Comparison

| Criterion | Cache | CI Artifact |
| --- | --- | --- |
| Primary source | Downloaded dependencies/plugins or regenerable intermediates | Build outputs/reports/evidence |
| Purpose | Performance | Handoff, review, retention |
| Persistence | Best effort per key, quota, policy | Bound to job/run and configured retention |
| Identity | Cache key and cache namespace | Workflow/job/run, artifact name/ID |
| On miss | Re-downloaded/rebuilt; build still proceeds | Downstream job **lacks inputs** and fails |
| When stale | Wrong dependency or incremental state | Risk of deploying wrong build if run/digest unchecked |
| Security | Cache poisoning / secret leakage risks | Must restrict downloads, retention, sensitive contents |
| Downstream deploy | **Never use as release proof** | Usable if hash/approval verified |
| Put `~/.m2` in it? | Commonly yes, per policy | No |
| Put final JAR in it? | Not by default | **Yes** |
| Is it a Maven GAV repository? | No | No, unless separately published |

**Note:** some CI caching tools permit caching intermediate build outputs. While valid for speedups, **never turn a cache into a release handoff**. Restoring a cache entry never replaces running QA on the current code.

### 5.2. A Cache Miss Is Normal; an Artifact Miss Is a Handoff Failure

Scenario:

```text
Build job, run #101:
  Cache miss -> download JUnit/plugins -> compile/test -> build JAR -> upload artifact

Build job, run #102:
  Cache hit  -> skip downloading JUnit/plugins -> compile/test -> build JAR -> upload artifact

Handoff job, run #102:
  Download artifact from run #102 -> verify SHA-256 -> run JAR
```

On a cache miss, the pipeline must still work provided remote repositories and policies allow it. If the handoff job cannot download **run #102's artifact**, the pipeline must fail rather than rummaging through a cache for a similarly named file.

### 5.3. Never Cache the Same Path as Artifact Output

Dangerous example:

```text
Cache path: target/
Artifact path: target/
```

A cache from a prior run can restore a stale JAR; a fresh artifact can overwrite it; and restore ordering varies by platform. GitLab docs explicitly warn that caching and artifacting the same path causes overlaps because caches typically restore before artifacts.

**Cleaner policy:**

```text
Cache:      Maven local repo (.m2/repository)
Build:      mvn clean verify
Artifact:   only handoff JAR + POM + test report/checksum
```

If you want to cache compiler intermediates for speed, keep separate cache keys/staleness policies and still mandate QA on final outputs; never mix them with release artifacts.

## 6. Minimum Handoff Contract: "Which File, Which Run, Which Exact Bytes?"

A **handoff manifest** for a Java JAR should answer:

1. **Artifact filename:** e.g., `handoff-demo-1.0.0.jar`.
2. **Maven coordinates:** `org.example:handoff-demo:jar:1.0.0`.
3. **Source:** repository, checked-out commit SHA/tag.
4. **CI run:** workflow/job/build ID, URL, and builder identity.
5. **Quality:** test command, test count, failures/errors/skipped, and policy gates.
6. **SHA-256:** digest computed on the **final JAR bytes** after packaging.
7. **POM:** the POM used/published; version and dependencies.
8. **Retention:** how long kept, who can download, whether it expires.
9. **Destination:** next job, staging repository, or target registry.
10. **Approval/provenance:** signatures, attestations, or release approvals as required.

Not every PR build needs full signatures and an SBOM; however, **final filename + build run identity + test status + digest** is a solid foundation to avoid shipping the wrong file.

### 6.1. Recommended Handoff Bundle

```text
handoff/
├── handoff-demo-1.0.0.jar
├── pom.xml
├── TEST-org.example.ci.ArtifactAppTest.xml
└── handoff-demo-1.0.0.jar.sha256
```

This is a **sample bundle**, not something Maven creates automatically in full. `pom.xml` is copied into the handoff folder; the checksum is generated via CLI; the test XML comes from Surefire.

When handing off a **Maven library** with sources/Javadoc classifiers, a WAR, or a container image, adapt the contract to the artifact type. Never hardcode `*.jar` if the deliverable is `*.war`, `.zip`, a Docker image digest, or a POM-only module.

### 6.2. Compute SHA-256 on the JAR, Not the CI's ZIP Wrapper

GitHub/GitLab may compress artifact bundles into an archive for storage/download. Archive bytes, metadata, compression, and entry ordering **need not match the inner JAR bytes**.

Sound verification:

```text
SHA-256(final JAR produced in build job)
                 ==
SHA-256(JAR after downloading artifact in downstream job)
```

When verifying signatures, check the **actual JAR/POM files** after downloading against trusted keys/provenance policies—do not trust a nicely named archive alone.

## 7. Runnable Java 17 Project: Caching JUnit While Handing Off the Application JAR

This simple lab intentionally includes a **JUnit test dependency** so Maven downloads libraries/plugins, while the main application **needs no JUnit at runtime**. Thus you can run `java -jar` directly and clearly see the cache as an input and the JAR as an output.

### 7.1. Project Structure

```text
handoff-demo/
├── pom.xml
└── src/
    ├── main/java/org/example/ci/ArtifactApp.java
    └── test/java/org/example/ci/ArtifactAppTest.java
```

Requirements: **JDK 17+**, Maven **3.9.x**, Maven Central or an approved mirror able to resolve plugins/dependencies.

### 7.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>handoff-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Handoff Demo</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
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
                <version>3.5.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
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
                            <mainClass>org.example.ci.ArtifactApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Key points in the POM:**

- `junit-jupiter` has **`test` scope** to compile/run tests; it is not packaged into the production JAR.
- Compiler Plugin is pinned at **3.14.1** with `maven.compiler.release=17`.
- Surefire Plugin **3.6.1** runs JUnit tests at phase `test`.
- JAR Plugin **3.5.1** builds the JAR and sets `Main-Class` so it runs with `java -jar`.
- Clean Plugin **3.5.0** deletes `target` on `clean` without deleting the Maven local repo.
- `project.build.outputTimestamp` stabilizes archive timestamps on supporting plugins; it **does not guarantee the whole build is reproducible**.
- No `<distributionManagement>` or credentials exist in the POM; the demo only **builds and hands off**, without uploading to a remote release repository.

### 7.3. `src/main/java/org/example/ci/ArtifactApp.java`

```java
package org.example.ci;

public final class ArtifactApp {
    private ArtifactApp() {
    }

    public static int add(int left, int right) {
        return Math.addExact(left, right);
    }

    public static String message() {
        return "handoff-demo: 2 + 3 = " + add(2, 3);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Main code uses only JDK 17's `java.base`. `Math.addExact` returns `5` for `2+3` and throws `ArithmeticException` on `int` overflow; we test both cases.

### 7.4. `src/test/java/org/example/ci/ArtifactAppTest.java`

```java
package org.example.ci;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ArtifactAppTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, ArtifactApp.add(2, 3));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> ArtifactApp.add(Integer.MAX_VALUE, 1));
    }

    @Test
    void producesStableLabel() {
        assertEquals("handoff-demo: 2 + 3 = 5",
                ArtifactApp.message());
    }
}
```

Three tests show that **test dependencies are build inputs**. Tests live under `src/test/java`, compiled `.class` files in `target/test-classes`, and test XMLs in `target/surefire-reports`. They are not entry points of the production JAR.

### 7.5. Running the Project

In the directory containing the POM:

```bash
java -version
mvn -version
mvn -B -ntp clean verify
```

If the environment resolves dependencies and tests PASS, Maven generates:

```text
target/classes/org/example/ci/ArtifactApp.class
target/test-classes/org/example/ci/ArtifactAppTest.class
target/surefire-reports/TEST-org.example.ci.ArtifactAppTest.xml
target/handoff-demo-1.0.0.jar
```

**Expected** test summary:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
```

Do not treat that line as an actual log until Maven has run; it is **the expected outcome of the three written JUnit tests**. CI jobs must verify test runner status and executed test counts.

### 7.6. Running the Created JAR Directly

```bash
java -jar target/handoff-demo-1.0.0.jar
```

**Exact stdout from `ArtifactApp.main`:**

```text
handoff-demo: 2 + 3 = 5
```

No JUnit JAR is needed at runtime because the application never references JUnit. If you change the app to use external runtime libraries, a **thin JAR** will need proper classpath/dependency packaging; `~/.m2` on the build machine **does not** make an arbitrary JAR run standalone on another machine.

### 7.7. Inspecting the JAR and Test Output

```bash
jar tf target/handoff-demo-1.0.0.jar
```

Expected entries:

```text
META-INF/MANIFEST.MF
org/example/ci/ArtifactApp.class
```

On a full JDK 17, the `jar` tool is included. `jar tf` output may also list Maven metadata; do not expect only those two lines.

### 7.8. Assembling the Handoff Bundle

On Linux/macOS with `cp` and GNU/coreutils `sha256sum`:

```bash
mkdir -p handoff
cp target/handoff-demo-1.0.0.jar handoff/
cp pom.xml handoff/pom.xml
cp target/surefire-reports/TEST-org.example.ci.ArtifactAppTest.xml handoff/
(
  cd handoff
  sha256sum handoff-demo-1.0.0.jar > handoff-demo-1.0.0.jar.sha256
)
```

**This copies specific files** and computes the post-build checksum rather than copying all of `target` or `.m2`. On macOS without `sha256sum`, use:

```bash
shasum -a 256 handoff/handoff-demo-1.0.0.jar
```

If you want a GNU `sha256sum -c`-compatible checksum file, use the matching tool or script format; never assume both `shasum` and `sha256sum` exist on every OS.

### 7.9. Creating the Handoff in Windows PowerShell

From the project root:

```powershell
New-Item -ItemType Directory -Force -Path .\handoff | Out-Null
Copy-Item .\target\handoff-demo-1.0.0.jar .\handoff\
Copy-Item .\pom.xml .\handoff\pom.xml
Copy-Item .\target\surefire-reports\TEST-org.example.ci.ArtifactAppTest.xml .\handoff\

$hash = (Get-FileHash -Algorithm SHA256 `
    .\handoff\handoff-demo-1.0.0.jar).Hash.ToLowerInvariant()

"$hash  handoff-demo-1.0.0.jar" |
    Set-Content -Encoding Ascii .\handoff\handoff-demo-1.0.0.jar.sha256
```

The generated checksum line matches the common `sha256sum` format: 64 hex chars, two spaces, and the filename. On Windows you can re-verify using `Get-FileHash` and compare values without installing GNU tools.

**Never copy `~/.m2/repository` into `handoff/`.** That directory is a library and plugin cache, not part of this JAR's deployment contract.

## 8. GitHub Actions: `setup-java cache: maven` vs. `upload-artifact`

The workflow below **intentionally splits into two jobs** to show the boundary clearly. It triggers only on pushes to `main` or manual dispatch; no publisher secrets are needed.

File `.github/workflows/java-handoff.yml`:

```yaml
name: Maven cache versus build artifact

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK 17 and Maven cache
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Build and run tests
        run: mvn -B -ntp clean verify

      - name: Prepare exact handoff files
        run: |
          mkdir -p handoff
          cp target/handoff-demo-1.0.0.jar handoff/
          cp pom.xml handoff/
          cp target/surefire-reports/TEST-org.example.ci.ArtifactAppTest.xml handoff/
          (cd handoff && sha256sum handoff-demo-1.0.0.jar > handoff-demo-1.0.0.jar.sha256)

      - name: Upload tested build output
        uses: actions/upload-artifact@v4
        with:
          name: java17-package-${{ github.run_id }}
          path: handoff/
          if-no-files-found: error
          retention-days: 14

  inspect-handoff:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - name: Set up JDK for the consumer job
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Download handoff from this run
        uses: actions/download-artifact@v4
        with:
          name: java17-package-${{ github.run_id }}
          path: handoff/

      - name: Verify bytes and execute
        run: |
          cd handoff
          sha256sum -c handoff-demo-1.0.0.jar.sha256
          java -jar handoff-demo-1.0.0.jar
```

### 8.1. What Does Each Part Do?

- `actions/setup-java@v4` with `cache: maven` enables GitHub's Maven dependency caching; essentially reusing local Maven repository downloads.
- `mvn -B -ntp clean verify` **still runs the build and tests** even on a cache hit.
- `handoff/` contains only the files chosen as outputs and evidence.
- `actions/upload-artifact@v4` stores those files under an **artifact name tied to the run ID**.
- `if-no-files-found: error` prevents a wrong glob/path from letting the upload step appear "green."
- Job `inspect-handoff` runs on a **separate runner/job** and cannot see `build`'s `target/`.
- `actions/download-artifact@v4` fetches the named output from **this exact workflow run**.
- `sha256sum -c` verifies the **downloaded JAR** matches the checksum recorded at build time.
- `java -jar` runs the handed-off file without re-running Maven compile.

### 8.2. Verification Boundaries of This Example

The workflow uses `actions/checkout@v4`, `setup-java@v4`, and `upload/download-artifact@v4` for readability. Production setups defending against action substitution should pin GitHub Actions to **verified commit SHAs**, enforce branch protections, and maintain an action allowlist.

**A checksum bundled inside the same artifact detects transfer/extraction corruption or wrong files**, yet if an attacker alters **both the JAR and the checksum** at the source, the two still match. Releases require expected digests/attestations from a trusted authority and approval/provenance policies.

`retention-days: 14` is an **illustrative** choice; actual limits depend on repository/org/enterprise settings. CI artifacts expire, so long-lived packages must be published to a repository with proper retention.

### 8.3. What If the Workflow Only Caches Maven Without Uploading Artifacts?

For example:

```yaml
- uses: actions/setup-java@v4
  with:
    distribution: temurin
    java-version: '17'
    cache: maven
- run: mvn clean verify
```

this reduces downloads, yet **provides no deliverable file to downstream jobs**. If reviewers want to download artifacts from the GitHub UI, artifact upload must still be configured. GitHub docs clearly separate *dependency caching* from *workflow artifacts*.

### 8.4. What If the Artifact Is Missing on Download?

Check:

1. Did the `build` job PASS?
2. Did `Prepare exact handoff files` produce all files?
3. Does `upload-artifact` set `if-no-files-found: error`?
4. Does the artifact name match the run ID?
5. Does the download job specify `needs: build`?
6. Is the artifact still within retention and accessible?
7. Was the file downloaded into `handoff/` or a different directory?
8. Does the SHA-256 match after download?

**Never fall back to a cache or an old runner's JAR** when the deliverable artifact is missing.

## 9. GitLab CI/CD: `cache:` and `artifacts:` Are Two Separate Configurations

Example `.gitlab-ci.yml` for a pipeline running on a **reviewed default branch**. The Maven cache sits **inside the workspace** because GitLab cache paths must reside inside the project directory:

```yaml
stages:
  - build
  - inspect

build:
  image: maven:3.9-eclipse-temurin-17
  stage: build
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  cache:
    key:
      files:
        - pom.xml
    paths:
      - .m2/repository/
    policy: pull-push
  script:
    - mvn -B -ntp "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository" clean verify
    - mkdir -p handoff
    - cp target/handoff-demo-1.0.0.jar handoff/
    - cp pom.xml handoff/
    - cp target/surefire-reports/TEST-org.example.ci.ArtifactAppTest.xml handoff/
    - cd handoff && sha256sum handoff-demo-1.0.0.jar > handoff-demo-1.0.0.jar.sha256
  artifacts:
    when: on_success
    paths:
      - handoff/
    expire_in: 14 days

inspect:
  image: eclipse-temurin:17-jdk
  stage: inspect
  needs:
    - job: build
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - cd handoff
    - sha256sum -c handoff-demo-1.0.0.jar.sha256
    - java -jar handoff-demo-1.0.0.jar
```

### 9.1. Why Use `.m2/repository` Instead of `~/.m2/repository`?

GitLab CI cache paths are declared **relative to the project directory**. Therefore Maven is invoked with:

```bash
"-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"
```

so downloaded files land in `.m2/repository` inside the checkout, where `cache.paths` can archive them. If Maven still downloads into `HOME` while GitLab caches project `.m2/`, the cache will **miss the actual data**.

This example **never caches credential files** or secret-bearing `settings.xml`. `.m2/repository` only holds Maven artifacts/metadata for this build.

### 9.2. Why Does `cache:key:files` Rely on `pom.xml`?

When the POM changes, the cache key rotates. This avoids sharing one cache key across all source configs, yet **does not lock every other dependency input**:

- Parent/BOM POMs can change if a repository permits overwrites.
- Multi-module projects contain multiple `pom.xml` files.
- `SNAPSHOT`/range dependencies depend on metadata.
- Maven `settings.xml`, mirrors, JDKs, or plugin configs can vary.

In monorepos or multi-module projects, base cache keys on **all relevant build descriptor files**, Maven/JDK/runner context, and trust boundaries, or partition caches by branch/project.

### 9.3. Why Are Artifacts the Contract Between Two Jobs?

`needs: [job: build, artifacts: true]` instructs `inspect` to download artifacts produced by `build` along that exact pipeline dependency. CI artifacts extract into `inspect`'s workspace, providing `handoff/` for verification and execution.

`cache:` must never be used as a substitute to pass JARs across stages; GitLab docs recommend **artifacts** for inter-job outputs.

### 9.4. Why Does the Example Restrict to the Trusted Default Branch?

A `pull-push` cache can accept data written by untrusted code; if runner/cache sharing policies are weak, cache poisoning can make trusted builds consume altered bytes. Restricting via `rules` prevents untrusted merge requests from updating the same cache namespace.

In production CI, also consider **protected vs. unprotected branches**, runner isolation, artifact sharing rules, and publish rights. A default-branch restriction **alone is insufficient** if users can edit workflows or cache keys without review.

### 9.5. What Does `artifacts: when: on_success` Do?

It uploads the handoff only when the **build job succeeds**. Never publish a JAR from a failed build merely because `artifacts: when: always` swept up an unclean `target/` workspace.

To retain logs/test reports on failure, define a **separate failure-reporting artifact** restricted to diagnostic paths, and never let deploy jobs consume packages that did not PASS. A pipeline can preserve test reports for debugging while still blocking release.

## 10. When to Use Maven `install` or `deploy` Instead of CI Workflow Artifacts?

These three commands mean different things:

```bash
mvn package
mvn install
mvn deploy
```

- `package` builds the artifact in project output, usually `target/...jar`.
- `install` runs the build lifecycle and installs the **artifact/POM into the Maven local repository** so other local projects can resolve it as a dependency.
- `deploy` runs the lifecycle and publishes to a **remote Maven repository** per `distributionManagement` or an appropriate publisher plugin.

### 10.1. `mvn install` Is Not a Handoff to Another Machine

After:

```bash
mvn -B clean install
```

you see the project's own files in the local repository:

```text
~/.m2/repository/org/example/handoff-demo/1.0.0/
    handoff-demo-1.0.0.jar
    handoff-demo-1.0.0.pom
```

**This is still the current machine's local repository.** Jobs on other runners do not automatically have this copy. A developer running `mvn install` so a local consumer builds does not prove the version exists in a remote repository.

### 10.2. `mvn deploy` Publishes by GAV

**Illustrative fragment** for a release POM:

```xml
<distributionManagement>
    <repository>
        <id>approved-releases</id>
        <url>https://repo.example.invalid/maven/releases</url>
    </repository>
</distributionManagement>
```

`.invalid` is intentionally non-functional; never run a live deploy with this fragment. Remote repositories use credentials in `settings.xml` or provider-specific flows, never tokens inside the POM.

**When to use which?**

- **CI artifact:** when downstream test/download/deploy steps in the workflow need the JAR, or for short-term logs/reports.
- **Maven repository:** when other teams/projects need to resolve versioned library artifacts via GAV long-term.
- **Container registry:** when the app is packaged as an OCI image and deployment pulls by **image digest**; you can still archive JAR evidence separately.

If a release pipeline passes CI artifacts before deploying, **promote the exact tested bytes** or verify SHA-256 matches between build and deploy jobs rather than rebuilding and assuming two JARs match.

### 10.3. Maven Artifact Classifier Is Not a CI Archive Name

In Maven:

```text
org.example:handoff-demo:jar:1.0.0
org.example:handoff-demo:jar:sources:1.0.0
```

distinguishes the main artifact from a source classifier (when sources are attached). A name like `java17-package-123456` in GitHub Actions is only a **CI artifact name**, not a Maven groupId/artifactId/version.

A CI archive can bundle multiple Maven artifacts, yet it does not replace published POMs, metadata, classifiers, and repository layouts used by dependency resolution.

## 11. What Must Be Preserved During Handoff?

Merely zipping `target/` is not enough. Depending on the product:

| Deliverable | Should include | Never add blindly |
| --- | --- | --- |
| Executable JAR | Final JAR + SHA-256 + commit/build ID + test result | Local `.m2` |
| Library JAR | Main JAR, published POM, sources/Javadoc per policy, signature/checksum | Private test classes/metadata |
| WAR | Final WAR + test evidence + deployment config **without secrets** | IDE caches or workspace state |
| Multi-module release | Each module GAV + artifact digest + parent POM/BOM refs | A single JAR standing in for all modules |
| CI debug bundle | Relevant logs, Surefire XML, redacted diagnostics | Passwords, tokens, personal settings |
| Static site | `target/site` HTML/assets per website policy | Maven caches and unused files |
| Docker/OCI image | Image digest + SBOM/provenance + deployment refs | Image tag alone without digest |

### 11.1. Never Upload All of `target/` Without Knowing Its Contents

`target/` can contain:

- Debug symbols, build logs, generated code, and temporary files.
- Test data containing credentials or sensitive info.
- Dependency copies or original unshaded JARs.
- Unapproved classifiers, samples, or artifacts.
- Stale files if `clean` wasn't run.

Upload only reviewed paths; run `mvn clean verify` and check file existence, size, and digests. Never accidentally expose test fixtures or secrets.

### 11.2. Checking the Final File Before Upload

On Linux:

```bash
test -s target/handoff-demo-1.0.0.jar
jar tf target/handoff-demo-1.0.0.jar
sha256sum target/handoff-demo-1.0.0.jar
```

- `test -s` fails if the file is missing or empty.
- `jar tf` inspects the archive structure.
- `sha256sum` computes the digest for post-handoff comparison.

**Note:** `jar tf` and SHA-256 do not prove code quality. Tests and release policies must be enforced by separate gates.

### 11.3. Verifying SHA-256 After Download

In a consumer job with GNU coreutils:

```bash
cd handoff
sha256sum -c handoff-demo-1.0.0.jar.sha256
```

Success typically looks like:

```text
handoff-demo-1.0.0.jar: OK
```

This is the **expected** `sha256sum -c` output on match; path/locale/tool differences can vary formatting. If the file or hash fails to match, **block deployment**.

### 11.4. POM and Test Reports Are Not Absolute Proof

A POM or CI test XML inside the same artifact archive could be modified if an account with artifact-upload access is compromised. For critical releases, link together:

```text
Source Git commit
    -> trusted CI run
    -> test results
    -> final artifact digest
    -> signature/provenance attestation
    -> approved deploy target
```

Never trust a filename like `release-latest.jar`, a `BUILD SUCCESS` line, or a JAR pulled out of a cache.

## 12. Key Points on Cache Keys, Retention, and Purging Data

### 12.1. What Should a Cache Key Depend On?

A cache key can combine:

```text
OS + JDK major + Maven distribution
+ pom.xml (and module POMs)
+ dependency lock / approved resolved inputs if any
+ repository profile / trust context
```

Never embed **secret values** directly in keys; keys can appear in logs/metadata. Never share one global cache key across private/protected workflows and untrusted PR workflows without verifying isolation.

**You do not need to touch the cache to change an artifact name.** Cache keys and CI artifact IDs solve two separate problems.

### 12.2. Cache Invalidation Does Not Fix Dependency Resolution Policy

Suppose the POM has:

```xml
<version>2.0.0-SNAPSHOT</version>
```

Rotating the cache key or wiping the cache may force Maven to download a **newer SNAPSHOT** rather than reproducing an older build. Version ranges can also resolve differently after repository metadata changes.

Reproducible releases require pinned versions, controlled mirrors/repositories, avoiding mutable releases, and recording input artifact digests. Caching only makes downloads faster or slower.

### 12.3. Cache Retention Differs from Artifact Retention

Caches can be evicted due to quotas, LRU, or TTLs, and must never serve as a release recovery source. CI artifacts also have retention windows—often configurable, yet not permanent archival storage.

For releases needing long-term traceability:

- Publish Maven artifacts to an approved immutable repository.
- Retain release provenance and test evidence long enough per SLA.
- Verify the SHA-256 of deployed artifacts.
- Keep backup/retention policies independent of ephemeral runner caches.

### 12.4. `mvn clean` Does Not Wipe Caches; Cleaning Caches Must Not Destroy Release Artifacts

To investigate dependency caches, use an isolated repo rather than wiping blindly:

```bash
mvn -B -Dmaven.repo.local=/tmp/m2-cleanroom clean verify
```

This uses a Unix example path to observe fresh downloads without destroying the developer's HOME Maven cache. For selective cleanup, Maven Dependency Plugin provides purge goals—understand their scope first.

**Never make `rm -rf ~/.m2/repository` your first reflex**, and never treat a cleared cache as "losing a published artifact" when releases live in the proper repository.

## 13. IDE: Why IDE Build/Run Differs from `mvn package`

IDEs such as IntelliJ IDEA, Eclipse/m2e, or VS Code Java can:

- Import the Maven POM and resolve dependencies through the local repository.
- Use their own compiler/incremental build or delegate builds to Maven.
- Output classes to `out/`, `bin/`, or `target/classes` depending on IDE/config.
- Launch the application from an IDE classpath containing downloaded dependencies.
- Run JUnit via the IDE's own test runner.
- Skip running `maven-jar-plugin` to build a final JAR.

Therefore **"Run in IDE succeeded"** does not prove:

```text
target/handoff-demo-1.0.0.jar
```

exists or runs on a clean machine.

### 13.1. Three Checks to Keep Separate

1. **IDE run:** convenient for debugging, with an IDE-managed classpath.
2. **Maven CLI `clean verify`:** standardizes lifecycle, plugins, tests, and packaged outputs.
3. **Artifact handoff test:** downloads the actual file to another environment, checks its checksum, and runs the JAR/WAR/container.

Some IDEs have a separate "Build Artifact" action creating a JAR differently from the POM; when CI uses Maven, always take Maven's output rather than an IDE-built file from another folder just because the name looks similar.

### 13.2. "Invalidate Caches" in an IDE Is Not Deleting the Maven Cache

IDEs keep indexes and workspace caches for code analysis, inspections, and navigation. Clearing IDE indexes **does not necessarily** delete Maven `~/.m2/repository`; conversely, deleting the Maven local repo **does not mean** IDE indexes sync immediately.

When encountering dependency issues:

- Check whether the IDE uses the right `settings.xml`, JDK, and Maven distribution.
- Compare `mvn -version` against IDE settings.
- Reimport/sync the Maven model properly.
- Check repository mirrors/auth and versions.
- If needed, test Maven CLI in a clean workspace.

**Never hand off artifacts to CI by copying an IDE cache directory.**

## 14. Multi-Module Maven: Handoff Is Not Just One Root JAR

Reactor example:

```text
platform-parent/       (packaging=pom)
├── common-lib/        (packaging=jar)
├── service-api/        (packaging=jar)
└── web-app/            (packaging=war)
```

`mvn clean verify` from the root produces:

```text
common-lib/target/common-lib-1.0.0.jar
service-api/target/service-api-1.0.0.jar
web-app/target/web-app-1.0.0.war
```

The root `pom` module typically has no `root/target/*.jar`. **Never write a CI upload glob `target/*.jar` at the root and assume the entire reactor was handed off.**

### 14.1. Defining the Exact Set of Deliverable Artifacts

- **Library release:** JAR/POM of each module published under exact GAVs.
- **Deployable application:** may hand off only the final app's WAR/boot JAR, yet still needs provenance and dependency inventory.
- **Integration-test stage:** may need helper module JARs, config files, and test reports.
- **Parent/BOM artifacts:** Maven POMs are publishable artifacts even without producing a JAR.

Create a release manifest listing every file/GAV/digest. If any file is missing, fail the job; never use overly broad wildcards that mark "a few JARs found" as PASS.

### 14.2. `mvn install` Helps Local Reactors, Not Distribution Contracts

Multi-module reactors resolve internal dependencies across modules, and teams sometimes run `mvn install` to cache module artifacts locally. Yet other jobs and consumers still require **CI artifacts or a remote Maven repository** holding the exact coordinates and bytes.

When using `-pl`/`-am` to build a subset, identify which modules were included; never expect root `target` to gather all outputs automatically.

### 14.3. Shade / Assembly / Spring Boot Repackage

A project may produce:

```text
target/original-app.jar
target/app.jar
target/app-exec.jar
```

or a shaded/repackaged file under another name. Which file is the **final deliverable** must be defined by plugin config and tests/deployment processes, not `find target -name '*.jar'` picking the first match.

**Digest and sign the final file**, then deploy those exact bytes. An intermediate JAR inside `target/` must never become a production artifact just because its name looks right.

## 15. Two-Job Workflow Proving Genuine Handoff

A CI-provider-agnostic verification pattern:

```text
Job A (builder):
  1. Checkout exact Git commit
  2. Setup JDK/Maven
  3. Restore dependency cache if available
  4. mvn clean verify, confirm 3 tests PASS
  5. Select final JAR, compute checksum
  6. Upload handoff artifact

Job B (consumer):
  1. Start on a fresh workspace/runner, independent of builder cache
  2. Download artifact from Job A of the same workflow run
  3. Check filename/version/size and SHA-256
  4. Read POM/evidence/test summary per policy
  5. Run java -jar or integration/smoke test
  6. Allow promotion/deployment only if all gates PASS
```

If Job B still succeeds even when the builder's cache is cleared, that is a healthy sign: **artifact handoff is cleanly decoupled from the dependency cache**. Job B still needs a network/runner JDK as appropriate to run smoke tests.

### 15.1. Do Not Silently Rebuild Between Jobs

Risky design:

```text
Job A: mvn clean verify -> JAR A -> tests PASS
Job B: mvn clean package -> JAR B -> deploy
```

JAR B can differ from A if timestamps, `SNAPSHOT`s, plugins, JDKs, or build inputs shift. If a rebuild is unavoidable, compare artifact digests and account for differences; otherwise, **promote file A directly**.

### 15.2. Cache Is an Input; Artifact Is Output Tied to Commit/Run

A proper release record should capture:

```text
sourceCommit = full Git object ID
mavenGav = org.example:handoff-demo:jar:1.0.0
buildRun = CI run/job ID
toolchain = JDK/Maven build image
tests = 3 executed, 0 failed, 0 errors, 0 skipped (if true)
artifactSha256 = actual hash of the JAR
artifactLocation = CI artifact URL or registry coordinates
deployment = environment + verified digest
```

All fields above are **values to record**, never fabricated run IDs or hashes. Build scripts must extract them from CI, Git, and the real file.

## 16. Security When Storing Caches and Artifacts

### 16.1. Never Put Secrets in Caches

Maven `settings.xml` can hold private repository credentials. An overly broad cache path:

```text
~/.m2/
```

can accidentally archive `settings.xml`, `settings-security.xml`, server tokens, or other files inside the Maven home directory.

**Cache only `.m2/repository` where appropriate**, and audit for private artifacts or sensitive metadata. Protected and untrusted branches have distinct security boundaries; prevent fork PRs from reading caches containing private dependencies if policy forbids it.

### 16.2. Cache Poisoning

Caches can be poisoned if untrusted workflows can write bytes later restored by trusted release jobs, making Maven Resolver or plugins consume untrusted inputs even with an unchanged `pom.xml`.

Mitigations:

- Partition caches by trust level, branch, and project.
- Never allow untrusted PRs to update caches used by trusted releases.
- Pin plugin/dependency versions and use approved repositories.
- Validate checksums and provenance per policy.
- Use isolated runners/containers.
- Evict suspected caches and re-verify from approved sources.
- Never treat a restored cache as "QA-verified."

### 16.3. CI Artifacts Also Need Access Controls and Retention

A CI artifact can contain test logs, stack traces, internal URLs, configs, or test payloads. Therefore:

- Upload only approved files.
- Never embed private tokens in compiled resources or logs.
- Restrict who can download artifacts.
- Configure retention to match audit needs.
- Never store a real `settings.xml` inside a public artifact archive.
- For critical binary releases, verify signatures/attestations and repository provenance.

### 16.4. Checksums Inside the Same Bundle Are Insufficient Against Deliberate Tampering

Bundling both `jar` and `.sha256` lets consumers verify the downloaded file matches the bundle's record. Yet anyone able to modify **both** can forge a matching pair.

For strict releases, verify the expected digest against a **trusted CI attestation/approval** or a valid cryptographic signature. `sha256sum -c` is a useful integrity check, not complete supply-chain verification.

## 17. Troubleshooting Common Issues

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Runs in IDE yet JAR is missing | Only built/ran classes inside IDE | Run `mvn clean package` or `verify` |
| JUnit exists in `.m2`, JAR missing | `.m2` holds inputs, not target outputs | Check `target/` |
| Job B cannot find JAR | Missing upload/download artifact | Add CI artifact handoff |
| Cache hit yet deployable missing | Cache does not store deliverables | Upload the actual final artifact |
| Build slow on cache miss | Cache evicted / key mismatch | Re-download deps; never skip tests |
| GitHub upload passes with empty bundle | Wrong path or missing fail check | Set `if-no-files-found: error` |
| GitLab `.m2/` cache empty | Maven downloaded into HOME | Set `-Dmaven.repo.local` inside project |
| Downstream GitLab job misses `handoff/` | Missing `artifacts:` or `needs:artifacts` | Configure artifact passing |
| Job B grabs wrong run's artifact | Name/URL not scoped to run | Scope handoff to current run/`needs` |
| Same-named JAR has different hash | Rebuild / nondeterministic inputs | Halt deploy, compare digests |
| `mvn clean` deleted JAR | `target/` is build output | Rebuild or download CI artifact |
| Did `mvn clean` wipe the cache? | Confused `target` with local repo | `~/.m2` remains; verify path |
| `mvn -o` fails | Missing plugin/dependency in cache | Prefetch or build online |
| `mvn -U` pulls different dependency | `SNAPSHOT`/metadata updated | Pin release inputs, diff graph |
| `java -jar` gives `no main manifest attribute` | Missing `Main-Class` | Configure JAR Plugin |
| `java -jar` gives `ClassNotFound` | Thin JAR lacks runtime deps | Package dependencies/runtime properly |
| `jar tf` has `.class`, missing test XML | Surefire skipped or didn't run | Check test phase/logs |
| Copying all of `target/` makes bundle huge | Uploading intermediates | Select only deliverable files |
| Release artifact expired after 14 days | CI artifact retention elapsed | Publish to immutable registry / long-term store |
| `mvn install` done, runner B fails to resolve | `install` only updates local repo A | Use remote registry or artifact handoff |
| Deployed Maven artifact differs from QA's | Rebuilt during deploy | Promote exact tested bytes |
| Multi-module only uploads root `target/*.jar` | Outputs live in child modules | List each module's paths |
| Both `original-*.jar` and final JAR present | Shade/Boot/Assembly renamed output | Pick the final deployable |
| Checksum passes on altered file | JAR and checksum both tampered | Trusted digest/signature/attestation |
| Runner cache holds private repo token | Cache path too broad | Revoke token, narrow cache paths |
| PR workflow could poison cache | Missing trust boundary | Protect cache keys/branches/runners |
| Tests failed yet CI uploaded JAR | Wrong `when: always`/step condition | Publish packages only when `verify` PASSES |
| Uploaded `pom.xml` mismatches JAR | Rebuild / version drift | Tie together source commit, GAV, hash |
| Artifact named `"latest"` | Name reused/ambiguous | Include run ID/version/digest |
| Surefire report from prior build | Missing `clean` or cached `target` | Run `mvn clean verify`, inspect fresh XML |

### 17.1. Runbook for Missing Handoff Files

1. Identify which job **produces** the file and the exact lifecycle command run.
2. Check `mvn -version`, JDK, POM version, and packaging.
3. Read compile/test/package logs and confirm the build PASSED.
4. List `target/` inside the **builder job itself**.
5. Verify upload paths/globs, file sizes, and artifact names.
6. Verify CI artifact storage, retention, and download permissions.
7. Verify the consumer job actually downloads the artifact from the right run.
8. Compare the file checksum after download.
9. On hash mismatch, halt promotion and investigate.
10. If other projects consume it as a Maven library, inspect the remote Maven GAV registry separately.

## 18. Team Design Decisions to Standardize

| Decision | Recommended direction |
| --- | --- |
| Build entry point | Maven CLI + POM, never IDE-specific output |
| Cache | Dependencies/plugins only, explicit paths, isolated by trust level |
| Cache key | Build descriptors + OS/JDK/profile context as needed |
| CI package artifact | Final file(s) and checksums; never upload all of `.m2` |
| Inter-job transfer | `upload/download-artifact`, GitLab `artifacts/needs` |
| Test evidence | Fresh Surefire XML from same run, test counts and status |
| Delivery identity | Maven GAV + CI run + Git SHA + artifact digest |
| Retention | Short-term in CI; immutable repository for long-term releases |
| Publisher | Protected jobs only; never give tokens to PR builds |
| Rebuild | Avoid during promotion; if forced, verify digest equality |
| Multi-module | Explicitly list module artifacts; never glob root blindly |
| Incident response | Preserve logs/evidence, compare hashes, isolate corrupted caches |

### 18.1. When Is Caching **Not** Needed?

- Small builds with few dependencies and fast networking.
- Cache transfer/storage overhead outweighs savings.
- Reproducibility/security policies require every build to pull fresh inputs from an approved immutable repository.
- Workflows run untrusted code where cache sharing is hard to isolate.

**You can still hand off cleanly without caching** if artifact upload and verification are designed right. Conversely, great caching with poor artifact retention still yields unreliable handoffs.

### 18.2. When Are Inter-Job CI Artifacts Unnecessary?

If a **single job** builds, tests, and deploys within the same workspace, it can read `target/` directly inside that job. Even then, release evidence and rollback needs normally call for **storing the final binary in a controlled store**.

For a **Maven library published directly to a repository**, keeping an extra CI artifact ZIP may be unnecessary if repository immutability, test provenance, and retention already meet policy. Both mechanisms complement each other and aren't always needed simultaneously.

## 19. Self-Check Questions

**1.** What is `~/.m2/repository` mainly used for?  
**Answer:** The local Maven repository for dependencies, plugins, metadata, and artifacts installed with `mvn install`.

**2.** What does `target/` hold?  
**Answer:** Outputs and intermediates of a workspace Maven build.

**3.** Does a cache hit prove tests PASSED?  
**Answer:** No; you must run and check the test runner.

**4.** Does `mvn clean` delete `~/.m2/repository`?  
**Answer:** Not by default.

**5.** Can `mvn clean` remove JARs under `target/`?  
**Answer:** Yes, because it cleans build outputs.

**6.** Does `mvn -o` guarantee a reproducible build?  
**Answer:** No; it merely uses whatever is in the local repository.

**7.** Does `dependency:go-offline` build the application JAR?  
**Answer:** No; its purpose is pre-resolving build inputs.

**8.** Does `mvn install` push artifacts to Maven Central?  
**Answer:** No; it installs into the local repository.

**9.** Is `mvn deploy` the same as GitHub `upload-artifact`?  
**Answer:** No; Maven `deploy` publishes to a Maven repository, while `upload-artifact` stores CI workflow outputs.

**10.** Does a new job automatically see the previous runner's `target/`?  
**Answer:** Never assume so; use CI artifact transfer.

**11.** Why shouldn't `target/` be cached as a deployment source?  
**Answer:** Risk of stale/intermediate outputs; caches are not handoff contracts.

**12.** Why does the final JAR need a checksum?  
**Answer:** To compare bytes before and after handoff and deployment.

**13.** Is a checksum inside the same artifact archive sufficient against tampering?  
**Answer:** No, if an attacker can modify both the JAR and checksum; trusted digests/signatures are required.

**14.** What does `cache: maven` in `setup-java` do?  
**Answer:** Speeds up restoring/saving local Maven dependencies; it does not upload output JARs.

**15.** What does `actions/upload-artifact` do?  
**Answer:** Saves job-created files as CI artifacts for downloading, viewing, or sharing across jobs.

**16.** How does `if-no-files-found: error` help?  
**Answer:** Fails fast when an upload path is wrong or missing.

**17.** Why does GitLab need `-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository`?  
**Answer:** Places the Maven cache inside the project directory so GitLab `cache.paths` can archive it.

**18.** Should GitLab use `cache` or `artifacts` to pass JARs between stages?  
**Answer:** `artifacts` and `needs`/`dependencies`.

**19.** Why never put a token-bearing `settings.xml` into a cache?  
**Answer:** It can leak secrets across jobs, branches, and runners.

**20.** Is a release artifact sitting in `~/.m2` enough for other machines to resolve?  
**Answer:** No; a remote Maven repository or handoff of the bytes is required.

**21.** Why can a Maven thin JAR run in an IDE yet fail on another machine?  
**Answer:** The IDE provides the runtime classpath; the standalone JAR lacks external runtime dependencies.

**22.** What must multi-module uploads watch out for?  
**Answer:** Artifacts live inside each module's `target`, not necessarily root `target`.

**23.** Can every `target/*.jar` be treated as the final deployable?  
**Answer:** No; there may be original, shaded, sources, or test-classifier JARs.

**24.** When a CI artifact expires, how should long-term releases be preserved?  
**Answer:** Publish to an immutable repository/registry and retain provenance.

**25.** If a deploy job rebuilds the JAR, what must be verified?  
**Answer:** That the new file has the exact digest tested/approved, or better yet, promote the exact QA-tested file.

**26.** Should clearing a cache ever erase a published release?  
**Answer:** No; releases live separately in a proper artifact repository.

**27.** What defines a proper handoff?  
**Answer:** Right final file, right run/commit/GAV, QA PASS, verified digest, and clear access/retention controls.

**28.** Does IDE "Invalidate Caches" equal deleting the local Maven repo?  
**Answer:** Not necessarily; IDE indexes and Maven dependency caches are separate layers.

## 20. Practical Team Checklist

- [ ] Build using an explicit Maven lifecycle matching CI's POM and toolchain.
- [ ] Know the exact Maven local repo path; never confuse `~/.m2` with `target/`.
- [ ] Never use a CI dependency cache to hand off final JARs.
- [ ] Run `mvn clean verify` and ensure Surefire executes the expected test count.
- [ ] Select the exact final binary after packaging/shading/repackaging.
- [ ] Compute a checksum on the **final file** and store it with evidence.
- [ ] Record Git SHA, Maven GAV, and CI run ID/URL in the release record.
- [ ] Upload only needed files, never entire caches.
- [ ] Collect test reports from the exact build run.
- [ ] Configure CI uploads to fail if expected files are missing.
- [ ] Consumer jobs download artifacts from the exact matching run.
- [ ] Consumer jobs verify checksums and smoke-test the downloaded file.
- [ ] Builds still succeed on cache misses when repositories are reachable.
- [ ] Cache keys follow a strategy covering build descriptors, JDK, and branch trust.
- [ ] Never store secrets in caches or public artifacts.
- [ ] CI artifacts have retention fitting review and handoff needs.
- [ ] Long-term releases reside in an immutable artifact repository/registry.
- [ ] `mvn install` is never confused with remote publication.
- [ ] Multi-module setups list every module's required artifacts.
- [ ] Have a separate QA policy for failure diagnostic outputs.
- [ ] Never publish files from failed or test-skipped builds.
- [ ] When reproducible releases are required, verify input digests and toolchains.
- [ ] Verify signers/trusted identities when signatures/provenance are used.
- [ ] On cache corruption, never blindly delete another user's or runner's `~/.m2`.
- [ ] When a handoff artifact is missing, inspect upload/download configs and run IDs first.

## 21. Official References

1. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — `localRepository`, mirrors, and server settings.
2. [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html) — local/remote repositories and Maven Resolver.
3. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — compile/test/package/verify/install/deploy.
4. [Maven Clean Plugin — Usage](https://maven.apache.org/plugins/maven-clean-plugin/usage.html) — cleaning project target build outputs.
5. [Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/) — packaging main application JARs.
6. [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/) — JUnit execution and XML reports.
7. [Maven Dependency Plugin 3.11.0 — go-offline](https://maven.apache.org/components/plugins/maven-dependency-plugin/go-offline-mojo.html) — pre-resolving project dependencies/plugins.
8. [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — inspecting resolved dependency graphs.
9. [GitHub Actions — Dependency caching](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching) — caching as optimization for downloaded inputs.
10. [GitHub Actions — Workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts) — storing job outputs and sharing across jobs.
11. [GitHub Docs — Building and testing Java with Maven](https://docs.github.com/en/actions/tutorials/build-and-test-code/java-with-maven) — `setup-java` Maven caching and uploading artifacts.
12. [GitHub Actions — Store and share data with workflow artifacts](https://docs.github.com/en/actions/how-tos/writing-workflows/choosing-what-your-workflow-does/storing-and-sharing-data-from-a-workflow) — upload/download and retention.
13. [GitLab Docs — Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/) — cache vs. artifacts.
14. [GitLab Docs — CI/CD YAML syntax](https://docs.gitlab.com/ci/yaml/) — cache keys, artifacts, `needs`.
15. [GitLab Docs — Maven packages in package registry](https://docs.gitlab.com/user/packages/maven_repository/) — publishing Maven GAVs to GitLab registry.
16. [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) — `outputTimestamp` and binary reproducibility.

**Conclusion:** `~/.m2/repository` and CI caches keep Maven from **re-downloading libraries and plugins on every run**; `target/` holds **local outputs from compile/test/package**; and CI artifacts/Maven repositories are **where the final tested file is identified, handed off, and retained per policy**. A cache can disappear and the build can still re-run; **the deployed artifact must be the exact QA-tested bytes transferred verifiably**.
