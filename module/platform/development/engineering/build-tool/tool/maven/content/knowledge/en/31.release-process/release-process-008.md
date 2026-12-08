# Policy Against Replacing Published Release Artifacts

## 1. What Is Release Immutability?

In Maven, a **published release artifact** must continue to represent the exact content and metadata that were originally released. You must never compile a fresh JAR and overwrite a file with the same `groupId:artifactId:version` merely to fix a bug, change a dependency, or redo a build.

For example, the coordinates:

```text
dev.training.release:release-guard-lab:1.0.0
```

have already been published to consumers. If the code needs fixing, the development team should create a **new release version**, such as `1.0.1`, and ask consumers to upgrade when appropriate. Never replace `release-guard-lab-1.0.0.jar` with different contents still labeled `1.0.0`.

This is **release immutability**, or **no redeploy of published releases**. Maven Central stipulates: once a component is released and published, the publisher cannot modify the component's contents; when a published version has a bug, a new version must be published. See [Sonatype Central FAQ](https://central.sonatype.org/faq/can-i-change-a-component/) and [Apache Maven guide to Central](https://maven.apache.org/repository/guide-central-repository-upload).

**Important:** a shell existence check, a CI lock, or a client-side Java check is insufficient to enforce this rule. The hosted **release repository must block overwrites on the server**, because multiple CI jobs or users could upload concurrently. In Sonatype Nexus Repository, the appropriate policy is **Deployment Policy: Disable redeploy**. Documentation: <https://help.sonatype.com/en/configurable-repository-fields.html>.

This lesson covers technical reasons, Maven coordinates, SNAPSHOT vs. release, repository policies, Maven Deploy/Release Plugins, staged publication workflows, failure/partial-upload handling, reactor modules, and a **Java 17 + Maven lab** demonstrating a successful first write followed by rejection of a second write at the same version.

## 2. Same GAV Must Point to the Same Release Contract

A Maven project uses these coordinates:

- **groupId**: namespace, e.g. `dev.training.release`.
- **artifactId**: package name, e.g. `release-guard-lab`.
- **version**: release number, e.g. `1.0.0`.

Maven also uses extension/type and classifier to distinguish files. A release may contain:

```text
dev/training/release/release-guard-lab/1.0.0/
    release-guard-lab-1.0.0.pom
    release-guard-lab-1.0.0.jar
    release-guard-lab-1.0.0-sources.jar
    release-guard-lab-1.0.0-javadoc.jar
    checksums or signatures per repository policy
```

**Not only the JAR must be immutable.** The `.pom` file describes dependencies/transitive graph for Maven Resolver. Sources/Javadoc, classified artifacts, signatures, and checksums are all meaningful parts of the release distribution.

If a publisher replaces the POM while keeping the JAR, consumers using `1.0.0` at different times can resolve different dependency versions/scopes. Therefore, **editing an old POM also alters a published release**.

One nuance: artifact-level `maven-metadata.xml` may be updated by the repository to record a **new version `1.0.1`**. Updating that version index **does not** permit altering the binary or POM inside the `1.0.0` directory.

### 2.1. Classifiers vs. a New Version

Artifacts like `release-guard-lab-1.0.0-sources.jar` or `...-javadoc.jar` use classifiers yet still belong to component version `1.0.0`. Do not assume you can add/replace a classifier after final publication just because the main JAR did not change. Whether files can be added to a published component depends on provider policy; Maven Central keeps published components immutable.

To ship a fix on the same API, create a new version and publish **a consistent set of artifacts**: JAR, POM, sources/Javadoc, and required signatures.

### 2.2. Can Identical Checksums Be Redeployed?

They should not be. A hosted repository with **Disable redeploy** can reject an upload request for the same coordinates even when bytes are identical. If the exact same release is already published, there is no need to resend it. If bytes differ, overwriting is strictly unacceptable.

## 3. Why Not Replace Releases?

### 3.1. Reproducibility

Suppose two applications both depend on `library:1.0.0`:

```text
consumer-A (cached machine) -> library:1.0.0 -> bytes A
consumer-B (fresh machine)  -> library:1.0.0 -> bytes B
```

If the library is overwritten on the remote, the same version yields two different behaviors. Diagnosing `NoSuchMethodError`, classpath conflicts, security bugs, or production incidents becomes unreliable: the version no longer identifies specific contents.

