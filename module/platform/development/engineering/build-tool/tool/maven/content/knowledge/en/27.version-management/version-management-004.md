# Controlled Project, Parent, or Dependency Version Updates in Maven

## 1. Three Different Version Changes, Three Kinds of Risk

A Maven repository can contain versions for the **artifact being built**, **parent POM**, **dependencies**, **BOMs**, **build plugins**, and **JDK/Maven**. These values reside in different sections of the POM and carry different impacts.

- **Changing project version** from `1.0.0-SNAPSHOT` to `1.1.0-SNAPSHOT`: changes the GAV identity of the generated artifact. In multi-module builds, parent, children, and internal module references must stay aligned.
- **Changing parent version** from `2.4.0` to `2.5.0`: can alter the entire inherited effective model, including plugin versions, dependency management, Maven profiles, compiler level, repositories, and policies.
- **Changing dependency version** of `org.apache.commons:commons-lang3` from `3.14.0` to `3.16.0`: swaps a library on the actual compile/runtime classpath, which can change APIs, ABI, transitive dependencies, or minimum Java requirements.
- **Changing BOM version**: a single `<version>` line on a BOM can shift many managed dependency versions. Do not treat it as a minor change just because the Git diff is short.
- **Changing Maven plugin version**: alters the tool compiling, running tests, or packaging. Its impact differs from upgrading an application library.

**A controlled update** means having an approved target version, a clear scope of change, a before-and-after comparison, appropriate testing, a rollback plan, and a review step before publishing. A green `mvn package` alone does not prove compatibility in production.

Learning objectives: distinguish where versions are managed; use the right **MojoHaus Versions Maven Plugin** goals; update project/parent/dependency versions without accidentally altering unrelated artifacts; verify via `help:effective-pom`, `dependency:tree`, and unit/integration tests; and handle backups/rollbacks safely.

## 2. Version Map in the POM

| Declaration Location | Meaning | Impact to Verify |
| --- | --- | --- |
| `project/version` | Project artifact version, part of GAV. | Sibling modules, parent references, JAR filename, release metadata. |
| `parent/version` | Parent POM version used for model inheritance. | Effective POM, plugin defaults, dependencyManagement, Java target. |
| `dependencies/dependency/version` | Version of a direct dependency. | Classpath and transitive paths. |
| `dependencyManagement/.../version` | Version/metadata applied when a dependency **is used**. | Modules that actually declare that dependency. |
| `properties` | Variables substituting referenced versions. | Scope where the property is used/overridden. |
| BOM `type=pom`, `scope=import` | Imports a set of managed versions. | Multiple selected dependency versions may change. |
| `build/plugins` | Plugins explicitly declared for the build. | Goals, lifecycles, Maven/JDK prerequisites. |
| `build/pluginManagement` | Plugin version/config applied when used. | Does not auto-activate every goal or create application dependencies. |

**`dependencyManagement` does not automatically add dependencies to the classpath.** If a parent manages `commons-lang3` but a child neither declares it nor pulls it via the dependency graph, updating the managed version does not make the application use Commons Lang. Only when a module actually has `<dependency>` does the managed version take effect.

Likewise, `<modules>` collects projects into the Maven Reactor; listing a module in `<modules>` does not mean another module depends on it. Only an actual dependency between two modules creates the required ordering edge.

## 3. Do Not Assume Maven Versions Mandate Semantic Versioning

Common valid values:

~~~text
1.0.0-SNAPSHOT
1.0.0
1.1.0-RC1
2.0.0
2026.11
~~~

Maven has its own version comparison rules and **does not force every library to follow SemVer**. Therefore, you cannot assume “patch is always safe”, “major always breaks API”, or “latest is always best”.

- `-SNAPSHOT` is a development build that can be republished per snapshot repository metadata. SNAPSHOT dependencies make builds less reproducible than fixed release versions.
- A release coordinate like `3.16.0` is usually more stable than a SNAPSHOT, yet artifact byte immutability still depends on repository policy.
- RC/milestone/beta releases may be unsuitable for production even if the plugin reports a higher version.
- A newer version can raise the minimum JDK, rename packages/modules, or change APIs, reflection contracts, or transitive dependencies.
- **Do not use dynamic version ranges as a substitute for compatibility review.** For critical dependencies, prefer pinning a verified release version.

The Commons Lang `3.14.0` and `3.16.0` examples used here are real versions; **there is no claim that 3.16.0 is the latest release** or should always be upgraded to.

## 4. Start from a Change Plan

Before editing the POM, draft a brief change record:

~~~text
Goal                Upgrade Commons Lang in the app module
Artifact            org.apache.commons:commons-lang3
From version        3.14.0
To version          3.16.0
Management source   root pom.xml / property commons-lang3.version
Scope               Modules actually using Commons Lang
Do not touch        Project version, parent version, JUnit, compiler plugin
Verification        clean verify + effective POM + dependency tree
Rollback            Revert the specific property/backup of the operation
Approval            Release notes review, CI, pull request
~~~

