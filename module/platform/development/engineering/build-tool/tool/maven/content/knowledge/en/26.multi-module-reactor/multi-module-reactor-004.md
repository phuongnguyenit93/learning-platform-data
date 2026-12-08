# Internal Dependencies and the Relationships Affecting Reactor Order in Maven

A multi-module Maven project is not merely "running directories in the order written inside `<modules>`." **Maven Reactor** collects the projects participating in a build command, determines the **effective dependency relationships** between them, sorts a valid build order, and then executes lifecycle phases or plugin goals on the selected projects.

Suppose a workspace has three modules:

```text
core       -> billing math library
service    -> uses core to format invoices
app        -> uses service to print output
```

If `service` declares a **project dependency** on `core` and `app` declares a dependency on `service`, the reactor must build in the direction:

```text
core  --->  service  --->  app
```

**Even if the aggregator writes `<modules>` in the reverse order `app`, `service`, `core`, Maven still detects the dependency edges and reorders them.** Editing `<modules>` order just to fix unresolved artifact errors usually fails to address the root cause: wrong dependency coordinates, missing declaration, reactor selection error, or a lifecycle phase that has not produced the required artifact.

In **Apache Maven 3 – Guide to Working with Multiple Modules**, the relationships used for reactor sorting include:
1. A **project dependency** on another module in the build.
2. A **plugin declaration** referencing a module in the build.
3. A **plugin dependency** referencing a module in the build.
4. A **build extension declaration** referencing a module in the build.
5. A **parent relationship** when the parent is also a project in the reactor.
6. Finally, **order in `<modules>`** to decide between projects not constrained by the relationships above.

**Important:** the reactor considers only relationships that are **instantiated/actually declared in use**. Entries residing solely in `<dependencyManagement>` or `<pluginManagement>` **do not automatically create build-order edges**.

This lesson clarifies **aggregation, inheritance, dependency graph, and reactor sorting**, practices a **three-module Java 17 + Maven build** with intentionally reversed module order, tests `-pl`, `-am`, `-amd`, `-rf`, `-N`, and `-T` commands, and diagnoses failure cases caused by cycles, versions, package phase, plugins, or reactor subsets.

The primary commands and POMs illustrate **Maven 3.9.x** behavior with JDK 17+, Maven Compiler Plugin 3.14.1, JUnit Jupiter 5.11.4, and Maven Surefire Plugin 3.6.1. Maven 4 has a subprojects model and selection/resume options explained in separate documentation, so **do not apply all details below to Maven 4 without checking version differences**.

## 1. Three Conceptual Layers: Module, Dependency, and Reactor

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Maven project/module** | Which POM describes a build unit? | `core/pom.xml` |
| **Aggregator** | Which project gathers subprojects to run together? | Root with `<modules>` |
| **Parent POM** | Which project provides inheritance for properties, dependencies, plugins? | Children have `<parent>` |
| **Project dependency** | Which project uses which project's artifact? | `service` depends on `core` |
| **Reactor** | How does Maven collect, select, sort, and build projects in one invocation? | `mvn clean verify` from root |
| **Repository** | Where are installed/deployed artifacts resolved outside the reactor? | `~/.m2/repository` or remote mirror |
| **Build lifecycle** | When building a module, up to which phase does Maven run? | `compile`, `test`, `package`, `verify` |

The same module can be both a child in an aggregator and a library dependency of another module. However:

- **Being listed in `<modules>`** only means the project is collected by the aggregator; it **does not automatically appear on another project's compile classpath**.
- **Having `<parent>`** enables inheritance and creates a parent constraint in the reactor; it **does not automatically declare a project dependency on a parent JAR**.
- **Having `<dependency>`** expresses artifact usage in the project dependency graph.
- **Having `<dependencyManagement>`** only manages version/scope/defaults when a dependency is actually used; by itself it neither adds a library to the classpath nor creates a reactor sorting edge.
- **Having `<pluginManagement>`** defines version/configuration when a plugin is used; a management entry alone is not an actual plugin declaration used to determine ordering with a plugin module.

### 1.1. Aggregation Is Not Synonymous with Inheritance

An **Aggregator POM**:

```xml
<modules>
    <module>core</module>
    <module>service</module>
    <module>app</module>
</modules>
```

tells Maven to collect three child projects. A **Parent reference** in a child:

```xml
<parent>
    <groupId>dev.training.reactor</groupId>
    <artifactId>reactor-order-lab</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

tells the child to inherit configuration from that POM. Both mechanisms often sit on the same root project, yet they **can be separated**: an aggregator can gather projects that do not inherit from it, and a project can inherit a parent POM without being aggregated by that parent in the current build.

### 1.2. Declaration Order vs. Build Order

For example, the aggregator intentionally writes:

```xml
<modules>
    <module>app</module>
    <module>service</module>
    <module>core</module>
</modules>
```

This order is only an input for collecting projects and can act as a **tie-breaker** if no other constraints exist. Given the graph:

```text
app    --depends-on--> service
service --depends-on--> core
```

then the valid build order is `core` before `service` before `app`. The reactor does not follow the `<modules>` writer's order when doing so violates project dependencies.

## 2. How to Read the Graph Without Reversing Relationship Direction

In this lesson, the convention is:

> `A --depends-on--> B` means **A needs B**; during the build, **B must come before A**.

Example:

```text
app --depends-on--> service --depends-on--> core
```

Expressing build order:

```text
core -> service -> app
```

Both diagrams describe the **same graph**, yet the arrow in the first diagram means **needs**, whereas the arrow in the second diagram means **is built before**. Always state direction clearly when discussing dependencies to avoid inversion.

If two modules have no relationship:

```text
docs       tooling
   \        /
     (no project dependency)
```

Maven can use module declaration order to break ties during a **sequential** build. However, when using a parallel reactor build `-T`, independent projects can run concurrently; **log appearance order is not an absolute contract**.

## 3. Six Relationships Considered by Reactor Sorting

### 3.1. Relationship 1: Project Dependency on Another Module

This is the most common case. In `service/pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>dev.training.reactor</groupId>
        <artifactId>core</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

When `core` is a module in the reactor with the same `groupId:artifactId:version`, Maven knows `service` needs `core`'s artifact. The reactor must place `core` before `service` as a build constraint.

