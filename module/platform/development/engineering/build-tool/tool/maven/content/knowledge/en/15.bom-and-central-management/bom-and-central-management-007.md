# Intentional version overrides and inspecting the Effective POM in Maven

## 1. Context: BOMs manage versions, yet exceptions are sometimes needed

In a Maven system with many libraries and modules, a **Bill of Materials (BOM)** helps keep versions of a group of artifacts synchronized. Instead of every module writing a version for each dependency, modules **import the BOM** and declare the libraries they actually use in `<dependencies>`.

However, sometimes you need **a version different from the one managed by the BOM**, for instance:
- patching a verified bug or security issue;
- using an API added in a newer release;
- testing a compatible release before the organization updates the entire BOM;
- avoiding a version with a regression in a specific environment.

This is an **intentional version override**. It must be expressed explicitly in the POM, backed by a clear reason, and verified. You should not "try changing versions until the build turns green" or rely accidentally on dependency order.

Example scenario:

```text
team-bom:1.0.0
├── org.apache.commons:commons-text:1.11.0
└── org.apache.commons:commons-lang3:3.14.0

Application imports team-bom:1.0.0
├── commons-text:1.12.0       <- explicitly declared exception
└── commons-lang3:3.14.0      <- keeps BOM-managed version
```

Both Commons Text versions `1.11.0` and `1.12.0`, along with Commons Lang `3.14.0`, are real published versions. This is a **version-selection exercise**, not a claim that arbitrary version combinations are always compatible.

**Learning goals:** know where to place overrides properly, distinguish override approaches and their scope, inspect the **Effective POM** to confirm the merged Maven model, and use **`dependency:tree`** and tests to verify the actually resolved artifacts.

## 2. Concepts to distinguish before overriding

### 2.1. dependencies — libraries the module uses

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-text</artifactId>
    </dependency>
</dependencies>
```

This is a **POM snippet**. A dependency without a version can be completed by Maven from `dependencyManagement` of the project, parent, or imported BOM. However, without a valid version-management source, the build can fail because Maven does not know which version to use.

### 2.2. dependencyManagement — where versions are managed

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-text</artifactId>
            <version>1.11.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`dependencyManagement` supplies defaults or management rules for matching dependencies. **Declaring it here alone does not automatically add the library to the classpath.** To use Commons Text in the module's sources, a dependency is still needed in `<dependencies>` or brought into the graph by an appropriate dependency.

`dependencyManagement` can also adjust versions of **transitive dependencies**, and per Maven documentation, dependency management takes precedence over the nearest-definition path rule when managing transitive dependencies.

### 2.3. Imported BOM

A BOM in Maven 3 is typically a `<packaging>pom</packaging>` POM containing `dependencyManagement`. A consuming project imports it using a dependency **inside `dependencyManagement`** with:

```xml
<dependency>
    <groupId>com.example.training</groupId>
    <artifactId>team-bom</artifactId>
    <version>1.0.0</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
```

`<scope>import</scope>` here is not an ordinary runtime/test dependency scope. It tells Maven to **replace the import entry with the managed dependency list of the specified BOM**.

*Do not* add this BOM entry to project-level `<dependencies>` expecting it to act as a BOM import. Do not use `scope=import` for a `jar`-typed dependency. Importing a BOM **differs from inheriting a parent POM**: importing focuses on the managed dependency list, without bringing the BOM's full build/plugin configuration into the project.

## 3. Precedence rules when overriding a version

There is no single "BOM always wins" statement that applies to every situation. You must distinguish configuration sources and how Maven merges them.

| Case | Expected behavior | How to inspect |
| --- | --- | --- |
| Project imports BOM, does not manage artifact itself | Version comes from the imported BOM | Effective POM: `dependencyManagement` |
| Project has an **explicit** entry for the same artifact in `dependencyManagement` | The entry declared directly in the current POM takes precedence over the entry brought in from the imported BOM | Effective POM, inspect final version |
| Child POM overrides a managed entry from parent | Managed declaration in child POM takes precedence per inheritance rules | Effective POM of child POM |
| Two imported BOMs both manage one artifact, project does not override | The BOM **imported earlier** supplies the version for the duplicate entry | Inspect import order and Effective POM |
| **Direct** dependency itself specifies `<version>` | Specifies an explicit version for the direct dependency rather than receiving a management default | Inspect `dependencies` in Effective POM and dependency tree |
| Plugin dependency has a version conflict | Project `dependencyManagement` **does not manage a plugin's dependency graph in the same way** | Inspect separate plugin configuration/graph |

In this lesson's example, `app` imports `team-bom` and then adds its own declaration for `commons-text` inside the same `dependencyManagement`. That separate declaration creates the intentional exception. `commons-lang3` is not overridden and therefore continues to receive its version from the BOM.

**Note on identity:** when a dependency has a non-default `type` or `classifier`, management must match the exact corresponding key; comparing only `groupId:artifactId` and ignoring variants is not enough to explain all outcomes.

## 4. Complete hands-on lab: custom BOM + Java 17 application

Let's create two **independent** Maven projects in one practice directory:

```text
bom-override-demo/
├── team-bom/
│   └── pom.xml
└── app/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
                └── com/example/override/App.java
