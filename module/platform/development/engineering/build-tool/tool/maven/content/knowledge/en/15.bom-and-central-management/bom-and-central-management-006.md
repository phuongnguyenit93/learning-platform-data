# Precedence order when multiple BOMs manage the same library in Maven

## 1. Why can importing multiple BOMs change a version?

Maven allows a project to import multiple **BOMs (Bill of Materials)** to share library version sets from different platforms: framework BOMs, cloud infrastructure BOMs, internal company BOMs, or shared library BOMs. When two BOMs **both manage the same artifact** yet propose **two different versions**, Maven must determine which managed version takes effect.

Example:

```text
consumer/pom.xml
  dependencyManagement
    1. import bom-alpha  -> commons-lang3:3.12.0
    2. import bom-beta   -> commons-lang3:3.14.0
```

If `consumer` **does not directly declare management** for `commons-lang3` and there is no interference from a parent or other management, **the earlier-imported BOM wins**: the result is `commons-lang3:3.12.0`. Reversing the import order so BOM beta comes first can change the version to `3.14.0`.

This is **the precedence order when merging `dependencyManagement` during BOM imports**, not "Maven always picks the highest version," not "the last-declared BOM overrides earlier BOMs," and not the nearest-definition rule of the transitive dependency graph.

After this lesson, you will:

1. Understand BOMs, `<dependencyManagement>`, and `<scope>import</scope>`.
2. Predict the outcome when two or more BOMs have **overlapping managed entries**.
3. Distinguish an entry **coming from a BOM** from **direct management declared** in the consumer.
4. Understand the roles of parent POMs, nested BOM imports, direct dependencies, and dependency mediation.
5. Know how to use `help:effective-pom` and `dependency:tree` to verify with real data.
6. Practice with **two standalone BOMs + a Java 17 application** along with order-swapping and version-override scenarios.
7. Avoid parent/BOM cycles and BOM changes that break runtime compatibility.

Examples use Maven POM model 4.0.0 compatible with Maven 3.9.x and Java 17+. Maven 4 introduces dedicated BOM packaging in its new model; do not mix Maven 4 syntax into POMs for Maven 3 examples.

## 2. How does a BOM differ from an ordinary dependency?

### 2.1. A BOM manages versions; it does not add libraries to the classpath

A common BOM in Maven 3 is a POM with `<packaging>pom</packaging>` and a `<dependencyManagement>` list. It can manage versions, scopes, and certain other attributes of dependencies when the consumer uses them.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>example-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.12.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

This is a **standalone** BOM POM. It does not require downloading `commons-lang3` as a runtime dependency of the BOM itself, and **does not automatically pull this JAR** into the consumer merely by being imported.

### 2.2. BOM import syntax in the consumer

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>example-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is an **XML snippet** that must reside inside the consumer's `<project>`, not a standalone POM file. Maven reads the BOM and imports its **managed dependencies** into the consumer's management model. `<scope>import</scope>` is only valid for POM-typed dependencies **inside `dependencyManagement`**, not as an arbitrary scope for a JAR.

The consumer still needs a **real dependency** if code uses the library:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

The version can be left blank because management is present. If no BOM, parent, or management entry manages that artifact, a dependency missing a version will normally trigger a Maven model error. **A BOM does not add dependencies** to `<dependencies>`; it only supplies management metadata when a dependency is requested.

### 2.3. Matching keys must be understood accurately

Maven identifies a managed dependency using a key of the form:

```text
groupId : artifactId : type : classifier
```

For default JARs, `type` is normally `jar` with no classifier, so most examples refer to it shortly as `groupId:artifactId`.

Two BOMs both managing `org.apache.commons:commons-lang3` with the same type/classifier contend for the same managed entry. Conversely, if a BOM manages an artifact with a specific classifier, do not immediately assume it overrides the default JAR. This is especially important for `test-jar` and artifacts with different types/classifiers.

