# Reading Branches Omitted for Conflict in Maven dependency:tree

## 1. The Problem: The Same Library Appears via Multiple Paths

When a Maven application depends on two different libraries, both may pull in a third library at **two different versions**. For example:

~~~text
my-app
├── first-route:1.0.0
│   └── shared-lib:1.0.0
└── second-route:1.0.0
    └── shared-lib:2.0.0
~~~

An application cannot normally load both `shared-lib:1.0.0` and `shared-lib:2.0.0` as two concurrently selected versions of a regular dependency. Maven needs **dependency mediation** to decide which version participates in the final dependency graph. The other version may appear in analysis output as **omitted for conflict with ...** — meaning *the branch declaring that version was excluded from the selected graph due to a conflict*.

A common confusion: **omitted does not mean Maven deleted the dependency declaration from the POM**, nor does it automatically mean that the dependency is broken, missing from the repository, or vulnerable. It refers to the decision of **selecting a single dependency node** when Maven constructs the graph.

This lesson focuses on how to **read omitted branches in `dependency:tree`**, trace the path that pulled in the unselected version, understand why Maven kept the winning version, and apply controlled version management measures.

After this lesson, you will be able to:

1. Distinguish the declared dependency tree from the Maven-mediated graph.
2. Accurately read structures and coordinates in `dependency:tree` output.
3. Interpret `omitted for conflict with ...`, `omitted for duplicate`, and other omission states.
4. Apply the **nearest definition wins** rule, and **first declaration wins** when depths are equal.
5. Identify the **conflicting branch**, the **selected version**, and its **exact path**.
6. Use `-Dverbose=true` with a supporting Maven Dependency Plugin version, along with `-Dincludes`/`outputFile`, to investigate.
7. Run a Java 17 example with two branches carrying two versions of the same library and observe runtime changes when dependency order changes.
8. Evaluate remediation options via direct dependencies, `dependencyManagement`/BOMs, exclusions, or upstream upgrades, and re-verify the result.

## 2. From GAV to the Dependency Graph

Each dependency typically has `groupId`, `artifactId`, and `version` (abbreviated **GAV**), and may also have `type`, `classifier`, `scope`, and `optional`.

For example:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>shared-lib</artifactId>
    <version>1.0.0</version>
    <scope>compile</scope>
</dependency>
~~~

Coordinates may be displayed in logs in the form:

~~~text
dev.example:shared-lib:jar:1.0.0:compile
~~~

Where:

- `dev.example`: groupId.
- `shared-lib`: artifactId.
- `jar`: artifact type.
- `1.0.0`: version.
- `compile`: the Maven scope used for the resolved dependency.

Do not include `scope` in the artifact file identity label; scope governs the classpath and how the dependency is propagated across the graph. An artifact using a `tests` classifier or a different type can be a distinct **variant** of the same group/artifact. When investigating a conflict, compare the **full groupId, artifactId, type, and classifier**, not just the library name.

### 2.1. Direct Dependencies and Transitive Dependencies

**Direct dependencies** are declared in `<dependencies>` of the application's POM. **Transitive dependencies** come from the POM of a library that the application depends on.

~~~text
my-app → first-route → shared-lib 1.0.0
       ↘ second-route → shared-lib 2.0.0
~~~

Both branches have a reason for existing: `first-route` declares version 1.0.0 and `second-route` declares version 2.0.0. Maven must pick the final version for the application, while the libraries retain their originally requested versions in their own POMs.

### 2.2. Do Not Confuse an "Omitted Node" with a "Missing File"

There are three distinct questions:

1. **Which dependency was declared on which branch?** Check the parent/library POMs and the verbose tree.
2. **Which version did Maven actually select?** Check the non-verbose resolved tree and the actual classpath.
3. **Can that artifact be downloaded from the repository?** Check resolver/repository logs during the build; this is a separate issue from conflict omission.

A line saying `omitted for conflict with 1.0.0` does not prove that `2.0.0.jar` was ever successfully downloaded. Maven can learn the version from POM metadata to make a mediation decision; resolving the physical file is a related but separate step.

## 3. How to Read the Dependency Tree by Indentation

Example `text` output, with the `[INFO]` prefix removed for clarity:

~~~text
dev.example:my-app:jar:1.0.0
+- dev.example:first-route:jar:1.0.0:compile
|  \- dev.example:shared-lib:jar:1.0.0:compile
\- dev.example:second-route:jar:1.0.0:compile
   \- (dev.example:shared-lib:jar:2.0.0:compile - omitted for conflict with 1.0.0)
