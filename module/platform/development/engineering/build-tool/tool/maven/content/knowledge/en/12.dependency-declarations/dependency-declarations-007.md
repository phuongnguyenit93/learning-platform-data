# `exclusions` and Per-Path Exclusion Scope in Maven

## 1. Goal: Clearly Understand "Exclude on One Path", Not "Global Ban"

In Maven, when project `app` declares dependency `library-a`, Maven normally also resolves the dependencies that `library-a` needs. Those are **transitive dependencies**. Because an artifact can be pulled in from several different libraries, unwanted libraries can sometimes appear on the classpath: old versions, components with vulnerabilities, loggers causing duplicate bindings, or unused modules.

`<exclusions>` lets you **prevent an artifact from entering the project through a specific dependency**. It is placed **inside the `<dependency>` that creates the unwanted branch**, with each `<exclusion>` specifying the `groupId` and `artifactId` of the artifact to exclude.

Most important takeaway:

> **An exclusion applies to the entire dependency subtree passing through the `<dependency>` edge containing the exclusion; it does not ban that artifact from appearing via another edge or dependency path.**

The diagram below uses illustrative module names:

```text
app
├── library-a
│   └── common-lib       <-- will be excluded via the library-a branch
│       └── common-util
└── library-b
    └── common-lib       <-- can still appear via library-b
        └── common-util
```

If in `app/pom.xml` you add an exclusion for `common-lib` **inside the `library-a` dependency**, Maven does not take the `app → library-a → common-lib` path. However, the `app → library-b → common-lib` path is not banned. `common-lib` resolved from the remaining path and its own dependencies can still appear on the classpath.

Maven **does not have a `<exclusions>` element placed arbitrarily at the root `<project>` to ban an artifact globally**. If you want a policy that "artifact X must never appear anywhere", you must inspect **all eligible paths** and normally use Maven Enforcer `bannedDependencies` to **fail the build** if the banned artifact is still present.

This lesson guides you through reading the dependency graph, writing proper XML, recognizing per-path limits, viewing the tree, verifying behavior through a multi-module Java 17 project, and handling common pitfalls.

## 2. Four Easily Confused Concepts

### 2.1. Direct Dependency and Transitive Dependency

A dependency declared directly in `<dependencies>` of a project is a **direct dependency**.

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>library-a</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

If `library-a`'s POM declares `common-lib`, `common-lib` is a transitive dependency of the project. Maven reads metadata/POMs to construct the dependency graph and selects appropriate artifacts according to scope, `optional`, exclusions, dependency management, and version resolution rules.

### 2.2. The Dependency Graph Is a Graph, Even Though Its Display Is Often a Tree

When multiple dependencies pull in the same artifact, the graph can contain multiple paths:

```text
app -> library-a -> common-lib
app -> library-b -> common-lib
app -> library-c -> other-lib -> common-lib
```

The `dependency:tree` tool renders **the result of resolution and mediation** as a readable tree; an artifact is merged and duplicate paths are dropped, so **not every path in the conceptual graph necessarily appears as repeated nodes in default output**. Do not conclude that "not seeing a second branch means it does not exist under any condition."

What matters is not how many times the artifact's name is printed, but **whether any valid path to that artifact remains after applying exclusions and other resolution rules**.

### 2.3. Two Distinct Meanings of "Scope"

- **`<scope>compile</scope>` / `runtime` / `test` / `provided`...** is the *dependency scope*: it controls the classpaths/lifecycle phases where the dependency is present.
- **"Exclusion scope along a dependency path"** in this lesson's title means *the scope of application along a graph edge/branch*, **not** Maven's `<scope>` XML element.

A standard `<exclusion>` only contains `<groupId>` and `<artifactId>`, with no `<scope>` or `<version>` tag to say "exclude only version 1.0 at runtime." To change the selected version or scope, use another appropriate mechanism; exclusion is a different tool.

### 2.4. Dependency Mediation and Exclusions Are Different

If `library-a` pulls in `common-lib:1.0` while `library-b` pulls in `common-lib:2.0`, Maven must **select one suitable version** according to mediation rules and `dependencyManagement`. In Maven 3, the typical rule is **nearest definition**; at equal depth, declaration order may decide. The consumer's `dependencyManagement` can enforce a managed version for a dependency.

