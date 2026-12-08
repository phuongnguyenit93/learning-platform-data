# Dependency Mediation and Version Selection in the Maven Graph

## 1. Why Does Maven Need Dependency Mediation?

In a Java application, it is rare for all libraries to be declared directly in `pom.xml`. A library used by the application can in turn pull in other libraries, forming **transitive dependencies**. When multiple paths in the graph lead to **the same artifact but require different versions**, Maven must select an appropriate version for the project's dependency graph.

For example:

```text
app
├── service-a
│   └── common-lib:1.0
└── service-b
    └── common-lib:2.0
```

Can `app`'s classpath simply always contain two versions of `common-lib`? For an ordinary artifact with the same conflicting identity (such as the same `groupId:artifactId` and `jar` type), Maven performs **dependency mediation** to select **one winning version** in the resolved dependency set.

The key rules in Maven 3 are:

1. **Nearest definition wins**: the version defined via the **path closer to the root project** in the dependency graph usually wins.
2. **At equal depth, first declaration wins**: when two candidates are at equal distance, **the path from the dependency declared first** can determine the result.
3. **Direct dependency**: when the project directly declares an artifact's version, it has a one-edge path and is an explicit way to intentionally select a version.
4. **`dependencyManagement`**: can manage transitive dependency versions without adding the artifact as a direct dependency; it is generally applied **before normal mediation rules** within the scope of project dependencies.

This is not an algorithm that "always takes the newest version", nor does "the path declared in the deepest module win". Without understanding this mechanism, you may encounter `NoSuchMethodError`, `ClassNotFoundException`, test results that differ from CI, or inadvertently package a version with a vulnerability.

The goal of this lesson is to: read the graph, accurately predict the version, verify with the Maven Dependency Plugin, distinguish mediation from version management, and know how to lock versions intentionally.

## 2. Distinguishing Artifacts, the Dependency Graph, and the Classpath

### 2.1. How Is an Artifact Identified?

Common Maven coordinates consist of:

```text
groupId:artifactId:version
```

For example, `org.apache.commons:commons-lang3:3.12.0`. In the full resolution context, there are also `type`, `classifier`, `scope`, and other information. When saying "two versions of the same artifact are conflicting", make sure they belong to **the corresponding same artifact key**; two variants with different classifiers/types do not necessarily constitute a version conflict like two default JARs do.

`groupId` and `artifactId` identify the library by name, and `version` specifies the concrete version. In the selected dependency graph, Maven determines the artifact/version required on each classpath according to resolution rules. Do not infer that simply because two JAR files with different versions exist in `~/.m2/repository`, both will be used together at compile time or runtime.

### 2.2. The Source Graph and the Displayed Tree Are Not Entirely Identical

Maven collects the dependencies described by POMs, evaluates scopes, optional/exclusions, dependency management, version requirements, and selects branches/versions. **`dependency:tree` typically displays the resolved result tree**. Branches eliminated due to conflicts or duplicates may not appear in the default output, even though the library's original POM still declares them.

Conceptual diagram:

```text
Collected graph:
  app -> alpha -> X:1.0
  app -> beta  -> X:2.0

After mediation (e.g., alpha takes precedence):
  app -> alpha -> X:1.0  [selected]
  app -> beta  -> X:2.0  [not the winning version]

Resolved classpath: X:1.0
```

**Having a dependency on a module marked "omitted for conflict" does not mean the entire module is dropped.** If `beta` also has its own classes needed by the app, the beta module can still be on the classpath; only the version candidate `X:2.0` is not selected.

### 2.3. The Local Repository Does Not Decide the Winning Version on a "Use What's Available" Basis

The `~/.m2/repository` directory is an **artifact cache** that Maven has downloaded/installed. It can contain multiple versions. Version selection is based primarily on the dependency model and resolution rules; Maven then locates/downloads the corresponding artifact from local/remote repositories. An artifact already present in the cache does not automatically defeat a version selected by mediation.