~~~

**This is an illustrative log** of a verbose dependency tree, not a guarantee of identical characters and log ordering across every Maven/Dependency Plugin version.

Symbols:

| Symbol/Notation | Meaning |
| --- | --- |
| `+-` | A child dependency that is not the last child of its parent node |
| `\-` | The last child dependency in the currently displayed branch |
| `|` | Connector line indicating sibling branches still continue below |
| Leading whitespace | **Depth** of the dependency relative to the root |
| `(... omitted for conflict with 1.0.0)` | Node was discovered but **not selected** because Maven chose version 1.0.0 |
| `:compile` | Scope after Maven processes the dependency in the corresponding graph |

Reading from top to bottom:

- The root is the project `my-app`.
- `first-route` sits directly under `my-app`: 1 edge deep.
- `shared-lib:1.0.0` sits under `first-route`: 2 edges deep.
- `second-route` is also a direct dependency.
- `shared-lib:2.0.0` sits under `second-route`: also 2 edges deep, but omitted because version 1.0.0 won.

The omitted line preserves the **parent context**, helping you see *who requested the eliminated version*. This is the primary value of the verbose tree when resolving conflicts.

**Do not read an omitted node as a running version.** When the actual classpath contains only one `shared-lib` for standard JAR coordinates, the omitted dependency is not the version Maven selected to supply classes to the application.

## 4. Why Does Maven Select One Version and Drop the Other?

### 4.1. Nearest Definition Wins — The Branch Closer to Root Wins

The foundational rule of Maven dependency mediation is selecting **the definition closer to the current project**.

~~~text
app
├── one
│   └── two
│       └── common:2.0.0     (depth 3)
└── three
    └── common:1.0.0         (depth 2)
~~~

When no overriding version management mechanism is present, Maven chooses `common:1.0.0` because the path `app → three → common` is shorter than `app → one → two → common`. Higher version numbers are **not preferred** just because they are "newer".

That is what "nearest" means: **distance in the dependency tree**, not release date, not local repo JAR location, and not library popularity.

### 4.2. If Depths Are Equal: First Declaration Wins

If both paths have the same number of edges:

~~~text
app
├── alpha
│   └── common:1.0.0         (depth 2)
└── beta
    └── common:2.0.0         (depth 2)
~~~

then **the dependency declared first** in the relevant list can determine the result; in this example `alpha` appears before `beta`, so version 1.0.0 wins if no management or other factor governs it. Swapping the declaration order of `alpha` and `beta` in `app/pom.xml` can change the selected version to 2.0.0.

This is why you should not use dependency order as a version management policy in a large application: it is easily altered by routine POM refactoring.

### 4.3. A Direct Dependency Beats a Transitive Branch Because It Is Closer

If `app` directly declares:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>common</artifactId>
    <version>2.0.0</version>
</dependency>
~~~

then the path `app → common:2.0.0` has depth **1**, closer than transitive paths of depth 2 or 3. This is one way to force the selected version when the application **genuinely uses `common` directly**, provided compatibility with the other libraries is verified.

**It is not recommended** to add a direct dependency merely as a temporary hack when shared version definitions belong in the project's `dependencyManagement`/BOM.

### 4.4. dependencyManagement Can Override Mediation for Transitives

In `<dependencyManagement>`, the application or a parent/BOM can manage the version of `common`:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>common</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

When a branch pulls `common` in as a transitive dependency, Maven can apply the managed version per Maven model/dependency resolver rules. **Dependency management for transitive dependencies takes precedence over pure mediation.** It does not automatically add `common` to the graph if no branch uses `common`.

When a project imports a BOM, the BOM is a POM containing dependency management used with `type=pom` and `scope=import` inside `<dependencyManagement>`. The final selected version may come from the BOM/parent rather than the version in a library's POM.

Therefore, **do not always explain `omitted for conflict` solely via nearest wins** before checking dependencyManagement, parents, and profiles. A log line may include `"version managed from ..."`, and that information should be reviewed alongside the effective POM.

## 5. Types of "Omitted" in the Verbose Tree

The term `omitted` generally means a node/branch is known but is not included in the selected graph in that position. However, **the stated reason determines how to handle it**.

### 5.1. omitted for conflict with ...

Example:

~~~text
(dev.example:common:jar:2.0.0:compile - omitted for conflict with 1.0.0)
~~~

How to read it:

1. The branch being viewed declared `common:2.0.0`.
2. Maven selected `common:1.0.0` for the corresponding dependency in the final graph.
3. Find the **non-omitted** `common:1.0.0` node in another branch to see who brought in the winning version.
4. Check depth, declaration order, and dependencyManagement to explain why that version won.

The phrase `omitted for conflict with 1.0.0` describes **the selection outcome**, not necessarily the deepest root cause if the model has a parent/BOM/managed version.

### 5.2. omitted for duplicate

Example:

~~~text
(dev.example:common:jar:1.0.0:compile - omitted for duplicate)
~~~

This usually means **the same dependency already appears on another path**, and Maven deduplicates it in the serialized/resolved dependency tree. It is **not a different-version conflict**. There is no need to immediately upgrade or downgrade versions: locate where the artifact was already selected and then decide whether any POM edit is needed.

If a dependency with the exact same GAV appears in multiple branches, repetition in the source model is normal for transitive dependencies. Maven does not place the same JAR twice on the classpath just to mirror every declared branch.

### 5.3. omitted for cycle

Illustrative example:

~~~text
(... - omitted for cycle)
~~~

A branch would create a **dependency cycle** if traversed further. This is not equivalent to a version conflict; examine the dependency relationships between modules/artifacts and avoid circular structures whenever possible. Do not attempt to resolve a cycle merely by changing versions at random.

### 5.4. Other Annotations Related to Version/Scope

In some Plugin/Maven versions, the verbose tree may also show changes caused by version management or scope selection, such as `version managed from ...` or a notice about an adjusted scope. **This is not necessarily a "conflict" in the same sense as two versions competing under nearest wins**.

A safe way to interpret them:

- Identify **which artifact** is referenced (full groupId/artifactId/type/classifier).
- Identify **the final selected version**.
- Identify **the original version from the branch**.
- Find **the source of the managed version**, if any.
- Do not merely grep for `omitted` and conclude there is a dependency error.

### 5.5. Omitted vs. Excluded and Optional

A dependency may **not appear in the tree at all** because:

- `<exclusions>` removed it from a transitive propagation path.
- A library dependency was declared `optional=true`, so it does not automatically propagate to consumers.
- The scope along a propagation path prevents the artifact from appearing in the classpath/scope being observed.
- Profiles, dependency type/classifier, repositories, or other resolver rules make the graph differ from assumptions.

Thus, a node **not appearing in the output** does not mean it was `omitted for conflict`. Read the source branch POMs, active filters/scopes, and environment configuration.

## 6. Enabling the Verbose Dependency Tree with the Right Plugin Version

### 6.1. Non-Verbose Command

In the directory containing the application's `pom.xml`:

~~~bash
mvn -B -ntp dependency:tree
~~~

This command normally prints the **Maven-selected dependency graph**, which is enough to see actual versions, though it does not always retain unselected branches.

To pin the plugin version used for diagnostics, e.g., **Maven Dependency Plugin 3.11.0**:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

Using the full coordinates avoids depending on a default or managed plugin version in the current POM.

### 6.2. Enabling Verbose to See Omitted Nodes

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true
~~~

According to the `dependency:tree` goal documentation in Maven Dependency Plugin 3.11.0, the `verbose` parameter means **include omitted nodes in the serialized dependency tree**, defaulting to `false`.

**Important historical note:** some older Maven Dependency Plugin 3.x releases did not support or did not work properly with `-Dverbose`; the 3.1.2 conflict-resolution documentation even noted that the feature was dropped in the 3.0 series and suggested using 2.10. That issue was tracked in Apache issue MDEP-644, and the current 3.11.0 parameter reference lists `verbose` again. Therefore, **always pin the plugin version**, verify that the log actually contains `omitted` nodes, and do not assume passing `-Dverbose` to any arbitrary plugin version is sufficient.

In older environments where the plugin cannot be upgraded and verbose does not display omitted nodes, you can:

1. Use a plugin version confirmed to support it in that environment.
2. Read the POMs of transitive branches and compare declared versions against the selected tree.
3. Check `dependencyManagement`/BOMs and the effective POM.
4. If forced to use the legacy 2.10 plugin for observation, **verify its output**, as a very old tool may not accurately reflect every Maven 3+ resolver detail.

Do not rely solely on a legacy log to decide production version changes.

### 6.3. Filtering by groupId:artifactId

If the tree is too long, filter by the artifact you are investigating:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true -Dincludes=dev.example:shared-lib
~~~