**Exclusion is not a version selection algorithm.** It removes the path carrying the specified artifact; afterward, the remaining graph may still need version mediation. If you simply want to avoid a version that is too old while still needing the library, in many cases you should **manage the version properly and verify compatibility**, rather than deleting the artifact altogether.

## 3. Standard `<exclusions>` Syntax in `pom.xml`

Suppose `project-app` directly depends on `library-a`, and `library-a` pulls in `legacy-api`. You want to block `legacy-api` from entering via the `library-a` branch:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.libs</groupId>
        <artifactId>library-a</artifactId>
        <version>1.0.0</version>
        <exclusions>
            <exclusion>
                <groupId>com.example.legacy</groupId>
                <artifactId>legacy-api</artifactId>
            </exclusion>
        </exclusions>
    </dependency>
</dependencies>
```

This is an **excerpt** placed inside `<project>` of `pom.xml`, not a standalone POM file. The coordinates `com.example.libs:library-a:1.0.0` and `com.example.legacy:legacy-api` are examples; this will only build if those artifacts actually exist in repositories the machine uses.

Details:

1. `<exclusions>` sits inside the exact **dependency bringing in the unwanted branch** — here, `library-a`.
2. An `<exclusion>` element specifies the **`groupId` and `artifactId` pair** of the artifact to cut off. Do not put `version` or `scope` inside it.
3. The exclusion applies **down through transitive dependencies beneath the `library-a` branch**, not just "direct children" of `library-a`.
4. If `legacy-api` has its own dependencies, cutting the path to `legacy-api` also prevents **dependencies reachable solely through that path** from entering the project. However, their artifacts can still enter via another path.
5. Other dependencies sitting under `library-a` are not removed unless they lie in the cut subtree or are dropped by another rule.
6. To exclude multiple artifacts from the same branch, put multiple `<exclusion>` elements inside the same `<exclusions>`.

Example of excluding two different artifacts from the path through `library-a`:

```xml
<exclusions>
    <exclusion>
        <groupId>com.example.legacy</groupId>
        <artifactId>legacy-api</artifactId>
    </exclusion>
    <exclusion>
        <groupId>com.example.logging</groupId>
        <artifactId>unused-logging</artifactId>
    </exclusion>
</exclusions>
```

This snippet is **only valid when placed inside a `<dependency>`**. Do not copy it directly to the bottom of `<project>`.

### Where to Place the Exclusion If the Artifact Is Several Levels Deep?

Suppose:

```text
app -> library-a -> library-helper -> legacy-api -> legacy-util
```

You do not own the POM of `library-a` or `library-helper`. You can still place the exclusion for `legacy-api` **on the `library-a` dependency inside `app`'s POM**, without modifying intermediate libraries. Maven cuts the path down to the `legacy-api` artifact in that branch; if `legacy-util` is only reached through `legacy-api`, it also disappears from `app`'s graph.

This differs from "excluding an element only one hop away." Maven's exclusion affects **the entire dependency subtree beneath the dependency it is attached to**, as described in the official documentation.

## 4. Multiple Paths to the Same Artifact: Why Excluding Once Is Not Enough

Consider the graph:

```text
               app
              /   \
       library-a   library-b
           |          |
       legacy-api  legacy-api
```

Case A — no exclusions: without other rules taking effect, Maven can bring `legacy-api` in from either path and pick the appropriate version.

Case B — adding an exclusion for `legacy-api` only on the `library-a` dependency:

```text
app
├── library-a
│   └── (legacy-api excluded on branch a)
└── library-b
    └── legacy-api   <-- remaining valid path
```

`legacy-api` **can still be present on the classpath** through `library-b`. This is **correct** behavior, not Maven "ignoring" the exclusion.

Case C — needing to block both paths:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.libs</groupId>
        <artifactId>library-a</artifactId>
        <version>1.0.0</version>
        <exclusions>
            <exclusion>
                <groupId>com.example.legacy</groupId>
                <artifactId>legacy-api</artifactId>
            </exclusion>
        </exclusions>
    </dependency>

    <dependency>
        <groupId>com.example.libs</groupId>
        <artifactId>library-b</artifactId>
        <version>1.0.0</version>
        <exclusions>
            <exclusion>
                <groupId>com.example.legacy</groupId>
                <artifactId>legacy-api</artifactId>
            </exclusion>
        </exclusions>
    </dependency>
</dependencies>
```

