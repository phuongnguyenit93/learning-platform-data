# Verifying an Artifact with an Independent Consumer Project in Maven

## 1. Goal

A Java library running `mvn clean verify` successfully in its own repository does not yet prove other users can download and use that artifact. The producer's unit tests can load classes directly from `target/classes`, whereas an external project requires accurate **JAR, POM, Maven coordinates, transitive dependencies, and packaged resources**.

The practical verification method is creating an **independent consumer project** with its own `pom.xml`, outside the producer's Maven Reactor, without `systemPath`, without touching the producer's `src`/`target`, and receiving the library solely by coordinates:

```xml
<dependency>
    <groupId>lab.release</groupId>
    <artifactId>price-contract</artifactId>
    <version>1.0.0</version>
</dependency>
```

Next:

1. **Local install check:** the producer runs `mvn install` into a test local Maven repository; the independent consumer resolves from there and runs tests.
2. **Staged deploy check:** the producer deploys the JAR and POM to a staging repository; the consumer uses **another clean local repository** to download the artifact and verify like a real user.
3. **Compatibility check:** the consumer compiles, invokes APIs, reads classpath resources, verifies runtime dependencies, and evaluates binary/behavior contracts when preparing a release.

This lesson includes a Java 17 project with a producer using Commons Lang and a consumer using JUnit Jupiter 5. It provides Bash and Windows PowerShell commands, expected outputs, negative tests, CI gates, and common failure scenarios.

**Principle:** having a `.jar` file is not enough. A valid artifact also needs **a POM with accurate metadata, GAV, dependencies, public API, runtime classpath, resources, and provenance**.

## 2. Maven `install`, `deploy`, and consumer resolution

| Activity | Role | Limitation |
| --- | --- | --- |
| `mvn test` | Runs producer unit tests | Does not create or publish main artifact |
| `mvn verify` | Compiles/tests/packages and runs configured checks up to `verify` | Does not `install` or `deploy` by default |
| `mvn install` | Installs main artifact, POM, and attached artifacts into the local Maven repository | Does not publish for other machines |
| `mvn deploy` | Sends artifacts to the configured remote repository | Does not prove consumer resolves/runs cleanly |
| Consumer `mvn verify` | Resolves producer by GAV, compiles, and runs consumer tests | Must verify cache/repository origin to prevent false positives |

For the sample library, the full coordinates are:

```text
groupId:    lab.release
artifactId: price-contract
version:    1.0.0
type:       jar
classifier: (none)
```

The Maven repository layout typically contains:

```text
lab/release/price-contract/1.0.0/
├── price-contract-1.0.0.jar
└── price-contract-1.0.0.pom
```

These are only the main illustrative files. Real repositories may contain additional metadata/checksum/tracking files. Never edit the Maven cache directly as a way to “fix” a dependency; use Maven Resolver and standard Maven goals.

The **local repository** is normally `~/.m2/repository` though configurable via `settings.xml` or CLI `-Dmaven.repo.local=<path>`. A **remote repository** can be an HTTPS repository manager or a file-based Maven repository using a `file://` URL.

Invoking `mvn install` from a project runs the necessary preceding lifecycle phases and then installs the artifact. The `install:install-file` goal is for installing an existing file, typically built outside Maven. If it generates a minimal POM lacking dependencies, consumers may miss transitive libraries that the producer actually requires.

## 3. How does an independent consumer differ from a shared-reactor module?

When producer and consumer share the same Maven Reactor, Maven can resolve the producer directly from its reactor project output. That is great for multi-module builds, yet **it does not verify that an artifact is installed/deployed with an accurate POM**.

In this lesson, two projects sit side by side solely for convenience:

```text
artifact-consumer-lab/
├── producer/
│   ├── pom.xml
│   └── src/
│       ├── main/
│       │   ├── java/lab/release/contract/PriceText.java
│       │   └── resources/contract/banner.txt
│       └── test/java/lab/release/contract/PriceTextTest.java
└── consumer/
    ├── pom.xml
    └── src/
        ├── main/java/lab/consumer/ConsumerApp.java
        └── test/java/lab/consumer/IndependentConsumerTest.java
```

There is no root aggregator POM. The two projects:

