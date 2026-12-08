# Reviewing POM Files After Automated Version Changes in Maven

## 1. Why Review POMs Even When the Tool Reports Success?

Running Maven Versions Plugin, Maven Release Plugin, dependency upgrade bots (Dependabot, Renovate), IDE refactorings, or CI scripts can modify one or more `pom.xml` files. A tool may **succeed at writing files** yet leave behind a configuration misaligned with release intent:

- Parent POM was bumped to `1.3.0-SNAPSHOT`, while a child POM still points to `1.2.0-SNAPSHOT`.
- An internal dependency uses a different version from the module currently in the Reactor.
- Compiler/test/build plugin was bumped to a version unsupported by the CI JDK or Maven runtime.
- A shared version property changed, unintentionally upgrading multiple dependencies at once.
- A BOM was upgraded, shifting **indirectly managed** dependency versions without any visible version diff inside individual `<dependency>` blocks.
- A release command also modified `<scm><tag>`, committed/tagged Git, or moved to the next development version.
- The tool reformatted too much XML, obscuring meaningful changes.
- Backup files `pom.xml.versionsBackup` remain after a version bump.
- The project compiles locally thanks to a stale cache, yet a fresh build from source fails in CI.

This Knowledge lesson belongs to the **Version Management** topic. Its focus is not “how to get the latest version at all costs”, but **verifying that tool-applied POM edits match the intended scope, target the right coordinates, and do not break the build contract**.

After this lesson, you will be able to:

1. Identify POM sections affected by project, parent, dependency, plugin, property, BOM, and SCM versions.
2. Review edits using `git status`, `git diff`, `git diff --check`, distinguishing tracked vs. untracked files.
3. Understand the backup, `versions:revert`, and `versions:commit` mechanics of Versions Maven Plugin.
4. Cross-check parent, modules, and internal dependencies in the Reactor after a version bump.
5. Inspect `dependencyManagement`, `pluginManagement`, imported BOMs, profiles, and build extensions.
6. Confirm a valid Maven model via `validate`, `help:effective-pom`, `help:evaluate`, `dependency:tree`, and build/test.
7. Practice on Java 17 with a root aggregator and two modules `core`/`app`, bumping `1.2.0-SNAPSHOT` to `1.3.0-SNAPSHOT` and reviewing the result.
8. Recognize special changes from Maven Release Plugin so a routine version bump is not confused with release tagging/committing.
9. Write a QA checklist for pull requests or CI jobs with automated version updates.

Examples use Maven 3.x, Java 17, and Maven Versions Plugin `2.21.0`. The plugin version is stated explicitly for reproducibility, not as a requirement that real projects must use that exact version; check release notes and compatibility with your environment.

## 2. Start by Identifying Which Tool Modified the POM

Not all versioning tools share the same scope or side effects:

| Tool / Action | Possible Edits | Review Notes |
| --- | --- | --- |
| `versions:set` | `<project><version>` and matching references in related modules. | Check parent/child/dependency versions, backups, and module selection. |
| `versions:update-parent` | `<parent><version>`. | Verify the new parent exists, check child model and inherited changes. |
| `versions:update-properties` | Version properties linked to artifacts. | One property may be shared widely, causing broad impact. |
| `versions:use-next-releases` / `use-latest-releases` | Specific dependency versions. | “Next” and “latest” can differ; compatibility must be verified. |
| `versions:update-child-modules` | Attempts to fix mismatched parent references in child POMs. | Not a cure-all for every dependency/parent error. |
| Maven Release Plugin `release:prepare` | Release/development version, SCM metadata, Git commits/tags. | Mutates SCM, not just XML. |
| Dependabot/Renovate | Dependency/plugin/BOM/property version bumps in PRs. | Check release notes, policies, lock/integration impacts. |
| IDE refactoring or CI script | Version tags, properties, and sometimes other XML formatting. | Verify every changed line instead of trusting the tool's name. |

**Working rule:** before accepting, know the **actual command**, **plugin/tool version**, **working directory**, **root aggregator**, **modified files**, and **intended target version**.

Example command:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.21.0:set -DnewVersion=1.3.0-SNAPSHOT
~~~

This is a **POM-modifying goal**. Unlike read-only inspection commands:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

The second command does not aim to edit source POM files, though it writes an output file; place generated reports in an appropriate location and do not accidentally commit them.

## 3. Where Versions Live in a POM

