# Designing Parent, BOM, and Multi-Module Applications with Apache Maven

## 1. Objectives of This Comprehensive Practice

As a Java application grows, keeping every class in one Maven project and repeating dependency versions across multiple `pom.xml` files becomes hard to maintain. Maven has three related mechanisms that are **not synonymous**:

1. **Parent POM (inheritance):** standardizes Java properties, plugin versions, plugin configurations, and build policies inherited by child projects.
2. **BOM (Bill of Materials):** publishes a consistent catalog of versions inside `<dependencyManagement>` that other projects can **import**, even without inheriting the publisher's parent POM.
3. **Multi-module Reactor (aggregation):** gathers modules using `<modules>` so Maven orders and builds related projects according to dependency relationships.

This exercise builds a **Java 17 + Maven 3.9.x (POM model 4.0.0)** system consisting of:

- A standalone BOM `edu.demo:commerce-bom:1.0.0`.
- A combined parent and aggregator `edu.demo:commerce-parent:1.0.0`.
- Three modules: `commerce-api`, `pricing-engine`, `checkout-app`.
- A consumer that **does not inherit from parent**, only importing the BOM and consuming two library modules from the Maven repository.
- JUnit Jupiter 5 tests: **3 tests in API, 2 in engine, 2 in app, 2 in consumer**.
- Build, install, run, and version/scope verification commands.
- Deliberate error tests and an ordered CI/release procedure.

**Target outcome:** a single Maven Reactor build compiles/packages the modules in the proper order, the modules share library versions without copying versions into every POM, and an independent consumer resolves **JAR + POM + BOM + parent POM** from a valid repository.

This lesson prioritizes a design that **runs from clean source**, rather than placing illustrative XML snippets side by side without a clear build chain.

## 2. Accurately Distinguishing Parent, Aggregator, and BOM

| Concept | Where does it live? | Effect | What does it NOT do automatically? |
| --- | --- | --- | --- |
| Parent POM | Child declares `<parent>` | Inherits properties, dependency/plugin management, and appropriate config | Does not automatically add all siblings to classpath |
| Aggregator | Root declares `<modules>` | Groups modules into one Reactor build | Does not create dependency relationships just from being co-listed |
| BOM | `packaging=pom` POM with `<dependencyManagement>` | Manages versions of declared dependencies | Does not pull every JAR in the BOM onto the classpath |
| Module dependency | Child has `<dependencies>` pointing to another GAV | Adds classpath relation and creates a Reactor ordering edge | Does not manage compiler/surefire plugins |
| Plugin management | Parent has `<pluginManagement>` | Standardizes plugin versions/default config | Does not automatically trigger every custom plugin goal |
| Project dependency management | Parent/BOM has `<dependencyManagement>` | Manages GAV/version/scope when a dependency is used | Does not create a new direct dependency |

**Accurate mental model:**

- "Build together" = **aggregation**.
- "Inherit build standards" = **parent**.
- "Share dependency versions" = **`dependencyManagement`/BOM**.
- "Use each other's classes" = **real dependency inside `<dependencies>`**.

One POM can serve as both parent and aggregator. However, **a BOM does not need to be a parent**, and a good consumer-facing BOM can be released independently to avoid forcing consumers to inherit the publisher's entire build configuration.

## 3. Architecture of the Example

Complete practice project layout:

```text
commerce-lab/
├── commerce-bom/
│   └── pom.xml
├── commerce-parent/
│   ├── pom.xml
│   ├── commerce-api/
│   │   ├── pom.xml
│   │   ├── src/main/java/edu/demo/api/Product.java
│   │   └── src/test/java/edu/demo/api/ProductTest.java
│   ├── pricing-engine/
│   │   ├── pom.xml
│   │   ├── src/main/java/edu/demo/pricing/PriceFormatter.java
│   │   └── src/test/java/edu/demo/pricing/PriceFormatterTest.java
│   └── checkout-app/
│       ├── pom.xml
│       ├── src/main/java/edu/demo/app/CheckoutApp.java
│       └── src/test/java/edu/demo/app/CheckoutAppTest.java
└── standalone-client/
    ├── pom.xml
    ├── src/main/java/edu/demo/client/ClientApp.java
    └── src/test/java/edu/demo/client/ClientAppTest.java
```

**Maven Reactor Relationships:**

```text
commerce-parent (packaging=pom)
      |
      +-- commerce-api
      |         |
      |         v
      +-- pricing-engine  (depends on commerce-api)
      |         |
      |         v
      +-- checkout-app   (depends on commerce-api + pricing-engine)

commerce-bom   (separate POM, built/installed first)
      |
      +---- imported by commerce-parent
      +---- imported by standalone-client

standalone-client (independent POM, built after install)
      |
      +---- dependency: commerce-api
      +---- dependency: pricing-engine
```

**Intentional cycle avoidance:** the BOM is kept in a **separate project outside the Reactor** and **installed first**. The root parent imports the BOM already present in the repository, and then modules inside the Reactor resolve one another. Thus the example does not rely on a Maven 3 build importing an uninstalled BOM that is being built in the same Reactor. In another system with its own publication pipeline, a BOM could be designed as an independently released module; you still must respect resolution order and published metadata.

## 4. Versions, Environment Requirements, and Conventions

The example uses:

- Maven **3.9.x**; Maven 4 can build POM model `4.0.0` when plugins and JDK are compatible, but **Maven 4 is not required** in this lesson.
- JDK **17+** with `maven.compiler.release=17`.
- Maven Compiler Plugin `3.13.0`.
- Maven Surefire Plugin `3.2.5`.
- Maven Resources Plugin `3.3.1`, Clean Plugin `3.3.2`, JAR Plugin `3.4.2`, Install Plugin `3.1.2`.
- JUnit Jupiter `5.10.2`.
- Apache Commons Lang `3.14.0`, genuinely used by the engine code.

Versions are chosen to pin the exercise, **not claiming to be the latest** or suitable for every security baseline. If your organization's project uses a different BOM, mirror, or JDK policy, pick approved versions and re-test the entire build.

GAV names in the example:

| Role | GAV | Packaging |
| --- | --- | --- |
| BOM | `edu.demo:commerce-bom:1.0.0` | `pom` |
| Parent + aggregator | `edu.demo:commerce-parent:1.0.0` | `pom` |
| API module | `edu.demo:commerce-api:1.0.0` | `jar` |
| Engine module | `edu.demo:pricing-engine:1.0.0` | `jar` |
| App module | `edu.demo:checkout-app:1.0.0` | `jar` |
| External consumer | `edu.demo:standalone-client:1.0.0` | `jar` |