- Declare no `<modules>` pointing to each other.
- Consumer has no `<parent>` pointing to producer.
- Consumer has no `systemPath` pointing to producer `target`.
- Consumer declares producer solely via Maven GAV.
- Consumer has its own classpath, Surefire reports, and `target`.
- Can share an installed local repository, or use a staging repo and separate cache.

**A shared parent directory does not automatically place projects into the same Maven Reactor.**

## 4. Versions and practice environment

Example choices:

- Java Development Kit 17+; compiler uses `release=17`.
- Maven 3.9.x or a Maven 3 compatible with the chosen plugins.
- Maven Compiler Plugin 3.13.0, Surefire 3.2.5, Resources 3.3.1, JAR 3.4.2.
- Maven Install Plugin 3.1.2 and Deploy Plugin 3.1.2.
- JUnit Jupiter 5.10.2.
- Apache Commons Lang 3.14.0 as a **producer compile/runtime dependency**.
- Exec Maven Plugin 3.3.0 for consumer runtime smoke tests.

These versions ensure consistent examples and **should not be interpreted as the latest or compliant with every security policy at the time of reading**. Maven/JDK must be pinned and vetted under project policy before production use.

## 5. Complete producer `pom.xml`

File `producer/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>lab.release</groupId>
    <artifactId>price-contract</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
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
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Here:

- `packaging=jar` produces a main JAR with an empty classifier.
- `commons-lang3` has default `compile` scope, needed when consumers execute producer code.
- JUnit in `test` scope tests only the producer and is not placed on the consumer runtime graph.
- Install/deploy plugins take project coordinates and packaged artifact/POM from the Maven lifecycle.
- Producer needs no `Main-Class` in its manifest because it is a library JAR.

The POM does **not yet** contain `distributionManagement`; the staging scenario passes a file repository URL on the CLI to avoid accidentally targeting a production repository.

## 6. Producer Java class and resource

File `producer/src/main/java/lab/release/contract/PriceText.java`:

```java
package lab.release.contract;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class PriceText {
    private PriceText() {
    }

    public static String label(String sku, long cents) {
        String normalized = StringUtils.upperCase(
                StringUtils.trimToEmpty(sku), Locale.ROOT);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("sku required");
        }
        if (cents < 0) {
            throw new IllegalArgumentException("cents must be >= 0");
        }
        return "SKU " + normalized + ": " + cents + " cents";
    }

    public static String banner() throws IOException {
        try (InputStream input = PriceText.class.getResourceAsStream(
                "/contract/banner.txt")) {
            if (input == null) {
                throw new IOException("Missing contract/banner.txt");
            }
            return new String(input.readAllBytes(),
                    StandardCharsets.UTF_8).strip();
        }
    }
}
```

`StringUtils.upperCase(String,Locale)` and `StringUtils.trimToEmpty(String)` belong to Commons Lang. This class **genuinely requires** Commons Lang at runtime; omitting the dependency from the published POM causes runtime failures. `Locale.ROOT` prevents machine-locale-dependent uppercasing differences.

The public API is `label(String,long)` and `banner()`. Calling `PriceText.label("  tea  ",2500)` returns:

```text
SKU TEA: 2500 cents
```

This is an illustrative expression, not a standalone Java class.

File `producer/src/main/resources/contract/banner.txt`:

```text
CONTRACT_READY
```

Maven Resources Plugin copies it into `target/classes/contract/banner.txt`; JAR Plugin packages the `contract/banner.txt` entry. The `banner()` method reads a **classpath resource**, not a filesystem path `src/main/resources` that does not exist on consumers.

## 7. Producer unit tests

File `producer/src/test/java/lab/release/contract/PriceTextTest.java`:

```java
package lab.release.contract;