Immutable releases are a foundation for reproducible builds. However, achieving **bit-for-bit** reproducibility also requires pinning Java/Maven versions, plugins, dependencies, generated resources, and avoiding non-deterministic timestamps.

### 3.2. Maven Caches and Repository Proxies

An artifact may exist in:
- Local Maven repository `~/.m2/repository`.
- CI runner caches.
- Nexus/Artifactory proxies and repository groups.
- Mirrors or offline environments.

When a remote permits overwrites, each cache can hold a different version. You cannot fix build history by asking every consumer to wipe their caches. **Never changing published version contents in the first place** prevents this divergence.

### 3.3. Provenance, Signatures, and SBOMs

A release may already have passed QA and been:
- Paired with a SHA-256 checksum.
- Digitally signed.
- Analyzed for vulnerabilities/licenses.
- Recorded in an SBOM.
- Linked to a Git commit/tag and build run ID.

If the same GAV has its contents replaced, this evidence no longer points to the same bytes. **Hashes and signatures are verification mechanisms**, while server-side deny-overwrite is the barrier preventing release replacement.

### 3.4. API Compatibility

If you replace JAR `1.0.0` to add/remove a method without bumping the version, consumers can suffer binary compatibility errors despite an unchanged `pom.xml`. Use a new version, release notes, and consumer tests. Whether the new version is patch, minor, or major depends on Semantic Versioning or the project's version policy.

## 4. Release vs. SNAPSHOT

| Aspect | Release `1.0.0` | Development `1.0.1-SNAPSHOT` |
| --- | --- | --- |
| Purpose | Locked version | Version under development |
| Content policy | Immutable after publish | Updatable via snapshot workflow |
| Typical repository | Hosted releases | Hosted snapshots |
| Maven resolution | Fixed GAV | Metadata may point to newer snapshot build |
| Redeploy same base version allowed | No for immutable releases | Depends on snapshot repository policy |

A snapshot repository may contain:

```text
release-guard-lab/1.0.1-SNAPSHOT/
    release-guard-lab-1.0.1-20261110.090000-1.jar
    release-guard-lab-1.0.1-20261110.100000-2.jar
    maven-metadata.xml
```

These are **illustrative names**. Maven's base `1.0.1-SNAPSHOT` can resolve to different timestamped builds when metadata updates. Never equate having multiple snapshot builds with permission to alter a released `1.0.0.jar`.

**Pre-releases like `1.0.0-rc1` or `1.0.0-beta1` do not end with `-SNAPSHOT`**. When published to an immutable releases repository, they must not be overwritten either. If RC1 needs fixes, create RC2 or another version.

### 4.1. Dynamic Versions Reduce Stability

A project using version ranges, `LATEST`/`RELEASE` placeholders, or SNAPSHOT dependencies can receive a changing graph over time. Maven Enforcer's `banDynamicVersions` and `requireReleaseVersion` can be used in release policies; those rules **do not replace** Disable redeploy on the remote repository.

## 5. Maven Central and Nexus: Server-Side Policies

### 5.1. Maven Central

Central FAQ explicitly states: released/published components cannot be altered; bugs must be fixed via a new version. Distinguish:
- **Staging/validation before publication**: providers may allow drop/retry per documented workflows.
- **Final public publication**: published components cannot be edited as a routine update.

If a CVE, malformed POM, or severe bug is discovered after publish, release a new version, publish an advisory, and notify consumers. If exceptional action is required, coordinate with the provider/security team via authorized procedures rather than directly editing storage.

### 5.2. Nexus Deployment Policy

Nexus hosted repositories offer:
- **Disable redeploy**: a component can be deployed only once; re-uploads are rejected.
- **Allow redeploy**: overwrites are permitted.
- **Read-only**: accepts no uploads.

Select **Disable redeploy** for Maven releases repositories. Snapshot repositories can use their own appropriate setting. In Artifactory/other products, setting names may vary; look for **reject overwrite of existing release components** and verify on a sandbox repository, never by attempting to overwrite a real release.

### 5.3. Server-Side Guards Prevent Races

Two jobs acting simultaneously:

```text
Job A: HEAD -> absent -> upload 1.0.0
Job B: HEAD -> absent -> upload 1.0.0
```

