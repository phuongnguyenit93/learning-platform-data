# Designing an internal BOM for libraries needing version synchronization in Maven

When an organization develops multiple shared Java libraries—such as logging, metrics, HTTP client, security, or model libraries—applications can accidentally end up using incompatible version sets. One project uses `text-utils:1.4.0`, another uses `text-utils:1.2.0`; meanwhile both may depend on different versions of `metrics-api` and transitive libraries.

A **Maven BOM (Bill of Materials)** is a **POM artifact dedicated to managing a set of dependency versions**. The organization publishes an internal BOM, such as `vn.example.platform:company-libraries-bom:1.0.0`. Applications simply **import the BOM inside `dependencyManagement`** and declare the libraries they actually use without repeating versions. As a result, multiple libraries are upgraded **as a verified version set**.

This lesson walks through designing an internal BOM from scratch: management scope, XML structure, how consumers import it, precedence order, a runnable Java 17 example, publishing and upgrading BOMs, pitfalls to avoid, and how to verify in Maven.

## 1. What is a BOM, and what problem does it solve?

In Maven 3.9.x, a typical BOM is a project with:

- `<packaging>pom</packaging>` and `<modelVersion>4.0.0</modelVersion>`;
- managed version declarations inside `<dependencyManagement><dependencies>`;
- standalone Maven coordinates `groupId:artifactId:version` so it can be published as a POM artifact;
- consumers importing the managed dependencies list via a dependency with `type=pom` and `scope=import`.

Example version set managed by a BOM:

| Library | Artifact coordinates | Version in BOM 1.0.0 |
| --- | --- | --- |
| Text utilities | `vn.example.libs:text-utils` | `1.4.0` |
| Metrics API | `vn.example.libs:metrics-api` | `2.2.0` |
| HTTP adapter | `vn.example.libs:http-adapter` | `3.1.2` |
| Authentication client | `vn.example.libs:auth-client` | `1.7.0` |

This is an **internal example set**, not artifacts guaranteed to exist on Maven Central. BOM version `1.0.0` identifies **an organization-approved version set**; libraries inside **do not have to share** the same version as the BOM or with one another.

A BOM helps by:

1. **Creating a single source of version management:** shared library versions are recorded in one reviewed, released location.
2. **Reducing drift across projects:** multiple applications importing the same BOM release normally receive the same set of managed versions for corresponding artifacts.
3. **Upgrading as a tested suite:** changing `company-libraries-bom:1.0.0` to `1.1.0` can upgrade BOM-covered dependencies together.
4. **Decoupling version policy from parent relationships:** each application can keep its own parent POM (such as Spring Boot parent) while importing the shared BOM.
5. **Supporting audits and rollbacks:** pinned BOM versions help trace when a library changed and allow reverting to a prior version set.

**A BOM is not a mechanism to download or add every library to an application.** It only manages versions/metadata for dependencies when they are declared or brought into the dependency graph.

## 2. Distinguishing a BOM from a parent POM, aggregator, and SBOM

| Concept | Purpose | Relationship with consumer |
| --- | --- | --- |
| **Maven BOM** | Manages versions of a set of dependencies | Consumer `import`s inside `dependencyManagement` |
| **Parent POM** | Shares build model: properties, dependency/plugin management, config, and executions via inheritance | Consumer uses one direct `<parent>` tag |
| **Aggregator POM** | Builds multiple modules in a single reactor | Aggregator declares `<modules>`; does not create inheritance on its own |
| **SBOM — Software Bill of Materials** | Inventories components actually present in a product for auditing/security | Often exported as CycloneDX or SPDX JSON/XML; not a Maven BOM import |

A Maven project can be both a parent and an aggregator, or contain `dependencyManagement` that is both inherited and imported by consumers. However, inside an organization, it is best to keep each artifact's role clear.

**Maven allows only one direct `<parent>`**, whereas a consumer can import BOMs inside `dependencyManagement`. Hence a BOM is valuable for teams with varied application types or different parents.

A Maven BOM also **differs from an SBOM**: a BOM manages a set of versions available to be used; an SBOM records the concrete components of a built software release. If vulnerability or license reporting is needed, you still must analyze the dependency graph/built artifacts and emit an appropriate SBOM.

