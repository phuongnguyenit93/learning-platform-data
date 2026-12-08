# Direct Dependencies, Transitive Dependencies, and the Graph Maven Builds

A Java application rarely uses only the libraries listed directly in its `pom.xml` file. Library A may need library B; B in turn needs C. Apache Maven reads the dependency information of artifacts and computes the **dependency graph** that the project actually uses. Understanding this graph helps explain why a JAR appears on the classpath, why Maven picks a different version than expected, and why a build breaks when upgrading a seemingly unrelated dependency.

This lesson distinguishes **direct dependencies** from **transitive dependencies**, describes how Maven collects, filters, and mediates the graph, and then walks through a practical Java 17 three-module example. Topics such as `scope`, `optional`, `exclusions`, `dependencyManagement`, and `dependency:tree` are explained insofar as they affect the graph.

> Quick rule of thumb: a dependency declared in `<dependencies>` of the current POM is direct; a dependency brought in through another dependency's POM is transitive. **The graph Maven uses does not necessarily keep every branch and every version that appeared in the source POMs.** Maven also considers scope, `optional`, exclusions, dependency management, and conflict mediation.

## 1. What Is a Maven Dependency?

In Maven, most dependencies are described by artifact coordinates, typically with the three main components `groupId:artifactId:version`. When needed, `type`, `classifier`, and `scope` are also included.

Example of a Java library used at compile time:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>text-utils</artifactId>
        <version>2.4.0</version>
        <scope>compile</scope>
    </dependency>
</dependencies>
```

This is only an **XML snippet inside `<project>`**, not a standalone POM. `org.example:text-utils:2.4.0` is an illustrative coordinate and does not assert that a real artifact exists on Maven Central.

Key elements:

| Field | Role | Key Points to Remember |
| --- | --- | --- |
| `groupId` | Group identifier. | Usually follows the organization namespace. |
| `artifactId` | Artifact name within the group. | Used with `groupId` and `version` to identify the artifact. |
| `version` | Desired or managed version. | May be affected by management/mediation rules for transitive dependencies. |
| `type` | Artifact type, normally defaulting to `jar`. | Not every dependency is a JAR. |
| `classifier` | Artifact variant when published. | For example, a sources artifact or a specialized build. |
| `scope` | Dependency scope for compile, test, runtime, and propagation across branches. | `compile` is the default scope if omitted. |
| `optional` | Marks a dependency not to be propagated automatically to consumers of this artifact. | Takes effect for projects depending on that library. |
| `exclusions` | Prevents an artifact from passing through the specified dependency branch. | Does not automatically remove the artifact from other branches. |

Maven needs more than just the JAR file: to know what a library depends on, it also uses the artifact's **POM metadata** resolved from the reactor, local repository, or appropriate remote repository. Therefore, having a JAR on disk does not mean Maven has accurate dependency information if the associated POM is missing or incorrect.

## 2. What Is a Direct Dependency?

A **direct dependency** is an artifact listed by the current project in `<dependencies>` of its effective POM model. A dependency can also be **inherited** from a parent's `<dependencies>`; in that case it sits at the direct level of the child model even though the declaration line comes from the parent.

Suppose the `shop-app` project has:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>order-service</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

For this project, `order-service` is a direct dependency. Maven can place the corresponding artifact on the classpath according to the scope and lifecycle being executed.

This **does not mean the source code necessarily uses Java classes from every direct dependency**. A dependency might only be needed at runtime; an old declaration might no longer be used. To know which classes are used and which dependencies are redundant, you must analyze bytecode or source code with an appropriate tool rather than looking solely at the POM list.

**Best practice:** if a module's source code directly `import`s and uses APIs from library C, you should declare C as a direct dependency rather than relying on library B happening to bring C in as a transitive dependency.

## 3. What Is a Transitive Dependency?

A **transitive dependency** is a dependency Maven discovers when following the dependencies of an artifact already used by the project.

```text
shop-app
    |
    +-- order-service              (direct)
            |
            +-- domain-model       (transitive, level 2)
                    |
                    +-- value-codec (transitive, level 3)
```

If `shop-app` declares `order-service`, and `order-service`'s POM declares `domain-model`, Maven can bring `domain-model` into `shop-app`'s dependency set without needing a second declaration line. Similarly, `value-codec` can appear through `domain-model`.

An **edge** in the graph represents "the artifact on the left has a dependency on the artifact on the right." The graph may have multiple paths to the same artifact. When displayed as a **tree**, a node may be repeated or hidden when another version is omitted; a tree display is one view of the graph, not proof that the true graph is always a tree with no converging branches.

Key concepts:

- **Root:** the project being analyzed, e.g., `shop-app`.
- **Node:** an artifact or project with coordinates, scope, and associated metadata.
- **Edge:** a dependency declaration.
- **Depth:** the number of edges from the root project to the dependency along a path.
- **Direct dependency:** normally at depth 1.
- **Transitive dependency:** discovered via a path of depth 2 or greater.
- **Resolved dependency graph:** the graph after Maven applies resolution, scope, and conflict rules.

Maven has no fixed limit on transitive "levels"; however, if metadata creates an invalid dependency cycle, resolution may fail. The dependency graph is a tool for tracing relationships between artifacts, not a "per-Java-class import map."

## 4. How Does Maven Build the Dependency Graph?

Conceptually, a project's dependency resolution process can be understood as follows:

```text
                  Current POM
                       |
                       v
           Build effective POM
            parent + profiles + ...
                       |
                       v
          Collect root dependencies
           and dependencyManagement
                       |
                       v
           Resolve artifacts/POMs
            of root dependencies
                       |
                       v
          Follow dependency metadata
           to collect transitive nodes
                       |
                       v
        Apply scopes, optional, exclusions
             and version management
                       |
                       v
          Mediate competing versions
          and finalize the used graph
                       |
                       v
          Build classpath per target
          compile / test / runtime / plugin