Now `legacy-api` will not be brought in **through these two branches**. However, if `app` directly declares `legacy-api`, or `library-c` pulls it along a third path, that artifact can still appear. **No single exclusion automatically covers every path in the entire project.**

An important note: if your project **genuinely uses** classes from `legacy-api`, removing every path to it can cause compilation errors or `ClassNotFoundException`/`NoClassDefFoundError` at runtime. Exclusions **do not rewrite the code** of upstream libraries and **do not guarantee compatibility** after a dependency disappears.

## 5. `exclusions` vs. `optional`, `scope`, and `dependencyManagement`

| Mechanism | Where Declared | Primary Effect | What It Does Not Do |
| --- | --- | --- | --- |
| `<exclusions>` | Inside a dependency declaration | Prevents a specific artifact from passing through that dependency branch | Does not ban all other branches; does not select versions |
| `<optional>true</optional>` | POM of the library declaring the dependency | Allows the library itself to use the dependency, yet prevents automatically pulling it into consumers via that edge | Does not prevent the consumer from declaring the dependency directly |
| `<scope>test</scope>` | Dependency declaration or corresponding management | Classifies classpath/phases where the dependency is used | Not a per-branch exclusion rule |
| `<dependencyManagement>` | POM/parent/BOM | Manages versions, scopes, and certain dependency details when used | Does not automatically add or globally ban an artifact |
| Enforcer `bannedDependencies` | Maven Enforcer Plugin configuration | Inspects the graph and **fails the build** when an artifact matching a ban rule is found | Does not automatically remove the artifact from the graph |

### 5.1. Who Should Use `optional`, and Who Should Use `exclusions`?

If you are **the author of `library-a`**, and only an optional group of features requires `legacy-api`, you can mark that dependency `optional=true` or split out a specialized module. When a consumer adds `library-a`, `legacy-api` does not automatically tag along due to the optional relationship; a consumer needing it declares it directly.

If you are **the consumer `app`** without control over `library-a`'s POM, an exclusion is how you block an unneeded or problematic transitive dependency for `app`.

According to the Maven guide, `optional` and `exclusions` should be treated as tactical measures; a more sustainable architectural solution is usually **splitting modules cleanly** and minimizing unnecessary dependencies.

### 5.2. An Exclusion Is Not "Downloading Only `compile`-Scope Dependencies"

`<scope>` adjusts how a dependency participates in classpaths during compile, test, and runtime phases. `<exclusions>` says a specific artifact **must not pass through this branch** regardless of how deep it sits in the branch. Both mechanisms can be applied simultaneously, yet they have different meanings.

Do not try to fix classpath issues by arbitrarily changing a dependency from `compile` to `provided` or `test`. That can leave code missing libraries at runtime or when packaging the application.

### 5.3. When You Only Need a Newer Version, Do Not Exclude to Avoid an Old Version

Suppose the consumer receives `legacy-api:1.0` via A and `legacy-api:2.0` via B. If the goal is **to use compatible version 2.0**, check which version Maven selected and consider directly declaring the right version or managing it via `dependencyManagement`. An exclusion on A may drop 1.0 from the candidate graph, yet is not a reliable global version management strategy across future POM changes.

In production projects, prioritize identifying the root cause: compatibility, vulnerability, version mediation, or unused modules. Then pick a transparent fix and run full tests.

## 6. Runnable Maven 3 + Java 17 Example: One Artifact Traversing Two Branches

This example has **4 Java modules and one aggregator/parent POM**. It has no external Java library dependencies; Maven only needs to download the declared plugins if the local repository does not already have them. Names and versions are illustrative, yet **every module is defined in the files below**, so it can be run in a single reactor build.

Goal:

- `left` and `right` **both** need `common`.
- `app` depends on both `left` and `right`.
- `app` **excludes `common` when it passes through `left`**, but **does not exclude** the path through `right`.
- Building and running `app` still succeeds because `common` is brought in through `right`.
- If you then also exclude `common` on the path through `right`, that artifact disappears completely and calls from `left`/`right` encounter a runtime error.

### 6.1. Directory Structure

```text
exclusion-paths/
├── pom.xml
├── common/
│   ├── pom.xml
│   └── src/main/java/com/example/paths/common/Marker.java
├── left/
│   ├── pom.xml
│   └── src/main/java/com/example/paths/left/Left.java
├── right/
│   ├── pom.xml
│   └── src/main/java/com/example/paths/right/Right.java
└── app/
    ├── pom.xml
    └── src/main/java/com/example/paths/app/App.java
```

All modules share `groupId=com.example.paths` and `version=1.0.0` inherited from the parent. There are no cycles: `left → common`, `right → common`, `app → left`, and `app → right`.

### 6.2. `exclusion-paths/pom.xml`: Parent and Aggregator

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.paths</groupId>
    <artifactId>exclusion-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>common</module>
        <module>left</module>
        <module>right</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                    <version>3.5.2</version>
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
```

`<modules>` groups the projects into a reactor. `<pluginManagement>` manages plugin versions so default bindings in JAR projects use defined versions. `maven.compiler.release=17` requires a JDK capable of compiling Java 17.

### 6.3. `exclusion-paths/common/pom.xml` and Java Class

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.paths</groupId>
        <artifactId>exclusion-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>demo-common</artifactId>
</project>
```

`common/src/main/java/com/example/paths/common/Marker.java`:

```java
package com.example.paths.common;

public final class Marker {
    private Marker() {
    }

    public static String value() {
        return "common";
    }
}
```

`Marker` is the shared component; no `main()` is needed because it is called by other modules.

### 6.4. `exclusion-paths/left/pom.xml` and Java Class

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.paths</groupId>
        <artifactId>exclusion-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>demo-left</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example.paths</groupId>
            <artifactId>demo-common</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

`left/src/main/java/com/example/paths/left/Left.java`:

```java
package com.example.paths.left;

import com.example.paths.common.Marker;

public final class Left {
    private Left() {
    }

    public static String message() {
        return "left=" + Marker.value();
    }
}
```

`left` actually uses `Marker`, so it **needs `common` to compile and run**. The exclusion in the consumer app **does not alter `left`'s own POM or build**.

### 6.5. `exclusion-paths/right/pom.xml` and Java Class

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.paths</groupId>
        <artifactId>exclusion-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>demo-right</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example.paths</groupId>
            <artifactId>demo-common</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

`right/src/main/java/com/example/paths/right/Right.java`:

```java
package com.example.paths.right;

import com.example.paths.common.Marker;

public final class Right {
    private Right() {
    }

    public static String message() {
        return "right=" + Marker.value();
    }
}
```

`right` also declares a normal dependency on `common`. In the consumer app, this branch **has no exclusion**, so `common` still has a valid path to join the app's classpath.

### 6.6. `exclusion-paths/app/pom.xml` — Exclusion Attached Only to the `left` Branch

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.paths</groupId>
        <artifactId>exclusion-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>demo-app</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example.paths</groupId>
            <artifactId>demo-left</artifactId>
            <version>1.0.0</version>
            <exclusions>
                <exclusion>
                    <groupId>com.example.paths</groupId>
                    <artifactId>demo-common</artifactId>
                </exclusion>
            </exclusions>
        </dependency>

        <dependency>
            <groupId>com.example.paths</groupId>
            <artifactId>demo-right</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

Notice the exact placement: `<exclusions>` is a child of the `demo-left` dependency; it is **not inside the `demo-left` project** and **does not accompany the `demo-right` dependency**.

### 6.7. `exclusion-paths/app/src/main/java/com/example/paths/app/App.java`

```java
package com.example.paths.app;

import com.example.paths.left.Left;
import com.example.paths.right.Right;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Left.message());
        System.out.println(Right.message());
    }
}
```

