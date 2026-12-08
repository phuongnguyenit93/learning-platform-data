# The Nearest Definition Rule and Declaration Order at Equal Depth in Maven

## 1. When Does Maven Have to Choose Between Multiple Versions?

Maven automatically collects the **transitive dependencies** of libraries declared in `pom.xml`. Because multiple libraries may depend on the same artifact at **different versions**, Maven must determine which version actually participates in the **dependency graph/classpath** of the project being built.

Imagine an application `app` using two libraries `lib-a` and `lib-b`:

```text
app
├── lib-a:1.0
│   └── shared-utils:1.0
└── lib-b:1.0
    └── shared-utils:2.0
```

This is a **conceptual diagram**, not artifacts claimed to exist on Maven Central. If both paths are allowed to propagate the dependency down to app, Maven must resolve the conflict between `shared-utils:1.0` and `shared-utils:2.0`.

The two fundamental rules described by Maven are:

1. **Nearest definition wins:** Maven selects the version on the **shortest dependency path** from the root project being built to that artifact.
2. **First declaration wins when depth is equal:** if candidate paths have the same number of edges/depth, the dependency declaration order determines which candidate is chosen first.

**Keep in mind:** Maven does not automatically choose the highest version number, the newest version, or the library version downloaded most recently. Judgment must be based on the **resolved dependency graph**, not on looking at individual version numbers in isolation.

This lesson is limited to **version mediation in the project's dependency graph**, not how Maven Compiler Plugin versions, plugin repositories, or the Maven runtime itself are resolved.

## 2. Three Terms You Must Distinguish

### 2.1. Direct Dependency

A dependency declared under `<project><dependencies>` in the current project's POM:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-a</artifactId>
        <version>1.0</version>
    </dependency>
</dependencies>
```

This is only an **illustrative POM snippet**. If `lib-a` is declared directly, the distance from `app` to `lib-a` is **one edge**, or **depth 1**.

### 2.2. Transitive Dependency

If `lib-a` also depends on `shared-utils`, the app project can receive `shared-utils` without declaring it itself:

```text
app                  depth 0
└── lib-a:1.0        depth 1
    └── shared-utils:1.0   depth 2
```

The path to `shared-utils` has two edges: `app → lib-a → shared-utils`. Maven reads the relevant POMs to build the tree; what actually goes onto the classpath also depends on `scope`, `optional`, `exclusions`, and other Maven rules.

### 2.3. Dependency Mediation

When an artifact has multiple versions requested through multiple paths, Maven mediates to choose a version for the dependency in that context. For example, the same `groupId/artifactId/type/classifier` with different versions can create a version conflict. Do not confuse **artifacts with different classifiers** or **different packaging types** with two versions of the same variant.

For standard JAR dependencies, the shorthand "same `groupId:artifactId`, different version" is sufficient for most introductory examples.

## 3. Rule #1 — Nearest Definition Wins

Consider a project named `A`:

```text
A
├── B:1.0
│   └── C:1.0
│       └── D:2.0
└── E:1.0
    └── D:1.0
```

There are two paths from `A` to `D`:

| Path | Number of Edges from A to D | Version of D Requested by That Path |
| --- | ---: | --- |
| `A → B → C → D` | 3 | `2.0` |
| `A → E → D` | 2 | `1.0` |

**Mediation result: `D:1.0` wins**, because it is closer to `A`: depth 2 is less than 3. The higher version number `2.0` does not help it win. Declaring `B` before `E` also does not help the longer path win: **depth is evaluated first; order is only the tie-breaker**.

This rule is commonly called **nearest wins** or **nearest definition** in Apache Maven documentation.

### How Is Depth Counted?

- Root project being resolved: depth 0.
- Dependency declared directly at the root: depth 1.
- Dependency of a direct dependency: depth 2.
- Dependency three hops away: depth 3.
- Compare paths to **the same artifact being mediated**, not total module counts or POM file length.

Note: "nearest" means **closest in the dependency graph**, not closest by directory path on disk, Java package structure, or Maven repository location. A dependency in a submodule does not automatically have depth 1 in every other project unless declared directly.

## 4. Rule #2 — At Equal Depth, First Declaration Wins

Consider another graph:

```text
A
├── B:1.0                 <- declared 1st in A
│   └── D:1.0             <- depth 2
└── E:1.0                 <- declared 2nd in A
    └── D:2.0             <- depth 2
