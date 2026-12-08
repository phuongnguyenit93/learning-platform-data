# Risk of Creating Circular References Between Parent, BOM, and Modules in Maven

## 1. Goal: Distinguish Three Types of Relationships Before Hunting for Cycles

In a multi-module Maven project, a `pom.xml` file can simultaneously inherit a **parent POM**, import a **BOM (Bill of Materials)**, and depend on another **module**. These relationships look alike because all use `groupId:artifactId:version` coordinates, yet Maven processes them at different stages.

An undirected structure can cause **circular parent inheritance**, **circular BOM import**, **reactor cyclic dependency**, or a situation where module A must be built before its own parent/BOM can exist. The usual outcome is that Maven fails to build the effective POM, fails to resolve the project model, cannot compute a build order, or silently falls back on stale artifacts in the local repository.

After this lesson, you will be able to:

1. Distinguish **`<parent>`**, **`<dependencyManagement>` + `scope=import`**, **`<modules>`**, and normal dependencies.
2. Draw dependency arrows in the right direction and spot cycles at the **POM model** or **reactor build** layer.
3. Understand why a parent importing a BOM while the BOM inherits that same parent is a dangerous structure.
4. Separate a standalone BOM, keep the parent lean, enforce one-way module dependencies, and diagnose Maven errors.
5. Practice with a Java 17 / JUnit 5 project suite containing a parent, BOM, and two modules **with no cycles**.

The illustrative context uses Maven 3.9.x with POM model 4.0.0. Maven 4 adds dedicated BOM features and packaging; the `pom`-packaged pattern shown here remains standard for projects requiring Maven 3 compatibility. When diagnosing real issues, always verify the active Maven version.

## 2. Four Different Types of Arrows in Maven

### 2.1. Parent Inheritance: A Module Receives Configuration from a Parent

The child POM declares:

```xml
<parent>
    <groupId>com.example.academy</groupId>
    <artifactId>academy-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

This is an **XML snippet** inside the child POM, not a standalone POM. It expresses the relationship:

```text
app --[parent inheritance]--> academy-parent
```

The parent POM has `<packaging>pom</packaging>`. It lets the child module inherit `groupId` and `version` (when omitted), `properties`, `dependencyManagement`, plugin configuration, and many other elements. The child module retains its own `artifactId`. Maven must resolve the parent chain to construct the module's **effective POM**.

A cycle like `A parent B` while `B parent A` is nonsensical: building A's model requires B, while B requires A. Longer cycles like `A → B → C → A` are equally invalid.

### 2.2. BOM Import: Pulling Version Management Rules Without Adding JARs to the Classpath

A BOM is normally a POM with `packaging=pom` containing `dependencyManagement`. Another project imports it **inside `dependencyManagement`**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.academy</groupId>
            <artifactId>academy-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Relationship:

```text
app --[BOM import]--> academy-bom
```

Importing a BOM brings **managed dependency versions** into the consumer's effective model; this import is **not equivalent** to adding every BOM-managed artifact to `<dependencies>`, and does not automatically put them on the runtime classpath. The consumer must still declare the dependencies it actually uses, absent other project mechanisms.

**This is also a relationship that must be resolved during the POM model-building phase.** If A imports B and B imports A (directly or through intermediate BOMs), Maven has no valid import chain to construct `dependencyManagement`. Such configurations can trigger model/BOM import errors before any source code compiles.

### 2.3. Aggregation: One POM Lists Modules to Build Together

An aggregator POM can declare:

```xml
<packaging>pom</packaging>
<modules>
    <module>core</module>
    <module>app</module>