```

This diagram is an **explanatory model**, not a claim about the internal method ordering inside Maven Resolver. In practice, collection, transformation, mediation, and scope selection are interrelated and may occur across multiple phases.

Inputs that strongly influence the result:

1. **Effective POM:** directly declared and parent-inherited dependencies, active profiles, and `dependencyManagement` information.
2. **POMs of downloaded libraries:** each artifact can have its own parent, dependencies, `optional`, exclusions, and dependency management.
3. **Repository settings:** mirrors, local cache, accessible repositories, permissions, and network state.
4. **Scope/type/classifier:** the same `artifactId` can have different types or variants, and not every scope propagates transitively.
5. **Version selection rules:** when multiple paths lead to the same artifact with competing versions, Maven must select one version to use.
6. **Maven command/goal:** the classpaths needed for compile, test, and runtime are not completely identical.

Therefore, looking at a child POM **is not enough to list all final JARs**. Run `mvn dependency:tree` in the right module and with the right profile of the real build to see what Maven has resolved.

## 5. Complete Example: Three Java 17 Modules and a Transitive Branch

The sample project has three modules:

- `api-contract`: defines how to format a greeting message.
- `business-service`: uses `api-contract` to implement the service.
- `cli-app`: calls `business-service`.

**Dependency relationships:**

```text
cli-app
    |
    +-- business-service      (direct for cli-app)
             |
             +-- api-contract (transitive for cli-app)
```

From `business-service`'s perspective, `api-contract` is a **direct** dependency. Directness/transitivity **always depends on the root project being examined**.

### 5.1. Directory Tree

```text
dependency-graph-demo/
├── pom.xml
├── api-contract/
│   ├── pom.xml
│   └── src/main/java/io/example/contract/GreetingContract.java
├── business-service/
│   ├── pom.xml
│   └── src/main/java/io/example/service/BusinessService.java
└── cli-app/
    ├── pom.xml
    └── src/main/java/io/example/app/App.java
```

The four `pom.xml` files form a Maven reactor with a parent and three modules. The Java files under `src/main/java` match their packages accurately.

### 5.2. Parent POM: `dependency-graph-demo/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>io.example.training</groupId>
    <artifactId>dependency-graph-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>api-contract</module>
        <module>business-service</module>
        <module>cli-app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <pluginManagement>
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
        </pluginManagement>
    </build>
</project>
```

Here `packaging=pom` fits a parent/aggregator. `<modules>` decides which modules are collected by the Maven reactor when invoked from the root, whereas `<parent>` in each module determines the inheritance relationship. Those are **two different mechanisms**.

The parent does not declare direct dependencies between modules, because not every module uses every other library. Direct relationships are placed in the POM of the module that actually uses them.

### 5.3. Module C: `api-contract/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>io.example.training</groupId>
        <artifactId>dependency-graph-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>api-contract</artifactId>
</project>
```

`api-contract` declares no external dependencies. It is the leaf node of the dependency path in this example.

File `api-contract/src/main/java/io/example/contract/GreetingContract.java`:

```java
package io.example.contract;

public final class GreetingContract {
    private GreetingContract() {
    }

    public static String format(String name) {
        return "Hello, " + name + "!";
    }
}
```

This class does not depend on any library outside the JDK.

### 5.4. Module B: `business-service/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>io.example.training</groupId>
        <artifactId>dependency-graph-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>business-service</artifactId>

    <dependencies>
        <dependency>
            <groupId>io.example.training</groupId>
            <artifactId>api-contract</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

`api-contract` is **direct** for `business-service`. Omitting `scope` means `compile` by default.

File `business-service/src/main/java/io/example/service/BusinessService.java`:

```java
package io.example.service;

import io.example.contract.GreetingContract;

public final class BusinessService {
    private BusinessService() {
    }

    public static String greet(String name) {
        return GreetingContract.format(name);
    }
}
```

The line `import io.example.contract.GreetingContract;` shows that this module uses code in `api-contract`. It needs the direct dependency to compile.

### 5.5. Module A: `cli-app/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>io.example.training</groupId>
        <artifactId>dependency-graph-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>cli-app</artifactId>

    <dependencies>
        <dependency>
            <groupId>io.example.training</groupId>
            <artifactId>business-service</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