Preflight `HEAD`/`GET` is not completely safe due to **TOCTOU**: state can change between the check and the upload. Furthermore, `HEAD` can return 403/404 due to auth/proxies, or the JAR might be absent while the POM is already present.

The repository must **reject overwriting an existing release right at write time**. CI locks and preflights are supporting measures, not substitutes for server policy. Never grant CI publishers admin rights to temporarily switch a repository to Allow redeploy when an upload is rejected.

## 6. Maven Deploy Plugin and Lifecycles

Distinguish:

| Command | Meaning |
| --- | --- |
| `mvn clean verify` | Compile/tests/verify, no publishing |
| `mvn install` | Install artifact into **local repository** |
| `mvn deploy` | Run default lifecycle through deploy phase, including prior phases |
| `mvn deploy:deploy` | Invoke upload goal directly without running prior lifecycle automatically |
| `mvn deploy:deploy-file` | Upload a standalone file by coordinates |
| `mvn release:prepare` | Prepare source versions/SCM tag |
| `mvn release:perform` | Check out tagged source, build/deploy per release workflow |

**Maven Deploy Plugin is an upload tool**, not what enforces release immutability. If the target allows redeploys, Maven Deploy Plugin will not stop you from replacing an old version.

### 6.1. `distributionManagement`

A production POM may contain:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.invalid/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

This is an **illustrative snippet**; `example.invalid` does not work. For real systems, configure matching `<server><id>` entries in Maven `settings.xml` or a CI secret manager. Never put passwords/tokens into source POMs/logs.

Maven Deploy Plugin 3.x supports `-DaltDeploymentRepository=id::url`, yet that is not a way to bypass release policy. Nor may you upload different bytes under the same GAV to a second repository to circumvent Disable redeploy: consumers using different mirrors would get different contents for the same version.

### 6.2. `install` Is Not `deploy`

`mvn install` writes to `~/.m2/repository` or the configured local repository. The local repository serves as Maven's cache or storage for locally built artifacts; **it does not enforce release immutability like a public repository**.

Running `mvn -U` or deleting local caches only affects resolution/caching; it does not grant overwrite rights on a hosted remote. Never try to "fix" a server redeploy denial by clearing `~/.m2`.

## 7. Maven Release Plugin, Tags, and Staged Publication

Maven Release Plugin supports two steps:
1. `release:prepare` checks working copy/versions and release conditions, converts source POMs from SNAPSHOT to release version, runs tests, commits/tags SCM, and bumps development to the next version.
2. `release:perform` checks out source from the SCM tag/release descriptor, then builds and deploys.

```text
1.0.0-SNAPSHOT
      |
release:prepare
      |
      +-- Git/SCM tag: v1.0.0
      +-- Release POM: 1.0.0
      +-- Next development: 1.0.1-SNAPSHOT
      |
release:perform
      |
      +-- checkout v1.0.0
      +-- build, tests
      +-- stage/approved publish
      |
      v
release 1.0.0 immutable
```

These version/tag names are **examples**, not mandatory defaults for every project. Release Plugin requires valid SCM configuration. **`release:rollback` does not undo a component already public on Central**; it handles supported preparation changes, not published artifacts.

### 7.1. Staging Before Final Publish

A safe workflow:

```text
tag -> build -> tests -> staging
                         |
                   validate POM/signatures
                         |
                   QA/SBOM/consumer tests
                         |
                       approve?
                         |
                 promote approved bytes
                         |
               immutable releases repository
```

If an error occurs while the component is **not yet public**, use the provider's drop/retry staging feature. After final publication, any code/POM fix must go through a **new version**. Avoid rebuilding different bytes after reviewers have approved a staged artifact; if a rebuild is unavoidable, verify checksums/provenance and reproducibility.

## 8. Java 17 Lab: Simulating Rejection of Release Replacement

**Safe:** this lab uses no Maven Central/Nexus credentials, configures no remote deployment, and **never invokes `mvn deploy`**. We build a Maven JAR and use a Java class to copy the file to a **`sandbox-repository`** directory with `StandardOpenOption.CREATE_NEW`. The first write succeeds; a second write at the same version is rejected.

This is a **single-file no-overwrite simulation**, not a Maven repository manager: it does not generate published POMs, checksums, signatures, metadata, or atomic multi-file publication. Production must use repository server policies.

### 8.1. File Tree