If the selected version cannot be downloaded, Maven can **fail resolution**; you should not assume Maven will arbitrarily fall back to an older version sitting in the cache.

## 3. The "Nearest Definition" Rule: Preferring Paths Closer to the Root Project

### 3.1. Depth of the Dependency Path

Consider:

```text
app
├── facade
│   └── adapter
│       └── parser:2.0
└── api-client
    └── parser:1.0
```

Count the number of edges from `app` to `parser`:

- `app → facade → adapter → parser:2.0`: **3 edges**.
- `app → api-client → parser:1.0`: **2 edges**.

According to **nearest definition**, `parser:1.0` via the shorter path wins in a typical Maven 3 scenario (assuming no dependency management, version ranges, or other constraints alter the rules). Even though 2.0 is "newer", Maven **does not select 2.0 by default**.

Maven does not evaluate "which module was built more recently", "who wrote a higher version", or "who declared the dependency on the last line". The criterion in question is **the distance from the root project to the candidate node**.

### 3.2. A Direct Dependency Is Only One Edge Away from the Root Project

If `app` directly declares:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>parser</artifactId>
        <version>2.0</version>
    </dependency>
</dependencies>
```

then the path `app → parser:2.0` has only **1 edge**, which is closer than transitive paths. Therefore, the direct version is usually the winning candidate. This is an explicit way to choose a version while also making clear which libraries the app's source code directly depends on.

**However, do not add a direct dependency just to "win" the graph if the app does not use that library.** If you only want to control a transitive version, `dependencyManagement` may be clearer; and regardless of which version is chosen, you still need to test compatibility with upstream libraries.

### 3.3. When "Nearest" Cannot Explain Every Case

Nearest-definition is the foundational rule, but it **does not operate in isolation** from the rest of the Maven resolver:

- `dependencyManagement` can apply a version to a transitive dependency.
- A dependency with an applicable `scope` or `optional` flag may not enter the classpath under consideration.
- `<exclusions>` can cut off a path to an artifact, changing the candidate set.
- Hard version requirements/ranges can restrict valid versions.
- Profiles and parent POMs can alter effective dependencies.
- Plugins have a different dependency graph from project runtime dependencies.

When those factors are present, inspect the **effective POM and the resolved dependency tree**, rather than predicting from a hand-drawn tree diagram alone.

## 4. At Equal Depth: The Earlier-Declared Dependency Can Win

### 4.1. A Simple Tie Case

```text
app
├── alpha
│   └── common:1.0
└── beta
    └── common:2.0
```

Both paths `app → alpha → common` and `app → beta → common` have a length of **2 edges**. When no other version management factor is present, Maven applies the **"first declaration wins"** rule: the order of direct dependencies in `app/pom.xml` can decide the winning version.

With:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>alpha</artifactId>
        <version>1.0</version>
    </dependency>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>beta</artifactId>
        <version>1.0</version>
    </dependency>
</dependencies>
```

`common:1.0` on the alpha branch is typically selected. **Swapping the order of alpha and beta can cause `common:2.0` to be selected**, even without modifying the POMs of alpha or beta.

Therefore, dependency order in a POM is not always merely presentational. However, **reordering dependencies to force a version** is a fragile solution: when another dependency is introduced, the graph might gain a shorter path or a different dependencyManagement entry. State your intent explicitly via a direct dependency or dependencyManagement if the version is an important decision.

### 4.2. The Order of `<modules>` Does Not Replace Mediation

A multi-module aggregator has:

```xml
<modules>
    <module>alpha</module>
    <module>beta</module>
    <module>app</module>
</modules>
```

The module list is for Maven to **collect projects into the reactor**, not a version selection mechanism inside `app`. The reactor sorts the build order based on actual dependency relationships. **The order of `<modules>` is not the priority order for transitive versions.** When analyzing a tie, look at **the order of `<dependency>` declarations in the consumer's effective POM**, along with the other mediation rules.

