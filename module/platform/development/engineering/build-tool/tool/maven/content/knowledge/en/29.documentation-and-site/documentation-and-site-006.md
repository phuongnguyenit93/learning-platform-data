# Aggregating Documentation for Multi-Module Projects with Maven Site

In a multi-module Java Maven project, documentation no longer lives in one place: each module has its own source code, API Javadoc, dependency report, test results, and usage guides. At the root level, a development team usually wants **one unified documentation bundle**: an introduction page, architecture diagrams, a menu to switch between modules, Maven reports, and **aggregated Javadoc** for the public APIs.

Maven supports this requirement through **Maven Site Plugin**, **Doxia/Site Renderer**, **Maven Javadoc Plugin**, and **reporting plugins**. However, a "multi-module Maven reactor" does not automatically mean "an aggregated website is ready".

Three operations must be distinguished:

1. **Aggregating Maven projects:** the root `pom.xml` uses `<modules>` to collect and build multiple projects in one reactor. This is a build model, not HTML reports.
2. **Generating sites per module:** running `mvn site` at the root causes Maven to generate sites in `target/site` of the root and each child project. The output directories **remain separate**.
3. **Assembling the site for preview and generating aggregate reports:** `site:stage` puts module sites into a local tree structured like a published site; goals like `javadoc:aggregate` create **one Javadoc report from multiple Java modules**.

**Most common mistake:** after `mvn site`, relative links from the root site to child sites may break when opening `target/site/index.html` files directly. Apache Maven explains that the build output structure differs from the deployed site structure; **`site:stage` is the appropriate step to verify navigation across the entire project**.

This lesson covers everything from concepts, POM/reporting/site descriptor configuration, a two-module Java 17 lab, aggregate Javadoc, and staging/deployment, to CI/CD issues, auto-generated documentation, link checking, and real-world errors.

## 1. The Big Picture: Build, Report, Site, Stage

Suppose a repository:

```text
multi-site-lab/
├── pom.xml                  # parent + aggregator
├── greeting-api/
│   ├── pom.xml
│   └── src/main/java/...
└── greeting-app/
    ├── pom.xml
    └── src/main/java/...
```

The reactor resolves build order via the relationship `greeting-app -> greeting-api`. Site Plugin executed on the modules in the invocation generates HTML for each project. Aggregate Javadoc can read sources/APIs from multiple modules to build one shared Javadoc bundle.

```text
Maven Reactor
  |
  +-- parent pom              -- site --> root/target/site/
  |
  +-- greeting-api jar        -- site --> greeting-api/target/site/
  |                                \
  |                                 \  API Javadoc
  |
  +-- greeting-app jar        -- site --> greeting-app/target/site/
                                   \
                                    \ App Javadoc

Then: site:stage
    root site + module sites + report outputs
          |
          v
      local staging tree
          |
          +-- index.html
          +-- greeting-api/index.html
          +-- greeting-app/index.html
          +-- ... Javadoc/report pages ...
```

The diagram illustrates the principle. Exact paths after staging depend on `distributionManagement.site`, inheritance, and `topSiteURL`; read actual logs rather than assuming every project has the exact same paths.

### 1.1. Site Plugin Does Not Replace the Default Build Lifecycle

The `compile`, `test`, `package`, `verify`, `install`, and `deploy` phases belong to the **default lifecycle**. Site Plugin is invoked via the site lifecycle or dedicated goals.

| Command | Primary meaning | Generates HTML site? |
| --- | --- | --- |
| `mvn clean verify` | Deletes old output, compiles, runs tests, checks up to `verify` | Not by default |
| `mvn install` | Builds and installs binary/POM into local repository | Not by default |
| `mvn deploy` | Deploys binary/POM via Maven default lifecycle | Not by default |
| `mvn site` | Generates site and reports for modules | Yes |
| `mvn site:stage` | Builds preview site tree from existing outputs | Does not regenerate all site inputs |
| `mvn site:deploy` | Publishes documentation per `distributionManagement.site` | Has publication side effect |
| `mvn site:stage-deploy` | Publishes site to configured staging location | May be remote staging |
| `mvn javadoc:aggregate` | Generates aggregated API report | Only Javadoc, not the full site |

**Do not confuse `mvn deploy` and `mvn site:deploy`.** One targets a Maven artifact repository, while the other targets site hosting/URL. They may require different credentials and release workflows.

### 1.2. Aggregator Differs from Parent

- **Aggregator:** `<modules>` orchestrates which projects belong to the build.
- **Parent POM:** `<parent>` in a child enables inheriting properties, `pluginManagement`, reporting, and metadata.
- **Project dependency:** `<dependencies>` expresses that `app` actually uses `api`'s JAR; `<modules>` **does not automatically place classes onto the classpath**.

A root can be both parent and aggregator, as in this lab. However, in real workspaces, parent and aggregator may be two separate POMs. When reports/plugin configs do not appear in a child, inspect `effective-pom` and `<parent>` references instead of looking only at `<modules>`.

## 2. Components That Make Up a Site

Maven Site uses different data sources:

| Source | Example location | Result |
| --- | --- | --- |
| Project metadata | `pom.xml`: `name`, `description`, `modules` | Site name, Project Info pages |
| Markdown documentation | `src/site/markdown/*.md` | Custom HTML pages |
| APT/FML/XDoc documentation | `src/site/apt`, `fml`, `xdoc` | HTML via Doxia markup |
| Site descriptor | `src/site/site.xml` | Skin, menus, navigation |
| Static assets | `src/site/resources/images`/`css` | Images, CSS |
| Reporting plugins | `<reporting><plugins>` | Dependency/Javadoc/other reports |
| Build outputs | `target/classes`, generated sources | Inputs for certain Javadoc reports |
| Site staging | `site:stage` | Preview HTML directory tree |

**Doxia** renders markup into HTML via Site Plugin. A GitHub-specific Markdown extension is not guaranteed to be supported identically by Doxia. Preview the actual generated HTML, especially tables, heading anchors, code blocks, Unicode, and links.

