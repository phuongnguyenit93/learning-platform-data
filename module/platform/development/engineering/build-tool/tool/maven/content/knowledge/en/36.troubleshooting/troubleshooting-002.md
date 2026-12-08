# Malformed POM, modelVersion, and Invalid Model Errors in Maven

## 1. Why Does Maven Fail Before Compiling a Single Line of Java?

`pom.xml` is the **Project Object Model (POM)**: an XML document describing project identity, parent, dependencies, repositories, plugins, packaging, profiles, and build rules. Maven must **read and build the project model** before it can execute most lifecycle goals. Therefore, a POM error can stop `mvn test`, `mvn package`, or `mvn validate` **before reaching the Compiler Plugin or Surefire**.

Messages such as `Non-parseable POM`, `Malformed POM`, `Unrecognised tag`, `Missing 'modelVersion'`, `The project ... has 1 error`, and `Non-resolvable parent POM` are often grouped together as a “broken POM”. However, their **causes and fixes differ**:

1. **Invalid XML**: the XML parser cannot construct an XML tree due to a missing closing tag, an unescaped `&` character, or invalid quotes.
2. **Valid XML but invalid Maven structure**: a tag exists but is placed in the **wrong location** or does not belong to the Maven POM model.
3. **Missing/invalid required model information**: `modelVersion`, GAV, parent coordinates, packaging, or invalid dependency version.
4. **Unable to build the effective model**: unresolved parent POM/BOM, missing property, or profile/repository configuration issues.
5. **Valid model but plugin/lifecycle failure**: dependency download, Java compilation, plugin configuration, or test failure; you should not misclassify every `BUILD FAILURE` as a malformed POM.

**Diagnostic goal:** identify which layer the error belongs to, fix the exact reported location, and rerun a controlled Maven verification. **Do not delete caches, change `modelVersion`, or use skip flags to “turn the build green” without knowing the root cause.**

### Expected Learning Outcomes

- Explain why `modelVersion` is **not** the Maven binary version, Java version, or artifact version.
- Distinguish XML well-formedness, Maven raw model validation, and effective model resolution.
- Recognize structurally misplaced `<dependency>`, `<plugin>`, `<parent>`, `<modules>`, and `<profiles>` elements.
- Read Maven error messages containing file path, line, column, tag, and error list instead of guessing.
- Use `mvn validate`, `help:effective-pom`, an XML parser, and `mvnval` in the appropriate situations.
- Practice on a **Java 17 + Maven + JUnit Jupiter** project with a valid POM, then intentionally introduce and fix POM errors in a **safe copy**.

## 2. Maven's POM Processing Pipeline: Know Which Layer Is Broken

Below is a simplified mental model of how Maven goes from an XML file to an artifact:

~~~text
Select pom.xml (working directory or -f)
             |
             v
Read bytes / check encoding / XML well-formedness
             |
             v
Read Maven raw model (modelVersion, nodes, GAV...)
             |
             v
Validate raw model / POM rules
             |
             v
Resolve parent POM, imported BOM, profiles/properties
             |
             v
Build and validate effective model
             |
             v
Resolve plugins/dependencies as required by goals
             |
             v
Execute lifecycle: validate -> compile -> test -> package -> verify
~~~

Some steps may differ in order or detail between Maven 3 and Maven 4, but this root-cause classification diagram remains useful.

**If the XML cannot be parsed**, `mvn help:effective-pom` cannot build an effective POM either. **If the parent POM cannot be resolved**, that does not prove the child's XML is invalid. **If a Surefire test fails**, the project model may already be completely valid.

### Error Type Matrix

| Commonly seen message | Layer | First check |
| --- | --- | --- |
| `Non-parseable POM` / XML parser error | XML syntax, encoding | Reported line/column, XML parser |
| `Malformed POM` / `Unrecognised tag` | Maven model structure | Where is the tag in the POM tree? |
| `Missing 'modelVersion'` / unsupported model version | POM schema/model identity | Value and position of `modelVersion` |
| `Missing 'artifactId'` / invalid coordinates | Raw/effective model | GAV and parent inheritance |
| `Non-resolvable parent POM` | Inheritance/resolution | Parent GAV, `relativePath`, repositories |
| `Non-resolvable import POM` | BOM import/resolution | Imported BOM GAV, `type=pom`, `scope=import` |
| Duplicate dependency/plugin warning/error | Model validation | Merge duplicate declarations, check Maven version |
| Unknown packaging | Lifecycle mapping | `<packaging>` value and extensions if any |
| Plugin configuration/goal error | Plugin execution | Plugin docs, effective POM, goal log |

**Do not rely solely on the word “POM” in an error line.** Read the **first error group and original location**, because Maven may list dozens of cascading errors after a single missing XML closing tag.

## 3. What Exactly Is `modelVersion` the Version Of?

In a standard Maven 3 POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.maven</groupId>
    <artifactId>minimal-demo</artifactId>
    <version>1.0.0</version>
</project>
~~~

The example above contains **four different version concepts**:

| Attribute | Example | Role |
| --- | --- | --- |
| POM **`modelVersion`** | `4.0.0` | Version of the **POM document structure** supported by Maven |
| Maven executable | Maven `3.9.x`, `3.10.x`, or `4.x` | Version of the running `mvn` program |
| Project **`version`** | `1.0.0` | Artifact version in GAV |
| Java language/API target | `maven.compiler.release=17` | Java version targeted by source/output |

**Do not change** `<modelVersion>4.0.0</modelVersion>` to `3.9.9`, `17`, or `1.0.0` to match the Maven, Java, or project version in use.

