# Using `-amd` to Select Modules Depending on the Selected Module

## 1. The Problem: Reverse Impact Testing in the Maven Reactor

A multi-module Maven repository may contain a foundational library `shared-model` and modules that consume it. When changing the public API of `shared-model`, its own unit tests might pass while downstream code still fails compilation or suffers regressions. Running the entire repository is always safer in scope, yet in a large system it is very time-consuming.

Maven provides the **`-amd`** (*also make dependents*) option to expand a selected set of modules to the modules **depending on** them in the current **Reactor**, including indirect (transitive) relationships.

Example run from the root of a multi-module project:

```bash
mvn -B -pl :shared-model -amd test
```

Here:

- `-pl :shared-model` selects the project with `artifactId` `shared-model` as the starting point.
- `-amd` or `--also-make-dependents` finds **projects depending on `shared-model`**, directly or through intermediate modules.
- `test` runs the default lifecycle up to the test phase on the selected projects; it does not invoke just a single goal.
- `-B` enables batch mode for CI environments or non-interactive terminals.

**Do not confuse:** `-amd` expands in the **consumer/dependent** direction. `-am` (*also make*) goes the opposite direction, adding **dependencies/prerequisites** of the selected project.

This lesson covers the dependency graph model, compares Reactor commands, examines missing upstream artifact scenarios, Maven 3/4 differences, CI pitfalls, and a **five-module Java 17 + JUnit Jupiter 5** project to verify in practice.

## 2. Which Projects Does the Reactor Know About?

**Maven Reactor** is Maven core's mechanism to collect, sort, and build a set of Maven projects in a multi-module command. A root aggregator POM typically declares:

```xml
<packaging>pom</packaging>
<modules>
    <module>shared-model</module>
    <module>price-engine</module>
    <module>checkout-cli</module>
    <module>catalog-cli</module>
    <module>standalone-cli</module>
</modules>
```

`<modules>` brings projects into Reactor scope; it **does not establish dependencies between them**. Business dependencies reside in each child POM's `<dependencies>`.

The Reactor considers actually declared relationships when sorting projects: project dependencies on a module in the build, plugin declarations/plugin dependencies or build extensions that are modules, and parent relationships when inside the Reactor. When no ordering edge constrains two projects, Maven can use declaration order in `<modules>` to stabilize the order. `dependencyManagement` and `pluginManagement` manage versions/configuration yet **do not add instantiated dependencies** to the graph.

`-amd`'s goal is checking impact within the **collected Reactor**. It does not read `git diff`, does not search all Java classes with imports, and does not scan consumers in another repository.

### 2.1. A Five-Module Graph

```text
                         shared-model
                          /        \
                         v          v
                 price-engine    catalog-cli
                       |
                       v
                  checkout-cli

standalone-cli      (does not use the modules above)
```

In the diagram, **arrows go from dependency to dependent**. In other words:

- `price-engine` depends on `shared-model`.
- `catalog-cli` depends on `shared-model`.
- `checkout-cli` depends on `price-engine`, so it is indirectly affected if `shared-model`'s public API changes.
- `standalone-cli` does not depend on the branch above.

In `price-engine`'s POM, the actual dependency direction is:

```xml
<dependency>
    <groupId>demo.reactor</groupId>
    <artifactId>shared-model</artifactId>
    <version>1.0.0</version>
</dependency>
```

And `checkout-cli` declares:

```xml
<dependency>
    <groupId>demo.reactor</groupId>
    <artifactId>price-engine</artifactId>
    <version>1.0.0</version>
</dependency>
```

Therefore, selecting `shared-model` with `-amd` expands across both **`price-engine → checkout-cli`** and the **`catalog-cli`** branch. It does not merely pick modules with a **direct** dependency.

## 3. Semantics of `-pl`, `-amd`, `-am`, and `-rf`

| Flag | Long Form | Effect |
| --- | --- | --- |
| `-pl` | `--projects` | Selects one or more projects as the initial input set |
| **`-amd`** | **`--also-make-dependents`** | Expands to projects depending on the selected set |
| `-am` | `--also-make` | Expands to project dependencies/prerequisites of the selected set |
| `-rf` | `--resume-from` | Resumes the Reactor from a specified project; distinct from impact selection |
| `-N` | `--non-recursive` | Does not collect child modules recursively as usual |
| `-fae` | `--fail-at-end` | Continues buildable projects after one fails, reporting failures at the end |

Quick examples:

```bash
mvn -pl :shared-model -amd test
mvn --projects :shared-model --also-make-dependents test
```

Both commands are equivalent in intent in a compatible Reactor/Maven version.

### 3.1. `-pl` Has Three Important Selector Styles

```bash
mvn -pl :shared-model -amd test
mvn -pl shared-model -amd test
mvn -pl demo.reactor:shared-model -amd test
```