</modules>
```

That means the aggregator **collects** `core` and `app` so the reactor builds them in the same run. `<modules>` does not make them inherit a parent, nor does it add `core`'s JAR as a dependency of `app`.

This is an easy place to get confused when analyzing cycles: one POM can be **both parent and aggregator**. Placing `aggregator -> module directories` and `module -> parent` side by side looks like two opposing arrows, yet **that is a completely normal Maven structure**—seeing bidirectional arrows on a diagram does not automatically mean the reactor will report a cycle.

Classify edges by **semantics** instead of collapsing everything into an unlabeled graph. `<modules>` specifies build members, whereas `<parent>` specifies model inheritance.

### 2.4. Real Dependency: A Module Needs Another Artifact

For example, `app` uses classes from `core`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.academy</groupId>
        <artifactId>academy-core</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

Relationship:

```text
app --[real dependency]--> academy-core
```

The reactor must build `academy-core` before `app`. If `core` also depends directly on `app`, both projects sit in the reactor forming a dependency cycle, and Maven cannot find a valid build order.

**A managed dependency is not a real dependency.** Placing `academy-core` in a BOM/`dependencyManagement` does not force the reactor to build `core` before `app`. Per Maven guidelines, reactor sorting primarily considers actually declared/used relationships (`dependencies`, plugins, extensions, parents, etc.), while `dependencyManagement` and `pluginManagement` alone do not impose build order.

## 3. Common Invalid Circular Reference Patterns

### 3.1. Circular Parent POM Inheritance

Suppose two POMs are identified as A and B:

```text
A --parent--> B
B --parent--> A
```

POM A has `<parent>` pointing to B, while POM B has `<parent>` pointing to A. Building the effective POM for A requires B; resolving B requires A. Maven reports a model error about circular inheritance or parent resolution, not a missing Java class.

**How to fix:** organize the parent chain strictly in one direction, e.g., `company-parent → product-parent → app` when drawn top-down from parent to child (reversed when drawing the `child → parent` inheritance arrow). The top-level parent must never inherit any of its descendants.

### 3.2. Parent Imports a BOM, While the BOM Inherits That Parent

This is a noteworthy trap because it starts from a seemingly sensible idea: wanting all modules to share versions so the BOM is placed in the parent, while wanting the BOM to use the same plugins/properties so the BOM inherits the parent.

```text
academy-parent --[BOM import]--> academy-bom
academy-bom   --[parent]-----> academy-parent
```

Snippet inside `academy-parent/pom.xml`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.academy</groupId>
            <artifactId>academy-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Meanwhile, `academy-bom/pom.xml` contains:

```xml
<parent>
    <groupId>com.example.academy</groupId>
    <artifactId>academy-parent</artifactId>
    <version>1.0.0</version>