**Version is not part of the key identifying a managed entry.** Precisely because the key does not distinguish versions, two entries with versions 3.12.0 and 3.14.0 can collide.

## 3. Most important rule: earlier-imported BOM takes precedence

Suppose two BOMs both manage X:

```text
BOM A: X = 1.0
BOM B: X = 2.0

consumer imports:
  A, B
```

The consumer has no direct managed entry for X. According to the Apache Maven *Introduction to the Dependency Mechanism*, **BOM A's entry is selected**. This is also stated in the official example: project Z imports X then Y; both X and Y manage artifact a; artifact a's version from X is used because X was declared first and Z did not directly declare management for a.

XML example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>bom-a</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>bom-b</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Expected result for X: **version 1.0**. If you simply swap the two import blocks so BOM B appears before BOM A, the expected result is: **version 2.0**.

### 3.1. Why is it not "last BOM wins"?

Do not mechanically apply the "later configuration overrides earlier configuration" mental model from some other systems to Maven BOM imports. For **BOM imports at the same level**, colliding managed entries **favor the earlier import**, provided no direct managed entry in the consumer or inheritance relationship alters the model under evaluation.

```text
consumer:
  import A
  import B

X:
  A = 1.0     <-- selected
  B = 2.0     <-- does not change version of X

consumer:
  import B
  import A

X:
  B = 2.0     <-- selected
  A = 1.0
```

This decision happens during the **stage of building effective `dependencyManagement`**, not because library 1.0 was cached earlier or BOM A downloaded faster.

### 3.2. Later BOMs still contribute their non-overlapping artifacts

Suppose:

```text
BOM A             BOM B
  X -> 1.0          X -> 2.0
  Y -> 5.0          Z -> 7.0
```

The consumer imports A before B. Effective management may contain:

```text
X -> 1.0 (key collision: A wins)
Y -> 5.0 (only in A)
Z -> 7.0 (only in B)
```

**BOM B is not discarded completely** just because it did not win on X. Non-overlapping entries from BOM B still take effect. If the consumer does not actually depend on Z, even though Z's version is managed, JAR Z does not automatically appear on the classpath.

These are two distinct questions: **"which version does the BOM manage?"** and **"which artifacts does the project actually use?"**

### 3.3. Nested imports make origin paths harder to spot

BOM A may import BOM C; consumer imports A before B:

```text
consumer
├── import A
│   └── import C
│       └── managed X:1.0
└── import B
    └── managed X:2.0
```

The import process is **recursive**. Managed entries from C can be brought into A and then seen by the consumer as part of the management set coming from A. Thus X:1.0 can win even if you do not see a direct X declaration in the top-level visible section of A's POM.

When encountering nested BOM chains, use `help:effective-pom` and inspect each BOM's POM rather than looking only at the two outermost import declarations.

## 4. Consumer managing its own version: distinct from precedence between BOMs

A consumer can write a **direct managed dependency** inside its own `dependencyManagement`, at the same level as the imports rather than inside a BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.13.0</version>
        </dependency>

        <dependency>
            <groupId>com.example</groupId>
            <artifactId>bom-a</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>bom-b</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

In this configuration, **the consumer has declared management for `commons-lang3:3.13.0`**. An entry declared directly in the consumer takes precedence over entries with the same key **coming solely from BOM imports**, so that library's managed version is no longer decided by the order of A and B.

This is a way to intentionally override a version when you need a bugfix or security patch before upgrading the entire BOM. However, overriding can cause a library suite to diverge from the version set tested by the BOM publisher; re-test all relevant functionality.

**Document clearly why an override exists** in a POM comment or version policy doc: issue reference, approved version, scope of application, and removal condition. Do not add arbitrary overrides that defeat centralized BOM management.

### 4.1. Direct dependency with an explicit version is a separate case