- `:shared-model`: selects by `artifactId` in the Reactor, suitable when `artifactId` is unique.
- `shared-model`: **relative module path**, not an `artifactId` inferred by Maven.
- `demo.reactor:shared-model`: selects by `groupId:artifactId`, disambiguating duplicate `artifactId`s.

If the module sits at `libs/shared-model`, the path selector must match the path from root. If accessed via `-f <root-pom>` or run from a subdirectory, verify the actual selection scope/path; do not guess from module names.

### 3.2. Selecting Multiple Seeds

```bash
mvn -pl :shared-model,:price-engine -amd test
```

This yields the **union** of downstream projects for both seeds; a project reached via two paths is not run twice simply because two dependency paths reach it. Real CI pipelines can pass multiple modified modules to `-pl`, then use `-amd` to compute the consumer test scope.

### 3.3. Maven Does Not Automatically Detect Modified Modules

`-amd` **does not** analyze Git changes. To test only consumers of modified modules, you must determine the seeds externally via Git/CI and pass them to `-pl`. Running:

```bash
mvn -amd test
```

is not a reliable way to select "changed modules" because no seed is specified. In easily reviewable workflows, always specify `-pl` explicitly (or another clearly defined project set).

## 4. Comparing Expansion Directions of `-am` and `-amd`

Using the example graph:

```text
shared-model → price-engine → checkout-cli
shared-model → catalog-cli

standalone-cli (independent)
```

Expected business-module sets:

| Command | Project Set by Business Relationships |
| --- | --- |
| `mvn -pl :shared-model test` | `shared-model` |
| `mvn -pl :shared-model -amd test` | `shared-model`, `price-engine`, `checkout-cli`, `catalog-cli` |
| `mvn -pl :price-engine -am test` | `shared-model`, `price-engine` |
| `mvn -pl :price-engine -amd test` | `price-engine`, `checkout-cli` |
| `mvn -pl :price-engine -am -amd test` | `shared-model`, `price-engine`, `checkout-cli` |
| `mvn -pl :catalog-cli -amd test` | `catalog-cli` |
| `mvn -pl :standalone-cli -amd test` | `standalone-cli` |

These are the **application modules in the demo's dependency graph**, not a guarantee that every Maven log prints one unique order. Parent/aggregator, plugin edges, and subproject collection can affect actual output depending on Maven version. **Read `Reactor Build Order` and `Reactor Summary` after each command** to confirm selection.

Easy mnemonic:

- `-am` asks: "**What else do I need to build so this module can run?**"
- `-amd` asks: "**Which modules need this module and should be tested when it changes?**"

### 4.1. `-amd` Does Not Guarantee Sufficient Upstream Prerequisites

Suppose you invoke:

```bash
mvn -pl :price-engine -amd test
```

The selected business modules are `price-engine` and `checkout-cli`. However, `price-engine` needs `shared-model` to compile. `-amd` is not tasked with adding `shared-model` merely because it is an upstream prerequisite. If `demo.reactor:shared-model:1.0.0` is absent from repositories Maven can reach, the build fails during dependency resolution.

Consider two ways to handle this:

```bash
# Include the seed's prerequisites in the Reactor
mvn -pl :price-engine -am -amd test

# Or prepare artifacts beforehand, then run the downstream subset
mvn -B clean install
mvn -pl :price-engine -amd test
```

The second approach requires caution because an **installed artifact can be older than source code in the working tree**. If regression tests must check fresh code, use a Reactor collecting matching sources from the same checkout/commit.

In complex graphs, when combining `-am` and `-amd`, also check prerequisites of dependents added by expansion; do not assume every upstream outside Reactor scope will be found/built automatically. The baseline condition remains **an accurate dependency graph and all needed artifacts resolvable**.

## 5. Runnable Project: File Structure

We build five modules with Maven 3.9.x, JDK 17, and JUnit Jupiter 5.10.2.

```text
reactor-amd-demo/
├── pom.xml
├── shared-model/
│   ├── pom.xml
│   ├── src/main/java/demo/reactor/shared/Product.java
│   └── src/test/java/demo/reactor/shared/ProductTest.java
├── price-engine/
│   ├── pom.xml
│   ├── src/main/java/demo/reactor/price/PriceCalculator.java
│   └── src/test/java/demo/reactor/price/PriceCalculatorTest.java
├── checkout-cli/
│   ├── pom.xml
│   ├── src/main/java/demo/reactor/checkout/CheckoutCli.java
│   └── src/test/java/demo/reactor/checkout/CheckoutCliTest.java
├── catalog-cli/
│   ├── pom.xml
│   ├── src/main/java/demo/reactor/catalog/CatalogCli.java
│   └── src/test/java/demo/reactor/catalog/CatalogCliTest.java
└── standalone-cli/
    ├── pom.xml
    ├── src/main/java/demo/reactor/standalone/StandaloneCli.java
    └── src/test/java/demo/reactor/standalone/StandaloneCliTest.java
```

