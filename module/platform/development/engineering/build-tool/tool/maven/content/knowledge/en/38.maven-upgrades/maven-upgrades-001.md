# Inventorying Maven, JDK, Plugin, and Extension Versions in Use

## 1. Why Take Inventory Before Upgrading Maven?

Before changing Maven core or the JDK, the development team needs to know **which versions actually participate in the build**. You cannot simply read a single `<maven.compiler.release>17</maven.compiler.release>` line and conclude the entire system is running JDK 17, or see a plugin in `pluginManagement` and assume its goal ran in CI.

A build can depend on:

- The Maven executable provided by `PATH` or Maven Wrapper in the repository.
- The actual JVM/JDK used to run Maven core and plugins.
- A separate JDK selected by Maven Toolchains / Compiler Plugin for compilation.
- Maven plugin versions declared in the POM, or inherited through parent, profiles, and `pluginManagement`.
- Lifecycle goals implicitly bound by packaging, which do not necessarily appear explicitly in the source POM.
- Plugin dependencies separate from project dependencies.
- Core extensions loaded from `.mvn/extensions.xml` or the Maven launcher environment.
- Build extensions in `build/extensions` or plugins with `extensions=true`.
- Reporting plugins used in `site`, distinct from plugins used in `verify`.
- CI matrix, module selection, settings, active profiles, and factors present only at runtime.

**Goal:** build an inventory that can serve as a baseline before/after a Maven/JDK migration, with each entry containing scope, version, evidence source, and verification status. The inventory is a **current-state inventory**, not a list of recommended "latest versions".

### Learning Outcomes

You will learn how to:

1. Distinguish declared, managed, effective, resolved, and executed versions.
2. Capture Maven core version and actual Java runtime using `mvn -version` or `./mvnw -version`.
3. Read Wrapper `distributionUrl`, version pins, and checksum policy.
4. Distinguish Maven JVM JDK, Java on PATH, `javac` on PATH, selected toolchain JDK, and target `--release`.
5. Extract declared, managed, effective, and actually executed plugins.
6. Use Maven Help Plugin, Dependency Plugin, and Versions Maven Plugin for their intended purposes.
7. Identify core/build extensions and external-to-repo Maven extension injections.
8. Run a Maven 3.9/Java 17/JUnit 5 project with a POM containing Enforcer guards.
9. Write a standard Python 3 script to extract metadata from effective POM and extensions XML.
10. Generate a CSV/Markdown inventory, diff before–after, and handle remaining unknown fields.
11. Build a CI workflow that collects evidence without leaking credentials or confusing cached output with the current build.

Fixed versions **used in the examples**: Maven **3.9.12** (via Wrapper when installed), JDK **17+**, Maven Compiler Plugin **3.14.1**, Surefire **3.5.4**, Jar **3.4.2**, Enforcer **3.6.3**, Help **3.5.2**, Dependency Plugin **3.11.0**, MojoHaus Versions Plugin **2.25.1**, JUnit Jupiter **5.11.4**. These are only **learning fixtures**; you must measure your real project before using numbers for upgrade decisions.

---

## 2. Five Different Layers of Information

| Layer | Meaning | Source | Limitation |
| --- | --- | --- | --- |
| Declared | Directly declared version | POM source, Wrapper properties, extension files | Can be overridden by parent/profile/CLI |
| Managed | Version managed by `pluginManagement` or parent | Parent/effective POM | Does not prove the plugin ran |
| Effective | Maven model computed after inheritance and profile activation | `help:effective-pom` | Does not replace an actual execution trace |
| Resolved | Artifact Maven fetched from a repository | Resolver/plugin resolution logs | Downloading does not equal executing |
| Executed | Actual plugin version+goal invoked by Maven | Build log, `-X` | Depends on CI invocation/phase/module |

Example differences:

~~~text
Plugin declared: maven-surefire-plugin (no version in child)
Plugin managed: 3.5.4 in parent
Plugin effective: 3.5.4 after inheritance
Plugin executed: surefire:3.5.4:test in clean verify command
Candidate: another 3.x suggested by Versions Plugin
~~~

A candidate version is an **upgrade option**, not the version currently in use.

### 2.1. Unit for Recording an Inventory Record

~~~text
repo | commitSHA | module | profile | environment | command
kind | groupId | artifactId | version | role
evidenceLevel | evidenceFile | executedGoal
MavenVersion | MavenJDK | compilerToolchain | observedAt
status | owner | candidateVersion | migrationNotes
~~~