import java.io.IOException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceTextTest {

    @Test
    void formatsSku() {
        assertEquals("SKU TEA: 2500 cents",
                     PriceText.label("  tea  ", 2500));
    }

    @Test
    void rejectsBlankSku() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> PriceText.label(" ", 100));
        assertEquals("sku required", error.getMessage());
    }

    @Test
    void readsBanner() throws IOException {
        assertEquals("CONTRACT_READY", PriceText.banner());
    }
}
```

The producer has **3 JUnit tests**. They confirm source/provider behavior, yet do not prove an installed/deployed JAR plus published POM works from another project. The producer's test classpath may include `target/classes` and test-only libraries.

## 8. Complete consumer `pom.xml`

File `consumer/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>lab.consumer</groupId>
    <artifactId>artifact-consumer-check</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>lab.release</groupId>
            <artifactId>price-contract</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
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
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>qa-stage</id>
            <repositories>
                <repository>
                    <id>qa-file-repo</id>
                    <url>${qa.repo.url}</url>
                    <releases>
                        <enabled>true</enabled>
                    </releases>
                    <snapshots>
                        <enabled>false</enabled>
                    </snapshots>
                </repository>
            </repositories>
        </profile>
    </profiles>
</project>
```

The consumer has a GAV dependency, **with no `parent`/`modules` pointing to the producer**. `qa-stage` is activated only with `-Pqa-stage` for staging verification; when testing local install, the profile is inactive and `qa.repo.url` is unneeded.

The producer uses Commons Lang, while consumer source calls only `PriceText`. Therefore, the consumer **does not declare Commons Lang directly**: one goal is testing transitive dependency resolution from the published producer POM. If consumer source directly imports `StringUtils`, a real application should declare Commons Lang **directly**.

JUnit Jupiter is the consumer's own test dependency, not inherited transitively from the producer's `test` scope.

## 9. Consumer application

File `consumer/src/main/java/lab/consumer/ConsumerApp.java`:

```java
package lab.consumer;

import java.io.IOException;
import lab.release.contract.PriceText;

public final class ConsumerApp {
    private ConsumerApp() {
    }

    public static String message() throws IOException {
        return "Invoice => " + PriceText.label("  tea  ", 2500)
                + " | " + PriceText.banner();
    }

    public static void main(String[] args) throws IOException {
        System.out.println(message());
    }
}
```

The consumer imports only the public class from the producer JAR. If Commons Lang is missing at runtime, `PriceText.label()` can fail. If the resource is missing, `banner()` throws `IOException`. With the right artifact and classpath, **the exact stdout of the program alone**:

```text
Invoice => SKU TEA: 2500 cents | CONTRACT_READY
```

## 10. Consumer contract tests

File `consumer/src/test/java/lab/consumer/IndependentConsumerTest.java`:

```java
package lab.consumer;

import java.nio.file.Path;
import java.security.CodeSource;
import lab.release.contract.PriceText;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class IndependentConsumerTest {

    @Test
    void usesPublicApiAndBehavior() throws Exception {
        assertEquals(
                "Invoice => SKU TEA: 2500 cents | CONTRACT_READY",
                ConsumerApp.message());
    }

    @Test
    void readsResourceFromArtifact() throws Exception {
        assertEquals("CONTRACT_READY", PriceText.banner());
    }

    @Test
    void resolvesRuntimeTransitiveDependency() throws Exception {
        Class<?> type = Class.forName(
                "org.apache.commons.lang3.StringUtils");
        assertNotNull(type);
    }

    @Test
    void loadsVersionedJarNotProducerTarget() throws Exception {
        CodeSource source =
                PriceText.class.getProtectionDomain().getCodeSource();
        assertNotNull(source);
        Path path = Path.of(source.getLocation().toURI());
        assertEquals("price-contract-1.0.0.jar",
                     path.getFileName().toString());
    }
}
```

The **four tests** serve distinct purposes:

1. Invoke public API and verify the behavior the consumer depends on.
2. Read the classpath resource from the artifact JAR.
3. Prove Commons Lang is present on the consumer test/runtime graph even though the consumer did not add it directly.
4. Check that `PriceText` is loaded from the expected versioned JAR file, **not** from `producer/target/classes`.

The `CodeSource` assertion fits standard Maven JARs on the Surefire classpath. With custom JPMS loaders, Spring Boot nested JARs, or OSGi, class origins can differ and checks must be adjusted.

**Limitation:** JAR filename does not prove which repository it was downloaded from. Confirming staging origin requires a **fresh local repository**, transfer evidence, and checksums.

## 11. Running producer `install`, independent consumer `verify`

From `artifact-consumer-lab` on Linux/macOS:

```bash
REPO="$PWD/.qa-m2-local"

