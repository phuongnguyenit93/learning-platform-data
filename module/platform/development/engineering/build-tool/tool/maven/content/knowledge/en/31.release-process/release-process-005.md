# Staging, Verification, and Publishing Artifacts According to the Target Repository's Mechanism

## 1. Why Is Artifact Release Not Just `mvn deploy`?

When developing a Java library with Maven, `mvn clean package` builds the artifact, `mvn verify` runs configured verifications, `mvn install` installs the artifact into the local Maven repository, and `mvn deploy` sends the artifact/POM to a remote repository. However, **remote deployment does not automatically mean publishing an approved version**.

A controlled release process typically has three stages:

1. **Stage**: upload a candidate set of artifacts to a temporary area or bundle intake service, not yet open to all consumers.
2. **Verify**: verify binaries, POM metadata, GAV, dependencies, source/Javadoc, signatures, checksums, security rules, and consumer download/execution capability.
3. **Publish/Promote/Release**: execute the final operation **using the target repository's specific mechanism** so the approved version becomes consumable.

Mechanisms differ significantly:

- **Maven Central Publisher Portal**: upload bundle, server validation, then manual or automatic **Publish**; `VALIDATED` is not yet `PUBLISHED`.
- **Nexus Repository with Staging**: organizations can upload to a hosted staging repo, attach component tags, and promote/move to the target repository per available entitlements/APIs.
- **JFrog Artifactory**: uses **Build Promotion** from published build-info; the operation can copy/move artifacts to another repo, or simply update status.
- **Plain remote Maven hosted repo**: `mvn deploy` may upload directly into a release repository with no approval stage. If the URL is immediately accessible to consumers, in practice that is already a publish step.

**Do not use `BUILD SUCCESS` from one command to declare all stages done.** A successful `mvn deploy` with the Central plugin might only mean the bundle was uploaded and `VALIDATED`, waiting for a user to click Publish.

### Learning Objectives

After this lesson, you will be able to:

1. Separate the Maven lifecycle from the staging/verification/publication workflow.
2. Distinguish release candidate, SNAPSHOT, release GAV, and immutable artifacts.
3. List the release gates that must be passed.
4. Create a Maven Java 17 project with JUnit tests and an inspectable main JAR.
5. Use Maven Deploy Plugin and `distributionManagement` in their proper roles.
6. Run a consumer smoke test from a staging repository instead of relying on the local reactor.
7. Compute and compare SHA-256 digests between candidate and published artifacts using Java 17.
8. Understand Central Portal states, `autoPublish`, and `waitUntil`.
9. Choose Nexus Staging or Artifactory Build Promotion properly without confusing old and new APIs.
10. Control metadata, GPG signatures, checksums, approvals, provenance, and rollbacks.
11. Diagnose validation errors, 401/403/409, missing dependencies, and artifacts not found after publishing.
12. Design release CI without rebuilding a different JAR after a candidate has been approved.

## 2. General Workflow: Build Once, Verify, Promote Exactly the Same Bytes

~~~text
Git commit/tag -> fixed build environment
        |
        v
  mvn clean verify
        |
        +--- tests / static checks / license / security / SBOM
        |
        v
  Release candidate: artifact set + POM + metadata
        |
        +--- SHA-256 / signatures / provenance
        |
        v
  Upload to staging / Portal deployment
        |
        v
  Repository validation + consumer smoke test
        |
        +--- FAIL -> drop candidate or fix -> rebuild and re-QA
        |
        v
  Approval / policy gate
        |
        v
  Publish or promote using target repository feature
        |
        v
  Verify PUBLISHED and consumer download
        |
        v
  Record release evidence and announce version
~~~

The principle is **do not rebuild the artifact after testing the candidate**. If you test `stage-lib-1.0.0.jar` in staging and then re-run the build before publishing, the later JAR can have different bytes due to generated timestamps, JDK, dependencies, environment, or source changes. When the repository supports server-side promotion, promote/copy/move **the exact bytes** that passed the gates; if unsupported, retain the hash and re-verify all bytes after the final upload.

A public version `1.0.0` must be treated as **immutable** under appropriate policy. Maven Central emphasizes not replacing or deleting published components. When a bug is discovered after public release, typically release `1.0.1` and notify consumers instead of overwriting `1.0.0`.

### 2.1. Concepts to Distinguish

| Concept | Meaning | Must Not Be Inferred |
| --- | --- | --- |
| Release candidate | A set of files under evaluation | Version does not have to contain `-RC` |
| Stage | Deployment area/object not yet publicly approved | No uniform API across repositories |
| Validation | Server-side checks on bundle, metadata, policy | Does not prove code has no bugs |
| Verification | Team QA, dependency tests, signatures, hashes | Does not replace published state |
| Promotion | Moving/copying/transitioning stage of an approved artifact | Not a Maven core goal |
| Publication | Target repository opens artifact to consumers | Does not guarantee immediate search index updates |
| SNAPSHOT | Development version that can change/be purged by retention | Unsuitable for public immutable releases |
| GAV | `groupId:artifactId:version` | Does not by itself prove origin or bytes |

### 2.2. Do Not Treat `1.0.0-RC1` as Private Staging

