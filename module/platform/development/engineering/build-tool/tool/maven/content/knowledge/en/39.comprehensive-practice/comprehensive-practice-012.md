# Reading an Unfamiliar Maven Project Using Its POM and Helper Commands

## 1. Objectives of This Comprehensive Practice

You just inherited a Java/Maven repository with no handover. Before fixing bugs, upgrading libraries, or running CI, answer: **what artifacts does the project build, how many modules exist, what are the dependency relationships, what do parent and BOM manage, which plugins actually run, which profiles are active, which Java/Maven versions are required, and which command verifies what?**

A repository can print `BUILD SUCCESS` on module A while module B's unit tests never ran. Likewise, omitting `<version>` in a child `<dependency>` is not necessarily a POM error because a parent's `dependencyManagement` may supply it.

This lesson follows the order **static config reading → understanding the effective model → checking the graph → running lifecycle in a safe environment → cross-checking reports → writing a project understanding report**.

Upon completion, you can:
- Read root/child POMs, distinguishing aggregator from parent, GAV, and `packaging`.
- Read `properties`, `dependencies`, `dependencyManagement`, `plugins`, `pluginManagement`, `profiles`, `repositories`, `pluginRepositories`, and `distributionManagement` accurately.
- Use Maven Help Plugin: `active-profiles`, `all-profiles`, `effective-pom`, `effective-settings`, `evaluate`, `describe`.
- Use Maven Dependency Plugin: `dependency:tree`, direct/transitive dependencies, scopes, and version management.
- Understand `-pl`, `-am`, `-amd`, `-f`, `-N`, and partial builds.
- Build a **Java 17** project with **3 child modules / 6 unit tests**, and an application with exact stdout.
- Produce a project profile separating **known from files / observed from Maven / not verified**.

### 1.1. Safety Rules When Inspecting an Untrusted Repository

Never run `mvn install`, `mvn deploy`, `mvn verify`, or even `mvn validate` before reviewing `pom.xml`, `.mvn/extensions.xml`, profiles, and plugin executions. A Maven goal can execute plugin/extension code, download artifacts, write files, spawn shell commands, or access networks/services.

**Help Plugin is also executable code** and may download from a repository. Until trust is established:
1. Open files in a viewer without executing scripts.
2. Inspect build plugins, extensions, and CI shell commands.
3. Never supply production tokens or SSH credentials.
4. Use a restricted-privilege, network-limited sandbox/VM/container when authorized.
5. Run Maven goals only after adequate review.
6. Never run `mvn deploy` to discover remote repositories; read `distributionManagement`.
7. Never publish raw `settings.xml`, effective settings, or `mvn -X` logs that may leak secrets.

## 2. Process for Exploring a Maven Project

```text
New repo
  |
  +--> [A] Read pom.xml, child POMs, .mvn/, CI YAML
  |         Identify roles / plugins / extensions / trust
  |
  +--> [B] Read GAV, modules, properties, dependency management
  |         Sketch reactor graph, build goals, profiles
  |
  +--> [C] Check Maven/JDK/Wrapper
  |         Use only reviewed binaries
  |
  +--> [D] Help Plugin in a safe environment
  |         active-profiles, effective-pom, evaluate, describe
  |
  +--> [E] Dependency Plugin
  |         dependency:tree, scopes, mediation
  |
  +--> [F] Test/verify on selected modules
  |         Inspect test reports + Reactor Summary
  |
  +--> [G] Record findings, unverified parts, and risks
```

| Question | Read statically | Cross-check with Maven |
| --- | --- | --- |
| What is the main project? | Root GAV, packaging | `help:evaluate` |
| How many modules? | `<modules>` | Reactor Build Order |
| Which Java version? | Compiler/Toolchains/Enforcer | `mvn -version` |
| Which profile runs? | Profiles in POM/settings | `help:active-profiles` |
| Which plugins run? | Executions and lifecycle bindings | Build log / plugin goal |
| Which dependency versions? | Parent/BOM/management | Effective POM, tree |
| Which tests run? | Surefire/Failsafe config | XML reports and test count |
| Does CI run the full build? | Workflow command, `-pl` | Reactor Summary |
| Where are repositories? | POM repositories, settings mirrors | Resolution logs |
| What remains unknown? | Reading findings + assumptions | Mark `NOT VERIFIED` |