`includes` accepts a pattern for `groupId:artifactId:type:version`; trailing components can be omitted when not needed. A filter is a **display option**, not `<exclusions>` that modify the classpath. For a `common` artifact, use the exact suspected GAV; avoid matching an artifactId of the same name under a different group and misreading it.

If filtering hides information you need, run an **unfiltered verbose tree** first and narrow down afterward. In some cases a filter keeps parent paths without showing every node the reader expects.

### 6.4. Writing Output to a File

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true -DoutputType=text -DoutputFile=target/dependency-tree-verbose.txt
~~~

`outputFile` writes results to a file; `outputType=text` chooses the text tree format. The `target` directory must exist or the plugin must be able to create the path; otherwise, use `-DoutputFile=dependency-tree-verbose.txt` in the current directory.

Depending on the Plugin version, `outputType` also supports `dot`, `graphml`, `tgf`, and `json` (JSON since 3.7.0); these formats are useful for automation or visualization. When the goal is reading `omitted for conflict` annotations, **text + verbose** is usually easiest to read; do not assume every format renders annotations identically to text.

### 6.5. Scope Filtering

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dscope=runtime
~~~

`-Dscope=runtime` filters the goal's output by scope; **it does not modify dependency scopes in `pom.xml`**. When investigating compile/runtime conflicts, look at the overall tree too, because filtering can hide the branch that explains the root cause. Differences among `test`, `provided`, and `runtime` are a common reason an artifact appears in one run and not another.

## 7. A Systematic Workflow for Reading Omitted Branches

Whenever you encounter a version conflict in a project, proceed in order:

**Step 1 — Identify the currently selected version:**

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

Find the `common` entry **not inside omitted parentheses**. Record the full `groupId:artifactId:type:version:scope`.

**Step 2 — Enable verbose to find loser branches:**

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true
~~~

Search for `omitted for conflict with ...` and inspect its direct parent, grandparent, and root nodes. That is the **source path** of the eliminated version.

**Step 3 — Sketch both paths:**

~~~text
winner: app → alpha → common:1.0.0
loser : app → beta  → common:2.0.0 (omitted)
~~~

Count edges from `app` to `common` on each path; if equal, check dependency order in `app/pom.xml` or where the effective model defines them.

**Step 4 — Check version management:**

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
~~~

Look for `dependencyManagement`, parents, BOM imports, active profiles, and the version of the dependency of interest. If there is a managed version, do not explain the result purely from path depth.

**Step 5 — Inspect the actual classpath/runtime:** check the selected version, downloaded artifacts, application logs, and tests. `dependency:tree` describes the dependency graph, not guaranteed binary API compatibility. If you suspect an error like `NoSuchMethodError`, reproduce it with an integration test or an appropriate program execution.

**Step 6 — Fix at the right level:** upgrade the library branch if supported, manage versions consistently with a BOM/`dependencyManagement`, declare a direct dependency if app uses it directly, or exclude a branch with valid justification. Avoid fixing merely to make the `omitted` line vanish from logs.

**Step 7 — Re-verify:** run normal + verbose `dependency:tree`, `mvn clean verify`, and runtime tests. In multi-module projects, check **the specific failing module**; reactor modules can have different graphs/versions.

## 8. Complete Java 17 Hands-On Lab: Two Branches, Two Versions

To avoid depending on a public library arbitrarily changing its graph over the years, this example **creates its own sample artifacts**. There are five small Maven projects:

1. `shared-v1`: artifact `dev.example:shared-lib:1.0.0`.
2. `shared-v2`: artifact `dev.example:shared-lib:2.0.0`.
3. `first-route`: depends on `shared-lib:1.0.0`.
4. `second-route`: depends on `shared-lib:2.0.0`.
5. `app`: depends on `first-route` **before** `second-route`; both paths have equal depth.

Run with **JDK 17+ and Maven 3.9.x**; Compiler Plugin version is pinned at 3.14.0; JAR Plugin 3.4.2. The first run requires network access so Maven can download plugins if not cached. All demo artifacts stay in **the local repository of your study machine** and are not deployed to any shared repository.

Structure:

~~~text
maven-conflict-lab/
├── shared-v1/
│   ├── pom.xml
│   └── src/main/java/dev/example/shared/SharedValue.java
├── shared-v2/
│   ├── pom.xml
│   └── src/main/java/dev/example/shared/SharedValue.java
├── first-route/
│   ├── pom.xml
│   └── src/main/java/dev/example/first/FirstRoute.java
├── second-route/
│   ├── pom.xml
│   └── src/main/java/dev/example/second/SecondRoute.java
└── app/
    ├── pom.xml
    └── src/main/java/dev/example/app/Main.java
