# Validating POMs and Detecting Duplicate Declarations in Maven

## 1. Understanding a Valid POM Properly

**pom.xml** is the Project Object Model (POM): an XML file describing project coordinates, dependencies, plugins, packaging, parent, profiles, and rules for building deliverables. Maven reads the POM to construct the project model before executing build phases.

A POM can be **syntactically valid XML** while still having an **invalid Maven model**. Even a POM that yields **BUILD SUCCESS** can contain **duplicate declarations**, ambiguous configurations, or warnings about compatibility with future Maven versions.

Four validation levels must be distinguished:

| Level | What Is Checked | Error Example |
| --- | --- | --- |
| Well-formed XML | Opening/closing tags, quotes, character escaping, proper tag nesting. | Missing **</dependency>**, using raw **&** in XML without escaping. |
| POM Model | Whether elements, coordinates, packaging, parent/dependencies are valid for Maven. | Missing artifactId; unmanaged dependency missing version; invalid element structure. |
| Declaration Quality | Duplicate dependencies/plugins, inconsistent versions, warnings Maven temporarily tolerates. | Declaring the same **org.slf4j:slf4j-api** twice with two versions. |
| Effective Config and Build | What Maven sees after inheritance/profiles/BOMs; whether plugins/dependencies resolve; whether code builds/tests pass. | Wrong parent, profile differs from CI, plugin execution fails. |

**The validate phase is only a starting point.** Maven must build the project model to run the lifecycle, yet Maven 3 can emit warnings instead of failing the build when duplicate dependencies/plugins are found. Success at **mvn validate** does not prove **compile**, **test**, **package**, or quality checks have run.

Learning goals for this lesson: read POM errors accurately, identify **which declarations are duplicates by Maven's key**, fix them without losing version management, and configure a check suitable for CI.

## 2. Minimal Valid POM for Reference

Standalone valid **pom.xml** under modelVersion 4.0.0:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>pom-validation-demo</artifactId>
    <version>1.0.0</version>
</project>
~~~

The project coordinates are **vn.example:pom-validation-demo:1.0.0**. If **packaging** is omitted, Maven defaults to **jar**. This case has no dependencies, plugins, or source code yet, but is still a valid project model to verify with the validate phase.

Essential principles to know:

- **project** is the root tag; **modelVersion** commonly used in Maven 3 projects and many Maven 4 projects remains **4.0.0**.
- **artifactId** uniquely identifies the module's artifact. For child projects with a **parent**, **groupId** and **version** can be inherited, so omitting those two fields at the child level **is not automatically an error**.
- **dependencies** lists the libraries used by the module; **dependencyManagement** manages versions/defaults for declared dependencies.
- **build/plugins** specifies plugins used in the build; **build/pluginManagement** manages plugin versions/configurations.
- Parent POMs, profiles, and BOMs can make the effective configuration differ from what is visible in a single POM file.

An XML Schema (XSD) validator helps verify XML structure; it **does not replace** Maven's full model rules, inheritance, dependency resolution, and warnings.

## 3. Validating with Maven Commands

If the repository already includes the Maven Wrapper, use the project's script. Inside the directory containing **pom.xml**:

Linux/macOS:

~~~bash
./mvnw --version
./mvnw -B -ntp validate
~~~

Windows PowerShell:

~~~powershell
.\mvnw.cmd --version
.\mvnw.cmd -B -ntp validate
~~~

If there is no Wrapper yet Maven is installed:

~~~bash
mvn --version
mvn -B validate
~~~

**--version** shows which Maven and Java are actually in use; **-B** enables batch mode; **-ntp** reduces download progress logs on Maven versions supporting this option. **validate** is a phase of the Maven lifecycle; Maven reads the POM and runs any goals bound to this phase.

To validate another module's POM, use **-f**:

~~~bash
mvn -B -f services/api/pom.xml validate
~~~

When reading the output:

1. Read **[ERROR]** to find XML syntax issues, element placement issues, or conditions Maven cannot resolve.
2. Read **[WARNING]**; these may indicate duplicate dependency/plugin declarations that did not yet fail Maven 3.
3. Check the **exit code** and build summary line. **BUILD SUCCESS** can accompany warnings.
4. If errors occur, prioritize the first XML/model error before running other goals.

Do not turn on **-q** when hunting for warnings: quiet mode can hide signals you need to see. To check plain XML syntax when an appropriate tool is installed, you can run **xmllint --noout pom.xml**; that is a well-formed XML check, **not** a full Maven model validation.

## 4. Syntax Errors, Missing Versions, and Duplicate Declarations Are Three Distinct Issues

### 4.1. Malformed XML Syntax

Illustrative snippet **intentionally invalid, not a runnable program/POM**:

~~~xml
<dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.13</version>
<!-- missing closing dependency tag -->
~~~