### 2.1. Mapping Source Files to HTML

With Maven Site Plugin 3.22.0, common mappings:

```text
src/site/markdown/index.md             -> target/site/index.html
src/site/markdown/architecture.md      -> target/site/architecture.html
src/site/apt/release-notes.apt          -> target/site/release-notes.html
src/site/fml/faq.fml                    -> target/site/faq.html
src/site/resources/images/logo.png     -> target/site/images/logo.png
```

Directories `src/site/markdown`, `apt`, `fml`, `xdoc`, and `resources` are Site Plugin conventions. You do not need to create all of them if the project only uses Markdown.

### 2.2. Reporting Differs from `build/plugins`

```xml
<build>
    <plugins>
        <!-- plugins for compile, test, package, goals -->
    </plugins>
</build>

<reporting>
    <plugins>
        <!-- plugins generating reports for Maven Site -->
    </plugins>
</reporting>
```

This is an illustrative snippet. A Maven Javadoc Plugin in `build/plugins` can support directly invoked goals, but **to select reports displayed on the site**, proper reporting/`reportSets` configuration is needed. `pluginManagement` only manages a plugin's version/config when used; it does not force the site to aggregate every report.

### 2.3. Site Menus Only Point to Real Content

The site descriptor has special menus:
- `<menu ref="modules"/>`: links to child module sites.
- `<menu ref="parent"/>`: link to the parent site when a suitable parent exists.
- `<menu ref="reports"/>`: links to reports that have been generated.
- `<menu name="...">`: links you define manually.

**A generated menu does not mean the target already exists.** If you add `<item href="architecture.html">` in the root descriptor and let children inherit that descriptor when a child lacks `architecture.md`, the link on the child site may break. Separate shared navigation from module-specific navigation.

## 3. Per-Module Sites and Staging Tree

When running:

```bash
mvn -B -ntp site
```

at the root, sites typically reside at:

```text
target/site/                         # root
greeting-api/target/site/            # API module
greeting-app/target/site/            # app module
```

These are output paths **relative to the current root**. Because each site sits in its own `target/site` folder, relative links between them may not resolve yet.

After generation completes:

```bash
mvn -B -ntp site:stage
```

Site Plugin builds a local staging tree, typically under `target/staging` of the aggregator or a configured directory. Staging lets you click links as if the sites were deployed. The goal **does not upload** HTML to a remote host in the sense of `site:deploy`.

### 3.1. `site:stage` Differs from `site:stage-deploy`

`site:stage` is a local preview; `site:stage-deploy` deploys to a **staging URL**, which may be remote. Do not run `stage-deploy` to "preview" without knowing which host/repository it will write to.

Site Plugin `site:stage` has options:
- `stagingDirectory`: absolute local path when placing it in a different location.
- `topSiteURL`: adjusts the top `distributionManagement` site URL used to compute module paths if auto-calculation is unsuitable.
- `inputDirectory`: site/report output directory; defaults based on `project.reporting.outputDirectory`.
- `skip`/`skipDeploy`: skip flags when genuinely needed by policy.

**Do not randomly alter `stagingDirectory` inside a reactor** causing multiple modules to overwrite a shared path from goals not intended to run as aggregates. Use documented configuration and inspect logs.

### 3.2. Site Publishing and Binary Publishing Are Two Release Streams

`distributionManagement.repository` and `distributionManagement.site` are two distinct elements:

```xml
<distributionManagement>
    <repository>
        <id>release-repository</id>
        <url>https://repo.example.invalid/releases</url>
    </repository>
    <site>
        <id>documentation-host</id>
        <url>https://docs.example.invalid/multi-site-lab</url>
    </site>
</distributionManagement>
```

This is an **explanatory example**, not real endpoints. The `example.invalid` domain intentionally does not resolve; **do not run deploy against illustrative URLs**. Binary repositories receive JAR/POM files, whereas site hosting receives HTML, images, CSS, and report pages. Each stream needs appropriate permissions, verification, and rollback.

## 4. Per-Module Javadoc and Aggregate Javadoc

A Java module can generate its own Javadoc via `javadoc:javadoc` or the `javadoc-no-fork` report. An aggregator needs Javadoc covering the public API of multiple modules.

| Goal | Input/purpose | Notes |
| --- | --- | --- |
| `javadoc:javadoc` | Sources of a single project | May fork `generate-sources` when used as a report |
| `javadoc:javadoc-no-fork` | Javadoc of a single project | Requires sources/generated inputs already present |
| `javadoc:aggregate` | API Javadoc for multiple modules | May trigger an additional compile lifecycle |
| `javadoc:aggregate-no-fork` | Aggregate Javadoc without forking compile | Run compile/install beforehand |
| `javadoc:test-javadoc` | Test source Javadoc for a module | Distinct from main public API |
| `javadoc:test-aggregate` | Aggregated Javadoc of test sources | Requires test source roots |
| `javadoc:aggregate-jar` | Packages aggregated docs into a JAR | Not `site:stage` |

According to Apache Maven Javadoc Plugin, since version **3.1.0**, aggregate reports can be created at **multiple levels in a reactor**. If you want only one aggregate report at the root, create a report set with `<inherited>false</inherited>`.

```xml
<reportSet>
    <id>aggregate</id>
    <inherited>false</inherited>
    <reports>
        <report>aggregate-no-fork</report>
    </reports>
</reportSet>
```

This is a `reportSet` excerpt. It is not a standalone executable command.

### 4.1. Why Choose `aggregate-no-fork`?

When running build and site in CI, the standard `aggregate` goal may ask to re-run `compile`, re-triggering code generation/Enforcer/other executions. `aggregate-no-fork` avoids the extra compile loop, **but only works properly when required sources/classes have already been generated**.

A sensible workflow:

```bash
mvn -B -ntp clean install
mvn -B -ntp site site:stage
```

In this lab, `install` only installs artifacts into the local Maven repository; it does not publish to a remote. It lets Maven report goals that need internal dependencies resolve the right version.