## 5. `dependencyManagement`: Intentional Version Management

### 5.1. The Difference Between "Managing" and "Adding" a Dependency

`<dependencies>` specifies **which artifacts the project depends on**. `<dependencyManagement>` specifies **how managed information such as version/scope may be applied if that artifact participates in the graph**.

Example `app` POM:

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

This XML snippet **does not automatically pull commons-lang3 into app**. However, if app depends on alpha/beta and those modules bring `commons-lang3` into the graph, the managed version can be applied to the transitive dependency without needing to add a corresponding direct dependency.

According to official Maven documentation, **a project's dependency management takes precedence over normal mediation for transitive dependencies**. Thus, even if alpha appears before beta, the consumer can intentionally manage `commons-lang3` to the approved version.

### 5.2. Direct Dependency Version vs. Managed Version

If `app` declares a direct dependency:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.12.0</version>
</dependency>
```

and a management configuration specifies a different version, do not automatically conclude that management will replace **the explicit version of a direct dependency**. In the standard Maven model, a version declared directly on a consumer's dependency expresses a specific choice; management typically supplies the version for dependencies lacking a version and/or intervenes in the transitive graph. **Verify with the effective POM and dependency tree**, especially with multi-layered parent/BOM imports.

To avoid confusion, specify the primary version in **one intentional place**: use `dependencyManagement` and omit `<version>` in child module direct dependencies, or use a direct version in the consumer when a specific override is needed.

### 5.3. Parent POM and BOM Import

A parent POM can define:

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

Child modules inherit the management configuration according to the Maven model. A BOM with `packaging=pom` can contain a list of managed versions; a consumer imports the BOM using a dependency with `<type>pom</type>` and `<scope>import</scope>` **inside dependencyManagement**, not in regular `<dependencies>`.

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

This is an **illustrative snippet**, which only runs if `platform-bom` exists. Importing a BOM lets you use a managed version table, **without turning every library in the BOM into dependencies**. In situations where the same artifact is managed in multiple places, you must consider import order, declaration precedence in the current POM/parent, and the effective POM, rather than reducing everything to nearest-definition.

**Warning:** A project's `dependencyManagement` does not manage **the internal dependencies of Maven plugins** as though a plugin were a project runtime dependency. Plugin graphs have their own declaration/resolution mechanism. The fact that Maven Compiler/Surefire runs with its own dependency does not mean that JAR appears on the application's classpath.

## 6. Java 17 Practice: Two Equal-Depth Paths and Two Versions of commons-lang3

This example creates a reactor consisting of **a parent + 3 modules**: `alpha`, `beta`, `app`.

- `alpha` declares `org.apache.commons:commons-lang3:3.12.0`.
- `beta` declares `org.apache.commons:commons-lang3:3.14.0`.
- `app` declares a dependency on alpha **before** beta.
- Both libraries `alpha` and `beta` call `StringUtils.upperCase` — an API present in both 3.12.0 and 3.14.0 — so the program can run with whichever version is selected.

The lab intentionally uses two versions available on Maven Central. You need Maven 3.9.x, JDK 17+, the ability to download artifacts/plugins, and to work inside the root directory `mediation-lab`.

### 6.1. Directory Structure

```text
mediation-lab/
├── pom.xml
├── alpha/
│   ├── pom.xml
│   └── src/main/java/com/example/mediation/alpha/Alpha.java
├── beta/
│   ├── pom.xml
│   └── src/main/java/com/example/mediation/beta/Beta.java
└── app/
    ├── pom.xml
    └── src/main/java/com/example/mediation/app/App.java