**Use exact GAVs** in the BOM and child POMs. A single-character typo in `artifactId` can make Maven look for a different artifact or report a missing dependency.

## 5. Designing the Standalone BOM

File `commerce-bom/pom.xml` is a **project with no Java source**. It records centralized versions for sibling artifacts and external libraries:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>edu.demo</groupId>
    <artifactId>commerce-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>edu.demo</groupId>
                <artifactId>commerce-api</artifactId>
                <version>1.0.0</version>
            </dependency>
            <dependency>
                <groupId>edu.demo</groupId>
                <artifactId>pricing-engine</artifactId>
                <version>1.0.0</version>
            </dependency>
            <dependency>
                <groupId>edu.demo</groupId>
                <artifactId>checkout-app</artifactId>
                <version>1.0.0</version>
            </dependency>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.14.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

### 5.1. Why Does the BOM Have No `<parent>`?

In this practical design, the BOM **intentionally does not inherit** from `commerce-parent`. When a consumer only wants the version catalog, Maven does not have to fetch the BOM's build parent POM as well. Thus the BOM can be installed or deployed **before** the parent, avoiding a circular dependency:

```text
BOM → parent?    (NO, in this example)
Parent → import BOM    (YES)
```

A BOM in a real system **can** have a valid parent, in which case the entire parent chain must be published and resolvable by consumers. Keeping it standalone makes the demo clearer and more portable.

### 5.2. Why Does the BOM Only Contain `dependencyManagement`?

`<dependencyManagement>` **does not automatically pull** `commerce-api`, `pricing-engine`, Commons Lang, or JUnit onto the classpath of a project importing the BOM. It only supplies **version metadata** when a project declares a real dependency.

For instance, a consumer after importing the BOM can write:

```xml
<dependency>
    <groupId>edu.demo</groupId>
    <artifactId>pricing-engine</artifactId>
</dependency>
```

Maven takes version `1.0.0` from the BOM, **only** because the consumer has this dependency. Without declaring it, `pricing-engine` does not appear automatically.

### 5.3. Why Does the BOM Use `packaging=pom` in Maven 3?

This is the standard BOM syntax for Maven 3 / POM model `4.0.0`. Maven 4 model `4.1.0` adds `packaging=bom` in the build model, which is not needed to demonstrate a BOM importable by Maven 3. When releasing a new BOM with Maven 4, you still must check **consumer POM** compatibility.

## 6. Importing the BOM into the Parent/Aggregator

File `commerce-parent/pom.xml` uses two different mechanisms:

- `<modules>` for **Reactor aggregation**.
- `<dependencyManagement>` with `scope=import`, `type=pom` to **import the BOM**.

Complete POM:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>edu.demo</groupId>
    <artifactId>commerce-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>commerce-api</module>
        <module>pricing-engine</module>
        <module>checkout-app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>edu.demo</groupId>
                <artifactId>commerce-bom</artifactId>
                <version>1.0.0</version>
                <type>pom</type>
                <scope>import</scope>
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
            </plugins>
        </pluginManagement>
    </build>
</project>
```

### 6.1. Why Not Put JUnit into the Root's `<dependencies>`?

If the root parent declares JUnit inside regular `<dependencies>`, child modules **inherit a real dependency** via Maven inheritance; this can give every child JUnit even if unused.

In this example the parent **only imports the BOM into `dependencyManagement`**, while modules decide which dependencies they need. Only modules with tests declare the JUnit test dependency, keeping classpaths cleaner.

### 6.2. `pluginManagement` vs. `plugins`

`<pluginManagement>` specifies **default versions/configurations** for plugins when they are used. For child modules with `jar` packaging, default lifecycle goals such as Compiler, Surefire, and JAR Plugin are bound by Maven, so they inherit the managed configuration/versions.

However, if there is a custom plugin goal outside the default lifecycle, it **does not run automatically** just because it appears in `pluginManagement`. You must declare the plugin explicitly under `<build><plugins>` with the appropriate execution/goal.

### 6.3. The Parent Must Not Import a BOM from "Itself"

Because `commerce-bom` lives outside the `commerce-parent` Reactor, the BOM is installed before Maven begins constructing the effective POMs of parent/children. Maven 3 does not have to resolve a new BOM that exists only as an uninstalled source module inside the same Reactor.

**Mandatory build sequence for this lab:** BOM install → parent Reactor install → consumer verify.

## 7. API Module: POM Configuration

File `commerce-parent/commerce-api/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>edu.demo</groupId>
        <artifactId>commerce-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>commerce-api</artifactId>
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

`<parent>` declares the **full GAV**; the child does not repeat `groupId=edu.demo` or `version=1.0.0`. `relativePath` helps Maven find the parent source POM when the full repository is checked out. The BOM imported in the parent supplies JUnit version 5.10.2 to the child.

**Note:** `relativePath=../pom.xml` is an inheritance relationship, **not** a way to add another module's sources to the compile classpath.

## 8. Java 17 API: `Product.java`

File `commerce-parent/commerce-api/src/main/java/edu/demo/api/Product.java`:

```java
package edu.demo.api;

public record Product(String sku, long cents) {

    public Product {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku required");
        }
        if (cents < 0) {
            throw new IllegalArgumentException("negative cents");
        }
    }
}
```

`record` is modern Java syntax supported at `release=17`. The compact constructor checks invariants: non-blank SKU and non-negative price. `Product` has no dependency on Commons Lang; the API module can be used standalone with just the JDK.

### 8.1. API Unit Tests

File `commerce-parent/commerce-api/src/test/java/edu/demo/api/ProductTest.java`:

```java
package edu.demo.api;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ProductTest {

    @Test
    void storesProductData() {
        Product product = new Product(" tea ", 2500);
        assertEquals(" tea ", product.sku());
        assertEquals(2500L, product.cents());
    }

    @Test
    void rejectsBlankSku() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> new Product("  ", 100));
        assertEquals("sku required", error.getMessage());
    }

    @Test
    void rejectsNegativePrice() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> new Product("tea", -1));
        assertEquals("negative cents", error.getMessage());
    }
}
```

**API expectation: 3 tests, 0 failures, 0 errors, 0 skipped.** The `Product(" tea ", 2500)` case preserves whitespace in the SKU; SKU normalization belongs to the engine in the next section, avoiding unrecorded data mutation in the API.

## 9. `pricing-engine` Module: POM and Properly Scoped Dependencies