The XML parser cannot construct a valid tree because the closing tag is missing. Similarly, raw **&** characters in XML content may need to be written as **&amp;**. Fix the XML first; Maven tools like Help Plugin may not run if the POM cannot be parsed.

### 4.2. Dependency Missing Version

Illustrative snippet placed inside the **project** tag:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
    </dependency>
</dependencies>
~~~

Missing **version** is only an error when the dependency **is not version-managed** via an appropriate dependencyManagement, parent POM, or BOM. When version management is present, omitting version on the direct dependency is good practice.

### 4.3. Duplicate Declarations

Two dependencies with the same identifier in **a single dependencies list** can cause Maven to warn:

~~~text
[WARNING] 'dependencies.dependency.(groupId:artifactId:type:classifier)' must be unique
~~~

This is a **log recognition pattern**, not a promise of an identical full string across every Maven version. Versions and POM locations may be attached. Warnings should be fixed even when validate or the build finishes successfully.

## 5. Which Key Does Maven Use to Identify Duplicate Dependencies?

For dependency declarations, Maven distinguishes entries by the combination:

**groupId + artifactId + type + classifier**

For ordinary JAR libraries, **type** defaults to **jar**, and **classifier** is normally absent.

**Version is not part of the duplicate key.** Two entries for the same library with different versions are still considered duplicates if groupId, artifactId, type, and classifier match. Different **scope** values also do not create two independent declarations.

| Case | Conclusion |
| --- | --- |
| Same groupId/artifactId/type/classifier, versions 1.0 and 2.0 | **Duplicate declaration** |
| Same groupId/artifactId/type/classifier, scopes compile and test | **Duplicate declaration** |
| Same groupId/artifactId, yet type jar versus type test-jar | Can be **two distinct artifacts** |
| Dependency in **dependencyManagement** and in **dependencies** | **Valid** when managing version then declaring usage |
| Dependency appears in two branches of **dependency:tree** | Those are **transitive** dependency paths, not yet proof of direct duplicate declarations |
| Plugin in **pluginManagement** and in **plugins** | Can be normal manage-then-use plugin pattern |

When a duplicate is detected, inspect **the exact list Maven warns about**. Do not delete a declaration just because a library name appears twice across different POMs or sections serving different roles.

## 6. Complete Example: A POM with a Duplicate Dependency Declaration

### 6.1. POM Intentionally Containing a Declaration Error

Create **pom.xml** below (valid XML, yet **intentionally containing a duplicate**):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>pom-validation-demo</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.9</version>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.13</version>
            <scope>compile</scope>
        </dependency>
    </dependencies>
</project>
~~~

Both dependency elements share the key **org.slf4j:slf4j-api:jar:(no classifier)**. They differ in version and one specifies compile scope explicitly, yet they remain duplicates. Invoke:

~~~bash
mvn -B validate
~~~

With Maven 3, the outcome can be **BUILD SUCCESS with WARNING**. Do not assume Maven consistently picked the version your team intended. When merging Git branches or upgrading dependency versions, decide which version should actually be used.

### 6.2. Proper Fix: Keep Only One Dependency

Select **one version evaluated as compatible** and keep a single declaration:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>pom-validation-demo</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.13</version>
        </dependency>
    </dependencies>
</project>
~~~

Re-run **mvn -B validate** and inspect the log. In projects with real code, also run **mvn clean verify** after changing dependencies to check compilation, unit tests, configured verification steps, and packaging.

Do not blindly keep "the last line" in a faulty POM: if two versions conflict, review source requirements and dependency policies before deciding.

## 7. dependencyManagement Does Not Create Duplicates by Itself

Example snippet placed inside **project**:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.13</version>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
    </dependency>
</dependencies>
~~~

This configuration is **valid**: inside **dependencyManagement**, the version is managed; inside **dependencies**, the module declares its actual usage. **dependencyManagement does not add dependencies to the classpath on its own**. The two positions serve different purposes, so do not delete the entry in dependencies just to "remove duplication".

The same rule applies to BOMs imported into dependencyManagement. A BOM can manage many versions, while the module selects which libraries to use via dependencies.

In a multi-module model, a parent can own shared dependencyManagement; child modules inherit version management. Mentioning a dependency in both parent and child is not enough to conclude duplicate direct declarations in one list.

## 8. Detecting Duplicate Plugin Declarations

Inside **build/plugins**, a plugin is identified by **groupId:artifactId**. Do not declare the same plugin twice to add two configuration blocks. Maven 3 may warn; Maven 4 is stricter and duplicate plugin declarations can fail the build.

Invalid example: two **plugin** tags describing Maven Compiler Plugin (snippet inside **build/plugins**):

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
~~~