**Never turn numbers merely predicted from the POM into "verified."** A test only PASSES if it actually executed, not merely because a test folder exists.

## 3. Identifying the Root POM and Project Layout

Common Maven markers:

```text
repository/
├── pom.xml
├── .mvn/
│   ├── wrapper/maven-wrapper.properties
│   ├── maven.config
│   └── extensions.xml
├── mvnw
├── mvnw.cmd
├── src/                 (single-module, optional)
├── module-a/            (multi-module, optional)
└── .github/workflows/   (or Jenkinsfile, .gitlab-ci.yml)
```

Not every file is always present. `pom.xml` is the Maven project model. `.mvn/maven.config` may hold default CLI arguments affecting Maven invocations. `.mvn/extensions.xml` loads build extensions when Maven starts. Maven Wrapper pins the Maven distribution without pinning JDK/settings/plugins.

### 3.1. GAV and Packaging

```xml
<groupId>dev.study</groupId>
<artifactId>unknown-project-lab</artifactId>
<version>1.0.0-SNAPSHOT</version>
<packaging>pom</packaging>
```

GAV = `dev.study:unknown-project-lab:1.0.0-SNAPSHOT`. `pom` packaging typically indicates a parent/aggregator; `jar` packaging in children binds compiler, surefire, and jar goals to the lifecycle. If a child omits `groupId` or `version`, check parent inheritance before calling it an error.

### 3.2. Aggregator vs. Parent

- **Aggregator:** declares `<modules>` with relative paths so the reactor collects projects.
- **Parent:** referenced by children via `<parent>`, supplying inherited properties, management, plugins, and configuration.
- One root POM can play both roles, yet aggregation and inheritance are **not synonymous**.
- A child can inherit a parent from a remote repository outside the reactor; conversely, a module listed by an aggregator can inherit a different parent.

### 3.3. Maven Reactor Sort

The Maven reactor **collects → sorts → builds**. Sorting uses real dependency, parent, plugin, and extension relationships, not blindly the order in `<modules>`. An entry present only in `dependencyManagement` **creates no dependency edge**.

For example, `checkout-cli` depends on `catalog-core`; `catalog-core` must build before `checkout-cli`, even if root `<modules>` lists `checkout-cli` first.

## 4. Reading 10 Key Sections of a POM

1. **Coordinates:** `groupId`, `artifactId`, `version`, and `packaging`; defines artifact identity.
2. **Parent:** parent GAV and `relativePath`; identifies inherited settings and location.
3. **Modules:** relative module paths in the aggregator; reactor build scope.
4. **Properties:** Java target, encoding, plugin/dependency version aliases; properties can be overridden.
5. **Dependencies:** direct dependencies, `scope`, `type`, `classifier`, `optional`, `exclusions`.
6. **DependencyManagement:** version/scope/config defaults for dependencies actually declared; BOM imports go here.
7. **Build Plugins:** plugin goals/executions, phase bindings, and side effects.
8. **PluginManagement:** pins versions/config **when a plugin is used**; does not execute every goal automatically.
9. **Profiles:** `activeByDefault`, `-P`, JDK/OS/property/file activation, and effects on the model.
10. **Repositories/Distribution:** `<repositories>`, `<pluginRepositories>` are download sources; `<distributionManagement>` is the publish target, not a command to test lightly.

### 4.1. `dependencyManagement` Is Not `dependencies`

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.study</groupId>
            <artifactId>catalog-core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is only **version management**. If a child needs `catalog-core`, it must declare:

```xml
<dependencies>
    <dependency>
        <groupId>dev.study</groupId>
        <artifactId>catalog-core</artifactId>
    </dependency>
</dependencies>
```

The omitted version in the child is supplied by management. If the child **has no** dependency declaration, `catalog-core` is never added to its classpath.

A BOM (`type=pom`/`scope=import`) inside `dependencyManagement` likewise provides version management only, never adding runtime JARs automatically.

### 4.2. `pluginManagement` vs. `plugins`