This is a **plan template**, not data from a real project. A PR changing only one kind of version is far easier to test and roll back than a PR simultaneously bumping parent, BOM, plugins, and all dependencies.

For parent or project versions, the record should add: which root/children change GAV, whether external consumers reference the old version, and which artifacts will be published under the new version.

## 5. Versions Maven Plugin: Read and Edit Are Two Separate Goal Groups

**MojoHaus Versions Maven Plugin** offers various goals. This guide uses **plugin `2.22.0`** invoked with full GAV/goal coordinates to avoid accidentally resolving a different version via plugin prefix resolution.

### Goals for Observing Candidate Versions

~~~text
versions:display-dependency-updates
versions:display-property-updates
versions:display-parent-updates
versions:display-plugin-updates
~~~

These goals display versions found in the Maven-configured repositories/mirrors. **Output is analysis input, not an upgrade approval decision.**

### Goals That Modify the POM

| Goal | Purpose | Warning |
| --- | --- | --- |
| `versions:set` | Changes project version and updates matching child/parent references in aggregation. | Check every edited POM; does not auto-edit non-POM files. |
| `versions:set-property` | Sets a version property to a specified value. | Does not guarantee the version exists or API compatibility. |
| `versions:update-parent` | Selects a newer parent version, optionally bounded by a range. | Running with defaults can jump to an unplanned version. |
| `versions:use-dep-version` | Sets a specific version for a selected dependency. | Determine whether the version is literal or from a property/BOM. |
| `versions:update-properties` | Finds/bumps version properties per config. | Can alter many dependencies; inspect the full diff. |
| `versions:use-latest-releases` | Replaces multiple release deps with the latest release found. | Should not be run unconditionally on release branches. |
| `versions:commit` | Deletes `pom.xml.versionsBackup`. | **Not a Git commit**, does not run tests or publish. |
| `versions:revert` | Restores POMs from plugin backups. | Do not run blindly if valid edits were made after backup creation. |

POM-modifying commands should run **separately from build commands** because Maven already loaded the model before the goal edited files. Good example:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.22.0:set -DnewVersion=1.1.0-SNAPSHOT
mvn -B -ntp clean verify
~~~

These are **two separate Maven invocations**. Do not combine a POM-modifying goal with `clean verify` in the same command expecting Maven to always rebuild the new model immediately.

## 6. Runnable Multi-Module Java 17 Example

The hands-on project has root **`version-control-lab`**, two modules `core-lib` and `app`, JUnit Jupiter, and Commons Lang. Structure:

~~~text
version-control-lab/
├── pom.xml
├── core-lib/
│   ├── pom.xml
│   └── src/
│       ├── main/java/vn/example/versions/core/CoreLabel.java
│       └── test/java/vn/example/versions/core/CoreLabelTest.java
└── app/
    ├── pom.xml
    └── src/
        ├── main/java/vn/example/versions/app/App.java
        └── test/java/vn/example/versions/app/AppTest.java
~~~

Requirements to run the example: **JDK 17+**, Maven 3.9+, and a Maven repository providing the pinned dependencies/plugins. No Docker or DB needed. The entire project shares **a common version `1.0.0-SNAPSHOT`** to illustrate `versions:set` synchronizing parent and modules.

### 6.1. Root `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.versions</groupId>
    <artifactId>version-control-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>core-lib</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <commons-lang3.version>3.14.0</commons-lang3.version>
        <junit.version>5.10.2</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>vn.example.versions</groupId>
                <artifactId>core-lib</artifactId>
                <version>${project.version}</version>
            </dependency>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>${commons-lang3.version}</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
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
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

**Design explanation:**

- Root with `pom` packaging acts as **aggregator** (having `<modules>`) and **parent** (children point `<parent>` to root). Aggregation and inheritance remain two independent mechanisms.
- `commons-lang3.version` specifies a **single version source** for Commons Lang. Module `app` does not repeat the version.
- JUnit is also managed via a property, yet `core-lib` and `app` must **actually declare** JUnit in `<dependencies>` to use the test API.
- Managed `core-lib` uses `${project.version}`. In a lockstep child-version model, the value resolves to the updated project version, avoiding hardcoding a separate sibling version.
- `pluginManagement` locks compiler/Surefire/JAR versions when used by the lifecycle. Do not upgrade plugins just because you are making a PR to upgrade Commons Lang.
- Source encoding and Java release are stated explicitly to reduce differences across build machines.

### 6.2. `core-lib/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example.versions</groupId>
        <artifactId>version-control-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>core-lib</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

The child inherits groupId/project version from the parent. `relativePath` helps Maven locate the parent POM from a source checkout.

### 6.3. `app/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example.versions</groupId>
        <artifactId>version-control-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example.versions</groupId>
            <artifactId>core-lib</artifactId>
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
~~~