This POM **does not declare `api-contract`**. However, `business-service`'s metadata has a dependency on `api-contract`, so Maven can place `api-contract` into the **transitive** graph of `cli-app`.

File `cli-app/src/main/java/io/example/app/App.java`:

```java
package io.example.app;

import io.example.service.BusinessService;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(BusinessService.greet("Maven"));
    }
}
```

`App` directly uses `BusinessService`; there is no `import` of `GreetingContract`. However, at runtime, `BusinessService` needs classes from `api-contract`, so that transitive dependency still needs to be on the runtime classpath.

### 5.6. Compiling and Running

Requirements: JDK 17 or newer, compatible Maven, and permission to download Maven plugins if not already in the local cache. From the `dependency-graph-demo` directory:

```bash
mvn -version
mvn -B -ntp clean package
```

From the same root directory, run with a classpath containing all three modules:

Linux/macOS:

```bash
java -cp "cli-app/target/classes:business-service/target/classes:api-contract/target/classes" io.example.app.App
```

Windows PowerShell:

```powershell
java -cp "cli-app\target\classes;business-service\target\classes;api-contract\target\classes" io.example.app.App
```

The **stdout of the Java program**, when run with the files above, is exactly:

```text
Hello, Maven!
```

The classpath separator is `:` on Linux/macOS and `;` on Windows. The command above uses `target/classes` directories for easy observation; when running a real application, the classpath needs to contain the artifacts and appropriate runtime dependencies. Maven's default JAR packaging **does not automatically create a fat/uber JAR** containing all dependencies.

If you remove `api-contract` from the manual classpath while still calling `BusinessService.greet`, the program may encounter `NoClassDefFoundError` or a related class-loading error. That is the symptom of a missing required runtime dependency.

### 5.7. Why Can the Example Build Even Though the App POM Does Not Mention `api-contract`?

Maven sees `cli-app -> business-service -> api-contract`. Because both edges use the default `compile` scope, `api-contract` is propagated to `cli-app`'s compile and runtime classpaths.

However, if `App.java` begins to **directly import `io.example.contract.GreetingContract`**, you should add `api-contract` to `<dependencies>` of `cli-app`. Reason: the app source code now directly depends on the contract API; declaring it explicitly protects the project if `business-service` changes its graph someday.

## 6. Using `dependency:tree` to Read the Actual Graph

The Maven Dependency Plugin has the `dependency:tree` goal. It shows the dependencies and paths from the root project, as resolved by Maven.

At the example root, run:

```bash
mvn -B -ntp clean install
```

Running `install` here places the built module artifacts into the **local Maven repository**, so that you can subsequently run `dependency:tree` specifically on the app POM without depending on whether the plugin can see reactor artifacts in a standalone invocation. `install` modifies the machine's local repository; it **does not deploy to a remote server**.

After install succeeds:

```bash
mvn -f cli-app/pom.xml dependency:tree
```

An **illustrative tree snippet** of the selected dependencies looks like this; the plugin may print additional headers, plugin info, and timing:

```text
io.example.training:cli-app:jar:1.0.0
\- io.example.training:business-service:jar:1.0.0:compile
   \- io.example.training:api-contract:jar:1.0.0:compile
```

Indentation indicates that `business-service` sits directly under `cli-app`, while `api-contract` comes through `business-service`.

**Note:** the output of `dependency:tree` is the dependency graph of the **selected project**, not a combined chart of every module in a repository. If you run this goal on a multi-module reactor, Maven may run the goal for each module and print multiple separate trees. To analyze `cli-app`, specify its POM with `-f`.

### 6.1. Finding Why an Artifact Is Present

Suppose you want to know which branch brings in `api-contract`:

```bash
mvn -f cli-app/pom.xml dependency:tree -Dincludes=io.example.training:api-contract
```

The Dependency Plugin's `includes` parameter filters by artifact coordinates. The output can preserve the ancestor nodes needed to show the path; do not expect other unrelated subtrees to still appear. For more complex searches, you can use `groupId:artifactId:type:version` syntax with wildcards supported by the plugin.

You can restrict the scope:

```bash
mvn -f cli-app/pom.xml dependency:tree -Dscope=runtime
```

The `scope` flag here is a **plugin filter** on the resolved tree; it does not modify the `scope` declared in the POM. Check the command line and plugin version if the output differs from expectations.

### 6.2. Exporting the Graph to a File for Analysis

This goal supports the default `text` format; modern plugin versions also support `dot`, `graphml`, `tgf`, and `json` (JSON starting from Dependency Plugin 3.7.0).

Example:

```bash
mvn -f cli-app/pom.xml dependency:tree -DoutputType=dot -DoutputFile=dependency-tree.dot
```

This is **DOT output containing graph data**, not a PNG/SVG image. To view it visually, you can use Graphviz or a DOT-compatible tool. The output file should be created in a managed location; its relative path may depend on the project base directory and how the goal handles output.

If using JSON for automated processing, you need a plugin version that supports `outputType=json`:

```bash
mvn -f cli-app/pom.xml dependency:tree -DoutputType=json -DoutputFile=dependency-tree.json
```

