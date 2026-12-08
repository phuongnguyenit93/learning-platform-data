# Publishing a Library to a Sandbox Repository and Consuming It from Another Project with Maven

## 1. What Must This Comprehensive Practice Prove?

This is a **Comprehensive Practice** exercise for the **Build Tool Maven** topic. You will take on two team roles:

- **Team A** builds a Java library `calc-kit` with a public API, writes unit tests, packages it, and **publishes** the artifact to a sandbox Maven repository.
- **Team B** builds a completely independent Maven project, declares the dependency via `groupId:artifactId:version`, **downloads the artifact from the repository**, and uses the library's API in Java code.

The final test is not merely "producer prints `BUILD SUCCESS`." It must also prove that the consumer **does not accidentally use a JAR pre-installed in the producer's local repository** or a module in the same reactor.

```text
calc-kit-library (independent project)
  | Java 17 + JUnit 5
  | mvn clean verify      -> JAR, POM, sources JAR
  | mvn clean deploy      -> deploy to file:// sandbox
  v
Sandbox Maven repository (remote-style, on filesystem)
  | GAV: dev.example.training.mavenlab:calc-kit:1.0.0
  | calc-kit-1.0.0.jar
  | calc-kit-1.0.0.pom
  | calc-kit-1.0.0-sources.jar
  v
calc-kit-consumer (different Maven project)
  | declares only repository URL and GAV
  | separate local Maven repository, initially without calc-kit
  | mvn clean verify
  v
consumer: double(21)=42
```

This lesson uses **Apache Maven 3.9.x**, **JDK 17**, **Maven Deploy Plugin 3.2.0**, and **JUnit Jupiter 5.11.4**. The publish target is `file://`, not a real Maven Central/Nexus/Artifactory server. It is a repository protocol supported by Maven, giving you the same publish/resolve experience as an HTTPS repository without needing a server or tokens.

### Objectives After This Lesson

1. Distinguish `package`, `verify`, `install`, `deploy`, and `deploy-file`.
2. Understand GAVs and artifact path layout.
3. Create a library with source, 4 JUnit tests, and an attached source JAR.
4. Publish JAR + POM + attached artifacts to a sandbox repository.
5. Create an independent consumer with a standard Maven dependency, without `systemPath`.
6. Specify the read repository using `<repositories>` and a CLI property.
7. Use an isolated local repo to **prove the artifact came from the sandbox**.
8. Run consumer compile/tests/app with exact stdout.
9. Inspect `dependency:tree`, `jar tf`, checksums, and common errors.
10. Understand versioning, version upgrades, SNAPSHOT handling, CI permissions, and credential management.

## 2. Concepts: POM, JAR, Maven Repository, and Coordinates

### 2.1. GAV — The Library's Identity

A dependency is identified by three primary coordinates:

```text
groupId    = dev.example.training.mavenlab
artifactId = calc-kit
version    = 1.0.0
type       = jar
```

Full artifact representation:

```text
dev.example.training.mavenlab:calc-kit:jar:1.0.0
```

`groupId` typically describes an organization/team namespace and maps dots to folder separators. `artifactId` is the library name. `version` lets consumers pick the exact release they need rather than pulling "the latest."

### 2.2. Repository Layout

With the GAV above, the sandbox will contain at least these files:

```text
<repository-root>/
└── dev/
    └── example/
        └── training/
            └── mavenlab/
                └── calc-kit/
                    └── 1.0.0/
                        ├── calc-kit-1.0.0.jar
                        ├── calc-kit-1.0.0.pom
                        └── calc-kit-1.0.0-sources.jar
```

Maven may also generate `maven-metadata.xml` and checksum sidecar files. Do not treat having strictly three files as a requirement. What matters is that **the main artifact, POM metadata, and `sources` classifier were published at the right coordinates**.

### 2.3. Local Repository vs. Shared Repository

| Location | Example | Meaning |
| --- | --- | --- |
| Producer's local repo | `~/.m2/repository` | Dependency cache and artifacts installed on machine A |
| Sandbox repository | `file:///tmp/maven-calc-lab-repo` | Where A publishes so B can download |
| Consumer's isolated local repo | `/tmp/maven-calc-consumer-m2` | Separate cache, creating a test independent of producer |
| Maven Central/mirror | HTTPS repository | Where Maven plugins/JUnit used in the demo are fetched |

Maven treats a `file://` repository as a **remote repository in terms of resolve/deploy mechanics**, even though it is physically on the same machine. To simulate two machines without using two real machines, we use separate local repositories.

### 2.4. Why Is the JAR Alone Not Enough?

The binary JAR holds class files for the Java compiler and runtime. However, the **POM** describes GAV, packaging, dependencies, scopes, and metadata. If the producer manually copies only the JAR without deploying the POM, consumers may fail to resolve transitive dependencies or Maven may report a missing artifact descriptor.

The source JAR is an **attached** artifact with classifier `sources`, helping IDEs display sources. It does not replace the binary JAR and is not used by the Maven compiler in place of the main JAR.

## 3. Preparing Environment, Scope, and Structure

### 3.1. Checking Tools

```bash
mvn -version
java -version
```

`mvn -version` must show Maven 3.9.x running on JDK 17 or higher for this example. Java 17 supports `Math.multiplyExact` used in the library. Maven plugins/JUnit may need to download from Central or a mirror; the sandbox file repository does not replace those public repositories.

**Safety note:** Do not put real credentials in demo POMs or commands. Only run `deploy` with `-DaltDeploymentRepository` pointing to the sandbox folder. If using a corporate parent POM that defines `distributionManagement`, inspect the effective POM so you don't accidentally publish to production.

### 3.2. Two Separate Project Structures

