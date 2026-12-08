# Maven Shade Plugin and Configuring the Scope of Bundled Artifacts

## 1. The Problem: Why Shouldn't Every Dependency Be Stuffed Into One JAR?

A Java application is typically compiled into a JAR containing only **the project's own classes and resources**. Libraries like Apache Commons Lang, Jackson, JDBC drivers, or HTTP clients are usually separate JARs managed by Maven via `<dependencies>`. To deploy a CLI program as a single file, you can use the **Maven Shade Plugin** to build an **uber JAR (fat JAR)**: merging contents from the main artifact and selected dependencies into one archive.

However, choosing the wrong scope can cause several issues:
- **Missing classes at runtime:** the application compiles against a library, yet you exclude that library from the uber JAR.
- **Oversized JAR:** dependencies only used in other environments or unneeded for a given executable still get packaged.
- **Duplicate classes/resources:** multiple libraries share paths inside the JAR, especially `META-INF/services` or license/metadata files.
- **Classpath conflicts:** a library version embedded in the uber JAR collides with the same library supplied by another application.
- **Incorrect published POM:** bundled dependency contents do not match the metadata advertised to Maven consumers.
- **False confidence from tests:** `mvn test` has the full dependency classpath, whereas `java -jar` in a clean environment misses classes.

The focus of this lesson is **deciding which artifacts are bundled**, especially via `artifactSet`, `includes`, `excludes`, and distinguishing them from `filters` (which select files inside artifacts). Related features like resource transformers, relocation, and minimization are covered to prevent misusing them when controlling scope.

Examples use **Maven Shade Plugin 3.6.2**, Maven 3.9.x, Maven Compiler Plugin 3.13.0, Java 17, Commons Lang 3.17.0, Commons Codec 1.17.1, and JUnit Jupiter 5.11.4. The Shade version is pinned so contents can be checked directly against the corresponding Apache Maven documentation.

### Learning Outcomes

After this lesson, you will be able to:
1. Explain how Shade differs from the Maven JAR Plugin and Maven Assembly Plugin.
2. Separate **dependency graph**, **artifact selection**, **class/resource filtering**, and **runtime classpath** into four distinct concepts.
3. Write artifact whitelists/blacklists using `artifactSet/includes/excludes` with `groupId:artifactId:type:classifier` coordinates and wildcards.
4. Use `filters` for file/class entries without confusing it with excluding an entire artifact.
5. Understand the impact of `compile`, `runtime`, `provided`, `test` scopes and transitive dependencies.
6. Build an uber JAR with `Main-Class`, run `java -jar`, and verify class presence/absence via `jar tf`.
7. Weigh `dependency-reduced-pom`, `shadedArtifactAttached`, `minimizeJar`, `relocations`, and `ServicesResourceTransformer`.
8. Diagnose `NoClassDefFoundError`, resource collisions, signature errors, `ServiceLoader` issues, and CI problems.

## 2. At Which Maven Stage Does Shade Execute?

### 2.1. Plugin Goal and Phase

Shade provides the goal:

```text
org.apache.maven.plugins:maven-shade-plugin:3.6.2:shade
```

The `shade:shade` goal is bound by default to the **`package` phase** when you declare a corresponding execution. It requires a Maven project and resolves project dependencies in **runtime scope**. For a typical `packaging=jar` project:

```text
validate
   |
compile              -> compiler:compile
   |
test-compile         -> compiler:testCompile
   |
test                 -> surefire:test
   |
package
   |-- jar:jar        -> builds the initial main JAR
   |-- shade:shade    -> builds the shaded JAR from selected artifacts
   |
verify / install / deploy
```

The diagram above simplifies the lifecycle. Shade having a default phase of `package` **does not mean it runs automatically in every JAR project**. You need to declare the plugin goal inside `<executions>`, for example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is only a POM snippet. When invoking `mvn clean package`, Maven walks through prior phases, JAR Plugin creates the initial JAR, and then Shade processes according to configuration. **Invoking `mvn shade:shade` directly does not guarantee prior compile/package steps have run**; for a fresh project or clean verification, invoke the lifecycle.

### 2.2. Data Layers Used by Shade

Distinguish these four sets:

| Dataset | Tool/Concept | Question |
| --- | --- | --- |
| Dependency graph | Maven `<dependencies>`, scopes, transitive resolution | Which artifacts does the project know about? |
| Artifact selection | Shade `<artifactSet>` | Which artifacts are read to be merged into the uber JAR? |
| Archive content selection | Shade `<filters>` | After selecting an artifact, which class/resource entries are kept? |
| Runtime classpath | `java -jar` or launcher/container-supplied classpath | At runtime, which classes are actually found? |

A dependency **appearing in `mvn dependency:tree`** does not mean its bytecode is inside the shaded JAR. Conversely, excluding a JAR via Shade's `artifactSet` **does not remove the dependency declaration from the POM or compile classpath**. Those are two separate decisions.

### 2.3. Scope Selection Differs from Relocation

- **Selection:** include or exclude an entire dependency JAR. For instance, completely excluding `commons-codec:commons-codec` from the uber JAR.
- **Filtering:** take the JAR but exclude `META-INF/*.SF` or a specific class inside it.
- **Relocation:** rename the bytecode namespace of bundled classes, such as `org.apache.commons.lang3` to `com.example.internal.lang3`.
- **Minimization:** attempt to strip classes analyzed as unused based on static dependency analysis.

They do not substitute for each other. Excluding an entire JAR just because you dislike a few resources can cause `ClassNotFoundException`; moving namespaces via relocation does not shrink the JAR; minimization does not solve runtime environment selection.