File `commerce-parent/pricing-engine/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>edu.demo</groupId>
        <artifactId>commerce-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>pricing-engine</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>edu.demo</groupId>
            <artifactId>commerce-api</artifactId>
        </dependency>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

This is **where all three mechanisms connect**:

- **Inheritance:** the child receives compiler release and plugin configuration from the parent.
- **BOM:** dependency entries omit `<version>` because the parent imports the BOM managing `commerce-api=1.0.0`, Commons Lang 3.14.0, and JUnit 5.10.2.
- **Reactor:** because `pricing-engine` has a real dependency on `commerce-api`, Maven builds API before engine.

If the parent only had `<module>commerce-api</module>` without `pricing-engine` **declaring `<dependency>`** on API, the engine's Java compiler would not automatically see `edu.demo.api.Product`.

## 10. Pricing Logic Using a Real External Dependency

File `commerce-parent/pricing-engine/src/main/java/edu/demo/pricing/PriceFormatter.java`:

```java
package edu.demo.pricing;

import java.util.Locale;
import edu.demo.api.Product;
import org.apache.commons.lang3.StringUtils;

public final class PriceFormatter {
    private PriceFormatter() {
    }

    public static String format(Product product) {
        String normalized = StringUtils.upperCase(
                StringUtils.trimToEmpty(product.sku()),
                Locale.ROOT);
        return "SKU " + normalized + ": "
                + product.cents() + " cents";
    }
}
```

`PriceFormatter` uses **two distinct APIs**:

1. `edu.demo.api.Product` from sibling `commerce-api` **already declared by the engine**.
2. `org.apache.commons.lang3.StringUtils` from Commons Lang **managed by the BOM** and explicitly declared as a dependency by the engine.

Stdout when evaluating the Java expression:

```java
PriceFormatter.format(new Product(" tea ", 2500))
```

returns:

```text
SKU TEA: 2500 cents
```

This is an **illustrative expression**, not a standalone runnable Java file. `CheckoutApp` later has `main`.

### 10.1. Engine Tests

File `commerce-parent/pricing-engine/src/test/java/edu/demo/pricing/PriceFormatterTest.java`:

```java
package edu.demo.pricing;

import edu.demo.api.Product;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceFormatterTest {

    @Test
    void normalizesSku() {
        assertEquals("SKU TEA: 2500 cents",
                PriceFormatter.format(new Product(" tea ", 2500)));
    }

    @Test
    void supportsZeroCents() {
        assertEquals("SKU BOOK: 0 cents",
                PriceFormatter.format(new Product("book", 0)));
    }
}
```

**Engine has 2 JUnit tests.** If you remove the Commons Lang dependency or mistakenly give it `test` scope, main compilation of `PriceFormatter` fails. If engine does not declare `commerce-api`, the Java compiler cannot find class `Product`.

## 11. `checkout-app` Module: Directly Depending on Both API and Engine

File `commerce-parent/checkout-app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>edu.demo</groupId>
        <artifactId>commerce-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>checkout-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>edu.demo</groupId>
            <artifactId>commerce-api</artifactId>
        </dependency>
        <dependency>
            <groupId>edu.demo</groupId>
            <artifactId>pricing-engine</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Why does the app declare **both API and engine directly**? Because app source imports `Product` and `PriceFormatter` directly. `Product` could also arrive transitively via engine, but relying on transitivity for directly used APIs makes code brittle if engine changes its dependency graph. Maven recommends directly declaring libraries that source uses directly.

Because the app does not import `StringUtils`, it **does not need to declare Commons Lang directly**. At runtime, Commons Lang arrives via engine's transitive dependency under compile/runtime scope, provided engine's published POM has proper metadata.

## 12. Java Application with `main()` and Tests

File `commerce-parent/checkout-app/src/main/java/edu/demo/app/CheckoutApp.java`:

```java
package edu.demo.app;

import edu.demo.api.Product;
import edu.demo.pricing.PriceFormatter;

public final class CheckoutApp {
    private CheckoutApp() {
    }

    public static String receipt(String sku, long cents) {
        Product product = new Product(sku, cents);
        return "CHECKOUT => " + PriceFormatter.format(product);
    }

    public static void main(String[] args) {
        System.out.println(receipt(" tea ", 2500));
    }
}
```

Once the project is compiled and the runtime classpath is correct, the **exact stdout of Java `main` alone** is:

```text
CHECKOUT => SKU TEA: 2500 cents
```

Note: Maven JAR Plugin creates a **normal** JAR, not a fat JAR. Hence `java -jar checkout-app-1.0.0.jar` is **not** a valid demo unless `Main-Class` is declared and dependencies are bundled/supplied. The run commands below use **Maven Exec Plugin runtime classpath** to avoid this mistake.

File `commerce-parent/checkout-app/src/test/java/edu/demo/app/CheckoutAppTest.java`:

```java
package edu.demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckoutAppTest {

    @Test
    void createsCheckoutReceipt() {
        assertEquals("CHECKOUT => SKU TEA: 2500 cents",
                CheckoutApp.receipt(" tea ", 2500));
    }

    @Test
    void createsZeroPriceReceipt() {
        assertEquals("CHECKOUT => SKU BOOK: 0 cents",
                CheckoutApp.receipt("book", 0));
    }
}
```

**Checkout app has 2 JUnit tests.**

## 13. Ordered Build Script in Bash

Run from `commerce-lab/` on Linux/macOS. Requires Maven 3.9.x / JDK 17+ and access to Maven Central or an authorized mirror.

Create a **dedicated local Maven repository** to prove install ordering and avoid affecting the user's cache:

```bash
REPO="$(mktemp -d)"

# 1. Publish the version catalog into this test local repository.
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f commerce-bom/pom.xml clean install

# 2. Build the full Reactor: parent + 3 modules, then install artifacts.
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f commerce-parent/pom.xml clean install

# 3. Independent consumer resolves the BOM and libraries from the newly installed repository.
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f standalone-client/pom.xml clean verify
```

Step 3 requires **the consumer files created per Sections 15–17**. Bash variables persist only within the same shell; if you open another terminal, `$REPO` will no longer hold its previous value.

Expected order of events:

1. BOM `commerce-bom:1.0.0` is installed as a POM artifact, **creating no Java JAR**.
2. Parent `commerce-parent:1.0.0` reads the BOM from the newly installed repository; the Reactor builds `commerce-api` → `pricing-engine` → `checkout-app` per actual dependencies.
3. `clean install` runs module tests, packages JARs, and installs both the parent POM and modules.
4. The consumer in a project **outside the parent Reactor** reads the BOM and published POM/JARs by GAV without using sibling projects' `target/classes`.

**Do not run `mvn deploy` to production** in this exercise. `install` only stores artifacts in the test session's local repository.

### 13.1. If You Only Want to Check Modules Without Installing

After the BOM has been installed, you can run:

```bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f commerce-parent/pom.xml clean verify
```