```text
release-guard-lab/
├── pom.xml
├── src/
│   ├── main/java/dev/training/release/
│   │   ├── PriceCalculator.java
│   │   ├── App.java
│   │   └── NoOverwritePublisher.java
│   └── test/java/dev/training/release/
│       └── PriceCalculatorTest.java
└── sandbox-repository/  (created after running the demo)
```

Linux/macOS setup:

```bash
mkdir -p release-guard-lab/src/main/java/dev/training/release
mkdir -p release-guard-lab/src/test/java/dev/training/release
cd release-guard-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "release-guard-lab/src/main/java/dev/training/release" | Out-Null
New-Item -ItemType Directory -Force -Path "release-guard-lab/src/test/java/dev/training/release" | Out-Null
Set-Location release-guard-lab
```

From here, run all commands at the `release-guard-lab` root. Requires JDK 17+, Maven 3.9.x, and access to fetch JUnit/plugins from Maven Central/mirror if not cached locally.

### 8.2. Complete POM

File `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.release</groupId>
    <artifactId>release-guard-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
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
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The POM **has no `<distributionManagement>`** because no remote target is needed. Plugin versions are pinned for a clear baseline; `3.1.4` is a released version of Deploy Plugin, **not claimed to be the latest**. The `deploy` goal is not invoked in the lab.

### 8.3. `PriceCalculator.java`

File `src/main/java/dev/training/release/PriceCalculator.java`:

```java
package dev.training.release;

public final class PriceCalculator {

    private PriceCalculator() {
    }

    public static long subtotal(long unitPrice, long quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException(
                "price and quantity must be non-negative");
        }
        return Math.multiplyExact(unitPrice, quantity);
    }
}
```

`Math.multiplyExact` ensures overflows are caught rather than silently returning an incorrect value.

### 8.4. `App.java`

File `src/main/java/dev/training/release/App.java`:

```java
package dev.training.release;

public final class App {

    private App() {
    }

    public static void main(String[] args) {
        System.out.println(
            "total=" + PriceCalculator.subtotal(125, 3));
    }
}
```

Exact Java stdout:

```text
total=375
```

### 8.5. `PriceCalculatorTest.java`

File `src/test/java/dev/training/release/PriceCalculatorTest.java`:

```java
package dev.training.release;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {

    @Test
    void multipliesPriceAndQuantity() {
        assertEquals(375L, PriceCalculator.subtotal(125, 3));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class,
            () -> PriceCalculator.subtotal(-1, 3));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(ArithmeticException.class,
            () -> PriceCalculator.subtotal(Long.MAX_VALUE, 2));
    }
}
```

Three JUnit Jupiter tests verify arithmetic, negative inputs, and overflow.

### 8.6. `NoOverwritePublisher.java`

File `src/main/java/dev/training/release/NoOverwritePublisher.java`:

```java
package dev.training.release;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class NoOverwritePublisher {

    private static final String GAV =
        "dev.training.release:release-guard-lab:1.0.0";

    private static final String FILE_PATH =
        "dev/training/release/release-guard-lab/1.0.0/"
        + "release-guard-lab-1.0.0.jar";

    private NoOverwritePublisher() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            System.err.println(
                "Usage: NoOverwritePublisher <jar-file> <sandbox-dir>");
            System.exit(2);
            return;
        }

        Path source = Path.of(args[0]);
        Path target = Path.of(args[1]).resolve(FILE_PATH);
        Files.createDirectories(target.getParent());

        try (InputStream input = Files.newInputStream(source);
             OutputStream output = Files.newOutputStream(
                 target,
                 StandardOpenOption.CREATE_NEW,
                 StandardOpenOption.WRITE)) {

            input.transferTo(output);

        } catch (FileAlreadyExistsException e) {
            System.err.println(
                "REJECTED " + GAV + ": already published");
            System.exit(3);
            return;
        }

        System.out.println("PUBLISHED " + GAV);
    }
}
```

Analysis:
- `FILE_PATH` is fixed to the lab's coordinates.
- `CREATE_NEW` creates the file only when the target does not exist, avoiding `REPLACE_EXISTING`.
- No `Files.exists` check beforehand; checking then writing would invite a TOCTOU race.
- The second run hits `FileAlreadyExistsException`, prints to stderr, and exits with `3`.
- Copying the JAR uses JDK's `InputStream.transferTo`.

**Limitation:** if the process is killed mid-copy, the local file may be incomplete. The demo lacks transactions or temporary-file promotion, does not handle symlink trust, and is not sufficient as a Maven component store. It merely illustrates a no-overwrite policy on a single file path.

### 8.7. Baseline Build

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/classes dev.training.release.App
```