Pinned versions serve this lab and should not be assumed to be the latest Maven/plugin versions at reading time. Requires permission to download dependencies/plugins from permitted repositories or a valid cache.

## 6. Root POM: Aggregator and Parent

File `reactor-amd-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.reactor</groupId>
    <artifactId>reactor-amd-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>shared-model</module>
        <module>price-engine</module>
        <module>checkout-cli</module>
        <module>catalog-cli</module>
        <module>standalone-cli</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
                <scope>test</scope>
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

This root plays **two roles**:

1. **Aggregator**: lists modules for the Maven Reactor to collect.
2. **Parent**: child POMs declare `<parent>` to inherit GAV and plugin/dependency management configuration.

`<modules>` alone does not make modules consumers of one another. `dependencyManagement` manages the JUnit version, yet each child must declare an actual `junit-jupiter` dependency. `pluginManagement` manages plugin versions; it does not attach arbitrary custom goals to the lifecycle, though `jar` packaging has default bindings using Compiler/Surefire/JAR Plugin.

In the example, root `packaging=pom` has no Java tests. Thus the full Reactor has **five Java modules with tests**, and root adds zero test cases.

## 7. Module `shared-model`

### 7.1. `shared-model/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.reactor</groupId>
        <artifactId>reactor-amd-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>shared-model</artifactId>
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

Has no dependencies on other business modules. `shared-model` is the shared upstream of the graph.

### 7.2. `Product.java`

File `shared-model/src/main/java/demo/reactor/shared/Product.java`:

```java
package demo.reactor.shared;

public record Product(String sku, int unitPriceCents) {
    public Product {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku required");
        }
        if (unitPriceCents < 0) {
            throw new IllegalArgumentException("price must be >= 0");
        }
    }
}
```

Java 17 supports `record`, accessors `sku()`/`unitPriceCents()`, and compact constructors. These two accessors are part of the public API; downstream modules can break if method signatures change.

### 7.3. `ProductTest.java`

File `shared-model/src/test/java/demo/reactor/shared/ProductTest.java`:

```java
package demo.reactor.shared;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ProductTest {
    @Test
    void retainsSkuAndPrice() {
        Product product = new Product("BOOK", 2500);
        assertEquals("BOOK", product.sku());
        assertEquals(2500, product.unitPriceCents());
    }

    @Test
    void rejectsNegativePrice() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> new Product("BOOK", -1));
        assertEquals("price must be >= 0", error.getMessage());
    }
}
```

Module `shared-model` has **2 JUnit tests**. They verify part of `Product`'s internal behavior, yet do not prove consumers remain compatible.

## 8. Module `price-engine` Depends on `shared-model`

### 8.1. `price-engine/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.reactor</groupId>
        <artifactId>reactor-amd-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>price-engine</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>demo.reactor</groupId>
            <artifactId>shared-model</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

The `price-engine → shared-model` relationship in the XML dependency forces Maven to build `shared-model` before `price-engine` when both belong to the selected Reactor.

### 8.2. `PriceCalculator.java`

File `price-engine/src/main/java/demo/reactor/price/PriceCalculator.java`:

```java
package demo.reactor.price;

import java.util.Objects;
import demo.reactor.shared.Product;

public final class PriceCalculator {
    private PriceCalculator() {
    }

    public static int subtotalCents(Product product, int quantity) {
        Objects.requireNonNull(product, "product");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return Math.multiplyExact(product.unitPriceCents(), quantity);
    }

    public static String sampleSummary() {
        Product product = new Product("BOOK", 2500);
        int total = subtotalCents(product, 2);
        return product.sku() + " total: " + total + " cents";
    }
}
```

`Math.multiplyExact` detects integer overflow; for example `2500 × 2`, the exact result is `5000`.

### 8.3. `PriceCalculatorTest.java`

File `price-engine/src/test/java/demo/reactor/price/PriceCalculatorTest.java`:

```java
package demo.reactor.price;

import demo.reactor.shared.Product;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    @Test
    void calculatesSubtotal() {
        assertEquals(5000,
            PriceCalculator.subtotalCents(new Product("BOOK", 2500), 2));
    }

    @Test
    void rejectsZeroQuantity() {
        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> PriceCalculator.subtotalCents(new Product("BOOK", 2500), 0));
        assertEquals("quantity must be positive", error.getMessage());
    }
}
```

Module `price-engine` has **2 tests**. If `Product` changes its API, failures appear during compilation or testing of `price-engine`.

## 9. Module `checkout-cli` Depends Indirectly on `shared-model`

### 9.1. `checkout-cli/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.reactor</groupId>
        <artifactId>reactor-amd-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>checkout-cli</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>demo.reactor</groupId>
            <artifactId>price-engine</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