Here `app` has **actual dependencies** on `core-lib` and `commons-lang3`. Hence Maven Reactor builds core before app and root dependencyManagement takes effect.

If `app` had only managed entries in root **without declaring `<dependencies>`**, it would not automatically have `CoreLabel` or `StringUtils` classes on its compile classpath.

### 6.4. `core-lib/src/main/java/vn/example/versions/core/CoreLabel.java`

~~~java
package vn.example.versions.core;

public final class CoreLabel {
    private CoreLabel() {
    }

    public static String message() {
        return "core ready";
    }

    public static void main(String[] args) {
        System.out.println("Core: " + message());
    }
}
~~~

### 6.5. `core-lib/src/test/java/vn/example/versions/core/CoreLabelTest.java`

~~~java
package vn.example.versions.core;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CoreLabelTest {
    @Test
    void coreBehaviorStaysStable() {
        assertEquals("core ready", CoreLabel.message());
    }
}
~~~

### 6.6. `app/src/main/java/vn/example/versions/app/App.java`

~~~java
package vn.example.versions.app;

import org.apache.commons.lang3.StringUtils;
import vn.example.versions.core.CoreLabel;

import java.util.Locale;

public final class App {
    private App() {
    }

    public static String describe() {
        return "APP: " + StringUtils.upperCase(
                CoreLabel.message(), Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(describe());
    }
}
~~~

`App` directly uses Commons Lang APIs and `CoreLabel`. Upgrading Commons Lang affects this execution path; that is why unit tests must verify behavior rather than just checking numbers in the POM.

### 6.7. `app/src/test/java/vn/example/versions/app/AppTest.java`

~~~java
package vn.example.versions.app;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void appStillFormatsCoreMessage() {
        assertEquals("APP: CORE READY", App.describe());
    }
}
~~~

This structure contains **two unit test methods**, requiring no Docker or network service. Java source complies with JDK 17. `StringUtils.upperCase(String, Locale)` exists in the Commons Lang versions used in the example.

## 7. Baseline: Run the Build Before Editing Versions

From the root directory:

~~~bash
mvn --version
mvn -B -ntp clean verify
~~~

Expect Maven Reactor to build root, `core-lib`, `app`, and pass unit tests. Do not assert exact console log line ordering/counts outside configured plugin scopes, as logs vary with Maven/JDK/cache.

Run core's main standalone:

~~~bash
java -cp core-lib/target/classes vn.example.versions.core.CoreLabel
~~~

**Exact** stdout of this Java command:

~~~text
Core: core ready
~~~

On Windows PowerShell:

~~~powershell
java -cp core-lib\target\classes vn.example.versions.core.CoreLabel
~~~

App's main also requires Commons Lang and core. To run it **with managed classpath** in a sandbox, first install the reactor artifacts into the **local Maven repository**, then use Exec Maven Plugin:

~~~bash
mvn -B -ntp clean install
mvn -B -ntp -f app/pom.xml org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=vn.example.versions.app.App
~~~

`install` **writes only to the local repository** (usually `.m2`), **not deploying to remote**. `exec:java` uses app's dependencies as its classpath; after local install it resolves `core-lib`. The line printed by **`App.main` itself**, excluding Maven/Exec Plugin logs:

~~~text
APP: CORE READY
~~~

If the goal is only to verify source version changes, `mvn clean verify` already provides baseline unit tests. For released products, add smoke/integration tests against published artifacts.

## 8. Before Upgrading: Check Git and Scope

On the working branch:

~~~bash
git status --short
git branch --show-current
mvn --version
~~~

Read the outputs before making edits. If there are POM modifications unrelated to your task, do not run `git reset --hard`, `git restore .`, or `git clean -fd` to wipe them out. Create a separate branch/worktree or preserve changes per team workflow.

A chosen version should have release notes, migration guidance, and confirmed Java/Maven compatibility. Avoid sweeping changes just because a “latest” goal returned the highest number.

## 9. Find Candidate Versions First, Do Not Upgrade Automatically

Invoke read-only inspection goals:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-dependency-updates
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-property-updates
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-plugin-updates
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-parent-updates
~~~

These are **discovery tools**. Candidates depend on repositories/mirrors, metadata, and `ruleSet`; a newer result **does not mean safer**.

Before locking in a target version, inspect the changelog, API/ABI compatibility, minimum Java, dependency graph, security advisories, licenses, and runtime environment. Separate stable releases from snapshots/RCs per policy.

## 10. Case A: Bumping the Reactor's Own Version

Suppose the goal is to synchronize all modules:

~~~text
1.0.0-SNAPSHOT -> 1.1.0-SNAPSHOT
~~~

Run at the root:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:set -DnewVersion=1.1.0-SNAPSHOT
~~~