### 4.2. A Maven Module Is Not a JPMS Named Module

`<modules>` in the POM is a Maven reactor structure. Java 9+'s `module-info.java` is a JPMS descriptor. If named modules are used, aggregate Javadoc has constraints regarding module path, package export/readability, and `Automatic-Module-Name`. This lab uses Java 17 **without `module-info.java`**, focusing on Maven multi-module builds and plain Java packages.

### 4.3. API Documentation Differs from Binary Compatibility Testing

A successful Javadoc build proves docs can be generated from sources, **not that the public API is compatible with the previous version**. When a library is published for other consumers, you may need Revapi/japicmp, contract tests, and release notes. Reports do not replace those quality gates.

## 5. Java 17 Lab: Two Maven Modules, One Aggregated Documentation Site

File structure to create:

```text
multi-site-lab/
├── pom.xml
├── src/site/
│   ├── site.xml
│   └── markdown/
│       ├── index.md
│       └── architecture.md
├── greeting-api/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/training/site/api/Greeter.java
│       ├── test/java/dev/training/site/api/GreeterTest.java
│       └── site/markdown/index.md
└── greeting-app/
    ├── pom.xml
    └── src/
        ├── main/java/dev/training/site/app/Main.java
        ├── test/java/dev/training/site/app/MainTest.java
        └── site/markdown/index.md
```

**The lab runs with** JDK 17+, Maven 3.9.x, Maven Site Plugin 3.22.0, Maven Javadoc Plugin 3.12.0, Maven Project Info Reports Plugin 3.9.0, Maven Fluido Skin 2.1.0, Compiler 3.14.1, Surefire 3.6.1, and JUnit Jupiter 5.11.4.

This set of versions is a **pinned baseline for the example**, not a claim that all are the latest today. You need Maven Central or an authorized mirror if these artifacts are not already in the local cache.

### 5.1. Create Directories

Linux/macOS:

```bash
mkdir -p multi-site-lab/src/site/markdown
mkdir -p multi-site-lab/greeting-api/src/main/java/dev/training/site/api
mkdir -p multi-site-lab/greeting-api/src/test/java/dev/training/site/api
mkdir -p multi-site-lab/greeting-api/src/site/markdown
mkdir -p multi-site-lab/greeting-app/src/main/java/dev/training/site/app
mkdir -p multi-site-lab/greeting-app/src/test/java/dev/training/site/app
mkdir -p multi-site-lab/greeting-app/src/site/markdown
cd multi-site-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "multi-site-lab/src/site/markdown" | Out-Null
New-Item -ItemType Directory -Force -Path "multi-site-lab/greeting-api/src/main/java/dev/training/site/api" | Out-Null
New-Item -ItemType Directory -Force -Path "multi-site-lab/greeting-api/src/test/java/dev/training/site/api" | Out-Null
New-Item -ItemType Directory -Force -Path "multi-site-lab/greeting-api/src/site/markdown" | Out-Null
New-Item -ItemType Directory -Force -Path "multi-site-lab/greeting-app/src/main/java/dev/training/site/app" | Out-Null
New-Item -ItemType Directory -Force -Path "multi-site-lab/greeting-app/src/test/java/dev/training/site/app" | Out-Null
New-Item -ItemType Directory -Force -Path "multi-site-lab/greeting-app/src/site/markdown" | Out-Null
Set-Location multi-site-lab
```

Subsequent commands assume the working directory is `multi-site-lab`. Create all files below before running Maven.

## 6. Complete Root POM: `multi-site-lab/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.site</groupId>
    <artifactId>multi-site-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <name>Multi-Module Documentation Lab</name>
    <description>Maven Site and aggregate Javadoc example</description>

    <modules>
        <module>greeting-api</module>
        <module>greeting-app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <distributionManagement>
        <site>
            <id>docs-demo</id>
            <url>https://docs.example.invalid/multi-site-lab</url>
        </site>
    </distributionManagement>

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
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.6.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-site-plugin</artifactId>
                    <version>3.22.0</version>
                </plugin>
            </plugins>
        </pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-site-plugin</artifactId>
                <version>3.22.0</version>
            </plugin>
        </plugins>
    </build>

    <reporting>
        <excludeDefaults>true</excludeDefaults>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-project-info-reports-plugin</artifactId>
                <version>3.9.0</version>
                <reportSets>
                    <reportSet>
                        <id>selected-project-info</id>
                        <reports>
                            <report>summary</report>
                            <report>modules</report>
                            <report>dependencies</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <reportSets>
                    <reportSet>
                        <id>aggregate</id>
                        <inherited>false</inherited>
                        <reports>
                            <report>aggregate-no-fork</report>
                        </reports>
                    </reportSet>
                    <reportSet>
                        <id>default</id>
                        <reports>
                            <report>javadoc-no-fork</report>
                        </reports>
                    </reportSet>
                </reportSets>
            </plugin>
        </plugins>
    </reporting>
</project>
```

**Design points to understand:**
- The root has `packaging=pom`, acting as both aggregator and parent of the children.
- `<modules>` collects the two projects; the dependency between them must be declared separately in the app POM.
- `project.reporting.outputEncoding` preserves Unicode/Vietnamese characters in HTML docs; source files must actually be saved as UTF-8.
- Compiler, Surefire, and JAR Plugin versions are pinned in `pluginManagement`.
- Site Plugin is also declared in `build/plugins` to invoke site goals with a stable version.
- `reporting` selects project reports and Javadoc. `excludeDefaults=true` trims unintended default reports.
- The `aggregate` report set has `inherited=false`; child sites will not re-run a similar aggregate.
- The `example.invalid` site URL is only used as a **logical address for staging**. **Do not run `site:deploy` to this URL.**

**Important:** the root POM is a `pom`-packaged project, so it does not generate a JAR from Java sources. The children `greeting-api` and `greeting-app` are the `jar` projects.

## 7. Complete Site Descriptor: `src/site/site.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<site xmlns="http://maven.apache.org/SITE/2.1.0"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://maven.apache.org/SITE/2.1.0
                          https://maven.apache.org/xsd/site-2.1.0.xsd"
      name="Multi-Module Documentation Lab">

    <skin>
        <groupId>org.apache.maven.skins</groupId>
        <artifactId>maven-fluido-skin</artifactId>
        <version>2.1.0</version>
    </skin>

    <body>
        <menu name="Documentation">
            <item name="Introduction" href="index.html"/>
        </menu>
        <menu ref="modules"/>
        <menu ref="parent"/>
        <menu ref="reports"/>
    </body>