`checkout-cli` does not import `Product` directly, calling only `PriceCalculator`'s API; thus it does not need a direct dependency on `shared-model`. Yet the **Reactor graph still has an indirect dependency path** `checkout-cli → price-engine → shared-model`.

### 9.2. `CheckoutCli.java`

File `checkout-cli/src/main/java/demo/reactor/checkout/CheckoutCli.java`:

```java
package demo.reactor.checkout;

import demo.reactor.price.PriceCalculator;

public final class CheckoutCli {
    private CheckoutCli() {
    }

    public static String summary() {
        return PriceCalculator.sampleSummary();
    }

    public static void main(String[] args) {
        System.out.println(summary());
    }
}
```

### 9.3. `CheckoutCliTest.java`

File `checkout-cli/src/test/java/demo/reactor/checkout/CheckoutCliTest.java`:

```java
package demo.reactor.checkout;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckoutCliTest {
    @Test
    void showsPriceFromUpstreamEngine() {
        assertEquals("BOOK total: 5000 cents", CheckoutCli.summary());
    }
}
```

`checkout-cli` has **1 test**. The indirect dependency path does not cause Maven to skip it when selecting downstream with `-amd`.

## 10. Module `catalog-cli`: Another Downstream Branch

### 10.1. `catalog-cli/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.reactor</groupId>
        <artifactId>reactor-amd-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>catalog-cli</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>demo.reactor</groupId>
            <artifactId>shared-model</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

### 10.2. `CatalogCli.java`

File `catalog-cli/src/main/java/demo/reactor/catalog/CatalogCli.java`:

```java
package demo.reactor.catalog;

import demo.reactor.shared.Product;

public final class CatalogCli {
    private CatalogCli() {
    }

    public static String summary() {
        Product product = new Product("BOOK", 2500);
        return "Product " + product.sku() + " costs "
                + product.unitPriceCents() + " cents";
    }

    public static void main(String[] args) {
        System.out.println(summary());
    }
}
```

### 10.3. `CatalogCliTest.java`

File `catalog-cli/src/test/java/demo/reactor/catalog/CatalogCliTest.java`:

```java
package demo.reactor.catalog;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CatalogCliTest {
    @Test
    void readsSharedProductContract() {
        assertEquals("Product BOOK costs 2500 cents",
                     CatalogCli.summary());
    }
}
```

`catalog-cli` has **1 test**; it is a direct downstream of `shared-model` yet **does not depend on** `price-engine`. Therefore `-pl :price-engine -amd` does not need to select `catalog-cli`.

## 11. Module `standalone-cli`: An Unrelated Branch

### 11.1. `standalone-cli/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.reactor</groupId>
        <artifactId>reactor-amd-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>standalone-cli</artifactId>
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

This module is a sibling of the others yet has **no business dependency** linking to `shared-model`. Sharing inheritance from the root POM does not make it a consumer of `shared-model`'s Java classes.

### 11.2. `StandaloneCli.java`

File `standalone-cli/src/main/java/demo/reactor/standalone/StandaloneCli.java`:

```java
package demo.reactor.standalone;

public final class StandaloneCli {
    private StandaloneCli() {
    }

    public static String summary() {
        return "Independent module";
    }

    public static void main(String[] args) {
        System.out.println(summary());
    }
}
```

### 11.3. `StandaloneCliTest.java`

File `standalone-cli/src/test/java/demo/reactor/standalone/StandaloneCliTest.java`:

```java
package demo.reactor.standalone;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class StandaloneCliTest {
    @Test
    void reportsIndependentModule() {
        assertEquals("Independent module", StandaloneCli.summary());
    }
}
```

Has **1 independent test**. `-pl :shared-model -amd` should omit this module from downstream selection; full Reactor tests still include it.

## 12. Running the Full Reactor Build Before Analyzing Subsets

From **root `reactor-amd-demo`**:

```bash
mvn -version
mvn -B clean verify
```

With JDK 17, Maven 3.9.x, and downloadable plugins/dependencies, **expected results**:

| Module | Unit Tests |
| --- | ---: |
| `shared-model` | 2 |
| `price-engine` | 2 |
| `checkout-cli` | 1 |
| `catalog-cli` | 1 |
| `standalone-cli` | 1 |
| **Total five modules** | **7** |

The modules should produce JARs at:

```text
shared-model/target/shared-model-1.0.0.jar
price-engine/target/price-engine-1.0.0.jar
checkout-cli/target/checkout-cli-1.0.0.jar
catalog-cli/target/catalog-cli-1.0.0.jar
standalone-cli/target/standalone-cli-1.0.0.jar
```

These are ordinary JARs; the example does not configure `Main-Class`/fat JARs. To run CLI classes directly, pass the classpath.

On Linux/macOS:

```bash
java -cp standalone-cli/target/classes demo.reactor.standalone.StandaloneCli
java -cp "catalog-cli/target/classes:shared-model/target/classes" demo.reactor.catalog.CatalogCli
java -cp "checkout-cli/target/classes:price-engine/target/classes:shared-model/target/classes" demo.reactor.checkout.CheckoutCli
```

Sequential stdout of the **three Java commands**:

```text
Independent module
Product BOOK costs 2500 cents
BOOK total: 5000 cents
```

On Windows PowerShell, use the `;` classpath separator instead of `:`:

```powershell
java -cp "catalog-cli\target\classes;shared-model\target\classes" demo.reactor.catalog.CatalogCli
java -cp "checkout-cli\target\classes;price-engine\target\classes;shared-model\target\classes" demo.reactor.checkout.CheckoutCli
```

If you want to use JAR files instead of `target/classes`, ensure all required runtime dependency JARs are on the classpath; `java -jar` is not suitable for JARs lacking `Main-Class`.

## 13. Primary Lab: `-pl :shared-model -amd test`

Run from root:

```bash
mvn -B -pl :shared-model -amd clean test
```

Per the demo graph, Maven selects the **business modules**:

```text
shared-model    ← seed
price-engine    ← direct consumer
checkout-cli    ← indirect consumer via price-engine
catalog-cli     ← direct consumer
```

Module `standalone-cli` does not belong to the downstream graph and does not need to run in this task. This is a **downstream dependency closure** of `shared-model`, not the full Reactor.

Expected test counts:

```text
shared-model: 2
price-engine: 2
checkout-cli: 1
catalog-cli:  1
------------------
6 tests
```

This set contains all upstream business modules for the selected consumers in this example (`shared-model` sits at the root of the branch). Thus it can build from a clean source checkout without installing `shared-model` to the local repository beforehand, provided external dependencies/plugins resolve.

### 13.1. Reactor Build Order and Reactor Summary

Inspect the Maven log:

```text
[INFO] Reactor Build Order:
...
[INFO] Reactor Summary ...
```

These are **marker lines to look for**, not fixed full output. Mandatory dependency-order invariants:

- `shared-model` builds before `price-engine` and `catalog-cli`.
- `price-engine` builds before `checkout-cli`.
- `catalog-cli` and `checkout-cli` may sit in different relative positions since there is no dependency between them.

The root parent/aggregator may affect display depending on Maven version and collection mode; do not assume every project has the exact same log line count. Verify test counts in **Surefire reports of the four business modules**.

### 13.2. Verifying Reports of Actually Executed Modules

Key paths:

```text
shared-model/target/surefire-reports/TEST-*.xml
price-engine/target/surefire-reports/TEST-*.xml
checkout-cli/target/surefire-reports/TEST-*.xml
catalog-cli/target/surefire-reports/TEST-*.xml
```

After a prior full build, `standalone-cli/target/surefire-reports` may still contain files from the earlier run. **An existing report file does not prove the module was selected in the current build.** Rely on the Reactor Summary and freshly generated files rather than accidentally summing stale outputs.

## 14. Comparing `-pl` / `-am` / `-amd` Experiments

### 14.1. Seed Only

```bash
mvn -B -pl :shared-model test
```

Expected **2 tests** from `shared-model`. Does not run consumers because `-amd` is absent.

### 14.2. Selecting Prerequisites of `price-engine`

```bash
mvn -B -pl :price-engine -am test
```

Expected `shared-model` + `price-engine`, **4 tests** total. `checkout-cli` is downstream of `price-engine`, not a prerequisite of `price-engine`, so `-am` does not select it.

### 14.3. Selecting Downstream of `price-engine`

```bash
mvn -B -pl :price-engine -amd test
```

Expected `price-engine` + `checkout-cli`, **3 tests** if the `shared-model` dependency resolves from a repository. On a clean local Maven repository, if `shared-model` is not yet installed, Maven stops with:

```text
Could not resolve dependencies for project demo.reactor:price-engine:jar:1.0.0
... demo.reactor:shared-model:jar:1.0.0 ...
```

This is an **error sketch**; Maven may display a different message depending on version/settings. The reason is that `-amd` is not responsible for building upstream `shared-model`.

### 14.4. Selecting Both Prerequisites and Downstream

```bash
mvn -B -pl :price-engine -am -amd clean test
```

With the demo graph, expected business modules:

```text
shared-model   (prerequisite)
price-engine   (seed)
checkout-cli   (dependent)
```

Corresponding total tests: **2 + 2 + 1 = 5**. `catalog-cli` is a consumer of `shared-model` yet **not** a consumer of `price-engine`; in this example there is no downstream reason from `price-engine` to select it.

**Caution:** in a complex graph, dependent modules added by `-amd` might themselves require other prerequisite modules unrelated to the seed. Inspect Reactor logs, dependency resolution, and Maven version; never assert every graph is automatically closed solely by combining flags.

### 14.5. Preparing Local Artifacts Before Selecting a Branch