When evidence is missing, mark **unverified**. Never fill in versions from the latest documentation in place of an actual build.

### 2.2. There Is No Single Inventory for Every Build

A monorepo with JDK 17 and JDK 21 jobs, `ci`/`release` profiles, Maven CLI and Maven Wrapper, and child POM overrides will have multiple runtime configurations. The inventory must preserve the **exact context** for consistent comparison later.

---

## 3. Identifying the Maven Actually Running

### 3.1. Maven from PATH

~~~bash
mvn -version
~~~

The output may look like:

~~~text
Apache Maven 3.9.12 (...)
Maven home: ...
Java version: 17..., vendor: ..., runtime: ...
Default locale: ..., platform encoding: ...
OS name: ..., arch: ...
~~~

**This is an illustrative output format, not a log measured from your project.** Record Maven version, Maven home, Java version/vendor/runtime, OS/arch, and shell environment.

If a machine has multiple Maven distributions, `mvn` on PATH may differ from the Maven pinned by the team.

### 3.2. Maven Wrapper

Common structure:

~~~text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
.mvn/wrapper/maven-wrapper.jar  (depending on wrapper distribution type)
~~~

Illustrative properties line:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.12/apache-maven-3.9.12-bin.zip
~~~

Command on Linux/macOS:

~~~bash
./mvnw -version
~~~

Windows:

~~~text
mvnw.cmd -version
~~~

**Distinguish** the Wrapper configured version read from the file from the actual version printed by the launcher. The properties file alone is not enough to run Wrapper if the scripts have not been installed into the repository.

### 3.3. Checksum Verification

Maven Wrapper supports `distributionSha256Sum` and, depending on wrapper method, `wrapperSha256Sum`. When present, verify checksums against a trusted source; never fabricate placeholder values. If not configured yet, record `checksum not pinned` for supply-chain review.

Do not place credentials inside `distributionUrl` committed in source.

### 3.4. Upgrading Maven Core Does Not Automatically Upgrade Plugins

Maven core and Maven plugins have separate release cycles. Using Maven 3.9.12 does not mean Compiler/Surefire/Enforcer are at version 3.9.12. When testing Maven 4, you must review Maven plugin requirements, extensions, and JDK compatibility, not just test `mvn -version`.

---

## 4. Inventorying Java/JDK Accurately per Purpose

### 4.1. Maven JVM

Captured from `mvn -version` or `./mvnw -version` in the **exact CI job**. This is the JVM running Maven core, many build plugins, and core extensions.

### 4.2. Java on PATH

~~~bash
java -version
~~~

This may differ from the Java runtime Maven uses due to `JAVA_HOME`, launcher, or IDE config.

### 4.3. Javac on PATH

~~~bash
javac -version
~~~

This does not prove Compiler Plugin uses it, because Maven Toolchains or `compilerExecutable` can select another JDK.

### 4.4. Compiler Target

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Maven Compiler Plugin can pass `--release 17` to produce bytecode/API compatible with Java 17. This does **not** turn the Maven JVM into JDK 17.

### 4.5. Toolchains

A project can run Maven on JDK 21 while using a JDK 17 toolchain to compile; Surefire/Failsafe test JVMs can also use another JDK depending on config.

Toolchain request snippet (not a complete XML file):

~~~xml
<toolchains>
    <jdk>
        <version>17</version>
        <vendor>temurin</vendor>
    </jdk>
</toolchains>
~~~

When auditing, record **requested toolchain criteria**, **selected JDK home/version** from plugin logs, and **Compiler release** separately. Do not publish the entire `~/.m2/toolchains.xml` if it contains machine-specific private paths.

| Data | Source | Cannot Infer |
| --- | --- | --- |
| Maven JVM JDK | Maven launcher version output | Compiler toolchain is identical |
| Shell Java | `java -version` | Maven JVM definitely uses it |
| Shell `javac` | `javac -version` | Compiler Plugin selects it |
| Selected toolchain | Toolchain/plugin logs | Test JVM also uses it |
| Bytecode/API release | Effective Compiler config | Runtime JDK is 17 |

---

## 5. Where Are Plugins Declared, Managed, and Executed?

### 5.1. `build/plugins`

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
        </plugin>
    </plugins>
</build>
~~~

This is a directly declared version.

### 5.2. `pluginManagement`

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This entry manages version/config. **It does not implicitly mean the goal runs.** For a lifecycle-bound plugin, the managed version can apply when the goal executes.

### 5.3. Reporting Plugins