A POM does not have just a single `<version>`. In an abbreviated example:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>company-parent</artifactId>
        <version>2.1.0</version>
    </parent>

    <groupId>dev.example</groupId>
    <artifactId>billing-service</artifactId>
    <version>1.2.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <junit.version>5.11.4</junit.version>
        <jackson.version>2.17.2</jackson.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>${jackson.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**This is a POM fragment for explanation, not a complete runnable POM**: it lacks full namespaces/XSD and declares no source files. Locations to distinguish:

- `/project/version`: current project version, when not inherited from parent.
- `/project/parent/version`: **parent project** version, not automatically equal to project version.
- `/project/dependencies/dependency/version`: directly declared dependency version.
- `/project/dependencyManagement/dependencies/dependency/version`: managed version; can alter effective resolution even when `<version>` is omitted at usage sites.
- `/project/build/plugins/plugin/version`: version of an executed build plugin.
- `/project/build/pluginManagement/plugins/plugin/version`: managed plugin version.
- `/project/properties/*`: property potentially referenced in many places, including plugins/BOMs.
- `/project/profiles/profile/...`: configuration activated only in certain environments; overlooking profiles is a common review bug.
- `/project/reporting/plugins/...`: reporting plugin versions, if reporting is configured.

A tool editing `<version>` at location A does not necessarily update `<version>` at B. What gets touched depends on the goal, arguments, and how tags were declared.

### Read XML by Parent–Child Hierarchy, Not Raw Text Strings

Given:

~~~xml
<parent>
    <version>2.1.0</version>
</parent>
<version>1.2.0-SNAPSHOT</version>
~~~

changing `parent.version` to `2.2.0` does not mean the project itself changed version. Likewise, changing `junit.version` does not change `project.version`.

**Never run blind find-and-replace on string `1.2.0` without XML context**; you may inadvertently alter descriptions, plugin versions, BOMs, or unrelated paths.

## 4. Before–After Review Workflow Using Git

If the project uses Git, establish a clear baseline before running version-modifying tools.

### 4.1. Check State Before Editing

~~~bash
git status --short
git diff --check
git diff -- pom.xml
~~~

Ideally there are no unrelated modifications. If the working tree is already dirty, **do not ignore existing edits**: separate them into a commit/branch or record the baseline so you do not attribute every diff to the tool.

A safe approach on a dedicated branch:

~~~bash
git switch -c chore/review-maven-version
~~~

Use this command only if the branch name does not already exist and you have permission to create branches. **You are not required** to use that exact name, nor should you run it on a release branch if team policy forbids it.

### 4.2. Run the Version-Modifying Tool Once

Example (only on a demo project or prepared branch):

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.21.0:set -DnewVersion=1.3.0-SNAPSHOT
~~~

Then:

~~~bash
git status --short
git diff --stat
git diff --check
git diff -- pom.xml core/pom.xml app/pom.xml
~~~

If the tool edited multiple files, `git diff --stat` shows the scale before reading details. `git diff --check` catches certain whitespace issues such as trailing whitespace, though **it does not validate XML/POM correctness**.

### 4.3. Read the Diff Against Intent

When the goal is solely to bump the project version from `1.2.0-SNAPSHOT` to `1.3.0-SNAPSHOT`, expected edits include:

~~~diff
-    <version>1.2.0-SNAPSHOT</version>
+    <version>1.3.0-SNAPSHOT</version>
~~~

in the root POM; child POMs normally need their parent reference updated:

~~~diff
     <parent>
         <groupId>dev.example</groupId>
         <artifactId>pom-review-demo</artifactId>
-        <version>1.2.0-SNAPSHOT</version>
+        <version>1.3.0-SNAPSHOT</version>
     </parent>
~~~

If you also see `junit.version` bumped, plugin versions changed, SCM URLs modified, or hundreds of formatting lines altered, ask **was the tool actually authorized to touch those sections?** Never treat every automated diff as valid by default.

### 4.4. Distinguish Tracked and Untracked Files

By default, `git diff` compares **unstaged changes in tracked files**. It will not show the contents of **untracked backup** files or new files generated by a plugin.

Use:

~~~bash
git status --short
git ls-files --modified
~~~

If changes have already been staged, also inspect:

~~~bash
git diff --cached -- pom.xml core/pom.xml app/pom.xml
~~~

Do not read only `git diff` when all edits are staged: the output will look empty even though the POM differs from `HEAD`.

### 4.5. View All Changes Relative to the Baseline Commit

When needing to review both staged and unstaged changes:

~~~bash
git diff HEAD -- pom.xml core/pom.xml app/pom.xml
~~~

This assumes the repo has a valid `HEAD` commit. On a brand-new `git init` repo with no commits yet, create an appropriate baseline first; never run a command that wipes files to “clean” the workspace.

**Reviewer rule:** know the exact files changed, lines changed, why they changed, and how those differences were verified.

## 5. Using Maven Versions Plugin in a Controlled Manner

Versions Maven Plugin belongs to group `org.codehaus.mojo`. In our examples, we invoke the goal using full plugin coordinates:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.21.0:set -DnewVersion=1.3.0-SNAPSHOT
~~~

This syntax pins the exact plugin version instead of depending on whichever version Maven's `versions` prefix resolves to.

### What Does `versions:set` Affect?

The `set` goal is designed to change the current project's version and propagate the change to matching child modules per configuration. Key parameters:

| Parameter | Meaning |
| --- | --- |
| `newVersion` | Target version to set, e.g., `1.3.0-SNAPSHOT`. |
| `generateBackupPoms` | Whether to create backup POMs before modifying; defaults to `true` in plugin 2.21.0. |
| `processAllModules` | Processes all modules in scope instead of only those matching the initial coordinate selection; use cautiously in reactors with independent versions. |
| `updateMatchingVersions` | Whether to update matching explicit version declarations in child modules; defaults to `true` per goal docs. |
| `processParent` | Whether to consider parent references when updating. |
| `processDependencies` | Whether to consider related dependency references. |
| `processFromLocalAggregationRoot` | Whether to start from an appropriate local aggregator root. |

Do not assume `processAllModules=true` is “always safe and always needed”: in repositories with independently versioned modules, blanket edits can violate release policy. If only one module is versioned separately, verify selection, aggregation, and commit diff instead of applying a broad flag.

### `versions:update-properties` Is Not `versions:set`

`update-properties` checks for updated versions on properties linked to artifacts and can edit multiple properties at once. Example:

~~~xml
<properties>
    <junit.version>5.11.4</junit.version>
</properties>
~~~

if this property is referenced in a test dependency, the tool can propose/write a newer version based on metadata and rules. However, **you cannot assert a single fixed output version**: it depends on repository metadata, excludes, version rules, snapshots, and execution time.

After running property-updating commands, inspect **every usage of `${junit.version}`**, not just one line in the root POM. A property shared by multiple dependencies/plugins can change several build paths.

### `versions:update-parent` Does Not Guarantee the New Parent Is Compatible

If the tool edits parent:

~~~diff
 <parent>
     <groupId>dev.example</groupId>
     <artifactId>company-parent</artifactId>
-    <version>2.1.0</version>
+    <version>2.2.0</version>
 </parent>
~~~

you must check:

- Does parent POM 2.2.0 resolve via `relativePath`/repositories?
- Did `dependencyManagement`, `pluginManagement`, enforcer rules, or active profiles change?
- Did Java release, Surefire/JUnit provider, or packaging plugins change?
- Does the new parent require a higher Maven/JDK version?
- Did repositories, `distributionManagement`, or credential sources change?

Reviewing the **effective POM after the update** exposes inherited configurations that the child POM does not show directly.

### `versions:use-next-releases` and `use-latest-releases`

“Next” is the next release version per the comparison policy; “latest” is the highest release version selected per metadata/rules. These terms **do not guarantee semantic versioning compatibility**, especially for libraries that do not follow SemVer or introduce major breaking changes.

Never run latest-release upgrade goals automatically across production builds without review: compiler APIs, plugin parameters, test providers, JDKs, or runtime classpaths may change.

### When to Use `versions:update-child-modules`?

A special case: the root aggregator/parent is already at a new version, while a child POM's `<parent><version>` still points to the old version, preventing Maven from assembling the model. Versions Plugin provides `update-child-modules` to help fix this kind of inconsistency.

Yet it **does not replace review**: the tool cannot tell whether a child intentionally pins an older parent version or is an independently released project. Before running it, compare the root POM with every child and confirm the intended parent relationship.

## 6. Backup POMs, `versions:revert`, and `versions:commit`

Per Versions Maven Plugin 2.21.0 documentation:

- `generateBackupPoms=true` (default for `versions:set`) creates files named `pom.xml.versionsBackup` alongside modified POMs.
- `versions:revert` restores POMs from remaining **original backups**.
- `versions:commit` **removes backup POMs**, essentially accepting edits at the plugin layer.
- **`versions:commit` is NOT `git commit`**. New POMs remain uncommitted changes in Git.

### Safe Workflow When Using Backups

~~~text
POM version 1.2.0-SNAPSHOT
              │
              ▼
       versions:set
              │
              ├── new pom.xml: 1.3.0-SNAPSHOT
              └── pom.xml.versionsBackup keeps original
                       │
           Review diff + build/test
                       │
             ┌─────────┴────────┐
             ▼                  ▼
          Accept              Undo
      versions:commit        versions:revert
      deletes backup         restores backup
             │                  │
      Git review/commit      Git status/diff
~~~

Explicit goal syntax:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.21.0:commit
~~~

and:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.21.0:revert
~~~

**These two commands are mutually exclusive choices based on QA results—do not run them back-to-back “just to be sure”.** Once backups are committed/deleted, `revert` no longer has original backups to restore. If `generateBackupPoms=false`, do not expect `versions:revert` to restore non-existent backups.

### Backups Are Not a Version Control System

Backup POMs are convenient for a single Versions Plugin run, yet do not replace:

- Git commits/branches and change history.
- Pull request reviews.
- CI build/test results.
- Changelogs/release notes.
- Release tag state if Maven Release Plugin was used.

Do not add `*.versionsBackup` files to a Git commit. Before deleting them, confirm they belong to **the current operation** and are not important backups from an earlier edit; use `versions:commit`/`revert` in their proper context.

### What If a POM Was Manually Edited After Versions Plugin Created Backups?

`versions:revert` restores the backup, risking **overwriting subsequent edits** in the affected POMs. Never run revert blindly if important manual edits were made afterward. Inspect `git diff` first, save/separate edits you need to keep, and perform a controlled restoration.

Likewise, avoid `git reset --hard` or commands wiping all untracked files just to undo a version bump: they can destroy unrelated work in the workspace.

## 7. Hands-On Java 17 Project with Parent and Two Modules

Let's create a three-POM Maven project:

~~~text
pom-review-demo/
├── pom.xml
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/demo/core/Greeting.java
│       └── test/java/demo/core/GreetingTest.java
└── app/
    ├── pom.xml
    └── src/main/java/demo/app/Main.java
~~~

Roles:

- Root `pom.xml`: both **aggregator** (with `<modules>`) and **parent** to unify groupId/version and pluginManagement.
- `core`: Java library returning a greeting, with JUnit Jupiter tests.
- `app`: Java application depending on `core` built inside the Reactor.
- Both child POMs start with parent version `1.2.0-SNAPSHOT`.
- `app` uses `${project.version}` for the `core` dependency; after bumping, this expression automatically resolves to the new project version if POM relationships are intact.

### 7.1. Complete Root `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>pom-review-demo</artifactId>
    <version>1.2.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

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
                    <version>3.5.4</version>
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

Notes:

- Root packaging is `pom`; no application JAR is produced by root itself.
- `<modules>` points to `core` and `app` directories.
- Plugin versions reside in `pluginManagement`. Lifecycle goals of `jar` modules pick up these managed versions.
- Parent provides `junit.version`, yet only children declaring the JUnit dependency get it on their test classpath.
- XML namespace/XSD uses Maven POM model 4.0.0; subsequent POMs must maintain valid parent relationships.

### 7.2. Complete `core/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>pom-review-demo</artifactId>
        <version>1.2.0-SNAPSHOT</version>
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
~~~

The child has no `/project/version` of its own, so it **inherits version from the parent**. Still, the child declares `/project/parent/version` explicitly: after bumping the parent, you must check whether this version was updated accordingly.

### 7.3. Complete `app/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>pom-review-demo</artifactId>
        <version>1.2.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
~~~

`app` depends on `core` at the same project version. Using `${project.version}` helps when modules release under **a single shared version**. In repositories where modules release independently, do not force them onto this expression if the dependency actually needs another version.

### 7.4. `core/src/main/java/demo/core/Greeting.java`

~~~java
package demo.core;

public final class Greeting {
    private Greeting() {
    }

    public static String hello(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name is blank");
        }
        return "Hello " + name + " from core";
    }
}
~~~

