# Synchronizing Versions Across Modules Without Breaking Dependency Contracts in Maven

## 1. Problem Statement and Goal

In a multi-module Maven Reactor, changing versions is more than swapping a string in `pom.xml`. A version bump must preserve **artifact coordinates**, **parent–child relationships**, **inter-module dependencies**, **`dependencyManagement`**, **installed/deployed POMs**, and **consumer API compatibility**.

Suppose a repository has:

```text
version-contract-lab/
├── pom.xml               (parent + aggregator)
├── contract-api/          (defines public API)
├── pricing-core/          (uses contract-api)
├── invoice-cli/           (uses pricing-core)
└── standalone-tool/       (independent)
```

Initially, the modules belong to a `1.2.0-SNAPSHOT` release train. The team wants to synchronize everything to `1.3.0-SNAPSHOT` without severing dependency links across modules. Editing only the parent POM version while forgetting `<parent><version>` in children or sibling dependencies can cause Maven to fetch old artifacts, read mismatched POMs, or fail resolution.

However, **bumping version numbers together does not guarantee API compatibility**. For example, deleting public method `PriceQuote.label()` can break consumer compilation or cause `NoSuchMethodError` when older bytecode runs against the new API. Thus, version synchronization has two layers:

1. **Maven metadata consistency:** Maven knows the exact artifacts to build, resolve, install, and deploy.
2. **Compatibility contract:** consumers continue compiling, running, and receiving expected data behavior—or follow an explicit migration/breaking-release plan.

This lesson covers lockstep and independent versioning strategies; parent POMs, `dependencyManagement`, BOMs, Versions Maven Plugin, and CI-friendly versions; and provides a hands-on Java 17 + JUnit 5 project.

## 2. Distinguishing Three Types of “Versions”

| Type | Example | Role |
| --- | --- | --- |
| **Project/artifact version** | `demo.contract:contract-api:1.2.0-SNAPSHOT` | Identifies the artifact resolved in a Maven repository |
| **Parent POM version** | `<parent><version>1.2.0-SNAPSHOT</version>` | Version of the parent POM from which a child inherits config |
| **Dependency version** | `contract-api:1.2.0-SNAPSHOT` inside pricing-core's dependencies | Library version requested by the consumer |
| Dependency/plugin management | `dependencyManagement`, `pluginManagement` | Manages versions and config; does not add arbitrary dependencies/goals |
| Runtime/contract version | Public API, event schema, HTTP API version | Compatibility rules that **build versions do not enforce** |
| Build/plugin version | Compiler Plugin 3.13.0, Surefire 3.2.5 | Build tool version, not equivalent to project artifact version |

In the example, root POM is `demo.contract:version-contract-lab:pom:1.2.0-SNAPSHOT`; module `contract-api` is `demo.contract:contract-api:jar:1.2.0-SNAPSHOT`. They share the same version number yet **differ in `artifactId`/`packaging`**, so they are distinct artifacts.

When root switches to `1.3.0-SNAPSHOT` under a lockstep strategy, children must resolve the right parent version and inter-module dependencies must target artifacts of the same generation. If a separate module carries an independent version, **do not** force it to change unless project release policy calls for it.

### 2.1. Maven Does Not Enforce SemVer

Some teams use Semantic Versioning (`MAJOR.MINOR.PATCH`) to communicate breaking/feature/fix changes. Maven **does not inspect public APIs** to guarantee `1.3.0` is compatible with `1.2.0` based on numbering alone.

- Changing signatures, removing methods/constructors, or narrowing visibility breaks **source/binary compatibility**.
- Changing data semantics, exceptions, rounding, or serialization breaks **behavioral compatibility** even when Java still compiles.
- Changing JSON/XML/SQL/HTTP schemas can break contracts for consumers **outside the Maven Reactor**.
- A successful synchronized version bump does not replace consumer testing, API diffs, or release reviews.

Rule to remember: **accurate metadata is a necessary condition, not a sufficient condition, for preserving dependency contracts**.

## 3. Two Release Strategies: Lockstep vs. Independent Versions

### 3.1. Lockstep Versions: All Modules Share One Release Train

Model:

```text
contract-api        1.2.0-SNAPSHOT
pricing-core        1.2.0-SNAPSHOT
invoice-cli         1.2.0-SNAPSHOT
standalone-tool     1.2.0-SNAPSHOT
parent              1.2.0-SNAPSHOT
```

After a consistent bump:

```text
contract-api        1.3.0-SNAPSHOT
pricing-core        1.3.0-SNAPSHOT
invoice-cli         1.3.0-SNAPSHOT
standalone-tool     1.3.0-SNAPSHOT
parent              1.3.0-SNAPSHOT
```

Pros: simple when all modules share a release train; easy to match artifacts from the same build and keep parent POM aligned. Cons: unchanged independent modules still receive new versions; every consumer must understand the upgrade policy.

Well suited for repositories with a single synchronized release pipeline, shared module cadence, and unified tests/integration environment.

### 3.2. Independent Versions: Each Library Has Its Own Lifecycle

Illustrative example:

```text
contract-api        2.3.1
pricing-core        4.1.0
invoice-cli         7.0.2
standalone-tool     1.5.0
```

`pricing-core` may require released `contract-api` `2.3.1`, while `invoice-cli` requires `pricing-core` `4.1.0`. Do not bump everything to `7.0.2` merely to “stay aligned”; those coordinates represent distinct release contracts.

Pros: each module releases according to its own changes and consumer compatibility. Cons: managing compatibility matrices, transitive dependencies, and BOMs is more complex.

Well suited for independently published libraries, multiple external consumers, or teams with separate release cadences.

### 3.3. Questions Before Choosing a Strategy

1. Are all modules built/deployed from one commit on the same release train?
2. Are there external consumers outside the Reactor?
3. Do the modules share the same public compatibility policy?
4. Is a single version across all artifacts a business requirement or just habit?
5. When one library makes a breaking change, should other apps also bump their major version?
6. Does CI have adequate contract tests and binary-compatibility checks?

In the hands-on section, **we deliberately choose lockstep**. Independent-version examples shown later **must not be mixed** into the runnable lockstep POM without adjusting all dependency metadata.

## 4. Relationship Between Parent, Aggregator, and Dependency

In root:

```xml
<packaging>pom</packaging>
<modules>
    <module>contract-api</module>
    <module>pricing-core</module>
    <module>invoice-cli</module>
    <module>standalone-tool</module>
</modules>
```

`<modules>` lets the Reactor collect the four modules. It **does not make `pricing-core` automatically see `contract-api`'s Java classes**. To import classes, `pricing-core` must declare an actual dependency in `<dependencies>`.