~~~xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-project-info-reports-plugin</artifactId>
            <version>3.7.0</version>
        </plugin>
    </plugins>
</reporting>
~~~

Reporting plugins can serve `mvn site` and do not necessarily run in `mvn verify`. Record inventory `role=reporting`.

### 5.4. Parent POM and Profiles

Versions can be inherited or overridden in a child or profile. Use Maven Help Plugin:

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom \
  -Dverbose=true \
  -Doutput=target/effective-pom.xml
~~~

Single-line version that runs on PowerShell/CMD:

~~~text
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=target/effective-pom.xml
~~~

`verbose=true` adds comments indicating the origin for elements; this helps locate which parent/profile a plugin version comes from.

### 5.5. Default Lifecycle

With `jar` packaging, Maven binds a number of plugin goals by default. If you do not see every goal/plugin in the source POM, **read the actual build log** along with lifecycle mapping/Maven core version. Effective POM is model information, not a complete list of "executed plugins".

---

## 6. Verifying Which Plugin Versions Actually Execute

~~~bash
mvn -B -ntp clean verify
~~~

Logs typically contain lines like:

~~~text
--- enforcer:3.6.3:enforce (...) @ maven-inventory-demo ---
--- compiler:3.14.1:compile (...) @ maven-inventory-demo ---
--- surefire:3.5.4:test (...) @ maven-inventory-demo ---
--- jar:3.4.2:jar (...) @ maven-inventory-demo ---
~~~

These lines are **format illustrations**, not verbatim logs; real logs may include resources/`compiler:testCompile`/clean and a different order.

- `effective plugin`: determined by the Maven model.
- `resolved plugin`: JAR/metadata fetched from a repository.
- `executed plugin goal`: evidenced in the invocation log.

Do not label Help/Versions as executed just because the POM declares their versions. They may have no goals bound in `verify`.

When needed:

~~~bash
mvn -e -X clean verify
~~~

`-X` can reveal plugin realms, resolution, and configuration. Do not share raw logs if they contain private repositories/tokens.

---

## 7. Plugin Dependencies and Project Dependencies Are Different

A plugin is Java code running in a plugin class realm with its own dependencies. The project dependency tree is not the library list of Maven plugins.

~~~xml
<plugin>
    <groupId>org.example</groupId>
    <artifactId>custom-maven-plugin</artifactId>
    <version>1.2.3</version>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>plugin-helper</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</plugin>
~~~

The snippet above only illustrates syntax, **not real verified artifacts**.

Project tree:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

Plugin dependencies resolution:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:resolve-plugins \
  -DoutputFile=target/resolved-plugins.txt
~~~

The `dependency:resolve-plugins` goal is described by Apache Maven as resolving project plugins/reporting plugins and their dependencies. It may download artifacts into the local repository. **Resolved does not prove a goal ran**, and the output does not necessarily discover external-to-repo core extensions or plugin dynamic downloads.

---

## 8. Core Extensions Differ from Build Extensions

### 8.1. Core Extension in `.mvn/extensions.xml`

Maven core extensions can be loaded from:

~~~text
.mvn/extensions.xml
~~~

**Optional** example (not part of the runnable Maven project below):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<extensions xmlns="http://maven.apache.org/EXTENSIONS/1.1.0">
    <extension>
        <groupId>org.apache.maven.extensions</groupId>
        <artifactId>maven-build-cache-extension</artifactId>
        <version>1.3.0</version>
    </extension>
</extensions>
~~~

The Maven Build Cache Extension documentation publishes version 1.3.0 and its declaration mechanism. **Do not enable an extension just to inventory it**: it can alter caching/lifecycle behavior.

### 8.2. Core Extensions Can Also Be Injected from the Environment

The Maven Using Extensions documentation mentions:

- `.mvn/extensions.xml`.
- CLI `-Dmaven.ext.class.path=...`.
- Maven home `lib/ext` depending on mechanism/version.
- Maven launcher/IDE integrations.

Therefore, checking files in the repo is necessary but **not sufficient**. Record the source file, Maven home, CLI/environment, and startup debug evidence.

### 8.3. Build Extensions

~~~xml
<build>
    <extensions>
        <extension>
            <groupId>org.example</groupId>
            <artifactId>build-support-extension</artifactId>
            <version>1.0.0</version>
        </extension>
    </extensions>
</build>
~~~

This is a placeholder snippet illustrating the `build/extensions` structure.