~~~

The projects are **five independent Maven projects**; there is no shared parent/aggregator to avoid misunderstanding how a reactor handles two versions of the same artifact as sibling modules. You will `install` them sequentially into the local repository.

### 8.1. Create shared-lib Version 1.0.0

Full `shared-v1/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>shared-lib</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`shared-v1/src/main/java/dev/example/shared/SharedValue.java`:

~~~java
package dev.example.shared;

public final class SharedValue {
    private SharedValue() {
    }

    public static String label() {
        return "library-v1";
    }
}
~~~

Both versions in the lab have the same `groupId` and `artifactId` for the shared library, but **different `version`s**.

### 8.2. Create shared-lib Version 2.0.0

Full `shared-v2/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>shared-lib</artifactId>
    <version>2.0.0</version>
    <packaging>jar</packaging>
    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`shared-v2/src/main/java/dev/example/shared/SharedValue.java`:

~~~java
package dev.example.shared;

public final class SharedValue {
    private SharedValue() {
    }

    public static String label() {
        return "library-v2";
    }
}
~~~

**Note:** both JARs contain a class with the **exact same fully qualified name** `dev.example.shared.SharedValue` and the same `label()` method signature. Having the class return two different string literals is a safe technique to observe precisely which JAR the runtime chose. In real production systems, versions can differ in API and cause severe runtime errors.

### 8.3. Create first-route Depending on v1

Full `first-route/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>first-route</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>shared-lib</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`first-route/src/main/java/dev/example/first/FirstRoute.java`:

~~~java
package dev.example.first;

import dev.example.shared.SharedValue;

public final class FirstRoute {
    private FirstRoute() {
    }

    public static String text() {
        return "first -> " + SharedValue.label();
    }
}
~~~

### 8.4. Create second-route Depending on v2

Full `second-route/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>second-route</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>shared-lib</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`second-route/src/main/java/dev/example/second/SecondRoute.java`:

~~~java
package dev.example.second;

import dev.example.shared.SharedValue;

public final class SecondRoute {
    private SecondRoute() {
    }

    public static String text() {
        return "second -> " + SharedValue.label();
    }
}
~~~

### 8.5. Create app Depending on Both Routes