Java 17 provides `String.isBlank()`. With `name="Maven"`, the method returns a fixed greeting.

### 7.5. `core/src/test/java/demo/core/GreetingTest.java`

~~~java
package demo.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTest {
    @Test
    void createsGreeting() {
        assertEquals(
                "Hello Maven from core",
                Greeting.hello("Maven"));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> Greeting.hello("   "));
    }
}
~~~

These are **two** JUnit Jupiter test methods. Surefire 3.5.4 discovers `*Test` names per convention and uses the JUnit Platform provider when the classpath matches.

### 7.6. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.core.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.hello("Maven"));
    }
}
~~~

Module `app` requires `core` on its compile/runtime classpath. Because the root aggregator lists both modules, Maven Reactor builds `core` before `app`.

### 7.7. Run Baseline BEFORE Changing Versions

From root `pom-review-demo`:

~~~bash
mvn --version
java -version
mvn -B -ntp clean verify
~~~

Expected:

- Maven builds root POM, `core`, and `app` in Reactor dependency order.
- `core` has **2 tests PASS**, `0 failures/errors/skipped`.
- `app` compiles `Main.java` via the `core` dependency.
- Build ends with `BUILD SUCCESS` if the Maven/JDK/repository environment is valid.
- `core/target/core-1.2.0-SNAPSHOT.jar` and `app/target/app-1.2.0-SNAPSHOT.jar` are produced by the lifecycle.
- Root `pom.xml` produces no JAR since packaging is `pom`.