### Maven 3 vs. Maven 4

- **Maven 3:** the supported POM model is **`4.0.0`**. Use namespace `http://maven.apache.org/POM/4.0.0`.
- **Maven 4:** still supports POM model **`4.0.0`** for compatibility with Maven 3 projects. In addition, Maven 4 introduces **model `4.1.0`** with namespace `http://maven.apache.org/POM/4.1.0`, used for the **build POM** when new features are actually needed.
- Maven 4 distinguishes between **build POM** and **consumer POM**; do not assume converting every POM to `4.1.0` is a mandatory upgrade requirement.
- A repository that needs to run on Maven 3 should **keep model `4.0.0`**, unless there is a planned tooling migration and compatibility checks.

Official POM 4.0.0 documentation uses `modelVersion=4.0.0`. Maven 4 documentation additionally describes model 4.1.0. **Do not write `modelVersion=4.1.0` in examples intended to run on Maven 3**.

### Is `xsi:schemaLocation` the Maven Version?

No. `xsi:schemaLocation` declares a pair of **namespace URI** and **XSD location** so IDEs/XML validators understand the structure. Reference:

~~~xml
xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd"
~~~

It **does not install or upgrade Maven**. Nor does Maven simply depend on downloading the XSD from the internet before reading every POM; Maven has its own model reader/validator. An XSD editor reporting OK **does not prove** that parent/BOMs resolve or that plugin configurations are valid.

## 4. Minimal POM and Required Fields

A standalone Maven 3 project needs the structure:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.maven</groupId>
    <artifactId>simple-project</artifactId>
    <version>1.0.0</version>
</project>
~~~

The artifact identifier is:

~~~text
vn.example.maven:simple-project:1.0.0
~~~

Maven uses **groupId:artifactId:version**, commonly called **GAV**, to identify an artifact. If `<packaging>` is omitted, a typical POM 4.0.0 project defaults to **`jar`**.

**Important exception:** a child POM with a valid `<parent>` can **inherit `groupId` and `version`** from the parent. However, the child's own `artifactId` still needs to be declared. Do not report “missing groupId” just because it is not directly in the child POM if parent inheritance is valid.

Child example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example.maven</groupId>
        <artifactId>company-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>child-app</artifactId>
</project>
~~~

The snippet above is **an illustrative structure only**, not a standalone buildable project without the parent at that path or a configured repository. `<parent>` has its **own** GAV elements; it is not synonymous with an aggregator's `<modules>`.

## 5. `Non-parseable POM`: XML Is Not Well-Formed

This is the lowest-level error. Maven cannot even read a project model because the XML parser fails to build a document tree.

### 5.1. Missing closing tag

**Wrong — intentionally broken XML snippet:**

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.maven</groupId>
    <artifactId>broken-demo</artifactId>
    <version>1.0.0</version>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>lib</artifactId>
            <version>1.2.0</version>
        </dependency>
</project>
~~~

`<dependencies>` is unclosed. The parser may report that `</project>` appeared while still expecting `</dependencies>`. **The reported error position may be near the end of the file**, even though the cause is an unclosed opening tag many lines earlier.

**Fix:** add `</dependencies>` before `</project>`.

### 5.2. Unescaped `&`

**Wrong:**

~~~xml
<name>Research & Development</name>
~~~

The `&` character in XML starts an entity. Because there is no valid entity, the parser may report an error like `The entity name must immediately follow the '&' in the entity reference`.

**Correct:**

~~~xml
<name>Research &amp; Development</name>
~~~

Characters to watch out for:
- `&` in text/attributes → `&amp;`.
- `<` in text → `&lt;`.
- `>` can usually appear in text, though `&gt;` clarifies intent; the sequence `]]>` must not appear literally in character data.
- Quotes in **attributes** must be escaped appropriately for the enclosing quote style.

Do not blindly replace every `&` with `&amp;` if it is **already** `&amp;` or a valid entity, as that will double-escape it.

### 5.3. Quote and nesting errors

**Wrong — unquoted attribute:**

~~~xml
<project xmlns=http://maven.apache.org/POM/4.0.0>
~~~

**Correct:**

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
~~~

**Wrong — closed in the wrong order:**

~~~xml
<dependencies>
    <dependency>
    </dependencies>
</dependency>
~~~

**Correct:**

~~~xml
<dependencies>
    <dependency>
    </dependency>
</dependencies>
~~~

This is an XML error, not a Java compiler error. Running `javac` or adjusting dependency versions will not fix improperly nested XML tags.

### 5.4. Encoding, copy/paste, and control characters

A POM declaring:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
~~~

should be saved as **actual UTF-8**. If the file bytes belong to a different charset, the parser may report malformed input or invalid characters. Some control characters are forbidden in XML 1.0 even if an editor displays the file.

**Do not “fix encoding” by stripping all diacritics, converting the entire file to ASCII, or forcing UTF-8 with lossy byte options**. Check the actual encoding, resave with a reliable editor, and inspect the Git diff to avoid losing content.

## 6. `Malformed POM`: Valid XML but Wrong Maven Structure

A standard XML parser can read this snippet:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.maven</groupId>
    <artifactId>bad-shape</artifactId>
    <version>1.0.0</version>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>some-lib</artifactId>
        <version>2.0.0</version>
    </dependency>
</project>
~~~

However, `<dependency>` is an **invalid element at the root level**. The Maven POM model requires direct dependencies to sit inside `<dependencies>`:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>some-lib</artifactId>
        <version>2.0.0</version>
    </dependency>
</dependencies>
~~~