## 3. DependencyManagement is not Dependencies

This is the most important principle when designing a BOM.

### 3.1. Managing versions inside a BOM

XML snippet inside a BOM POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.libs</groupId>
            <artifactId>text-utils</artifactId>
            <version>1.4.0</version>
        </dependency>
        <dependency>
            <groupId>vn.example.libs</groupId>
            <artifactId>metrics-api</artifactId>
            <version>2.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

These entries define **the preferred versions when the corresponding artifacts appear in the dependency graph**. By themselves, they **do not add `text-utils` or `metrics-api`** to an application.

### 3.2. Consumer chooses which libraries to use

A consumer that imported the BOM can declare only:

```xml
<dependencies>
    <dependency>
        <groupId>vn.example.libs</groupId>
        <artifactId>text-utils</artifactId>
    </dependency>
</dependencies>
```

This consumer gets `text-utils:1.4.0` from the BOM. It **does not automatically receive `metrics-api`** just because the BOM manages that library's version.

If the consumer wants to use both, add both entries to `<dependencies>`; Maven determines the versions from the BOM.

### 3.3. A BOM can manage transitive dependencies

Suppose a consumer depends on `http-adapter` and `http-adapter`'s POM dependency requires `metrics-api`. The BOM can control `metrics-api`'s version when it appears in the consumer's dependency graph. That is a major advantage of dependency management over relying purely on nearest-definition rules.

However, forcing a version does not guarantee binary compatibility. If `http-adapter` is only compatible with `metrics-api:1.x` while the BOM picks `2.2.0`, the application can still hit `NoSuchMethodError` or behavioral bugs. Therefore, a BOM must be **a tested set of versions**, not a rule to "pick the highest version."

**Limitation:** `dependencyManagement` for project dependencies **does not automatically manage internal dependencies of Maven plugins**. To standardize plugin versions, use `<build><pluginManagement>` in a POM/parent or separate build policy.

## 4. Designing the scope and governance principles of an internal BOM

Before writing XML, the organization should decide **what this BOM is responsible for**.

### 4.1. Choosing a sensible boundary

A well-scoped BOM usually manages libraries with compatible lifecycles or belonging to the same platform:

- `company-core-bom`: shared libraries like logging bridges, metrics contracts, tracing facades.
- `company-service-bom`: dependency set tested together for services.
- `company-data-bom`: clients/serializers and connectors of the data platform.
- `company-java17-bom`: version set targeting runtime/JDK 17 while the organization maintains a separate set for Java 21.

These are **example names**, not a requirement to split into four BOMs. Avoid a "single BOM for everything" if libraries used for Android, desktop, Spring Boot, Micronaut, and backend services have completely different compatibility needs.

An overly broad BOM makes small changes trigger massive test sweeps; an overly fragmented BOM creates many imports and precedence conflicts. Pick boundaries based on **compatibility matrices and ownership**, not org charts alone.

### 4.2. Manage only artifacts actually needed

For libraries on the same platform, explicitly manage groupId, artifactId, version, and **type/classifier** when needed. For instance, a test fixture with a classifier can have a different artifact identity from the main JAR; version management must account for actual types/classifiers.

Decisions to make:

- **Internal-only or also third-party?** A BOM can manage external dependencies too if they are part of a verified platform. Do not copy an entire ecosystem just because it showed up in `dependency:tree`.
- **Release or snapshot versions?** For production BOMs, prefer immutable release versions; snapshots fit controlled testing phases better.
- **JDK compatibility?** Document minimum JDK, framework versions, and tested environments.
- **Scope management?** Prefer letting consumers choose `test`, `runtime`, `provided` when possible; do not force arbitrary scopes onto everyone.
- **Artifact sources?** Internal libraries and the BOM must be published to an authorized Maven repository manager.

### 4.3. Do not use a BOM to force every app to pull every dependency

A pure BOM usually contains only `dependencyManagement`. Putting dozens of libraries in `<dependencies>` of a shared parent can force every child to receive unneeded dependencies, increasing classpath size, license/CVE exposure, and conflicts.