Inside `<build><pluginManagement>`, version/compiler settings apply when a plugin is invoked by the default lifecycle or explicit declaration. With `jar` packaging, Surefire's `test` goal binds to `test` by default, so managed configuration/versions apply even if the child does not list Surefire directly.

When reading `<build><plugins>`, inspect `<executions><execution><phase>` to see when Maven runs a goal. An Exec/Antrun/custom goal bound to `validate` is why `mvn validate` **is not guaranteed read-only**.

### 4.3. Profiles and Settings

Profiles in POMs or settings can activate via `-Pci`, `<activeByDefault>`, JDK/OS, property, or file existence. User settings normally sit in `~/.m2/settings.xml`; global settings come with the Maven installation.

`help:active-profiles` reveals actual active profiles, while `help:effective-pom` reveals their effects on the model. Never guess from names like `"dev"` or `"ci"`. Settings can also define mirrors, servers/proxies, and local repository locations that differ across laptops, IDEs, and CI.

## 5. Discovery Commands and Risks Table

| Command | Question answered | Risk to note |
| --- | --- | --- |
| `mvn -version` | Maven/JDK in use | Use a trusted executable |
| `java -version` | Java in shell | May differ from Maven runtime |
| `help:active-profiles` | Which profiles are active | Invokes Maven plugin |
| `help:all-profiles` | Which profiles are declared | May resolve plugin |
| `help:effective-pom` | Effective build model | Verbose output, contains internal details |
| `help:effective-settings` | Merged user/global settings | Contains sensitive info |
| `help:evaluate` | Value of an expression | Never print secret properties |
| `help:describe` | Plugin goal/parameters | Resolves plugin |
| `dependency:tree` | Resolved dependency graph | Resolution/network/cache |
| `mvn validate` | Model and `validate`-bound goals | Can run custom plugins |
| `mvn test` | Unit tests | Executes test code |
| `mvn verify` | Phases/goals up to `verify` | Can run ITs/quality gates |
| `mvn install` | Writes artifacts to local repo | Has side effects |
| `mvn deploy` | Publishes remotely | Needs explicit authorization |

Common CLI flags: `-B` batch mode, `-ntp` suppress transfer progress, `-N` non-recursive, `-f` starting POM, `-Pci` profile, `-Dkey=value` property, `-s` user settings, `-pl` selected modules, `-am` upstream, `-amd` downstream, `-rf` resume in reactor order.

## 6. Maven Help Plugin — Which Goal Answers Which Question?

Examples pin **maven-help-plugin 3.5.2**. Run only once the repository/plugin source is reviewed.

### 6.1. Active Profiles

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
```

Comparing both shows default active profiles vs. with `ci` selected. These are the actually active profiles, unlike merely spotting a `<profile>` block in the source POM.

### 6.2. All Profiles

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:all-profiles
```

Lists available profiles and active/inactive state. Do not cite this output to claim all profiles are active.

### 6.3. Effective POM

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true
```

Effective POM resolves inheritance, interpolation, profiles, and plugin/dependency management. `-Dverbose=true` adds comments showing the source of each XML block.

To inspect only root:

```bash
mvn -B -ntp -N org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

**`-N` limits to the root POM and does not replace a child's effective POM.** In multi-module projects, full output can be large; identify which project section you are reading.

### 6.4. Effective Settings

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings
```

Inspects merged user/global settings: mirrors, proxies, server IDs, repositories, and local repo. **Never pass `showPasswords=true`, and never share raw effective settings or `mvn -X` logs**; they may expose internal endpoints or secrets even when some fields are masked.

### 6.5. Evaluate an Expression

```bash
mvn -q -N org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=project.groupId -DforceStdout
mvn -q -N org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=project.artifactId -DforceStdout
mvn -q -N org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=project.version -DforceStdout
```

For the lab's sample property:

```bash
mvn -q -N org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=inspection.environment -DforceStdout
mvn -q -N -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=inspection.environment -DforceStdout
```

Expect `dev` and `ci` respectively when no settings/CLI overrides intervene.

### 6.6. Describe a Plugin Goal

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=org.apache.maven.plugins:maven-surefire-plugin:3.5.2 -Dgoal=test -Ddetail=true
```

