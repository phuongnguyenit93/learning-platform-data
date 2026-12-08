# Version Ranges and the Risk of Maven Graphs Changing Over Time

In Maven, a dependency can specify a **concrete version** such as `1.4.2` or a **version range** such as `[1.4,2.0)`. A version range does not request a single artifact; it defines a **set of permitted versions** for Maven to resolve based on repository metadata, constraints from other dependency branches, and the configuration of that build run.

An easily overlooked fact: **the same `pom.xml`, with the same Maven command, run at two different points in time can select different dependency versions**. When a new release matching the range appears in the repository, metadata is refreshed, or the repository access environment changes, the dependency graph can change **without editing a single character in Git**.

For example:

```xml
<dependency>
    <groupId>org.example.demo</groupId>
    <artifactId>greeting-lib</artifactId>
    <version>[1.0,2.0)</version>
</dependency>
```

This is an XML snippet inside `<dependencies>` of a POM, not a complete POM. It allows versions from `1.0` upward **excluding `2.0`**. If only `1.1` and `1.2` satisfy all constraints in the current environment, Maven may select `1.2`; when a new matching release appears and metadata is refreshed, the selected version can change.

> **Principle for release builds:** avoid open or dynamically shifting version ranges if the project requires reproducibility. Specify tested versions, manage transitive dependency versions, and inspect the dependency graph after intentional changes.

This lesson explains Maven's version range syntax, version selection mechanics, metadata sources, the difference between ranges and `SNAPSHOT`s, the risks when a dependency graph drifts, and a runnable Java 17 example demonstrating the same POM selecting two different versions after a new artifact is added to the local repository.

## 1. Maven Coordinates and Version Requirements

Normally a dependency is identified by `groupId:artifactId:version`, along with `type` and `classifier` when needed. For a dependency declared as:

```xml
<dependency>
    <groupId>org.example.demo</groupId>
    <artifactId>greeting-lib</artifactId>
    <version>1.1.0</version>
</dependency>
```

`greeting-lib` has a specific **recommended** version in the POM. However, according to Apache Maven's *Dependency Version Requirement Specification*, a single string like `1.1.0` is called a **soft requirement**, whereas `[1.1.0]` is a **hard requirement** accepting only that exact version. Therefore, do not interpret every fixed version string as an absolute hard constraint if the graph has competing version requirements.

Comparison:

| Declaration | Meaning | Flexibility |
| --- | --- | --- |
| `<version>1.1.0</version>` | Prefers version 1.1.0 under soft requirement semantics; the standard way to declare a specific version. | Usually stable for direct dependencies if no significant competing constraints exist. |
| `<version>[1.1.0]</version>` | Hard requirement permitting only 1.1.0. | Cannot pick another version if an incompatible hard constraint exists. |
| `<version>[1.1.0,2.0)</version>` | Hard requirement permitting any version from 1.1.0 up to under 2.0. | Selected version can change as available versions change. |
| `<version>[1.1.0,)</version>` | Permits 1.1.0 and above, with no upper bound. | Higher risk: can pick up new major releases. |
| `<version>(,2.0)</version>` | Permits any version below 2.0, with no lower bound. | Can accept very old versions; requires additional policy. |

**Terminology note:** a single version number is often called a "pinned version" in build practice because it does not ask Maven to search across a range. Yet in Maven's version requirement specification, it **differs from `[version]` in soft vs. hard semantics**. In real projects, use concrete versions paired with dependency management and testing rather than relying on one syntax as the sole guarantee of reproducibility.

## 2. Version Range Syntax: Brackets Matter

Maven uses square brackets `[ ]` for **inclusive** bounds, parentheses `( )` for **exclusive** bounds, and commas to separate bounds.

| Syntax | Permitted Version Set |
| --- | --- |
| `[1.0,2.0]` | `1.0 ≤ v ≤ 2.0`. |
| `[1.0,2.0)` | `1.0 ≤ v < 2.0`. |
| `(1.0,2.0]` | `1.0 < v ≤ 2.0`. |
| `(1.0,2.0)` | `1.0 < v < 2.0`. |
| `[1.5,)` | `v ≥ 1.5`. |
| `(,1.5]` | `v ≤ 1.5`. |
| `[1.5]` | Only the single version `1.5`. |
| `(,1.0],[1.2,)` | Union of two ranges: `v ≤ 1.0` **or** `v ≥ 1.2`; excludes the gap in between. |
| `(,1.1),(1.1,)` | Any version other than `1.1`; can be used to exclude an unwanted version. |

With `[1.0,2.0)`, versions `1.0`, `1.2`, and `1.9` can fall inside the range when Maven compares them in order, while `2.0` is excluded. However, pay close attention to **qualifiers**.

### 2.1. Do Not Confuse Ranges with Pure SemVer

Maven has its own version comparison rules; it **does not guarantee that every version string follows all Semantic Versioning semantics**. For example, per the Maven POM Reference, `2.0-rc1` orders before `2.0` and **can fall inside `[1.0,2.0)`**. If you meant "only the 1.x series, excluding any 2.0 preview releases", this range may not express your intent.