**Do not treat the entire Maven console output as fixed stdout**: logs also include versions, timestamps, downloads, and paths.

Run the application using the output directories of both modules.

Linux/macOS:

~~~bash
java -cp "app/target/classes:core/target/classes" demo.app.Main
~~~

Windows PowerShell:

~~~powershell
java -cp "app\target\classes;core\target\classes" demo.app.Main
~~~

**Exact stdout of the Java program:**

~~~text
Hello Maven from core
~~~

Because both module JARs are thin JARs with no `Main-Class` manifest, the example deliberately uses `java -cp`. Do not assume `java -jar app/target/app-...jar` runs on its own.

## 8. Hands-On Version Change: `1.2.0-SNAPSHOT` → `1.3.0-SNAPSHOT`

Before running, ensure you are testing on an appropriate demo repo/branch. If using Git:

~~~bash
git status --short
git diff --check
~~~

Then run from root:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.21.0:set -DnewVersion=1.3.0-SNAPSHOT -DgenerateBackupPoms=true
~~~

**This goal edits POM files.** Do not run on a production repository unless the team has decided on the new version.

### 8.1. Expected Valid Changes to Look For

In root `pom.xml`:

~~~diff
-    <version>1.2.0-SNAPSHOT</version>
+    <version>1.3.0-SNAPSHOT</version>
~~~

In `core/pom.xml` and `app/pom.xml`, `<parent><version>` must point to the new root version when modules update together:

~~~diff
     <parent>
         <groupId>dev.example</groupId>
         <artifactId>pom-review-demo</artifactId>
-        <version>1.2.0-SNAPSHOT</version>
+        <version>1.3.0-SNAPSHOT</version>
         <relativePath>../pom.xml</relativePath>
     </parent>
~~~

Meanwhile, the `core` dependency in app POM has:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>core</artifactId>
    <version>${project.version}</version>
</dependency>
~~~

**This expression should stay unchanged**; its effective version becomes `1.3.0-SNAPSHOT` once `app` inherits the new parent. The tool does not need to rewrite the XML line to a new literal for the effective dependency version to update.

### 8.2. Why Inspect All Three POMs?

Reading only the root POM misses a child still pointing to the old parent. Reading only a child POM misses root being set to an unintended version or altered `pluginManagement`.

Run:

~~~bash
git status --short
git diff --stat
git diff --check
git diff HEAD -- pom.xml core/pom.xml app/pom.xml
~~~

In a repo with a baseline commit, you will see reviewable changes. Specifically look for:

- Root project version is `1.3.0-SNAPSHOT`.
- Both child `<parent><version>` elements are also `1.3.0-SNAPSHOT`.
- App dependency `core` uses `${project.version}` and resolves to the new version.
- `junit.version` remains `5.11.4`, since this operation only changes the **project version**.
- Plugin versions `3.13.0`, `3.5.4`, and `3.4.2` remain as intended.
- `<modules>core/app</modules>` had nothing added or removed unexpectedly.
- No unexpected changes to `groupId`, `artifactId`, `packaging`, or source code.
- No unrequested SCM changes; `versions:set` is not a release-prepare command.
- `*.versionsBackup` files may exist per backup config; do not treat them as release source files.

**If child versions were not updated**, do not ignore the issue just because the command exited 0. Check goal parameters, aggregator/module scope, actual inheritance, and consider the purpose of `update-child-modules`; do not blindly run replacement commands in repos with custom setups.

### 8.3. Run Maven Validation and Build After Edits

~~~bash
mvn -B -ntp validate
mvn -B -ntp clean verify
~~~

Expected results:

- `validate` confirms Maven can parse the POMs and assemble the Reactor model for the new version.
- Build/tests compile cleanly; `GreetingTest` passes 2 test methods.
- Maven produces `core/target/core-1.3.0-SNAPSHOT.jar` and `app/target/app-1.3.0-SNAPSHOT.jar`.
- The build's Reactor summary shows modules at the same new version.
- Java stdout remains `Hello Maven from core` when run with the classpath from Section 7.

**Note:** `validate` does not guarantee dependency binary compatibility, test coverage, or absence of vulnerabilities. It is an initial POM validation step, not a substitute for `verify` and behavioral testing.

### 8.4. Accept Only After QA Completes

If the diff is right, effective POM is right, and build/tests pass, remove backups:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.21.0:commit
~~~

Then:

~~~bash
git status --short
git diff HEAD -- pom.xml core/pom.xml app/pom.xml
~~~

Once the Git diff is approved by reviewers, **Git commit is a separate step** per team workflow. `versions:commit` does not create a Git commit.

If the change **fails QA**, provided backups from that exact operation still exist and no later edits need preserving, you can run:

~~~bash
mvn org.codehaus.mojo:versions-maven-plugin:2.21.0:revert
~~~

Then inspect `git diff`/`git status` again to verify state. **Do not run both commit and revert as mandatory consecutive steps**: they are the two mutually exclusive accept/undo branches.

## 9. Inspecting `effective-pom`: Hidden Changes

A version edit declared in one POM can alter many **effective values** via inheritance, profiles, BOM imports, or plugin management. Reading the source POM is step one; the **effective POM** shows the Maven model after interpolation/inheritance/merging in the current context.

Basic command:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

In a multi-module reactor, verify **which module** the output file belongs to, or use appropriate project selection to inspect the right effective POM. Do not assume an effective POM generated at root fully represents every module.

Example inspecting the `app` module:

~~~bash
mvn -pl :app help:effective-pom -Doutput=app-effective-pom.xml
~~~

Maven Help Plugin writes the output relative to the selected project's base directory and plugin config; check the log for the exact file path. This file is **generated output**, not a source POM to hand-edit for version changes.

### What to Verify

In `app`'s effective POM:

- Effective project version = `1.3.0-SNAPSHOT`.
- Parent/version is accurate and resolvable.
- Dependency `dev.example:core` resolves to `1.3.0-SNAPSHOT`, even though source says `${project.version}`.
- Compiler Plugin receives Java release `17` and its managed version.
- Surefire/JAR plugin versions come from parent/pluginManagement.
- No unexpected repositories, active profiles, or exclusions.

Help Plugin can also evaluate a single expression:

~~~bash
mvn -q -pl :app help:evaluate -Dexpression=project.version -DforceStdout
~~~

With the demo and a proper runtime environment, the expected effective value is:

~~~text
1.3.0-SNAPSHOT
~~~

**This is the expression's value, not a promise that full command stdout will have zero log lines across every Maven/plugin version.** `-q`/`-DforceStdout` reduces noise, though some environments still print warnings or notices.

### Do Not Confuse Effective POM with Source Diff

- `git diff` shows **the exact XML lines modified by the tool**.
- `help:effective-pom` shows **the final configuration Maven uses**, including inherited/managed values.
- `dependency:tree` shows **dependency resolution** across the graph during Maven execution.

All three are needed when a version bump affects the dependency graph or plugin behavior.

## 10. Inspecting the Dependency Graph and Plugins

After changing versions, run for example:

~~~bash
mvn -pl :app -am dependency:tree
~~~

In the demo, `app` depends on `core` `1.3.0-SNAPSHOT`. The tree may also include `core`'s test dependencies depending on goal options and scopes when printing per-module trees.

A meaningful excerpt:

~~~text
dev.example:app:jar:1.3.0-SNAPSHOT
\- dev.example:core:jar:1.3.0-SNAPSHOT:compile
~~~

This is an **illustrative excerpt** of the dependency tree, not fixed full output. If the actual tree shows `core:1.2.0-SNAPSHOT`, parent/dependency/references may still be out of sync.

### Plugin Versions Must Also Be Checked

Maven plugins are unlike library dependencies: changing Compiler/Surefire/JAR/Resources/Assembly/Shade Plugin versions can alter goal parameters, defaults, compatibility, generated archives, and test providers.

When a tool bumps plugin versions, review:

- `build/plugins` and `build/pluginManagement`.
- `reporting/plugins` if present.
- Are executions and phase bindings still valid?
- Were any goals/parameters deprecated or changed in behavior?
- Do minimum JDK/Maven requirements of the new plugin match CI?
- Are there plugin-generated sources/resources/artifacts to verify?
- Is a plugin version declared in the parent yet overridden in a child?
- Are there differences between local profiles and CI profiles?

Do not judge a reactor-wide plugin upgrade solely from unit tests of one module. A packaging plugin may only execute at `package`/`verify`, which `mvn test` never reaches.

## 11. Reviewing Versions Managed via Properties and BOMs

A project often places a version in the parent:

~~~xml
<properties>
    <junit.version>5.11.4</junit.version>
</properties>
~~~

and uses it in a dependency:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>${junit.version}</version>
    <scope>test</scope>
</dependency>
~~~

If a tool edits `junit.version`, **every reference to that property** can change effectively at once. Review must answer:

1. Which POMs/modules use this property?
2. Is it used by both dependencies and plugins?
3. Is the new value compatible with Java, Surefire/JUnit engine, and the classpath?
4. Does a parent or active profile override the property differently?
5. Are there version coupling constraints between API and runtime/engine?

### BOM Import

In `dependencyManagement`, a BOM may be imported:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>example-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is a **BOM syntax snippet**, not a real dependency in Section 7's runnable project. When updating a BOM from version A to B, many managed dependency versions can change **without a direct diff line inside each `<dependency>`**.

Therefore, after upgrading a BOM:

- Read the BOM's changelog/compatibility policy.
- Compare `effective-pom` and `dependency:tree`.
- Check dependency convergence/duplicate versions if required by the system.
- Run compile/tests/integration tests for affected modules.
- Avoid using “Git diff changed only one line” as proof of zero risk.

### An Imported BOM Does Not Turn Every Entry into an Active Dependency

`dependencyManagement` governs versions and attributes when a dependency is used; it **does not automatically add** each managed dependency to the classpath. Thus, a BOM change may **have zero effect** on a module declaring none of its managed dependencies, yet heavily impact another module.

## 12. Reviewing Parent, Child, and Internal Dependencies in the Reactor

In multi-module Maven, the most common version-management failure is **internal coordinates falling out of sync** after a tool rewrites POMs.

Verification table:

| Relationship | Before | Expected After | If Wrong |
| --- | --- | --- | --- |
| Root project version | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` | `set` goal missed its target. |
| `core` parent version | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` | Parent fails to resolve or uses old model. |
| `app` parent version | `1.2.0-SNAPSHOT` | `1.3.0-SNAPSHOT` | Mismatch with aggregator parent. |
| `core` project version | Inherited from parent | `1.3.0-SNAPSHOT` | Child failed to inherit proper parent. |
| `app` project version | Inherited from parent | `1.3.0-SNAPSHOT` | Child has unintended explicit version. |
| `app` dependency `core` | `${project.version}` | Resolves `1.3.0-SNAPSHOT` | Intra-reactor dependency GAV mismatch. |

**Do not apply this table to projects intentionally using independent per-module versions.** When each module has its own release lifecycle, forcing all of them to one version can violate design even if Maven builds.

### When Parent Uses `relativePath`

Child POM in the demo:

~~~xml
<relativePath>../pom.xml</relativePath>
~~~

is the path to the parent in the checkout. If a tool edits `parent.version` to a version mismatched with the parent file, Maven can report a non-resolvable parent or mismatch.

If the parent truly lives in an external repository and not locally, `<relativePath/>` may be needed so Maven skips looking for a local parent by default; **do not arbitrarily insert `<relativePath/>` into the demo** because the parent sits at `../pom.xml`.

### Profiles Can Hide Bugs

For instance, a project has a `ci` profile overriding a version property; running `mvn validate` without activating `ci` is not enough. When production builds run `-Pci` or property activation, inspect the model and build **with the exact release profile**.

The demo defines no profiles; this guidance applies to real projects.

## 13. Maven Release Plugin: When the Tool Does More Than Edit POMs

Maven Release Plugin `release:prepare` normally performs far more than a simple version bump:

1. Checks SCM status and release readiness.
2. Checks SNAPSHOT dependencies per release rules.
3. Changes POMs to the release version, e.g., `1.2.0-SNAPSHOT` → `1.2.0`.
4. Adjusts `<scm>` information/tag per configuration.
5. Runs preparation goals/tests.
6. Commits the release POM state.
7. Creates an SCM tag.
8. Updates the working copy to the next development version, e.g., `1.3.0-SNAPSHOT`.
9. Commits the new development state.

This is the conceptual flow of a standard release; phases, configurations, and SCM implementations vary. Because release goals **can commit and tag**, never run `mvn release:prepare` directly in a real repo just to preview how POMs will change.

### Dry Run Before Releasing

Per official docs, you can run:

~~~bash
mvn release:prepare -DdryRun=true
~~~

in an authorized environment with the release plugin properly configured. A dry run generates simulated POMs like `pom.xml.tag` / `pom.xml.next` so you can review edits without committing/tagging like a real release.

**Do not treat “dry run” as an absolute guarantee of zero side effects** if the project has custom plugin hooks/scripts: inspect logs and config, and execute on an appropriate branch/checkout.

### What to Cross-Check After Release Tools

- Do the release version and next development version match policy?
- Did all module versions, parent references, and internal dependencies update together?
- Does `<scm><tag>` point to the expected release tag?
- Are any SNAPSHOT dependencies left in the release POM?
- Which Git commits/tags were created; were non-POM files altered?
- From which tag were artifacts built; how do release and development POMs differ?
- Are there backup/state files like `release.properties` or `pom.xml.releaseBackup` to handle per plugin lifecycle?
- If rolling back, are `release:rollback` and SCM policies required?

**Do not confuse `versions:revert` with `release:rollback`.** The two goals belong to different plugins, store different state, and have different side effects. Once a release pushes tags/commits to remote, local rollback does not necessarily undo remote changes; follow your organization's SCM/release process.

## 14. Unexpected Changes to Flag During Review

### 14.1. Overly Aggressive XML Reformatting

Tools can change whitespace, namespace formatting, indentation, or line endings. A large diff is not necessarily broken, yet it makes review harder.

Recommendations:

- Check `git diff --stat` and edits outside version tags.
- Separate formatting-only diffs from value changes.
- Avoid reformatting every POM at once if the ticket only asks for a version bump.
- Inspect changes to comments, profiles, repositories, licenses, and `distributionManagement`.
- Use an XML parser or Maven model validation instead of regex comparisons.

### 14.2. Build Output Timestamp

Some versions goals have parameters updating `project.build.outputTimestamp` for reproducible builds. If a tool modifies this property alongside the project version, confirm it matches project policy, especially when pipelines require reproducible artifacts.

Do not automatically flag an `outputTimestamp` diff as a bug, nor ignore it when release policy requires a fixed timestamp.

### 14.3. SNAPSHOT ↔ Release

Changing `1.2.0-SNAPSHOT` to `1.2.0` switches the project from development to release coordinates; this is not a simple file rename. Verify:

- Does the artifact repository forbid overwriting releases?
- Are the SCM tag and release notes aligned?
- Have module dependency versions dropped SNAPSHOTs per scope?
- Is CI testing the release artifact or a stale SNAPSHOT?

Do not blindly strip `-SNAPSHOT` across all POMs just because a Maven goal can do it.

### 14.4. Version Ranges or Dynamic Expressions

Dependency versions using ranges, legacy `LATEST`/`RELEASE`, or dynamic CI properties can resolve differently as metadata changes. Any tool rewriting these values must be checked via effective model, dependency tree, and reproducible build expectations.

Prefer explicit/governed versions per policy rather than overly dynamic coordinates where two builds from the same commit fetch different binaries.

### 14.5. Plugin Upgrade Changing Build Behavior

Bumping Compiler/Surefire/JAR/Resources/Shade Plugin can affect classfile target, test discovery, manifest, resource filtering, dependency shading, and archive contents. After a plugin upgrade, run the relevant phases: `mvn test` cannot substitute for `mvn package` when the affected plugin runs only at packaging.

### 14.6. Local vs. CI Discrepancies

A local build can PASS thanks to a local repository holding a SNAPSHOT from a previous commit. To catch this, run CI on a clean checkout and watch `-pl ... -am` for upstream reactor modules during selective builds.

Do not assume a dependency built from current source just because `mvn -pl :app package` passed; without `-am`, Maven may fetch an older locally installed artifact.