Displays the name, description, default phase, and parameters of Surefire `test`. **It does not run unit tests.** When a POM/CI passes an unfamiliar plugin parameter, consult `help:describe` or version-specific docs before changing it.

## 7. Maven Dependency Plugin: Reading the Resolved Dependency Tree

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

Filter by group:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=dev.study
```

Or export JSON:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -DoutputType=json -DoutputFile=dependency-tree.json
```

Plugin 3.11.0 supports JSON output. Older versions may not support identical flags.

**Conceptual condensed excerpt**, not raw full tree output:

```text
dev.study:checkout-cli:jar:1.0.0-SNAPSHOT
+- dev.study:catalog-core:jar:1.0.0-SNAPSHOT:compile
\- org.junit.jupiter:junit-jupiter:jar:5.11.4:test
   ... JUnit transitive dependencies ...
```

- `compile` differs from `test` in classpath/scope.
- The tree shows direct/transitive dependencies post-mediation.
- Versions in the tree may originate from parent/BOM.
- The tree does not describe plugin executions or cross-service HTTP/event contracts.
- The tree can trigger artifact downloads. **A `verify` run does not automatically `install` internal artifacts** into the local repository; a standalone `dependency:tree` invocation may fail resolution if snapshots are absent.

## 8. Complete Java 17 Project to Practice Reading

Create a new directory. Three child modules: `catalog-core` is the provider, `checkout-cli` is the consumer, and `report-tools` is independent.

```text
unknown-project-lab/
├── pom.xml
├── catalog-core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/study/catalog/PriceMath.java
│       └── test/java/dev/study/catalog/PriceMathTest.java
├── checkout-cli/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/study/checkout/CheckoutApp.java
│       └── test/java/dev/study/checkout/CheckoutAppTest.java
└── report-tools/
    ├── pom.xml
    └── src/
        ├── main/java/dev/study/report/ReportLabel.java
        └── test/java/dev/study/report/ReportLabelTest.java
```

Graph: **`checkout-cli` → `catalog-core`**; `report-tools` is independent. Root is aggregator + parent.

### 8.1. Root `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.study</groupId>
    <artifactId>unknown-project-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <!-- Consumer listed before provider to illustrate reactor sort -->
    <modules>
        <module>checkout-cli</module>
        <module>report-tools</module>
        <module>catalog-core</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <inspection.environment>base</inspection.environment>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>dev.study</groupId>
                <artifactId>catalog-core</artifactId>
                <version>${project.version}</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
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
                    <configuration>
                        <release>17</release>
                    </configuration>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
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
        </pluginManagement>
    </build>

    <profiles>
        <profile>
            <id>dev</id>
            <activation>
                <activeByDefault>true</activeByDefault>
            </activation>
            <properties>
                <inspection.environment>dev</inspection.environment>
            </properties>
        </profile>
        <profile>
            <id>ci</id>
            <properties>
                <inspection.environment>ci</inspection.environment>
            </properties>
        </profile>
    </profiles>
</project>
```

Reading the POM:
- `packaging=pom` and `<modules>`: aggregator.
- Child `<parent>` pointing to root: parent.
- `dependencyManagement` manages only `catalog-core`/JUnit versions.
- `pluginManagement` manages Compiler/Surefire/JAR versions/config.
- `inspection.environment` is used **only to exercise Help Plugin** and does not alter application stdout.
- `dev` is `activeByDefault`; `-Pci` selects `ci`.
- No Failsafe/JaCoCo/Checkstyle executions exist in the lab; never pretend `verify` ran those gates.

### 8.2. `catalog-core/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.study</groupId>
        <artifactId>unknown-project-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>catalog-core</artifactId>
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

### 8.3. `checkout-cli/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.study</groupId>
        <artifactId>unknown-project-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>checkout-cli</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>dev.study</groupId>
            <artifactId>catalog-core</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

`checkout-cli` declares `catalog-core` **without version** because the parent manages it. Scope is omitted, defaulting to **compile**.

### 8.4. `report-tools/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.study</groupId>
        <artifactId>unknown-project-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>report-tools</artifactId>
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