A version `1.0.0-RC1` does not end with `-SNAPSHOT`. Maven/repositories may treat it as a release version. If uploaded directly to public Maven Central, it can become an immutable artifact despite the `RC` label. **Repository access controls and state** determine whether a candidate is still private.

### 2.3. SNAPSHOTs and Releases Have Different Policies

A `1.0.0-SNAPSHOT` is meant for iteration, with snapshot metadata, timestamped instances, and retention policies. Central Portal SNAPSHOT publishing is a separate mechanism that does not go through the same release validation workflow. To stage a `1.0.0` release before publishing, use **validated deployment** or a hosted staging repo rather than turning a snapshot repository into an uncontrolled release publishing gate.

## 3. Release Gates That Must Be Considered

| Gate | Checks | Typical Evidence Stored |
| --- | --- | --- |
| G0 — Identity | Commit/tag, GAV, version, builder, JDK/Maven/plugin versions | Git SHA, build ID, effective POM |
| G1 — Build quality | Compile, unit/integration tests, static checks | Test reports, CI job logs |
| G2 — Artifact set | Main JAR/POM, classifiers, source/Javadoc if target requires | Bundle listing, artifact manifest |
| G3 — Integrity | SHA-256, file size, GPG signatures, provenance | Digest records, verification logs |
| G4 — Metadata | POM GAV, dependencies, scopes, parent/BOM, license/SCM/developers | Released POM, policy validation |
| G5 — Consumer smoke test | Resolve exact GAV from staging via consumer outside reactor/clean cache | Dependency tree, compile/run logs |
| G6 — Approval | Permissions, security/license policy, release reviewer | Approval ID, policy decisions |
| G7 — Publication | Repository reports published/promoted, consumer downloads publicly | Deployment ID, URLs, post-release check |

Not every repository checks all gates automatically. Maven Central typically validates bundle signatures, checksums, and POM requirements; it does not run all your unit/integration tests or evaluate every vulnerability in your application. The organization must enforce required verifications before Publish.

### 3.1. Set of Files to Release

For example, Maven Central for a library JAR may require:

~~~text
stage-lib-1.0.0.jar
stage-lib-1.0.0.pom
stage-lib-1.0.0-sources.jar
stage-lib-1.0.0-javadoc.jar
stage-lib-1.0.0.jar.asc
stage-lib-1.0.0.pom.asc
stage-lib-1.0.0-sources.jar.asc
stage-lib-1.0.0-javadoc.jar.asc
stage-lib-1.0.0.jar.md5
stage-lib-1.0.0.jar.sha1
...
~~~

The `...` indicates checksums for the remaining files; **it is not a literal filename**. Central requires MD5/SHA1 checksum files and accepts SHA256/SHA512; Central Publishing Plugin can generate checksums. The `.asc` signatures must be signed with a valid key managed by the publisher. Internal repositories may have different rules; do not mechanically apply Central's requirements to every Artifactory/Nexus setup.

### 3.2. Maven POM Is the Consumer Contract

A valid JAR file is not enough. The published POM must have the right GAV and dependency graph: `scope`, `optional`, `exclusions`, versions, parent/BOM references. If the POM still contains an unresolved `${revision}` or an unreachable private parent, consumers can fail even if JAR bytecode is valid.

Use `help:effective-pom` to understand the producer build, but inspect **the uploaded POM** and test a consumer outside the reactor. With `flatten-maven-plugin` or Maven 4 consumer POMs, do not inspect only the source `pom.xml`.

## 4. Maven Lifecycle and Repository Destination

For a project with `packaging=jar`:

~~~bash
mvn -B -ntp clean package
mvn -B -ntp clean verify
mvn -B -ntp clean install
mvn -B -ntp clean deploy
~~~

- `package` creates the JAR after compile/test per lifecycle.
- `verify` runs through the verify phase, executing bound goals; does not enable security scans unless configured.
- `install` writes artifact + POM to the **local Maven repository**.
- `deploy` uploads artifact + POM to the declared **remote repository**, or is handled by another publishing plugin.

The destination for plain Maven Deploy Plugin is typically defined via:

~~~xml
<distributionManagement>
  <repository>
    <id>candidate-stage</id>
    <url>https://repo.example.invalid/repository/libs-staging/</url>
  </repository>
  <snapshotRepository>
    <id>dev-snapshots</id>
    <url>https://repo.example.invalid/repository/libs-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

**`repo.example.invalid` is an intentionally non-functional address**, purely illustrative. Do not run `mvn deploy` verbatim without replacing it with a real endpoint and having permissions.

Maven generally selects `repository` for release versions and `snapshotRepository` for `-SNAPSHOT` when declared. The ID is looked up in `settings.xml`:

~~~xml
<servers>
  <server>
    <id>candidate-stage</id>
    <username>${env.MVN_RELEASE_USER}</username>
    <password>${env.MVN_RELEASE_TOKEN}</password>
  </server>
</servers>
~~~

This fragment goes **inside a valid `settings.xml`**. Never commit secrets, pass tokens on the command line, or use write credentials in consumer jobs. `<repositories>` or `<pluginRepositories>` are only for downloading dependencies/plugins; **they do not replace `distributionManagement` for uploading**.

### 4.1. Deploy Plugin 3.x Alternate Destination