```

The modules inherit `groupId=com.example.mediation` and `version=1.0.0` from the parent. There are no internal dependency cycles: `app → alpha` and `app → beta`; both alpha and beta pull the commons-lang3 JAR from the repository.

### 6.2. `mediation-lab/pom.xml` — Parent and Aggregator

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.mediation</groupId>
    <artifactId>mediation-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>alpha</module>
        <module>beta</module>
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
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

This parent intentionally **does not define dependencyManagement for commons-lang3**, so that in the first experiment Maven must use mediation. `<pluginManagement>` pins the versions of common lifecycle plugins; it does not manage the version of `commons-lang3` in app.

### 6.3. `mediation-lab/alpha/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.mediation</groupId>
        <artifactId>mediation-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>mediation-alpha</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.12.0</version>
        </dependency>
    </dependencies>
</project>
```

This POM declares commons-lang3 **directly for module alpha**. There is no version mediation between two versions **when building alpha alone**; alpha simply requires 3.12.0. When alpha becomes a transitive dependency of app, this version requirement can compete with beta's requirement.

### 6.4. `mediation-lab/alpha/src/main/java/com/example/mediation/alpha/Alpha.java`

```java
package com.example.mediation.alpha;

import org.apache.commons.lang3.StringUtils;

public final class Alpha {
    private Alpha() {
    }

    public static String label() {
        return StringUtils.upperCase("alpha");
    }
}
```

`StringUtils.upperCase` is present in the commons-lang3 versions used. This is a library class without its own `main()`.

### 6.5. `mediation-lab/beta/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.mediation</groupId>
        <artifactId>mediation-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>mediation-beta</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</project>
```

Beta declares a direct dependency of **beta itself** on commons-lang3 version 3.14.0. Do not confuse "direct of beta" with "direct of app": for app, commons-lang3 is pulled in through beta, so it is a transitive dependency.

### 6.6. `mediation-lab/beta/src/main/java/com/example/mediation/beta/Beta.java`

```java
package com.example.mediation.beta;

import org.apache.commons.lang3.StringUtils;

public final class Beta {
    private Beta() {
    }

    public static String label() {
        return StringUtils.upperCase("beta");
    }
}
```

When built separately, beta uses version 3.14.0 to compile. However, when app runs and Maven has performed mediation, the commons-lang3 version on app's runtime classpath may differ from the version beta used to compile. **This is precisely the binary compatibility risk** if beta relies on an API available only in the newer version.

In this example, `StringUtils.upperCase` exists in both versions, so the code runs in both cases; do not use this simple example to conclude that all version pairs are compatible.

### 6.7. `mediation-lab/app/pom.xml` — alpha Before beta

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.mediation</groupId>
        <artifactId>mediation-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>mediation-app</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example.mediation</groupId>
            <artifactId>mediation-alpha</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>com.example.mediation</groupId>
            <artifactId>mediation-beta</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

This is the most important POM: app neither declares `commons-lang3` directly nor has `dependencyManagement` yet. The two versions of commons-lang3 sit at **equal depth 2**. Because the alpha dependency is listed before beta, **Maven 3 is expected to select commons-lang3:3.12.0 for app**.

### 6.8. `mediation-lab/app/src/main/java/com/example/mediation/app/App.java`

```java
package com.example.mediation.app;

import com.example.mediation.alpha.Alpha;
import com.example.mediation.beta.Beta;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Alpha.label() + " | " + Beta.label());
    }
}
```

Java 17 compiles app because app uses the public classes Alpha and Beta without importing commons-lang3 directly. When app runs, both Alpha and Beta use commons-lang3 from the classpath that Maven resolved for app.

### 6.9. Build the Entire Reactor and Inspect the Winning Version

Open a terminal in the `mediation-lab` directory (containing the parent `pom.xml`):

```bash
mvn -version
mvn clean install
```

Maven will build parent, alpha, beta, and app in the reactor. `install` also installs the modules' POMs/JARs into the local repository so you can invoke the dependency plugin on `app/pom.xml` individually afterward. Although alpha and beta can use different commons-lang3 versions when compiling on their own, **running maven-dependency-plugin on app** is what accurately answers the question "which version was selected for app's graph?".

Run:

```bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