`report-tools` shares the same parent yet **has no internal dependency** on either sibling module.

## 9. Java 17 Sources and Six Unit Tests

### 9.1. `PriceMath.java`

File `catalog-core/src/main/java/dev/study/catalog/PriceMath.java`:

```java
package dev.study.catalog;

public final class PriceMath {
    private PriceMath() {
    }

    public static int total(int unitPrice, int count) {
        if (unitPrice < 0 || count < 0) {
            throw new IllegalArgumentException(
                    "Price and count must be nonnegative");
        }
        return Math.multiplyExact(unitPrice, count);
    }
}
```

`Math.multiplyExact` throws `ArithmeticException` on overflow, preventing silent integer wraparound.

### 9.2. `PriceMathTest.java`

File `catalog-core/src/test/java/dev/study/catalog/PriceMathTest.java`:

```java
package dev.study.catalog;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceMathTest {
    @Test
    void calculatesTotal() {
        assertEquals(45, PriceMath.total(15, 3));
    }

    @Test
    void rejectsNegativeCount() {
        assertThrows(IllegalArgumentException.class,
                () -> PriceMath.total(15, -1));
    }
}
```

**2 unit tests** for the provider module.

### 9.3. `CheckoutApp.java`

File `checkout-cli/src/main/java/dev/study/checkout/CheckoutApp.java`:

```java
package dev.study.checkout;

import dev.study.catalog.PriceMath;

public final class CheckoutApp {
    private CheckoutApp() {
    }

    public static String summary() {
        return "CHECKOUT_TOTAL=" + PriceMath.total(15, 3);
    }

    public static void main(String[] args) {
        System.out.println(summary());
    }
}
```

Exact stdout:

```text
CHECKOUT_TOTAL=45
```

### 9.4. `CheckoutAppTest.java`

File `checkout-cli/src/test/java/dev/study/checkout/CheckoutAppTest.java`:

```java
package dev.study.checkout;

import dev.study.catalog.PriceMath;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckoutAppTest {
    @Test
    void printsExpectedSummary() {
        assertEquals("CHECKOUT_TOTAL=45", CheckoutApp.summary());
    }

    @Test
    void supportsZeroCount() {
        assertEquals(0, PriceMath.total(15, 0));
    }
}
```

**2 unit tests** in the consumer module.

### 9.5. `ReportLabel.java`

File `report-tools/src/main/java/dev/study/report/ReportLabel.java`:

```java
package dev.study.report;

import java.util.Locale;

public final class ReportLabel {
    private ReportLabel() {
    }

    public static String normalize(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Label cannot be blank");
        }
        return "REPORT:" + input.strip().toUpperCase(Locale.ROOT);
    }
}
```

`report-tools` is independent of `catalog-core`.

### 9.6. `ReportLabelTest.java`

File `report-tools/src/test/java/dev/study/report/ReportLabelTest.java`:

```java
package dev.study.report;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ReportLabelTest {
    @Test
    void normalizesInput() {
        assertEquals("REPORT:PAYMENT",
                ReportLabel.normalize(" payment "));
    }

    @Test
    void rejectsBlankLabel() {
        assertThrows(IllegalArgumentException.class,
                () -> ReportLabel.normalize("   "));
    }
}
```

**2 unit tests**. Total: **6 JUnit tests** across all 3 Java modules.

## 10. Reading the Lab Before Building: What Can Be Inferred?

| Attribute | Conclusion from POM/source |
| --- | --- |
| Root GAV | `dev.study:unknown-project-lab:1.0.0-SNAPSHOT` |
| Root packaging | `pom` |
| Root roles | aggregator + parent |
| Java modules | `catalog-core`, `checkout-cli`, `report-tools` |
| Internal dependency | `checkout-cli` → `catalog-core` |
| Java target | 17 |
| JUnit | Jupiter 5.11.4 from `dependencyManagement` |
| Compiler Plugin | 3.14.1 |
| Surefire Plugin | 3.5.2 |
| JAR Plugin | 3.4.2 |
| Default profile | `dev` |
| Optional profile | `ci` |
| Expected test count | 6 |
| Expected stdout | `CHECKOUT_TOTAL=45` |
| Failsafe/JaCoCo | Not configured |
| Publish target | No `distributionManagement` declared |

