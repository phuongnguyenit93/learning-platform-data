# Multi-Module Exercise: Verifying a Parent POM or BOM with Independent Consumer Projects

## 1. Practice Objectives

In this exercise, you build a multi-module Maven reactor, deploy the POMs/JARs to a directory-based Maven repository on your machine, and then create two consumer projects outside the reactor:

- The first consumer declares a deployed **parent POM** and inherits properties, dependency management, and plugin management.
- The second consumer **imports the deployed BOM** via `dependencyManagement`, then declares dependencies without specifying versions.

Both consumers use separate local repositories and a file-based repository configured in `settings.xml`. The parent consumer declares `<relativePath/>` so Maven does not accidentally read a POM from the directory tree. This approach proves the consumer fetches the POM by Maven coordinates from the repository, instead of accidentally succeeding due to a parent file sitting next to the project.

You will practice on Maven first. At the end of the lesson is an extension verifying the BOM with Gradle.

Expected results:

1. The producer reactor builds and deploys all modules successfully.
2. The practice repository contains the parent POM, BOM POM, and JARs.
3. The parent consumer builds independently and receives configuration from the deployed parent.
4. The BOM consumer builds independently and resolves the exact versions of dependencies declared without versions.
5. `help:effective-pom` and `dependency:tree` show versions/configurations come from the exact published POMs.
6. You can explain the differences between aggregation, parent inheritance, and BOM import.

**Safe scope:** this hands-on exercise uses a dummy groupId `io.acme.training` and a local file-based repository. Do not publish these example coordinates to Maven Central. When moving to Central Publisher Portal, use only a namespace you own and a release version never previously published.

## 2. Understanding the Three Roles Before Building the Project

A parent POM, an aggregator POM, and a BOM all commonly have `<packaging>pom</packaging>`, yet they solve different problems.

| Component | How It Is Used | What Consumers Receive |
| --- | --- | --- |
| Aggregator POM | Declares `<modules>` so Maven builds multiple modules in the same reactor | Does not automatically make external consumers child modules |
| Parent POM | Consumers declare `<parent>` to inherit properties, dependency management, plugin management, and configurations merged by Maven | Inherited configurations and metadata |
| BOM | Consumers import the POM via a dependency with `type=pom`, `scope=import` in `dependencyManagement` | Managed dependency version constraints; does not inherit plugin configurations or properties like a parent |

One POM can act as both aggregator and parent simultaneously. In this exercise's example, `platform-parent` performs both roles: managing the producer reactor and providing configuration for `audit-api`/`audit-core`. External consumers inherit it only when they declare `<parent>`.

The BOM in this exercise is an independent module that does not inherit `platform-parent`. This allows the BOM to be imported without forcing consumers to inherit a build parent. The BOM only manages versions of dependencies listed in `dependencyManagement`.

An important point: the `audit-core` POM still references `platform-parent`. When a consumer downloads `audit-core`, Maven must resolve that parent POM to build the dependency's model. Therefore, the parent POM must also exist in the repository and consumers must have access to it.