The **expected** dependency structure (omitting logs, parent branches, and non-fixed formatting details):

```text
com.example.mediation:mediation-app:jar:1.0.0
+- com.example.mediation:mediation-alpha:jar:1.0.0:compile
|  \- org.apache.commons:commons-lang3:jar:3.12.0:compile
\- com.example.mediation:mediation-beta:jar:1.0.0:compile
```

The default tree may not display the candidate beta → commons-lang3:3.14.0 because it was resolved out during conflict mediation. **The main verification point is that commons-lang3:3.12.0 is selected in app's graph**, not the number of log lines or the tree's hyphen characters.

To view omitted/conflict details in plugin versions that support it:

```bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true
```

You may see a node labeled something like `omitted for conflict with 3.12.0`, showing that version 3.14.0 was declared on a branch but did not win. If the output formatting differs, focus on the **effective resolved version** rather than assuming every plugin build prints the exact same message.

### 6.10. Run Java and Verify Functionality

Because `mvn clean install` has already installed the modules' artifacts, run from the root directory:

```bash
mvn -f app/pom.xml org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=com.example.mediation.app.App
```

The `exec:java` goal runs app's `main` with the dependency classpath Maven resolved for app. **Both modules can call the StringUtils API**. The exact line printed by the Java code is:

```text
ALPHA | BETA
```

Maven also prints plugin logs and BUILD SUCCESS; those lines **are not part of the fixed output printed by the Java code**.

**Important note:** This stdout proves the code runs; **it does not prove which version won**, because `StringUtils.upperCase` exists in both 3.12.0 and 3.14.0. Use `dependency:tree` to determine the winning version instead of inferring it from the `ALPHA | BETA` line.

### 6.11. Experiment A: Swap the Order of Direct Dependencies in app

In **`app/pom.xml`**, move the `mediation-beta` dependency before `mediation-alpha`, keeping everything else unchanged. Only swap the order of the two `<dependency>` blocks; do not modify `<modules>` in the parent.

Re-run the check command:

```bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

The expected selected version is `commons-lang3:3.14.0`, because both paths still have the same depth, but beta now comes before alpha. Java can still print:

```text
ALPHA | BETA
```

because both API calls are compatible. **Changing POM order can change a JAR on the classpath without changing source code or stdout**, so this is a factor to watch during dependency change reviews.

After the experiment, **restore alpha before beta** as in the original POM before proceeding to the next section.

### 6.12. Experiment B: Use dependencyManagement Without Changing Order

In **`app/pom.xml`**, keep alpha before beta, and insert the following snippet **at the `<project>` level, alongside `<dependencies>`**, not inside a `<dependency>`:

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

This is an **additive snippet**, not a complete POM. Run:

```bash
mvn -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

commons-lang3 version `3.14.0` is expected to be selected, even though alpha is still the first dependency. This illustrates **a consumer intentionally managing a transitive dependency version**. There is no requirement for app to directly import a commons-lang3 class in source code.

Maven may display some nodes with `omitted for conflict` or `version managed from...` when verbose is enabled. The exact message depends on the plugin/resolver; the value to verify is the version in the resolved project dependency graph.

To reset the example to its default state, remove the newly added `dependencyManagement` section. If you want to try the direct dependency approach, replace it with an explicit `<dependency>` for `commons-lang3:3.14.0` in `app/pom.xml`; in that case the artifact is a direct dependency of app, only one edge from the root.

### 6.13. Experiment C: A Version on a Shorter Path

Suppose the graph changes from two equal-depth paths to:

```text
app
├── alpha
│   └── helper
│       └── commons-lang3:3.14.0  (3 edges)
└── beta
    └── commons-lang3:3.12.0      (2 edges)
```

When no dependencyManagement or hard version requirement intervenes, **3.12.0 wins because the path through beta is shorter**, even if alpha appears earlier in app's `<dependencies>`. The diagram here is an **illustrative model**; you are not required to create an additional helper module in the runnable codebase.