Full `app/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>conflict-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <!-- Declare first-route BEFORE second-route -->
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>first-route</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>second-route</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`app/src/main/java/dev/example/app/Main.java`:

~~~java
package dev.example.app;

import dev.example.first.FirstRoute;
import dev.example.second.SecondRoute;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(FirstRoute.text());
        System.out.println(SecondRoute.text());
    }
}
~~~

The application calls both routes. Each route was compiled against its own version of `shared-lib`, yet when the application runs, the dependency resolver typically picks only **one version** for the classpath.

### 8.6. Build the Five Projects in the Correct Order

Open a terminal in **`maven-conflict-lab`**. Run sequentially:

~~~bash
java -version
mvn -version
mvn -B -ntp -f shared-v1/pom.xml clean install
mvn -B -ntp -f shared-v2/pom.xml clean install
mvn -B -ntp -f first-route/pom.xml clean install
mvn -B -ntp -f second-route/pom.xml clean install
mvn -B -ntp -f app/pom.xml clean package
~~~

This is an illustrative command sequence for Maven-compatible shells; Windows PowerShell also accepts relative paths with `/` in the `-f` argument normally.

**Why build in that order?** Both versions of `shared-lib` must be installed into the local Maven repository before the routes look up their dependencies. Both routes must be installed before app resolves them. `mvn install` writes artifacts to the current local repository, not publishing to a remote repository. The sample code has no unit tests, so `mvn package` does not verify runtime business behavior; running Java in the next step is the intentional verification.

### 8.7. View the Normal and Verbose Trees

In **`maven-conflict-lab/app`**:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true
~~~

In the normal tree, you expect to see **`shared-lib:1.0.0`** as the selected version. In the verbose tree, the `second-route` branch carrying `shared-lib:2.0.0` may appear as `omitted for conflict with 1.0.0`.

Abbreviated sample output:

~~~text
dev.example:conflict-app:jar:1.0.0
+- dev.example:first-route:jar:1.0.0:compile
|  \- dev.example:shared-lib:jar:1.0.0:compile
\- dev.example:second-route:jar:1.0.0:compile
   \- (dev.example:shared-lib:jar:2.0.0:compile - omitted for conflict with 1.0.0)
~~~

**Mechanism:** both versions of `shared-lib` are at depth 2 from app. `first-route` is declared first, so 1.0.0 wins under the dependency mediation tie-break rule in this case.

### 8.8. Run the Application and Check Stdout

In `app`, after building successfully:

~~~bash
mvn -B -ntp org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=dev.example.app.Main
~~~

Lines **printed to stdout by the Java program**:

~~~text
first -> library-v1
second -> library-v1
~~~

Even though `SecondRoute` was compiled against `shared-lib:2.0.0`, app selects `shared-lib:1.0.0` for the runtime classpath. Because both versions in the example have **the same method signature**, the program runs normally but returns the string from the winning version's class.

**Lesson:** "compilation succeeded" does not prove that dependent libraries received the **runtime behavior** their authors expected.

### 8.9. Swap the Order of the Two Dependencies in app

In `app/pom.xml`, move the `second-route` dependency block **before** `first-route`; keep all versions unchanged.

Re-run:

~~~bash
mvn -B -ntp clean package
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true
mvn -B -ntp org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=dev.example.app.Main
~~~

Because both paths still have the same depth, yet `second-route` is declared first, the selected version is expected to switch to **`shared-lib:2.0.0`**. The lines printed by Java are:

~~~text
first -> library-v2
second -> library-v2
~~~

This is a controlled demonstration of the "first declaration wins" rule when depths are equal. After observing, **revert** the dependency order back to the original before further exercises.

### 8.10. Understand the Limitations of This Example

- The demo uses **two JARs with identically named classes** but compatible APIs to observe selection without a framework.
- You should not ship two conflicting versions of a library like this into a production application without confirming compatibility.
- If `shared-lib:2.0.0` changed or removed `label()`, `SecondRoute` or `FirstRoute` could hit `NoSuchMethodError` or linkage errors depending on which binary is selected.
- Java runtimes are also affected by custom classloaders, application servers, fat JARs, JPMS, or containers; `dependency:tree` is the primary source of truth for the Maven graph, **and does not assert that every runtime classloader necessarily uses the exact same order**.
- The commands here are designed for learners to run from source; Maven output beyond the two Java lines depends on environment, Maven version, and cache.

## 9. Responsible Ways to Fix a Conflict

### 9.1. Upgrade or Align Upstream Dependencies

A good solution is often to upgrade `first-route` and `second-route` to versions compatible with **the same version of shared-lib**, or upgrade `shared-lib` according to both libraries' compatibility documentation. When current upstream releases already share a single version, you reduce the need for manual overrides.

Before changing, review changelogs, binary/API compatibility, release notes, and run application tests; do not assume a higher version number is always safe.

### 9.2. Centralize Version Management with dependencyManagement

If app needs to keep `shared-lib:2.0.0` for all transitive routes, you can add to **`app/pom.xml` under `<project>`**:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>shared-lib</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustrative XML snippet, not a full POM**. After adding it, run `dependency:tree` to verify the final managed version. `dependencyManagement` **does not add** a new dependency on its own; it sets rules for dependencies when they appear.

When multi-module projects share a policy, manage it in the parent POM or import a controlled BOM instead of letting each module override versions without documentation.

### 9.3. Directly Declare the Version the Application Actually Uses

If `Main` uses classes from `shared-lib` directly, declaring a dependency with the chosen version in `app/pom.xml` is appropriate:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>shared-lib</artifactId>
    <version>2.0.0</version>
</dependency>
~~~

This dependency sits at depth 1 and can beat versions at depth 2 when no other model rule overrides it. However, that **does not guarantee** `first-route` is compatible with `shared-lib:2.0.0`. Testing is still required.

### 9.4. Use Exclusions Deliberately

If the `first-route` branch should not pull `shared-lib` into the consumer, you can exclude it along **that specific path**:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>first-route</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>dev.example</groupId>
            <artifactId>shared-lib</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

After the exclusion, `shared-lib:2.0.0` brought in by `second-route` can become the selected version. **An exclusion applies to one dependency path**, not as a global ban. If `first-route` genuinely uses APIs from 1.0, excluding the branch can cause app runtime failures; base the decision on compatibility, rather than using exclusions merely to "tidy up" the tree.

### 9.5. Do Not Manually Edit the Local Repository

Do not edit `.pom` files or delete JARs under `~/.m2/repository` to "force" a version. That is a cache/artifact store, not a standard configuration source. Fix the app/parent/BOM POM or upgrade dependencies properly; rebuild on a clean runner to verify reproducibility.

## 10. Differences Between Conflict, Version Management, and Classpath

| Observation | Valid Conclusion | Further Verification Needed |
| --- | --- | --- |
| `omitted for conflict with 1.0.0` | That branch requested a different version; the final graph selected 1.0.0 | Whether nearest/tie rules or dependencyManagement was the cause |
| `omitted for duplicate` | A duplicate dependency already appeared in the graph | Locate where it was selected; not inherently an error |
| `version managed from 2.0.0` | The version was affected by management | Which parent/BOM/management definition applied the version |
| Node does not appear | Could be due to filter, scope, optional, exclusion, inactive profile, or resolution | Remove filters, inspect POMs and the graph for the right scope |
| `NoSuchMethodError` | Potential binary API incompatibility at runtime | Loaded JAR version, stack trace, classloader, and tests |
| `ClassNotFoundException` | A class is missing from classpath/runtime or loaded improperly | Packaging, scope, actual runtime classpath |
| Build is green, yet version differs from expected | Only proves the current pipeline succeeded | Behavior/API tests, dependency locks/policy |
| Dependency plugin shows different results on two machines | Maven/Plugin/core, parent/BOM, profiles, and repos differ | Pin versions, compare `mvn -version` and effective POM |

**Do not treat `scope=test` as a version conflict.** If a library appears only on the test classpath and is absent at runtime, examine scope propagation and filters first; do not conclude it was omitted due to a version conflict.

**Do not treat a plugin dependency graph as the project dependency graph.** Dependencies of `maven-compiler-plugin` or `maven-surefire-plugin` live in a plugin graph separate from the application's `<dependencies>`. Project `dependencyManagement` does not govern transitive dependencies of Maven plugins by the same mechanism; treat the two layers separately.

## 11. Reading Real Errors from Logs and Cross-Checking Each Source

### 11.1. Not Seeing Omitted Lines

Check:

1. Did you pass `-Dverbose=true`?
2. Which version of the Maven Dependency Plugin is running? Use full coordinates to pin 3.11.0.
3. Is there an actual conflict, or is only one version present?
4. Are `-Dincludes`, `-Dexcludes`, or `-Dscope` hiding the branch?
5. Are exclusions/optional flags preventing the dependency from being collected?
6. Are you running tree in the right project/module?

Enabling verbose alone does not manufacture new conflicts. If the graph has only one version, there is no reason to emit `omitted for conflict`.

### 11.2. Only Seeing the Loser Node Without Knowing Where the Winner Is

Remove `-Dincludes`, re-run the **full** verbose tree, and search for the same `groupId:artifactId` that is not omitted. Count the path to the root and check `dependencyManagement` via the effective POM. Anyone who only captures a single `grep omitted` line loses crucial context.

### 11.3. Why Was a Newer Version Omitted?

By default, Maven does not pick "highest version wins". It generally uses **nearest definition**, then **first declaration** on equal depth, unless version management or other resolver policies intervene. Upgrading versions should be a verified decision, not an automatic side effect of a library having a larger version number.

### 11.4. Using dependencyManagement Yet the Tree Still Differs from Expected

Check the full `groupId`, `artifactId`, `type`, and `classifier`. A POM's dependency management entry uses a key composed of those fields; if an artifact variant is `test-jar` or has a classifier, an entry managing only a standard JAR may not match.

Check `parent`, active profiles, BOM imports, and the running POM's version. If app has a direct dependency with its own version, do not assume management overrides every direct version; check the actual model/resolution.

### 11.5. Local Machine Fails While CI Does Not (or Vice Versa)

Use the same Maven Wrapper, Java, profiles, settings, and dependency repositories. Compare the outputs of:

~~~bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Doutput=effective-pom.xml
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true
~~~

Do not assume differing local caches are the cause. If dependency versions use `SNAPSHOT`, ranges, or dynamic expressions, repository metadata can change over time; adopt an appropriate version-pinning policy for reproducible builds.

### 11.6. Wanting to Inspect the Final Classpath

The Maven Dependency Plugin has `build-classpath` and `resolve` goals to list resolved artifacts:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:resolve
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:build-classpath
~~~

Classpath results also depend on OS, scope, and plugin configuration. Combine `dependency:tree` with running Java/integration tests to verify behavior rather than staring at a single branch in the tree.

## 12. Self-Assessment Exercises and Answers

**Exercise A — Counting depth.**

~~~text
app
├── A
│   └── B
│       └── cache:3.0.0
└── C
    └── cache:2.0.0
~~~

Without management, does `cache:2.0.0` or `3.0.0` win? **Answer:** `2.0.0`, because it is closer to app (depth 2 vs. depth 3). The larger version does not decide.

**Exercise B — Equal depth.**

~~~text
app
├── alpha
│   └── json:1.0.0
└── beta
    └── json:2.0.0
~~~

If `alpha` and `beta` are direct dependencies at equal depth and `alpha` comes first, which one is selected? **Answer:** `json:1.0.0` by first declaration when no management or other factors apply. Swapping the order can change the winner.

**Exercise C — Reading an omitted line.**

~~~text
(app:shared-lib:jar:2.0.0:compile - omitted for conflict with 1.0.0)
~~~

What does the line above prove? **Answer:** the depicted branch introduced `2.0.0` into contention, but the graph chose `1.0.0`. It **does not by itself prove** that the reason was proximity, because you still need to check management/ties.

**Exercise D — Duplicate.** If a line says `omitted for duplicate`, do you necessarily need to add an exclusion? **No.** First check which branch already carries the node and whether the classpath actually has a conflict.

**Exercise E — dependencyManagement.** App manages `shared-lib:2.0.0`, but the POM does not declare a direct dependency. Will `shared-lib` automatically appear on the classpath? **No.** Management sets versions for dependencies when they enter the graph via a valid path.

**Exercise F — Behavior test.** Run the lab in Section 8: (a) first-route first, (b) second-route first. Predict the 2 stdout lines. **Answer:** when first-route is first, both lines use `library-v1`; when second-route is first, both use `library-v2` in the demo model's classpath.

**Exercise G — Choosing a fix.** If only `second-route` supports the API of shared-lib 2.0, should you immediately force the whole application to use version 2.0? **Not yet.** You must confirm `first-route` is compatible or update it. Picking a version that resolves the graph does not automatically resolve binary/API compatibility errors.

**Exercise H — Finding the branch.** A log shows `omitted for conflict with 2.9`, but `-Dincludes` leaves only that node. What should you do? **Answer:** remove the filter, inspect the full verbose tree, find the non-omitted 2.9 node, trace from root to it, and check management.

## 13. Checklist When Handling Omitted Branches

- [ ] Running `dependency:tree` on the right module and the right Maven/Plugin version.
- [ ] Identified the **selected** version in the normal tree.
- [ ] Enabled `-Dverbose=true` on a supporting plugin version to inspect omitted nodes.
- [ ] Distinguished conflict, duplicate, and cycle from dependencies absent due to filters/exclusions/optional.
- [ ] Recorded full groupId, artifactId, type, classifier, version, and scope.
- [ ] Found both paths from root to the winner and to the loser.
- [ ] Counted depths and checked declaration order when depths are equal.
- [ ] Checked `dependencyManagement`, BOMs, parents, and profiles in case of a version override.
- [ ] Inspected unfiltered output at least once before making a decision.
- [ ] Did not force the highest version without verifying API/binary compatibility.
- [ ] Did not use exclusions just to make the tree look "clean" if the branch still needs that library.
- [ ] After fixing, re-ran `dependency:tree`, `mvn clean verify`, and necessary runtime tests.
- [ ] If it is a CI issue, compared Maven Wrapper, plugin versions, effective POM, and repository resolution.
- [ ] Briefly documented in the PR: loser path, selected version, cause, fix, and verification evidence.

## 14. Official Apache Maven Documentation

1. [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — transitive dependencies, nearest definition, first declaration at equal depth, dependencyManagement/BOMs, scopes, exclusions, and optional.
2. [Maven Dependency Plugin — dependency:tree (3.11.0)](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — `tree` goal, `verbose`, `includes`, `scope`, `outputFile`, and output types.
3. [Dependency Plugin — Resolving conflicts using the dependency tree (historical documentation)](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.1.2/examples/resolving-conflicts-using-the-dependency-tree.html) — `omitted for conflict` examples and the warning about verbose in older 3.x releases.
4. [Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html) — purpose of `dependency:tree`, `dependency:resolve`, and other goals.
5. [Maven Dependency Plugin — Tree Output Formats](https://maven.apache.org/plugins/maven-dependency-plugin/examples/tree-mojo.html) — exporting trees as text/JSON/DOT/GraphML/TGF.
6. [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — dependencies, dependencyManagement, BOM imports, type/classifier, and configuration declarations.
7. [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html) — investigating a POM after merging parents/profiles/management.