Maven documentation explains [project inheritance](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html), [POM dependency management](https://maven.apache.org/pom.html), and [BOM import](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) separately.

## 3. Directory Structure of the Hands-On Exercise

Create a working directory, for example `maven-parent-bom-lab`, with the structure:

```text
maven-parent-bom-lab/
├── pom.xml
├── platform-bom/
│   └── pom.xml
├── audit-api/
│   ├── pom.xml
│   └── src/main/java/io/acme/training/api/ReportFormatter.java
├── audit-core/
│   ├── pom.xml
│   └── src/main/java/io/acme/training/core/DefaultReportService.java
├── consumer-parent/
│   ├── pom.xml
│   └── src/main/java/io/acme/consumer/ParentConsumer.java
├── consumer-bom/
│   ├── pom.xml
│   └── src/main/java/io/acme/consumer/BomConsumer.java
└── target/
    ├── staging-repo/
    ├── consumer-settings.xml
    ├── consumer-parent-m2/
    └── consumer-bom-m2/
```

The producer reactor consists of four projects:

- `platform-parent`: aggregator and parent POM.
- `platform-bom`: independent BOM managing library versions.
- `audit-api`: JAR containing the interface.
- `audit-core`: JAR implementing the interface and using SLF4J.

The two consumers are placed outside the `<modules>` list. They are independent projects not built by the Maven reactor alongside the producer.

## 4. Creating the Parent and Aggregator POM

Create `pom.xml` in the root directory:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>io.acme.training</groupId>
  <artifactId>platform-parent</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>
  <name>ACME Training Platform Parent</name>
  <description>Parent POM and reactor aggregator for the training libraries</description>
  <modules>
    <module>platform-bom</module>
    <module>audit-api</module>
    <module>audit-core</module>
  </modules>
  <properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>audit-api</artifactId>
        <version>1.0.0</version>
      </dependency>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>audit-core</artifactId>
        <version>1.0.0</version>
      </dependency>
      <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <build>
    <pluginManagement>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-compiler-plugin</artifactId>
          <version>3.13.0</version>
          <configuration><release>17</release></configuration>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-surefire-plugin</artifactId>
          <version>3.5.2</version>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-deploy-plugin</artifactId>
          <version>3.1.3</version>
        </plugin>
      </plugins>
    </pluginManagement>
  </build>
</project>
```

Points to observe:

- `packaging=pom` indicates this artifact is a POM, not a JAR.
- `<modules>` only controls the producer reactor.
- `maven.compiler.release` and the compiler plugin are declared in the parent for child modules to inherit.
- `dependencyManagement` manages versions without automatically adding dependencies to the classpath. Child modules must still declare the dependencies they actually use.
- `pluginManagement` manages plugin versions/configurations. It does not mean arbitrary plugins are added to a consumer's build.

Version `1.0.0` is fixed so the hands-on exercise is easy to follow. In a real project, establish rules for synchronizing parent, BOM, and module versions, and inspect the effective POM before releasing.

## 5. Creating the Standalone BOM

Create `platform-bom/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>io.acme.training</groupId>
  <artifactId>platform-bom</artifactId>
  <version>1.0.0</version>
  <packaging>pom</packaging>
  <name>ACME Training Platform BOM</name>
  <description>Dependency versions for the ACME training libraries</description>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>audit-api</artifactId>
        <version>1.0.0</version>
      </dependency>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>audit-core</artifactId>
        <version>1.0.0</version>
      </dependency>
      <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-deploy-plugin</artifactId>
        <version>3.1.3</version>
      </plugin>
    </plugins>
  </build>
</project>
```

This BOM has no `<parent>`. It self-declares the versions to manage. When a consumer imports the BOM, those versions become part of the consumer's dependency management.

The BOM does not automatically add `audit-api`, `audit-core`, or `slf4j-api` to the dependency graph. Consumers must declare the dependencies they need in `<dependencies>`.

Because the BOM does not inherit `platform-parent`, it also does not receive plugin management from the parent. This exercise pins Maven Deploy Plugin 3.1.3 directly in the BOM so the `altDeploymentRepository=id::url` syntax works identically across every module, including the standalone POM.

## 6. Creating the API Module

Create `audit-api/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>io.acme.training</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
  </parent>
  <artifactId>audit-api</artifactId>
  <name>ACME Audit API</name>
</project>
```

Create `audit-api/src/main/java/io/acme/training/api/ReportFormatter.java`:

```java
package io.acme.training.api;

@FunctionalInterface
public interface ReportFormatter {
    String format(String message);
}
```

This module does not declare its own version because the version is inherited from the parent. It also does not declare the compiler plugin; Java 17 configuration comes from the parent POM.

## 7. Creating the Core Module

Create `audit-core/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>io.acme.training</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
  </parent>
  <artifactId>audit-core</artifactId>
  <name>ACME Audit Core</name>
  <dependencies>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-api</artifactId>
    </dependency>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
    </dependency>
  </dependencies>
</project>
```

There is no version on the two dependencies because the parent's `dependencyManagement` manages them. If you remove the parent or remove dependency management, Maven will require versions or report a model error depending on the case.

Create `audit-core/src/main/java/io/acme/training/core/DefaultReportService.java`:

```java
package io.acme.training.core;

import io.acme.training.api.ReportFormatter;
import java.util.Objects;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class DefaultReportService {
    private static final Logger LOG =
            LoggerFactory.getLogger(DefaultReportService.class);
    private final ReportFormatter formatter;

    public DefaultReportService(ReportFormatter formatter) {
        this.formatter = Objects.requireNonNull(formatter);
    }

    public String generate(String message) {
        LOG.debug("Generating an audit report");
        return formatter.format(message);
    }
}
```

`audit-core` depends on `audit-api` and `slf4j-api`. The parent manages versions, while the module declares the exact libraries it needs.

## 8. Building the Reactor and Deploying to a File-Based Repository

A file-based repository simulates a remote Maven repository. This helps verify layout, parent POM, BOM, and dependency resolution without creating a public release or needing Maven Central credentials.

From the producer root directory, confirm Maven and JDK:

```powershell
mvn -version
```

Build and deploy the entire reactor into `target/staging-repo`:

```powershell
$stagePath = Join-Path (Get-Location).Path "target\staging-repo"
$stageUri = ([System.Uri]$stagePath).AbsoluteUri
mvn -B clean deploy -DdeployAtEnd=true "-DaltDeploymentRepository=practice-stage::$stageUri"
```

The command uses Maven Deploy Plugin 3.1.3 pinned in the parent. With this plugin, `altDeploymentRepository` uses the `id::url` format. The `file:` URI points to the local staging directory. `deployAtEnd=true` defers the deploy step until the end of the reactor to avoid partially writing modules to the repository if another module's build fails.

After the command succeeds, the repository should have paths similar to:

```text
target/staging-repo/
└── io/acme/training/
    ├── platform-parent/1.0.0/platform-parent-1.0.0.pom
    ├── platform-bom/1.0.0/platform-bom-1.0.0.pom
    ├── audit-api/1.0.0/
    │   ├── audit-api-1.0.0.pom
    │   └── audit-api-1.0.0.jar
    └── audit-core/1.0.0/
        ├── audit-core-1.0.0.pom
        └── audit-core-1.0.0.jar
```

The repository may also contain `maven-metadata.xml` and checksum files. Filenames must follow Maven repository layout: groupId has dots replaced with forward slashes, followed by artifactId, version, and artifact filename.

If deploy fails:

1. Read the first error in the reactor, not just the summary error at the end.
2. Check which module failed to build or deploy.
3. Confirm `altDeploymentRepository` has `practice-stage::file:` and a valid URI.
4. Check write permissions to `target/staging-repo`.
5. Re-run after fixing the root cause.

Do not use `mvn install` in this step. The goal is to create a repository structured like a remote repository so consumers look up parent/BOM via the repository URL.

## 9. Creating Settings for Consumers to Access the Practice Repository

Maven needs to know about the file-based repository right when resolving the parent POM or BOM. Placing the repository in `settings.xml` makes it available during model resolution before Maven finishes reading the consumer's POM.

From the producer root directory, create `target/consumer-settings.xml`:

```powershell
$stagePath = Join-Path (Get-Location).Path "target\staging-repo"
$stageUri = ([System.Uri]$stagePath).AbsoluteUri
$settings = @"
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <profiles>
    <profile>
      <id>practice-stage</id>
      <repositories>
        <repository>
          <id>practice-stage</id>
          <url>$stageUri</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </repository>
      </repositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>practice-stage</activeProfile>
  </activeProfiles>
</settings>
"@
$settings | Set-Content -Path .\target\consumer-settings.xml -Encoding UTF8
```

This file is only for the practice exercise. In a real environment, repository configuration may live in CI-managed settings or an internal repository manager. Do not put credentials into the settings file when authentication is unnecessary.

Verify the URI and parent file:

```powershell
Write-Output $stageUri
Test-Path .\target\staging-repo\io\acme\training\platform-parent\1.0.0\platform-parent-1.0.0.pom
```

The `Test-Path` command must return `True`.

## 10. Consumer A: Inheriting the Parent POM from the Repository

Consumer A resides in `consumer-parent`, outside the producer reactor. Create `consumer-parent/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>io.acme.training</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <relativePath/>
  </parent>
  <artifactId>consumer-parent-demo</artifactId>
  <name>Consumer Using Published Parent</name>
  <dependencies>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-api</artifactId>
    </dependency>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-core</artifactId>
    </dependency>
  </dependencies>
</project>
```

An empty `<relativePath/>` instructs Maven not to look for the parent POM via the default relative path `../pom.xml`. Maven must find `io.acme.training:platform-parent:1.0.0` in the local repository or configured remote repositories.

The two dependencies declare no versions. They receive versions from the published parent's `dependencyManagement`.

Create `consumer-parent/src/main/java/io/acme/consumer/ParentConsumer.java`:

```java
package io.acme.consumer;

import io.acme.training.core.DefaultReportService;

public final class ParentConsumer {
    public static void main(String[] args) {
        var service = new DefaultReportService(
                message -> "PARENT-CONSUMER: " + message
        );
        System.out.println(service.generate("parent POM resolved"));
    }
}
```

This project does not declare `maven.compiler.release` or the compiler plugin. If the build succeeds with JDK 17 and the effective POM shows compiler configuration from `platform-parent`, you have verified parent inheritance.

## 11. Consumer B: Importing the Published BOM

Consumer B does not inherit `platform-parent`. It only imports the BOM in `dependencyManagement`.

Create `consumer-bom/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>io.acme.consumer</groupId>
  <artifactId>consumer-bom-demo</artifactId>
  <version>1.0.0</version>
  <name>Consumer Importing Published BOM</name>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>io.acme.training</groupId>
        <artifactId>platform-bom</artifactId>
        <version>1.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-api</artifactId>
    </dependency>
    <dependency>
      <groupId>io.acme.training</groupId>
      <artifactId>audit-core</artifactId>
    </dependency>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
        <configuration>
          <release>17</release>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

Here:

- The BOM is declared with `type=pom` and `scope=import`.
- The BOM must specify an explicit version because the import declaration itself needs to know which BOM to use.
- Dependencies inside `<dependencies>` do not need versions because the BOM manages them.
- The consumer does not inherit properties or plugin management from a parent POM.

Because a BOM does not pass down build configurations, the consumer declares compiler plugin 3.13.0 and Java release 17 in its own POM. Compare with Consumer A: that project receives compiler configuration from the parent without redeclaring it.

Create `consumer-bom/src/main/java/io/acme/consumer/BomConsumer.java`:

```java
package io.acme.consumer;

import io.acme.training.core.DefaultReportService;

public final class BomConsumer {
    public static void main(String[] args) {
        var service = new DefaultReportService(
                message -> "BOM-CONSUMER: " + message
        );
        System.out.println(service.generate("BOM dependencies resolved"));
    }
}
```

If the BOM is imported correctly, Maven will select version `1.0.0` for `audit-api` and `audit-core`, and `2.0.16` for `slf4j-api`, even though the consumer did not declare these versions.

## 12. Building Both Consumers with Isolated Local Repositories

This is the most important verification step. Do not use the default local repository that might already hold the parent/BOM installed by a prior producer build.

From the `maven-parent-bom-lab` root directory, run Consumer A:

```powershell
$parentCache = Join-Path (Get-Location).Path "target\consumer-parent-m2"
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$parentCache" -f .\consumer-parent\pom.xml clean verify
```

Then run Consumer B using a separate local repository:

```powershell
$bomCache = Join-Path (Get-Location).Path "target\consumer-bom-m2"
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$bomCache" -f .\consumer-bom\pom.xml clean verify
```

Both commands must finish with `BUILD SUCCESS`. They do not invoke `install` on the producer and do not depend on a parent/BOM pre-installed in the default local repository.

If Consumer A fails with `Non-resolvable parent POM`:

1. Check whether the parent POM exists in `target/staging-repo`.
2. Check the URI in `consumer-settings.xml`.
3. Check whether the `practice-stage` profile is active.
4. Check whether `relativePath` is empty.
5. Confirm the consumer's local repository is a separate cache.

If Consumer B fails with `Non-resolvable import POM` or missing dependency version:

1. Check whether `platform-bom-1.0.0.pom` was deployed.
2. Check `type=pom` and `scope=import`.
3. Check whether the BOM's GAV in the consumer is exact.
4. Check whether the BOM declares the necessary dependency versions.
5. Check that `audit-core`'s parent POM is in the staging repository because `audit-core`'s POM references that parent.

## 13. Inspecting Evidence in Effective POM and Dependency Tree

### 13.1. Consumer Using Parent

Run:

```powershell
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$parentCache" -f .\consumer-parent\pom.xml help:effective-pom -Doutput=target\consumer-parent-effective-pom.xml
```

Open `consumer-parent/target/consumer-parent-effective-pom.xml` and look for:

- `maven.compiler.release` has value `17`.
- `maven-compiler-plugin` has version `3.13.0`.
- Dependencies `audit-api` and `audit-core` have version `1.0.0`.

These values come from the parent POM resolved by the consumer. If the consumer has `<parent>` yet lacks these values in the effective POM, inspect the published POM and inheritance merging.

### 13.2. Consumer Importing BOM

Run:

```powershell
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$bomCache" -f .\consumer-bom\pom.xml help:effective-pom -Doutput=target\consumer-bom-effective-pom.xml
mvn -B -s .\target\consumer-settings.xml "-Dmaven.repo.local=$bomCache" -f .\consumer-bom\pom.xml dependency:tree -Dverbose
```

In the effective POM and dependency tree, confirm:

- `audit-api` has version `1.0.0`.
- `audit-core` has version `1.0.0`.
- `slf4j-api` has version `2.0.16`.
- The transitive `audit-api` dependency from `audit-core` does not create an unexpected version conflict.

If the BOM is not imported, Maven may report dependencies missing versions. That is a useful error confirming the consumer genuinely relies on the BOM.

## 14. Negative Check: Proving Consumers Do Not Use Local Files

Perform this check after both consumers build successfully:

1. Move the consumer to a separate directory or independent checkout that does not contain the producer's `pom.xml`.
2. Keep the `target/staging-repo` repository and `consumer-settings.xml` intact.
3. Use a fresh consumer local repository, for example `target/consumer-parent-negative-m2`.
4. Re-run Consumer A.

Consumer A must still resolve the parent from the staging repository. If the build only succeeds when `../pom.xml` exists, `relativePath` was not disabled or the consumer was still inside a directory tree allowing Maven to find the local parent.

You can run a similar test with the BOM consumer: the BOM must resolve by repository coordinates, not by being included in a consumer reactor.

Do not delete the staging repository or active cache to perform the negative check. Use a fresh cache directory and only change the local parent path in a test copy.

## 15. Verifying Repository Layout and Deployed POMs

Check the files:

```powershell
Get-ChildItem .\target\staging-repo\io\acme\training -Recurse -File | Select-Object FullName, Length
```

Check at minimum:

- `platform-parent/1.0.0/platform-parent-1.0.0.pom`
- `platform-bom/1.0.0/platform-bom-1.0.0.pom`
- `audit-api/1.0.0/audit-api-1.0.0.pom`
- `audit-api/1.0.0/audit-api-1.0.0.jar`
- `audit-core/1.0.0/audit-core-1.0.0.pom`
- `audit-core/1.0.0/audit-core-1.0.0.jar`

Open the deployed `audit-core-1.0.0.pom` and confirm it references:

```xml
<parent>
  <groupId>io.acme.training</groupId>
  <artifactId>platform-parent</artifactId>
  <version>1.0.0</version>
</parent>
```

This is why the parent POM must be deployed alongside child libraries. Consumers need the parent to build the POM model of `audit-core`.

Open `platform-bom-1.0.0.pom` and confirm the dependency versions sit inside `dependencyManagement`. The BOM does not need to declare those dependencies in `<dependencies>`.

## 16. Comparing Parent POM and BOM Through Results

| Check | Parent Consumer | BOM Consumer |
| --- | --- | --- |
| POM syntax | `<parent>...</parent>` | Dependency `type=pom`, `scope=import` in `dependencyManagement` |
| Must declare parent/BOM version | Yes, declare parent version | Yes, declare BOM version |
| Inherits properties | Yes | No |
| Inherits plugin management | Yes | No |
| Receives dependency version management | Yes | Yes, via BOM import |
| Automatically adds dependencies to classpath | Only if parent has dependencies in `<dependencies>`; this exercise does not | No |
| Usable without changing consumer's parent | No, a consumer has one direct parent | Yes |
| Typical purpose | Standardizing build, compiler, plugins, metadata, and dependency policy | Aligning dependency versions across multiple apps/libraries |

Do not choose a BOM merely to share plugin configurations. Do not choose a parent merely to manage dependency versions when consumers need to import multiple BOMs or already have their own parent.

## 17. Extension: Verifying the BOM with Gradle

Gradle can import a Maven BOM using `platform(...)`. Create an independent Gradle project and declare the file-based repository alongside Maven Central:

```kotlin
repositories {
    maven {
        url = uri("../target/staging-repo")
    }
    mavenCentral()
}

dependencies {
    implementation(platform("io.acme.training:platform-bom:1.0.0"))
    implementation("io.acme.training:audit-api")
    implementation("io.acme.training:audit-core")
}
```

Run:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency audit-core --configuration runtimeClasspath
```

Gradle should select `audit-api:1.0.0` and `audit-core:1.0.0` from the BOM. On Windows:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency audit-core --configuration runtimeClasspath
```

The `../target/staging-repo` path assumes the Gradle project is in a direct subdirectory of `maven-parent-bom-lab`. Adjust the relative path if placing the project elsewhere.

Gradle treats a Maven POM with `dependencyManagement` as a platform variant. See [Gradle Platforms](https://docs.gradle.org/current/userguide/platforms.html) and [Dependency Version Alignment](https://docs.gradle.org/current/userguide/dependency_version_alignment.html).

## 18. Extension: Preparing a Bundle for Central Publisher Portal

A file-based repository only tests Maven deploy and consumer resolution. It does not test the full Central Publisher Portal validation workflow.

When preparing a real release:

1. Replace `io.acme.training` with a verified namespace that the team has publishing rights to.
2. Choose a new release version never previously published.
3. Complete POM metadata: name, description, URL, license, developers, and SCM.
4. Generate Sources JAR and Javadoc JAR for artifacts requiring them.
5. Sign artifacts per Maven Central requirements and verify signatures/fingerprints.
6. Add Central Publishing Maven Plugin with `publishingServerId` pointing to the Portal token in Maven `settings.xml`.
7. During initial preparation, you can use `skipUpload=true` to generate the bundle and inspect files before sending to the Portal.
8. Only upload and publish once the person responsible for the release has approved the candidate.
9. After Portal validation succeeds, publish the deployment and verify the `PUBLISHED` state.
10. Use an independent consumer project to resolve artifacts from Maven Central after publishing.

Central Publishing Maven Plugin creates the bundle and checksums, but does not automatically create all prerequisites such as Sources/Javadoc JARs, GPG signatures, and mandatory POM metadata. Read [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) before configuring a real release.

Do not use version `1.0.0` and the dummy namespace from this exercise to publish publicly. Maven Central releases are immutable; the same GAV cannot be reused to replace published content.

## 19. Common Errors and How to Fix Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `Non-resolvable parent POM` | Parent not deployed, wrong GAV, or settings lacks repository | Check parent POM in staging repo and settings profile |
| Parent consumer builds only when run from producer tree | Maven finds parent via relative path | Set empty `<relativePath/>` and use an independent consumer |
| `Non-resolvable import POM` | BOM not deployed or wrong coordinate | Check `platform-bom` and `type=pom`/`scope=import` |
| Dependency reports missing version | Parent/BOM does not manage that dependency | Check `dependencyManagement` and effective POM |
| `audit-core` fails to resolve parent when consumer downloads it | `audit-core`'s POM references a parent missing from the repository | Deploy parent alongside child modules |
| Consumer resolves unexpected version | Another dependency management, profile, or version mediation exists | Inspect `help:effective-pom` and `dependency:tree -Dverbose` |
| Producer reactor builds in wrong order | Module dependencies or reactor structure is incorrect | Check `<modules>` and inter-module dependencies |
| `altDeploymentRepository` not recognized | Wrong syntax for the Maven Deploy Plugin version | Pin Deploy Plugin 3.1.3 and use `id::url` |
| Consumer still builds when staging repo is missing | Old local repository already contains parent/BOM | Use a fresh local repository for each consumer |
| Gradle cannot find BOM | Wrong repository file path or BOM not deployed | Check repository URI and BOM POM file |

## 20. Hands-On Completion Checklist

### Producer Reactor

- [ ] `platform-parent` has `packaging=pom`.
- [ ] Parent has aggregator `<modules>` and shared configuration.
- [ ] `platform-bom` is an independent POM with `dependencyManagement`.
- [ ] `audit-api` and `audit-core` inherit the parent.
- [ ] `audit-core` declares dependencies without versions managed by the parent.
- [ ] `mvn clean deploy` creates the file-based repository successfully.

### Independent Consumers

- [ ] Parent consumer is outside the producer's `<modules>`.
- [ ] Parent consumer declares an empty `<relativePath/>`.
- [ ] BOM consumer imports the BOM with `type=pom`, `scope=import`.
- [ ] Both consumers use dedicated Maven local repositories.
- [ ] Both consumers build successfully from the staging repository.
- [ ] Effective POM proves parent inheritance.
- [ ] Dependency tree proves BOM version alignment.
- [ ] `audit-core`'s POM references the deployed parent POM.

### Verification and Release Readiness

- [ ] Repository layout has complete POMs/JARs.
- [ ] Did not use `mvn install` to simulate remote publication.
- [ ] Tested consumers in clean caches.
- [ ] Distinguished file repository verification results from Portal validation.
- [ ] If preparing a real release, namespace/version/metadata/signatures were verified and approved.

## 21. Advanced Exercises and Self-Assessment Questions

### Exercise 1 — Changing a Version in the Parent

Change the `audit-api` version in the parent's `dependencyManagement` without changing the BOM. Rebuild the producer and both consumers. Explain why the parent consumer and BOM consumer may resolve different versions.

### Exercise 2 — Removing the Parent from the Repository

In a test copy of the repository, remove the `platform-parent` POM file and then run the BOM consumer with a fresh local repository. Observe the error when Maven reads `audit-core`'s POM. Explain why importing a BOM does not replace the parent role of a dependency's POM.

### Exercise 3 — BOM Does Not Automatically Add Dependencies

Remove `audit-core` from the BOM consumer's `<dependencies>` while keeping it in the BOM's `dependencyManagement`. Run `dependency:tree`. Explain why the BOM does not automatically add `audit-core` to the classpath.

### Exercise 4 — Parent Is Not a BOM

Create a consumer with a different parent and import `platform-bom`. Verify whether the consumer can use plugin management from its own parent and dependency versions from the BOM simultaneously.

### Exercise 5 — Gradle Verification

Import `platform-bom` with `platform(...)`, omit the version from the `audit-core` dependency, and run `dependencyInsight`. Explain the BOM's role in Gradle version alignment.

### Self-Assessment Questions

1. How does an aggregator POM differ from a parent POM?
2. Why does the parent's `<modules>` not make external consumers child modules?
3. What effect does an empty `<relativePath/>` have in the parent consumer?
4. Why must the parent POM be deployed alongside child module POMs?
5. Which `type` and `scope` values does a BOM import require?
6. Why does a BOM not propagate plugin management and properties like a parent?
7. How does `dependencyManagement` differ from `<dependencies>`?
8. Why does using a clean local repository make publication verification more reliable?
9. What does `help:effective-pom` prove in the parent consumer?
10. What does `dependency:tree` help confirm in the BOM consumer?
11. Why does a local file repository not prove Central Publisher Portal validation?
12. If a release was published with an incorrect POM, why can you not redeploy the same GAV to overwrite it?

## 22. Official References

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): parent inheritance and POM structure.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `dependencyManagement`, properties, build, and plugin management.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency management and BOM import.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repositories and how Maven resolves artifacts.
- [Apache Maven Deploy Plugin 3.1.3](https://maven.apache.org/plugins-archives/maven-deploy-plugin-3.1.3/deploy-mojo.html): `altDeploymentRepository`, `deployAtEnd`, and the deploy goal.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): importing Maven BOMs and dependency constraints.
- [Gradle — Dependency Version Alignment](https://docs.gradle.org/current/userguide/dependency_version_alignment.html): using a published platform to align versions.
- [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): creating bundles, checksums, skipping upload, and pre-publish requirements.

Complete the exercise when both independent consumers resolve artifacts from the file-based repository, the effective POM/dependency tree evidence matches expectations, and you can explain which roles the parent POM, aggregator, and BOM perform.