This is enough to verify Reactor compile/test/package, though it **does not yet install** API/engine/parent POM for the standalone consumer to run. When testing independently, run `install` or publish to a staging repository first.

### 13.2. Why Build the BOM First?

Maven must resolve the BOM while **building the parent's model**, before compiler/tests run. A standalone BOM can be installed even when the JARs whose versions it manages have not yet been built, because `dependencyManagement` **does not download all managed JARs** just to import the catalog.

If you run the parent build before the BOM exists in a local/remote repo, Maven typically reports:

```text
Non-resolvable import POM: edu.demo:commerce-bom:pom:1.0.0
```

This is a **model resolution error**, not a Java import error, and must not be "fixed" by deleting unit tests. The proper solution is publishing the BOM first or referencing a BOM version already released by the organization.

## 14. Running on Windows PowerShell

From `commerce-lab/`, create an isolated Maven local repository:

```powershell
$repo = Join-Path $env:TEMP (
    'commerce-lab-m2-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $repo | Out-Null

mvn -B -ntp "-Dmaven.repo.local=$repo" `
    -f commerce-bom/pom.xml clean install
if ($LASTEXITCODE -ne 0) {
    throw 'BOM install failed'
}

mvn -B -ntp "-Dmaven.repo.local=$repo" `
    -f commerce-parent/pom.xml clean install
if ($LASTEXITCODE -ne 0) {
    throw 'Parent Reactor install failed'
}

mvn -B -ntp "-Dmaven.repo.local=$repo" `
    -f standalone-client/pom.xml clean verify
if ($LASTEXITCODE -ne 0) {
    throw 'Independent consumer verify failed'
}
```

`Guid.NewGuid()` prevents reusing an old repo containing stale test versions. **Do not delete** `~/.m2/repository` to reset the exercise; a separate repo avoids impacting other projects' builds. If using Maven Wrapper, replace `mvn` consistently with the wrapper command **for all three invocations** and verify the real version.

PowerShell uses backticks for line continuation; the backtick must be the last character on the line with no trailing spaces. Do not use Bash `\` line continuation in PowerShell.

## 15. Independent Consumer: Importing the BOM Without Inheriting Parent

File `standalone-client/pom.xml` **does not** contain `<parent>edu.demo:commerce-parent...</parent>`. The consumer only needs the version catalog and its own dependencies:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>edu.demo</groupId>
    <artifactId>standalone-client</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>edu.demo</groupId>
                <artifactId>commerce-bom</artifactId>
                <version>1.0.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>edu.demo</groupId>
            <artifactId>commerce-api</artifactId>
        </dependency>
        <dependency>
            <groupId>edu.demo</groupId>
            <artifactId>pricing-engine</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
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
</project>
```

### 15.1. Why Does the Consumer Need to Pin Plugin Versions Itself?

A BOM manages **project dependencies**, not Maven Compiler, Surefire, or JAR Plugins. Because the consumer does not inherit the parent, it must pin its own build plugins (or inherit a separate parent/organizational build policy).

This is an **intentional design boundary**: a company can let consumers use its version catalog without **forcing them to adopt the publisher's compiler level, test runner, and plugin policy**.

### 15.2. Why Does Importing a BOM Not "Import the Parent POM" for the Consumer?

`<dependencyManagement>` with `type=pom`/`scope=import` imports **managed dependency entries** from the BOM. It **does not** turn the BOM into a parent to inherit `<build><plugins>`, `<modules>`, or arbitrary project properties in the sense of parent inheritance.

However, published JAR modules may declare **their own parent** inside their POMs. When resolving `pricing-engine`, Maven may still need to fetch `commerce-parent:1.0.0` to build that artifact's effective dependency model. That is a requirement of **transitive artifact metadata resolution**, not the consumer directly inheriting the parent.

## 16. Java Consumer: Calling the Installed Modules

File `standalone-client/src/main/java/edu/demo/client/ClientApp.java`:

```java
package edu.demo.client;

import edu.demo.api.Product;
import edu.demo.pricing.PriceFormatter;

public final class ClientApp {
    private ClientApp() {
    }

    public static String message() {
        return "CONSUMER => " + PriceFormatter.format(
                new Product(" sugar ", 175));
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Stdout **of the Java program alone**:

```text
CONSUMER => SKU SUGAR: 175 cents
```

Because the consumer calls both `Product` and `PriceFormatter`, it declares **both API and engine** directly. Commons Lang is not imported directly in the consumer's source, so it arrives via `pricing-engine`'s runtime dependency.

## 17. JUnit Tests of the Independent Consumer

File `standalone-client/src/test/java/edu/demo/client/ClientAppTest.java`:

```java
package edu.demo.client;

import edu.demo.api.Product;
import edu.demo.pricing.PriceFormatter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ClientAppTest {

    @Test
    void consumesInstalledLibraries() {
        assertEquals("CONSUMER => SKU SUGAR: 175 cents",
                ClientApp.message());
    }

    @Test
    void usesPricingEngineWithDirectApi() {
        assertEquals("SKU PEN: 0 cents",
                PriceFormatter.format(new Product(" pen ", 0)));
    }
}
```

**The consumer has 2 tests.** They are compiled/run in **a different Maven project**. If the `pricing-engine` JAR is absent from the repository or its published POM lacks valid parent/dependency metadata, the consumer can fail even though the producer Reactor `verify` passed.

### 17.1. Do Not Confuse Maven Reactor Tests with Consumer Tests

There are two separate runs:

```text
Producer: commerce-parent Reactor
  commerce-api:    3 tests
  pricing-engine:  2 tests
  checkout-app:    2 tests
  ------------------------
  Total:           7 tests

Consumer: standalone-client
  ClientAppTest:   2 tests
```

**Total of 9 tests across two Maven invocations**, not a single Surefire report containing 9 tests.

## 18. Running Java `main` with the Proper Maven Runtime Classpath

After `clean install` of producer and `clean verify` of consumer, you can run the app via **Exec Maven Plugin** so you don't manually build a classpath missing Commons Lang.

Bash — using the same `$REPO`:

```bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f commerce-parent/checkout-app/pom.xml \
    org.codehaus.mojo:exec-maven-plugin:3.3.0:java \
    -Dexec.mainClass=edu.demo.app.CheckoutApp \
    -Dexec.classpathScope=runtime
```

Java main prints:

```text
CHECKOUT => SKU TEA: 2500 cents
```

For the consumer:

```bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f standalone-client/pom.xml \
    org.codehaus.mojo:exec-maven-plugin:3.3.0:java \
    -Dexec.mainClass=edu.demo.client.ClientApp \
    -Dexec.classpathScope=runtime