### 8.4. Plugin with `extensions=true`

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.example</groupId>
            <artifactId>lifecycle-extension-plugin</artifactId>
            <version>1.0.0</version>
            <extensions>true</extensions>
        </plugin>
    </plugins>
</build>
~~~

This plugin is marked as carrying an extension, unlike an ordinary plugin that only runs goals. Read the docs/version compatibility of each extension, especially if planning to upgrade Maven 3 to Maven 4: extensions using internal APIs/Resolver risk breaking right at bootstrap.

---

## 9. Active Profiles and Effective Settings

Maven Help Plugin has the `help:active-profiles` goal:

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
~~~

To inspect the release profile (only when the repo has that profile):

~~~bash
mvn -Prelease org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
~~~

Effective POM with that profile:

~~~bash
mvn -Prelease org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom \
  -Dverbose=true \
  -Doutput=target/effective-release-pom.xml
~~~

Do not call a default output a release inventory if `-Prelease` was not activated.

Settings affect mirrors/repositories/pluginRepositories/profiles:

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings
~~~

Avoid storing raw settings in public channels; they may carry private repository metadata or credentials. In the inventory, record only non-sensitive fields permitted by your organization.

---

## 10. Runnable Maven 3.9/Java 17 POM with Enforcer

Create three files:

~~~text
maven-inventory-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/inventory/InventoryApp.java
    └── test/java/vn/example/inventory/InventoryAppTest.java
~~~

### 10.1. Complete `pom.xml` File

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>maven-inventory-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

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
                    <version>3.5.4</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.inventory.InventoryApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>verify-toolchain-baseline</id>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9,4.0)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-help-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>versions-maven-plugin</artifactId>
                <version>2.25.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Notes:

- Three lifecycle plugins have their versions managed via `pluginManagement` and are declared for usage under `plugins` without repeating the version.
- Enforcer version 3.6.3 with `requireMavenVersion` locks the Maven 3.9.x baseline; it does not mean Maven 4 fails on every project.
- `requireJavaVersion` checks Maven JVM 17+ per rule; it does not automatically verify every JDK/toolchain.
- JUnit Jupiter 5.11.4 is a project test dependency, not a plugin.
- Help/Dependency/Versions are pinned for audit use; simply declaring plugins **does not automatically run all reports** during `verify`.

### 10.2. `InventoryApp.java` File

~~~java
package vn.example.inventory;

import java.util.Locale;
import java.util.Objects;

public final class InventoryApp {
    private InventoryApp() {
    }

    public static String greeting(String name) {
        Objects.requireNonNull(name, "name");
        return "Hello, " + name.toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println("MAVEN INVENTORY: " + greeting("java"));
    }
}
~~~

### 10.3. `InventoryAppTest.java` File

~~~java
package vn.example.inventory;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class InventoryAppTest {
    @Test
    void formatsName() {
        assertEquals("Hello, JAVA", InventoryApp.greeting("java"));
    }

    @Test
    void rejectsNull() {
        assertThrows(
                NullPointerException.class,
                () -> InventoryApp.greeting(null)
        );
    }
}
~~~

There are **2 tests**. The Java runtime main uses only the standard library, so the JAR artifact runs without additional runtime JARs outside the JDK.

### 10.4. Build and Stdout

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
java -jar target/maven-inventory-demo-1.0.0.jar
~~~

With Maven 3.9.x, JDK 17+, and repositories able to resolve plugins/dependencies, expected tests:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

This is an **expected result sample**, not confirmed execution output. Exact stdout from Java main:

~~~text
MAVEN INVENTORY: Hello, JAVA
~~~

---

## 11. Inventorying with Read-Only/Report Commands

### 11.1. Maven Runtime/JDK

~~~bash
mvn -version
java -version
javac -version
~~~

Record each value separately. Use the Maven version from Wrapper if CI actually uses Wrapper.

### 11.2. Active Profiles and Effective POM

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom \
  -Dverbose=true -Doutput=target/effective-pom.xml
~~~

### 11.3. Project Graph and Plugin Graph

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:resolve-plugins \
  -DoutputFile=target/resolved-plugins.txt
~~~

Distinguish the project dependency tree from plugin dependencies. The `resolve-plugins` goal may download artifacts even though it does not modify the source POM.

### 11.4. Candidate Versions

MojoHaus Versions Plugin provides read/report goals:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.25.1:display-plugin-updates
mvn org.codehaus.mojo:versions-maven-plugin:2.25.1:display-extension-updates
mvn org.codehaus.mojo:versions-maven-plugin:2.25.1:display-parent-updates
mvn org.codehaus.mojo:versions-maven-plugin:2.25.1:display-property-updates
~~~