```

Both versions of `D` are at **depth 2**. Neither can be chosen by "nearest" because they tie. Maven uses **declaration order** to mediate: the branch introduced earlier in the corresponding dependency order has the advantage.

In this diagram, `B` comes before `E` in `A`'s `<dependencies>`, so **`D:1.0` is selected**.

If you **only swap the order of the two direct dependencies in A's POM**:

```text
A
├── E:1.0                 <- now 1st
│   └── D:2.0             <- depth 2
└── B:1.0                 <- now 2nd
    └── D:1.0             <- depth 2
```

then **`D:2.0` is selected**, assuming the remaining paths, scopes, exclusions, and dependency management introduce no other changes.

This is why the order of `<dependency>` tags in `pom.xml` can sometimes **change the resolved version**, even though both versions of D exist in the same repository.

**Do not mistakenly think that "the dependency on the same XML line" or "the name earlier alphabetically" is preferred.** What is evaluated is **declaration/resolution order** when competing paths have equal depth.

### Illustration with XML Snippets

POM A with B before E:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-b</artifactId>
        <version>1.0</version>
    </dependency>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-e</artifactId>
        <version>1.0</version>
    </dependency>
</dependencies>
```

This is an **illustrative snippet**, not a full POM, and does not assert that `lib-b/lib-e` are published. Assuming `lib-b` pulls `shared-d:1.0` and `lib-e` pulls `shared-d:2.0` at the same depth, the version under the `lib-b` branch will win. Swapping the positions of the two dependency blocks can swap the result accordingly.

A large project may also have many intermediate branches and inherited dependencies; in that case, **do not deduce the result solely from the order of two lines in one POM**. Inspect the actual graph using Maven tools.

## 5. Why Shouldn't You Expect "Newest Version Wins"?

Maven **does not automatically use** the formula:

```text
selectedVersion = max(allCandidateVersions)
```

For example:
- B requests D version `5.0`, three edges away from A.
- E requests D version `4.0`, two edges away from A.
- Maven chooses `4.0` by nearest definition, even though `5.0` has a higher version number.

With two paths of equal depth, the lower version can still win simply because its branch was declared first. Moreover, Maven does not use download order in the local repository or "most recently appeared JAR file" as a tie-breaker.

This affects:
- **API compatibility**: code may compile against one version while runtime/classpath receives a different version than intended if configuration changes.
- **Upgrade safety**: bumping a direct library's version can alter its transitive dependencies, creating new conflicts.
- **CI reproducibility**: adding or reordering dependencies, changing a BOM/parent, or changing scope can alter the resulting dependency graph.
- **Maintainability**: if a module directly uses an API from a transitive library without declaring that dependency, the project becomes coupled to the internal structure of the intermediate library.

**Apache Maven recommendation:** if the project's source **directly uses** an API from a library, declare that dependency directly in the POM instead of relying indefinitely on transitive dependencies.

## 6. A Verifiable Real-World Example with Apache Commons

We use released versions and their POMs on Maven Central:

- `org.apache.commons:commons-configuration2:2.10.1` has a direct dependency on `org.apache.commons:commons-lang3:3.14.0`.
- `org.apache.commons:commons-text:1.11.0` has a direct dependency on `org.apache.commons:commons-lang3:3.13.0`.

Both branches lead to **commons-lang3**, but request **two different versions**.

Diagram of the test application when declaring `commons-configuration2` before `commons-text`:

```text
mediation-demo
├── commons-configuration2:2.10.1   <- direct dependency #1
│   ├── commons-lang3:3.14.0        <- depth 2
│   └── commons-text:1.11.0         <- also has another transitive path
│       └── commons-lang3:3.13.0    <- depth 3
└── commons-text:1.11.0             <- direct dependency #2
    └── commons-lang3:3.13.0        <- depth 2
```

This is a **conceptual diagram of the declared dependency paths**, not verbatim `dependency:tree` output after Maven prunes duplicate or conflicted branches. In the actual resolved tree, some nodes may be collapsed or omitted due to duplicate artifacts.

The two nearest competing paths to `commons-lang3` are both at depth 2:

- the `commons-configuration2` branch proposes `3.14.0`;
- the `commons-text` branch proposes `3.13.0`.

With the direct dependency order above, **Maven is expected to select `commons-lang3:3.14.0` by the first-declaration rule**.

When swapping the two direct dependencies (`commons-text` first, `configuration2` second), the expected result is `commons-lang3:3.13.0`. Both versions are real artifacts; however, **runtime compatibility of the dependency combination is not guaranteed by mediation rules alone**. This lab is intended to observe version resolution, not to recommend downgrading library versions in production.

## 7. Creating a Hands-On Java 17 Project: Equal-Depth Case

Create two files:

```text
mediation-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/example/mediation/App.java
```

### 7.1. Complete pom.xml — configuration2 First, text Second

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>mediation-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-configuration2</artifactId>
            <version>2.10.1</version>
        </dependency>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-text</artifactId>
            <version>1.11.0</version>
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

This is a **complete POM** for a Java 17 JAR project. Both dependencies have the default `compile` scope, so Maven will fetch the POMs/artifacts and resolve the appropriate transitive dependencies. They are used to **create an illustrative conflict**, not because the application needs to call APIs from both.

### 7.2. src/main/java/com/example/mediation/App.java

```java
package com.example.mediation;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Maven dependency mediation demo");
    }
}
```

The Java 17 code can run standalone because it does not call Apache Commons classes at runtime. This is intentional: the exercise measures **the version resolution result produced by Maven** via `dependency:tree`, not testing Commons Configuration/Text APIs when a transitive dependency is downgraded.

### 7.3. Run the Build and Observe

In the `mediation-demo` directory containing `pom.xml`:

```bash
mvn -version
mvn -B -ntp clean package
java -cp target/classes com.example.mediation.App
```

If the environment has JDK 17+ and Maven can download the plugins/artifacts, the typical build output is `target/mediation-demo-1.0.0.jar`. **Exact stdout** of the final `java` command alone:

```text
Maven dependency mediation demo
```

Do not confuse program stdout with Maven logs from `clean package`. To know which version Maven chose, **do not look at the Java line above**—run the dependency tree instead.

### 7.4. Inspect the Dependency Tree Using a Version-Pinned Goal

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
```

To focus only on `commons-lang3` and related paths:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -Dincludes=org.apache.commons:commons-lang3
```

To observe nodes omitted due to conflicts as well, in a Dependency Plugin version that supports `verbose`:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -Dverbose=true -Dincludes=org.apache.commons:commons-lang3
```

In the simplified output, look for a dependency with the corresponding coordinates:

```text
org.apache.commons:commons-lang3:jar:3.14.0:compile
```

That is the **identifier line of the artifact expected to be selected** with the POM in Section 7.1; indentation, tree prefixes, and `omitted for conflict with ...` lines depend on the mode and plugin version. **Do not treat the line above as the entire Maven stdout.**

If you need to save a report for before/after comparison, the Dependency Plugin supports:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -DoutputFile=tree-config-first.txt
```

After running the command, read `tree-config-first.txt` and find the entries related to `commons-lang3` and its parent branch.

## 8. Experiment: Changing Order to Observe the Tie-Break