```

Java main prints:

```text
CONSUMER => SKU SUGAR: 175 cents
```

Maven console also prints `[INFO]` and `BUILD SUCCESS`; **do not treat those two strings as the verbatim full Maven stdout**. `exec.classpathScope=runtime` uses the project runtime dependency graph, verifying that Commons Lang was pulled transitively.

PowerShell (with `$repo` still in shell):

```powershell
mvn -B -ntp "-Dmaven.repo.local=$repo" `
    -f commerce-parent/checkout-app/pom.xml `
    org.codehaus.mojo:exec-maven-plugin:3.3.0:java `
    -Dexec.mainClass=edu.demo.app.CheckoutApp `
    -Dexec.classpathScope=runtime
if ($LASTEXITCODE -ne 0) { throw 'Checkout run failed' }

mvn -B -ntp "-Dmaven.repo.local=$repo" `
    -f standalone-client/pom.xml `
    org.codehaus.mojo:exec-maven-plugin:3.3.0:java `
    -Dexec.mainClass=edu.demo.client.ClientApp `
    -Dexec.classpathScope=runtime
if ($LASTEXITCODE -ne 0) { throw 'Consumer run failed' }
```

These `exec:java` commands are **post-build smoke tests**; they do not replace JUnit tests and do not turn a plain JAR into an executable/fat JAR.

## 19. Verifying Maven Reactor and Build Order

When running:

```bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f commerce-parent/pom.xml clean verify
```

the Reactor processes:

```text
commerce-parent    (pom)
commerce-api       (jar)
pricing-engine     (jar; depends on commerce-api)
checkout-app       (jar; depends on api + engine)
```

The order among the three JAR modules is **enforced by real dependencies**, not merely by the order in `<modules>`. Maven Reactor sorting inspects project dependencies and instantiated relationships. `dependencyManagement`/`pluginManagement` **do not create ordering edges**.

### 19.1. Using `-pl` and `-am` Properly

To build the app and its required modules:

```bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f commerce-parent/pom.xml \
    -pl :checkout-app -am clean verify
```

- `-pl :checkout-app`: selects the project with that `artifactId`.
- `-am`: also make, builds the **required upstream Reactor projects**.
- Without `-am`, selecting only `checkout-app` against a local repo lacking API/engine fails dependency resolution.
- `-amd`: also make dependents, builds modules **depending on the selected project**, the opposite direction of `-am`.
- `-rf`: resume from module after a build failure; ensure prior dependencies are installed or present in the reactor appropriately.

**Do not use `-pl` to "speed up" builds by skipping modules required in release QA.** Optimizing local workflow and verifying the whole system are separate goals.

### 19.2. Root vs. Standalone Module POM

Running from the `commerce-parent` root gives the Reactor the full graph. Running:

```bash
mvn -f commerce-parent/pricing-engine/pom.xml verify
```

on a single module may require `commerce-api` to already be installed in the local Maven repository; `relativePath` helps locate the parent POM, but does not automatically bring sibling modules into the Reactor. When learning multi-module builds, start explicitly with `-f commerce-parent/pom.xml` and `-pl/-am`.

## 20. Verifying Effective Versions with Dependency Plugin

After BOM install, inspect the dependency tree of `pricing-engine` using full plugin coordinates:

```bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f commerce-parent/pricing-engine/pom.xml \
    org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Running `tree` for an individual module may require `commerce-api` already installed; since Section 13 ran `clean install` on producer first, this requirement is satisfied.

Expected excerpt of the tree:

```text
edu.demo:pricing-engine:jar:1.0.0
+- edu.demo:commerce-api:jar:1.0.0:compile
+- org.apache.commons:commons-lang3:jar:3.14.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
   ... JUnit transitive test artifacts ...
```

This is a **condensed diagram**, not verbatim Maven output; in reality JUnit Platform and other transitive artifacts also appear.

Check `standalone-client`:

```bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f standalone-client/pom.xml \
    org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Expect `commerce-api:1.0.0`, `pricing-engine:1.0.0`, Commons Lang 3.14.0 via engine, and JUnit 5.10.2 in test scope.

### 20.1. Using Effective POM to Understand Inheritance and Import

```bash
mvn -B "-Dmaven.repo.local=$REPO" \
    -f commerce-parent/pricing-engine/pom.xml \
    org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

In `pricing-engine`'s effective POM, check:

- `groupId`/`version` inherited from parent.
- `maven.compiler.release=17`.
- Plugin versions/config from `pluginManagement`.
- `dependencyManagement` entries from the BOM.
- `commons-lang3`, `commerce-api`, and JUnit have **managed versions**.

`effective-pom` is the **effective build model**, whereas `dependency:tree` shows the actually resolved dependency graph. Both are useful; neither replaces the other.

### 20.2. When Local Dependency Mediation Selects Another Version

A BOM manages versions, yet a project can override a version explicitly in `<dependencies>` or receive another `dependencyManagement` policy with higher precedence. When multiple BOMs manage the same GAV, import order and direct declarations can affect the chosen version.

To avoid surprises, **do not import two BOMs with conflicting versions for the same GAV without a clear precedence rule**. Inspect the consumer's own effective POM and dependency tree rather than merely trusting "last declared BOM wins" or "nearest wins handles every case."

## 21. BOMs Do Not Manage Plugins

A common misconception:

```xml
<dependencyManagement> ... import BOM ... </dependencyManagement>
```

will **not pin Maven Compiler Plugin, Surefire Plugin, or JAR Plugin**. A BOM is a project-dependency mechanism. Build plugin versions/configurations should be placed in:

```xml
<build>
    <pluginManagement>
        <plugins>
            <!-- compiler/surefire/other plugin versions -->
        </plugins>
    </pluginManagement>
</build>
```

of the parent, or inside `<build><plugins>` of a separate consumer project.

In our example, `commerce-parent` manages plugin versions, while `commerce-bom` manages JUnit/Commons/API versions. That is a **separation of responsibilities** allowing consumers to adopt the version catalog without being forced to inherit the author's build setup.

## 22. Compile, Runtime, Test Scopes, and Transitive Dependencies

In this lab:

| Dependency | Where declared? | Scope | Consequence |
| --- | --- | --- | --- |
| API | engine POM | `compile` (default) | Engine compiles/runs with `Product` |
| Commons Lang | engine POM | `compile` (default) | Engine uses `StringUtils`; consumer gets it transitively |
| JUnit | each test module and consumer | `test` | Test-only, does not propagate as app runtime |
| Engine | app/consumer POM | `compile` (default) | Uses `PriceFormatter` |
| API | app/consumer POM | `compile` (default) | Directly uses `Product` |