~~~bash
mvn -B -ntp deploy -DaltDeploymentRepository=candidate-stage::https://repo.example.invalid/repository/libs-staging/
~~~

Deploy Plugin 3.x format is `id::url`; older 2.x used `id::layout::url`—do not mix them. The actual ID when overriding must match `settings.servers.server.id`. The command above **only illustrates syntax**; never upload to `.invalid`.

### 4.2. `deployAtEnd` Does Not Provide Atomicity

In a multi-module reactor, `maven-deploy-plugin` has `deployAtEnd` to defer deployments until near the end of the build. However, it **does not guarantee all-or-nothing atomicity**; some artifacts may already reach the repository before another fails, and Maven does not roll back automatically. For tightly coupled modules, use repository cohort/bundle features or a partial-publication check workflow.

## 5. Java 17 Lab: Building a Verifiable Release Candidate

This lab creates a JAR with GAV `dev.example.release:stage-lib:1.0.0`, a JUnit 5 test, and a SHA-256 comparison program. It can **build locally** without a repository manager or tokens. Upload/promotion is illustrative only and requires an authorized environment.

### 5.1. Structure

~~~text
stage-release-lab/
├── pom.xml
├── src/
│   ├── main/java/dev/example/release/ReleaseGreeting.java
│   └── test/java/dev/example/release/ReleaseGreetingTest.java
└── tools/
    └── CompareReleaseBytes.java
~~~

Requires Maven 3.9.x, JDK 17+, and a mirror/repository to download plugins and JUnit. The `.invalid` sample URLs prevent remote deploy from **running verbatim**; this avoids accidental publication.

### 5.2. Complete POM for Local Lab Build

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example.release</groupId>
    <artifactId>stage-lib</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Staging Release Lab</name>
    <description>Learning artifact for an authorized staging pipeline</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <distributionManagement>
        <repository>
            <id>candidate-stage</id>
            <url>https://repo.example.invalid/repository/libs-staging/</url>
        </repository>
        <snapshotRepository>
            <id>dev-snapshots</id>
            <url>https://repo.example.invalid/repository/libs-snapshots/</url>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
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
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This POM is **runnable to compile/test/package**, yet **not eligible to publish to Maven Central**: the `dev.example.release` namespace is a sample without verified ownership; project metadata, sources/Javadoc, and signatures are not prepared. Supplementary fragments for Central appear in section 8.

### 5.3. Main Java Class

`src/main/java/dev/example/release/ReleaseGreeting.java`:

~~~java
package dev.example.release;

public final class ReleaseGreeting {
    private ReleaseGreeting() {
    }

    public static String hello(String name) {
        String safe = name == null || name.isBlank()
                ? "world"
                : name.trim();
        return "Release ready, " + safe + "!";
    }

    public static void main(String[] args) {
        System.out.println(hello("Maven"));
    }
}
~~~

### 5.4. JUnit 5

`src/test/java/dev/example/release/ReleaseGreetingTest.java`:

~~~java
package dev.example.release;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ReleaseGreetingTest {

    @Test
    void normalizesNames() {
        assertEquals("Release ready, Maven!",
                ReleaseGreeting.hello(" Maven "));
        assertEquals("Release ready, world!",
                ReleaseGreeting.hello("  "));
        assertEquals("Release ready, world!",
                ReleaseGreeting.hello(null));
    }
}
~~~

### 5.5. Build and Verify

From directory `stage-release-lab`:

~~~bash
java -version
mvn -version
mvn -B -ntp clean verify
java -cp target/classes dev.example.release.ReleaseGreeting
jar tf target/stage-lib-1.0.0.jar
~~~

With valid source and dependencies, test logs typically show:

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

Stdout **of the Java program alone** (excluding Maven logs):

~~~text
Release ready, Maven!
~~~

Important entries inside the JAR:

~~~text
META-INF/MANIFEST.MF
dev/example/release/ReleaseGreeting.class
META-INF/maven/dev.example.release/stage-lib/pom.xml
~~~

The archive may include directory entries and other metadata. JUnit tests are not packaged into the main JAR. Do not run `java -jar target/stage-lib-1.0.0.jar` because the POM does not declare `Main-Class` in the manifest.

## 6. Java 17: Verifying Artifacts Do Not Change Bytes on Promotion

Each release candidate should record its SHA-256. After promotion, re-download the file from **the published repo** and compare it with the staged file or the hash saved from staging.

Create `tools/CompareReleaseBytes.java`:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;

public final class CompareReleaseBytes {
    private CompareReleaseBytes() {
    }

    private static byte[] sha256(Path path) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = Files.newInputStream(path)) {
            byte[] buffer = new byte[8192];
            int n;
            while ((n = in.read(buffer)) != -1) {
                md.update(buffer, 0, n);
            }
        }
        return md.digest();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                    "Usage: CompareReleaseBytes <staged> <published>");
            System.exit(2);
        }

        byte[] before = sha256(Path.of(args[0]));
        byte[] after = sha256(Path.of(args[1]));
        boolean same = Arrays.equals(before, after);

        System.out.println("STAGED SHA-256: "
                + HexFormat.of().formatHex(before));
        System.out.println("PUBLISHED SHA-256: "
                + HexFormat.of().formatHex(after));
        System.out.println("MATCHING SHA-256: " + same);

        if (!same) {
            System.exit(3);
        }
    }
}
~~~