If you want to run `-pl :price-engine -amd test` standalone after a clean checkout, you can install modules first:

```bash
mvn -B clean install
mvn -B -pl :price-engine -amd test
```

Maven can then resolve `shared-model` from the local repository populated by `install`. However, **never mistake testing new source against an old dependency version**: yesterday's local install may share the same coordinates yet contain different code. During PR review, prefer building in one unified Reactor or verifying dependency bytes come from the exact commit.

### 14.6. Module with No Dependents

```bash
mvn -B -pl :standalone-cli -amd test
```

With the demo graph, only `standalone-cli` runs with **1 test**. `-amd` creates no downstream when no dependency edge points to it in the Reactor.

## 15. `-amd` Is Valuable Beyond `compile`

Using `-amd` with `test` checks unit tests; with `verify`, Maven proceeds through packaging and any goals bound up to `verify` in selected modules. Choice of phase depends on your goal:

| Command | Verification |
| --- | --- |
| `mvn -pl :shared-model -amd compile` | Do downstream modules still compile? |
| `mvn -pl :shared-model -amd test` | Do compile and lifecycle unit tests pass? |
| `mvn -pl :shared-model -amd verify` | Do packaging and configured QA steps up to `verify` pass? |
| `mvn -pl :shared-model -amd -DskipTests package` | Builds packaging, yet **does not prove unit tests pass** |
| `mvn -fae -pl :shared-model -amd verify` | Continues independent branches on failure, then reports errors at the end |

Do not assume `verify` runs integration tests if projects have not declared Failsafe/integration-test goals. Also, a direct goal like `mvn compiler:compile` is not equivalent to lifecycle phase `compile` because preparatory phases do not run completely.

## 16. Common Misconceptions About the Dependency Graph

### 16.1. `dependencyManagement` Is Not an Actual Dependency

A parent can manage `shared-model`'s version:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>demo.reactor</groupId>
            <artifactId>shared-model</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

However, if a child has no `<dependency>` on `shared-model` inside `<dependencies>`, management **does not turn the child into a consumer**. Thus `-amd` will not infer downstream dependents from pure version-management declarations.

### 16.2. Parent and Aggregator Differ from Dependency Classpath

- `<parent>`: POM config inheritance, can affect Reactor order.
- `<modules>`: lists projects to collect into the Reactor.
- `<dependencies>`: expresses Java artifact dependencies; used by Maven to resolve compile/runtime classpaths.

A child inherits its parent yet does not automatically import siblings' classes. If Java source needs code from another module, declare a real GAV dependency rather than merely putting both under root.

### 16.3. Dependency Transitivity Does Not Replace Direct Dependencies When Source Uses a Class Directly

If `checkout-cli` directly imports `Product` from `shared-model`, best practice is adding a **direct dependency** on `shared-model` in `checkout-cli`'s POM rather than relying entirely on transitivity through `price-engine`.

That makes the dependency graph reflect true coupling; if `price-engine` changes its dependencies, `checkout-cli` will not accidentally lose classes its source uses. In the example, `CheckoutCli` calls only `PriceCalculator`, so a direct dependency on `price-engine` suffices.

### 16.4. A Maven Module Outside the Current Reactor

If a consumer lives in another repository or is not collected by the root aggregator, `-amd` cannot find it merely because a consumer dependency shares the seed's GAV. You need contract tests, integration tests, or cross-repository CI to check impact outside the Reactor.

## 17. Maven 3 and Maven 4 Differences

This example targets **Maven 3.9.x**. Maven 4 updates **subproject collection** and interactions among `-pl`, `-N`, `-am`, and `-amd` when running from a child module or nested aggregator.

The two core meanings remain:

```text
-am  → also make dependencies
-amd → also make dependents
```

Still, when upgrading Maven 3 → Maven 4, do not hard-copy Reactor Build Order expectations from older builds to new ones. Check your Maven version with `mvn -version`, read the corresponding docs, and test a small selection build in CI to confirm behavior, especially with nested aggregators and module path selectors.

For clarity in Maven 3, commands in this lesson run **from the root aggregator POM**. If standing inside a child module, the Reactor scope Maven collects can be narrower, and `-amd` will not automatically find siblings/consumers outside the current scope.

## 18. `-rf`, `-N`, `-fae`, and `-T` Are Not `-amd`

### 18.1. `-rf` = `resume-from`

```bash
mvn -B -rf :checkout-cli test
```

`-rf` resumes the Reactor from a position; it **does not** find dependents of `checkout-cli` and **does not** ensure upstreams were built in this run. After a failure, if upstream artifacts are not installed or absent from the selected set, resuming can fail at dependency resolution.

### 18.2. `-N` = `non-recursive`

```bash
mvn -N validate
```

Maven does not descend into child modules when using Maven 3 non-recursive mode. If you narrow collection before using `-amd`, no downstream modules may remain to select. Multi-module Reactor commands should run from root with appropriate scope.