If a Maven version detects an unexpected tag, the message may contain **`Malformed POM`**, **`Unrecognised tag: 'dependency'`**, or a similar description with line/column. Exact wording and column numbers are not guaranteed across all versions.

**Fix rule:** check against the **Maven POM Reference hierarchy**, not just whether the XML has matching closing tags.

### 6.1. `dependencies` and `dependencyManagement` are different

Declaring an actual dependency:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Managing a version without **adding the dependency to the classpath yet**:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

`dependencyManagement` contains a `<dependencies>` layer inside it. Writing `<dependencyManagement><dependency>...</dependency></dependencyManagement>` may still be well-formed XML, but it is **not valid in the Maven model**.

`dependencyManagement` does not automatically make Surefire run JUnit or add a classpath dependency, because the project must declare the corresponding **actual dependency** if it wants to use it.

## 7. `plugins`, `pluginManagement`, and `executions` Must Be Placed Correctly

A plugin used in the build typically goes under:

~~~xml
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
~~~

A plugin version managed for the project/descendants can go inside:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

**Do not place `<plugin>` directly under `<project>` or place `<plugins>` directly under `<dependencies>`.** Those are structural errors. However, **placing a plugin in the right spot with a misspelled internal configuration parameter** might only be caught when the plugin goal runs: not every plugin parameter mistake is caught by Maven's core validator.

### 7.1. `executions` must contain `execution`

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
            <executions>
                <execution>
                    <id>custom-tests</id>
                    <phase>test</phase>
                    <goals>
                        <goal>test</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

This snippet only illustrates the `executions` structure; you **do not need** to declare this execution in the demo project because Surefire is already bound by the default lifecycle for `jar` packaging. Adding an arbitrary execution can cause tests to run multiple times.

If a plugin goal does not exist, that may be a **plugin resolution/execution error** rather than malformed XML. Do not change `modelVersion` to fix it.

## 8. Missing, Wrong-Value, or Misplaced `modelVersion`

### 8.1. Omitting `modelVersion` altogether

**Wrong — missing required element:**

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <groupId>vn.example.maven</groupId>
    <artifactId>missing-model</artifactId>
    <version>1.0.0</version>
</project>
~~~

In Maven 3, the `<modelVersion>` element is required by POM model 4.0.0. Maven can report it missing **before running the lifecycle**.

**Fix:** add at root level:

~~~xml
<modelVersion>4.0.0</modelVersion>
~~~

### 8.2. Confusing it with the Maven executable

**Wrong:**

~~~xml
<modelVersion>3.9.9</modelVersion>
~~~

The Maven executable version **must not be entered** into `<modelVersion>`. To check which Maven is running:

~~~bash
mvn --version
~~~

### 8.3. Confusing it with the Java version

**Wrong:**

~~~xml
<modelVersion>17</modelVersion>
~~~

The Java target belongs in a property or Compiler Plugin configuration, for example:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

**`project.version=1.0.0`** is the artifact version; **`modelVersion=4.0.0`** is the POM schema; **`maven.compiler.release=17`** is the Java language/API target; **`mvn --version`** prints the Maven program version.

### 8.4. Maven 4 model 4.1.0

A Maven 4 build POM can use:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0 https://maven.apache.org/xsd/maven-4.1.0.xsd">
    <modelVersion>4.1.0</modelVersion>
    <groupId>vn.example.maven</groupId>
    <artifactId>maven4-only-demo</artifactId>
    <version>1.0.0</version>
</project>
~~~

This is an **illustrative snippet for Maven 4**, **not part of the runnable Maven 3 project in the hands-on section**. Do not use this configuration when CI runs Maven 3.

Maven 4 still supports model 4.0.0, so **do not automatically upgrade every POM to 4.1.0 to fix an XML/parent error**.

## 9. Wrong Namespace, schemaLocation, and Case Sensitivity

Maven tags are **case-sensitive**. `<modelVersion>` is not `<ModelVersion>`, and `<artifactId>` is not `<artifactID>`.

Wrong tag-name example:

~~~xml
<ModelVersion>4.0.0</ModelVersion>
~~~

Even if the XML is well-formed, Maven may report an unrecognised tag or missing modelVersion depending on the parser/model reader. **Fix the element name**, not Java code.

The standard POM 4.0.0 namespace is:

~~~text
http://maven.apache.org/POM/4.0.0
~~~

Reference XSD:

~~~text
https://maven.apache.org/xsd/maven-4.0.0.xsd
~~~

When copying from the web, do not blindly change `http://maven.apache.org/POM/...` to `https://...` because **the namespace URI is an XML identifier**, not simply a download link. `xsi:schemaLocation` has **two halves**: the namespace and the XSD location; omitting one half can cause IDE/XSD validators to error.

**Do not diagnose the entire Maven model using only an XSD editor.** Maven core also validates semantics, inheritance, profiles, repositories, and plugins—things XSD cannot resolve on its own.

## 10. Project Coordinates and `packaging` Also Have Model Errors

A root POM missing `<artifactId>` lacks a complete artifact identity. A standalone POM missing `<groupId>` or `<version>` also lacks complete GAV, unless validly inherited from a parent.

**Wrong — root project without artifactId:**

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.maven</groupId>
    <version>1.0.0</version>
</project>
~~~

**Correct:** add `<artifactId>...</artifactId>` with the value per the project contract.

### `packaging` is not an arbitrary name

Common core packaging types include `jar`, `war`, `pom`, `maven-plugin`, and a few others. An aggregator/parent POM project with `<modules>` generally needs `<packaging>pom</packaging>`.