</site>
```

This is **site descriptor v2**: `<site>` is the root, namespace `SITE/2.1.0`. Legacy `<project xmlns="...DECORATION/1.x">` structures used in older tutorials may work with deprecation warnings, but the two schemas should not be mixed.

**Skin has an explicit version.** The modern Maven Site Guide requires a skin in the descriptor or inherited from a parent. Pinning `maven-fluido-skin:2.1.0` prevents output from silently changing themes via repository metadata.

A site descriptor inherited by children must be careful with relative `href`s. In the lab, the shared menu only has `index.html`—root and both children have a matching index—so the shared link never points to a page existing only at the root. `<menu ref="modules"/>` is for a root with children; `<menu ref="parent"/>` is useful in children; `reports` links to actually generated reports.

### 7.1. Current Menu Syntax

```xml
<menu ref="modules"/>
<menu ref="parent"/>
<menu ref="reports"/>
```

Apache Maven recommends `ref` instead of the older syntax using `${modules}`/`${parent}`/`${reports}` as macros in the descriptor. These `ref` entries do not import documentation content themselves; the renderer only generates links to available targets.

### 7.2. Inherited Navigation Error

Do not add the following to a shared site descriptor:

```xml
<menu name="Documentation">
    <item name="Architecture" href="architecture.html"/>
</menu>
```

if only the root has `architecture.md`. When children inherit the menu, `architecture.html` inside the child site may not exist. Create child-specific menus, adjust inheritance, or place the link to architecture **inside the root index** as done in the lab.

## 8. Markdown Site Files of the Lab

File **`src/site/markdown/index.md`**:

```markdown
# Multi-Module Documentation Lab

This is the aggregated documentation for two Maven modules.

## Modules

- **greeting-api**: public API for formatting greetings.
- **greeting-app**: application using greeting-api.

Use the **Modules** menu to switch between modules,
and **Project Reports** to view Maven reports.

See [project architecture](architecture.html).

## Build and Documentation

Commands from the root:

- `mvn clean install`
- `mvn site site:stage`

Then inspect the Javadoc for `Greeter` and `Main`.
```

File **`src/site/markdown/architecture.md`**:

```markdown
# Architecture

The `multi-site-lab` root is a parent/aggregator with `pom` packaging.

`greeting-api` packages the library with public class `Greeter`.
`greeting-app` declares a Maven dependency on `greeting-api`.

Maven Site Plugin generates the site for the root and each module.
Project Info Reports Plugin generates reports from POM metadata.
Maven Javadoc Plugin generates per-module Javadoc and an aggregate report.

Use `site:stage` to verify links between module sites.
Deployed documentation must correspond to the same source commit and release version.
```

File **`greeting-api/src/site/markdown/index.md`**:

```markdown
# Greeting API

Public Java API of the module: `dev.training.site.api.Greeter`.

Method `Greeter.format(String)` accepts a user name,
trims leading and trailing whitespace, and produces a greeting.

Example:

- Input: `"  Maven  "`
- Output: `"Hello, Maven!"`

Open the Project Reports menu to view the module's Javadoc/API.
```

File **`greeting-app/src/site/markdown/index.md`**:

```markdown
# Greeting App

CLI application depending on `greeting-api:1.0.0`.

Java main class: `dev.training.site.app.Main`.

From the root after `mvn clean install` succeeds,
run with both class directories:

`java -cp "greeting-app/target/classes:greeting-api/target/classes" dev.training.site.app.Main`

On Windows, use `;` between classpath entries.

Stdout:

`Hello, Site!`

The Project Reports page provides Maven information for this module.
```

These are the **complete contents of all four Markdown files**, not bash scripts. When creating actual files, filenames/paths match the layout; inline code markers here are represented using Markdown backticks.

### 8.1. Do Not Point to `target/site` in Published Content

`target/site` is a **build-machine path**, not a URL used by website readers after deployment. Writing a link like `../../greeting-api/target/site/index.html` in documentation breaks the model. Cross-module links must follow the **staged/deployed structure** and should be verified with `site:stage`.

## 9. API Module: POM and Java Code

### 9.1. `greeting-api/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training.site</groupId>
        <artifactId>multi-site-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeting-api</artifactId>
    <packaging>jar</packaging>
    <name>Greeting API</name>
    <description>Library defining greeting messages</description>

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

The child inherits version/compiler/reporting/site plugin configuration from the root parent. `greeting-api` does not depend on `greeting-app`; the graph is acyclic.

### 9.2. `Greeter.java` — With Public API Javadoc

File **`greeting-api/src/main/java/dev/training/site/api/Greeter.java`**:

```java
package dev.training.site.api;

/**
 * Generates normalized greetings for a user name.
 *
 * <p>This class is the public API of the greeting-api module.</p>
 */
public final class Greeter {

    private Greeter() {
    }

    /**
     * Returns a greeting for the name with leading and trailing whitespace removed.
     *
     * @param name valid name, non-null and not blank
     * @return string formatted as "Hello, NAME!"
     * @throws IllegalArgumentException if name is blank or null
     */
    public static String format(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name.strip() + "!";
    }
}
```

Both class and method are `public`, so Javadoc Plugin has a public API to include in per-module/aggregated reports, with clear `@param`, `@return`, and `@throws`.

### 9.3. `GreeterTest.java` — 2 Unit Tests