```text
maven-publish-consume-lab/
├── calc-kit-library/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/example/mavenlab/calc/SafeMath.java
│       └── test/java/dev/example/mavenlab/calc/SafeMathTest.java
└── calc-kit-consumer/
    ├── pom.xml
    └── src/
        ├── main/java/dev/example/mavenlab/app/ConsumerMain.java
        └── test/java/dev/example/mavenlab/app/ConsumerMainTest.java
```

**There is no root aggregator POM** and no `<modules>` combining the two projects. Library and consumer have separate `pom.xml` files, and Maven must be invoked in each directory. This is critical because a multi-module reactor resolves sibling projects directly without needing a remote repository, which would fail to demonstrate artifact sharing.

## 4. Project A — Complete Library POM

Create `calc-kit-library/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example.training.mavenlab</groupId>
    <artifactId>calc-kit</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Calc Kit Training Library</name>
    <description>Java 17 utility library used in Maven repository lab</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                <version>3.14.0</version>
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
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

### 4.1. Understanding the Producer POM

- `groupId:artifactId:version` determines the repository directory.
- `packaging=jar` activates the corresponding lifecycle: compile, test, package JAR.
- `maven.compiler.release=17` sets bytecode/API level to Java 17.
- `junit-jupiter` has **test** scope only, so it does not become a runtime transitive dependency of consumers.
- `maven-surefire-plugin` runs JUnit tests named `*Test`.
- `maven-source-plugin:jar-no-fork` binds to `package` to create the **attached** `calc-kit-1.0.0-sources.jar`.
- `maven-deploy-plugin:3.2.0` handles publishing via `id::url`.
- No `distributionManagement` or tokens appear because the lab intentionally specifies the target explicitly on the CLI.

**Difference between plugin and dependency:** `maven-deploy-plugin` is a producer build plugin; it does not appear as a compile dependency in the consumer's `pom.xml`. Maven plugins operate in the lifecycle; Java application libraries are declared under `<dependencies>`.

### 4.2. Why Not Configure Maven Central Here?

Maven Central requires namespace verification, metadata, signing/publisher protocols, and dedicated publishing credentials. This exercise only needs to demonstrate Maven artifact repository mechanics, not setting up a Central account. `file://` lets you test the workflow safely without creating real GAVs on the Internet.

## 5. Project A — Java Source and Unit Tests

### 5.1. `SafeMath.java`

Create `calc-kit-library/src/main/java/dev/example/mavenlab/calc/SafeMath.java`:

```java
package dev.example.mavenlab.calc;

public final class SafeMath {

    private SafeMath() {
    }

    public static int doubleExact(int value) {
        return Math.multiplyExact(value, 2);
    }

    public static String describe(int value) {
        return "double(" + value + ")=" + doubleExact(value);
    }
}
```

The library exposes public APIs `doubleExact(int)` and `describe(int)`:
- For input `21`, `doubleExact` returns 42 and `describe` returns exactly `double(21)=42`.
- `Math.multiplyExact` throws `ArithmeticException` on integer overflow, preventing silent overflow results.
- The class has no external dependencies outside Java 17.
- A private constructor suits a utility class containing only static methods.

### 5.2. `SafeMathTest.java`

Create `calc-kit-library/src/test/java/dev/example/mavenlab/calc/SafeMathTest.java`:

```java
package dev.example.mavenlab.calc;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class SafeMathTest {

    @Test
    void doublesPositiveNumber() {
        assertEquals(42, SafeMath.doubleExact(21));
    }

    @Test
    void doublesNegativeNumber() {
        assertEquals(-6, SafeMath.doubleExact(-3));
    }

    @Test
    void describesValue() {
        assertEquals("double(21)=42", SafeMath.describe(21));
    }

    @Test
    void reportsOverflow() {
        assertThrows(
                ArithmeticException.class,
                () -> SafeMath.doubleExact(Integer.MAX_VALUE));
    }
}
```

These are **4 JUnit Jupiter unit tests**. Keep tests in `src/test/java` under the right package and named `*Test`. If the log prints `Tests run: 0`, that is not the expected outcome even if Maven prints `BUILD SUCCESS`.

### 5.3. Verify Before Publishing

From `calc-kit-library`:

```bash
mvn -B -ntp clean verify
```

This runs the build lifecycle up to `verify`, without performing `install` or `deploy`.

Expected log summary (not a verbatim console capture):

```text
Tests run: 4, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

Main artifacts in `target`:

```text
target/
├── calc-kit-1.0.0.jar
├── calc-kit-1.0.0-sources.jar
├── classes/
├── test-classes/
└── surefire-reports/
```

Additional Maven status/metadata files may appear depending on plugins.

### 5.4. Inspecting Binary and Sources JARs

```bash
jar tf target/calc-kit-1.0.0.jar
jar tf target/calc-kit-1.0.0-sources.jar
```

The binary JAR must contain:

```text
dev/example/mavenlab/calc/SafeMath.class
```

The source JAR must contain:

```text
dev/example/mavenlab/calc/SafeMath.java
```

These are **representative lines from the listings**, not the full output. If you see only `SafeMath.java` without `SafeMath.class` in the main JAR, consumers cannot compile against the API through a normal dependency.

## 6. Creating the Sandbox Maven Repository on Linux/macOS

### 6.1. Preparing the Folder

```bash
mkdir -p /tmp/maven-calc-lab-repo
```

This is a scratch folder containing no production data. Corresponding URI:

```text
file:///tmp/maven-calc-lab-repo
```

The Maven repository layout will be created under this folder. Before running, verify the path is correct and writable. **Do not use `~/.m2/repository` as the deploy target**, since that is a local cache rather than a shared repository.

### 6.2. Deploying with Maven Deploy Plugin 3.2.0

In `calc-kit-library`:

```bash
mvn -B -ntp clean deploy \
  '-DaltDeploymentRepository=training-sandbox::file:///tmp/maven-calc-lab-repo'