**Wrong in a typical aggregator:**

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.maven</groupId>
    <artifactId>root-aggregator</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <modules>
        <module>api</module>
        <module>service</module>
    </modules>
</project>
~~~

**Fix:** when the root is genuinely an aggregator, change `<packaging>` to `pom`, and check module paths and child POMs. Do not change a product project's packaging to `pom` just to silence an error, as that changes the artifact type and lifecycle bindings.

Plugins or extensions can provide custom packaging types. If Maven reports unknown packaging, inspect the plugin/extension defining the lifecycle mapping; do not assume every value outside `jar/war/pom` is invalid.

## 11. `Non-resolvable parent POM` Does Not Mean Malformed XML

A child POM with valid XML may declare a parent:

~~~xml
<parent>
    <groupId>vn.example.maven</groupId>
    <artifactId>company-parent</artifactId>
    <version>2.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

But:
- The file `../pom.xml` does not exist.
- The file exists, but the parent's GAV does not match.
- The parent is not yet in the local/remote repository.
- The repository/mirror/settings cannot be accessed.
- The parent version has a typo.
- The existing parent lacks `<packaging>pom</packaging>` as required for a parent.

Maven may report **`Non-resolvable parent POM`** or **`'parent.relativePath' points at wrong local POM`**.

**Diagnostic model:**

1. Read the **GAV inside `<parent>`** of the child; do not guess from folder names.
2. Interpret `relativePath` from the **child `pom.xml` location**, not from the shell cwd.
3. Inspect the local parent file if declared.
4. If using a repository, verify whether the parent artifact has been published/resolved.
5. Check `settings.xml`/mirrors and network/permission errors if any.
6. Run from the **reactor root** when the project has a proper multi-module layout.
7. Do not change `<modelVersion>` to “cure” an un-downloadable parent.

### Empty `relativePath` has a specific meaning

In Maven 3, `<relativePath/>` skips looking for the parent via a relative filesystem path and allows resolution from local/remote repositories; Maven 4 has additional mechanisms for identifying projects in a build. Only use `<relativePath/>` when the parent is **genuinely managed from a repository** by project design, not as a trick to hide a broken parent POM.

**Do not delete the entire `.m2` directory** to guess at a parent error: that can wipe valid caches and increase network traffic. Check GAV/URL/credentials first; if needed, test with a separate local repository in a sandbox.

## 12. Wrong BOM Import Also Differs from XML Syntax Errors

Common BOM import in Maven 3:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.platform</groupId>
            <artifactId>company-bom</artifactId>
            <version>3.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

A BOM import requires the correct **groupId, artifactId, version, type `pom`, and scope `import`** inside dependencyManagement. If the BOM has not been published or a mirror/network error occurs, Maven may report **`Non-resolvable import POM`**. If `<dependency>` is placed at the wrong nesting level, Maven may instead report **Malformed POM/Unrecognised tag**.

**Do not assume a BOM import becomes an application dependency**: `dependencyManagement` is a version management rule; actual dependencies must be declared separately.

If `dependencies.dependency.version is missing` occurs, first check whether that dependency is managed by a parent/imported BOM, whether the BOM resolved successfully, and what the actual version policy is.

## 13. Duplicate Dependency/Plugin Declarations: Warnings and Stricter Model Validation

Example of **duplicate dependency declarations with the same groupId/artifactId/type/classifier**:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.0</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

**This is an intentionally wrong POM snippet**, not a complete project. Maven may warn or fail model validation depending on context and version. The right fix is to **keep only one declaration with the approved version**, or manage versions centrally in dependencyManagement.

Similarly, **repeated `<plugin>` declarations** within the same `<build><plugins>` cause model ambiguity; merge configurations/executions according to project policy.

**Especially in Maven 3.10.0:** Apache Maven release notes document **stricter POM validation**: many issues that were previously only WARNINGs in the 3.9 branch were promoted to FAILURE for the project model (including duplicate plugins, invalid version/repository IDs). Do not assume every duplicate dependency is handled identically in every context; read the exact message and running Maven version.

Release notes mention a mechanism to temporarily disable stricter validation, but **do not treat it as a long-term solution**: an invalid POM can still break CI/Maven 4 or consumers. Prioritize fixing duplicate declarations and invalid versions.

## 14. Errors Inside `profiles` or `pluginManagement`

Profiles can add dependencies, plugins, repositories, and properties when active:

~~~xml
<profiles>
    <profile>
        <id>ci</id>
        <properties>
            <build.mode>ci</build.mode>
        </properties>
    </profile>
</profiles>
~~~

This snippet is a valid fragment if placed **directly under `<project>`**, not inside `<build><plugins>`.

A well-formed XML structure where `<profile>` is placed at the wrong level can be reported by Maven as malformed. A valid profile activated by `-Pci` can make the **effective model** differ from a local build; check active profiles before concluding an error does not reproduce.

Verify:

~~~bash
mvn -B -ntp help:active-profiles
mvn -B -ntp help:effective-pom -Doutput=target/effective-pom.xml
~~~

These goals **only run once Maven can read the POM and resolve the model sufficiently**; if raw XML is malformed, they cannot help generate an effective POM.

### `pluginManagement` differs from `<plugins>`

- `<pluginManagement>` manages default plugin versions/configurations for places where the plugin is used/inherited.
- `<plugins>` is the list of plugins included in the build model.
- Listing a plugin in `<pluginManagement>` does not mean every arbitrary goal of that plugin is bound to the lifecycle.

Therefore, if the POM parses but a goal does not run, check **execution binding** before blaming a malformed POM.

## 15. The POM Error Is Not Always in the `pom.xml` You Just Opened