```

The two directories are two Maven projects with separate POMs; **no reactor parent `<modules>` is declared in this example**. This is intentional: Maven must **be able to resolve the BOM before `app` imports it**. Thus we will install the BOM into the local repository before building `app`.

Requirements: JDK 17 or newer, compatible Maven 3, and network access to Maven Central or an internal repository with the needed plugins/dependencies. Maven Wrapper can substitute for `mvn` if each project has a Wrapper prepared; the examples below use an installed `mvn` command.

### 4.1. File team-bom/pom.xml — declaring baseline versions

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>team-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-text</artifactId>
                <version>1.11.0</version>
            </dependency>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.14.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

This POM is valid and only manages versions of two libraries. It **does not compile Java, does not automatically download the two libraries onto a classpath to run a program**, and needs no `src/main/java`. `<packaging>pom</packaging>` fits the BOM role.

In real projects, BOMs are typically published to an organizational repository. In this lesson, we use `mvn install` to install the BOM POM into the local repository, avoiding deploy server setup.

### 4.2. Installing the BOM before building app

In `bom-override-demo`, run:

```bash
mvn -B -ntp -f team-bom/pom.xml install
```

This installs the POM artifact `com.example.training:team-bom:1.0.0` into the Maven machine's local repository, typically at:

```text
~/.m2/repository/com/example/training/team-bom/1.0.0/
    team-bom-1.0.0.pom
```

The actual path may differ depending on `settings.xml` or `-Dmaven.repo.local`. Having the BOM in the local repository ensures `app` can import it **at effective-model construction time**.

If not installed and the BOM is absent from remote repositories, `app` may report `Non-resolvable import POM`. Do not interpret that error as a broken override rule; it is a **missing BOM** error.

### 4.3. File app/pom.xml — importing BOM and overriding one version

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>bom-override-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <!-- Import the team's standard version set -->
            <dependency>
                <groupId>com.example.training</groupId>
                <artifactId>team-bom</artifactId>
                <version>1.0.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>

            <!-- Intentional exception: use Commons Text 1.12.0 -->
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-text</artifactId>
                <version>1.12.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-text</artifactId>
        </dependency>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Structural breakdown:

1. `<dependencyManagement>` imports `team-bom:1.0.0` via `type=pom` and `scope=import`.
2. The same `<dependencyManagement>` has an **explicit managed entry** for `commons-text:1.12.0`. This is where the BOM version is overridden.
3. `<dependencies>` declares `commons-text` and `commons-lang3` **without writing versions**; Maven picks up the managed versions.
4. Because only `commons-text` is overridden, `commons-lang3` continues to use `3.14.0` from the BOM.
5. The POM has no `team-bom` dependency in `<dependencies>`. A BOM import is not a library loaded at runtime.
6. `maven-compiler-plugin` is just build plugin configuration, not managed by the team BOM in this example.

Placing the exception management entry right after the import lets readers clearly see "baseline + override." This line ordering **is not the reason the override wins**: it is a **direct managed declaration in the current POM**, not an arbitrary precedence entry from multiple BOMs.

### 4.4. File app/src/main/java/com/example/override/App.java

```java
package com.example.override;