Do not write a parser relying on fixed whitespace of text output if you need stable machine-to-machine integration. Structured formats can be more convenient; nevertheless, always verify the plugin version, scope rules, and the data being resolved.

### 6.3. Seeing Which Dependencies Were Omitted During Conflicts

Maven Dependency Plugin versions provide the `verbose` parameter to additionally display omitted nodes dropped due to duplicate or conflict mediation, within what the plugin supports:

```bash
mvn -f cli-app/pom.xml dependency:tree -Dverbose
```

When reading lines containing "omitted for conflict" or "omitted for duplicate", that is the explanation for why a path **was not kept as a separate artifact in the final tree**. Log line formatting can vary across plugin versions; do not infer that Maven is loading two versions simultaneously just because both appear in diagnostic output.

Maven may need to download POMs/JARs from remote repositories if the local cache lacks them. If the goal reports `Could not resolve dependencies`, that is a real resolution error, not proof that the dependency tree does not exist.

## 7. When Two Branches Require Two Versions of the Same Artifact

This is a **dependency conflict**, or version conflict. One library may require `codec:1.0` while another needs `codec:2.0`; Maven must decide which version is used in the project's graph.

Example (abbreviated coordinates, not plugin output):

```text
app
├── adapter-a:1.0
│   └── codec:2.0
└── adapter-b:1.0
    └── helper:1.0
        └── codec:1.0
```

The path `app -> adapter-a -> codec` has **two edges**; the path `app -> adapter-b -> helper -> codec` has **three edges**. Under Maven's standard mediation rule, **"nearest definition"** picks the version closer to the root, which here is `codec:2.0`.

Key takeaway: Maven **does not simply pick the highest or newest version**. Distance from the root matters more than the version number in the default mediation rule.

### 7.1. When Depths Are Equal, the First Declaration Wins

```text
app
├── adapter-a:1.0
│   └── codec:2.0
└── adapter-b:1.0
    └── codec:1.0
```

Both paths are two edges long. With the app's dependency order as shown in the diagram, the **first declaration wins** at equal depth, so `codec:2.0` can be selected. Reversing the order of declarations at the same depth can change the mediation result.

Thus dependency order sometimes affects the outcome during equal-depth conflicts. However, **you should not rely on reordering as a long-term version management strategy**; version choices should be declared explicitly when stability is needed.

### 7.2. Declaring a Direct Dependency to Choose the Version

If `app` truly needs `codec:2.0`, you can declare it directly:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>codec</artifactId>
        <version>2.0</version>
    </dependency>
</dependencies>
```

This is an illustrative XML snippet. The direct path `app -> codec:2.0` has depth 1, usually closer than transitive paths. However, **choosing 2.0 does not prove that libraries on other paths are API/ABI compatible**. You must build, test, and verify actual compatibility.

A higher version of an artifact is not automatically "better" for every library. Differences between the API a dependency was compiled against and the API present on the runtime classpath can cause errors such as `NoSuchMethodError`, `ClassNotFoundException`, or `NoClassDefFoundError`.

## 8. `dependencyManagement`: Managing Versions Without Automatically Adding Dependencies

You can place version decisions in `<dependencyManagement>` of the current POM or parent POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>codec</artifactId>
            <version>2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a **management rule**: when `codec` is referenced in an appropriate context (directly without a version, or transitively), Maven can use the managed version. **Simply declaring it in `dependencyManagement` does not make `codec` appear on the classpath** if no dependency actually needs it.

Distinction:

| Mechanism | Effect |
| --- | --- |
| `<dependencies>` | Declares the dependencies the project actually uses. |
| `<dependencyManagement>` | Centralizes rules for dependency version/scope/metadata when they are referenced appropriately. |
| `<pluginManagement>` | Manages plugin version configuration when plugins are used; does not manage the project's library graph. |
| `<modules>` | Collects modules into a Maven reactor; does not automatically create dependency edges between them. |
| `<parent>` | Inherits the parent POM model; does not mean the parent is a Java library on the classpath. |

For **transitive dependencies**, `dependencyManagement` in the root project can take precedence over the nearest-definition rule in determining the version. However, for a dependency that already declares an explicit direct version, do not assume an entry in `dependencyManagement` will silently override every direct declaration. Inspect the effective POM and `dependency:tree`.

**Important limitation:** `dependencyManagement` applies to **project dependencies**; it does not enforce versions on the internal dependencies of Maven plugins. The plugin classpath is a separate resolution context.

### 8.1. Managing Modules at the Same Version

In a multi-module example, the parent can manage internal artifact versions:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.example.training</groupId>
            <artifactId>api-contract</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>io.example.training</groupId>
            <artifactId>business-service</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a **proposed/replacement snippet for the parent POM**, not a complete POM. When all three modules share the same version, child modules can declare dependencies on `api-contract` or `business-service` without repeating the version if management is properly configured. **If modules are versioned independently**, using the dependent module's `${project.version}` could point to the wrong version; in that case a separate version management mechanism is needed.

## 9. Importing a BOM to Manage a Set of Versions

A Maven **BOM** (*Bill of Materials*) is typically an artifact with `pom` packaging whose `dependencyManagement` lists compatible versions. A project can import a BOM inside `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>example-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`org.example:example-bom:1.0.0` is only an illustrative coordinate. `type=pom` and `scope=import` here mean importing the list of managed dependencies from the BOM according to Maven rules.