The right combination is **BOM provides versions; consumer picks dependencies**, rather than the BOM acting as a "starter" pulling everything in.

## 5. Complete internal BOM POM on Maven 3.9.x

Suppose the enterprise owns two Java libraries:

- `vn.example.libs:text-utils:1.4.0`;
- `vn.example.libs:metrics-api:2.2.0`.

The BOM will be published under coordinates:

```text
vn.example.platform:company-libraries-bom:pom:1.0.0
```

File `company-libraries-bom/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.platform</groupId>
    <artifactId>company-libraries-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <name>Company Libraries BOM</name>
    <description>Verified internal dependency versions</description>

    <properties>
        <text-utils.version>1.4.0</text-utils.version>
        <metrics-api.version>2.2.0</metrics-api.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>vn.example.libs</groupId>
                <artifactId>text-utils</artifactId>
                <version>${text-utils.version}</version>
            </dependency>
            <dependency>
                <groupId>vn.example.libs</groupId>
                <artifactId>metrics-api</artifactId>
                <version>${metrics-api.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

**Structural analysis:**

- `packaging=pom` tells Maven 3.x this is a POM artifact, not a JAR library.
- `groupId/artifactId/version` identify the BOM. **BOM version 1.0.0 does not require libraries to also be version 1.0.0.**
- Internal `properties` help BOM maintainers read and bump versions cleanly.
- `dependencyManagement` lists only managed versions. It has no `<modules>` and needs no Java code.
- When a consumer **imports** the BOM, Maven imports the set of managed dependencies from the BOM. Consumers should not assume they can redefine `text-utils.version` in their own POM to replace every already-interpolated reference from an imported BOM; to override safely, declare an explicit managed dependency in the consumer or release an updated BOM.

For Maven 4, Apache Maven introduced **`bom` packaging** when using the new POM model; this lesson intentionally uses **`packaging=pom` and model 4.0.0** because that pattern is broadly compatible with Maven 3.x. Do not switch to `<packaging>bom</packaging>` in examples run with Maven 3.9.x.

## 6. Consumer imports BOM and declares dependencies without versions

In a separate application's POM, add the BOM **in the right place**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.platform</groupId>
            <artifactId>company-libraries-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

BOM import **is only valid via this mechanism inside `dependencyManagement`**, with `type=pom` and `scope=import`. Do not put a BOM inside regular `<dependencies>` expecting Maven to use it for version management.

After importing, the application selects dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>vn.example.libs</groupId>
        <artifactId>text-utils</artifactId>
    </dependency>
    <dependency>
        <groupId>vn.example.libs</groupId>
        <artifactId>metrics-api</artifactId>
    </dependency>
</dependencies>
```

Omitting `<version>` on these two dependencies is **intentional** because the BOM already manages them. If you forget to import the BOM and no other parent/management provides the versions, Maven may report missing dependency version errors.

**The mechanism does not change Java sources**: Java code still imports library APIs by package/class. A BOM creates no new classes, produces no runtime JAR, and does not replace a repository manager holding the artifacts.

## 7. Complete Java 17 hands-on: two libraries and one application

This example uses entirely **self-written libraries**, avoiding reliance on hypothetical ecosystems. We install two JARs into the local Maven repository, install the BOM, and build the application using versions managed by the BOM.

### 7.1. Directory tree

```text
bom-lab/
├── company-libraries-bom/
│   └── pom.xml
├── text-utils/
│   ├── pom.xml
│   └── src/main/java/vn/example/libs/text/TextUtil.java
├── metrics-api/
│   ├── pom.xml
│   └── src/main/java/vn/example/libs/metrics/MetricCode.java
└── order-service/
    ├── pom.xml
    └── src/main/java/vn/example/app/Main.java
```

All four directories are **independent Maven projects** in the example. No mandatory root aggregator is created, avoiding dependency cycles or repository-timing issues where a reactor tries to import a BOM residing in another unbuilt/unpublished module.

The BOM file is `company-libraries-bom/pom.xml` from section 5.