With the example POM layout, Versions Plugin `set` updates the root project version and matching child/parent references within the aggregation. **You still must read the Git diff** rather than assuming BUILD SUCCESS from the plugin guarantees every reference in the repository is right.

Expected root receives:

~~~xml
<version>1.1.0-SNAPSHOT</version>
~~~

Each child updates its parent reference:

~~~xml
<parent>
    <groupId>vn.example.versions</groupId>
    <artifactId>version-control-lab</artifactId>
    <version>1.1.0-SNAPSHOT</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

Meanwhile, the managed dependency `core-lib` at root uses `${project.version}`, so in a lockstep-versioned model, its effective value follows the new project version.

After the operation:

~~~bash
git diff -- pom.xml core-lib/pom.xml app/pom.xml
mvn -B -ntp clean verify
mvn -B -ntp -pl :app help:effective-pom -Doutput=effective-app.xml
~~~

In `app`'s effective POM, verify project version, parent version, and resolved version for `core-lib` are all **`1.1.0-SNAPSHOT`**.

**Do not assume Dockerfile, Git tags, Helm charts, CI artifact upload filenames, or release documentation were also updated.** Files outside POM scope must be audited separately.

### What If Each Module Has an Independent Version?

Some reactors do not share a common version: a library is `1.x`, CLI is `2.x`. `versions:set` supports filters like `groupId`, `artifactId`, `oldVersion`, `processAllModules`, `processFromLocalAggregationRoot`, etc., yet scope must be checked carefully for your plugin version.

**Do not use `-DprocessAllModules=true` to force every project to change version if modules genuinely release independently.** Plan per module and update consumer references intentionally.

## 11. Case B: Upgrading an External Parent

Do not confuse **changing the version of an internal parent artifact** (Case A) with **changing an external parent that an application inherits from**.

Suppose a hypothetical project has:

~~~xml
<parent>
    <groupId>vn.example.build</groupId>
    <artifactId>team-parent</artifactId>
    <version>2.4.0</version>
    <relativePath/>
</parent>
~~~

**This GAV is illustrative only**, not in the runnable demo project. `<relativePath/>` tells Maven to resolve the external parent from configured repositories instead of defaulting to `../pom.xml`.

If the build platform team approves **specifically `2.5.0`**, the easiest-to-review approach is editing `<parent><version>` from `2.4.0` to `2.5.0`, verifying the parent artifact exists, and comparing effective POMs before and after.

If you want to **allow an approved patch version range**:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:update-parent "-DparentVersion=[2.5.0,2.6.0)"
~~~

For example, range `[2.5.0,2.6.0)` permits versions `>=2.5.0` and `<2.6.0`. It **does not pin strictly to 2.5.0** if the repository holds a newer patch in that range. Run this command only inside **a project that actually has an external parent to update**, not at the demo root which has no parent.

Do not run the bare default:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.22.0:update-parent
~~~

on a release branch without specifying bounds: the goal may select a newer parent than intended based on repository metadata. Parameters `parentVersion` and `skipResolution` exist, yet `skipResolution=true` skips resolving the target version and risks writing a version with no published artifact; use only when rationale and fallback are controlled.

### Why Does a Parent Upgrade Require Full Regression Testing?

A new parent can change:

- Compiler Plugin version or `maven.compiler.release`.
- Surefire/Failsafe providers, test discovery/parallelism/forks.
- `dependencyManagement` or imported BOM versions.
- Resource filtering, generated sources, annotation processors.
- Plugin executions/lifecycle bindings, Enforcer quality gates.
- Repositories, profiles, and activation.
- Minimum build JDK/Maven requirements.

A single line in `<parent>` Git diff can shift **dozens of selected versions and plugin behaviors**. Inspect `help:effective-pom`, `dependency:tree`, and run full `verify`; for deployable apps, also smoke test the final artifact.

**If the parent is a module of the reactor itself**, bumping root/children together should follow `versions:set` at the aggregation root (or a dedicated multi-module migration), not `update-parent` searching for an external “latest” release.

## 12. Case C: Upgrading a Property-Controlled Dependency

In the demo project, the parent manages:

~~~xml
<commons-lang3.version>3.14.0</commons-lang3.version>
~~~

and in `dependencyManagement`:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>${commons-lang3.version}</version>
</dependency>
~~~

Child `app` declares the actual dependency **without a literal version**:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
</dependency>
~~~

Set target **3.16.0**:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:set-property -Dproperty=commons-lang3.version -DnewVersion=3.16.0
~~~

Expected source change is solely:

~~~xml
<commons-lang3.version>3.16.0</commons-lang3.version>
~~~

**`versions:set-property` does not run API compatibility checks or guarantee the version downloads successfully.** It sets the requested property. Verify with:

~~~bash
git diff -- pom.xml app/pom.xml core-lib/pom.xml
mvn -B -ntp clean verify
mvn -B -ntp -pl :app help:effective-pom -Doutput=effective-app.xml
~~~