## 15. Practical Troubleshooting

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| `Non-resolvable parent POM` after bump. | Child `<parent><version>` mismatches root, or external parent missing from repo. | Compare parent coordinates, `relativePath`, and repositories. |
| App cannot resolve new `core` version. | App dependency still old, module missing from Reactor, or `-pl` ran without `-am`. | Check app POM, root modules, and use reactor `-am`. |
| Tool reports success yet Git diff is empty. | Version was already matching, file untracked, wrong root targeted, or changes staged. | Check `git status`, `git diff --cached`, command/working directory. |
| `pom.xml.versionsBackup` file present. | Versions Plugin creates backups by default. | Review POM before `versions:commit`/`revert`. |
| `versions:revert` fails to restore. | Backup missing/deleted or edits came from another plugin. | Check backups and Git history; never revert blindly. |
| `versions:commit` ran yet Git still shows edits. | Goal only deletes backups; does not commit to Git. | Run `git status` and separate Git commit workflow. |
| JUnit tests fail after updating properties. | JUnit API/engine/Surefire mismatch or behavioral change. | Inspect dependency tree, plugin versions, reports. |
| Compiler fails after changing only parent. | New parent altered compiler config or JDK requirement. | Inspect effective POM and Maven/JDK runtime. |
| `validate` PASSES yet `verify` FAILS. | Model parses cleanly, but compile/tests/packaging has issues. | Check failed goal/phase and reports. |
| Plugin reports an unexpected version. | Parent/pluginManagement/profile override. | Inspect effective POM for that module/profile. |
| One-line BOM edit changes many dependency versions. | Imported BOM governs transitive/managed versions. | Compare dependency tree and BOM release notes. |
| CI build PASSES using old library module. | Only consumer built; resolver used cached SNAPSHOT. | Run `-pl :app -am clean verify`. |
| POM also changed SCM tags. | Release Plugin or script altered release metadata. | Inspect `<scm>`, Git tags/commits, and release plan. |
| Hundreds of formatting lines changed. | XML rewriter altered indentation/line endings. | Check semantic diff; minimize formatting noise. |
| Module project version differs from parent unintentionally. | Child has explicit `<version>` or tool selected wrong scope. | Compare parent/project versions in each POM. |
| New `dependencyManagement` yet runtime misses class. | Managed dependency does not become an actual dependency. | Check `<dependencies>` and dependency tree. |
| Backups from multiple edits mixed together. | Ran multiple goals without committing/reverting previous run. | Isolate edits, inspect backups and Git state. |
| CI misses profile properties. | Local/CI profiles differ. | Re-run with matching `-P`/property activation. |
| Bumped to release version when SNAPSHOT intended. | Wrong `newVersion` or release workflow chosen. | Check policy/version; revert with the appropriate tool. |

## 16. PR Checklist After a Tool Modifies POMs

### Group A — Scope and Provenance

- [ ] Exact tool/goal, version, arguments, and working directory are known.
- [ ] Clear baseline Git commit/branch existed before changes.
- [ ] `git status --short` accounts for all relevant tracked/untracked files.
- [ ] `git diff --stat` and `git diff HEAD` match intended scope.
- [ ] No unrequested edits to source, CI, SCM, repositories, or plugins.
- [ ] Backup files checked; no accidental `*.versionsBackup` in the PR.

### Group B — POM Model

- [ ] Root project version matches plan; SNAPSHOT/release semantics understood.
- [ ] Child `<parent><version>` matches the corresponding parent.
- [ ] Inter-module dependencies use policy-compliant GAV/versions.
- [ ] Children with explicit `<version>` audited, not forced onto shared version if independently released.
- [ ] Version properties and all usages inspected.
- [ ] `dependencyManagement`, imported BOMs, and `pluginManagement` free of unintended changes.
- [ ] Profiles, repositories, build extensions, and reporting plugins reviewed where applicable.
- [ ] XML/POM valid; namespaces and encoding intact.
- [ ] `git diff --check` reports no whitespace errors needing fixes.

### Group C — Build Verification

- [ ] `mvn validate` PASSES with the right Maven/JDK.
- [ ] `help:effective-pom` of affected modules shows expected values.
- [ ] `dependency:tree` reveals no unintended version mismatches/duplicates.
- [ ] `mvn clean verify` PASSES on the current Reactor.
- [ ] Test reports have zero failures/errors and expected test count actually ran.
- [ ] For packaging/plugin upgrades, JAR/WAR artifacts and manifests/resources verified.
- [ ] If CI/release profiles exist, tested under matching profiles and environment.
- [ ] CI ran on a clean/representative checkout, not solely stale caches.

### Group D — Accept or Undo

- [ ] `versions:commit` used to delete backups only after QA, if Versions Plugin backup flow is used.
- [ ] If QA fails, controlled `versions:revert`/Git restore procedure known without deleting other work.
- [ ] Git commit/PR review handled as a separate step, not confused with `versions:commit`.
- [ ] If using Release Plugin, Git tags/commits/SCM and rollback policy verified.
- [ ] No automated deploy/release triggered merely because the version-bump tool succeeded.

## 17. Practice Exercises

### Exercise A — Classify Versions

Given:

~~~xml
<parent>
    <groupId>org.example</groupId>
    <artifactId>platform-parent</artifactId>
    <version>3.0.0</version>
</parent>
<artifactId>invoice-app</artifactId>
<version>1.4.0-SNAPSHOT</version>
<properties>
    <junit.version>5.11.4</junit.version>
</properties>
~~~

Answer:

1. Must project version and parent version be equal?
2. If a tool only updates `junit.version`, does the project coordinate change?
3. If a tool changes parent from `3.0.0` to `4.0.0`, is reading the effective POM necessary?
4. If `invoice-app` sits in a multi-module Reactor, why check internal module dependency versions?
5. Why is an empty `git diff` insufficient proof of no edits once the POM is staged?