After a successful build, the JAR is at `target/release-guard-lab-1.0.0.jar`. Surefire is expected to run 3 tests:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
```

This is a summary, not the full Maven log. `java -cp` prints exactly:

```text
total=375
```

Do not use `java -jar` since the manifest has no `Main-Class`; `-cp target/classes` is appropriate for the lab.

### 8.8. First Simulated Publish

When `sandbox-repository` does not yet contain the file:

```bash
java -cp target/classes dev.training.release.NoOverwritePublisher target/release-guard-lab-1.0.0.jar sandbox-repository
```

Exact stdout:

```text
PUBLISHED dev.training.release:release-guard-lab:1.0.0
```

File created at:

```text
sandbox-repository/dev/training/release/release-guard-lab/1.0.0/release-guard-lab-1.0.0.jar
```

This is **only a local sandbox**, not a fully published Maven remote repository.

### 8.9. Second Simulated Publish

**Do not delete the sandbox between runs.** Run the exact same command again:

```bash
java -cp target/classes dev.training.release.NoOverwritePublisher target/release-guard-lab-1.0.0.jar sandbox-repository
```

Exact stderr:

```text
REJECTED dev.training.release:release-guard-lab:1.0.0: already published
```

Exit code **3**, intentionally. In PowerShell inspect `$LASTEXITCODE`; in Bash run `echo $?` immediately after the command. If the first attempt already reported `REJECTED`, the sandbox held a file from a prior experiment; do not overwrite—use a fresh sandbox to rerun.

### 8.10. Changing Code Without Bumping Version

Try modifying the calculation or printed text in the Java source, rebuild with `mvn clean verify`, yet **keep POM version `1.0.0`**. The publisher still rejects the existing target `.../1.0.0/...jar`. This is the desired behavior, whether the new JAR's bytes differ from or match the old bytes.

**`mvn clean` deletes `target` without touching `sandbox-repository`** next to `src`, showing that the "published" version remains preserved across rebuilds.

### 8.11. A New Version Is the Only Proper Fix

In a real release process, bump version `1.0.0` to `1.0.1` (if allowed by policy), rebuild/retest, place artifacts under `.../1.0.1/`, and publish via a no-redeploy server. **Do not use the demo class with hardcoded `1.0.0` to publish `1.0.1`**; it is not a replacement for Maven Deploy Plugin.

### 8.12. Comparing Checksums in the Sandbox

Linux/macOS:

```bash
sha256sum target/release-guard-lab-1.0.0.jar
sha256sum sandbox-repository/dev/training/release/release-guard-lab/1.0.0/release-guard-lab-1.0.0.jar
```

Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -Path "target/release-guard-lab-1.0.0.jar"
Get-FileHash -Algorithm SHA256 -Path "sandbox-repository/dev/training/release/release-guard-lab/1.0.0/release-guard-lab-1.0.0.jar"
```

If the source JAR has not been rebuilt since copying, the hashes must match. Do not invent a sample checksum value since bytes depend on the actual build. Checksums compare contents; they do not grant overwrite permission.

```gitignore
/target/
/sandbox-repository/
```

This is a sample `.gitignore` for the lab to avoid committing generated outputs.

## 9. When Deployment Fails: Do Not Blindly Retry

Remote uploads typically consist of multiple files: JAR, POM, metadata, checksums, signatures, and classified artifacts. The client can time out **after the server has already received some files**. Never infer that an upload did not occur simply because Maven reported an error.

Procedure:
1. Preserve build logs/checksums.
2. Confirm repository ID and GAV.
3. Inspect component state via an authorized API/UI.
4. Distinguish unpublished staging from final published state.
5. Check which JAR/POM/classifiers were received.
6. For staged deployments, drop/retry per provider docs.
7. For already published releases, do not overwrite; if buggy, use a new version or a provider-approved incident workflow.
8. Never switch repository URLs or wipe caches to bypass no-redeploy.

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| "Redeploy not allowed" | GAV/component already exists | Stop; do not re-upload |
| `401` | Invalid auth | Check server ID/CI secret |
| `403` | Missing permissions or policy | Read response; never grant admin blindly |
| `400` | Validation/POM/signature/policy | Fix staging if not yet published |
| `409` | Component conflict | Query version state |
| HTTP `429`/`5xx` or timeout | Rate limit/server, upload outcome unclear | Query state before retrying |
| Releases repo rejects SNAPSHOT | Wrong repository/policy | Use snapshot repository |
| Releases sent to snapshots repo | Wrong `distributionManagement` | Fix endpoint before public release |