Compile and smoke-test the tool by comparing the file against itself:

~~~bash
javac -d target/check-tools tools/CompareReleaseBytes.java
java -cp target/check-tools CompareReleaseBytes target/stage-lib-1.0.0.jar target/stage-lib-1.0.0.jar
~~~

The last line of stdout **is guaranteed to be**:

~~~text
MATCHING SHA-256: true
~~~

The two preceding SHA-256 lines **vary with actual build bytes**; there is no fixed sample hash, so do not fabricate full stdout. **The same-file command only proves the program works, not that repo promotion succeeded.**

After publishing, download the JAR from the staging and public/release repos via authorized mechanisms, then run:

~~~bash
java -cp target/check-tools CompareReleaseBytes path/to/staged/stage-lib-1.0.0.jar path/to/published/stage-lib-1.0.0.jar
~~~

If the repo **moves** without keeping the staging copy, save the hash before promotion and compare against the published hash afterward. Matching hashes confirm identical bytes, though they do not by themselves prove authenticity; signature validation is a separate gate.

## 7. Verifying the Candidate Through a Maven Consumer Outside the Reactor

A producer with `BUILD SUCCESS` can still publish a POM with wrong `scope`, missing transitive dependencies, or an unreachable parent. Use a **consumer project** declaring only the library GAV from the staging repository.

### 7.1. Complete Consumer POM

Create a separate project `stage-consumer/pom.xml`, **not placed inside the producer reactor**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example.consumer</groupId>
    <artifactId>stage-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.example.release</groupId>
            <artifactId>stage-lib</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Create `stage-consumer/src/main/java/dev/example/consumer/ConsumerMain.java`:

~~~java
package dev.example.consumer;

import dev.example.release.ReleaseGreeting;

public final class ConsumerMain {
    private ConsumerMain() {
    }

    public static void main(String[] args) {
        System.out.println("CONSUMER: "
                + ReleaseGreeting.hello("Maven"));
    }
}
~~~

### 7.2. Configuring Where to Read the Candidate

For a private staging repo, the consumer needs the repository URL and **read-only** access. The following settings fragment is illustrative only:

~~~xml
<profiles>
  <profile>
    <id>stage-read</id>
    <repositories>
      <repository>
        <id>stage-read</id>
        <url>https://repo.example.invalid/repository/libs-staging-read/</url>
        <releases><enabled>true</enabled></releases>
        <snapshots><enabled>false</enabled></snapshots>
      </repository>
    </repositories>
  </profile>
</profiles>
<activeProfiles>
  <activeProfile>stage-read</activeProfile>
</activeProfiles>
~~~

Place this fragment inside a `settings.xml` with a valid root element. If the repo requires auth, also declare `server.id=stage-read` with a **read token**. Replace `.invalid` with an authorized URL.

In directory `stage-consumer`:

~~~bash
mvn -B -ntp -s /secure/path/stage-read-settings.xml -Dmaven.repo.local=./.m2-candidate clean compile
mvn -B -ntp -s /secure/path/stage-read-settings.xml -Dmaven.repo.local=./.m2-candidate org.codehaus.mojo:exec-maven-plugin:3.6.4:java -Dexec.mainClass=dev.example.consumer.ConsumerMain
~~~

`-Dmaven.repo.local=./.m2-candidate` uses an isolated cache so Maven does not accidentally resolve a library installed earlier via `mvn install` on the producer machine. The commands can only run after **uploading the candidate** to a real repository and configuring valid settings.

Expected consumer stdout when correct:

~~~text
CONSUMER: Release ready, Maven!
~~~

Also check the dependency graph:

~~~bash
mvn -B -ntp -s /secure/path/stage-read-settings.xml -Dmaven.repo.local=./.m2-candidate org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

You should see `dev.example.release:stage-lib:jar:1.0.0` in the output. If a real library has transitive dependencies, the consumer must resolve them too; this is why testing only producer compilation is insufficient.

### 7.3. Central Portal Validated Bundle Not Yet Public

When using Central Portal, there is an **authenticated test download endpoint** for validated deployments. It can be configured as a test Maven repository before Publish, though it does not mean the candidate is already on public Central.

Endpoint shape per docs:

~~~text
https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>/download/<relativePath>
~~~

This is a parameterized URL pattern, not a fixed endpoint to copy verbatim into a POM. Auth/tokens, repository configuration, and relative paths must follow the Central Publisher API.

## 8. Maven Central Publisher Portal: Modern Publishing Mechanism

Central Portal supports `org.sonatype.central:central-publishing-maven-plugin`. As of November 2026, plugin **0.12.0** is published; docs describe `extensions=true` and `publishingServerId` to integrate `mvn deploy` with bundle creation/upload. It differs from plain Maven Deploy Plugin PUT uploads.

### 8.1. Preconditions

To publish to Maven Central, you need:

- Verified ownership of the namespace/GAV; do not use example groupIds.
- Accurate POM with `name`, `description`, project URL, license, developers, SCM, and metadata per Central requirements.
- Binary JAR, source JAR, Javadoc JAR for applicable packaging types.
- GPG/PGP detached signatures `.asc` and checksum files.
- An unpublished release version, no `-SNAPSHOT` in release publishing.
- Portal user token and publish permissions for the namespace.
- Pipeline running the project's own tests, scanners/provenance policies.