```

Per Apache Maven Deploy Plugin 3.x, `altDeploymentRepository` uses the format:

```text
-DaltDeploymentRepository=id::url
```

Here:
- `training-sandbox` is the **repository ID**;
- `file:///tmp/maven-calc-lab-repo` is the filesystem repository URL;
- `::` is the double-colon separator;
- do not use the Plugin 2.x format `id::layout::url`.

**Why `clean deploy` instead of only `deploy:deploy`?** `mvn clean deploy` runs compile/tests/package and the deploy phase in the Maven lifecycle, ensuring the main JAR and source JAR are built before upload. Invoking `deploy:deploy` directly does not guarantee sources were compiled and artifacts packaged.

### 6.3. Relationship Between `install` and `deploy`

In Maven 3's default lifecycle, `deploy` comes after `install`. `mvn clean deploy`:
- builds JAR/POM/sources;
- runs 4 tests;
- installs artifacts into **the producer's local repository**;
- deploys artifacts into the sandbox repository.

Hence a consumer running with the producer's local repository **does not prove** the sandbox repository works. Section 9 uses a fresh, separate local Maven repository.

### 6.4. Inspecting Files in the Sandbox

```bash
find /tmp/maven-calc-lab-repo -type f
```

Key paths:

```text
/tmp/maven-calc-lab-repo/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.jar
/tmp/maven-calc-lab-repo/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.pom
/tmp/maven-calc-lab-repo/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0-sources.jar
```

`maven-metadata.xml` and checksum sidecars may also exist. Do not require the exact file list to be identical across all Maven/Resolver transport versions; what matters is that **those 3 artifact files exist under the right GAV**.

### 6.5. Comparing Artifact Bytes

```bash
cmp target/calc-kit-1.0.0.jar \
  /tmp/maven-calc-lab-repo/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.jar
```

When both binary files are identical, `cmp` returns exit code 0 and prints nothing.

```bash
sha256sum target/calc-kit-1.0.0.jar
sha256sum /tmp/maven-calc-lab-repo/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.jar
```

If bytes match, the two SHA-256 digests match. They depend on the specific artifact; do not fabricate checksums in documentation. **A hash proves byte-level equality/integrity; it does not authenticate the publisher's identity.**

## 7. Windows PowerShell: Deploying Safely to `file://`

On Windows, pick a folder:

```powershell
New-Item -ItemType Directory -Force -Path 'C:\Temp\maven-calc-lab-repo' |
    Out-Null
```

Inside `calc-kit-library`, run:

```powershell
mvn -B -ntp clean deploy '-DaltDeploymentRepository=training-sandbox::file:///C:/Temp/maven-calc-lab-repo'
```

Filesystem path `C:\Temp\maven-calc-lab-repo` and URI `file:///C:/Temp/maven-calc-lab-repo` are two different representations. URIs use forward slashes `/`; do not write `file://C:\Temp\...`. Create the folder first and verify write permissions.

Check the result:

```powershell
Get-ChildItem -LiteralPath 'C:\Temp\maven-calc-lab-repo' -Recurse -File
Get-FileHash 'target\calc-kit-1.0.0.jar' -Algorithm SHA256
Get-FileHash 'C:\Temp\maven-calc-lab-repo\dev\example\training\mavenlab\calc-kit\1.0.0\calc-kit-1.0.0.jar' -Algorithm SHA256
```

Both JARs have matching hashes when deployment succeeded properly. In PowerShell, wrap the Maven `-D` parameter in single quotes; CMD has different quoting rules, so use double quotes in CMD. Do not copy a `file:///C:/...` URI directly to Linux without adjusting the path.

## 8. Project B — Complete Consumer POM

Create `calc-kit-consumer/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example.training.mavenlab</groupId>
    <artifactId>calc-kit-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <repositories>
        <repository>
            <id>training-sandbox</id>
            <url>${lab.repo.url}</url>
            <releases>
                <enabled>true</enabled>
            </releases>
            <snapshots>
                <enabled>false</enabled>
            </snapshots>
        </repository>
    </repositories>

    <dependencies>
        <dependency>
            <groupId>dev.example.training.mavenlab</groupId>
            <artifactId>calc-kit</artifactId>
            <version>1.0.0</version>
        </dependency>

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
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

### 8.1. How the Consumer Finds the Library

- `<repositories>` declares **where Maven downloads dependencies**. It is not used for publishing.
- `<url>${lab.repo.url}</url>` is a Maven property passed on the CLI: `-Dlab.repo.url=file:///tmp/maven-calc-lab-repo`. **Do not omit this parameter**; if unresolved, the URL is invalid for the sandbox.
- `releases=true` matches the non-SNAPSHOT `1.0.0` library release.
- Dependency `calc-kit` defaults to **compile** scope since `<scope>` is omitted.
- JUnit is **the consumer's own** test dependency; `test` scope in the producer is never propagated to the consumer as a runtime dependency.
- No `systemPath` and no copy of `SafeMath` source exist in the consumer.
- No `distributionManagement`, because the consumer **uses** the library rather than publishing it.

### 8.2. Why Is a Property URL Better Than Hard-Coding?

Linux/macOS and Windows have different file paths, yet the consumer POM stays identical. By passing `-Dlab.repo.url=...`, you can relocate the sandbox root without touching coordinates or Java sources. In production, teams usually inherit repository URLs from a parent POM or settings/mirror policies rather than CLI flags; in this exercise, an explicit property makes testing right/wrong URLs easy.