**HTTP status codes are not uniform across all repository providers.** Do not assume every `409` means a complete release was published, or every `403` means a wrong password.

## 10. Multi-Module Reactor: Partial Publishing

A reactor:

```text
parent (pom)
core (jar)
service (jar -> core)
app (jar -> service)
```

If `mvn deploy` runs sequentially, `core`/`service` may already deploy before `app` fails tests. The repository then holds partial artifacts while the whole-reactor release failed. Immutability still protects published artifacts; it does not make reactor publishing an all-or-nothing transaction.

### 10.1. `deployAtEnd`

Maven Deploy Plugin has the `deployAtEnd` parameter:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-deploy-plugin</artifactId>
    <version>3.1.4</version>
    <configuration>
        <deployAtEnd>true</deployAtEnd>
    </configuration>
</plugin>
```

**This snippet is for a real multi-module project; do not add it to the lab POM.** It can defer uploads to reduce the risk of publishing before another module fails. However:
- A batch upload can still fail mid-way.
- Already-received files/repositories are not automatically rolled back.
- A downstream module with deploy skipped can still fail after the batch.
- A module with `deployAtEnd=false` can deploy immediately.
- External approvals/scans outside the invocation may still be incomplete.

**`deployAtEnd` is not an atomic transaction.** For whole-reactor releases, use staging repositories and promotion policies, test all modules before publication, compare hashes/manifests, and enforce approvals.

## 11. When a Bug Is Found After Final Publish

Never replace the old version. Steps to take:
1. Identify the affected GAV and consumers.
2. Assess the bug, CVE, API compatibility, or bad POM metadata.
3. Publish an advisory/release notes matching severity and policy.
4. Fix code/POM on a new branch.
5. Pick a **never-published** version.
6. Run unit, integration, consumer tests, and security checks.
7. Create a new tag, build/scan/sign/publish the new version.
8. Update BOMs, docs, and upgrade guides.
9. Track adoption and address products still using the old version.
10. If a "rollback" is needed, revert applications to an earlier verified version—**never overwrite the published artifact**.

Maven Central does not allow editing public releases as a routine action. If takedown/quarantine is required due to severe risk, use only mechanisms authorized by the repository provider and security/legal teams.

### 11.1. Practices to Avoid

- Rebuilding `1.0.0` and overwriting it.
- Editing POM `1.0.0` to fix a dependency while keeping the binary.
- Using `mvn -U` or deleting `~/.m2` as if that granted redeploy rights.
- Moving Git tag `v1.0.0` to another commit after publishing.
- Temporarily enabling Allow redeploy on the releases repository.
- Publishing a different JAR with the same GAV on a second repository.
- Skipping tests/quality gates to rush a hotfix out.
- Deleting objects directly from blob/object storage to bypass policy.
- Treating `release:rollback` as a tool to delete published components.

Each of these breaks consistency, provenance, or confuses consumers.

## 12. CI Release Checklist

A pipeline may follow this order:

```text
Source tag + unique GAV
        |
Whole-project clean verify
        |
Tests / security / SBOM / API checks
        |
Stage built artifacts (not public)
        |
Hash / POM / signature validation
        |
Approval
        |
Promote exactly approved artifacts
        |
Immutable server-side releases repository
        |