In child:

```xml
<parent>
    <groupId>demo.contract</groupId>
    <artifactId>version-contract-lab</artifactId>
    <version>1.2.0-SNAPSHOT</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

`<parent>` establishes inheritance. If a child declares no `<version>` of its own, it inherits project version from the parent. Bumping the parent version while missing `<parent><version>` in a child can cause Maven to fetch an old parent from a repository or report `Non-resolvable parent POM`.

**Aggregation and inheritance may share a root, yet remain two separate mechanisms.** A module listed in `<modules>` does not automatically inherit from root; a valid `<parent>` is required.

### 4.1. Required Consistency

| Location | Lockstep Before | Lockstep After |
| --- | --- | --- |
| Root `<project><version>` | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` |
| Child `<parent><version>` | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` |
| Child `<project><version>` if explicitly declared | Avoid if purely inheriting | Avoid if purely inheriting |
| Internal dependencies in `dependencyManagement` | Targets current root version | Targets new root version |
| Plugin versions | Pinned independently | Need not change alongside project |
| External dependency versions | Governed by compatibility policy | Do not auto-upgrade just because project version changed |

**Avoid bulk-editing plugin/library versions simultaneously** with project version synchronization when the change's sole purpose is release identity. Mixing unrelated changes makes diagnosing regressions harder.

## 5. `dependencyManagement`: Manages Versions Without Creating Dependencies

Root POM can manage internal modules:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>demo.contract</groupId>
            <artifactId>contract-api</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>demo.contract</groupId>
            <artifactId>pricing-core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

In a lockstep strategy, `${project.version}` resolves against the Maven model being built, giving both dependencies the same effective project version in this example system.

Child `pricing-core` declares:

```xml
<dependencies>
    <dependency>
        <groupId>demo.contract</groupId>
        <artifactId>contract-api</artifactId>
    </dependency>
</dependencies>
```

Because the dependency is managed in the parent, `<version>` need not be repeated in the child. If a module does not declare a dependency on `contract-api`, **it does not become a consumer merely because the parent manages that version**.

### 5.1. When Should `project.version` NOT Be Used?

In **independent versioning**, `pricing-core` might be `4.1.0` while requiring `contract-api` `2.3.1`. In that case, `${project.version}` would specify the **wrong contract** for the internal dependency.

Independent management pattern:

```xml
<properties>
    <contract-api.version>2.3.1</contract-api.version>