If the consumer declares:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
```

then version `3.14.0` is the choice written **directly on the dependency**. Do not claim that an earlier-imported BOM will automatically overwrite every explicit version in `<dependencies>`.

Consistent management normally means:
- one place decides versions in `dependencyManagement` of the consumer/parent/BOM;
- `<dependencies>` declares the artifacts **actually used**, omitting versions when managed.

If you genuinely need to override one direct dependency, make the reason clear and check `dependency:tree`; do not accidentally leave two unexplained conflicting version sources.

### 4.2. Dependency mediation is not import order

When **no applicable `dependencyManagement` exists**, Maven must resolve version conflicts in the graph:

```text
app -> service-a -> X:1.0
app -> service-b -> X:2.0
```

Maven 3 normally uses **nearest definition wins**: the shortest path from the root project wins; if two paths have equal depth, **first declaration wins** in the consumer's dependency order.

Whereas with BOMs:

```text
app dependencyManagement:
    import bom-a (X:1.0)
    import bom-b (X:2.0)
```

The first priority is **merging management**: `app` manages X:1.0 because BOM A is imported first. Later, if X actually appears in the transitive graph, the managed version can be applied and **takes precedence over ordinary dependency mediation for transitive dependencies**.

**Two distinct kinds of ordering:**
- The order of `<dependencyManagement>` **BOM imports** affects which managed entry is selected.
- The order of `<dependency>` entries inside `<dependencies>` can serve as a tie-breaker in the dependency graph when no management adjusts it.
- The order of `<modules>` in an aggregator is not a BOM version precedence rule.

## 5. Parent POMs, BOMs, and multi-layer management rules

### 5.1. Parent manages versions

A parent POM can define:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.12.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Child modules inherit managed entries via inheritance. If a child **directly declares** a managed entry for the same key with a different version, the child's direct entry **takes precedence** over the parent's version (this rule is explained in the Maven Dependency Mechanism guide).

However, **do not equate "child imports a BOM" with "child directly declares a managed entry"** in every scenario. When the parent already manages an artifact, the child importing an additional BOM can be affected by the model merge process. To reliably override an entry from the parent, declare a direct managed entry in the child and inspect the child's effective POM, rather than merely swapping import order and guessing.

### 5.2. BOM imports across multiple layers

A BOM can import other BOMs, a parent can manage shared versions, and a consumer can also manage its own. Thus a real project can have:

```text
organization-parent
  └── product-parent
        └── app
              ├── import platform-bom
              └── import testing-bom
```

The result cannot be judged solely from a single `<version>` line in the app file. You must inspect the **effective model after parent inheritance**, expand nested BOMs, and check active profiles.

Important constraint: do not create an **import/parent cycle**:

```text
parent --imports--> child-bom
child-bom --parent--> parent
```

To build `parent`, Maven must import `child-bom`; yet to build `child-bom`, it needs `parent`. This configuration can fail right during model building. Do not attempt to import a BOM located in a submodule of the importer itself when that BOM is not yet available to resolve: this is a bootstrap risk warned against in Maven documentation. Create/release the BOM **independently** before the consumer.

### 5.3. Plugin dependencies are not broadly managed by the project BOM

`dependencyManagement` in the consumer POM manages **project dependencies**, not automatically transitive dependencies of Maven plugins (Compiler, Surefire, Help Plugin, etc.). Therefore, seeing a plugin use a different version of `commons-lang3` **does not prove** app BOM precedence failed.

To investigate, clearly separate:
- project compile/runtime/test classpath;
- plugin dependencies used by Maven to execute the build;
- the local repository cache, which may hold multiple versions.

## 6. Complete example: two standalone BOMs and a Java 17 application

We will create two BOMs managing versions independently along with one consumer. There are **three complete POMs** and **one complete Java class**. No database, Docker, or special framework is needed; Maven only needs access to download public plugins and libraries if not already cached locally.

Version set used to observe precedence:

| Artifact | First BOM | Second BOM | Expected result if first imported before second |
| --- | --- | --- | --- |
| `org.apache.commons:commons-lang3` | 3.12.0 | 3.14.0 | **3.12.0** |
| `commons-io:commons-io` | 2.16.1 | Not managed | **2.16.1** |
| `com.google.code.gson:gson` | Not managed | 2.11.0 | **2.11.0** |

The application deliberately uses all three libraries so their versions can be inspected in the resolved dependency graph.

### 6.1. Structure

```text
bom-order-lab/
├── bom-first/
│   └── pom.xml
├── bom-second/
│   └── pom.xml
└── consumer/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
                └── com/example/bomorder/App.java