### 7.2. Library text-utils:1.4.0

File `text-utils/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.libs</groupId>
    <artifactId>text-utils</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

File `text-utils/src/main/java/vn/example/libs/text/TextUtil.java`:

```java
package vn.example.libs.text;

import java.util.Locale;

public final class TextUtil {
    private TextUtil() {
    }

    public static String upper(String value) {
        return value.toUpperCase(Locale.ROOT);
    }
}
```

`Locale.ROOT` keeps uppercasing deterministic for illustrative English strings regardless of the machine's locale.

### 7.3. Library metrics-api:2.2.0

File `metrics-api/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.libs</groupId>
    <artifactId>metrics-api</artifactId>
    <version>2.2.0</version>
    <packaging>jar</packaging>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

File `metrics-api/src/main/java/vn/example/libs/metrics/MetricCode.java`:

```java
package vn.example.libs.metrics;

public final class MetricCode {
    private MetricCode() {
    }

    public static String value() {
        return "MTR-2.2";
    }
}
```

Version `2.2.0` in the POM is the JAR coordinate. The string `"MTR-2.2"` is simply data returned by Java code for the exercise, not Maven automatically injecting a version number.

### 7.4. Consuming application using the BOM

File `order-service/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.app</groupId>
    <artifactId>order-service</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>vn.example.platform</groupId>
                <artifactId>company-libraries-bom</artifactId>
                <version>1.0.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>vn.example.libs</groupId>
            <artifactId>text-utils</artifactId>
        </dependency>
        <dependency>
            <groupId>vn.example.libs</groupId>
            <artifactId>metrics-api</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Important notes:

- `order-service` **does not have the BOM as a parent** and has no versions on `text-utils`/`metrics-api` in `<dependencies>`.
- Application version `1.0.0` is conceptually distinct from BOM version `1.0.0`, even though the numbers happen to match here. Changing the BOM does not change the application's version.
- The Compiler Plugin is still configured independently. A BOM does not automatically manage plugin versions.
- The two built/resolved libraries are application dependencies; the BOM is not added as a runtime JAR.

File `order-service/src/main/java/vn/example/app/Main.java`:

```java
package vn.example.app;

import vn.example.libs.text.TextUtil;
import vn.example.libs.metrics.MetricCode;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(TextUtil.upper("service=ready"));
        System.out.println("METRIC=" + MetricCode.value());
    }
}
```

### 7.5. Building in the right order

Standing in `bom-lab`. Requires **JDK 17+**, compatible Maven 3.9.x, and permission to download Maven build plugins on the first run.

```bash
java -version
mvn --version

# Install the two library artifacts into ~/.m2/repository
mvn -B -f text-utils/pom.xml clean install
mvn -B -f metrics-api/pom.xml clean install

# Install the BOM POM artifact; no JAR is built for the BOM
mvn -B -f company-libraries-bom/pom.xml install