Keep groupId/artifactId/version and all other sections unchanged. **Only swap the positions of the two `<dependency>` blocks** inside `<dependencies>` in the POM so that `commons-text` comes before `commons-configuration2`:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-text</artifactId>
        <version>1.11.0</version>
    </dependency>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-configuration2</artifactId>
        <version>2.10.1</version>
    </dependency>
</dependencies>
```

This is the **only replacement snippet** for `<dependencies>` in the Section 7.1 POM, not a standalone POM file. Do not append both new blocks after the old ones: doing so creates duplicate declarations for the same artifact and defeats the exercise.

Re-run:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -Dverbose=true -Dincludes=org.apache.commons:commons-lang3
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -DoutputFile=tree-text-first.txt
```

The expected result now selects:

```text
org.apache.commons:commons-lang3:jar:3.13.0:compile
```

**Explanation:** both branches request `commons-lang3` at depth 2, but `commons-text` is declared first, so the `3.13.0` request takes precedence. This demonstrates **first declaration wins when depth is equal**.

For a fair comparison, run both times with **the same Maven version, same settings/repositories, and identical POM except for order**. These commands may download uncached artifacts; download logs are not proof that a version was selected.

If the plugin displays something different from expected, check: did you edit the right `pom.xml`; is there `dependencyManagement`, a profile, a Maven extension, or an additional dependency; can those versions on Maven Central be resolved on the current network; and what is the actual result in the tree? **Treat the dependency tree as the primary evidence**, rather than forcing the data to match a diagram.

## 9. Experiment on Nearest Definition: Adding a Direct Dependency

In Section 8, `commons-lang3` appeared only transitively, at depth 2. To explicitly select the version, add a **direct** dependency for `commons-lang3` in the project's POM:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
```

Insert this snippet **inside `<dependencies>`** of the POM, alongside the existing direct dependencies. Do not insert it outside `<dependencies>`.

The competing paths then become:

```text
mediation-demo
├── commons-lang3:3.14.0             <- depth 1 (direct)
├── commons-text:1.11.0
│   └── commons-lang3:3.13.0         <- depth 2
└── commons-configuration2:2.10.1
    └── commons-lang3:3.14.0         <- depth 2
```

**Expected result: `commons-lang3:3.14.0` wins because depth 1 is smaller than 2.** At this point, the order between `commons-text` and `commons-configuration2` is no longer the tie-breaking factor for selecting the version of `commons-lang3`, because app directly requests version 3.14.0.

Run:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -Dverbose=true -Dincludes=org.apache.commons:commons-lang3
```

Look for the node `org.apache.commons:commons-lang3:jar:3.14.0:compile`. If `verbose` shows the eliminated branches, they will typically carry the corresponding conflict/duplicate annotations.

**Design note:** declaring a direct dependency solely to adjust a version is an understandable measure, but it can broaden the classpath scope. If the application does not use the API directly, multi-module systems generally prefer centralizing version management in `dependencyManagement` to avoid repetition.

## 10. How to Manage Versions Explicitly with dependencyManagement

When multiple modules share the need for a fixed version, you can declare it in a parent POM or the project POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a **configuration snippet** that must sit directly under `<project>` in a valid POM. For the lab POM in Section 7.1, place this block before `<dependencies>` or in an appropriate position in the POM; do not create two inconsistent `<dependencyManagement>` blocks.

Unlike `<dependencies>`:

- `dependencyManagement` defines **managed** versions/configurations for matching dependencies when Maven encounters them;
- merely putting an artifact in `dependencyManagement` **does not automatically add the artifact to the classpath**;
- when a matching transitive dependency is encountered, management configuration from the current project/parent can affect the resolved version, rather than relying purely on nearest/tie-break;
- a direct dependency that already declares an explicit version is a separate matter: you need to understand the precedence between direct declarations, management, and the effective POM, rather than assuming management silently overrides everything.