The proper fix is to **merge configurations into a single plugin**:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
        <parameters>true</parameters>
    </configuration>
</plugin>
~~~

If a plugin needs multiple goals or phases, declare the plugin once and put multiple **execution** blocks inside **executions** with distinct IDs. Having a plugin appear in the parent's **pluginManagement** and in a child module's **plugins** can be completely valid usage.

A common message takes the form **build.plugins.plugin.(groupId:artifactId) must be unique**. When seeing this pattern, locate the plugin tags in the exact POM and exact list reported.

## 9. Blocking Duplicate Dependencies with Maven Enforcer

Maven Enforcer Plugin provides the **banDuplicatePomDependencyVersions** rule. The rule detects duplicate dependency declarations across the four fields **groupId, artifactId, type, classifier**; when running the **enforce** goal, the rule can fail the build. This is useful for CI so warnings are no longer ignored.

Place the following **plugin snippet** inside **build/plugins** of the POM; this is a configuration snippet, not a standalone POM file:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.3</version>
    <executions>
        <execution>
            <id>check-duplicate-pom-dependencies</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <banDuplicatePomDependencyVersions/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is **a plugin version/rule documented by Apache Maven**. When applying to a real project, pick a plugin version compatible with your Maven/JDK versions and internal policies. Then run:

~~~bash
mvn -B validate
~~~

With the faulty POM from section 6.1, Enforcer checks duplicate dependencies at the validate phase and can halt the build. With the fixed POM from section 6.2, this check should pass.

**Scope of the rule:** it detects **duplicate dependency declarations in the POM**. It does not catch every XML error, does not replace duplicate-plugin rules, and does not resolve all transitive version conflicts. If the POM is broken enough that Maven cannot parse it, Enforcer cannot run yet; fix XML/model issues first.

If you want to detect version conflicts in the dependency graph, explore Enforcer's **dependencyConvergence** rule or use **mvn dependency:tree**. That is a different problem from checking direct duplicates.

## 10. Viewing Effective POM and Active Profiles

A POM with parent, BOMs, and profiles can look very different from the effective configuration Maven uses. Maven Help Plugin provides:

~~~bash
mvn help:effective-pom -Dverbose -Doutput=effective-pom.xml
mvn help:active-profiles
~~~

- **help:effective-pom** constructs the effective model after inheritance, Super POM, version management, and profiles. Depending on Help Plugin version, **-Dverbose** adds origin annotations for elements, helping locate parent/child POMs.
- **-Doutput=effective-pom.xml** writes diagnostic output to a searchable file. This is a **generated output**, not a source POM to edit.
- **help:active-profiles** lists active profiles. If CI runs differently from a dev machine, compare **-P** flags and profile activation conditions.

A dependency can appear through multiple transitive dependency paths. To inspect the graph:

~~~bash
mvn dependency:tree
~~~

**Dependency tree** explains dependency origins/resolution. It does not prove two direct dependency tags were duplicated in a POM. Conversely, **effective POM** may have already merged inherited entries, so for direct duplicate warnings you still need to locate and fix them in the source POMs.

Do not conflate three concepts: **duplicate declaration in a POM**, **multiple paths in the dependency graph**, and **an artifact version-managed in a parent then used in a child**.

## 11. Maven 4.1+: mvnval for Dedicated POM Validation

Starting in **Apache Maven 4.1.0**, the Maven distribution includes the **mvnval** tool to validate one or more POMs without running the build lifecycle. **Maven 3 does not include this command by default**; check your Maven version before using it.

Examples:

~~~bash
# Maven 4.1.0+; validate current pom.xml
mvnval

# Raw mode: do not access repositories
mvnval --mode raw pom.xml

# Validate multiple POMs
mvnval parent/pom.xml module-a/pom.xml
~~~

**Two different modes**:

- **raw**: reads raw POM/model without accessing repositories; useful when a parent or BOM is not yet published. Does not show details that only appear after inheritance.
- **effective** (default): checks raw then resolves needed parents/BOMs to evaluate the model Maven uses; may access network or repository cache.

The tool can report multiple issues in one pass, with exit codes such as **0** (no issues), **1** (at least one error), **4** (warnings only); **2** is typically invalid command arguments. If integrating into CI, handle both errors and warnings per project policy.

**mvnval differs from mvn validate**: mvnval is a dedicated model validation tool in Maven 4.1+, whereas **mvn validate** runs a build phase and goals attached to it, such as Enforcer if configured. For Maven 3 projects, **validate + Enforcer + effective POM + build/test** is the appropriate workflow.

## 12. Common Pitfalls in Multi-Module Projects

**Parent POM differs from module POM.** Parents typically manage dependencies/plugins and have packaging **pom**. Children can inherit groupId/version; do not add redundant values just to satisfy a custom check that ignores inheritance.