That is why "first dependency wins" **only applies in equal-depth tie situations**, and does not replace the nearest-definition principle.

## 7. Factors That Alter Results Beyond the Nearest Rule

### 7.1. `scope` and Paths Permitted onto the Classpath

A `test` dependency can be used on the test classpath but is not on the production runtime classpath in the same way. A `provided` dependency is usually needed at compile/test time but is not packaged by Maven onto the runtime classpath under normal scoping rules. Transitive dependency scopes are also computed according to the scope mediation/derivation matrix.

Therefore, when comparing `dependency:tree` results, you must specify **which scope's graph you are viewing**. Choose `-Dscope=runtime` or inspect the actual build's graph when you need to understand runtime. Do not compare a tree filtered to `test` only against output with all scopes and conclude that version selection is unstable.

### 7.2. `optional` and `<exclusions>` Change the Candidate Paths

- A dependency marked `optional=true` in an upstream POM is not automatically propagated transitively to the consumer.
- `<exclusions>` cuts off an artifact on the branch passing through the dependency where the exclusion is attached. It **does not forbid the artifact from appearing via another branch**.

If app excludes commons-lang3 from alpha but does not exclude it from beta in the example above, the alpha → commons-lang3 path no longer competes, and beta can become the remaining source. That is **changing the set of paths**, not "Maven choosing a higher version".

Before using an exclusion to force a version, check whether alpha actually needs commons-lang3 at runtime. An upstream library compiled against a newer version's API can break if forced to run with an older/different version. `dependencyManagement` or upgrading upstream is usually a more transparent choice.

### 7.3. Version Ranges and Version Requirements

In addition to explicit versions like `3.14.0`, a Maven POM also allows version requirements:

| Declaration | General Meaning |
| --- | --- |
| `1.2` | Soft/recommended version requirement per Maven version requirement semantics |
| `[1.2]` | Hard constraint to exactly 1.2 |
| `[1.2,2.0)` | From 1.2 (inclusive) up to before 2.0 |
| `[1.5,)` | Minimum 1.5 |
| `(,1.0],[1.2,)` | Permitted combined ranges |

Square brackets `[ ]` indicate an inclusive bound; parentheses `( )` indicate an exclusive bound. Whether a version satisfies **hard requirements** is evaluated in the resolver; if no version satisfies all hard constraints, the build can fail.

**Do not oversimplify to "nearest always wins regardless of hard ranges" or "Maven always picks the highest version".** Version requirements have their own selection step during resolution; the nearest-definition explanations in this lesson primarily apply to dependencies with standard versions and no conflicting hard constraints.

In projects requiring reproducible builds, avoid overly broad version ranges for foundational artifacts unless there is a lock/change-control process; test against a specific approved set of artifacts.

### 7.4. SNAPSHOTs, Releases, and the `-U` Flag

An artifact with version `1.0-SNAPSHOT` can be republished under the same SNAPSHOT version. The `mvn -U` flag forces rechecking for updated SNAPSHOTs and unresolved releases from remote repositories; it **does not automatically upgrade every dependency to the highest version** and **does not change mediation rules**.

If the effective POM still requests `commons-lang3:3.12.0`, running `mvn -U` does not mean Maven will automatically pick `commons-lang3:3.14.0`. To change the version, you must update the POM/management/BOM or applicable version conditions.

### 7.5. Profiles and Parent POMs

An active POM profile can add dependencies or manage versions; a parent POM can pass `dependencyManagement` down to children. Two machines running the same source code with different active profiles will have **different effective POMs**, leading to different dependency graphs and version selections.

Before investigating a "my machine picks version X, CI picks Y" bug, compare the actual Maven command, active profiles, effective POM, and repository settings, not just a single line of `pom.xml` in Git.

### 7.6. A BOM Does Not Mean Every Version in the Graph Changes Automatically