</parent>
```

**These two XML blocks illustrate an invalid configuration; do not assemble them into a runnable project.** To build the parent, Maven must import the BOM; to build the BOM, Maven must resolve the parent the BOM inherits. This cycle can block effective model construction.

Maven's dependency mechanism documentation specifically warns **against letting a POM that imports a BOM be the parent or grandparent of the imported BOM itself**; here the links are expressed in the import and inheritance directions. The practical rule is: **a BOM imported by a parent must be independent of that parent and its ancestor chain**.

### 3.3. Two BOMs Importing Each Other

```text
bom-a --[import]--> bom-b
bom-b --[import]--> bom-a
```

Even with zero Java code, a `dependencyManagement` cycle can make the model unresolvable. If shared versions need centralized management, create an **independent base BOM** imported by both A and B, or consolidate management into a single BOM. A BOM should never depend back on a BOM that consumes it.

### 3.4. Aggregator Imports a BOM That Is Its Own Submodule

A root POM `platform/pom.xml` both lists `<module>bom</module>` and tries to import that BOM in the root POM's own `dependencyManagement`. When Maven builds the root model, the child BOM may not yet be resolvable from any repository; meanwhile, importing the BOM is a prerequisite for building the root. This is a **bootstrap problem**, explicitly warned against in official Maven documentation: **do not try to import a POM defined inside a submodule of the importing POM itself**.

If that BOM also has a parent pointing to the root, it additionally creates the explicit parent/import cycle in section 3.2. Even if the BOM does not inherit the root, importing one's own submodule risks **failing to find the BOM during model building**. Do not mask this by relying on an old copy of the BOM lingering in `~/.m2`: clean builds and CI will still fail.

A subtle distinction: **a root having `<modules>` while children have `<parent>` pointing to root is normal**. The problem lies in **a BOM imported in an un-bootstrappable direction** or a real dependency/plugin cycle, not from the root having modules itself.

### 3.5. Dependency Cycle Between Modules

```text
app  --[dependency]--> core
core --[dependency]--> app
```

When two modules have real dependencies on each other, the Maven reactor cannot find a valid build order from scratch: `app` needs a built `core`, and `core` needs a built `app`. You will typically see an error like `The projects in the reactor contain a cyclic reference`. Exact wording depends on Maven version and configuration.

**Architectural fix:** extract shared interfaces/models down into a lower-level module (e.g., `common-api`), then have both `app` and `core` depend on it in one direction; or invert control via interfaces and dependency injection instead of keeping a physical JAR cycle.

Adding versions to `dependencyManagement` **does not resolve** a cyclic dependency, because the modules still have real `<dependencies>` pointing to each other.

## 4. Error Symptoms and Layer of Origin

| Symptom When Running Maven | What to Investigate |
| --- | --- |
| Circular or unresolvable parent POM | Trace `<parent>` chains of each POM; check coordinates, `relativePath`, and parent availability |
| Error involving BOM `import` / import cycle | Open `dependencyManagement` of the importer and imported BOM; trace `scope=import` chains and BOM parents |
| `Non-resolvable import POM` when BOM is a submodule | Check if BOM is already in repository at model-building time; check whether root imports a child BOM |
| `The projects in the reactor contain a cyclic reference` | Draw dependency/plugin/extension/parent edges among reactor modules and locate the cycle |
| Local machine build PASSES while clean CI FAILS | Local repo may hold stale parent/BOM/JAR artifacts from past builds, masking a bootstrap problem |
| Adding `<modules>` gives a surprising build order | Inspect real dependency/plugin edges; order inside `<modules>` does not override the dependency graph |
| `dependency:tree` does not show an imported BOM | Expected: BOM import is dependency management, not a runtime JAR dependency |
| Maven reports duplicate/mismatched GAV | Check if module POMs collide in coordinates or `relativePath` points to the wrong POM |

Do not assume every error yields one fixed message. Maven may report model building, artifact resolution, or reactor cycle errors depending on which relationship fails first.

## 5. Safe Architecture: Parent, BOM, and Modules in Their Proper Roles

An easy-to-understand layout:

```text
workspace/
├── academy-bom/
│   └── pom.xml              # Standalone BOM, no parent pointing to academy-parent
└── platform/
    ├── pom.xml              # parent + aggregator, DOES NOT import academy-bom
    ├── core/
    │   ├── pom.xml          # parent = platform/pom.xml
    │   └── src/main/java/com/example/academy/core/Greeter.java
    └── app/
        ├── pom.xml          # parent = platform, imports academy-bom
        ├── src/main/java/com/example/academy/app/App.java
        └── src/test/java/com/example/academy/app/AppTest.java