## 3. artifactSet: Selecting or Excluding Whole Artifacts

### 3.1. Basic Structure

`artifactSet` contains two lists:

```xml
<artifactSet>
    <includes>
        <include>com.example:shade-scope-lab</include>
        <include>org.apache.commons:commons-lang3</include>
    </includes>
    <excludes>
        <exclude>commons-codec:commons-codec</exclude>
    </excludes>
</artifactSet>
```

Meaning:
- `includes` is a **whitelist**: only artifacts matching a pattern are selected.
- `excludes` is a **blacklist**: matching artifacts are dropped, even if they also match `includes`.
- If `includes` is omitted, selection normally considers runtime-resolved artifacts by default and removes those matching `excludes`.
- After selecting artifacts, `filters`/transformers can still affect file contents inside them.

**Safety tip:** when using a whitelist, **include the project's main artifact** (`com.example:shade-scope-lab` in the example). Shade evaluates the main artifact through artifact selection; a whitelist mentioning only dependencies risks leaving the main application classes out of the output. Always verify `com/example/shadelab/App.class` is inside the shaded JAR, not just the libraries.

### 3.2. Composite Coordinates and Classifier

Apache Maven Shade Plugin 3.6.2 accepts patterns based on:

```text
groupId:artifactId:type:classifier
```

Where:
- `groupId`: artifact publisher group, e.g., `org.apache.commons`.
- `artifactId`: artifact name, e.g., `commons-lang3`.
- `type`: typically `jar`, though projects can use other artifact types.
- `classifier`: variants like `tests`, `sources`, or custom classifiers; empty classifier for the main JAR.

Shorthand syntax allowed by Shade:

```text
org.apache.commons                => org.apache.commons:*:*:*
org.apache.commons:commons-lang3  => org.apache.commons:commons-lang3:*:*
com.example:lib:tests             => com.example:lib:*:tests
```

When exact classifier/type is needed, four segments can be used, for example:

```xml
<exclude>com.example:sample:jar:tests</exclude>
```

Do not confuse the third element in the three-part shorthand with `version`. **Version is not a field in an `artifactSet` pattern**; Shade matches patterns against Maven-resolved artifacts. To pick a different version, handle it in Maven `dependencyManagement`/exclusions, rather than writing `groupId:artifactId:1.2.3` thinking it is a version filter.

### 3.3. Wildcards and Glob-Like Matching

Shade supports `*` and `?` in artifact coordinate segments:

```xml
<artifactSet>
    <includes>
        <include>com.example:shade-scope-lab</include>
        <include>org.apache.commons:*</include>
    </includes>
    <excludes>
        <exclude>*:commons-codec</exclude>
        <exclude>*:*-tests</exclude>
    </excludes>
</artifactSet>
```

Meaning:
- `org.apache.commons:*` accepts multiple artifacts in this group **if they are present in the resolved artifacts set**.
- `*:commons-codec` excludes `artifactId` `commons-codec` regardless of group.
- `*:*-tests` excludes an `artifactId` ending in `-tests`, **not** the `tests` classifier; filtering by classifier requires proper classifier syntax.

Note that wildcards **do not download all artifacts from Maven Central**. They only match artifacts already present in the set Shade evaluates, or artifacts supplied through other plugin-supported mechanisms. `artifactSet` is not a query to find every library sharing a `groupId`.

### 3.4. Includes and Excludes Can Coexist

Consider this illustrative set:

```text
Project artifact:
  com.example:shade-scope-lab:jar:1.0.0

Resolved project dependencies:
  org.apache.commons:commons-lang3:jar:3.17.0
  commons-codec:commons-codec:jar:1.17.1
  org.junit.jupiter:junit-jupiter:jar:5.11.4 (test)
```

When declaring:

```xml
<artifactSet>
    <includes>
        <include>com.example:shade-scope-lab</include>
        <include>org.apache.commons:commons-lang3</include>
    </includes>
    <excludes>
        <exclude>commons-codec:commons-codec</exclude>
    </excludes>
</artifactSet>
```

the selected set in the example will contain **the main artifact and `commons-lang3`**. Commons Codec is not selected even though it has `scope=compile` in the POM; JUnit has `scope=test`, so it is outside the runtime dependency set that `shade:shade` normally requires resolving.

In the whitelist above, excluding Codec is an **illustrative extra line** (Codec was already absent from `includes`). In projects with broad wildcards or a parent POM adding includes, an explicit exclude line clarifies the intent to drop Codec. Do not take "the presence of an excludes line" as sole proof the right artifact was excluded: inspect the actual JAR.

### 3.5. artifactSet Does Not Recurse Through Each Include's Subtree

Suppose dependency A pulls transitive dependencies B and C. Maven resolves them as separate artifacts. If `artifactSet.includes` only lists A, Shade **does not assume it must also include B and C just because they are children of A**. Each resolved artifact is evaluated independently against the patterns.

This can cause runtime errors: class A references B, yet B is missing from the shaded JAR. Do not assume including a top-level library always creates a complete closure of runtime dependencies. How to verify:
1. Run `mvn dependency:tree` to inspect the resolved dependency graph.
2. Cross-check each dependency needed at runtime against `artifactSet`.
3. Inspect the archive with `jar tf` and run the executable in a clean environment/classpath.

If you want to whitelist a family of libraries, use an appropriate group pattern **only when every artifact in that family is safe to embed**; dependencies outside that group still need to be added explicitly as needed.

## 4. Maven Dependency Scope and Shade Selection

### 4.1. The shade Goal Requires Dependency Resolution in Runtime Scope