Central Publishing Plugin **does not automatically generate complete sources/Javadoc JARs, GPG signatures, or missing POM metadata**. It can generate checksums for the deployment bundle. Therefore, do not run `mvn deploy` with the plugin configured and assume Central requirements are automatically met.

### 8.2. Manual Publish Plugin Configuration

`pom.xml` fragment for a **real project with dependencies and metadata already prepared**:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
    </configuration>
</plugin>
~~~

Place inside `project/build/plugins`. `autoPublish=false` retains the manual step. `waitUntil=validated` tells the plugin to wait for server validation, **not promising `PUBLISHED` status**.

Settings fragment with Portal token:

~~~xml
<servers>
    <server>
        <id>central</id>
        <username>${env.CENTRAL_TOKEN_USERNAME}</username>
        <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
</servers>
~~~

`publishingServerId` must match settings `server.id`. Do not write literal tokens in POM/Git/logs. Do not push the lab POM `dev.example.release` to Central since you do not own the namespace and metadata is incomplete.

### 8.3. Adding Sources, Javadoc, and GPG as Required

A public release project typically adds these Maven plugins — **these are fragments, not a standalone project**:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-source-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>attach-sources</id>
            <goals><goal>jar-no-fork</goal></goals>
        </execution>
    </executions>
</plugin>

<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.12.0</version>
    <executions>
        <execution>
            <id>attach-javadocs</id>
            <goals><goal>jar</goal></goals>
        </execution>
    </executions>
</plugin>

<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.8</version>
    <executions>
        <execution>
            <id>sign-artifacts</id>
            <phase>verify</phase>
            <goals><goal>sign</goal></goals>
        </execution>
    </executions>
</plugin>
~~~

You need a protected GPG private key/passphrase matching the release identity; plugins/phase ordering must actually create/attach all expected files. Run the build and **inspect the actual bundle**, not just the POM config. These fragments **do not by themselves make the lab POM eligible for Maven Central**; metadata and namespace verification are still required.

### 8.4. Central Portal States to Understand

| State | Meaning |
| --- | --- |
| `PENDING` | Bundle uploaded, waiting for processing |
| `VALIDATING` | Server validating the bundle |
| `VALIDATED` | Checks passed; if manual, waiting for an authorized user to Publish |
| `PUBLISHING` | Publishing in progress |
| `PUBLISHED` | Portal has published the component to Central |
| `FAILED` | Error occurred; inspect reasons/errors |

With `autoPublish=false`, `mvn deploy` **can print `BUILD SUCCESS` while the state is only `VALIDATED`**, as shown in Central documentation. At that point an authorized user must open Central Portal → Publishing/Deployments and click **Publish**. If the bundle fails, resolve the validation reason; `FAILED` does not mean a public release.

### 8.5. Conditional Automatic Publishing

When the organization already has upstream gates and permits automation:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
~~~

`autoPublish=true` lets the portal publish automatically after validation succeeds. `waitUntil=published` waits for publication to finish; `waitUntil=validated` only waits for validation. **Never enable `autoPublish` to bypass a mandatory manual approval.**

### 8.6. Drop and Immutability

Central Publisher API supports **Drop** for deployments in eligible states like `VALIDATED`/`FAILED` prior to publication. If you need support troubleshooting an error, keep the deployment ID/logs/files per support guidance instead of immediately dropping. Once `PUBLISHED`, Central public releases are treated as immutable; you generally cannot delete/overwrite them like editing a file on FTP.

### 8.7. OSSRH Has Sunset

The **legacy OSSRH service shut down on June 30, 2025**. Old guides saying "oss.sonatype.org → Close staging → Release" are no longer the default workflow for Maven Central.

Sonatype provides an **OSSRH Staging API compatibility service**, emulating **part** of the Nexus Repository 2 API for legacy plugins like `nexus-staging-maven-plugin`. This is a compatibility shim routing to Central Portal, not the old OSSRH. Separate close/manual upload steps may apply depending on plugin; do not use old OSSRH endpoints/tokens when docs require a Portal user token.

### 8.8. SNAPSHOT Publishing

Central Portal supports snapshots through a dedicated endpoint/mechanism; docs list the URL:

~~~text
https://central.sonatype.com/repository/maven-snapshots/
~~~

SNAPSHOTs have retention policies and do not go through the same release validation guarantees. Never use them as permanent proof that `1.0.0` was approved.

## 9. Nexus Repository: Staging with Hosted Repositories and Tags

Nexus Repository provides a **Staging** feature for appropriate editions/entitlements. Sonatype docs describe **hosted repositories**, **component tags**, and **REST endpoints** for promotion.

One model:

~~~text
libs-staging (hosted)
      |
      v
Component tag: release-1.0.0-build-246
      |
      v
QA / dependency / vulnerability checks
      |
  approval
      |
      v
Server-side promote/move
      |
      v
libs-release (hosted)
      |
      v
consumer via release/group URL
~~~

Items to verify before implementing:

1. Does the actual Nexus edition/entitlement/version include the Staging feature?
2. Is the staged repo accidentally included in a public/readable group?
3. Do APIs/roles have permissions to tag/move/copy/discard?
4. Do target policies (snapshot/release, redeploy forbidden) match the GAV?
5. Does promotion include the main artifact, POM, classifiers, and required metadata?
6. Can release hashes/evidence be verified before and after?
7. Are audit logs/approver records and a rollback strategy in place?

**Do not assume every Nexus Repository 3 instance has Close/Release UI like Nexus Repository Manager 2 or legacy OSSRH.** Tutorials using `nexus-staging-maven-plugin` usually target the Nexus 2/OSSRH API; distinguish those from newer Nexus Staging features and Central Portal.

If a Nexus instance lacks the Staging entitlement, you can organize **two separate hosted repositories** and a gate, but do not call that an automatic transactional promotion; verify actual product capabilities.

## 10. JFrog Artifactory: Build Promotion vs. Maven Deploy

Artifactory stores artifacts and has a **Build-info** mechanism recording build identity (name + number), artifacts, and related dependencies. After verification, you can **promote the build** to the target repository.

Illustrative identity example:

~~~text
Build name   : stage-lib-release
Build number : 246
Source repo  : libs-staging-local
Target repo  : libs-release-local
~~~

JFrog CLI commands when real build-info already exists, server is configured, and user is authorized:

~~~bash
jf rt build-promote stage-lib-release 246 libs-release-local --dry-run
jf rt build-promote stage-lib-release 246 libs-release-local --copy
~~~

`--dry-run` previews scope; `--copy` preserves source artifacts, whereas the CLI default typically **moves** them. Never run real operations on unauthorized repos or without approval.

### 10.1. Why Is Build-Info Required?

`mvn deploy` can upload POM/JAR to Artifactory, yet **does not automatically guarantee published build-info exists** in the format Build Promotion expects. JFrog CLI/CI integrations or REST workflows must record build-info, ensuring exact artifact membership. If `jf rt bpr` reports build not found, inspect build name/number and build-info rather than changing the GAV or overwriting files.

### 10.2. Copy/Move Is Not Always the Entire Release

Check all files linked by build-info: JAR/POM, source/Javadoc JARs, checksums/classifiers. Promotion must publish only the exact files belonging to the release candidate. If a POM was uploaded outside build-info and missed by promotion, consumers can fail.

### 10.3. Distinguishing Build Promotion and Release Lifecycle Management

**Build Promotion** moves/copies build-info → target repository; **Release Lifecycle Management (RLM) / Release Bundle v2** is a different product workflow. JFrog announced RLM deprecation starting **July 31, 2026** with expected EOL on **January 31, 2028**. Therefore new workflows should consult the current roadmap rather than using RLM APIs merely because of an old tutorial. Build Promotion CLI/REST should still be checked against current edition docs.

## 11. Target Repository Mechanism Selection Table

| Target Repository | Stage | Verify | Final Publication |
| --- | --- | --- | --- |
| Maven Central Portal | Upload bundle via Central plugin/Publisher API | Portal validation + team gates | Manual Publish or `autoPublish` |
| Nexus Staging | Hosted staged repo + component tags | Repo rules/CI/consumer | Promote/move via Nexus API |
| Artifactory | Maven uploads + published build-info | Policy/Xray (if any) + consumer | `jf rt build-promote` / REST |
| Hosted Maven repo without staging | May lack an independent stage | Pre-deploy gates are mandatory | Direct `mvn deploy` |
| Central SNAPSHOT | Dedicated snapshot upload | No release validation like stable | Snapshot available, subject to cleanup |

A pipeline can combine stages: internal candidate → QA → Central Portal. However, Central Portal still requires GPG/POM/checksums and Publish; **promoting in Artifactory does not automatically make an artifact appear on Maven Central**.

## 12. CI Design and Permissions

Job pipeline model:

~~~text
build-candidate
  -> unit/integration/static checks
  -> attach source/Javadoc/signatures (if needed)
  -> record build ID + SHA-256 + source commit
  -> stage-upload
  -> server-validation
  -> consumer-from-stage
  -> security/license/SBOM policy gate
  -> approval
  -> promote/Publish
  -> wait for actual published state
  -> consumer-from-released-repository
  -> release evidence
~~~

### 12.1. Separating Read/Write/Publish Roles

- Build job: **read** access to dependencies/plugins.
- Stage job: permission to upload candidate, no public release permission.
- QA job: read access to staging, no production write token.
- Approver/publish job: publish/promote permission under a protected environment.
- Consumer verify job: read-only access to the exact public repository.

Never expose release tokens to pull requests from forks or untrusted branches. Use a CI secrets manager and masked/protected variables. Maven `settings.xml` holds server IDs/credentials and must be supplied at runtime; never commit passwords/tokens to source POMs or logs.

### 12.2. Multi-Module and Partial Publish

`maven-deploy-plugin:deployAtEnd=true` defers uploads, but does not create an atomic transaction. One module may become public before the next module fails. When releasing multiple synchronized GAVs, use repository bundle/cohort functionality and verify the status of the **entire** artifact set before opening read access.

### 12.3. Provenance and Release Evidence

Record:

- Git commit/tag and release approver.
- Build ID, builder image, JDK/Maven/plugin versions.
- GAVs of all modules and attachment list.
- Hashes before and after publishing.
- GPG key fingerprint (never store the private key).
- Test/security/license reports and SBOM if required by policy.
- Deployment ID, server validation state, target repo URL.
- Independent consumer test logs and Published timestamp.
- Remediation decision if a gate FAILs.

**A standalone `BUILD SUCCESS` cannot substitute for this evidence.**

## 13. Handling Failures

### 13.1. Candidate Rejected Before Publish

- Central Portal: inspect `FAILED` reasons, or Drop a `VALIDATED` candidate you do not want to release per permissions/policy. When support is needed, preserve evidence rather than dropping immediately.
- Nexus: discard candidate/tag per authorized staging workflow.
- Artifactory: remove staged artifacts and/or build-info per policy; **deleting build-info does not automatically delete binaries**.
- Non-staged hosted repo: the upload may already be visible; assess consumers before deciding to delete.

Fix the issue and build a **new candidate/version** if artifact content changes; never modify an approved artifact and skip QA.

### 13.2. Published to Maven Central But a Bug Is Found

Maven Central enforces release immutability. Normally release a new version (e.g., `1.0.1`) and announce it, rather than overwriting/deleting `1.0.0`. For severe security incidents, follow the security/advisory support process.

### 13.3. Partial Promotion Failure

If an operation or multi-repository batch fails mid-way, some files may already exist in the target. Verify **each GAV/file/hash** before retrying to avoid duplicate conflicts. Never blindly retry an ambiguous deployment when the release repo forbids overwrites.

## 14. Common Errors and Investigation Steps

**1. `mvn deploy` succeeds yet Central is not public:** With `autoPublish=false`, the state may still be `VALIDATED`. Open Central Portal Deployments to confirm Publish. Do not rely solely on Maven `BUILD SUCCESS`.

**2. Portal `FAILED` at validation:** Check namespace permissions, required POM fields, sources/Javadoc, GPG `.asc`, checksums, and whether the version is already published. Do not enable `autoPublish` expecting to bypass validation, as no such bypass exists.

**3. `1.0.0` already exists / HTTP 409:** Release immutability or duplicate component. Create a new version; do not enable redeploy on public repos.

**4. `401` or `403` on deploy:** Wrong `server.id`, expired token, missing permission, or wrong endpoint/policy. Identify the exact repository ID after CLI overrides and the settings loaded by CI; never log tokens.

**5. Maven reports missing `distributionManagement`:** `<repositories>` is only for downloading, not selecting a deploy target. Declare `distributionManagement` or a valid alternate repository.

**6. Uploading to a group/proxy URL:** These repositories are typically read-only. Use a hosted write endpoint or product-specific virtual deploy mechanism.

**7. Staging becomes public before approval:** Check group/virtual repos exposing staging and anonymous read access, not just the repository name.

**8. Nexus has no Close/Release:** You may be running a Nexus 3 edition without Staging entitlement, or following a tutorial for legacy Nexus 2/OSSRH.

**9. Artifactory Build Promotion cannot find the build:** Check that build-info was published, build name/number, permissions, and source repository.

**10. Public JAR has the right name but differs from staged SHA-256:** May indicate a rebuild, stale artifact cache, wrong GAV/path, or incomplete promotion. Halt release confirmation until bytes are reconciled.

**11. Consumer missing dependencies:** Published POM lacks transitive metadata, unresolved parent/BOM, or wrong scope/exclusions. Test the consumer against an independent repository/cache; do not mask errors with local `mvn install`.

**12. SNAPSHOT disappeared:** Snapshots have retention policies; never use them as archival proof of a stable release.

**13. Maven Central shows `PUBLISHED` but search cannot find it:** Search indexing/mirrors may lag. Test downloading directly via repository URL/Maven consumer instead of relying only on search UI.

**14. Signature verification fails:** Check public key/fingerprint, file bytes after upload, and proper signing of POM/JAR; never skip signature requirements just to make the pipeline green.

**15. Missing sources/Javadoc:** Attach plugin goal did not run, release profile missing, or bundle collection differed from expectations. Inspect the actual bundle rather than just reading plugin config.

**16. Rebuilding after QA changes bytes:** That produces a different candidate and must be re-verified; use server-side promotion whenever possible.

**17. CI can deploy from a laptop but fails on the runner:** Runner uses different settings/identity, protected secrets are not injected, branch lacks permission, or network proxy differs. Inspect CI runtime without printing secrets.

**18. Network/TLS/timeout errors:** Never disable certificate validation or retry blindly; verify endpoint, CA chain, JDK truststore, proxy, service health, and prior upload state.

**19. Public release has a bug and cannot be rolled back:** This is an inherent property of immutable releases. Remediate with a new version/advisory rather than promising overwrite/deletion will succeed.

## 15. Exercises with Answers

**A.** `mvn deploy` with Central plugin `autoPublish=false` returns `BUILD SUCCESS`. Is that sufficient to say it is public?

**Answer:** No. Check the deployment state; `VALIDATED` awaits Publish, while `PUBLISHED` means published.

**B.** Why should you not rebuild the JAR after testing it in staging?

**Answer:** Bytes can change; consumers would receive an artifact that did not pass the exact gates. Promote the same bytes or re-verify the new candidate.

**C.** Does uploading `1.0.0-RC1` directly to Central automatically keep it private?