File **`greeting-api/src/test/java/dev/training/site/api/GreeterTest.java`**:

```java
package dev.training.site.api;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreeterTest {

    @Test
    void trimsWhitespace() {
        assertEquals("Hello, Maven!", Greeter.format("  Maven  "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
            () -> Greeter.format("   "));
    }
}
```

Surefire runs these two JUnit tests in the `test` lifecycle phase. They verify behavior prior to building documentation; **site generation does not replace unit test execution**.

## 10. Application Module: Real Internal Dependency

### 10.1. `greeting-app/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training.site</groupId>
        <artifactId>multi-site-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeting-app</artifactId>
    <packaging>jar</packaging>
    <name>Greeting App</name>
    <description>CLI using greeting-api</description>

    <dependencies>
        <dependency>
            <groupId>dev.training.site</groupId>
            <artifactId>greeting-api</artifactId>
            <version>${project.version}</version>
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

**Important:** listing `greeting-api` in root `<modules>` does not let `app` import `Greeter`. The `<dependency>` here creates the classpath and reactor sorting relationship. `greeting-app` builds after `greeting-api`.

### 10.2. `Main.java`

File **`greeting-app/src/main/java/dev/training/site/app/Main.java`**:

```java
package dev.training.site.app;

import dev.training.site.api.Greeter;

/**
 * Sample program using the greeting-api module.
 */
public final class Main {

    private Main() {
    }

    /**
     * Prints a greeting to standard output.
     *
     * @param args CLI arguments, unused in the demo
     */
    public static void main(String[] args) {
        System.out.println(Greeter.format("Site"));
    }
}
```

The application uses only `Greeter` from the API module. Although built through the Maven reactor, `greeting-app`'s JAR output **does not automatically bundle** the `greeting-api` JAR like Shade/Assembly; the Java launcher requires an appropriate runtime classpath.

### 10.3. `MainTest.java` — 1 Unit Test

File **`greeting-app/src/test/java/dev/training/site/app/MainTest.java`**:

```java
package dev.training.site.app;

import dev.training.site.api.Greeter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {

    @Test
    void usesApiModule() {
        assertEquals("Hello, Site!", Greeter.format(" Site "));
    }
}
```

The lab has **3 unit tests in total**: 2 API tests and 1 application test, with JUnit Jupiter 5.11.4. Class names match Surefire naming conventions.

## 11. Build First, Generate Site Afterward

From the `multi-site-lab` root:

```bash
mvn -version
mvn -B -ntp clean install
```

When the build succeeds:
1. Maven processes the root POM project.
2. Compiles `greeting-api`, runs 2 tests, builds JAR, installs locally.
3. Compiles `greeting-app` with the API dependency, runs 1 test, builds JAR, installs locally.
4. Reactor Summary reports success for all projects.
5. Generated class outputs and internal artifacts are ready for reporting goals.

**Expected build order:**

```text
multi-site-lab
greeting-api
greeting-app
```

Display names may come from POM `<name>`. This is the logical order, not the full Maven console output.

**Expected unit test statistics:**

```text
greeting-api: Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
greeting-app: Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
```

This is an interpretation of expected test counts, not verbatim log lines of a specific build. If plugin/repository downloads fail, tests cannot be treated as having run.

### 11.1. Running the Java Application to Verify

Linux/macOS:

```bash
java -cp "greeting-app/target/classes:greeting-api/target/classes" dev.training.site.app.Main
```

Windows PowerShell:

```powershell
java -cp "greeting-app\target\classes;greeting-api\target\classes" dev.training.site.app.Main
```

**Exact stdout of Java `main`:**

```text
Hello, Site!
```

JUnit is not needed on the runtime classpath because it is in `test` scope. Do not run `java -jar greeting-app/target/greeting-app-1.0.0.jar` and conclude Maven Site is broken: the JAR has no `Main-Class` manifest and does not bundle the `greeting-api` dependency.

## 12. Generating and Staging the Documentation Pages

After `mvn clean install` succeeds:

```bash
mvn -B -ntp site
mvn -B -ntp site:stage
```

Or combined in a single invocation:

```bash
mvn -B -ntp site site:stage
```

Do not add `-N` at the root if child sites are needed, because `-N` (non-recursive) skips child modules. Do not use `-pl :greeting-app` and report "full reactor documentation aggregated", because subset selection may omit the API or root site.

### 12.1. After `mvn site`

Typical paths produced:

```text
target/site/index.html
target/site/architecture.html

greeting-api/target/site/index.html
greeting-app/target/site/index.html
```

In addition, Project Info and Javadoc reports generated by `<reporting>` may have other HTML pages/dirs depending on plugin versions and `reportSets`.

**Do not treat the isolated root `target/site/index.html` as the official preview of cross-module navigation.** Each child still lives under its own directory.

### 12.2. After `site:stage`

With the lab's site URL configuration, the staging tree typically resembles:

```text
target/staging/
    index.html
    architecture.html
    greeting-api/
        index.html
    greeting-app/
        index.html
    ... generated reports, Javadoc, CSS/images ...
```

This is an **illustrative diagram**: final output location and module subdirectories must be checked against `site:stage` logs. When site URL/`topSiteURL` differs from conventions, the structure may change.

Open `index.html` in staging and check:
- Root introduces the project and links to `architecture.html`.
- Modules menu lists Greeting API/Greeting App.
- Child pages have a Parent link if generated by the renderer.
- Project Reports link to reports that actually exist.
- Javadoc for `Greeter.format` has accurate parameter/return/throws sections.
- Skin CSS/images load.
- Internal links do not return 404.
- Site contains no secrets, private URLs, or unpublished documentation.

**Checking file existence alone is insufficient**. Staging may generate `index.html` successfully while Javadoc reports fail/are empty, menus point to wrong targets, or Unicode is corrupted.

### 12.3. Cross-Module Paths to Check After Staging