These are **static-reading conclusions**, not executed measurements.

### 10.1. Querying Maven Help Plugin

From root in an approved environment:

```bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true
```

Look for `checkout-cli`'s `catalog-core` version and JUnit 5.11.4, plugin versions, and release 17. `effective-pom` on a reactor prints multiple projects; do not confuse the root effective POM with a child's model.

### 10.2. Reading Profile-Dependent Properties

```bash
mvn -q -N org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=inspection.environment -DforceStdout
mvn -q -N -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=inspection.environment -DforceStdout
```

With no settings/CLI overrides, expected values are **`dev`** and **`ci`** respectively. Java code does not read this property, so application stdout stays identical across both profiles.

## 11. Full Build in the Lab and Verification

```bash
mvn -B -ntp clean verify
```

Expected:
- `catalog-core`: **2 tests**.
- `checkout-cli`: **2 tests**.
- `report-tools`: **2 tests**.
- Total **6 tests**, 0 failures, Maven `BUILD SUCCESS`.

Condensed illustrative log (not full output):

```text
catalog-core ... Tests run: 2, Failures: 0
checkout-cli ... Tests run: 2, Failures: 0
report-tools  ... Tests run: 2, Failures: 0
BUILD SUCCESS
```

Reports at:
- `catalog-core/target/surefire-reports/`
- `checkout-cli/target/surefire-reports/`
- `report-tools/target/surefire-reports/`

Only report "executed" once XML files/logs confirm the tests actually ran.

### 11.1. Running Java Main

Linux/macOS:

```bash
java -cp "checkout-cli/target/classes:catalog-core/target/classes" dev.study.checkout.CheckoutApp
```

Windows PowerShell/cmd:

```powershell
java -cp "checkout-cli/target/classes;catalog-core/target/classes" dev.study.checkout.CheckoutApp
```

Exact stdout:

```text
CHECKOUT_TOTAL=45
```

Do not assume `java -jar checkout-cli/target/checkout-cli-1.0.0-SNAPSHOT.jar` works, as the POM configures neither `Main-Class` nor a fat JAR. Running via classpath clearly exposes the two required modules.

## 12. Partial Builds and Hidden Failures

```bash
mvn -B -ntp -pl :checkout-cli -am clean verify
```

Maven selects `checkout-cli` and upstream `catalog-core`; `report-tools` is **NOT SELECTED**. Only **4 tests** from those two modules run.

### 12.1. Mutation Test Proving a Partial Green Build

In the **lab**, temporarily break one test in `ReportLabelTest.java`:

From:

```java
assertEquals("REPORT:PAYMENT",
        ReportLabel.normalize(" payment "));
```

to:

```java
assertEquals("REPORT:OTHER",
        ReportLabel.normalize(" payment "));
```

The actual value remains `REPORT:PAYMENT`, so `report-tools`'s test FAILS when run. Yet `mvn -pl :checkout-cli -am clean verify` **can still PASS** because `report-tools` was excluded. Running full `mvn clean verify` catches the failure.

**Restore expected `REPORT:PAYMENT` and run full verify again before committing.** This demonstrates that a partial `BUILD SUCCESS` says nothing about unselected modules.

### 12.2. What Happens Without `-am`?

```bash
mvn -B -ntp -pl :checkout-cli clean verify
```

If `catalog-core` is not yet installed in the local repo, dependency resolution can FAIL. If an old `SNAPSHOT` exists there, Maven can silently pick up the stale binary instead of the current source checkout.

In multi-module projects, `-am` pulls upstream source projects inside the reactor; it does not pull external independent modules or downstream consumers.

## 13. Reading the Lab's Dependency Tree