import org.apache.commons.lang3.StringUtils;
import org.apache.commons.text.StringEscapeUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("HTML: " + StringEscapeUtils.escapeHtml4("A & B"));
        System.out.println("Lang: " + StringUtils.upperCase("maven"));
    }
}
```

This is valid Java 17. `StringEscapeUtils.escapeHtml4` exists in Commons Text in this lesson; `StringUtils.upperCase` exists in Commons Lang. The app calls both libraries directly, so the POM **declares both dependencies directly** rather than relying on transitive dependencies.

When built successfully with all project dependencies on the classpath, the **two lines printed by the program** are:

```text
HTML: A &amp; B
Lang: MAVEN
```

Do not treat this output as proof that Maven chose Commons Text version `1.12.0`, because these methods exist in multiple versions. Verifying the **resolved version** must use the dependency tree.

## 5. Verifying the Effective POM: versions after import and override

Maven Help Plugin has the `help:effective-pom` goal to display the **effective model** after inheritance, BOM imports, interpolation, and active profiles of the build.

From the `app` directory:

```bash
cd app
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Doutput=effective-pom.xml
```

Or the shorter form if Maven can resolve the `help` plugin prefix:

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
```

`effective-pom.xml` is many times longer than the source `pom.xml` because it also includes Maven defaults and merged configurations. **Do not copy the effective POM file to replace your source POM**: it is a diagnostic output, not a file to edit.

### 5.1. Inspecting the right dependencyManagement branch

In the effective POM, locate `<dependencyManagement>` and find the entry:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-text</artifactId>
    <version>1.12.0</version>
</dependency>
```

**This is an excerpt of the key elements**, not a guarantee of exact formatting or tag ordering in the generated file. The point to verify is that **`commons-text` is managed at version `1.12.0`**, no longer `1.11.0`, for that entry in the application's effective dependency management.

In the same `dependencyManagement` area, `commons-lang3` remains managed at `3.14.0`. Because the override targets only Commons Text, this verifies the scope of the change.

### 5.2. Inspecting the application's own dependencies

Next, find the `<dependencies>` branch at `<project>` level, **not confusing it** with `<dependencies>` inside `<dependencyManagement>`. In this example, the entry using Commons Text is expected to have its version filled in as `1.12.0`, and Commons Lang as `3.14.0`.

If you merely search for the string `1.12.0` in the XML without checking whether the entry sits in **`dependencyManagement` or `dependencies`**, it is easy to draw wrong conclusions. The Effective POM may contain multiple versions for **different artifacts**, or even the same artifact name in separate management and build-plugin contexts.

### 5.3. Tracing origin with -Dverbose=true

When you want to know **where a value came from**, use:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-verbose.xml
```

The `verbose` parameter (Maven Help Plugin 3.2.0 and newer) adds XML comments showing **element origins**. In the lab, locate `commons-text` inside `dependencyManagement` and inspect the nearby comment to confirm `1.12.0` came from the application POM rather than the `1.11.0` entry in the BOM.

**Limitation to remember:** origin comments are input-tracing hints; when multi-level merges/resolutions occur, a single comment may not describe the entire algorithmic chain leading to the final value. Conclusions must rest on the effective model combined with source POMs.

### 5.4. Verifying the baseline before overriding

To see the difference clearly, test on a copy of the lab or a controlled POM edit:

1. In `app/pom.xml`, **temporarily remove only the managed entry for Commons Text `1.12.0`**, keeping the BOM import and versionless direct dependencies intact.
2. Run `help:effective-pom -Doutput=effective-baseline.xml`.
3. Find managed version `commons-text:1.11.0` in the effective POM.
4. **Restore the `1.12.0` override entry** and run `help:effective-pom -Doutput=effective-override.xml`.
5. Compare specifically `commons-text`: `1.11.0` before, `1.12.0` after. `commons-lang3` stays `3.14.0`.

There is no need to edit `team-bom/pom.xml` to change only `app`; that is the benefit of an intentional local override. Do not leave two duplicate direct managed entries for Commons Text in the same POM.

## 6. Effective POM is not enough: verifying resolved versions with dependency:tree

The Effective POM verifies **model configuration**. To verify which dependencies Maven actually resolves for the project, use Maven Dependency Plugin:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
```

You can filter for the two artifacts in the lab:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -Dincludes=org.apache.commons:commons-text,org.apache.commons:commons-lang3
```

In `app`'s tree, the **selected** coordinates should match:

```text
org.apache.commons:commons-text:jar:1.12.0:compile
org.apache.commons:commons-lang3:jar:3.14.0:compile
```

These two lines are **reference markers**, not a verbatim copy of all stdout. The real tree also displays indentation, the root dependency, transitive branches, and other entries. `commons-lang3` may appear as a direct dependency and/or with a condensed transitive branch.

To see why a transitive version was omitted:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -Dverbose=true
```

`-Dverbose=true` in the **Dependency Plugin** displays additional nodes omitted due to conflicts/duplicates in supported formats. It **differs** from `-Dverbose=true` in the **Help Plugin**, which adds origin comments in the effective POM. Same parameter name, two different plugin purposes.

To save the report:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -DoutputFile=dependency-tree.txt
```

When comparing baseline and override, use distinct output filenames for each run, such as `dependency-baseline.txt` and `dependency-override.txt`; avoid overwriting a single file and thinking you have both versions captured.

### What if dependency management and the tree appear to differ?

Check in order:

- Did you run the command in the right `app` module or specify the right POM with `-f`?
- Does a direct dependency declare an explicit `<version>`?
- Is a profile or parent POM adding different management or dependencies?
- Does the artifact you are reading have the exact same `groupId:artifactId:type:classifier`?
- Are `scope`, `optional`, or `exclusions` eliminating a transitive path?
- Is that artifact version actually downloadable/resolvable from a repository?
- Did the Help Plugin and Dependency Plugin commands run with **the same settings/profiles/Maven version**?

Do not edit the effective POM file to make the dependency tree look as expected. Edit the source POM, regenerate, and re-verify.

## 7. Building and running Java 17 after locking in versions

After the BOM is `install`ed and `app` has the override POM, from the `app` directory:

```bash
mvn -B -ntp clean package
```

The command executes the default lifecycle phases through `package`, compiles Java, and produces `target/bom-override-app-1.0.0.jar` if the build succeeds. This ordinary JAR **is not a fat JAR**: Commons Text/Lang dependencies are not automatically bundled just from `packaging=jar`.

To run the program without manually assembling classpaths across Linux and Windows, use Maven Exec Plugin `exec:java`, which constructs the classpath from the project and its dependencies:

```bash
mvn -q org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=com.example.override.App
```

The program prints:

```text
HTML: A &amp; B
Lang: MAVEN
```

This is **program output**. Maven/plugin logs may vary by CLI flags and environment. If `-q` is passed, normal logs are suppressed; do not use those logs as a version check.

Notes:
- `exec:java` runs the class in the same JVM as Maven, not a separate Java process; for complex apps with threads or signal handling, consider an appropriate execution method.
- Running `java -cp target/classes com.example.override.App` alone without dependency JARs may throw `ClassNotFoundException` because `target/classes` does not contain Commons Text/Lang.
- If compile/tests fail after an override, do not force the build through; check API compatibility and the transitive dependency tree and adjust with justification.

## 8. Three ways to "override" and their different consequences

### 8.1. Overriding in the project's dependencyManagement — suitable for this lesson

```xml
<dependencyManagement>
    <dependencies>
        <!-- BOM import sits in the same list -->
        <dependency>
            <groupId>com.example.training</groupId>
            <artifactId>team-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>

        <!-- Version decision controlled by the project -->
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-text</artifactId>
            <version>1.12.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This snippet is **already part of the complete POM in section 4.3**, not a second section to duplicate. It expresses policy in one place, letting dependencies using `commons-text` receive the appropriate version when Maven applies management.

Appropriate when:
- a project needs to temporarily replace one BOM version;
- multiple modules inheriting a parent share the same exception;
- you want to control related transitive dependency paths as well.

### 8.2. Writing the version directly on the direct dependency

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-text</artifactId>
        <version>1.12.0</version>
    </dependency>
</dependencies>
```

Here the project **explicitly states** the direct dependency is `1.12.0`, rather than taking the BOM's default version. This may suffice for **one module** directly using Commons Text.

However:
- You may duplicate the exception version across many modules;
- It is not a shared version-management policy for transitive paths across other modules;
- If an organization parent is meant to be the central management source, placing the exception in `dependencyManagement` is usually better.

**Do not add two direct dependencies with duplicate Commons Text coordinates and different versions** expecting Maven to arbitrate safely. Duplicate dependency declarations are hard to maintain and may trigger Maven warnings/errors.