**BOMs manage versions; they do not add dependencies automatically.** A library appearing in the parent's BOM and a child's dependencies is usually completely valid. Duplicate errors normally occur within **the same corresponding list** in a POM, not because one artifact is mentioned in distinct roles.

**Plugin management and plugin usage can coexist.** A plugin version-managed by the parent can appear in build/plugins to activate or add configuration. This differs from two duplicate plugin tags inside build/plugins itself.

**Profiles can change results.** A POM with profiles activated by environment variables or **-P** flags can produce different dependencies/plugins than CI. Check active profiles and effective POM before making edits.

**Multi-module models can have coordinate/project collisions.** If multiple modules share the same coordinates or a module is unintentionally declared twice, Maven can throw reactor-specific errors. Fix the module/coordinates properly; do not treat it by deleting innocent dependencies.

**Do not edit effective-pom.xml.** Every fix must go into the proper source **pom.xml**, parent POM, or team-managed configuration.

## 13. Pre-Merge and CI Verification Workflow

1. **Confirm active Maven/JDK** with **mvn --version** or Wrapper **--version**; match the versions CI expects.
2. **Run validate with full logs**; fix all XML and model errors reported before attempting advanced diagnostics.
3. **Read both WARNING and ERROR** and look for **must be unique**, **duplicate declaration**, **version is missing**, **Non-resolvable parent POM**.
4. **Find the exact declaration site**: dependencies, dependencyManagement, build/plugins, pluginManagement, or profiles. Compare by key, not merely artifact name.
5. **Remove/merge redundant declarations**, keeping versions consistent with dependencyManagement/BOMs and compatibility requirements. If caused by a Git merge, review the intent of both changes.
6. **Enable automated enforcement** with Enforcer when direct duplicates should be blocked. With Maven 4.1+, **mvnval** can be added in the appropriate mode.
7. **Re-run validate** to confirm the relevant warnings disappeared and validation rules pass.
8. **Inspect effective POM and dependency graph** if parents/profiles/BOMs or multiple modules exist.
9. **Run actual tests/builds**, such as **mvn clean verify**, since a POM passing validate can still fail compilation, tests, or later-phase plugins.

In CI, run the validate phase early, followed by verify; there is no need to force external tools beyond Maven if Maven's built-in checks and plugins suffice. If the repository uses the Maven Wrapper, keep Wrapper commands consistent between local machines and CI.

## 14. Misconceptions and Quick Remedies

| Misconception | Correct Understanding |
| --- | --- |
| "Valid XML means valid POM." | XML is only one layer; Maven also enforces model rules and declaration validity. |
| "mvn validate passing means zero warnings." | Maven 3 can succeed while still warning about duplicate dependencies/plugins. |
| "Different version means different dependency." | The duplicate key **excludes version**. |
| "Test and compile scopes for the same library require two declarations." | Different scopes **do not** avoid duplication when groupId/artifactId/type/classifier match. |
| "dependencyManagement and dependencies referencing the same artifact is an error." | Both sections cooperate to manage and use the dependency. |
| "Each plugin execution needs its own plugin tag." | One plugin inside build/plugins can contain multiple executions. |
| "mvn dependency:tree listing a library twice means the POM declared it twice." | Dependency graphs have multiple transitive paths; inspect the source tags. |
| "Enforcer fixes duplicates automatically." | Enforcer detects and blocks per rule; you still fix the source POM. |
| "A POM passing Maven 3 definitely passes Maven 4." | Maven 4 is stricter with several configuration warnings; test against the target version. |

## 15. Practice Exercises

1. Create a new directory with the **faulty pom.xml** from section 6.1. Run **mvn -B validate**, record the warning, and identify the duplicate dependency key.
2. Replace it with the **fixed POM** from section 6.2. Run validate again and verify the duplicate warning is gone.
3. Add the **maven-enforcer-plugin** configuration from section 9 into **build/plugins** of the faulty POM, then run validate. Observe the rule halting the build on duplicate dependencies.
4. Merge the two plugin declarations from section 8 into a single plugin; verify the POM no longer emits duplicate plugin warnings.
5. If Maven 4.1+ is available in your environment, try **mvnval --mode raw pom.xml** and compare with **mvn validate**; remember the two commands check different scopes.

The objective is to **accurately identify the error category, fix it in the responsible location, preserve intended dependency semantics, and prevent regressions in CI**. Valid POMs free of duplicate declarations make build outcomes predictable and Maven upgrades safer.

### Official References

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Maven Enforcer — banDuplicatePomDependencyVersions](https://maven.apache.org/enforcer/enforcer-rules/banDuplicatePomDependencyVersions.html)
- [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [Apache Maven — Maven POM Validation Tool (mvnval)](https://maven.apache.org/tools/mvnval.html)