Importing a BOM brings the BOM's **managed versions** into dependencyManagement. However:
- it does not automatically add the JARs listed by the BOM to the project;
- a direct dependency with an explicit version has semantics that must be considered separately;
- multiple BOMs managing the same artifact follow precedence/merge rules, so you cannot assume "the last BOM always wins";
- a BOM only manages artifacts matching the exact managed coordinates.

Therefore, when a BOM changes a version but `dependency:tree` still shows a different version, open the **effective POM** and check direct dependencies, parent management, import order, and consumer overrides.

## 8. Verification Tools: dependency:tree, effective-pom, and Related Commands

### 8.1. Viewing the Selected Version

In a project:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

To filter **only the displayed output** for a single artifact:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.apache.commons:commons-lang3
```

`-Dincludes` does not alter the dependency graph/classpath; it only filters the printed lines. `-Dexcludes` on the **tree goal** is also an output filter; **it is not synonymous with `<exclusions>` in a POM**.

### 8.2. Viewing Omitted Candidates

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dverbose=true
```

The verbose tree can additionally print nodes omitted due to conflict or duplicate. **It is for diagnostics**, not necessarily a tree that can be used directly as a runtime classpath because it includes unselected candidates. In normal output, Maven has already applied mediation and removed conflicts before displaying.

### 8.3. Exporting the Graph and Tracking Changes