```

Four relationship types in this structure:

```text
platform/pom.xml  --[aggregates]---------> core, app
core              --[parent]------------> platform/pom.xml
app               --[parent]------------> platform/pom.xml
app               --[BOM import]--------> academy-bom
app               --[real dependency]---> core
academy-bom       --[manages version]----> core's coordinates (metadata only)
```

- `academy-bom` **does not inherit** `platform/pom.xml` and **is not a child module** that `platform` needs to import during model construction.
- `platform/pom.xml` only shares build configuration and aggregates modules, **without importing the BOM itself**.
- `app` imports the standalone BOM to obtain `core`'s version. `app` declares a **real dependency** on `core`, so the reactor knows to build `core` before `app`.
- `core` **does not depend back** on `app`, so there is no JAR/module cycle.
- Having root both aggregate `app`/`core` and act as their parent is **valid**, not an invalid cycle.

This example chooses to **install the standalone BOM into the local repository first** and then build the reactor. In an organization, the BOM can likewise be released to an internal repository before consumers build. There is no need to entangle BOM, parent, and modules into one self-bootstrapping cycle.

## 6. Complete Java 17 Practice: A Cycle-Free Architecture

The following example consists of **4 POM files** (BOM, parent, core, app) and 3 Java files. Requires JDK 17+, a compatible Maven 3.9.x, and initial connectivity to download plugins/JUnit. All files use illustrative `com.example.academy` coordinates.

### 6.1. `workspace/academy-bom/pom.xml` — Standalone BOM

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.academy</groupId>
    <artifactId>academy-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.academy</groupId>
                <artifactId>academy-core</artifactId>
                <version>1.0.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

The BOM **manages versions**, has no `<parent>` pointing to `academy-parent`, no `<modules>`, and declares no runtime dependency on `app`. Managing the version of `academy-core` **does not require `core`'s JAR to be built yet** in order to install the POM-packaged BOM.

### 6.2. `workspace/platform/pom.xml` — Parent and Aggregator

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.academy</groupId>
    <artifactId>academy-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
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
        </plugins>
    </build>
</project>
```

The parent sets Java release and plugin versions for child modules. It does not need to import the BOM to achieve that. In a real system, you can also split the **build-config parent** and the **module-grouping aggregator** into two separate POMs; not mandatory, though it sometimes lowers coupling and avoids bootstrap problems.

### 6.3. `workspace/platform/core/pom.xml` — Library Module

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.academy</groupId>
        <artifactId>academy-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>academy-core</artifactId>
</project>
```

**Note:** When copying the snippet above, use the standard `xsi:schemaLocation` value from the other three POMs, i.e., `http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd`. `core`'s `groupId` and `version` are inherited from the parent; its `artifactId` differs from the parent. There is no dependency on `app`, so the lower-level library needs no knowledge of its consumer.

### 6.4. `workspace/platform/core/src/main/java/com/example/academy/core/Greeter.java`

```java
package com.example.academy.core;

public final class Greeter {
    private Greeter() {
    }

    public static String say(String name) {
        return "Hello, " + name + "!";
    }
}
```

This Java 17 library code needs no `main` method because it is a module for consumers rather than a standalone executable.

### 6.5. `workspace/platform/app/pom.xml` — Consumer Module Importing the BOM

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.academy</groupId>
        <artifactId>academy-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>academy-app</artifactId>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.academy</groupId>
                <artifactId>academy-bom</artifactId>
                <version>1.0.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.example.academy</groupId>
            <artifactId>academy-core</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Maven resolves the versions of `academy-core` and `junit-jupiter` from the imported BOM. Still, to actually put `core` onto the classpath, `app` must declare `<dependencies><dependency>...academy-core...`. `scope=test` reflects how the consumer uses JUnit, **not** an attribute imposed by the BOM.

### 6.6. `workspace/platform/app/src/main/java/com/example/academy/app/App.java`

```java
package com.example.academy.app;