Consumer smoke test + audit record
```

Checklist items to verify:
- [ ] Release version is new and unpublished.
- [ ] Git tag/commit is never rewritten.
- [ ] Maven/JDK/build-plugin versions are pinned.
- [ ] No SNAPSHOT/dynamic dependencies violating release policy.
- [ ] Tests and quality gates run on the exact commit.
- [ ] JAR, POM, classifiers, sources/Javadocs, checksums/signatures are consistent.
- [ ] Unpublished staging can be dropped/retried per provider docs.
- [ ] Release repository enforces **no redeploy**; publishers cannot downgrade the policy.
- [ ] CI preflight supplements, rather than replaces, server enforcement.
- [ ] Concurrency protection stops two jobs from publishing the same GAV.
- [ ] Approval covers only tested artifacts.
- [ ] Multi-module deploy is not assumed to be atomic.
- [ ] Timeouts are investigated instead of blindly retried.
- [ ] Logs do not expose credentials.
- [ ] Release manifest records GAV, source tag, hashes, and build run ID.
- [ ] Consumer smoke test resolves the published POM/JAR cleanly.
- [ ] Remediation process uses a **new version** instead of overwriting.

## 13. Review Questions and Answers

**Question 1.** What is release immutability?

**Answer:** Once published, the same GAV must continue to represent the exact same release artifact/files; bytes/metadata cannot be replaced with another build.

**Question 2.** Does Maven Central allow replacing an already public `1.0.0.jar`?

**Answer:** No. Publish a new version when a bug occurs.

**Question 3.** What three components does GAV stand for?

**Answer:** `groupId`, `artifactId`, `version`.

**Question 4.** Must the POM also stay immutable?

**Answer:** Yes. It governs the consumer's dependency graph.

**Question 5.** How do snapshots differ from releases?

**Answer:** Snapshots have metadata pointing to newer timestamped builds per development policy; release versions must remain fixed.

**Question 6.** Which Nexus policy blocks redeploys?

**Answer:** Disable redeploy.

**Question 7.** Is a preflight `HEAD` check enough to prevent overwrites?

**Answer:** No. It suffers from TOCTOU races and can be bypassed; server enforcement is required.

**Question 8.** Does `mvn install` publish remotely?

**Answer:** No; it installs into the local Maven repository.

**Question 9.** Does `mvn deploy` automatically enforce immutability?

**Answer:** No, policy belongs on the server.

**Question 10.** Does `release:rollback` undo a release already public on Central?

**Answer:** No.

**Question 11.** What does the lab `App.main` print exactly?

**Answer:** `total=375`.

**Question 12.** How many unit tests are in the lab?

**Answer:** Three.

**Question 13.** Which NIO option does the lab publisher use?

**Answer:** `CREATE_NEW`.

**Question 14.** What does the first demo publish print?

**Answer:** `PUBLISHED dev.training.release:release-guard-lab:1.0.0`.

**Question 15.** What does the second run print and with what exit code?

**Answer:** `REJECTED dev.training.release:release-guard-lab:1.0.0: already published` on stderr, exit `3`.

**Question 16.** Does the demo publisher create real Maven POM and repository metadata?

**Answer:** No, it only copies one JAR into the sandbox.

**Question 17.** If an upload times out, should you immediately retry the whole release?

**Answer:** No, inspect component state/staging/received files first.

**Question 18.** Does `deployAtEnd=true` guarantee no partial deploy?

**Answer:** No. It defers deploy, yet is not transactional.

**Question 19.** What problem occurs if two repositories hold the same GAV with different bytes?

**Answer:** Consumers can receive different behavior under the same version depending on mirror, breaking reproducibility.

**Question 20.** Can an old GAV be replaced when a CVE is discovered?

**Answer:** No. Issue an advisory and a new version, using a provider-approved incident process when needed.

## 14. Official Sources

- [Sonatype Central — Can I change a component?](https://central.sonatype.org/faq/can-i-change-a-component/): published releases cannot be edited/deleted; bugfixes must publish a new version.
- [Apache Maven — Uploading Artifacts to Central](https://maven.apache.org/repository/guide-central-repository-upload): release requirements and immutability.
- [Nexus Repository — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Disable redeploy / Allow redeploy / Read-only.
- [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): deploy lifecycle, `distributionManagement`, `deploy-file`.
- [Apache Maven Deploy Plugin — deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html): `deployAtEnd` and options.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories): local/remote, snapshot/release.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): credentials, mirrors, repository policies.
- [Apache Maven — Release Plugin](https://maven.apache.org/components/maven-release/maven-release-plugin/): prepare/perform, SCM versions.
- [Apache Maven — Releasing](https://maven.apache.org/guides/mini/guide-releasing.html): releasing with Maven.
- [Apache Maven Enforcer — Ban Dynamic Versions](https://maven.apache.org/enforcer/enforcer-rules/banDynamicVersions.html): dependency version policy.
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): verify/install/deploy phases.