In `app`'s effective POM, Commons Lang should resolve to **3.16.0**, while project version/JUnit/parent remain unchanged outside scope.

Check dependency tree:

~~~bash
mvn -B -ntp -pl :app org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

When running this goal standalone while `app` depends on a reactor sibling, `core-lib` may need to be locally installed first. After building:

~~~bash
mvn -B -ntp clean install
mvn -B -ntp -pl :app org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

`install` writes only to the local repository; this is an optional step to inspect the graph/run `App` in the sandbox, not a replacement for tests. Read the selected version in the tree instead of just searching for `commons-lang3` in XML source.

After local install, you can run app:

~~~bash
mvn -B -ntp -f app/pom.xml org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=vn.example.versions.app.App
~~~

The line printed by **`App.main`** itself must be:

~~~text
APP: CORE READY
~~~

This test only exercises the demo API surface; **it does not prove all real application paths are compatible** with the new Commons Lang version.

## 13. Dependencies with Direct Literal Versions: Edit at the Source

Another project might write:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

For a single dependency, manually editing `<version>` to `3.16.0` may be clearest. If you want Versions Plugin to set a specific target:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:use-dep-version -Dincludes=org.apache.commons:commons-lang3 -DdepVersion=3.16.0
~~~

`use-dep-version` can affect matching dependency declarations within the plugin's supported scope; **inspect parameters `processDependencies`, `processDependencyManagement`, `excludeReactor`, and the Git diff**.

If the version is managed via `${commons-lang3.version}`, **updating the root property** is usually better than trying to replace a resolved version in a child. If the version comes from an imported BOM, check the BOM's owner/version and update scope before editing.

**Avoid multiple version sources for the same artifact.** For example, a parent managing Commons Lang 3.14.0 while a child overrides it to 3.16.0 in a profile can make local and CI pick different versions. When an intentional override is needed, document the reason, scope, and test the matching profiles.

## 14. Upgrading a BOM: A One-Line Edit with Wide Blast Radius

An illustrative imported BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is a **hypothetical GAV**, not an artifact downloaded by the runnable project. A BOM is a **catalog of managed versions**; it does not automatically add every library in the BOM to runtime.

Upgrading a BOM `2.4.0 -> 2.5.0` can shift dozens of transitive/selected versions. Sensible workflow:

1. Read release notes and diff old vs. new managed version lists.
2. Identify modules actually using the changed artifacts.
3. Compare effective POMs before and after.
4. Compare selected dependency trees in representative modules; check scopes.
5. Run API/contract/integration tests in affected modules.
6. Merge only once all changes are approved; if impact is too broad, stage the rollout.

**Git diff line count does not measure version-change risk.** A new BOM version can be far more impactful than editing several individual dependencies.

## 15. Plugin Upgrades Differ from Dependency Upgrades

When upgrading `maven-compiler-plugin`, `maven-surefire-plugin`, `maven-shade-plugin`, or `maven-assembly-plugin`, you are changing the build execution tool. This can alter:

- Compiler options, Java target, annotation processing.
- Test discovery, JUnit provider, forked JVM, and report files.
- Resource processing, manifests, or ServiceLoader metadata.
- Packaging, artifact classifiers, and generated POMs.
- Maven/JDK version prerequisites.

Therefore, do not bundle a plugin upgrade into a PR upgrading Commons Lang just because `display-plugin-updates` reported a newer version. Put it in a separate change, pin the plugin version, and run the full lifecycle including `verify` and artifact smoke tests.

### Enforcer to Detect Conflicts

Maven Enforcer has rules such as **`requireMavenVersion`**, **`requireJavaVersion`**, **`dependencyConvergence`**, and **`requireUpperBoundDeps`**.

- `dependencyConvergence`: checks that dependency paths do not ask for conflicting versions of the same artifact per configuration.
- `requireUpperBoundDeps`: checks that resolved versions are not lower than versions requested along dependency paths.

The two rules have different semantics. They **do not guarantee API/ABI compatibility**; investigate errors and test thoroughly rather than adding overly broad exclusions just to silence warnings.

## 16. Effective POM and Dependency Tree: Two Complementary Views

Maven constructs the effective model from child POM, parent chain, dependencyManagement/BOMs, pluginManagement, properties, and profiles.

Export effective POM:

~~~bash
mvn -B -ntp -pl :app help:effective-pom -Doutput=effective-app.xml
~~~

Inspect these sections specifically:

~~~text
project/version
project/parent/version
project/properties
project/dependencyManagement/dependencies
project/dependencies
project/build/plugins
project/build/pluginManagement
~~~

**Do not grep `commons-lang3` anywhere in the file and conclude the app runtime includes Commons Lang.** The string might sit only inside the managed catalog.

Evaluate a property in the demo project:

~~~bash
mvn -q -pl :app help:evaluate -Dexpression=commons-lang3.version -DforceStdout
~~~