The application directly uses only the APIs of `Left` and `Right`; it **does not directly import `Marker`**. That is a sound design: if the application directly used `Marker`, the cleanest dependency declaration would be adding `demo-common` as a **direct dependency** of `app`, rather than relying accidentally on a transitive branch.

### 6.8. Building and Inspecting the Dependency Graph

Open a terminal **in the `exclusion-paths` directory**, which contains the root `pom.xml`. Run:

```bash
mvn -version
mvn clean install
```

Maven requires JDK 17+ and may download plugins as needed. The Reactor recognizes `demo-common` as a dependency of `left`/`right` and builds modules in valid order before `app`. `install` also installs module POMs/JARs into the **local repository**, enabling standalone inspection commands in `app` to resolve dependencies.

Then inspect the dependency tree of `app` alone:

```bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

Structural result (omitting log lines and plugin-version-specific formatting characters):

```text
com.example.paths:demo-app:jar:1.0.0
+- com.example.paths:demo-left:jar:1.0.0:compile
\- com.example.paths:demo-right:jar:1.0.0:compile
   \- com.example.paths:demo-common:jar:1.0.0:compile
```

This is the **expected tree pattern**, not an assertion that every plugin version prints identical `+-`, spacing, or log order. Key points to verify:

1. Both `demo-left` and `demo-right` are selected.
2. `demo-common` **is no longer pulled through the `left` branch**.
3. `demo-common` **is still selected through `right`**.
4. Overall, only one `demo-common:1.0.0` artifact is needed on the classpath; Maven does not have to keep two identical copies.

You can filter **only the display** to see `common` more clearly:

```bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=com.example.paths:demo-common
```

**Warning:** `-Dincludes` / `-Dexcludes` of the **`dependency:tree` goal** only filter **which nodes are printed**; they are not `<exclusions>` in the POM and **do not change build dependencies**.

### 6.9. Running the App with the Actual Maven-Resolved Classpath

Because `install` placed the modules into the local repository, you can run:

```bash
mvn -f app/pom.xml org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=com.example.paths.app.App
```

The `exec:java` goal may download the plugin from repositories on its first run. It executes `App.main` with the project's dependencies per Maven's resolved classpath. **The exact two lines printed by Java code are:**

```text
left=common
right=common
```

Maven also prints plugin information and build status depending on version; those logs are not part of the fixed stdout of Java code. Succeeding here aligns with `common` still having a path through `right`.

### 6.10. Control Experiment: Exclude the `right` Branch Too

To test the boundary, **keep the `demo-left` dependency as is**, then add the following **inside the `demo-right` dependency in `app/pom.xml`**:

```xml
<exclusions>
    <exclusion>
        <groupId>com.example.paths</groupId>
        <artifactId>demo-common</artifactId>
    </exclusion>
</exclusions>
```

This is only the **snippet to insert inside the `right` dependency**, not a complete `pom.xml` and not to be inserted at the project root.

Now both `app → left → common` and `app → right → common` are cut. Inspect the tree again:

```bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

In `app`, `demo-common` will no longer have any valid transitive path through `left`/`right`. The `demo-left` and `demo-right` JARs still exist, because exclusions do not delete them. However, when `App` calls `Left.message()` and `Right.message()`, both classes still need `Marker`. Running the `exec:java` command above can result in **`NoClassDefFoundError`** because `Marker` is no longer on the runtime classpath, even though `app` can compile because it does not directly import `Marker`.

That illustrates why **exclusion is not a safe fix if you cut a dependency that an upstream library genuinely needs**. After the experiment, **remove the newly added exclusion from `demo-right`** to restore the working example. In real applications, fixing or replacing the upstream library and testing functionality matters more than merely tidying up the dependency tree.

## 7. How to Pinpoint the Exact Dependency Path Needing an Exclusion

A reliable workflow when encountering an unwanted artifact:

### Step 1 — Identify Coordinates and Goal

Record fully: which artifact, for what issue, and do you want it **gone completely** or simply **not coming through a specific library**?

For example, `org.example:old-logger` collides with your current logger, or an old API is unused. Distinguish wanting to **remove the artifact**, wanting to **upgrade the version**, wanting to **narrow runtime scope**, and wanting to **fail the build by policy**.

### Step 2 — Inspect the Dependency Tree