```

Open a terminal in `bom-order-lab`. Do not create a root aggregator POM that simultaneously imports two non-existent BOMs and expects to build them in the same model. In this example, the two independent BOMs are `install`ed **before the consumer**, simulating how BOMs published to a repository are consumed by another project.

### 6.2. File `bom-first/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.bomorder</groupId>
    <artifactId>bom-first</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.12.0</version>
            </dependency>
            <dependency>
                <groupId>commons-io</groupId>
                <artifactId>commons-io</artifactId>
                <version>2.16.1</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

`bom-first` manages Commons Lang and Commons IO. It has no parent pointing to the consumer, does not import `bom-second`, and requires no Java compilation.

### 6.3. File `bom-second/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.bomorder</groupId>
    <artifactId>bom-second</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.14.0</version>
            </dependency>
            <dependency>
                <groupId>com.google.code.gson</groupId>
                <artifactId>gson</artifactId>
                <version>2.11.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

`bom-second` manages Commons Lang at a different version from the first BOM, while also providing a Gson entry that only it supplies. Thus Gson serves as a test proving the second BOM still takes effect.

### 6.4. File `consumer/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.bomorder</groupId>
    <artifactId>consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.bomorder</groupId>
                <artifactId>bom-first</artifactId>
                <version>1.0.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
            <dependency>
                <groupId>com.example.bomorder</groupId>
                <artifactId>bom-second</artifactId>
                <version>1.0.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
        <dependency>
            <groupId>commons-io</groupId>
            <artifactId>commons-io</artifactId>
        </dependency>
        <dependency>
            <groupId>com.google.code.gson</groupId>
            <artifactId>gson</artifactId>
        </dependency>
    </dependencies>

    <build>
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
    </build>
</project>
```

Read the POM in two parts:
- `dependencyManagement` **only imports BOMs**; the order is `bom-first`, then `bom-second`.
- `dependencies` **declares the three JARs actually used**, omitting versions to take them from managed entries.

### 6.5. File `consumer/src/main/java/com/example/bomorder/App.java`

```java
package com.example.bomorder;

import com.google.gson.Gson;
import org.apache.commons.io.FilenameUtils;
import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("lang3=" + StringUtils.upperCase("maven"));
        System.out.println("io=" + FilenameUtils.getExtension("notes.txt"));
        System.out.println("gson=" + new Gson().toJson("ready"));
    }
}
```

The class above runs on Java 17. It uses stable APIs from Commons Lang, Commons IO, and Gson to illustrate the classpath. `StringUtils.upperCase("maven")` returns `MAVEN`, `FilenameUtils.getExtension("notes.txt")` returns `txt`, and Gson outputs a JSON string with quotes.

### 6.6. Installing the two BOMs and building the consumer

From `bom-order-lab`:

```bash
mvn -version
mvn -f bom-first/pom.xml install
mvn -f bom-second/pom.xml install
mvn -f consumer/pom.xml clean verify
```

The first two commands install the POM-typed BOMs into the local repository. Notably, **the order in which you `install` the two BOMs does not determine which version wins**. The consumer reads **the import order inside its own POM**, regardless of whether you installed the second BOM earlier or later on your machine.

The last command compiles the Java 17 project and runs phases through `verify`. Maven logs vary by JDK, repository settings, and cache; internet access may be required to download plugins and the three libraries on first run.

### 6.7. Inspecting effective dependencyManagement

Run:

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

In the effective configuration, key managed versions will match:

```text
org.apache.commons:commons-lang3  -> 3.12.0
commons-io:commons-io             -> 2.16.1
com.google.code.gson:gson         -> 2.11.0
```

This is a **condensed summary** of the managed entries, not verbatim XML output. The effective POM may contain many other plugin/default entries. To view the origin of XML lines in the effective POM, Maven Help Plugin supports:

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true
```