### 8.3. Changing the version in the parent POM or source BOM

If the entire organization agrees on the update, edit the **source BOM** `1.11.0 → 1.12.0` and release **a new BOM version**, such as `team-bom:1.1.0`. Projects then import the new BOM version.

Benefit: every consumer can receive the new standard version set without maintaining long-lived exceptions. Trade-off: this has **wide-reaching impact**, requiring compatibility testing, release notes, and CI across affected modules.

**Do not republish the same BOM release coordinates with modified contents** when repositories and release processes require immutability; publish a new version so builds remain reproducible.

## 9. Overriding via property: valid in parent context, do not confuse with BOM import

Some parent POMs use properties to express versions:

```xml
<properties>
    <commons.text.version>1.11.0</commons.text.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-text</artifactId>
            <version>${commons.text.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is an **illustrative POM snippet**. When a child **inherits an appropriate parent POM**, it can override the property in the child and change the interpolated version via inheritance/interpolation mechanisms.

However, **do not assume the same trick always works with an imported BOM**. An imported BOM is a separate POM model; internal properties used to compute versions inside the BOM are normally interpolated **in the BOM's context**, and then the managed entries are imported. Merely adding `<commons.text.version>1.12.0</commons.text.version>` in `app` **does not guarantee changing** the Commons Text version from the imported BOM.

In this lesson's example, `team-bom` declared `1.11.0` directly without using a `commons.text.version` property. Thus the reliable, verifiable approach is **declaring a separate managed dependency in `app`** as in section 4.3, rather than trying to alter a property the BOM never exposed for overriding.

**Principle:** When using a specific framework/parent with an officially documented property-override mechanism, follow that framework's documentation. For general Maven BOM imports, explicitly overriding `dependencyManagement` and checking the effective POM causes far less confusion.

## 10. Case where two BOMs manage the same dependency

Suppose `app` imports two BOMs:

```text
platform-a-bom
└── commons-text:1.11.0

platform-b-bom
└── commons-text:1.12.0

app
├── import platform-a-bom
└── import platform-b-bom
```

If `app` does **not** manage `commons-text` itself, Maven applies the import rule: **the entry from the earlier-declared/imported BOM** is chosen for the duplicate entry (assuming both BOMs resolved validly and no other management source alters it).

That is the **BOM import order** rule, not nearest-wins on the dependency tree. Those two belong to different stages of the dependency model.

If `app` adds:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-text</artifactId>
    <version>1.12.0</version>
</dependency>
```

**directly inside `app`'s `<dependencyManagement><dependencies>`**, then that explicit entry takes precedence over the imported BOM values, as in the main example of this lesson. When a specific version is needed, **do not merely swap the two BOMs** until you happen to get the desired version; expressing an intentional override helps reviewers see the policy clearly.

### Identifying managed entries

For dependency management, Maven distinguishes entries by factors such as `groupId`, `artifactId`, `type`, and `classifier`. For instance, a regular `jar` and a `test-jar` with classifier `tests` are distinct variants; an entry managing the main JAR does not necessarily adjust a classified test JAR.

When an override appears "not to win," verify the exact key rather than matching only the library name.

## 11. Overriding from a child POM with a parent POM

Enterprise system example:

```text
company-parent/pom.xml
└── dependencyManagement
    └── commons-text:1.11.0

service-a/pom.xml
├── parent: company-parent
├── dependencyManagement
│   └── commons-text:1.12.0
└── dependencies
    └── commons-text (version omitted)
```

This is an illustrative diagram, **not existing repo content**. With parent-child inheritance, Maven allows a child POM to override a managed dependency from its parent with an explicit declaration for the same artifact. Thus `service-a` gets version `1.12.0`; sibling modules are not changed automatically as long as they still inherit `1.11.0`.

How to verify:
1. Run `mvn -f service-a/pom.xml help:effective-pom` with the exact profile setup.
2. Read the final `dependencyManagement` of `service-a`.
3. Run `mvn -f service-a/pom.xml dependency:tree` to check the actually resolved version.
4. Confirm other modules are not affected unexpectedly.
5. Once the whole system is ready, promote the update into the shared parent/BOM and remove redundant local overrides.