Maven may read the **root POM, parent POM, child POM, imported BOM, or POMs from a repository**. With multi-module projects:

~~~text
platform/
├── pom.xml              aggregator + parent
├── api/pom.xml          child
└── service/pom.xml      child
~~~

An error in `service/pom.xml` can appear when running Maven from root. Read the **exact file path in the message**; do not blindly edit the root POM.

If Maven is run from the wrong working directory, Maven may report **no POM found** in the current folder; this is not a malformed project POM.

Specify the POM explicitly when needed:

~~~bash
mvn -B -ntp -f pom.xml validate
~~~

Or at the aggregator root:

~~~bash
mvn -B -ntp -f platform/pom.xml validate
~~~

**The example path `platform/pom.xml` is only valid when the shell is in the parent directory of `platform`**. In practice, use `-f` with an actual permitted path, rather than randomly changing the current directory to diagnose.

For parent GAV mismatches against the actual parent POM, inspect `<parent>`/`relativePath` first. For missing module paths, check `<modules>` and the filesystem/checkout; do not create empty directories just to pass validation.

## 16. Safe Diagnostic Workflow: Starting from the First Error

### Step 1 — identify Maven runtime and POM

~~~bash
mvn --version
mvn -B -ntp -f pom.xml validate
~~~

**Note:** `mvn validate` is a Maven lifecycle phase. Maven must build the project model and may execute **plugins bound to validate**. It is **not** a pure XML parser or a command guaranteed to have no side effects. On POMs from untrusted sources, run in a low-privilege sandbox without release credentials.

### Step 2 — capture file, line/column, and root cause

A typical Maven message includes a file path and line/column region. How to read:

~~~text
[ERROR] Non-parseable POM .../pom.xml:
... expected START_TAG or END_TAG ...
@ line 28, column 5
~~~

This is an **illustrative log structure**, not fixed output across all parsers/versions. You should:
- Read the first error, file path, line, and column.
- Inspect roughly 5–10 lines **before and after** that position.
- Check XML closing tags, quotes, `&`, and namespace.
- If the error is at `</project>`, look for an unclosed tag above.
- Fix **one root error group**, then rerun the parser/validate in a sandbox.

### Step 3 — independently check XML well-formedness

If `xmllint` is available:

~~~bash
xmllint --noout pom.xml
~~~

This checks **XML syntax**; it does not prove the Maven model is correct or that parent/BOMs resolve. You can also use an IDE XML validator with the 4.0.0 schema for additional structural checks.

**Windows PowerShell 5.1** — check XML (without running Maven):

~~~powershell
[xml]$pom = Get-Content -LiteralPath .\pom.xml -Raw -Encoding UTF8
$pom.DocumentElement.LocalName
~~~

For a well-formed POM with root `<project>`, the last line prints:

~~~text
project
~~~

This parser **does not understand Maven POM semantics**. If the file is not well-formed, casting to `[xml]` throws an exception. `Get-Content -Encoding UTF8` is only appropriate when the POM bytes are actually UTF-8; do not use it to overwrite unchecked file encodings.

### Step 4 — if XML is valid, check the Maven model

~~~bash
mvn -B -ntp -f pom.xml validate
~~~

Now focus on:
- `modelVersion` and namespace.
- Misplaced elements (`dependency`, `plugin`, `executions`, `profiles`).
- Required/inherited GAV versions.
- Parent/BOM import coordinates.
- Duplicate dependency/plugin declarations.
- Packaging and module paths.

### Step 5 — once the model is valid enough, inspect effective POM

~~~bash
mvn -B -ntp -f pom.xml help:effective-pom -Doutput=target/effective-pom.xml
~~~

The effective POM shows the configuration **after inheritance, property interpolation, profile activation, and defaults**. If parent/BOM resolution fails, this command can also fail; fix resolution first.

### Step 6 — compare with Git diff/CI

~~~bash
git status --short
git diff --check -- pom.xml
git diff -- pom.xml
~~~

`git diff --check` helps catch certain whitespace issues; **it does not validate XML or the Maven model**. If the POM broke after a merge, compare commit SHAs and CI logs to see which change actually introduced the error.

Do not run `git reset --hard` or `git clean -fdx` on a shared workspace to erase a POM error; that can discard other changes. Use a separate checkout when reproducing.

## 17. Maven 4.1: `mvnval` to Distinguish Raw and Effective Validation

According to current Maven documentation, **`mvnval` is the POM Validation Tool distributed with Maven 4.1.0**. If your machine actually has a supported Maven version, it offers two useful modes.

### Raw mode: no repository access

~~~bash
mvnval --mode raw pom.xml
~~~

Raw mode reads and validates the raw POM **without downloading parents/BOMs from repositories**. Useful when a parent is not yet published, the machine is offline, or you want to catch multiple syntax/model errors across many POMs.

### Effective mode: requires resolution

~~~bash
mvnval --mode effective pom.xml
~~~

Effective mode checks raw validity and resolves parents/BOMs to evaluate the full model, which may use the network/local cache.

### Multiple POMs and JSON output

~~~bash
mvnval --mode raw parent/pom.xml api/pom.xml service/pom.xml
mvnval --mode raw --format json pom.xml
~~~

This is a **Maven 4.1+ tool**; do not assume `mvnval` exists in Maven 3.9 or 3.10. If the CLI reports `command not found`, check your Maven installation first; **do not change modelVersion to 4.1.0 just to get the command**.

`mvnval` documentation distinguishes exit codes: **0 for no errors/warnings, 1 for errors, 4 for warnings only**, along with codes for usage/interruption. In CI, choose a warning policy suited to your context; do not ignore exit code 4 without knowing it means warnings-only.