```bash
mvn -B -ntp -pl :checkout-cli -am org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

In `checkout-cli`'s tree, recognize:
- `catalog-core` `1.0.0-SNAPSHOT` `compile`.
- JUnit Jupiter `5.11.4` `test`.
- JUnit transitive dependencies.
- `report-tools` is absent because `checkout-cli` does not depend on it.

**Resolution note:** `mvn verify` does not automatically `install` internal artifacts; a standalone `dependency:tree` invocation may fail to resolve `catalog-core` if absent from the local repo. In a trusted lab, you can run `mvn install` after reviewing goals to populate the local repository; never run that unreviewed in an untrusted repo.

## 14. Diagnosing Errors by the Right Layer

| Symptom | First check |
| --- | --- |
| Missing POM | Working dir and `-f` |
| Parent POM fails to resolve | Parent GAV, `relativePath`, settings |
| Missing dependency version | Parent/BOM `dependencyManagement` |
| Java 17 unsupported | Maven runtime JDK, Compiler/Toolchains |
| Plugin goal does not run | Effective POM, packaging, executions |
| Surefire finds no tests | Naming, JUnit engine, skip flags |
| CI 401/403 | Mirror/server IDs and token scope; never print tokens |
| Plugin fails to download | `pluginRepositories`, proxy, offline |
| Local PASSES yet CI FAILS | Settings, profile, JDK, cache, CLI args |
| Reports differ across modules | Reactor selection and stopping phase |
| Tree internal artifact unresolved | Local repo lacks SNAPSHOT or wrong GAV |
| `BUILD SUCCESS` yet another module broken | Partial build omitted that module |
| Test fails yet no JUnit XML | Failed in compile/lifecycle before tests or fork crash |

Process:
1. Record Maven/JDK versions, command, starting POM.
2. Read the root error and failing module in the Reactor Summary.
3. Identify the failing plugin goal/phase.
4. Compare active profiles and effective POM.
5. Check tree and settings/mirrors for dependency errors.
6. Inspect reports of tests that actually ran.
7. Fix root cause, re-run same scope, capture evidence.

**Never enable `mvn -X` and upload raw debug logs as a first step.** It can leak private URLs, system properties, and credentials.

## 15. IDE, CI, and Maven CLI Can Differ

An IDE may use bundled Maven, importer JDK, runner JDK, custom user settings, active profiles, or its own native JUnit runner. CI may use a different Maven Wrapper/runner image, `-s` settings, `-Pci`, `-DskipTests`, `-pl`, or temporary credentials.

When comparing:
- `mvn -version` and Maven Wrapper version.
- Java running Maven, compiler/toolchain target.
- Active profiles and effective POM.
- User/global settings and mirror/repository IDs.
- Exact Maven invocation / selected modules.
- Test reports, counts, failures, skipped.
- Plugin versions and artifact outputs.

**An IDE test run does not prove Failsafe/Checkstyle/JaCoCo goals ran in CI.** Inspect each environment's actual configuration.

## 16. Project Handover Report Template

Below is the **expected lab report**, not an auto-generated Maven report. For a real repository, mark items as "observed" only after collecting logs and reports.

```text
Repo: unknown-project-lab
Git commit: record actual SHA if available
Root GAV: dev.study:unknown-project-lab:1.0.0-SNAPSHOT
Packaging: pom
Roles: aggregator + parent
Java target: 17
Modules: catalog-core, checkout-cli, report-tools

Internal edges:
  checkout-cli -> catalog-core
  report-tools -> none

Managed versions:
  catalog-core 1.0.0-SNAPSHOT
  JUnit Jupiter 5.11.4

Managed plugins:
  compiler 3.14.1
  surefire 3.5.2
  jar 3.4.2

Profiles:
  dev default / ci via -Pci

Expected full:
  mvn clean verify
  3 Java modules, 6 tests

Expected partial:
  mvn -pl :checkout-cli -am clean verify
  catalog-core + checkout-cli: 4 tests
  report-tools NOT SELECTED

Expected output:
  CHECKOUT_TOTAL=45

Not verified:
  deployment, private repository authorization,
  actual CI-specific plugins, cross-service contracts