**Answers:** project version and parent version need not match; bumping the JUnit property does not alter project coordinates; a new parent can alter inherited management so effective POM inspection is required; internal version mismatches can break Reactor resolution; for staged edits, inspect `git diff --cached` or `git diff HEAD`.

### Exercise B — Run Java 17 Multi-Module Demo

1. Create the root POM, `core/pom.xml`, and `app/pom.xml` as in Section 7.
2. Create `Greeting.java`, `GreetingTest.java`, and `Main.java` in the right packages/paths.
3. Run `mvn -B -ntp clean verify` and confirm 2 unit tests PASS.
4. Run Java from `target/classes`, verifying stdout `Hello Maven from core`.
5. Ensure a clear Git baseline, then run `versions:set` with `1.3.0-SNAPSHOT` as in Section 8.
6. Run `git diff HEAD -- pom.xml core/pom.xml app/pom.xml` and identify every version edit.
7. Inspect effective `app` project version and `core` dependency.
8. Re-run `mvn -B -ntp clean verify`; inspect the `*-1.3.0-SNAPSHOT.jar` filenames.
9. Practice `versions:revert` while backups still exist to confirm POMs revert to initial versions; **or** run `versions:commit` to accept—do not run both branches on the same run.
10. Explain why `versions:commit` is not equivalent to a Git commit/PR.

### Exercise C — Bumping a Property with Unintended Blast Radius

Parent POM has:

~~~xml
<properties>
    <shared.version>1.0.0</shared.version>
</properties>
~~~

Two dependencies use `${shared.version}` even though they do not belong to the same release train. A tool bumps the property to `2.0.0`. Do the following:

- List all modules/dependencies referencing the property.
- Verify whether version `2.0.0` exists and is compatible for **both**.
- If inappropriate, split into two clearly named properties instead of forcing them to share a version.
- Run effective POM, dependency tree, and tests on affected modules.
- Explain why inspecting a single diff line in the parent is insufficient to estimate scope.

### Exercise D — Analyzing Release Prepare

A build script runs `release:prepare`, changing root `pom.xml` and `<scm><tag>`, while creating a Git tag. State:

1. Which standard release steps may have executed?
2. Can `versions:revert` undo all Git commits/tags?
3. Which files/state and Git references must be inspected?
4. Why dry-run on a safe branch/checkout first?
5. How do you distinguish the release version from the next development SNAPSHOT?

## 18. Sample Team Review Template

When reviewing a “bump Maven versions” pull request, a reviewer might summarize:

~~~text
Goal:
  root + core + app: 1.2.0-SNAPSHOT -> 1.3.0-SNAPSHOT
  no changes to JUnit/plugin versions

Scope:
  pom.xml
  core/pom.xml
  app/pom.xml

Verified:
  Git diff: root version and child parent references aligned
  Effective POM app: project.version = 1.3.0-SNAPSHOT
  Effective dependency core = 1.3.0-SNAPSHOT
  Reactor build: core before app
  clean verify: PASS, core 2 tests PASS
  Java stdout: Hello Maven from core

Decision:
  APPROVE if no out-of-scope edits and matching CI PASSES
  REVERT/REVISE if missing child parent updates,
  unexpected dependency/plugin edits, or CI fails
~~~

This is an **expected conclusion template for the demo**, not logs captured from a specific workspace. In real projects, record the commit, PR, Maven/JDK versions, profiles, and CI run link for traceability.

## 19. Summary

**Version-changing tools automate POM edits, yet do not replace review responsibility over build and publication contracts.**

Reliable workflow:

~~~text
Know the tool/command and target version
                │
                ▼
Establish Git baseline / check working tree
                │
                ▼
Run version tool on the right project
                │
                ▼
Inspect git status + diff + backups
                │
                ▼
Check project/parent/dependency/plugin/property/BOM/SCM
                │
                ▼
Maven validate + effective POM + dependency tree
                │
                ▼
Maven clean verify + inspect artifact/runtime
                │
            ┌───┴────┐
            ▼        ▼
         Accept     Undo
    backup commit  backup revert
     + Git review  or controlled restore
~~~

Remember three core points:

1. **Versions in XML play multiple roles**; identify where edits happen and which effective values are impacted.
2. **`versions:commit` is not a Git commit**, and `versions:revert` does not roll back an SCM release.
3. **A PASSING build is necessary but insufficient**: you must still verify exact modules, exact versions, dependency graph, profiles, and published artifacts.

## Official Documentation

- MojoHaus Versions Maven Plugin — `versions:set`, parameters, and backups: https://www.mojohaus.org/versions/versions-maven-plugin/set-mojo.html
- MojoHaus Versions Maven Plugin — `versions:revert`: https://www.mojohaus.org/versions/versions-maven-plugin/revert-mojo.html
- MojoHaus Versions Maven Plugin — `versions:commit`: https://www.mojohaus.org/versions/versions-maven-plugin/commit-mojo.html
- MojoHaus Versions Maven Plugin — `versions:update-properties`: https://www.mojohaus.org/versions/versions-maven-plugin/update-properties-mojo.html
- MojoHaus Versions Maven Plugin — Fixing a Multi-module Build: https://www.mojohaus.org/versions/versions-maven-plugin/examples/update-child-modules.html
- MojoHaus Versions Maven Plugin — Advancing dependency versions: https://www.mojohaus.org/versions/versions-maven-plugin/examples/advancing-dependency-versions.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Guide to Working with Multiple Modules: https://maven.apache.org/guides/mini/guide-multiple-modules.html
- Apache Maven — Dependency Mechanism: https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Apache Maven — Maven Release Plugin (Prepare a Release): https://maven.apache.org/maven-release/maven-release-plugin/usage/prepare-release.html
- Apache Maven — Maven Release Plugin (Plugin Information): https://maven.apache.org/maven-release/maven-release-plugin/plugin-info.html