Simulated example:

```text
Version requirement: [1.0,2.0)
1.7.5         -> may be accepted
1.9.0         -> may be accepted
2.0-rc1       -> may be accepted under Maven ordering
2.0           -> rejected due to open upper bound
2.1.0         -> rejected
```

Do not write custom version-parsing logic by splitting strings on dots and comparing integers; qualifiers such as `alpha`, `beta`, `rc`, `SNAPSHOT`, and version normalization affect actual ordering. When strict version policies are needed, pick concrete versions and verify with the Maven/Resolver version in use.

### 2.2. Multi-Interval Ranges Do Not Mean a Fixed List of Versions

The form:

```xml
<version>(,1.1),(1.1,)</version>
```

does not mean "pick 1.0 or 1.2"; it means **exclude `1.1`, and permit other versions in either interval**. When a new version appears in the repository, it can be selected if it satisfies remaining requirements. If you need an exact list of a few approved versions, manage and enforce versions in the build process instead of assuming intervals are finite lists.

### 2.3. When No Version Matches

For instance, a POM requests `[1.5,2.0)`, yet accessible repositories only hold `1.4.0` or `2.0.0`. Maven cannot resolve the dependency under that range; the build can fail reporting no matching version found.

If two branches impose **conflicting hard requirements**, such as one branch accepting only `[1.0]` and another accepting only `[2.0]` for the same artifact, no common version exists and Maven can fail the build. There is no "always pick newest" rule that overrides hard constraints.

## 3. Where Does Maven Find Versions Within a Range?

To pick a version satisfying a range, Maven must know **which versions are available**. This data comes from the repositories Maven uses, including the local repository and configured remote repositories/mirrors.

In a repository following the standard Maven layout, an artifact's metadata can look like:

```text
org/example/demo/greeting-lib/
    maven-metadata.xml
    1.1.0/
        greeting-lib-1.1.0.pom
        greeting-lib-1.1.0.jar
    1.2.0/
        greeting-lib-1.2.0.pom
        greeting-lib-1.2.0.jar
```

Illustrative metadata contents:

```xml
<metadata>
    <groupId>org.example.demo</groupId>
    <artifactId>greeting-lib</artifactId>
    <versioning>
        <versions>
            <version>1.1.0</version>
            <version>1.2.0</version>
        </versions>
    </versioning>
</metadata>
```

This is an **abbreviated XML model**, not full metadata guaranteed on any specific repository. `maven-metadata.xml` informs Maven which versions exist; however, **metadata does not replace the real POM/JAR**. The build must also resolve the artifact, its parent metadata, and related dependencies.

Depending on Maven/Resolver, repository policies, and caching, the process typically involves:

1. Reading the effective POM to determine dependencies and version requirements.
2. Identifying eligible repositories/mirrors, including the local cache.
3. Using metadata to discover candidate versions that may satisfy the range.
4. Combining hard/soft requirements, dependency management, and constraints from other branches.
5. Selecting the required artifacts and downloading/reading their POMs to collect transitive dependencies.
6. Mediating conflicts and building the resulting graph for the project.

The steps above are **conceptual**. Maven Resolver performs collection, conflict resolution, and additional steps; do not treat this as a fixed internal execution sequence across every implementation version.

**The decisive factor:** the set of candidate versions **is data external to the POM**. Therefore, a range makes the result much more dependent on repository state.

## 4. Why Does the Dependency Graph Change Over Time?

Suppose the project never modifies `pom.xml`:

```xml
<dependency>
    <groupId>org.example.demo</groupId>
    <artifactId>greeting-lib</artifactId>
    <version>[1.0,2.0)</version>
</dependency>
```

At hypothetical points in time:

| Point in Time | Known Matching Versions | Potentially Selected Version | Consequence |
| --- | --- | --- | --- |
| T1 | `1.1.0` | `1.1.0` | Graph uses POM and dependency metadata of 1.1.0. |
| T2 | `1.1.0`, `1.2.0` | `1.2.0` | New dependencies may appear or transitive versions may change. |
| T3 | `1.1.0`, `1.2.0`, `1.3.0` | `1.3.0` | APIs, bytecode, licenses, scopes, or transitive dependencies can differ. |

The table assumes **no other competing constraints**, no intervening version management, and that Maven sees the same updated repository metadata. If dependencyManagement, other hard requirements, or unrefreshed caches exist, the selected version may differ from the table.

Changes do not stop at a single node:

```text
At T1:
app
└── greeting-lib:1.1.0
    └── codec:1.0.0

At T2:
app
└── greeting-lib:1.2.0
    ├── codec:2.0.0
    └── audit-api:1.0.0
```

This is an **illustrative graph**; artifact names and versions are not claimed to exist on Maven Central. If a library provider changes dependencies between two releases, Maven can bring a different set of JARs into the application without any change to the app POM. That can impact:

- Compilation results and missing method/class errors.
- Runtime behavior, default configurations, serialized data.
- Artifact, image, or distribution size.
- The set of libraries subject to security, license, and SBOM checks.
- Unit/integration test results, performance, and platform compatibility.
- Conflict mediation order, nearest-definition, and dependencyManagement.

Therefore, **no commit changes** is insufficient to conclude **identical builds**.

## 5. Runnable Experiment: Same POM, Two Library Versions

This example uses **JDK 17+ and a compatible Maven 3.x** to create two mock releases of the same library, install them sequentially into the **local Maven repository**, and observe the app using a version range.

The objective is to demonstrate *version resolution* when **the set of available artifacts changes**. This lab uses mock internal coordinates; it **does not publish to remote repositories** and does not require external network access for the sample library. Maven may still need to download plugins once if they are not cached yet.

### 5.1. Directory Structure

```text
version-range-lab/
├── lib-11/
│   ├── pom.xml
│   └── src/main/java/org/example/range/Greeter.java
├── lib-12/
│   ├── pom.xml
│   └── src/main/java/org/example/range/Greeter.java
└── app/
    ├── pom.xml
    └── src/main/java/org/example/app/App.java
```

Directories `lib-11` and `lib-12` share the **same groupId/artifactId** with **different versions**. They represent **two releases of one artifact**, not two modules to be declared simultaneously in an aggregator. App uses a version range and will have only **one selected version** for this dependency on a normal classpath.

Create the layout via IDE/editor, or via terminal:

Linux/macOS:

```bash
mkdir -p version-range-lab/lib-11/src/main/java/org/example/range
mkdir -p version-range-lab/lib-12/src/main/java/org/example/range
mkdir -p version-range-lab/app/src/main/java/org/example/app
cd version-range-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force "version-range-lab/lib-11/src/main/java/org/example/range" | Out-Null
New-Item -ItemType Directory -Force "version-range-lab/lib-12/src/main/java/org/example/range" | Out-Null
New-Item -ItemType Directory -Force "version-range-lab/app/src/main/java/org/example/app" | Out-Null
Set-Location version-range-lab
```

### 5.2. First Library Version: `lib-11/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.range.training</groupId>
    <artifactId>greeter-lib</artifactId>
    <version>1.1.0</version>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

File `lib-11/src/main/java/org/example/range/Greeter.java`:

```java
package org.example.range;

public final class Greeter {
    private Greeter() {
    }

    public static String message() {
        return "Greeting library version 1.1.0";
    }
}
```

This is a **library** project so it has no `main`; Maven produces a JAR containing the `Greeter` class when running `package` or `install`.

### 5.3. Newer Library Version: `lib-12/pom.xml`

The second POM has the same coordinates as the first, but **version 1.2.0**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.range.training</groupId>
    <artifactId>greeter-lib</artifactId>
    <version>1.2.0</version>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

File `lib-12/src/main/java/org/example/range/Greeter.java`:

```java
package org.example.range;

public final class Greeter {
    private Greeter() {
    }

    public static String message() {
        return "Greeting library version 1.2.0";
    }
}
```

Both JARs have the same FQCN `org.example.range.Greeter` with different `message()` bodies. This is an intentional difference to observe **the exact JAR app received**.

### 5.4. Application POM: `app/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.range.training</groupId>
    <artifactId>range-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.example.range.training</groupId>
            <artifactId>greeter-lib</artifactId>
            <version>[1.1.0,1.3.0)</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.8.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Range `[1.1.0,1.3.0)` allows `1.1.0` and `1.2.0`, while excluding `1.3.0`. It **does not mean only those two versions are allowed**: if `1.2.5` or an eligible release candidate existed in a repository, Maven would consider it too. The lab assumes **no other competing versions exist** in accessible repositories.

File `app/src/main/java/org/example/app/App.java`:

```java
package org.example.app;

import org.example.range.Greeter;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.message());
    }
}
```

The app code does not check the version and branch: it simply calls an API from the dependency. Dependency resolution determines which `Greeter.message()` implementation is present.

### 5.5. First Run: Install Only Version 1.1.0

For reproducible results, start in a lab environment **without any `org.example.range.training:greeter-lib` artifact yet**; remote repositories also have no matching coordinates. If the local cache already has 1.2.0 from an earlier run, this step **no longer demonstrates the "only 1.1.0 available" state**. You may use a dedicated local repository for the lab, provided you use it consistently across all Maven commands and still allow Maven to download required plugins.

From `version-range-lab`:

```bash
mvn -B -ntp -f lib-11/pom.xml clean install
mvn -B -ntp -f app/pom.xml clean package dependency:copy-dependencies
mvn -B -ntp -f app/pom.xml dependency:tree -Dincludes=org.example.range.training:greeter-lib
```

`install` places library `1.1.0` into the local Maven repository. `dependency:copy-dependencies` from the Maven Dependency Plugin copies the selected dependency into `app/target/dependency` by default. `clean` at the start of the app build clears old artifacts before copying new dependencies.