mvn -B "-Dmaven.repo.local=$REPO" \
    -f producer/pom.xml clean install

mvn -B "-Dmaven.repo.local=$REPO" \
    -f consumer/pom.xml clean verify
```

First step:

- Compiles producer Java 17.
- Surefire runs **3 tests**.
- JAR Plugin builds `producer/target/price-contract-1.0.0.jar`.
- Install Plugin installs the main JAR and POM into `.qa-m2-local`.

Second step:

- Reads the consumer POM **separately**.
- Resolves `lab.release:price-contract:1.0.0` from the installed local repository.
- Resolves Commons Lang 3.14.0 from producer metadata and JUnit from consumer POM.
- Compiles `ConsumerApp`, runs **4 consumer tests**, and verifies.

The total test count across **the two separate Maven commands** is **7** (3 producer + 4 consumer), not a single Reactor with seven tests.

### 11.1. Windows PowerShell

From the same parent directory:

```powershell
$repo = Join-Path (Get-Location) '.qa-m2-local'

mvn -B "-Dmaven.repo.local=$repo" -f producer/pom.xml clean install
if ($LASTEXITCODE -ne 0) { throw 'Producer build/install failed' }

mvn -B "-Dmaven.repo.local=$repo" -f consumer/pom.xml clean verify
if ($LASTEXITCODE -ne 0) { throw 'Consumer verify failed' }
```

Do not use Bash `\` line-continuation syntax in Windows PowerShell. If the environment configures a custom `localRepository` in settings, `-Dmaven.repo.local` explicitly specifies the QA repository for both commands.

### 11.2. Test reports

```text
producer/target/surefire-reports/TEST-lab.release.contract.PriceTextTest.xml
consumer/target/surefire-reports/TEST-lab.consumer.IndependentConsumerTest.xml
```

Expect producer **3 tests**, consumer **4 tests**, failures/errors/skipped = 0. Read the fresh XML reports alongside Maven exit codes rather than looking only at `BUILD SUCCESS`.

## 12. Running a runtime smoke test via Maven Exec Plugin

Once the consumer verifies cleanly, use the runtime classpath constructed by Maven from GAV + POM:

```bash
mvn -B "-Dmaven.repo.local=$REPO" \
    -f consumer/pom.xml \
    org.codehaus.mojo:exec-maven-plugin:3.3.0:java \
    -Dexec.mainClass=lab.consumer.ConsumerApp \
    -Dexec.classpathScope=runtime
```

On PowerShell (using `$repo`):

```powershell
mvn -B "-Dmaven.repo.local=$repo" `
    -f consumer/pom.xml `
    org.codehaus.mojo:exec-maven-plugin:3.3.0:java `
    -Dexec.mainClass=lab.consumer.ConsumerApp `
    -Dexec.classpathScope=runtime
```

PowerShell's line-continuation backtick must sit at the **end of the line** with no trailing space. `exec.classpathScope=runtime` makes the smoke test use compile/runtime dependencies rather than relying on the JUnit test-only classpath.

**Line printed by the program:**

```text
Invoice => SKU TEA: 2500 cents | CONTRACT_READY
```

The Maven console also prints `[INFO]` lines; those are not stdout of `ConsumerApp` itself.

Do not try `java -jar consumer/target/artifact-consumer-check-1.0.0.jar` and conclude the producer artifact is broken: a standard consumer JAR has no `Main-Class` and does not bundle runtime dependencies by default. Running via `java -jar` requires dedicated executable packaging.

## 13. Inspecting the dependency tree in the consumer

On Linux/macOS:

```bash
mvn -B "-Dmaven.repo.local=$REPO" \
    -f consumer/pom.xml \
    org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Expected excerpt of the dependency tree:

```text
lab.consumer:artifact-consumer-check:jar:1.0.0
+- lab.release:price-contract:jar:1.0.0:compile
|  \- org.apache.commons:commons-lang3:jar:3.14.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
   ... JUnit transitive test dependencies ...
```

This is a **truncated** diagram, not full Maven stdout. The actual tree lists additional JUnit Platform/Jupiter artifacts.

Check these points:

- Exact producer GAV: `lab.release:price-contract:1.0.0`.
- Commons Lang 3.14.0 appears as a transitive dependency.
- JUnit is used for tests yet is not a runtime dependency from the producer.
- No unexpected version selected by dependency mediation on conflicts.
- No `system` scope pointing to the producer's filesystem.
- No warnings about missing POM/parent/BOM.

### 13.1. Inspecting the JAR and POM are two distinct tests

```bash
jar tf producer/target/price-contract-1.0.0.jar
```

Look for entries:

```text
lab/release/contract/PriceText.class
contract/banner.txt
```

However, `jar tf` does not verify that the published POM includes the Commons Lang dependency. If you only install a JAR with `install-file` and a minimal generated POM, the consumer compiles `PriceText` yet calling `PriceText.label()` can throw `NoClassDefFoundError` due to missing `StringUtils`.

To validate runtime dependencies, combine **JAR inspection + consumer dependency tree + consumer test/smoke**.

## 14. Why do producer source tests easily hide metadata bugs?

A Maven project may contain:

```text
producer/src/main/java/...
producer/target/classes/...
producer/target/test-classes/...
producer/target/price-contract-1.0.0.jar
```

Surefire in the producer normally uses `target/classes` and dependencies supplied by the producer's POM. It does not guarantee the **published** JAR/POM matches that classpath completely.

Errors can come from:

- Resources placed only in `src/test/resources`, visible to producer tests yet absent from the main JAR.
- An internal parent POM resolved locally via `relativePath` yet never deployed, causing consumers to report `Non-resolvable parent POM`.
- Missing dependency metadata in the generated/deployed POM.
- A Shade/Assembly plugin altering the main artifact after tests run.
- Consumer running on a lower JVM than the producer's Java bytecode release.
- Consumer reading a stale cached artifact version.
- A dependency unintentionally marked `provided`/`optional`, stopping transitive propagation.

That is why a separate consumer must build from the **installed/deployed artifact**, not rely on the producer's source tree.

## 15. Staged deploy: verifying the artifact downloads into a fresh cache

Local install QA still involves two projects sharing one local repository. To verify **deploying and downloading from a repository**, test a file-based Maven repository first without production permissions.

### 15.1. Bash on Linux/macOS

From `artifact-consumer-lab`:

```bash
ROOT="$PWD"
STAGE_DIR="$ROOT/qa-staging-repository"
STAGE_URL="file://$STAGE_DIR"
BUILD_M2="$ROOT/.qa-m2-build"
FETCH_M2="$ROOT/.qa-m2-fresh"

mvn -B "-Dmaven.repo.local=$BUILD_M2" \
    -f producer/pom.xml clean deploy \
    "-DaltDeploymentRepository=qa-file-repo::$STAGE_URL"

mvn -B "-Dmaven.repo.local=$FETCH_M2" \
    -f consumer/pom.xml -Pqa-stage \
    "-Dqa.repo.url=$STAGE_URL" clean verify
```

With **Maven Deploy Plugin 3.1.2**, `altDeploymentRepository` uses **`id::url`** syntax, e.g., `qa-file-repo::file:///...`. Three-part `id::layout::url` syntax belongs to Deploy Plugin 2.x.

The producer command runs the lifecycle through `deploy`, builds the JAR/POM, and uploads into the file repository directory. The consumer command activates profile `qa-stage` and downloads the dependency from the file repository via Maven Resolver.

**`FETCH_M2` must be a fresh directory** for the current QA run. If an artifact was previously cached there, tests might PASS even if the staged deploy just failed. Name the fresh directory per CI run ID; avoid deleting your personal `~/.m2` indiscriminately.

### 15.2. PowerShell with file URI

On Windows, file repository URLs normally take the form `file:///C:/path/to/repository`, not a raw path with backslashes.