Links between two modules typically rely on the post-publication site URL rather than filesystem `target/site`. If using absolute URLs starting with `/`, pay attention to the website's path prefix, such as when docs are hosted under `/project/v1.0.0/`. If the root URL changes, relative paths may require regeneration to stay valid.

**Do not fix broken links by adding `target/site` into Markdown** — that is a local build path, not a web route.

## 13. Javadoc Aggregate Report and Inheritance

The lab's root POM already contains:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.12.0</version>
    <reportSets>
        <reportSet>
            <id>aggregate</id>
            <inherited>false</inherited>
            <reports>
                <report>aggregate-no-fork</report>
            </reports>
        </reportSet>
        <reportSet>
            <id>default</id>
            <reports>
                <report>javadoc-no-fork</report>
            </reports>
        </reportSet>
    </reportSets>
</plugin>
```

This is an **excerpt from the complete root POM**; do not copy it again as a second plugin entry. Meaning:

- `javadoc-no-fork`: when inherited by children, generates API docs per project.
- `aggregate-no-fork` at root: aggregates public Java APIs of reactor modules, with `inherited=false` preventing the aggregate report from running again in each child.
- `reportSets`: explicitly selects reports to generate instead of defaulting to all goals of Javadoc Plugin.

### 13.1. Why Can Javadoc Aggregation Be Slow?

Javadoc Plugin's `aggregate` goal often forks the compile lifecycle; if code generation or Enforcer/plugin executions run in the compile phase, the site build can trigger all of that work again. When CI has already completed `mvn clean install` beforehand, `aggregate-no-fork` avoids repeated compilation. **However, on a clean workspace lacking compiled/generated inputs, `no-fork` may miss info to report.**

### 13.2. Public API and Test Docs

`Greeter.java` has `@param`/`@return`/`@throws` Javadoc for the public method. `GreeterTest.java` resides in test sources and is normally excluded from the main Javadoc report. To generate test docs, use `test-javadoc`, `test-aggregate`, or `test-aggregate-no-fork` in an appropriate workflow.

Do not publish test docs containing private fixture data, tokens, hostnames, or internal implementation details not approved for public release.

### 13.3. Aggregate Javadoc and JPMS

If a Java 17 project has `module-info.java`, Javadoc may use the JPMS module path, and aggregate reports are subject to named/unnamed module constraints. In that case, consult Maven Javadoc Plugin documentation on modularized projects; `Automatic-Module-Name` or packaged JARs may be needed depending on the situation. The lab has no `module-info.java`, illustrating Maven multi-module reactors rather than Java's module system.

## 14. Project Info Reports Across Multiple Modules

Maven Project Info Reports Plugin has goals such as:
- `summary`: project overview.
- `modules`: aggregator's child modules.
- `dependencies`: dependencies of the project being reported.
- `dependency-management`: `dependencyManagement` information.
- `plugins`/`plugin-management`: build plugin metadata.
- `scm`/`team`/`licenses`/`ci-management`: additional metadata if declared in the POM.

**Do not misunderstand the root `dependencies` report as "all transitive dependencies of every module".** A `packaging=pom` root may have no runtime project dependencies; the root report reflects the root model. To see `greeting-app`'s dependencies, check **`greeting-app`'s site/report**.

Enable only purposeful reports. The lab selects `summary`, `modules`, and `dependencies` via an explicit `reportSet`, avoiding a bunch of empty pages when SCM/team/issue tracker metadata is absent.

### 14.1. `ReportSet` Is Not a Build Execution

```xml
<reportSet>
    <id>selected-project-info</id>
    <reports>
        <report>summary</report>
        <report>modules</report>
        <report>dependencies</report>
    </reports>