import com.example.academy.core.Greeter;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.say("Maven"));
    }
}
```

### 6.7. `workspace/platform/app/src/test/java/com/example/academy/app/AppTest.java`

```java
package com.example.academy.app;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.academy.core.Greeter;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void greeterProducesExpectedMessage() {
        assertEquals("Hello, Maven!", Greeter.say("Maven"));
    }
}
```

### 6.8. Build Commands in the Right Order

Open a terminal **in `workspace/`** from the layout above. First, install the standalone BOM into the local repository; this step **does not need** `core`/`app` built yet:

```bash
mvn -f academy-bom/pom.xml install
```

Next, run the parent's reactor so Maven orders `core` before `app`:

```bash
mvn -f platform/pom.xml clean verify
```

To run the program after building, from `workspace/` on **Linux/macOS**:

```bash
java -cp "platform/app/target/classes:platform/core/target/classes" com.example.academy.app.App
```

On **Windows PowerShell/CMD**, classpath entries are separated by a semicolon:

```powershell
java -cp "platform\app\target\classes;platform\core\target\classes" com.example.academy.app.App
```

Exact stdout **of the final `java` command alone** is:

```text
Hello, Maven!
```

`mvn ... clean verify` prints longer logs depending on machine/JDK/repositories, so do not treat plugin download lines or timings as fixed stdout. `AppTest` runs during the `test` phase; required JARs/plugins must be cached or downloadable from repositories. The Java runtime for this example only needs `App` and `Greeter` classes, so the two `target/classes` directories suffice.

**Why not build `app` standalone right from the start?** If you run `mvn -f platform/app/pom.xml verify` before `core` is in the local repository, Maven cannot resolve `academy-core`. Running from `platform/pom.xml` puts **both `core` and `app`** into the same reactor; `app` is ordered after `core` due to the real dependency. If you only want `app` plus its internal dependencies, use reactor selection `-pl :academy-app -am` from the root.

### 6.9. Review: What Keeps This Example Free of Invalid Cycles?

- The BOM is an independent POM and can be installed before building consumers.
- The parent/aggregator does not import a BOM produced by one of its own modules.
- `core` and `app` both inherit from parent bottom-up (child to parent), while the parent never inherits back from children.
- `app` imports the BOM for version management without requiring the BOM to inherit `app` or the parent.
- `app` depends on `core`; `core` does not depend on `app`.
- The Maven reactor has a valid build order: parent model → `core` artifact → `app` artifact (conceptually; model resolution steps occur prior to compilation).

## 7. Systematic Diagnosis of Circular References

### Step 1. Determine Whether the Error Is in the Model or the Reactor

Run from the root POM of the failing project:

```bash
mvn -version
mvn -e validate
```

`validate` is enough to make Maven construct the project model and reactor for many configuration errors without compiling source code. `-e` prints stack traces for analysis. If it already reports `Non-resolvable parent POM` or `Non-resolvable import POM` before `validate` runs, focus on parent/BOM resolution. If the error reports a `cyclic reference` in the reactor, focus on the inter-module dependency/build graph.

### Step 2. Draw Three Separate Graphs

Use the actual names of the POMs and notation:

```text
PARENT:      module -> parent
BOM IMPORT:  consumer -> imported BOM
DEPENDENCY:  module -> module/library actually needed
AGGREGATION: root -> paths of collected modules
```

Trace `PARENT` and `BOM IMPORT` for model cycles, then inspect real edges among projects participating in the reactor. **Do not treat every `AGGREGATION + PARENT` pair on the same two files as an invalid cycle**: a root serving as both aggregator and parent is a very common Maven pattern.

### Step 3. Check `relativePath` and Coordinates

Maven's parent resolution may check a relative path (usually `../pom.xml` by default) before checking repositories. Check:

- Does `<parent><groupId>...<artifactId>...<version>...` match the real parent?
- Is `relativePath` pointing by mistake to a child POM or a POM with a different GAV?
- Has the parent/BOM been installed/published to a repository used by the consumer?
- Is an **old** copy of the parent/BOM sitting in local cache, letting this machine pass while clean CI fails?

If the parent should only come from a repository, `<relativePath/>` stops Maven 3 from probing `../pom.xml`; however, doing that **does not eliminate a real inheritance cycle**. It only changes how the parent is located.

### Step 4. Inspect the Effective Model and Dependencies (When the Project Loads)

```bash
mvn help:effective-pom
mvn dependency:tree
```

`help:effective-pom` shows inherited configuration and version management; `dependency:tree` analyzes actually resolved dependencies. If model loading itself fails because of a cycle, both commands **will also fail before printing output**. In that case, read the source POMs and trace the graph manually or with external XML analysis tools; do not expect `dependency:tree` to "fix" an import cycle.

### Step 5. Cut the Right Edge Without Skipping Tests

- Parent cycle: **restructure inheritance** so no child POM is an ancestor of itself.
- Import cycle: **extract a standalone BOM** and never import a parent/descendant circularly.
- Module dependency cycle: **extract shared interfaces/models** so lower-level modules do not reference higher-level modules.
- Bootstrap problem: build/release the standalone BOM first before consumers import it, or establish a clean artifact repository workflow.
- Local/CI discrepancy: test in a controlled clean environment, pin versions, and ensure the pipeline has all required artifacts.

Do not switch to `mvn -DskipTests` to "work around" circular POM errors: Maven must build the model and sort the reactor **before** unit tests ever get a chance to run; skipping tests does not resolve cycles.

## 8. Designing Parents, BOMs, and Modules to Reduce Long-Term Risk

| Rule | Why It Helps |
| --- | --- |
| Parent centralizes build/plugin/JDK settings with a clear inheritance direction | Prevents parent from pulling configuration that depends back on children/consumers |
| BOM manages versions and **does not depend back** on an importing parent | Prevents model cycles between parent and BOM |
| If root wants to import a BOM, release the BOM **independently beforehand** and not as a submodule of the importer | Prevents bootstrap problems |
| Foundational library modules never depend on application modules | Keeps the dependency graph topologically sortable |
| `<modules>` only groups projects; `<dependencies>` declares real dependencies | Prevents confusing aggregator with classpath/build dependencies |
| Use explicit release versions for parent/BOM and controlled artifact sources | Prevents CI from relying on unexpected SNAPSHOTs or local caches |
| Enforce one-way dependency between API and implementation | Helps decouple shared interfaces from implementations |
| Review Maven 3 vs Maven 4 rules during migrations | Maven 4 adds new BOM/multi-project models; do not assume identical mechanics to Maven 3 |
| Run checks against a clean CI repository | Catches parent/BOM artifacts "accidentally present" on developer machines |

**Advanced note:** if a BOM itself must inherit a shared configuration POM, that POM still must **not depend on or import back the BOM or any POM depending on the BOM**. Nevertheless, in most projects a BOM only needs a simple POM holding `dependencyManagement`; keeping it standalone is usually easiest to reason about and release.

In Maven 4, official documentation describes a new `bom` packaging for the updated model alongside Maven 3–compatible publishing. Even as tooling evolves, the core design principle remains avoiding parent/import cycles and maintaining a valid module build order.

## 9. Self-Check Exercises

**Scenario A:** `parent` imports `bom`; `bom` has `<parent>` pointing to `parent`. What kind of cycle is this, and which edge do you cut first? Hint: if the BOM does not need to inherit the parent, remove that relationship and configure the BOM independently; or redesign so the BOM is not imported from its own ancestor.

**Scenario B:** Aggregator `root` lists `core` and `app`; both declare `root` as parent, and `app` depends on `core`. Is there an invalid cycle? **Not from that**: this is a valid parent + aggregator setup with a one-way `app → core` dependency.

**Scenario C:** `core` adds a dependency on `app` while `app` already depends on `core`. Maven reports a reactor cycle. Extract `common-api` containing shared models/interfaces so both `core` and `app` depend on it without a cycle.

**Scenario D:** A BOM lives under `root/modules`, and root imports that BOM in `dependencyManagement`. One developer's machine builds fine, yet a freshly set up CI runner cannot find the imported POM. Analyze how an **old BOM artifact in the local repo** can mask a bootstrap problem and why an independent BOM build/release architecture is required.

**Scenario E:** You run `mvn dependency:tree` and Maven fails to resolve the parent. Why is no tree printed? **Because the POM model-building phase failed before Maven could analyze the dependency graph**.

Once you master this lesson, you can distinguish **parent/BOM import cycles during model building** from **inter-module dependency cycles during reactor sorting**, and structure POMs so builds never depend on artifacts they have yet to produce.

### Official Maven Documentation

- [Introduction to the POM — parent inheritance and aggregation](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [POM Reference — parent, dependencyManagement, aggregation](https://maven.apache.org/pom.html)
- [Introduction to the Dependency Mechanism — BOM import and cycles to avoid](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Guide to Working with Multiple Modules — reactor sorting](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Maven Model Builder — effective model and model resolution](https://maven.apache.org/ref/3.9.9/maven-model-builder/)