```powershell
$root = (Get-Location).Path
$stage = Join-Path $root 'qa-staging-repository'
New-Item -ItemType Directory -Force -Path $stage | Out-Null
$stageUrl = ([System.Uri]::new(
    (Get-Item -LiteralPath $stage).FullName)).AbsoluteUri

$buildM2 = Join-Path $root '.qa-m2-build'
$freshM2 = Join-Path $root '.qa-m2-fresh'

mvn -B "-Dmaven.repo.local=$buildM2" `
    -f producer/pom.xml clean deploy `
    "-DaltDeploymentRepository=qa-file-repo::$stageUrl"
if ($LASTEXITCODE -ne 0) { throw 'Staging deploy failed' }

mvn -B "-Dmaven.repo.local=$freshM2" `
    -f consumer/pom.xml -Pqa-stage `
    "-Dqa.repo.url=$stageUrl" clean verify
if ($LASTEXITCODE -ne 0) { throw 'Fresh consumer verify failed' }
```

Verify `$stageUrl` is a valid absolute file URI before running. These commands use **only repositories inside the practice directory**, never uploading to enterprise repositories.

### 15.3. Additional staged QA evidence required

- Deploy logs confirming upload of JAR and POM to `qa-file-repo`.
- Staging files matching exact coordinates/version, not merely similarly named files.
- Consumer starting with a fresh local cache **lacking** the producer artifact.
- Transfer logs, mirror settings, or repository manager logs confirming download origin.
- Consumer dependency tree selecting the exact JAR and Commons Lang.
- Consumer tests passing with `CodeSource` matching the right JAR filename.
- When provenance is required, SHA-256 of the staged artifact and downloaded copy matching the candidate.

**`CodeSource` filename does not prove the download source URL.** If an artifact with the same GAV exists in Maven Central or a corporate mirror, Maven might fetch it from another repository. To prove staging, use a dedicated namespace, fresh cache, and transfer-origin evidence.

### 15.4. File repositories differ from real repository managers

`file://` helps test Maven layout and deploy/download mechanics, yet does not fully exercise authentication, permissions, snapshot metadata promotion, immutable release policies, mirrors/proxies, or security scanning of Nexus/Artifactory/Archiva.

In production, run consumer stage QA against the **actual** repository manager once authorized. Never deploy releases to production just for practice.

## 16. Real repository configuration: deploy and resolve differ

The producer may declare:

```xml
<distributionManagement>
    <repository>
        <id>approved-releases</id>
        <url>https://repo.example.invalid/maven/releases</url>
    </repository>
    <snapshotRepository>
        <id>approved-snapshots</id>
        <url>https://repo.example.invalid/maven/snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

This is an **illustrative configuration snippet**; `example.invalid` is not a real endpoint. Credentials must be managed in `settings.xml`/CI secret management, with `<server><id>` matching the repository ID. Never put tokens/passwords in POMs or logs.

Remember to distinguish:

- `distributionManagement`: where the producer **deploys**.
- `<repositories>`/settings: where the consumer **downloads** artifacts.
- `<pluginRepositories>`: where Maven downloads build plugins.
- `mvn install`: puts artifacts only into the **local** repo of the running environment.

A producer using a test repository does not automatically make consumers on another machine see that repository.

## 17. POM metadata and dependency scopes are part of the contract

A published POM may require a separate parent POM/BOM. If the producer builds inside a Reactor via `relativePath` while the parent remains unpublished, consumers may fail to resolve the dependency model.

Key scopes:

| Producer scope/flag | Impact on consumer |
| --- | --- |
| `compile` | Normally propagates transitively to compile/runtime graph |
| `runtime` | May be required at runtime even if unused at compile time |
| `test` | Does not propagate automatically to consumer runtime |
| `provided` | Producer expects JDK/container to supply it; does not propagate automatically as a runtime library |
| `optional=true` | Consumer normally does not inherit that transitive artifact automatically |
| `exclusions` | Can cause missing dependencies when misconfigured |

For `PriceText`, Commons Lang must be available at runtime. If a producer POM is hand-crafted without declaring Commons Lang, consumers can fail even though the JAR contains `PriceText.class`.

A consumer needing a parent/BOM can be protected by **publishing the parent/BOM at exact coordinates**, or using Flatten Plugin / consumer POM strategies when using CI-friendly versions on Maven 3. Do not create dummy empty POMs to mask parent errors.

## 18. Protecting source, binary, and behavioral compatibility

**Source compatibility:** if the producer deletes `PriceText.label(String,long)`, consumer source fails to compile.

**Binary compatibility:** a pre-compiled consumer holds bytecode referencing the old method descriptor. Using a new JAR missing that method can throw `NoSuchMethodError`, even if a freshly recompiled consumer against the new API passes. To test, keep **old consumer bytecode**, swap the runtime artifact in a controlled scenario, run smoke tests, and compare API/ABI using tools like Revapi/japicmp.

**Behavior compatibility:** if the method remains yet changes output from `SKU TEA: 2500 cents` to `TEA=2500`, consumer compilation passes while `usesPublicApiAndBehavior()` fails. The contract also covers errors, schemas, encoding, timezones, ordering, and serialization.

**JVM compatibility:** if the producer compiles to a higher class-file version than the consumer's JVM, `UnsupportedClassVersionError` can occur. Test on the minimum JDK your product promises to support, not solely the build machine's JDK.

Do not rely on SemVer/GAV numbers alone to conclude compatibility; Maven does not verify Java/public wire contracts from version strings.

## 19. Negative tests catch fake QA

Run on a separate branch/staging version without overwriting an already-used release:

| Intentional fault | Expectation |
| --- | --- |
| Consumer requests a nonexistent GAV | Maven dependency resolution fails |
| Producer JAR missing `PriceText.class` | Consumer compilation fails |
| JAR missing `contract/banner.txt` | Consumer resource test fails |
| Producer POM drops Commons Lang | Runtime can fail with `NoClassDefFoundError` |
| Producer changes output string | Behavioral assertion fails |
| Producer deletes `label(String,long)` | Compile/linkage fails |
| Consumer loads producer from `target/classes` | `CodeSource` filename assertion fails |
| Producer bytecode requires a newer JDK | JVM class loading fails |
| Consumer receives a stale cached artifact | Staging origin check catches wrong source if cache/provenance checked |

**Do not edit and redeploy over the same release GAV** to trigger errors. Use a dedicated candidate/staging version and re-run QA after restoring.

## 20. Common errors during independent verification

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Consumer cannot find `price-contract` | Wrong GAV, not installed/deployed, or repository invisible | Check coordinates, settings, repo logs |
| Producer tests pass yet consumer compile fails | JAR differs from source, broken POM/parent metadata | Inspect published POM and JAR |
| `Non-resolvable parent POM` | Parent/BOM unpublished | Publish exact POM or use consumer POM strategy |
| `NoClassDefFoundError` `StringUtils` | Commons Lang missing from consumer runtime classpath | Check producer POM, dependency tree/scopes |
| `NoSuchMethodError` | Binary consumer uses JAR with different API | Compare GAV, class origin, API diff |
| `UnsupportedClassVersionError` | JVM older than bytecode target | Check Compiler release/JDK |
| `banner()` missing resource | File not packaged into main JAR | Run `jar tf`, check Maven Resources Plugin |
| `CodeSource` shows `target/classes` | Test is using source output | Separate Reactor, remove direct classpath |
| Local PASSES, CI FAILS | Local Maven repo held stale artifact | Use clean cache, pin toolchain |
| Staging deploy fails yet consumer PASSES | Consumer reads another cache/mirror | Fresh repo, transfer origin/checksum |
| HTTP 401/403 during deploy | Wrong credentials/permissions/policy | Check server ID and granted roles |
| `qa-stage` profile misses URL | Forgot `-Pqa-stage`/`qa.repo.url` | Supply valid file/HTTPS URI |
| Dependency tree picks different version | Mediation/management/exclusions | Read effective POM and tree |
| Unit test count 0 yet build green | Wrong test discovery/skip flags | `failIfNoTests`, Surefire XML |
| `java -jar` consumer fails | JAR not executable/fat JAR | Use Exec Plugin runtime classpath |
| `install-file` drops POM dependencies | Auto-generated POM lacks metadata | Install/deploy via complete project POM |
| Same SNAPSHOT GAV gives different bytes | Mutable artifact + Maven cache | Check checksum/provenance |
| Staging repo differs from production Nexus | Features/policies differ | QA on realistic repository manager |

### 20.1. Debugging order

1. Are GAV, type, and classifier right?
2. Which repository is Maven resolving the JAR/POM from?
3. Does the published POM have complete parent/BOM/dependency metadata?
4. Are the consumer dependency tree and runtime scope right?
5. Does the JAR contain the required classes/resources?
6. Are the runtime JDK and Java bytecode release compatible?
7. Which JAR is the class's `CodeSource` actually pointing to?
8. Do consumer compile, unit tests, and runtime smoke tests pass?
9. Did local cache/mirror/provenance skew conclusions?
10. Do API/ABI/behavior and external contracts meet release policy?

## 21. CI gate and evidence

Recommended workflow:

```text
Producer source commit + pinned Maven/JDK
          |
          v