Before the change:

~~~text
3.14.0
~~~

After changing the property:

~~~text
3.16.0
~~~

These expected stdout values reflect **the property configured in the demo** when Help Plugin succeeds. `effective-app.xml` is an observation artifact, not a source POM to hand-edit or commit.

### Dependency Mediation

Example graph:

~~~text
app
  |-- lib-a --> lib-c:1.4
  |-- lib-b --> lib-c:2.0
~~~

This is an **illustrative graph**. Maven uses rules such as nearest definition and dependencyManagement to pick versions in the effective model. Upgrading `lib-b` does not automatically guarantee `lib-c:2.0` is chosen at runtime. Inspect the **resolved tree** and verify the graph after building.

## 17. Parent, Project, Child: Classic Version-Sync Mistakes

If you only edit root:

~~~xml
<version>1.1.0-SNAPSHOT</version>
~~~

while leaving child as:

~~~xml
<parent>
    <groupId>vn.example.versions</groupId>
    <artifactId>version-control-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

the child may fail to resolve the local parent or fetch an older parent from the repository. That is why `versions:set` is helpful in reactors with a **shared project version**.

However, `versions:set` does not automatically update CI scripts, Docker tags, documentation, versions in JSON files, Helm charts, or external consumer references. After editing POMs, audit **specifically the places using the product's GAV** within allowed scope; never run context-free find-and-replace on all version strings.

If modules release independently or a parent is published before children, plan per-artifact migrations instead of forcing every module onto one version.

## 18. `versions:commit`, `versions:revert`, and Git Are Different

When POM-editing goals run with `generateBackupPoms=true`, Versions Plugin normally creates:

~~~text
pom.xml.versionsBackup
~~~

In a reactor, multiple backup files may exist corresponding to each modified POM.

- **`versions:commit`** removes backups created by the plugin. It **does not perform a Git commit**, does not review, does not test, and does not deploy.
- **`versions:revert`** restores POMs from remaining backups. It **can overwrite valid edits made after backup creation**.
- **Git revert/restore** operates on Git state and requires targeting the right paths/commits. Never run workspace-wiping commands just to roll back one version change.

Command when **intentionally accepting changes at the plugin-backup level**:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.22.0:commit
~~~

Command when **intentionally restoring backup POMs and certain no newer edits will be lost**:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.22.0:revert
~~~

A safe workflow: run one version-changing goal; check `git diff`; run `mvn clean verify`; if valid, clean up backups and open a PR; if invalid, roll back only that goal's changes without touching unrelated edits.

`-DgenerateBackupPoms=false` reduces backup files, yet is only appropriate when reliable Git/backups already exist. Beginners should keep backups and clean them up intentionally after review.

## 19. CI-Friendly Versions: The `${revision}` Case

Apache Maven supports special version placeholders such as:

~~~text
${revision}
${sha1}
${changelist}
~~~

An **alternative design** for the root POM, not applied simultaneously with the runnable POM above:

~~~xml
<version>${revision}</version>
<properties>
    <revision>1.1.0-SNAPSHOT</revision>
</properties>
~~~

Controllable from CLI:

~~~bash
mvn -Drevision=1.1.0-SNAPSHOT clean verify
~~~

Notes:

1. Do not use an arbitrary property like `${customVersion}` in `project/version` assuming Maven handles it like `${revision}`.
2. In multi-module builds, Maven guides using `${project.version}` when referencing sibling dependency versions in appropriate cases.
3. For Maven 3 CI-friendly POMs on `install/deploy`, study **Flatten Maven Plugin** so published POMs do not retain unresolved placeholders that break consumer resolution.
4. `versions:set` has specific semantics with literal versions; do not run it on `${revision}` without testing scope and effective model.
5. A solid versioning strategy must align local builds, CI, artifact publication, and consumers.

This lesson's main POM intentionally uses **literal `1.0.0-SNAPSHOT`** and a separate property for Commons Lang to clearly distinguish the two mechanisms.

## 20. SNAPSHOT, Release, and Publishing Conditions

Changing `1.0.0-SNAPSHOT` to `1.0.0` in the POM only edits a version string; it **does not automatically produce a complete release**.

A release must verify:

- Project/parent/child versions and internal dependencies are consistent.
- External dependencies/plugins use no disallowed SNAPSHOTs.
- Build runs on the right JDK/Maven, and tests and integration checks pass.
- JAR/WAR artifacts and generated POMs carry accurate GAV/metadata.
- SCM commit/tag points to the exact built source.
- Licenses, SBOM, artifact signing, checksums/provenance if required.
- Remote repository, credentials, release approvals, and rollback are controlled.

**`mvn deploy` writes to a remote repository**; it is not a harmless test command. Educational examples only need `verify` or intentional local `install`, never unapproved publishing.

## 21. End-to-End Version Change Workflow