</reportSet>
```

`ReportSet` tells Site Plugin which report goals to render. It is **not** an execution bound to `compile` or `verify`. `mvn verify` does not automatically generate an HTML site just because `<reporting>` is present.

### 14.2. Other "Aggregate" Reports

Some use cases require:
- **JaCoCo aggregate coverage**: needs `report-aggregate` and data/class roots per module; the report does not block the build on coverage threshold misses.
- **Surefire Report**: uses test XML from modules; check goals/aggregate semantics of the exact plugin version.
- **Dependency convergence**: has a Project Info Reports Plugin report; differs from the Maven Enforcer rule that can fail the build.
- **Maven JXR**: source code cross-reference pages; does not appear automatically unless configured in reporting.
- **API compatibility**: Revapi/japicmp tools, not the purpose of aggregate Javadoc.

**There is no single global toggle that causes all reports to automatically aggregate the entire reactor's data**. Each plugin has its own goal, inputs, and options. Verify where the goal runs and how it aggregates.

## 15. CI/CD: Generating Reliable Documentation

Recommended multi-stage pipeline:

1. **Accurately build/test sources:** on the same commit/tag, run `mvn -B -ntp clean install` or appropriate phases.
2. **Generate documentation:** run `mvn -B -ntp site` across the entire reactor.
3. **Stage and QA:** run `mvn -B -ntp site:stage` and check links/HTML/assets.
4. **Archive preview artifact:** upload the local staged tree as a CI artifact with suitable retention.
5. **Review:** ensure content leaks no secrets, docs version matches the binary release, and required quality gates pass.
6. **Authorized publish:** use a managed `site:deploy`/SCM Publish/static-hosting workflow; never use a demo URL.
7. **Post-deploy smoke test:** verify HTTP links/permissions/CDN cache on the live website.
8. **Archive/rollback:** retain versioned docs if multiple API releases need access.

**Do not run `site:deploy` on untrusted pull requests** if the job holds publication credentials. Never put tokens/passwords into `pom.xml`, Markdown, or generated HTML.

### 15.1. Why Is Docs Build Not a Default Release Gate?

`mvn verify` and `mvn site` belong to different lifecycles. A pipeline running only `mvn verify` **does not prove the site can render**. If documentation is a release prerequisite, configure the docs job as a **required CI check** and run the release job only when it passes.

### 15.2. Generated Sources and `no-fork` Javadoc

OpenAPI/protobuf/JAXB/annotation processing may generate sources in `target/generated-sources` or a specific phase. `aggregate-no-fork` does not regenerate sources; running `site` too early can miss classes or links. When building docs:
- Activate the right profiles.
- Run enough phases to produce source roots/class files.
- Confirm Javadoc plugin sees the expected source roots.
- Avoid exposing internal generated code beyond permitted boundaries.

### 15.3. Performance and `-T`

Aggregator reporting goals may not be thread-safe. Avoid running `mvn -T 4 site` by default without verifying that Javadoc/report plugins, generated sources, and staging outputs can operate concurrently safely. When troubleshooting errors, start with a **sequential** site build.

### 15.4. Site Versioning and Artifact Provenance

If release code is `1.0.0` while the site was built from a `main` branch modified afterward, users may read Javadoc that no longer matches the published artifact. Tie docs to the **exact source commit/tag, Maven/JDK/plugin versions, and binary artifact GAV**. When multiple major releases exist, the website may use versioned paths like `/docs/1.0.0/` and `/docs/2.0.0/` per hosting policy.

## 16. Common Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Modules menu broken in root `target/site` | Modules have separate output sites, not staged yet | Run `site:stage` and inspect staging tree |
| `site:stage` fails with missing input | `mvn site` not run or output was cleaned | Run `site` before `stage` |
| Staging puts child in wrong directory | Wrong parent/child site URL or `topSiteURL` | Check `distributionManagement.site` and logs |
| No aggregate Javadoc | Wrong `reportSet`/goal or not at root | Check reporting and Site Plugin logs |
| Aggregate Javadoc runs repeatedly in children | `ReportSet` was inherited | Set `inherited=false` on the aggregate report set |
| `no-fork` Javadoc errors on source/class | Missing compile/generated sources or failed dependency resolution | Build first, check module paths |
| Site has garbled UTF-8 | Wrong source/report encoding | Use UTF-8, inspect generated HTML |
| Project Reports empty | Reporting has no real reports, misconfigured `reportSet` | Check goal logs and output files |
| Root dependency report empty | Root has no runtime dependencies | Check child dependency reports |
| `site.xml` fails to parse | Mixed v1/v2 or invalid XML | Use proper v2 schema and valid XML |
| Skin fails to download | Maven repo mirror/SSL/artifact version error | Check Maven settings and skin version |
| `mvn -N site` does not generate child sites | `-N` is non-recursive | Remove `-N` |
| `mvn deploy` does not update docs | Artifact deploy differs from site deploy | Use proper site publication |
| Website returns 404 after deploy | Path prefix/CDN/cache/URL calculation differs from stage | Test remote links/site base URL |
| CI site is very slow | Javadoc goal forks compile, too many reports, repeated generators | Use `no-fork` after build, select specific reports |
| Website leaks internal info | Docs/resources/reports contain secrets | Review, scan, and enforce access control |
| Javadoc misses JPMS modules | Inconsistent named/unnamed module setup | Consult modularized Javadoc guide |
| Site differs between local and CI | Different toolchain/plugins/profiles/repository/cache | Pin versions and record build provenance |

### 16.1. `site:stage` Shows Links That Fail to Open

The real staging path may differ from assumptions:
- Parent's `distributionManagement.site.url` has a prefix, but a child overrides it incorrectly.
- `stagingDirectory` was configured in a child instead of the aggregator.
- Custom menus hardcode `target/site` or URLs starting with `/` that mismatch the base path.
- Doxygen/Asciidoc/custom generated pages are outside standard source paths.
- Markdown links use `index.md` instead of generated `index.html`.

Inspect the **generated HTML `href`**, site stage logs, and actual files in staging. Fix **source Markdown/`site.xml`/POM** and rebuild; do not manually edit HTML outputs under `target`.

### 16.2. Site Generation Fails While Java Build Passes

Site Plugin also needs skin/report plugin dependencies, Doxia parsers, and the Javadoc tool. Java compilation can pass even if Maven Site cannot download a skin, a report plugin is incompatible, Javadoc tags are malformed, or the site descriptor XML is invalid. That is why docs should have their own verification job when they are a key deliverable.

### 16.3. Javadoc Errors Due to Packages/JPMS

If Java Javadoc fails with "package is not visible" or duplicate module/package messages, check JPMS module descriptors, module path, compiler/Javadoc versions, exported packages, and additional Javadoc options. Do not disable `failOnError` completely just to generate HTML missing API documentation; fix the root cause unless a documented waiver exists.

## 17. Completion Checklist

- [ ] Root POM has accurate `<modules>`, and children reference the appropriate parent.
- [ ] Internal dependencies are declared explicitly, not just listed in `<modules>`.
- [ ] JDK/Maven/Compiler/Site/Javadoc/reporting/skin versions are pinned.
- [ ] `src/site/markdown` has the root index page and required child pages.
- [ ] Site descriptor v2 `src/site/site.xml` is valid.
- [ ] `modules`, `parent`, and `reports` menus are configured intentionally.
- [ ] No inherited link points to a page missing in a child.
- [ ] `<reporting>` selects the right `reportSets`.
- [ ] Aggregate Javadoc `reportSet` uses `inherited=false` if desired only at root.
- [ ] Generated sources/classes are prepared before `no-fork` Javadoc.
- [ ] `mvn clean install` succeeds on the same commit/tag.
- [ ] Java stdout/unit tests for the lab or real project meet expectations.
- [ ] `mvn site` generates HTML for root and each module.
- [ ] `site:stage` builds the local preview tree.
- [ ] Internal/Javadoc/report links work in staging.
- [ ] CSS/assets/locale/UTF-8 have no errors.
- [ ] Site contains no sensitive information.
- [ ] `mvn deploy` is not confused with `site:deploy`.
- [ ] Only authorized users/jobs publish the site.
- [ ] Real site URL and version prefix follow release policy.
- [ ] CI retains sufficient reports/previews for post-build verification.
- [ ] Post-deploy includes HTTP link smoke tests and rollback/retention.

## 18. Review Questions and Answers

**Question 1.** If the root has `<modules>`, has Maven already created a unified website?

**Answer:** No. The root aggregator orchestrates the build; Site Plugin and staging must be run separately.

**Question 2.** Where does `mvn site` put a child's output?

**Answer:** Each child typically gets its own `target/site`, such as `greeting-api/target/site`.

**Question 3.** Why can Modules links break when opening root `target/site` directly?

**Answer:** Because output directories are not yet in the deployment layout; use `site:stage` to build the preview tree.

**Question 4.** Does `site:stage` publish to the live website?

**Answer:** No. The goal builds local staging; `site:deploy` publishes per the site URL configuration.

**Question 5.** How do `mvn deploy` and `mvn site:deploy` differ?

**Answer:** One deploys Maven artifacts, while the other deploys HTML documentation pages.

**Question 6.** Where do you write Markdown for Site Plugin?

**Answer:** `src/site/markdown/*.md`, such as `index.md`.

**Question 7.** Which file controls menus/skin?

**Answer:** `src/site/site.xml`.

**Question 8.** What syntax creates the menu linking to module sites?

**Answer:** `<menu ref="modules"/>`.

**Question 9.** How is the Project Reports menu generated?

**Answer:** `<menu ref="reports"/>` when reports actually have output.

**Question 10.** How does aggregate Javadoc differ from per-module Javadoc?

**Answer:** Aggregate collects API sources from multiple modules; per-module Javadoc covers only the current project.

**Question 11.** Why use `aggregate-no-fork` after a build?

**Answer:** To avoid re-running the compile lifecycle and prevent redundant work; requires generated classes to already exist.

**Question 12.** What does `inherited=false` in the aggregate `reportSet` solve?

**Answer:** Prevents the aggregate report from running again in children due to plugin inheritance behavior.

**Question 13.** Which modules are in the lab?

**Answer:** `greeting-api` and `greeting-app`; root `multi-site-lab` is the parent/aggregator.

**Question 14.** What does the Java app print verbatim?

**Answer:** `Hello, Site!`.

**Question 15.** How many unit tests does the lab have?

**Answer:** Three: 2 API tests, 1 app test.

**Question 16.** What namespace does site descriptor v2 use?

**Answer:** `http://maven.apache.org/SITE/2.1.0` in the lab.

**Question 17.** Does `Project Info Reports:dependencies` at root automatically aggregate every child dependency?

**Answer:** No. It reports info for that project; check each child's report when needed.

**Question 18.** Does Javadoc build success alone prove binary compatibility?

**Answer:** Not yet; dedicated tools/API contract tests are needed.

**Question 19.** Why not run `mvn -N site` to aggregate the whole reactor?

**Answer:** `-N` runs only on the current project, skipping children.

**Question 20.** Should you run `site:deploy` to the example URL in the lab?

**Answer:** No. `example.invalid` is a non-functional domain solely for modeling staging.

**Question 21.** Is Maven multi-module synonymous with JPMS modules?

**Answer:** No. `<modules>` is a reactor structure; `module-info.java` is JPMS.

**Question 22.** Why is an aggregate JaCoCo report not automatically a coverage gate?

**Answer:** It generates a report; a separate threshold/check/CI policy must be enforced to block a release.

**Question 23.** Where should cross-module links be checked?

**Answer:** On the site tree after `site:stage`, plus a smoke test after deploy if publishing remotely.

**Question 24.** Does `mvn verify` create a site by default?

**Answer:** No. You need `mvn site` or a report configured in a separate CI job.

**Question 25.** If the site must match release v1.0.0, what needs checking?

**Answer:** Docs and Javadoc were generated from the exact commit/tag, Maven/JDK/plugin versions, and artifact contract of v1.0.0.

## 19. Official Documentation

- [Apache Maven – Building Multi-module Sites](https://maven.apache.org/guides/mini/guide-multimodule-site.html): why modules have separate sites and need `site:stage` to preview links.
- [Maven Site Plugin – Introduction](https://maven.apache.org/plugins/maven-site-plugin/): `site:site`, `site:stage`, `site:deploy`, and `site:stage-deploy`.
- [Maven Site Plugin – Building Multi-module Sites](https://maven.apache.org/plugins/maven-site-plugin/examples/multimodule.html): how to stage/deploy multi-module sites.
- [Maven Site Plugin – Creating Content](https://maven.apache.org/plugins/maven-site-plugin/examples/creating-content.html): Markdown, APT, XDoc, FML, resources.
- [Apache Maven – Guide to Creating a Site](https://maven.apache.org/guides/mini/guide-site.html): site descriptor v2, skin, menu/report configuration.
- [Maven Site Plugin – Site Descriptor](https://maven.apache.org/plugins/maven-site-plugin/examples/sitedescriptor.html): `modules`, `parent`, `reports` menus, and links.
- [Maven Site Plugin – Configuring Reports](https://maven.apache.org/plugins/maven-site-plugin/examples/configuring-reports.html): `<reporting>` and `reportSets`.
- [Maven Site Plugin – site:stage](https://maven.apache.org/plugins/maven-site-plugin/stage-mojo.html): `stagingDirectory` and `topSiteURL`.
- [Maven Javadoc Plugin – Aggregating Javadocs for Multi-Projects](https://maven.apache.org/plugins/maven-javadoc-plugin/examples/aggregate.html): `aggregate` goal and `inherited=false`.
- [Maven Javadoc Plugin – aggregate-no-fork](https://maven.apache.org/plugins/maven-javadoc-plugin/examples/aggregate-nofork.html): avoiding repeated compile lifecycles.
- [Maven Project Info Reports Plugin](https://maven.apache.org/plugins/maven-project-info-reports-plugin/): `summary`, `modules`, and `dependencies`.
- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor sorting/selection.
- [Apache Maven POM Reference](https://maven.apache.org/pom.html): `modules`/`parent`/`reporting`/`distributionManagement`.