In the two-Commons-branches example, managing `commons-lang3:3.14.0` lets the project deliberately unify the version instead of accidentally depending on the order of two direct dependencies. Verify with `dependency:tree` after every change.

### BOM and Parent

A **BOM (Bill of Materials)** imported via `<dependencyManagement>` can provide consistent versions for many libraries. A parent POM can also pass inherited dependency management to child modules. Those mechanisms are generally more suitable than silently relying on "first declaration" in every module.

Example of importing a BOM using Maven structure (coordinates here are **illustrative only**, not a BOM asserted to exist):

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`scope=import` is only valid with type `pom` inside `dependencyManagement`; this **is not a runtime dependency of app**. After importing, the project uses managed versions according to Maven rules. To understand where a specific version comes from, use `help:effective-pom` together with `dependency:tree`.

## 11. Checking Results Properly with the Maven Dependency Plugin

Primary goal:

```bash
mvn dependency:tree
```

The short command usually works when Maven resolves the `dependency` prefix. In environments where tool versions must be pinned, use the full form:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
```

Useful options:

| Parameter | Purpose |
| --- | --- |
| `-Dincludes=org.apache.commons:commons-lang3` | Show only paths related to the artifact being analyzed |
| `-Dverbose=true` | Display omitted nodes as well in formats supported by the plugin |
| `-DoutputFile=dependency-tree.txt` | Write the dependency tree to a file |
| `-DoutputType=json` | Export in JSON format in Dependency Plugin versions that support it (from 3.7.0) |
| `-Dscope=compile` | Filter by scope during analysis |
| `-Dexcludes=...` | Filter out artifacts you do not want displayed in the report |

Example using plugin 3.10.0 to save output for easy comparison:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -Dverbose=true -DoutputFile=dependency-tree.txt
```

Some output formats may look similar to:

```text
[INFO] +- org.apache.commons:commons-configuration2:jar:2.10.1:compile
[INFO] |  \- org.apache.commons:commons-lang3:jar:3.14.0:compile
[INFO] \- org.apache.commons:commons-text:1.11.0:compile
[INFO]    \- (org.apache.commons:commons-lang3:jar:3.13.0:compile - omitted for conflict with 3.14.0)
```

This is an **abbreviated log example meant to show how to read it**, not a verbatim copy from a run; a real tree may include other dependencies, duplicate branches, and different formatting. The marker `omitted for conflict with ...` indicates a candidate was eliminated because another version won. The marker `omitted for duplicate` indicates an identical node was collapsed, not evidence of a new version conflict.

### How to Read the Tree in Order

1. Verify that the root artifact matches the project's `groupId:artifactId:version`.
2. Find all candidate paths for the dependency of interest; when normal output shows only the selected version, use `verbose` if you need to see eliminated nodes.
3. Count depth from root to artifact on each path **before** looking at order.
4. If depths differ: apply **nearest wins**.
5. If depths are equal: check dependency order and how the graph was formed.
6. Check `dependencyManagement`, parent/BOM, and transitive-limiting factors (scope, exclusions, optional).
7. Record the winning version, test API/compatibility, and only lock the version for CI once the combination is genuinely compatible.

Do not infer the selected version from a `"Downloading from ..."` line, because Maven may download the POM/metadata of another candidate and still omit that artifact from the resolved graph.

## 12. Why Can dependencyManagement and Scope Make Results Differ from a Diagram?

The two nearest/tie-break rules **do not operate on a static graph imagined by the reader**. Maven must build the graph from actual POMs and exclude dependencies that are not propagated according to the rules.

### 12.1. Scope

`scope=compile` is typically placed on the compile classpath and propagated through eligible dependencies. `scope=test` does not propagate transitively like compile. `provided` has its own restrictions. A branch in a library's POM might not appear as a compile branch in the root project, so you cannot assert that it is competing based solely on an intermediate library's XML snippet.