~~~text
1. Choose goal and approved target version
2. Capture baseline: Git state, Maven/JDK, effective POM, dependency tree
3. Read release notes + minimum Java/Maven requirements
4. Create branch/worktree and identify allowed files
5. Execute one POM-modifying goal or manual edit
6. Inspect diff: which files, properties, or versions changed?
7. Run a fresh Maven invocation: clean verify
8. Check effective model and selected dependency graph
9. Smoke/integration test affected published artifacts
10. Check security/license/policy and quality gates
11. Review, merge/tag/publish per approved workflow
12. Keep ability to roll back just the version change and retain test evidence
~~~

Do not perform bulk updates when CI is red for an unknown reason. Find the root cause first: missing artifact, broken parent resolution, too-old JDK, classpath conflict, or changed library behavior.

## 22. Verification Matrix by Version Change Type

| Verification | Project Version | Parent Version | Dependency Version |
| --- | --- | --- | --- |
| Git diff POM | **Mandatory** | **Mandatory** | **Mandatory** |
| Child parent/internal references | **Critical** | When parent is internal | When sibling dependency changed |
| Effective POM | Yes | **Critical** | **Critical** |
| Dependency tree | If graph changed | **Critical** | **Mandatory** |
| Plugin/JDK prerequisites | Possible | **Mandatory** | Per release requirements |
| Unit tests | Yes | Yes | **Mandatory** |
| Integration/contract tests | Per release policy | Per scope of inherited changes | Per API/ABI surface |
| Artifact/version metadata | **Mandatory** | If packaging/plugins changed | If runtime deps changed |
| Security/license review | Per policy | Per inherited deps/plugins | Per new dependency |
| Rollback plan | **Mandatory** | **Mandatory** | **Mandatory** |

Testing depth depends on the product. A unit test on `StringUtils.upperCase` does not cover reflection, serialization, network integration, or service loaders in a real app.

## 23. Common Errors After Bumping Versions

| Symptom | Possible Cause | Check/Fix |
| --- | --- | --- |
| `Non-resolvable parent POM` | Parent GAV missing, wrong repository, or mismatched `relativePath`. | Inspect `<parent>`, repository settings, and parent artifact. |
| `dependencies.dependency.version is missing` | Actual dependency lacks version/direct management. | Inspect effective dependencyManagement and dependency identity. |
| Child still uses old version | Root edited but child `<parent><version>` not synced. | Run `versions:set` on the right reactor, check diffs of all child POMs. |
| App still resolves old Commons Lang | Edited unreferenced property, or child/profile override. | Run `help:evaluate`, effective POM, dependency tree. |
| `dependency:tree` fails to resolve core | Standalone goal run before sibling artifact installed/resolved. | Build/install in sandbox or run appropriate reactor goals. |
| Unit tests pass yet runtime throws `NoSuchMethodError` | Runtime classpath differs from test classpath, binary incompatibility. | Inspect packaged JARs, dependency graph, integration tests. |
| `UnsupportedClassVersionError` | New dependency requires newer Java than runtime. | Check minimum Java, bytecode/JVM target, and policy. |
| `versions:update-parent` jumps major unexpectedly | Unbounded `parentVersion` range. | Specify exact version or approved range; roll back. |
| Enforcer dependency convergence fails | Transitive paths request different versions. | Analyze each dependency path; do not blindly disable the rule. |
| Test discovery changes after parent bump | Inherited Surefire/JUnit/plugin versions/config changed. | Compare effective plugin config and surefire-reports. |
| `versions:revert` erases newer edits | POM was edited after backup creation. | Do not revert blindly; roll back the specific owned patch. |
| `versions:commit` ran yet Git has no commit | Confused backup commit with Git commit. | Check `git status`, review, create a separate Git commit. |
| JAR filename/upload has wrong version | CI script hardcoded old name; package metadata unchecked. | Inspect artifact GAV/classifier and publish selection. |
| One-line BOM change breaks multiple modules | BOM pulls in many new managed versions. | Compare before/after effective POM + dependency tree per module. |
| Local build passes, CI fails | Local `.m2` has different artifacts, JDK/version, or active profile. | Verify `mvn --version`, repositories, and CI profiles/caches. |

**Do not conclude “Versions Plugin is broken” just because the build fails after bumping a version.** The POM-editing goal may have done its job accurately while the target version is incompatible. Separate text/version editing errors from dependency resolution and runtime errors.

## 24. Exercise A — Synchronized Project Version Bump

1. Create the three POMs and four Java classes as in Section 6.
2. Run baseline `mvn -B -ntp clean verify`.
3. Run `versions:set` with `1.1.0-SNAPSHOT` on a test branch.
4. Diff the root and both child POMs with `git diff`.
5. Check each child's parent reference, plus project version and internal dependency in `app`'s effective POM.
6. Re-run `mvn clean verify`.
7. Search for any hardcoded artifact/version names outside POMs (if present) that the plugin did not update.
8. Practice rolling back only the version-change patch without deleting other source edits.