Expected result in the dependency tree, in terms of content (specific log lines and indentation may vary):

```text
org.example.range.training:greeter-lib:jar:1.1.0:compile
```

Run the app on Linux/macOS:

```bash
java -cp "app/target/classes:app/target/dependency/*" org.example.app.App
```

Windows PowerShell:

```powershell
java -cp "app\target\classes;app\target\dependency\*" org.example.app.App
```

**Exact stdout of the Java application in this lab state:**

```text
Greeting library version 1.1.0
```

The classpath uses the `*` wildcard to load JARs in the dependency directory; how the JVM handles wildcards and separators is independent of the Maven POM. Windows uses `;`, while Linux/macOS uses `:`.

### 5.6. Second Run: Add Version 1.2.0 Without Editing the App POM

From the same `version-range-lab` directory:

```bash
mvn -B -ntp -f lib-12/pom.xml clean install
mvn -B -ntp -f app/pom.xml clean package dependency:copy-dependencies
mvn -B -ntp -f app/pom.xml dependency:tree -Dincludes=org.example.range.training:greeter-lib
```

This time the local Maven repository has **two releases**, `1.1.0` and `1.2.0`, of the same artifact, while `app/pom.xml` still keeps the range `[1.1.0,1.3.0)`. Without special conflicting constraints or repository rules, Maven can choose `1.2.0` because it is the higher matching version.

Expected dependency tree line:

```text
org.example.range.training:greeter-lib:jar:1.2.0:compile
```

Same run command:

Linux/macOS:

```bash
java -cp "app/target/classes:app/target/dependency/*" org.example.app.App
```

Windows PowerShell:

```powershell
java -cp "app\target\classes;app\target\dependency\*" org.example.app.App
```

**Exact stdout in the second lab state:**

```text
Greeting library version 1.2.0
```

**What changed:** a newer library version appeared in the candidate set visible to Maven. **What did not change:** `App.java` source code, the dependency range in app's POM, and the build commands. This is a direct illustration of the **graph changing over time** risk.

If your actual result differs, do not conclude Maven is "broken". Check whether you installed the artifacts into the same local repository, whether a higher version in the range exists, what remote metadata was read, whether `dependencyManagement` intervened, and which profiles/settings the plugin ran with.

### 5.7. Observe the Difference Rather Than Just Staring at Stdout

Run:

```bash
mvn -f app/pom.xml dependency:tree
```

Each run shows which `greeter-lib` version Maven used. You can also list the JARs after `dependency:copy-dependencies`:

Linux/macOS:

```bash
ls app/target/dependency
```

Windows PowerShell:

```powershell
Get-ChildItem app/target/dependency
```

The expected filename is `greeter-lib-1.1.0.jar` or `greeter-lib-1.2.0.jar`, respectively. Do not rely solely on filenames to assess bytecode in production; combine the dependency tree, checksums (when needed), tests, and runtime execution results.

**Lab limitation:** installing two versions locally does not fully simulate a real repository manager and network metadata policies. It demonstrates the risk of selecting different versions when the resolvable version set changes, rather than proving every online build upgrades immediately.

## 6. How Do Version Ranges Differ from Transitive Dependencies and Conflicts?

A project can have both **version ranges** and multiple paths to the same artifact:

```text
application
├── adapter-a:1.0
│   └── codec:[1.0,3.0)
└── adapter-b:1.0
    └── codec:2.1.0
```

Here:

- `adapter-a` requests a **version range** of codec.
- `adapter-b` supplies a concrete version requirement `2.1.0`.
- Maven must also evaluate which constraints are soft/hard, which path is closer to root, `dependencyManagement`, and remaining constraints.
- You cannot conclude from the diagram alone that "Maven will definitely pick latest" or "Maven will definitely use 2.1.0" across all configurations.

### 6.1. Nearest Definition Does Not Mean Always Using Newest

For soft requirements, Maven generally applies the **nearest definition** principle: when two dependencies request different versions of the same artifact, the definition closer to the root takes precedence; at equal depth, the first declaration usually wins. This explains many situations where an older version is selected even though a newer one exists on a deeper branch.

Separate mediation example:

```text
app
├── library-a
│   └── codec:1.4.0
└── library-b
    └── helper
        └── codec:2.2.0
```

Without hard constraints or dependency management intervening, `app -> library-a -> codec` is closer to root, so `codec:1.4.0` can be selected instead of `2.2.0`.

**Do not blindly apply** nearest-wins to ignore hard version ranges. Per the Maven POM Reference, hard requirements restrict the set of valid versions; if no version satisfies all hard requirements, Maven can fail.

### 6.2. DependencyManagement Can Alter Selection

A parent POM or the application itself may contain:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.codec</groupId>
            <artifactId>codec</artifactId>
            <version>2.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a **dependency management snippet** and does not add `codec` to the classpath on its own. When `codec` is requested in the graph, management rules can adjust the version and generally take precedence for transitive dependencies over dependency mediation. However, **a concrete version in management is not a license to override conflicting hard requirements**: if the graph contains unsatisfiable constraints, Maven can still report an error.