The `display-extension-updates` command has `processBuildExtensions` and `processCoreExtensions` options. Do not treat a "no updates" report as proof that every external-to-project extension has been discovered.

**Important:** do not run POM-modifying goals such as `versions:update-properties`, `versions:update-parent`, or `versions:use-latest-versions` while in the inventory-only step.

---

## 12. Python 3 Script to Export CSV from Effective POM

This is an **optional additional** file for automation; it is not one of the three required demo files. The script reads **one effective POM** and local extensions/wrapper files if present. It uses the Python standard library and downloads no dependencies.

File `tools/inventory_versions.py`:

~~~python
#!/usr/bin/env python3
import csv
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET


def lname(tag):
    return tag.rsplit("}", 1)[-1]


def child(parent, name):
    if parent is None:
        return None
    return next(
        (item for item in parent if lname(item.tag) == name),
        None,
    )


def path(parent, *names):
    for name in names:
        parent = child(parent, name)
    return parent


def field(parent, name, fallback=""):
    node = child(parent, name)
    if node is None or node.text is None:
        return fallback
    return node.text.strip()


def elements(parent, name):
    if parent is None:
        return []
    return [x for x in parent if lname(x.tag) == name]


def plugin_rows(root, kind, *location):
    box = path(root, *location)
    for plugin in elements(box, "plugin"):
        yield [
            kind, "/".join(location),
            field(plugin, "groupId", "org.apache.maven.plugins"),
            field(plugin, "artifactId"),
            field(plugin, "version", "(implicit/unresolved)"),
            field(plugin, "extensions", "false"),
        ]


def extension_rows(root, kind, *location):
    box = path(root, *location)
    for ext in elements(box, "extension"):
        yield [
            kind, "/".join(location),
            field(ext, "groupId"),
            field(ext, "artifactId"),
            field(ext, "version", "(unresolved)"),
            "",
        ]


def main():
    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage: python3 tools/inventory_versions.py "
            "target/effective-pom.xml"
        )

    root = ET.parse(sys.argv[1]).getroot()
    out = csv.writer(sys.stdout)
    out.writerow([
        "kind", "location", "groupId",
        "artifactId", "version", "extensionsFlag",
    ])

    for row in plugin_rows(root, "build-plugin",
                           "build", "plugins"):
        out.writerow(row)
    for row in plugin_rows(root, "managed-plugin",
                           "build", "pluginManagement", "plugins"):
        out.writerow(row)
    for row in plugin_rows(root, "reporting-plugin",
                           "reporting", "plugins"):
        out.writerow(row)
    for row in extension_rows(root, "build-extension",
                              "build", "extensions"):
        out.writerow(row)

    core = Path(".mvn/extensions.xml")
    if core.is_file():
        core_root = ET.parse(core).getroot()
        for ext in elements(core_root, "extension"):
            out.writerow([
                "core-extension", str(core),
                field(ext, "groupId"),
                field(ext, "artifactId"),
                field(ext, "version", "(unresolved)"), "",
            ])

    wrapper = Path(".mvn/wrapper/maven-wrapper.properties")
    if wrapper.is_file():
        for line in wrapper.read_text(
                encoding="utf-8").splitlines():
            if line.lstrip().startswith("distributionUrl="):
                url = line.partition("=")[2].strip()
                match = re.search(r"/apache-maven/([^/]+)/", url)
                version = match.group(1) if match else "(inspect URL)"
                out.writerow([
                    "wrapper-maven", str(wrapper), "",
                    "apache-maven", version, "",
                ])
                break


if __name__ == "__main__":
    main()
~~~

### 12.1. Running on Bash

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom \
  -Dverbose=true \
  -Doutput=target/effective-pom.xml

python3 tools/inventory_versions.py target/effective-pom.xml \
  > target/version-inventory.csv
~~~

Windows PowerShell:

~~~powershell
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=target/effective-pom.xml
python tools/inventory_versions.py target/effective-pom.xml | Set-Content -Encoding UTF8 target/version-inventory.csv
~~~

CSV data may include:

~~~csv
kind,location,groupId,artifactId,version,extensionsFlag
managed-plugin,build/pluginManagement/plugins,org.apache.maven.plugins,maven-compiler-plugin,3.14.1,false
build-plugin,build/plugins,org.apache.maven.plugins,maven-enforcer-plugin,3.6.3,false
~~~

**These are two example lines, not the entire output**. Effective POM may contain inherited entries or a different order.