# Consumer imports BOM and resolves both library versions
mvn -B -f order-service/pom.xml clean package
```

The order of installing libraries and the BOM above is just **an easy-to-follow sequence**. At the model level, a pure BOM POM can be installed before the libraries; what matters is that before the consumer builds, the BOM and the artifacts it needs can be resolved. When running on a clean offline machine without plugins in the local repository, `clean install` can still fail.

When running multi-repository CI, artifacts must be published before consumers fetch them from a remote repository. `mvn install` above **only installs into the machine's local repository**, without pushing anything to other developers' machines or a corporate Maven repository manager.

### 7.6. Running Java and checking exact stdout

The default `order-service` JAR is a **plain JAR**, neither embedding the two internal libraries nor declaring `Main-Class` in its manifest. To run, place **all three JARs** on the classpath.

On Linux/macOS, from `bom-lab`:

```bash
java -cp "order-service/target/order-service-1.0.0.jar:text-utils/target/text-utils-1.4.0.jar:metrics-api/target/metrics-api-2.2.0.jar" vn.example.app.Main
```

On Windows PowerShell, classpath entries are separated by semicolons:

```powershell
java.exe -cp "order-service/target/order-service-1.0.0.jar;text-utils/target/text-utils-1.4.0.jar;metrics-api/target/metrics-api-2.2.0.jar" vn.example.app.Main
```

**Exact stdout of the Java program** (not the Maven build log):

```text
SERVICE=READY
METRIC=MTR-2.2
```

This is output from the two classes we wrote and built using the BOM. Omitting the library JARs from the classpath causes missing classes at runtime. That does not mean the BOM was imported wrong: **a BOM does not turn an ordinary JAR into a fat JAR**.

### 7.7. Verifying the actual version Maven resolved

```bash
mvn -f order-service/pom.xml dependency:tree -Dincludes=vn.example.libs
mvn -f order-service/pom.xml help:effective-pom -Doutput=target/effective-pom.xml
```

These goals use **Maven Dependency Plugin** and **Maven Help Plugin**. They may need to download plugins on first run and print varying logs by version; do not treat fixed logs as proof.

What to look for in the tree:

```text
vn.example.libs:text-utils:jar:1.4.0:compile
vn.example.libs:metrics-api:jar:2.2.0:compile
```

These are **two expected nodes**, not the full Maven output. In the effective POM, the management entries imported from the BOM should supply those versions, and the effective dependency declarations should use them. Do not draw conclusions solely from JARs residing in `~/.m2/repository`: the local repository may hold many previously downloaded versions that were not selected for the current build.

## 8. Multiple BOMs or parent managing the same artifact: what takes precedence?

This is a common source of conflict in large organizations. Suppose an application uses a **framework BOM** and an **internal BOM**; both manage `commons-logging` or another library.

### 8.1. Two imported BOMs both declare versions

Example inside consumer's `dependencyManagement`:

```xml
<dependencies>
    <dependency>
        <groupId>vn.example.platform</groupId>
        <artifactId>company-libraries-bom</artifactId>
        <version>1.0.0</version>
        <type>pom</type>
        <scope>import</scope>
    </dependency>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>framework-bom</artifactId>
        <version>3.0.0</version>
        <type>pom</type>
        <scope>import</scope>
    </dependency>