## 9. Project B — Java Code and Unit Tests

### 9.1. `ConsumerMain.java`

Create `calc-kit-consumer/src/main/java/dev/example/mavenlab/app/ConsumerMain.java`:

```java
package dev.example.mavenlab.app;

import dev.example.mavenlab.calc.SafeMath;

public final class ConsumerMain {

    private ConsumerMain() {
    }

    public static String report(int value) {
        return "consumer: " + SafeMath.describe(value);
    }

    public static void main(String[] args) {
        System.out.println(report(21));
    }
}
```

Importing `SafeMath` succeeds only when `calc-kit:1.0.0` is on Maven's compile classpath. The consumer **never sees the original `SafeMath.java` file**; it compiles against the public class in the binary JAR.

With the right library, exact stdout is:

```text
consumer: double(21)=42
```

### 9.2. `ConsumerMainTest.java`

Create `calc-kit-consumer/src/test/java/dev/example/mavenlab/app/ConsumerMainTest.java`:

```java
package dev.example.mavenlab.app;

import dev.example.mavenlab.calc.SafeMath;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class ConsumerMainTest {

    @Test
    void usesPublishedApi() {
        assertEquals(
                "consumer: double(21)=42",
                ConsumerMain.report(21));
    }

    @Test
    void supportsNegativeInput() {
        assertEquals(
                "consumer: double(-3)=-6",
                ConsumerMain.report(-3));
    }

    @Test
    void checksOverflowContract() {
        assertThrows(
                ArithmeticException.class,
                () -> SafeMath.doubleExact(Integer.MAX_VALUE));
    }
}
```

There are **3 tests**. The first checks the producer's public API called from the consumer; the second checks negative input; the third checks the overflow contract. None use source copies or file paths from the producer library. If the consumer accidentally resolves a version with a different API, compile/tests help detect it.

## 10. The Consumer Must Use an Isolated Local Maven Repository

### 10.1. The Trap of `mvn install`

Because the producer ran `mvn clean deploy`, the Maven 3 lifecycle also passed through `install`. Thus `calc-kit:1.0.0` already exists at:

```text
~/.m2/repository/dev/example/training/mavenlab/calc-kit/1.0.0/
```

If you immediately run the consumer with the default local repo, Maven can pick up this JAR **without querying the sandbox**. A passing consumer build then proves resolution from the local cache, **not that publishing to the shared repository worked**.

**Solution:** pass a fresh, separate local repository to the consumer using `-Dmaven.repo.local`. It may need to re-download Maven plugins and JUnit from Central/mirror; that is expected behavior.

### 10.2. Linux/macOS — Running the Consumer

From `calc-kit-consumer`, after the producer deploy succeeds:

```bash
mvn -B -ntp \
  '-Dmaven.repo.local=/tmp/maven-calc-consumer-m2' \
  '-Dlab.repo.url=file:///tmp/maven-calc-lab-repo' \
  clean verify
```

For a truly clean first run, `/tmp/maven-calc-consumer-m2` must **not yet contain `calc-kit:1.0.0`**. If you have run the exercise before, use a fresh folder name; do not wipe `~/.m2`. Maven will:
1. Read the consumer POM.
2. Substitute `${lab.repo.url}` with `file:///tmp/maven-calc-lab-repo`.
3. Resolve GAV `dev.example.training.mavenlab:calc-kit:1.0.0`.
4. Fetch JAR/POM from the sandbox into the consumer's local cache.
5. Download any uncached Maven plugins/JUnit from Central/mirror.
6. Compile the consumer and run 3 unit tests.

Expected log summary:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is a summary; the real log will show download lines and plugin executions.

### 10.3. Inspecting the Consumer's Local Repository

```bash
find /tmp/maven-calc-consumer-m2/dev/example/training/mavenlab/calc-kit -type f
```

Check at least:

```text
/tmp/maven-calc-consumer-m2/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.jar
/tmp/maven-calc-consumer-m2/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.pom
```

The source JAR **does not necessarily download automatically**: Maven compile/test needs the binary JAR, not the source JAR. IDEs or `resolve-sources` goals request sources separately.

### 10.4. Running the Consumer from the Downloaded Binary JAR

```bash
java -cp \
  'target/classes:/tmp/maven-calc-consumer-m2/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.jar' \
  dev.example.mavenlab.app.ConsumerMain
```

Exact stdout:

```text
consumer: double(21)=42
```

`target/classes` holds `ConsumerMain`; the second path is **the artifact downloaded into the consumer's dedicated local cache**. Do not pass `calc-kit-library/target/calc-kit-1.0.0.jar` on the classpath, as that bypasses the Maven repository.

**Why not `java -jar`?** The consumer POM does not declare `Main-Class` in its manifest, nor does the default JAR bundle dependencies. `java -cp` specifies the exact runtime classpath needed. In real projects you could use Maven Exec Plugin or separate application packaging, which is unnecessary to complete this publish/consume test.

### 10.5. Windows PowerShell — Consumer

Inside `calc-kit-consumer`:

```powershell
mvn -B -ntp '-Dmaven.repo.local=C:\Temp\maven-calc-consumer-m2' '-Dlab.repo.url=file:///C:/Temp/maven-calc-lab-repo' clean verify
```

Inspect repository:

```powershell
Get-ChildItem -LiteralPath 'C:\Temp\maven-calc-consumer-m2\dev\example\training\mavenlab\calc-kit\1.0.0' -File
```

Run Java with Windows classpath separator `;`:

```powershell
java -cp 'target\classes;C:\Temp\maven-calc-consumer-m2\dev\example\training\mavenlab\calc-kit\1.0.0\calc-kit-1.0.0.jar' dev.example.mavenlab.app.ConsumerMain
```

Stdout matches Linux: `consumer: double(21)=42`. If you lack permission to create `C:\Temp`, use an authorized folder under `$env:TEMP` and update both the producer sandbox URL and the consumer local repo path consistently. Do not copy Windows paths verbatim onto macOS.

## 11. Inspecting `dependency:tree` and Artifact Contents

### 11.1. Consumer's Dependency Graph

In the consumer, with a pinned plugin version:

```bash
mvn -B -ntp \
  '-Dmaven.repo.local=/tmp/maven-calc-consumer-m2' \
  '-Dlab.repo.url=file:///tmp/maven-calc-lab-repo' \
  org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
```

Expected direct relation lines:

```text
[INFO] dev.example.training.mavenlab:calc-kit-consumer:jar:1.0.0
[INFO] +- dev.example.training.mavenlab:calc-kit:jar:1.0.0:compile
```

This is a **Maven log fragment**, not the entire log. JUnit test dependencies and their transitive artifacts also appear. The version/type/scope of `calc-kit` must match the consumer POM.

### 11.2. Inspecting the JAR in Consumer's Local Cache

```bash
jar tf /tmp/maven-calc-consumer-m2/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.jar
```

You must find:

```text
dev/example/mavenlab/calc/SafeMath.class
```

If the file exists yet the class is absent, either the producer packaged the wrong artifact or the consumer downloaded a different build under the same coordinates.

### 11.3. Comparing SHA-256 Between Sandbox and Consumer

```bash
sha256sum /tmp/maven-calc-lab-repo/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.jar
sha256sum /tmp/maven-calc-consumer-m2/dev/example/training/mavenlab/calc-kit/1.0.0/calc-kit-1.0.0.jar
```

Hashes match when byte contents match; do not rely solely on matching filenames. SHA-256 verifies **file integrity**, though it does not prove the publisher's identity is trustworthy or that the artifact is free of malware.

On PowerShell:

```powershell
Get-FileHash 'C:\Temp\maven-calc-lab-repo\dev\example\training\mavenlab\calc-kit\1.0.0\calc-kit-1.0.0.jar' -Algorithm SHA256
Get-FileHash 'C:\Temp\maven-calc-consumer-m2\dev\example\training\mavenlab\calc-kit\1.0.0\calc-kit-1.0.0.jar' -Algorithm SHA256
```

### 11.4. Why Not Hard-Code an Exact File Count in the Repository?

Maven Deploy Plugin and Resolver may create checksums, metadata, and local tracking files. SNAPSHOTs also produce timestamped versions and `maven-metadata.xml`. What matters is that the right artifacts/paths exist and the consumer actually compiles and passes tests. Never treat "must have strictly 3 files" as a QA rule.

## 12. Negative Test: Simulating a Wrong URL and a Fresh Local Cache

To confirm the consumer truly depends on the sandbox URL, use a **different fresh** local Maven cache and a URL lacking the library:

```bash
mvn -B -ntp \
  '-Dmaven.repo.local=/tmp/maven-calc-consumer-negative' \
  '-Dlab.repo.url=file:///tmp/maven-calc-lab-repo-missing' \
  clean verify
```

**This is an intentional failure experiment, not a passing command.** Since the sample GAV is not published in another repository and the cache is brand new, Maven is expected to fail resolving `calc-kit:1.0.0`. Maven may still download public plugins/JUnit beforehand; this failure must not be interpreted as "Java source is broken."

If the command with the wrong URL still PASSES, check:
- Was the new repo truly empty of `calc-kit`?
- Does an organization mirror or alternate repository host the same GAV?
- Was the consumer executed from the right directory/POM?
- Is there any `systemPath`, IDE-added library, or auxiliary reactor module?
- Does `settings.xml` or a parent POM declare another repository?

**Never delete or alter a production repository to perform a negative test.** Use a fresh GAV and a fresh local cache sandbox.

## 13. `distributionManagement` vs. `repositories` vs. `settings.xml`

### 13.1. `distributionManagement` Is for Publishing

In a real project with a repository manager, the producer may declare:

```xml
<distributionManagement>
    <repository>
        <id>team-releases</id>
        <url>https://repository.example.invalid/releases</url>
    </repository>
    <snapshotRepository>
        <id>team-snapshots</id>
        <url>https://repository.example.invalid/snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

**This is an illustrative fragment, not the lab POM file, and `example.invalid` is non-functional.** `mvn deploy` uses `distributionManagement` to pick the destination unless an alternate deployment target overrides it.

### 13.2. `repositories` Is for Dependency Downloads

Consumers use:

```xml
<repositories>
    <repository>
        <id>team-releases</id>
        <url>https://repository.example.invalid/releases</url>
    </repository>