**Note:** a project dependency does not require `compile` scope. Actual dependencies declared in `test`, `provided`, `runtime`, etc., still create a relationship in the build graph when pointing to a module in the reactor, even though they have different **classpaths/transitivity**. Do not confuse a reactor edge with "identical compile classpath across all scopes."

A dependency pointing to the wrong GAV or a different version will not match any module in the reactor. Maven will then try to resolve the artifact from repositories; changing `<modules>` cannot fix this mismatch.

### 3.2. Relationship 2: Plugin Declaration Referencing Another Module

Suppose a module in the reactor actually builds a **Maven plugin artifact**, and another module declares that plugin in `<build><plugins>`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>dev.training.reactor</groupId>
            <artifactId>custom-build-plugin</artifactId>
            <version>1.0.0</version>
        </plugin>
    </plugins>
</build>
```

This is a **conceptual snippet**, not part of the three-module lab. Module `custom-build-plugin` must be a valid Maven plugin, typically using `maven-plugin` packaging and appropriate descriptor/goal configuration. When the plugin project is in the reactor, an actual plugin declaration is a relationship reactor sorting can use.

**Do not treat a plugin declaration as an application code project dependency.** A plugin runs inside the **Maven build classloader/plugin realm**; it does not automatically put plugin classes on the application runtime classpath.

### 3.3. Relationship 3: Plugin Dependency on Another Module

A configured plugin may require a helper JAR produced by an internal module:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <dependencies>
        <dependency>
            <groupId>dev.training.reactor</groupId>
            <artifactId>build-helper</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</plugin>
```

This snippet distinguishes **`<plugin><dependencies>`** from **project `<dependencies>`**; the main lab has no `build-helper`. When `build-helper` is a reactor project, the plugin dependency can create a sorting constraint.

However, a helper in the plugin realm **does not become a runtime dependency** of the Java application just because a plugin uses it. If main source wants to import a class from the helper, the project needs its own appropriate dependency.

### 3.4. Relationship 4: Build Extension Declaration

Maven supports build extensions to extend build, packaging, or lifecycle behavior. An illustrative configuration:

```xml
<build>
    <extensions>
        <extension>
            <groupId>dev.training.reactor</groupId>
            <artifactId>internal-build-extension</artifactId>
            <version>1.0.0</version>
        </extension>
    </extensions>
</build>
```

If `internal-build-extension` is a module in the build, this relationship is among the reactor sorting criteria listed in the Maven 3 guide.

**Practical warning:** build extensions can be resolved by Maven **very early while reading/constructing the project model**, before several phases. Therefore, even though the reactor recognizes a sorting relationship, a custom extension that has never been built before will **not always bootstrap successfully in the same invocation**. Check plugin/extension packaging, Maven version, resolution mechanisms, or build/install the extension beforehand if needed in practice.

### 3.5. Relationship 5: Parent Project Inside the Reactor

A child POM has:

```xml
<parent>
    <groupId>dev.training.reactor</groupId>
    <artifactId>reactor-order-lab</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

If the parent project is in the reactor's project set, Maven has a parent-child relationship for build order/model handling. The parent usually uses `pom` packaging and usually appears before children in the reactor summary.

However, **a parent reference is not like a JAR dependency**:
- It provides inheritance: properties, dependencyManagement, pluginManagement, and other config.
- It does not automatically put a parent's Java artifact onto the child's test/runtime classpath.
- A parent POM can come from a repository outside the reactor, in which case no parent module is needed in the current build.
- `relativePath` is a hint for locating the parent POM on the filesystem, not a rule turning a module into a sibling dependency.

### 3.6. Relationship 6: `<modules>` Order for Tie-Breaking

After considering instantiated constraints, Maven falls back to module declaration order when breaking ties between independent projects. **Do not treat `<modules>` order as a substitute for a dependency declaration.**

For example, given four modules `core`, `service`, `app`, and `docs`:
- `service` needs `core`.
- `app` needs `service`.
- `docs` is independent.

The reactor must ensure `core` before `service` before `app`. Module `docs` can be placed by the tie-breaker or run concurrently during a parallel build; do not assume "`docs` must always be last" simply because `<modules>` lists it last.

## 4. Two Management Elements That Do Not Create Edges: dependencyManagement and pluginManagement

### 4.1. dependencyManagement Only Manages When a Dependency Is Used

Suppose the parent POM contains:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.training.reactor</groupId>
            <artifactId>core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

It **does not create a project dependency from the parent to `core`**, nor does it make every child depend on `core`.

Only when the child actually declares:

```xml
<dependencies>
    <dependency>
        <groupId>dev.training.reactor</groupId>
        <artifactId>core</artifactId>
    </dependency>
</dependencies>
```

does the management entry supply the version and create an actual project dependency, producing a reactor edge if the GAV matches a present module.

A BOM imported via `dependencyManagement` likewise manages versions without turning all artifacts listed in the BOM into project dependencies.

### 4.2. pluginManagement Does Not Automatically Trigger a Custom Plugin

For example, the parent manages:

```xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>dev.training.reactor</groupId>
            <artifactId>custom-build-plugin</artifactId>
            <version>1.0.0</version>
        </plugin>
    </plugins>
</pluginManagement>
```

This is only a management entry. Only when the plugin **is instantiated** via an actual declaration/goal execution in the build does the reactor consider the corresponding plugin relationship.

**Nuance:** `pluginManagement` can still adjust the **version/configuration of a plugin already bound by the default lifecycle** (such as Compiler/Surefire for `jar` packaging). However, a management entry pointing to a custom plugin module alone **does not automatically activate a new plugin** or create a build-order edge to that plugin module.

## 5. Complete Lab: Three-Module Reactor with Modules Listed in Reverse

We create the workspace:

```text
reactor-order-lab/
├── pom.xml                      # parent + aggregator
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/training/reactor/core/MoneyMath.java
│       └── test/java/dev/training/reactor/core/MoneyMathTest.java
├── service/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/training/reactor/service/InvoiceService.java
│       └── test/java/dev/training/reactor/service/InvoiceServiceTest.java
└── app/
    ├── pom.xml
    └── src/main/java/dev/training/reactor/app/BillingCli.java