A BOM can declare `<scope>` in a managed entry, but **this example lets each module choose its scope**; JUnit is always in test scope, Commons is compile since engine needs it.

If a consumer only imports the BOM with **no `<dependency>`**, it receives none of the catalog's JARs. If a consumer declares a direct dependency on engine while its source also imports `Product` directly, it should declare a direct API dependency as in the example — do not rely on transitivity even if current Maven compiles it.

### 22.1. Optional/Provided and Exclusions

When an upstream dependency is marked `optional=true`, uses `provided` scope, or has `<exclusions>`, downstream does not receive it as a normal runtime transitive dependency by default. If someone changes Commons Lang in engine to `provided`, engine's unit tests can still pass while consumer runtime fails due to missing `StringUtils`.

Thus consumer smoke tests must actually run `PriceFormatter.format`, not merely check that classes/APIs exist in a JAR.

## 23. Checking Metadata After Install: POM and JAR Are Two Distinct Artifacts

The producer command:

```bash
mvn -B -ntp "-Dmaven.repo.local=$REPO" \
    -f commerce-parent/pom.xml clean install
```

creates/installs the expected artifacts in the local Maven repo:

```text
edu/demo/commerce-parent/1.0.0/commerce-parent-1.0.0.pom
edu/demo/commerce-api/1.0.0/commerce-api-1.0.0.pom
edu/demo/commerce-api/1.0.0/commerce-api-1.0.0.jar
edu/demo/pricing-engine/1.0.0/pricing-engine-1.0.0.pom
edu/demo/pricing-engine/1.0.0/pricing-engine-1.0.0.jar
edu/demo/checkout-app/1.0.0/checkout-app-1.0.0.pom
edu/demo/checkout-app/1.0.0/checkout-app-1.0.0.jar
```

And the BOM installed in the earlier step:

```text
edu/demo/commerce-bom/1.0.0/commerce-bom-1.0.0.pom
```

These are the expected **Maven repository-style paths** for local install; real repositories may add metadata/checksum/tracking files.

**Do not look only at JARs:** the published `pricing-engine.pom` has a `<parent>` pointing to `commerce-parent`; the consumer must resolve the parent POM to construct dependency metadata. The parent in turn imports the BOM, so **both the BOM and parent POM must be present in a repository readable by the consumer**.

If you manually copy only `pricing-engine.jar` while forgetting the POM/parent/BOM, the consumer might compile some classes yet fail to receive Commons Lang transitively. Always use Maven install/deploy via the full project POM.

## 24. Real Deployment Plan: Order and Immutability

In production, `install` **does not** distribute artifacts to other machines or CI. You need `deploy` to a staging/production repository under proper permissions/approvals.

A sound release sequence for the lab's structure:

```text
BOM 1.0.0
   |
   v
Deploy BOM POM to staging repository
   |
   v
Parent + modules source build
   |
   v
Deploy parent POM, API JAR/POM, engine JAR/POM, app JAR/POM
   |
   v
Fresh consumer job using staging repository
   |
   v
Verify dependency graph, compile, tests, runtime smoke
   |
   v
Approve/promote exact QA'd candidate
```

**Important:**

- The BOM manages module GAVs 1.0.0 without necessarily downloading them when the BOM itself is built.
- Parent imports the BOM; producer CI needs the repository to contain that BOM version.
- Published child POMs contain a parent reference, so **the parent POM must also be deployed**.
- Consumer reads BOM, parent, and modules; missing any part will fail even if a developer's local cache happened to have it.
- Do not redeploy over an unchanged release version `1.0.0` once published as an immutable release.
- For SNAPSHOTs, use appropriate update policies/metadata and verify artifact provenance; do not treat matching GAVs as matching bytes.
- Store credentials in `settings.xml`/CI secret stores, never in public POMs or logs.
- Run consumer verification against a **fresh local repository** to avoid accidentally picking up stale artifacts from cache.

### 24.1. Should the BOM Share the Exact Same Version as All Modules?

The example keeps `1.0.0` for both BOM and modules for ease of learning. Real systems may use:

- **Release train:** a BOM version corresponding to a set of versions QA'd together.
- **Independent module versions:** BOM `2026.11` managing API `2.4.1`, engine `3.1.0`, and separate JUnit/Commons versions.
- **Enterprise platform BOM:** a BOM combining multiple approved libraries with upgrade and compatibility rules.

No Maven rule requires a BOM GAV to share the exact version of every artifact it manages. Version alignment is a **release policy decision**.

## 25. CI Pipeline: Staged Verification and Evidence Retention

A concise pipeline:

```text
Checkout + select JDK 17 / Maven 3.9.x
        |
        v
BOM validate/install or resolve released BOM from approved repo
        |
        v
Parent Reactor clean verify
        |
        v
Parent Reactor install/deploy staging
        |
        v
Consumer fresh-cache resolve BOM + parent + JARs
        |
        v
Consumer clean verify + runtime smoke
        |
        v
Dependency tree + published POM QA
        |
        v
Release approval
```

Evidence to retain:

| Artifact/report | What it proves |
| --- | --- |
| `commerce-api/target/surefire-reports/TEST-edu.demo.api.ProductTest.xml` | 3 tests actually ran |
| `pricing-engine/target/surefire-reports/TEST-edu.demo.pricing.PriceFormatterTest.xml` | 2 tests actually ran |
| `checkout-app/target/surefire-reports/TEST-edu.demo.app.CheckoutAppTest.xml` | 2 tests actually ran |
| `standalone-client/target/surefire-reports/TEST-edu.demo.client.ClientAppTest.xml` | 2 tests actually ran |
| Published BOM `.pom` | GAV/managed versions accurate |
| Published parent `.pom` | Parent metadata and BOM import resolve |
| Published API/engine JAR+POM | Complete classpath/metadata |
| Consumer dependency tree | Proper versions and scopes selected |
| Runtime smoke stdout | Transitive Commons Lang sufficient for engine |
| Maven/JDK version + commit | Build reproducibility |
| Repository/staging/checksum | Identifies exact candidate QA'd |

Each Surefire XML belongs to a **specific Maven project**, not a single combined 9-test file. If a module has no tests or Surefire was skipped, do not mark the whole pipeline PASS simply because `BUILD SUCCESS` appeared on one isolated run.

### 25.1. When to Use Reactor vs. Independent Consumer?

- **Reactor build** verifies inter-module dependencies within a source checkout and compile/test/package results.
- **Independent consumer** verifies published artifacts/POMs in a repository and the runtime classpath outside the checkout.
- Both checks **complement each other**; neither replaces the other.

A Reactor can supply sibling class outputs without requiring deployed artifacts; thus a green `mvn clean verify` alone does not prove published metadata/artifacts are complete.