</repositories>
```

`<repositories>` grants no upload rights. It only tells Maven where to **resolve** artifacts when absent from local cache.

**Remember:** producer `distributionManagement` is not automatically inherited or transferred into consumer POMs. Consumers must configure read access via POM/parent/settings/mirror or use an accessible public repository.

### 13.3. Credentials in `settings.xml`

For a protected HTTPS registry:

```xml
<settings>
    <servers>
        <server>
            <id>team-releases</id>
            <username>${env.REPO_USER}</username>
            <password>${env.REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
```

This is an **illustrative `settings.xml`**; never commit it to a public source repository. `server/id` must match the repository ID used when Maven deploys, and credentials are supplied via a CI secret manager or user settings.

In a `file://` sandbox, no server credentials are needed: OS filesystem permissions govern read/write access. If Maven reports 401/403 on a real HTTPS registry, inspect server ID, permissions/ACL, and token scopes; never use production tokens to test unreviewed PRs.

### 13.4. `altDeploymentRepository` Can Override the Destination

```text
-DaltDeploymentRepository=training-sandbox::file:///tmp/maven-calc-lab-repo
```

The `id::url` syntax applies to Maven Deploy Plugin 3.x. Older Plugin 2.x used `id::layout::url`; copying the wrong format fails deployment. When real server credentials exist, never bind a repository ID carrying a production token to an arbitrary URL: some plugin versions guard against credential reuse, yet policy/CLI review remains mandatory.

## 14. `package`, `verify`, `install`, `deploy`, and `deploy-file`

| Maven command | Behavior | Repository side effect |
| --- | --- | --- |
| `mvn clean package` | Compile/test/package JAR | Does not install/deploy |
| `mvn clean verify` | Package then run verify goals | Does not install/deploy |
| `mvn clean install` | Verify + install artifacts | Writes to local Maven repository |
| `mvn clean deploy` | Lifecycle through deploy | Writes to configured remote repository; in Maven 3 also passes through install |
| `mvn deploy:deploy-file` | Uploads an existing artifact file | Does not ensure project compile/tests ran |

### 14.1. `deploy:deploy-file` for Pre-Built Artifacts

Syntax-only example:

```bash
mvn org.apache.maven.plugins:maven-deploy-plugin:3.2.0:deploy-file \
  '-Dfile=/absolute/path/to/third-party.jar' \
  '-DpomFile=/absolute/path/to/third-party.pom' \
  '-DrepositoryId=training-sandbox' \
  '-Durl=file:///tmp/maven-calc-lab-repo'
```

**Cannot be run verbatim** because `/absolute/path/to/third-party.*` are illustrative placeholders. This goal is useful when a third party provides a JAR/POM without a Maven source project. Our `calc-kit-library` project has a full POM and attached sources, so **`mvn clean deploy`** is the proper choice.

### 14.2. `install` Is Not Cross-Machine Publishing

A developer who runs `mvn install` and immediately builds the consumer on the same machine can mistakenly believe publishing succeeded. In fact, the artifact exists only in that developer's local repository. Another machine using a fresh local repo cannot find it without a remote repository. The isolated local repo step is the **critical proof**.

## 15. Versioning: Release vs. SNAPSHOT

### 15.1. Release Version `1.0.0`

`1.0.0` is a concrete release. In production, release artifacts are normally treated as immutable so two developers using the same GAV never receive different bytes.

A `file://` sandbox lacks repository manager protections such as ACLs, staging, and immutable deployment enforcement. Do not cite filesystem overwrite ability in the sandbox to justify overwriting release artifacts in production.

### 15.2. Upgrading to `1.0.1`

An experiment:
1. Change library POM version to `1.0.1`.
2. Keep `SafeMath.doubleExact`/`describe` compatible, or add a new method.
3. Run `verify` and deploy to the sandbox again.
4. The original consumer still pins `1.0.0`, so it keeps resolving the old binary.
5. Update the consumer dependency version to `1.0.1` and build with a separate local repo.
6. Run `dependency:tree` to confirm Maven actually picks `1.0.1`.

**Lesson:** Having a newer version in a repository **does not mean** Maven automatically switches to it when the POM pins `1.0.0`. GAVs are intentional inputs for reproducible builds.

### 15.3. SNAPSHOT

If version is `1.0.1-SNAPSHOT`:
- Published under snapshot policy, with timestamped artifacts and metadata.
- Consumer repository must enable `<snapshots><enabled>true</enabled></snapshots>`.
- `mvn -U` forces checking snapshot updates; **it is not a mechanism to re-download already-cached release JARs**.
- Never treat SNAPSHOTs as immutable releases.
- With real repository managers, separate release/snapshot repositories and ACLs.

### 15.4. Classifiers and Attached Artifacts

`calc-kit-1.0.0-sources.jar` has classifier `sources`. A default Maven binary dependency omits classifiers, fetching `calc-kit-1.0.0.jar`. When source files are wanted, IDEs or Maven Dependency Plugin fetch the `sources` artifact separately; it never replaces the runtime JAR.

For public libraries, Javadoc JARs and digital signatures may also be required by registries. Do not confuse `SHA-256` or `sources.jar` with GPG signatures/provenance.

## 16. CI/CD and Publishing Permissions

### 16.1. PR Pipeline Should Only Build/Test

Pull requests from forks or unreviewed branches can modify `pom.xml` and Maven plugin executions, meaning `mvn verify` executes PR code. **Never grant publish secrets to PR jobs.**

Illustrative GitHub Actions workflow inside the `calc-kit-library` repository:

```yaml
name: Verify library PR

on:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
      - run: mvn -B -ntp clean verify
```

The workflow above **does not publish** and configures no registry credentials. In production, pin actions to reviewed commit SHAs, enforce branch protections/required checks, and never run untrusted PR jobs on self-hosted runners with production access.

### 16.2. Trusted Release Pipeline

When releasing:
1. Check out a protected, reviewed branch/tag.
2. Verify POM version/GAV, active profiles, and dependency graph.
3. Run tests/security checks in an appropriate environment.
4. Only the publish job receives write credentials for the target registry.
5. Deploy and record artifact inventory/signatures/checksums.
6. On partial upload failure, inspect registry state before retrying.
7. Never pass `-DskipTests` for speed without an equivalent verified test artifact.

In practice, Nexus, Artifactory, GitHub Packages, or Maven Central have their own protocols; do not assume a `file://` demo proves staging, ACLs, signing, or trusted publishing are all configured.

### 16.3. Side Effects and Partial Publication

Deploy Plugin's `deployAtEnd=true` delays uploads across a reactor, yet **does not create an atomic transaction**. If a batch of multiple artifacts fails mid-upload, some files may already be published. Release CI must therefore check artifact inventory, repository policies, retry strategies, rollback/promotion, and deletion permissions. A single-module sandbox does not expose all risks of multi-module production releases.

## 17. Common Troubleshooting

| Symptom | Possible cause | Check and fix |
| --- | --- | --- |
| `mvn -version` shows JDK 11 | Wrong `JAVA_HOME`/Toolchain | Use Java 17+ per POM |
| Producer fails to compile | Wrong package/path or Java source | Check `SafeMath.java` and class |
| Library `Tests run 0` | Surefire/JUnit didn't discover | Check `SafeMathTest` name, JUnit engine |
| No binary JAR | Wrong `package`/plugin/packaging | `mvn clean verify`, inspect `target` |
| No sources JAR | Source Plugin not bound | Check `jar-no-fork` in executions |
| `mvn deploy` missing repo | No destination specified | Pass `-DaltDeploymentRepository=id::url` |
| Alternative repo format error | Used old `id::layout::url` | Plugin 3.x uses `id::url` |
| Sandbox folder empty | Deploy failed or wrong URI | Check `file://` path and logs |
| Windows file URI fails | URL has backslashes or wrong drive | Use `file:///C:/...` with right drive |
| Maven reports permission denied | Folder not writable | Check OS file permissions |
| Repo has POM but lacks JAR | Project artifact not packaged | Check main `target/*.jar` |
| Consumer reports artifact not found | Wrong URL, version, or groupId | Compare POM and sandbox layout |
| Consumer still PASSES with wrong URL | Artifact already cached in local repo | Use a fresh consumer local repo |
| Consumer POM URL unresolved | Forgot `-Dlab.repo.url` | Add CLI property |
| Consumer fails downloading JUnit | Cold isolated repo and network/mirror issue | Check Central/mirror; don't pass `-o` first time |
| Java import `SafeMath` fails | Wrong dependency GAV / unresolved | `dependency:tree`, repository URL |
| Java runtime `ClassNotFound` | `java -cp` missing `calc-kit` binary | Add JAR downloaded into consumer cache |
| `java -jar` reports no main manifest | POM does not build an executable JAR | Use `java -cp` as instructed |
| JAR exists yet lacks class | Wrong artifact or broken packaging | `jar tf` and checksum |
| Source JAR not downloaded locally | Maven compile doesn't need sources | IDE/`resolve-sources` when desired |
| Unexpected dependency version | `dependencyManagement`/GAV mismatch | Inspect `dependency:tree` |
| SNAPSHOT does not resolve | Repository snapshots policy disabled | Enable proper snapshot repo |
| Release overwrite rejected | Registry immutability policy | Bump to new version; don't force overwrite |
| HTTP 401/403 on HTTPS | Wrong credentials/server ID/ACL | `settings.xml`, secret manager |
| HTTP 409 | GAV already exists or conflict | Inspect remote state, avoid blind retries |
| Maven mirror bypasses sandbox | `settings.xml` mirror pattern | Inspect effective settings/resolver logs |
| Maven offline fails on fresh cache | Plugins/JUnit missing | Resolve dependencies online first |
| Sandbox SHA-256 differs from producer | Different artifact bytes | Verify exact version/build files |
| CI PR job has deploy token | Broken trust boundary | Separate PR verify and protected publish |
| Deploy reports success yet consumer sees wrong API | Unexpected binary or runtime classpath | JAR listing/tests/`dependency:tree` |
| Consumer works only on producer's machine | Relied on local `install` | Test with fresh isolated local Maven cache |

### 17.1. Runbook When Consumer Fails

1. Confirm producer GAV is `dev.example.training.mavenlab:calc-kit:1.0.0`.
2. Confirm Maven 3.9.x/JDK 17 and producer's 4 tests PASS.
3. Confirm outputs `calc-kit-1.0.0.jar` and sources JAR.
4. Confirm `mvn clean deploy` ran with the **correct sandbox file URL**.
5. Verify `calc-kit-1.0.0.pom` and main JAR exist in repository layout.
6. Verify `lab.repo.url` passed to the consumer.
7. Run the consumer with a local Maven repo **not yet containing** the artifact GAV.
8. Inspect any Maven Resolver error (missing POM/JAR, mirror, offline, permissions).
9. Run `dependency:tree` and `jar tf` on the local consumer cache.
10. Verify 3 tests PASS and app prints `consumer: double(21)=42`.
11. If file bytes differ, compare SHA-256 across producer, sandbox, and consumer.
12. Record end-to-end PASS only once producer, sandbox, and consumer all verify cleanly.

**Avoid bad shortcuts:** never copy JARs directly into `.m2/repository`, never set `systemPath` pointing to producer `target`, never delete the global Maven cache, and never grant production tokens to work around sandbox errors.

## 18. Acceptance Checklist

### Producer and Sandbox

- [ ] Java 17 library source has exact package and API.
- [ ] Producer POM has exact GAV and version `1.0.0`.
- [ ] Maven Compiler/Surefire/Source/Deploy plugins pinned.
- [ ] `mvn clean verify` runs 4 JUnit tests and PASSES.
- [ ] `target/calc-kit-1.0.0.jar` contains `SafeMath.class`.
- [ ] `target/calc-kit-1.0.0-sources.jar` contains `SafeMath.java`.
- [ ] `mvn clean deploy` explicitly targets `training-sandbox::file:///...`.
- [ ] Sandbox holds JAR, POM, and source JAR at exact repository path.
- [ ] No real credentials or production `distributionManagement` in the lab.
- [ ] SHA-256 of producer JAR and sandbox JAR match.

### Consumer

- [ ] Consumer is an independent Maven project outside the same reactor.
- [ ] POM declares exact dependency GAV with no `systemPath`.
- [ ] `<repositories>` defines `training-sandbox` with property URL.
- [ ] CLI passes `-Dlab.repo.url` and a local cache distinct from producer's.
- [ ] Consumer cache initially lacks `calc-kit:1.0.0`.
- [ ] Consumer resolves JAR/POM from sandbox and 3 unit tests PASS.
- [ ] `dependency:tree` confirms `calc-kit:jar:1.0.0:compile`.
- [ ] `jar tf` on the downloaded JAR shows `SafeMath.class`.
- [ ] `java -cp` uses the **JAR inside the consumer local repo**, not producer `target`.
- [ ] Stdout is `consumer: double(21)=42`.
- [ ] Negative test with wrong URL analyzed accounting for fresh cache/mirror effects.

### When Applying to Real Projects

- [ ] Release versions are immutable per repository policy.
- [ ] Read/write permissions, staging, retention, and credential scopes enforced.
- [ ] Credentials stored in settings/CI secrets, never in POMs.
- [ ] CI PRs only verify, holding no publish secrets.
- [ ] Only protected releases deploy after passing tests/quality gates.
- [ ] Source/Javadoc/signing/SBOM/provenance follow registry requirements.
- [ ] Artifact inventory and checksums verified post-publish.
- [ ] Runbook exists for timeouts, partial uploads, or HTTP 409.

## 19. Self-Check Questions

**1.** Why does `mvn install` not prove a library is published for other teams? Because it writes only to the local Maven repository.

**2.** What is the purpose of `mvn deploy` in this lesson? Uploading artifacts to the `file://` sandbox repository.

**3.** What is the GAV here? `dev.example.training.mavenlab:calc-kit:1.0.0`.

**4.** How is an artifact's repository path derived? From `groupId` path, `artifactId`, `version`, and artifact filename.

**5.** Why is the POM needed alongside the JAR? The POM holds coordinates, dependencies/scopes, and resolution metadata.

**6.** Why is the source JAR useful? For IDEs/tooling to view source code; it is not a binary classpath artifact.

**7.** What is the Deploy Plugin 3.x `altDeploymentRepository` format? `id::url`.

**8.** Does the consumer use `<repositories>` or `distributionManagement` to download? `<repositories>` or corresponding repository/mirror configuration.

**9.** What does the producer use `distributionManagement` for? Declaring the default publish destination.

**10.** Why must the consumer use a separate local Maven repo? To avoid picking up the producer's `install`ed copy and prove the remote sandbox is used.

**11.** What is the consumer program's stdout? `consumer: double(21)=42`.

**12.** How many unit tests does the producer run? **4**.

**13.** How many unit tests does the consumer run? **3**.

**14.** Does the producer's `test`-scope `junit-jupiter` become a runtime dependency of the consumer? No.

**15.** After bumping the producer version to `1.0.1`, does a consumer still declaring `1.0.0` pick up the new version automatically? No.

**16.** How do SNAPSHOTs differ from releases? They use separate update/metadata mechanics and must not be assumed immutable.

**17.** Does `mvn -U` force re-downloading all release JARs? No.

**18.** If a consumer only has the source JAR, does the compiler get binary classes? No; it needs the main binary artifact JAR.

**19.** Why is `java -jar` not supported out of the box on the consumer? `Main-Class` and dependency bundling were not configured.

**20.** What do matching SHA-256 digests prove? Matching bytes, not publisher authentication.

**21.** Why might a negative test with a wrong URL still PASS? Another mirror or an existing local cache already has the GAV.

**22.** Should `-o` be used on a completely fresh local repo? No, if JUnit/plugins are not yet cached.

**23.** Is publishing directly to Maven Central necessary for this exercise? No; a `file://` sandbox suffices to learn the mechanics.

**24.** On HTTP 409 because a release already exists, what should you do? Inspect the registry and increment the version if needed; do not blindly overwrite.

**25.** Why does producer code use `Math.multiplyExact`? So overflow has deterministic behavior to test the library API from the consumer.

**26.** What does `dependency:tree` on the consumer show? The actual artifact version and scope Maven uses.

**27.** When `SafeMath.class` is missing from the JAR in the consumer cache, what should you inspect? Artifact GAV, `jar tf` listing, and publish output.

**28.** Why must a PR workflow never hold upload tokens? PRs can alter POMs/plugins, executing untrusted code.

## 20. Conclusion

This **Comprehensive Practice** exercise demonstrates the complete cycle **build library → test → package → publish JAR/POM to a Maven repository → consume from an independent Maven project**. Most crucially, verifying with a **fresh consumer local cache** matters because `mvn deploy` puts the library into the producer's local repository, which can mask a broken sandbox repository configuration.

Only when the producer's 4 tests PASS, the sandbox contains binary JAR/POM/sources, the consumer uses exact GAV and repository URL, 3 consumer tests PASS, and the application prints **`consumer: double(21)=42`** do you have complete end-to-end evidence. From there you can move from a `file://` sandbox to a real repository manager with source trust, CI release protection, credentials, immutability, and artifact provenance per policy.

### Official Documentation

- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html)
- [Apache Maven Deploy Plugin — deploy:deploy, altDeploymentRepository](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html)
- [Apache Maven Deploy Plugin — deploy:deploy-file](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-file-mojo.html)
- [Apache Maven — Deployment Transports](https://maven.apache.org/guides/mini/guide-deployment-transports.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Source Plugin — source:jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html)
- [Apache Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