### 12.2. What Can the Script Inspect?

It extracts:

- Plugin entries from `build/plugins`.
- Plugin management from `build/pluginManagement/plugins`.
- Reporting plugins.
- `build/extensions`.
- Core extension declarations in `.mvn/extensions.xml`.
- Wrapper distribution version by URL pattern (if the file exists).

### 12.3. What Cannot the Script Conclude?

- It does not automatically know the Maven core/JDK runtime.
- It does not know the JDK/toolchain actually selected by Maven Compiler.
- It does not determine implicit lifecycle goals executed by plugins.
- It does not resolve plugin dependencies/transitives.
- It does not detect Maven home/CLI/IDE injected extensions outside the repo.
- It does not know whether the extension declaration file is actually loaded in another CI invocation.
- It does not inventory the entire reactor if given only one effective POM.
- It does not find the latest versions or check security advisories.
- It does not verify checksums/provenance of downloaded artifacts.

For serious audits, keep the **`evidenceLevel=effective-model` label**, and add `mvn -version`, build goal logs, and environment metadata separately.

---

## 13. Multi-Module: One Repo Has Multiple Inventories

Example:

~~~text
parent/pom.xml
  +-- common/pom.xml
  +-- api/pom.xml
  +-- worker/pom.xml
  +-- custom-extension/pom.xml
~~~

Parent may pin Surefire 3.5.4 while `worker` overrides it to another version. Reading only the root POM and recording "Surefire across entire repo 3.5.4" is wrong.

### 13.1. Right Module, Right Profile

You can run the Help goal in the module directory or from the reactor root with appropriate `-pl`/`-am`. `help:effective-pom` is an aggregator goal, so multi-project handling/output may vary by invocation; verify the output file corresponds to the module being audited.

### 13.2. CI Matrix

A Java 17/Linux and Java 21/Windows CI matrix are two separate environments. Record job URL, OS, JDK, Maven launcher, and goals so data is not merged incorrectly.

### 13.3. Profiles

Profiles can add plugins/extensions or change versions. You must capture the effective POM with the same `-P`/settings/profile activation as the real build.

### 13.4. Reactor Subset

`-pl :api -am` may build only part of the reactor. Execution logs of a subset do not prove plugins of all other modules. Record the exact target modules and command.

---

## 14. CI Workflow Preserving Evidence Across `clean`

GitHub Actions example using Maven preinstalled on the runner; if the repo has a Wrapper, replace `mvn` with `./mvnw` **consistently**.

File `.github/workflows/version-inventory.yml`:

~~~yaml
name: Maven version baseline

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Setup Java 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Capture runtime
        run: |
          mkdir -p audit
          mvn -version | tee audit/maven-version.txt
          java -version 2>&1 | tee audit/java-version.txt
          javac -version 2>&1 | tee audit/javac-version.txt

      - name: Build and test
        run: mvn -B -ntp clean verify

      - name: Capture effective POM
        if: always()
        run: >
          mvn -B -ntp
          org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
          -Dverbose=true
          -Doutput=audit/effective-pom.xml

      - name: Upload evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: maven-version-evidence
          path: |
            audit/
            target/surefire-reports/
          if-no-files-found: warn
~~~

### 14.1. Why Output to `audit/`?

If you output the effective POM to `target/effective-pom.xml` **before** `mvn clean verify`, the `clean` phase can delete that file. The workflow above uses `audit/` outside `target` and outputs **after the build**, avoiding file loss from `clean`.

### 14.2. `if: always()` Does Not Hide Failures

When the Maven build fails, CI still attempts to collect the model and reports. This does not turn a failed build into a pass, though the Help goal can also fail if repository/config is broken. Keep logs and verify whether artifacts actually exist.

### 14.3. Data the Workflow Does Not Collect Automatically

- Actual executed plugin goal versions in CSV format.
- Outside-project core extensions from Maven home/CLI.
- Selected Toolchains JDK.
- Full reactor plugin versions when building only one module.

Supplement those sources when a deep audit is required.

### 14.4. Do Not Leak Secrets

`settings.xml`, debug `-X` logs, or effective settings can contain private repository URLs, server IDs, and credentials depending on config/plugins. Do not upload raw data publicly; apply access control, sanitization, and retention policies.

---

## 15. Enforcer Is a Guardrail, Not an Inventory

The demo POM uses:

~~~xml
<requireMavenVersion>
    <version>[3.9,4.0)</version>
</requireMavenVersion>
<requireJavaVersion>
    <version>[17,)</version>