### 18.3. `-fae` = `fail-at-end`

```bash
mvn -B -fae -pl :shared-model -amd test
```

When `price-engine` fails compile/test, Maven can still continue `catalog-cli` if that branch does not depend on `price-engine`, then report overall failure. Meanwhile `checkout-cli` is **SKIPPED** due to `price-engine` failing. `-fae` is useful to uncover multiple errors on independent branches without masking final failure.

### 18.4. `-fn` = `fail-never`

`-fn` can make Maven return exit code `0` despite module failures. Never use it as a merge gate if CI relies on exit codes. To continue multiple branches while still reporting failure, `-fae` is usually appropriate.

### 18.5. `-T` = Parallel Build

```bash
mvn -B -T 2 -pl :shared-model -amd test
```

Maven can run independent modules concurrently while respecting the dependency graph; logs may interleave. When debugging module selection initially, run sequentially first to compare easily.

## 19. QA of Results: Reactor Summary and Surefire XML

Four reliable verification steps:

1. **Exact CLI**: record the Maven command, version, and working directory.
2. **Reactor Build Order**: verify selected modules and valid build order.
3. **Reactor Summary**: distinguish `SUCCESS`, `FAILURE`, and `SKIPPED`; a skipped module must not be counted as test pass.
4. **Surefire reports**: read fresh `TEST-*.xml` files of the exact modules and verify test counts, failures/errors/skips.

With `mvn -B -pl :shared-model -amd clean test`, check the directories:

```text
shared-model/target/surefire-reports/
price-engine/target/surefire-reports/
checkout-cli/target/surefire-reports/
catalog-cli/target/surefire-reports/
```

The test count in the example is **6**, not 7. `standalone-cli` is the fifth module yet sits outside the downstream closure.

**Stale reports trap:** if you ran a full build earlier, `standalone-cli/target/surefire-reports/TEST-*.xml` may still remain on disk even though the new `-amd` run skipped `standalone-cli`. Never use that file's existence as proof the module was selected; rely on the Reactor Summary and artifacts/reports from the exact run.

## 20. Designing a CI Impact Build

Reference workflow:

```text
1. Git diff/CI identifies modified modules (separate step outside Maven)
2. Convert module list into -pl selector
3. Use -amd to find downstream consumers in the Reactor
4. Use -am if upstream prerequisites are not yet available
5. Run test/verify per testing policy
6. Collect Reactor Summary and Surefire XML from the exact modules
7. On failure, archive reports/logs and explicitly report skipped modules
8. Run full build or integration/contract tests when changes span outside the graph
```

Example when modifying `shared-model`:

```bash
mvn -B -pl :shared-model -amd clean verify
```

This is an **impact build based on the Maven dependency graph**, not "testing every application using this API over HTTP." If modifying a parent POM inherited by many modules or CI/deployment config affecting the whole repository, a full Reactor build is usually more valuable than selection solely by Java dependency edges.

### 20.1. Avoid Relying on Stale JARs in the Local Repository

If a developer installed `shared-model:1.0.0` yesterday and edits `Product` today, running:

```bash
mvn -B -pl :price-engine -amd test
```

may resolve the **old** `shared-model:1.0.0` from `~/.m2` instead of fresh code, because `shared-model` was not selected in this Reactor. Passing tests then **do not prove** the edited code was exercised.

For changes to `shared-model`, select `shared-model` itself as the seed with `-amd`, or build prerequisites from a consistent working tree, then verify actual versions/sources/artifacts.

### 20.2. Prevent Test Results from Leaking Across Builds

CI must collect reports even when Maven returns a non-zero exit code, yet never merge stale XML from a prior job/run. Each module should have its own report directory under `target/surefire-reports`. When using `-fae`, skipped modules will not generate fresh reports and must be recorded as **unverified**.

### 20.3. Dependency Graphs Cannot Detect Every Impact

Relationships outside Maven's scope can include HTTP APIs, Kafka events, database schemas, shared JSON/YAML files, Docker images, external projects, or runtime reflection. They do not appear in `-amd`. Add schema/contract tests, staging smoke tests, and full integration CI according to risk level.