### 12.2. Optional

A dependency marked `<optional>true</optional>` in a library is generally not propagated as a required dependency to the consuming project. If the consuming project needs that API, declare it directly.

### 12.3. Exclusions

`<exclusions>` can remove a transitive dependency along **a specific dependency path**. Once a branch is removed, that branch's "candidate" no longer participates in mediation in the original way. An exclusion does not automatically add a replacement version, so it can cause `ClassNotFoundException` if the application still needs the excluded library.

XML structure illustration only:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>lib-b</artifactId>
    <version>1.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>shared-d</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

The snippet above does not specify a version in `<exclusion>`: Maven exclusions target the artifact group/identifier to be removed on that path, rather than simply "removing version 1.0 to automatically switch to 2.0".

### 12.4. Parent/BOM and dependencyManagement

A **managed** version from a parent/BOM can be applied to transitive dependencies before you observe the final tree. Therefore, if a theoretical diagram says "3.13.0 must win due to earlier declaration" but the dependency tree shows `3.14.0`, check whether the project already has management for `commons-lang3`.

## 13. Direct Dependencies and Reordering in a Team

There are cases where a developer adds a new dependency at the top of `<dependencies>`. Even without modifying any directly declared version, the new entry can introduce an **equal-depth transitive path** and alter the effective version.

For example:
- Previously the project received `shared-utils:1.0` via `lib-a`.
- Adding `lib-b` above it, where `lib-b` also pulls `shared-utils:2.0` at the same depth.
- The result can switch to `shared-utils:2.0` without directly touching `shared-utils` in the POM.

This leads to lessons for **code review**:
- Adding/reordering dependencies can be a build-behavior change.
- Do not alphabetically sort all dependencies with a script without comparing the graph before and after.
- If a module genuinely uses an API of a transitive artifact, declare it directly per Maven guidance.
- For multi-module organizations, use parent/BOM to synchronize important versions.
- When upgrading a library, run unit/integration tests because valid mediation does not prove binary/source API compatibility.

**Do not use "reordering until the build turns green" as a long-term versioning policy.** If a specific version is required, express it explicitly in the POM or version management and verify it.

## 14. Distinguishing Common Misleading Errors

| Observation | Common Misconception | Correct Action |
| --- | --- | --- |
| Maven picks `D:1.0` even though a branch asks for `D:2.0` | "Maven picks old versions at random" | Count depth, check nearest/tie |
| After swapping dependencies, the version changes | "POM order does not matter" | Check equal-depth tie and lock version explicitly if needed |
| Adding a direct dependency changes the version | "The repository prefers newly downloaded files" | A direct path has depth 1, beating deeper transitive paths |
| `dependency:tree` shows only one version | "Only one version exists across all POMs" | Maven mediated; use `verbose`/source POMs to see eliminated candidates |
| Two builds differ | "Maven chooses randomly" | Compare POMs, profiles, parent/BOM, Maven/plugin versions, settings, local repo |
| A branch is missing from the tree | "Maven lost the dependency" | Check scope, optional, exclusions, and duplicate paths |
| Library throws `NoSuchMethodError` at runtime | "Maven must have failed to download the dependency" | The winning version may not match the API; compare runtime classpath and graph |
| `mvn help:effective-pom` shows a managed version | "That is guaranteed to be the runtime version" | Effective POM is the model; use `dependency:tree` to inspect the resolved graph |
| Two direct `<dependency>` entries share GA with different versions | "Maven will safely use first declaration" | Never use duplicate dependency declarations; Maven may warn/error on the model |
| Artifact has a different classifier | "Those are two competing versions" | Identify type/classifier and dependency identity accurately |
| Plugin runtime uses a different version | "The app's nearest rule resolves plugin dependencies too" | Plugins have their own graph/classloader; inspect plugin configuration |