```

**Roles:**
- `core` depends only on the Java 17 standard library; builds independently of `service/app`.
- `service` **actually depends** on `core`.
- `app` **actually depends** on `service`, and uses `core`'s functionality indirectly.
- Root intentionally sets `<modules>` = `app`, `service`, `core` to verify that the Maven reactor **does not follow that order** when dependency edges exist.

The lab uses Maven 3.9.x, JDK 17+, Maven Compiler Plugin 3.14.1, JAR Plugin 3.4.2, Surefire Plugin 3.6.1, and JUnit Jupiter 5.11.4. The first run requires Maven Central or a suitable mirror to download plugins/JUnit.

### 5.1. Creating the Directories

Linux/macOS, run from the parent directory:

```bash
mkdir -p reactor-order-lab/core/src/main/java/dev/training/reactor/core
mkdir -p reactor-order-lab/core/src/test/java/dev/training/reactor/core
mkdir -p reactor-order-lab/service/src/main/java/dev/training/reactor/service
mkdir -p reactor-order-lab/service/src/test/java/dev/training/reactor/service
mkdir -p reactor-order-lab/app/src/main/java/dev/training/reactor/app
cd reactor-order-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "reactor-order-lab/core/src/main/java/dev/training/reactor/core" | Out-Null
New-Item -ItemType Directory -Force -Path "reactor-order-lab/core/src/test/java/dev/training/reactor/core" | Out-Null
New-Item -ItemType Directory -Force -Path "reactor-order-lab/service/src/main/java/dev/training/reactor/service" | Out-Null
New-Item -ItemType Directory -Force -Path "reactor-order-lab/service/src/test/java/dev/training/reactor/service" | Out-Null
New-Item -ItemType Directory -Force -Path "reactor-order-lab/app/src/main/java/dev/training/reactor/app" | Out-Null
Set-Location reactor-order-lab
```

Create the POM and Java files at the **exact paths** shown in the following subsections. Subsequent `mvn` and `java` commands assume the working directory is root `reactor-order-lab`.

### 5.2. Complete Parent/Aggregator POM: `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.reactor</groupId>
    <artifactId>reactor-order-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <!-- Intentionally reverse the logical dependency order -->
    <modules>
        <module>app</module>
        <module>service</module>
        <module>core</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>dev.training.reactor</groupId>
                <artifactId>core</artifactId>
                <version>${project.version}</version>
            </dependency>
            <dependency>
                <groupId>dev.training.reactor</groupId>
                <artifactId>service</artifactId>
                <version>${project.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.6.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

**Observations:**
- Root has `<packaging>pom</packaging>`, acting as aggregator and parent; it **does not create a main JAR**.
- `<modules>` intentionally places `app` before `service` before `core`; it **does not decide order when dependency edges exist**.
- `<dependencyManagement>` supplies version `1.0.0` for internal artifacts when children declare dependencies; **the management entries themselves do not create edges**.
- `<pluginManagement>` pins versions for child projects to use when plugins run via lifecycle/default bindings, **without generating extra project dependencies on those plugin artifacts**.
- Property `maven.compiler.release=17` tells the compiler to target Java 17.
- Root has no unit test sources; do not set `failIfNoTests=true` across the entire reactor.

### 5.3. Complete Core POM: `core/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training.reactor</groupId>
        <artifactId>reactor-order-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

**Core has no project dependency on `service/app`.** Inheriting the parent does not automatically add any internal dependency. JUnit Jupiter is in `test` scope to support `MoneyMathTest`; it is an external dependency and not a reactor edge between lab modules.

### 5.4. Core Java Source: `MoneyMath.java`

File `core/src/main/java/dev/training/reactor/core/MoneyMath.java`:

```java
package dev.training.reactor.core;

public final class MoneyMath {

    private MoneyMath() {
    }

    public static int subtotal(int unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException(
                "price and quantity must be non-negative");
        }
        return Math.multiplyExact(unitPrice, quantity);
    }
}
```

This is complete Java 17 code. `Math.multiplyExact` detects overflow via `ArithmeticException` instead of silently overflowing `int`; `125 × 3` equals `375`.

### 5.5. Core Unit Test: `MoneyMathTest.java`

File `core/src/test/java/dev/training/reactor/core/MoneyMathTest.java`:

```java
package dev.training.reactor.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MoneyMathTest {

    @Test
    void multipliesPriceAndQuantity() {
        assertEquals(375, MoneyMath.subtotal(125, 3));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(IllegalArgumentException.class,
            () -> MoneyMath.subtotal(125, -1));
    }
}
```

Core has **2 JUnit Jupiter tests**. The Surefire plugin is bound at the `test` phase by `jar` packaging and gets its version from the parent's `pluginManagement`. No manual `surefire:test` execution needs to be added.

### 5.6. Complete Service POM: `service/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training.reactor</groupId>
        <artifactId>reactor-order-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>service</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <!-- Actual dependency: creates reactor edge service -> core -->
        <dependency>
            <groupId>dev.training.reactor</groupId>
            <artifactId>core</artifactId>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

`<version>` is omitted in the `core` dependency because parent `dependencyManagement` already manages the version. **The reactor edge still exists** because `service` has an actual `<dependency>` entry; `dependencyManagement` only supplies the version.

When encountering a "version is missing" error, check whether the parent is actually resolved, whether the project properly inherits `dependencyManagement`, and whether the dependency GAV matches the managed entry.

### 5.7. Service Java Source: `InvoiceService.java`

File `service/src/main/java/dev/training/reactor/service/InvoiceService.java`:

```java
package dev.training.reactor.service;

import dev.training.reactor.core.MoneyMath;

public final class InvoiceService {

    public String receipt(int unitPrice, int quantity) {
        int value = MoneyMath.subtotal(unitPrice, quantity);
        return "Total: " + value + " VND";
    }
}
```

`InvoiceService` imports `MoneyMath` from `core`. If you delete the `core` project dependency from the `service` POM, the compiler is not guaranteed to see `MoneyMath`. Simply listing both modules at root **cannot fix the classpath**.

### 5.8. Service Unit Test: `InvoiceServiceTest.java`

File `service/src/test/java/dev/training/reactor/service/InvoiceServiceTest.java`:

```java
package dev.training.reactor.service;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InvoiceServiceTest {

    @Test
    void formatsSubtotalFromCore() {
        InvoiceService service = new InvoiceService();
        assertEquals("Total: 375 VND", service.receipt(125, 3));
    }
}
```

Service has **1 JUnit Jupiter test**. When running the lifecycle on `service` with properly resolved dependencies, the test verifies both service logic and interaction with compiled `core`.

### 5.9. Complete App POM: `app/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training.reactor</groupId>
        <artifactId>reactor-order-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <!-- Actual dependency: creates reactor edge app -> service -->
        <dependency>
            <groupId>dev.training.reactor</groupId>
            <artifactId>service</artifactId>
        </dependency>
    </dependencies>
</project>
```

App only declares `service` directly because `BillingCli` source uses `InvoiceService`. `service` in turn has a compile dependency on `core`, so Maven's dependency mechanism brings `core` onto the app runtime classpath transitively in the lab scenario.

**However:** do not rely long-term on transitive dependencies to import `core`'s API directly in `app`. If `BillingCli` actually imports `MoneyMath`, consider declaring `core` as a **direct dependency** of `app` so the POM contract is clear and avoids depending on `service`'s internal implementation structure.

App has no `src/test/java` in the lab; Surefire in `app` finds no tests and does not fail under default policy. **Do not copy `failIfNoTests=true` from core/service to every module** without a clear policy decision.

### 5.10. App Java Source: `BillingCli.java`

File `app/src/main/java/dev/training/reactor/app/BillingCli.java`:

```java
package dev.training.reactor.app;

import dev.training.reactor.service.InvoiceService;

public final class BillingCli {

    private BillingCli() {
    }

    public static void main(String[] args) {
        InvoiceService service = new InvoiceService();
        System.out.println(service.receipt(125, 3));
    }
}
```

This Java 17 class has `main()` and imports only the API from module `service`. Its stdout depends on `core`'s calculation, making it a small end-to-end runtime check across all three modules.

## 6. Running the Build and Reading the Maven Reactor Build Order

From the root directory:

```bash
mvn -version
mvn -B -ntp clean verify
```

Maven collects the root aggregator along with the three child projects. Because of the relationship graph:
- Root is the parent/aggregator of the three child modules.
- `service` depends on `core`.
- `app` depends on `service`.

**The valid order Maven displays in Reactor Build Order is:**

```text
reactor-order-lab
core
service
app
```

This is the **expected ordering of project entries**, not the full character-by-character Maven stdout. Displayed names may use artifactId or `<name>`, and the log contains other `[INFO]` lines. What is worth verifying is **`core` before `service` before `app`, regardless of `<modules>` being declared in reverse**.

### 6.1. What Happens During the Build

With sequential `mvn clean verify`:
1. The root POM project is processed according to phases matching `pom` packaging.
2. `core` compiles `MoneyMath`, runs 2 unit tests, and creates `core-1.0.0.jar` in the `package` phase.
3. `service` resolves internal `core` from the reactor, compiles `InvoiceService`, runs 1 unit test, and creates `service-1.0.0.jar`.
4. `app` resolves internal `service` (and required dependencies), compiles `BillingCli`, and creates `app-1.0.0.jar`.
5. Maven finishes `verify` on modules with corresponding goals; it does not deploy artifacts because it does not reach `deploy`.

This description follows **dependency order**. Maven uses reactor artifacts/classes depending on phase and type; just because a project precedes another does not mean every attached artifact, classifier, or plugin metadata exists at every phase.

### 6.2. Expected Test Summary Content

```text
core:    Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
service: Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
app:     No tests to run (per default policy/configuration)
```

This is a **statistical summary**, not exact Maven stdout. Check `surefire:test` goal logs, test class names, and reports in each `target/surefire-reports` if CI needs to assert test counts.

### 6.3. Inspecting Output JARs

From root after the build:

```bash
jar --list --file core/target/core-1.0.0.jar
jar --list --file service/target/service-1.0.0.jar
jar --list --file app/target/app-1.0.0.jar
```

Representative class entries:

```text
core JAR:    dev/training/reactor/core/MoneyMath.class
service JAR: dev/training/reactor/service/InvoiceService.class
app JAR:     dev/training/reactor/app/BillingCli.class
```

This is not the complete listing; JARs contain other metadata. In the lab, each main JAR **does not bundle** dependencies like Shade/Assembly, so when `app` uses `core`/`service` outside Maven, a valid classpath must be provided.

### 6.4. Running the Java Application from the Three Module Outputs

Linux/macOS:

```bash
java -cp "app/target/classes:service/target/classes:core/target/classes" dev.training.reactor.app.BillingCli
```

Windows PowerShell:

```powershell
java -cp "app\target\classes;service\target\classes;core\target\classes" dev.training.reactor.app.BillingCli
```

**Exact stdout of the Java program `BillingCli.main`:**

```text
Total: 375 VND
```

This is the Java application output, **distinct from the full Maven log**. Do not add JUnit to the runtime classpath because the app uses only production code.

### 6.5. Why Not Run `java -jar app/target/app-1.0.0.jar`?

Because the lab POM neither sets `Main-Class` in the manifest nor bundles `service`/`core` into the app JAR. Running a simple `java -jar` causes the Java launcher to report a missing main manifest attribute or missing dependencies.

That is **not a reactor sorting bug**. Reactors order project builds; packaging an executable distribution/runtime classpath is a separate concern.

## 7. How Does the Maven Reactor Select Projects?

The Reactor addresses at least two separate questions:
1. **Which projects are selected to participate in the build?** Influenced by aggregator, `-pl`, `-am`, `-amd`, `-rf`, `-N`, etc.
2. **Once selected, what build order is chosen?** Driven by constraints from actual relationships and `<modules>` order as a tie-breaker.

Do not conflate **selection** with **sorting**. If a needed project was excluded from the selected reactor, Maven cannot build it merely by sorting the remaining ones.

### 7.1. `-pl` / `--projects`: Selecting a Subset

From the lab root:

```bash
mvn -B -ntp -pl :service test
```

This command explicitly selects project `service` (via `:artifactId` selector). It **does not automatically** include `core` in the build if you omit `-am`. On a machine whose old local repository contains `core:1.0.0`, building `service` might "accidentally" succeed using the stale artifact. On clean CI, a `Could not resolve dependencies` error will occur.

To select a module by relative path:

```bash
mvn -B -ntp -pl service test
```

**Distinction:** `-pl service` is interpreted as a module path named `service`, whereas `-pl :service` selects the project by `artifactId`. In projects nested across multiple directories where artifact names differ from folder names, the `:artifactId` selector clarifies the target. You can also use GAV selector `groupId:artifactId` to avoid duplicate artifactId ambiguity.

### 7.2. `-am` / `--also-make`: Adding Upstream Dependencies

```bash
mvn -B -ntp -pl :app -am clean verify
```

This command selects `app` and the projects required in the **reactor dependency graph** to build `app`, which in the lab are `service` and `core`; Maven also handles parent/aggregator appropriately for reactor selection.

Logical order:

```text
core -> service -> app
```

**`-am` does not mean "build every module at root."** If root also had an independent `docs` module that `app` does not depend on, that module would not necessarily be selected just because of `-am`.

`-am` can only include projects **known to the reactor**. It does not clone another repository, create projects absent from `<modules>`, or start databases/network services.

### 7.3. `-amd` / `--also-make-dependents`: Adding Downstream Consumers

```bash
mvn -B -ntp -pl :core -amd clean verify
```

Selects `core` and projects that **depend on it** in the reactor. With the lab graph, `service` and `app` are downstream dependents along the dependency chain. This is useful for running impact checks when modifying a core library.

Comparison:
- `-pl :app -am`: selects `app` and **what `app` needs**.
- `-pl :core -amd`: selects `core` and **what needs `core`**.
- `-pl :service -am`: selects `service` and `core`; not necessarily `app`.
- `-pl :service -amd`: selects `service` and `app`; **does not automatically include upstream `core` just because of `-amd`**, so be careful if the local repository lacks the `core` artifact.

`-am` and `-amd` can be combined when appropriate, but verify the selected module set rather than assuming everything is included unconditionally.

### 7.4. `-rf` / `--resume-from`: Resuming from a Failed Module

If a reactor build stops at `service`:

```bash
mvn -B -ntp -rf :service verify
```

requests continuing the build list from the specified module under Maven 3 mechanics. **Important:** `-rf` does not rebuild every upstream dependency needed by the failed module. If the previous run only reached `verify`, `core` may not be **installed** in the local repository, so resuming from `service` **can fail to resolve `core` in a clean environment**.

Solutions:
- Re-run root `mvn clean verify` when cost is acceptable.
- Or build/install upstream artifacts at the right version in a controlled way before resuming.
- Or use `-pl :service -am verify` to include upstream modules in the invocation, if suitable.
- Never work around this by changing a dependency version to an old artifact sitting in the local repository.

Maven 4 changes subproject selection/resume behavior; consult Maven 4 docs before migrating pipelines to `-r` or newer options.

### 7.5. `-N` / `--non-recursive`: Building Only the Current Project

```bash
mvn -B -ntp -N validate
```

At root, this command **does not descend into submodules**; it processes only the root POM. It is useful for parent metadata operations, yet is **not** a verification command for Java classes in `core`, `service`, and `app`.

`-N` does not permanently remove `<modules>` from the POM; it only changes how one invocation enters the reactor.

### 7.6. `-T` / `--threads`: Parallel Reactor Builds

```bash
mvn -B -ntp -T 2 clean verify
```

Allows Maven to run reactor projects concurrently without violating dependency relationships and plugin constraints. In the lab, the chain is linear `core -> service -> app`, so **these three modules still have ordering constraints**; adding threads will not compile `app` before `service`.

With multiple independent branches, Maven can run them in parallel. Log timestamps and interleaving of independent modules can then vary across runs.

**Do not confuse `-T 2` with "two JUnit test methods running concurrently."** `-T` is reactor/project-level parallelism; parallel JUnit/Surefire requires separate framework/plugin configuration.

## 8. Why `-am` Does Not Replace the Appropriate Lifecycle Phase

The reactor orders projects based on dependencies, yet **a dependency may require an artifact not yet created at the current phase**.

For example:
- A producer project has an execution creating an **attached test JAR** via `maven-jar-plugin:test-jar` in the `package` phase.
- A consumer declares a dependency of type `test-jar` with classifier `tests`.
- You run `mvn -pl :consumer -am test`.

Even though `-am` places the producer into the reactor before the consumer, the producer **only runs through the `test` phase**; the attached test JAR **is normally not created yet** because `jar:test-jar` binds to `package`. The consumer may fail to resolve the classifier artifact in a clean environment.

**Solution:** design phases/workflows so the required artifact is actually created, typically building the producer through `package`/`verify`/`install`. Do not expect topological sorting to invoke later-phase plugin goals early.

Similar situations occur with:
- Artifacts created by `shade:shade` or `assembly:single` in the `package` phase.
- Plugin artifacts needing separate descriptors built.
- Generated sources/resources existing only after a specific goal.
- Test fixtures created in `pre-integration-test` yet needed earlier in `test`.

Reactor order is **project order**, not a promise that every upstream project output is available at every phase.

## 9. GAV, Version Matching, and Dependency Resolution

For an internal dependency to match a reactor module, check **artifact coordinates**:

```text
groupId:artifactId:version
dev.training.reactor:core:1.0.0
dev.training.reactor:service:1.0.0
dev.training.reactor:app:1.0.0
```

Common mistakes:
1. Module `core` has `version=1.0.0`, yet consumer requests `core:1.1.0`.
2. Consumer mistypes `groupId`, e.g., `dev.training.reactors`.
3. Child POM does not inherit the parent as assumed and gets a different version.
4. `dependencyManagement` points to a different version than the reactor project.
5. Project is omitted from aggregator `<modules>` or excluded via `-pl`.
6. Artifact has a classifier/type other than main JAR while the project builds only the main artifact.
7. Maven picks a stale dependency from a local/remote repository because the reactor graph lacks that project.

### 9.1. When Local Passes and CI Fails

A developer's machine may still have `core:1.0.0` from an earlier `mvn install`. If you run only:

```bash
mvn -pl :app test
```

without `-am`, Maven can fetch internal JARs from the local repository. On clean CI lacking those artifacts, resolution errors appear. Use a root reactor build or `-pl :app -am` to avoid relying on **accidental cache**.

### 9.2. Scope Differs from Version

`<scope>test</scope>` does not change `groupId:artifactId:version`. A test-scope dependency still requires the right artifact and can create a dependency edge. Scope controls classpath/transitivity per Maven's dependency mechanism.

### 9.3. SNAPSHOT and Release Mismatch

If parent has `version=1.0-SNAPSHOT` while a consumer requests `core:1.0.0`, those are two different coordinates. Do not fix this by moving `core` to the top of `<modules>`; unify dependency versions or publish artifacts at the intended version.

## 10. Dependency Cycles Between Modules

The reactor requires a **valid topological order**. If `A` needs `B` and `B` simultaneously needs `A`:

```text
A --depends-on--> B
B --depends-on--> A
```

no order can build each before the other. Maven will report a graph cycle error, such as `ProjectCycleException` or a message stating the reactor contains a cyclic reference.

**Never resolve a dependency cycle by changing `<modules>` order.** You must fix the **dependency graph design**, for example:
- Extract shared APIs/interfaces into a third module `contracts`.
- Invert direction via dependency inversion: higher-level module uses an interface, while implementation is provided by a lower module or runtime wiring.
- Move shared test utilities into a separate `test-support` module when test code causes a cycle.
- Replace cross-module static calls with SPI/`ServiceLoader` or injection per architecture.
- Never add an `optional` dependency just to hide a cycle; `optional` controls transitivity for consumers, not breaking dependency cycles within the reactor.

Refactored graph example:

```text
contracts
  |       \
  v        v
module-a  module-b
```

Both `module-a` and `module-b` use `contracts` without depending on each other, so they can build after `contracts` per the constraints.

## 11. Plugin Projects and Build Extensions: How Do They Differ from Library Dependencies?

| Relationship | Target Used | Where Present | Creates Java Application Classpath Project Dependency? |
| --- | --- | --- | --- |
| `<dependencies><dependency>` | Library artifact | Main/test/runtime classpath by scope | Yes, depending on scope. |
| `<build><plugins><plugin>` | Maven plugin | Build plugin realm | Does not automatically create a Java application dependency. |
| `<plugin><dependencies>` | Dependency for plugin | Plugin classloader/realm | Not automatically. |
| `<build><extensions>` | Maven build extension | Build/model/extension realm | Not automatically. |
| `<parent>` | Parent POM | Inheritance/model | Not automatically. |
| `dependencyManagement` | Manages dependency coordinates | POM model | Only when the dependency is used. |
| `pluginManagement` | Manages plugin version/config | POM model | Only when the plugin is used. |

Every relationship that is **actually instantiated** can affect reactor sorting if the target module is in the reactor. However, **they are not synonymous** and do not populate the same classpath.

### 11.1. A Maven Plugin Module Needs Proper Packaging and Descriptors

An internal Maven plugin normally has:

```xml
<packaging>maven-plugin</packaging>
```

along with plugin annotations/descriptors or compatible mechanisms. Taking an arbitrary `jar` project, placing it in `<build><plugins>`, and expecting a goal to run is wrong. Consult **Maven Plugin Tools** and your current Maven version.

### 11.2. Build Extensions and Bootstrapping

Exercise special care with internal build extensions because Maven may need to load the extension while constructing the project model. Reactor sorting is a necessary condition, yet **does not guarantee every extension absent from repositories can bootstrap in one shot**. Large projects often publish extensions/build parents first or use a separately verified bootstrap mechanism.

### 11.3. Parent Version and pluginManagement Do Not Replace Plugin Dependencies

If a custom plugin is **managed** yet the child has not declared its use or the lifecycle has not instantiated it, there is no plugin relationship from the `pluginManagement` entry alone. This is an important distinction when reading large POMs: look at the **effective project model and actual executions**, rather than inferring from a management block copied into a parent.

## 12. Failure Policies When Building the Reactor

Maven has options controlling how it reacts when a module fails.

| Option | Meaning | Note |
| --- | --- | --- |
| `-ff` / `--fail-fast` | Stop the reactor upon detecting a failure; typically default behavior. | Reduces work after an error; downstream dependents are typically skipped. |
| `-fae` / `--fail-at-end` | Continue building independent projects that can build, then report failure at the end. | Good for collecting multiple errors, yet still cannot build downstreams needing the failed module. |
| `-fn` / `--fail-never` | Maven continues and does not return a failure exit status per command behavior. | High risk in CI; exit code 0 can mask build failures. |

Example when wanting to collect multiple results without losing the verification gate:

```bash
mvn -B -ntp -fae clean verify
```

If `core` fails, `service`/`app` are skipped due to depending on `core`, while other independent modules can still build. `-fae` does not tell Maven to "ignore the entire dependency graph."

**In CI, do not use `-fn` just to avoid red pipelines**, unless a job is purely diagnostic and another gate checks actual failures. A build failure does not become a success by passing this flag.

### 12.1. Reactor Summary Is the Source for Inspection

In Maven logs, the `Reactor Summary` section shows each module's status: `SUCCESS`, `FAILURE`, `SKIPPED`, etc. It helps identify the first failing module, affected downstream modules, and overall status. However, display names and log line formatting can vary across versions/plugins.

Analyze the **goal that produced the error** (compiler, surefire, jar, plugin resolution, dependency resolution) before changing reactor order.

## 13. Diagnosing When Modules Do Not Build as Expected

### Error A — Wanted Core Built First, Yet Maven Reports Missing Class in Service

Possible causes:
- `service` lacks an actual project dependency on `core`.
- `groupId/artifactId/version` mismatch.
- Compiler source imports the wrong package.
- `core` is not in the selected reactor subset.
- `core` artifact type/classifier is wrong.

**Resolution:** inspect `service/pom.xml` and expected GAV. Do not merely reorder `<modules>`.

### Error B — Maven Still Runs App Before Core

First verify there is an **actual project dependency chain** `app -> service -> core`. If root only used `dependencyManagement` to list module names, Maven has no edges yet. `<modules>` can cause `app` to run first when no other relationship exists. Fix by declaring real dependencies in the proper modules.

### Error C — Project Built, Yet Consumer Picks Up a Stale Artifact

You may have run `-pl :app` without `-am`, or the consumer ran in a separate Maven invocation that resolves only from repositories. Use the reactor root/`-am` to include upstream modules, or install/deploy the right version when intentionally using an independent consumer.

### Error D — Reactor Cycle

`A` needs `B` and `B` needs `A`. Maven cannot find a topological order. Extract an interface module, invert dependencies, or refactor the architecture. Changing module order, disabling tests, or skipping plugins does not solve the root issue.

### Error E — `mvn -rf :service verify` Fails Dependency Resolution

`-rf` in Maven 3 does not rebuild skipped upstream modules. If `core` is not installed in the repository, `service` cannot resolve the artifact. Use a root build or `-pl :service -am verify`.

### Error F — `-am` Included Upstream, Yet Classifier Test JAR Is Still Missing

The attached test JAR is created in `package`, whereas you ran only through `test`. Reactor sorting is right, yet **the phase has not produced the artifact**. Use the right lifecycle phase or redesign publication of test utilities.

### Error G — Build Extension or Custom Plugin Not Loaded

Plugin/build extension realms have different resolution requirements from project library JARs. You may need to publish the extension/plugin first or change the bootstrap model. Never add this dependency to main `<dependencies>` just to "force" ordering.

### Error H — Multi-Module Build Is Slow Despite `-T`

A linear graph `core -> service -> app` offers little parallelism. `-T` only helps when independent modules exist. Diagnose the reactor dependency graph and plugin thread-safety rather than merely increasing thread counts.

### Error I — Root POM Has Modules Yet `-N` Shows No Submodules

`--non-recursive` was requested, so Maven processes only the current project. Remove `-N` if you want the reactor to enter children.

### Error J — Tests Do Not Run in App

The lab app has no test sources. If CI requires tests per module, add unit tests and configure `failIfNoTests` per module policy. This is not a reactor sorting bug.

## 14. What Are Dependency Tree, Effective POM, and Reactor Logs Used to Check?

| Tool | Question Answered |
| --- | --- |
| `mvn help:effective-pom` | Effective configuration after inheritance, management, profiles. |
| `mvn dependency:tree` | Resolved project dependency graph with scopes/version mediation. |
| `Reactor Build Order` | How Maven ordered participating projects in the invocation. |
| `Reactor Summary` | Which modules succeeded/failed/skipped. |
| `mvn -pl ... -am` | Module subset including which upstream dependencies. |
| `mvn -pl ... -amd` | Module subset including which downstream dependents. |
| `jar --list` | Which classes/resources an artifact contains after packaging. |

**No single command replaces all others**:
- `dependency:tree` does not list all plugin/build extension/parent relationships like a full reactor graph.
- `effective-pom` shows post-inheritance config, yet does not dictate which modules CLI flags select.
- `Reactor Build Order` shows the build schedule, yet does not prove the Java application's runtime classpath is complete.
- `jar --list` confirms contents, yet does not explain dependency scopes or transitivity.

### 14.1. Viewing Effective POM of Service

```bash
mvn -B -ntp -pl :service org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom
```

Verify that dependency `core` received version `1.0.0` from `dependencyManagement`. If the command cannot resolve the plugin offline, the plugin must be in cache or a valid repository; do not mistake a plugin download error for a sorting error.

### 14.2. Viewing Dependency Tree from Reactor Root

After running `install` so artifacts can resolve independently:

```bash
mvn -B -ntp install
mvn -B -ntp -pl :app org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

In `app`'s graph, you should see `service` and `core` per the current dependency graph, though exact formatting may vary by Dependency Plugin version.

`mvn install` writes artifacts to the local repository; it is **not required for every reactor verify**. Use it only when testing independent artifact resolution, direct plugin calls, or scenarios with consumers outside the reactor.

## 15. Designing a Good Reactor Graph for Real Projects

A common multi-module structure:

```text
platform-bom       [dependencyManagement]
core-api           [public abstractions]
core-impl          [depends on core-api]
service            [depends on core-api / core-impl]
web-app            [depends on service]
integration-tests  [depends on app/artifact or service]
```

Do not treat this as a mandatory template. Design goals are:
- Dependency edges go **one way** per architecture.
- Avoid dependency cycles.
- Separate API from implementation.
- Separate modules with special lifecycles, such as Maven plugins, generated sources, test fixtures, and distributions.
- Use `dependencyManagement` to unify versions while still declaring `<dependencies>` where actually used.
- Avoid forcing every module to depend on a bloated "commons" unless needed.
- Keep parent/aggregator POMs stable and clear.
- Manage publication/repository contracts when modules are built or consumed independently.
- Place integration-test modules where packaged artifacts are needed, not relying on local cache luck.

### 15.1. Why Separate API and Implementation?

If `service` and `plugin` need to call each other, extract shared interfaces into `api`. Then:
- `service` depends on `api`.
- `plugin` depends on `api`.
- Neither needs to depend on the other.
- The reactor can build `api` before both.

That design makes reactor sorting simple, builds faster, and versioning clearer.

### 15.2. Do Not Turn the Aggregator into a "Dependency God Object"

A root POM typically serves as parent/aggregator and manages configuration. Do not put main code and a giant JAR in the parent just so every module "sees everything else." `pom` packaging and `<modules>` coordinate builds/metadata, not replace Maven dependency declarations.

## 16. CI Pipelines and Avoiding False-Green Builds

A reliable multi-module pipeline should:

1. **Run from the right root aggregator** or select a `-pl` subset with appropriate `-am`.
2. **Pin JDK/Maven versions** so local and CI are consistent.
3. **Avoid relying on stale artifacts in the local Maven repository**; test on clean CI or isolated local repos when investigating.
4. **Pin Maven Compiler/Surefire/JAR plugin versions** via parent/`pluginManagement`.
5. **Check Reactor Build Order** after adding/editing internal dependencies.
6. **Never edit only `<modules>`** to solve classpath errors.
7. **Pick the right phase** if consumers need attached classifier artifacts or generated resources.
8. **Use `-fae` to collect failures on independent branches**, while still failing CI if any module fails.
9. **Never use `-fn` in a release gate**.
10. **Never assume `-rf` brings upstream artifacts along** in Maven 3.
11. **Never assume `-T` lets you ignore dependency relationships**; parallelism runs only where the graph allows.
12. **Keep unit tests and reports per module**, reading `Reactor Summary` and exit code.
13. **Separate integration tests/quality gates** into appropriate phases and modules.
14. **Track each module's `groupId/artifactId/version`** to avoid reactor/repository resolution mismatches.
15. **Verify artifacts publish under exact coordinates**, never overwriting immutable releases.
16. **Run a Java smoke test with a real classpath** outside Maven to verify the runtime dependency graph.

Baseline command for the lab or many small multi-module projects:

```bash
mvn -B -ntp clean verify
```

It builds from root through the lifecycle up to `verify`, without deploying. If the pipeline has integration environments or publication constraints, add further configuration; `verify` does not automatically create external services or containers.

## 17. Self-Check Exercises and Answers

**Q1.** What does the Reactor do?

**Answer:** Collects modules, sorts projects by actual relationships, and builds the selected projects.

**Q2.** In the lab, `<modules>` lists `app, service, core`. What is the actual build order?

**Answer:** With sequential Maven 3 and the declared parent/graph, the logical order is root parent → `core` → `service` → `app`.

**Q3.** Why does `service` build after `core`?

**Answer:** Because `service/pom.xml` has an actual project dependency on `core` with coordinates managed by parent `dependencyManagement`.

**Q4.** Does putting `core` in root `<dependencyManagement>` make `app` depend on `core`?

**Answer:** Not yet. Management only supplies versions/defaults; it does not create a dependency/edge.

**Q5.** Does declaring a custom plugin module in `<pluginManagement>` force the reactor to build that module first?

**Answer:** Not from the management entry alone. An instantiated plugin declaration/usage is required.

**Q6.** Name at least four relationship types considered by Maven 3 reactor sorting.

**Answer:** Project dependency, plugin declaration, plugin dependency, build extension; plus parent relationship when the parent is in the reactor, and `<modules>` order as tie-breaker.

**Q7.** Are the Parent POM and Aggregator POM always the same object?

**Answer:** No. They are often combined at root, yet inheritance and aggregation are two independent concepts.

**Q8.** What is `mvn -pl :app -am clean verify` used for?

**Answer:** Selects `app` and the reactor projects `app` needs; in the lab, that includes `service` and `core`.

**Q9.** How does `mvn -pl :core -amd clean verify` differ from `-am`?

**Answer:** `-amd` selects dependents/downstream of `core`; `-am` selects dependencies/upstream of the specified project.

**Q10.** Why does `mvn -pl :app test` sometimes pass locally yet fail in CI?

**Answer:** The local repo may have stale `core`/`service` artifacts; without `-am`, upstream projects are not necessarily built in the invocation.

**Q11.** Does `-rf :service` automatically rebuild `core`?

**Answer:** Not by default in Maven 3; if `core` is not installed and is excluded from the selected reactor, `service` may fail to resolve the dependency.

**Q12.** Can a cycle `A->B->A` be fixed merely by reordering `<modules>`?

**Answer:** No. You must extract interfaces/contracts, fix dependency direction, or refactor the graph to be acyclic.

**Q13.** Could `-T 2` ever build `app` before `service`?

**Answer:** No. A parallel reactor must still honor dependencies; only independent modules can run concurrently.

**Q14.** In the lab, what is the exact Java stdout when running `BillingCli.main`?

**Answer:** One line: `Total: 375 VND`.

**Q15.** Does a root with `packaging=pom` automatically produce a JAR?

**Answer:** Not in the default lifecycle; child `jar` projects create their own artifacts.

**Q16.** Why can `mvn -pl :consumer -am test` miss an upstream's test JAR?

**Answer:** Attached test JARs are created in the `package` phase, whereas the `test` phase has not produced that artifact yet; proper reactor sorting does not alter the lifecycle.

**Q17.** How does `-fae` differ from `-fn` in a way that matters to CI?

**Answer:** `-fae` tries to complete independent branches and then reports failure; `-fn` can yield exit code 0 despite build errors, which is unsuitable for release gates.

**Q18.** Do project dependencies and plugin dependencies put classes onto the same application classpath?

**Answer:** No. Project dependencies affect classpaths per scope; plugin dependencies live in the plugin realm.

**Q19.** If `service`'s `core` dependency points to version `1.1.0` while the reactor has `core:1.0.0`, what happens?

**Answer:** It will not match the reactor project, and Maven must resolve version `1.1.0` from repositories or fail. Fix the coordinates/version rather than reordering modules.

**Q20.** Where do you look to find the first failing module in a build?

**Answer:** The goal/error name in the Maven log and `Reactor Summary`; then examine stack traces/compilation diagnostics/reports per module.

## 18. Official Documentation for Cross-Reference

- [Apache Maven – Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor collection, sorting rules, instantiated relationships, `-pl`/`-am`/`-amd`/`-rf`, and failure policies.
- [Apache Maven – POM Reference](https://maven.apache.org/pom.html): `<modules>`, aggregation vs. inheritance, dependencies, `dependencyManagement`, and `pluginManagement`.
- [Apache Maven – Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): GAV, scopes, version mediation, transitivity, and BOMs.
- [Apache Maven – Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): goals/phases and default bindings for `jar`/`pom` packaging.
- [Apache Maven – Introduction to Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html): profile activation that can alter modules/dependencies in matching setups.
- [Apache Maven Plugin Tools – Introduction](https://maven.apache.org/plugin-tools/): developing Maven plugin modules and plugin descriptors.
- [Apache Maven JAR Plugin – jar:test-jar](https://maven.apache.org/plugins/maven-jar-plugin/test-jar-mojo.html): attached test JAR in the `package` phase, important when reactor consumers need classifiers.
- [Apache Maven – Maven CLI Options Reference](https://maven.apache.org/ref/current/maven-embedder/cli.html): syntax and meaning of build options.
- [Apache Maven – Maven 4 Multiple Subprojects Guide](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html): differences when using Maven 4; do not apply unconditionally from Maven 3.