## 21. Troubleshooting

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `-amd` selects only the seed | No downstream in Reactor scope | Check POM dependencies and root `<modules>` |
| Consuming module is not selected | Missing actual dependency declaration or module outside Reactor | Check POMs and collection scope |
| Sibling module in same aggregator is omitted | Aggregation does not create sibling dependencies | Add dependency only if code actually needs it |
| `-pl shared-model` not found | Bare string treated as path, not `artifactId` | Try `-pl :shared-model` or the right path |
| Non-unique `artifactId` | Multiple modules share `artifactId` | Use `groupId:artifactId` or directory selector |
| Downstream build fails to resolve `shared-model` | `-amd` does not automatically bring in all upstreams | Add `-am` or prepare artifacts properly |
| Local PASSES yet CI FAILS | Local repo has stale artifact, or profile/JDK differs | Run clean Reactor build, pin environment |
| Changed `Product` API yet `checkout-cli` wasn't tested | `checkout-cli` outside Reactor scope or wrong graph declaration | Check transitive paths and module collection |
| `dependencyManagement` has `shared-model` yet consumer missing | Management is not a direct dependency | Declare `<dependency>` in consumer |
| Calling direct goal causes compile/test to miss resources | Skipped preparatory lifecycle phases | Use `mvn ... test`/`verify` |
| `-rf` mistaken for dependent selector | `resume-from` differs from `also-make-dependents` | Use `-pl -amd` for impact tests |
| `-N` drops downstreams | Non-recursive narrows the Reactor | Run from root without `-N` |
| `-fae` shows SKIPPED modules | Upstream build failed | Fix upstream and re-run |
| CI reports success despite test failure | Used `-fn` or test-skipping flags | Use default fail-fast or `-fae` |
| Test count does not match example | Subset selected, skip flags, or profile/test naming changed | Read Reactor Summary + Surefire XML |
| Maven 4 selects a different set than Maven 3 | Subproject collection/aggregation changed | Consult version-specific docs and verify CLI |
| Circular dependency exists | Reactor cannot find valid sort order | Extract API module to break cycle |
| `-amd` takes as long as a full build | Seed is near root with many dependents | Inspect graph, split modules sensibly, consider tiered CI |
| CI misses external-repo consumers | `-amd` knows only the current Reactor | Add contract/integration tests |

## 22. Self-Check Questions

**1.** Given graph `A → B → C` (arrow: dependency → consumer), what does `-pl :A -amd` select?

**Answer:** `A`, `B`, and `C`; `C` is an indirect dependent of `A`.

**2.** Given the graph above, what does `-pl :B -am` select?

**Answer:** `A` and `B`; `C` is a consumer, not a prerequisite.

**3.** Why can `-pl :B -amd test` fail on a clean local repo?

**Answer:** `B` needs `A`, yet `-amd` does not automatically add `A` as an upstream; if `A` is absent from repositories/selected Reactor, Maven cannot resolve it.

**4.** Why does sitting together in root `<modules>` not make `B` a dependent of `A`?

**Answer:** Aggregation only collects projects; it does not declare dependencies between siblings.

**5.** Does `-amd` automatically select an HTTP service written in Node.js in another repository?

**Answer:** No. It does not analyze network API contracts or repositories outside the Reactor.

**6.** Can a module marked `SKIPPED` due to an upstream failure be counted as test pass?

**Answer:** No. The module did not finish its lifecycle/tests; fix the root cause and re-run.

## 23. Checklist Before Merging Changes to a Foundational Module

- [ ] Selected the **modified module** as the seed with `-pl`?
- [ ] Selector uses the right `artifactId`/GAV/path, without picking the wrong module?
- [ ] Current root Reactor collects all relevant consumers?
- [ ] Clearly distinguish `-amd` (downstream) from `-am` (upstream)?
- [ ] If multiple seeds exist, took the union of the appropriate downstream closures?
- [ ] Upstream prerequisites are in the selected set or resolved from artifacts matching exact source/version?
- [ ] Not confusing `dependencyManagement`/`pluginManagement` with actual dependencies?
- [ ] Using lifecycle phases `test`/`verify` rather than direct goals missing setup steps?
- [ ] Inspected Reactor Build Order and Summary rather than reading only a single `BUILD SUCCESS` line?
- [ ] Fresh Surefire XMLs show test/failure/error/skip counts matching policy?
- [ ] If using `-fae`, explicitly recorded `SKIPPED` and `FAILURE`?
- [ ] Not using `-fn` or `skipTests` to conclude regression passes?
- [ ] Local repository contains no stale dependency versions masking fresh code?
- [ ] Maven 3/4, JDK, and plugin versions are pinned enough to be reproducible?
- [ ] Impacts outside the Maven graph have appropriate contract/integration tests?
- [ ] For critical release changes, considered a full Reactor build/staging smoke test?

**Conclusion:** `-amd` / `--also-make-dependents` helps the Maven Reactor select modules that **depend directly or indirectly** on a module chosen via `-pl`. When editing `shared-model`, you can run regression tests for `price-engine`, `checkout-cli`, and `catalog-cli` while skipping `standalone-cli`. Distinguish `-amd` from `-am`, ensure upstream artifacts match the exact source/version, and verify selection via Reactor Summary and test reports. That is how `-amd` speeds up impact checks without creating false confidence in quality.

### Official References

- [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Guide to Working with Multiple Subprojects in Maven 4](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Maven: The Complete Reference — Advanced Reactor Options](https://www.sonatype.com/maven-complete-reference/running-maven)