mvn clean verify + producer Surefire XML
          |
          v
Reconcile JAR, POM, resources, checksum
          |
          v
Deploy JAR/POM to staging repository
          |
          v
Create fresh local Maven cache for consumer job
          |
          v
Consumer Maven resolves GAV from staged repository
          |
          v
Consumer clean verify + Surefire XML + dependency tree
          |
          v
Runtime smoke + class origin + checksum/provenance
          |
          v
API/ABI/behavior checks per policy
          |
          v
Promote the exact QA-verified candidate artifact
```

Minimum evidence:

- Maven/JDK/tool versions and commit producing the artifact.
- Producer Surefire XML: **3 tests**, 0 failures/errors/skipped.
- Consumer Surefire XML: **4 tests**, 0 failures/errors/skipped.
- Main JAR matches GAV and contains `PriceText.class` + `banner.txt`.
- Published POM propagates Commons Lang 3.14.0.
- Consumer dependency tree resolves the right transitive artifact.
- Consumer runtime stdout is exact.
- `CodeSource` is the expected versioned JAR.
- When staged: fresh cache, transfer logs, and checksums.
- For releases: repository policies, approvals, and rollback readiness.

If `verify` fails, CI should still retain XML/logs; never treat a `SKIPPED` module as passing. Do not upload the entire Maven local repo as a default build artifact because it holds unrelated cache and potentially internal metadata.

## 22. Handoff checklist

- [ ] Producer clean build/test/package succeeds on supported JDK?
- [ ] Main artifact GAV/version/type/classifier accurate?
- [ ] JAR contains required classes/resources/API?
- [ ] Published POM has accurate dependencies, scopes, parent/BOM?
- [ ] Consumer is truly separated from producer's Reactor/source/output?
- [ ] Consumer declares only Maven GAV, no `systemPath`?
- [ ] Local install check uses the exact isolated repo across both Maven runs?
- [ ] Producer 3 tests and consumer 4 tests actually ran?
- [ ] Consumer API behavior, resource, and transitive library tests pass?
- [ ] Consumer `CodeSource` reports the right versioned JAR?
- [ ] Runtime smoke test uses the right runtime classpath?
- [ ] If testing deploy, fresh consumer local cache and staging transfer are confirmed?
- [ ] Dependency tree pulls no stale artifacts or wrong scopes?
- [ ] Tested on the minimum supported runtime JDK?
- [ ] API/ABI/old binary consumer checked when required by release policy?
- [ ] Snapshot/release immutability and checksum/provenance handled?
- [ ] No secrets or sensitive debug logs published?
- [ ] CI evidence, approvals, and rollback path in place?

**Conclusion:** a Maven artifact should not be considered ready for handoff solely because producer tests pass. Have an **independent consumer project** resolve the JAR and POM by GAV from a local install or staged deploy, and verify classes/resources, transitive dependencies, API/behavior, and runtime execution. For staged releases, use a **fresh local cache** and verify the artifact's origin/checksum. This catches distribution errors that IDEs or a source Maven Reactor easily hide.

### Official references

- [Apache Maven Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/)
- [Apache Maven Install Plugin — Usage](https://maven.apache.org/plugins/maven-install-plugin/usage.html)
- [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html)
- [Apache Maven Deploy Plugin — deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven — Local Repositories](https://maven.apache.org/repositories/local.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven — Guide to Testing Staged Releases](https://maven.apache.org/guides/development/guide-testing-releases.html)
- [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)
- [Apache Commons Lang — StringUtils API](https://commons.apache.org/proper/commons-lang/apidocs/org/apache/commons/lang3/StringUtils.html)