Importing a BOM via `<dependencyManagement>` is a way to manage a compatible set of versions, yet **a BOM does not create all dependencies on its own** and does not guarantee an immutable dependency graph if ranges or dynamic metadata still exist elsewhere.

### 6.3. Changes Can Originate from Multiple Layers

A build depends on:
- The app POM and parent POMs.
- BOM/dependencyManagement and version expressions.
- Direct or transitive dependency ranges.
- POM metadata of each selected artifact.
- Repositories/mirrors and actually accessible artifact versions.
- Maven/Resolver versions and profile selection configuration.
- `-D` parameters, settings, and cache policies.

Therefore, when two builds differ, do not compare only the application's `pom.xml`. Compare the **effective POM**, **dependency tree**, and **resolution environment**.

## 7. Update Policy, Caching, and Why Versions Do Not Change Immediately

Repository metadata is not necessarily re-downloaded on **every run**. Maven maintains a local cache and per-repository update policies.

In `settings.xml` or appropriate repository configurations, `updatePolicy` can take:

| Value | Practical Meaning |
| --- | --- |
| `always` | Allows checking for updates frequently. |
| `daily` | Checks on a daily cycle; the common default per the Maven Settings Reference. |
| `interval:30` | Checks roughly every 30 minutes. |
| `never` | Does not proactively recheck once data is present under that configuration. |

When Maven sees a new version can depend on **repository policies, local cache, mirror/proxy responses, offline mode, and whether metadata updates succeed**.

Hypothetical example:

```text
T1: repository has greeting-lib 1.1.0
T2: repository publishes greeting-lib 1.2.0
T2+1 minute:
    Machine A still has stale metadata -> may still use 1.1.0
    Machine B fetches fresh metadata -> may use 1.2.0
T3: Machine A's metadata refreshes -> A may select 1.2.0
```

This illustrates **what can happen**, not a mandatory refresh schedule across every Maven version. Even on the exact same Git commit, two runners with different local caches and network states may not see the same set of candidate versions.

### Does `-U` Lock Versions?

No. `mvn -U ...` instructs Maven to force checks for updated SNAPSHOTs and updates per Maven version behavior; it **does not lock the dependency graph**. Refreshing metadata/checking updates can actually **expose a new version** inside a range. Conversely, `-o` (offline) relies only on locally available artifacts/metadata and can fail if dependencies are missing; **offline is not a mechanism guaranteeing the same graph across machines either**, because each machine has a different cache.

Do not use "add `-U`", "run offline", or "randomly delete the cache" as complete solutions for non-reproducible builds. Control versions and repositories first.

## 8. Version Ranges, SNAPSHOTs, and Dynamic Versions: Three Different Risks

| Mechanism | What Can Change | Why Be Cautious? |
| --- | --- | --- |
| `[1.0,2.0)` | The **selected version** can change when a new version matching the range appears. | Same POM can receive different JAR/POM metadata. |
| `1.2.0-SNAPSHOT` | The **binary contents** of the same base SNAPSHOT version can be updated in the repository. | Even when the version string stays identical, timestamped snapshots/builds can differ. |
| `LATEST` / `RELEASE` or legacy "latest" mechanisms | Depends on latest metadata; these special expressions should not be used in modern builds. | Reproducibility risks and differing compatibility across Maven versions; many mechanisms are restricted/discouraged. |

**A version range is not a SNAPSHOT**, though a range can include versions with `SNAPSHOT`/prerelease qualifiers depending on syntax and Maven ordering. If you require only tested releases, **it is not enough** to inspect upper/lower bounds alone: you need repository policies, concrete version choices, and artifact approval rules.

Ideally, release artifacts should be **immutable** at a given GAV. However, on poorly configured repositories, authorized users might overwrite a release or alter published POM metadata. Pinning a version whose artifact bytecode is mutated still breaks reproducibility. Therefore, you need both **immutable repository policies** and integrity checks.

## 9. Risks to APIs, Binaries, and Runtime

A new version within a range can:

1. **Remove or alter APIs**, breaking Java compilation.
2. **Keep compilable APIs while changing behavior**, causing test or business-logic failures.
3. **Change transitive dependencies**, creating conflicts with remaining libraries.
4. **Raise the Java bytecode target**, e.g., a new library requiring a higher JDK than CI provides.
5. **Add native libraries or environment requirements**, causing runtime errors on specific OSes/containers.
6. **Change logging, serialization, or timezone handling**, causing behavioral differences without app source changes.
7. **Bring new licenses or vulnerable dependencies**, affecting release compliance.
8. **Change plugins or code generation** if the change sits in plugin dependencies or extensions rather than project dependencies.

For example, an application compiled against `codec:1.4` that loads `codec:2.0` at runtime can hit `NoSuchMethodError` if the API is no longer compatible. The reverse can happen too: compiling against a new API while runtime only has an old JAR, causing `NoClassDefFoundError` or other errors. Never assume selecting a higher version is automatically safe.