</dependencies>
```

This is an **XML snippet** inside `<dependencyManagement>`. `framework-bom` and the version above are example coordinates; no existence in public repositories is assumed.

If **both BOMs manage the same artifact key**, Maven per its *Importing Dependencies* guide typically uses **the declaration from the earlier-imported BOM**, when the consumer has not declared that managed entry itself. Order matters here. Do not let accidental import reordering change critical versions.

### 8.2. Consumer declares an explicit managed entry

One way to intentionally override is declaring the managed artifact **in the consumer POM**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.libs</groupId>
            <artifactId>text-utils</artifactId>
            <version>1.5.0</version>
        </dependency>
        <dependency>
            <groupId>vn.example.platform</groupId>
            <artifactId>company-libraries-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

For the matching artifact key, **a direct managed entry in the current POM** takes precedence over an entry imported from a BOM. However, version `1.5.0` must actually exist and be tested with the rest. Overriding many libraries defeats the "pre-tested suite" benefit of a BOM.

A dependency **directly declaring a version** in `<dependencies>` can also cause that direct version to be used instead of the default version provided by dependency management for that declaration. Therefore, if a team wants BOM control, lint/review direct versions outside approved exception lists.

### 8.3. Parent POM, BOM, and precedence

If a consumer has a parent managing the same artifact, or multiple BOMs are imported in chains, inspect the **effective model** and Maven precedence/merging rules; do not assume "internal BOM always beats parent" or "framework BOM always wins" across every inheritance layout.

Reliable workflow:

1. Record parent coordinates, imported BOMs, and declaration order.
2. Find managed entries with matching `groupId/artifactId/type/classifier`.
3. Inspect `help:effective-pom` to determine final management.
4. Inspect `dependency:tree` for the exact module/scope to confirm the resolved version.
5. Run integration tests with affected artifacts rather than only editing XML.

**Do not expect overriding a property inside an imported BOM by placing a same-named property in the consumer** to always alter already-interpolated versions in the imported BOM. Use an intentional local managed entry, or release/upgrade the official BOM version.

## 9. Designing a release workflow for an internal BOM

A BOM is valuable when it represents a **verified version set**, not a hand-typed list of latest versions.

### 9.1. Division of responsibilities across teams

- **Library owners** release JAR versions following API/semver or published internal conventions, along with changelogs, compatibility notes, and tests.
- **BOM/platform owners** select library version combinations, maintain compatibility matrices, review changelogs, and approve BOM releases.
- **Application owners** decide when to upgrade the BOM, run tests/deployments, and document exceptions if overrides are needed.
- **CI/repository administrators** ensure artifacts are published with proper permissions, signatures/checksums, secret management, and retention.

A BOM does not need a lockstep "release train" sharing one identical version number. Library versions can vary independently, while the BOM version marks **a published release of the version set**.

### 9.2. Suggested release pipeline

1. **Lock scope:** determine which groups/artifacts the BOM manages, including which third-party libraries are part of the platform.
2. **Test libraries:** build/test each library individually with the target Maven/JDK; publish **immutable release artifacts** to the internal repository.
3. **Create a BOM release candidate:** pin concrete versions in `dependencyManagement`, writing a changelog and upgrade rationale.
4. **Build/test representative consumers:** run unit, integration, and compatibility tests on sample services, batch jobs, libraries, and related platforms.
5. **Audit dependency graphs:** check convergence, exclusions, version overrides, dependency trees, and packaged outputs.
6. **Check security, licenses, and reproducibility:** scan CVEs/licenses, verify artifact integrity and JDK/framework compatibility.
7. **Publish the new BOM POM release** to the repository manager with changelog and support matrix.
8. **Roll out in waves:** consumers update only the BOM version, review PRs, run CI, and roll out with monitoring.
9. **Keep prior BOM releases for rollback:** never overwrite the same release version.

For local labs, `mvn -f company-libraries-bom/pom.xml install` is enough to verify local imports. In production, `mvn deploy` with `distributionManagement` and settings credentials is the proper path to publish to a remote Maven repository. Never put tokens/passwords inside POMs or source control.

### 9.3. BOM versioning

Example:

| BOM release | text-utils | metrics-api | Meaning |
| --- | --- | --- | --- |
| `1.0.0` | `1.4.0` | `2.2.0` | Tested baseline |
| `1.1.0` | `1.5.0` | `2.2.1` | Text API additions + metrics bugfix |
| `2.0.0` | `2.0.0` | `3.0.0` | Potential breaking changes needing migration |

This table only illustrates a **release convention**; Maven does not require BOM versions to follow SemVer or auto-increment major/minor/patch. Organizations should publish guidelines: when to release major, minor, or patch BOMs, and when a library increment counts as incompatible.

**Important:** a consumer pinning `company-libraries-bom:1.0.0` **does not automatically receive** versions managed by BOM 1.1.0. It must update the imported BOM version (or another organizationally approved selection mechanism) and re-test. Avoid version ranges/`-SNAPSHOT` in production when reproducibility is required.

## 10. Testing and quality gates for a BOM

A BOM does not prove on its own that every library in the set works together. Combine multi-layer checks:

| Verification layer | Question | Tool/approach |
| --- | --- | --- |
| POM schema/model | Is the BOM a valid, importable POM artifact? | `mvn validate`, consumer import build |
| Version completeness | Are any BOM-managed libraries missing versions? | Effective POM, dependency management review |
| Resolvability | Are artifacts/POMs of every version present in the repository? | CI with clean local repo, Maven dependency resolution |
| Dependency convergence | Are multiple paths requesting different versions? | Maven Enforcer `dependencyConvergence` |
| Upper-bound policy | Did the resolver pick a version lower than requested by any dependency? | Maven Enforcer `requireUpperBoundDeps` |
| Binary/API compatibility | Does the selected library set run together? | Integration tests, representative application tests |
| Security/license | Are there CVEs, license violations, or policy breaches? | Appropriate scanners and artifact SBOMs |
| Java/platform | Do libraries use bytecode/framework versions that are too new? | Test with target JDK, enforcer/bytecode checks |
| Release reproducibility | Can consumers build identically with the same pinned BOM? | CI matrix, clean resolution, checksums |

Example Maven Enforcer Plugin configuration on a **consuming project**, applied only when you want to fail builds on dependency convergence issues:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>check-dependency-convergence</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is an **XML snippet placed under `<build><plugins>` of the consumer**, not inside the BOM's `dependencyManagement`. The `dependencyConvergence` rule checks whether dependency graph paths have inconsistent versions; do not assume it catches every duplicate class, API bug, or security issue.

`requireUpperBoundDeps` enforces a different policy from `dependencyConvergence`: it focuses on not choosing a version lower than required by any dependency path; do not use the two rule names interchangeably without understanding their purpose.

In real systems, exclusions/scope exceptions may need policy configuration; document reasons and tests for each exception instead of disabling the rule globally.

## 11. Common BOM design mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Consumer reports missing dependency version | Forgot `type=pom`/`scope=import` or BOM does not manage that artifact | Check import inside `dependencyManagement` and coordinates |
| Maven cannot find the BOM | BOM not installed/deployed, wrong repository/mirror/credentials | Publish BOM POM artifact; verify settings and version |
| Build reports cyclic POM/import | BOM imports consumer or uses circular module import | Separate standalone BOM, release first, break circular relationships |
| Consumer has BOM yet does not download libraries | `dependencyManagement` does not add dependencies automatically | Add needed artifacts to `<dependencies>` |
| Same dependency managed by two BOMs with different versions | Overlapping imported BOM declarations | Check order and effective POM; unify policy |
| Consumer adds `<version>` directly and diverges from BOM | Explicit declared version or local managed override | Remove unnecessary override, or manage tested exception |
| Changed version property in consumer yet imported BOM did not change | Imported BOM properties are evaluated inside the BOM model | Override via local `dependencyManagement` or new BOM release |
| Upgrading BOM causes runtime `NoSuchMethodError` | Version set is binary/behaviorally incompatible | Roll back BOM; run API/integration tests and improve compatibility matrix |
| BOM 1.0.0 points to unpublished library | BOM contains coordinates unresolvable by consumers | Publish libraries beforehand/in sync; test on clean repository |
| BOM contains real `<dependencies>` and gets used like a parent | Mixed manager role with starter/parent | Design pure `dependencyManagement` BOM; separate starter |
| Build plugin version changed unexpectedly | BOM does not manage plugin dependencies/versions | Manage plugins via parent `pluginManagement` |
| Saw multiple JARs in cache and concluded version drift | Cache stores many historical versions | Inspect `dependency:tree` and runtime classpath |
| Deleted old BOM release to force upgrades | Consumers pinned to old BOM break resolution | Keep releases immutable with proper retention policy |
| BOM version matches a library version, causing release confusion | Confusing set version with member artifact version | Maintain changelog and BOM→libraries matrix |

### Warning about imported BOMs being an uninstalled submodule

Maven documentation warns against **importing a POM defined in a submodule of the current POM** when the BOM cannot yet be resolved from a repository, and against parent/import cycles. Sharing the same reactor does not guarantee every import combination can be resolved in the desired order, because Maven needs to read the model/dependency management **before** new artifacts exist.

That is why the example in section 7 uses independent projects and installs the BOM before the consumer builds. In production, prefer publishing the BOM as a standalone artifact before new consumers adopt it; if integrating inside a multi-module build, design build order carefully and test intentionally on a clean machine.

## 12. BOMs for organizations with multiple frameworks or parents

An organization may have:

- microservices inheriting Spring Boot parent;
- pure Java libraries using a minimal parent;
- projects with an internal parent focused on build quality;
- Quarkus or Micronaut apps with their own BOMs.

Layering an **internal BOM** shares versions of `vn.example.libs:*` artifacts without forcing every project to switch parents. However, overlaps between platform BOMs and framework BOMs can happen:

- **Do not import BOMs indiscriminately** when a framework already guarantees versions across most of its ecosystem.
- **Prefer one BOM owning a clear group of artifacts**; for overlaps, define who wins and verify via effective POM.
- **Do not replace a framework BOM with a "homegrown" internal BOM** without running compatibility tests.
- **Distinguish version groups managed by the platform team** from version groups applications may override under control.
- If two BOMs must be used, import order and local `dependencyManagement` must be code-reviewed like code, not treated as formatting details.

A good habit is writing a short release note with each BOM release:

```text
company-libraries-bom 1.1.0
- Supported Java: 17, 21
- text-utils: 1.5.0
- metrics-api: 2.2.1
- Required framework range: per tested compatibility matrix
- Consumer migration: update BOM import 1.0.0 -> 1.1.0
- Breaks or exceptions: see changelog and release test report
```

The information above is an illustrative template; replace it with actual verified organizational test results rather than guessing compatibility from version numbers.

## 13. Upgrade and rollback workflow in the consumer

Suppose the consumer uses:

```xml
<dependency>
    <groupId>vn.example.platform</groupId>
    <artifactId>company-libraries-bom</artifactId>
    <version>1.0.0</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