</properties>
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>demo.contract</groupId>
            <artifactId>contract-api</artifactId>
            <version>${contract-api.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a **standalone illustrative POM snippet**, not attached to the runnable lockstep root POM in the lab. It should only change through compatibility reviews and consumer tests—never simply by picking “the latest version” automatically.

### 5.2. `dependencyManagement` Is Not Dependency Mediation

When two libraries transitively request different versions of the same artifact, Maven uses the **nearest definition** rule when no matching declaration/management applies. At equal depth, declaration order can affect selection.

`dependencyManagement` controls the resolved version within its applicable scope, yet **does not make two incompatible bytecode versions compatible**. Run tests, inspect the dependency tree, understand which classes/methods changed, and use Enforcer when needed to prevent conflicts.

## 6. Why Can Synchronizing Version Numbers Break Dependency Contracts?

There are at least five independent failure categories:

1. **Parent mismatch:** Child POM points to an older parent version after root changed.
2. **Internal dependency mismatch:** New `pricing-core` still pulls an old `contract-api` due to a hardcoded version or stale `dependencyManagement`.
3. **Binary/source API break:** A method was removed/had its signature changed or package moved, breaking older consumers.
4. **Behavior/serialization break:** Signatures stayed identical, yet output, exceptions, JSON fields, or business rules changed.
5. **Artifact publication mismatch:** New JAR ships with a published POM whose coordinates/dependencies fail to resolve—especially when using CI-friendly placeholders without flattening on Maven 3.

A sound version update must cover both **build structure** and **runtime contracts**. Simply find-and-replacing `1.2.0-SNAPSHOT` with `1.3.0-SNAPSHOT` does not guarantee a valid Maven project graph.

## 7. Sample Project: Java 17 + Maven Reactor + JUnit Jupiter 5

Runnable illustrative project:

```text
version-contract-lab/
├── pom.xml
├── contract-api/
│   ├── pom.xml
│   ├── src/main/java/demo/contract/api/PriceQuote.java
│   └── src/test/java/demo/contract/api/PriceQuoteTest.java
├── pricing-core/
│   ├── pom.xml
│   ├── src/main/java/demo/contract/pricing/QuoteFactory.java
│   └── src/test/java/demo/contract/pricing/QuoteFactoryTest.java
├── invoice-cli/
│   ├── pom.xml
│   ├── src/main/java/demo/contract/invoice/InvoiceCli.java
│   └── src/test/java/demo/contract/invoice/InvoiceCliTest.java
└── standalone-tool/
    ├── pom.xml
    ├── src/main/java/demo/contract/standalone/StandaloneTool.java
    └── src/test/java/demo/contract/standalone/StandaloneToolTest.java
```

Dependency graph:

```text
contract-api
    │
    ▼
pricing-core
    │
    ▼
invoice-cli

standalone-tool    (does not depend on the other three modules)
```

All modules share **version `1.2.0-SNAPSHOT` via parent**. JUnit Jupiter is managed in one place. Bumping parent and child references together does not change public method signatures in the example code.

Prerequisites: JDK 17+, Maven 3.9.x or Maven 3 compatible with the selected plugins, and a repository providing JUnit/plugins; no database, HTTP server, or external service needed. Versions/plugin artifacts are pinned for lab reproducibility, not claimed to be the latest.

## 8. Root POM: Single Version Source, Single Dependency Management Location

File `version-contract-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.contract</groupId>
    <artifactId>version-contract-lab</artifactId>
    <version>1.2.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>contract-api</module>
        <module>pricing-core</module>
        <module>invoice-cli</module>
        <module>standalone-tool</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>demo.contract</groupId>
                <artifactId>contract-api</artifactId>
                <version>${project.version}</version>
            </dependency>
            <dependency>
                <groupId>demo.contract</groupId>
                <artifactId>pricing-core</artifactId>
                <version>${project.version}</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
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
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Key takeaways:

- `packaging=pom` allows root to act both as aggregator (`<modules>`) and parent for the four modules.
- Child POMs do not declare `<version>` of their own, inheriting the parent's version.
- Parent `dependencyManagement` manages **exact internal versions** using `${project.version}` for this release train.
- Children declare actual `<dependency>` entries only when they genuinely use another module.
- JUnit's version is managed, yet JUnit is not added to the test classpath unless the child declares the dependency.
- `pluginManagement` pins plugin versions; distinct from declaring arbitrary goal executions.
- Maven project version `1.2.0-SNAPSHOT` **is unrelated to** plugin versions like Compiler 3.13.0 or Surefire 3.2.5.

**Note:** managing inter-module versions via `project.version` applies to a **lockstep release train**. If modules have independent versions, separate properties/BOMs and a different compatibility policy are needed.

## 9. Module `contract-api`: Defines the Public API

### 9.1. `contract-api/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.contract</groupId>
        <artifactId>version-contract-lab</artifactId>
        <version>1.2.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>contract-api</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

No `<version>` is needed at the child level; the child inherits version from the parent. JUnit runs in test scope.

### 9.2. `PriceQuote.java`

File `contract-api/src/main/java/demo/contract/api/PriceQuote.java`:

```java
package demo.contract.api;

public record PriceQuote(String sku, long totalCents) {

    public PriceQuote {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku required");
        }
        if (totalCents < 0) {
            throw new IllegalArgumentException("negative total");
        }
    }

    public String label() {
        return sku + ": " + totalCents + " cents";
    }
}
```

`record` is valid in Java 17. Key public contract of this module:

- Constructor `PriceQuote(String sku, long totalCents)`.
- Record accessors `sku()` and `totalCents()`.
- Public method `label()` returning `String`.
- Validation behavior for `sku` and `totalCents`.

Changing Maven versions while keeping these signatures/behaviors preserves consumer compatibility. However, to guarantee binary/source compatibility against an already-released version, inspect ABI diffs and test against published artifacts—not just new source code.

### 9.3. `PriceQuoteTest.java`

File `contract-api/src/test/java/demo/contract/api/PriceQuoteTest.java`:

```java
package demo.contract.api;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceQuoteTest {

    @Test
    void keepsFieldsAndLabel() {
        PriceQuote quote = new PriceQuote("BOOK", 2500);
        assertEquals("BOOK", quote.sku());
        assertEquals(2500, quote.totalCents());
        assertEquals("BOOK: 2500 cents", quote.label());
    }

    @Test
    void rejectsEmptySku() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> new PriceQuote(" ", 100));
        assertEquals("sku required", error.getMessage());
    }

    @Test
    void rejectsNegativeTotal() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> new PriceQuote("BOOK", -1));
        assertEquals("negative total", error.getMessage());
    }
}
```

There are **3 JUnit tests**. They check current public API and behavior, yet are insufficient on their own to prove older consumers from previously published versions still work.

## 10. Module `pricing-core`: Direct Consumer of the API

### 10.1. `pricing-core/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.contract</groupId>
        <artifactId>version-contract-lab</artifactId>
        <version>1.2.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>pricing-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>demo.contract</groupId>
            <artifactId>contract-api</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

`contract-api`'s version comes from root `dependencyManagement`, so the child avoids hardcoding `1.2.0-SNAPSHOT`, which could easily be forgotten when bumping the release train. If parent management is misconfigured, the dependency can still resolve the wrong version; inspect effective POM and dependency tree after edits.

### 10.2. `QuoteFactory.java`

File `pricing-core/src/main/java/demo/contract/pricing/QuoteFactory.java`:

```java
package demo.contract.pricing;

import demo.contract.api.PriceQuote;

public final class QuoteFactory {
    private QuoteFactory() {
    }

    public static PriceQuote quote(
            String sku, long unitCents, int quantity) {
        if (unitCents < 0) {
            throw new IllegalArgumentException("negative unit price");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        long total = Math.multiplyExact(unitCents, quantity);
        return new PriceQuote(sku, total);
    }

    public static String example() {
        return quote("BOOK", 2500, 2).label();
    }
}
```

The code uses the public contract `new PriceQuote(...)` and `label()`. `Math.multiplyExact` detects long multiplication overflow rather than returning an erroneous sum.

### 10.3. `QuoteFactoryTest.java`

File `pricing-core/src/test/java/demo/contract/pricing/QuoteFactoryTest.java`:

```java
package demo.contract.pricing;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class QuoteFactoryTest {

    @Test
    void quotesTwoItems() {
        assertEquals("BOOK: 5000 cents",
                QuoteFactory.quote("BOOK", 2500, 2).label());
    }

    @Test
    void rejectsNonPositiveQuantity() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> QuoteFactory.quote("BOOK", 2500, 0));
        assertEquals("quantity must be positive", error.getMessage());
    }
}
```

This module has **2 tests**. Changing `contract-api` requires running them to catch broken source/binary/behavioral assumptions.

## 11. Module `invoice-cli`: Indirect Consumer of the API

### 11.1. `invoice-cli/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.contract</groupId>
        <artifactId>version-contract-lab</artifactId>
        <version>1.2.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>invoice-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>demo.contract</groupId>
            <artifactId>pricing-core</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

`invoice-cli` declares a direct dependency on `pricing-core`. It **does not directly reference `PriceQuote` in source code**, so there is no need to add a direct dependency on `contract-api` just to illustrate the graph. `pricing-core` requires `contract-api`, and Maven Resolver pulls `contract-api` transitively under appropriate scopes.

### 11.2. `InvoiceCli.java`

File `invoice-cli/src/main/java/demo/contract/invoice/InvoiceCli.java`:

```java
package demo.contract.invoice;

import demo.contract.pricing.QuoteFactory;

public final class InvoiceCli {
    private InvoiceCli() {
    }

    public static String summary() {
        return "Invoice => " + QuoteFactory.example();
    }

    public static void main(String[] args) {
        System.out.println(summary());
    }
}
```

### 11.3. `InvoiceCliTest.java`

File `invoice-cli/src/test/java/demo/contract/invoice/InvoiceCliTest.java`:

```java
package demo.contract.invoice;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InvoiceCliTest {

    @Test
    void rendersQuoteFromDependencyChain() {
        assertEquals("Invoice => BOOK: 5000 cents",
                InvoiceCli.summary());
    }
}
```

The module has **1 test**, verifying the end-to-end contract across `pricing-core` and `contract-api` within the Java Reactor.

## 12. Independent Module to Compare Test Selection Strategies

### 12.1. `standalone-tool/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.contract</groupId>
        <artifactId>version-contract-lab</artifactId>
        <version>1.2.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>standalone-tool</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

This module still inherits the parent version under the **lockstep policy** even though it does not depend on `contract-api`. It illustrates that **sharing a release version** does not mean a module has a **dependency graph edge** to siblings.

### 12.2. `StandaloneTool.java`

File `standalone-tool/src/main/java/demo/contract/standalone/StandaloneTool.java`:

```java
package demo.contract.standalone;

public final class StandaloneTool {
    private StandaloneTool() {
    }

    public static String message() {
        return "Standalone OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

### 12.3. `StandaloneToolTest.java`

File `standalone-tool/src/test/java/demo/contract/standalone/StandaloneToolTest.java`:

```java
package demo.contract.standalone;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class StandaloneToolTest {

    @Test
    void reportsStableMessage() {
        assertEquals("Standalone OK", StandaloneTool.message());
    }
}
```

The module has **1 test**. Reactor total is **3 + 2 + 1 + 1 = 7 tests**. When testing only dependents of `contract-api`, the business module subset is `contract-api`, `pricing-core`, and `invoice-cli`, totaling **6 tests**; `standalone-tool` is outside that downstream branch.

## 13. Run Initial Build to Capture Baseline

In `version-contract-lab/`:

```bash
mvn -version
mvn -B clean verify
```

In a valid JDK 17/Maven 3 environment, expected results:

| Module | Version Before Bump | Tests |
| --- | --- | ---: |
| contract-api | `1.2.0-SNAPSHOT` | 3 |
| pricing-core | `1.2.0-SNAPSHOT` | 2 |
| invoice-cli | `1.2.0-SNAPSHOT` | 1 |
| standalone-tool | `1.2.0-SNAPSHOT` | 1 |
| Root POM | `1.2.0-SNAPSHOT` | No Java unit tests |
| **Total** | | **7** |

Expected figures: **7 tests run, 0 failures, 0 errors, 0 skipped**. Inspect `Reactor Summary` and `target/surefire-reports/TEST-*.xml` per module rather than looking only for `BUILD SUCCESS`.

### 13.1. Run CLI to Verify Consumers

Because the JARs in this example do **not** declare `Main-Class`/fat JARs, we run `java -cp` against compiled classes. On Linux/macOS:

```bash
java -cp "invoice-cli/target/classes:pricing-core/target/classes:contract-api/target/classes" demo.contract.invoice.InvoiceCli
java -cp "standalone-tool/target/classes" demo.contract.standalone.StandaloneTool
```

**Exact stdout of those two Java commands:**

```text
Invoice => BOOK: 5000 cents
Standalone OK
```

On Windows PowerShell, the classpath separator is `;`:

```powershell
java -cp "invoice-cli\target\classes;pricing-core\target\classes;contract-api\target\classes" demo.contract.invoice.InvoiceCli
java -cp "standalone-tool\target\classes" demo.contract.standalone.StandaloneTool
```

`java -cp` only executes compiled classes; it **does not run the Maven lifecycle** or produce Surefire reports. If sources are not yet built, run `mvn clean verify` first.

### 13.2. Inspect Exact Versions and Dependency Graph

You can use Maven Help Plugin and Dependency Plugin with explicit versions:

```bash
mvn -B -pl :pricing-core org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom -Doutput=target/effective-pricing-pom.xml
```

The effective POM in the selected project's target directory (depending on goal/output path resolution) lets you cross-check parent version and applied `dependencyManagement`. For automation needing an absolute path, configure a full `-Doutput` path; do not guess whether the file is written at root or submodule without checking.

After **installing** modules or when Reactor resolution has all artifacts available, run:

```bash
mvn -B -pl :invoice-cli org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Confirm it resolves `pricing-core` and `contract-api` at the expected version. `dependency:tree` reads a project's graph and **does not build missing artifacts**; against a clean local repo, you may need `mvn clean install` first so this standalone goal resolves internal modules.

## 14. Synchronizing Versions Using Versions Maven Plugin

MojoHaus **Versions Maven Plugin** provides `versions:set` to change project version and update matching child project references, avoiding manual POM edits.

On a reviewable Git branch and from project root:

```bash
mvn -B org.codehaus.mojo:versions-maven-plugin:2.22.0:set -DnewVersion=1.3.0-SNAPSHOT
```

This is a **hands-on command the reader runs in the sample repo**, not an action pre-applied in this article. Goal `set` edits POMs; it does **not** compile/test or guarantee binary compatibility.

After running:

1. Root `<project><version>` is expected to change to `1.3.0-SNAPSHOT`.
2. Child `<parent><version>` elements are updated by the plugin per supported parent relationships.
3. Each child inherits the new version because none declare an independent `<project><version>`.
4. Internal dependencies in root `dependencyManagement` use `${project.version}`, resolving to the new project version.
5. Third-party dependencies like JUnit 5.10.2 **do not need** to change merely because the release train bumped.

**Do not claim a single plugin version/update goal handles every special layout:** POMs with independent module versions, external parents, unusual property interpolation, or hardcoded versions across many locations require checking `git diff` and the effective POM.

### 14.1. Backup POMs and Undoing Changes

`versions:set` creates `pom.xml.versionsBackup` files by default; `generateBackupPoms` changes that behavior. Read the exact docs for the pinned plugin version before automating.

Example for a clean committed repo before running:

```bash
mvn -B org.codehaus.mojo:versions-maven-plugin:2.22.0:set -DnewVersion=1.3.0-SNAPSHOT -DgenerateBackupPoms=false
```

`-DgenerateBackupPoms=false` skips creating backup files. Only appropriate when changes are tracked by Git or a safe restore mechanism exists; **do not use if uncommitted edits exist without backups**.

When backups exist, the plugin provides `versions:revert` and `versions:commit` to undo/remove backups per workflow. **Do not blindly run revert** on a repo holding teammates' edits, and do not bulk-delete `*.versionsBackup` before reviewing POMs. With Git, inspect the diff, commit intentionally, or revert commits per project workflow.

### 14.2. Verifying POMs After `versions:set`

Use a diff tool such as Git:

```bash
git diff -- pom.xml contract-api/pom.xml pricing-core/pom.xml invoice-cli/pom.xml standalone-tool/pom.xml
```

In the sample project, root/child version references should update together **without** deleting dependencies or plugin configurations. Cross-check:

- Root version: `1.3.0-SNAPSHOT`.
- `<parent><version>` of **every** child: `1.3.0-SNAPSHOT`.
- Children declare no unintended own `<version>`.
- Internal versions managed via `${project.version}`.
- External dependency versions remain untouched unless intentionally upgraded.
- No POM points to the old parent version or old module artifact.

Then run:

```bash
mvn -B clean verify
```

**Expected:** Reactor builds modules at version `1.3.0-SNAPSHOT` and all 7 tests continue passing. Actual Maven output must be inspected to confirm; this is the example's expected outcome, not a report of an already-executed run here.

### 14.3. When Is `versions:update-child-modules` Used?

If the parent version was edited independently so children still point to an old parent version and Maven can no longer assemble the full Reactor, Versions Maven Plugin provides `versions:update-child-modules` to fix child parent references. MojoHaus docs recommend `-N` at root in this situation:

```bash
mvn -N org.codehaus.mojo:versions-maven-plugin:2.22.0:update-child-modules
```

This is a **recovery tool when module parent references drifted**, not a mandatory step after a proper `versions:set`. In projects with nested parent/aggregator layers, re-check from each relevant aggregator. A version-editing goal does not solve dependency compatibility issues.

### 14.4. `versions:use-reactor` Does Not Guarantee API Compatibility

Versions Maven Plugin also has `versions:use-reactor`, aimed at matching dependency references to corresponding project versions inside the Reactor. It can help when a POM still points to an older artifact version.

However, rewriting a referenced version to the Reactor version **does not prove** that methods, serialization, or behavior of the new module are compatible with older consumers. After any dependency metadata rewrite, run compile/tests and contract/API reviews.

## 15. Post-Bump Practice: Proving Consumers Still Work

After `versions:set`, from root:

```bash
mvn -B clean verify
```

Check against:

| Item | Before | After |
| --- | --- | --- |
| Root version | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` |
| `contract-api` version | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` |
| `pricing-core` version | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` |
| `invoice-cli` version | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` |
| `standalone-tool` version | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` |
| Internal dependencies | Old version | New version |
| Total JUnit tests | 7 pass | 7 pass |
| CLI stdout | `Invoice => BOOK: 5000 cents` | Unchanged |

Verify CLI after the new build:

```bash
java -cp "invoice-cli/target/classes:pricing-core/target/classes:contract-api/target/classes" demo.contract.invoice.InvoiceCli
```

**Exact stdout of the Java command alone** on Linux/macOS:

```text
Invoice => BOOK: 5000 cents
```

The output line has no version number because the sample program does not print artifact metadata. To verify GAVs, inspect POM/effective POM, artifact filenames, or repository metadata—never infer version from a Java string lacking version data.

### 15.1. Testing Downstream via `-amd`

If only `contract-api` changed, Maven Reactor can select its consumers with:

```bash
mvn -B -pl :contract-api -amd clean test
```

In the demo dependency graph, selected business modules are `contract-api`, `pricing-core`, and `invoice-cli`, totaling **3 + 2 + 1 = 6 tests**. `standalone-tool` has no dependency edge to `contract-api` and is excluded from downstream selection.

This catches compile/test regressions when a foundational module changes, yet **does not replace full Reactor release verification**. When synchronizing versions across **the entire release train**, `mvn -B clean verify` across the full Reactor is still required to verify parent references and `standalone-tool`.

### 15.2. How `-am` Differs from `-amd`

- `-am` (*also-make*) pulls in **upstream modules required by the seed**.
- `-amd` (*also-make-dependents*) pulls in **downstream modules depending on the seed**.

For `contract-api` at the head of the graph, `-amd` is the right impact-analysis direction. For `invoice-cli`, `-am` builds both `pricing-core` and `contract-api` when the local repository lacks internal artifacts.

Do not run `-pl :invoice-cli -amd` to claim full API compatibility when a modified `contract-api` has not yet been built from current source; Maven might resolve upstream dependencies from a stale local repository.

## 16. Source, Binary, and Behavioral Contracts: Beyond Maven Versions

### 16.1. Source Compatibility

Suppose a Java consumer wrote:

```java
String output = new PriceQuote("BOOK", 5000).label();
```

If the new API renames `label()` to `render()` and **removes `label()`**, the consumer fails to compile at the call site. Changing the version from `1.2.0` to `1.3.0` or `2.0.0` does not rewrite Java source.

### 16.2. Binary Compatibility

A previously compiled consumer JAR may contain bytecode calling method descriptor `PriceQuote.label():String`. Replacing `contract-api`'s JAR at runtime with a version missing that method makes the JVM throw `NoSuchMethodError` upon reaching the call site. This is a binary linkage failure, distinct from Maven failing to resolve a GAV.

To catch it, run API/ABI comparisons between the **published** artifact and the **candidate** artifact, then run real binary-compatibility tests when policy requires. Tools like **Revapi** or **japicmp** assist here; `javap` helps inspect public signatures, though **it does not evaluate all Java binary compatibility semantics automatically**.

### 16.3. Behavioral Compatibility

Keeping `label()` with the identical signature is not enough if its output changes from:

```text
BOOK: 5000 cents
```

to:

```text
BOOK;5000
```

Consumers parsing the old format break. Same data types, same dependency version, code compiles and runs, yet the output contract broke.

Changes in rounding, timezones, exception types, sort order, or serialization fields also break behavior. Contract tests tied to real consumers are needed—not just provider unit tests.

### 16.4. Extending APIs Without Breaking Older Clients

To introduce a new representation, retain the old method and add the new one:

```java
public String render() {
    return sku + ";" + totalCents;
}

@Deprecated(forRemoval = false)
public String label() {
    return sku + ": " + totalCents + " cents";
}
```

These are **additional methods inside the `PriceQuote` record body** of the sample project, not a standalone Java file. Old consumers continue calling `label()` and getting the old format; new consumers can adopt `render()`.

When planning to drop `label()` in a future breaking release, publish a deprecation window, migration guide, and version contract. **Marking `@Deprecated` does not by itself prevent method removal or ensure behavioral compatibility.**

### 16.5. Never Assume a Public `record` Remains “API-Invariant” When Converted to a `class`

A Java record auto-generates accessors, canonical constructor, `equals`/`hashCode`/`toString`, and specific runtime/serialization traits. Converting `record PriceQuote` into a regular class, even while keeping `sku()` and `totalCents()`, can alter binary/serialization/reflection behavior.

Once a public API is published, evaluate type-structure changes as part of contract review rather than relying solely on small module tests.

## 17. Measuring Actually Resolved Dependency Versions

After installing the new build into the local Maven repository in a controlled environment:

```bash
mvn -B clean install
mvn -B -pl :invoice-cli org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

The expected dependency tree of `invoice-cli` should trace:

```text
demo.contract:invoice-cli:jar:1.3.0-SNAPSHOT
  demo.contract:pricing-core:jar:1.3.0-SNAPSHOT
    demo.contract:contract-api:jar:1.3.0-SNAPSHOT
```

This is an **abbreviated diagram**, not verbatim full stdout of Dependency Plugin: JUnit and test dependencies may appear, scope labels may be appended, and line ordering may differ.

Cross-check:

1. **Only one valid version** per internal artifact in the tree per policy.
2. Nothing unexpectedly pulls old `1.2.0-SNAPSHOT`.
3. Scopes/optional/exclusions match design.
4. Runtime classpath contains required artifacts.
5. Consumers are not handed a newer version via Maven mediation simply from graph proximity without compatibility testing.

**Note:** `dependency:tree` does not replace verifying bytecode/JARs at runtime. It reflects Maven's dependency resolution in one context; dependencies supplied by a container or custom launcher may differ.

## 18. Enforcer: Detects Conflicts, Does Not Create Compatibility

**Maven Enforcer Plugin** provides rules such as `dependencyConvergence` or `requireUpperBoundDeps`. Teams use them to catch artifacts appearing at conflicting versions in the dependency tree.

Reference config snippet (do not add to the runnable POM above without checking existing dependencies):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>enforce-dependency-convergence</id>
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

`dependencyConvergence` requires dependency versions of the same artifact to converge per rule policy, failing if two transitive paths demand different versions. `requireUpperBoundDeps` checks upper-bound resolution constraints under its own mechanics. **The two rules are not interchangeable**, and neither guarantees runtime behavioral compatibility.

When enabling Enforcer, inspect versions/dependencies per module and manage exclusions/BOMs/`dependencyManagement` intentionally. Never “fix” a convergence error just by forcing an arbitrary version and skipping tests.

## 19. BOMs for Aligning Versions Across Many Consumers

A **BOM** (*Bill of Materials*) is a POM typically with `packaging=pom` containing `dependencyManagement` for a suite of artifacts published as mutually compatible.

Example published BOM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.contract</groupId>
    <artifactId>contract-bom</artifactId>
    <version>1.3.0</version>
    <packaging>pom</packaging>
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>demo.contract</groupId>
                <artifactId>contract-api</artifactId>
                <version>1.3.0</version>
            </dependency>
            <dependency>
                <groupId>demo.contract</groupId>
                <artifactId>pricing-core</artifactId>
                <version>1.3.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

This is a **standalone illustrative BOM POM**, not part of the initial runnable lockstep project and does not itself produce `contract-api`/`pricing-core` artifacts. Both the BOM and the corresponding artifacts must be published before consumers use them.

A consumer can import the BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>demo.contract</groupId>
            <artifactId>contract-bom</artifactId>
            <version>1.3.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Then the consumer declares dependencies on `contract-api`/`pricing-core` as needed without repeating versions. **A BOM only manages versions**; it neither adds libraries to the classpath nor guarantees every API inside the BOM is compatible at runtime.

### 19.1. BOMs Do Not Manage Plugin Versions

`dependencyManagement` / BOMs serve dependency resolution. `pluginManagement` manages build plugins. Do not expect importing a framework BOM to pin Maven Compiler/Surefire/JAR Plugin versions across projects.

In a multi-module build sharing a common parent, the parent typically manages both `dependencyManagement` and `pluginManagement`; for external consumers not inheriting the parent, a BOM is the standard way to share dependency alignment without imposing parent inheritance.

### 19.2. BOMs Do Not Require Magically Identical Versions

If `contract-api` is `2.3.1` and `pricing-core` is `4.1.0` and that pair is verified compatible, a BOM pins **that exact pair** without forcing both artifacts to `4.1.0`. The goal is a **verified compatible set of dependency versions**, not identical numbers everywhere.

## 20. CI-Friendly Versions: revision, sha1, changelist

Maven 3.5.0-beta-1 onward supports **special placeholders** for project version:

- `${revision}`
- `${sha1}`
- `${changelist}`

These are the names supported by Maven CI-friendly versions; **do not replace** project `<version>` with an arbitrary property like `${myBuildVersion}` expecting Maven core to treat it identically.

### 20.1. Root Project with revision

An alternative strategy to the sample project's hardcoded version:

```xml
<groupId>demo.contract</groupId>
<artifactId>version-contract-lab</artifactId>
<version>${revision}</version>
<packaging>pom</packaging>
<properties>
    <revision>1.2.0-SNAPSHOT</revision>
</properties>
```

Child has:

```xml
<parent>
    <groupId>demo.contract</groupId>
    <artifactId>version-contract-lab</artifactId>
    <version>${revision}</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

A CI job can then select a version:

```bash
mvn -B -Drevision=1.3.0-SNAPSHOT clean verify
```

**This section describes an alternative CI-friendly model, not an instruction to mix these lines simultaneously into Section 8's hardcoded POM.** To adopt this model, switch both root and all child references consistently.

### 20.2. Special Note on Inter-Module Dependencies

Maven CI-friendly versions docs for **Maven 3** recommend:

```xml
<dependency>
    <groupId>demo.contract</groupId>
    <artifactId>contract-api</artifactId>
    <version>${project.version}</version>
</dependency>
```

**Do not use `${revision}` directly** as the dependency version between modules in this documented Maven 3 CI-friendly setup, because dependency resolution may fail. Root/child project versions can use `${revision}`, while inter-module dependency versions should use `${project.version}` or a `dependencyManagement` setup verified compatible with this model.

A Maven 3 CI-friendly setup does not automatically turn all dependency/parent versions into resolved literals on publish, creating the **consumer POM** issue solved by Flatten Plugin.

### 20.3. Flatten Maven Plugin Before Maven 3 install/deploy

With CI-friendly placeholders in Maven 3, Maven docs instruct using **Flatten Maven Plugin** to avoid publishing POMs still holding `${revision}` that consumers fail to resolve.

Example plugin snippet for a project switched to CI-friendly:

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>flatten-maven-plugin</artifactId>
    <version>1.8.0</version>
    <configuration>
        <updatePomFile>true</updatePomFile>
        <flattenMode>resolveCiFriendliesOnly</flattenMode>
    </configuration>
    <executions>
        <execution>
            <id>flatten</id>
            <phase>process-resources</phase>
            <goals>
                <goal>flatten</goal>
            </goals>
        </execution>
        <execution>
            <id>flatten.clean</id>
            <phase>clean</phase>
            <goals>
                <goal>clean</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is a **reference POM snippet**; do not add it by default to the hardcoded-version demo. `resolveCiFriendliesOnly` resolves `revision`/`sha1`/`changelist` while retaining the rest of the POM. `updatePomFile=true` matters for `packaging=pom` as well when the flattened POM must be used for install/deploy.

After build/install, inspect **the actual installed/deployed POM** to ensure consumers see concrete versions and valid dependency metadata. **Never check only the source POM in Git.**

### 20.4. Maven 4 Changes

With Maven 4 and model version `4.1.0`, official docs describe improved automatic resolution of parent/subproject dependency versions without needing the same Flatten Plugin pattern as Maven 3.

Never copy a model `4.1.0` POM into Maven 3 expecting it to build. Migration requires verifying Maven version, subproject layout, plugin compatibility, published POMs, and downstream consumers.

## 21. SNAPSHOT, Release, and Immutability

`1.3.0-SNAPSHOT` denotes a development version that can be republished multiple times under snapshot repository policy; resolved artifact bytes can change across builds even with identical logical SNAPSHOT coordinates.

`1.3.0` is generally treated by organizations as a release version with a no-overwrite policy. **This is a crucial governance policy, not an automatic Maven API compatibility check.**

When releasing:

1. Clearly define the release train version and scope.
2. Confirm no disallowed SNAPSHOT dependencies remain.
3. Build from an approved commit and toolchain.
4. Run full tests, contract/API diffs, and smoke/integration tests if needed.
5. Inspect final POM/JAR/checksums/metadata.
6. Create SCM tags per process; never confuse a tag with the actually published artifact.
7. Deploy only with proper repository credentials and policy.
8. Never overwrite release artifacts already used by consumers.

Maven Release Plugin provides `release:prepare`, `release:perform`, and `release:update-versions`. This release workflow interacts with SCM/tags/deploys; **never run it casually on a production repo just to test editing POMs**.

In this lab, `versions:set` + `mvn clean verify` is sufficient. No real deploy server is involved.

## 22. Ensuring Published Consumer POMs Are Valid

For a library, deliverables include at least:

```text
contract-api-1.3.0.jar
contract-api-1.3.0.pom
```

In a lockstep release train, coordinates referenced in `pricing-core`'s published POM must point to the exact released version of `contract-api`. If `pricing-core`'s POM still depends on `contract-api:1.2.0-SNAPSHOT` while runtime requires API 1.3.0, external consumers may pull the wrong JAR.

Published POM QA workflow:

- Run `mvn clean install` in a controlled environment.
- Locate the local repository path, typically `~/.m2/repository/demo/contract/pricing-core/1.3.0/` for a concrete release.
- Open the **installed POM**, checking parent/dependencies and any properties still needed when read by consumers.
- Create a small consumer project **outside the producer Reactor** and resolve from the published/staged repository.
- Compile and run a consumer smoke test with the right dependency versions.
- Never treat “producer's Maven install passed” as proof consumers can resolve the published POM.

### 22.1. Why Must the Parent POM Also Be Published?

A child's POM contains `<parent>` pointing to an artifact. Consumers downloading the child POM may need the parent POM to construct the effective model and resolve dependency versions. If the root parent is not installed/deployed at that exact GAV/version, consumers hit `Non-resolvable parent POM` even though the child JAR exists.

With BOM/Flatten strategies, mechanics vary, yet the principle holds: **the POM received by consumers must resolve cleanly under the consumer's repository setup**.

## 23. Contract Tests Before/After API Changes

### 23.1. Compatible Change: Keeping the Old Method

Suppose a new release wants a machine-readable format. Add `render()` while keeping `label()` with the old output as in Section 16.4. Old consumers still compile and receive `BOOK: 5000 cents`; new consumers can adopt the new API.

Checks to run:

- `PriceQuoteTest` preserves `label()`.
- `QuoteFactoryTest` and `InvoiceCliTest` pass.
- External consumers built against the older artifact still run.
- API diff tool confirms no accidental removal of public members.
- Behavioral/documentation changes are clearly published.

### 23.2. Contract-Breaking Change: Removing `label()`

If `label()` is deleted while `QuoteFactory` still calls it, compilation fails with an error such as:

```text
cannot find symbol
  symbol:   method label()
  location: class demo.contract.api.PriceQuote
```

This is an **illustrative error sample**, not a live captured log. Never “fix” it simply by bumping the POM version or deleting tests. Decide between:

- Keeping an adapter/deprecation if a compatible release is intended.
- Or releasing a breaking contract/version and migrating consumers per plan.
- Checking binary consumers still running the older version.

If the API involves serialization or data external to Java, add corresponding checks; Maven version metadata does not guarantee wire compatibility.

## 24. CI Gate for a Version Synchronization

A safe pipeline:

```text
Check out exact commit, confirm clean working tree
          │
          ▼
Choose lockstep or independent version policy
          │
          ▼
Run Versions Plugin or reviewed CI-friendly config change
          │
          ▼
git diff: parent versions + dependencyManagement + module references
          │
          ▼
mvn -B clean verify across full Reactor
          │
          ▼
Reactor Summary + Surefire XML + dependency resolution checks
          │
          ▼
API/ABI diff against published artifact + consumer contract tests
          │
          ▼
Install to staging repo, inspect actual POM/JAR
          │
          ▼
Consumer-from-repository smoke test, security/provenance checks
          │
          ▼
Publish per policy and record version/commit/artifact checksum
```

Maven does not perform all of these steps automatically from a single `versions:set`. The demo provides tests showing how to QA versions; production pipelines must add system-appropriate verifications.

### 24.1. Never Use a Stale Local Repository as Sole Evidence

An old `contract-api:1.2.0-SNAPSHOT` in `~/.m2` can hide an out-of-sync consumer POM or feed tests bytes that do not match the current working tree. When verifying internal dependencies after a change, run the Reactor from source at the same commit, then check dependency tree/effective POM and artifact bytes.

`mvn clean` only deletes build outputs inside the project; **it does not wipe the local Maven repository**. Thus, “already ran clean” is insufficient if a dependency resolved outside the Reactor from a stale SNAPSHOT.

### 24.2. `-fae` and Unverified Failures

If running:

```bash
mvn -B -fae clean verify
```

Maven may continue building independent modules after one module fails, yet downstream modules of the failed module get marked `SKIPPED`. Never count skipped as passed. CI must report clearly which modules actually ran tests and which lack passing evidence.

### 24.3. What to Record in Review Evidence?

- Old/new version policy and rationale for change.
- List of modified POMs/module metadata.
- Maven/JDK/plugin versions and source commit.
- `clean verify` results, test counts, failures/skips.
- Dependency tree and resolved conflicts.
- API compatibility report and consumer integration results.
- Final POM/JAR, repository location, and checksums.
- Rollback path, release tag, and approvers per process.

This evidence prevents shipping a “green” build whose published artifacts are unusable by external consumers.

## 25. Troubleshooting

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `Non-resolvable parent POM` after bump | Child still points to old parent version | Check `<parent><version>` and `relativePath`; consider `versions:update-child-modules` if applicable |
| `Could not find artifact contract-api:1.2.0-SNAPSHOT` | Dependency version still old | Inspect `dependencyManagement`, explicit versions, and effective POM |
| `Could not find artifact contract-api:1.3.0-SNAPSHOT` | Module not built/installed, repo lacks artifact | Inspect Reactor selection and repository resolution |
| Root bumped version yet module stays 1.2 | Child has its own `<version>` or broken parent inheritance | Inspect POM and `versions:set` output |
| Wrong dependency graph after bump | Version overridden outside management | Run `effective-pom`/`dependency:tree` |
| Maven build PASSES yet old consumer fails compile | Public method/constructor changed | Diff before/after API; add adapter or migrate |
| Java runs then throws `NoSuchMethodError` | Old binary consumer meets new API missing method | Inspect runtime classpath/ABI and loaded artifacts |
| Java compiles yet business output changed | Behavioral contract changed | Add golden/contract tests and review semantics |
| External consumer outside Reactor fails to resolve POM | Parent/BOM unpublished or POM holds CI-friendly placeholders | Inspect deployed POM; flatten on Maven 3 when needed |
| `versions:set` creates backups | Default `generateBackupPoms=true` | Review backups; commit/revert per policy |
| Changed `${revision}` yet inter-module dependency fails | Inappropriate placeholder in dependency version | Follow Maven CI-friendly guide; use `${project.version}` |
| Invalid POM using `${customVersion}` as project version | Maven CI-friendly supports only special names | Use `${revision}`/`${sha1}`/`${changelist}` properly |
| BOM imported yet classes do not appear | BOM only manages versions, adds no dependencies | Declare actual `<dependency>` |
| Two transitive versions coexist in graph | Mediation and management misaligned | Read `dependency:tree`; use Enforcer |
| Local PASSES yet CI resolves different version | Stale SNAPSHOT, differing settings/repositories/profiles | Inspect source/artifact bytes and dependency graph |
| Changing plugin version during project bump breaks build | Mixed unrelated goals in one change | Split plugin/dependency upgrade into separate PR |
| Tested only `contract-api` yet `pricing-core` broke | Downstream consumers not run | Run `-pl :contract-api -amd` or full Reactor |
| Independent module forced onto wrong version | Wrongly applied lockstep to independent release policy | Design independent versions and aligned BOM |
| Maven 4 behaves differently from Maven 3 | Model 4.1.0 and subproject resolution differ | Follow docs for exact Maven version and test consumer POM |
| `release:prepare` altered SCM/tags unexpectedly | Treated Release Plugin as a dry experiment | Run on test branches and follow release workflow |
| Stale XML test reports remain on disk | Workspace/test subset not cleaned | Compare Reactor Summary and fresh reports |
| Dependency type/classifier dropped under management | BOM/management entry failed to match special artifact | Inspect `type`/`classifier`/`scope` of entry |

## 26. Self-Check Questions

**1.** Why can four modules sharing version `1.3.0` still be incompatible?

Because Maven synchronizes artifact metadata without guaranteeing that public signatures, binary linkage, business behavior, or external protocols stayed compatible.

**2.** Does `dependencyManagement` put `contract-api` onto `standalone-tool`'s classpath?

No. A module must declare an actual `<dependency>`, and the classpath depends on scope and transitivity.

**3.** In the sample project, why can `invoice-cli` use `pricing-core` without declaring a version?

Because parent `dependencyManagement` manages `pricing-core`'s version via `${project.version}`; `invoice-cli` still must declare the dependency on `pricing-core`.

**4.** Should an independent module be bumped from `2.3.1` to `4.1.0` just because an app consumer is `4.1.0`?

No. Independent versions must follow each artifact's own release/compatibility contract. Matching numbers are unnecessary.

**5.** Why must you inspect the installed/deployed POM when using `${revision}` on Maven 3?

Because a published consumer POM must not retain unresolved placeholders in a way consumer Maven builds cannot process. Maven docs recommend Flatten Plugin.

**6.** Does a passing `mvn clean verify` prove binary compatibility with consumers compiled against an older version?

No. You must compare ABI/API and, when needed, run old compiled consumers against the new artifact. Tests inside the current Reactor may have been updated alongside the provider.

**7.** Why does `versions:set` not replace reviewing `git diff`?

The goal updates multiple POM references without understanding release policy or business contracts. The diff catches unintended version overrides, wrong parents, and other config edits.

## 27. Checklist Before Accepting a Version Sync

- [ ] Decided between lockstep release train vs. independent module versions?
- [ ] Root project version, child parent versions, and module own versions align per policy?
- [ ] Inter-module dependencies target the right artifacts/versions with no stale literals?
- [ ] `dependencyManagement` manages versions without dropping actual `<dependencies>`?
- [ ] BOM and property versions changed only after compatibility review?
- [ ] No accidental upgrades to compiler/test/runtime dependencies outside scope?
- [ ] `versions:set`/`update-child-modules` run in an environment with backups/VCS review?
- [ ] `git diff` contains only authorized edits?
- [ ] `mvn -B clean verify` passes across the full Reactor on the chosen commit/JDK?
- [ ] Downstream consumers have appropriate compile/test QA?
- [ ] No FAIL/SKIPPED erroneously counted as PASS?
- [ ] Dependency tree/effective POM and Maven repositories do not resolve stale artifacts?
- [ ] API/ABI diff against published artifacts reviewed?
- [ ] Behavioral, serialization, and HTTP/data contracts remain compatible or have a migration plan?
- [ ] If CI-friendly on Maven 3, Flatten Plugin and published POMs verified?
- [ ] Parent/BOM POMs also resolvable by consumers after install/deploy?
- [ ] SNAPSHOT/release repository policies, checksums, provenance, and rollback path in place?
- [ ] For breaking changes, version contract and migration notes clearly published?

**Conclusion:** proper Maven version synchronization keeps **GAVs, parents, `dependencyManagement`, inter-module resolution, and published POMs** consistent. On a shared release train, parent inheritance and centralized dependency management prevent drift, and Versions Maven Plugin streamlines synchronized edits. Yet matching version numbers do not equal a compatibility contract. Combine **full Reactor builds, downstream consumer tests, dependency trees, API/ABI diffs, and inspection of actually published artifacts** to ensure synchronization never breaks consumers.

### Official Documentation

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Maven CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Maven 4 Multi-Subproject Guide](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
- [MojoHaus Versions Maven Plugin — versions:set](https://www.mojohaus.org/versions/versions-maven-plugin/set-mojo.html)
- [MojoHaus Versions Maven Plugin — update-child-modules](https://www.mojohaus.org/versions/versions-maven-plugin/examples/update-child-modules.html)
- [MojoHaus Maven Flatten Plugin — Usage](https://www.mojohaus.org/flatten-maven-plugin/usage.html)
- [Apache Maven Enforcer — dependencyConvergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html)
- [Apache Maven Release Plugin — Usage](https://maven.apache.org/components/maven-release/maven-release-plugin/)