`shade:shade` 3.6.2 goal metadata declares **requires dependency resolution: runtime**. This explains why runtime dependencies are normally considered, while test-only dependencies are absent from the uber JAR by default.

| Dependency Scope | On Compile Classpath? | At Runtime per Maven? | Behavior to Watch When Shading |
| --- | --- | --- | --- |
| `compile` | Yes | Yes | Usually a candidate to bundle unless `artifactSet` excludes it |
| `runtime` | Not needed for main Java compilation | Yes | Usually a candidate to bundle |
| `provided` | Yes | Normally supplied by another environment | Do not assume it will be embedded |
| `test` | On test compile/runtime | Not part of app runtime | Not bundled by default |
| `import` | Only used in `dependencyManagement` for BOMs | Not a runtime artifact | No JAR to embed |

This is a conceptual table for Maven 3 and common scopes. Beyond scope, transitivity, optional dependencies, exclusions, and plugin-specific mechanisms apply. Do not rely on this table alone for every custom packaging setup.

**Important:** declaring `<scope>provided</scope>` is not a command instructing Shade to drop an artifact that is somehow selected otherwise; it is primarily a dependency resolution/classpath decision. `artifactSet` is the final filter on artifacts Shade considers.

### 4.2. Dependency POM Exclusions vs. artifactSet Exclusions

**Dependency exclusion** removes an artifact from the dependency graph along a declared path:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>some-library</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.unwanted</groupId>
            <artifactId>unused-transitive</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

This is an **illustrative snippet**, not part of the runnable example, and real coordinates must be used if applied.

**Shade `artifactSet` exclusion** only says "do not bundle this artifact into the shaded output", while the dependency may still appear in `dependency:tree`, the compile/runtime graph, or the published POM metadata. If a dependency is genuinely unneeded anywhere, revisit the POM dependency graph instead of merely hiding it from the shaded JAR.

### 4.3. Optional and Transitive Dependencies

`<optional>true</optional>` affects dependency propagation to downstream consumers, not a general rule for whether Shade picks an artifact for the **current project**. If you declare an optional library directly and it resolves as a project dependency, verify Shade's behavior in your actual setup.

Similarly, dropping a transitive artifact via `artifactSet.excludes` can leave the uber JAR missing classes needed by another library. If A uses B at runtime, ensure B is either inside the bundle or supplied by the external runtime. Do not just look at whether Maven compilation succeeded.

## 5. filters: Selecting Contents Inside Artifacts, Not Selecting Artifacts

### 5.1. Two Layers of Selection

**`artifactSet`:** selects whole archives/JARs by coordinate.

**`filters`:** from the selected archives, keeps or drops entry paths such as `com/example/Foo.class`, `META-INF/...`, `config/*.properties`.

Example stripping signature metadata across all artifacts processed by Shade:

```xml
<filters>
    <filter>
        <artifact>*:*</artifact>
        <excludes>
            <exclude>META-INF/*.SF</exclude>
            <exclude>META-INF/*.DSA</exclude>
            <exclude>META-INF/*.RSA</exclude>
        </excludes>
    </filter>
</filters>
```

`<artifact>*:*</artifact>` matches artifact coordinates by wildcard; the `<exclude>` entries inside the filter are **JAR entry paths**, not Maven GAVs. File patterns use Ant-like paths. This prevents retaining signature files that become invalid once archive contents change. Do not strip `META-INF/LICENSE` or `NOTICE` unconditionally: those files may contain legal terms that must be preserved/distributed.

### 5.2. Example Filtering a Specific Package from a Library

Illustrative POM snippet:

```xml
<filters>
    <filter>
        <artifact>org.apache.commons:commons-lang3</artifact>
        <includes>
            <include>org/apache/commons/lang3/**</include>
        </includes>
        <excludes>
            <exclude>org/apache/commons/lang3/experimental/**</exclude>
        </excludes>
    </filter>
</filters>
```

This means: **from the already-selected Commons Lang3**, take only entries matching one package path and then apply specific excludes. The name `experimental` is just an example pattern (not claiming version 3.17.0 has that directory). Real-world usage must account for internal helpers/resources and run tests, because filtering out a package can drop classes needed by code.

In particular, an `include` filter can **implicitly exclude every entry not matching `includes`** for that artifact. Shade docs note `excludeDefaults=false` can adjust this behavior in relevant configurations, so check your exact version and do not assume adding `includes` to a filter always "just adds a few files" without affecting remaining files.

### 5.3. Multiple Filters Applying to the Same Artifact

When multiple filters match the same artifact, Shade documentation describes file entry selection as the **intersection of permitted sets**. A global signature filter combined with a package include filter may narrow the output more than intended.

Do not assume filters are combined as a `union` keeping every entry selected by any filter. For each archive, trace:
1. Is the artifact selected by `artifactSet`?
2. Which filters apply to the artifact?
3. Which entry paths pass **all filters**?
4. Do transformers need to read resources that were filtered out?

For example, if `META-INF/services/**` is filtered away, `ServicesResourceTransformer` cannot recover provider descriptors that were dropped. The build may succeed while `ServiceLoader` finds no implementation at runtime.

## 6. Resource Transformers: Merging Metadata Safely

Multiple JARs can share an entry path, such as `META-INF/services/javax.xml.parsers.SAXParserFactory` or `reference.conf`. If Shade merely keeps one copy and drops the other, application behavior can break. Resource transformers handle resources requiring coordination.

### 6.1. ManifestResourceTransformer

So `java -jar` knows the main class, use:

```xml
<transformers>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
        <mainClass>com.example.shadelab.App</mainClass>
    </transformer>
</transformers>
```

The transformer creates/updates `Main-Class` in `META-INF/MANIFEST.MF`. Do not confuse this step with verifying the main class **is actually present in the output**: if a whitelist accidentally drops the project artifact, the JAR can still have a manifest while `java -jar` fails to find `App`.

### 6.2. ServicesResourceTransformer

When using Java SPI libraries like JDBC drivers, JSON providers, logging adapters, or plugin loaders, multiple JARs contain files under `META-INF/services/`. You can add:

```xml
<transformers>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
</transformers>
```

This transformer **merges service entries** across archives and updates implementation names appropriately during relocation. However, do not add it and assume all resource collisions in the system are solved: Spring metadata, `reference.conf`, `META-INF/spring`, XML, and framework descriptors have their own semantics. Choose appropriate transformers and test at runtime.

### 6.3. AppendingTransformer and Other Resources

For line-oriented resources that should be concatenated, `AppendingTransformer` can help. For example, configs like `reference.conf` often need merging rather than picking one arbitrarily. For `LICENSE`/`NOTICE`, inspect corresponding transformers and dependency license obligations.

**Artifact scope remains the first step.** A transformer does not conjure up dependencies dropped by `artifactSet`; it only processes resources from archives that actually pass into shading.

## 7. Complete Java 17 Example: Bundle Only Commons Lang, Not Commons Codec

This example intentionally declares **two `compile` dependencies**, yet **bundles only one library** into the shaded JAR. The program uses Commons Lang3 to reverse a string; Commons Codec is declared to prove that a dependency appearing in `dependency:tree` **does not necessarily appear in the shaded output**.

### 7.1. Directory Structure

```text
shade-scope-lab/
├── pom.xml
└── src/
    ├── main/java/com/example/shadelab/
    │   └── App.java
    └── test/java/com/example/shadelab/
        └── AppTest.java
```

Requirements: Maven 3.9.x, JDK 17+, repository connectivity for initial plugin/dependency downloads.