In the directory containing `pom.xml`:

```bash
mvn dependency:tree
```

If you want to invoke the goal with a pinned version:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

To focus on the artifact:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.example:old-logger
```

`-Dincludes` only filters output. You can also export `DOT` or `JSON` with supported plugin versions:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -DoutputType=dot -DoutputFile=dependency-tree.dot
```

When mediation or filtering hides some paths, inspect the POMs of upstream artifacts and the dependency graph rather than guessing from a single condensed tree.

### Step 3 — Pick the Topmost Modifiable Dependency Edge

If you own the app POM, locate the **direct dependency** actually bringing in the artifact to remove. Place `<exclusions>` right inside that dependency. Do not try to edit JARs directly inside `~/.m2`, nor do you need to edit third-party library POMs.

If the artifact is pulled through **two direct dependencies**, decide whether exclusions are needed on **one** or **both**. If a new dependency added later also pulls it in, old exclusions do not automatically expand to cover the new branch.

### Step 4 — Re-verify the **Resolved Graph**

Re-run `dependency:tree` not only in local dev but also in CI if the project has different profiles/BOMs. Check the actual version and whether the artifact remains. You can combine `dependency:analyze` to spot cases where source directly uses a dependency declared only transitively; analyzer output also requires human interpretation and does not replace testing.

### Step 5 — Run Appropriately Scoped Tests