Diagnosis must inspect the **resolved dependency tree, actual classpath, test reports, and final artifact**. A `BUILD SUCCESS` line only indicates that Maven completed the configured steps.

## 10. Observing and Saving Dependency Graph Evidence

The Maven Dependency Plugin provides the `dependency:tree` goal:

```bash
mvn -B -ntp dependency:tree
```

When a repository has multiple modules, target the right POM:

```bash
mvn -B -ntp -f app/pom.xml dependency:tree
```

In the lab, to view only `greeter-lib`:

```bash
mvn -B -ntp -f app/pom.xml dependency:tree -Dincludes=org.example.range.training:greeter-lib
```

A dependency tree tells you **the actual version selected by Maven in that resolution**, not merely the version range written in the POM. If an artifact is absent from the tree when filters are used, check scope, optional, exclusions, management, and plugin version before concluding the dependency is missing.

### 10.1. Exporting the Tree in Machine-Readable Formats

Depending on the Maven Dependency Plugin version, you can export DOT or other structured formats:

```bash
mvn -f app/pom.xml dependency:tree -DoutputType=dot -DoutputFile=dependency-tree.dot
```

A DOT file describes nodes/edges in text; visualizing it requires a DOT renderer such as Graphviz. With a Maven Dependency Plugin supporting JSON:

```bash
mvn -f app/pom.xml dependency:tree -DoutputType=json -DoutputFile=dependency-tree.json
```

JSON output is supported from Maven Dependency Plugin **3.7.0 onward**. Do not assume older Maven environments have this parameter; consult the documentation for the plugin version in use.

A workflow for checking drift:

1. Run the build at a known commit and save the resolved dependency tree.
2. Run the build at another time or after metadata changes.
3. Compare GAV/type/classifier/scope of key artifacts.
4. Look for added/removed nodes, version changes, and scope changes.
5. Inspect the POMs of new dependencies that introduced those nodes.
6. Run tests, vulnerability scans, and review the SBOM when required.

**A tree file or SBOM is a snapshot of one resolution**, not something that locks future builds on its own. Saving them provides useful evidence, but you still need version pinning/repository policies to control the next build.

### 10.2. Is `help:effective-pom` Enough?

`mvn help:effective-pom` shows the merged project model (inheritance, profiles, management...), yet it **is not a complete substitute for `dependency:tree`**. The effective POM may still contain a version range in its declarations; it is not a complete summary of every artifact downloaded and selected after dependency resolution.

When debugging version ranges, use both:
- **Effective POM:** locate which POM, parent, or profile the range came from.
- **Dependency tree:** see the actual resolved version, path, and scope.

If an issue involves repositories/mirrors, also inspect `help:effective-settings` and resolution logs, without sharing settings containing secrets.

## 11. Converting a Version Range into a Controllable Version

Suppose a project declares:

```xml
<dependency>
    <groupId>org.example.range.training</groupId>
    <artifactId>greeter-lib</artifactId>
    <version>[1.1.0,1.3.0)</version>
</dependency>
```

After inspecting the dependency tree and testing version `1.2.0`, one option for release builds is replacing it with:

```xml
<dependency>
    <groupId>org.example.range.training</groupId>
    <artifactId>greeter-lib</artifactId>
    <version>1.2.0</version>
</dependency>
```

This is the common way to declare a specific version, reducing the risk of automatically picking a new version just because a new release appears in the repository. However, as explained in Section 1, a single string is a soft requirement in Maven's specification; stability across the whole graph also requires managing transitive conflicts.

If a single hard requirement is needed, the syntax `[1.2.0]` expresses that, though it does not need to be used for every regular dependency. **Do not mechanically convert an entire POM to `[x]`** without checking how it interacts with BOMs, transitive management, and existing constraints.

### 11.1. Managing Versions in the Parent POM

When multiple modules use the same library, put the version in `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.range.training</groupId>
            <artifactId>greeter-lib</artifactId>
            <version>1.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Each module that actually uses it still declares the dependency:

```xml
<dependencies>
    <dependency>
        <groupId>org.example.range.training</groupId>
        <artifactId>greeter-lib</artifactId>
    </dependency>