```

When BOM 1.1.0 arrives, change only:

```xml
<version>1.1.0</version>
```

in **that exact BOM import entry**, rather than text-replacing every version across the POM. Before merging:

1. Run `dependency:tree` and save the old version set.
2. Update the BOM import to the new version.
3. Run `help:effective-pom`/`dependency:tree` to see exactly which artifacts changed versions.
4. Run compile, unit tests, integration tests, and packaging tests on the standard JDK/CI.
5. Monitor runtime, backward compatibility, security, and production metrics after rollout.
6. If issues arise, revert the BOM version and **associated changes**; rebuild using the repository keeping the old release.

**Rolling back a BOM does not automatically roll back deployed products**: if an application was already released, a deployment/artifact rollback process is needed. Maintaining multiple controlled BOM releases lets applications upgrade at their own pace while keeping old builds reproducible.

## 14. Self-practice questions and answers

**Q1.** BOM `company-libraries-bom:1.0.0` manages `text-utils:1.4.0` and `metrics-api:2.2.0`. The consumer declares only dependency `text-utils`. Is `metrics-api` downloaded automatically?

**A:** Not solely because the BOM manages it. `metrics-api` only appears if the consumer declares it or another real dependency pulls it in transitively. A BOM does not add the whole library suite on its own.

**Q2.** A consumer imports two BOMs X and Y. Both manage the same artifact A, and the consumer declares no managed entry for A. Under Maven dependency management import, which version may take precedence?

**A:** Normally the declaration from the **earlier-imported** BOM is used for overlapping keys, per Maven Dependency Mechanism. Always verify with effective POM and tree because parents, local entries, and different types/classifiers can affect it.

**Q3.** An application already uses the Spring Boot parent yet needs to synchronize `vn.example.libs:*` with other services. Must it switch to the organization parent?

**A:** Not required. Import the internal BOM in the application's `dependencyManagement`; keep the existing parent if compatible. Review management overlaps and use effective POM to confirm versions.

**Q4.** The organization releases BOM 1.2.0 while the consumer still pins 1.1.0. Does the consumer automatically upgrade to 1.2.0?

**A:** No, when using fixed releases. The consumer must update the import version through a verified upgrade process.

**Q5.** The application's Maven Compiler Plugin uses the wrong version. Will bumping the compiler version in the BOM fix it?

**A:** Not through standard BOM dependency management. Plugin versions/configs belong to `pluginManagement`/`build/plugins` of the project or parent POM, not managed project dependencies of a BOM.

**Q6.** After changing the BOM, unit tests pass yet production throws `NoSuchMethodError`. Can you conclude "Maven's BOM is broken"?

**A:** Insufficient evidence. Inspect the dependency tree and runtime class loading: the BOM may have picked a valid version that is API-incompatible with a consuming library, or runtime may have different JARs, duplicate classes, or different classloaders. Check binary compatibility and test the full execution path.

## Official documentation

- [Apache Maven — Introduction to the Dependency Mechanism: Dependency Management, Importing Dependencies and BOM](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Enforcer — Dependency Convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html)
- [Apache Maven Enforcer — Require Upper Bound Dependencies](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html)