### 7.2. Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>shade-scope-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>

        <!-- Present in graph, but not selected for bundling -->
        <dependency>
            <groupId>commons-codec</groupId>
            <artifactId>commons-codec</artifactId>
            <version>1.17.1</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.2</version>
                <executions>
                    <execution>
                        <id>bundle-selected-artifacts</id>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                        <configuration>
                            <artifactSet>
                                <includes>
                                    <include>com.example:shade-scope-lab</include>
                                    <include>org.apache.commons:commons-lang3</include>
                                </includes>
                                <excludes>
                                    <exclude>commons-codec:commons-codec</exclude>
                                </excludes>
                            </artifactSet>
                            <filters>
                                <filter>
                                    <artifact>*:*</artifact>
                                    <excludes>
                                        <exclude>META-INF/*.SF</exclude>
                                        <exclude>META-INF/*.DSA</exclude>
                                        <exclude>META-INF/*.RSA</exclude>
                                    </excludes>
                                </filter>
                            </filters>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>com.example.shadelab.App</mainClass>
                                </transformer>
                            </transformers>
                            <minimizeJar>false</minimizeJar>
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**Explanation of key decisions:**

1. Both Commons Lang3 and Commons Codec are declared with implicit `scope=compile`; both appear in the Maven dependency graph.
2. `artifactSet.includes` selects the **main project artifact** and **Commons Lang3**. `excludes` explicitly marks Codec not to be bundled.
3. JUnit is only a test dependency, outside Shade's runtime-resolved artifacts in this example.
4. The global filter removes signature entries that become invalid once bytecode/resources are repackaged.
5. `ManifestResourceTransformer` adds `Main-Class` so it can run via `java -jar`.
6. `minimizeJar=false` avoids accidentally dropping classes via reachable code analysis; it is a safe starting point while learning selection.
7. `createDependencyReducedPom=false` is **only to keep the experimental POM easy to observe**: it avoids generating a reduced POM. When publishing a shaded JAR as a library for other projects, review metadata so embedded dependencies are not redundantly downloaded. Shade's default is `true`, not `false`.
8. Plugin versions are pinned to reduce variability; the output JAR path depends on `artifactId` and `version`.

### 7.3. `src/main/java/com/example/shadelab/App.java`

```java
package com.example.shadelab;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String reverse(String value) {
        return StringUtils.reverse(value);
    }

    public static void main(String[] args) {
        String input = "Maven Shade";
        System.out.println("original=" + input);
        System.out.println("reversed=" + reverse(input));
    }
}
```

Valid Java 17 code depending only on Commons Lang3. `StringUtils.reverse` returns the reversed string. `Commons Codec` **is neither imported nor called**; that is why the demo still runs without bundling Codec.

### 7.4. `src/test/java/com/example/shadelab/AppTest.java`

```java
package com.example.shadelab;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class AppTest {
    @Test
    void reversesText() {
        assertEquals("edahS nevaM", App.reverse("Maven Shade"));
    }
}
```

This test matches Surefire's `*Test` pattern and has one passing method. It proves logic before `package`, **but does not yet prove the right dependencies were selected into the JAR**; that is the role of `jar tf` and `java -jar` below.

### 7.5. Running clean package

Inside `shade-scope-lab`:

```bash
mvn -version
mvn clean package
```

With JDK 17+ and resolvable dependencies/plugins, Maven:
1. Compiles `App.java` using the Compiler Plugin.
2. Compiles and runs `AppTest` using Surefire.
3. JAR Plugin creates the initial archive.
4. Shade Plugin creates the shaded archive according to the whitelist and filters.

After `BUILD SUCCESS`, the primary resulting JAR is normally:

```text
target/shade-scope-lab-1.0.0.jar
```

Because `shadedArtifactAttached` defaults to `false`, Shade replaces the project's main artifact (unless the output filename is customized specially). An `original-...jar` file may also exist holding the pre-shading artifact, but do not rely on that auxiliary filename for deployment.

### 7.6. Inspecting Class/Resource Entries

OS-independent command:

```bash
jar tf target/shade-scope-lab-1.0.0.jar
```

Look for these entries in the output list:

```text
com/example/shadelab/App.class
org/apache/commons/lang3/StringUtils.class
META-INF/MANIFEST.MF
```

And do **not** expect to see:

```text
org/apache/commons/codec/digest/DigestUtils.class
org/junit/jupiter/api/Test.class
```

Why:
- The project artifact and Commons Lang3 were selected.
- Commons Codec is a POM dependency but excluded by `artifactSet`.
- JUnit is test-scoped, not a runtime dependency bundled by Shade.
- `AppTest.class` is not part of the default main project JAR and should not appear in a typical uber JAR.

`jar tf` prints other entries as well, such as `META-INF`, package subdirectories, license files, and other Commons Lang3 classes. The lines above are **entries to check**, not the full stdout of `jar tf`.

### 7.7. Running the Executable JAR

```bash
java -jar target/shade-scope-lab-1.0.0.jar
```

**Exact stdout of the Java program:**

```text
original=Maven Shade
reversed=edahS nevaM
```

No need to pass Commons Lang3 via `-cp` when running `java -jar`: `StringUtils` bytecode is already bundled inside the archive. Commons Codec is absent, yet **the program still runs** because `App` does not use it.

**Guarantee boundary:** this example is designed to produce deterministic output; not every application keeps running after dropping a compile dependency. If real code references Codec at runtime, that exclusion will break the program.

### 7.8. Inspecting the Dependency Graph and the Difference

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
```

You will still see Commons Lang3, Commons Codec, and JUnit (test) in the Maven graph. Yet they **do not automatically mean all their classes are inside the shaded JAR**.

Comparison table:

| Component | Dependency Graph | Shaded JAR | Role |
| --- | --- | --- | --- |
| Project's `App.class` | Main artifact | Yes | Entry point |
| Commons Lang3 | Yes, `compile` | Yes | Used by `App` |
| Commons Codec | Yes, `compile` | **No** | Unused in demo |
| JUnit Jupiter | Yes, `test` | **No** | Testing only |

Do not remove Commons Codec from the POM **just to test `artifactSet`**: keeping it in this demo's graph is what makes the distinction observable. In real projects, if a library is completely unused, removing it from the POM is usually better to reduce dependency footprint and maintenance risk.

## 8. Control Experiments: Excluding the Wrong Artifact and Restoring It

### 8.1. If You Exclude a Library `App` Actually Uses

Temporarily add `org.apache.commons:commons-lang3` to `<excludes>` or remove it from `<includes>`, then run:

```bash
mvn clean package
java -jar target/shade-scope-lab-1.0.0.jar
```

Maven compilation and unit tests can still succeed because Commons Lang3 remains on the **compile/test classpath**. However, `java -jar` lacks `StringUtils` in the bundle and typically reports:

```text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
```

This is an **expected error pattern** (the full stack trace, message wording, and JVM details may vary). The cause is not that the Java compiler couldn't find the dependency; it is that the **runtime classpath inside the shaded JAR lacks the library**.

**Restore** Commons Lang3 in `includes` and remove the exclusion before using the project as the main example.

### 8.2. If You Want to Bundle Commons Codec Too

Add:

```xml
<include>commons-codec:commons-codec</include>
```

to the whitelist and **remove**:

```xml
<exclude>commons-codec:commons-codec</exclude>
```

from the blacklist, then run a clean build. An entry like `org/apache/commons/codec/digest/DigestUtils.class` is now expected inside the shaded JAR. `App` still prints the same two lines because it does not call Codec. The lesson here is that **Codec's presence is controlled by `artifactSet`**, not by whether the code `import`s it.

### 8.3. Trying Without a Whitelist, Keeping Only a Blacklist

Another POM form:

```xml
<artifactSet>
    <excludes>
        <exclude>commons-codec:commons-codec</exclude>
    </excludes>
</artifactSet>
```

In this form, Shade considers all resolved runtime artifacts by default, then excludes Commons Codec. When the dependency graph is large, the bundled set can be **broader than the original whitelist**. This is useful if most dependencies are needed and only a few artifacts must be excluded.

**Choose a whitelist when strict control is needed**, remembering to update the list when the graph adds runtime transitive dependencies. **Choose a blacklist when most of the graph should be packaged**, watching for dependency growth after version upgrades. No single choice fits every project.

## 9. Advanced Scope-Related Configurations

### 9.1. Relocation Does Not Exclude an Artifact

When a project uses a dependency prone to namespace collisions with another runtime, it can be relocated:

```xml
<relocations>
    <relocation>
        <pattern>org.apache.commons.lang3</pattern>
        <shadedPattern>com.example.shadelab.internal.lang3</shadedPattern>
    </relocation>
</relocations>
```

This is an **optional configuration snippet**, not present in the base runnable POM. When applied, Shade rewrites paths and corresponding bytecode references, and `StringUtils.class` ends up under the new namespace. Inspecting the JAR must then look for the class under the **relocated path**, not the original path.

Relocation does not automatically reduce class count or exclude dependencies outside `artifactSet`. It also carries risks with class names in strings/reflection, framework metadata, serialization, and native resources; full integration tests are required.

### 9.2. minimizeJar Is Not a Whitelist

The parameter:

```xml
<minimizeJar>true</minimizeJar>
```

enables class reduction via **static dependency analysis**. Shade Plugin uses `jdependency` for this; accuracy is bounded by static analysis limits. Classes invoked only via reflection, `ServiceLoader`, XML/YAML configs, serialization, JNI, or plugin discovery may not be detected properly.

Since Shade 3.5.0, `entryPoints` lets you fine-tune starting-point classes:

```xml
<entryPoints>
    <entryPoint>com.example.shadelab.App</entryPoint>
</entryPoints>
```

Use only when `minimizeJar=true` and runtime behavior has been tested. In this lab, keep it `false` so selection results depend solely on `artifactSet` and `filters`, making them easier to observe.

### 9.3. shadedArtifactAttached and Classifier

By default `shadedArtifactAttached=false`, so the shaded archive can become the **main artifact**, replacing the original archive. To keep both the original JAR and the shaded JAR as an **attached artifact with classifier**, use:

```xml
<shadedArtifactAttached>true</shadedArtifactAttached>
<shadedClassifierName>all</shadedClassifierName>
```

Then two outputs are normally produced:
- `shade-scope-lab-1.0.0.jar`: main JAR, without bundled dependencies.
- `shade-scope-lab-1.0.0-all.jar`: shaded artifact with classifier `all`.

This is an **alternative packaging approach**, not in the runnable POM. If using a classifier, update deploy/CI scripts and `java -jar` to point to the right file. Do not use a random wildcard `target/*.jar` or you might run the thin JAR by mistake.

### 9.4. dependency-reduced-pom and Library Publishing

Shade Plugin 3.6.2 defaults to:

```xml
<createDependencyReducedPom>true</createDependencyReducedPom>
```

When enabled, the plugin can generate `dependency-reduced-pom.xml` to reflect bundled dependencies, preventing Maven consumers from re-downloading dependencies whose bytecode already lives inside the shaded JAR. This is **publication metadata**, not an operation that deletes JARs from the shaded output.

The runnable example sets `false` so you can focus purely on artifact selection in a **standalone executable**. However, when publishing an artifact as a **library** for other projects, `false` can leave embedded libraries declared in the published POM, causing duplicate classes or classpath conflicts. In that case, design the reduced POM, classifier/relocation, and inspect published metadata.

**Note:** a library excluded from the uber JAR by `artifactSet` may still be needed as a regular dependency for consumers to fetch. Do not let the reduced POM accidentally strip dependencies that are **not embedded yet still needed at runtime**.

### 9.5. outputFile and finalName

Shade provides `outputFile` to specify the output path directly; when `outputFile` is used, plugin docs note its behavior differs from replacing/attaching the main artifact and ignores parameters like `finalName`, `shadedArtifactAttached`, `shadedClassifierName`, and `createDependencyReducedPom`. Do not configure them together expecting all of them to take effect.

`<build><finalName>` mainly controls the output filename; it **does not select which artifacts are bundled**. If debugging differences between thin and shaded JARs, verify filenames and artifact associations instead of assuming the newest file is the shaded file.

### 9.6. extraArtifacts and extraJars Starting in 3.6.x

Shade Plugin provides:
- `extraArtifacts`: adds artifacts specified by versioned coordinates; these artifacts are resolved **non-transitively**.
- `extraJars`: adds existing local JAR file paths.

These features appeared in 3.6.0, yet should not replace managing dependencies through the POM. In particular, `extraArtifacts` **does not pull the full transitive dependency tree** of the added artifact. If a library is genuinely required for application runtime, normally declare it in `<dependencies>` with the right scope and use `artifactSet` to control embedding.

### 9.7. shadedGroupFilter and Namespace Selection

`shadedGroupFilter` can restrict artifacts by `groupId` prefix. However, it is not the only selector; combined with `artifactSet` it can narrow scope further, and a `groupId` prefix may cover unintended libraries. When strict auditing is needed, explicit `includes`/`excludes` lists and JAR entry checks reduce confusion.

## 10. Resource Collision Issues and Unignorable Constraints

### 10.1. Signature Files After Merging

Signed JARs may contain `META-INF/*.SF`, `*.RSA`, `*.DSA`. When Shade merges or alters contents, old signature metadata can become invalid. Global filters commonly strip these signature entries; otherwise the JVM may throw digest/signature errors.

**This is not "disabling security" for an artifact that must remain signed**: if your organization requires signed JARs, redesign the signing step post-build. Never casually strip signatures to hide errors when security policy requires publisher verification.

### 10.2. Services and META-INF Resources

`ServiceLoader` relies on provider descriptors under `META-INF/services/`. If only one entry across multiple JARs is kept, the application may fail to load providers even though all classes are present. When appropriate, use `ServicesResourceTransformer`; also **do not filter out this directory**.

Do not strip `META-INF/LICENSE`/`NOTICE` just to save a few KB if they carry license obligations. And do not add overly broad filters like `META-INF/**` without auditing: beyond signatures, Maven/project artifacts carry other framework metadata there.

### 10.3. Duplicate Classes and Dependency Convergence

When two dependencies supply the same fully qualified class, Shade may warn of overlapping classes or pick an unintended class. `artifactSet` lets you drop an artifact, but you must understand the root cause of duplication: dependency version conflict, library forks, API split, or two implementations.

Combine:
- `mvn dependency:tree` and dependency mediation/management;
- inspecting actual resolved versions;
- checking class/resource entries post-shade;
- testing representative runtime paths;
- relocation when genuinely needing to isolate a dependency package.

Do not use relocation as a "cure-all" for every version mismatch. If the project's API must interoperate with other consumers, moving namespaces in the wrong place can break public APIs.

## 11. How Shade, Assembly, and Spring Boot Repackage Differ

| Criterion | Maven Shade Plugin | Maven Assembly Plugin | Spring Boot Maven Plugin |
| --- | --- | --- | --- |
| Common goal | Uber JAR via selective content merging | Distribution archive (ZIP/TAR/JAR...) or custom descriptor layout | Repackage Boot application into an executable archive |
| Select dependency artifacts | `artifactSet` | Assembly descriptors/dependency sets | Corresponding plugin repackage exclusions/includes |
| Filter individual class/resource entries | `filters` | Depends on assembly descriptor/processing, differs from Shade | Not equivalent to Shade file filters |
| Relocate bytecode packages | Has `relocations` | Not a core feature | Normally does not relocate libraries like Shade |
| Merge `META-INF/services` | Has `ServicesResourceTransformer` | Requires a separate custom approach | Uses its own dependency layout/launcher, not flat shade |
| Deployment output | One archive with mixed class entries | Distribution can keep separate `lib/` and `config/` | Executable Boot JAR with nested libraries/launcher |

**Shade is not automatically better than Assembly.** If a team wants a ZIP with `bin/`, `lib/`, `config/` to update individual libraries, Assembly may fit better. When building a Spring Boot executable, Boot repackage keeps its own nested JAR structure; do not blindly apply Shade across starters without understanding loaders and metadata.

This lesson's focus is **managing the scope of artifacts merged by Shade**, not an exhaustive comparison of all Maven packaging models.

## 12. Layered Debugging Guide

### 12.1. When the App Compiles Successfully Yet `java -jar` Fails

**Symptom:** `NoClassDefFoundError` or `ClassNotFoundException`.

1. Identify the FQCN/class path in the error.
2. Run `mvn dependency:tree` to find which artifact provides that class.
3. Check scopes and transitive dependencies.
4. Check `artifactSet.includes/excludes`; with a whitelist, a transitive artifact might not be matched.
5. Check whether `filters` dropped `.class` files.
6. Check whether relocation changed the package/class name.
7. Run `jar tf target/...jar` to confirm the entry actually exists.
8. If it happens only when frameworks load via reflection/`ServiceLoader`, check transformers/`minimizeJar`.
9. Re-run the JAR from a clean build and an environment without unintended external libraries.

### 12.2. When the JAR Is Too Large

Check:
- whether unneeded runtime dependencies were bundled in that specific artifact;
- whether whitelist/blacklist patterns are too broad;
- whether the dependency graph has duplicates or heavy runtime libraries;
- whether packaging embeds large resources or binaries;
- whether some parts can become external runtime dependencies under a clear deployment contract.

`minimizeJar` can shrink size, yet **should not be enabled without running integration tests and reflective-loading tests**. When using filters to drop files, remember missing service resources or license files can cause failures or legal issues.

### 12.3. When the Published Shaded Artifact Is Wrong

A library shaded into the main artifact while the published POM still declares that dependency can cause consumers to get duplicate code. Check `createDependencyReducedPom`, attach mode, classifier, and output association. If using `outputFile`, do not assume the output gets attached/deployed.

Run in order:

```bash
mvn -version
mvn clean package
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
jar tf target/shade-scope-lab-1.0.0.jar
```

To inspect configuration further:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-shade-plugin:3.6.2" -Dgoal=shade -Ddetail=true
```

`help:effective-pom` reveals POM/config after inheritance/profiles, and `help:describe` shows plugin metadata; only `jar tf`, actual runs/tests, and artifact metadata prove the contents were packaged correctly.

### 12.4. Common Error Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `mvn package` creates no shaded JAR | Plugin has no `<execution>` for `shade` | Bind the goal to `package` |
| JAR has manifest yet fails to run main | Main class excluded by whitelist/filter or wrong class name | Add main artifact to `includes` and check entries |
| `NoClassDefFoundError` running `java -jar` | Dependency excluded by `artifactSet`/filter or pruned by minimize | Trace graph → selection → entries |
| `mvn test` passes yet executable fails | Tests use compile/test classpath, runtime artifact missing | Add a `java -jar` smoke test |
| Commons Codec still in `dependency:tree` yet absent from JAR | Expected: `artifactSet` only affects shaded output | Do not treat this as a Maven resolution error |
| Excluded dependency still present on deploy classpath | Runtime/container provides an external JAR | Check deployment classpath, consumer POM |
| GroupId whitelist misses transitive library in another group | Each resolved artifact is matched independently | Include the necessary runtime closure |
| Classifier name interpreted as version | Composite artifact coordinate has type/classifier, not version | Check `group:artifact:type:classifier` syntax |
| `filters` strip signatures yet also lose `ServiceLoader` | `META-INF/**` filter too broad | Exclude only exact signature files, merge services |
| `SignatureException`/digest mismatch | Signature files no longer valid after repackaging | Review packaging/signing policy and filters |
| Two libraries have colliding `META-INF/services` | No matching transformer configured | `ServicesResourceTransformer`, test `ServiceLoader` |
| JAR too small and missing classes with minimize enabled | Reflection/dynamic reachability undetected | Disable minimize or set `entryPoints` and test |
| JAR has classes in a new package | Relocation renamed the namespace | Check `shadedPattern` and bytecode |
| Published POM pulls embedded dependency again | Reduced POM disabled or attach/publish misconfigured | Check `createDependencyReducedPom` |
| CI runs thin JAR by mistake | Multiple JARs with classifiers/`original` | Specify exact artifact file |
| Misspelled exclude pattern has no effect | Pattern fails to match resolved artifacts | Compare GAV + type/classifier with output |
| License/`NOTICE` missing | Overly broad filter | Keep attribution, verify license compliance |

## 13. Self-Assessment Exercises

**Exercise 1 — artifact selection.** A project declares Commons Lang3 and Commons Codec, yet `artifactSet.includes` lists only the project + Lang3. Why is Codec still in `dependency:tree`? Because Shade selection **does not remove dependencies from the Maven graph**.

**Exercise 2 — type/classifier.** What does the three-part pattern `com.example:lib:tests` mean? With Shade's shorthand syntax, `tests` is interpreted as the **classifier**, not the version.

**Exercise 3 — wildcard.** Does `<include>org.apache.commons:*</include>` automatically search and download every Commons artifact on Maven Central? **No**. It only matches artifacts already resolved by Maven for Shade to consider.

**Exercise 4 — transitive.** Artifact A depends on B; the whitelist contains only A, not B. Is B guaranteed to be bundled? **No**; each resolved artifact is matched individually. You must confirm B is in the selection set or supplied externally at runtime.

**Exercise 5 — archive filtering.** What does `<filter><artifact>*:*</artifact><excludes><exclude>META-INF/*.SF</exclude></excludes></filter>` exclude? **Signature file entries** inside matched artifacts, not whole Maven artifacts.

**Exercise 6 — runtime.** The app uses `StringUtils.reverse`, yet Shade excludes Commons Lang3 from the uber JAR. Why can `mvn test` pass while `java -jar` fails? Because the compile/test classpath has the library, while the runtime bundle does not.

**Exercise 7 — project artifact.** Why should a whitelist include `com.example:shade-scope-lab` too? Because the main project artifact also goes through artifact selection; if omitted, the main class may be left out of the shaded archive.

**Exercise 8 — transformer.** Two JARs each have their own `META-INF/services/com.example.Plugin` file. Without merging, what happens? Providers can be lost. Look into `ServicesResourceTransformer`.

**Exercise 9 — minimized JAR.** A class is instantiated only via `Class.forName` at runtime. Why is `minimizeJar=true` risky? Static reachability analysis may fail to detect dynamic usage.

**Exercise 10 — published metadata.** Why might `createDependencyReducedPom=false` be convenient for inspecting an executable demo yet risky when publishing a library? Because the published POM may re-declare dependencies that are already embedded.

## 14. Checklist Before Putting Shade Config into CI

- [ ] Know whether the project uses Shade for an **uber JAR** or actually needs a distribution ZIP/Boot executable.
- [ ] Pinned the Maven Shade Plugin version and confirmed `shade:shade` is bound to `package`.
- [ ] Distinguished the Maven dependency graph from the set of shaded artifacts.
- [ ] When using a whitelist, included the **main project artifact** and all required runtime dependencies.
- [ ] Understand `includes`/`excludes` use artifact coordinates, not file paths or version strings.
- [ ] For transitive graphs, did not assume including A automatically includes all children of A.
- [ ] Audited Maven scopes and external runtime dependencies.
- [ ] Used `filters` only to strip necessary entries while preserving license/`NOTICE`/service metadata.
- [ ] Selected appropriate transformers, especially manifest and `ServiceLoader` when needed.
- [ ] Did not enable `minimizeJar` without testing reflection/framework paths.
- [ ] If relocating, tested public APIs, SPI, serialization, and runtime behavior.
- [ ] Decided between replacing the main artifact or attaching a classifier to prevent mistaken deployments.
- [ ] Evaluated `createDependencyReducedPom` when publishing for Maven consumers.
- [ ] Ran `mvn clean package` and checked `jar tf` to confirm both included and excluded classes.
- [ ] Added a `java -jar` smoke test on a clean classpath/environment outside unit tests.
- [ ] Reviewed license/security policies for bundled dependencies to avoid embedding disallowed libraries.

**Conclusion:** `artifactSet` is the **gate selecting input artifacts**, `filters` is the **gate selecting inner class/resource entries**, while transformers, relocations, and minimization adjust how selected items merge. Relying solely on `dependency:tree` or `BUILD SUCCESS` is insufficient: **inspect the shaded JAR contents** and **actually run it** to ensure the bundled scope is complete without missing classes or unwanted dependencies.

### Official Documentation and References

- [Maven Shade Plugin 3.6.2 — shade:shade, artifactSet, filters, and parameters](https://maven.apache.org/plugins/maven-shade-plugin/shade-mojo.html)
- [Maven Shade Plugin — Selecting Contents for Uber JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/includes-excludes.html)
- [Maven Shade Plugin — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html)
- [Maven Shade Plugin — Resource Transformers](https://maven.apache.org/plugins/maven-shade-plugin/examples/resource-transformers.html)
- [Maven Shade Plugin — Relocating Classes](https://maven.apache.org/plugins/maven-shade-plugin/examples/class-relocation.html)
- [Maven Shade Plugin — Attaching the Shaded Artifact](https://maven.apache.org/plugins/maven-shade-plugin/examples/attached-artifact.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Maven Central — Commons Lang3 3.17.0](https://central.sonatype.com/artifact/org.apache.commons/commons-lang3/3.17.0)
- [Maven Central — Commons Codec 1.17.1](https://central.sonatype.com/artifact/commons-codec/commons-codec/1.17.1)