**`mvnval --mode raw` does not prove dependencies can be downloaded or Java code compiles**. It only verifies the raw model layer it checks.

## 18. Runnable Java 17 Project to Practice and Reproduce Errors

Create a single-module project:

~~~text
pom-diagnostics-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/maven/PomDiagnostics.java
    └── test/java/vn/example/maven/PomDiagnosticsTest.java
~~~

**Requirements:** JDK 17+, Maven 3.9+ (or Maven 3.10+ with modelVersion 4.0.0), permitted repository for Maven plugins and JUnit Jupiter. The demo **does not require a database, Docker, remote SCM, or deploy repository**.

Goals:
1. A valid POM so `mvn validate` and `mvn clean verify` run.
2. Java application producing a JAR with `Main-Class`.
3. JUnit Jupiter test run via Maven Surefire.
4. After the baseline PASSES, introduce isolated XML/model errors in a **copy of the POM**, observe the errors, fix them, and re-verify.

### 18.1. `pom.xml` — complete valid version

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.maven</groupId>
    <artifactId>pom-diagnostics-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>POM Diagnostics Demo</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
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
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.maven.PomDiagnostics</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Structural checks:**
- Root `<project>` has the correct 4.0.0 namespace and `<modelVersion>4.0.0</modelVersion>`.
- Complete GAV `vn.example.maven:pom-diagnostics-demo:1.0.0`.
- Valid `jar` packaging with Main-Class configured via Jar Plugin.
- `<dependencies>` contains one JUnit Jupiter dependency with scope `test`.
- Maven plugins are under `<build><plugins><plugin>...`.
- Compiler Plugin `release=17` uses a supported JDK.
- Surefire runs JUnit tests; `failIfNoTests=true` avoids an empty suite.
- No `distributionManagement`; this lesson does not run `mvn deploy`.

Pinned versions serve as an **example baseline**, not a claim of being the latest; in production, select versions according to parent/toolchain/repository policy.

### 18.2. `src/main/java/vn/example/maven/PomDiagnostics.java`

~~~java
package vn.example.maven;

public final class PomDiagnostics {
    private PomDiagnostics() {
    }