**Importing a BOM does not automatically pull every library in the BOM into the application.** Each module still declares the dependencies it needs to use in `<dependencies>`. The BOM helps those dependencies receive coordinated versions, reducing conflicts when an ecosystem consists of many related artifacts.

When importing multiple BOMs that manage the same version entry, or when declaring management in the current POM, Maven's precedence rules matter. Do not infer the final version solely from the first BOM you see; verify with the effective POM and dependency tree.

## 10. Scope Determines Which Dependencies Propagate Across Branches

Each dependency has a `scope` so Maven knows which classpaths it belongs to and whether it propagates transitively.

| Scope | Common Role | Classpath Participation / Propagation |
| --- | --- | --- |
| `compile` (default) | Needed to compile and usually at runtime. | Present on compile, test, and runtime classpaths; can propagate transitively. |
| `provided` | Needed to compile/test, but container/JDK is expected to supply at runtime. | Not on the project's runtime classpath; does not propagate the same way as `compile`. |
| `runtime` | Only needed when running, not for main compilation. | Present on runtime and test classpaths; can propagate transitively per the table. |
| `test` | Only used when compiling/running tests. | Present on the project's test classpath; does not propagate to dependent projects like `compile`. |
| `system` | JAR specified by local machine path. | Legacy mechanism, hard to reproduce; Maven does not download the JAR from repositories, not recommended. |
| `import` | Only used with `type=pom` dependencies in `dependencyManagement`. | Imports managed dependencies; does not create a normal JAR dependency edge. |

For example, `cli-app` has a direct dependency `business-service` with `compile` scope. If `business-service` depends on `api-contract` with `compile` scope, Maven brings `api-contract` onto the app's compile/runtime classpath. If `business-service` depends on a library only with `test` scope, this test dependency **does not automatically propagate to the app**.

### 10.1. Scope Propagation Table Across Two Edges

The Maven guide's rule table is read as follows: A is a **direct** dependency of the project; B is a dependency of A. The intersecting cell shows the **effective scope of B** in the project; `—` means B is omitted along that path.

| Scope of A in project | B: compile | B: provided | B: runtime | B: test |
| --- | --- | --- | --- | --- |
| `compile` | `compile` | — | `runtime` | — |
| `provided` | `provided` | — | `provided` | — |
| `runtime` | `runtime` | — | `runtime` | — |
| `test` | `test` | — | `test` | — |

This is the scope transitivity table from the Maven guide. It must be read in **edge order**, not by looking at node B's scope in isolation.

Example:

```text
app --(compile)--> service --(runtime)--> jdbc-driver
```

`jdbc-driver` has an effective scope of `runtime` in `app`: it is not required on the main compile classpath, but is needed at runtime/test when the application runs or is tested.

Another case:

```text
app --(compile)--> service --(test)--> junit
```

`junit` from `service`'s test scope **does not automatically become a dependency of `app`**. If `app` has its own tests needing JUnit, `app` must declare its own test dependency.

**Be careful with provided:** A library declares `provided` assuming the runtime environment will supply it. Simply changing scope to "make the build pass" can lead to errors when running in the real environment.

### 10.2. Compile, Test, and Runtime Scopes Are Not Three Identical Graphs

A project may have:
- API libraries used at compile and runtime.
- A database driver needed only at runtime.
- Assertion libraries needed only in tests.
- Servlet API supplied by the container under a deployment contract.

Therefore, a dependency tree filtered by one scope does not necessarily show all artifacts Maven can resolve in other contexts. When debugging `ClassNotFoundException` at runtime, inspect the **runtime classpath**, not just what the compiler uses.

## 11. `optional`: A Library Dependency Not Automatically Propagated to Consumers

Suppose `business-service` supports an optional utility `advanced-formatter`:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>advanced-formatter</artifactId>
        <version>1.0.0</version>
        <optional>true</optional>
    </dependency>
</dependencies>
```

This is an illustrative XML snippet. For `business-service` itself, that dependency may still be needed when compiling/testing the corresponding code. However, when `cli-app` depends on `business-service`, Maven **does not automatically pull `advanced-formatter` along that transitive branch** solely because it is declared optional.

If the app genuinely needs the optional feature, the app can declare `advanced-formatter` as its own direct dependency.

`optional` is no substitute for API design: if the public API or default execution path of library B always requires class C, marking C optional can cause apps using B to fail with missing-class errors. Before adding `optional`, evaluate whether C is genuinely only needed for an opt-in feature.

**Distinction:**

- `optional=true` is set by **the developer of library B** on dependency C to tell consumers of B that C is not propagated automatically.
- `exclusions` is declared by **consumer A** on edge A -> B so as not to receive C through that branch.

The two mechanisms solve two different needs.

## 12. `exclusions`: Blocking a Specific Transitive Branch

If `cli-app` does not want to receive `api-contract` through `business-service`, the illustrative syntax is:

```xml
<dependencies>
    <dependency>
        <groupId>io.example.training</groupId>
        <artifactId>business-service</artifactId>
        <version>1.0.0</version>
        <exclusions>
            <exclusion>
                <groupId>io.example.training</groupId>
                <artifactId>api-contract</artifactId>
            </exclusion>
        </exclusions>
    </dependency>