**Do not confuse** parent-child inheritance with BOM import: a parent POM can carry `pluginManagement`, `build`, properties, and many other configurations, whereas a BOM import targets only managed dependencies.

## 12. Profiles and CLI arguments can alter the outcome

Different profiles may exist:

```xml
<profiles>
    <profile>
        <id>next</id>
        <dependencyManagement>
            <dependencies>
                <dependency>
                    <groupId>org.apache.commons</groupId>
                    <artifactId>commons-text</artifactId>
                    <version>1.12.0</version>
                </dependency>
            </dependencies>
        </dependencyManagement>
    </profile>
</profiles>
```

This is **a snippet to insert inside `<project>`** of a suitable POM, not a standalone POM. In the current POM that already has a `1.12.0` override in `dependencyManagement`, adding the `next` profile with the same version **does not change the result**. If you want a profile to toggle an exception on/off, design the POM so the baseline does not simultaneously hardcode a fixed override outside the profile.

Check both contexts:

```bash
mvn help:active-profiles
mvn -Pnext help:active-profiles

mvn help:effective-pom -Doutput=effective-default.xml
mvn -Pnext help:effective-pom -Doutput=effective-next.xml
```

Run commands from the exact module/POM you want to analyze. When passing `-Pnext`, Maven recomputes the effective model for **that run**. Do not assume `-P` persists across commands.

User properties `-D...` can also influence interpolated values in a POM, yet **not every BOM version is designed to be overridden via properties**. Always check the effective POM instead of relying solely on passed variable names.

## 13. Risks and safety principles when changing versions

### 13.1. A BOM may be a concurrently tested version set

A BOM often represents a suite of libraries selected to work together. Upgrading a single dependency can:
- change APIs or runtime behavior;
- add or remove transitive dependencies;
- introduce version conflicts in the graph;
- cause tests to behave differently from the baseline;
- violate compatibility assumptions of the framework or stack in use.

**A successful override is not proof of compatibility.** A correct Effective POM only proves Maven constructed the expected model; a correct dependency tree only proves which versions resolved. You must run relevant tests—at minimum unit tests and integration tests in the application's context.

### 13.2. Record the reason for overriding

In code reviews or issue tracking, include:
- Overridden artifact: full `groupId:artifactId:type:classifier` when applicable;
- Baseline version from BOM and chosen replacement version;
- Reason: API bug, compatibility fix, verified CVE, or dependency policy;
- Scope: single module or entire parent project;
- Verification method: effective POM, dependency tree, test/report;
- Condition to remove the override: which shared BOM release will supersede it.

A brief comment in the POM can help, yet never put internal URLs containing secrets, credentials, or sensitive data into comments.

### 13.3. Do not use management outside its scope

A project's `<dependencyManagement>` manages **project dependencies**. It does not automatically adjust transitive dependencies of Maven plugins, build extensions, or the Maven runtime. If a conflict occurs inside a plugin classloader, adjust **plugin configuration/versions/dependencies** in the proper place and check the plugin's documentation.

Do not put `exec-maven-plugin` or `maven-compiler-plugin` into `<dependencies>` as runtime libraries merely to pin plugin versions. Plugins belong in `<build><plugins>` or `<pluginManagement>`.

## 14. Common mistakes when overriding a BOM

| Symptom | Causes worth checking | How to handle |
| --- | --- | --- |
| `Non-resolvable import POM` | BOM not installed/deployed yet; wrong coordinates, repository, or network permissions | Install the right BOM version or configure valid repository |
| `dependencies.dependency.version is missing` | BOM import does not match artifact or POM lacks management | Check groupId/artifactId/type/classifier and effective POM |
| Commons Text stays at `1.11.0` | Added a property yet imported BOM does not read it, or edited wrong POM | Declare an explicit managed override and read effective POM |
| Config shows `1.12.0` yet tree differs | Direct version, different management/profile/parent, or different artifact key | Compare `dependencies`, `dependencyManagement`, and dependency tree |
| Commons Text missing from dependency tree | Only declared management, not used as an actual dependency | Add dependency or verify transitive path |
| Tree has right version yet app fails at runtime | Binary/API compatibility or different transitive dependency | Check tests, stack trace, and runtime classpath |
| Swapping two BOMs changed version | Both BOMs collide on managed entry and first import wins | Add an explicit override; verify before/after |
| User assumes BOM import works like parent | Import does not carry over full build/plugin config from BOM | Distinguish BOM import from `<parent>` |
| Effective POM file lacks origin comments | `-Dverbose=true` not enabled or Help Plugin too old | Use a Help Plugin version supporting verbose |
| `mvn dependency:tree` succeeds yet build fails | Graph resolution does not guarantee source/test compatibility | Run compile/test/verify and inspect actual error |
| CI and local machine pick different versions | Different POM/profile/settings/BOM cache/Maven version | Compare command, repository, effective POM, and dependency tree |
| Java fails missing Commons Text class | Running with `java -cp target/classes` without dependencies | Use `exec:java` or construct full classpath |
| Accidentally overrode test JAR via main JAR management | Different `type/classifier` | Declare the exact variant and read effective model |