**Question:** why is editing only the root version insufficient if a child still has `<parent><version>1.0.0-SNAPSHOT</version></parent>`?

## 25. Exercise B — Upgrading a Dependency via Property

1. Return to a clean baseline (do not mix with the project version exercise).
2. Choose Commons Lang `3.16.0` after reviewing changes vs. `3.14.0`.
3. Use `versions:set-property` to update only `commons-lang3.version`.
4. Verify `junit.version`, project version, and plugin versions remain unchanged.
5. Run `mvn clean verify`.
6. Use `help:evaluate` to confirm the property.
7. Use `dependency:tree` to confirm the **selected** Commons Lang version in `app`.
8. Optionally run `App.main` in the sandbox and verify **APP: CORE READY**.
9. Note which real-application API/integration paths remain uncovered by unit tests.

**Question:** why does `dependencyManagement` containing Commons Lang not put it on the classpath of a child that does not declare Commons Lang?

## 26. Exercise C — Bounded External Parent Upgrade

A hypothetical project uses `vn.example.build:team-parent:2.4.0`, and the approved target is 2.5.x:

1. Verify the parent artifact actually exists in a trusted repository.
2. Upgrade specifically to `2.5.0` via manual edit, or use Versions Plugin with range `[2.5.0,2.6.0)` if policy allows any patch in that range.
3. Inspect Git diff; do not upgrade unrelated project dependencies.
4. Compare effective POM before/after for inherited plugin/dependency changes.
5. Run the full lifecycle and required integration/smoke tests.
6. Verify minimum JDK/Maven requirements.
7. Review with the build platform owner and record a rollback plan.
8. Never use unbounded `update-parent` or `skipResolution=true` just to grab a seemingly newer version.

**Question:** why can a single parent version line in Git diff cause dozens of changes in build/selected dependency versions?

## 27. Checklist Before Merging a Version-Upgrade PR

1. Target version is approved and available from a trusted repository.
2. Project, parent, dependency, BOM, and build plugin are clearly distinguished.
3. No edits outside the agreed scope.
4. Child parent versions and sibling dependency references align when sharing a project version.
5. `dependencyManagement` is not confused with actual dependencies.
6. The right source property managing the upgraded library's version is updated.
7. Effective POM confirms the intended inherited configuration.
8. Dependency tree confirms resolved versions and a sound transitive graph.
9. Maven/JDK prerequisites remain satisfied.
10. Scoped unit/integration/artifact smoke tests pass.
11. Git diff contains no accidental POM edits or leftover backup junk.
12. Rollback does not discard unrelated work.
13. `versions:commit` is not confused with a Git commit.
14. No unapproved automatic bumps to `latest`/major.
15. SNAPSHOT/release coordinates match the target environment.
16. Security/license/compatibility evaluated per policy.
17. Release scripts, artifact names, SCM tags, and CI config checked.
18. Not published before review and verification results.
19. Upgrade record documents before/after, scope, tests, and unverified areas.
20. Build is reproducible from a fresh checkout with the documented Maven/JDK.

### Conclusion

**Controlled Maven version updates are not a single string-replacement step.** For project versions, use `versions:set` and verify parent/child/internal references; for external parents, pick an exact version or bounded range and check the effective POM; for property-managed dependencies, use `versions:set-property`; for literal dependencies, edit directly or use `versions:use-dep-version` on the targeted artifact.

`display-*` goals help discover candidates but **do not decide compatibility**. After every POM edit, **read `git diff`, build in a new Maven invocation, check effective POM/dependency tree, run tests, and prepare a rollback**. Parents/BOMs can have broad ripple effects; plugin versions can alter build behavior; dependency versions can change APIs or minimum runtime requirements. Publish only once these impacts are verified and approved.

### Official Documentation and References

- [MojoHaus Versions Maven Plugin — Overview](https://www.mojohaus.org/versions/versions-maven-plugin/)
- [MojoHaus Versions Plugin — versions:set](https://www.mojohaus.org/versions/versions-maven-plugin/set-mojo.html)
- [MojoHaus Versions Plugin — versions:set-property](https://www.mojohaus.org/versions/versions-maven-plugin/set-property-mojo.html)
- [MojoHaus Versions Plugin — versions:update-parent](https://www.mojohaus.org/versions/versions-maven-plugin/update-parent-mojo.html)
- [MojoHaus Versions Plugin — versions:use-dep-version](https://www.mojohaus.org/versions/versions-maven-plugin/use-dep-version-mojo.html)
- [MojoHaus Versions Plugin — Update Parent Example](https://www.mojohaus.org/versions/versions-maven-plugin/examples/update-parent.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — CI-friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Enforcer Rules](https://maven.apache.org/enforcer/enforcer-rules/)
- [Maven Central — Commons Lang 3.16.0](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.16.0)