</dependencies>
```

`dependencyManagement` does not automatically add the artifact to the classpath. It provides a rule when an eligible dependency is referenced, preventing modules from freely writing different version ranges for the same artifact.

### 11.2. A BOM Is Not a Lockfile

Importing a BOM via `type=pom`, `scope=import` can supply a compatible version set, especially for large frameworks. Yet **importing a BOM does not guarantee the entire graph is completely locked**: the app can still declare ranges elsewhere, transitive graphs of selected versions can differ, and repository artifacts must be immutable.

Maven core does not by default generate and consume a **universal dependency lockfile like `package-lock.json`** from POMs alone. If an organization wants to lock the exact list of resolved artifacts, it must adopt supporting tools/workflows, manage those lock outputs, and verify them in CI; do not assume saving a `dependency:tree` output causes Maven to reuse that exact tree on the next build.

### 11.3. Managing Plugins and the Build Environment

Even when all project dependencies are pinned, a build can still vary if:
- Maven plugins do not have appropriately pinned versions.
- JDK/toolchains differ between CI and local machines.
- Profiles, settings, mirrors, or repositories differ.
- Release artifacts are overwritten, or snapshots are refreshed.
- The build uses timestamps, environmental inputs, or non-reproducible packaging steps.

Therefore, manage **Maven Wrapper/version**, JDK, plugin versions, and other inputs as well. Dependency ranges are a major source of variation, though not the only one.

## 12. When Are Version Ranges Acceptable?

Version ranges are not always wrong. They can be reasonable in deliberate cases, such as:

- A **library/extension** designed to be compatible across multiple API versions with a version-matrix test suite.
- A **testing tool** intending to pick up new versions in a series to run compatibility testing.
- A **nightly/proactive testing** pipeline meant to discover new versions and report dependency changes.
- A platform-governed plugin runtime needing to express a supported version set rather than a fixed release build.

In such cases, you must accept that the dependency graph can change, and add:
- CI logging the exact resolved versions actually selected.
- Tests covering multiple versions at boundaries/targets.
- Repository policies, checksums, and artifact provenance.
- Alerts when the graph changes.
- Safeguards preventing automatic release of untested versions.
- A review process for widening range bounds.

**Never use a wide range like `[1.0,)` just to "automatically get the latest" in a system requiring reliable deployments.** That turns repository metadata into an unreviewed part of software change decisions.

## 13. Common Mistakes

### Mistake 1 — Interpreting `[1.0,2.0)` as "Only Stable 1.x Versions"

Maven has qualifier ordering rules; `2.0-rc1` can order below `2.0` and be accepted by the range. **How to avoid:** check real version metadata or use concrete versions per release policy.

### Mistake 2 — Believing the Same POM Guarantees an Immutable Dependency Tree

A new version can appear in the repository; caches/metadata refresh at different times. **How to avoid:** pin required versions and save/diff before–after graphs.

### Mistake 3 — Confusing `1.2.0` and `[1.2.0]` as the Same Requirement Type

Per Maven's specification, `1.2.0` is a soft requirement whereas `[1.2.0]` is a hard requirement for only that version. **How to avoid:** read syntax carefully and understand conflict resolution.

### Mistake 4 — Assuming Maven Always Picks the Highest Version Regardless of Graph

Hard requirements, nearest definition, dependencyManagement, and other branches all affect the outcome. **How to avoid:** run `dependency:tree` for the right module and profile.

### Mistake 5 — Using `-U` to "Keep Builds Stable"

`-U` does not lock versions; it can refresh metadata and cause a range to select a different version. **How to avoid:** stick to approved versions and manage repositories.

### Mistake 6 — Using `-o` as a Dependency-Locking Strategy

Offline mode merely uses whatever is in the local cache, without ensuring two machines share the same cache. **How to avoid:** use artifact provenance, immutable repositories, and explicit versions.

### Mistake 7 — Looking Only at Direct JAR Names and Ignoring Transitive Dependencies

When a library upgrades from 1.1 to 1.2, its POM can alter `dependencies`, producing a different graph. **How to avoid:** compare the entire tree, not just root nodes.

### Mistake 8 — Looking Only at the Effective POM and Assuming You Know the Resolved Version

The effective POM reflects the model; dependency resolution also involves metadata, repositories, and conflict mediation. **How to avoid:** inspect `dependency:tree` as well.

### Mistake 9 — Lacking Centralized dependencyManagement/BOM

Modules independently specifying different wide version ranges lead to unpredictable selections. **How to avoid:** use consistent parent BOM/management and test.

### Mistake 10 — Using SNAPSHOTs in a Release Build Thinking the Version Is "Fixed"

A `1.2.0-SNAPSHOT` coordinate can change binaries over time. **How to avoid:** use immutable release artifacts and check provenance.

### Mistake 11 — Picking the Highest Version Number While Ignoring API Compatibility

"Newer" does not prove "compatible". **How to avoid:** read release notes, check bytecode/JDK targets, and run tests.

### Mistake 12 — Not Knowing Which Repository Mirror Maven Actually Uses

Mirrors have their own caches and update policies; two environments may see different metadata. **How to avoid:** inspect settings/repository resolution safely without exposing credentials.

### Mistake 13 — Ignoring Hard Requirement Conflicts

One range requiring `[1.0]` and another requiring `[2.0]` have an empty intersection. **How to avoid:** do not blindly use exclusions or overrides; align dependency compatibility using documentation and tests.

### Mistake 14 — Treating an SBOM or Log as a Version-Pinning Tool

An SBOM/tree audits what **already happened**; it does not force Maven to repeat that selection. **How to avoid:** version management, immutable repositories, and CI policies.

## 14. Diagnostic Workflow When Today's Build Differs from Yesterday's

**Step 1 — Select identical source.** Compare Git commit, POM/parent/BOM, Maven Wrapper, and JDK between the two builds.

**Step 2 — Record the exact flags used.** Check `-P`, `-D`, `-s`, `-o`, `-U`, profiles, settings, and repository mirrors. Never expose passwords/tokens.

**Step 3 — Inspect the effective POM.** Identify version ranges in direct dependencies and inherited/managed values.

**Step 4 — Inspect the affected module's dependency tree.** Run `mvn -f path/to/pom.xml dependency:tree` and compare GAV/version/scope between the two builds.

**Step 5 — Check whether a new artifact falls inside the range.** Check metadata/repository history through governed channels. Do not hand-edit repository metadata.

**Step 6 — Check caches and update policies.** Two machines can differ due to local metadata and update policies; do not wipe caches wholesale before saving evidence of the cause.

**Step 7 — Identify all altered transitive branches.** If a JAR's version changed, the new version's POM may have added/removed dependencies. Check `dependency:tree` and security scan reports.

**Step 8 — Test for actual errors.** Run compile, unit tests, integration tests, and verify the runtime classpath; do not guess from version strings alone.

**Step 9 — Pin versions and unify management.** Replace ranges where reproducibility is required, review conflict decisions, and check the effective graph.

**Step 10 — Restore a verifiable build.** Run on a clean runner with access to approved repositories; record the dependency tree/SBOM and artifact checksums for the release process if needed.

Do not wait for a failure to compare graphs. A CI step generating a dependency report after each version bump catches unintended drift early.

## 15. Self-Check Exercises

**Question 1.** A dependency has `<version>[1.0,2.0)</version>`. Under Maven, is version 2.0.0 accepted?

**Answer:** No, because the upper bound is a parenthesis, excluding 2.0. However, qualifiers before 2.0 such as `2.0-rc1` can order below 2.0 and fall inside the range.

**Question 2.** The same POM uses `[1.0,2.0)`. Last week the repository had 1.1; this week 1.2 was added. What can change?

**Answer:** Once Maven sees the new metadata and no other constraints apply, it can select 1.2 instead of 1.1. The POM and source code did not change, yet the dependency graph can differ.

**Question 3.** Are `<version>1.2.0</version>` and `<version>[1.2.0]</version>` identical in Maven's specification?

**Answer:** No. A single string is a soft requirement; a single value in square brackets expresses a hard requirement accepting only that exact version.

**Question 4.** Why can builds differ between Machine A and Machine B even when both checked out the same commit?

**Answer:** Local caches, repositories/mirrors, metadata, update policies, Maven/JDK, profiles, and settings can differ; version ranges also make the available version set affect selection.

**Question 5.** If a project uses version ranges, is checking `help:effective-pom` enough to know which JAR runs in practice?

**Answer:** Not yet. You must check `dependency:tree` and, when needed, the runtime classpath; effective POM does not substitute for dependency resolution output.

**Question 6.** App depends on A with a range; a newer version of A changes its dependency B from 1.0 to 2.0. App does not declare B directly. Can the graph change?

**Answer:** Yes. The POM metadata of the newer version of A brings a different set of transitive dependencies into the graph and can impact conflict mediation.

**Question 7.** Does `-o` guarantee a completely reproducible build?

**Answer:** No. It only uses locally available data and can fail if artifacts are missing. Two machines with different caches can produce different results.

**Question 8.** A release build must produce the same artifacts a month from now. Should you prefer an open range or a tested concrete version?

**Answer:** Prefer a tested concrete version, combined with managed transitive dependencies, immutable release repositories, pinned plugins/JDK, and policy-driven graph verification.

**Question 9.** Two branches supply two hard requirements with an empty intersection. Must Maven pick the one closer to the root?

**Answer:** No. Hard constraints can leave zero valid versions; resolution then fails instead of arbitrarily picking a version that violates constraints.

**Question 10.** In the lab, installing library version 1.2.0 via `mvn install` — does that automatically change the app's version range inside its POM?

**Answer:** No. The POM still contains `[1.1.0,1.3.0)`; only **the version resolved in the next build** can change once local metadata reveals version 1.2.0.

## Official Documentation for Deeper Study

- [Apache Maven – POM Reference: Dependency Version Requirement Specification](https://maven.apache.org/pom.html): soft/hard requirements, range syntax, version order, and qualifiers.
- [Apache Maven – Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, nearest definition, dependencyManagement/BOMs, scopes, and exclusions.
- [Apache Maven – Settings Reference](https://maven.apache.org/settings.html): `repositories`, `mirrors`, `updatePolicy`, `checksumPolicy`, and settings profiles.
- [Apache Maven – Repository Metadata](https://maven.apache.org/repositories/metadata.html): Maven metadata types and versioning purposes.
- [Apache Maven Dependency Plugin – dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): filter parameters and output formats.
- [Apache Maven Dependency Plugin – dependency:copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): copying resolved dependency JARs to inspect the runtime classpath in the lab.
- [Apache Maven – Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): parent, inheritance, aggregation, dependencyManagement.
- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Maven reactor and relationships between modules.