`mvn clean verify` (or your project's standard build/test pipeline) helps uncover compile errors, unit/integration test regressions, and other failures. Not every compatibility issue surfaces during build: have tests exercising features that used the removed library. If it is a runtime library, also verify the actual classpath and packaged/released artifact.

## 8. Want to Ban an Artifact Globally? Use Policy Checks, Not a Single Exclusion

An exclusion is a **per-branch configuration**. If an organization has a policy forbidding `com.example.legacy:legacy-api` on any dependency path, Maven Enforcer has the **`bannedDependencies`** rule to **fail the build** when an artifact matches a ban rule. The following POM snippet is a plugin configuration:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-enforcer-plugin</artifactId>
            <version>3.6.3</version>
            <executions>
                <execution>
                    <id>ban-legacy-api</id>
                    <phase>validate</phase>
                    <goals>
                        <goal>enforce</goal>
                    </goals>
                    <configuration>
                        <rules>
                            <bannedDependencies>
                                <searchTransitive>true</searchTransitive>
                                <excludes>
                                    <exclude>com.example.legacy:legacy-api</exclude>
                                </excludes>
                            </bannedDependencies>
                        </rules>
                        <fail>true</fail>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This is an **illustrative `<build>` snippet**; do not paste it into the Section 6 example unless you want to enforce the policy. The rule checks the resolved dependency graph when running a lifecycle containing `validate`, and can **halt the build** if a banned artifact remains present. It **does not silently delete artifacts or edit the POM**. You still must add exclusions on each appropriate path, pick an allowed version, or fix upstream dependencies.

You can use patterns and version ranges in Enforcer configuration per the rule's own documentation, yet that syntax **differs** from `<exclusion>` in regular Maven dependencies. Do not copy a multi-colon rule string or wildcard into `<exclusion>` assuming they share the same semantics.

For security requirements, combine version management policies, vulnerability patching, and testing rather than merely adding exclusions. An excluded artifact still called by upstream code can cause runtime failures; keeping the artifact at a patched version may be the right fix depending on the case.

## 9. Common Limitations and Pitfalls

| Error or Misconception | Explanation / How to Handle |
| --- | --- |
| Added exclusion on `library-a`, yet artifact remains in tree | Another path exists, such as `library-b`, a direct dependency, or another module; trace remaining paths |
| Placed `<exclusions>` at the root of `pom.xml` | Not a valid XML position; place inside the right `<dependency>` |
| Added `<version>` inside `<exclusion>` | Exclusions normally match `groupId/artifactId`, not a version-filtering mechanism |
| Excluded `legacy-api` when the goal was upgrading to a newer release | Use `dependencyManagement`/version mediation instead of stripping an API the program needs |
| Excluded direct dependency `library-a` inside `library-a`'s own entry | Exclusions apply to **transitive dependencies passing through A**, not a way to remove A itself; delete or edit the direct dependency if A is unneeded |
| Used `-Dexcludes=...` with `dependency:tree` thinking the classpath changed | Only filters the **displayed tree**; does not modify the dependency graph |
| Changed `<scope>` to "cut a branch" | Scope governs classpaths/phases; not equivalent to per-path exclusion |
| App omits declaring a library it directly imports | Add an appropriate **direct dependency**; do not rely accidentally on transitive paths |
| `NoClassDefFoundError` appears after exclusion | Likely excluded a runtime dependency upstream still needs; restore or fix architecture |
| Different machines print different trees | Check Maven/JDK, active profiles, BOM/`dependencyManagement`, repositories, artifact versions, and plugin versions |
| Exclusion in app yet a Maven plugin still has that dependency | Project dependencies and **plugin dependencies** have separate resolution; exclusions on project dependencies do not control plugin classpaths |
| Ran only `mvn clean` expecting exclusions to be verified | `clean` clears build output; it does not inspect the dependency tree |
| Branch excluded, yet artifact remains in local repository | The local repository is a **cache**; a file on disk does not prove the current build's classpath uses it |
| Enforcer `bannedDependencies` fails despite excluding one branch | Another path to the banned artifact remains; block or replace other eligible paths |

**Distinguish cache from classpath:** `~/.m2/repository` may still retain JARs downloaded in prior builds. Maven exclusions do not "delete files from `.m2`"; what to verify is whether the artifact is present in the **resolved project dependency graph** and classpath of the current build.

**Distinguish project dependencies from plugin dependencies:** exclusions declared on a project dependency do not automatically exclude dependencies used by Maven Compiler Plugin, Surefire, or other plugins to run themselves. Those are separate graphs with different purposes.

**Do not use exclusions to paper over code issues:** if upstream genuinely needs the artifact, an exclusion may let the build pass yet fail on lightly tested feature branches. Prefer updating/replacing the library or fixing upstream dependencies when possible.

## 10. Self-Assessment Exercises

**Exercise 1 — one path remains.** Project A depends on B and C, and both B and C pull in D. Exclude D inside A's B dependency. Can D still enter A? **Yes**, via C.

**Exercise 2 — excluding multiple levels deep.** A → B → C → D → E. A does not own B/C's POMs yet wants to exclude D via branch B. Where is the exclusion placed? **Inside dependency B declared in A**, targeting D's `groupId`/`artifactId`. E also drops along the cut path if no other path exists.

**Exercise 3 — versions and paths.** B pulls in D 1.0, C pulls in D 2.0. A wants D 2.0 while still needing D's API. Consider **dependency management/direct version** and test compatibility; do not treat exclusion as an auto-upgrade button.

**Exercise 4 — understanding tools.** Does `mvn dependency:tree -Dexcludes=some.group:some-artifact` remove the artifact from the classpath? **No**; this parameter only filters the tree-display goal's output.

**Exercise 5 — hands-on experiment.** With the `exclusion-paths` example:
1. Verify `demo-common` arrives via `demo-right` after excluding it on `demo-left`.
2. Add an exclusion for `demo-common` on `right` in `app`, inspect the tree, and try running `App`. Why can a runtime error happen then?
3. Restore the `app` POM and confirm the two lines `left=common` and `right=common`.

**Exercise 6 — global policy.** If team policy forbids artifact D on any path, why is excluding it on B alone insufficient? When is Maven Enforcer `bannedDependencies` needed to fail CI?

One sentence to remember: **`<exclusions>` cuts an artifact along the branch passing through the configured dependency; if another branch reaches the same artifact, Maven can still select it.**

### Official Apache Maven Documentation

- [Introduction to Optional and Excludes Dependencies — exclusions per dependency](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html)
- [Introduction to the Dependency Mechanism — transitive dependencies, scope, and mediation](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Dependency Plugin — usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html)
- [Maven Enforcer Rule — bannedDependencies](https://maven.apache.org/enforcer/enforcer-rules/bannedDependencies.html)
- [Maven POM Reference — dependency and exclusions](https://maven.apache.org/pom.html)