    public static String message() {
        return "POM MODEL: OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 18.3. `src/test/java/vn/example/maven/PomDiagnosticsTest.java`

~~~java
package vn.example.maven;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PomDiagnosticsTest {
    @Test
    void messageIsStable() {
        assertEquals("POM MODEL: OK", PomDiagnostics.message());
    }
}
~~~

This short test verifies that the test phase actually executes. **Maven model errors occur before this test is compiled or executed**; that is a key classification signal.

## 19. Run the Baseline: Three Steps and Exact Stdout

From the project directory, after creating the three files accurately:

~~~bash
mvn --version
mvn -B -ntp -f pom.xml validate
mvn -B -ntp -f pom.xml clean verify
java -jar target/pom-diagnostics-demo-1.0.0.jar
~~~

**Exact output of the final `java -jar` command alone**:

~~~text
POM MODEL: OK
~~~

Explanation:
- `validate` confirms Maven built the model sufficiently to run the phase and any checks bound to validate (the demo has no Enforcer execution at validate).
- `clean verify` compiles Java 17, compiles tests, Surefire runs **1 JUnit test method**, then packages the JAR.
- `java -jar` executes the final artifact via Main-Class.
- No `install`, no `deploy`, no remote upload.

Maven console output varies with plugin versions and cache state, so **do not treat one machine's transcript as fixed stdout for everyone**.

Expected files:

~~~text
target/classes/vn/example/maven/PomDiagnostics.class
target/test-classes/vn/example/maven/PomDiagnosticsTest.class
target/surefire-reports/...
target/pom-diagnostics-demo-1.0.0.jar
~~~

If you only run `mvn validate`, the `target` JAR is **not created yet**. If a JAR from an earlier run remains, do not treat it as proof that validate packaged the project.

## 20. Hands-on Fault 1 — XML Unescaped Ampersand

In a **copy of the POM used for the exercise**, edit:

~~~xml
<name>POM & XML Diagnostics</name>
~~~

This is **invalid XML**, because `&` is unescaped. Run:

~~~bash
mvn -B -ntp -f pom.xml validate
~~~

Maven will **fail to parse the XML**, and thus will not reach test/compile. Error text may include `Non-parseable POM`, an entity/reference message, and the corresponding line/column.

Fix:

~~~xml
<name>POM &amp; XML Diagnostics</name>
~~~

Then rerun `mvn validate`, followed by `mvn clean verify`. **No Java source or dependency version changes are needed.**

## 21. Hands-on Fault 2 — Placing `<dependency>` at the Wrong Level

To create an intentional structural error, place this fragment **directly under `<project>`** instead of inside `<dependencies>`:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
</dependency>
~~~

The XML parser can still read it, but Maven model 4.0.0 **does not allow `<dependency>` directly under `<project>`**. Maven may report `Malformed POM`/`Unrecognised tag`.

Fix by placing the dependency inside `<dependencies>`:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Do not add a duplicate if the dependency already exists; **restore only the single original declaration**. Creating two declarations with the same GAV triggers a different model error and makes the experiment harder to read.

## 22. Hands-on Fault 3 — `modelVersion` and Namespace

**Experiment A:** delete `<modelVersion>4.0.0</modelVersion>` in the POM copy, run `mvn validate`, and note the message about the missing model version.

**Experiment B:** set:

~~~xml
<modelVersion>17</modelVersion>
~~~

Explain why the number 17 only belongs in:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

**Experiment C:** assuming your environment has Maven 4, convert a test POM to model 4.1.0 to observe the differences. **Do not use that 4.1.0 file as the main Maven 3 project**, and do not assume a model upgrade fixes syntax errors.

After each experiment, restore `<modelVersion>4.0.0</modelVersion>` at the root level and keep the 4.0.0 namespace. Change **only one factor at a time**, read the first-line error, and re-verify.

## 23. Hands-on Fault 4 — Unresolved Child Parent

In a **separate sandbox multi-module project**, write the child fragment:

~~~xml
<parent>
    <groupId>vn.example.maven</groupId>
    <artifactId>unknown-parent</artifactId>
    <version>99.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

This is an **illustrative fragment**; do not insert it into the runnable single-module POM in section 18 when you only want to test `modelVersion`. If the parent does not exist or the path points to a POM with a different GAV, Maven may report `Non-resolvable parent POM`/wrong `relativePath`.

Lessons:
- Parent GAV must match the actual parent POM.
- `relativePath` is resolved relative to the child POM.
- A repository may need the parent published if built standalone.
- `help:effective-pom` can also fail if model inheritance is unresolved.
- **XML can be completely valid in this situation**.

Do not fake a parent artifact in `.m2` to hide the error; fix the GAV/path properly or build from root as designed.

## 24. Hands-on Fault 5 — Duplicate Plugin/Dependency

In a POM copy, add **two `<plugin>` blocks with the same groupId/artifactId** inside `<build><plugins>`. Observe your running Maven version: in newer releases, validation may be stricter; do not expect identical logs across Maven 3.9, 3.10, and 4.

Safe actions:
1. Merge duplicate plugins into **one plugin declaration**.
2. Merge executions/configurations properly according to your goal.
3. If two dependencies share coordinates with different versions, choose **one approved version**, or manage the version in dependencyManagement.
4. Do not disable model validation in CI just to keep a conflicting POM.

Even with the same test suite, different plugin versions can produce different behavior. That is why you should record the Maven runtime in bug reports.

## 25. Differences Between Structural Errors, Resolution Errors, and Plugin Failures

| Symptom | Depth Maven reached | Initial conclusion |
| --- | --- | --- |
| XML parser reports `The entity name...` | XML tree not yet built | Fix `&`, quotes, or XML syntax |
| `Unrecognised tag 'dependency'` | XML elements seen | Fix nesting per Maven POM schema |
| `Missing 'modelVersion'` | Raw model missing required field | Fix modelVersion/model version |
| `Non-resolvable parent POM` | Reached inheritance/resolution | Fix parent GAV/path/repository |
| `Non-resolvable import POM` | Reached dependencyManagement BOM resolution | Fix BOM GAV/import/repository |
| `Failed to execute goal compiler:compile` | Model valid enough to execute goal | Check Java/JDK/compiler config |
| `There are test failures` | Tests ran | Check Surefire report, do not edit modelVersion |
| `Plugin prefix not found` | Plugin goal resolution | Check goal spelling/plugin groups/repositories |

**Do not fix a downstream error by changing an unrelated upstream field.** For example, Java `cannot find symbol` does not by itself prove `pom.xml` is malformed, even if classpath configuration in the POM may be involved.

## 26. CI and IDE: Catch Broken POMs Early

A safe pipeline can execute:

~~~text
Checkout reviewed commit
        |
        v
Read Maven/JDK versions and POM path
        |
        v
XML well-formedness check (if tool available)
        |
        v
Maven model validation / mvnval raw if available
        |
        v
Maven validate and effective model resolution
        |
        v
Maven clean verify / tests / artifact checks
        |
        v
Archive logs, Git SHA, Maven version, and results
~~~

Basic commands for Maven 3:

~~~bash
mvn --version
mvn -B -ntp -f pom.xml validate
mvn -B -ntp -f pom.xml clean verify
~~~

CI **must fail when `validate` or `verify` returns a non-zero exit code**. Do not use `-DskipTests` to turn a broken POM green; model errors occur before tests and skipping tests does not fix the cause.

### Pull requests containing untrusted POMs

`mvn validate` **can execute plugins** bound to validate, and Maven can download plugins/dependencies. For PRs from untrusted sources, run in a sandbox with read-only permissions and **without granting release tokens/Git push keys**, because Maven plugins can execute arbitrary code during a build.

`mvnval --mode raw` in Maven 4.1+ is helpful for checking POMs **without repository access**, though it does not replace running a real Maven build/test in a controlled environment.

### Writing a reproducible bug report

Include enough details:
- Git commit SHA, exact POM and module path.
- **Verbatim** Maven command, working directory, active profiles.
- `mvn --version` and the JDK of the Maven process.
- First error, **file path, line, column**.
- When the failure started: POM diff, parent/BOM/plugin versions.
- Parent/BOM resolution status, settings/mirrors if relevant.
- Output of `xmllint`/`mvnval raw` or Maven `validate`.
- If past the model stage, the corresponding plugin/test report.

Do not publicly post full `mvn -X` logs without redaction; they can expose URLs, paths, settings, or internal details.

## 27. POM Troubleshooting Anti-Patterns

**1. “Just set modelVersion to match the Maven version.”** Wrong: Maven 3 uses model 4.0.0, and Maven 4 also supports model 4.0.0.

**2. “If the XML parser says OK, the Maven model must be OK.”** Wrong: `<dependency>` placed directly under `<project>` is well-formed XML but invalid against the Maven schema.

**3. “If the XSD editor is green, parent/BOMs will resolve.”** Wrong: XSD does not access repositories or resolve inheritance like Maven.

**4. “`help:effective-pom` helps fix an unparseable POM.”** An effective model cannot be built if the raw model/XML cannot be read.

**5. “A missing `groupId` in a child POM is definitely an error.”** A child can inherit it from a valid parent.

**6. “`dependencyManagement` automatically downloads all managed dependencies.”** No; an actual dependency usage must exist.

**7. “Duplicate dependencies/plugins are just cosmetic warnings.”** Stricter validators and newer Maven versions can fail; model ambiguity should be fixed.

**8. “Unknown packaging means the Java code is broken.”** No; inspect packaging/lifecycle mapping first.

**9. “`Non-resolvable parent POM` means malformed XML.”** Not necessarily; it usually relates to GAV, path, and repositories.

**10. “Wipe `.m2`/workspace to test.”** That can destroy data/cache and trigger huge downloads; identify the root cause first.

**11. “Just run `mvn -X` and post the log publicly.”** Watch out for secrets/internal config; redact first.

**12. “`mvn validate` is always read-only and executes no code.”** No: validate-bound plugin goals can run.

**13. “Skip Maven model validation so CI passes the build.”** This fails to guarantee publishable POMs and can break consumers.

**14. “Upgrading Maven 3 to 4 means you must switch POMs to 4.1.0.”** No; Maven 4 continues to support model 4.0.0.

## 28. Practice Exercises

1. Distinguish `Non-parseable POM` from `Malformed POM` and `Non-resolvable parent POM`.
2. Write a minimal Maven 3 POM with GAV `vn.example.maven:hello:1.0.0` and the right `modelVersion`.
3. Change `<name>Research &amp; Development</name>` to an unescaped `&`, use an XML parser to explain why it fails.
4. Put `<dependency>` directly under root and explain why well-formed XML still violates the Maven model.
5. Compare `modelVersion=4.0.0`, Maven 3.9/3.10 executable, and `maven.compiler.release=17`.
6. Create the Java 17 demo from section 18, run `mvn validate`, `mvn clean verify`, and `java -jar`; confirm the exact stdout.
7. Remove `modelVersion` in a copy, read Maven's error with line/column, and restore it.
8. Create a child with a wrong `<parent>` GAV; inspect `relativePath` and distinguish model validation from resolution.
9. In a sandbox demo, create a duplicate plugin and compare messages across Maven versions if you have multiple Maven installations.
10. If Maven 4.1+ is available, run `mvnval --mode raw` and `--mode effective` on the same POM with an unpublished parent, comparing scope and network access.
11. Design a CI gate that blocks invalid POMs before build/test without exposing deploy secrets to PRs.
12. Write a bug report including command, Maven/JDK version, POM path, first error, and verified fix.

## 29. Checklist for Handling an Invalid POM

1. Verify the exact `pom.xml` and working directory/`-f`.
2. Record the Maven version/JDK and command.
3. Read the **first error**, file path, and line/column.
4. Check encoding, XML tags, quotes, and `&`.
5. If XML is valid, inspect root `<project>` and `modelVersion`.
6. For Maven 3, use model 4.0.0 with the right POM namespace.
7. Distinguish project version from Java compiler release.
8. Check GAV, parent inheritance, and packaging.
9. Check dependencies/dependencyManagement nesting.
10. Check plugins/pluginManagement/executions nesting.
11. Check parent/BOM import GAV and repository resolution.
12. Check `relativePath` from the child POM's location.
13. Check modules/aggregator and `<packaging>pom</packaging>`.
14. Merge duplicate or conflicting dependency/plugin declarations.
15. If Maven 4.1+ is available, use `mvnval --mode raw` to catch multiple model issues.
16. If the model is valid enough, use `help:effective-pom` to inspect inheritance/profiles.
17. Distinguish model errors from plugin/dependency/Java/test failures.
18. Run Maven `validate` then `clean verify` in a safe environment.
19. Read Surefire/JAR outputs only after the model passes and the lifecycle actually executes.
20. Keep the Git diff small; avoid unrelated version/packaging changes.
21. Do not wipe shared data or skip checks to hide errors.
22. Document the root cause and lessons learned in the review/CI record.

### Summary

**“Malformed POM” is a model-structure problem, but not every `pom.xml`-related failure is malformed XML.** A POM can fail at XML syntax (`Non-parseable POM`), be valid XML with misplaced tags (`Malformed POM`/`Unrecognised tag`), omit required fields (`modelVersion`, GAV), fail to resolve a parent/BOM, or simply fail at a plugin/test after the model is already valid.

In particular, **`modelVersion=4.0.0` does not mean you are running Maven 4 executable**: it is the standard POM schema version for Maven 3 and remains supported in Maven 4; Maven 4 adds model 4.1.0 for build POMs when needed. Always **read the first error and exact line/column**, verify XML first, verify Maven structure next, and then validate the effective model and lifecycle. **Avoid workarounds like disabling validation, changing modelVersion randomly, or wiping caches** to mask errors you can fix directly.

### Official Documentation

- [Apache Maven — POM 4.0.0 Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Maven 4 Migration Guide](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [Apache Maven — Maven 3.10.0 Release Notes, Stricter POM Validation](https://maven.apache.org/docs/3.10.0/release-notes.html)
- [Apache Maven — Maven POM Validation Tool `mvnval`](https://maven.apache.org/tools/mvnval.html)
- [Apache Maven — Maven Model 4.0.0 API](https://maven.apache.org/ref/3-LATEST/apidocs/org/apache/maven/model/Model.html)
- [Apache Maven — Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Apache Maven — Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven — Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