`-Dverbose=true` can add comments about declaration sources. When a POM has a parent, profiles, and nested BOMs, this feature helps identify which file each configuration came from.

### 6.8. Viewing artifact versions on the dependency graph

Run:

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

**Expected** key lines (omitting branch characters/secondary logs):

```text
org.apache.commons:commons-lang3:jar:3.12.0:compile
commons-io:commons-io:jar:2.16.1:compile
com.google.code.gson:gson:jar:2.11.0:compile
```

Maven may display additional transitive dependencies depending on POM/version; do not treat the lines above as the entire output. **What must be verified is the version selected in the consuming project.**

You can filter output:

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.apache.commons:commons-lang3
```

The `-Dincludes` flag of **`dependency:tree`** only filters displayed lines; it **does not change versions**, create an exclusion in the POM, or cause another BOM to win.

### 6.9. Running Java with the actually resolved dependencies

```bash
mvn -f consumer/pom.xml org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=com.example.bomorder.App
```

The Java program prints **exactly three lines**:

```text
lang3=MAVEN
io=txt
gson="ready"
```

The Maven command may print plugin and build-status logs before/after these lines. This is **stdout from the Java code**, not the entire stdout of the Maven process.

**Important:** these three lines do not verify whether `commons-lang3` is version 3.12.0 or 3.14.0, because both versions have `StringUtils.upperCase`. You must inspect `effective-pom` and `dependency:tree` to prove which version was managed and selected.

## 7. Three experiments changing precedence

### Experiment A — swapping the order of the two BOMs

Keep the consumer's `<dependencies>` unchanged. **Swap only the two import blocks** inside `dependencyManagement` so `bom-second` appears before `bom-first`.

Before:

```text
import bom-first:  commons-lang3=3.12.0
import bom-second: commons-lang3=3.14.0
=> managed version 3.12.0
```

After:

```text
import bom-second: commons-lang3=3.14.0
import bom-first:  commons-lang3=3.12.0
=> managed version 3.14.0
```

Run:

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
mvn -f consumer/pom.xml clean verify
```

Expected outcome: `commons-lang3:3.14.0`. Gson and Commons IO keep their versions because each is managed in only one BOM. Java code still runs and prints the same stdout because the used methods are compatible.

**This is proof that BOM import order matters**, even without changing Java code or direct `<dependencies>`.

Restore `bom-first` before `bom-second` before Experiment B.

### Experiment B — consumer overrides version with its own managed entry

Keep the original BOM order. In `consumer/pom.xml`, add the **following dependency snippet at the top of `dependencyManagement/dependencies`**, right before the two import blocks:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.13.0</version>
</dependency>
```

This is an **XML snippet to insert**, not a complete POM. It must be placed inside `dependencyManagement`, not inside the consumer's `<dependencies>`.

Run again:

```bash
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn -f consumer/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
mvn -f consumer/pom.xml clean verify
```

Expected version: **commons-lang3:3.13.0**. The consumer manages it directly so neither the first nor second BOM decides it. This is a controlled way to override a specific version, **not a recommendation that 3.13.0 is best for production**.

Remove the test entry when finished.

### Experiment C — explicit version on the direct dependency

In the regular `<dependencies>` list, replace:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
</dependency>
```

with:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
```

Use `dependency:tree` to observe this explicit direct version. That differs from `dependencyManagement`: here **the dependency itself explicitly declares a version**, rather than relying solely on the version management map.

After observing, remove the explicit version to restore the lesson's standard POM.

| Scenario | Import order | Own managed entry | Resulting commons-lang3 |
| --- | --- | --- | --- |
| Original | first → second | No | **3.12.0** |
| A — swapped imports | second → first | No | **3.14.0** |
| B — override | first → second | **3.13.0** | **3.13.0** |
| C — direct version | first → second | No | **3.14.0** |

The table above applies **strictly to the POMs and changes described**. In real projects with parents, profiles, nested BOMs, or special classifiers, always verify the effective model.

## 8. Common scenarios in real projects

### 8.1. BOMs overlapping on a core library version

A project imports a platform BOM and a framework BOM; both manage versions of the same logging, JSON, HTTP, or utility library. If the company BOM is imported **before** the framework BOM, the company BOM's managed version can win on overlapping keys, yet that **does not guarantee compatibility with the framework**.

Before changing BOM order, read the providers' documentation/release trains, identify overlapping artifacts, run integration tests, and document the decision. Sometimes it is better to adopt a **platform BOM** tested as a whole rather than combining incompatible BOMs manually.

### 8.2. Consumer entry vs BOM from parent

If a parent manages artifact X, and a child imports a BOM that also manages X, do not assume "the child BOM definitely overrides the parent." The outcome depends on the merged model. If a child needs a specific version of X, declare a **direct managed entry in the child** and verify with Help Plugin. Avoid relying on file ordering inside the child to guess an unverified merge algorithm.

### 8.3. BOM B appears later, yet B's library does not show up

Not necessarily a precedence bug: a BOM only adds **version management**, not libraries themselves. If the consumer does not declare that dependency and no transitive path requires it, `dependency:tree` will not print the artifact just because the BOM was imported. Use `help:effective-pom` to inspect management.

### 8.4. Project dependency differs from plugin dependency

A Maven plugin has its own classpath. Managing `commons-lang3` version X in the consumer **does not force** Maven Compiler Plugin or Surefire to run with `commons-lang3` version X inside the plugin itself. If you are looking at output from a plugin, distinguish the **plugin dependency graph** from the application's dependency graph.

### 8.5. Unresolvable BOM import

`Non-resolvable import POM` can stem from wrong coordinates, repository/mirror/proxy issues, credentials, or the BOM not being published/installed yet. If the BOM is declared as a submodule of the importer yet unavailable when Maven must build the model, a bootstrap error can occur. If a parent imports a BOM while the BOM inherits from that parent, that is a **parent/BOM cycle** requiring an architectural fix rather than reordering.

### 8.6. Multiple types/classifiers

When two BOM entries share `groupId:artifactId` yet differ in type/classifier, compare the **full management key**. Do not conclude every entry with the same artifactId follows the same conflict rule if they manage different artifact variants. Read the effective POM and resolved tree for the exact module/variant.

### 8.7. Changing BOM order breaks runtime

Maven selecting a version per resolution rules does not mean binary APIs are compatible. Changing a JAR can cause `NoSuchMethodError`, `NoClassDefFoundError`, serialization errors, or behavioral shifts. Every BOM upgrade or order change requires running unit and integration tests, inspecting the dependency tree, checking the final artifact, and reading library changelogs/security advisories.

## 9. Consistent diagnostic workflow

When a version differs from expectations:

1. Run `mvn -version` and identify which Maven project/module is being built.
2. Read `<dependencyManagement>` in the **consumer's effective POM**; list imports in exact order.
3. Open source POMs of the BOMs and nested BOMs; identify overlapping and non-overlapping managed keys.
4. Look for direct managed entries in the consumer, then inspect parents and active profiles.
5. Check whether the direct dependency has an explicit version.
6. Run `help:effective-pom` to determine the final model.
7. Run `dependency:tree` to determine the **actually resolved** version.
8. Check scope, optional, exclusions, and type/classifier when artifacts are missing or versions diverge.
9. If the build fails before model construction, check BOM resolution, parent/import cycles, and repositories.
10. After fixing, run `mvn clean verify` along with representative functional tests; document the reason for changing BOM order/versions.

Commonly used commands:

```bash
mvn -version
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -Dincludes=org.apache.commons:commons-lang3
mvn -e clean verify
```

**Do not use `mvn -U` as a way to "pick a newer BOM".** `-U` checks metadata/SNAPSHOTs and unresolved releases under Maven's rules; it does not reverse BOM import order or automatically change versions already managed in the POM.

There is no need to wipe the entire local repository just because the tree uses an unwanted version. If the effective POM selects version X, clearing the cache may simply cause Maven to re-download X.

## 10. Self-assessment exercises

**Exercise 1 — two BOMs with an overlapping entry.** BOM A manages X:1.0 and Y:5.0; BOM B manages X:2.0 and Z:7.0. Consumer imports A before B and declares dependencies X/Y/Z without versions. Result: **X:1.0, Y:5.0, Z:7.0**.

**Exercise 2 — swapped order.** Consumer imports B before A, all else equal. X: **2.0**; Y and Z still come from their respective BOMs.

**Exercise 3 — consumer writes a managed version.** Consumer imports A before B yet directly manages X:3.0 inside its own `dependencyManagement`. Managed version of X: **3.0**, not decided by the first BOM.

**Exercise 4 — BOM does not add JARs.** Consumer imports a BOM containing Gson 2.11.0 yet declares no Gson and no dependency requires Gson. Does Gson automatically enter the classpath? **No**.

**Exercise 5 — parent.** Parent explicitly manages X:1.0, child explicitly manages X:2.0. When building child, the child's entry normally takes precedence. Why is the effective POM still needed? Because parent/BOM/profiles and nested entries can make the actual configuration complex.

**Exercise 6 — direct version.** Consumer declares direct dependency X:2.0 with an explicit version; two BOMs manage X at 1.0 and 3.0. Do not assume the first BOM will overwrite the direct explicit version; verify the resolved tree.

**Exercise 7 — tools.** Why does `dependency:tree` not print a library that only exists in a BOM and is unused by the project? Because `dependencyManagement` only manages, and does not create dependencies.

**Exercise 8 — policy.** If swapping BOMs to upgrade a library for a security issue, what must you do besides checking the tree? Check changelogs, API compatibility, unit/integration tests, packaged artifacts, and vulnerability policies.

## 11. BOM change review checklist

- [ ] Recorded imported BOMs, coordinates, and their order in the consumer.
- [ ] Identified which artifacts collide on management keys across BOMs.
- [ ] Distinguished **earlier-imported BOM** from **consumer direct managed entries**.
- [ ] Read the effective POM for the exact module.
- [ ] Cross-checked the dependency tree against expected versions.
- [ ] Checked direct explicit versions, parents, and profiles.
- [ ] Verified BOMs can resolve independently without parent/import cycles.
- [ ] Ran relevant tests after the change rather than looking only at BUILD SUCCESS.
- [ ] Documented version overrides and security update policies.

**Key takeaway:** When **multiple BOMs imported at the same level** manage **the same dependency key**, if the consumer **does not directly manage that entry**, **the earlier-imported BOM takes precedence**. Non-overlapping managed entries are still kept; the consumer can override with a direct managed entry. Verify with **effective POM** (management rules) and **`dependency:tree`** (selected artifacts/versions).

### Official documentation

- [Apache Maven — Introduction to the Dependency Mechanism: Importing Dependencies and BOM](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — POM Reference: dependencyManagement](https://maven.apache.org/pom.html)
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Guide — Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Maven Resolver — How Resolver Works](https://maven.apache.org/resolver/how-resolver-works.html)