</dependencies>
```

**This is an example of the mechanism, not a recommended change for the sample code in Section 5.** In the hands-on code, `BusinessService` calls `GreetingContract`, so removing `api-contract` from the app's runtime classpath can cause the app to fail at runtime. Only use an exclusion when you have verified that the excluded library is no longer needed or that a compatible alternative is present.

Key points:

1. `<exclusion>` normally identifies an artifact by `groupId` and `artifactId`; do not put `<version>` to mean "exclude only one specific version" in standard exclusion syntax.
2. An exclusion attaches to **one dependency edge**. If artifact C still appears via edge A -> D -> C, it can still be kept.
3. If you want to force a different version of C while still using C, `dependencyManagement` or a direct dependency is usually more appropriate than excluding and adding a JAR manually.
4. An exclusion does not delete the artifact from remote repositories or the local cache; it changes whether Maven includes the artifact in **this project's** graph.
5. Do not abuse exclusions to "defeat" dependency convergence while skipping testing; it can cause runtime class-loading errors.

Example graph with two branches:

```text
app
├── web-adapter
│   └── codec             <- branch excluded on web-adapter
└── batch-adapter
    └── codec             <- this branch may still remain
```

If `app` genuinely does not want `codec` to appear, you must find and handle **all relevant branches**, while evaluating compatibility. `dependency:tree -Dincludes=...` helps locate paths.

## 13. Distinguishing the Dependency Graph from Reactor/Build Order

A multi-module Maven project can have two kinds of relationships:

1. **Aggregation:** the root POM has `<modules>` listing which modules belong to the reactor.
2. **Artifact dependency:** module A's POM has a `<dependency>` pointing to module B's artifact.

In the example, the root lists `api-contract`, `business-service`, and `cli-app`. That is aggregation. Meanwhile, `cli-app -> business-service -> api-contract` is the actual dependency graph, formed from `<dependencies>`.

The Maven reactor uses recognized project relationships to determine the appropriate build order. Typically `api-contract` must be built before `business-service`, and then `cli-app`. **Directory order and `<module>` order do not replace dependency edges**; if `app` needs classes from another module, it must have the corresponding dependency (direct or transitive according to the rules).

Example of selecting one module and its required upstream modules:

```bash
mvn -pl :cli-app -am clean package
```

`-pl` (*projects list*) selects projects in the reactor by selector, `-am` (*also make*) adds the reactor modules that the selected project needs to build according to known relationships. This is how to build part of a reactor. If you use `-pl :cli-app` alone while upstream artifacts are missing from the local repo, Maven may fail to resolve dependencies in that invocation.

**Do not confuse `dependency:tree` with the module list.** A parent aggregator may list three modules without directly depending on their JAR artifacts; the parent POM's dependency graph may be nearly empty, whereas `cli-app`'s graph has two libraries.

## 14. When Should a Transitive Dependency Be Declared Directly?

Suppose the app previously only called `BusinessService.greet`, but now the code begins directly using:

```java
import io.example.contract.GreetingContract;
```

This is an illustrative Java line that belongs inside a valid Java class; it is not a standalone file. If an app component directly calls APIs from `GreetingContract`, you should declare `api-contract` directly in the app POM:

```xml
<dependency>
    <groupId>io.example.training</groupId>
    <artifactId>api-contract</artifactId>
    <version>1.0.0</version>