### Sequential debugging workflow

1. Run `mvn -version` to see the actual Maven and JDK.
2. Identify **which POM Maven is building** and whether the BOM resolves.
3. Run `help:effective-pom -Dverbose=true`; inspect the **managed version** and its origin.
4. Run `dependency:tree`; inspect the artifact/version actually placed in the graph.
5. Compare baseline/override versions and any differing transitive dependencies.
6. Run `clean verify`; check test results and exit code rather than stopping at "POM generated."
7. Once verified, describe the exception in code review and plan its promotion back into the shared BOM.

## 15. Advanced practice exercises

### Exercise 1: Baseline and override

- Install `team-bom:1.0.0` per section 4.2.
- Temporarily remove **one** managed entry for Commons Text `1.12.0` in `app`.
- Generate `effective-baseline.xml` and `dependency-baseline.txt`.
- Restore the `1.12.0` entry.
- Generate `effective-override.xml` and `dependency-override.txt`.
- Point out the exact places showing `1.11.0 → 1.12.0` and confirm Commons Lang stays `3.14.0`.

### Exercise 2: Changing direct version instead of management

- Temporarily remove the managed override for Commons Text.
- Write `<version>1.12.0</version>` inside `app`'s **direct dependency**.
- Check whether the effective POM and dependency tree pick the same version.
- Compare maintainability when 10 modules must apply the same exception.

### Exercise 3: New BOM instead of an exception

- Create a new BOM release (e.g., `1.1.0`) with Commons Text `1.12.0`; do not modify the already-used `1.0.0` release.
- Select the new BOM in `app` and remove the local managed override.
- Check whether `app`'s effective POM and dependency tree retain the desired version.
- Explain from this why overrides are usually **temporary solutions**, whereas updating the shared BOM is the standardization path once tested.

### Exercise 4: Explaining a multi-BOM conflict

- Suppose BOM A manages dependency X as `1.0` and BOM B manages X as `2.0`.
- Without a separate managed entry in `app`, which BOM wins when A is imported first?
- If `app` itself manages X at version `2.0`, what result is expected?
- Are BOM import order and the nearest-dependency-path rule the same rule?

**Completion criteria:** Learners can point out the **standard version from the BOM**, the **explicit override declaration**, the **merged value in the Effective POM**, the **resolved version in the dependency tree**, and **test evidence** before accepting changes.

## 16. Summary

- A BOM manages version sets; import properly using `<type>pom</type>` and `<scope>import</scope>` inside `<dependencyManagement>`.
- When an exception is needed, declare **an explicit managed dependency** for the artifact in the applicable POM instead of editing the effective POM file directly or relying on accidental BOM order.
- **The current POM can take precedence over managed entries from imported BOMs**; when two BOMs collide without an override, the earlier-imported BOM typically wins.
- Writing a version on a direct dependency is an alternative, yet does not replace centralized management policy across many modules.
- Do not assume an application property always overrides internal properties of an imported BOM.
- **Effective POM** confirms the merged Maven configuration; **`dependency:tree`** confirms resolved dependencies; **build/tests** verify actual functionality.

## Official documentation

- [Apache Maven — Introduction to the Dependency Mechanism (management, BOM, and import precedence)](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference, dependencyManagement](https://maven.apache.org/pom.html)
- [Maven Help Plugin — help:effective-pom and verbose](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Commons Text — Release History](https://commons.apache.org/proper/commons-text/changes.html)
- [Exec Maven Plugin — exec:java usage](https://www.mojohaus.org/exec-maven-plugin/usage.html)