Formats supported by the dependency plugin include text, DOT, GraphML, TGF, and JSON in recent versions:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -DoutputType=dot -DoutputFile=dependency-tree.dot
```

A DOT file can be used to visualize the graph. This is **plugin-generated output**, not a way to fix mediation. When comparing two revisions, use the same plugin version, same Maven/JDK, same active profiles, and same scope so the results are comparable.

### 8.4. Reading the Effective POM and Active Profiles

```bash
mvn help:active-profiles
mvn help:effective-pom
```

`help:active-profiles` shows which profiles are active. `help:effective-pom` shows dependencies/management after applying parents/profiles. If using settings profiles/BOMs, inspect the corresponding settings as well. **The effective POM is the data for explaining configuration; `dependency:tree` is the data for observing the resolved graph.** The two tools complement each other.

### 8.5. Do Not Use `dependency:tree` as a Substitute for Testing

The tree confirms which artifact/version Maven selected, but it cannot prove API compatibility at runtime. Case:

```text
alpha compiles with commons-lang3:3.12.0
beta  compiles with commons-lang3:3.14.0
app   runs with commons-lang3:3.12.0
```

then an API call **only present in 3.14.0** from beta can lead to `NoSuchMethodError` when app actually enters that code path, even though the tree is completely valid structurally. Unit tests, integration tests, and testing the actual packaged application are mandatory when managing potentially incompatible versions.

## 9. Very Common Errors and How to Handle Them

| Symptom | Possible Cause and How to Check |
| --- | --- |
| Upstream POMs have two versions, but the app tree only prints one | Normal: Maven performed mediation and the other version was omitted/hidden; use verbose to investigate |
| Maven picks an old version even though a newer version exists on another branch | The path to the old version may be shorter or win a tie; check the graph and dependencyManagement |
| Swapping dependency order changes the version | Two candidates are at equal depth; first-declaration tie-break; lock the version via management |
| Added a version in dependencyManagement, but app does not have the JAR | Management does not add a dependency on its own; the artifact only appears when there is an actual dependency path |
| Added management, yet the version is still unexpected | Check whether a direct dependency has an explicit version, effective POM, parent/BOM/profile, and version requirements |
| `NoSuchMethodError` after upgrading another library | Runtime may select a version lacking an API that an upstream compiled against; check the tree and compatibility |
| `mvn -U` does not change the selected version | `-U` does not alter mediation rules or automatically upgrade declared versions |
| Clearing the `.m2` cache still selects the same old version | The cache is not a version selection criterion; you must fix the graph configuration when needed |
| App directly imports a class from a library only reached via a transitive path | Declare a direct dependency so it is not accidentally changed when upstream changes its graph |
| Running tree in module alpha shows 3.12.0, while in app it shows 3.14.0 | Normal: mediation runs per **distinct root project** |
| A plugin still uses a different version from the project graph | Plugin dependencies have their own graph; app's dependencyManagement does not automatically manage them |
| The `-Dincludes` flag makes a JAR "disappear" from output | Only filters tree serialization; does not remove it from the resolved classpath |
| CI picks a different version than local | Compare Maven version, profiles, effective POM, settings, repository metadata, and build command |
| Added `<exclusions>` to dodge a conflict and app fails at runtime | May have excluded an artifact upstream actually needs; try dependencyManagement and re-test |

### Recommended Troubleshooting Workflow

1. **Reproduce:** identify the exact failing command (e.g., `mvn clean verify`), Maven/JDK versions, and profiles/parameters.
2. **Inspect the result:** run `dependency:tree` on **the affected module**, not just at the aggregator root.
3. **Find the cause:** enable `-Dverbose=true` to see omitted versions; determine path lengths, declaration order, and management.
4. **Inspect the model:** use `help:effective-pom` to identify managed versions, direct explicit versions, parents/BOMs/profiles.
5. **Choose the control mechanism:** use a direct dependency if source actually uses the artifact, dependencyManagement/BOM to lock shared versions, or exclusions when you want to cut off an unwanted path.
6. **Verify compatibility:** run `clean verify` and test runtime under representative conditions; check for `NoSuchMethodError`/`ClassNotFoundException` if any occur.
7. **Keep the decision explicit:** document why a version is pinned and the conditions for upgrading, so no one accidentally swaps dependency order in the future and alters the classpath.

## 10. Self-Assessment Exercises

**Exercise 1 — nearest.** Given the graph:

```text
app -> A -> B -> Z:2.0
app -> C -> Z:1.0
```

Which version normally wins if no other factors apply? **Z:1.0**, because the path is shorter.

**Exercise 2 — tie.** `app` declares direct dependencies `alpha` before `beta`; alpha → X:1.0 and beta → X:2.0 are both two edges away from app. Without other management/ranges, which version wins? **X:1.0**. What if the order of alpha and beta is swapped? **Possibly X:2.0**.

**Exercise 3 — direct dependency.** If app adds a direct dependency `X:2.0`, how many edges is the distance app → X? **One**, and this is a way to make the consumer's version intent explicit.

**Exercise 4 — management.** App manages `X:2.0` via dependencyManagement, but there is no dependency path to X at all. Will X be automatically downloaded as a runtime dependency? **No**.

**Exercise 5 — compatibility.** A module was compiled against library 3.14.0, but app mediation selected 3.12.0. The tree can PASS, yet what kind of runtime error might occur? **`NoSuchMethodError`** if an API present only in the newer version is called.

**Exercise 6 — tool.** Does `mvn dependency:tree -Dincludes=group:artifact` change mediation? **No**, it only filters the output.

**Exercise 7 — bonus.** Why does a parent POM have `dependencyManagement` with a new version, yet the `surefire` plugin still uses its own dependency version? **Because project dependencies and plugin dependencies do not share the same graph.**

### Key Takeaways

**Nearest definition picks the closest path; at equal depth, the earlier-declared path can win; dependencyManagement lets the consumer actively control transitive versions.** Predict using the graph, confirm with `dependency:tree`, verify configuration with `help:effective-pom`, and verify compatibility with actual build/test runs.

### Official Documentation

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference: dependencies, management and version requirements](https://maven.apache.org/pom.html)
- [Maven Dependency Plugin — dependency:tree goal](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Resolver — How Resolver Works](https://maven.apache.org/resolver/how-resolver-works.html)
- [Maven — Common Misconceptions About Dependency Resolution](https://maven.apache.org/repositories/dependency-resolution-misconceptions.html)
- [Maven Guide — Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