</dependency>
```

Benefits:

- The POM reflects the **actual dependencies of the app's source code**, rather than hiding them behind another service.
- If `business-service` removes or replaces its `api-contract` dependency, the app still declares what it itself needs.
- Maintainers can easily understand why an artifact is used and perform upgrades.
- Dependency analysis tools can check for "used undeclared" and "unused declared" cases.

Supporting goal in the Maven Dependency Plugin:

```bash
mvn -f cli-app/pom.xml dependency:analyze
```

It analyzes compiled dependencies and attempts to detect artifacts that are used without being directly declared, or declared while appearing unused. However, analysis is usually based on bytecode/static inspection: using reflection, `ServiceLoader`, plugin frameworks, or runtime resources can skew the results. **Do not automatically delete every dependency reported as unused** without checking how the application uses it at runtime.

Conversely, **there is no need to turn every transitive dependency into a direct one**: only artifacts whose APIs or behavior the app directly depends on by contract should be declared directly. Duplicating the entire graph into the POM makes maintenance harder and reduces the benefits of transitivity.

## 15. Version Conflicts and Build Stability Issues

When a large project has many transitive branches, the nearest-definition rule may pick a version that does not match business expectations. If a library is updated and changes its own dependency POM, the app's graph can change **even when the app POM was not edited**.

Several ways to reduce risk:

1. **Manage important versions** using `dependencyManagement` and/or an appropriate BOM to avoid accidental depth-based selection.
2. **Directly declare** libraries whose APIs the app code uses.
3. **Pin versions** rather than using uncontrolled dynamic ranges when reproducible builds are required.
4. **Inspect the dependency tree before and after upgrades** to see which artifacts enter/leave and which versions change.
5. **Run unit/integration tests** and, if necessary, test runtime compatibility.
6. Use the **Maven Enforcer Plugin** with rules such as `dependencyConvergence` or `requireUpperBoundDeps` when the project needs consistency policies; configure per organization and understand valid exceptions.
7. **Manage dependency security** with inventory/SBOM tools and vulnerability scanners compatible with the system; inspecting the graph alone does not prove a dependency is safe.

### 15.1. Why Shouldn't You Mechanically Pick the "Highest Version"?

Version 3.0 of a library may break the API compared to 2.0. If adapter A needs a method that was removed, mediation picking 3.0 can cause build or runtime failures. Version choice must be based on compatibility matrices and testing, not just numeric values in `dependency:tree`.

### 15.2. Duplicate or Omitted Nodes Can Exist

An artifact with the same coordinates/version may be requested along multiple branches. Maven generally avoids putting multiple equivalent copies onto the classpath graph. `-Dverbose` mode can display omitted branches for diagnostics. Do not misunderstand the appearance of a node in verbose output as meaning it is always placed on the final classpath.

### 15.3. Version Ranges and SNAPSHOTs

Dependencies declaring version ranges can resolve differently depending on repository metadata and access time without proper controls. SNAPSHOTs can also be updated under the same base version. For reproducible builds, consistent version management and repository artifact practices are required, not just POM content alone.

## 16. Common Mistakes When Reading a Maven Graph

### Mistake 1 — Assuming Every Dependency in a Library's POM Propagates Transitively

`provided`, `test`, `optional`, and `exclusions` can prevent an artifact from appearing. Inspect the resolved graph instead of copying lists from the library's POM.

### Mistake 2 — Believing Maven Always Picks the Latest Version

Maven dependency mediation usually selects the **nearest definition**; at equal depth, the first declaration wins. `dependencyManagement` can also adjust transitive versions. Do not use "highest version" as a prediction rule.

### Mistake 3 — Confusing `dependencyManagement` with `dependencies`

Management alone does not put JARs onto the classpath. A dependency must actually be declared or collected along an eligible path.

### Mistake 4 — Excluding a Dependency Without Checking Runtime

If library B's code still needs C and A excludes C from the only transitive path, the application may hit class-loading errors. Test and inspect the runtime classpath after an exclusion.

### Mistake 5 — Marking a Library Always Needed at Runtime as `optional`

Optional does not mean "download automatically when used." Consumers will not automatically receive an optional dependency; anyone wanting to use it must declare and provide the appropriate artifact.

### Mistake 6 — Relying on a Transitive Dependency in the Project's Own Source Code

If app code directly uses class C while declaring only B, an update to B can cause the app to lose C. Declare C directly.

### Mistake 7 — Running `dependency:tree` on the Wrong Module

A root POM with `packaging=pom` may not have the same graph as an application module. Use `-f cli-app/pom.xml` or an appropriate module selector.

### Mistake 8 — Looking at `<modules>` and Assuming a Dependency Exists

Aggregation does not create a classpath. Merely listing modules in an aggregator does not allow one module to import classes from another module.

### Mistake 9 — Assuming a Successful Build Proves the Runtime Classpath Is Complete

A `provided` dependency may require container provisioning. An excluded or test-only dependency can cause standalone execution to fail. Verify actual runtime/packaging/deployment.

### Mistake 10 — Confusing Plugin Dependencies with Project Dependencies

Maven plugins have their own classpath/dependencies. The project's `dependencyManagement` does not control every JAR version used by a plugin. When debugging plugin errors, check that plugin's configuration and dependencies.

### Mistake 11 — Not Checking the POM/Metadata of the Resolved Artifact

If a dependency has broken metadata, an undownloadable POM, an unresolvable parent, or a repository requiring authentication, Maven may fail to build the full graph. Inspect repository settings and resolution logs, not just the `<dependencies>` list.

### Mistake 12 — Comparing Trees from Two Differently Configured Environments

Different profiles, versions, repositories, local caches, or commands can produce different graphs. When comparing local with CI, use the same POM, JDK/Maven, profiles, and repository policies to minimize discrepancies.

## 17. Practical Dependency Diagnostic Workflow

**Step 1. Identify the project and command.** Inspect the root, module/POM, profiles, and phase that CI executes. A multi-module reactor has multiple dependency perspectives.

**Step 2. Check coordinates and direct dependencies.** Inspect `<dependencies>` in the effective POM, including parent-inherited entries; inspect managed versions/conditions in `dependencyManagement`.

**Step 3. Run `dependency:tree`.** Select the right module, for example:

```bash
mvn -f cli-app/pom.xml dependency:tree
```

If internal modules are not yet in the local repo, run an appropriate reactor/install build before analyzing standalone; or run within the reactor using appropriate `-pl`/`-am` selectors.

**Step 4. Find the exact branch.** Use `-Dincludes=groupId:artifactId` to trace the path of a suspect artifact. Observe scope labels and depth.

**Step 5. Check conflicts, optional, and exclusions.** If a version changed, check mediation and `dependencyManagement`; if a dependency vanished, check scope/optional/exclusions.

**Step 6. Check actually used dependencies.** Use `dependency:analyze` for hints on used undeclared / unused declared; re-evaluate with knowledge of runtime/reflection.

**Step 7. Check classpath/runtime.** If encountering `ClassNotFoundException` or `NoSuchMethodError`, verify whether the artifact and version are actually present in the runtime environment. A successful build tree does not mean packaging includes all runtime dependencies.

**Step 8. Lock down versions and run tests.** Adjust versions/management/exclusions deliberately, re-compare the tree, and verify application functionality. For distributed systems, check SBOM/security policies if required.

## 18. Self-Check Exercises

**Question 1.** POM A declares B. POM B declares C. In project A, which is the direct dependency and which is the transitive dependency?

**Answer:** B is a direct dependency of A; C is a transitive dependency of A. For B, C is direct.

**Question 2.** Path A -> B -> D:2.0 is two edges long; path A -> C -> E -> D:1.0 is three edges long. There is no management or other direct declaration. Which version of D does Maven usually choose?

**Answer:** D:2.0 by the nearest-definition principle, because the path is shorter.

**Question 3.** Two paths A -> B -> D:2.0 and A -> C -> D:1.0 have equal depth. B is declared before C. Which version of D usually wins without management?

**Answer:** D:2.0 from B's branch because the first declaration wins at equal depth.

**Question 4.** The parent has `dependencyManagement` managing `org.example:codec:2.0`, but the app neither declares nor receives `codec` along any branch. Is `codec` automatically on the classpath?

**Answer:** No. Management only supplies rules for a dependency when it is referenced appropriately; it does not create a dependency by itself.

**Question 5.** B has dependency C with `test` scope. A depends on B with `compile` scope. Does C automatically become a dependency of A?

**Answer:** No, per the scope propagation table; B's test dependency does not propagate to A across this `compile` edge.

**Question 6.** B marks C `<optional>true</optional>`. A depends on B. Does A automatically receive C?

**Answer:** No, not through that B -> C path. If A needs C, A declares the appropriate dependency itself.

**Question 7.** A excludes C on dependency B, but A also depends on D and D also depends on C. Can C still appear?

**Answer:** Yes. The exclusion is attached to the A -> B edge; the path A -> D -> C can still keep C.

**Question 8.** The app has `<modules>` listing two modules, with no `<dependency>` pointing between them. Can one module automatically use classes from the other?

**Answer:** No. `<modules>` creates aggregation, while the classpath requires a dependency relationship.

**Question 9.** In the three-module example, why does `cli-app` not directly declare `api-contract` yet Maven can still provide it at runtime?

**Answer:** `cli-app` uses `business-service` at `compile` scope; `business-service` depends on `api-contract` at `compile` scope. Maven propagates the dependency along the valid transitive path.

**Question 10.** Why does seeing `codec:1.0` in verbose logs not mean runtime uses version 1.0?

**Answer:** That may be a node "omitted for conflict"; Maven chose another version for the actual classpath graph.

**Question 11.** If the app directly imports a class belonging to transitive dependency C, what should you do?

**Answer:** Declare C directly in the app so the POM reflects the real API dependency and reduces risk when intermediate libraries change their graphs.

**Question 12.** To inspect the graph of just `cli-app` after building all internal modules, which commands can you run?

**Answer:** You can run `mvn clean install` from the sample project root, then `mvn -f cli-app/pom.xml dependency:tree`. This ensures the example's internal artifacts are installed into the local repository before analyzing the single POM.

## Official References

- [Apache Maven – Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, nearest definition, scope, optional, exclusions, dependency management, BOMs, and scope propagation table.
- [Apache Maven – POM Reference](https://maven.apache.org/pom.html): structure of `<dependencies>`, `<dependencyManagement>`, `scope`, `optional`, and `exclusions`.
- [Apache Maven Dependency Plugin – dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): goal, `includes`/`excludes` filters, `scope`, `verbose`, and `outputType`.
- [Apache Maven Dependency Plugin – Tree Output Formats](https://maven.apache.org/plugins/maven-dependency-plugin/examples/tree-mojo.html): `dot`, `graphml`, `tgf`, and `json` examples.
- [Apache Maven Dependency Plugin – dependency:analyze](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-mojo.html): hints on used undeclared / unused declared dependencies.
- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Maven reactor, module selection, and dependency relationships during builds.
- [Apache Maven – Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): inheritance, aggregation, effective POM, and dependencies.
- [Apache Maven Enforcer Plugin – Dependency Convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html): example rule for controlling dependency versions.