## 26. Negative Tests: Changing One Variable and Knowing What Must Fail

Perform these experiments only on a **learning copy/branch**, without breaking real releases.

### 26.1. Running Parent Without Installing the BOM

Use a fresh local Maven repo lacking `commerce-bom:1.0.0`, then run parent. Expect **Non-resolvable import POM** because parent imports the BOM. Fix: install/deploy BOM first, rather than adding the BOM to the test classpath.

### 26.2. Having `<modules>` Only, Removing the Dependency on API

In `pricing-engine/pom.xml`, remove the `<dependency>` on `commerce-api` while keeping `import edu.demo.api.Product` in Java. Expect `package edu.demo.api does not exist` or cannot find symbol at compile time. **Aggregation does not create a classpath.**

### 26.3. Having `dependencyManagement` Only, Removing the Real Dependency

In `pricing-engine/pom.xml`, remove the Commons Lang entry from `<dependencies>` while the BOM still manages its version. The compiler will not find `StringUtils`. **Managed dependencies are not automatically added to the classpath.**

### 26.4. Switching JUnit to `compile` Scope

If JUnit in a child omits `<scope>test</scope>`, it defaults to `compile`, causing the unit testing library to leak into the main graph and potentially propagate downstream. The build may still pass, making this a **dependency hygiene QA failure**, not "correct" just because it passes.

### 26.5. Omitting the Parent POM When Publishing

Copy only `pricing-engine-1.0.0.jar` and `.pom` into a test repository without publishing `commerce-parent`/BOM. A consumer on a fresh local repo fails with `Non-resolvable parent POM`. Do not craft a stripped-down POM to hide the issue; publish the complete metadata chain or design a verified consumer POM/flatten strategy.

### 26.6. Consumer Depends on Engine Yet Lacks Commons Lang at Runtime

If the published engine POM loses its Commons Lang dependency or gets the wrong scope, the consumer may have `PriceFormatter.class` yet hit `NoClassDefFoundError` for `StringUtils` when calling the method. Consumer runtime smoke tests are a valuable check.

### 26.7. Running the App with `java -jar` When the JAR Is Not Executable

`checkout-app`'s default `jar` packaging neither bundles dependencies nor declares `Main-Class`. Failing when invoked with `java -jar` does not prove the multi-module design is wrong. Use Maven Exec Plugin or design a dedicated executable JAR with appropriate manifest/runtime dependency management.

### 26.8. Forgetting `-am` When Selecting Only `checkout-app`

In a repo where API/engine are not yet installed, `mvn -pl :checkout-app clean verify` fails resolution because only `checkout-app` is selected. Add `-am` so the Reactor builds required upstream modules; do not randomly alter `groupId`/`version`.

## 27. Real-World Errors and Diagnostic Table

| Symptom | Priority cause | Resolution |
| --- | --- | --- |
| `Non-resolvable import POM` | BOM absent from repo/mirror or GAV typo | Install/publish BOM first |
| `Non-resolvable parent POM` | Parent unpublished / wrong `relativePath` | Publish parent; check POM chain |
| `No version for dependency` | BOM not imported or GAV unmanaged | Check effective POM and BOM version |
| Compiler cannot find `Product` | Missing direct API dependency | Add `<dependencies>` to the right module |
| Compiler cannot find `StringUtils` | Missing Commons Lang or wrong scope | Inspect tree/scopes/BOM |
| Test compile missing JUnit | Missing test dependency | Declare JUnit in test scope |
| `release version 17 not supported` | Maven/compiler JDK too old | `mvn -version`, toolchains |
| 0 JUnit tests ran | Wrong Surefire discovery/config | `failIfNoTests`, TEST XML |
| API module tests PASS, app FAILS | Different graph/version or logic | Reactor summary, module reports |
| `-pl` fails to build API | Forgot `-am` | Use `-am` or install prerequisites |
| Consumer cannot resolve engine | JAR+POM not installed/deployed | Check repository/GAV |
| Consumer gets stale engine | Local cache or SNAPSHOT policy | Fresh repo, artifact provenance |
| Runtime missing Commons Lang | Engine POM fails to propagate transitive dependency | Published POM and tree |
| Parent has `<modules>` but child doesn't inherit | Child missing `<parent>` | Parent GAV in child |
| BOM import does not manage plugins | Confused `dependencyManagement`/`pluginManagement` | Pin plugins in parent/consumer |
| Used `packaging=jar` for parent | Invalid packaging for parent aggregator | Parent `packaging=pom` |
| JUnit in `compile` scope everywhere | Overly broad scope policy | JUnit test scope |
| Build green in IDE, red in CI | Different IDE JDK/Maven/settings | Wrapper + `mvn -version`, effective POM |
| Repository HTTP 401/403 | Server ID/credentials/permissions | Settings/CI secrets; do not disable TLS |
| `-o` fails on fresh repo | Artifacts not cached | Build online via approved repo |
| BOM has release version while modules are SNAPSHOT | Catalog mismatches GAV | Align version/release plan |
| Plugin version silently changes | Parent didn't pin plugin | `pluginManagement` and effective POM |
| `dependency:tree` lacks managed dependency | BOM only manages; child didn't declare | Add actual dependency |
| `jar tf` missing class | Different packaging/source roots | Compiler/JAR config, build logs |
| Consumer tests pass, staged deploy fails | Consumer relied on local install cache | Fresh-cache staging test |
| Circular project dependency | API imports engine or cyclic module deps | Separate domain API, fix graph |
| Multi-module build too slow | Building broader scope than needed | `-pl/-am` for dev, full verify for release |

### 27.1. Effective Debugging Order

1. Run the right Maven/JDK; verify `mvn -version`.
2. Confirm BOM POM `edu.demo:commerce-bom:1.0.0` is available.
3. Check parent GAV and `<relativePath>`.
4. Verify `<modules>` match folders and children have matching `<parent>`.
5. Read effective POM and dependency tree.
6. Verify real dependencies (API/engine/Commons/JUnit) and scopes.
7. Check Reactor Summary, failing module, and Surefire XML.
8. Check installed POMs/JARs, not only project `target`.
9. Run an independent consumer from a clean repository when validating a release.
10. Document root cause and fix with evidence.

## 28. Scaling the Design for Production

### 28.1. Multi-Level Parents

An organization may have `corporate-build-parent` → `commerce-parent` → child modules. Each tier should keep clear responsibilities: security/licensing/tooling in the corporate parent, Java/test/release settings in the commerce parent, and module-specific settings in each module.

**Do not use a parent POM as a grab-bag of dependencies forced upon every child.** Prefer `dependencyManagement` and proper plugin management.

### 28.2. Multi-Platform BOMs