**Answer:** No; the `RC` name does not create a staging state. The repository and Publish operation determine visibility.

**D.** Does Portal validation replace unit tests?

**Answer:** No. It checks rules/artifact metadata; the publisher must test the code.

**E.** Does every Nexus Repository instance support the new staging API?

**Answer:** No. Verify edition/entitlement, version, and enabled APIs.

**F.** What does `jf rt build-promote` need besides the JAR?

**Answer:** Valid build-info, build identity, target repo, and promotion permissions.

**G.** What is the effect of JFrog `--copy`?

**Answer:** Copies artifacts to the target while keeping the source, instead of moving them as is the common default.

**H.** Why should consumer tests use an isolated Maven cache?

**Answer:** To avoid picking up a library installed locally from the producer source, ensuring resolution comes from the staging repo.

**I.** Does `MATCHING SHA-256: true` prove the publisher's identity?

**Answer:** No. It only compares bytes/hashes; authenticity requires signatures and trust policy.

**J.** Does `deployAtEnd` make multi-module deploy atomic?

**Answer:** No. It only defers deployment and does not guarantee full rollback.

**K.** If a public release has a bug, should you overwrite `1.0.0`?

**Answer:** No, per immutability policy; release a new version and notify consumers.

**L.** Does Central Publishing Plugin automatically generate complete POM metadata/licenses and GPG signatures?

**Answer:** No. The project must supply POM metadata, source/Javadoc, and GPG signatures per requirements.

**M.** Are Artifactory RLM and Build Promotion the same thing?

**Answer:** No; build-info promotion is one workflow, while RLM/Release Bundle is a separate product/flow with an announced deprecation.

**N.** Does a successful `mvn install` prove remote staging has the artifact?

**Answer:** No. Install only writes to the local Maven repository.

**O.** If `PUBLISHED` yet the artifact does not appear in search, what should you do?

**Answer:** Check Portal status, direct repository download, and Maven consumer; indexing may have latency.

## 16. Release Checklist

- [ ] GAV and commit/tag clearly identified.
- [ ] Correct Maven/JDK/plugin versions and dependency resolution.
- [ ] `mvn clean verify` plus required scans/tests executed.
- [ ] Candidate JAR, POM, sources/Javadoc/classifiers complete per target repository.
- [ ] POM metadata/parent/BOM/transitive dependency graph usable.
- [ ] Signatures/checksums and SHA-256 recorded.
- [ ] Staging not accidentally exposed to public read before approval.
- [ ] Server-side validation passed, errors resolved.
- [ ] Independent consumer tested from staging with an isolated cache.
- [ ] Security, SBOM, license, provenance gates meet policy.
- [ ] Approver/CI environment permissions separated from build and upload.
- [ ] Central `VALIDATED` distinguished from `PUBLISHED`.
- [ ] Nexus staging entitlement and promotion API verified.
- [ ] JFrog build-info and copy/move semantics verified.
- [ ] `deployAtEnd` not treated as an atomic transaction.
- [ ] QA-verified candidate not rebuilt for release.
- [ ] Published GAV, POM, JAR, and hashes reconciled.
- [ ] Public consumer resolve/download actually verified.
- [ ] Release evidence recorded and a new-version plan ready if bugs appear.
- [ ] No release tokens/private keys in source or logs.

## 17. References

1. [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `package`, `verify`, `install`, `deploy`.
2. [Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): `distributionManagement` and upload.
3. [Maven Deploy Plugin — deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html): `deployAtEnd` does not guarantee atomicity, alternate repository.
4. [Maven Settings](https://maven.apache.org/settings.html): server IDs, credentials, mirrors.
5. [Maven Central — Publishing with the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central plugin 0.12.0, `autoPublish`, `waitUntil`.
6. [Maven Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): `PENDING`/`VALIDATING`/`VALIDATED`/`PUBLISHING`/`PUBLISHED`/`FAILED`, manual Publish/Drop, and validated test endpoints.
7. [Maven Central — Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, sources/Javadoc, GPG, and checksums.
8. [Maven Central — Immutability](https://central.sonatype.org/publish/requirements/immutability/): do not overwrite public releases.
9. [Maven Central — SNAPSHOT Publishing](https://central.sonatype.org/publish/publish-portal-snapshots/): dedicated snapshot lifecycle.
10. [Maven Central — OSSRH Staging API Compatibility](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): API compatibility and migration.
11. [Maven Central — OSSRH Sunset](https://central.sonatype.org/news/20250326_ossrh_sunset/): OSSRH EOL June 30, 2025.
12. [Nexus Repository — Staging](https://help.sonatype.com/en/staging.html): hosted repositories, component tags, promotion.
13. [Nexus Repository — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): designing release stages.
14. [JFrog — Manage Builds](https://docs.jfrog.com/integrations/docs/manage-builds): build-info and copy/move.
15. [JFrog — Build-info Integration](https://docs.jfrog.com/artifactory/docs/build-integration): `jf rt bpr`.
16. [JFrog — Build Promotion API](https://docs.jfrog.com/integrations/reference/promotebuild): permissions and REST operation.
17. [JFrog — RLM Deprecation](https://docs.jfrog.com/governance/docs/promote-a-release-bundle-v2-version): product lifecycle notice.