```

In a production report, keep three columns:
- **Known from source**: read from POM/files, not yet executed.
- **Observed from tools**: Maven/JDK versions, effective model, test reports, exit codes.
- **Unknown / follow-up**: needs owner clarification or further checks.

Never place passwords/tokens in documentation. If linking to CI runs, share within authorized boundaries only.

## 17. Self-Study Exercises

1. Distinguish Maven aggregator vs. parent.
2. What is a GAV? How does `packaging` affect default goals?
3. Why can a dependency omitting `<version>` still be valid?
4. Why does `dependencyManagement` not add a library automatically?
5. Does `pluginManagement` run every plugin goal automatically?
6. Is `mvn validate` always safe on an unfamiliar repo?
7. How do you check which profiles are active?
8. How does `help:all-profiles` differ from `help:active-profiles`?
9. When is `help:effective-pom -Dverbose=true` useful?
10. Why should raw `effective-settings` never be shared publicly?
11. What problem does `help:evaluate` solve?
12. Use `help:describe` to read Surefire's parameters.
13. Create the root POM and three child POMs in the lab.
14. Confirm `checkout-cli` depends on `catalog-core`.
15. Write all 6 Java files in the lab.
16. Run the full reactor and verify **6 tests**.
17. Run `CheckoutApp` and verify `CHECKOUT_TOTAL=45`.
18. Run `-pl :checkout-cli -am verify` and explain why there are **4 tests**.
19. Why was `report-tools` skipped?
20. Intentionally break `ReportLabelTest` and compare full vs. partial runs.
21. Revert the mutation and re-verify.
22. If running `-pl` without `-am` picks up a stale `SNAPSHOT`, what is the risk?
23. How does `dependency:tree` differ from raw POM declarations?
24. Why can `tree` fail due to missing internal artifacts?
25. Distinguish `test`, `verify`, `install`, and `deploy`.
26. Why can CLI and IDE yield different results?
27. On CI 401/403 errors, how do you diagnose without leaking tokens?
28. When Maven test reports are absent, can you conclude tests PASSED?
29. Write a reactor map and a known/observed/unknown report for a real repo.
30. List approvals required before executing commands in an unfamiliar repo.

## 18. Discovery Completion Checklist

- [ ] Root POM, GAV, and packaging understood.
- [ ] Aggregator/parent/module boundaries confirmed.
- [ ] Dependencies distinguished from management/BOM.
- [ ] Plugin bindings and build side effects reviewed.
- [ ] Maven/JDK/Wrapper versions recorded clearly.
- [ ] Active profiles inspected.
- [ ] Effective POM/settings inspected in a safe environment.
- [ ] Dependency tree and cache limitations understood.
- [ ] CI command, selected modules, and skip flags noted.
- [ ] Surefire, Failsafe, and quality gates distinguished.
- [ ] Actual tests ran with trustworthy reports and counts.
- [ ] Partial builds not misreported as full verification.
- [ ] No deploy/release executed during discovery.
- [ ] No credentials, settings, or raw debug logs made public.
- [ ] Report documents known/observed/unknown and next steps.

## 19. Conclusion

**Reading an unfamiliar Maven project** means connecting data across the POM, effective model, dependency graph, and lifecycle execution evidence.

- The POM answers **what is declared**.
- Help Plugin answers **what configuration takes effect**.
- Dependency Plugin answers **what the resolved dependency graph looks like**.
- Maven logs and test reports show **which modules and goals actually ran**.
- Security/trust review decides **what is safe to execute**, rather than assuming Maven guarantees safety.

The Java 17 lab demonstrates **3 modules, 6 JUnit tests**, while building `checkout` + upstream runs **4 tests**. The Java app prints:

```text
CHECKOUT_TOTAL=45
```

Once you cleanly separate **static configuration, observed execution results, and unverified areas**, you have a solid foundation to work safely on an unfamiliar Maven project.

## 20. Official Apache Maven Sources

- [Maven POM Reference](https://maven.apache.org/pom.html)
- [Maven Multi-Module Reactor Guide](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Maven Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Maven Settings](https://maven.apache.org/settings.html)
- [Maven Help Plugin Goals](https://maven.apache.org/plugins/maven-help-plugin/plugin-info.html)
- [Help effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Help active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Help all-profiles](https://maven.apache.org/plugins/maven-help-plugin/all-profiles-mojo.html)
- [Help evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html)
- [Help describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html)
- [Help effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Dependency Plugin: dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Surefire](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Maven Failsafe](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Maven Wrapper](https://maven.apache.org/tools/wrapper/)