A platform can import BOMs from Spring, Jakarta, JUnit, or internal BOMs. Understand conflicting managed GAVs and precedence, and inspect each module's effective POM. Do not use `LATEST` or uncontrolled version ranges in a release BOM catalog.

### 28.3. Multi-Repository Instead of Monorepo

If API, engine, and app reside in separate repositories, there is **no shared Reactor** resolving from source checkouts. Each artifact must be published in order and the BOM must point to versions that actually exist in the repository. `-am` cannot build projects in another repository if they are not part of the current Reactor graph.

### 28.4. Java Modules vs. Maven Modules

Maven `<module>` is how projects are aggregated. The Java Platform Module System uses `module-info.java` with `requires`/`exports`; these two mechanisms are distinct. A Maven multi-module project is **not required** to use JPMS.

### 28.5. Maven 4 and Model 4.1.0

This demo uses POM `modelVersion=4.0.0` so it runs on Maven 3. Maven 4 introduces `<subprojects>`, parent/version inference, and `packaging=bom` in model `4.1.0`, though converting source POMs to the new model affects **source build compatibility with Maven 3**. Do not switch wholesale if CI/IDE/release tooling still runs Maven 3. A consumer-facing BOM still needs metadata compatible with consuming tools.

## 29. Self-Check Questions

**1. Why can the same project serve as both parent and aggregator?**

Because inheritance and aggregation are independent: root declares `<modules>`, while children declare `<parent>`. A `packaging=pom` POM can fulfill both roles.

**2. Does importing a BOM pull every JAR managed by the BOM onto the classpath?**

No. A BOM only manages version metadata for dependencies that are explicitly declared.

**3. Does parent `pluginManagement` automatically execute every plugin goal?**

No. It manages configuration/versions. Default lifecycle plugins inherit that management; custom goals require explicit plugin usage/executions.

**4. Why does the engine POM build without `<version>` on `commerce-api`?**

Because the parent imports the BOM managing `commerce-api:1.0.0`. The Maven Reactor also builds the API project with that same GAV in the proper order.

**5. What happens if root adds `<module>commerce-api</module>` while engine omits `<dependency>` on API?**

Engine has no classpath dependency on API, so the Java compiler cannot find `Product`.

**6. Why must the BOM be installed before the parent?**

Because the parent must resolve the BOM import when constructing its model. The BOM in this lesson is standalone and can be published even before the managed modules are built.

**7. Must the independent consumer inherit `commerce-parent`?**

No. It imports the BOM to manage versions and pins its own build plugins. However, the published engine POM may still reference `commerce-parent` in its metadata chain.

**8. Why does the consumer declare API directly even though engine already depends on API?**

Because the consumer's own source imports `Product` directly; declaring a direct dependency keeps the classpath contract explicit rather than relying accidentally on the transitive graph.

**9. Why is Reactor `mvn clean verify` insufficient to prove release metadata?**

Because the Reactor can resolve sibling artifacts from source outputs, whereas an independent consumer requires installed/deployed JAR/POM/BOM/parent artifacts.

**10. Should you deploy only `pricing-engine`'s JAR and omit its POM?**

No. Maven needs the POM to resolve transitive dependencies and parent/BOM metadata; deploying only the JAR can hide runtime errors.

**11. When is `-pl :checkout-app -am` useful?**

When a developer only wants to build the app along with its required Reactor dependencies, instead of running full tests for unrelated modules. Release gates still require a full-system test plan.

**12. Must the BOM and parent share the exact same artifact version?**

Not required. Version alignment is a release policy choice; just manage/publish exact versions and verify they exist.

## 30. Practice Acceptance Checklist

- [ ] Maven 3.9.x/JDK 17+ confirmed via `mvn -version`?
- [ ] Project has exact folder/POM/source/test paths?
- [ ] `commerce-bom` is a standalone POM with `packaging=pom`?
- [ ] BOM manages versions for API, engine, app, Commons Lang, and JUnit?
- [ ] BOM has no child `<modules>` or unnecessary Java sources?
- [ ] BOM was installed before parent?
- [ ] `commerce-parent` acts as both aggregator and parent?
- [ ] Root has `<modules>` API, engine, app?
- [ ] Every child has exact `<parent>` GAV and `relativePath`?
- [ ] Parent imports BOM with `<type>pom</type>` and `<scope>import</scope>`?
- [ ] Parent manages Java release 17 and plugin versions?
- [ ] Modules declare real dependencies without relying on BOM/aggregation for classpath?
- [ ] API code uses only the Java standard library?
- [ ] Engine genuinely uses Commons Lang and has a direct API dependency?
- [ ] App uses API + engine and declares both directly?
- [ ] JUnit is in test scope only across modules/consumer?
- [ ] 3 API, 2 engine, and 2 app tests ran and passed?
- [ ] Producer Reactor `clean install` succeeded?
- [ ] Parent POM, BOM POM, and all JAR/POMs installed completely?
- [ ] Independent consumer has no `commerce-parent` parent?
- [ ] Consumer imports BOM and resolves API/engine versions without rewriting them?
- [ ] Consumer's 2 JUnit tests pass from the installed local repository?
- [ ] Runtime smoke app prints `CHECKOUT => SKU TEA: 2500 cents`?
- [ ] Runtime smoke consumer prints `CONSUMER => SKU SUGAR: 175 cents`?
- [ ] `dependency:tree` shows the right artifacts and scopes?
- [ ] Effective POM demonstrates inheritance/plugin management/BOM import?
- [ ] `-pl/-am` used in the right direction when building a module?
- [ ] Separated local `install` from remote staging deployment?
- [ ] Tested consumer from fresh cache if validating release/provenance?
- [ ] No passwords/tokens or personal repository paths written into POMs?
- [ ] Did not redeploy over an immutable release GAV?
- [ ] CI stores Surefire XML, Maven/JDK versions, artifact metadata, and approvals?
- [ ] Did not claim Maven ran if only syntax/docs were checked?

**Conclusion:** Good Maven multi-module design separates **parent build inheritance**, **BOM version management**, and **aggregator/Reactor build orchestration**. A parent can also be an aggregator, while a BOM need not be a consumer's parent. With POM model 4.0.0, a standalone BOM is installed/published first, the parent imports the BOM and manages plugins, and modules declare **real dependencies** so Maven orders and compiles them properly. To prove the design works outside a source checkout, build/install parent + modules and verify an **independent consumer** using JAR/POM/BOM/parent from the repository, running tests and runtime smoke checks on the proper classpath.

### Official References

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Install Plugin — Usage](https://maven.apache.org/plugins/maven-install-plugin/usage.html)
- [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html)
- [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)