When encountering runtime errors like `NoSuchMethodError`, `NoClassDefFoundError`, or `ClassNotFoundException`, do not immediately blame mediation. However, a crucial diagnostic step is comparing **the version on the compile/test/runtime classpath** against the version of the library that requires that API.

## 15. Verification Workflow in CI and Multi-Module Projects

For a single-module project:

```bash
mvn -B -ntp clean verify
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree -DoutputFile=dependency-tree.txt
```

Practical steps:

1. Save the dependency tree output as a CI artifact when investigating version changes.
2. If you just upgraded a dependency, compare the before and after trees; watch for nodes with the same GA whose version changed.
3. For libraries directly used by code, declare a direct dependency and lock the appropriate version.
4. Use `dependencyManagement`/BOM for shared versions when multiple modules need alignment.
5. Run appropriate tests; tree results do not replace compatibility testing.
6. If you want CI to fail when the graph fails to converge, evaluate the Maven Enforcer Plugin with the **`dependencyConvergence`** or **`requireUpperBoundDeps`** rule according to project goals.

The two Enforcer rules have different meanings. `dependencyConvergence` checks version consistency across dependency paths; `requireUpperBoundDeps` checks constraints on the selected version against requested versions. Do not enable a rule without understanding its impact on the current dependency graph.

For a multi-module reactor:
- Each module has its **own root dependency graph**. The same artifact can be resolved to different versions across modules if their POMs/management differ.
- Running `mvn dependency:tree` from the reactor root can print multiple projects/modules; read the section for the module you are analyzing.
- If you need to inspect a specific module, use `-pl` or `-f` appropriate to the project layout, such as `mvn -pl :app dependency:tree` when the reactor has module `app`.
- Reactor build order and **depth in the dependency graph** are not the same concept; do not use module position in the logs to determine version mediation.

In CI, a sustainable solution is not just "works on my machine", but **a POM expressing the version policy and a re-verifiable dependency tree**.

## 16. Self-Check Questions

1. In the graph `A → B → C → D:2.0` and `A → E → D:1.0`, which version of D does Maven choose? Why?
2. In the graph `A → B → D:1.0` and `A → E → D:2.0`, if B is declared before E, which version wins?
3. If you swap the declaration order of B/E, but one path to D is deeper than the other, does the version necessarily change?
4. Why does the nearest rule not mean choosing the highest version?
5. When a project directly declares `commons-lang3:3.14.0`, why does a depth-2 transitive branch no longer win?
6. Why does `dependencyManagement` not automatically add a dependency to the classpath?
7. Which command is used to inspect the version chosen by Maven and the branches eliminated due to conflicts?
8. Why are `commons-configuration2:2.10.1` and `commons-text:1.11.0` well suited to illustrating a tie-break between two versions of `commons-lang3`?
9. If the build succeeds but runtime throws `NoSuchMethodError`, what can the dependency tree help investigate?
10. Why should dependency graph checks still be re-run when reviewing a PR that only "reorders dependencies"?

**Summary:** Maven prefers the version on the **dependency path closest to the project**; if depths tie, **the earlier-declared branch wins**. This is the default mediation mechanism, not a policy for picking the newest version or guaranteeing compatibility. For stable builds, inspect `dependency:tree`, directly declare libraries used directly, and manage versions with a parent/BOM when appropriate.

## Official Documentation and Original POMs for Verification

- [Apache Maven — Introduction to the Dependency Mechanism (Dependency Mediation)](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Dependency Plugin — dependency:tree goal](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html)
- [Apache Maven Enforcer Plugin — Dependency Convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html)
- [Apache Maven Enforcer Plugin — Require Upper Bound Dependencies](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html)
- [Apache Commons Configuration 2.10.1 — Published POM](https://central.sonatype.com/artifact/org.apache.commons/commons-configuration2/2.10.1)
- [Apache Commons Text 1.11.0 — Published POM](https://central.sonatype.com/artifact/org.apache.commons/commons-text/1.11.0)