</requireJavaVersion>
~~~

Maven Enforcer Plugin 3.6.3 `enforcer:enforce`, when bound in a build, will fail if Maven/JDK is outside the range. This supports baseline migration, **but does not automatically inventory plugin/core extension versions**.

When testing Maven 4, update the range on a verification branch after compatibility review; do not disable Enforcer on release CI just to produce `BUILD SUCCESS`.

---

## 16. Upgrade Process Starting from the Inventory

1. **Freeze baseline:** commit, Maven wrapper, Maven JVM JDK, toolchain, profiles, plugin/extension GAVs, and executed goals.
2. **Check current/target:** use Versions Plugin read reports and release notes.
3. **Review core extensions:** prioritize components deeply integrated with Resolver/lifecycle.
4. **Keep axes independent:** test the new Maven core with existing plugin versions first; if it fails, identify incompatible plugins.
5. **Check JDK requirements:** a new plugin may require a different JDK than `maven.compiler.release`.
6. **Run full suite:** compile/tests/package/integration/custom plugin goals with real profiles.
7. **Diff before–after inventory:** same source/modules/profiles; call out any unintended changes.
8. **Approve:** decide target version based on compatibility/security/test evidence.

Governance table:

| Category | Current | Candidate | Risks to Check |
| --- | --- | --- | --- |
| Maven core | Measured version | Target release | Plugin/Core API and Resolver |
| Maven Wrapper | `distributionUrl` | Pin new version | Download checksum/source |
| Maven JVM | Vendor/major/patch | Target JDK | Plugin min-JDK |
| Compiler Plugin | Effective/executed | Candidate | `--release`/toolchain |
| Surefire/Failsafe | Effective/executed | Candidate | JUnit provider/fork behavior |
| Core extension | GAV + origin | Supported extension | Bootstrap/runtime hooks |
| Build extension | GAV + role | Supported extension | Artifact handler/lifecycle |

---

## 17. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `mvn` differs from `./mvnw` | PATH Maven differs from Wrapper | Use the exact CI launcher |
| Maven JDK differs from `java -version` | `JAVA_HOME`/launcher override | Trust `mvn -version` from the job |
| PATH `javac` differs from compiler used | Toolchains | Log selected JDK |
| POM lacks plugin version | Parent/`pluginManagement`/default mapping | Effective POM + execution log |
| Managed plugin missing from logs | Goal/phase not executed | Record as managed, not executed |
| `dependency:tree` lacks plugin helper | Project graph differs from plugin graph | `resolve-plugins` |
| Core extension not in POM | `.mvn/extensions.xml`/CLI/Maven home | Startup evidence |
| Versions report shows no updates | Offline/mirror/filter | Check metadata/reachability |
| New plugin version incompatible | Maven/JDK requirements | Read changelog, test matrix |
| Enforcer blocks Maven 4 | Baseline range `[3.9,4.0)` | Migration branch policy |
| Effective POM file lost | Written to `target` before `clean` | Write outside `target`/after build |
| CI artifacts contain private URLs | Overly broad effective dump | Redact/access control |
| Root inventory differs from child | Overrides/profiles | Per-module collection |
| Cache hit but versions differ | Stale/changed resolution/environment | Check logs/current job |
| Wrapper has properties without `mvnw` | Wrapper scripts not installed | Install wrapper properly, don't assume command exists |

---

## 18. Practice Exercises

### Exercise 1 — Launcher

Run `mvn -version` and `./mvnw -version` (repo with Wrapper). When they differ, which version is evidence of CI running Wrapper?

### Exercise 2 — Java Runtime

Compare Maven JVM Java version, `java -version`, and `javac -version`. Must they match?

### Exercise 3 — Release Target

Why does `maven.compiler.release=17` not prove the Maven JVM uses JDK 17?

### Exercise 4 — Sample Build

Create the three demo files and run `mvn -B -ntp clean verify`. Confirm 2 tests PASS and stdout `MAVEN INVENTORY: Hello, JAVA`.

### Exercise 5 — Managed Version

In the demo, Compiler version is in `pluginManagement` while usage is in `build/plugins`. When is it executed?

### Exercise 6 — Effective POM

Run `-Dverbose=true` and locate the plugin version source; when parent/child differ, how does the effective POM help?

### Exercise 7 — Lifecycle

A plugin has no directly declared version, yet logs show its goal ran. What evidence is needed before recording the current version?

### Exercise 8 — Project vs Plugin Graphs

Run `dependency:tree` and `dependency:resolve-plugins`. Why do their outputs differ?

### Exercise 9 — Core Extension

Inspect `.mvn/extensions.xml` and `maven.ext.class.path`. Why does an inventory need both project config and environment?

### Exercise 10 — Build Extension

How does a plugin with `extensions=true` differ from an ordinary plugin when upgrading Maven?

### Exercise 11 — Versions Plugin

Explain why `display-plugin-updates`/`display-extension-updates` output is a candidate, not an executed version.

### Exercise 12 — Python CSV

Run the `tools/inventory_versions.py` script, inspect the records, and list what the script cannot determine on its own.

### Exercise 13 — Multi-Module

A child module overrides Surefire. Why not collapse it into a single shared row for the entire repository?

### Exercise 14 — CI Evidence

Why should you not output `target/effective-pom.xml` before `mvn clean verify` and expect the file to remain after the build?

### Exercise 15 — Toolchain

Maven runs on JDK 21 and compiles using Toolchains JDK 17. How many separate JDK versions must the inventory record?

### Exercise 16 — Enforcer

Why does Maven 4 being blocked by the exercise's Enforcer rule not prove Maven 4 fails to support the project?

### Exercise 17 — Confidentiality

When saving effective settings/logs, what information must be redacted while keeping useful repository identity?

### Exercise 18 — Migration Plan

Design baseline/current/candidate and a CI matrix for Maven/JDK/plugins/extensions, testing one axis at a time.

---

## 19. Inventory Completion Checklist

- [ ] Record repo, commit SHA, module, profile, environment, CI job.
- [ ] Record Maven launcher, Maven core version, and Maven home.
- [ ] Record Wrapper configured version/checksum if present.
- [ ] Record JVM Maven JDK vendor/version/path.
- [ ] Do not confuse shell Java/`javac` with Maven/toolchain.
- [ ] Record Compiler release target and selected toolchain evidence.
- [ ] Separate build, `pluginManagement`, and reporting plugins.
- [ ] Capture effective POM with the exact active profiles and source version.
- [ ] Capture actual executed plugin versions/goals from build logs.
- [ ] Distinguish project dependencies from plugin dependencies.
- [ ] Scan `.mvn/extensions.xml` and `build/extensions`.
- [ ] Check plugin `extensions` flag and core extension injections outside the POM.
- [ ] Clearly mark unknown/unverified fields.
- [ ] Do not treat candidate versions as versions in use.
- [ ] Do not run update goals during the audit step.
- [ ] Do not upload secrets/credentials/debug logs without access controls.
- [ ] Save test counts/build results as baseline.
- [ ] Compare before/after migration on the same module/profile/goal.

**Conclusion:** A pre-upgrade Maven inventory must clearly specify **Maven core/Wrapper, Maven JVM JDK and Toolchains, declared–managed–effective–executed plugins, and core/build extensions**. `pom.xml` alone is insufficient; combine `mvn -version`, Help Plugin effective POM/active profiles, Dependency Plugin `resolve-plugins`, actual build logs, and external-to-project extension sources. Only when every row has evidence and scope can you upgrade Maven/JDK with control, detect regressions, and prove CI runs the intended versions.

## 20. Official Documentation

- [Apache Maven 3.9.12 Release Notes](https://maven.apache.org/docs/3.9.12/release-notes.html): Maven core releases independent of plugin releases.
- [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/): scripts, distribution URL, checksum.
- [Apache Maven — Using Extensions](https://maven.apache.org/guides/mini/guide-using-extensions.html): core/build extensions.
- [Maven Build Cache Extension](https://maven.apache.org/extensions/maven-build-cache-extension/): core extension example.
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): effective model and origin.
- [Maven Help Plugin — active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html): active profiles.
- [Maven Dependency Plugin — resolve-plugins](https://maven.apache.org/plugins/maven-dependency-plugin/resolve-plugins-mojo.html): plugin resolution.
- [Maven Dependency Plugin — tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): project graph.
- [MojoHaus Versions Plugin — Plugin Info](https://www.mojohaus.org/versions/versions-maven-plugin/plugin-info.html): display update goals.
- [Apache Maven Enforcer — requireMavenVersion](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html): Maven baseline rule.
- [Apache Maven Enforcer — requireJavaVersion](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html): JDK baseline rule.
- [Apache Maven POM Reference](https://maven.apache.org/pom.html): parent/profiles/build/plugins/reporting.
- [Apache Maven — Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html): Maven runtime vs compiler toolchain.
